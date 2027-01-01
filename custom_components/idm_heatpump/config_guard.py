"""Reference snapshot of the plant's setpoints; reports every later deviation.

A saved snapshot holds the current value of every writable register the
plant exposes (apart from the inputs the integration forwards itself). Each
later poll compares the live values against it, and any deviation is
reported through a repair issue and the ``config_drift`` sensor until the
current values are accepted as the new reference. Nothing here writes to the
plant; the snapshot stays in Home Assistant's storage.
"""

from __future__ import annotations

import logging
import math
import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Final

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.storage import Store

from .adapter_glt import is_glt_measurement
from .const import (
    CONF_COMFORT_SCHEDULE,
    CONF_COMFORT_SCHEDULE_CIRCUIT,
    CONF_COMFORT_SCHEDULE_EXCLUSIVE,
    CONF_COMFORT_WINDOWS,
    CONF_FEATURE_PROFILE,
    CONF_HEATING_CIRCUITS,
    CONF_WRITE_PROTECTION,
    DEFAULT_COMFORT_SCHEDULE_CIRCUIT,
    DEFAULT_FEATURE_PROFILE,
    DOMAIN,
    FEATURE_PROFILE_SMART,
    ISSUE_CONFIG_DRIFT,
)

_LOGGER = logging.getLogger(__name__)

_STORAGE_VERSION: Final = 1
#: Two float values closer than this are the same setpoint (sensor and wire noise).
_FLOAT_TOLERANCE: Final = 0.05
#: Deviations named in the repair issue.
_ISSUE_SAMPLE_SIZE: Final = 3
#: Registers the integration copies HA sensors into; they change with the
#: sensors, not with the plant's settings.
FORWARDED_KEYS: Final[frozenset[str]] = frozenset({"ext_humidity", "glt_heat_storage_temp", "glt_cold_storage_temp"})
_FORWARDED_KEY_RE: Final = re.compile(r"^hc_[a-g]_ext_room_temp$")


async def async_remove_config_guard(hass: HomeAssistant, entry_id: str) -> None:
    """Remove only the explicitly deleted entry's setpoint reference."""
    store: Store[dict[str, Any]] = Store(hass, _STORAGE_VERSION, f"{DOMAIN}.config_guard.{entry_id}")
    await store.async_remove()


def automation_owned_keys(coordinator: Any) -> frozenset[str]:
    """The setpoints an integration automation is currently allowed to change.

    The energy manager uses the same DHW boost manager, not cascade limits.
    Comfort windows replace the legacy single circuit, as in entry setup.
    """
    options = getattr(getattr(coordinator, "config_entry", None), "options", None)
    options = options if isinstance(options, Mapping) else {}
    owned: set[str] = set()
    if getattr(getattr(coordinator, "dhw_boost_manager", None), "active", False) is True:
        owned.update({"dhw_setpoint", "system_mode", "demand_onetime_dhw"})
    if (
        options.get(CONF_FEATURE_PROFILE, DEFAULT_FEATURE_PROFILE) == FEATURE_PROFILE_SMART
        and bool(options.get(CONF_COMFORT_SCHEDULE))
        and bool(options.get(CONF_COMFORT_SCHEDULE_EXCLUSIVE))
        and not bool(options.get(CONF_WRITE_PROTECTION))
    ):
        from .comfort_scheduler import parse_schedule_rows

        circuits = {str(c).lower() for c in options.get(CONF_HEATING_CIRCUITS, ["a"])}
        try:
            windows = parse_schedule_rows(str(options.get(CONF_COMFORT_WINDOWS, "")), circuits)
        except ValueError:
            windows = []
        scheduled = (
            {window.circuit for window in windows}
            if windows
            else {str(options.get(CONF_COMFORT_SCHEDULE_CIRCUIT, DEFAULT_COMFORT_SCHEDULE_CIRCUIT)).lower()}
        )
        owned.update(f"hc_{circuit}_room_setpoint_heat_normal" for circuit in scheduled & circuits)
    return frozenset(owned)


@dataclass(frozen=True)
class SetpointItem:
    """One writable register with its current value and range."""

    key: str
    value: float | int | bool
    unit: str | None
    minimum: float | None
    maximum: float | None
    step: float | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "value": self.value,
            "unit": self.unit,
            "minimum": self.minimum,
            "maximum": self.maximum,
            "step": self.step,
        }


def _range_value(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None
    return float(value)


def _excluded(name: str, owned: frozenset[str]) -> bool:
    """Forwarded measurements and automation-owned targets are no setpoints to guard."""
    return (
        name in owned or name in FORWARDED_KEYS or _FORWARDED_KEY_RE.match(name) is not None or is_glt_measurement(name)
    )


def _eligible_registers(coordinator: Any, *, exclude_owned: bool = True) -> Iterator[tuple[str, Any]]:
    """Writable register descriptions, whether or not a value was observed."""
    owned = automation_owned_keys(coordinator) if exclude_owned else frozenset()
    for group, kind in (
        ("number_descriptions", "number"),
        ("select_descriptions", "select"),
        ("switch_descriptions", "switch"),
    ):
        descriptions = getattr(coordinator, group, None)
        if not isinstance(descriptions, list):
            continue
        for entry in descriptions:
            register = entry.get("register") if isinstance(entry, dict) else None
            if register is not None and getattr(register, "writable", False) and not _excluded(register.name, owned):
                yield kind, register


def setpoint_invalidation_addresses(coordinator: Any) -> frozenset[int]:
    """Addresses whose delivered writes require a fresh read of the snapshot.

    Include temporarily owned setpoints, as a boost restoration may write
    before relinquishing ownership. Exclude forwarded GLT sensor values.
    """
    return frozenset(register.address for _, register in _eligible_registers(coordinator, exclude_owned=False))


def setpoint_items(coordinator: Any, data: Mapping[str, Any] | None = None) -> dict[str, SetpointItem]:
    """The plant's confirmed writable setpoints, never provisional control values.

    A register counts when it is part of the plant's register map, exposes a
    defined value and is neither forwarded nor driven by an owned automation.
    Unused registers are skipped, but their missing observations do not prove
    a saved reference still matches.
    """
    if data is None:
        # The real coordinator keeps its last observed snapshot apart from
        # optimistic UI updates after a delivered command.
        data = getattr(coordinator, "config_guard_data", getattr(coordinator, "data", None))
    data = data or {}
    unused: frozenset[str] = frozenset(getattr(coordinator, "unused_registers", None) or ())
    items: dict[str, SetpointItem] = {}
    for kind, register in _eligible_registers(coordinator):
        if register.name in unused:
            continue
        raw = data.get(register.name)
        value: float | int | bool | None
        if kind == "switch":
            if not isinstance(raw, (bool, int)):
                continue
            value = bool(raw)
        elif kind == "select":
            if raw is None:
                continue
            try:
                value = int(raw)
            except (TypeError, ValueError, OverflowError):
                continue
        else:
            number = _range_value(raw)
            if number is None:
                continue
            value = number
        items[register.name] = SetpointItem(
            key=register.name,
            value=value,
            unit=getattr(register, "unit", None),
            minimum=_range_value(getattr(register, "min_val", None)),
            maximum=_range_value(getattr(register, "max_val", None)),
            step=_range_value(getattr(register, "step", None)),
        )
    return items


def _missing_saved_items(coordinator: Any, items: dict[str, SetpointItem], saved: dict[str, Any]) -> set[str]:
    """A missing reading in the still-applicable map is not a removed register."""
    return ({register.name for _, register in _eligible_registers(coordinator)} & saved.keys()) - items.keys()


def values_equal(saved: Any, current: Any) -> bool:
    """Whether a saved and a current value are the same setpoint."""
    if isinstance(saved, bool) or isinstance(current, bool):
        return saved is current
    if isinstance(saved, (int, float)) and isinstance(current, (int, float)):
        if isinstance(saved, int) and isinstance(current, int):
            return saved == current
        return math.isclose(saved, current, abs_tol=_FLOAT_TOLERANCE)
    return bool(saved == current)


def setpoint_drift(items: dict[str, SetpointItem], saved: dict[str, Any]) -> list[dict[str, Any]]:
    """The saved setpoints whose live value differs, sorted by register name.

    A setpoint that has left the plant's register map is not a drift: the
    plant changed, not a value.
    """
    changed: list[dict[str, Any]] = []
    for key in sorted(saved):
        if key not in items:
            continue
        item = items[key]
        if not values_equal(saved[key], item.value):
            changed.append({"key": key, "saved": saved[key], "current": item.value, "unit": item.unit})
    return changed


class ConfigGuard:
    """The saved reference snapshot of one config entry."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self._store: Store[dict[str, Any]] = Store(hass, _STORAGE_VERSION, f"{DOMAIN}.config_guard.{entry_id}")
        self.saved_at: str | None = None
        self.values: dict[str, Any] = {}

    @property
    def configured(self) -> bool:
        return self.saved_at is not None

    async def async_load(self) -> None:
        """Load the stored snapshot; an unreadable store means no reference."""
        try:
            stored = await self._store.async_load()
        except Exception:
            _LOGGER.warning("Could not load the saved IDM setpoint snapshot", exc_info=True)
            return
        if not isinstance(stored, dict) or not isinstance(stored.get("values"), dict):
            return
        values = {
            key: value
            for key, value in stored["values"].items()
            if isinstance(key, str) and isinstance(value, (bool, int, float))
        }
        saved_at = stored.get("saved_at")
        if values:
            self.values = values
            self.saved_at = saved_at if isinstance(saved_at, str) else None

    async def async_save(
        self, items: dict[str, SetpointItem], *, retain_keys: frozenset[str] = frozenset()
    ) -> dict[str, Any]:
        """Store confirmed values and carry forward temporarily owned references."""
        if not items:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="setpoint_snapshot_incomplete")
        retained = {key: self.values[key] for key in retain_keys if key in self.values and key not in items}
        values = retained | {key: item.value for key, item in items.items()}
        saved_at = datetime.now(UTC).isoformat()
        await self._store.async_save({"version": _STORAGE_VERSION, "saved_at": saved_at, "values": values})
        self.values = values
        self.saved_at = saved_at
        return {"saved": len(values), "retained": len(retained), "saved_at": saved_at}


def config_drift(coordinator: Any, data: Mapping[str, Any] | None = None) -> list[dict[str, Any]] | None:
    """Known deviations, or None without a comparable complete reference."""
    guard = getattr(coordinator, "config_guard", None)
    if not isinstance(guard, ConfigGuard) or not guard.configured:
        return None
    items = setpoint_items(coordinator, data)
    changed = setpoint_drift(items, guard.values)
    if changed:
        return changed
    if not guard.values.keys() & items.keys() or _missing_saved_items(coordinator, items, guard.values):
        return None
    return []


def snapshot_current(coordinator: Any) -> bool:
    """Whether cached data can be treated as a current confirmed observation."""
    if (
        getattr(coordinator, "last_update_success", True) is False
        or getattr(coordinator, "config_guard_data", True) is None
    ):
        return False
    if getattr(coordinator, "update_interval", True) is None:
        return getattr(coordinator, "web_alive", None) is True
    failures = getattr(getattr(coordinator, "poll_statistics", None), "consecutive_failures", 0)
    return not isinstance(failures, int) or failures == 0


async def save_setpoint_snapshot(coordinator: Any) -> dict[str, Any]:
    """Store the plant's current setpoints as the reference; the shared action of the service and the fix flow."""
    guard = getattr(coordinator, "config_guard", None)
    if not isinstance(guard, ConfigGuard):
        raise TypeError("The entry carries no setpoint reference")
    items = setpoint_items(coordinator)
    if not items or not snapshot_current(coordinator) or _missing_saved_items(coordinator, items, guard.values):
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="setpoint_snapshot_incomplete")
    # Ownership is temporary, not a removal from the register map. Replacing
    # the reference during a boost/schedule must not adopt its temporary
    # values or silently forget previously guarded settings.
    still_mapped = frozenset(register.name for _, register in _eligible_registers(coordinator, exclude_owned=False))
    retained = still_mapped & automation_owned_keys(coordinator) if guard.configured else frozenset()
    result = await guard.async_save(items, retain_keys=retained)
    changed = evaluate_config_drift(coordinator) if snapshot_current(coordinator) else None
    if hasattr(coordinator, "_config_drift"):
        coordinator._config_drift = changed
    return result


def evaluate_config_drift(coordinator: Any, data: Mapping[str, Any] | None = None) -> list[dict[str, Any]] | None:
    """Create or delete the repair issue for the current deviations.

    Returns the deviations (None without a reference) for the sensor. The
    issue names up to three registers so it can be read without the sensor.
    """
    changed = config_drift(coordinator, data)
    hass = coordinator.hass
    entry_id = coordinator.config_entry.entry_id if coordinator.config_entry is not None else None
    issue_id = f"{ISSUE_CONFIG_DRIFT}_{entry_id}"
    if changed is None:
        # A partial or missing snapshot does not prove that the drift is gone.
        return None
    if not changed:
        if ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is not None:
            ir.async_delete_issue(hass, DOMAIN, issue_id)
        return changed
    if ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is not None:
        return changed
    sample = ", ".join(entry["key"] for entry in changed[:_ISSUE_SAMPLE_SIZE])
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id,
        config_entry_id=entry_id,
        is_fixable=True,
        severity=ir.IssueSeverity.WARNING,
        translation_key=ISSUE_CONFIG_DRIFT,
        translation_placeholders={
            "count": str(len(changed)),
            "sample": sample,
            "saved_at": str(getattr(coordinator.config_guard, "saved_at", "") or ""),
            "entry_id": str(entry_id or ""),
        },
        data={"entry_id": entry_id},
    )
    return changed
