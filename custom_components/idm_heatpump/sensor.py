"""Sensor platform for IDM Heatpump."""

from __future__ import annotations

# IDM Heatpump for Home Assistant
# © 2026 Xerolux — unofficial community integration for IDM Navigator 2.0 / 10 heat pumps
# Created by Xerolux | https://github.com/Xerolux/idm-heatpump-hass
# SPDX-License-Identifier: MIT
import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorEntityDescription, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityDescription
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.loader import async_get_integration
from homeassistant.util import dt as dt_util

import idm_heatpump as idm_api
from idm_heatpump import DataType, RegisterDef

from .adapter_descriptions import get_icon_for_register, infer_sensor_classes
from .adapter_enums import get_bitflag_de_labels, get_slug_map_and_key
from .advisor_evidence import async_ensure_analysis
from .ai_advisor import AiAdvisor
from .ai_advisor_entities import AI_METRICS, IdmAiMetricSensor, IdmAiReportSensor
from .calculated_sensors import IdmCalculatedSensor, calculated_sensor_entities, differential_temperature_entities
from .comfort_advisory import ComfortAdvisorySensor, heating_curve_advisory, weather_preheat_advisory
from .config_guard_entities import IdmConfigDriftSensor, config_drift_sensor_entities
from .connection_entities import ConnectionSensorEntity, connection_sensor_entities
from .const import (
    CONF_ADVISOR_DESIGN_OUTDOOR_TEMP,
    CONF_ADVISOR_RATED_POWER_KW,
    CONF_AI_ADVISOR,
    CONF_COMFORT_SCHEDULE_CIRCUIT,
    CONF_COMMUNICATION_DIAGNOSTICS,
    CONF_FEATURE_PROFILE,
    CONF_HEALTH_MONITOR,
    CONF_HEATING_CURVE_ASSISTANT,
    CONF_WEATHER_ENTITY,
    CONF_WEATHER_PREHEAT,
    CONF_WEATHER_PREHEAT_THRESHOLD,
    CONF_WEB_TIME_PROGRAMS,
    DEFAULT_ADVISOR_DESIGN_OUTDOOR_TEMP,
    DEFAULT_ADVISOR_RATED_POWER_KW,
    DEFAULT_FEATURE_PROFILE,
    DEFAULT_HEALTH_MONITOR,
    DEFAULT_HEATING_CURVE_ASSISTANT,
    DEFAULT_WEATHER_ENTITY,
    DEFAULT_WEATHER_PREHEAT,
    DEFAULT_WEATHER_PREHEAT_THRESHOLD,
    DEFAULT_WEB_TIME_PROGRAMS,
    DOMAIN,
    FEATURE_PROFILE_SMART,
)
from .coordinator import IdmCoordinator, navigator_family
from .device_hierarchy import HEATING_CIRCUIT_LETTERS, active_heating_circuits, build_subdevice_info
from .differential_circuits import configured_differential_circuits, web_value_allowed
from .energy_statistics_entities import IdmEnergyStatisticsSensor, energy_statistics_entities
from .entity import (
    IdmCoordinatorEntityBase,
    IdmEntity,
    build_device_info,
    build_entity_unique_id,
    should_add_entity,
)
from .entity_names import web_translation_for_value
from .health_monitor import (
    IdmHealthReportSensor,
    IdmHealthScoreSensor,
    IdmWinterReadinessSensor,
    health_report_entities,
    health_score_entities,
)
from .internal_messages import (
    error_code_attributes,
    error_number_text,
    format_error_number,
    format_internal_message,
    internal_message_text,
)
from .maintenance_entities import IdmMaintenanceSensor, maintenance_sensor_entities
from .operation_entities import (
    IdmOperationSensor,
    operation_sensor_entities,
    runtime_operation_analysis,
)
from .predictive_advisor_entities import (
    AdvisorProducerEntity,
    IdmAdvisorRecommendationSensor,
    IdmAdvisorStatusSensor,
    predictive_advisor_producer_entities,
    predictive_advisor_sensor_entities,
    runtime_advisor_engine,
    runtime_predictive_advisor,
)
from .registers import entity_order_group, sort_entity_descriptions
from .telemetry_entities import (
    IdmFirmwareStatusSensor,
    IdmTelemetryFirmwareSensor,
    IdmTelemetryStatusSensor,
    firmware_sensor_entities,
    telemetry_status_sensor_entities,
)
from .time_programs import (
    KIND_CIRCULATION,
    KIND_GRID_LOCK,
    KIND_HEATING,
    KIND_HOT_WATER,
    LEVEL_SENSOR_ENTITY_KEYS,
    TimeProgram,
    level_at,
    level_key,
    next_change,
)
from .versions import RuntimeVersions, async_runtime_versions
from .web_binary_sensors import WEB_BINARY_VALUE_KEYS
from .web_data import HOTWATER_STATION_VALUE_KEYS, hotwater_station_absent
from .web_demand_reason_entities import IdmWebDemandReasonSensor, web_demand_reason_sensor_entities
from .web_status_entities import IdmWebControllerClockSensor, web_status_sensor_entities
from .web_system_entities import WebSystemSensorEntity, web_system_sensor_entities
from .web_time_programs import TimeProgramObserver

# Optional per-value metadata: an older idm-heatpump-api release does not carry
# the web value catalog, and the sensor platform falls back to its own units and
# device classes then.
WEB_VALUE_DESCRIPTIONS: dict[str, Any] = getattr(idm_api, "WEB_VALUE_DESCRIPTIONS", {})

_LOGGER = logging.getLogger(__name__)


def _as_sensor_state(value: Any) -> str | float | int | None:
    """Narrow a decoded register value to what a sensor may report.

    Coordinator snapshots are ``dict[str, Any]`` because the library decodes
    per datatype; anything the sensor platform cannot represent natively is
    reported as text rather than handed to Home Assistant untyped.
    """
    if value is None or isinstance(value, (str, int, float)):
        return value
    return str(value)


def _decode_bitflag(value: int, options: dict[int, str]) -> str:
    """Decode a bitfield value into a human-readable 'Flag1|Flag2' string."""
    if value == 0:
        return options.get(0, "Aus")
    active = [label for bit, label in options.items() if bit != 0 and (value & bit) == bit]
    return "|".join(active) if active else f"Unbekannt ({value})"


PARALLEL_UPDATES = 0


@dataclass(frozen=True)
class WebSensorDefinition:
    """Static metadata for one optional web supplement sensor."""

    key: str
    unit: str | None = None
    device_class: SensorDeviceClass | None = None
    state_class: SensorStateClass | None = None
    icon: str | None = None
    entity_category: EntityCategory | None = None
    enabled_by_default: bool = True


_NAV10_OBSERVED = {
    "nav10_dhw_charge_on_temp": "dhw_charge_on_temp",
    "nav10_dhw_charge_off_temp": "dhw_charge_off_temp",
    "nav10_hc_c_mode": "hc_c_mode",
    "nav10_hc_c_room_setpoint_heat_normal": "hc_c_room_setpoint_heat_normal",
    "nav10_hc_c_room_setpoint_heat_eco": "hc_c_room_setpoint_heat_eco",
}
_NAV20_OBSERVED: dict[str, str | None] = {
    "nav20_dhw_charge_on_temp": "dhw_charge_on_temp",
    "nav20_dhw_charge_off_temp": "dhw_charge_off_temp",
    "nav20_heat_source_inlet_temp": "heat_source_inlet_temp",
    "nav20_heat_source_outlet_temp": "heat_source_outlet_temp",
    "nav20_solar_collector_temp": "solar_collector_temp",
    "nav20_solar_return_temp": "solar_return_temp",
    "nav20_solar_charging_temp": "solar_charging_temp",
    "nav20_solar_dhw_r2": None,
    "nav20_solar_buffer_r2": None,
    "nav20_solar_dhw_max": None,
    "nav20_solar_buffer_max": None,
    "nav20_solar_mode": "solar_mode",
    "nav20_solar_sensor_type": None,
    "nav20_solar_defrost_minutes": None,
    "nav20_solar_defrost_mode": None,
    "nav20_groundwater_pump_output": None,
    "nav20_source_pump_output": None,
}

_NAV20_WEB_SETPOINTS: dict[str, str | None] = {
    "nav20_dhw_setpoint": "dhw_setpoint",
    "nav20_hc_a_heat_normal_setpoint": "hc_a_room_setpoint_heat_normal",
    "nav20_hc_a_heat_eco_setpoint": "hc_a_room_setpoint_heat_eco",
    "nav20_dhw_boost_target": None,
    "nav20_hc_a_cooling_normal_setpoint": "hc_a_room_setpoint_cool_normal",
    "nav20_hc_a_cooling_eco_setpoint": "hc_a_room_setpoint_cool_eco",
}


_WEB_VALUE_NAMES: tuple[str, ...] = (
    *_NAV20_WEB_SETPOINTS,
    *_NAV10_OBSERVED,
    *_NAV20_OBSERVED,
    "4way_valve_circuit1",
    "airsource_temperature",
    "battery_voltage_central_unit",
    "board_temperature",
    "cold_water_temperature",
    "compressor_1",
    "compressor_heating",
    "condenser_pressure",
    "condenser_temperature",
    "controller_online_hours",
    "current_electrical_power",
    "current_expected_power_cooling",
    "current_expected_power_heating",
    "current_expected_power_hotwater",
    "dewpoint_humidity_alarm",
    "dhw_status_info",
    # Navigator 10 hydraulic-visualization values (issue #750): the
    # differential-temperature control block arrives structured through the
    # system/overview frame, the M71/M88/M61 rows through the setting tables
    # read_data() already fetches.
    "diff_temp_buffer_temp",
    "diff_temp_pump_signal",
    "diff_temp_reference_temp",
    "evaporation_temperature",
    "evaporator_outlet_temperature",
    "ew_evu_lock_contact",
    "ext_hotwater_signal",
    "ext_switch_heating_cooling",
    "external_request",
    "failure_eheating",
    "flow_pump_on",
    "flow_pump_output",
    "flow_pump_percentage",
    "flow_temperature",
    "flowmeter",
    "heat_generator_2nd",
    "heat_generator_2nd_3rd",
    "heat_quantity_heating_today",
    "heat_quantity_heating_total",
    "heat_quantity_hotwater_today",
    "heat_quantity_hotwater_total",
    "heat_sink_intermediate_circuit_pump_signal",
    "hgl_mixer_signal",
    # Dual-label sensors of plants with a separation heat exchanger: the web
    # interface reports B33/B113 and B34/B114 there, physical sensors next to
    # the Modbus flow/return registers — deliberately not part of
    # _WEB_MODBUS_DUPLICATE_VALUES, so they exist alongside a Modbus
    # connection (issue #598).
    "intermediate_flow_temperature",
    "intermediate_return_temperature",
    "heating_water_outlet_temperature",
    "heatstore_temperature",
    "high_pressure_error",
    "hotgas_temperature",
    "hotwater_circulation_heat_quantity",
    "hotwater_circulation_pump",
    "hotwater_station_flow_switch",
    "hotwater_station_flowmeter",
    "hotwater_station_pump_percentage",
    "hotwater_tapping_heat_quantity",
    "hotwater_temperature",
    "infosystem_notification_count",
    "infosystem_notifications",
    "liquid_line_temperature",
    "loading_temperature",
    "myidm_id",
    "outside_air_temperature",
    "return_temperature",
    *(f"room_temperature_HK_{letter}" for letter in HEATING_CIRCUIT_LETTERS),
    "runtime_cooling_hours",
    "runtime_defrosting_hours",
    "runtime_heating_hours",
    "runtime_hotwater_hours",
    "runtime_second_heat_generator_hours",
    "runtime_stage_1_hours",
    "siphon_heating",
    "stat_elcons_total_cooling",
    "stat_elcons_total_defrost",
    "stat_elcons_total_heating",
    "stat_elcons_total_hotwater",
    "stat_genheat_total_cooling",
    "stat_genheat_total_defrost",
    "stat_genheat_total_heating",
    "stat_genheat_total_hotwater",
    "stat_runtime_total_cooling",
    "stat_runtime_total_defrost",
    "stat_runtime_total_heating",
    "stat_runtime_total_hotwater",
    "software_version",
    "switch_cycles_second_heat_generator",
    "switch_cycles_stage_1",
    "valve_heating_cooling",
    "valve_heating_hotwater",
    "ventilator_direction_1",
    "ventilator_voltage",
    "verdamper_pressure",
    "water_temp_bottom",
    "water_temp_top",
)

_WEB_ONLY_EXTRA_VALUE_NAMES: tuple[str, ...] = ("navigator_version",)

#: Web values consumed without becoming an entity: the heat pump model rides
#: on the navigator-version sensor as an attribute, because Navigator 10
#: firmware 20.24-1580 removed the model row from the sensor page and an
#: entity would sit unavailable forever on current firmware (live-verified;
#: see IdmWebSensor.extra_state_attributes).
_WEB_ATTRIBUTE_VALUE_NAMES: frozenset[str] = frozenset({"heatpump_model"})

#: Navigator 2.0 statistics values read from ``/data/statistics.php``.
#: Navigator 10 controllers never produce these keys, so creating entities for
#: them on a confirmed Navigator 10 leaves 12 ``(Web 2.0)`` sensors permanently
#: unavailable.
_WEB_NAV20_STAT_VALUE_NAMES: frozenset[str] = frozenset(
    {
        "stat_elcons_total_cooling",
        "stat_elcons_total_defrost",
        "stat_elcons_total_heating",
        "stat_elcons_total_hotwater",
        "stat_genheat_total_cooling",
        "stat_genheat_total_defrost",
        "stat_genheat_total_heating",
        "stat_genheat_total_hotwater",
        "stat_runtime_total_cooling",
        "stat_runtime_total_defrost",
        "stat_runtime_total_heating",
        "stat_runtime_total_hotwater",
    }
)

# Match only the corresponding measurement, not an arbitrary active Modbus
# connection. These are deduplication targets, not additional data aliases:
# do not substitute a Web reading into energy calculations or write paths.
# B38 / B42 are explicitly 1008 / 1030 in the iDM Modbus documentation;
# 4122 is heat-pump input power (which can also be prognostic on some models).
_WEB_MODBUS_DUPLICATE_VALUES: dict[str, str] = {
    "current_electrical_power": "power_consumption_hp",
    "flow_temperature": "hp_flow_temp",
    "flowmeter": "heat_sink_flow_rate",
    "heatstore_temperature": "storage_temp",
    "hotwater_temperature": "dhw_tapping_temp",
    "outside_air_temperature": "outdoor_temp",
    "return_temperature": "hp_return_temp",
    "water_temp_bottom": "dhw_temp_bottom",
    "water_temp_top": "dhw_temp_top",
    **{f"flow_temp_HK_{letter}": f"hc_{letter.lower()}_flow_temp" for letter in HEATING_CIRCUIT_LETTERS},
    **{f"room_temperature_HK_{letter}": f"hc_{letter.lower()}_room_temp" for letter in HEATING_CIRCUIT_LETTERS},
}

_WEB_VALUE_UNITS: dict[str, str] = {
    **{key: "°C" for key in _NAV10_OBSERVED if key != "nav10_hc_c_mode"},
    "airsource_temperature": "°C",
    "battery_voltage_central_unit": "V",
    "board_temperature": "°C",
    "cold_water_temperature": "°C",
    "condenser_pressure": "bar",
    "condenser_temperature": "°C",
    "current_electrical_power": "kW",
    "current_expected_power_cooling": "kW",
    "current_expected_power_heating": "kW",
    "current_expected_power_hotwater": "kW",
    "diff_temp_buffer_temp": "°C",
    "diff_temp_pump_signal": "%",
    "diff_temp_reference_temp": "°C",
    "evaporation_temperature": "°C",
    "evaporator_outlet_temperature": "°C",
    "flow_pump_percentage": "%",
    "flow_temperature": "°C",
    **{f"flow_temp_HK_{letter}": "°C" for letter in HEATING_CIRCUIT_LETTERS},
    **{f"room_temperature_HK_{letter}": "°C" for letter in HEATING_CIRCUIT_LETTERS},
    "flowmeter": "L/min",
    "heating_water_outlet_temperature": "°C",
    "hgl_mixer_signal": "V",
    "intermediate_flow_temperature": "°C",
    "intermediate_return_temperature": "°C",
    "heat_quantity_heating_today": "kWh",
    "heat_quantity_heating_total": "kWh",
    "heat_quantity_hotwater_today": "kWh",
    "heat_quantity_hotwater_total": "kWh",
    "hotgas_temperature": "°C",
    "hotwater_circulation_heat_quantity": "kWh",
    "hotwater_station_flowmeter": "L/min",
    "hotwater_station_pump_percentage": "%",
    "hotwater_tapping_heat_quantity": "kWh",
    "hotwater_temperature": "°C",
    "liquid_line_temperature": "°C",
    "loading_temperature": "°C",
    "return_temperature": "°C",
    "stat_runtime_total_heating": "h",
    "stat_runtime_total_cooling": "h",
    "stat_runtime_total_hotwater": "h",
    "stat_runtime_total_defrost": "h",
    "stat_genheat_total_heating": "kWh",
    "stat_genheat_total_cooling": "kWh",
    "stat_genheat_total_hotwater": "kWh",
    "stat_genheat_total_defrost": "kWh",
    "stat_elcons_total_heating": "kWh",
    "stat_elcons_total_cooling": "kWh",
    "stat_elcons_total_hotwater": "kWh",
    "stat_elcons_total_defrost": "kWh",
    "runtime_cooling_hours": "h",
    "runtime_defrosting_hours": "h",
    "runtime_heating_hours": "h",
    "runtime_hotwater_hours": "h",
    "runtime_second_heat_generator_hours": "h",
    "runtime_stage_1_hours": "h",
    "ventilator_voltage": "V",
    "verdamper_pressure": "bar",
}

# Keep these legacy web diagnostics unitless: older releases already created
# long-term statistics without a unit, and changing them to hours makes Home
# Assistant suppress statistics until the user repairs recorder metadata. Preserve
# their total-increasing state class so Home Assistant can continue long-term
# statistics for existing entities.
_WEB_LEGACY_UNITLESS_TOTAL_KEYS: frozenset[str] = frozenset({"controller_online_hours"})


def _web_metadata_value(metadata: object, attr: str) -> object:
    if isinstance(metadata, dict):
        return metadata.get(attr)
    return getattr(metadata, attr, None)


def _coerce_web_device_class(value: object) -> SensorDeviceClass | None:
    if value is None:
        return None
    try:
        return SensorDeviceClass(str(value))
    except ValueError:
        return None


def _coerce_web_state_class(value: object) -> SensorStateClass | None:
    if value is None:
        return None
    try:
        return SensorStateClass(str(value))
    except ValueError:
        return None


def _web_sensor_definition(key: str) -> WebSensorDefinition:
    metadata = WEB_VALUE_DESCRIPTIONS.get(key)
    preferred_unit = _web_metadata_value(metadata, "preferred_unit")
    unit = str(preferred_unit) if preferred_unit else _WEB_VALUE_UNITS.get(key)
    device_class = _coerce_web_device_class(_web_metadata_value(metadata, "device_class"))
    state_class = _coerce_web_state_class(_web_metadata_value(metadata, "state_class"))
    if device_class is None and state_class is None:
        device_class, state_class = infer_sensor_classes(key, unit)
    if unit == "h":
        state_class = SensorStateClass.TOTAL_INCREASING
    if key in _WEB_LEGACY_UNITLESS_TOTAL_KEYS:
        unit = None
        state_class = SensorStateClass.TOTAL_INCREASING
    if key.startswith("switch_cycles"):
        state_class = SensorStateClass.TOTAL_INCREASING
    enabled_by_default = _web_metadata_value(metadata, "enabled_by_default")
    entity_category = (
        EntityCategory.DIAGNOSTIC
        if key
        in {
            "dhw_status_info",
            "infosystem_notification_count",
            "infosystem_notifications",
            "myidm_id",
            "navigator_version",
            "software_version",
        }
        else None
    )
    return WebSensorDefinition(
        key=key,
        unit=unit,
        device_class=device_class,
        state_class=state_class,
        icon=get_icon_for_register(key, unit),
        entity_category=entity_category,
        enabled_by_default=bool(enabled_by_default) if enabled_by_default is not None else True,
    )


def _heating_circuit_value_names(letter: str) -> tuple[str, ...]:
    """Return the web value keys of one heating circuit."""
    return (f"mixer_heating_circuit{letter}", f"flow_temp_HK_{letter}")


def _web_heating_circuit_value_names(coordinator: IdmCoordinator) -> tuple[str, ...]:
    """Return the web value keys of every configured heating circuit.

    The Navigator only reports codes for circuits that exist, and circuits can
    be enabled long after the first setup, so these keys are derived from the
    current configuration instead of a static list.
    """
    names: list[str] = []
    for letter in active_heating_circuits(coordinator):
        names.extend(_heating_circuit_value_names(letter))
    return tuple(names)


def all_supported_web_value_names() -> frozenset[str]:
    """Return every Navigator web value key the integration can expose.

    Web values are filtered against static allowlists, so a key the API
    delivers but this set does not contain is discarded on every poll instead
    of becoming an entity. The cross-repo contract test compares this set
    against the value names `idm-heatpump-api` can produce.
    """
    names = {
        *_WEB_VALUE_NAMES,
        *_WEB_ONLY_EXTRA_VALUE_NAMES,
        *WEB_BINARY_VALUE_KEYS,
        *_WEB_ATTRIBUTE_VALUE_NAMES,
    }
    for letter in HEATING_CIRCUIT_LETTERS:
        names.update(_heating_circuit_value_names(letter))
    return frozenset(names)


def _is_confirmed_navigator_10(coordinator: IdmCoordinator) -> bool:
    """Return True when the coordinator is known to talk to a Navigator 10."""
    return (
        getattr(coordinator, "web_variant", None) == "nav10"
        or navigator_family(getattr(coordinator, "model_name", None)) == "navigator_10"
    )


def _web_sensor_definitions(coordinator: IdmCoordinator) -> list[WebSensorDefinition]:
    # A disabled entity can narrow the poll after setup; it does not remove its
    # register from the configured model. Keep the existing identity in that case.
    modbus_register_names = {reg.name for reg in coordinator.active_registers} | set(
        getattr(coordinator, "register_map_names", ())
    )
    has_modbus = getattr(coordinator, "update_interval", None) is not None and len(modbus_register_names) > 0
    is_nav10 = _is_confirmed_navigator_10(coordinator)
    variant = getattr(coordinator, "web_variant", None)
    is_nav20 = variant == "nav20" or (
        variant is None and navigator_family(getattr(coordinator, "model_name", None)) == "navigator_20"
    )
    differential = configured_differential_circuits(coordinator)
    configured_circuits = frozenset(active_heating_circuits(coordinator))
    definitions = []
    seen: set[str] = set()
    for key in (
        *_WEB_VALUE_NAMES,
        *_web_heating_circuit_value_names(coordinator),
        *_WEB_ONLY_EXTRA_VALUE_NAMES,
    ):
        if key in seen:
            continue
        if not web_value_allowed(key, differential):
            continue
        if key in HOTWATER_STATION_VALUE_KEYS and hotwater_station_absent(coordinator.web_supplement):
            continue
        seen.add(key)
        if key in WEB_BINARY_VALUE_KEYS:
            continue
        if is_nav10 and key in _WEB_NAV20_STAT_VALUE_NAMES:
            continue
        if key in _NAV10_OBSERVED:
            supplement = coordinator.web_supplement
            if not is_nav10 or supplement is None or key not in supplement.sensor_values:
                continue
            if has_modbus and _NAV10_OBSERVED[key] in modbus_register_names:
                continue
            if key.startswith("nav10_hc_c_") and "c" in differential:
                continue
        if key in _NAV20_OBSERVED:
            supplement = coordinator.web_supplement
            if not is_nav20 or supplement is None or key not in supplement.sensor_values:
                continue
            if has_modbus and _NAV20_OBSERVED[key] in modbus_register_names:
                continue
        if key in _NAV20_WEB_SETPOINTS:
            if not is_nav20:
                continue
            if key.startswith("nav20_hc_a_") and "a" in differential:
                continue
            if has_modbus and _NAV20_WEB_SETPOINTS[key] in modbus_register_names:
                continue
        if key in modbus_register_names:
            continue
        if has_modbus and key in _WEB_MODBUS_DUPLICATE_VALUES:
            if _WEB_MODBUS_DUPLICATE_VALUES[key] in modbus_register_names:
                continue
            # The Navigator 2.0 flowmeter has no B2 counterpart in its map.
            # Do not hide it, or another unmatched reading, merely because
            # some Modbus registers exist. Unconfigured circuits without any
            # Web evidence should not gain phantom room/flow sensors.
            if key.startswith(("flow_temp_HK_", "room_temperature_HK_")) and key[-1] not in configured_circuits:
                supplement = coordinator.web_supplement
                if supplement is None or key not in supplement.sensor_values:
                    continue
        definitions.append(_web_sensor_definition(key))
    return sorted(definitions, key=_web_sensor_sort_key)


def _web_sensor_sort_key(definition: WebSensorDefinition) -> tuple[int, int, str]:
    """Order web sensors inside their functional block.

    The visible name is a translation now, so the stable value key decides the
    order inside a block instead of a language-dependent label.
    """
    category_rank = 2 if definition.entity_category == EntityCategory.DIAGNOSTIC else 1
    return (entity_order_group(definition.key), category_rank, definition.key.casefold())


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: IdmCoordinator = entry.runtime_data.coordinator
    integration = await async_get_integration(hass, DOMAIN)
    versions = await async_runtime_versions(integration.manifest.get("version"))
    entities: list[
        IdmSensor
        | IdmCalculatedSensor
        | IdmWebSensor
        | IdmWebDemandReasonSensor
        | IdmWebControllerClockSensor
        | WebSystemSensorEntity
        | IdmTimeProgramLevelSensor
        | ConnectionSensorEntity
        | IdmApiVersionSensor
        | IdmCommunicationDiagnosticSensor
        | IdmOperationSensor
        | IdmHealthReportSensor
        | IdmWinterReadinessSensor
        | IdmHealthScoreSensor
        | IdmMaintenanceSensor
        | IdmConfigDriftSensor
        | IdmEnergyStatisticsSensor
        | ComfortAdvisorySensor
        | IdmAiReportSensor
        | IdmAiMetricSensor
        | IdmAdvisorStatusSensor
        | IdmAdvisorRecommendationSensor
        | AdvisorProducerEntity
        | IdmTelemetryFirmwareSensor
        | IdmFirmwareStatusSensor
        | IdmTelemetryStatusSensor
    ] = []
    if entry.options.get(CONF_AI_ADVISOR, False) is True:
        await async_ensure_analysis(hass, entry, coordinator)
        advisor = AiAdvisor(hass, entry, coordinator)
        await advisor.async_load()
        entry.runtime_data.ai_advisor = advisor
        # Collection and scheduling are entry-level features: they must keep
        # running when the user disables the report sensor entity.
        entry.async_on_unload(coordinator.async_add_listener(advisor.observe))
        advisor.observe()
        advisor.start()
        entities.append(IdmAiReportSensor(coordinator, advisor))
        entities.extend(IdmAiMetricSensor(coordinator, advisor, key) for key in AI_METRICS)
    entities += [
        IdmSensor(coordinator, desc_info["register"], desc_info["description"])
        for desc_info in sort_entity_descriptions(coordinator.sensor_descriptions)
        if should_add_entity(coordinator, desc_info["register"])
        and not (
            desc_info["register"].enum_options
            and desc_info["register"].datatype == DataType.UCHAR
            and desc_info["register"].writable
        )
    ]
    if entry.options.get(CONF_FEATURE_PROFILE, DEFAULT_FEATURE_PROFILE) == FEATURE_PROFILE_SMART:
        entities += calculated_sensor_entities(coordinator)
        entities += operation_sensor_entities(
            coordinator,
            runtime_operation_analysis(entry.runtime_data),
        )
        entities += energy_statistics_entities(coordinator)
        entities += predictive_advisor_sensor_entities(
            coordinator,
            runtime_predictive_advisor(entry.runtime_data),
        )
        entities += predictive_advisor_producer_entities(
            coordinator,
            runtime_predictive_advisor(entry.runtime_data),
            runtime_advisor_engine(entry.runtime_data),
            design_outdoor_temp_c=float(
                entry.options.get(CONF_ADVISOR_DESIGN_OUTDOOR_TEMP, DEFAULT_ADVISOR_DESIGN_OUTDOOR_TEMP)
            ),
            rated_power_kw=float(entry.options.get(CONF_ADVISOR_RATED_POWER_KW, DEFAULT_ADVISOR_RATED_POWER_KW)),
        )
        circuit = str(entry.options.get(CONF_COMFORT_SCHEDULE_CIRCUIT, "a")).lower()
        if entry.options.get(CONF_HEATING_CURVE_ASSISTANT, DEFAULT_HEATING_CURVE_ASSISTANT):
            entities.append(heating_curve_advisory(coordinator, circuit))
        weather_entity = str(entry.options.get(CONF_WEATHER_ENTITY, DEFAULT_WEATHER_ENTITY)).strip()
        if entry.options.get(CONF_WEATHER_PREHEAT, DEFAULT_WEATHER_PREHEAT) and weather_entity:
            entities.append(
                weather_preheat_advisory(
                    hass,
                    coordinator,
                    weather_entity,
                    float(
                        entry.options.get(
                            CONF_WEATHER_PREHEAT_THRESHOLD,
                            DEFAULT_WEATHER_PREHEAT_THRESHOLD,
                        )
                    ),
                )
            )
        entities += differential_temperature_entities(coordinator)
    if getattr(coordinator, "web_enabled", False) is True:
        entities += [IdmWebSensor(coordinator, definition) for definition in _web_sensor_definitions(coordinator)]
        entities += web_demand_reason_sensor_entities(coordinator)
        entities += web_status_sensor_entities(coordinator)
        entities += web_system_sensor_entities(coordinator)
        # The time-program level sensors join through the observer's factory:
        # usually nothing has been read at this point, and the entities
        # appear after the observer's first successful refresh.
        register_time_program_level_sensor_factory(entry, coordinator, async_add_entities)
    entities.append(IdmApiVersionSensor(coordinator, versions))
    entities += connection_sensor_entities(coordinator)
    entities += firmware_sensor_entities(hass, entry, coordinator)
    entities += telemetry_status_sensor_entities(hass, entry, coordinator)
    entities += maintenance_sensor_entities(coordinator)
    entities += config_drift_sensor_entities(coordinator)
    if entry.options.get(CONF_COMMUNICATION_DIAGNOSTICS, False):
        entities += _communication_diagnostic_entities(coordinator)
    if entry.options.get(CONF_FEATURE_PROFILE, DEFAULT_FEATURE_PROFILE) == FEATURE_PROFILE_SMART and entry.options.get(
        CONF_HEALTH_MONITOR, DEFAULT_HEALTH_MONITOR
    ):
        entities += health_report_entities(
            coordinator,
            runtime_operation_analysis(entry.runtime_data),
        )
        entities += health_score_entities(
            coordinator,
            runtime_operation_analysis(entry.runtime_data),
        )
    if getattr(entry, "options", {}).get("bridge_diagnostics") is True:
        from .bridge_entities import FIELDS, BridgeSensor

        async_add_entities([BridgeSensor(entry, key) for key in FIELDS])
    async_add_entities(entities)


#: Translation keys of the controller time-program level sensors, per kind.
#: The kind-to-key table lives once in ``time_programs`` and is shared with
#: the calendar platform and the observer.
_LEVEL_SENSOR_KEYS = LEVEL_SENSOR_ENTITY_KEYS

#: Reported level options per program kind; "other" covers unconfirmed levels.
_LEVEL_SENSOR_OPTIONS: dict[str, list[str]] = {
    KIND_HEATING: ["reduced", "normal", "comfort", "other"],
    KIND_HOT_WATER: ["off", "charging", "boost", "other"],
    KIND_CIRCULATION: ["off", "on", "other"],
    KIND_GRID_LOCK: ["off", "on", "other"],
}


class _LevelSensorFactory:
    """Add one level-sensor entity per program slug, exactly once.

    At sensor-platform setup the observer has usually read nothing yet (its
    first read runs on the first per-minute tick), so the platform registers
    this factory on the observer and the entities appear after the first
    successful refresh.
    """

    def __init__(
        self,
        observer: TimeProgramObserver,
        coordinator: IdmCoordinator,
        async_add_entities: AddEntitiesCallback,
    ) -> None:
        self._observer = observer
        self._coordinator = coordinator
        self._async_add_entities = async_add_entities
        self._known: set[str] = set()

    def add_programs(self, programs: tuple[TimeProgram, ...]) -> None:
        """Add level sensors for programs whose slug was not added yet."""
        new_programs = [program for program in programs if program.slug not in self._known]
        if not new_programs:
            return
        for program in programs:
            self._known.add(program.slug)
        self._async_add_entities(
            [IdmTimeProgramLevelSensor(self._coordinator, self._observer, program) for program in new_programs]
        )


def register_time_program_level_sensor_factory(
    entry: ConfigEntry,
    coordinator: IdmCoordinator,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Wire the deferred level-sensor factory onto the time-program observer.

    Programs the observer has already read are added at once; programs a
    later successful read discovers join through the observer's factory.
    The factories are released when the observer is released at entry
    unload, so no entity is added to an unloaded platform.
    """
    observer: TimeProgramObserver | None = getattr(entry.runtime_data, "time_program_observer", None)
    if observer is None or entry.options.get(CONF_WEB_TIME_PROGRAMS, DEFAULT_WEB_TIME_PROGRAMS) is not True:
        return
    factory = _LevelSensorFactory(observer, coordinator, async_add_entities)
    observer.set_level_sensor_factory(factory.add_programs)
    factory.add_programs(observer.programs)


class IdmTimeProgramLevelSensor(IdmCoordinatorEntityBase, SensorEntity):
    """Read-only level of one controller time program (Navigator 10 web).

    The state is the program level active right now, per the controller's
    own half-hour program; attributes expose the next change and make the
    read-only, controller-sourced nature explicit.
    """

    _attr_icon = "mdi:calendar-clock"

    def __init__(self, coordinator: IdmCoordinator, observer: TimeProgramObserver, program: TimeProgram) -> None:
        super().__init__(coordinator)
        self._observer = observer
        self._program_name = program.name
        self._unsub_observer: Callable[[], None] | None = None
        entry_id = observer.entry.entry_id
        self._attr_unique_id = build_entity_unique_id(entry_id, f"web_time_program_level_{program.slug}")
        self._attr_options = _LEVEL_SENSOR_OPTIONS.get(program.kind, ["other"])
        if program.kind == KIND_HEATING and program.circuit:
            self._attr_translation_placeholders = {"circuit": program.circuit}
        self.entity_description = SensorEntityDescription(
            key=f"web_time_program_level_{program.slug}",
            translation_key=_LEVEL_SENSOR_KEYS.get(program.kind),
            device_class=SensorDeviceClass.ENUM,
            icon="mdi:calendar-clock",
        )

    def _program(self) -> TimeProgram | None:
        """Return the current parse of this program, ``None`` when it is gone."""
        return next(
            (program for program in self._observer.programs if program.name == self._program_name),
            None,
        )

    async def async_added_to_hass(self) -> None:
        """Subscribe to the observer so a refreshed parse re-renders at once."""
        await super().async_added_to_hass()
        self._unsub_observer = self._observer.add_listener(self._handle_time_program_update)

    async def async_will_remove_from_hass(self) -> None:
        """Drop the observer subscription with the entity."""
        if self._unsub_observer is not None:
            self._unsub_observer()
            self._unsub_observer = None

    def _handle_time_program_update(self) -> None:
        """Re-render after the observer read the programs again."""
        if getattr(self, "hass", None) is not None:
            self.async_write_ha_state()

    @property
    def available(self) -> bool:
        """Levels exist after the first successful read; a stale read stays shown.

        When the controller no longer serves this program (a firmware renamed
        it), the sensor becomes unavailable instead of showing a stale level.
        """
        return super().available and self._observer.last_success is not None and self._program() is not None

    @property
    def native_value(self) -> str | None:
        program = self._program()
        if program is None:
            return None
        return level_key(program, level_at(program, dt_util.now()))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        program = self._program()
        if program is None:
            return {}
        now = dt_util.now()
        change = next_change(program, now)
        return {
            "level": level_at(program, now),
            "next_level": change[1] if change else None,
            "next_change": dt_util.as_local(change[0]).isoformat() if change else None,
            "program": program.name,
            "param": program.param,
            "weekly": program.weekly,
            "slot_minutes": 30,
            "stale": self._observer.is_stale(now),
            "last_error": self._observer.last_error,
            "source": "controller",
            "write_actions": False,
        }


class IdmApiVersionSensor(IdmCoordinatorEntityBase, SensorEntity):
    """Diagnostic entity exposing the installed local API/runtime versions."""

    _attr_available = True

    def __init__(self, coordinator: IdmCoordinator, versions: RuntimeVersions) -> None:
        super().__init__(coordinator)
        self._versions = versions
        entry_id = coordinator.config_entry.entry_id  # type: ignore[union-attr]
        self._attr_unique_id = build_entity_unique_id(entry_id, "idm_api_version")
        self.entity_description = SensorEntityDescription(
            key="idm_api_version",
            translation_key="idm_api_version",
            icon="mdi:package-variant-closed",
            entity_category=EntityCategory.DIAGNOSTIC,
        )

    @property
    def available(self) -> bool:
        """Version metadata remains available when device polling fails."""
        return True

    @property
    def native_value(self) -> str:
        return self._versions.api

    @property
    def extra_state_attributes(self) -> dict[str, str]:
        return {
            "integration_version": self._versions.integration,
            "modbus_connection_version": self._versions.modbus_connection,
            "tmodbus_version": self._versions.tmodbus,
            "home_assistant_version": self._versions.home_assistant,
            "python_version": self._versions.python,
        }


class IdmCommunicationDiagnosticSensor(IdmCoordinatorEntityBase, SensorEntity):
    """Diagnostic sensor exposing coordinator communication metrics."""

    _attr_available = True

    def __init__(
        self,
        coordinator: IdmCoordinator,
        key: str,
        *,
        icon: str,
        value_fn: Callable[[IdmCoordinator], Any],
        native_unit_of_measurement: str | None = None,
        device_class: SensorDeviceClass | None = None,
        state_class: SensorStateClass | None = None,
        attributes_fn: Callable[[IdmCoordinator], dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(coordinator)
        self._value_fn = value_fn
        self._attributes_fn = attributes_fn
        entry_id = coordinator.config_entry.entry_id  # type: ignore[union-attr]
        self._attr_unique_id = build_entity_unique_id(entry_id, key)
        self.entity_description = SensorEntityDescription(
            key=key,
            translation_key=key,
            icon=icon,
            native_unit_of_measurement=native_unit_of_measurement,
            device_class=device_class,
            state_class=state_class,
            entity_category=EntityCategory.DIAGNOSTIC,
        )

    @property
    def available(self) -> bool:
        """Communication diagnostics remain visible after a failed poll."""
        return True

    @property
    def native_value(self) -> Any:
        return self._value_fn(self.coordinator)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self._attributes_fn is not None:
            return self._attributes_fn(self.coordinator)
        if self.entity_description.key != "modbus_consecutive_failures":
            return None
        statistics = self.coordinator.poll_statistics
        return {
            "total_polls": statistics.total_polls,
            "total_failures": statistics.total_failures,
        }


def _communication_diagnostic_entities(coordinator: IdmCoordinator) -> list[IdmCommunicationDiagnosticSensor]:
    return [
        IdmCommunicationDiagnosticSensor(
            coordinator,
            "modbus_last_success",
            icon="mdi:clock-check-outline",
            device_class=SensorDeviceClass.TIMESTAMP,
            value_fn=lambda item: item.poll_statistics.last_success,
        ),
        IdmCommunicationDiagnosticSensor(
            coordinator,
            "modbus_poll_duration",
            icon="mdi:timer-outline",
            native_unit_of_measurement="s",
            device_class=SensorDeviceClass.DURATION,
            state_class=SensorStateClass.MEASUREMENT,
            value_fn=lambda item: (
                round(duration, 3) if (duration := item.poll_statistics.last_duration) is not None else None
            ),
        ),
        IdmCommunicationDiagnosticSensor(
            coordinator,
            "modbus_consecutive_failures",
            icon="mdi:alert-circle-outline",
            state_class=SensorStateClass.MEASUREMENT,
            value_fn=lambda item: item.poll_statistics.consecutive_failures,
        ),
        IdmCommunicationDiagnosticSensor(
            coordinator,
            "modbus_active_registers",
            icon="mdi:format-list-checks",
            state_class=SensorStateClass.MEASUREMENT,
            value_fn=lambda item: item.poll_statistics.planned_registers,
        ),
        IdmCommunicationDiagnosticSensor(
            coordinator,
            "modbus_request_metrics",
            icon="mdi:chart-timeline-variant",
            native_unit_of_measurement="s",
            device_class=SensorDeviceClass.DURATION,
            state_class=SensorStateClass.MEASUREMENT,
            value_fn=lambda item: _request_metrics_median(item),
            attributes_fn=lambda item: item.request_metrics,
        ),
    ]


def _request_metrics_median(coordinator: IdmCoordinator) -> float | None:
    """Median request duration over the recorded window, or ``None`` empty.

    Kept as a helper so the sensor stays declarative and the fallback for
    uninstrumented clients (web-only entries) lives in one place.
    """
    metrics = coordinator.request_metrics
    durations = metrics.get("duration_seconds")
    if isinstance(durations, dict):
        median = durations.get("median")
        if isinstance(median, (int, float)):
            return float(median)
    return None


class IdmSensor(IdmEntity, SensorEntity):
    def __init__(
        self,
        coordinator: IdmCoordinator,
        reg: RegisterDef,
        entity_desc: EntityDescription,
    ) -> None:
        super().__init__(coordinator, reg, entity_desc)
        # Cache enum lookups: the register name never changes after setup, so
        # avoid re-running regex matches on every state update (mirrors IdmSelect).
        self._enum_slug_map, _ = get_slug_map_and_key(reg.name)
        if entity_desc.translation_key == "hc_differential_status" and self._enum_slug_map is not None:
            self._enum_slug_map = {0: "off", 1: "heating", 2: "cooling", 255: "standby"}
        self._enum_bitflag_labels = get_bitflag_de_labels(reg.name)
        self._reported_unmapped_values: set[int] = set()

    @property
    def native_value(self) -> str | float | int | None:
        if not self.coordinator.data:
            return None
        value = self.coordinator.data.get(self._register.name)
        if value is None:
            return None
        if self._register.name == "internal_message":
            return format_internal_message(value)
        if self._register.name == "error_number":
            # The vendor database label when the code is known, the plain
            # number otherwise (the database has no entry for "no error").
            return format_error_number(value) or _as_sensor_state(value)
        if self._register.enum_options:
            try:
                int_value = int(value)
            except (TypeError, ValueError, OverflowError):
                return _as_sensor_state(value)
            if self._register.datatype == DataType.BITFLAG:
                return _decode_bitflag(int_value, self._enum_bitflag_labels or self._register.enum_options)
            if self._enum_slug_map is not None:
                slug = self._enum_slug_map.get(int_value)
                if slug is None:
                    self._report_unmapped_enum_value(int_value)
                    return None
                return slug
            label = self._register.enum_options.get(int_value)
            if label is None:
                # A value outside the declared options is not a state this
                # sensor may report: with device_class "enum" Home Assistant
                # rejects it and logs an error on every single update. The raw
                # value stays reachable as an attribute for bug reports.
                self._report_unmapped_enum_value(int_value)
                return None
            return label
        return _as_sensor_state(value)

    def _report_unmapped_enum_value(self, value: int) -> None:
        """Log a value the register map does not describe, once per value.

        A firmware that answers with an undocumented state is worth a bug
        report against the register map, but it repeats on every poll, so it is
        reported once per value and at debug level.
        """
        if value in self._reported_unmapped_values:
            return
        self._reported_unmapped_values.add(value)
        _LOGGER.debug(
            "IDM register %s reported the undocumented value %s; the sensor stays unknown until "
            "the register map describes it",
            self._register.name,
            value,
        )

    @property
    def extra_state_attributes(self) -> dict[str, str | int | bool] | None:
        if self._register.name in ("internal_message", "error_number"):
            if not self.coordinator.data:
                return None
            value = self.coordinator.data.get(self._register.name)
            if value is None:
                return None
            try:
                message_code = int(value)
            except (TypeError, ValueError, OverflowError):
                return None
            attributes: dict[str, str | int | bool] = {}
            if self._register.name == "internal_message":
                message_text = internal_message_text(value)
                if message_text is not None:
                    attributes["message_code"] = message_code
                    attributes["message_text"] = message_text
            else:
                error_text = error_number_text(value)
                if error_text is not None:
                    attributes["error_code"] = message_code
                    attributes["error_text"] = error_text
            # The vendor's warning flag and remediation texts, where shipped.
            attributes.update(error_code_attributes(value) or {})
            return attributes or None
        # An undocumented enum value cannot be the state, but keeping the raw
        # number reachable is what makes such a report actionable.
        if self._register.enum_options and self.coordinator.data:
            raw = self.coordinator.data.get(self._register.name)
            try:
                raw_int = int(raw)  # type: ignore[arg-type]
            except (TypeError, ValueError, OverflowError):
                return None
            if raw_int in self._reported_unmapped_values:
                return {"raw_value": raw_int}
        return None


class IdmWebSensor(IdmCoordinatorEntityBase, SensorEntity):
    """Sensor backed by optional local Navigator web data."""

    def __init__(self, coordinator: IdmCoordinator, definition: WebSensorDefinition) -> None:
        super().__init__(coordinator)
        self._definition = definition
        entity_key = f"web_{definition.key}"
        entry_id = coordinator.config_entry.entry_id  # type: ignore[union-attr]
        self._attr_unique_id = build_entity_unique_id(entry_id, entity_key)
        translation_key, placeholders = web_translation_for_value(definition.key)
        if placeholders:
            self._attr_translation_placeholders = placeholders
        self.entity_description = SensorEntityDescription(
            key=entity_key,
            translation_key=translation_key,
            native_unit_of_measurement=definition.unit,
            device_class=definition.device_class,
            state_class=definition.state_class,
            icon=definition.icon,
            entity_category=definition.entity_category,
            entity_registry_enabled_default=definition.enabled_by_default,
        )

    @property
    def device_info(self) -> Any:
        return build_subdevice_info(self.coordinator, self._definition.key) or build_device_info(self.coordinator)

    @property
    def available(self) -> bool:
        # Web sensors are refreshed independently of Modbus. Do not gate on
        # CoordinatorEntity.available / last_update_success, or a Modbus outage
        # would hide still-valid local web values.
        web_supplement = self.coordinator.web_supplement
        if web_supplement is None:
            return False
        if self._definition.key == "navigator_version":
            return bool(web_supplement.navigator_version)
        entry = web_supplement.sensor_values.get(self._definition.key)
        # A placeholder ("---") means the web page itself has no value for
        # this slot right now — unavailable, not a text state on a numeric
        # sensor (issue #532).
        return entry is not None and entry.native_value is not None

    @property
    def native_value(self) -> str | float | None:
        web_supplement = self.coordinator.web_supplement
        if web_supplement is None:
            return None
        if self._definition.key == "navigator_version":
            return web_supplement.navigator_version
        value = web_supplement.sensor_values.get(self._definition.key)
        if value is None:
            return None
        return value.native_value

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """The heat pump model rides on the controller identity.

        Firmware T_NAV10_20.24-1580 (installed 2026-09-29) removed the model
        row from the Navigator 10 sensor page - live-verified, no other
        accessible frame carries it - so a model entity could never gain a
        value there and only showed as unavailable noise. Where firmware
        still delivers the row (Navigator 2.0 web, older Navigator 10
        firmware) the value stays visible as this attribute.
        """
        if self._definition.key != "navigator_version":
            return {}
        web_supplement = self.coordinator.web_supplement
        if web_supplement is None or web_supplement.heatpump_model is None:
            return {}
        return {"heatpump_model": web_supplement.heatpump_model}
