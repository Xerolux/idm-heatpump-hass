"""Maintenance interval on the controller's own run-hour counters.

The owner sets an interval in operating hours; the integration remembers
the counter reading the interval started from and reports the hours left,
a repair issue when they run out, and one local action that starts the
interval again after the service. Nothing here writes to the plant: the
counters are the controller's, the baseline stays in Home Assistant.
"""

from __future__ import annotations

import logging
import math
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Final

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.storage import Store

from .const import (
    CONF_WEB_SCAN_INTERVAL,
    DEFAULT_MAINTENANCE_INTERVAL_HOURS,
    DEFAULT_WEB_SCAN_INTERVAL,
    DOMAIN,
    ISSUE_MAINTENANCE_DUE,
)

_LOGGER = logging.getLogger(__name__)

_STORAGE_VERSION: Final = 1
#: Run-hour counters in the order they are preferred: the compressor's stage-1
#: runtime of the Navigator web interface, then the heat-source pump's
#: operating hours, which every Navigator family exposes over Modbus.
WEB_COUNTER: Final = "web_runtime_stage_1_hours"
MODBUS_COUNTER: Final = "heat_source_pump_operating_hours"
COUNTER_KEYS: Final[tuple[str, ...]] = (WEB_COUNTER, MODBUS_COUNTER)
#: Upper bound of the interval option.
MAX_INTERVAL_HOURS: Final = 50000.0


@dataclass(frozen=True)
class MaintenanceStatus:
    """Hours until the next service, and what the figure is based on."""

    counter_key: str | None
    current_hours: float | None
    baseline_hours: float | None
    interval_hours: float
    #: ``current - baseline``, None without a counter reading.
    hours_since_baseline: float | None
    #: ``interval - hours_since_baseline``, None without a counter reading.
    hours_remaining: float | None
    due: bool | None
    last_reset: str | None
    baseline_state: str


def interval_hours_from_options(options: Any) -> float:
    """The clamped interval from the entry options; 0 switches the reminder off."""
    if not isinstance(options, Mapping):
        return float(DEFAULT_MAINTENANCE_INTERVAL_HOURS)
    raw = options.get("maintenance_interval_hours", DEFAULT_MAINTENANCE_INTERVAL_HOURS)
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return float(DEFAULT_MAINTENANCE_INTERVAL_HOURS)
    if isinstance(raw, bool) or not math.isfinite(value) or value < 0:
        return float(DEFAULT_MAINTENANCE_INTERVAL_HOURS)
    return min(value, MAX_INTERVAL_HOURS)


def _hours(raw: Any) -> float | None:
    try:
        value = float(raw)
    except (TypeError, ValueError, OverflowError):
        return None
    return None if isinstance(raw, bool) or not math.isfinite(value) or value < 0 else value


def counter_reading(data: Any, unused: Any = (), *, source: str | None = None) -> tuple[str | None, float | None]:
    """The first available counter, or only the explicitly bound source."""
    unused = frozenset(unused) if unused else frozenset()
    for key in COUNTER_KEYS:
        if source is not None and key != source:
            continue
        if not isinstance(data, Mapping) or key in unused or key not in data:
            continue
        if (value := _hours(data.get(key))) is not None:
            return key, value
    return None, None


def _fresh(timestamp: Any, interval: float, now: datetime) -> bool:
    """A successful source observation must be recent in its own cadence."""
    if not isinstance(timestamp, datetime) or timestamp.tzinfo is None:
        return False
    return 0 <= (now - timestamp).total_seconds() <= max(30.0, 2 * interval)


def maintenance_counter_snapshot(
    coordinator: Any, fresh_modbus_data: Mapping[str, Any] | None = None
) -> dict[str, float]:
    """Collect confirmed, independently fresh runtime readings, without new I/O.

    The Navigator web key is unprefixed in the supplement; the prefixed key
    below identifies the distinct counter in the maintenance reference only.
    Modbus runtime is read-only, and a cached reading is never accepted after
    a failed or stale Modbus poll.
    """
    now = datetime.now(UTC)
    values: dict[str, float] = {}
    entry_options = getattr(getattr(coordinator, "config_entry", None), "options", {})
    interval = _hours(entry_options.get(CONF_WEB_SCAN_INTERVAL)) if isinstance(entry_options, Mapping) else None
    if getattr(coordinator, "web_alive", None) is True and _fresh(
        getattr(coordinator, "web_last_success", None), interval or DEFAULT_WEB_SCAN_INTERVAL, now
    ):
        sensor_values = getattr(getattr(coordinator, "web_supplement", None), "sensor_values", {})
        if isinstance(sensor_values, Mapping):
            value = _hours(getattr(sensor_values.get("runtime_stage_1_hours"), "native_value", None))
            if value is not None:
                values[WEB_COUNTER] = value

    poll_interval = getattr(coordinator, "update_interval", None)
    if isinstance(poll_interval, timedelta):
        poll = getattr(coordinator, "poll_statistics", None)
        current_poll = fresh_modbus_data is not None or (
            getattr(coordinator, "last_update_success", False) is True
            and getattr(poll, "consecutive_failures", None) == 0
            and _fresh(getattr(poll, "last_success", None), poll_interval.total_seconds(), now)
        )
        if current_poll:
            data = fresh_modbus_data if fresh_modbus_data is not None else getattr(coordinator, "data", None)
            _, reading = counter_reading(data, getattr(coordinator, "unused_registers", ()), source=MODBUS_COUNTER)
            if reading is not None:
                values[MODBUS_COUNTER] = reading
    return values


def maintenance_status(data: Any, stored: dict[str, Any], interval_hours: float, unused: Any = ()) -> MaintenanceStatus:
    """Compute only against an explicit baseline from the same counter.

    No service date is inferred from lifetime hours, an unlabelled baseline,
    a different counter, or a counter that went backwards.
    """
    source = stored.get("counter_key")
    baseline = _hours(stored.get("baseline_hours"))
    bound = isinstance(source, str) and source in COUNTER_KEYS and baseline is not None
    counter_key, current = counter_reading(data, unused, source=source if bound else None)
    if bound:
        counter_key = source
    else:
        baseline = None
    hours_since = remaining = None
    if interval_hours <= 0:
        state = "disabled"
    elif baseline is None:
        state = "baseline_required"
    elif current is None:
        state = "counter_unavailable"
    elif current < baseline:
        state = "counter_rollback"
    else:
        state = "ready"
        hours_since = round(current - baseline, 2)
        remaining = round(interval_hours - hours_since, 2)
    last_reset = stored.get("last_reset") if bound else None
    return MaintenanceStatus(
        counter_key=counter_key,
        current_hours=current,
        baseline_hours=baseline,
        interval_hours=interval_hours,
        hours_since_baseline=hours_since,
        hours_remaining=remaining,
        due=None if remaining is None else remaining <= 0,
        last_reset=last_reset if isinstance(last_reset, str) else None,
        baseline_state=state,
    )


async def async_remove_maintenance(hass: HomeAssistant, entry_id: str) -> None:
    """Remove only this entry's maintenance reference on explicit removal."""
    store: Store[dict[str, Any]] = Store(hass, _STORAGE_VERSION, f"{DOMAIN}.maintenance.{entry_id}")
    await store.async_remove()


class MaintenanceTracker:
    """The stored baseline of one config entry and the reminder built on it."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self._store: Store[dict[str, Any]] = Store(hass, _STORAGE_VERSION, f"{DOMAIN}.maintenance.{entry_id}")
        self._entry_id = entry_id
        self.hass = hass
        self.stored: dict[str, Any] = {}
        self.status: MaintenanceStatus | None = None

    async def async_load(self) -> None:
        """Load the stored baseline; an unreadable store starts with no baseline."""
        try:
            stored = await self._store.async_load()
        except Exception:
            _LOGGER.warning("Could not load the IDM maintenance interval", exc_info=True)
            return
        if isinstance(stored, dict):
            self.stored = dict(stored)

    async def async_reset(self, data: Any, interval_hours: float, unused: Any = ()) -> MaintenanceStatus:
        """Start the interval again from the current counter reading."""
        key, current = counter_reading(data, unused)
        if key is None or current is None or interval_hours <= 0:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="maintenance_reading_unavailable")
        stored = {"counter_key": key, "baseline_hours": current, "last_reset": datetime.now(UTC).isoformat()}
        await self._store.async_save({"version": _STORAGE_VERSION, **stored})
        self.stored = stored
        return self.observe(data, interval_hours, unused)

    def observe(self, data: Any, interval_hours: float, unused: Any = ()) -> MaintenanceStatus:
        """Evaluate the interval and create or delete the repair issue."""
        self.status = maintenance_status(data, self.stored, interval_hours, unused)
        issue_id = f"{ISSUE_MAINTENANCE_DUE}_{self._entry_id}"
        registry = ir.async_get(self.hass)
        if interval_hours > 0 and self.status.due is None:
            # Missing/changed counters are not evidence that maintenance took place.
            return self.status
        if interval_hours <= 0 or self.status.due is False:
            if registry.async_get_issue(DOMAIN, issue_id) is not None:
                ir.async_delete_issue(self.hass, DOMAIN, issue_id)
            return self.status
        if registry.async_get_issue(DOMAIN, issue_id) is None:
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                issue_id,
                config_entry_id=self._entry_id,
                is_fixable=True,
                severity=ir.IssueSeverity.WARNING,
                translation_key=ISSUE_MAINTENANCE_DUE,
                translation_placeholders={
                    "interval": f"{interval_hours:g}",
                    "counter": self.status.counter_key or "",
                    "since": str(self.status.hours_since_baseline),
                },
                data={"entry_id": self._entry_id},
            )
        return self.status


async def reset_maintenance(coordinator: Any) -> dict[str, Any]:
    """The shared local action of the service and the fix flow: start the interval again."""
    tracker = getattr(coordinator, "maintenance", None)
    if not isinstance(tracker, MaintenanceTracker):
        raise TypeError("The entry carries no maintenance interval")
    options = getattr(getattr(coordinator, "config_entry", None), "options", None)
    status = await tracker.async_reset(maintenance_counter_snapshot(coordinator), interval_hours_from_options(options))
    return {
        "counter": status.counter_key,
        "baseline_hours": status.baseline_hours,
        "interval_hours": status.interval_hours,
        "last_reset": tracker.stored.get("last_reset"),
        "write_actions": False,
    }
