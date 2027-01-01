"""The configuration-guard sensor: do the plant's setpoints still match the saved reference?"""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorEntityDescription
from homeassistant.const import EntityCategory

from .config_guard import setpoint_items, snapshot_current
from .entity import IdmCoordinatorEntityBase, build_entity_unique_id


class IdmConfigDriftSensor(IdmCoordinatorEntityBase, SensorEntity):
    """Whether the plant's setpoints still match the saved reference."""

    def __init__(self, coordinator: Any) -> None:
        super().__init__(coordinator)
        assert coordinator.config_entry is not None
        self._attr_unique_id = build_entity_unique_id(coordinator.config_entry.entry_id, "config_drift")
        self._attr_options = ["ok", "drift"]
        self.entity_description = SensorEntityDescription(
            key="config_drift",
            translation_key="config_drift",
            icon="mdi:file-replace-outline",
            entity_category=EntityCategory.DIAGNOSTIC,
            device_class=SensorDeviceClass.ENUM,
        )

    @property
    def native_value(self) -> str | None:
        drift = getattr(self.coordinator, "config_drift", None)
        if drift is None or not snapshot_current(self.coordinator):
            return None
        return "drift" if drift else "ok"

    @property
    def available(self) -> bool:
        return super().available and self.native_value is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        guard = getattr(self.coordinator, "config_guard", None)
        return {
            "changed": getattr(self.coordinator, "config_drift", None),
            "changed_count": len(getattr(self.coordinator, "config_drift", None) or []),
            "setpoint_count": len(setpoint_items(self.coordinator)),
            "saved_at": getattr(guard, "saved_at", None),
            "write_actions": False,
        }


def config_drift_sensor_entities(coordinator: Any) -> list[IdmConfigDriftSensor]:
    """The configuration-guard sensor of one entry; it never writes to the plant."""
    return [IdmConfigDriftSensor(coordinator)]
