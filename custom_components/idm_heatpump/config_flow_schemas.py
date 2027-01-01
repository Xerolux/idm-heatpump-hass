"""Option selectors shared by the guided and complete forms."""

from __future__ import annotations

# IDM Heatpump for Home Assistant
# © 2026 Xerolux — unofficial community integration for IDM Navigator 2.0 / 10 heat pumps
# Created by Xerolux | https://github.com/Xerolux/idm-heatpump-hass
# SPDX-License-Identifier: MIT
from typing import Any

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
    TextSelectorType,
)

from .ai_advisor import (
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
)
from .ai_cloud import (
    CLOUD_KEYS,
    CONF_AI_CLOUD_CONSENT,
    CONF_AI_CLOUD_LIMIT,
    CONF_AI_CLOUD_MODEL,
    CONF_AI_PROVIDER,
    CONF_AI_TASK_ENTITY,
)
from .const import (
    CONF_ADVISOR_DESIGN_OUTDOOR_TEMP,
    CONF_ADVISOR_PV_FORECAST_ENTITY,
    CONF_ADVISOR_RATED_POWER_KW,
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
    CONF_EXTERNAL_POWER_FORWARDING,
    CONF_FEATURE_PROFILE,
    CONF_HEALTH_MONITOR,
    CONF_HEATING_CIRCUITS,
    CONF_HEATING_CURVE_ASSISTANT,
    CONF_HIDE_UNUSED,
    CONF_HUMIDITY_FORWARDING,
    CONF_HUMIDITY_FORWARDING_INTERVAL,
    CONF_HUMIDITY_FORWARDING_TOLERANCE,
    CONF_KNX_BRIDGE,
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
    CONF_ROOM_TEMP_FORWARDING_INTERVAL,
    CONF_ROOM_TEMP_FORWARDING_OFFSETS,
    CONF_ROOM_TEMP_FORWARDING_SEASON_END_DAY,
    CONF_ROOM_TEMP_FORWARDING_SEASON_END_MONTH,
    CONF_ROOM_TEMP_FORWARDING_SEASON_START_DAY,
    CONF_ROOM_TEMP_FORWARDING_SEASON_START_MONTH,
    CONF_ROOM_TEMP_FORWARDING_TOLERANCE,
    CONF_SCAN_INTERVAL,
    CONF_SEASON_START_MONTH,
    CONF_SHORT_CYCLE_MINUTES,
    CONF_SOLAR_THERMAL,
    CONF_STORAGE_TEMP_FORWARDING,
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
    DEFAULT_EXTERNAL_POWER_FORWARDING,
    DEFAULT_FEATURE_PROFILE,
    DEFAULT_HEALTH_MONITOR,
    DEFAULT_HEATING_CURVE_ASSISTANT,
    DEFAULT_HIDE_UNUSED,
    DEFAULT_HUMIDITY_FORWARDING,
    DEFAULT_HUMIDITY_FORWARDING_INTERVAL,
    DEFAULT_HUMIDITY_FORWARDING_TOLERANCE,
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
    DEFAULT_WEATHER_PREHEAT,
    DEFAULT_WEATHER_PREHEAT_THRESHOLD,
    DEFAULT_WEB_ENABLED,
    DEFAULT_WEB_SCAN_INTERVAL,
    DEFAULT_WEB_TIME_PROGRAM_CALENDARS,
    DEFAULT_WEB_TIME_PROGRAMS,
    DEFAULT_WRITE_COOLDOWN,
    DEFAULT_WRITE_PROTECTION,
    FEATURE_PROFILE_OPTIONS,
    HEATING_CIRCUITS,
    MAX_EEPROM_WRITE_INTERVAL,
    MAX_KNX_RESEND_INTERVAL,
    MAX_KNX_TOLERANCE,
    MAX_MODBUS_CONNECT_DELAY,
    MAX_MODBUS_MAX_RETRIES,
    MAX_MODBUS_MESSAGE_SPACING,
    MAX_MODBUS_TIMEOUT,
    MAX_POLLING_JITTER,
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
    REFERENCE_HEATER_FUEL_NONE,
    REFERENCE_HEATER_FUELS,
    SCAN_INTERVAL_MAX,
    SCAN_INTERVAL_MIN,
)
from .ha_compat import vol

_CIRCUIT_SELECTOR: SelectSelector = SelectSelector(
    SelectSelectorConfig(
        options=HEATING_CIRCUITS,
        multiple=True,
        mode=SelectSelectorMode.LIST,
        translation_key="heating_circuit",
    )
)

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


def _entity_field_prefill(current: str) -> dict[str, Any]:
    """Kwargs for an optional entity field, offering a stored selection as a suggestion.

    A suggestion prefills the picker without restoring a selection the user
    clears: the frontend omits an emptied field, and nothing puts it back, so
    the step handlers see the key missing and drop the source (#489). A
    ``default`` would fill the stored value in again and make the field
    impossible to clear.

    An unset field gets no kwargs at all. voluptuous validates a field's
    default even when the client omits the field, and Home Assistant's
    EntitySelector rejects ``""`` as an entity ID; a ``default=""`` therefore
    makes every form with a left-blank entity field unsubmittable on a real
    Home Assistant instance (the stubbed test suite never sees that
    validation). The step handlers already treat a missing key as empty.
    """
    current = current.strip()
    return {"description": {"suggested_value": current}} if current else {}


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


def _plant_fields(options: dict[str, Any], keys: tuple[str, ...] | None) -> dict[Any, Any]:
    fields: dict[Any, Any] = {}
    circuits_default = options.get(CONF_HEATING_CIRCUITS, ["a"])
    if "a" not in circuits_default:
        circuits_default = ["a"] + [c for c in circuits_default if c != "a"]

    if keys is None or CONF_SCAN_INTERVAL in keys:
        fields[
            vol.Required(
                CONF_SCAN_INTERVAL,
                default=int(options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)),
            )
        ] = NumberSelector(
            NumberSelectorConfig(
                min=SCAN_INTERVAL_MIN,
                max=SCAN_INTERVAL_MAX,
                step=1,
                mode=NumberSelectorMode.SLIDER,
                unit_of_measurement="s",
            )
        )
    if keys is None or CONF_HIDE_UNUSED in keys:
        fields[
            vol.Required(
                CONF_HIDE_UNUSED,
                default=options.get(CONF_HIDE_UNUSED, DEFAULT_HIDE_UNUSED),
            )
        ] = BooleanSelector(BooleanSelectorConfig())
    if keys is None or CONF_WRITE_PROTECTION in keys:
        fields[
            vol.Required(
                CONF_WRITE_PROTECTION,
                default=options.get(CONF_WRITE_PROTECTION, DEFAULT_WRITE_PROTECTION),
            )
        ] = BooleanSelector(BooleanSelectorConfig())
    if keys is None or CONF_HEATING_CIRCUITS in keys:
        fields[
            vol.Required(
                CONF_HEATING_CIRCUITS,
                default=circuits_default,
            )
        ] = _CIRCUIT_SELECTOR
    if keys is None or CONF_DIFFERENTIAL_CIRCUITS in keys:
        fields[
            vol.Optional(
                CONF_DIFFERENTIAL_CIRCUITS,
                default=options.get(CONF_DIFFERENTIAL_CIRCUITS, []),
            )
        ] = _CIRCUIT_SELECTOR
    if keys is None or CONF_ZONE_COUNT in keys:
        fields[
            vol.Required(
                CONF_ZONE_COUNT,
                default=int(options.get(CONF_ZONE_COUNT, 0)),
            )
        ] = NumberSelector(
            NumberSelectorConfig(
                min=0,
                max=MAX_ZONE_COUNT,
                step=1,
                mode=NumberSelectorMode.SLIDER,
            )
        )
    return fields


def _features_fields(options: dict[str, Any], keys: tuple[str, ...] | None) -> dict[Any, Any]:
    fields: dict[Any, Any] = {}
    if keys is None or CONF_FEATURE_PROFILE in keys:
        fields[
            vol.Required(
                CONF_FEATURE_PROFILE,
                default=options.get(CONF_FEATURE_PROFILE, DEFAULT_FEATURE_PROFILE),
            )
        ] = SelectSelector(
            SelectSelectorConfig(
                options=list(FEATURE_PROFILE_OPTIONS),
                mode=SelectSelectorMode.DROPDOWN,
                translation_key="feature_profile",
            )
        )
    if keys is None or CONF_ENERGY_MANAGER in keys:
        fields[
            vol.Required(
                CONF_ENERGY_MANAGER,
                default=options.get(CONF_ENERGY_MANAGER, DEFAULT_ENERGY_MANAGER),
            )
        ] = BooleanSelector(BooleanSelectorConfig())
    if keys is None or CONF_AI_ADVISOR in keys:
        fields[vol.Required(CONF_AI_ADVISOR, default=options.get(CONF_AI_ADVISOR, False))] = BooleanSelector(
            BooleanSelectorConfig()
        )
    if keys is None or CONF_AI_UNVERIFIED_TEXT in keys:
        fields[vol.Required(CONF_AI_UNVERIFIED_TEXT, default=options.get(CONF_AI_UNVERIFIED_TEXT, False))] = (
            BooleanSelector(BooleanSelectorConfig())
        )
    if keys is None or CONF_AI_PROVIDER in keys:
        fields[vol.Required(CONF_AI_PROVIDER, default=options.get(CONF_AI_PROVIDER, "ollama"))] = SelectSelector(
            SelectSelectorConfig(
                options=["ha_task", "ollama", "zai", "openai"],
                mode=SelectSelectorMode.DROPDOWN,
                translation_key="ai_provider",
            )
        )
    if keys is None or CONF_AI_TASK_ENTITY in keys:
        fields[
            vol.Optional(
                CONF_AI_TASK_ENTITY,
                **_entity_field_prefill(str(options.get(CONF_AI_TASK_ENTITY, ""))),
            )
        ] = EntitySelector(EntitySelectorConfig(domain="ai_task"))
    if keys is None or CONF_AI_CLOUD_CONSENT in keys:
        fields[vol.Required(CONF_AI_CLOUD_CONSENT, default=options.get(CONF_AI_CLOUD_CONSENT, False))] = (
            BooleanSelector(BooleanSelectorConfig())
        )
    if keys is None or CONF_AI_CLOUD_MODEL in keys:
        fields[vol.Optional(CONF_AI_CLOUD_MODEL, default=options.get(CONF_AI_CLOUD_MODEL, ""))] = TextSelector(
            TextSelectorConfig(type=TextSelectorType.TEXT)
        )
    if keys is None or CONF_AI_CLOUD_LIMIT in keys:
        fields[vol.Required(CONF_AI_CLOUD_LIMIT, default=options.get(CONF_AI_CLOUD_LIMIT, 2))] = NumberSelector(
            NumberSelectorConfig(min=1, max=24, step=1, mode=NumberSelectorMode.BOX)
        )
    if keys is None or CLOUD_KEYS[0] in keys:
        fields[vol.Optional(CLOUD_KEYS[0])] = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
    if keys is None or CLOUD_KEYS[1] in keys:
        fields[vol.Optional(CLOUD_KEYS[1])] = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
    if keys is None or CONF_AI_LEARNING in keys:
        fields[vol.Required(CONF_AI_LEARNING, default=options.get(CONF_AI_LEARNING, False))] = BooleanSelector(
            BooleanSelectorConfig()
        )
    if keys is None or CONF_AI_NOTIFICATIONS in keys:
        fields[vol.Required(CONF_AI_NOTIFICATIONS, default=options.get(CONF_AI_NOTIFICATIONS, False))] = (
            BooleanSelector(BooleanSelectorConfig())
        )
    if keys is None or CONF_AI_STORAGE in keys:
        fields[vol.Required(CONF_AI_STORAGE, default=options.get(CONF_AI_STORAGE, 20))] = NumberSelector(
            NumberSelectorConfig(min=5, max=200, step=1, mode=NumberSelectorMode.BOX, unit_of_measurement="MiB")
        )
    if keys is None or CONF_AI_INTERVAL in keys:
        fields[vol.Required(CONF_AI_INTERVAL, default=options.get(CONF_AI_INTERVAL, 0))] = NumberSelector(
            NumberSelectorConfig(min=0, max=168, step=1, mode=NumberSelectorMode.BOX, unit_of_measurement="h")
        )
    if keys is None or CONF_AI_SCHEDULE_REPORT in keys:
        fields[vol.Required(CONF_AI_SCHEDULE_REPORT, default=options.get(CONF_AI_SCHEDULE_REPORT, "daily"))] = (
            SelectSelector(
                SelectSelectorConfig(
                    options=list(REPORT_TYPES),
                    mode=SelectSelectorMode.DROPDOWN,
                    translation_key="ai_schedule_report",
                )
            )
        )
    if keys is None or CONF_AI_URL in keys:
        fields[vol.Optional(CONF_AI_URL, default=options.get(CONF_AI_URL, ""))] = TextSelector(
            TextSelectorConfig(type=TextSelectorType.TEXT)
        )
    if keys is None or CONF_AI_MODEL in keys:
        fields[vol.Required(CONF_AI_MODEL, default=options.get(CONF_AI_MODEL, DEFAULT_AI_MODEL))] = TextSelector(
            TextSelectorConfig(type=TextSelectorType.TEXT)
        )
    if keys is None or CONF_AI_LANGUAGE in keys:
        fields[vol.Required(CONF_AI_LANGUAGE, default=options.get(CONF_AI_LANGUAGE, "de"))] = SelectSelector(
            SelectSelectorConfig(options=["de", "en"], mode=SelectSelectorMode.DROPDOWN, translation_key="ai_language")
        )
    if keys is None or CONF_PREDICTIVE_ADVISOR in keys:
        fields[
            vol.Required(
                CONF_PREDICTIVE_ADVISOR,
                default=options.get(CONF_PREDICTIVE_ADVISOR, DEFAULT_PREDICTIVE_ADVISOR),
            )
        ] = BooleanSelector(BooleanSelectorConfig())
    if keys is None or CONF_HEALTH_MONITOR in keys:
        fields[
            vol.Required(
                CONF_HEALTH_MONITOR,
                default=options.get(CONF_HEALTH_MONITOR, DEFAULT_HEALTH_MONITOR),
            )
        ] = BooleanSelector(BooleanSelectorConfig())
    if keys is None or CONF_ENERGY_PRICE in keys:
        fields[
            vol.Required(
                CONF_ENERGY_PRICE,
                default=float(options.get(CONF_ENERGY_PRICE, DEFAULT_ENERGY_PRICE)),
            )
        ] = NumberSelector(
            NumberSelectorConfig(min=0, max=5, step=0.01, mode=NumberSelectorMode.SLIDER, unit_of_measurement="€/kWh")
        )
    if keys is None or CONF_DYNAMIC_PRICE_ENTITY in keys:
        fields[
            vol.Optional(
                CONF_DYNAMIC_PRICE_ENTITY,
                **_entity_field_prefill(str(options.get(CONF_DYNAMIC_PRICE_ENTITY, ""))),
            )
        ] = EntitySelector(EntitySelectorConfig(domain="sensor"))
    if keys is None or CONF_ADVISOR_PV_FORECAST_ENTITY in keys:
        fields[
            vol.Optional(
                CONF_ADVISOR_PV_FORECAST_ENTITY,
                **_entity_field_prefill(str(options.get(CONF_ADVISOR_PV_FORECAST_ENTITY, ""))),
            )
        ] = EntitySelector(EntitySelectorConfig(domain="sensor"))
    if keys is None or CONF_ADVISOR_DESIGN_OUTDOOR_TEMP in keys:
        fields[
            vol.Required(
                CONF_ADVISOR_DESIGN_OUTDOOR_TEMP,
                default=float(options.get(CONF_ADVISOR_DESIGN_OUTDOOR_TEMP, DEFAULT_ADVISOR_DESIGN_OUTDOOR_TEMP)),
            )
        ] = vol.All(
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
        )
    if keys is None or CONF_ADVISOR_RATED_POWER_KW in keys:
        fields[
            vol.Required(
                CONF_ADVISOR_RATED_POWER_KW,
                default=float(options.get(CONF_ADVISOR_RATED_POWER_KW, DEFAULT_ADVISOR_RATED_POWER_KW)),
            )
        ] = vol.All(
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
        )
    if keys is None or CONF_ENERGY_CO2_FACTOR in keys:
        fields[
            vol.Required(
                CONF_ENERGY_CO2_FACTOR,
                default=float(options.get(CONF_ENERGY_CO2_FACTOR, DEFAULT_ENERGY_CO2_FACTOR)),
            )
        ] = NumberSelector(
            NumberSelectorConfig(min=0, max=2000, step=10, mode=NumberSelectorMode.SLIDER, unit_of_measurement="g/kWh")
        )
    if keys is None or CONF_SEASON_START_MONTH in keys:
        fields[
            vol.Required(
                CONF_SEASON_START_MONTH,
                default=int(options.get(CONF_SEASON_START_MONTH, DEFAULT_SEASON_START_MONTH)),
            )
        ] = vol.All(
            # Server-side bounds behind the NumberSelector (the
            # bridge_control pattern): a submitted 0 or 13 must
            # not reach the stored options, selector or not.
            vol.Coerce(int),
            vol.Range(min=1, max=12),
            NumberSelector(NumberSelectorConfig(min=1, max=12, step=1, mode=NumberSelectorMode.BOX)),
        )
    if keys is None or CONF_ENERGY_MIN_PERIOD_KWH in keys:
        fields[
            vol.Required(
                CONF_ENERGY_MIN_PERIOD_KWH,
                default=float(options.get(CONF_ENERGY_MIN_PERIOD_KWH, DEFAULT_ENERGY_MIN_PERIOD_KWH)),
            )
        ] = vol.All(
            vol.Coerce(float),
            vol.Range(min=0.0, max=10.0),
            NumberSelector(
                NumberSelectorConfig(min=0, max=10, step=0.1, mode=NumberSelectorMode.BOX, unit_of_measurement="kWh")
            ),
        )
    if keys is None or CONF_REFERENCE_HEATER_FUEL in keys:
        fields[
            vol.Required(
                CONF_REFERENCE_HEATER_FUEL,
                default=str(options.get(CONF_REFERENCE_HEATER_FUEL, DEFAULT_REFERENCE_HEATER_FUEL)),
            )
        ] = SelectSelector(
            SelectSelectorConfig(
                options=[REFERENCE_HEATER_FUEL_NONE, *REFERENCE_HEATER_FUELS],
                mode=SelectSelectorMode.DROPDOWN,
                translation_key="reference_heater_fuel",
            )
        )
    if keys is None or CONF_REFERENCE_HEATER_PRICE in keys:
        fields[
            vol.Required(
                CONF_REFERENCE_HEATER_PRICE,
                default=float(options.get(CONF_REFERENCE_HEATER_PRICE, DEFAULT_REFERENCE_HEATER_PRICE)),
            )
        ] = vol.All(
            NumberSelector(NumberSelectorConfig(min=0.0, max=5.0, step=0.001, mode=NumberSelectorMode.BOX)),
            vol.Coerce(float),
            vol.Range(min=0.0, max=5.0),
        )
    if keys is None or CONF_REFERENCE_HEATER_EFFICIENCY in keys:
        fields[
            vol.Required(
                CONF_REFERENCE_HEATER_EFFICIENCY,
                default=float(options.get(CONF_REFERENCE_HEATER_EFFICIENCY, DEFAULT_REFERENCE_HEATER_EFFICIENCY)),
            )
        ] = vol.All(
            NumberSelector(
                NumberSelectorConfig(
                    min=50.0, max=110.0, step=1.0, mode=NumberSelectorMode.BOX, unit_of_measurement="%"
                )
            ),
            vol.Coerce(float),
            vol.Range(min=50.0, max=110.0),
        )
    if keys is None or CONF_COMFORT_SCHEDULE in keys:
        fields[
            vol.Required(
                CONF_COMFORT_SCHEDULE,
                default=options.get(CONF_COMFORT_SCHEDULE, DEFAULT_COMFORT_SCHEDULE),
            )
        ] = BooleanSelector(BooleanSelectorConfig())
    if keys is None or CONF_COMFORT_SCHEDULE_EXCLUSIVE in keys:
        fields[
            vol.Required(
                CONF_COMFORT_SCHEDULE_EXCLUSIVE,
                default=options.get(CONF_COMFORT_SCHEDULE_EXCLUSIVE, DEFAULT_COMFORT_SCHEDULE_EXCLUSIVE),
            )
        ] = BooleanSelector(BooleanSelectorConfig())
    if keys is None or CONF_COMFORT_SCHEDULE_CIRCUIT in keys:
        fields[
            vol.Required(
                CONF_COMFORT_SCHEDULE_CIRCUIT,
                default=options.get(CONF_COMFORT_SCHEDULE_CIRCUIT, DEFAULT_COMFORT_SCHEDULE_CIRCUIT),
            )
        ] = SelectSelector(
            SelectSelectorConfig(
                options=list("abcdefg"),
                mode=SelectSelectorMode.DROPDOWN,
                translation_key="heating_circuit",
            )
        )
    if keys is None or CONF_COMFORT_SCHEDULE_START in keys:
        fields[
            vol.Required(
                CONF_COMFORT_SCHEDULE_START,
                default=options.get(CONF_COMFORT_SCHEDULE_START, DEFAULT_COMFORT_SCHEDULE_START),
            )
        ] = TextSelector(TextSelectorConfig(type=TextSelectorType.TEXT))
    if keys is None or CONF_COMFORT_SCHEDULE_END in keys:
        fields[
            vol.Required(
                CONF_COMFORT_SCHEDULE_END,
                default=options.get(CONF_COMFORT_SCHEDULE_END, DEFAULT_COMFORT_SCHEDULE_END),
            )
        ] = TextSelector(TextSelectorConfig(type=TextSelectorType.TEXT))
    if keys is None or CONF_COMFORT_SCHEDULE_TARGET in keys:
        fields[
            vol.Required(
                CONF_COMFORT_SCHEDULE_TARGET,
                default=float(options.get(CONF_COMFORT_SCHEDULE_TARGET, DEFAULT_COMFORT_SCHEDULE_TARGET)),
            )
        ] = NumberSelector(
            NumberSelectorConfig(min=15, max=30, step=0.5, mode=NumberSelectorMode.SLIDER, unit_of_measurement="°C")
        )
    if keys is None or CONF_COMFORT_WINDOWS in keys:
        fields[
            vol.Optional(
                CONF_COMFORT_WINDOWS,
                **({"default": str(options[CONF_COMFORT_WINDOWS])} if options.get(CONF_COMFORT_WINDOWS) else {}),
            )
        ] = TextSelector(TextSelectorConfig(multiline=True))
    if keys is None or CONF_HEATING_CURVE_ASSISTANT in keys:
        fields[
            vol.Required(
                CONF_HEATING_CURVE_ASSISTANT,
                default=options.get(CONF_HEATING_CURVE_ASSISTANT, DEFAULT_HEATING_CURVE_ASSISTANT),
            )
        ] = BooleanSelector(BooleanSelectorConfig())
    if keys is None or CONF_WEATHER_PREHEAT in keys:
        fields[
            vol.Required(
                CONF_WEATHER_PREHEAT,
                default=options.get(CONF_WEATHER_PREHEAT, DEFAULT_WEATHER_PREHEAT),
            )
        ] = BooleanSelector(BooleanSelectorConfig())
    if keys is None or CONF_WEATHER_ENTITY in keys:
        fields[
            vol.Optional(
                CONF_WEATHER_ENTITY,
                **_entity_field_prefill(str(options.get(CONF_WEATHER_ENTITY, ""))),
            )
        ] = EntitySelector(EntitySelectorConfig(domain="weather"))
    if keys is None or CONF_WEATHER_PREHEAT_THRESHOLD in keys:
        fields[
            vol.Required(
                CONF_WEATHER_PREHEAT_THRESHOLD,
                default=float(options.get(CONF_WEATHER_PREHEAT_THRESHOLD, DEFAULT_WEATHER_PREHEAT_THRESHOLD)),
            )
        ] = NumberSelector(
            NumberSelectorConfig(min=-20, max=15, step=1, mode=NumberSelectorMode.SLIDER, unit_of_measurement="°C")
        )
    if keys is None or CONF_ENERGY_MANAGER_EXCLUSIVE in keys:
        fields[
            vol.Required(
                CONF_ENERGY_MANAGER_EXCLUSIVE,
                default=options.get(
                    CONF_ENERGY_MANAGER_EXCLUSIVE,
                    DEFAULT_ENERGY_MANAGER_EXCLUSIVE,
                ),
            )
        ] = BooleanSelector(BooleanSelectorConfig())
    if keys is None or CONF_ENERGY_MANAGER_MIN_SURPLUS in keys:
        fields[
            vol.Required(
                CONF_ENERGY_MANAGER_MIN_SURPLUS,
                default=float(options.get(CONF_ENERGY_MANAGER_MIN_SURPLUS, DEFAULT_ENERGY_MANAGER_MIN_SURPLUS)),
            )
        ] = NumberSelector(
            NumberSelectorConfig(min=0.1, max=20.0, step=0.1, mode=NumberSelectorMode.SLIDER, unit_of_measurement="kW")
        )
    if keys is None or CONF_ENERGY_MANAGER_MIN_SOC in keys:
        fields[
            vol.Required(
                CONF_ENERGY_MANAGER_MIN_SOC,
                default=float(options.get(CONF_ENERGY_MANAGER_MIN_SOC, DEFAULT_ENERGY_MANAGER_MIN_SOC)),
            )
        ] = NumberSelector(
            NumberSelectorConfig(min=0.0, max=100.0, step=5.0, mode=NumberSelectorMode.SLIDER, unit_of_measurement="%")
        )
    if keys is None or CONF_ENERGY_MANAGER_TARGET in keys:
        fields[
            vol.Required(
                CONF_ENERGY_MANAGER_TARGET,
                default=int(options.get(CONF_ENERGY_MANAGER_TARGET, DEFAULT_ENERGY_MANAGER_TARGET)),
            )
        ] = NumberSelector(
            NumberSelectorConfig(min=45, max=65, step=1, mode=NumberSelectorMode.SLIDER, unit_of_measurement="°C")
        )
    if keys is None or CONF_ENERGY_MANAGER_TIMEOUT in keys:
        fields[
            vol.Required(
                CONF_ENERGY_MANAGER_TIMEOUT,
                default=int(options.get(CONF_ENERGY_MANAGER_TIMEOUT, DEFAULT_ENERGY_MANAGER_TIMEOUT)),
            )
        ] = NumberSelector(
            NumberSelectorConfig(min=5, max=240, step=5, mode=NumberSelectorMode.SLIDER, unit_of_measurement="min")
        )
    if keys is None or CONF_ENERGY_MANAGER_COOLDOWN in keys:
        fields[
            vol.Required(
                CONF_ENERGY_MANAGER_COOLDOWN,
                default=int(options.get(CONF_ENERGY_MANAGER_COOLDOWN, DEFAULT_ENERGY_MANAGER_COOLDOWN)),
            )
        ] = NumberSelector(
            NumberSelectorConfig(min=5, max=1440, step=5, mode=NumberSelectorMode.SLIDER, unit_of_measurement="min")
        )
    if keys is None or CONF_DEVICE_HIERARCHY in keys:
        fields[
            vol.Required(
                CONF_DEVICE_HIERARCHY,
                default=options.get(CONF_DEVICE_HIERARCHY, DEFAULT_DEVICE_HIERARCHY),
            )
        ] = BooleanSelector(BooleanSelectorConfig())
    if keys is None or CONF_SHORT_CYCLE_MINUTES in keys:
        fields[
            vol.Required(
                CONF_SHORT_CYCLE_MINUTES,
                default=int(
                    options.get(
                        CONF_SHORT_CYCLE_MINUTES,
                        DEFAULT_SHORT_CYCLE_MINUTES,
                    )
                ),
            )
        ] = NumberSelector(
            NumberSelectorConfig(
                min=5,
                max=60,
                step=1,
                mode=NumberSelectorMode.SLIDER,
                unit_of_measurement="min",
            )
        )
    if keys is None or CONF_CYCLING_STARTS_PER_HOUR in keys:
        fields[
            vol.Required(
                CONF_CYCLING_STARTS_PER_HOUR,
                default=int(
                    options.get(
                        CONF_CYCLING_STARTS_PER_HOUR,
                        DEFAULT_CYCLING_STARTS_PER_HOUR,
                    )
                ),
            )
        ] = NumberSelector(NumberSelectorConfig(min=1, max=12, step=1, mode=NumberSelectorMode.BOX))
    if keys is None or CONF_CYCLING_CRITICAL_RUN_MINUTES in keys:
        fields[
            vol.Required(
                CONF_CYCLING_CRITICAL_RUN_MINUTES,
                default=int(
                    options.get(
                        CONF_CYCLING_CRITICAL_RUN_MINUTES,
                        DEFAULT_CYCLING_CRITICAL_RUN_MINUTES,
                    )
                ),
            )
        ] = NumberSelector(NumberSelectorConfig(min=1, max=30, step=1, mode=NumberSelectorMode.BOX))
    if keys is None or CONF_CYCLING_STARTS_PER_DAY in keys:
        fields[
            vol.Required(
                CONF_CYCLING_STARTS_PER_DAY,
                default=int(
                    options.get(
                        CONF_CYCLING_STARTS_PER_DAY,
                        DEFAULT_CYCLING_STARTS_PER_DAY,
                    )
                ),
            )
        ] = NumberSelector(NumberSelectorConfig(min=0, max=100, step=5, mode=NumberSelectorMode.BOX))
    if keys is None or CONF_LEGIONELLA_TEMPERATURE in keys:
        fields[
            vol.Required(
                CONF_LEGIONELLA_TEMPERATURE,
                default=float(options.get(CONF_LEGIONELLA_TEMPERATURE, DEFAULT_LEGIONELLA_TEMPERATURE)),
            )
        ] = NumberSelector(
            NumberSelectorConfig(min=45, max=75, step=1, unit_of_measurement="°C", mode=NumberSelectorMode.BOX)
        )
    if keys is None or CONF_LEGIONELLA_HOLD_MINUTES in keys:
        fields[
            vol.Required(
                CONF_LEGIONELLA_HOLD_MINUTES,
                default=float(options.get(CONF_LEGIONELLA_HOLD_MINUTES, DEFAULT_LEGIONELLA_HOLD_MINUTES)),
            )
        ] = NumberSelector(
            NumberSelectorConfig(min=1, max=120, step=1, unit_of_measurement="min", mode=NumberSelectorMode.BOX)
        )
    if keys is None or CONF_MAINTENANCE_INTERVAL_HOURS in keys:
        fields[
            vol.Required(
                CONF_MAINTENANCE_INTERVAL_HOURS,
                default=float(options.get(CONF_MAINTENANCE_INTERVAL_HOURS, DEFAULT_MAINTENANCE_INTERVAL_HOURS)),
            )
        ] = NumberSelector(
            NumberSelectorConfig(min=0, max=50000, step=100, unit_of_measurement="h", mode=NumberSelectorMode.BOX)
        )
    if keys is None or CONF_ENABLE_CASCADE in keys:
        fields[
            vol.Required(
                CONF_ENABLE_CASCADE,
                default=options.get(CONF_ENABLE_CASCADE, DEFAULT_ENABLE_CASCADE),
                description={"advanced": True},
            )
        ] = BooleanSelector(BooleanSelectorConfig())
    if keys is None or CONF_SOLAR_THERMAL in keys:
        fields[
            vol.Required(
                CONF_SOLAR_THERMAL,
                default=options.get(CONF_SOLAR_THERMAL, DEFAULT_SOLAR_THERMAL),
                description={"advanced": True},
            )
        ] = BooleanSelector(BooleanSelectorConfig())
    if keys is None or CONF_EXTERNAL_POWER_FORWARDING in keys:
        fields[
            vol.Required(
                CONF_EXTERNAL_POWER_FORWARDING,
                default=options.get(CONF_EXTERNAL_POWER_FORWARDING, DEFAULT_EXTERNAL_POWER_FORWARDING),
            )
        ] = BooleanSelector(BooleanSelectorConfig())
    if keys is None or CONF_WEB_ENABLED in keys:
        fields[
            vol.Required(
                CONF_WEB_ENABLED,
                default=options.get(CONF_WEB_ENABLED, DEFAULT_WEB_ENABLED),
            )
        ] = BooleanSelector(BooleanSelectorConfig())
    if keys is None or CONF_WEB_TIME_PROGRAMS in keys:
        fields[
            vol.Required(
                CONF_WEB_TIME_PROGRAMS,
                default=options.get(CONF_WEB_TIME_PROGRAMS, DEFAULT_WEB_TIME_PROGRAMS),
            )
        ] = BooleanSelector(BooleanSelectorConfig())
    if keys is None or CONF_WEB_TIME_PROGRAM_CALENDARS in keys:
        fields[
            vol.Required(
                CONF_WEB_TIME_PROGRAM_CALENDARS,
                default=options.get(CONF_WEB_TIME_PROGRAM_CALENDARS, DEFAULT_WEB_TIME_PROGRAM_CALENDARS),
            )
        ] = BooleanSelector(BooleanSelectorConfig())
    if keys is None or CONF_WEB_SCAN_INTERVAL in keys:
        fields[
            vol.Required(
                CONF_WEB_SCAN_INTERVAL,
                default=int(options.get(CONF_WEB_SCAN_INTERVAL, DEFAULT_WEB_SCAN_INTERVAL)),
            )
        ] = NumberSelector(
            NumberSelectorConfig(
                min=10,
                max=1800,
                step=10,
                mode=NumberSelectorMode.SLIDER,
                unit_of_measurement="s",
            )
        )
    return fields


def _room_fields(options: dict[str, Any], keys: tuple[str, ...] | None) -> dict[Any, Any]:
    fields: dict[Any, Any] = {}
    if keys is None or CONF_ROOM_TEMP_FORWARDING in keys:
        fields[
            vol.Required(
                CONF_ROOM_TEMP_FORWARDING,
                default=options.get(CONF_ROOM_TEMP_FORWARDING, DEFAULT_ROOM_TEMP_FORWARDING),
            )
        ] = BooleanSelector(BooleanSelectorConfig())
    if keys is None or CONF_ROOM_TEMP_FORWARDING_INTERVAL in keys:
        fields[
            vol.Required(
                CONF_ROOM_TEMP_FORWARDING_INTERVAL,
                default=int(
                    options.get(
                        CONF_ROOM_TEMP_FORWARDING_INTERVAL,
                        DEFAULT_ROOM_TEMP_FORWARDING_INTERVAL,
                    )
                ),
            )
        ] = NumberSelector(
            NumberSelectorConfig(
                min=30,
                max=3600,
                step=30,
                mode=NumberSelectorMode.SLIDER,
                unit_of_measurement="s",
            )
        )
    if keys is None or CONF_ROOM_TEMP_FORWARDING_TOLERANCE in keys:
        fields[
            vol.Required(
                CONF_ROOM_TEMP_FORWARDING_TOLERANCE,
                default=float(
                    options.get(
                        CONF_ROOM_TEMP_FORWARDING_TOLERANCE,
                        DEFAULT_ROOM_TEMP_FORWARDING_TOLERANCE,
                    )
                ),
            )
        ] = NumberSelector(
            NumberSelectorConfig(
                min=0.1,
                max=2.0,
                step=0.1,
                mode=NumberSelectorMode.SLIDER,
                unit_of_measurement="°C",
            )
        )
    if keys is None or CONF_ROOM_TEMP_FORWARDING_SEASON_START_MONTH in keys:
        fields[
            vol.Optional(
                CONF_ROOM_TEMP_FORWARDING_SEASON_START_MONTH,
                **_season_field_default(options, CONF_ROOM_TEMP_FORWARDING_SEASON_START_MONTH),
            )
        ] = NumberSelector(NumberSelectorConfig(min=1, max=12, mode=NumberSelectorMode.BOX))
    if keys is None or CONF_ROOM_TEMP_FORWARDING_SEASON_START_DAY in keys:
        fields[
            vol.Optional(
                CONF_ROOM_TEMP_FORWARDING_SEASON_START_DAY,
                **_season_field_default(options, CONF_ROOM_TEMP_FORWARDING_SEASON_START_DAY),
            )
        ] = NumberSelector(NumberSelectorConfig(min=1, max=31, mode=NumberSelectorMode.BOX))
    if keys is None or CONF_ROOM_TEMP_FORWARDING_SEASON_END_MONTH in keys:
        fields[
            vol.Optional(
                CONF_ROOM_TEMP_FORWARDING_SEASON_END_MONTH,
                **_season_field_default(options, CONF_ROOM_TEMP_FORWARDING_SEASON_END_MONTH),
            )
        ] = NumberSelector(NumberSelectorConfig(min=1, max=12, mode=NumberSelectorMode.BOX))
    if keys is None or CONF_ROOM_TEMP_FORWARDING_SEASON_END_DAY in keys:
        fields[
            vol.Optional(
                CONF_ROOM_TEMP_FORWARDING_SEASON_END_DAY,
                **_season_field_default(options, CONF_ROOM_TEMP_FORWARDING_SEASON_END_DAY),
            )
        ] = NumberSelector(NumberSelectorConfig(min=1, max=31, mode=NumberSelectorMode.BOX))
    if keys is None or any(key.startswith("room_temp_forwarding_offset_") for key in keys):
        fields.update(
            {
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
            }
        )
    return fields


def _humidity_fields(options: dict[str, Any], keys: tuple[str, ...] | None) -> dict[Any, Any]:
    fields: dict[Any, Any] = {}
    if keys is None or CONF_HUMIDITY_FORWARDING in keys:
        fields[
            vol.Required(
                CONF_HUMIDITY_FORWARDING,
                default=options.get(CONF_HUMIDITY_FORWARDING, DEFAULT_HUMIDITY_FORWARDING),
            )
        ] = BooleanSelector(BooleanSelectorConfig())
    if keys is None or CONF_HUMIDITY_FORWARDING_INTERVAL in keys:
        fields[
            vol.Required(
                CONF_HUMIDITY_FORWARDING_INTERVAL,
                default=int(
                    options.get(
                        CONF_HUMIDITY_FORWARDING_INTERVAL,
                        DEFAULT_HUMIDITY_FORWARDING_INTERVAL,
                    )
                ),
            )
        ] = NumberSelector(
            NumberSelectorConfig(
                min=30,
                max=3600,
                step=30,
                mode=NumberSelectorMode.SLIDER,
                unit_of_measurement="s",
            )
        )
    if keys is None or CONF_HUMIDITY_FORWARDING_TOLERANCE in keys:
        fields[
            vol.Required(
                CONF_HUMIDITY_FORWARDING_TOLERANCE,
                default=float(
                    options.get(
                        CONF_HUMIDITY_FORWARDING_TOLERANCE,
                        DEFAULT_HUMIDITY_FORWARDING_TOLERANCE,
                    )
                ),
            )
        ] = NumberSelector(
            NumberSelectorConfig(
                min=0.5,
                max=10.0,
                step=0.5,
                mode=NumberSelectorMode.SLIDER,
                unit_of_measurement="%",
            )
        )
    return fields


def _storage_fields(options: dict[str, Any], keys: tuple[str, ...] | None) -> dict[Any, Any]:
    fields: dict[Any, Any] = {}
    if keys is None or CONF_STORAGE_TEMP_FORWARDING in keys:
        fields[
            vol.Required(
                CONF_STORAGE_TEMP_FORWARDING,
                default=options.get(CONF_STORAGE_TEMP_FORWARDING, DEFAULT_STORAGE_TEMP_FORWARDING),
            )
        ] = BooleanSelector(BooleanSelectorConfig())
    if keys is None or CONF_STORAGE_TEMP_FORWARDING_INTERVAL in keys:
        fields[
            vol.Required(
                CONF_STORAGE_TEMP_FORWARDING_INTERVAL,
                default=int(
                    options.get(
                        CONF_STORAGE_TEMP_FORWARDING_INTERVAL,
                        DEFAULT_STORAGE_TEMP_FORWARDING_INTERVAL,
                    )
                ),
            )
        ] = NumberSelector(
            NumberSelectorConfig(
                min=30,
                max=3600,
                step=30,
                mode=NumberSelectorMode.SLIDER,
                unit_of_measurement="s",
            )
        )
    if keys is None or CONF_STORAGE_TEMP_FORWARDING_TOLERANCE in keys:
        fields[
            vol.Required(
                CONF_STORAGE_TEMP_FORWARDING_TOLERANCE,
                default=float(
                    options.get(
                        CONF_STORAGE_TEMP_FORWARDING_TOLERANCE,
                        DEFAULT_STORAGE_TEMP_FORWARDING_TOLERANCE,
                    )
                ),
            )
        ] = NumberSelector(
            NumberSelectorConfig(
                min=0.1,
                max=2.0,
                step=0.1,
                mode=NumberSelectorMode.SLIDER,
                unit_of_measurement="°C",
            )
        )
    return fields


def _knx_fields(options: dict[str, Any], keys: tuple[str, ...] | None) -> dict[Any, Any]:
    fields: dict[Any, Any] = {}
    if keys is None or CONF_KNX_BRIDGE in keys:
        fields[
            vol.Required(
                CONF_KNX_BRIDGE,
                default=options.get(CONF_KNX_BRIDGE, DEFAULT_KNX_BRIDGE),
            )
        ] = BooleanSelector(BooleanSelectorConfig())
    if keys is None or CONF_KNX_SEND in keys:
        fields[
            vol.Required(
                CONF_KNX_SEND,
                default=options.get(CONF_KNX_SEND, DEFAULT_KNX_SEND),
            )
        ] = BooleanSelector(BooleanSelectorConfig())
    if keys is None or CONF_KNX_RECEIVE in keys:
        fields[
            vol.Required(
                CONF_KNX_RECEIVE,
                default=options.get(CONF_KNX_RECEIVE, DEFAULT_KNX_RECEIVE),
            )
        ] = BooleanSelector(BooleanSelectorConfig())
    if keys is None or CONF_KNX_RESPOND_TO_READ in keys:
        fields[
            vol.Required(
                CONF_KNX_RESPOND_TO_READ,
                default=options.get(CONF_KNX_RESPOND_TO_READ, DEFAULT_KNX_RESPOND_TO_READ),
            )
        ] = BooleanSelector(BooleanSelectorConfig())
    if keys is None or CONF_KNX_RESEND_INTERVAL in keys:
        fields[
            vol.Required(
                CONF_KNX_RESEND_INTERVAL,
                default=int(options.get(CONF_KNX_RESEND_INTERVAL, DEFAULT_KNX_RESEND_INTERVAL)),
            )
        ] = NumberSelector(
            NumberSelectorConfig(
                min=MIN_KNX_RESEND_INTERVAL,
                max=MAX_KNX_RESEND_INTERVAL,
                step=60,
                mode=NumberSelectorMode.BOX,
                unit_of_measurement="s",
            )
        )
    if keys is None or CONF_KNX_TOLERANCE in keys:
        fields[
            vol.Required(
                CONF_KNX_TOLERANCE,
                default=float(options.get(CONF_KNX_TOLERANCE, DEFAULT_KNX_TOLERANCE)),
            )
        ] = NumberSelector(
            NumberSelectorConfig(
                min=MIN_KNX_TOLERANCE,
                max=MAX_KNX_TOLERANCE,
                step=0.1,
                mode=NumberSelectorMode.SLIDER,
            )
        )
    return fields


def _modbus_fields(options: dict[str, Any], keys: tuple[str, ...] | None) -> dict[Any, Any]:
    fields: dict[Any, Any] = {}
    if keys is None or CONF_CONNECTION_MODE in keys:
        fields[
            vol.Required(
                CONF_CONNECTION_MODE,
                default=str(options.get(CONF_CONNECTION_MODE, DEFAULT_CONNECTION_MODE)),
            )
        ] = SelectSelector(
            SelectSelectorConfig(
                options=list(CONNECTION_MODE_OPTIONS),
                mode=SelectSelectorMode.DROPDOWN,
                translation_key="connection_mode",
            )
        )
    if keys is None or CONF_MODBUS_TIMEOUT in keys:
        fields[
            vol.Required(
                CONF_MODBUS_TIMEOUT,
                default=float(options.get(CONF_MODBUS_TIMEOUT, DEFAULT_MODBUS_TIMEOUT)),
            )
        ] = NumberSelector(
            NumberSelectorConfig(
                min=MIN_MODBUS_TIMEOUT,
                max=MAX_MODBUS_TIMEOUT,
                step=1.0,
                mode=NumberSelectorMode.SLIDER,
                unit_of_measurement="s",
            )
        )
    if keys is None or CONF_MODBUS_MAX_RETRIES in keys:
        fields[
            vol.Required(
                CONF_MODBUS_MAX_RETRIES,
                default=int(options.get(CONF_MODBUS_MAX_RETRIES, DEFAULT_MODBUS_MAX_RETRIES)),
            )
        ] = NumberSelector(
            NumberSelectorConfig(
                min=MIN_MODBUS_MAX_RETRIES,
                max=MAX_MODBUS_MAX_RETRIES,
                step=1,
                mode=NumberSelectorMode.SLIDER,
            )
        )
    if keys is None or CONF_MODBUS_MESSAGE_SPACING in keys:
        fields[
            vol.Required(
                CONF_MODBUS_MESSAGE_SPACING,
                default=float(options.get(CONF_MODBUS_MESSAGE_SPACING, DEFAULT_MODBUS_MESSAGE_SPACING)),
            )
        ] = NumberSelector(
            NumberSelectorConfig(
                min=MIN_MODBUS_MESSAGE_SPACING,
                max=MAX_MODBUS_MESSAGE_SPACING,
                step=0.01,
                mode=NumberSelectorMode.SLIDER,
                unit_of_measurement="s",
            )
        )
    if keys is None or CONF_MODBUS_CONNECT_DELAY in keys:
        fields[
            vol.Required(
                CONF_MODBUS_CONNECT_DELAY,
                default=float(options.get(CONF_MODBUS_CONNECT_DELAY, DEFAULT_MODBUS_CONNECT_DELAY)),
            )
        ] = NumberSelector(
            NumberSelectorConfig(
                min=MIN_MODBUS_CONNECT_DELAY,
                max=MAX_MODBUS_CONNECT_DELAY,
                step=0.1,
                mode=NumberSelectorMode.SLIDER,
                unit_of_measurement="s",
            )
        )
    if keys is None or CONF_POLLING_JITTER in keys:
        fields[
            vol.Required(
                CONF_POLLING_JITTER,
                default=int(options.get(CONF_POLLING_JITTER, DEFAULT_POLLING_JITTER)),
            )
        ] = NumberSelector(
            NumberSelectorConfig(
                min=MIN_POLLING_JITTER,
                max=MAX_POLLING_JITTER,
                step=1,
                mode=NumberSelectorMode.SLIDER,
                unit_of_measurement="%",
            )
        )
    if keys is None or CONF_COMMUNICATION_DIAGNOSTICS in keys:
        fields[
            vol.Required(
                CONF_COMMUNICATION_DIAGNOSTICS,
                default=options.get(
                    CONF_COMMUNICATION_DIAGNOSTICS,
                    DEFAULT_COMMUNICATION_DIAGNOSTICS,
                ),
            )
        ] = BooleanSelector(BooleanSelectorConfig())
    if keys is None or CONF_WRITE_COOLDOWN in keys:
        fields[
            vol.Required(
                CONF_WRITE_COOLDOWN,
                default=float(options.get(CONF_WRITE_COOLDOWN, DEFAULT_WRITE_COOLDOWN)),
            )
        ] = NumberSelector(
            NumberSelectorConfig(
                min=MIN_WRITE_COOLDOWN,
                max=MAX_WRITE_COOLDOWN,
                step=1.0,
                mode=NumberSelectorMode.BOX,
                unit_of_measurement="s",
            )
        )
    if keys is None or CONF_EEPROM_WRITE_INTERVAL in keys:
        fields[
            vol.Required(
                CONF_EEPROM_WRITE_INTERVAL,
                default=float(options.get(CONF_EEPROM_WRITE_INTERVAL, DEFAULT_EEPROM_WRITE_INTERVAL)),
                description={"advanced": True},
            )
        ] = NumberSelector(
            NumberSelectorConfig(
                min=MIN_EEPROM_WRITE_INTERVAL,
                max=MAX_EEPROM_WRITE_INTERVAL,
                step=5.0,
                mode=NumberSelectorMode.SLIDER,
                unit_of_measurement="s",
            )
        )
    return fields


def _build_options_schema(options: dict[str, Any], keys: tuple[str, ...] | None = None) -> vol.Schema:
    """Construct only requested selectors for short guided forms."""
    fields = _plant_fields(options, keys)
    for name, builder in (
        (_OPTIONS_FEATURES_SECTION, _features_fields),
        (_OPTIONS_ROOM_SECTION, _room_fields),
        (_OPTIONS_HUMIDITY_SECTION, _humidity_fields),
        (_OPTIONS_STORAGE_SECTION, _storage_fields),
        (_OPTIONS_KNX_SECTION, _knx_fields),
        (_OPTIONS_MODBUS_SECTION, _modbus_fields),
    ):
        nested = builder(options, keys)
        if keys is not None:
            fields.update(nested)
        elif nested:
            fields[vol.Required(name)] = section(vol.Schema(nested), {"collapsed": True})
    return vol.Schema(fields)
