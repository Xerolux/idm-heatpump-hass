"""Configuration areas, shared validation and per-entry defaults."""

from __future__ import annotations

# IDM Heatpump for Home Assistant
# © 2026 Xerolux — unofficial community integration for IDM Navigator 2.0 / 10 heat pumps
# Created by Xerolux | https://github.com/Xerolux/idm-heatpump-hass
# SPDX-License-Identifier: MIT
from collections.abc import Awaitable, Callable, Mapping
from typing import Any

from homeassistant import config_entries
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.data_entry_flow import section
from homeassistant.helpers.selector import (
    BooleanSelector,
    BooleanSelectorConfig,
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
)

from .ai_advisor import (
    AI_EXTRA_DEFAULTS,
    CONF_AI_INTERVAL,
    CONF_AI_LANGUAGE,
    CONF_AI_LEARNING,
    CONF_AI_MODEL,
    CONF_AI_NOTIFICATIONS,
    CONF_AI_SCHEDULE_REPORT,
    CONF_AI_STORAGE,
    CONF_AI_UNVERIFIED_TEXT,
    CONF_AI_URL,
    DEFAULT_AI_MODEL,
    AdvisorError,
    validate_settings,
)
from .ai_cloud import (
    CLOUD_KEYS,
    CONF_AI_CLOUD_CONSENT,
    CONF_AI_CLOUD_LIMIT,
    CONF_AI_CLOUD_MODEL,
    CONF_AI_PROVIDER,
    CONF_AI_TASK_ENTITY,
    validate_cloud,
)
from .comfort_scheduler import parse_schedule_rows
from .config_flow_schemas import (
    _OPTIONS_SECTION_KEYS,
    _build_options_schema,
    _entity_field_prefill,
)
from .const import (
    CONF_ADVISOR_DESIGN_OUTDOOR_TEMP,
    CONF_ADVISOR_PV_FORECAST_ENTITY,
    CONF_ADVISOR_RATED_POWER_KW,
    CONF_ADVISOR_ROOM_TEMP_ENTITIES,
    CONF_AI_ADVISOR,
    CONF_COMFORT_SCHEDULE,
    CONF_COMFORT_SCHEDULE_CIRCUIT,
    CONF_COMFORT_SCHEDULE_END,
    CONF_COMFORT_SCHEDULE_EXCLUSIVE,
    CONF_COMFORT_SCHEDULE_START,
    CONF_COMFORT_SCHEDULE_TARGET,
    CONF_COMFORT_WINDOWS,
    CONF_COMMUNICATION_DIAGNOSTICS,
    CONF_CONNECTION_MODE,
    CONF_CYCLING_CRITICAL_RUN_MINUTES,
    CONF_CYCLING_STARTS_PER_DAY,
    CONF_CYCLING_STARTS_PER_HOUR,
    CONF_DEVICE_HIERARCHY,
    CONF_DIFFERENTIAL_CIRCUITS,
    CONF_DYNAMIC_PRICE_ENTITY,
    CONF_EEPROM_WRITE_INTERVAL,
    CONF_ENABLE_CASCADE,
    CONF_ENERGY_CO2_FACTOR,
    CONF_ENERGY_MANAGER,
    CONF_ENERGY_MANAGER_COOLDOWN,
    CONF_ENERGY_MANAGER_EXCLUSIVE,
    CONF_ENERGY_MANAGER_MIN_SOC,
    CONF_ENERGY_MANAGER_MIN_SURPLUS,
    CONF_ENERGY_MANAGER_TARGET,
    CONF_ENERGY_MANAGER_TIMEOUT,
    CONF_ENERGY_MIN_PERIOD_KWH,
    CONF_ENERGY_PRICE,
    CONF_EXTERNAL_POWER_BATTERY_SIGN,
    CONF_EXTERNAL_POWER_FORWARDING,
    CONF_EXTERNAL_POWER_FORWARDING_ENTITIES,
    CONF_EXTERNAL_POWER_GRID_SIGN,
    CONF_EXTERNAL_POWER_PV_ZERO_WORKAROUND,
    CONF_FEATURE_PROFILE,
    CONF_HEALTH_MONITOR,
    CONF_HEATING_CIRCUITS,
    CONF_HEATING_CURVE_ASSISTANT,
    CONF_HIDE_UNUSED,
    CONF_HUMIDITY_FORWARDING,
    CONF_HUMIDITY_FORWARDING_ENTITY,
    CONF_HUMIDITY_FORWARDING_INTERVAL,
    CONF_HUMIDITY_FORWARDING_TOLERANCE,
    CONF_KNX_BASE_ADDRESS,
    CONF_KNX_BRIDGE,
    CONF_KNX_GROUPS,
    CONF_KNX_OVERRIDES,
    CONF_KNX_RECEIVE,
    CONF_KNX_RESEND_INTERVAL,
    CONF_KNX_RESPOND_TO_READ,
    CONF_KNX_SEND,
    CONF_KNX_TOLERANCE,
    CONF_LEGIONELLA_HOLD_MINUTES,
    CONF_LEGIONELLA_TEMPERATURE,
    CONF_MAINTENANCE_INTERVAL_HOURS,
    CONF_MODBUS_CONNECT_DELAY,
    CONF_MODBUS_MAX_RETRIES,
    CONF_MODBUS_MESSAGE_SPACING,
    CONF_MODBUS_TIMEOUT,
    CONF_POLLING_JITTER,
    CONF_PREDICTIVE_ADVISOR,
    CONF_REFERENCE_HEATER_EFFICIENCY,
    CONF_REFERENCE_HEATER_FUEL,
    CONF_REFERENCE_HEATER_PRICE,
    CONF_ROOM_TEMP_FORWARDING,
    CONF_ROOM_TEMP_FORWARDING_ENTITIES,
    CONF_ROOM_TEMP_FORWARDING_INTERVAL,
    CONF_ROOM_TEMP_FORWARDING_OFFSETS,
    CONF_ROOM_TEMP_FORWARDING_SEASON_END_DAY,
    CONF_ROOM_TEMP_FORWARDING_SEASON_END_MONTH,
    CONF_ROOM_TEMP_FORWARDING_SEASON_START_DAY,
    CONF_ROOM_TEMP_FORWARDING_SEASON_START_MONTH,
    CONF_ROOM_TEMP_FORWARDING_TOLERANCE,
    CONF_SCAN_INTERVAL,
    CONF_SEASON_START_MONTH,
    CONF_SETUP_LEVEL,
    CONF_SHORT_CYCLE_MINUTES,
    CONF_SOLAR_THERMAL,
    CONF_STORAGE_TEMP_FORWARDING,
    CONF_STORAGE_TEMP_FORWARDING_ENTITIES,
    CONF_STORAGE_TEMP_FORWARDING_INTERVAL,
    CONF_STORAGE_TEMP_FORWARDING_TOLERANCE,
    CONF_WEATHER_ENTITY,
    CONF_WEATHER_PREHEAT,
    CONF_WEATHER_PREHEAT_THRESHOLD,
    CONF_WEB_ENABLED,
    CONF_WEB_SCAN_INTERVAL,
    CONF_WEB_TIME_PROGRAM_CALENDARS,
    CONF_WEB_TIME_PROGRAMS,
    CONF_WRITE_COOLDOWN,
    CONF_WRITE_PROTECTION,
    CONF_ZONE_COUNT,
    CONF_ZONE_ROOMS,
    DEFAULT_ADVISOR_DESIGN_OUTDOOR_TEMP,
    DEFAULT_ADVISOR_RATED_POWER_KW,
    DEFAULT_COMFORT_SCHEDULE,
    DEFAULT_COMFORT_SCHEDULE_CIRCUIT,
    DEFAULT_COMFORT_SCHEDULE_END,
    DEFAULT_COMFORT_SCHEDULE_EXCLUSIVE,
    DEFAULT_COMFORT_SCHEDULE_START,
    DEFAULT_COMFORT_SCHEDULE_TARGET,
    DEFAULT_COMMUNICATION_DIAGNOSTICS,
    DEFAULT_CONNECTION_MODE,
    DEFAULT_CYCLING_CRITICAL_RUN_MINUTES,
    DEFAULT_CYCLING_STARTS_PER_DAY,
    DEFAULT_CYCLING_STARTS_PER_HOUR,
    DEFAULT_DEVICE_HIERARCHY,
    DEFAULT_EEPROM_WRITE_INTERVAL,
    DEFAULT_ENABLE_CASCADE,
    DEFAULT_ENERGY_CO2_FACTOR,
    DEFAULT_ENERGY_MANAGER,
    DEFAULT_ENERGY_MANAGER_COOLDOWN,
    DEFAULT_ENERGY_MANAGER_EXCLUSIVE,
    DEFAULT_ENERGY_MANAGER_MIN_SOC,
    DEFAULT_ENERGY_MANAGER_MIN_SURPLUS,
    DEFAULT_ENERGY_MANAGER_TARGET,
    DEFAULT_ENERGY_MANAGER_TIMEOUT,
    DEFAULT_ENERGY_MIN_PERIOD_KWH,
    DEFAULT_ENERGY_PRICE,
    DEFAULT_EXTERNAL_POWER_BATTERY_SIGN,
    DEFAULT_EXTERNAL_POWER_FORWARDING,
    DEFAULT_EXTERNAL_POWER_GRID_SIGN,
    DEFAULT_EXTERNAL_POWER_PV_ZERO_WORKAROUND,
    DEFAULT_FEATURE_PROFILE,
    DEFAULT_HEALTH_MONITOR,
    DEFAULT_HEATING_CURVE_ASSISTANT,
    DEFAULT_HIDE_UNUSED,
    DEFAULT_HUMIDITY_FORWARDING,
    DEFAULT_HUMIDITY_FORWARDING_INTERVAL,
    DEFAULT_HUMIDITY_FORWARDING_TOLERANCE,
    DEFAULT_KNX_BASE_ADDRESS,
    DEFAULT_KNX_BRIDGE,
    DEFAULT_KNX_RECEIVE,
    DEFAULT_KNX_RESEND_INTERVAL,
    DEFAULT_KNX_RESPOND_TO_READ,
    DEFAULT_KNX_SEND,
    DEFAULT_KNX_TOLERANCE,
    DEFAULT_LEGIONELLA_HOLD_MINUTES,
    DEFAULT_LEGIONELLA_TEMPERATURE,
    DEFAULT_MAINTENANCE_INTERVAL_HOURS,
    DEFAULT_MODBUS_CONNECT_DELAY,
    DEFAULT_MODBUS_MAX_RETRIES,
    DEFAULT_MODBUS_MESSAGE_SPACING,
    DEFAULT_MODBUS_TIMEOUT,
    DEFAULT_POLLING_JITTER,
    DEFAULT_PREDICTIVE_ADVISOR,
    DEFAULT_REFERENCE_HEATER_EFFICIENCY,
    DEFAULT_REFERENCE_HEATER_FUEL,
    DEFAULT_REFERENCE_HEATER_PRICE,
    DEFAULT_ROOM_TEMP_FORWARDING,
    DEFAULT_ROOM_TEMP_FORWARDING_INTERVAL,
    DEFAULT_ROOM_TEMP_FORWARDING_TOLERANCE,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_SEASON_START_MONTH,
    DEFAULT_SHORT_CYCLE_MINUTES,
    DEFAULT_SOLAR_THERMAL,
    DEFAULT_STORAGE_TEMP_FORWARDING,
    DEFAULT_STORAGE_TEMP_FORWARDING_INTERVAL,
    DEFAULT_STORAGE_TEMP_FORWARDING_TOLERANCE,
    DEFAULT_WEATHER_ENTITY,
    DEFAULT_WEATHER_PREHEAT,
    DEFAULT_WEATHER_PREHEAT_THRESHOLD,
    DEFAULT_WEB_ENABLED,
    DEFAULT_WEB_SCAN_INTERVAL,
    DEFAULT_WEB_TIME_PROGRAM_CALENDARS,
    DEFAULT_WEB_TIME_PROGRAMS,
    DEFAULT_WRITE_COOLDOWN,
    DEFAULT_WRITE_PROTECTION,
    EXTERNAL_POWER_GRID_KEY,
    FEATURE_PROFILE_SMART,
    MAX_ROOM_COUNT,
    MAX_ZONE_COUNT,
)
from .external_power_forwarding import grid_meter_is_usable
from .ha_compat import vol
from .knx_catalog import (
    KNX_OBJECTS,
    OBJECT_GROUPS,
    InvalidGroupAddressError,
    resolve_group_addresses,
    validate_base_address,
    validate_overrides,
)
from .registers import normalize_zone_rooms
from .room_temp_forwarding import normalize_sources

_CONFIRM_NEW_FEATURES = "confirm_new_features"
_GUIDED_LEVELS = ("standard", "advanced", "expert")
_GUIDED_CHOICE = "selected_features"
_GUIDED_CONFIRM = "save_configuration"

# Each feature is selected deliberately. The first field is its on/off switch
# (or None for a settings category); the following tiers add detail without
# hiding or resetting values saved by a different tier.
_GUIDED_FEATURES: dict[str, tuple[str | None, tuple[str, ...], tuple[str, ...], tuple[str, ...]]] = {
    "plant": (
        None,
        (CONF_HEATING_CIRCUITS, CONF_DIFFERENTIAL_CIRCUITS, CONF_ZONE_COUNT, CONF_WRITE_PROTECTION),
        (CONF_SCAN_INTERVAL, CONF_HIDE_UNUSED),
        (),
    ),
    "profile": (None, (CONF_FEATURE_PROFILE,), (), ()),
    "ai_advisor": (
        CONF_AI_ADVISOR,
        (CONF_AI_LANGUAGE, CONF_AI_LEARNING, CONF_AI_NOTIFICATIONS),
        (CONF_AI_INTERVAL, CONF_AI_SCHEDULE_REPORT),
        (
            CONF_AI_STORAGE,
            CONF_AI_UNVERIFIED_TEXT,
            CONF_AI_URL,
            CONF_AI_MODEL,
            CONF_AI_PROVIDER,
            CONF_AI_TASK_ENTITY,
            CONF_AI_CLOUD_CONSENT,
            CONF_AI_CLOUD_MODEL,
            CONF_AI_CLOUD_LIMIT,
            *CLOUD_KEYS,
        ),
    ),
    "health": (
        CONF_HEALTH_MONITOR,
        (),
        (CONF_SHORT_CYCLE_MINUTES, CONF_CYCLING_STARTS_PER_HOUR, CONF_CYCLING_CRITICAL_RUN_MINUTES),
        (
            CONF_CYCLING_STARTS_PER_DAY,
            CONF_LEGIONELLA_TEMPERATURE,
            CONF_LEGIONELLA_HOLD_MINUTES,
            CONF_MAINTENANCE_INTERVAL_HOURS,
        ),
    ),
    "predictive_advisor": (
        CONF_PREDICTIVE_ADVISOR,
        (CONF_ADVISOR_PV_FORECAST_ENTITY,),
        (CONF_ADVISOR_DESIGN_OUTDOOR_TEMP, CONF_ADVISOR_RATED_POWER_KW),
        (),
    ),
    "energy": (
        None,
        (CONF_DYNAMIC_PRICE_ENTITY,),
        (
            CONF_ENERGY_PRICE,
            CONF_ENERGY_CO2_FACTOR,
            CONF_SEASON_START_MONTH,
            CONF_REFERENCE_HEATER_FUEL,
            CONF_REFERENCE_HEATER_PRICE,
            CONF_REFERENCE_HEATER_EFFICIENCY,
        ),
        (CONF_ENERGY_MIN_PERIOD_KWH,),
    ),
    "energy_manager": (
        CONF_ENERGY_MANAGER,
        (CONF_ENERGY_MANAGER_EXCLUSIVE,),
        (CONF_ENERGY_MANAGER_MIN_SURPLUS, CONF_ENERGY_MANAGER_MIN_SOC, CONF_ENERGY_MANAGER_TARGET),
        (CONF_ENERGY_MANAGER_TIMEOUT, CONF_ENERGY_MANAGER_COOLDOWN),
    ),
    "comfort": (
        CONF_COMFORT_SCHEDULE,
        (
            CONF_COMFORT_SCHEDULE_EXCLUSIVE,
            CONF_COMFORT_SCHEDULE_CIRCUIT,
            CONF_COMFORT_SCHEDULE_START,
            CONF_COMFORT_SCHEDULE_END,
            CONF_COMFORT_SCHEDULE_TARGET,
        ),
        (CONF_COMFORT_WINDOWS,),
        (),
    ),
    "heating_curve": (CONF_HEATING_CURVE_ASSISTANT, (), (), ()),
    "weather": (CONF_WEATHER_PREHEAT, (CONF_WEATHER_ENTITY,), (CONF_WEATHER_PREHEAT_THRESHOLD,), ()),
    "web": (CONF_WEB_ENABLED, (CONF_WEB_TIME_PROGRAMS, CONF_WEB_TIME_PROGRAM_CALENDARS), (CONF_WEB_SCAN_INTERVAL,), ()),
    "room_forwarding": (
        CONF_ROOM_TEMP_FORWARDING,
        (),
        (
            CONF_ROOM_TEMP_FORWARDING_INTERVAL,
            CONF_ROOM_TEMP_FORWARDING_SEASON_START_MONTH,
            CONF_ROOM_TEMP_FORWARDING_SEASON_START_DAY,
            CONF_ROOM_TEMP_FORWARDING_SEASON_END_MONTH,
            CONF_ROOM_TEMP_FORWARDING_SEASON_END_DAY,
        ),
        (CONF_ROOM_TEMP_FORWARDING_TOLERANCE,),
    ),
    "humidity_forwarding": (
        CONF_HUMIDITY_FORWARDING,
        (),
        (CONF_HUMIDITY_FORWARDING_INTERVAL,),
        (CONF_HUMIDITY_FORWARDING_TOLERANCE,),
    ),
    "storage_forwarding": (
        CONF_STORAGE_TEMP_FORWARDING,
        (),
        (CONF_STORAGE_TEMP_FORWARDING_INTERVAL,),
        (CONF_STORAGE_TEMP_FORWARDING_TOLERANCE,),
    ),
    "external_power": (
        CONF_EXTERNAL_POWER_FORWARDING,
        (),
        (),
        (),
    ),
    "knx": (
        CONF_KNX_BRIDGE,
        (CONF_KNX_SEND, CONF_KNX_RECEIVE),
        (CONF_KNX_RESPOND_TO_READ,),
        (CONF_KNX_RESEND_INTERVAL, CONF_KNX_TOLERANCE),
    ),
    "cascade": (CONF_ENABLE_CASCADE, (), (), ()),
    "solar_thermal": (CONF_SOLAR_THERMAL, (), (), ()),
    "device_hierarchy": (CONF_DEVICE_HIERARCHY, (), (), ()),
    "modbus": (
        None,
        (CONF_CONNECTION_MODE,),
        (CONF_MODBUS_TIMEOUT, CONF_MODBUS_MAX_RETRIES, CONF_COMMUNICATION_DIAGNOSTICS),
        (
            CONF_MODBUS_MESSAGE_SPACING,
            CONF_MODBUS_CONNECT_DELAY,
            CONF_POLLING_JITTER,
            CONF_WRITE_COOLDOWN,
            CONF_EEPROM_WRITE_INTERVAL,
        ),
    ),
}


def _default_options() -> dict[str, Any]:
    """Return a complete, independent set of recommended options."""
    return {
        CONF_SCAN_INTERVAL: DEFAULT_SCAN_INTERVAL,
        CONF_HIDE_UNUSED: DEFAULT_HIDE_UNUSED,
        CONF_WRITE_PROTECTION: DEFAULT_WRITE_PROTECTION,
        CONF_HEATING_CIRCUITS: ["a"],
        CONF_ZONE_COUNT: 0,
        CONF_ZONE_ROOMS: {},
        CONF_DEVICE_HIERARCHY: DEFAULT_DEVICE_HIERARCHY,
        CONF_SHORT_CYCLE_MINUTES: DEFAULT_SHORT_CYCLE_MINUTES,
        CONF_CYCLING_STARTS_PER_HOUR: DEFAULT_CYCLING_STARTS_PER_HOUR,
        CONF_CYCLING_CRITICAL_RUN_MINUTES: DEFAULT_CYCLING_CRITICAL_RUN_MINUTES,
        CONF_CYCLING_STARTS_PER_DAY: DEFAULT_CYCLING_STARTS_PER_DAY,
        CONF_LEGIONELLA_TEMPERATURE: DEFAULT_LEGIONELLA_TEMPERATURE,
        CONF_LEGIONELLA_HOLD_MINUTES: DEFAULT_LEGIONELLA_HOLD_MINUTES,
        CONF_MAINTENANCE_INTERVAL_HOURS: DEFAULT_MAINTENANCE_INTERVAL_HOURS,
        CONF_ENABLE_CASCADE: DEFAULT_ENABLE_CASCADE,
        CONF_SOLAR_THERMAL: DEFAULT_SOLAR_THERMAL,
        CONF_WEB_ENABLED: DEFAULT_WEB_ENABLED,
        CONF_WEB_SCAN_INTERVAL: DEFAULT_WEB_SCAN_INTERVAL,
        CONF_WEB_TIME_PROGRAMS: DEFAULT_WEB_TIME_PROGRAMS,
        CONF_WEB_TIME_PROGRAM_CALENDARS: DEFAULT_WEB_TIME_PROGRAM_CALENDARS,
        CONF_ROOM_TEMP_FORWARDING: DEFAULT_ROOM_TEMP_FORWARDING,
        CONF_ROOM_TEMP_FORWARDING_ENTITIES: {},
        CONF_ROOM_TEMP_FORWARDING_INTERVAL: DEFAULT_ROOM_TEMP_FORWARDING_INTERVAL,
        CONF_ROOM_TEMP_FORWARDING_TOLERANCE: DEFAULT_ROOM_TEMP_FORWARDING_TOLERANCE,
        CONF_ROOM_TEMP_FORWARDING_OFFSETS: {},
        CONF_ROOM_TEMP_FORWARDING_SEASON_START_MONTH: 0,
        CONF_ROOM_TEMP_FORWARDING_SEASON_START_DAY: 0,
        CONF_ROOM_TEMP_FORWARDING_SEASON_END_MONTH: 0,
        CONF_ROOM_TEMP_FORWARDING_SEASON_END_DAY: 0,
        CONF_HUMIDITY_FORWARDING: DEFAULT_HUMIDITY_FORWARDING,
        CONF_HUMIDITY_FORWARDING_ENTITY: "",
        CONF_HUMIDITY_FORWARDING_INTERVAL: DEFAULT_HUMIDITY_FORWARDING_INTERVAL,
        CONF_HUMIDITY_FORWARDING_TOLERANCE: DEFAULT_HUMIDITY_FORWARDING_TOLERANCE,
        CONF_STORAGE_TEMP_FORWARDING: DEFAULT_STORAGE_TEMP_FORWARDING,
        CONF_STORAGE_TEMP_FORWARDING_ENTITIES: {},
        CONF_STORAGE_TEMP_FORWARDING_INTERVAL: DEFAULT_STORAGE_TEMP_FORWARDING_INTERVAL,
        CONF_STORAGE_TEMP_FORWARDING_TOLERANCE: DEFAULT_STORAGE_TEMP_FORWARDING_TOLERANCE,
        CONF_EXTERNAL_POWER_FORWARDING: DEFAULT_EXTERNAL_POWER_FORWARDING,
        CONF_FEATURE_PROFILE: DEFAULT_FEATURE_PROFILE,
        CONF_ENERGY_MANAGER: DEFAULT_ENERGY_MANAGER,
        CONF_ENERGY_MANAGER_EXCLUSIVE: DEFAULT_ENERGY_MANAGER_EXCLUSIVE,
        CONF_ENERGY_MANAGER_MIN_SURPLUS: DEFAULT_ENERGY_MANAGER_MIN_SURPLUS,
        CONF_ENERGY_MANAGER_MIN_SOC: DEFAULT_ENERGY_MANAGER_MIN_SOC,
        CONF_ENERGY_MANAGER_TARGET: DEFAULT_ENERGY_MANAGER_TARGET,
        CONF_ENERGY_MANAGER_TIMEOUT: DEFAULT_ENERGY_MANAGER_TIMEOUT,
        CONF_ENERGY_MANAGER_COOLDOWN: DEFAULT_ENERGY_MANAGER_COOLDOWN,
        **AI_EXTRA_DEFAULTS,
        CONF_AI_ADVISOR: False,
        CONF_AI_URL: "",
        CONF_AI_MODEL: DEFAULT_AI_MODEL,
        CONF_AI_LANGUAGE: "de",
        CONF_HEALTH_MONITOR: DEFAULT_HEALTH_MONITOR,
        CONF_ENERGY_PRICE: DEFAULT_ENERGY_PRICE,
        CONF_DYNAMIC_PRICE_ENTITY: "",
        CONF_ADVISOR_PV_FORECAST_ENTITY: "",
        CONF_PREDICTIVE_ADVISOR: DEFAULT_PREDICTIVE_ADVISOR,
        CONF_ENERGY_CO2_FACTOR: DEFAULT_ENERGY_CO2_FACTOR,
        CONF_SEASON_START_MONTH: DEFAULT_SEASON_START_MONTH,
        CONF_ENERGY_MIN_PERIOD_KWH: DEFAULT_ENERGY_MIN_PERIOD_KWH,
        CONF_ADVISOR_DESIGN_OUTDOOR_TEMP: DEFAULT_ADVISOR_DESIGN_OUTDOOR_TEMP,
        CONF_ADVISOR_RATED_POWER_KW: DEFAULT_ADVISOR_RATED_POWER_KW,
        CONF_REFERENCE_HEATER_FUEL: DEFAULT_REFERENCE_HEATER_FUEL,
        CONF_REFERENCE_HEATER_PRICE: DEFAULT_REFERENCE_HEATER_PRICE,
        CONF_REFERENCE_HEATER_EFFICIENCY: DEFAULT_REFERENCE_HEATER_EFFICIENCY,
        CONF_COMFORT_SCHEDULE: DEFAULT_COMFORT_SCHEDULE,
        CONF_COMFORT_SCHEDULE_EXCLUSIVE: DEFAULT_COMFORT_SCHEDULE_EXCLUSIVE,
        CONF_COMFORT_SCHEDULE_CIRCUIT: DEFAULT_COMFORT_SCHEDULE_CIRCUIT,
        CONF_COMFORT_SCHEDULE_START: DEFAULT_COMFORT_SCHEDULE_START,
        CONF_COMFORT_SCHEDULE_END: DEFAULT_COMFORT_SCHEDULE_END,
        CONF_COMFORT_SCHEDULE_TARGET: DEFAULT_COMFORT_SCHEDULE_TARGET,
        CONF_COMFORT_WINDOWS: "",
        CONF_HEATING_CURVE_ASSISTANT: DEFAULT_HEATING_CURVE_ASSISTANT,
        CONF_WEATHER_PREHEAT: DEFAULT_WEATHER_PREHEAT,
        CONF_WEATHER_ENTITY: DEFAULT_WEATHER_ENTITY,
        CONF_WEATHER_PREHEAT_THRESHOLD: DEFAULT_WEATHER_PREHEAT_THRESHOLD,
        CONF_EXTERNAL_POWER_FORWARDING_ENTITIES: {},
        CONF_EXTERNAL_POWER_BATTERY_SIGN: DEFAULT_EXTERNAL_POWER_BATTERY_SIGN,
        CONF_EXTERNAL_POWER_GRID_SIGN: DEFAULT_EXTERNAL_POWER_GRID_SIGN,
        CONF_EXTERNAL_POWER_PV_ZERO_WORKAROUND: DEFAULT_EXTERNAL_POWER_PV_ZERO_WORKAROUND,
        CONF_KNX_BRIDGE: DEFAULT_KNX_BRIDGE,
        CONF_KNX_BASE_ADDRESS: DEFAULT_KNX_BASE_ADDRESS,
        CONF_KNX_SEND: DEFAULT_KNX_SEND,
        CONF_KNX_RECEIVE: DEFAULT_KNX_RECEIVE,
        CONF_KNX_RESPOND_TO_READ: DEFAULT_KNX_RESPOND_TO_READ,
        CONF_KNX_GROUPS: list(OBJECT_GROUPS),
        CONF_KNX_RESEND_INTERVAL: DEFAULT_KNX_RESEND_INTERVAL,
        CONF_KNX_TOLERANCE: DEFAULT_KNX_TOLERANCE,
        CONF_KNX_OVERRIDES: {},
        CONF_MODBUS_TIMEOUT: DEFAULT_MODBUS_TIMEOUT,
        CONF_CONNECTION_MODE: DEFAULT_CONNECTION_MODE,
        CONF_MODBUS_MAX_RETRIES: DEFAULT_MODBUS_MAX_RETRIES,
        CONF_MODBUS_MESSAGE_SPACING: DEFAULT_MODBUS_MESSAGE_SPACING,
        CONF_MODBUS_CONNECT_DELAY: DEFAULT_MODBUS_CONNECT_DELAY,
        CONF_POLLING_JITTER: DEFAULT_POLLING_JITTER,
        CONF_COMMUNICATION_DIAGNOSTICS: DEFAULT_COMMUNICATION_DIAGNOSTICS,
        CONF_WRITE_COOLDOWN: DEFAULT_WRITE_COOLDOWN,
        CONF_EEPROM_WRITE_INTERVAL: DEFAULT_EEPROM_WRITE_INTERVAL,
    }


def _guided_detail_keys(feature: str, level: str) -> tuple[str, ...]:
    _, standard, advanced, expert = _GUIDED_FEATURES[feature]
    if level == "standard":
        return standard
    if level == "advanced":
        return standard + advanced
    return standard + advanced + expert


_KNX_GENERATOR_URL = "https://xerolux.github.io/idm-heatpump-hass/docs/knx-generator/"


# Optional manual Navigator model override. Marked ``advanced`` so it is hidden
# behind the "show advanced" toggle in the config flow UI; automatic detection
# is correct for the vast majority of installations and a wrong manual choice
# can degrade the register map. The data_description (strings.json) repeats the
# "only change if detection fails" warning next to the field.
_ROOM_TEMPERATURE_SELECTOR = EntitySelector(
    EntitySelectorConfig(
        domain="sensor",
        device_class="temperature",
    )
)

# Multi-source variant for room temperature forwarding: several sensors per
# heating circuit are averaged (see room_temp_forwarding.py), so the options
# step picks a list per circuit instead of a single entity.
_ROOM_TEMPERATURE_MULTI_SELECTOR = EntitySelector(
    EntitySelectorConfig(
        domain="sensor",
        device_class="temperature",
        multiple=True,
    )
)

# Single global GLT humidity register (ext_humidity), so unlike
# _ROOM_TEMPERATURE_SELECTOR this is used once, not once per heating circuit.
_HUMIDITY_SELECTOR = EntitySelector(
    EntitySelectorConfig(
        domain="sensor",
        device_class="humidity",
    )
)

# Four fixed GLT storage-temperature registers (heat/cold/DHW top/bottom
# storage), so like _ROOM_TEMPERATURE_SELECTOR this is used once per key, but
# the keys are fixed instead of the configured heating circuits.
_STORAGE_TEMPERATURE_SELECTOR = EntitySelector(
    EntitySelectorConfig(
        domain="sensor",
        device_class="temperature",
    )
)

# Power/energy integrations expose different device classes, so keep this
# searchable selector generic and validate the unit before writing.
_EXTERNAL_POWER_SENSOR_SELECTOR = EntitySelector(EntitySelectorConfig(domain="sensor"))


def _flatten_options_input(user_input: dict[str, Any]) -> dict[str, Any]:
    """Flatten Home Assistant's sectioned options form for storage."""
    options = dict(user_input)
    for section_key in _OPTIONS_SECTION_KEYS:
        section_data = options.pop(section_key, {})
        if isinstance(section_data, dict):
            options.update(section_data)
    return options


#: Option keys of earlier versions that no code reads anymore. Entries that
#: still store them lose them the next time their options are saved.
_LEGACY_OPTION_KEYS: tuple[str, ...] = ("external_power_forwarding_interval",)


def _drop_legacy_options(options: dict[str, Any]) -> None:
    """Remove stored option keys that no code reads anymore."""
    for key in _LEGACY_OPTION_KEYS:
        options.pop(key, None)


def _build_guided_field_schema(options: dict[str, Any], keys: tuple[str, ...]) -> vol.Schema:
    """Return only the requested selectors in their display order."""
    selectors = _build_options_schema(options, keys).schema
    by_name = {str(marker.schema): (marker, selector) for marker, selector in selectors.items()}
    return vol.Schema(dict(by_name[key] for key in keys))


def _build_zones_schema(options: dict[str, Any], zone_count: int) -> vol.Schema:
    existing_rooms = normalize_zone_rooms(options.get(CONF_ZONE_ROOMS, {}))
    schema_dict: dict[Any, Any] = {}
    for z in range(zone_count):
        schema_dict[
            vol.Required(
                f"zone_{z}_rooms",
                default=int(existing_rooms.get(z, 1)),
            )
        ] = NumberSelector(
            NumberSelectorConfig(
                min=1,
                max=MAX_ROOM_COUNT,
                step=1,
                mode=NumberSelectorMode.SLIDER,
            )
        )
    return vol.Schema(schema_dict)


def _room_temp_forwarding_enabled(options: dict[str, Any]) -> bool:
    return bool(options.get(CONF_ROOM_TEMP_FORWARDING, DEFAULT_ROOM_TEMP_FORWARDING))


def _build_room_temp_forwarding_schema(options: dict[str, Any]) -> vol.Schema:
    configured_entities = options.get(CONF_ROOM_TEMP_FORWARDING_ENTITIES, {})
    circuits = options.get(CONF_HEATING_CIRCUITS, ["a"])
    schema_dict: dict[Any, Any] = {}
    for circuit in circuits:
        # Stored values may be the legacy single entity id or a list; both
        # shapes preselect the multi-entity picker — as a suggestion, so the
        # circuit's sources can be cleared like every other entity field.
        current = normalize_sources(configured_entities.get(circuit, []))
        schema_dict[
            vol.Optional(
                f"room_temp_forwarding_{circuit}",
                **({"description": {"suggested_value": current}} if current else {}),
            )
        ] = _ROOM_TEMPERATURE_MULTI_SELECTOR
    return vol.Schema(schema_dict)


def _store_room_temp_forwarding_entities(options: dict[str, Any], user_input: dict[str, Any]) -> None:
    circuits = options.get(CONF_HEATING_CIRCUITS, ["a"])
    stored: dict[str, list[str]] = {}
    for circuit in circuits:
        sources = normalize_sources(user_input.get(f"room_temp_forwarding_{circuit}", []))
        if sources:
            stored[circuit] = sources
    options[CONF_ROOM_TEMP_FORWARDING_ENTITIES] = stored


_SEASON_FIELD_PAIRS: tuple[tuple[str, tuple[str, str]], ...] = (
    ("season_start", (CONF_ROOM_TEMP_FORWARDING_SEASON_START_MONTH, CONF_ROOM_TEMP_FORWARDING_SEASON_START_DAY)),
    ("season_end", (CONF_ROOM_TEMP_FORWARDING_SEASON_END_MONTH, CONF_ROOM_TEMP_FORWARDING_SEASON_END_DAY)),
)


def _normalize_room_forwarding_options(submitted_options: dict[str, Any]) -> None:
    """Fold the room forwarding detail fields into their stored options.

    The per-circuit offset fields collapse into the stored offsets mapping
    (zero/absent entries drop out). A season border that was only half
    filled in completes to the first of the month (month without day) or to
    January (day without month) instead of being rejected: the season
    window is an opt-in convenience, and a half-filled border is a form
    artifact rather than a configuration the user needs to be protected
    from. A cleared border must not leave the previous value stored.
    """
    circuits = submitted_options.get(CONF_HEATING_CIRCUITS) or ["a"]
    offsets: dict[str, float] = {}
    for circuit in circuits:
        raw = submitted_options.pop(f"room_temp_forwarding_offset_{circuit}", None)
        if raw is None:
            continue
        try:
            value = float(raw)
        except (TypeError, ValueError):
            continue
        if value:
            offsets[str(circuit)] = value
    submitted_options[CONF_ROOM_TEMP_FORWARDING_OFFSETS] = offsets

    for _label, (month_key, day_key) in _SEASON_FIELD_PAIRS:
        month_set = month_key in submitted_options
        day_set = day_key in submitted_options
        if month_set and not day_set:
            submitted_options[day_key] = 1
        elif day_set and not month_set:
            submitted_options[month_key] = 1
        else:
            # A cleared border must not leave the previous value stored.
            submitted_options.setdefault(month_key, 0)
            submitted_options.setdefault(day_key, 0)


def _advisor_room_sources_enabled(options: dict[str, Any]) -> bool:
    # Explicitly stored True only: the advisor defaults to on, and showing an
    # extra step to every options walk that never mentioned the advisor would
    # surprise plants that only came to change their scan interval. The flag
    # is stored by the features section, so real advisor plants have it.
    return options.get(CONF_PREDICTIVE_ADVISOR) is True


def _build_advisor_room_sources_schema(options: dict[str, Any]) -> vol.Schema:
    configured = options.get(CONF_ADVISOR_ROOM_TEMP_ENTITIES, {})
    schema_dict: dict[Any, Any] = {}
    for circuit in options.get(CONF_HEATING_CIRCUITS, ["a"]):
        schema_dict[
            vol.Optional(
                f"advisor_room_temp_{circuit}",
                **_entity_field_prefill(str(configured.get(circuit, ""))),
            )
        ] = _ROOM_TEMPERATURE_SELECTOR
    return vol.Schema(schema_dict)


def _store_advisor_room_temp_entities(options: dict[str, Any], user_input: dict[str, Any]) -> None:
    circuits = options.get(CONF_HEATING_CIRCUITS, ["a"])
    options[CONF_ADVISOR_ROOM_TEMP_ENTITIES] = {
        circuit: str(user_input.get(f"advisor_room_temp_{circuit}", "")).strip()
        for circuit in circuits
        if str(user_input.get(f"advisor_room_temp_{circuit}", "")).strip()
    }


def _humidity_forwarding_enabled(options: dict[str, Any]) -> bool:
    return bool(options.get(CONF_HUMIDITY_FORWARDING, DEFAULT_HUMIDITY_FORWARDING))


def _build_humidity_forwarding_schema(options: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Optional(
                CONF_HUMIDITY_FORWARDING_ENTITY,
                **_entity_field_prefill(str(options.get(CONF_HUMIDITY_FORWARDING_ENTITY, ""))),
            ): _HUMIDITY_SELECTOR,
        }
    )


def _store_humidity_forwarding_entity(options: dict[str, Any], user_input: dict[str, Any]) -> None:
    options[CONF_HUMIDITY_FORWARDING_ENTITY] = str(user_input.get(CONF_HUMIDITY_FORWARDING_ENTITY, "")).strip()


# Fixed keys for the GLT storage-temperature registers, matching
# room_temp_forwarding.STORAGE_TEMP_REGISTER_NAMES.
_STORAGE_TEMP_KEYS: tuple[str, ...] = ("heat_storage", "cold_storage", "dhw_bottom", "dhw_top")


def _storage_temp_forwarding_enabled(options: dict[str, Any]) -> bool:
    return bool(options.get(CONF_STORAGE_TEMP_FORWARDING, DEFAULT_STORAGE_TEMP_FORWARDING))


def _build_storage_temp_forwarding_schema(options: dict[str, Any]) -> vol.Schema:
    configured_entities = options.get(CONF_STORAGE_TEMP_FORWARDING_ENTITIES, {})
    schema_dict: dict[Any, Any] = {}
    for key in _STORAGE_TEMP_KEYS:
        schema_dict[
            vol.Optional(
                f"storage_temp_forwarding_{key}",
                **_entity_field_prefill(str(configured_entities.get(key, ""))),
            )
        ] = _STORAGE_TEMPERATURE_SELECTOR
    return vol.Schema(schema_dict)


def _store_storage_temp_forwarding_entities(options: dict[str, Any], user_input: dict[str, Any]) -> None:
    options[CONF_STORAGE_TEMP_FORWARDING_ENTITIES] = {
        key: str(user_input.get(f"storage_temp_forwarding_{key}", "")).strip()
        for key in _STORAGE_TEMP_KEYS
        if str(user_input.get(f"storage_temp_forwarding_{key}", "")).strip()
    }


_EXTERNAL_POWER_KEYS: tuple[str, ...] = (
    "pv_surplus",
    "pv_production",
    "house_consumption",
    "battery_discharge",
    "battery_soc",
    "electric_heater_power",
    EXTERNAL_POWER_GRID_KEY,
)


def _external_power_forwarding_enabled(options: dict[str, Any]) -> bool:
    return bool(options.get(CONF_EXTERNAL_POWER_FORWARDING, DEFAULT_EXTERNAL_POWER_FORWARDING))


def _build_external_power_forwarding_schema(options: dict[str, Any]) -> vol.Schema:
    configured_entities = options.get(CONF_EXTERNAL_POWER_FORWARDING_ENTITIES, {})
    schema_dict: dict[Any, Any] = {}
    for key in _EXTERNAL_POWER_KEYS:
        schema_dict[
            vol.Optional(
                f"external_power_forwarding_{key}",
                # A stored source is a suggestion, so a cleared picker stays
                # cleared (#489). An unset one gets nothing: the frontend
                # starts a field from an empty suggestion with "" and sends
                # that back inside a section, where the entity selector
                # rejects it and the whole area becomes unsavable.
                **_entity_field_prefill(str(configured_entities.get(key, ""))),
            )
        ] = _EXTERNAL_POWER_SENSOR_SELECTOR
    return vol.Schema(
        {
            **schema_dict,
            vol.Required(
                CONF_EXTERNAL_POWER_PV_ZERO_WORKAROUND,
                default=options.get(CONF_EXTERNAL_POWER_PV_ZERO_WORKAROUND, DEFAULT_EXTERNAL_POWER_PV_ZERO_WORKAROUND),
            ): BooleanSelector(BooleanSelectorConfig()),
            vol.Required(
                CONF_EXTERNAL_POWER_BATTERY_SIGN,
                default=options.get(CONF_EXTERNAL_POWER_BATTERY_SIGN, DEFAULT_EXTERNAL_POWER_BATTERY_SIGN),
            ): SelectSelector(
                SelectSelectorConfig(
                    options=["as_is", "invert"],
                    mode=SelectSelectorMode.DROPDOWN,
                    translation_key="external_power_battery_sign",
                )
            ),
            vol.Required(
                CONF_EXTERNAL_POWER_GRID_SIGN,
                default=options.get(CONF_EXTERNAL_POWER_GRID_SIGN, DEFAULT_EXTERNAL_POWER_GRID_SIGN),
            ): SelectSelector(
                SelectSelectorConfig(
                    options=["import", "export"],
                    mode=SelectSelectorMode.DROPDOWN,
                    translation_key="external_power_grid_sign",
                )
            ),
        }
    )


def _store_external_power_forwarding_entities(options: dict[str, Any], user_input: dict[str, Any]) -> None:
    options[CONF_EXTERNAL_POWER_FORWARDING_ENTITIES] = {
        key: value.strip()
        for key in _EXTERNAL_POWER_KEYS
        if isinstance(value := user_input.get(f"external_power_forwarding_{key}"), str) and value.strip()
    }


def _knx_bridge_enabled(options: dict[str, Any]) -> bool:
    return bool(options.get(CONF_KNX_BRIDGE, DEFAULT_KNX_BRIDGE))


_KNX_GROUP_SELECTOR: SelectSelector = SelectSelector(
    SelectSelectorConfig(
        options=list(OBJECT_GROUPS),
        multiple=True,
        mode=SelectSelectorMode.LIST,
        translation_key="knx_object_group",
    )
)

_KNX_OVERRIDES_SELECTOR: TextSelector = TextSelector(TextSelectorConfig(multiline=True))


def _format_knx_overrides(overrides: Mapping[str, str]) -> str:
    """Render the override map as one ``register = address`` line each."""
    return "\n".join(f"{register} = {address}" for register, address in sorted(overrides.items()))


def _parse_knx_overrides(text: str) -> dict[str, str]:
    """Parse the override text area into a validated override map.

    Blank lines and ``#`` comments are ignored so a user can annotate the
    list. Raises InvalidGroupAddressError for anything else that does not
    resolve to a known object and a usable group address.
    """
    parsed: dict[str, str] = {}
    for line in text.splitlines():
        entry = line.split("#", 1)[0].strip()
        if not entry:
            continue
        separator = "=" if "=" in entry else ":"
        register, _, address = entry.partition(separator)
        register = register.strip()
        address = address.strip()
        if not register or not address:
            raise InvalidGroupAddressError(f"not a 'register = address' line: {line!r}")
        parsed[register] = address
    return validate_overrides(parsed)


def _build_knx_bridge_schema(options: dict[str, Any]) -> vol.Schema:
    overrides = options.get(CONF_KNX_OVERRIDES) or {}
    return vol.Schema(
        {
            vol.Required(
                CONF_KNX_BASE_ADDRESS,
                default=str(options.get(CONF_KNX_BASE_ADDRESS, DEFAULT_KNX_BASE_ADDRESS)),
            ): TextSelector(TextSelectorConfig()),
            vol.Required(
                CONF_KNX_GROUPS,
                default=list(options.get(CONF_KNX_GROUPS) or OBJECT_GROUPS),
            ): _KNX_GROUP_SELECTOR,
            vol.Optional(
                CONF_KNX_OVERRIDES,
                default=_format_knx_overrides(overrides if isinstance(overrides, Mapping) else {}),
            ): _KNX_OVERRIDES_SELECTOR,
        }
    )


# Optional follow-up steps shown after the base options/zones steps, tried in
# this order. Each entry's predicate decides whether its step is shown at
# all. Adding a future GLT forwarding channel (or any other optional step)
# means adding one entry here and one async_step_<step_id> method below -
# no other step needs to know it exists, since _async_continue_optional_steps
# looks steps up by name instead of each step hardcoding what comes next.
_OPTIONAL_FLOW_STEPS: tuple[tuple[str, Callable[[dict[str, Any]], bool]], ...] = (
    ("advisor_room_sources", _advisor_room_sources_enabled),
    ("room_temp_forwarding", _room_temp_forwarding_enabled),
    ("humidity_forwarding", _humidity_forwarding_enabled),
    ("storage_temp_forwarding", _storage_temp_forwarding_enabled),
    ("external_power_forwarding", _external_power_forwarding_enabled),
    ("knx_bridge", _knx_bridge_enabled),
)


def _normalize_provider_keys(submitted: dict[str, Any]) -> None:
    """Blank retains an existing credential. A dash explicitly deletes it."""
    for key in CLOUD_KEYS:
        if not submitted.get(key):
            submitted.pop(key, None)
        elif submitted[key] == "-":
            submitted[key] = ""


def _validate_ai_options(stored: dict[str, Any], submitted: dict[str, Any]) -> None:
    """Keep masked keys and apply identical provider checks to both forms."""
    _normalize_provider_keys(submitted)
    merged = {**stored, **submitted}
    if not merged.get(CONF_AI_UNVERIFIED_TEXT):
        return
    if merged.get(CONF_AI_PROVIDER, "ollama") == "ollama":
        submitted[CONF_AI_URL] = validate_settings(
            str(merged.get(CONF_AI_URL, "")),
            str(merged.get(CONF_AI_MODEL, "")),
            str(merged.get(CONF_AI_LANGUAGE, "")),
        )
    else:
        validate_cloud(merged, require_key=False)


def _mark(value: Any) -> str:
    return "✓" if value else "–"


def _number(low: float, high: float, unit: str, step: float = 1) -> NumberSelector:
    return NumberSelector(
        NumberSelectorConfig(min=low, max=high, step=step, unit_of_measurement=unit, mode=NumberSelectorMode.BOX)
    )


def _optimizer_schema(options: dict[str, Any]) -> vol.Schema:
    from . import advisor_simulation as sim
    from .optimizer import FORECAST_SOURCES

    units = {
        "reserve": "%",
        "threshold": "W",
        "min_run": "min",
        "gap": "K",
        "comfort": "K",
        "capacity": "kWh",
        "draw": "W",
        "feed": "€/kWh",
    }
    sources = options.get("optimizer_sources") or options.get("bridge_forecast", {})
    settings = options.get("optimizer_settings", {})
    return vol.Schema(
        {
            vol.Required("mode", default=sim.selected(options)): SelectSelector(
                SelectSelectorConfig(
                    options=list(sim.CHOICES),
                    mode=SelectSelectorMode.DROPDOWN,
                    translation_key="optimizer_mode",
                )
            ),
            vol.Optional("ack", default=""): TextSelector(TextSelectorConfig()),
            **{
                vol.Optional(k, **_entity_field_prefill(sources.get(k, ""))): EntitySelector(
                    EntitySelectorConfig(domain=FORECAST_SOURCES.get(k, "sensor"))
                )
                for k in (*FORECAST_SOURCES, "solar", *sim.EXTRAS)
            },
            **{
                vol.Optional(k, default=settings.get(k, default)): _number(*sim.BOUNDS[k], units[k], step=0.01)
                for k, default in sim.DEFAULTS.items()
            },
            vol.Optional("feed_known", default=settings.get("feed_known", False)): BooleanSelector(
                BooleanSelectorConfig()
            ),
            vol.Optional("alerts", default=settings.get("alerts", False)): BooleanSelector(BooleanSelectorConfig()),
            vol.Optional("retire", default=False): BooleanSelector(BooleanSelectorConfig()),
        }
    )


def _all_keys(*features: str) -> tuple[str, ...]:
    keys: list[str] = []
    for feature in features:
        switch = _GUIDED_FEATURES[feature][0]
        if switch:
            keys.append(switch)
        keys.extend(_guided_detail_keys(feature, "expert"))
    return tuple(keys)


# Each setting has one owner. Empty section names denote always-visible controls.
_AREAS = {
    "plant": {
        "": (
            CONF_WRITE_PROTECTION,
            CONF_HEATING_CIRCUITS,
            CONF_SCAN_INTERVAL,
            CONF_WEB_ENABLED,
            CONF_WEB_TIME_PROGRAMS,
            CONF_WEB_TIME_PROGRAM_CALENDARS,
        ),
        "equipment": (
            CONF_FEATURE_PROFILE,
            CONF_ZONE_COUNT,
            CONF_DIFFERENTIAL_CIRCUITS,
            CONF_HIDE_UNUSED,
            CONF_ENABLE_CASCADE,
            CONF_SOLAR_THERMAL,
            CONF_DEVICE_HIERARCHY,
        ),
        "transport": (*_all_keys("modbus"), CONF_WEB_SCAN_INTERVAL),
        "comfort": _all_keys("comfort"),
    },
    "energy": {
        "": (
            CONF_DYNAMIC_PRICE_ENTITY,
            CONF_ADVISOR_PV_FORECAST_ENTITY,
            CONF_SEASON_START_MONTH,
            CONF_REFERENCE_HEATER_FUEL,
            CONF_REFERENCE_HEATER_PRICE,
            CONF_REFERENCE_HEATER_EFFICIENCY,
        ),
        "costs": (CONF_ENERGY_PRICE, CONF_ENERGY_CO2_FACTOR, CONF_ENERGY_MIN_PERIOD_KWH),
        "surplus": _all_keys("energy_manager"),
        "power": (CONF_EXTERNAL_POWER_FORWARDING,),
    },
    "sensors": {
        "": (CONF_ROOM_TEMP_FORWARDING, CONF_HUMIDITY_FORWARDING, CONF_STORAGE_TEMP_FORWARDING),
        "rooms": (
            CONF_ROOM_TEMP_FORWARDING_SEASON_START_MONTH,
            CONF_ROOM_TEMP_FORWARDING_SEASON_START_DAY,
            CONF_ROOM_TEMP_FORWARDING_SEASON_END_MONTH,
            CONF_ROOM_TEMP_FORWARDING_SEASON_END_DAY,
        ),
        "sources": (),
        "timing": (
            CONF_ROOM_TEMP_FORWARDING_INTERVAL,
            CONF_ROOM_TEMP_FORWARDING_TOLERANCE,
            CONF_HUMIDITY_FORWARDING_INTERVAL,
            CONF_HUMIDITY_FORWARDING_TOLERANCE,
            CONF_STORAGE_TEMP_FORWARDING_INTERVAL,
            CONF_STORAGE_TEMP_FORWARDING_TOLERANCE,
        ),
        "knx": _all_keys("knx"),
    },
    "advice": {
        "": (CONF_PREDICTIVE_ADVISOR, CONF_AI_ADVISOR, CONF_AI_PROVIDER, CONF_AI_MODEL, CONF_AI_LANGUAGE),
        "building": (
            CONF_ADVISOR_DESIGN_OUTDOOR_TEMP,
            CONF_ADVISOR_RATED_POWER_KW,
            *_all_keys("heating_curve", "weather"),
        ),
        "health": _all_keys("health"),
        "reports": (
            CONF_AI_LEARNING,
            CONF_AI_NOTIFICATIONS,
            CONF_AI_INTERVAL,
            CONF_AI_SCHEDULE_REPORT,
            CONF_AI_STORAGE,
        ),
        "provider": (
            CONF_AI_UNVERIFIED_TEXT,
            CONF_AI_URL,
            CONF_AI_TASK_ENTITY,
            CONF_AI_CLOUD_CONSENT,
            CONF_AI_CLOUD_MODEL,
            CONF_AI_CLOUD_LIMIT,
            *CLOUD_KEYS,
        ),
        "optimizer": (),
    },
}


def _area_schema(area: str, options: dict[str, Any]) -> vol.Schema:
    """Build only the current area's controls, including per-circuit sources."""
    fields: dict[Any, Any] = {}
    for group, keys in _AREAS[area].items():
        if group == "rooms":
            keys += tuple(f"room_temp_forwarding_offset_{c}" for c in options.get(CONF_HEATING_CIRCUITS, ["a"]))
        items = dict(_build_guided_field_schema(options, keys).schema) if keys else {}
        if group == "equipment":
            items.update(_build_zones_schema(options, MAX_ZONE_COUNT).schema)
        elif group == "rooms":
            items.update(_build_room_temp_forwarding_schema(options).schema)
        elif group == "sources":
            items.update(_build_humidity_forwarding_schema(options).schema)
            items.update(_build_storage_temp_forwarding_schema(options).schema)
        elif group == "knx":
            items.update(_build_knx_bridge_schema(options).schema)
        elif group == "power":
            items.update(_build_external_power_forwarding_schema(options).schema)
        elif group == "building":
            fields.update(_build_advisor_room_sources_schema(options).schema)
        elif group == "optimizer":
            for marker, selector in _optimizer_schema(options).schema.items():
                target = fields if str(marker.schema) == "mode" else items
                target[marker] = selector
        if group:
            fields[vol.Optional(group)] = section(vol.Schema(items), {"collapsed": True})
        else:
            fields.update(items)
    return vol.Schema(fields)


def _apply_area(area: str, stored: dict[str, Any], submitted: dict[str, Any]) -> tuple[dict[str, Any], dict[str, str]]:
    """Stage section changes atomically. Never reset an omitted section."""
    from .optimizer import configure

    candidate = dict(stored)
    errors: dict[str, str] = {}
    circuits = stored.get(CONF_HEATING_CIRCUITS, ["a"])
    if area == "advice":
        _store_advisor_room_temp_entities(candidate, submitted)
        if "mode" in submitted:
            from .advisor_simulation import selected

            if "optimizer" in submitted or submitted["mode"] != selected(stored):
                submitted = {**submitted, "optimizer": {**submitted.get("optimizer", {}), "mode": submitted["mode"]}}
    for group, keys in _AREAS[area].items():
        if group and group not in submitted:
            continue
        data = dict(submitted[group] if group else submitted)
        values = {key: data[key] for key in keys if key in data and key not in CLOUD_KEYS}
        for key in (
            CONF_DYNAMIC_PRICE_ENTITY,
            CONF_ADVISOR_PV_FORECAST_ENTITY,
            CONF_AI_TASK_ENTITY,
            CONF_WEATHER_ENTITY,
            CONF_COMFORT_WINDOWS,
        ):
            if key in keys:
                values.setdefault(key, "")
        if group == "equipment":
            count = int(values.get(CONF_ZONE_COUNT, stored.get(CONF_ZONE_COUNT, 0)))
            previous = normalize_zone_rooms(stored.get(CONF_ZONE_ROOMS, {}))
            values[CONF_ZONE_ROOMS] = {z: int(data.get(f"zone_{z}_rooms", previous.get(z, 1))) for z in range(count)}
        elif group == "rooms":
            values.update(
                {f"room_temp_forwarding_offset_{c}": data.get(f"room_temp_forwarding_offset_{c}") for c in circuits}
            )
            values[CONF_HEATING_CIRCUITS] = circuits
            _normalize_room_forwarding_options(values)
            _store_room_temp_forwarding_entities(candidate, data)
        elif group == "sources":
            _store_humidity_forwarding_entity(candidate, data)
            _store_storage_temp_forwarding_entities(candidate, data)
        elif group == "power":
            _store_external_power_forwarding_entities(candidate, data)
            for field in (
                CONF_EXTERNAL_POWER_PV_ZERO_WORKAROUND,
                CONF_EXTERNAL_POWER_BATTERY_SIGN,
                CONF_EXTERNAL_POWER_GRID_SIGN,
            ):
                if field in data:
                    values[field] = data[field]
            sources = candidate[CONF_EXTERNAL_POWER_FORWARDING_ENTITIES]
            if (
                values.get(CONF_EXTERNAL_POWER_FORWARDING)
                and sources.get(EXTERNAL_POWER_GRID_KEY)
                and not grid_meter_is_usable(sources)
            ):
                errors["base"] = "grid_power_unused"
        elif group == "knx":
            error = "invalid_knx_base_address"
            try:
                base = str(data.get(CONF_KNX_BASE_ADDRESS, DEFAULT_KNX_BASE_ADDRESS)).strip()
                validate_base_address(base)
                error = "invalid_knx_overrides"
                groups = [g for g in data.get(CONF_KNX_GROUPS, []) if g in OBJECT_GROUPS]
                if not groups:
                    errors["base"] = "no_knx_groups"
                overrides = _parse_knx_overrides(str(data.get(CONF_KNX_OVERRIDES, "")))
                resolve_group_addresses(base, overrides=overrides, groups=groups)
                values.update({CONF_KNX_BASE_ADDRESS: base, CONF_KNX_GROUPS: groups, CONF_KNX_OVERRIDES: overrides})
            except InvalidGroupAddressError:
                errors["base"] = error
        elif group == "optimizer":
            from .advisor_simulation import selected

            data.setdefault("mode", selected(stored))
            errors.update(configure(candidate, data))
        candidate.update(values)
    if area == "plant":
        if "a" not in candidate.get(CONF_HEATING_CIRCUITS, ["a"]):
            errors[CONF_HEATING_CIRCUITS] = "circuit_a_required"
        if rows := str(candidate.get(CONF_COMFORT_WINDOWS, "")).strip():
            try:
                parse_schedule_rows(rows, set(candidate.get(CONF_HEATING_CIRCUITS, ["a"])))
            except ValueError:
                errors["base"] = "invalid_comfort_windows"
    elif area == "energy":
        month = candidate.get(CONF_SEASON_START_MONTH, DEFAULT_SEASON_START_MONTH)
        if not isinstance(month, (int, float)) or month not in range(1, 13):
            errors[CONF_SEASON_START_MONTH] = "invalid_season_start_month"
    elif area == "advice":
        if candidate.get(CONF_WEATHER_PREHEAT) and not candidate.get(CONF_WEATHER_ENTITY):
            errors["base"] = "weather_entity_required"
        try:
            ai_fields = {
                key: candidate[key]
                for group, keys in _AREAS["advice"].items()
                for key in keys
                if key in candidate and key not in CLOUD_KEYS
            }
            ai_fields.update({key: submitted.get("provider", {}).get(key, "") for key in CLOUD_KEYS})
            if candidate.get(CONF_AI_ADVISOR):
                _validate_ai_options(stored, ai_fields)
            else:
                _normalize_provider_keys(ai_fields)
            candidate.update(ai_fields)
        except AdvisorError as err:
            errors["base"] = str(err)
    return candidate, errors


class _IdmOptionsStepsMixin(config_entries.ConfigEntryBaseFlow):
    """Share the area menu, forms and save rules between both entry points.

    Older step handlers remain available to callers using the original flow.
    """

    # Shared mutable state provided by the concrete flow.
    _options: dict[str, Any]
    _previous_options: dict[str, Any]
    _feature_notice_confirmed: bool
    _guided_selected: list[str]
    _guided_index: int
    _guided_level: str
    _guided_active: bool
    _area_edit: bool = False
    # Set by a reconfiguration that falls back to web-only operation: it
    # carries the stored options wholesale, sources of paused features included.
    _keep_inactive_sources: bool = False

    def _prepare_options_for_save(self) -> None:
        """Preserve inactive sources for area edits and remove obsolete keys."""
        carries_stored_sources = self._area_edit or self._guided_active or self._keep_inactive_sources
        if not carries_stored_sources and not _room_temp_forwarding_enabled(self._options):
            self._options[CONF_ROOM_TEMP_FORWARDING_ENTITIES] = {}
        if not carries_stored_sources and not _storage_temp_forwarding_enabled(self._options):
            self._options[CONF_STORAGE_TEMP_FORWARDING_ENTITIES] = {}
        _drop_legacy_options(self._options)

    def _show_hub(self, step: str) -> ConfigFlowResult:
        self._area_edit = True
        options = self._options
        return self.async_show_menu(
            step_id=step,
            menu_options=[*_AREAS, "interfaces"],
            description_placeholders={
                "lock": _mark(options.get(CONF_WRITE_PROTECTION)),
                "web": _mark(options.get(CONF_WEB_ENABLED, DEFAULT_WEB_ENABLED)),
                "ai": _mark(options.get(CONF_AI_ADVISOR)),
            },
        )

    async def async_step_plant(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._area("plant", user_input)

    async def async_step_energy(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._area("energy", user_input)

    async def async_step_sensors(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._area("sensors", user_input)

    async def async_step_advice(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._area("advice", user_input)

    async def _area(self, area: str, user_input: dict[str, Any] | None) -> ConfigFlowResult:
        self._area_edit = True
        schema = _area_schema(area, self._options)
        errors: dict[str, str] = {}
        if user_input is not None:
            candidate, errors = _apply_area(area, self._options, user_input)
            if not errors:
                self._options = candidate
                return await self._async_finish_options()
            for marker, selector in schema.schema.items():
                group = str(getattr(marker, "schema", marker))
                if group in _AREAS[area] and group and group in user_input:
                    # Preserve the submitted nested controls without echoing credentials.
                    nested = selector.schema
                    if isinstance(nested, vol.Schema):
                        selector.schema = self.add_suggested_values_to_schema(
                            nested, {k: v for k, v in user_input[group].items() if k not in CLOUD_KEYS}
                        )
            schema = self.add_suggested_values_to_schema(
                schema, {k: v for k, v in user_input.items() if not isinstance(v, dict)}
            )
        return self.async_show_form(
            step_id=area,
            data_schema=schema,
            description_placeholders={"generator_url": _KNX_GENERATOR_URL} if area == "sensors" else None,
            errors=errors,
        )

    @property
    def _bridge_entry(self) -> config_entries.ConfigEntry:
        if isinstance(self, config_entries.OptionsFlow):
            return self.config_entry
        assert isinstance(self, config_entries.ConfigFlow)
        return self._get_reconfigure_entry()

    async def async_step_interfaces(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        self._area_edit = True
        return self.async_show_menu(
            step_id="interfaces",
            menu_options=["bridge_api", "bridge_control", "revoke"],
            description_placeholders={
                "read": _mark(self._options.get("bridge_key_hash")),
                "control": _mark(self._options.get("bridge_control_hash")),
            },
        )

    async def async_step_revoke(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Explicitly remove only grants the administrator selected."""
        if user_input is not None:
            for grant, keys in (
                (
                    "read",
                    (
                        "bridge_key_hash",
                        "bridge_forecast",
                        "bridge_diagnostics",
                        "bridge_rotation",
                        "bridge_standstill",
                    ),
                ),
                (
                    "control",
                    (
                        "bridge_control_hash",
                        "bridge_control_ip",
                        "bridge_limit_w",
                        "bridge_control_target",
                        "bridge_min_w",
                        "bridge_tls_port",
                    ),
                ),
            ):
                if user_input.get(grant) is True:
                    for key in keys:
                        self._options.pop(key, None)
            return self._create_flow_entry()
        return self.async_show_form(
            step_id="revoke",
            data_schema=vol.Schema(
                {
                    vol.Required(key, default=False): BooleanSelector(BooleanSelectorConfig())
                    for key in ("read", "control")
                }
            ),
        )

    async def async_step_bridge_control(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Grant access only to a single preselected limit from one TLS peer."""
        from ipaddress import ip_address
        from secrets import token_urlsafe

        from .bridge_api import bridge_key_hash, bridge_target

        self._area_edit = True
        errors: dict[str, str] = {}
        if user_input is None:
            self._control_key: str = token_urlsafe(32)
        elif not user_input.get("enable"):
            if not self._options.get("bridge_control_hash"):
                return self._create_flow_entry()
            errors["enable"] = "use_revoke"
        else:
            try:
                address = ip_address(user_input.get("client_ip", "").strip())
                if address.is_multicast or address.is_unspecified or not address.is_private:
                    raise ValueError
            except ValueError:
                errors["client_ip"] = "bridge_client_ip"
            else:
                if user_input.get("tls_port") and not 1024 <= user_input["tls_port"] <= 65535:
                    errors["tls_port"] = "bridge_port"
                if user_input.get("min_w", 0) > user_input["limit_w"] or 0 < user_input.get("min_w", 0) < 1000:
                    errors["min_w"] = "bridge_range"
            if not errors:
                for field in ("min_w", "tls_port"):
                    self._options.pop("bridge_" + field, None)
                    if user_input.get(field):
                        self._options["bridge_" + field] = int(user_input[field])
                self._options.update(
                    bridge_control_hash=bridge_key_hash(self._control_key)
                    if user_input.get("replace_key")
                    or not self._options.get("bridge_control_hash")
                    or self._options.get("bridge_control_target") != bridge_target(self._bridge_entry)
                    else self._options["bridge_control_hash"],
                    bridge_control_target=bridge_target(self._bridge_entry),
                    bridge_control_ip=str(address),
                    bridge_limit_w=int(user_input["limit_w"]),
                )
                return self._create_flow_entry()
        display = {
            **{
                k: self._options.get("bridge_" + k, default)
                for k, default in (("min_w", 0), ("tls_port", 0), ("limit_w", 4200))
            },
            # The stored option is bridge_control_ip (not bridge_client_ip);
            # a submitted input below overrides it so an error re-show keeps
            # the address the user just typed.
            "client_ip": self._options.get("bridge_control_ip", ""),
            **(user_input or {}),
        }
        return self.async_show_form(
            step_id="bridge_control",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        "enable",
                        default=bool(self._options.get("bridge_control_hash"))
                        and self._options.get("bridge_control_target") == bridge_target(self._bridge_entry),
                    ): BooleanSelector(BooleanSelectorConfig()),
                    vol.Optional("replace_key", default=False): BooleanSelector(BooleanSelectorConfig()),
                    vol.Optional("client_ip", default=display["client_ip"]): TextSelector(TextSelectorConfig()),
                    vol.Optional("min_w", default=display["min_w"]): _number(0, 20000, "W"),
                    vol.Optional("tls_port", default=display["tls_port"]): _number(0, 65535, ""),
                    vol.Required("limit_w", default=display["limit_w"]): _number(1000, 20000, "W"),
                }
            ),
            description_placeholders={"control_key": self._control_key, "entry_id": self._bridge_entry.entry_id},
            errors=errors,
        )

    async def async_step_optimizer(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        from .optimizer import configure

        self._area_edit = True
        errors = {}
        if user_input is not None:
            errors = configure(self._options, user_input)
            if not errors:
                return self._create_flow_entry()
        return self.async_show_form(step_id="optimizer", errors=errors, data_schema=_optimizer_schema(self._options))

    async def async_step_bridge_api(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        from secrets import token_urlsafe

        from .bridge_api import CONF_BRIDGE_KEY_HASH, FORECAST_SOURCES, bridge_key_hash, forecast_config

        self._area_edit = True
        errors = {}
        if user_input is not None and not user_input.get("enable") and self._options.get(CONF_BRIDGE_KEY_HASH):
            errors["enable"] = "use_revoke"
        elif user_input is not None:
            self._options.pop("bridge_forecast", None)
            if forecast := forecast_config(user_input):
                self._options["bridge_forecast"] = forecast
            self._options.pop("bridge_rotation", None)
            if user_input.get("rotation") and user_input.get("enable"):
                self._options["bridge_rotation"] = True
            self._options.pop("bridge_diagnostics", None)
            self._options.pop("bridge_standstill", None)
            if user_input.get("standstill"):
                self._options["bridge_standstill"] = int(user_input["standstill"])
            if user_input.get("diagnostics"):
                self._options["bridge_diagnostics"] = True
            if user_input.get("enable"):
                if user_input.get("replace_key") or not self._options.get(CONF_BRIDGE_KEY_HASH):
                    self._options[CONF_BRIDGE_KEY_HASH] = bridge_key_hash(self._bridge_key)
            else:
                self._options.pop(CONF_BRIDGE_KEY_HASH, None)
            return self._create_flow_entry()

        self._bridge_key: str = token_urlsafe(32)
        return self.async_show_form(
            step_id="bridge_api",
            errors=errors,
            data_schema=vol.Schema(
                {
                    vol.Required("enable", default=bool(self._options.get(CONF_BRIDGE_KEY_HASH))): BooleanSelector(
                        BooleanSelectorConfig()
                    ),
                    vol.Optional("replace_key", default=False): BooleanSelector(BooleanSelectorConfig()),
                    vol.Optional(
                        "diagnostics", default=self._options.get("bridge_diagnostics", False)
                    ): BooleanSelector(BooleanSelectorConfig()),
                    vol.Optional("rotation", default=self._options.get("bridge_rotation", False)): BooleanSelector(
                        BooleanSelectorConfig()
                    ),
                    vol.Optional(
                        "forecast_consent", default=bool(self._options.get("bridge_forecast"))
                    ): BooleanSelector(BooleanSelectorConfig()),
                    **{
                        vol.Optional(
                            k, **_entity_field_prefill(self._options.get("bridge_forecast", {}).get(k, ""))
                        ): EntitySelector(EntitySelectorConfig(domain=FORECAST_SOURCES[k]))
                        for k in FORECAST_SOURCES
                    },
                    vol.Optional("standstill", default=self._options.get("bridge_standstill", 0)): _number(
                        0, 240, "min"
                    ),
                }
            ),
            description_placeholders={"bridge_key": self._bridge_key, "entry_id": self._bridge_entry.entry_id},
        )

    def _flow_name_placeholder(self) -> str:
        raise NotImplementedError

    def _create_flow_entry(self) -> ConfigFlowResult:
        raise NotImplementedError

    async def _async_continue_optional_steps(self, after_step_id: str | None = None) -> ConfigFlowResult:
        """Show the next enabled optional step after ``after_step_id``, or finish.

        ``after_step_id=None`` starts from the beginning of
        _OPTIONAL_FLOW_STEPS (called once, right after options/zones). Each
        optional step then calls this again with its own step_id once
        submitted, so the steps stay chained in table order without any of
        them naming the next one directly.
        """
        if self._guided_active and after_step_id is not None:
            return await self._async_guided_next()
        start = 0
        if after_step_id is not None:
            for index, (step_id, _) in enumerate(_OPTIONAL_FLOW_STEPS):
                if step_id == after_step_id:
                    start = index + 1
                    break
            else:
                raise ValueError(f"Unknown optional flow step: {after_step_id!r}")

        for step_id, is_enabled in _OPTIONAL_FLOW_STEPS[start:]:
            if is_enabled(self._options):
                handler: Callable[[], Awaitable[ConfigFlowResult]] = getattr(self, f"async_step_{step_id}")
                return await handler()
        return await self._async_finish_options()

    async def async_step_guided_mode(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Choose how much detail the guided configuration should request."""
        if user_input is not None:
            self._guided_level = str(user_input[CONF_SETUP_LEVEL])
            return await self.async_step_guided_choose()
        current = str(self._options.get(CONF_SETUP_LEVEL, "standard"))
        return self.async_show_form(
            step_id="guided_mode",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_SETUP_LEVEL, default=current): SelectSelector(
                        SelectSelectorConfig(
                            options=list(_GUIDED_LEVELS),
                            mode=SelectSelectorMode.DROPDOWN,
                            translation_key="guided_level",
                        )
                    )
                }
            ),
            errors={},
        )

    async def async_step_guided_choose(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Select only the functions to add, remove, or adjust."""
        if user_input is not None:
            chosen = user_input.get(_GUIDED_CHOICE, [])
            self._guided_selected = [feature for feature in _GUIDED_FEATURES if feature in chosen]
            self._guided_index = 0
            self._guided_active = True
            return await self._async_guided_next()
        return self.async_show_form(
            step_id="guided_choose",
            data_schema=vol.Schema(
                {
                    vol.Optional(_GUIDED_CHOICE, default=[]): SelectSelector(
                        SelectSelectorConfig(
                            options=list(_GUIDED_FEATURES),
                            multiple=True,
                            mode=SelectSelectorMode.LIST,
                            translation_key="guided_features",
                        )
                    )
                }
            ),
            errors={},
        )

    async def _async_guided_next(self) -> ConfigFlowResult:
        if self._guided_index >= len(self._guided_selected):
            return await self.async_step_guided_review()
        feature = self._guided_selected[self._guided_index]
        if _GUIDED_FEATURES[feature][0] is not None:
            return await self.async_step_guided_toggle()
        return await self.async_step_guided_detail()

    async def async_step_guided_toggle(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask whether the selected function should be active."""
        feature = self._guided_selected[self._guided_index]
        toggle = _GUIDED_FEATURES[feature][0]
        assert toggle is not None
        if user_input is not None:
            self._options[toggle] = bool(user_input[toggle])
            if not self._options[toggle]:
                self._guided_index += 1
                return await self._async_guided_next()
            return await self.async_step_guided_detail()
        return self.async_show_form(
            step_id="guided_toggle",
            data_schema=_build_guided_field_schema(self._options, (toggle,)),
            errors={},
        )

    async def _async_complete_guided_feature(self, feature: str) -> ConfigFlowResult:
        self._guided_index += 1
        if feature == "plant":
            if int(self._options.get(CONF_ZONE_COUNT, 0)) > 0:
                return await self.async_step_zones()
            self._options[CONF_ZONE_ROOMS] = {}
        mapping_steps = {
            "predictive_advisor": "advisor_room_sources",
            "room_forwarding": "room_temp_forwarding",
            "humidity_forwarding": "humidity_forwarding",
            "storage_forwarding": "storage_temp_forwarding",
            "external_power": "external_power_forwarding",
            "knx": "knx_bridge",
        }
        toggle = _GUIDED_FEATURES[feature][0]
        if feature in mapping_steps and toggle is not None and bool(self._options[toggle]):
            handler: Callable[[], Awaitable[ConfigFlowResult]] = getattr(self, f"async_step_{mapping_steps[feature]}")
            return await handler()
        return await self._async_guided_next()

    async def async_step_guided_detail(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show only the selected function's fields at the chosen depth."""
        feature = self._guided_selected[self._guided_index]
        keys = _guided_detail_keys(feature, self._guided_level)
        room_details = CONF_ROOM_TEMP_FORWARDING_SEASON_START_MONTH in keys
        if room_details:
            circuits = self._options.get(CONF_HEATING_CIRCUITS, ["a"])
            keys += tuple(f"room_temp_forwarding_offset_{circuit}" for circuit in circuits)
        if user_input is not None:
            if room_details:
                user_input = {**user_input, CONF_HEATING_CIRCUITS: circuits}
                _normalize_room_forwarding_options(user_input)
                user_input.pop(CONF_HEATING_CIRCUITS)
            for optional_key in (
                CONF_DYNAMIC_PRICE_ENTITY,
                CONF_ADVISOR_PV_FORECAST_ENTITY,
                CONF_AI_TASK_ENTITY,
                CONF_COMFORT_WINDOWS,
                CONF_WEATHER_ENTITY,
            ):
                if optional_key in keys:
                    user_input.setdefault(optional_key, "")
            if feature == "comfort" and str(user_input.get(CONF_COMFORT_WINDOWS, "")).strip():
                circuits = {str(circuit).lower() for circuit in self._options.get(CONF_HEATING_CIRCUITS, ["a"])}
                try:
                    parse_schedule_rows(str(user_input[CONF_COMFORT_WINDOWS]), circuits)
                except ValueError:
                    return self.async_show_form(
                        step_id="guided_detail",
                        data_schema=_build_guided_field_schema({**self._options, **user_input}, keys),
                        errors={CONF_COMFORT_WINDOWS: "invalid_comfort_windows"},
                    )
            if feature == "energy" and CONF_SEASON_START_MONTH in user_input:
                # The NumberSelector bounds the field in the UI; this guard
                # keeps a hand-crafted submit from storing a month that no
                # season can start with.
                try:
                    season_month = int(user_input[CONF_SEASON_START_MONTH])
                except (TypeError, ValueError):
                    season_month = 0
                if not 1 <= season_month <= 12:
                    # The rejected number stays visible for correction; a value
                    # that is no number at all (0 by then) must not prefill
                    # the selector, whose default is built with int().
                    return self.async_show_form(
                        step_id="guided_detail",
                        data_schema=_build_guided_field_schema(
                            {**self._options, **user_input, CONF_SEASON_START_MONTH: season_month}, keys
                        ),
                        errors={CONF_SEASON_START_MONTH: "invalid_season_start_month"},
                    )
            if feature == "ai_advisor" and (CONF_AI_PROVIDER in keys or CONF_AI_UNVERIFIED_TEXT in user_input):
                try:
                    _validate_ai_options(self._options, user_input)
                except AdvisorError as err:
                    return self.async_show_form(
                        step_id="guided_detail",
                        data_schema=_build_guided_field_schema({**self._options, **user_input}, keys),
                        errors={"base": str(err)},
                    )
            if feature == "weather" and not user_input.get(CONF_WEATHER_ENTITY):
                return self.async_show_form(
                    step_id="guided_detail",
                    data_schema=_build_guided_field_schema(self._options, keys),
                    errors={CONF_WEATHER_ENTITY: "weather_entity_required"},
                )
            self._options.update(user_input)
            return await self._async_complete_guided_feature(feature)
        if not keys:
            return await self._async_complete_guided_feature(feature)
        return self.async_show_form(
            step_id="guided_detail",
            data_schema=_build_guided_field_schema(self._options, keys),
            errors={},
        )

    async def async_step_guided_review(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Commit the reviewed changes only after an explicit final click."""
        if user_input is not None and user_input.get(_GUIDED_CONFIRM) is True:
            self._options[CONF_SETUP_LEVEL] = self._guided_level
            if self._new_features_enabled():
                return await self.async_step_feature_notice()
            return self._create_flow_entry()
        return self.async_show_form(
            step_id="guided_review",
            data_schema=vol.Schema(
                {vol.Required(_GUIDED_CONFIRM, default=False): BooleanSelector(BooleanSelectorConfig())}
            ),
            description_placeholders={
                "selected_count": str(len(self._guided_selected)),
            },
            errors={"base": "guided_review_required"} if user_input is not None else {},
        )

    async def _async_finish_options(self) -> ConfigFlowResult:
        """Require acknowledgement when new beta features are enabled."""
        if not self._feature_notice_confirmed and self._new_features_enabled():
            return await self.async_step_feature_notice()
        return self._create_flow_entry()

    def _new_features_enabled(self) -> bool:
        if self._area_edit:
            defaults = _default_options()
            return any(
                self._options.get(key, defaults.get(key)) and not self._previous_options.get(key, defaults.get(key))
                for key in (
                    CONF_AI_ADVISOR,
                    CONF_AI_UNVERIFIED_TEXT,
                    CONF_ENERGY_MANAGER,
                    CONF_COMFORT_SCHEDULE,
                    CONF_EXTERNAL_POWER_FORWARDING,
                    CONF_ROOM_TEMP_FORWARDING,
                    CONF_HUMIDITY_FORWARDING,
                    CONF_STORAGE_TEMP_FORWARDING,
                    CONF_KNX_BRIDGE,
                    CONF_KNX_RECEIVE,
                    CONF_HEALTH_MONITOR,
                    CONF_WEATHER_PREHEAT,
                    CONF_HEATING_CURVE_ASSISTANT,
                )
            ) or (
                self._options.get(CONF_FEATURE_PROFILE, DEFAULT_FEATURE_PROFILE) == FEATURE_PROFILE_SMART
                and self._previous_options.get(CONF_FEATURE_PROFILE, DEFAULT_FEATURE_PROFILE) != FEATURE_PROFILE_SMART
            )
        flags = (
            CONF_AI_ADVISOR,
            CONF_ENERGY_MANAGER,
            CONF_HEALTH_MONITOR,
            CONF_COMFORT_SCHEDULE,
            CONF_HEATING_CURVE_ASSISTANT,
            CONF_WEATHER_PREHEAT,
            CONF_EXTERNAL_POWER_FORWARDING,
        )
        # A snapshot of the previous options only exists after a hub menu was
        # shown, and showing one switches the flow to area editing above. What
        # reaches this point is therefore a first setup with nothing to compare
        # against: every enabled beta feature counts as newly enabled.
        return self._options.get(CONF_FEATURE_PROFILE) == FEATURE_PROFILE_SMART or any(
            self._options.get(flag, False) for flag in flags
        )

    async def async_step_feature_notice(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Confirm newly enabled beta features before saving."""
        if user_input is not None and user_input.get(_CONFIRM_NEW_FEATURES) is True:
            self._feature_notice_confirmed = True
            return self._create_flow_entry()
        return self.async_show_form(
            step_id="feature_notice",
            data_schema=vol.Schema(
                {vol.Required(_CONFIRM_NEW_FEATURES, default=False): BooleanSelector(BooleanSelectorConfig())}
            ),
            errors={"base": "feature_notice_required"} if user_input is not None else {},
        )

    async def async_step_options(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            submitted_options = _flatten_options_input(user_input)
            for optional_key in (
                CONF_DYNAMIC_PRICE_ENTITY,
                CONF_ADVISOR_PV_FORECAST_ENTITY,
                CONF_AI_TASK_ENTITY,
                CONF_COMFORT_WINDOWS,
                CONF_WEATHER_ENTITY,
            ):
                submitted_options.setdefault(optional_key, "")
            _normalize_room_forwarding_options(submitted_options)
            try:
                _validate_ai_options(self._options, submitted_options)
            except AdvisorError as err:
                return self.async_show_form(
                    step_id="options",
                    data_schema=_build_options_schema({**self._options, **submitted_options}),
                    description_placeholders={"name": self._flow_name_placeholder()},
                    errors={"base": str(err)},
                )
            rows = str(submitted_options.get(CONF_COMFORT_WINDOWS, ""))
            if rows.strip():
                circuits = {
                    str(circuit).lower()
                    for circuit in submitted_options.get(
                        CONF_HEATING_CIRCUITS, self._options.get(CONF_HEATING_CIRCUITS, ["a"])
                    )
                }
                try:
                    parse_schedule_rows(rows, circuits)
                except ValueError:
                    return self.async_show_form(
                        step_id="options",
                        data_schema=_build_options_schema({**self._options, **submitted_options}),
                        description_placeholders={"name": self._flow_name_placeholder()},
                        errors={CONF_COMFORT_WINDOWS: "invalid_comfort_windows"},
                    )
            self._options.update(submitted_options)
            if int(submitted_options.get(CONF_ZONE_COUNT, 0)) > 0:
                return await self.async_step_zones()
            self._options[CONF_ZONE_ROOMS] = {}
            return await self._async_continue_optional_steps()

        return self.async_show_form(
            step_id="options",
            data_schema=_build_options_schema(self._options),
            description_placeholders={"name": self._flow_name_placeholder()},
            errors={},
        )

    async def async_step_zones(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        zone_count = int(self._options.get(CONF_ZONE_COUNT, 0))
        if user_input is not None:
            zone_rooms: dict[int, int] = {z: int(user_input.get(f"zone_{z}_rooms", 1)) for z in range(zone_count)}
            self._options[CONF_ZONE_ROOMS] = zone_rooms
            if self._guided_active:
                return await self._async_guided_next()
            return await self._async_continue_optional_steps()

        return self.async_show_form(
            step_id="zones",
            data_schema=_build_zones_schema(self._options, zone_count),
            description_placeholders={"zone_count": str(zone_count)},
            errors={},
        )

    async def async_step_advisor_room_sources(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            _store_advisor_room_temp_entities(self._options, user_input)
            return await self._async_continue_optional_steps("advisor_room_sources")

        return self.async_show_form(
            step_id="advisor_room_sources",
            data_schema=_build_advisor_room_sources_schema(self._options),
            description_placeholders={"name": self._flow_name_placeholder()},
            errors={},
        )

    async def async_step_room_temp_forwarding(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            _store_room_temp_forwarding_entities(self._options, user_input)
            return await self._async_continue_optional_steps("room_temp_forwarding")

        return self.async_show_form(
            step_id="room_temp_forwarding",
            data_schema=_build_room_temp_forwarding_schema(self._options),
            description_placeholders={"name": self._flow_name_placeholder()},
            errors={},
        )

    async def async_step_humidity_forwarding(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            _store_humidity_forwarding_entity(self._options, user_input)
            return await self._async_continue_optional_steps("humidity_forwarding")

        return self.async_show_form(
            step_id="humidity_forwarding",
            data_schema=_build_humidity_forwarding_schema(self._options),
            description_placeholders={"name": self._flow_name_placeholder()},
            errors={},
        )

    async def async_step_storage_temp_forwarding(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            _store_storage_temp_forwarding_entities(self._options, user_input)
            return await self._async_continue_optional_steps("storage_temp_forwarding")

        return self.async_show_form(
            step_id="storage_temp_forwarding",
            data_schema=_build_storage_temp_forwarding_schema(self._options),
            description_placeholders={"name": self._flow_name_placeholder()},
            errors={},
        )

    async def async_step_external_power_forwarding(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            _store_external_power_forwarding_entities(self._options, user_input)
            self._options[CONF_EXTERNAL_POWER_PV_ZERO_WORKAROUND] = bool(
                user_input.get(CONF_EXTERNAL_POWER_PV_ZERO_WORKAROUND, DEFAULT_EXTERNAL_POWER_PV_ZERO_WORKAROUND)
            )
            self._options[CONF_EXTERNAL_POWER_BATTERY_SIGN] = str(
                user_input.get(CONF_EXTERNAL_POWER_BATTERY_SIGN, DEFAULT_EXTERNAL_POWER_BATTERY_SIGN)
            )
            self._options[CONF_EXTERNAL_POWER_GRID_SIGN] = str(
                user_input.get(CONF_EXTERNAL_POWER_GRID_SIGN, DEFAULT_EXTERNAL_POWER_GRID_SIGN)
            )
            if self._options[CONF_EXTERNAL_POWER_FORWARDING_ENTITIES].get(
                EXTERNAL_POWER_GRID_KEY, ""
            ).strip() and not grid_meter_is_usable(self._options[CONF_EXTERNAL_POWER_FORWARDING_ENTITIES]):
                return self.async_show_form(
                    step_id="external_power_forwarding",
                    data_schema=_build_external_power_forwarding_schema(self._options),
                    description_placeholders={"name": self._flow_name_placeholder()},
                    errors={"base": "grid_power_unused"},
                )
            return await self._async_continue_optional_steps("external_power_forwarding")

        return self.async_show_form(
            step_id="external_power_forwarding",
            data_schema=_build_external_power_forwarding_schema(self._options),
            description_placeholders={"name": self._flow_name_placeholder()},
            errors={},
        )

    async def async_step_knx_bridge(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            base_address = str(user_input.get(CONF_KNX_BASE_ADDRESS, "")).strip()
            try:
                validate_base_address(base_address)
            except InvalidGroupAddressError:
                errors[CONF_KNX_BASE_ADDRESS] = "invalid_knx_base_address"
            try:
                overrides = _parse_knx_overrides(str(user_input.get(CONF_KNX_OVERRIDES, "")))
            except InvalidGroupAddressError:
                errors[CONF_KNX_OVERRIDES] = "invalid_knx_overrides"
                overrides = {}
            groups = [group for group in user_input.get(CONF_KNX_GROUPS) or [] if group in OBJECT_GROUPS]
            if not groups:
                errors[CONF_KNX_GROUPS] = "no_knx_groups"
            if CONF_KNX_BASE_ADDRESS not in errors:
                # A collision is always caused by an override claiming an
                # address another served object already uses — derived
                # addresses are unique by construction.
                try:
                    resolve_group_addresses(base_address, overrides=overrides, groups=groups)
                except InvalidGroupAddressError:
                    errors[CONF_KNX_OVERRIDES] = "invalid_knx_overrides"
            if not errors:
                self._options[CONF_KNX_BASE_ADDRESS] = base_address
                self._options[CONF_KNX_GROUPS] = groups
                self._options[CONF_KNX_OVERRIDES] = overrides
                return await self._async_continue_optional_steps("knx_bridge")
            self._options[CONF_KNX_BASE_ADDRESS] = base_address
            self._options[CONF_KNX_GROUPS] = groups or list(OBJECT_GROUPS)

        return self.async_show_form(
            step_id="knx_bridge",
            data_schema=_build_knx_bridge_schema(self._options),
            description_placeholders={
                "name": self._flow_name_placeholder(),
                "object_count": str(len(KNX_OBJECTS)),
                "generator_url": _KNX_GENERATOR_URL,
            },
            errors=errors,
        )


class IdmHeatpumpOptionsFlow(_IdmOptionsStepsMixin, config_entries.OptionsFlow):
    def __init__(self) -> None:
        self._options: dict[str, Any] = {}
        self._previous_options: dict[str, Any] = {}
        self._feature_notice_confirmed = False
        self._guided_selected: list[str] = []
        self._guided_index = 0
        self._guided_level = "standard"
        self._guided_active = False

    def _flow_name_placeholder(self) -> str:
        return str(self.config_entry.title)

    def _create_flow_entry(self) -> ConfigFlowResult:
        self._prepare_options_for_save()
        return self.async_create_entry(data=self._options)

    async def async_step_configuration(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self._show_hub("init")

    async def async_step_write_protection(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Change only the plant write lock, retaining all other options."""
        if user_input is not None:
            return self.async_create_entry(
                data={**self.config_entry.options, CONF_WRITE_PROTECTION: user_input[CONF_WRITE_PROTECTION]}
            )
        return self.async_show_form(
            step_id="write_protection", data_schema=_build_guided_field_schema(self._options, (CONF_WRITE_PROTECTION,))
        )

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        self._options = dict(self.config_entry.options)
        self._previous_options = dict(self.config_entry.options)
        return self._show_hub("init")
