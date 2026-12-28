"""Entry-local, latest-value retries for deliberate control changes only."""

from __future__ import annotations

import asyncio
import logging
import math
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any

from idm_heatpump import RegisterDef

from .error_messages import WRITE_RETRY_MARGIN, retry_delay_from_write_error

if TYPE_CHECKING:
    from .coordinator import IdmCoordinator

_LOGGER = logging.getLogger(__name__)
_ZONE_CONTROL = re.compile(r"zm[0-9]+_room[0-9]+_(mode|setpoint)")


@dataclass(frozen=True)
class AcceptedWrite:
    """A write the integration delivered: its value and the register content before it."""

    value: Any
    before: Any


@dataclass
class PendingWrite:
    register: RegisterDef
    value: Any
    original: Any
    retry_at: datetime
    task: asyncio.Task[None] | None = None
    precondition: Callable[[], None] | None = None
    #: The content before our last write. The controller echoes it for a poll
    #: or two, so seeing it is not a change made elsewhere.
    echo: Any = None

    def accepted_readings(self) -> tuple[Any, ...]:
        """The readings that leave the selection in place."""
        return (self.original,) if self.echo is None else (self.original, self.echo)


class ManualWrites:
    """Serialize writes with batch preflight. Never sleep while holding the lock."""

    def __init__(self, coordinator: IdmCoordinator) -> None:
        self.coordinator = coordinator
        self.lock = asyncio.Lock()
        self.pending: dict[int, PendingWrite] = {}
        self.closed = False
        self._sending: asyncio.Task[None] | None = None

    def discard(self, address: int) -> None:
        item = self.pending.pop(address, None)
        if item and item.task and item.task is not asyncio.current_task():
            item.task.cancel()

    def observe(self, data: dict[str, Any]) -> None:
        """A new controller reading supersedes an unsent selection."""
        for address, item in tuple(self.pending.items()):
            # Never cancel a transmission already in flight.
            if self.lock.locked() and item.task is not None and item.task is self._sending:
                continue
            if (
                data.get(item.register.name) not in item.accepted_readings()
                or item.register.name in self.coordinator.unused_registers
            ):
                self.discard(address)

    def close(self) -> None:
        self.closed = True
        for address in tuple(self.pending):
            self.discard(address)

    def diagnostics(self) -> dict[str, Any]:
        return {
            item.register.name: {"value": item.value, "retry_at": item.retry_at.isoformat()}
            for item in self.pending.values()
        }

    async def submit(self, reg: RegisterDef, value: Any, *, precondition: Callable[[], None] | None = None) -> None:
        c = self.coordinator
        async with self.lock:
            # A profile-dependent control must still address the intended
            # register after waiting for another manual write to finish.
            if precondition is not None:
                precondition()
            original = (c.data or {}).get(reg.name)
            # After a write of ours the controller echoes the previous value
            # for a poll or two, so the snapshot may show that echo although
            # the register holds what we wrote. The echo is only trusted while
            # the snapshot shows our value or the one before it; any other
            # reading is a change made elsewhere and stays the baseline.
            written = c.last_written.get(reg.address)
            baseline, echo = original, None
            if (
                written is not None
                and isinstance(written.value, float | int)
                and not isinstance(written.value, bool)
                and original in (written.value, written.before)
                and written.value != written.before
            ):
                baseline, echo = written.value, written.before
            if reg.address in self.pending:
                self.discard(reg.address)
                c.async_update_listeners()
                if baseline == value:
                    return
            try:
                await c._async_write_checked(reg, value)
            except Exception as err:
                delay = retry_delay_from_write_error(err)
                if (
                    delay is None
                    or self.closed
                    or not isinstance(original, (float, int))
                    or not math.isfinite(original)
                    or reg.write_only
                    or c.poll_statistics.consecutive_failures
                    or reg.name in c.unused_registers
                    or not c.last_update_success
                    or c.write_protection
                    or not reg.writable
                    or not (reg.eeprom_sensitive or _ZONE_CONTROL.fullmatch(reg.name))
                    or not isinstance(value, (float, int))
                    or not math.isfinite(value)
                    or (reg.min_val is not None and value < reg.min_val)
                    or (reg.max_val is not None and value > reg.max_val)
                ):
                    raise
                # The register already contains this value. A duplicate
                # service call during the guard must not spend an EEPROM cycle.
                if baseline == value:
                    return
                entry = c.config_entry
                assert entry is not None
                item = PendingWrite(
                    reg,
                    value,
                    baseline,
                    datetime.now(UTC) + timedelta(seconds=delay + WRITE_RETRY_MARGIN),
                    precondition=precondition,
                    echo=echo,
                )
                self.pending[reg.address] = item
                item.task = entry.async_create_background_task(c.hass, self._retry(item, delay), f"Retry {reg.name}")
                c.async_update_listeners()

    async def _retry(self, item: PendingWrite, delay: float) -> None:
        c = self.coordinator
        reg = item.register
        try:
            # General cooldown can expire before the separate EEPROM guard.
            for attempt in range(2):
                await asyncio.sleep(delay + WRITE_RETRY_MARGIN)
                async with self.lock:
                    if (
                        self.pending.get(reg.address) is not item
                        or self.closed
                        or c.write_protection
                        or not c.last_update_success
                        or c.poll_statistics.consecutive_failures
                        or reg.name in c.unused_registers
                        or (c.data or {}).get(reg.name) not in item.accepted_readings()
                    ):
                        return
                    # Polls can be slower than the guard. Re-read just this
                    # register before committing a delayed user selection.
                    try:
                        actual = await c.client.read_register(reg)
                    except Exception:
                        _LOGGER.warning("Deferred write to %s cancelled: readback failed", reg.name, exc_info=True)
                        break
                    if (
                        isinstance(actual, (float, int))
                        and item.echo is not None
                        and math.isclose(actual, item.echo, abs_tol=0.0001)
                        and not math.isclose(actual, item.original, abs_tol=0.0001)
                    ):
                        _LOGGER.warning(
                            "Deferred write to %s cancelled: the controller still reports the value "
                            "before our last write instead of %s",
                            reg.name,
                            item.original,
                        )
                        break
                    if not isinstance(actual, (float, int)) or not math.isclose(actual, item.original, abs_tol=0.0001):
                        break
                    try:
                        if item.precondition is not None:
                            item.precondition()
                        self._sending = item.task
                        await c._async_write_checked(reg, item.value)
                    except Exception as err:  # noqa: BLE001 - report background failures and refresh
                        remaining = retry_delay_from_write_error(err)
                        if remaining is not None and not attempt:
                            delay = remaining
                            item.retry_at = datetime.now(UTC) + timedelta(seconds=delay + WRITE_RETRY_MARGIN)
                            c.async_update_listeners()
                            continue
                        _LOGGER.warning("Deferred write to %s failed: %s", reg.name, err)
                        break
                    finally:
                        self._sending = None
                    return
        finally:
            if self.pending.get(reg.address) is item:
                self.discard(reg.address)
                c.async_update_listeners()
        await c.async_request_refresh()


def displayed_value(coordinator: IdmCoordinator, reg: RegisterDef) -> Any:
    """Only controls display provisional values. Automation inputs stay confirmed."""
    queue = getattr(coordinator, "manual_writes", None)
    if isinstance(queue, ManualWrites) and (item := queue.pending.get(reg.address)) and item.register.name == reg.name:
        return item.value
    return (coordinator.data or {}).get(reg.name)


async def async_manual_write(
    coordinator: IdmCoordinator, reg: RegisterDef, value: Any, *, precondition: Callable[[], None] | None = None
) -> None:
    queue = getattr(coordinator, "manual_writes", None)
    if isinstance(queue, ManualWrites):
        await queue.submit(reg, value, precondition=precondition)
    else:
        if precondition is not None:
            precondition()
        await coordinator.async_write_register(reg, value)
