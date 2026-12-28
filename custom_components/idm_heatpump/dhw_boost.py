"""Restart-safe domestic hot-water boost control."""

from __future__ import annotations

import asyncio
import logging
import math
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any, Final

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store

from .const import DOMAIN
from .coordinator import IdmCoordinator
from .error_messages import classify_write_error, write_error_placeholders
from .temperature_plausibility import is_uninitialized_temperature

#: Translation keys that mean "this write came too soon", not "this write
#: failed". The coordinator raises the first for its own per-register cooldown;
#: the API refuses a second write to an EEPROM-backed register within its write
#: interval, which classify_write_error maps to write_eeprom_blocked.
_PACING_TRANSLATION_KEYS: frozenset[str] = frozenset({"write_cooldown_active", "write_eeprom_blocked"})


class _WritePaced(Exception):
    """Raised when re-applying an owned value has to wait for write pacing."""


_LOGGER = logging.getLogger(__name__)

_STORAGE_VERSION: Final = 1
_DEFAULT_TARGET: Final = 60
_DEFAULT_TIMEOUT_MINUTES: Final = 60
_MIN_TARGET: Final = 35
_MAX_TARGET: Final = 65
_MIN_TIMEOUT: Final = 5
_MAX_TIMEOUT: Final = 240
_HOT_WATER_ONLY_MODE: Final = 4

#: GLT one-time DHW demand register (1713, KNX object 383), present in the
#: shared Navigator 2.0/10/Pro register map. Check this read/write input on
#: manual cancellation in case the boost request is still asserted (#719).
#: Navigator 1.x maps do not include the register; their one-shot control is
#: the c3003 Vorrangladung coil served by the button platform (issue #719).
_ONETIME_DEMAND_REGISTER: Final = "demand_onetime_dhw"


class DhwBoostError(RuntimeError):
    """Raised when a DHW boost cannot be started or restored safely.

    Carries a Home Assistant translation key + placeholders so the service
    handlers and button entities can surface a localized error instead of
    the raw German developer message.
    """

    def __init__(
        self,
        message: str,
        *,
        translation_key: str | None = None,
        translation_placeholders: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.translation_key = translation_key
        self.translation_placeholders = translation_placeholders or {}


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _parse_datetime(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _finite_number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    result = float(value)
    return result if math.isfinite(result) else None


def _usable_dhw_temperature(temperature: float | None) -> bool:
    """Return whether a ``dhw_temp_top`` reading may drive a boost decision.

    Two readings mean "no sensor": the documented -1 sentinel and the
    uninitialized-temperature band (the memory garbage of an unwired sensor,
    <= -300 C; issues #504 and #668). The water heater card publishes neither,
    so a boost must not be started on one either. 0.28.3 only knew the -1
    sentinel: -327 C passed as "colder than the target", the energy manager
    started a charge on it, and "target reached" could never fire.
    """
    return temperature is not None and temperature != -1.0 and not is_uninitialized_temperature(temperature)


class DhwBoostManager:
    """Temporarily prioritize DHW and restore the exact previous state."""

    def __init__(self, coordinator: IdmCoordinator) -> None:
        config_entry = coordinator.config_entry
        if config_entry is None:
            raise DhwBoostError(
                "The config entry is not available",
                translation_key="dhw_boost_no_entry",
            )
        self.coordinator = coordinator
        self._entry = config_entry
        self._store: Store[dict[str, Any]] = Store(
            coordinator.hass,
            _STORAGE_VERSION,
            f"{DOMAIN}.dhw_boost.{config_entry.entry_id}",
        )
        self._lock = asyncio.Lock()
        self._timeout_task: asyncio.Task[None] | None = None
        self._evaluation_task: asyncio.Task[None] | None = None
        self._evaluation_in_progress = False
        self._notifying = False
        self._unsub_coordinator: Callable[[], None] | None = None
        self._setup_complete = False

        self.active = False
        self.status = "idle"
        self.target_temperature: int | None = None
        self.timeout_minutes: int | None = None
        self.started_at: datetime | None = None
        self.deadline: datetime | None = None
        self.previous_mode: int | None = None
        self.previous_setpoint: int | None = None
        self._setpoint_restored = False
        self.last_reason: str | None = None
        self.preserve_system_mode = False
        self.uses_onetime_demand = False
        self._owns_onetime_demand = False
        self._withdrawal_saved = False

    @property
    def default_target_temperature(self) -> int:
        return _DEFAULT_TARGET

    @property
    def default_timeout_minutes(self) -> int:
        return _DEFAULT_TIMEOUT_MINUTES

    @property
    def supported(self) -> bool:
        if self.coordinator.update_interval is None:
            return False
        mode = self.coordinator.get_register("system_mode")
        setpoint = self.coordinator.get_register("dhw_setpoint")
        current = self.coordinator.get_register("dhw_temp_top")
        unavailable = self.coordinator.unused_registers | self.coordinator.unsupported_registers
        if unavailable.intersection(("system_mode", "dhw_setpoint", "dhw_temp_top", _ONETIME_DEMAND_REGISTER)):
            return False
        if self.coordinator.get_register(_ONETIME_DEMAND_REGISTER) is not None and not self._onetime_demand_available():
            return False
        return bool(mode and mode.writable and setpoint and setpoint.writable and current)

    def _onetime_demand_available(self) -> bool:
        """Report whether this controller exposes the one-time DHW demand.

        When register 1713 is in the map, the boost triggers a single charge
        through it and never switches the system mode: on a Navigator 10 the
        hot-water-only mode stopped room heating without starting a charge
        (issue #719). Navigator 1.x exposes a separate priority-charge button.
        """
        register = self.coordinator.get_register(_ONETIME_DEMAND_REGISTER)
        unavailable = self.coordinator.unused_registers | self.coordinator.unsupported_registers
        return bool(register is not None and register.writable and _ONETIME_DEMAND_REGISTER not in unavailable)

    async def async_setup(self) -> None:
        """Load persisted recovery data and subscribe to coordinator updates."""
        async with self._lock:
            if self._setup_complete:
                return
            try:
                stored = await self._store.async_load()
            except Exception:
                _LOGGER.warning("Could not load persisted IDM DHW boost state", exc_info=True)
                return
            self._setup_complete = True
            if isinstance(stored, dict) and stored.get("active") is True:
                self._subscribe()
                await self._async_recover_locked(stored)

    async def _async_recover_locked(self, stored: dict[str, Any]) -> None:
        self.active = True
        self.status = "recovery_required"
        self.target_temperature = self._safe_int(stored.get("target_temperature"))
        self.timeout_minutes = self._safe_int(stored.get("timeout_minutes"))
        self.started_at = _parse_datetime(stored.get("started_at"))
        self.deadline = _parse_datetime(stored.get("deadline"))
        self.previous_mode = self._safe_int(stored.get("previous_mode"))
        self.previous_setpoint = self._safe_int(stored.get("previous_setpoint"))
        self._setpoint_restored = stored.get("setpoint_restored") is True
        self.last_reason = (
            "start_failed_rollback"
            if stored.get("last_reason") in ("start_failed", "start_failed_rollback")
            or stored.get("status") == "starting"
            else "startup_recovery"
        )
        if stored.get("status") == "recovery_required" and stored.get("last_reason") in (
            "manual_cancel",
            "target_reached",
            "timeout",
            "integration_unload",
        ):
            self.last_reason = str(stored["last_reason"])
        # Old snapshots describe the manual, hot-water-only boost.
        self.preserve_system_mode = stored.get("preserve_system_mode") is True
        self.uses_onetime_demand = stored.get("uses_onetime_demand") is True
        self._owns_onetime_demand = self.uses_onetime_demand and stored.get("withdraw_onetime_demand") is True
        if self._owns_onetime_demand:
            self.last_reason = "manual_cancel"

        self._withdrawal_saved = self._owns_onetime_demand
        try:
            await self._async_restore_locked(self.last_reason)
        except Exception:
            _LOGGER.exception("Could not restore the DHW boost snapshot; retrying on coordinator updates")
        self._notify()

    async def async_start(
        self,
        *,
        target_temperature: int = _DEFAULT_TARGET,
        timeout_minutes: int = _DEFAULT_TIMEOUT_MINUTES,
        preserve_system_mode: bool = False,
    ) -> None:
        """Persist the snapshot, then activate DHW priority and target."""
        if self.coordinator.write_protection:
            # A new boost is a plant write like any other; only ending a boost
            # that is already running stays allowed (restoring=True).
            raise DhwBoostError(
                "The plant write protection is switched on; this integration does not write to the heat pump.",
                translation_key="write_protection_active",
            )
        if not self._setup_complete:
            await self.async_setup()
        async with self._lock:
            if self.active:
                raise DhwBoostError(
                    "The domestic hot water boost is already running; cancel it first",
                    translation_key="dhw_boost_already_active",
                )
            if not self._setup_complete:
                raise DhwBoostError(
                    "Could not read the saved boost state", translation_key="dhw_boost_storage_unavailable"
                )
            if not self._has_current_poll():
                raise DhwBoostError("No current controller reading", translation_key="dhw_boost_no_current_temp")
            if not self.supported:
                raise DhwBoostError(
                    "The required domestic hot water and system mode registers are not available",
                    translation_key="dhw_boost_unsupported",
                )

            target = self._validated_target(target_temperature)
            timeout = self._validated_timeout(timeout_minutes)
            data = self.coordinator.data or {}
            unused: frozenset[str] = getattr(self.coordinator, "unused_registers", frozenset())
            if "dhw_temp_top" in unused:  # pragma: no cover - shadowed by the supported check above
                raise DhwBoostError(
                    "The current domestic hot water temperature is not available",
                    translation_key="dhw_boost_no_current_temp",
                )
            current_temperature = _finite_number(data.get("dhw_temp_top"))
            if current_temperature is None or not _usable_dhw_temperature(current_temperature):
                raise DhwBoostError(
                    "The current domestic hot water temperature is not available",
                    translation_key="dhw_boost_no_current_temp",
                )
            if current_temperature >= target:
                self.status = "idle"
                self.last_reason = "target_already_reached"
                self.target_temperature = target
                self.timeout_minutes = timeout
                self._notify()
                return

            if "system_mode" in unused or "dhw_setpoint" in unused:  # pragma: no cover - shadowed by supported
                raise DhwBoostError(
                    "The system mode or the previous domestic hot water setpoint is not available",
                    translation_key="dhw_boost_no_previous_state",
                )
            previous_mode = self._safe_int(data.get("system_mode"))
            previous_setpoint = self._safe_int(data.get("dhw_setpoint"))
            if previous_mode is None or previous_mode == 255 or previous_setpoint is None or previous_setpoint == -1:
                raise DhwBoostError(
                    "The system mode or the previous domestic hot water setpoint is not available",
                    translation_key="dhw_boost_no_previous_state",
                )

            now = _utcnow()
            onetime = self._onetime_demand_available()
            self.active = True
            self.status = "starting"
            self.target_temperature = target
            self.timeout_minutes = timeout
            self.started_at = now
            self.deadline = now + timedelta(minutes=timeout)
            self.previous_mode = previous_mode
            self.previous_setpoint = previous_setpoint
            self._setpoint_restored = False
            self.last_reason = None
            self.uses_onetime_demand = onetime
            self._owns_onetime_demand = False
            # With the one-time demand register the boost never owns the
            # system mode, so it also never has to give it back.
            self.preserve_system_mode = preserve_system_mode or onetime

            # Persist before the first device write. This is the recovery
            # contract if Home Assistant stops between the two writes.
            try:
                await self._async_save()
            except (Exception, asyncio.CancelledError):
                self.active = False
                self.status = "idle"
                raise
            self._subscribe()
            self._notify()

            setpoint_sent = False
            try:
                await self._async_write_paced("dhw_setpoint", target)
                setpoint_sent = True
                if onetime:
                    previous_demand = self._onetime_demand_readback()
                    if previous_demand is not True:
                        await self._async_write_paced(_ONETIME_DEMAND_REGISTER, True)
                        self._owns_onetime_demand = previous_demand is False
                elif not self.preserve_system_mode:
                    await self._async_write_paced("system_mode", _HOT_WATER_ONLY_MODE)
            except Exception as err:
                if isinstance(err, _WritePaced):
                    # A local guard positively excludes delivery. Never create
                    # ownership of a value we did not send, even after restart.
                    self.preserve_system_mode = True
                    if not setpoint_sent:
                        self.active = False
                        self.status = "idle"
                        self.last_reason = "start_blocked"
                        await self._async_save()
                        self._notify()
                        cause = err.__cause__
                        if isinstance(cause, HomeAssistantError):
                            raise DhwBoostError(
                                "Boost start is waiting for the register interval",
                                translation_key=cause.translation_key,
                                translation_placeholders=cause.translation_placeholders,
                            ) from cause
                        raise DhwBoostError(
                            "Boost start is waiting for the EEPROM interval",
                            translation_key="write_eeprom_blocked",
                            translation_placeholders=write_error_placeholders(
                                "dhw_setpoint", cause if isinstance(cause, Exception) else err
                            ),
                        ) from err
                self.status = "start_failed"
                self.last_reason = "start_failed"
                await self._async_save()
                try:
                    await self._async_restore_locked("start_failed_rollback")
                except Exception:  # noqa: BLE001
                    raise DhwBoostError(
                        "The boost could not be started and the previous state could not be fully restored yet",
                        translation_key="dhw_boost_start_failed_rollback_incomplete",
                    ) from err
                raise DhwBoostError(
                    "The boost could not be started; the previous state was restored",
                    translation_key="dhw_boost_start_failed_rolled_back",
                ) from err

            self.status = "active"
            self._schedule_timeout()
            await self._async_save()
            self._notify()

    async def async_cancel(self) -> None:
        """Cancel an active boost and restore the exact saved snapshot."""
        if not self._setup_complete:
            await self.async_setup()
        async with self._lock:
            if not self._setup_complete:
                raise DhwBoostError(
                    "Could not read the saved boost state", translation_key="dhw_boost_storage_unavailable"
                )
            if not self.active:
                self.status = "idle"
                self.last_reason = "not_active"
                self._notify()
                return
            await self._async_restore_locked("manual_cancel")

    async def async_shutdown(self) -> None:
        """Restore before platform unload while the Modbus connection is alive."""
        async with self._lock:
            if self.active:
                try:
                    reason = "manual_cancel" if self.last_reason == "manual_cancel" else "integration_unload"
                    await self._async_restore_locked(reason)
                except Exception:
                    _LOGGER.exception(
                        "Could not restore IDM DHW boost state during unload; persisted recovery remains active",
                    )
            self._cancel_timeout()
            if self._evaluation_task is not None:
                self._evaluation_task.cancel()
                self._evaluation_task = None
            if self._unsub_coordinator is not None:
                self._unsub_coordinator()
                self._unsub_coordinator = None
            self._setup_complete = False

    def _subscribe(self) -> None:
        if self._unsub_coordinator is None:
            self._unsub_coordinator = self.coordinator.async_add_listener(self._handle_coordinator_update)

    def _handle_coordinator_update(self) -> None:
        if self._owns_onetime_demand and self._onetime_demand_readback() is False:
            # A later rising edge belongs to a new request.
            self._owns_onetime_demand = False
        if self._notifying or not self.active or self._evaluation_in_progress or self._evaluation_task is not None:
            return
        task = self.coordinator.hass.async_create_task(self._async_evaluate())
        # Home Assistant can finish an eager task before async_create_task
        # returns. Only an evaluation still in flight should block later polls.
        if not task.done():
            self._evaluation_task = task

    async def _async_evaluate(self) -> None:
        if self._evaluation_in_progress:
            return
        self._evaluation_in_progress = True
        try:
            async with self._lock:
                if not self.active:
                    return
                if self.status == "recovery_required":
                    try:
                        await self._async_restore_locked(self.last_reason or "recovery_retry")
                    except Exception:
                        _LOGGER.warning(
                            "IDM DHW boost recovery retry failed; retrying on next update",
                            exc_info=True,
                        )
                    return

                now = _utcnow()
                if self.deadline is not None and now >= self.deadline:
                    try:
                        await self._async_restore_locked("timeout")
                    except DhwBoostError:
                        _LOGGER.warning(
                            "IDM DHW boost timed out and the previous state could not be fully "
                            "restored yet; recovery will retry on the next coordinator update",
                            exc_info=True,
                        )
                    return

                if not self._has_current_poll():
                    return
                data = self.coordinator.data or {}
                unused: frozenset[str] = getattr(self.coordinator, "unused_registers", frozenset())
                raw_temp = data.get("dhw_temp_top") if "dhw_temp_top" not in unused else None
                current_temperature = _finite_number(raw_temp)
                if (
                    _usable_dhw_temperature(current_temperature)
                    and self.target_temperature is not None
                    and current_temperature is not None
                    and current_temperature >= self.target_temperature
                ):
                    try:
                        await self._async_restore_locked("target_reached")
                    except DhwBoostError:
                        _LOGGER.warning(
                            "IDM DHW boost target reached and the previous state could not be fully "
                            "restored yet; recovery will retry on the next coordinator update",
                            exc_info=True,
                        )
                    return

                # Boost owns only these two values until cancel/end. PV/SG and
                # all unrelated registers are deliberately untouched.
                try:
                    if data.get("dhw_setpoint") != self.target_temperature:
                        await self._async_write_paced("dhw_setpoint", self.target_temperature)
                    if not self.preserve_system_mode and data.get("system_mode") != _HOT_WATER_ONLY_MODE:
                        await self._async_write_paced("system_mode", _HOT_WATER_ONLY_MODE)
                except _WritePaced:
                    # Write pacing, not a fault: the controller reports the
                    # previous value for a poll or two after a write, and both
                    # the coordinator cooldown and the API's EEPROM interval
                    # refuse a second write in that window. Treating those as
                    # failures flipped the status and wrote the store on every
                    # single poll, with a warning each time.
                    _LOGGER.debug("IDM DHW boost enforcement is waiting for the write pacing window")
                except Exception:
                    self.status = "enforcement_failed"
                    self.last_reason = "enforcement_failed"
                    await self._async_save()
                    _LOGGER.warning(
                        "Could not re-apply IDM DHW boost priority; retrying on next update",
                        exc_info=True,
                    )
        finally:
            # Notify while the recursion guard is still active. Otherwise the
            # manager would schedule itself again from its own status update.
            self._notify()
            self._evaluation_in_progress = False
            if self._evaluation_task is asyncio.current_task():
                self._evaluation_task = None

    async def _async_timeout(self) -> None:
        if self.deadline is None:
            return
        delay = max(0.0, (self.deadline - _utcnow()).total_seconds())
        await asyncio.sleep(delay)
        if self._evaluation_task is not None and not self._evaluation_task.done():
            # Cancelling the timer during restoration must not cancel the write it is waiting for.
            await asyncio.shield(self._evaluation_task)
        await self._async_evaluate()

    def _schedule_timeout(self) -> None:
        self._cancel_timeout()
        self._timeout_task = self._entry.async_create_background_task(
            self.coordinator.hass, self._async_timeout(), "IDM DHW boost timeout"
        )

    def _cancel_timeout(self) -> None:
        task = self._timeout_task
        if task is not None and task is not asyncio.current_task():
            task.cancel()
        self._timeout_task = None

    def _has_current_poll(self) -> bool:
        # During the quiet Modbus outage window the coordinator serves its last snapshot.
        return self.coordinator.last_update_success and self.coordinator.poll_statistics.consecutive_failures == 0

    def _onetime_demand_readback(self) -> bool | None:
        if not self._has_current_poll() or _ONETIME_DEMAND_REGISTER in self.coordinator.unused_registers:
            return None
        value = (self.coordinator.data or {}).get(_ONETIME_DEMAND_REGISTER)
        return bool(value) if value in (0, 1) else None

    async def _async_restore_locked(self, reason: str) -> None:
        if self.previous_setpoint is None or self.previous_mode is None:
            self.status = "recovery_invalid"
            self.last_reason = "invalid_recovery_state"
            self.active = False
            await self._async_save()
            self._notify()
            raise DhwBoostError(
                "The stored recovery state is incomplete",
                translation_key="dhw_boost_invalid_recovery_state",
            )

        # A failed start (including older persisted snapshots) may never
        # have touched either register. A delayed rollback must still match.
        if self.status == "recovery_required" and self.last_reason in (
            "start_failed_rollback",
            "manual_cancel",
            "target_reached",
            "timeout",
            "integration_unload",
        ):
            if self.last_reason == "start_failed_rollback":
                reason = "start_failed_rollback"
            data = self.coordinator.data or {}
            if not self._has_current_poll() or data.get("dhw_setpoint") is None:
                raise DhwBoostError("Waiting for fresh boost readback", translation_key="dhw_boost_restore_failed")
            if "dhw_setpoint" in self.coordinator.unused_registers or (
                not self.preserve_system_mode
                and (data.get("system_mode") is None or "system_mode" in self.coordinator.unused_registers)
            ):
                raise DhwBoostError("Waiting for valid boost readback", translation_key="dhw_boost_restore_failed")
            if data.get("dhw_setpoint") != self.target_temperature:
                self._setpoint_restored = True
            if data.get("system_mode") != _HOT_WATER_ONLY_MODE:
                self.preserve_system_mode = True

        already_pending = self.status == "recovery_required" and self.last_reason == reason
        self.last_reason = reason
        if not already_pending or self._withdrawal_saved != (reason == "manual_cancel" and self._owns_onetime_demand):
            self.status = "recovery_required"
            await self._async_save()
        register = "dhw_setpoint"
        try:
            if not self._setpoint_restored:
                try:
                    await self._async_write_paced("dhw_setpoint", self.previous_setpoint, restoring=True)
                except _WritePaced:
                    if reason != "manual_cancel" or not self._owns_onetime_demand:
                        raise
                    if not already_pending:
                        _LOGGER.debug("DHW boost waiting for the dhw_setpoint write interval (%s)", reason)
                else:
                    self._setpoint_restored = True
                    _LOGGER.debug("DHW boost wrote the previous setpoint of %s °C (%s)", self.previous_setpoint, reason)
                    if not self.preserve_system_mode or (reason == "manual_cancel" and self._owns_onetime_demand):
                        await self._async_save()
            if reason == "manual_cancel" and self._owns_onetime_demand:
                register = _ONETIME_DEMAND_REGISTER
                demand = self._onetime_demand_readback()
                if demand is None or not self._onetime_demand_available():
                    self._notify()
                    return
                if demand:
                    await self._async_write_paced(register, False, restoring=True)
                    _LOGGER.debug("DHW boost withdrew its one-time hot water demand (%s)", reason)
                self._owns_onetime_demand = False
                await self._async_save()
            if not self._setpoint_restored:
                self._notify()
                return
            if not self.preserve_system_mode:
                register = "system_mode"
                await self._async_write_paced(register, self.previous_mode, restoring=True)
        except _WritePaced as err:
            # Keep the recovery snapshot active. The next coordinator update
            # resumes from the first unfinished write after the cooldown.
            if not already_pending:
                _LOGGER.debug("DHW boost waiting for the %s write interval (%s)", register, reason)
            self._notify()
            if reason != "start_failed_rollback":
                return
            raise DhwBoostError(
                "Restoration is waiting for the register write interval",
                translation_key="dhw_boost_restore_failed",
            ) from err
        except Exception as err:
            self._notify()
            raise DhwBoostError(
                "The previous domestic hot water state could not be fully restored yet",
                translation_key="dhw_boost_restore_failed",
            ) from err

        self._cancel_timeout()
        self._owns_onetime_demand = False
        self.active = False
        self.status = "idle"
        self.last_reason = reason
        await self._async_save()
        self._notify()

    async def _async_write_paced(self, register_name: str, value: Any, *, restoring: bool = False) -> None:
        """Write one owned value, distinguishing a pacing refusal from a failure.

        Raises :class:`_WritePaced` when the write was refused because it
        came too soon after the previous one, so the caller can wait instead of
        reporting a failure the user cannot act on. ``restoring=True`` marks
        the writes that end a boost, so they pass the plant write protection.
        """
        try:
            await self._async_write(register_name, value, restoring=restoring)
        except HomeAssistantError as err:
            if getattr(err, "translation_key", None) in _PACING_TRANSLATION_KEYS:
                raise _WritePaced from err
            raise
        except Exception as err:
            if classify_write_error(err) == "write_eeprom_blocked":
                raise _WritePaced from err
            raise

    async def _async_write(self, register_name: str, value: Any, *, restoring: bool = False) -> None:
        register = self.coordinator.get_register(register_name)
        if register is None or not register.writable:
            raise DhwBoostError(
                f"Register {register_name} is not writable",
                translation_key="dhw_boost_register_not_writable",
                translation_placeholders={"register": register_name},
            )
        await self.coordinator.async_write_register(register, value, restoring=restoring)

    async def _async_save(self) -> None:
        withdraw = self._owns_onetime_demand and self.last_reason == "manual_cancel"
        await self._store.async_save(
            {
                "active": self.active,
                "status": self.status,
                "target_temperature": self.target_temperature,
                "timeout_minutes": self.timeout_minutes,
                "started_at": self._iso(self.started_at),
                "deadline": self._iso(self.deadline),
                "previous_mode": self.previous_mode,
                "previous_setpoint": self.previous_setpoint,
                "setpoint_restored": self._setpoint_restored,
                "last_reason": self.last_reason,
                "preserve_system_mode": self.preserve_system_mode,
                "uses_onetime_demand": self.uses_onetime_demand,
                "withdraw_onetime_demand": withdraw,
            }
        )
        self._withdrawal_saved = withdraw

    def _notify(self) -> None:
        self._notifying = True
        try:
            self.coordinator.async_update_listeners()
        finally:
            self._notifying = False

    @staticmethod
    def _iso(value: datetime | None) -> str | None:
        return value.isoformat() if value is not None else None

    @staticmethod
    def _safe_int(value: Any) -> int | None:
        if isinstance(value, bool):
            return None
        try:
            return int(value)
        except (TypeError, ValueError, OverflowError):
            return None

    def _validated_target(self, value: Any) -> int:
        target = self._safe_int(value)
        register = self.coordinator.get_register("dhw_setpoint")
        if target is None or register is None:
            raise DhwBoostError(
                "Invalid domestic hot water target temperature",
                translation_key="dhw_boost_invalid_target",
            )
        minimum = max(
            _MIN_TARGET,
            int(register.min_val) if register.min_val is not None else _MIN_TARGET,
        )
        maximum = min(
            _MAX_TARGET,
            int(register.max_val) if register.max_val is not None else _MAX_TARGET,
        )
        if not minimum <= target <= maximum:
            raise DhwBoostError(
                f"Warmwasser-Zieltemperatur muss zwischen {minimum} und {maximum} °C liegen",
                translation_key="dhw_boost_target_out_of_range",
                translation_placeholders={"minimum": str(minimum), "maximum": str(maximum)},
            )
        return target

    @staticmethod
    def _validated_timeout(value: Any) -> int:
        timeout = DhwBoostManager._safe_int(value)
        if timeout is None or not _MIN_TIMEOUT <= timeout <= _MAX_TIMEOUT:
            raise DhwBoostError(
                f"The boost runtime must be between {_MIN_TIMEOUT} and {_MAX_TIMEOUT} minutes",
                translation_key="dhw_boost_timeout_out_of_range",
                translation_placeholders={"minimum": str(_MIN_TIMEOUT), "maximum": str(_MAX_TIMEOUT)},
            )
        return timeout

    @property
    def state_attributes(self) -> dict[str, Any]:
        data = self.coordinator.data or {}
        current_temperature = _finite_number(data.get("dhw_temp_top"))
        return {
            "active": self.active,
            "status": self.status,
            "target_temperature": self.target_temperature,
            "current_temperature": current_temperature,
            "timeout_minutes": self.timeout_minutes,
            "started_at": self.started_at,
            "deadline": self.deadline,
            "last_reason": self.last_reason,
            "uses_onetime_demand": self.uses_onetime_demand,
            "priority": (
                "dhw_setpoint_and_onetime_demand_until_end_or_cancel"
                if self.uses_onetime_demand
                else (
                    "dhw_setpoint_only_until_end_or_cancel"
                    if self.preserve_system_mode
                    else "dhw_setpoint_and_hot_water_only_until_end_or_cancel"
                )
            ),
        }


async def async_get_dhw_boost_manager(
    coordinator: IdmCoordinator,
) -> DhwBoostManager:
    """Return one configured manager per coordinator."""
    existing = coordinator.dhw_boost_manager
    if isinstance(existing, DhwBoostManager):
        await existing.async_setup()
        return existing
    manager = DhwBoostManager(coordinator)
    coordinator.attach_dhw_boost_manager(manager)
    await manager.async_setup()
    return manager
