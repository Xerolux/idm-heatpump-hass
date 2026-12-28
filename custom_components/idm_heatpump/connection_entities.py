"""Home Assistant entities for the effective connection state.

The integration supports four connection modes (auto, Modbus + web,
web-only, Modbus-only) that resolve automatically by default. These
diagnostic entities make the resulting reality visible on the dashboard:
which transports are actually live right now, which mode is configured,
and when the web path last answered.
"""

from __future__ import annotations

import asyncio
from typing import Any

from homeassistant.components.binary_sensor import BinarySensorEntity, BinarySensorEntityDescription
from homeassistant.components.button import ButtonEntity
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
)
from homeassistant.const import EntityCategory

from .const import (
    connection_state_label,
    resolve_connection_mode,
)
from .coordinator import IdmCoordinator
from .entity import IdmCoordinatorEntityBase, build_entity_unique_id
from .manual_writes import ManualWrites


def connection_sensor_entities(coordinator: IdmCoordinator) -> list[ConnectionSensorEntity]:
    """Create the connection-state sensors; they exist in every connection mode."""
    entities: list[ConnectionSensorEntity] = [IdmConnectionModeSensor(coordinator)]
    if coordinator.web_enabled:
        entities.append(IdmWebLastSuccessSensor(coordinator))
    return entities


def _modbus_transport_active(coordinator: IdmCoordinator) -> bool:
    """Modbus polling is live when configured and the coordinator is not in outage."""
    return coordinator.update_interval is not None and coordinator.last_update_success is not False


def _web_transport_active(coordinator: IdmCoordinator) -> bool:
    """The web path is live when the last web refresh answered."""
    return coordinator.web_enabled and coordinator.web_alive is True


class IdmConnectionModeSensor(IdmCoordinatorEntityBase, SensorEntity):
    """Which transports the entry is actually using right now.

    The state is the live combination (``Modbus + Web``, ``Modbus only`` or
    ``Web only``); the attributes carry the configured mode and the detected
    web variant, so a fallback (for example Modbus down, web still serving)
    is visible at a glance.
    """

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:connection"

    def __init__(self, coordinator: IdmCoordinator) -> None:
        super().__init__(coordinator)
        entry_id = coordinator.config_entry.entry_id  # type: ignore[union-attr]
        self._attr_unique_id = build_entity_unique_id(entry_id, "connection_mode")
        self.entity_description = SensorEntityDescription(
            key="connection_mode",
            translation_key="connection_mode",
        )

    @property
    def available(self) -> bool:
        coordinator = self.coordinator
        if coordinator.update_interval is None:
            return coordinator.web_alive is not False
        return _modbus_transport_active(coordinator) or _web_transport_active(coordinator)

    @property
    def native_value(self) -> str:
        coordinator = self.coordinator
        return connection_state_label(_modbus_transport_active(coordinator), _web_transport_active(coordinator))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        entry = self.coordinator.config_entry
        if entry is None:
            return {"configured_mode": "auto", "web_variant": self.coordinator.web_variant}
        return {
            "configured_mode": resolve_connection_mode(entry.options, entry.data),
            "web_variant": self.coordinator.web_variant,
        }


class IdmWebLastSuccessSensor(IdmCoordinatorEntityBase, SensorEntity):
    """When the local web interface last answered successfully."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:web-check"

    def __init__(self, coordinator: IdmCoordinator) -> None:
        super().__init__(coordinator)
        entry_id = coordinator.config_entry.entry_id  # type: ignore[union-attr]
        self._attr_unique_id = build_entity_unique_id(entry_id, "web_last_success")
        self.entity_description = SensorEntityDescription(
            key="web_last_success",
            translation_key="web_last_success",
        )

    @property
    def native_value(self) -> Any:
        return self.coordinator.web_last_success

    @property
    def available(self) -> bool:
        return self.coordinator.web_last_success is not None


def connection_button_entities(coordinator: IdmCoordinator) -> list[ButtonEntity]:
    """Create the reload button; it exists in every connection mode."""
    return [IdmConnectionReloadButton(coordinator)]


class IdmConnectionReloadButton(IdmCoordinatorEntityBase, ButtonEntity):
    """Reload the config entry from the dashboard.

    For the moments Home Assistant would otherwise wait for its setup-retry
    backoff: after the heat pump was switched off and is back, one tap
    re-runs setup (detection, polling, web supplement) immediately and with
    it clears the "not reachable" repair card. Strictly a convenience - the
    same thing happens through Repairs -> Try again or a manual reload.
    """

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:restart"

    def __init__(self, coordinator: IdmCoordinator) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        entry_id = entry.entry_id if entry is not None else "no_entry"
        self._attr_unique_id = build_entity_unique_id(entry_id, "connection_reload")
        self._attr_translation_key = "connection_reload"

    @property
    def available(self) -> bool:
        return True

    async def async_press(self) -> None:
        """Schedule the reload; the press returns before the platform unloads."""
        entry = self.coordinator.config_entry
        if entry is None:
            return
        hass = self.coordinator.hass
        create_bg = getattr(type(hass), "async_create_background_task", None)
        coro = hass.config_entries.async_reload(entry.entry_id)
        if callable(create_bg):
            create_bg(hass, coro, f"idm_heatpump_reload_{entry.entry_id}")
        elif hasattr(hass, "async_create_task"):
            hass.async_create_task(coro)
        else:
            asyncio.create_task(coro)


ConnectionSensorEntity = IdmConnectionModeSensor | IdmWebLastSuccessSensor
"""Union of the concrete connection-state sensor classes (for platform lists)."""


def connection_binary_sensor_entities(coordinator: IdmCoordinator) -> list[IdmWriteProtectionBinarySensor]:
    """Create the write-protection diagnostic; it exists for every entry."""
    return [IdmWriteProtectionBinarySensor(coordinator)]


class IdmWriteProtectionBinarySensor(IdmCoordinatorEntityBase, BinarySensorEntity):
    """Whether the plant write protection is switched on for this entry.

    ``on`` means the integration refuses every plant write: control entities,
    services, the controller clock and all automatic forwarders. Restorations
    of changes the integration started earlier still run, so the attributes
    report that guarantee alongside the (then always ``False``) background
    writer state.
    """

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:shield-lock-outline"

    def __init__(self, coordinator: IdmCoordinator) -> None:
        super().__init__(coordinator)
        entry_id = coordinator.config_entry.entry_id  # type: ignore[union-attr]
        self._attr_unique_id = build_entity_unique_id(entry_id, "write_protection_active")
        self.entity_description = BinarySensorEntityDescription(
            key="write_protection_active",
            translation_key="write_protection_active",
        )

    @property
    def is_on(self) -> bool | None:
        return self.coordinator.write_protection

    @property
    def available(self) -> bool:
        return True

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        queue = getattr(self.coordinator, "manual_writes", None)
        pending = queue.diagnostics() if isinstance(queue, ManualWrites) else {}
        return {
            "pending_write_count": len(pending),
            "pending_writes": pending,
            # With the protection on, setup starts no automatic writer; without
            # it the forwarders, comfort schedulers, energy manager and bridge
            # control run as configured.
            "background_writers_running": not self.coordinator.write_protection,
            "restores_own_changes": True,
        }
