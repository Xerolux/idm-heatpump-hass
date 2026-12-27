"""Config flow for IDM Heatpump integration."""

from __future__ import annotations

# IDM Heatpump for Home Assistant
# © 2026 Xerolux — unofficial community integration for IDM Navigator 2.0 / 10 heat pumps
# Created by Xerolux | https://github.com/Xerolux/idm-heatpump-hass
# SPDX-License-Identifier: MIT
import asyncio
import logging
import socket
from collections.abc import Awaitable, Callable, Mapping
from enum import StrEnum
from time import monotonic
from typing import Any

from homeassistant import config_entries
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_PORT
from homeassistant.core import callback
from homeassistant.data_entry_flow import section
from homeassistant.helpers.selector import (
    BooleanSelector,
    BooleanSelectorConfig,
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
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
    REPORT_TYPES,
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
    CONF_DETECTED_NAVIGATOR_VERSION,
    CONF_DETECTED_SOFTWARE_VERSION,
    CONF_DETECTED_WEB_VARIANT,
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
    CONF_MODBUS_CONNECT_DELAY,
    CONF_MODBUS_MAX_RETRIES,
    CONF_MODBUS_MESSAGE_SPACING,
    CONF_MODBUS_PROXY,
    CONF_MODBUS_TIMEOUT,
    CONF_MODEL_OVERRIDE,
    CONF_PLANT_MODEL,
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
    CONF_SLAVE_ID,
    CONF_SOLAR_THERMAL,
    CONF_STORAGE_TEMP_FORWARDING,
    CONF_STORAGE_TEMP_FORWARDING_ENTITIES,
    CONF_STORAGE_TEMP_FORWARDING_INTERVAL,
    CONF_STORAGE_TEMP_FORWARDING_TOLERANCE,
    CONF_WEATHER_ENTITY,
    CONF_WEATHER_PREHEAT,
    CONF_WEATHER_PREHEAT_THRESHOLD,
    CONF_WEB_ENABLED,
    CONF_WEB_HOST,
    CONF_WEB_ONLY,
    CONF_WEB_PIN,
    CONF_WEB_SCAN_INTERVAL,
    CONF_WEB_TIME_PROGRAM_CALENDARS,
    CONF_WEB_TIME_PROGRAMS,
    CONF_WRITE_COOLDOWN,
    CONF_WRITE_PROTECTION,
    CONF_ZONE_COUNT,
    CONF_ZONE_ROOMS,
    CONFIG_FLOW_TCP_TIMEOUT,
    CONNECTION_MODE_OPTIONS,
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
    DEFAULT_MODBUS_CONNECT_DELAY,
    DEFAULT_MODBUS_MAX_RETRIES,
    DEFAULT_MODBUS_MESSAGE_SPACING,
    DEFAULT_MODBUS_TIMEOUT,
    DEFAULT_MODEL_OVERRIDE,
    DEFAULT_POLLING_JITTER,
    DEFAULT_PORT,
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
    DEFAULT_SLAVE_ID,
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
    DOMAIN,
    EXTERNAL_POWER_GRID_KEY,
    FEATURE_PROFILE_OPTIONS,
    FEATURE_PROFILE_SMART,
    HEATING_CIRCUITS,
    MAX_EEPROM_WRITE_INTERVAL,
    MAX_KNX_RESEND_INTERVAL,
    MAX_KNX_TOLERANCE,
    MAX_MODBUS_CONNECT_DELAY,
    MAX_MODBUS_MAX_RETRIES,
    MAX_MODBUS_MESSAGE_SPACING,
    MAX_MODBUS_TIMEOUT,
    MAX_POLLING_JITTER,
    MAX_ROOM_COUNT,
    MAX_ROOM_TEMP_FORWARDING_OFFSET,
    MAX_WRITE_COOLDOWN,
    MAX_ZONE_COUNT,
    MIN_EEPROM_WRITE_INTERVAL,
    MIN_KNX_RESEND_INTERVAL,
    MIN_KNX_TOLERANCE,
    MIN_MODBUS_CONNECT_DELAY,
    MIN_MODBUS_MAX_RETRIES,
    MIN_MODBUS_MESSAGE_SPACING,
    MIN_MODBUS_TIMEOUT,
    MIN_POLLING_JITTER,
    MIN_ROOM_TEMP_FORWARDING_OFFSET,
    MIN_WRITE_COOLDOWN,
    MODEL_OVERRIDE_OPTIONS,
    REFERENCE_HEATER_FUEL_NONE,
    REFERENCE_HEATER_FUELS,
    REGISTER_ADDRESS_CONNECTION_PROBE,
    REGISTER_COUNT_CONNECTION_PROBE,
    SCAN_INTERVAL_MAX,
    SCAN_INTERVAL_MIN,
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
from .library_adapter import get_idm_client
from .log_filter import install_library_log_filter
from .network_scan import (
    InvalidSubnetError,
    ModbusTcpHost,
    async_get_default_subnet,
    async_scan_modbus_tcp_hosts,
)
from .plant_models import (
    PLANT_MODEL_FAMILIES,
    PLANT_MODEL_OTHER,
    PLANT_MODEL_UNSPECIFIED,
    canonical_plant_model,
    plant_model_family,
    plant_model_select_default,
)
from .registers import normalize_zone_rooms
from .room_temp_forwarding import normalize_sources
from .telemetry import plant_model_text
from .web_data import IdmWebAuthenticationFailed, async_read_web_supplement, web_pin_configured

_LOGGER = logging.getLogger(__name__)


class _ModbusConnectionStatus(StrEnum):
    """Result of the setup-time Modbus connection check."""

    SUCCESS = "success"
    HOST_NOT_FOUND = "host_not_found"
    CONNECTION_REFUSED = "modbus_connection_refused"
    TIMEOUT = "modbus_timeout"
    UNREACHABLE = "modbus_unreachable"
    NO_RESPONSE = "modbus_no_response"
    FAILED = "cannot_connect"


_MODBUS_SETUP_URL = (
    "https://xerolux.github.io/idm-heatpump-hass/docs/installation-and-setup/#enable-modbus-tcp-on-the-idm-heat-pump"
)

_KNX_GENERATOR_URL = "https://xerolux.github.io/idm-heatpump-hass/docs/knx-generator/"


class _WebSupplementConnectionFailed(Exception):
    """Raised when web-only setup cannot read the local Navigator web UI."""


def _connection_error_key(result: _ModbusConnectionStatus | bool) -> str | None:
    """Translate a connection result to a config-flow error key."""
    if result is True or result is _ModbusConnectionStatus.SUCCESS:
        return None
    if isinstance(result, _ModbusConnectionStatus):
        return result.value
    return _ModbusConnectionStatus.FAILED.value


# Optional manual Navigator model override. Initial setup asks for it only after
# automatic detection so users can make an informed choice. Reconfigure keeps it
# available as an advanced field for repairing an existing entry.
_MODEL_OVERRIDE_SELECTOR: SelectSelector = SelectSelector(
    SelectSelectorConfig(
        options=list(MODEL_OVERRIDE_OPTIONS),
        mode=SelectSelectorMode.DROPDOWN,
        translation_key="model_override",
    )
)


_SETUP_WEB_ACCESS = "setup_web_access"

# Network scan step: the subnet field the scan form asks for, and the
# fallback suggestion when Home Assistant's adapter list yields nothing.
_SCAN_SUBNET = "scan_subnet"
_DEFAULT_SCAN_SUBNET = "192.168.1.0/24"


# Initial setup defaults to full local Modbus + Navigator web access. Users who
# deliberately want Modbus only must switch the web-access field off.
STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_NAME): TextSelector(TextSelectorConfig(type=TextSelectorType.TEXT)),
        vol.Required(CONF_HOST): TextSelector(TextSelectorConfig(type=TextSelectorType.TEXT)),
        vol.Required(CONF_PORT, default=DEFAULT_PORT): NumberSelector(
            NumberSelectorConfig(min=1, max=65535, mode=NumberSelectorMode.BOX)
        ),
        vol.Optional(
            CONF_SLAVE_ID,
            default=DEFAULT_SLAVE_ID,
            description={"advanced": True},
        ): NumberSelector(NumberSelectorConfig(min=1, max=247, mode=NumberSelectorMode.BOX)),
        vol.Required(_SETUP_WEB_ACCESS, default=True): BooleanSelector(BooleanSelectorConfig()),
        vol.Optional(CONF_WEB_PIN): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
        vol.Optional(CONF_MODBUS_PROXY, default=False): BooleanSelector(BooleanSelectorConfig()),
        vol.Optional(CONF_WEB_HOST): TextSelector(TextSelectorConfig(type=TextSelectorType.TEXT)),
    }
)

# Schema for reconfigure – values are injected via add_suggested_values_to_schema
_PLANT_FAMILY = "plant_model_family"
_PLANT_MODEL_TEXT = "plant_model_other"
_PLANT_FAMILY_SELECTOR: SelectSelector = SelectSelector(
    SelectSelectorConfig(
        options=[PLANT_MODEL_UNSPECIFIED, *PLANT_MODEL_FAMILIES, PLANT_MODEL_OTHER],
        mode=SelectSelectorMode.DROPDOWN,
        translation_key="plant_model_family",
    )
)
_PLANT_MODEL_SELECTORS: dict[str, SelectSelector] = {
    family: SelectSelector(
        SelectSelectorConfig(options=list(models), mode=SelectSelectorMode.DROPDOWN, translation_key="plant_model")
    )
    for family, models in PLANT_MODEL_FAMILIES.items()
}


def _plant_free_text(stored: object) -> str:
    """Free text a form offers again for a stored unlisted model."""
    if stored is None or plant_model_select_default(stored) != PLANT_MODEL_OTHER:
        return ""
    return str(stored)


def _plant_family_default(stored: object) -> str:
    """Family select value for a stored model: its family, other, or none."""
    family = plant_model_family(stored)
    return family if family is not None else plant_model_select_default(stored)


def _plant_model_default(stored: object, family: str) -> str:
    """Model a family form preselects: the stored one when it belongs to the family."""
    known = canonical_plant_model(stored)
    if known is not None and plant_model_family(known) == family:
        return known
    return PLANT_MODEL_FAMILIES.get(family, ("",))[0]


def _resolve_plant_model(user_input: Mapping[str, Any], stored: object) -> tuple[str, bool]:
    """Resolve the family and model fields of one form.

    Returns the model to store and whether it is usable. The model is ``""``
    for none; the form is unusable only when a text was entered that the
    report schema cannot carry.
    """
    family = user_input.get(_PLANT_FAMILY)
    if family == PLANT_MODEL_OTHER:
        text = user_input.get(_PLANT_MODEL_TEXT, _plant_free_text(stored))
        model = plant_model_text(text) or ""
        return model, bool(model) or not str(text or "").strip()
    choice = user_input.get(CONF_PLANT_MODEL)
    model = canonical_plant_model(choice) or plant_model_text(choice) or ""
    return model, bool(model)


STEP_RECONFIGURE_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): TextSelector(TextSelectorConfig(type=TextSelectorType.TEXT)),
        vol.Required(CONF_PORT, default=DEFAULT_PORT): NumberSelector(
            NumberSelectorConfig(min=1, max=65535, mode=NumberSelectorMode.BOX)
        ),
        vol.Optional(
            CONF_SLAVE_ID,
            default=DEFAULT_SLAVE_ID,
            description={"advanced": True},
        ): NumberSelector(NumberSelectorConfig(min=1, max=247, mode=NumberSelectorMode.BOX)),
        vol.Required(_SETUP_WEB_ACCESS, default=True): BooleanSelector(BooleanSelectorConfig()),
        vol.Optional(CONF_WEB_PIN): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
        vol.Optional(CONF_MODBUS_PROXY, default=False): BooleanSelector(BooleanSelectorConfig()),
        vol.Optional(CONF_WEB_HOST): TextSelector(TextSelectorConfig(type=TextSelectorType.TEXT)),
        vol.Optional(
            CONF_MODEL_OVERRIDE,
            default=DEFAULT_MODEL_OVERRIDE,
            description={"advanced": True},
        ): _MODEL_OVERRIDE_SELECTOR,
    }
)

_CIRCUIT_SELECTOR: SelectSelector = SelectSelector(
    SelectSelectorConfig(
        options=HEATING_CIRCUITS,
        multiple=True,
        mode=SelectSelectorMode.LIST,
        translation_key="heating_circuit",
    )
)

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


def _build_modbus_failed_schema(data: dict[str, Any]) -> vol.Schema:
    """Build the recovery form shown after a failed Modbus check."""
    schema: dict[Any, Any] = {
        vol.Required("action", default="retry"): SelectSelector(
            SelectSelectorConfig(
                options=["retry", "web_only"],
                mode=SelectSelectorMode.DROPDOWN,
                translation_key="modbus_failed_action",
            )
        ),
        vol.Required(CONF_WEB_PIN, default=_clean_pin(data.get(CONF_WEB_PIN))): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        ),
    }
    if _uses_modbus_proxy(data):
        schema[vol.Required(CONF_WEB_HOST, default=str(data.get(CONF_WEB_HOST, "")))] = TextSelector(
            TextSelectorConfig(type=TextSelectorType.TEXT)
        )
    return vol.Schema(schema)


_OPTIONS_FEATURES_SECTION = "features"
_OPTIONS_ROOM_SECTION = "room_temperature_forwarding"
_OPTIONS_HUMIDITY_SECTION = "humidity_forwarding_section"
_OPTIONS_STORAGE_SECTION = "storage_temp_forwarding_section"
_OPTIONS_KNX_SECTION = "knx_bridge_section"
_OPTIONS_MODBUS_SECTION = "advanced_modbus"
_OPTIONS_SECTION_KEYS = (
    _OPTIONS_FEATURES_SECTION,
    _OPTIONS_ROOM_SECTION,
    _OPTIONS_HUMIDITY_SECTION,
    _OPTIONS_STORAGE_SECTION,
    _OPTIONS_KNX_SECTION,
    _OPTIONS_MODBUS_SECTION,
)

_SETUP_PROFILE = "profile"
_SETUP_PROFILE_RECOMMENDED = "recommended"
_SETUP_PROFILE_RELIABLE = "reliable_network"
_SETUP_PROFILE_MULTI_CLIENT = "multiple_clients"
_SETUP_PROFILE_CUSTOM = "custom"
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
        (CONF_HEATING_CIRCUITS, CONF_DIFFERENTIAL_CIRCUITS, CONF_ZONE_COUNT),
        (CONF_SCAN_INTERVAL, CONF_HIDE_UNUSED, CONF_WRITE_PROTECTION),
        (),
    ),
    "profile": (None, (CONF_FEATURE_PROFILE,), (), ()),
    "ai_advisor": (CONF_AI_ADVISOR, (CONF_AI_URL, CONF_AI_MODEL, CONF_AI_LANGUAGE, *AI_EXTRA_DEFAULTS), (), ()),
    "health": (
        CONF_HEALTH_MONITOR,
        (),
        (CONF_SHORT_CYCLE_MINUTES, CONF_CYCLING_STARTS_PER_HOUR, CONF_CYCLING_CRITICAL_RUN_MINUTES),
        (CONF_CYCLING_STARTS_PER_DAY,),
    ),
    "predictive_advisor": (
        CONF_PREDICTIVE_ADVISOR,
        (CONF_ADVISOR_PV_FORECAST_ENTITY,),
        (CONF_ADVISOR_DESIGN_OUTDOOR_TEMP, CONF_ADVISOR_RATED_POWER_KW),
        (),
    ),
    "energy": (
        None,
        (CONF_DYNAMIC_PRICE_ENTITY, CONF_ADVISOR_PV_FORECAST_ENTITY),
        (CONF_ENERGY_PRICE, CONF_ENERGY_CO2_FACTOR, CONF_SEASON_START_MONTH, CONF_REFERENCE_HEATER_FUEL),
        (
            CONF_ENERGY_MIN_PERIOD_KWH,
            CONF_REFERENCE_HEATER_PRICE,
            CONF_REFERENCE_HEATER_EFFICIENCY,
        ),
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
    "web": (
        CONF_WEB_ENABLED,
        (CONF_WEB_ENABLED, CONF_WEB_TIME_PROGRAMS, CONF_WEB_TIME_PROGRAM_CALENDARS),
        (CONF_WEB_SCAN_INTERVAL,),
        (),
    ),
    "room_forwarding": (
        CONF_ROOM_TEMP_FORWARDING,
        (),
        (CONF_ROOM_TEMP_FORWARDING_INTERVAL,),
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


def _options_for_profile(profile: str) -> dict[str, Any]:
    """Return recommended options adjusted for a guided setup profile."""
    options = _default_options()
    if profile == _SETUP_PROFILE_RELIABLE:
        # A slow endpoint gets air between requests as well as more patience per
        # request: 50 ms costs a fraction of a second over a full poll, but keeps
        # a busy controller from answering "device busy" to the next batch.
        options.update(
            {
                CONF_SCAN_INTERVAL: 30,
                CONF_MODBUS_TIMEOUT: 20.0,
                CONF_MODBUS_MAX_RETRIES: 5,
                CONF_MODBUS_MESSAGE_SPACING: 0.05,
            }
        )
    elif profile == _SETUP_PROFILE_MULTI_CLIENT:
        # A gateway shared with other Modbus clients benefits most from pacing:
        # jitter spreads the polls, spacing keeps this integration from filling
        # the link back-to-back while another client waits for its turn.
        options.update(
            {
                CONF_SCAN_INTERVAL: 30,
                CONF_POLLING_JITTER: 20,
                CONF_MODBUS_MESSAGE_SPACING: 0.1,
            }
        )
    return options


def _apply_detected_plant(options: dict[str, Any], detected: dict[str, Any] | None) -> dict[str, Any]:
    """Seed the plant topology a live detection read into fresh options.

    Heating circuits, zone count and cascade come from the controller itself,
    so the following steps open with the real plant instead of the safe
    defaults. ``None`` (no or unusable detection) keeps the defaults: a flaky
    probe must never block onboarding.
    """
    if not detected:
        return options
    seeded = dict(options)
    seeded[CONF_HEATING_CIRCUITS] = list(detected["circuits"])
    seeded[CONF_ZONE_COUNT] = int(detected["zone_count"])
    seeded[CONF_ENABLE_CASCADE] = bool(detected["cascade"])
    return seeded


def _detected_plant_summary(detected: dict[str, Any] | None) -> str:
    """Render the detected topology as one data line for the review step.

    The values are data, not translations — like ``connected`` and
    ``not detected`` in the same description — so every language reads the
    same technical summary.
    """
    if not detected:
        return "not detected"
    circuits = ", ".join(circuit.upper() for circuit in detected["circuits"])
    zones = int(detected["zone_count"])
    parts = [f"{detected['model']}", f"heating circuits {circuits}"]
    if zones:
        parts.append(f"{zones} zone module{'s' if zones != 1 else ''}")
    if detected["cascade"]:
        parts.append("cascade present")
    return ", ".join(parts)


def _build_setup_review_schema(data: dict[str, Any], stored_model: object = "") -> vol.Schema:
    """Build the post-detection review: heat pump family, Navigator check and setup profile."""
    return vol.Schema(
        {
            vol.Required(_PLANT_FAMILY, default=_plant_family_default(stored_model)): _PLANT_FAMILY_SELECTOR,
            vol.Required(
                CONF_MODEL_OVERRIDE,
                default=data.get(CONF_MODEL_OVERRIDE, DEFAULT_MODEL_OVERRIDE),
            ): _MODEL_OVERRIDE_SELECTOR,
            vol.Required(_SETUP_PROFILE, default="standard"): SelectSelector(
                SelectSelectorConfig(
                    options=list(_GUIDED_LEVELS),
                    mode=SelectSelectorMode.DROPDOWN,
                    translation_key="setup_profile",
                )
            ),
        }
    )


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


def _build_options_schema(options: dict[str, Any]) -> vol.Schema:
    circuits_default = options.get(CONF_HEATING_CIRCUITS, ["a"])
    if "a" not in circuits_default:
        circuits_default = ["a"] + [c for c in circuits_default if c != "a"]

    return vol.Schema(
        {
            vol.Required(
                CONF_SCAN_INTERVAL,
                default=int(options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)),
            ): NumberSelector(
                NumberSelectorConfig(
                    min=SCAN_INTERVAL_MIN,
                    max=SCAN_INTERVAL_MAX,
                    step=1,
                    mode=NumberSelectorMode.SLIDER,
                    unit_of_measurement="s",
                )
            ),
            vol.Required(
                CONF_HIDE_UNUSED,
                default=options.get(CONF_HIDE_UNUSED, DEFAULT_HIDE_UNUSED),
            ): BooleanSelector(BooleanSelectorConfig()),
            vol.Required(
                CONF_WRITE_PROTECTION,
                default=options.get(CONF_WRITE_PROTECTION, DEFAULT_WRITE_PROTECTION),
            ): BooleanSelector(BooleanSelectorConfig()),
            vol.Required(
                CONF_HEATING_CIRCUITS,
                default=circuits_default,
            ): _CIRCUIT_SELECTOR,
            vol.Optional(
                CONF_DIFFERENTIAL_CIRCUITS,
                default=options.get(CONF_DIFFERENTIAL_CIRCUITS, []),
            ): _CIRCUIT_SELECTOR,
            vol.Required(
                CONF_ZONE_COUNT,
                default=int(options.get(CONF_ZONE_COUNT, 0)),
            ): NumberSelector(
                NumberSelectorConfig(
                    min=0,
                    max=MAX_ZONE_COUNT,
                    step=1,
                    mode=NumberSelectorMode.SLIDER,
                )
            ),
            vol.Required(_OPTIONS_FEATURES_SECTION): section(
                vol.Schema(
                    {
                        vol.Required(
                            CONF_FEATURE_PROFILE,
                            default=options.get(CONF_FEATURE_PROFILE, DEFAULT_FEATURE_PROFILE),
                        ): SelectSelector(
                            SelectSelectorConfig(
                                options=list(FEATURE_PROFILE_OPTIONS),
                                mode=SelectSelectorMode.DROPDOWN,
                                translation_key="feature_profile",
                            )
                        ),
                        vol.Required(
                            CONF_ENERGY_MANAGER,
                            default=options.get(CONF_ENERGY_MANAGER, DEFAULT_ENERGY_MANAGER),
                        ): BooleanSelector(BooleanSelectorConfig()),
                        vol.Required(CONF_AI_ADVISOR, default=options.get(CONF_AI_ADVISOR, False)): BooleanSelector(
                            BooleanSelectorConfig()
                        ),
                        vol.Required(
                            CONF_AI_UNVERIFIED_TEXT, default=options.get(CONF_AI_UNVERIFIED_TEXT, False)
                        ): BooleanSelector(BooleanSelectorConfig()),
                        vol.Required(CONF_AI_PROVIDER, default=options.get(CONF_AI_PROVIDER, "ollama")): SelectSelector(
                            SelectSelectorConfig(
                                options=["ha_task", "ollama", "zai", "openai"],
                                mode=SelectSelectorMode.DROPDOWN,
                                translation_key="ai_provider",
                            )
                        ),
                        vol.Optional(
                            CONF_AI_TASK_ENTITY,
                            **_entity_field_default(str(options.get(CONF_AI_TASK_ENTITY, ""))),
                        ): EntitySelector(EntitySelectorConfig(domain="ai_task")),
                        vol.Required(
                            CONF_AI_CLOUD_CONSENT, default=options.get(CONF_AI_CLOUD_CONSENT, False)
                        ): BooleanSelector(BooleanSelectorConfig()),
                        vol.Optional(CONF_AI_CLOUD_MODEL, default=options.get(CONF_AI_CLOUD_MODEL, "")): TextSelector(
                            TextSelectorConfig(type=TextSelectorType.TEXT)
                        ),
                        vol.Required(CONF_AI_CLOUD_LIMIT, default=options.get(CONF_AI_CLOUD_LIMIT, 2)): NumberSelector(
                            NumberSelectorConfig(min=1, max=24, step=1, mode=NumberSelectorMode.BOX)
                        ),
                        vol.Optional(CLOUD_KEYS[0]): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
                        vol.Optional(CLOUD_KEYS[1]): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
                        vol.Required(CONF_AI_LEARNING, default=options.get(CONF_AI_LEARNING, False)): BooleanSelector(
                            BooleanSelectorConfig()
                        ),
                        vol.Required(
                            CONF_AI_NOTIFICATIONS, default=options.get(CONF_AI_NOTIFICATIONS, False)
                        ): BooleanSelector(BooleanSelectorConfig()),
                        vol.Required(CONF_AI_STORAGE, default=options.get(CONF_AI_STORAGE, 20)): NumberSelector(
                            NumberSelectorConfig(
                                min=5, max=200, step=1, mode=NumberSelectorMode.BOX, unit_of_measurement="MiB"
                            )
                        ),
                        vol.Required(CONF_AI_INTERVAL, default=options.get(CONF_AI_INTERVAL, 0)): NumberSelector(
                            NumberSelectorConfig(
                                min=0, max=168, step=1, mode=NumberSelectorMode.BOX, unit_of_measurement="h"
                            )
                        ),
                        vol.Required(
                            CONF_AI_SCHEDULE_REPORT, default=options.get(CONF_AI_SCHEDULE_REPORT, "daily")
                        ): SelectSelector(
                            SelectSelectorConfig(options=list(REPORT_TYPES), mode=SelectSelectorMode.DROPDOWN)
                        ),
                        vol.Optional(CONF_AI_URL, default=options.get(CONF_AI_URL, "")): TextSelector(
                            TextSelectorConfig(type=TextSelectorType.TEXT)
                        ),
                        vol.Required(CONF_AI_MODEL, default=options.get(CONF_AI_MODEL, DEFAULT_AI_MODEL)): TextSelector(
                            TextSelectorConfig(type=TextSelectorType.TEXT)
                        ),
                        vol.Required(CONF_AI_LANGUAGE, default=options.get(CONF_AI_LANGUAGE, "de")): SelectSelector(
                            SelectSelectorConfig(options=["de", "en"], mode=SelectSelectorMode.DROPDOWN)
                        ),
                        vol.Required(
                            CONF_PREDICTIVE_ADVISOR,
                            default=options.get(CONF_PREDICTIVE_ADVISOR, DEFAULT_PREDICTIVE_ADVISOR),
                        ): BooleanSelector(BooleanSelectorConfig()),
                        vol.Required(
                            CONF_HEALTH_MONITOR,
                            default=options.get(CONF_HEALTH_MONITOR, DEFAULT_HEALTH_MONITOR),
                        ): BooleanSelector(BooleanSelectorConfig()),
                        vol.Required(
                            CONF_ENERGY_PRICE,
                            default=float(options.get(CONF_ENERGY_PRICE, DEFAULT_ENERGY_PRICE)),
                        ): NumberSelector(
                            NumberSelectorConfig(
                                min=0, max=5, step=0.01, mode=NumberSelectorMode.SLIDER, unit_of_measurement="€/kWh"
                            )
                        ),
                        vol.Optional(
                            CONF_DYNAMIC_PRICE_ENTITY,
                            **_entity_field_default(str(options.get(CONF_DYNAMIC_PRICE_ENTITY, ""))),
                        ): EntitySelector(EntitySelectorConfig(domain="sensor")),
                        vol.Optional(
                            CONF_ADVISOR_PV_FORECAST_ENTITY,
                            **_entity_field_default(str(options.get(CONF_ADVISOR_PV_FORECAST_ENTITY, ""))),
                        ): EntitySelector(EntitySelectorConfig(domain="sensor")),
                        vol.Required(
                            CONF_ADVISOR_DESIGN_OUTDOOR_TEMP,
                            default=float(
                                options.get(CONF_ADVISOR_DESIGN_OUTDOOR_TEMP, DEFAULT_ADVISOR_DESIGN_OUTDOOR_TEMP)
                            ),
                        ): vol.All(
                            NumberSelector(
                                NumberSelectorConfig(
                                    min=-30.0,
                                    max=10.0,
                                    step=1.0,
                                    mode=NumberSelectorMode.BOX,
                                    unit_of_measurement="°C",
                                )
                            ),
                            vol.Coerce(float),
                            vol.Range(min=-30.0, max=10.0),
                        ),
                        vol.Required(
                            CONF_ADVISOR_RATED_POWER_KW,
                            default=float(options.get(CONF_ADVISOR_RATED_POWER_KW, DEFAULT_ADVISOR_RATED_POWER_KW)),
                        ): vol.All(
                            NumberSelector(
                                NumberSelectorConfig(
                                    min=0.0,
                                    max=50.0,
                                    step=0.1,
                                    mode=NumberSelectorMode.BOX,
                                    unit_of_measurement="kW",
                                )
                            ),
                            vol.Coerce(float),
                            vol.Range(min=0.0, max=50.0),
                        ),
                        vol.Required(
                            CONF_ENERGY_CO2_FACTOR,
                            default=float(options.get(CONF_ENERGY_CO2_FACTOR, DEFAULT_ENERGY_CO2_FACTOR)),
                        ): NumberSelector(
                            NumberSelectorConfig(
                                min=0, max=2000, step=10, mode=NumberSelectorMode.SLIDER, unit_of_measurement="g/kWh"
                            )
                        ),
                        vol.Required(
                            CONF_SEASON_START_MONTH,
                            default=int(options.get(CONF_SEASON_START_MONTH, DEFAULT_SEASON_START_MONTH)),
                        ): vol.All(
                            # Server-side bounds behind the NumberSelector (the
                            # bridge_control pattern): a submitted 0 or 13 must
                            # not reach the stored options, selector or not.
                            vol.Coerce(int),
                            vol.Range(min=1, max=12),
                            NumberSelector(NumberSelectorConfig(min=1, max=12, step=1, mode=NumberSelectorMode.BOX)),
                        ),
                        vol.Required(
                            CONF_ENERGY_MIN_PERIOD_KWH,
                            default=float(options.get(CONF_ENERGY_MIN_PERIOD_KWH, DEFAULT_ENERGY_MIN_PERIOD_KWH)),
                        ): vol.All(
                            vol.Coerce(float),
                            vol.Range(min=0.0, max=10.0),
                            NumberSelector(
                                NumberSelectorConfig(
                                    min=0, max=10, step=0.1, mode=NumberSelectorMode.BOX, unit_of_measurement="kWh"
                                )
                            ),
                        ),
                        vol.Required(
                            CONF_REFERENCE_HEATER_FUEL,
                            default=str(options.get(CONF_REFERENCE_HEATER_FUEL, DEFAULT_REFERENCE_HEATER_FUEL)),
                        ): SelectSelector(
                            SelectSelectorConfig(
                                options=[REFERENCE_HEATER_FUEL_NONE, *REFERENCE_HEATER_FUELS],
                                mode=SelectSelectorMode.DROPDOWN,
                                translation_key="reference_heater_fuel",
                            )
                        ),
                        vol.Required(
                            CONF_REFERENCE_HEATER_PRICE,
                            default=float(options.get(CONF_REFERENCE_HEATER_PRICE, DEFAULT_REFERENCE_HEATER_PRICE)),
                        ): vol.All(
                            NumberSelector(
                                NumberSelectorConfig(min=0.0, max=5.0, step=0.001, mode=NumberSelectorMode.BOX)
                            ),
                            vol.Coerce(float),
                            vol.Range(min=0.0, max=5.0),
                        ),
                        vol.Required(
                            CONF_REFERENCE_HEATER_EFFICIENCY,
                            default=float(
                                options.get(CONF_REFERENCE_HEATER_EFFICIENCY, DEFAULT_REFERENCE_HEATER_EFFICIENCY)
                            ),
                        ): vol.All(
                            NumberSelector(
                                NumberSelectorConfig(
                                    min=50.0, max=110.0, step=1.0, mode=NumberSelectorMode.BOX, unit_of_measurement="%"
                                )
                            ),
                            vol.Coerce(float),
                            vol.Range(min=50.0, max=110.0),
                        ),
                        vol.Required(
                            CONF_COMFORT_SCHEDULE,
                            default=options.get(CONF_COMFORT_SCHEDULE, DEFAULT_COMFORT_SCHEDULE),
                        ): BooleanSelector(BooleanSelectorConfig()),
                        vol.Required(
                            CONF_COMFORT_SCHEDULE_EXCLUSIVE,
                            default=options.get(CONF_COMFORT_SCHEDULE_EXCLUSIVE, DEFAULT_COMFORT_SCHEDULE_EXCLUSIVE),
                        ): BooleanSelector(BooleanSelectorConfig()),
                        vol.Required(
                            CONF_COMFORT_SCHEDULE_CIRCUIT,
                            default=options.get(CONF_COMFORT_SCHEDULE_CIRCUIT, DEFAULT_COMFORT_SCHEDULE_CIRCUIT),
                        ): SelectSelector(
                            SelectSelectorConfig(options=list("abcdefg"), mode=SelectSelectorMode.DROPDOWN)
                        ),
                        vol.Required(
                            CONF_COMFORT_SCHEDULE_START,
                            default=options.get(CONF_COMFORT_SCHEDULE_START, DEFAULT_COMFORT_SCHEDULE_START),
                        ): TextSelector(TextSelectorConfig(type=TextSelectorType.TEXT)),
                        vol.Required(
                            CONF_COMFORT_SCHEDULE_END,
                            default=options.get(CONF_COMFORT_SCHEDULE_END, DEFAULT_COMFORT_SCHEDULE_END),
                        ): TextSelector(TextSelectorConfig(type=TextSelectorType.TEXT)),
                        vol.Required(
                            CONF_COMFORT_SCHEDULE_TARGET,
                            default=float(options.get(CONF_COMFORT_SCHEDULE_TARGET, DEFAULT_COMFORT_SCHEDULE_TARGET)),
                        ): NumberSelector(
                            NumberSelectorConfig(
                                min=15, max=30, step=0.5, mode=NumberSelectorMode.SLIDER, unit_of_measurement="°C"
                            )
                        ),
                        vol.Optional(
                            CONF_COMFORT_WINDOWS,
                            **(
                                {"default": str(options[CONF_COMFORT_WINDOWS])}
                                if options.get(CONF_COMFORT_WINDOWS)
                                else {}
                            ),
                        ): TextSelector(TextSelectorConfig(multiline=True)),
                        vol.Required(
                            CONF_HEATING_CURVE_ASSISTANT,
                            default=options.get(CONF_HEATING_CURVE_ASSISTANT, DEFAULT_HEATING_CURVE_ASSISTANT),
                        ): BooleanSelector(BooleanSelectorConfig()),
                        vol.Required(
                            CONF_WEATHER_PREHEAT,
                            default=options.get(CONF_WEATHER_PREHEAT, DEFAULT_WEATHER_PREHEAT),
                        ): BooleanSelector(BooleanSelectorConfig()),
                        vol.Optional(
                            CONF_WEATHER_ENTITY,
                            **_entity_field_default(str(options.get(CONF_WEATHER_ENTITY, ""))),
                        ): EntitySelector(EntitySelectorConfig(domain="weather")),
                        vol.Required(
                            CONF_WEATHER_PREHEAT_THRESHOLD,
                            default=float(
                                options.get(CONF_WEATHER_PREHEAT_THRESHOLD, DEFAULT_WEATHER_PREHEAT_THRESHOLD)
                            ),
                        ): NumberSelector(
                            NumberSelectorConfig(
                                min=-20, max=15, step=1, mode=NumberSelectorMode.SLIDER, unit_of_measurement="°C"
                            )
                        ),
                        vol.Required(
                            CONF_ENERGY_MANAGER_EXCLUSIVE,
                            default=options.get(
                                CONF_ENERGY_MANAGER_EXCLUSIVE,
                                DEFAULT_ENERGY_MANAGER_EXCLUSIVE,
                            ),
                        ): BooleanSelector(BooleanSelectorConfig()),
                        vol.Required(
                            CONF_ENERGY_MANAGER_MIN_SURPLUS,
                            default=float(
                                options.get(CONF_ENERGY_MANAGER_MIN_SURPLUS, DEFAULT_ENERGY_MANAGER_MIN_SURPLUS)
                            ),
                        ): NumberSelector(
                            NumberSelectorConfig(
                                min=0.1, max=20.0, step=0.1, mode=NumberSelectorMode.SLIDER, unit_of_measurement="kW"
                            )
                        ),
                        vol.Required(
                            CONF_ENERGY_MANAGER_MIN_SOC,
                            default=float(options.get(CONF_ENERGY_MANAGER_MIN_SOC, DEFAULT_ENERGY_MANAGER_MIN_SOC)),
                        ): NumberSelector(
                            NumberSelectorConfig(
                                min=0.0, max=100.0, step=5.0, mode=NumberSelectorMode.SLIDER, unit_of_measurement="%"
                            )
                        ),
                        vol.Required(
                            CONF_ENERGY_MANAGER_TARGET,
                            default=int(options.get(CONF_ENERGY_MANAGER_TARGET, DEFAULT_ENERGY_MANAGER_TARGET)),
                        ): NumberSelector(
                            NumberSelectorConfig(
                                min=45, max=65, step=1, mode=NumberSelectorMode.SLIDER, unit_of_measurement="°C"
                            )
                        ),
                        vol.Required(
                            CONF_ENERGY_MANAGER_TIMEOUT,
                            default=int(options.get(CONF_ENERGY_MANAGER_TIMEOUT, DEFAULT_ENERGY_MANAGER_TIMEOUT)),
                        ): NumberSelector(
                            NumberSelectorConfig(
                                min=5, max=240, step=5, mode=NumberSelectorMode.SLIDER, unit_of_measurement="min"
                            )
                        ),
                        vol.Required(
                            CONF_ENERGY_MANAGER_COOLDOWN,
                            default=int(options.get(CONF_ENERGY_MANAGER_COOLDOWN, DEFAULT_ENERGY_MANAGER_COOLDOWN)),
                        ): NumberSelector(
                            NumberSelectorConfig(
                                min=5, max=1440, step=5, mode=NumberSelectorMode.SLIDER, unit_of_measurement="min"
                            )
                        ),
                        vol.Required(
                            CONF_DEVICE_HIERARCHY,
                            default=options.get(CONF_DEVICE_HIERARCHY, DEFAULT_DEVICE_HIERARCHY),
                        ): BooleanSelector(BooleanSelectorConfig()),
                        vol.Required(
                            CONF_SHORT_CYCLE_MINUTES,
                            default=int(
                                options.get(
                                    CONF_SHORT_CYCLE_MINUTES,
                                    DEFAULT_SHORT_CYCLE_MINUTES,
                                )
                            ),
                        ): NumberSelector(
                            NumberSelectorConfig(
                                min=5,
                                max=60,
                                step=1,
                                mode=NumberSelectorMode.SLIDER,
                                unit_of_measurement="min",
                            )
                        ),
                        vol.Required(
                            CONF_CYCLING_STARTS_PER_HOUR,
                            default=int(
                                options.get(
                                    CONF_CYCLING_STARTS_PER_HOUR,
                                    DEFAULT_CYCLING_STARTS_PER_HOUR,
                                )
                            ),
                        ): NumberSelector(NumberSelectorConfig(min=1, max=12, step=1, mode=NumberSelectorMode.BOX)),
                        vol.Required(
                            CONF_CYCLING_CRITICAL_RUN_MINUTES,
                            default=int(
                                options.get(
                                    CONF_CYCLING_CRITICAL_RUN_MINUTES,
                                    DEFAULT_CYCLING_CRITICAL_RUN_MINUTES,
                                )
                            ),
                        ): NumberSelector(NumberSelectorConfig(min=1, max=30, step=1, mode=NumberSelectorMode.BOX)),
                        vol.Required(
                            CONF_CYCLING_STARTS_PER_DAY,
                            default=int(
                                options.get(
                                    CONF_CYCLING_STARTS_PER_DAY,
                                    DEFAULT_CYCLING_STARTS_PER_DAY,
                                )
                            ),
                        ): NumberSelector(NumberSelectorConfig(min=0, max=100, step=5, mode=NumberSelectorMode.BOX)),
                        vol.Required(
                            CONF_ENABLE_CASCADE,
                            default=options.get(CONF_ENABLE_CASCADE, DEFAULT_ENABLE_CASCADE),
                            description={"advanced": True},
                        ): BooleanSelector(BooleanSelectorConfig()),
                        vol.Required(
                            CONF_SOLAR_THERMAL,
                            default=options.get(CONF_SOLAR_THERMAL, DEFAULT_SOLAR_THERMAL),
                            description={"advanced": True},
                        ): BooleanSelector(BooleanSelectorConfig()),
                        vol.Required(
                            CONF_EXTERNAL_POWER_FORWARDING,
                            default=options.get(CONF_EXTERNAL_POWER_FORWARDING, DEFAULT_EXTERNAL_POWER_FORWARDING),
                        ): BooleanSelector(BooleanSelectorConfig()),
                        vol.Required(
                            CONF_WEB_ENABLED,
                            default=options.get(CONF_WEB_ENABLED, DEFAULT_WEB_ENABLED),
                        ): BooleanSelector(BooleanSelectorConfig()),
                        vol.Required(
                            CONF_WEB_TIME_PROGRAMS,
                            default=options.get(CONF_WEB_TIME_PROGRAMS, DEFAULT_WEB_TIME_PROGRAMS),
                        ): BooleanSelector(BooleanSelectorConfig()),
                        vol.Required(
                            CONF_WEB_TIME_PROGRAM_CALENDARS,
                            default=options.get(CONF_WEB_TIME_PROGRAM_CALENDARS, DEFAULT_WEB_TIME_PROGRAM_CALENDARS),
                        ): BooleanSelector(BooleanSelectorConfig()),
                        vol.Required(
                            CONF_WEB_SCAN_INTERVAL,
                            default=int(options.get(CONF_WEB_SCAN_INTERVAL, DEFAULT_WEB_SCAN_INTERVAL)),
                        ): NumberSelector(
                            NumberSelectorConfig(
                                min=10,
                                max=1800,
                                step=10,
                                mode=NumberSelectorMode.SLIDER,
                                unit_of_measurement="s",
                            )
                        ),
                    }
                ),
                {"collapsed": True},
            ),
            vol.Required(_OPTIONS_ROOM_SECTION): section(
                vol.Schema(
                    {
                        vol.Required(
                            CONF_ROOM_TEMP_FORWARDING,
                            default=options.get(CONF_ROOM_TEMP_FORWARDING, DEFAULT_ROOM_TEMP_FORWARDING),
                        ): BooleanSelector(BooleanSelectorConfig()),
                        vol.Required(
                            CONF_ROOM_TEMP_FORWARDING_INTERVAL,
                            default=int(
                                options.get(
                                    CONF_ROOM_TEMP_FORWARDING_INTERVAL,
                                    DEFAULT_ROOM_TEMP_FORWARDING_INTERVAL,
                                )
                            ),
                        ): NumberSelector(
                            NumberSelectorConfig(
                                min=30,
                                max=3600,
                                step=30,
                                mode=NumberSelectorMode.SLIDER,
                                unit_of_measurement="s",
                            )
                        ),
                        vol.Required(
                            CONF_ROOM_TEMP_FORWARDING_TOLERANCE,
                            default=float(
                                options.get(
                                    CONF_ROOM_TEMP_FORWARDING_TOLERANCE,
                                    DEFAULT_ROOM_TEMP_FORWARDING_TOLERANCE,
                                )
                            ),
                        ): NumberSelector(
                            NumberSelectorConfig(
                                min=0.1,
                                max=2.0,
                                step=0.1,
                                mode=NumberSelectorMode.SLIDER,
                                unit_of_measurement="°C",
                            )
                        ),
                        vol.Optional(
                            CONF_ROOM_TEMP_FORWARDING_SEASON_START_MONTH,
                            **_season_field_default(options, CONF_ROOM_TEMP_FORWARDING_SEASON_START_MONTH),
                        ): NumberSelector(NumberSelectorConfig(min=1, max=12, mode=NumberSelectorMode.BOX)),
                        vol.Optional(
                            CONF_ROOM_TEMP_FORWARDING_SEASON_START_DAY,
                            **_season_field_default(options, CONF_ROOM_TEMP_FORWARDING_SEASON_START_DAY),
                        ): NumberSelector(NumberSelectorConfig(min=1, max=31, mode=NumberSelectorMode.BOX)),
                        vol.Optional(
                            CONF_ROOM_TEMP_FORWARDING_SEASON_END_MONTH,
                            **_season_field_default(options, CONF_ROOM_TEMP_FORWARDING_SEASON_END_MONTH),
                        ): NumberSelector(NumberSelectorConfig(min=1, max=12, mode=NumberSelectorMode.BOX)),
                        vol.Optional(
                            CONF_ROOM_TEMP_FORWARDING_SEASON_END_DAY,
                            **_season_field_default(options, CONF_ROOM_TEMP_FORWARDING_SEASON_END_DAY),
                        ): NumberSelector(NumberSelectorConfig(min=1, max=31, mode=NumberSelectorMode.BOX)),
                        **{
                            vol.Optional(
                                f"room_temp_forwarding_offset_{circuit}",
                                **_offset_field_default(options, circuit),
                            ): NumberSelector(
                                NumberSelectorConfig(
                                    min=MIN_ROOM_TEMP_FORWARDING_OFFSET,
                                    max=MAX_ROOM_TEMP_FORWARDING_OFFSET,
                                    step=0.5,
                                    mode=NumberSelectorMode.BOX,
                                    unit_of_measurement="°C",
                                )
                            )
                            for circuit in options.get(CONF_HEATING_CIRCUITS, ["a"])
                        },
                    }
                ),
                {"collapsed": True},
            ),
            vol.Required(_OPTIONS_HUMIDITY_SECTION): section(
                vol.Schema(
                    {
                        vol.Required(
                            CONF_HUMIDITY_FORWARDING,
                            default=options.get(CONF_HUMIDITY_FORWARDING, DEFAULT_HUMIDITY_FORWARDING),
                        ): BooleanSelector(BooleanSelectorConfig()),
                        vol.Required(
                            CONF_HUMIDITY_FORWARDING_INTERVAL,
                            default=int(
                                options.get(
                                    CONF_HUMIDITY_FORWARDING_INTERVAL,
                                    DEFAULT_HUMIDITY_FORWARDING_INTERVAL,
                                )
                            ),
                        ): NumberSelector(
                            NumberSelectorConfig(
                                min=30,
                                max=3600,
                                step=30,
                                mode=NumberSelectorMode.SLIDER,
                                unit_of_measurement="s",
                            )
                        ),
                        vol.Required(
                            CONF_HUMIDITY_FORWARDING_TOLERANCE,
                            default=float(
                                options.get(
                                    CONF_HUMIDITY_FORWARDING_TOLERANCE,
                                    DEFAULT_HUMIDITY_FORWARDING_TOLERANCE,
                                )
                            ),
                        ): NumberSelector(
                            NumberSelectorConfig(
                                min=0.5,
                                max=10.0,
                                step=0.5,
                                mode=NumberSelectorMode.SLIDER,
                                unit_of_measurement="%",
                            )
                        ),
                    }
                ),
                {"collapsed": True},
            ),
            vol.Required(_OPTIONS_STORAGE_SECTION): section(
                vol.Schema(
                    {
                        vol.Required(
                            CONF_STORAGE_TEMP_FORWARDING,
                            default=options.get(CONF_STORAGE_TEMP_FORWARDING, DEFAULT_STORAGE_TEMP_FORWARDING),
                        ): BooleanSelector(BooleanSelectorConfig()),
                        vol.Required(
                            CONF_STORAGE_TEMP_FORWARDING_INTERVAL,
                            default=int(
                                options.get(
                                    CONF_STORAGE_TEMP_FORWARDING_INTERVAL,
                                    DEFAULT_STORAGE_TEMP_FORWARDING_INTERVAL,
                                )
                            ),
                        ): NumberSelector(
                            NumberSelectorConfig(
                                min=30,
                                max=3600,
                                step=30,
                                mode=NumberSelectorMode.SLIDER,
                                unit_of_measurement="s",
                            )
                        ),
                        vol.Required(
                            CONF_STORAGE_TEMP_FORWARDING_TOLERANCE,
                            default=float(
                                options.get(
                                    CONF_STORAGE_TEMP_FORWARDING_TOLERANCE,
                                    DEFAULT_STORAGE_TEMP_FORWARDING_TOLERANCE,
                                )
                            ),
                        ): NumberSelector(
                            NumberSelectorConfig(
                                min=0.1,
                                max=2.0,
                                step=0.1,
                                mode=NumberSelectorMode.SLIDER,
                                unit_of_measurement="°C",
                            )
                        ),
                    }
                ),
                {"collapsed": True},
            ),
            vol.Required(_OPTIONS_KNX_SECTION): section(
                vol.Schema(
                    {
                        vol.Required(
                            CONF_KNX_BRIDGE,
                            default=options.get(CONF_KNX_BRIDGE, DEFAULT_KNX_BRIDGE),
                        ): BooleanSelector(BooleanSelectorConfig()),
                        vol.Required(
                            CONF_KNX_SEND,
                            default=options.get(CONF_KNX_SEND, DEFAULT_KNX_SEND),
                        ): BooleanSelector(BooleanSelectorConfig()),
                        vol.Required(
                            CONF_KNX_RECEIVE,
                            default=options.get(CONF_KNX_RECEIVE, DEFAULT_KNX_RECEIVE),
                        ): BooleanSelector(BooleanSelectorConfig()),
                        vol.Required(
                            CONF_KNX_RESPOND_TO_READ,
                            default=options.get(CONF_KNX_RESPOND_TO_READ, DEFAULT_KNX_RESPOND_TO_READ),
                        ): BooleanSelector(BooleanSelectorConfig()),
                        vol.Required(
                            CONF_KNX_RESEND_INTERVAL,
                            default=int(options.get(CONF_KNX_RESEND_INTERVAL, DEFAULT_KNX_RESEND_INTERVAL)),
                        ): NumberSelector(
                            NumberSelectorConfig(
                                min=MIN_KNX_RESEND_INTERVAL,
                                max=MAX_KNX_RESEND_INTERVAL,
                                step=60,
                                mode=NumberSelectorMode.BOX,
                                unit_of_measurement="s",
                            )
                        ),
                        vol.Required(
                            CONF_KNX_TOLERANCE,
                            default=float(options.get(CONF_KNX_TOLERANCE, DEFAULT_KNX_TOLERANCE)),
                        ): NumberSelector(
                            NumberSelectorConfig(
                                min=MIN_KNX_TOLERANCE,
                                max=MAX_KNX_TOLERANCE,
                                step=0.1,
                                mode=NumberSelectorMode.SLIDER,
                            )
                        ),
                    }
                ),
                {"collapsed": True},
            ),
            vol.Required(_OPTIONS_MODBUS_SECTION): section(
                vol.Schema(
                    {
                        vol.Required(
                            CONF_CONNECTION_MODE,
                            default=str(options.get(CONF_CONNECTION_MODE, DEFAULT_CONNECTION_MODE)),
                        ): SelectSelector(
                            SelectSelectorConfig(
                                options=list(CONNECTION_MODE_OPTIONS),
                                mode=SelectSelectorMode.DROPDOWN,
                                translation_key="connection_mode",
                            )
                        ),
                        vol.Required(
                            CONF_MODBUS_TIMEOUT,
                            default=float(options.get(CONF_MODBUS_TIMEOUT, DEFAULT_MODBUS_TIMEOUT)),
                        ): NumberSelector(
                            NumberSelectorConfig(
                                min=MIN_MODBUS_TIMEOUT,
                                max=MAX_MODBUS_TIMEOUT,
                                step=1.0,
                                mode=NumberSelectorMode.SLIDER,
                                unit_of_measurement="s",
                            )
                        ),
                        vol.Required(
                            CONF_MODBUS_MAX_RETRIES,
                            default=int(options.get(CONF_MODBUS_MAX_RETRIES, DEFAULT_MODBUS_MAX_RETRIES)),
                        ): NumberSelector(
                            NumberSelectorConfig(
                                min=MIN_MODBUS_MAX_RETRIES,
                                max=MAX_MODBUS_MAX_RETRIES,
                                step=1,
                                mode=NumberSelectorMode.SLIDER,
                            )
                        ),
                        vol.Required(
                            CONF_MODBUS_MESSAGE_SPACING,
                            default=float(options.get(CONF_MODBUS_MESSAGE_SPACING, DEFAULT_MODBUS_MESSAGE_SPACING)),
                        ): NumberSelector(
                            NumberSelectorConfig(
                                min=MIN_MODBUS_MESSAGE_SPACING,
                                max=MAX_MODBUS_MESSAGE_SPACING,
                                step=0.01,
                                mode=NumberSelectorMode.SLIDER,
                                unit_of_measurement="s",
                            )
                        ),
                        vol.Required(
                            CONF_MODBUS_CONNECT_DELAY,
                            default=float(options.get(CONF_MODBUS_CONNECT_DELAY, DEFAULT_MODBUS_CONNECT_DELAY)),
                        ): NumberSelector(
                            NumberSelectorConfig(
                                min=MIN_MODBUS_CONNECT_DELAY,
                                max=MAX_MODBUS_CONNECT_DELAY,
                                step=0.1,
                                mode=NumberSelectorMode.SLIDER,
                                unit_of_measurement="s",
                            )
                        ),
                        vol.Required(
                            CONF_POLLING_JITTER,
                            default=int(options.get(CONF_POLLING_JITTER, DEFAULT_POLLING_JITTER)),
                        ): NumberSelector(
                            NumberSelectorConfig(
                                min=MIN_POLLING_JITTER,
                                max=MAX_POLLING_JITTER,
                                step=1,
                                mode=NumberSelectorMode.SLIDER,
                                unit_of_measurement="%",
                            )
                        ),
                        vol.Required(
                            CONF_COMMUNICATION_DIAGNOSTICS,
                            default=options.get(
                                CONF_COMMUNICATION_DIAGNOSTICS,
                                DEFAULT_COMMUNICATION_DIAGNOSTICS,
                            ),
                        ): BooleanSelector(BooleanSelectorConfig()),
                        vol.Required(
                            CONF_WRITE_COOLDOWN,
                            default=float(options.get(CONF_WRITE_COOLDOWN, DEFAULT_WRITE_COOLDOWN)),
                        ): NumberSelector(
                            NumberSelectorConfig(
                                min=MIN_WRITE_COOLDOWN,
                                max=MAX_WRITE_COOLDOWN,
                                step=1.0,
                                mode=NumberSelectorMode.BOX,
                                unit_of_measurement="s",
                            )
                        ),
                        vol.Required(
                            CONF_EEPROM_WRITE_INTERVAL,
                            default=float(options.get(CONF_EEPROM_WRITE_INTERVAL, DEFAULT_EEPROM_WRITE_INTERVAL)),
                            description={"advanced": True},
                        ): NumberSelector(
                            NumberSelectorConfig(
                                min=MIN_EEPROM_WRITE_INTERVAL,
                                max=MAX_EEPROM_WRITE_INTERVAL,
                                step=5.0,
                                mode=NumberSelectorMode.SLIDER,
                                unit_of_measurement="s",
                            )
                        ),
                    }
                ),
                {"collapsed": True},
            ),
        }
    )


def _clean_pin(value: Any) -> str:
    """Normalize an optional local web PIN from flow input."""
    return str(value or "").strip()


def _web_access_requested(data: dict[str, Any]) -> bool:
    """Return whether setup should require and verify local Navigator web access."""
    if _SETUP_WEB_ACCESS in data:
        return bool(data[_SETUP_WEB_ACCESS])
    # Config-flow schemas always submit the required toggle. The fallback keeps
    # older imported/reconfigure data compatible and treats a stored PIN as the
    # user's existing web-access choice.
    return web_pin_configured(_clean_pin(data.get(CONF_WEB_PIN)))


def _without_setup_fields(data: dict[str, Any]) -> dict[str, Any]:
    """Remove transient form controls before persisting config-entry data."""
    return {key: value for key, value in data.items() if key not in {_SETUP_WEB_ACCESS, CONF_MODEL_OVERRIDE}}


def _uses_modbus_proxy(data: dict[str, Any]) -> bool:
    """Return whether local web access should use a host separate from Modbus."""
    return bool(data.get(CONF_MODBUS_PROXY))


def _web_host_for_input(user_input: dict[str, Any], host: str) -> str:
    if not _uses_modbus_proxy(user_input):
        return host
    return str(user_input.get(CONF_WEB_HOST, "")).strip()


def _stored_web_host(web_host: str, host: str) -> str:
    return "" if web_host == host else web_host


def _normalize_model_override(user_input: dict[str, Any]) -> str:
    """Return a valid model override value, defaulting to ``auto``.

    The field is marked advanced and optional; missing/empty/invalid values
    always fall back to automatic detection so a misconfigured entry never
    forces a wrong Navigator family.
    """
    raw = str(user_input.get(CONF_MODEL_OVERRIDE, DEFAULT_MODEL_OVERRIDE) or "").strip()
    return raw if raw in MODEL_OVERRIDE_OPTIONS else DEFAULT_MODEL_OVERRIDE


def _host_key(host: str) -> str:
    """Return a stable key for duplicate host checks."""
    return host.strip().casefold()


def _endpoint_key(host: str, port: int, slave_id: int) -> tuple[str, int, int]:
    """Return the identity of one Modbus endpoint.

    Matches ``ModbusTcpEndpoint.connection_key``: a heat pump is identified by
    host, TCP port and unit ID together, not by host alone. Two Navigator units
    reached through one Modbus TCP gateway differ only in the port or the unit
    ID, and both are legitimate second entries.
    """
    return (_host_key(host), port, slave_id)


def _has_duplicate_endpoint(
    hass: Any,
    host: str,
    port: int,
    slave_id: int,
    current_entry_id: str | None = None,
) -> bool:
    """Return whether another IDM entry already uses this Modbus endpoint."""
    if not _host_key(host):
        return False
    target = _endpoint_key(host, port, slave_id)

    entries = hass.config_entries.async_entries(DOMAIN)
    for entry in entries:
        if current_entry_id is not None and getattr(entry, "entry_id", None) == current_entry_id:
            continue
        data = getattr(entry, "data", {})
        # Home Assistant exposes ConfigEntry.data as a read-only mapping.
        if not isinstance(data, Mapping):
            continue
        entry_host = str(data.get(CONF_HOST, "")).strip()
        if not entry_host:
            # A half-written entry without a host cannot collide with anything.
            continue
        try:
            entry_port = int(data.get(CONF_PORT, DEFAULT_PORT))
            entry_slave_id = int(data.get(CONF_SLAVE_ID, DEFAULT_SLAVE_ID))
        except (TypeError, ValueError):
            continue
        if _endpoint_key(entry_host, entry_port, entry_slave_id) == target:
            return True
    return False


def _build_guided_field_schema(options: dict[str, Any], keys: tuple[str, ...]) -> vol.Schema:
    """Reuse the validated option selectors on a short wizard page."""
    full_schema = _build_options_schema(options)
    fields: dict[str, tuple[vol.Marker, Any]] = {}
    for marker, selector in full_schema.schema.items():
        name = str(getattr(marker, "key", getattr(marker, "schema", marker)))
        if name in _OPTIONS_SECTION_KEYS:
            nested = selector.schema
            if isinstance(nested, vol.Schema):
                nested = nested.schema
            for child_marker, child_selector in nested.items():
                fields[str(getattr(child_marker, "key", getattr(child_marker, "schema", child_marker)))] = (
                    child_marker,
                    child_selector,
                )
        else:
            fields[name] = (marker, selector)
    return vol.Schema({fields[key][0]: fields[key][1] for key in keys})


def _guided_detail_keys(feature: str, level: str) -> tuple[str, ...]:
    _, standard, advanced, expert = _GUIDED_FEATURES[feature]
    if level == "standard":
        return standard
    if level == "advanced":
        return standard + advanced
    return standard + advanced + expert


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


def _entity_field_default(current: str) -> dict[str, str]:
    """Default kwargs for an optional entity field, omitting empty defaults.

    voluptuous validates a field's default even when the client omits the
    field, and Home Assistant's EntitySelector rejects ``""`` as an entity
    ID. A ``default=""`` therefore makes every form with a left-blank entity
    field unsubmittable on a real Home Assistant instance (the stubbed test
    suite never sees the validation). Returning no default keeps the blank
    field out of the validated input; the step handlers already treat a
    missing key as empty.
    """
    current = current.strip()
    return {"default": current} if current else {}


def _build_room_temp_forwarding_schema(options: dict[str, Any]) -> vol.Schema:
    configured_entities = options.get(CONF_ROOM_TEMP_FORWARDING_ENTITIES, {})
    circuits = options.get(CONF_HEATING_CIRCUITS, ["a"])
    schema_dict: dict[Any, Any] = {}
    for circuit in circuits:
        # Stored values may be the legacy single entity id or a list; both
        # shapes preselect the multi-entity picker.
        current = normalize_sources(configured_entities.get(circuit, []))
        schema_dict[
            vol.Optional(
                f"room_temp_forwarding_{circuit}",
                **({"default": current} if current else {}),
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


def _season_field_default(options: dict[str, Any], key: str) -> dict[str, int]:
    """Default kwargs for a season number field, omitting the unset zero."""
    try:
        value = int(options.get(key, 0) or 0)
    except (TypeError, ValueError):
        return {}
    return {"default": value} if value else {}


def _offset_field_default(options: dict[str, Any], circuit: str) -> dict[str, float]:
    """Default kwargs for a per-circuit offset field, omitting the neutral 0."""
    stored = options.get(CONF_ROOM_TEMP_FORWARDING_OFFSETS, {})
    try:
        value = float(stored.get(circuit, 0.0)) if isinstance(stored, dict) else 0.0
    except (TypeError, ValueError):
        return {}
    return {"default": value} if value else {}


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
                **_entity_field_default(str(configured.get(circuit, ""))),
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
                **_entity_field_default(str(options.get(CONF_HUMIDITY_FORWARDING_ENTITY, ""))),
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
                **_entity_field_default(str(configured_entities.get(key, ""))),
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
                # Suggestions prefill the selector without restoring a removed
                # selection when the frontend omits the cleared field (#489).
                description={"suggested_value": str(configured_entities.get(key, "")).strip()},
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
            ): str,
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


class _IdmOptionsStepsMixin(config_entries.ConfigEntryBaseFlow):
    """Shared option/zone/forwarding step handlers for config and options flows.

    Both IdmHeatpumpConfigFlow and IdmHeatpumpOptionsFlow walk the same
    options -> zones -> (optional steps from _OPTIONAL_FLOW_STEPS) sequence.
    Centralizing the step bodies here keeps them in lockstep instead of
    drifting (the two copies had already diverged subtly in
    description_placeholders).
    """

    # Shared mutable state provided by the concrete flow.
    _options: dict[str, Any]
    _previous_options: dict[str, Any]
    _feature_notice_confirmed: bool
    _guided_selected: list[str]
    _guided_index: int
    _guided_level: str
    _guided_active: bool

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
        if user_input is not None:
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
            if feature == "ai_advisor":
                try:
                    for key in CLOUD_KEYS:
                        if not user_input.get(key):
                            user_input.pop(key, None)
                        elif user_input[key] == "-":
                            user_input[key] = ""
                    if not {**self._options, **user_input}.get(CONF_AI_UNVERIFIED_TEXT, False):
                        pass
                    elif user_input.get(CONF_AI_PROVIDER, "ollama") == "ollama":
                        user_input[CONF_AI_URL] = validate_settings(
                            str(user_input.get(CONF_AI_URL, "")),
                            str(user_input.get(CONF_AI_MODEL, "")),
                            str(user_input.get(CONF_AI_LANGUAGE, "")),
                        )
                    else:
                        validate_cloud({**self._options, **user_input}, require_key=False)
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
        flags = (
            CONF_AI_ADVISOR,
            CONF_ENERGY_MANAGER,
            CONF_HEALTH_MONITOR,
            CONF_COMFORT_SCHEDULE,
            CONF_HEATING_CURVE_ASSISTANT,
            CONF_WEATHER_PREHEAT,
            CONF_EXTERNAL_POWER_FORWARDING,
        )
        if not self._previous_options:
            return self._options.get(CONF_FEATURE_PROFILE) == FEATURE_PROFILE_SMART or any(
                self._options.get(flag, False) for flag in flags
            )
        return any(
            self._options.get(flag, False) and not self._previous_options.get(flag, False) for flag in flags
        ) or (
            self._options.get(CONF_FEATURE_PROFILE, DEFAULT_FEATURE_PROFILE) == FEATURE_PROFILE_SMART
            and self._previous_options.get(CONF_FEATURE_PROFILE, DEFAULT_FEATURE_PROFILE) != FEATURE_PROFILE_SMART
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


class IdmHeatpumpConfigFlow(_IdmOptionsStepsMixin, config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1
    MINOR_VERSION = 3

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self._options: dict[str, Any] = {}
        self._previous_options: dict[str, Any] = {}
        self._feature_notice_confirmed = False
        self._guided_selected: list[str] = []
        self._guided_index = 0
        self._guided_level = "standard"
        self._guided_active = False
        self._modbus_error = _ModbusConnectionStatus.FAILED.value
        self._reconfigure_entry: config_entries.ConfigEntry | None = None
        self._detected_plant: dict[str, Any] | None = None
        # Network scan state: cached results plus the host picked from them,
        # which pre-fills the manual step after selection.
        self._scan_results: list[ModbusTcpHost] = []
        self._discovered_host: str | None = None
        self._discovered_hostname: str | None = None
        self._web_heatpump_model: str | None = None
        # Heat-pump model selection: the family being completed, the model
        # stored so far, and what the setup review waits for.
        self._plant_family = ""
        self._plant_stored: object = ""
        self._plant_model_reconfigure = False
        self._plant_setup_pending: tuple[str, str] | None = None
        self._plant_review_input: dict[str, Any] = {}

    async def async_step_dhcp(self, discovery_info: Any) -> ConfigFlowResult:
        """Handle automatic DHCP discovery of an IDM Navigator on the local network."""
        host = str(getattr(discovery_info, "ip", "") or "").strip()
        hostname = str(getattr(discovery_info, "hostname", "") or "").strip()
        if not host:
            return self.async_abort(reason="cannot_connect")
        # Discoverable flows must set a unique ID (hassfest): the DHCP MAC is
        # the stable device identity; the endpoint is the fallback when a
        # discovery payload arrives without one. Legacy entries created before
        # discovery existed carry no unique ID, so the endpoint check below
        # still guards them.
        mac = str(getattr(discovery_info, "macaddress", "") or "").replace(":", "").strip().lower()
        await self.async_set_unique_id(mac or f"{host}:{DEFAULT_PORT}:{DEFAULT_SLAVE_ID}")
        self._abort_if_unique_id_configured()
        if _has_duplicate_endpoint(self.hass, host, DEFAULT_PORT, DEFAULT_SLAVE_ID):
            return self.async_abort(reason="already_configured")
        self._discovered_host = host
        self._discovered_hostname = hostname or host
        self.context["title_placeholders"] = {"name": self._discovered_hostname, "host": host}
        return await self.async_step_manual()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Let the user choose between manual entry and a network scan.

        The first setup step deliberately offers both paths: typing the
        Modbus address by hand stays the direct route, while the scan helps
        when the heat pump's IP address is unknown.
        """
        return self.async_show_menu(step_id="user", menu_options=["manual", "scan"])

    async def async_step_manual(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            # A host picked in the scan-results step pre-fills the form; treat
            # it as the answer when the submission comes back without one.
            if not str(user_input.get(CONF_HOST, "")).strip() and self._discovered_host:
                user_input = {**user_input, CONF_HOST: self._discovered_host}

            name = user_input.get(CONF_NAME, "").strip()
            host = user_input.get(CONF_HOST, "").strip()

            if not name:
                errors[CONF_NAME] = "name_required"
            elif not host:
                errors[CONF_HOST] = "host_required"
            elif _web_access_requested(user_input) and not web_pin_configured(_clean_pin(user_input.get(CONF_WEB_PIN))):
                errors[CONF_WEB_PIN] = "web_pin_required_or_disable"
            elif (
                _web_access_requested(user_input)
                and _uses_modbus_proxy(user_input)
                and not _web_host_for_input(user_input, host)
            ):
                errors[CONF_WEB_HOST] = "web_host_required"
            elif _has_duplicate_endpoint(
                self.hass,
                host,
                int(user_input.get(CONF_PORT, DEFAULT_PORT)),
                int(user_input.get(CONF_SLAVE_ID, DEFAULT_SLAVE_ID)),
            ):
                errors[CONF_HOST] = "already_configured"
            else:
                connection_error = _connection_error_key(await self._test_connection(user_input))
                if connection_error is not None:
                    self._modbus_error = connection_error
                    web_pin = _clean_pin(user_input.get(CONF_WEB_PIN)) if _web_access_requested(user_input) else ""
                    if web_pin_configured(web_pin):
                        _LOGGER.info(
                            "IDM Modbus connection to %s failed, but web PIN is configured; offering web-only fallback",
                            host,
                        )
                        # A proxy setup without a web host was already rejected
                        # by the validation above, so the host is usable here.
                        web_host = _web_host_for_input(user_input, host)
                        self._data = {
                            **_without_setup_fields(user_input),
                            CONF_HOST: host,
                            CONF_NAME: name,
                            CONF_WEB_PIN: web_pin,
                            CONF_MODBUS_PROXY: _uses_modbus_proxy(user_input),
                            CONF_WEB_HOST: _stored_web_host(web_host, host),
                        }
                        return await self.async_step_modbus_failed()
                    _LOGGER.warning(
                        "IDM Modbus connection to %s failed and no web PIN configured; cannot set up integration",
                        host,
                    )
                    errors["base"] = connection_error
                else:
                    web_requested = _web_access_requested(user_input)
                    web_pin = _clean_pin(user_input.get(CONF_WEB_PIN)) if web_requested else ""
                    web_host = _web_host_for_input(user_input, host) if web_requested else host
                    try:
                        detected = await self._async_detect_web_supplement(
                            web_host,
                            web_pin,
                            model_hint=(getattr(self, "_detected_plant", None) or {}).get("model")
                            or self._data.get(CONF_DETECTED_NAVIGATOR_VERSION),
                            required=web_requested,
                        )
                    except IdmWebAuthenticationFailed:
                        _LOGGER.warning("IDM Navigator web PIN was rejected during setup for host %s", web_host)
                        errors[CONF_WEB_PIN] = "invalid_web_pin"
                    except _WebSupplementConnectionFailed:
                        _LOGGER.warning(
                            "IDM Navigator web interface at %s could not be read during setup; "
                            "check the web host or clear the PIN for Modbus-only operation",
                            web_host,
                        )
                        errors["base"] = "web_cannot_connect"
                    else:
                        self._data = {
                            **_without_setup_fields(user_input),
                            CONF_HOST: host,
                            CONF_NAME: name,
                            CONF_WEB_PIN: web_pin,
                            CONF_MODBUS_PROXY: _uses_modbus_proxy(user_input) if web_requested else False,
                            CONF_WEB_HOST: _stored_web_host(web_host, host),
                            **detected,
                        }
                        return await self.async_step_setup_review()

        suggested: dict[str, Any] = dict(user_input or {})
        if CONF_HOST not in suggested and self._discovered_host:
            suggested[CONF_HOST] = self._discovered_host
        if CONF_NAME not in suggested and self._discovered_hostname:
            suggested[CONF_NAME] = self._discovered_hostname
        return self.async_show_form(
            step_id="manual",
            data_schema=self.add_suggested_values_to_schema(STEP_USER_DATA_SCHEMA, suggested),
            description_placeholders={"wiki_url": _MODBUS_SETUP_URL},
            errors=errors,
        )

    async def async_step_scan(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the subnet to scan, then probe it for Modbus TCP hosts.

        The subnet field is pre-filled with the default-routed LAN network
        from Home Assistant's adapter list so the typical home user only has
        to click submit. The scan itself sends no Modbus bytes (see
        :mod:`.network_scan`) and only runs on this explicit request.
        """
        errors: dict[str, str] = {}
        if user_input is not None:
            subnet = str(user_input.get(_SCAN_SUBNET, "")).strip()
            try:
                self._scan_results = await async_scan_modbus_tcp_hosts(subnet)
            except InvalidSubnetError:
                _LOGGER.warning("Network scan rejected subnet %s", subnet)
                errors["base"] = "invalid_subnet"
            else:
                if not self._scan_results:
                    _LOGGER.info("Network scan of %s found no Modbus TCP hosts", subnet)
                    errors["base"] = "no_candidates"
                else:
                    return await self.async_step_scan_results()

        default_subnet = await async_get_default_subnet(self.hass) or _DEFAULT_SCAN_SUBNET
        return self.async_show_form(
            step_id="scan",
            data_schema=vol.Schema(
                {
                    vol.Required(_SCAN_SUBNET, default=default_subnet): TextSelector(
                        TextSelectorConfig(type=TextSelectorType.TEXT)
                    ),
                }
            ),
            errors=errors,
        )

    async def async_step_scan_results(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Pick the heat pump from the cached scan result list.

        Every host that answered on the Modbus port is offered — the scan
        cannot tell an IDM controller from another Modbus device without
        talking to it, so the list may contain unrelated devices. Selecting
        one continues in the manual step with the address pre-filled, where
        the connection test and the remaining settings (web access, proxy)
        are completed as usual.
        """
        if user_input is not None:
            selected = str(user_input.get(CONF_HOST, "")).strip()
            candidate = next((host for host in self._scan_results if host.ip == selected), None)
            self._discovered_host = selected
            self._discovered_hostname = candidate.hostname if candidate else None
            return await self.async_step_manual()

        options = [SelectOptionDict(value=host.ip, label=host.label) for host in self._scan_results]
        return self.async_show_form(
            step_id="scan_results",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_HOST): SelectSelector(
                        SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN)
                    ),
                }
            ),
        )

    async def async_step_setup_review(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show detected endpoints and offer a guided configuration profile."""
        if user_input is not None:
            profile = str(user_input.get(_SETUP_PROFILE, _SETUP_PROFILE_RECOMMENDED))
            self._data[CONF_MODEL_OVERRIDE] = _normalize_model_override(user_input)
            known = canonical_plant_model(self._web_heatpump_model) or canonical_plant_model(
                self._options.get(CONF_PLANT_MODEL, "")
            )
            family = str(user_input.get(_PLANT_FAMILY, _plant_family_default(known)))
            if family not in (*PLANT_MODEL_FAMILIES, PLANT_MODEL_OTHER):
                family = PLANT_MODEL_UNSPECIFIED
            # A family other than the one already known asks for the exact model.
            if family != PLANT_MODEL_UNSPECIFIED and plant_model_family(known) != family:
                self._plant_setup_pending = (profile, family)
                self._plant_stored = known or ""
                self._plant_review_input = user_input
                self._plant_model_reconfigure = False
                self._plant_family = family
                return await self.async_step_plant_model()
            return await self._finish_setup_review(profile, (known or "") if family != PLANT_MODEL_UNSPECIFIED else "")

        return self._show_setup_review({})

    async def _finish_setup_review(self, profile: str, model: str) -> ConfigFlowResult:
        """Continue the setup with the chosen plant model and setup profile."""

        def with_model(options: dict[str, Any]) -> dict[str, Any]:
            options[CONF_PLANT_MODEL] = model
            return options

        if profile in _GUIDED_LEVELS:
            self._options = with_model(_apply_detected_plant(_default_options(), self._detected_plant))
            self._guided_level = profile
            return await self.async_step_guided_choose()
        if profile == _SETUP_PROFILE_CUSTOM:
            self._options = with_model(_apply_detected_plant(_default_options(), self._detected_plant))
            return await self.async_step_options()
        self._options = with_model(_apply_detected_plant(_options_for_profile(profile), self._detected_plant))
        return await self._async_finish_options()

    def _show_setup_review(self, errors: dict[str, str]) -> ConfigFlowResult:
        """Show the detected endpoints and offer the plant model and a setup profile."""
        web_enabled = web_pin_configured(_clean_pin(self._data.get(CONF_WEB_PIN)))
        return self.async_show_form(
            step_id="setup_review",
            data_schema=_build_setup_review_schema(self._data, self._web_heatpump_model),
            description_placeholders={
                "host": str(self._data.get(CONF_HOST, "")),
                "port": str(self._data.get(CONF_PORT, DEFAULT_PORT)),
                "slave_id": str(self._data.get(CONF_SLAVE_ID, DEFAULT_SLAVE_ID)),
                "navigator": str(self._data.get(CONF_DETECTED_NAVIGATOR_VERSION, "not detected")),
                "software": str(self._data.get(CONF_DETECTED_SOFTWARE_VERSION, "not detected")),
                "web": "connected" if web_enabled else "not configured",
                "plant": _detected_plant_summary(self._detected_plant),
            },
            errors=errors,
        )

    async def async_step_plant_model(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Pick the heat-pump model inside the chosen family, or type an unlisted one."""
        family = self._plant_family
        errors: dict[str, str] = {}
        if user_input is not None:
            model, usable = _resolve_plant_model({_PLANT_FAMILY: family, **user_input}, self._plant_stored)
            if not usable:
                error_field = _PLANT_MODEL_TEXT if family == PLANT_MODEL_OTHER else CONF_PLANT_MODEL
                errors[error_field] = "plant_model_invalid"
            elif self._plant_model_reconfigure:
                entry = self._get_reconfigure_entry()
                return self.async_update_and_abort(entry, options={**entry.options, CONF_PLANT_MODEL: model})
            else:
                assert self._plant_setup_pending is not None
                return await self._finish_setup_review(self._plant_setup_pending[0], model)
        if family == PLANT_MODEL_OTHER:
            schema: vol.Schema = vol.Schema(
                {vol.Required(_PLANT_MODEL_TEXT, default=_plant_free_text(self._plant_stored)): str}
            )
        else:
            schema = vol.Schema(
                {
                    vol.Required(CONF_PLANT_MODEL, default=_plant_model_default(self._plant_stored, family)): (
                        _PLANT_MODEL_SELECTORS.get(family, _PLANT_FAMILY_SELECTOR)
                    )
                }
            )
        return self.async_show_form(
            step_id="plant_model_other" if family == PLANT_MODEL_OTHER else "plant_model",
            data_schema=schema,
            description_placeholders={"family": family},
            errors=errors,
        )

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show connection editing and non-destructive diagnostics choices."""
        if user_input is not None:
            next_step = user_input.get("next_step_id")
            if next_step == "plant_model_family":
                return await self.async_step_plant_model_family(user_input)
            if next_step == "features":
                return await self.async_step_features()
            if next_step == "diagnostics":
                return await self.async_step_diagnostics()
            if next_step == "telemetry":
                return await self.async_step_telemetry()
            if next_step == "firmware":
                return await self.async_step_firmware()
            return await self.async_step_connection(user_input)
        return self.async_show_menu(
            step_id="reconfigure",
            menu_options=["connection", "features", "plant_model_family", "diagnostics", "telemetry", "firmware"],
        )

    async def async_step_plant_model_family(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Choose the family of the heat pump for an existing config entry."""
        entry = self._get_reconfigure_entry()
        stored = entry.options.get(CONF_PLANT_MODEL, "")
        if user_input is not None and _PLANT_FAMILY in user_input:
            family = str(user_input.get(_PLANT_FAMILY))
            if family not in (*PLANT_MODEL_FAMILIES, PLANT_MODEL_OTHER, PLANT_MODEL_UNSPECIFIED):
                family = PLANT_MODEL_UNSPECIFIED
            if family == PLANT_MODEL_UNSPECIFIED:
                return self.async_update_and_abort(entry, options={**entry.options, CONF_PLANT_MODEL: ""})
            self._plant_family = family
            self._plant_stored = stored
            self._plant_model_reconfigure = True
            return await self.async_step_plant_model()
        return self.async_show_form(
            step_id="plant_model_family",
            data_schema=vol.Schema(
                {vol.Required(_PLANT_FAMILY, default=_plant_family_default(stored)): _PLANT_FAMILY_SELECTOR}
            ),
        )

    async def async_step_telemetry(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Save one explicit consent for identifiable telemetry with its myIDM ID."""
        from datetime import UTC, datetime

        from .const import (
            CONF_TELEMETRY,
            CONF_TELEMETRY_CONSENT_AT,
            CONF_TELEMETRY_MYIDM,
            CONF_TELEMETRY_POLICY,
        )
        from .telemetry import TELEMETRY_POLICY, TELEMETRY_PRIVACY_URL, valid_myidm

        entry = self._get_reconfigure_entry()
        coordinator = getattr(getattr(entry, "runtime_data", None), "coordinator", None)
        detected = getattr(coordinator, "myidm_id", None)
        known_myidm = detected if valid_myidm(detected) else entry.options.get(CONF_TELEMETRY_MYIDM, "")
        errors: dict[str, str] = {}
        if user_input is not None:
            enabled = user_input.get(CONF_TELEMETRY) is True
            myidm = user_input.get(CONF_TELEMETRY_MYIDM, known_myidm)
            if enabled and not valid_myidm(myidm):
                errors[CONF_TELEMETRY_MYIDM] = "telemetry_myidm_required"
            else:
                # Resubmitting the same switch under the same notice is not a new
                # consent: the collected window and the next slot stay as they are.
                unchanged_consent = (
                    enabled
                    and entry.options.get(CONF_TELEMETRY) is True
                    and entry.options.get(CONF_TELEMETRY_POLICY) == TELEMETRY_POLICY
                    and bool(entry.options.get(CONF_TELEMETRY_CONSENT_AT))
                )
                options = dict(entry.options)
                options[CONF_TELEMETRY] = enabled
                options[CONF_TELEMETRY_MYIDM] = myidm if enabled else ""
                options[CONF_TELEMETRY_CONSENT_AT] = (
                    entry.options[CONF_TELEMETRY_CONSENT_AT]
                    if unchanged_consent
                    else (datetime.now(UTC).isoformat() if enabled else "")
                )
                options[CONF_TELEMETRY_POLICY] = TELEMETRY_POLICY if enabled else ""
                return self.async_update_and_abort(entry, options=options)
        return self.async_show_form(
            step_id="telemetry",
            description_placeholders={
                "privacy_url": TELEMETRY_PRIVACY_URL,
                "plant_model": str(entry.options.get(CONF_PLANT_MODEL) or "—"),
            },
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_TELEMETRY,
                        default=entry.options.get(CONF_TELEMETRY) is True
                        and entry.options.get(CONF_TELEMETRY_POLICY) == TELEMETRY_POLICY,
                    ): BooleanSelector(BooleanSelectorConfig()),
                    vol.Optional(CONF_TELEMETRY_MYIDM, default=known_myidm): str,
                }
            ),
            errors=errors,
        )

    async def async_step_firmware(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Save independent consent for a minimal firmware metadata query."""
        from datetime import UTC, datetime

        from .const import CONF_FIRMWARE_CHECK, CONF_FIRMWARE_CONSENT_AT, CONF_FIRMWARE_POLICY
        from .firmware_observations import FIRMWARE_POLICY
        from .telemetry import TELEMETRY_PRIVACY_URL

        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            enabled = user_input.get(CONF_FIRMWARE_CHECK) is True
            unchanged_consent = (
                enabled
                and entry.options.get(CONF_FIRMWARE_CHECK) is True
                and entry.options.get(CONF_FIRMWARE_POLICY) == FIRMWARE_POLICY
                and bool(entry.options.get(CONF_FIRMWARE_CONSENT_AT))
            )
            options = dict(entry.options)
            options[CONF_FIRMWARE_CHECK] = enabled
            options[CONF_FIRMWARE_CONSENT_AT] = (
                entry.options[CONF_FIRMWARE_CONSENT_AT]
                if unchanged_consent
                else (datetime.now(UTC).isoformat() if enabled else "")
            )
            options[CONF_FIRMWARE_POLICY] = FIRMWARE_POLICY if enabled else ""
            return self.async_update_and_abort(entry, options=options)
        return self.async_show_form(
            step_id="firmware",
            description_placeholders={
                "privacy_url": TELEMETRY_PRIVACY_URL + "#firmware",
                "plant_model": str(entry.options.get(CONF_PLANT_MODEL) or "—"),
            },
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_FIRMWARE_CHECK,
                        default=entry.options.get(CONF_FIRMWARE_CHECK) is True
                        and entry.options.get(CONF_FIRMWARE_POLICY) == FIRMWARE_POLICY,
                    ): BooleanSelector(BooleanSelectorConfig()),
                }
            ),
            errors=errors,
        )

    async def async_step_features(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Edit feature options from the reconfigure menu."""
        entry = self._get_reconfigure_entry()
        self._reconfigure_entry = entry
        self._data = dict(entry.data)
        self._previous_options = dict(entry.options)
        self._options = dict(entry.options)
        return await self.async_step_guided_mode(user_input)

    async def async_step_connection(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Validate and update connection settings."""
        errors: dict[str, str] = {}
        entry = self._get_reconfigure_entry()
        self._reconfigure_entry = entry

        if user_input is not None:
            host = user_input.get(CONF_HOST, "").strip()
            if not host:
                errors[CONF_HOST] = "host_required"
            elif _web_access_requested(user_input) and not web_pin_configured(_clean_pin(user_input.get(CONF_WEB_PIN))):
                errors[CONF_WEB_PIN] = "web_pin_required_or_disable"
            elif (
                _web_access_requested(user_input)
                and _uses_modbus_proxy(user_input)
                and not _web_host_for_input(user_input, host)
            ):
                errors[CONF_WEB_HOST] = "web_host_required"
            elif _has_duplicate_endpoint(
                self.hass,
                host,
                int(user_input.get(CONF_PORT, DEFAULT_PORT)),
                int(user_input.get(CONF_SLAVE_ID, DEFAULT_SLAVE_ID)),
                entry.entry_id,
            ):
                errors[CONF_HOST] = "already_configured"
            else:
                connection_error = _connection_error_key(await self._test_connection(user_input))
                if connection_error is not None:
                    self._modbus_error = connection_error
                    web_pin = _clean_pin(user_input.get(CONF_WEB_PIN)) if _web_access_requested(user_input) else ""
                    if web_pin_configured(web_pin):
                        _LOGGER.info(
                            "IDM Modbus connection to %s failed during reconfigure, but web PIN is configured; offering web-only fallback",
                            host,
                        )
                        # A proxy setup without a web host was already rejected
                        # by the validation above, so the host is usable here.
                        web_host = _web_host_for_input(user_input, host)
                        self._data = {
                            **_without_setup_fields(user_input),
                            CONF_HOST: host,
                            CONF_NAME: entry.title,
                            CONF_WEB_PIN: web_pin,
                            CONF_MODBUS_PROXY: _uses_modbus_proxy(user_input),
                            CONF_WEB_HOST: _stored_web_host(web_host, host),
                        }
                        return await self.async_step_modbus_failed()
                    else:
                        errors["base"] = connection_error
                else:
                    web_requested = _web_access_requested(user_input)
                    web_pin = _clean_pin(user_input.get(CONF_WEB_PIN)) if web_requested else ""
                    web_host = _web_host_for_input(user_input, host) if web_requested else host
                    try:
                        detected = await self._async_detect_web_supplement(
                            web_host,
                            web_pin,
                            model_hint=(getattr(self, "_detected_plant", None) or {}).get("model")
                            or entry.data.get(CONF_DETECTED_NAVIGATOR_VERSION),
                            required=web_requested,
                        )
                    except IdmWebAuthenticationFailed:
                        _LOGGER.warning(
                            "IDM Navigator web PIN was rejected during reconfiguration for host %s", web_host
                        )
                        errors[CONF_WEB_PIN] = "invalid_web_pin"
                    except _WebSupplementConnectionFailed:
                        _LOGGER.warning(
                            "IDM Navigator web interface at %s could not be read during reconfiguration; "
                            "check the web host or clear the PIN for Modbus-only operation",
                            web_host,
                        )
                        errors["base"] = "web_cannot_connect"
                    else:
                        _LOGGER.info(
                            "IDM reconfiguration validated for host=%s port=%d slave_id=%d; "
                            "web supplement=%s; web-only mode will be disabled",
                            host,
                            int(user_input.get(CONF_PORT, DEFAULT_PORT)),
                            int(user_input.get(CONF_SLAVE_ID, DEFAULT_SLAVE_ID)),
                            "enabled" if web_pin else "disabled",
                        )
                        return self.async_update_and_abort(
                            entry,
                            data_updates={
                                CONF_HOST: host,
                                CONF_PORT: int(user_input.get(CONF_PORT, DEFAULT_PORT)),
                                CONF_SLAVE_ID: int(user_input.get(CONF_SLAVE_ID, DEFAULT_SLAVE_ID)),
                                CONF_WEB_PIN: web_pin,
                                CONF_MODBUS_PROXY: _uses_modbus_proxy(user_input) if web_requested else False,
                                CONF_WEB_HOST: _stored_web_host(web_host, host),
                                CONF_MODEL_OVERRIDE: _normalize_model_override(user_input),
                                CONF_WEB_ONLY: False,
                                **detected,
                            },
                        )

        # Re-show the user's just-typed values on a validation/detection
        # failure, not the stale stored entry data — self._data is only
        # populated on success paths above, so falling back to it here would
        # silently discard whatever the user just corrected and re-submitted.
        current_data = user_input or self._data or entry.data
        suggested = {
            CONF_HOST: current_data.get(CONF_HOST, entry.data.get(CONF_HOST, "")),
            CONF_PORT: current_data.get(CONF_PORT, DEFAULT_PORT),
            CONF_SLAVE_ID: current_data.get(CONF_SLAVE_ID, DEFAULT_SLAVE_ID),
            _SETUP_WEB_ACCESS: web_pin_configured(_clean_pin(current_data.get(CONF_WEB_PIN))),
            CONF_WEB_PIN: current_data.get(CONF_WEB_PIN, ""),
            CONF_MODBUS_PROXY: bool(current_data.get(CONF_MODBUS_PROXY) or current_data.get(CONF_WEB_HOST)),
            CONF_WEB_HOST: current_data.get(CONF_WEB_HOST, ""),
            CONF_MODEL_OVERRIDE: current_data.get(CONF_MODEL_OVERRIDE, DEFAULT_MODEL_OVERRIDE),
        }

        return self.async_show_form(
            step_id="connection",
            data_schema=self.add_suggested_values_to_schema(STEP_RECONFIGURE_SCHEMA, suggested),
            description_placeholders={
                "name": entry.title,
                "host": entry.data[CONF_HOST],
                "wiki_url": _MODBUS_SETUP_URL,
            },
            errors=errors,
        )

    async def async_step_diagnostics(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Test configured endpoints without changing the config entry."""
        started = monotonic()
        entry = self._get_reconfigure_entry()
        self._reconfigure_entry = entry
        connection_data = dict(entry.data)
        self._data = connection_data
        host = str(connection_data.get(CONF_HOST, "")).strip()
        port = int(connection_data.get(CONF_PORT, DEFAULT_PORT))
        slave_id = int(connection_data.get(CONF_SLAVE_ID, DEFAULT_SLAVE_ID))

        connection_error = _connection_error_key(await self._test_connection(connection_data))
        if connection_error is not None:
            _LOGGER.warning(
                "IDM diagnostics test failed for host=%s port=%d slave_id=%d: %s",
                host,
                port,
                slave_id,
                connection_error,
            )
            return self._show_diagnostics_result(
                "diagnostics_failed",
                host,
                port,
                slave_id,
                errors={"base": connection_error},
                duration=monotonic() - started,
                modbus_status="failed",
                web_status="not tested",
            )

        web_pin = _clean_pin(connection_data.get(CONF_WEB_PIN))
        if not web_pin_configured(web_pin):
            _LOGGER.info(
                "IDM diagnostics test succeeded for host=%s port=%d slave_id=%d; web test skipped (no PIN)",
                host,
                port,
                slave_id,
            )
            return self._show_diagnostics_result(
                "diagnostics_modbus_success",
                host,
                port,
                slave_id,
                duration=monotonic() - started,
                modbus_status="connected",
                web_status="not configured",
            )

        web_host = str(connection_data.get(CONF_WEB_HOST) or host).strip()
        try:
            await self._async_detect_web_supplement(
                web_host,
                web_pin,
                model_hint=connection_data.get(CONF_DETECTED_NAVIGATOR_VERSION),
                required=True,
            )
        except IdmWebAuthenticationFailed:
            _LOGGER.warning("IDM diagnostics test: Navigator web PIN rejected by %s", web_host)
            return self._show_diagnostics_result(
                "diagnostics_failed",
                host,
                port,
                slave_id,
                errors={"base": "invalid_web_pin"},
                duration=monotonic() - started,
                modbus_status="connected",
                web_status="authentication failed",
            )
        except _WebSupplementConnectionFailed:
            _LOGGER.warning("IDM diagnostics test: Navigator web interface %s is unavailable", web_host)
            return self._show_diagnostics_result(
                "diagnostics_failed",
                host,
                port,
                slave_id,
                errors={"base": "web_cannot_connect"},
                duration=monotonic() - started,
                modbus_status="connected",
                web_status="unreachable",
            )

        _LOGGER.info(
            "IDM diagnostics test succeeded for Modbus %s:%d (slave %d) and web host %s",
            host,
            port,
            slave_id,
            web_host,
        )
        return self._show_diagnostics_result(
            "diagnostics_success",
            host,
            port,
            slave_id,
            duration=monotonic() - started,
            modbus_status="connected",
            web_status="connected",
        )

    def _show_diagnostics_result(
        self,
        step_id: str,
        host: str,
        port: int,
        slave_id: int,
        *,
        errors: dict[str, str] | None = None,
        duration: float = 0.0,
        modbus_status: str = "unknown",
        web_status: str = "unknown",
    ) -> ConfigFlowResult:
        """Render a translated, repeatable diagnostics result."""
        return self.async_show_form(
            step_id=step_id,
            data_schema=vol.Schema({}),
            description_placeholders={
                "host": host,
                "port": str(port),
                "slave_id": str(slave_id),
                "duration": f"{duration:.2f}",
                "modbus_status": modbus_status,
                "web_status": web_status,
                "navigator": str(self._data.get(CONF_DETECTED_NAVIGATOR_VERSION, "not detected")),
                "software": str(self._data.get(CONF_DETECTED_SOFTWARE_VERSION, "not detected")),
            },
            errors=errors or {},
        )

    async def async_step_diagnostics_success(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Repeat a successful full diagnostics test."""
        return await self.async_step_diagnostics()

    async def async_step_diagnostics_modbus_success(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Repeat a successful Modbus-only diagnostics test."""
        return await self.async_step_diagnostics()

    async def async_step_diagnostics_failed(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Repeat a failed diagnostics test."""
        return await self.async_step_diagnostics()

    def _flow_name_placeholder(self) -> str:
        return str(self._data.get(CONF_NAME, ""))

    def _create_flow_entry(self) -> ConfigFlowResult:
        if not self._guided_active and not _room_temp_forwarding_enabled(self._options):
            self._options[CONF_ROOM_TEMP_FORWARDING_ENTITIES] = {}
        if not self._guided_active and not _storage_temp_forwarding_enabled(self._options):
            self._options[CONF_STORAGE_TEMP_FORWARDING_ENTITIES] = {}
        _drop_legacy_options(self._options)
        if self._reconfigure_entry is not None:
            _LOGGER.info(
                "Updating existing IDM entry %s while preserving its connection settings",
                self._reconfigure_entry.entry_id,
            )
            return self.async_update_and_abort(
                self._reconfigure_entry,
                data_updates=self._data,
                options=self._options,
            )
        return self.async_create_entry(
            title=self._data[CONF_NAME],
            data=self._data,
            options=self._options,
        )

    async def async_step_modbus_failed(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {"base": self._modbus_error}
        host = str(self._data.get(CONF_HOST, ""))

        if user_input is not None:
            web_pin = _clean_pin(user_input.get(CONF_WEB_PIN, self._data.get(CONF_WEB_PIN)))
            self._data[CONF_WEB_PIN] = web_pin
            if _uses_modbus_proxy(self._data):
                self._data[CONF_WEB_HOST] = str(
                    user_input.get(CONF_WEB_HOST, self._data.get(CONF_WEB_HOST, ""))
                ).strip()

            action = user_input.get("action")
            if action == "retry":
                if self._reconfigure_entry is not None:
                    return await self.async_step_connection()
                return self.async_show_form(
                    step_id="manual",
                    data_schema=self.add_suggested_values_to_schema(STEP_USER_DATA_SCHEMA, self._data),
                    description_placeholders={"wiki_url": _MODBUS_SETUP_URL},
                )
            if action == "web_only":
                if not web_pin_configured(web_pin):
                    errors = {CONF_WEB_PIN: "web_pin_required"}
                    return self.async_show_form(
                        step_id="modbus_failed",
                        data_schema=_build_modbus_failed_schema(self._data),
                        description_placeholders={"host": host},
                        errors=errors,
                    )
                web_host = str(self._data.get(CONF_WEB_HOST) or host).strip()
                _LOGGER.info(
                    "Attempting IDM web-only setup for %s via %s; auto-detecting Navigator web variant",
                    host,
                    web_host,
                )
                try:
                    detected = await self._async_detect_web_supplement(
                        web_host,
                        web_pin,
                        model_hint=self._data.get(CONF_DETECTED_NAVIGATOR_VERSION),
                        required=True,
                    )
                except IdmWebAuthenticationFailed:
                    _LOGGER.warning(
                        "IDM Navigator web interface at %s rejected the PIN during web-only setup",
                        web_host,
                    )
                    errors = {CONF_WEB_PIN: "invalid_web_pin"}
                    return self.async_show_form(
                        step_id="modbus_failed",
                        data_schema=_build_modbus_failed_schema(self._data),
                        description_placeholders={"host": host},
                        errors=errors,
                    )
                except _WebSupplementConnectionFailed:
                    _LOGGER.warning(
                        "IDM Navigator web interface at %s is unavailable during web-only setup",
                        web_host,
                    )
                    errors = {"base": "web_cannot_connect"}
                    return self.async_show_form(
                        step_id="modbus_failed",
                        data_schema=_build_modbus_failed_schema(self._data),
                        description_placeholders={"host": host},
                        errors=errors,
                    )
                _LOGGER.info(
                    "IDM web-only setup for %s succeeded; detected=%s",
                    host,
                    sorted(detected.keys()) if detected else "none",
                )
                self._data[CONF_WEB_ONLY] = True
                if detected:
                    self._data.update(detected)
                return await self.async_step_web_only_options()

        return self.async_show_form(
            step_id="modbus_failed",
            data_schema=_build_modbus_failed_schema(self._data),
            description_placeholders={"host": host},
            errors=errors,
        )

    async def async_step_web_only_options(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            if self._reconfigure_entry is not None:
                # Keep the user's Modbus feature choices while web-only mode is
                # active so they are restored when Modbus is enabled later.
                self._options = dict(self._reconfigure_entry.options)
            else:
                self._options = _default_options()
            self._options.update(
                {
                    CONF_WEB_ENABLED: True,
                    CONF_WEB_SCAN_INTERVAL: int(user_input.get(CONF_WEB_SCAN_INTERVAL, DEFAULT_WEB_SCAN_INTERVAL)),
                }
            )
            return await self._async_finish_options()

        default_interval = DEFAULT_WEB_SCAN_INTERVAL
        if self._reconfigure_entry is not None:
            default_interval = int(
                self._reconfigure_entry.options.get(CONF_WEB_SCAN_INTERVAL, DEFAULT_WEB_SCAN_INTERVAL)
            )
        return self.async_show_form(
            step_id="web_only_options",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_WEB_SCAN_INTERVAL,
                        default=default_interval,
                    ): NumberSelector(
                        NumberSelectorConfig(
                            min=10,
                            max=1800,
                            step=10,
                            mode=NumberSelectorMode.SLIDER,
                            unit_of_measurement="s",
                        )
                    ),
                }
            ),
            description_placeholders={"name": self._data.get(CONF_NAME, "")},
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        return IdmHeatpumpOptionsFlow()

    async def _test_tcp_endpoint(self, host: str, port: int) -> _ModbusConnectionStatus:
        """Check DNS and TCP separately so setup can show an actionable cause."""
        writer: asyncio.StreamWriter | None = None
        try:
            async with asyncio.timeout(CONFIG_FLOW_TCP_TIMEOUT):
                _, writer = await asyncio.open_connection(host, port)
        except socket.gaierror as err:
            _LOGGER.warning(
                "IDM setup could not resolve host %s: %s. Check the hostname or use the heat pump IP address",
                host,
                err,
            )
            return _ModbusConnectionStatus.HOST_NOT_FOUND
        except ConnectionRefusedError as err:
            _LOGGER.warning(
                "IDM Modbus TCP connection to %s:%d was refused: %s. "
                "Modbus TCP may be disabled on the heat pump or the configured port may be wrong",
                host,
                port,
                err,
            )
            return _ModbusConnectionStatus.CONNECTION_REFUSED
        except TimeoutError:
            _LOGGER.warning(
                "IDM Modbus TCP connection to %s:%d timed out after %.1f seconds. "
                "Check the IP address, device power, routing and firewall",
                host,
                port,
                CONFIG_FLOW_TCP_TIMEOUT,
            )
            return _ModbusConnectionStatus.TIMEOUT
        except OSError as err:
            _LOGGER.warning(
                "IDM Modbus TCP endpoint %s:%d is unreachable: %s: %s",
                host,
                port,
                err.__class__.__name__,
                err,
            )
            return _ModbusConnectionStatus.UNREACHABLE
        finally:
            if writer is not None:
                writer.close()
                try:
                    await writer.wait_closed()
                except OSError:
                    _LOGGER.debug("TCP preflight connection to %s:%d closed with an error", host, port)

        _LOGGER.debug("IDM Modbus TCP endpoint %s:%d accepted a connection", host, port)
        return _ModbusConnectionStatus.SUCCESS

    async def _test_connection(self, data: dict[str, Any]) -> _ModbusConnectionStatus:
        install_library_log_filter()
        host = str(data[CONF_HOST]).strip()
        port = int(data.get(CONF_PORT, DEFAULT_PORT))
        slave_id = int(data.get(CONF_SLAVE_ID, DEFAULT_SLAVE_ID))
        client = get_idm_client(
            host=host,
            port=port,
            slave_id=slave_id,
        )
        try:
            await client.connect()
            if not client.is_connected:
                tcp_status = await self._test_tcp_endpoint(host, port)
                if tcp_status is not _ModbusConnectionStatus.SUCCESS:
                    return tcp_status
                _LOGGER.warning(
                    "IDM Modbus connection test to %s:%d (slave %s) failed: TCP is reachable but "
                    "the Modbus client is not connected; check Modbus activation and the slave ID",
                    host,
                    port,
                    slave_id,
                )
                return _ModbusConnectionStatus.NO_RESPONSE
            value = await client.probe_register(
                REGISTER_ADDRESS_CONNECTION_PROBE,
                REGISTER_COUNT_CONNECTION_PROBE,
            )
            if value is not None:
                _LOGGER.info(
                    "IDM Modbus connection test to %s:%d (slave %s) succeeded",
                    host,
                    port,
                    slave_id,
                )
                # The probe client is connected and validated: read the plant
                # topology now (read-only) so the following setup steps open
                # with the real configuration instead of safe defaults.
                self._detected_plant = await self._async_detect_plant(client)
                return _ModbusConnectionStatus.SUCCESS
            _LOGGER.warning(
                "IDM Modbus connection test to %s:%d (slave %s) failed: probe register returned no data",
                host,
                port,
                slave_id,
            )
            return _ModbusConnectionStatus.NO_RESPONSE
        except socket.gaierror as err:
            _LOGGER.warning("IDM Modbus host %s could not be resolved during protocol check: %s", host, err)
            return _ModbusConnectionStatus.HOST_NOT_FOUND
        except ConnectionRefusedError as err:
            _LOGGER.warning(
                "IDM Modbus connection to %s:%d was refused during protocol check: %s",
                host,
                port,
                err,
            )
            return _ModbusConnectionStatus.CONNECTION_REFUSED
        except TimeoutError as err:
            _LOGGER.warning(
                "IDM Modbus connection test to %s:%d (slave %s) timed out: %s",
                host,
                port,
                slave_id,
                err,
            )
            return _ModbusConnectionStatus.TIMEOUT
        except (ConnectionError, OSError) as err:
            _LOGGER.warning(
                "IDM Modbus endpoint %s:%d (slave %s) is unreachable: %s",
                host,
                port,
                slave_id,
                err,
            )
            return _ModbusConnectionStatus.UNREACHABLE
        except Exception as err:  # noqa: BLE001
            tcp_status = await self._test_tcp_endpoint(host, port)
            if tcp_status is not _ModbusConnectionStatus.SUCCESS:
                return tcp_status
            _LOGGER.warning(
                "IDM Modbus connection test to %s:%d (slave %s) failed although TCP is reachable: %s: %s",
                host,
                port,
                slave_id,
                err.__class__.__name__,
                err,
            )
            return _ModbusConnectionStatus.FAILED
        finally:
            try:
                await client.disconnect()
            except Exception:
                _LOGGER.debug("Error closing connection test client", exc_info=True)

    async def _async_detect_plant(self, client: Any) -> dict[str, Any] | None:
        """Read the plant topology from the connected controller (read-only).

        Uses the library's model detection — the same probes the runtime
        entry relies on — and returns ``None`` on any failure or implausible
        answer, so detection is always best-effort and never gates setup.
        """
        try:
            model_info = await client.detect_model()
        except Exception:
            _LOGGER.debug("IDM plant topology detection during setup did not answer", exc_info=True)
            return None
        model_name = getattr(model_info, "model_name", None)
        zone_modules = getattr(model_info, "zone_modules", None)
        has_cascade = getattr(model_info, "has_cascade", None)
        firmware = getattr(model_info, "firmware_version", None)
        circuits = sorted(
            {
                circuit.lower()
                for circuit in getattr(model_info, "active_heating_circuits", None) or []
                if isinstance(circuit, str) and len(circuit) == 1 and circuit.lower() in "abcdefg"
            }
        )
        if not isinstance(model_name, str) or not model_name:
            return None
        if not circuits or not isinstance(zone_modules, int) or isinstance(zone_modules, bool):
            return None
        return {
            "model": model_name,
            "circuits": circuits,
            "zone_count": max(0, min(zone_modules, MAX_ZONE_COUNT)),
            "cascade": bool(has_cascade),
            "firmware": firmware if isinstance(firmware, (int, float)) else None,
        }

    async def _async_detect_web_supplement(
        self,
        host: str,
        pin: str,
        model_hint: str | None = None,
        *,
        required: bool = False,
    ) -> dict[str, str]:
        """Detect optional web metadata during setup/reconfigure."""
        if not web_pin_configured(pin):
            return {}

        try:
            web_supplement = await async_read_web_supplement(host, pin, model_hint=model_hint, hass=self.hass)
        except IdmWebAuthenticationFailed:
            _LOGGER.error("IDM Navigator web PIN was rejected for %s; please re-enter the PIN", host)
            raise
        except Exception as err:
            _LOGGER.debug("Optional web supplement detection failed during config flow", exc_info=True)
            if required:
                raise _WebSupplementConnectionFailed from err
            return {}

        if web_supplement is None:
            if required:
                raise _WebSupplementConnectionFailed
            return {}

        detected: dict[str, str] = {}
        self._web_heatpump_model = getattr(web_supplement, "heatpump_model", None)
        if web_supplement.navigator_version:
            detected[CONF_DETECTED_NAVIGATOR_VERSION] = web_supplement.navigator_version
        if web_supplement.software_version:
            detected[CONF_DETECTED_SOFTWARE_VERSION] = web_supplement.software_version
        web_variant = getattr(web_supplement, "web_variant", None)
        if web_variant:
            detected[CONF_DETECTED_WEB_VARIANT] = web_variant
        return detected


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
        if not self._guided_active and not _room_temp_forwarding_enabled(self._options):
            self._options[CONF_ROOM_TEMP_FORWARDING_ENTITIES] = {}
        if not self._guided_active and not _storage_temp_forwarding_enabled(self._options):
            self._options[CONF_STORAGE_TEMP_FORWARDING_ENTITIES] = {}
        _drop_legacy_options(self._options)
        return self.async_create_entry(data=self._options)

    async def async_step_configuration(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self.async_step_guided_mode(user_input)

    async def async_step_bridge_control(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Grant access only to a single preselected limit from one TLS peer."""
        from ipaddress import ip_address
        from secrets import token_urlsafe

        from .bridge_api import bridge_key_hash, bridge_target

        errors: dict[str, str] = {}
        if user_input is None:
            self._control_key: str = token_urlsafe(32)
        elif not user_input.get("enable"):
            for name in (
                "bridge_control_hash",
                "bridge_control_ip",
                "bridge_limit_w",
                "bridge_control_target",
                "bridge_min_w",
                "bridge_tls_port",
            ):
                self._options.pop(name, None)
            return self.async_create_entry(data=self._options)
        else:
            try:
                address = ip_address(user_input.get("client_ip", "").strip())
                if address.is_multicast or address.is_unspecified or not address.is_private:
                    raise ValueError
            except ValueError:
                errors["client_ip"] = "bridge_client_ip"
            else:
                if user_input.get("min_w", 0) > user_input["limit_w"]:
                    errors["min_w"] = "bridge_range"
            if not errors:
                for field in ("min_w", "tls_port"):
                    self._options.pop("bridge_" + field, None)
                    if user_input.get(field):
                        self._options["bridge_" + field] = user_input[field]
                self._options.update(
                    bridge_control_hash=bridge_key_hash(self._control_key),
                    bridge_control_target=bridge_target(self.config_entry),
                    bridge_control_ip=str(address),
                    bridge_limit_w=user_input["limit_w"],
                )
                return self.async_create_entry(data=self._options)
        return self.async_show_form(
            step_id="bridge_control",
            data_schema=vol.Schema(
                {
                    vol.Required("enable", default=False): bool,
                    vol.Optional("client_ip", default=self._options.get("bridge_control_ip", "")): str,
                    vol.Optional("min_w", default=self._options.get("bridge_min_w", 0)): vol.Any(
                        0, vol.All(vol.Coerce(int), vol.Range(min=1000, max=20000))
                    ),
                    vol.Optional("tls_port", default=self._options.get("bridge_tls_port", 0)): vol.Any(
                        0, vol.All(vol.Coerce(int), vol.Range(min=1024, max=65535))
                    ),
                    vol.Required("limit_w", default=self._options.get("bridge_limit_w", 4200)): vol.All(
                        vol.Coerce(int), vol.Range(min=1000, max=20000)
                    ),
                }
            ),
            description_placeholders={"control_key": self._control_key, "entry_id": self.config_entry.entry_id},
            errors=errors,
        )

    async def async_step_optimizer(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        from . import advisor_simulation as sim
        from .optimizer import FORECAST_SOURCES, configure

        errors = {}
        if user_input is not None:
            errors = configure(self._options, user_input)
            if not errors:
                return self.async_create_entry(data=self._options)
        sources = self._options.get("optimizer_sources") or self._options.get("bridge_forecast", {})
        settings = self._options.get("optimizer_settings", {})
        return self.async_show_form(
            step_id="optimizer",
            errors=errors,
            data_schema=vol.Schema(
                {
                    vol.Required("mode", default=sim.selected(self._options)): SelectSelector(
                        SelectSelectorConfig(
                            options=list(sim.CHOICES),
                            mode=SelectSelectorMode.DROPDOWN,
                            translation_key="optimizer_mode",
                        )
                    ),
                    vol.Optional("ack", default=""): str,
                    **{
                        vol.Optional(k, default=sources.get(k, "")): str
                        for k in (*FORECAST_SOURCES, "solar", *sim.EXTRAS)
                    },
                    **{
                        vol.Optional(k, default=settings.get(k, default)): vol.All(
                            vol.Coerce(float), vol.Range(min=sim.BOUNDS[k][0], max=sim.BOUNDS[k][1])
                        )
                        for k, default in sim.DEFAULTS.items()
                    },
                    vol.Optional("feed_known", default=settings.get("feed_known", False)): bool,
                    vol.Optional("alerts", default=settings.get("alerts", False)): bool,
                    vol.Optional("retire", default=False): bool,
                }
            ),
        )

    async def async_step_bridge_api(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        from secrets import token_urlsafe

        from .bridge_api import CONF_BRIDGE_KEY_HASH, FORECAST_SOURCES, bridge_key_hash, forecast_config

        if user_input is not None:
            self._options.pop("bridge_forecast", None)
            if forecast := forecast_config(user_input):
                self._options["bridge_forecast"] = forecast
            self._options.pop("bridge_rotation", None)
            if user_input.get("rotation") and user_input.get("enable"):
                self._options["bridge_rotation"] = True
            self._options.pop("bridge_diagnostics", None)
            self._options.pop("bridge_standstill", None)
            if user_input.get("standstill"):
                self._options["bridge_standstill"] = user_input["standstill"]
            if user_input.get("diagnostics"):
                self._options["bridge_diagnostics"] = True
            if user_input.get("enable"):
                self._options[CONF_BRIDGE_KEY_HASH] = bridge_key_hash(self._bridge_key)
            else:
                self._options.pop(CONF_BRIDGE_KEY_HASH, None)
            return self.async_create_entry(data=self._options)

        self._bridge_key: str = token_urlsafe(32)
        return self.async_show_form(
            step_id="bridge_api",
            data_schema=vol.Schema(
                {
                    vol.Required("enable", default=False): bool,
                    vol.Optional("diagnostics", default=self._options.get("bridge_diagnostics", False)): bool,
                    vol.Optional("rotation", default=self._options.get("bridge_rotation", False)): bool,
                    vol.Optional("forecast_consent", default=False): bool,
                    **{
                        vol.Optional(k, default=self._options.get("bridge_forecast", {}).get(k, "")): str
                        for k in FORECAST_SOURCES
                    },
                    vol.Optional("standstill", default=self._options.get("bridge_standstill", 0)): vol.All(
                        vol.Coerce(int), vol.Range(min=0, max=240)
                    ),
                }
            ),
            description_placeholders={"bridge_key": self._bridge_key, "entry_id": self.config_entry.entry_id},
        )

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        self._options = dict(self.config_entry.options)
        self._previous_options = dict(self.config_entry.options)
        return self.async_show_menu(
            step_id="init", menu_options=["configuration", "optimizer", "bridge_api", "bridge_control"]
        )
