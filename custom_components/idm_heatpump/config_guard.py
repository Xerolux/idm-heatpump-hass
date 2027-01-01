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
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Final

from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.storage import Store

from .adapter_glt import is_glt_measurement
from .const import DOMAIN, ISSUE_CONFIG_DRIFT
from .manual_writes import displayed_value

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


def automation_owned_keys(coordinator: Any) -> frozenset[str]:
    """The setpoints an integration automation is currently allowed to change.

    The DHW boost raises the hot-water setpoint and switches the system mode
    while it runs; the comfort scheduler moves one circuit's room setpoint;
    the energy manager caps the cascade limits. Only a switched-on automation
    hides its registers, so a plant without them guards every setpoint.
    """
    options = getattr(getattr(coordinator, "config_entry", None), "options", None)
    options = options if isinstance(options, Mapping) else {}
    owned: set[str] = set()
    if getattr(getattr(coordinator, "dhw_boost", None), "active", False) is True:
        owned.update({"dhw_setpoint", "system_mode"})
    if options.get("comfort_schedule") is True:
        circuit = str(options.get("comfort_schedule_circuit", "")).strip().lower()
        if circuit:
            owned.add(f"hc_{circuit}_room_setpoint_heat_normal")
    if options.get("energy_manager") is True:
        owned.update({"cascade_max_power_heating", "cascade_max_power_cooling", "cascade_max_power_dhw"})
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


class _DataView:
    """A coordinator seen over another snapshot; every other attribute is the coordinator's."""

    def __init__(self, coordinator: Any, data: Mapping[str, Any]) -> None:
        self._coordinator = coordinator
        self.data = data

    def __getattr__(self, name: str) -> Any:
        return getattr(self._coordinator, name)


def _with_data(coordinator: Any, data: Mapping[str, Any] | None) -> Any:
    """The coordinator, or a view of it over ``data`` while a poll is not published yet.

    Pending manual writes still win over the raw snapshot, so the guard
    never reports the integration's own write as a deviation.
    """
    if data is None or data is coordinator.data:
        return coordinator
    return _DataView(coordinator, data)


def setpoint_items(coordinator: Any, data: Mapping[str, Any] | None = None) -> dict[str, SetpointItem]:
    """The plant's writable setpoints with their current values, by register name.

    A register counts when it is part of the plant's register map, exposes a
    defined value and is neither forwarded by the integration nor driven by
    one of its switched-on automations. Values the controller marks as unused
    are skipped.
    """
    coordinator = _with_data(coordinator, data)
    data = getattr(coordinator, "data", None) or {}
    unused: frozenset[str] = frozenset(getattr(coordinator, "unused_registers", None) or ())
    owned = automation_owned_keys(coordinator)
    items: dict[str, SetpointItem] = {}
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
            if (
                register is None
                or not getattr(register, "writable", False)
                or _excluded(register.name, owned)
                or register.name in unused
            ):
                continue
            raw = displayed_value(coordinator, register)
            value: float | int | bool | None
            if kind == "switch":
                if not isinstance(raw, (bool, int)):
                    continue
                value = bool(raw)
            elif kind == "select":
                try:
                    value = int(raw)
                except (TypeError, ValueError):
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

    async def async_save(self, items: dict[str, SetpointItem]) -> dict[str, Any]:
        """Store the current values as the new reference."""
        self.values = {key: item.value for key, item in items.items()}
        self.saved_at = datetime.now(UTC).isoformat()
        await self._store.async_save({"version": _STORAGE_VERSION, "saved_at": self.saved_at, "values": self.values})
        return {"saved": len(self.values), "saved_at": self.saved_at}


def config_drift(coordinator: Any, data: Mapping[str, Any] | None = None) -> list[dict[str, Any]] | None:
    """The deviations against the saved reference, None without a reference."""
    guard = getattr(coordinator, "config_guard", None)
    if not isinstance(guard, ConfigGuard) or not guard.configured:
        return None
    return setpoint_drift(setpoint_items(coordinator, data), guard.values)


async def save_setpoint_snapshot(coordinator: Any) -> dict[str, Any]:
    """Store the plant's current setpoints as the reference; the shared action of the service and the fix flow."""
    guard = getattr(coordinator, "config_guard", None)
    if not isinstance(guard, ConfigGuard):
        raise TypeError("The entry carries no setpoint reference")
    result = await guard.async_save(setpoint_items(coordinator))
    if hasattr(coordinator, "_config_drift"):
        coordinator._config_drift = []
    evaluate_config_drift(coordinator)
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
