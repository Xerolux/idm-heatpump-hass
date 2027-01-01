"""The maintenance-interval sensor: operating hours left until the next service."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorEntityDescription, SensorStateClass
from homeassistant.const import EntityCategory

from .entity import IdmCoordinatorEntityBase, build_entity_unique_id
from .maintenance import counter_reading, interval_hours_from_options, maintenance_counter_snapshot


def _interval(coordinator: Any) -> float:
    entry = getattr(coordinator, "config_entry", None)
    return interval_hours_from_options(getattr(entry, "options", None))


class IdmMaintenanceSensor(IdmCoordinatorEntityBase, SensorEntity):
    """Operating hours left until the configured service interval is reached."""

    def __init__(self, coordinator: Any) -> None:
        super().__init__(coordinator)
        assert coordinator.config_entry is not None
        self._attr_unique_id = build_entity_unique_id(coordinator.config_entry.entry_id, "maintenance_hours_remaining")
        self.entity_description = SensorEntityDescription(
            key="maintenance_hours_remaining",
            translation_key="maintenance_hours_remaining",
            icon="mdi:calendar-clock",
            entity_category=EntityCategory.DIAGNOSTIC,
            native_unit_of_measurement="h",
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=1,
        )

    @property
    def _status(self) -> Any:
        if _interval(self.coordinator) <= 0:
            return None
        tracker = getattr(self.coordinator, "maintenance", None)
        return getattr(tracker, "status", None)

    @property
    def native_value(self) -> float | None:
        status = self._status
        if status is None or status.hours_remaining is None:
            return None
        # The Web counter remains independent of Modbus liveness, but neither
        # counter may keep reporting a countdown from stale observations.
        _, current = counter_reading(maintenance_counter_snapshot(self.coordinator), source=status.counter_key)
        return status.hours_remaining if current is not None else None

    @property
    def available(self) -> bool:
        return self.native_value is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        status = self._status
        return {
            "counter": getattr(status, "counter_key", None),
            "current_hours": getattr(status, "current_hours", None),
            "baseline_hours": getattr(status, "baseline_hours", None),
            "interval_hours": getattr(status, "interval_hours", None),
            "hours_since_baseline": getattr(status, "hours_since_baseline", None),
            "due": getattr(status, "due", None),
            "baseline_state": getattr(status, "baseline_state", None),
            "last_reset": getattr(status, "last_reset", None),
            "write_actions": False,
        }


def maintenance_sensor_entities(coordinator: Any) -> list[IdmMaintenanceSensor]:
    """The maintenance-interval sensor of one entry; it never writes to the plant."""
    return [IdmMaintenanceSensor(coordinator)]
