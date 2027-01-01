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
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Final

from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.storage import Store

from .const import DEFAULT_MAINTENANCE_INTERVAL_HOURS, DOMAIN, ISSUE_MAINTENANCE_DUE

_LOGGER = logging.getLogger(__name__)

_STORAGE_VERSION: Final = 1
#: Run-hour counters in the order they are preferred: the compressor's stage-1
#: runtime of the Navigator web interface, then the heat-source pump's
#: operating hours, which every Navigator family exposes over Modbus.
COUNTER_KEYS: Final[tuple[str, ...]] = ("web_runtime_stage_1_hours", "heat_source_pump_operating_hours")
#: Upper bound of the interval option.
MAX_INTERVAL_HOURS: Final = 50000.0


@dataclass(frozen=True)
class MaintenanceStatus:
    """Hours until the next service, and what the figure is based on."""

    counter_key: str | None
    current_hours: float | None
    baseline_hours: float
    interval_hours: float
    #: ``current - baseline``, None without a counter reading.
    hours_since_baseline: float | None
    #: ``interval - hours_since_baseline``, None without a counter reading.
    hours_remaining: float | None
    due: bool
    last_reset: str | None


def interval_hours_from_options(options: Any) -> float:
    """The clamped interval from the entry options; 0 switches the reminder off."""
    if not isinstance(options, dict):
        return float(DEFAULT_MAINTENANCE_INTERVAL_HOURS)
    raw = options.get("maintenance_interval_hours", DEFAULT_MAINTENANCE_INTERVAL_HOURS)
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return float(DEFAULT_MAINTENANCE_INTERVAL_HOURS)
    if isinstance(raw, bool) or not math.isfinite(value) or value < 0:
        return float(DEFAULT_MAINTENANCE_INTERVAL_HOURS)
    return min(value, MAX_INTERVAL_HOURS)


def counter_reading(data: Any, unused: Any = ()) -> tuple[str | None, float | None]:
    """The first available run-hour counter with its reading.

    A counter counts when it is part of the snapshot, not marked unused and
    a finite non-negative number.
    """
    unused = frozenset(unused) if unused else frozenset()
    for key in COUNTER_KEYS:
        if not isinstance(data, dict) or key not in data or key in unused:
            continue
        raw: Any = data.get(key)
        try:
            value = float(raw)
        except (TypeError, ValueError):
            continue
        if isinstance(raw, bool) or not math.isfinite(value) or value < 0:
            continue
        return key, value
    return None, None


def maintenance_status(data: Any, stored: dict[str, Any], interval_hours: float, unused: Any = ()) -> MaintenanceStatus:
    """Evaluate the interval against the stored baseline.

    A counter that went backwards (a replaced controller, a reset) restarts
    the interval from the new reading: the baseline follows the counter.
    """
    counter_key, current = counter_reading(data, unused)
    baseline = stored.get("baseline_hours")
    baseline = float(baseline) if isinstance(baseline, (int, float)) and not isinstance(baseline, bool) else 0.0
    last_reset = stored.get("last_reset")
    if current is not None and current < baseline:
        baseline, last_reset = current, None
    hours_since = None if current is None else round(current - baseline, 2)
    remaining = None if hours_since is None else round(interval_hours - hours_since, 2)
    return MaintenanceStatus(
        counter_key=counter_key,
        current_hours=current,
        baseline_hours=baseline,
        interval_hours=interval_hours,
        hours_since_baseline=hours_since,
        hours_remaining=remaining,
        due=remaining is not None and remaining <= 0,
        last_reset=last_reset if isinstance(last_reset, str) else None,
    )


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
        _key, current = counter_reading(data, unused)
        self.stored = {"baseline_hours": current or 0.0, "last_reset": datetime.now(UTC).isoformat()}
        await self._store.async_save({"version": _STORAGE_VERSION, **self.stored})
        return self.observe(data, interval_hours, unused)

    def observe(self, data: Any, interval_hours: float, unused: Any = ()) -> MaintenanceStatus:
        """Evaluate the interval and create or delete the repair issue."""
        self.status = maintenance_status(data, self.stored, interval_hours, unused)
        issue_id = f"{ISSUE_MAINTENANCE_DUE}_{self._entry_id}"
        registry = ir.async_get(self.hass)
        if not (self.status.due and interval_hours > 0):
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
    status = await tracker.async_reset(
        coordinator.data, interval_hours_from_options(options), getattr(coordinator, "unused_registers", ())
    )
    return {
        "counter": status.counter_key,
        "baseline_hours": status.baseline_hours,
        "interval_hours": status.interval_hours,
        "last_reset": tracker.stored.get("last_reset"),
        "write_actions": False,
    }
