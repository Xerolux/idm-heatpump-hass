"""Binary sensor platform for IDM Heatpump."""

from __future__ import annotations

# IDM Heatpump for Home Assistant
# © 2026 Xerolux — unofficial community integration for IDM Navigator 2.0 / 10 heat pumps
# Created by Xerolux | https://github.com/Xerolux/idm-heatpump-hass
# SPDX-License-Identifier: MIT
from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .binary_semantics import binary_value_is_on
from .calculated_sensors import IdmPvSurplusBinarySensor, pv_surplus_binary_entities
from .connection_entities import IdmWriteProtectionBinarySensor, connection_binary_sensor_entities
from .const import (
    CONF_FEATURE_PROFILE,
    CONF_HEALTH_MONITOR,
    DEFAULT_FEATURE_PROFILE,
    DEFAULT_HEALTH_MONITOR,
    FEATURE_PROFILE_SMART,
)
from .coordinator import IdmCoordinator
from .entity import IdmEntity, should_add_entity
from .health_monitor import IdmHealthBinarySensor, health_binary_entities
from .operation_entities import (
    IdmConspicuousCyclingBinarySensor,
    IdmShortCycleBinarySensor,
    conspicuous_cycling_binary_entities,
    runtime_operation_analysis,
    short_cycle_binary_entities,
)
from .predictive_advisor_entities import (
    IdmAdvisorAnomalyBinarySensor,
    IdmAdvisorOptimizationBinarySensor,
    predictive_advisor_anomaly_binary,
    predictive_advisor_binary_entities,
    runtime_advisor_engine,
    runtime_predictive_advisor,
)
from .registers import sort_entity_descriptions
from .telemetry_entities import IdmFirmwareObservedBinarySensor, firmware_binary_sensor_entities
from .web_binary_sensors import IdmWebBinarySensor, web_binary_sensor_entities
from .web_demand_reason_entities import IdmWebDemandReasonPvBinarySensor, web_demand_reason_binary_entities
from .web_system_entities import WebSystemBinaryEntity, web_system_binary_entities

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: IdmCoordinator = entry.runtime_data.coordinator
    entities: list[
        IdmBinarySensor
        | IdmWebBinarySensor
        | IdmShortCycleBinarySensor
        | IdmConspicuousCyclingBinarySensor
        | IdmHealthBinarySensor
        | IdmPvSurplusBinarySensor
        | IdmWebDemandReasonPvBinarySensor
        | WebSystemBinaryEntity
        | IdmAdvisorOptimizationBinarySensor
        | IdmAdvisorAnomalyBinarySensor
        | IdmFirmwareObservedBinarySensor
        | IdmWriteProtectionBinarySensor
    ] = [
        IdmBinarySensor(coordinator, desc_info["register"], desc_info["description"])
        for desc_info in sort_entity_descriptions(coordinator.binary_sensor_descriptions)
        if should_add_entity(coordinator, desc_info["register"])
    ]
    # Diagnostic for every entry: whether this integration refuses every
    # plant write (the write-protection option).
    entities += connection_binary_sensor_entities(coordinator)
    # Base-profile diagnostic: only depends on source registers existing,
    # so it self-gates on installations with PV inputs and stays independent
    # of the Smart feature profile.
    entities += pv_surplus_binary_entities(coordinator)
    if entry.options.get(CONF_FEATURE_PROFILE, DEFAULT_FEATURE_PROFILE) == FEATURE_PROFILE_SMART:
        entities += short_cycle_binary_entities(
            coordinator,
            runtime_operation_analysis(entry.runtime_data),
        )
        entities += conspicuous_cycling_binary_entities(
            coordinator,
            runtime_operation_analysis(entry.runtime_data),
        )
        entities += predictive_advisor_binary_entities(
            coordinator,
            runtime_predictive_advisor(entry.runtime_data),
        )
        entities += predictive_advisor_anomaly_binary(
            coordinator,
            runtime_predictive_advisor(entry.runtime_data),
            runtime_advisor_engine(entry.runtime_data),
        )
        if entry.options.get(CONF_HEALTH_MONITOR, DEFAULT_HEALTH_MONITOR):
            entities += health_binary_entities(
                coordinator,
                runtime_operation_analysis(entry.runtime_data),
            )
    if coordinator.web_enabled:
        entities += web_binary_sensor_entities(coordinator)
        entities += web_demand_reason_binary_entities(coordinator)
        entities += web_system_binary_entities(coordinator)
    entities.extend(firmware_binary_sensor_entities(hass, entry, coordinator))
    async_add_entities(entities)


class IdmBinarySensor(IdmEntity, BinarySensorEntity):
    @property
    def is_on(self) -> bool:
        if not self.coordinator.data:
            return False
        value = self.coordinator.data.get(self._register.name)
        return binary_value_is_on(self._register, value)
