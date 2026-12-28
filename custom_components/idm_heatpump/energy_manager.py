"""Optional local energy manager for safe IDM domestic hot-water charging."""

from __future__ import annotations

import asyncio
import logging
import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, cast

from homeassistant.const import ATTR_UNIT_OF_MEASUREMENT, PERCENTAGE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DOMAIN, SystemMode
from .dhw_boost import (
    DhwBoostError,
    _finite_number,
    _parse_datetime,
    _usable_dhw_temperature,
    async_get_dhw_boost_manager,
)

_LOGGER = logging.getLogger(__name__)
_POWER_UNITS = frozenset({"W", "kW", "MW"})
_REHEAT_HYSTERESIS_C = 5.0


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _spawn_background_task(hass: HomeAssistant, coro: Any, *, name: str) -> asyncio.Task[None]:
    """Create a loop task Home Assistant's startup does not wait for.

    The ``type()`` lookup keeps MagicMock-based unit tests on the real
    ``asyncio.create_task`` fallback (same pattern as
    ``_create_entry_background_task`` in ``__init__.py``).
    """
    background = getattr(type(hass), "async_create_background_task", None)
    if callable(background):
        return cast("asyncio.Task[None]", background(hass, coro, name=name))
    create_task = getattr(hass, "async_create_task", None)
    if callable(create_task):
        return cast("asyncio.Task[None]", create_task(coro))
    return asyncio.create_task(coro)


@dataclass(frozen=True)
class EnergyManagerConfig:
    """Configuration for the conservative first energy-manager strategy."""

    sources: dict[str, str]
    minimum_surplus_kw: float = 1.0
    minimum_battery_soc: float = 20.0
    target_temperature: int = 55
    timeout_minutes: int = 90
    cooldown_minutes: int = 60


def _unit(state: Any) -> str | None:
    attributes = getattr(state, "attributes", None)
    if not isinstance(attributes, Mapping):
        return None
    unit = attributes.get(ATTR_UNIT_OF_MEASUREMENT)
    return unit if isinstance(unit, str) else None


def _number(state: Any) -> float | None:
    if state is None or getattr(state, "state", None) in {"unknown", "unavailable", "none"}:
        return None
    try:
        value = float(state.state)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def _power_kw(state: Any) -> float | None:
    value = _number(state)
    unit = _unit(state)
    if value is None or unit not in _POWER_UNITS:
        return None
    if unit == "W":
        return value / 1000.0
    if unit == "MW":
        return value * 1000.0
    return value


def _soc(state: Any) -> float | None:
    value = _number(state)
    unit = _unit(state)
    if value is None or unit not in (None, PERCENTAGE) or value == -1:
        return None
    return value if 0.0 <= value <= 100.0 else None


class EnergyManager:
    """Use surplus energy for DHW without changing normal heating operation.

    The manager is deliberately fail-closed: missing or invalid inputs result
    in no write. It never writes PV registers and it never competes with the
    existing external-power forwarder. Its only automatic device action is the
    existing transactional DHW boost manager.
    """

    def __init__(self, hass: HomeAssistant, coordinator: Any, config: EnergyManagerConfig) -> None:
        self._hass = hass
        self._coordinator = coordinator
        self._config = config
        self._store: Store[dict[str, Any]] = Store(
            hass, 1, f"{DOMAIN}.energy_manager.{coordinator.config_entry.entry_id}"
        )
        self._loaded = False
        self._waiting_for_end = False
        self._blocked_until: datetime | None = None
        self._lock = asyncio.Lock()
        self._release_demand: Callable[[], None] | None = None
        self._task: asyncio.Task[None] | None = None

    def start(self) -> asyncio.Task[None]:
        """Start the periodic evaluation loop as a background task.

        A foreground ``hass.async_create_task`` loop never finishes, so Home
        Assistant's startup wrap-up waits on it and logs a bootstrap timeout
        (#493 reporter log). Background tasks are exempt from that wait.
        """
        if self._task is None or self._task.done():
            if self._release_demand is None:
                self._release_demand = self._coordinator.register_required_registers(
                    "energy_manager", {"dhw_temp_top", "dhw_setpoint", "system_mode"}
                )
            self._task = _spawn_background_task(
                self._hass, self._run(), name=f"{DOMAIN}_energy_manager_{self._coordinator.config_entry.entry_id}"
            )
        return self._task

    async def async_stop(self) -> None:
        """Stop the manager without cancelling an active DHW boost."""
        if self._release_demand is not None:
            self._release_demand()
            self._release_demand = None
        # Hold the evaluation lock while cancelling so an evaluation that is
        # already starting its boost finishes its writes first: cancelling a
        # task mid-write aborts the Modbus transaction in flight (#493 race
        # class).
        async with self._lock:
            if self._task is None:
                return
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    def _surplus_kw(self) -> float | None:
        surplus_entity = self._config.sources.get("pv_surplus")
        if surplus_entity:
            # A configured net-surplus source is authoritative, including failure.
            return self._power_kw(surplus_entity)
        production = self._power_kw(self._config.sources.get("pv_production"))
        consumption = self._power_kw(self._config.sources.get("house_consumption"))
        if production is None or consumption is None or production < 0 or consumption < 0:
            return None
        return production - consumption

    def _power_kw(self, entity_id: str | None) -> float | None:
        return _power_kw(self._hass.states.get(entity_id)) if entity_id else None

    def _ready(self) -> bool:
        surplus = self._surplus_kw()
        if surplus is None or surplus < self._config.minimum_surplus_kw:
            return False
        soc_entity = self._config.sources.get("battery_soc")
        if soc_entity:
            soc = _soc(self._hass.states.get(soc_entity))
            if soc is None or soc < self._config.minimum_battery_soc:
                return False
        return True

    async def async_evaluate_once(self) -> bool:
        """Evaluate once; return whether a boost was started."""
        async with self._lock:
            return await self._async_evaluate_locked()

    async def _async_save(self) -> None:
        await self._store.async_save(
            {
                "waiting_for_end": self._waiting_for_end,
                "blocked_until": self._blocked_until.isoformat() if self._blocked_until else None,
            }
        )

    async def _async_evaluate_locked(self) -> bool:
        if not self._loaded:
            stored = await self._store.async_load()
            if isinstance(stored, dict):
                self._waiting_for_end = stored.get("waiting_for_end") is True
                self._blocked_until = _parse_datetime(stored.get("blocked_until"))
            self._loaded = True
        manager = await async_get_dhw_boost_manager(self._coordinator)
        if manager.active:
            return False
        now = _utcnow()
        if self._waiting_for_end:
            # Observe completion even without sun. A reload conservatively starts
            # a full cooldown after recovery, rather than forgetting the boost.
            self._blocked_until = now + timedelta(minutes=self._config.cooldown_minutes)
            await self._store.async_save(
                {
                    "waiting_for_end": False,
                    "blocked_until": self._blocked_until.isoformat(),
                }
            )
            self._waiting_for_end = False
        if self._blocked_until is not None and now < self._blocked_until:
            return False
        if (
            not self._ready()
            or not self._coordinator.last_update_success
            or self._coordinator.poll_statistics.consecutive_failures
        ):
            return False
        data = self._coordinator.data or {}
        unused: frozenset[str] = getattr(self._coordinator, "unused_registers", frozenset())
        if "dhw_temp_top" in unused or "system_mode" in unused:
            return False
        temperature = _finite_number(data.get("dhw_temp_top"))
        if (
            temperature is None
            or not _usable_dhw_temperature(temperature)
            or temperature > self._config.target_temperature - _REHEAT_HYSTERESIS_C
        ):
            return False
        if data.get("system_mode") not in (SystemMode.AUTOMATIC, SystemMode.HOT_WATER_ONLY):
            return False
        # Persist the reservation before any device write. Storage failures and
        # interrupted/failed starts cannot erase the automatic anti-cycle guard.
        self._waiting_for_end = True
        await self._async_save()
        try:
            await manager.async_start(
                target_temperature=self._config.target_temperature,
                timeout_minutes=self._config.timeout_minutes,
                preserve_system_mode=True,
            )
        except DhwBoostError as err:
            if err.translation_key in ("write_cooldown_active", "write_eeprom_blocked") and not manager.active:
                # The first command never left the client. Re-evaluate the
                # live surplus next cycle instead of charging a full boost.
                self._waiting_for_end = False
                await self._async_save()
                return False
            _LOGGER.warning("IDM energy manager could not start DHW boost: %s", err)
            # Keep the persisted reservation. The next idle evaluation starts the cooldown.
            return False
        if not manager.active:
            return False
        _LOGGER.info("IDM energy manager started DHW boost using %.2f kW surplus", self._surplus_kw() or 0.0)
        return True

    async def _run(self) -> None:
        while True:
            try:
                await self.async_evaluate_once()
            except Exception:
                _LOGGER.warning("IDM energy manager evaluation failed", exc_info=True)
            await asyncio.sleep(30)
