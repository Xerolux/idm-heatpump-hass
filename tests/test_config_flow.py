"""Tests for IdmHeatpumpConfigFlow and IdmHeatpumpOptionsFlow."""

import json
import socket
from pathlib import Path
from types import MappingProxyType
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import voluptuous as vol

from custom_components.idm_heatpump import config_flow as flow_module
from custom_components.idm_heatpump.ai_cloud import CONF_AI_TASK_ENTITY
from custom_components.idm_heatpump.bridge_api import bridge_key_hash, bridge_target
from custom_components.idm_heatpump.config_flow import (
    _LEGACY_OPTION_KEYS,
    _OPTIONS_SECTION_KEYS,
    IdmHeatpumpConfigFlow,
    IdmHeatpumpOptionsFlow,
    _build_external_power_forwarding_schema,
    _build_humidity_forwarding_schema,
    _build_knx_bridge_schema,
    _build_modbus_failed_schema,
    _build_options_schema,
    _build_room_temp_forwarding_schema,
    _build_setup_review_schema,
    _build_storage_temp_forwarding_schema,
    _build_zones_schema,
    _flatten_options_input,
    _has_duplicate_endpoint,
    _IdmOptionsStepsMixin,
    _ModbusConnectionStatus,
    _normalize_room_forwarding_options,
    _offset_field_default,
    _parse_knx_overrides,
    _season_field_default,
    _WebSupplementConnectionFailed,
)
from custom_components.idm_heatpump.config_flow_options import (
    InvalidGroupAddressError,
    _store_advisor_room_temp_entities,
    _store_humidity_forwarding_entity,
    _store_room_temp_forwarding_entities,
    _store_storage_temp_forwarding_entities,
)
from custom_components.idm_heatpump.config_flow_schemas import _entity_field_prefill
from custom_components.idm_heatpump.const import (
    CONF_ADVISOR_DESIGN_OUTDOOR_TEMP,
    CONF_ADVISOR_PV_FORECAST_ENTITY,
    CONF_ADVISOR_RATED_POWER_KW,
    CONF_AI_ADVISOR,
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
    CONF_DYNAMIC_PRICE_ENTITY,
    CONF_ENABLE_CASCADE,
    CONF_ENERGY_CO2_FACTOR,
    CONF_ENERGY_PRICE,
    CONF_EXTERNAL_POWER_BATTERY_SIGN,
    CONF_EXTERNAL_POWER_FORWARDING,
    CONF_EXTERNAL_POWER_FORWARDING_ENTITIES,
    CONF_EXTERNAL_POWER_GRID_SIGN,
    CONF_EXTERNAL_POWER_PV_ZERO_WORKAROUND,
    CONF_FEATURE_PROFILE,
    CONF_HEALTH_MONITOR,
    CONF_HEATING_CIRCUITS,
    CONF_HIDE_UNUSED,
    CONF_HOST,
    CONF_HUMIDITY_FORWARDING,
    CONF_HUMIDITY_FORWARDING_ENTITY,
    CONF_HUMIDITY_FORWARDING_INTERVAL,
    CONF_HUMIDITY_FORWARDING_TOLERANCE,
    CONF_KNX_BASE_ADDRESS,
    CONF_KNX_BRIDGE,
    CONF_KNX_GROUPS,
    CONF_KNX_OVERRIDES,
    CONF_MODBUS_CONNECT_DELAY,
    CONF_MODBUS_MAX_RETRIES,
    CONF_MODBUS_MESSAGE_SPACING,
    CONF_MODBUS_PROXY,
    CONF_MODBUS_TIMEOUT,
    CONF_MODEL_OVERRIDE,
    CONF_NAME,
    CONF_POLLING_JITTER,
    CONF_PORT,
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
    CONF_SLAVE_ID,
    CONF_SOLAR_THERMAL,
    CONF_STORAGE_TEMP_FORWARDING,
    CONF_STORAGE_TEMP_FORWARDING_ENTITIES,
    CONF_STORAGE_TEMP_FORWARDING_INTERVAL,
    CONF_STORAGE_TEMP_FORWARDING_TOLERANCE,
    CONF_WEATHER_ENTITY,
    CONF_WEB_ENABLED,
    CONF_WEB_HOST,
    CONF_WEB_ONLY,
    CONF_WEB_PIN,
    CONF_WEB_SCAN_INTERVAL,
    CONF_WEB_TIME_PROGRAMS,
    CONF_WRITE_COOLDOWN,
    CONF_ZONE_COUNT,
    CONF_ZONE_ROOMS,
    CONNECTION_MODE_AUTO,
    CONNECTION_MODE_MODBUS_ONLY,
    CONNECTION_MODE_MODBUS_WEB,
    CONNECTION_MODE_WEB_ONLY,
    DEFAULT_ADVISOR_DESIGN_OUTDOOR_TEMP,
    DEFAULT_ADVISOR_RATED_POWER_KW,
    DEFAULT_COMMUNICATION_DIAGNOSTICS,
    DEFAULT_CONNECTION_MODE,
    DEFAULT_CYCLING_CRITICAL_RUN_MINUTES,
    DEFAULT_CYCLING_STARTS_PER_DAY,
    DEFAULT_CYCLING_STARTS_PER_HOUR,
    DEFAULT_MODBUS_CONNECT_DELAY,
    DEFAULT_MODBUS_MAX_RETRIES,
    DEFAULT_MODBUS_MESSAGE_SPACING,
    DEFAULT_MODBUS_TIMEOUT,
    DEFAULT_POLLING_JITTER,
    DEFAULT_REFERENCE_HEATER_EFFICIENCY,
    DEFAULT_REFERENCE_HEATER_FUEL,
    DEFAULT_REFERENCE_HEATER_PRICE,
    DEFAULT_WEB_ENABLED,
    DEFAULT_WEB_TIME_PROGRAMS,
    DEFAULT_WRITE_COOLDOWN,
    MODEL_OVERRIDE_AUTO,
    MODEL_OVERRIDE_NAVIGATOR_10,
    MODEL_OVERRIDE_NAVIGATOR_20,
    REFERENCE_HEATER_FUEL_NONE,
    REFERENCE_HEATER_FUELS,
)
from custom_components.idm_heatpump.web_data import IdmWebAuthenticationFailed, IdmWebSupplement

TRANSLATION_FILES = (
    Path("custom_components/idm_heatpump/strings.json"),
    Path("custom_components/idm_heatpump/translations/de.json"),
    Path("custom_components/idm_heatpump/translations/en.json"),
)


def test_options_translations_match_initial_config_flow() -> None:
    """Both entry points for the shared options schema expose every label."""
    for path in TRANSLATION_FILES:
        translations = json.loads(path.read_text(encoding="utf-8"))
        config_options = translations["config"]["step"]["options"]
        options_flow = translations["options"]["step"]["options"]

        assert options_flow == config_options
        feature_labels = options_flow["sections"]["features"]["data"]
        feature_descriptions = options_flow["sections"]["features"]["data_description"]
        assert feature_labels.keys() == feature_descriptions.keys()
        for root in ("config", "options"):
            step = translations[root]["step"]["options"]
            assert set(step.get("data_description", {})) <= set(step.get("data", {}))


def test_advanced_options_explain_operational_effects() -> None:
    """Power-user settings must state defaults, disable behavior, and safety scope."""
    for path in TRANSLATION_FILES:
        translations = json.loads(path.read_text(encoding="utf-8"))
        advanced = translations["options"]["step"]["options"]["sections"]["advanced_modbus"]
        descriptions = advanced["data_description"]

        assert "0" in descriptions["polling_jitter"]
        assert "10" in descriptions["polling_jitter"]
        assert "20" in descriptions["polling_jitter"]
        assert "Modbus" in descriptions["communication_diagnostics"]
        assert "5" in descriptions["write_cooldown"]
        assert "0" in descriptions["write_cooldown"]
        assert "600" in descriptions["write_cooldown"]
        assert "EEPROM" in descriptions["write_cooldown"]
        assert "EEPROM" in descriptions["eeprom_write_interval"]
        assert "0" in descriptions["modbus_message_spacing"]
        assert "0" in descriptions["modbus_connect_delay"]


def _make_flow():
    flow = IdmHeatpumpConfigFlow()
    flow.hass = MagicMock()
    flow.hass.config_entries.async_entries = MagicMock(return_value=[])
    flow._test_tcp_endpoint = AsyncMock(return_value=_ModbusConnectionStatus.SUCCESS)
    return flow


def _make_entry(entry_id: str, host: str, port: int = 502, slave_id: int = 1):
    entry = MagicMock()
    entry.entry_id = entry_id
    entry.data = {"host": host, "port": port, "slave_id": slave_id}
    entry.title = "IDM"
    return entry


def _marker_defaults(schema) -> dict:
    """Map key name -> default for the markers of one voluptuous schema.

    Real voluptuous names the key ``Marker.schema`` and stores the default as a
    callable (or ``vol.UNDEFINED`` when there is none); the local stub used in a
    checkout without Home Assistant keeps them as ``.key`` and a plain value.
    Reading both keeps these assertions meaningful under either.
    """
    defaults = {}
    for marker in schema.schema:
        name = getattr(marker, "schema", None)
        if not isinstance(name, str):
            name = getattr(marker, "key", marker)
        default = getattr(marker, "default", None)
        if callable(default):
            default = default()
        defaults[name] = default
    return defaults


class TestBuildOptionsSchema:
    def test_blank_feature_inputs_are_optional_and_selected_values_are_retained(self):
        for options in (
            {},
            {
                CONF_DYNAMIC_PRICE_ENTITY: "sensor.tariff",
                CONF_WEATHER_ENTITY: "weather.home",
                CONF_COMFORT_WINDOWS: "a,06:00,09:00,21",
            },
        ):
            schema = _build_options_schema(options)
            feature_schema = schema.schema["features"]
            markers = {marker.schema: marker for marker in feature_schema.schema}
            for key in (CONF_DYNAMIC_PRICE_ENTITY, CONF_WEATHER_ENTITY, CONF_COMFORT_WINDOWS):
                assert isinstance(markers[key], vol.Optional)
                if key in options and key == CONF_COMFORT_WINDOWS:
                    # Free text is restored as a default; clearing submits "".
                    assert markers[key].default() == options[key]
                elif key in options:
                    # An entity picker shows the stored selection as a suggestion only.
                    assert markers[key].default is vol.UNDEFINED
                    assert markers[key].description["suggested_value"] == options[key]
                else:
                    assert markers[key].default is vol.UNDEFINED

    def test_returns_schema(self):
        schema = _build_options_schema({})
        assert schema is not None

    def test_with_existing_options(self):
        opts = {CONF_SCAN_INTERVAL: 30, CONF_HIDE_UNUSED: False}
        schema = _build_options_schema(opts)
        assert schema is not None

    def test_circuit_a_always_first(self):
        opts = {CONF_HEATING_CIRCUITS: ["b", "c"]}
        # Should add "a" at front if missing
        schema = _build_options_schema(opts)
        assert schema is not None

    def test_circuit_a_present_keeps_position(self):
        opts = {CONF_HEATING_CIRCUITS: ["a", "b"]}
        schema = _build_options_schema(opts)
        assert schema is not None

    def test_web_supplement_enabled_by_default(self):
        schema = _build_options_schema({})
        defaults = _marker_defaults(schema.schema["features"])

        assert DEFAULT_WEB_ENABLED is True
        assert defaults[CONF_WEB_ENABLED] is True

    def test_web_time_programs_off_by_default(self):
        schema = _build_options_schema({})
        defaults = _marker_defaults(schema.schema["features"])

        assert DEFAULT_WEB_TIME_PROGRAMS is False
        assert defaults[CONF_WEB_TIME_PROGRAMS] is False
        assert flow_module._default_options()[CONF_WEB_TIME_PROGRAMS] is False

    def test_web_time_program_calendars_off_by_default_and_separate(self):
        """The calendars are their own switch: they never appear in the
        Home Assistant calendar panel unless they were asked for."""
        from custom_components.idm_heatpump.const import CONF_WEB_TIME_PROGRAM_CALENDARS as CALENDARS_KEY
        from custom_components.idm_heatpump.const import DEFAULT_WEB_TIME_PROGRAM_CALENDARS as CALENDARS_DEFAULT

        schema = _build_options_schema({})
        defaults = _marker_defaults(schema.schema["features"])

        assert CALENDARS_DEFAULT is False
        assert defaults[CALENDARS_KEY] is False
        assert flow_module._default_options()[CALENDARS_KEY] is False
        # The guided web page offers both switches at every level.
        standard = flow_module._guided_detail_keys("web", "standard")
        assert CONF_WEB_TIME_PROGRAMS in standard
        assert CALENDARS_KEY in standard

    async def test_web_time_programs_survive_a_submit_with_calendars(self):
        flow = _make_flow()
        flow._data = {"name": "IDM Test", "host": "192.168.1.100"}
        result = await flow.async_step_options(
            {
                CONF_SCAN_INTERVAL: 10,
                CONF_HIDE_UNUSED: True,
                CONF_HEATING_CIRCUITS: ["a"],
                CONF_ZONE_COUNT: 0,
                "features": {
                    CONF_WEB_ENABLED: True,
                    CONF_WEB_TIME_PROGRAMS: True,
                    "web_time_program_calendars": True,
                },
            }
        )
        assert result["type"] == "create_entry"
        assert flow._options[CONF_WEB_TIME_PROGRAMS] is True
        assert flow._options["web_time_program_calendars"] is True

    def test_guided_web_feature_offers_the_time_program_toggle(self):
        standard = flow_module._guided_detail_keys("web", "standard")
        assert CONF_WEB_ENABLED not in standard
        assert CONF_WEB_TIME_PROGRAMS in standard
        assert CONF_WEB_SCAN_INTERVAL not in standard

    def test_sectioned_input_is_flattened_for_storage(self):
        submitted = {
            CONF_SCAN_INTERVAL: 15,
            "features": {CONF_WEB_ENABLED: True},
            "advanced_modbus": {CONF_MODBUS_TIMEOUT: 8.0},
        }

        assert _flatten_options_input(submitted) == {
            CONF_SCAN_INTERVAL: 15,
            CONF_WEB_ENABLED: True,
            CONF_MODBUS_TIMEOUT: 8.0,
        }

    def test_cycling_options_exposed_with_defaults(self):
        schema = _build_options_schema({})
        defaults = _marker_defaults(schema.schema["features"])

        assert CONF_CYCLING_STARTS_PER_HOUR in defaults
        assert defaults[CONF_CYCLING_STARTS_PER_HOUR] == DEFAULT_CYCLING_STARTS_PER_HOUR == 3
        assert defaults[CONF_CYCLING_CRITICAL_RUN_MINUTES] == DEFAULT_CYCLING_CRITICAL_RUN_MINUTES == 6
        assert defaults[CONF_CYCLING_STARTS_PER_DAY] == DEFAULT_CYCLING_STARTS_PER_DAY == 0
        # A stored non-default value survives the rebuild.
        stored = _marker_defaults(_build_options_schema({CONF_CYCLING_STARTS_PER_DAY: 20}).schema["features"])
        assert stored[CONF_CYCLING_STARTS_PER_DAY] == 20

    def test_cycling_selectors_carry_the_bounds_that_reject_out_of_range_input(self):
        """A real HA rejects 0 and 13 starts per hour and 0 critical minutes.

        The unit-test stubs replace the selectors with mocks, so the test
        records the NumberSelectorConfig arguments instead: the BOX bounds
        below are what makes Home Assistant reject those submissions. The
        cycling fields follow the short-cycle slider (min 5, max 60) in the
        features section, which anchors their recorded configurations.
        """
        recorded: list[dict[str, Any]] = []
        from custom_components.idm_heatpump import config_flow_schemas

        original_config = config_flow_schemas.NumberSelectorConfig

        def _recording_config(**kwargs):
            recorded.append(kwargs)
            return original_config(**kwargs)

        with patch.object(config_flow_schemas, "NumberSelectorConfig", _recording_config):
            _build_options_schema({})

        bounds = [kwargs for kwargs in recorded if "min" in kwargs and "max" in kwargs]
        anchor = next(i for i, kwargs in enumerate(bounds) if kwargs["min"] == 5 and kwargs["max"] == 60)
        starts_per_hour, critical_run, starts_per_day = bounds[anchor + 1 : anchor + 4]

        assert starts_per_hour["min"] == 1
        assert starts_per_hour["max"] == 12
        assert starts_per_hour["step"] == 1
        assert critical_run["min"] == 1
        assert critical_run["max"] == 30
        assert critical_run["step"] == 1
        assert starts_per_day["min"] == 0
        assert starts_per_day["max"] == 100
        assert starts_per_day["step"] == 5


class TestWriteProtectionOption:
    """The plant write protection ships off by default and toggles in the UI."""

    def test_default_is_off_and_present_in_the_defaults(self):
        from custom_components.idm_heatpump.const import CONF_WRITE_PROTECTION, DEFAULT_WRITE_PROTECTION

        assert DEFAULT_WRITE_PROTECTION is False
        assert flow_module._default_options()[CONF_WRITE_PROTECTION] is False

    def test_schema_field_is_a_required_boolean_next_to_hide_unused(self):
        from custom_components.idm_heatpump.const import CONF_WRITE_PROTECTION

        schema = _build_options_schema({})
        keys = [getattr(marker, "schema", marker) for marker in schema.schema]
        assert keys.index(CONF_WRITE_PROTECTION) == keys.index(CONF_HIDE_UNUSED) + 1
        marker = next(m for m in schema.schema if getattr(m, "schema", None) == CONF_WRITE_PROTECTION)
        assert isinstance(marker, vol.Required)
        # The field is a boolean toggle (the selector is asserted end-to-end by
        # the real-HA smoke leg; the stubbed suite cannot isinstance selectors).
        assert schema.schema[marker] is not None
        default = marker.default
        assert (default() if callable(default) else default) is False

    def test_schema_keeps_a_saved_true_default(self):
        from custom_components.idm_heatpump.const import CONF_WRITE_PROTECTION

        schema = _build_options_schema({CONF_WRITE_PROTECTION: True})
        marker = next(m for m in schema.schema if getattr(m, "schema", None) == CONF_WRITE_PROTECTION)
        default = marker.default
        assert (default() if callable(default) else default) is True

    def test_guided_plant_advanced_keys_include_write_protection(self):
        from custom_components.idm_heatpump.const import CONF_WRITE_PROTECTION

        assert CONF_WRITE_PROTECTION in flow_module._guided_detail_keys("plant", "standard")
        assert flow_module._GUIDED_FEATURES["plant"][2] == (CONF_SCAN_INTERVAL, CONF_HIDE_UNUSED)


class TestForwardingEntityFieldDefaults:
    """Entity fields carry no default — unset or configured.

    voluptuous validates a field's default even when the client omits the
    field, and Home Assistant's EntitySelector rejects "" as an entity ID.
    A ``default=""`` therefore makes any forwarding form with a left-blank
    field unsubmittable on a real Home Assistant instance — the stubbed test
    suite never runs that validation, so the schema shape is asserted here.

    A configured field offers its value as a suggestion instead: the picker
    shows it, but a selection the user clears stays cleared (#489).
    """

    def test_entity_field_prefill_helper(self):
        assert _entity_field_prefill("") == {}
        assert _entity_field_prefill("  ") == {}
        assert _entity_field_prefill("sensor.x") == {"description": {"suggested_value": "sensor.x"}}
        assert _entity_field_prefill(" sensor.x ") == {"description": {"suggested_value": "sensor.x"}}

    def test_room_temp_schema_has_no_default_for_unset_circuits(self):
        schema = _build_room_temp_forwarding_schema({CONF_HEATING_CIRCUITS: ["a", "d"]})
        markers = {marker.schema: marker for marker in schema.schema}
        assert markers["room_temp_forwarding_a"].default is vol.UNDEFINED
        assert markers["room_temp_forwarding_d"].default is vol.UNDEFINED

    def test_room_temp_schema_suggests_the_configured_circuit(self):
        schema = _build_room_temp_forwarding_schema(
            {
                CONF_HEATING_CIRCUITS: ["a", "d"],
                CONF_ROOM_TEMP_FORWARDING_ENTITIES: {"d": "sensor.hall"},
            }
        )
        markers = {marker.schema: marker for marker in schema.schema}
        assert markers["room_temp_forwarding_a"].default is vol.UNDEFINED
        assert markers["room_temp_forwarding_a"].description is None
        assert markers["room_temp_forwarding_d"].default is vol.UNDEFINED
        # The legacy single-entity storage shape preselects as a one-entry list.
        assert markers["room_temp_forwarding_d"].description["suggested_value"] == ["sensor.hall"]

    def test_room_temp_schema_preselects_multi_source_list(self):
        schema = _build_room_temp_forwarding_schema(
            {
                CONF_HEATING_CIRCUITS: ["a"],
                CONF_ROOM_TEMP_FORWARDING_ENTITIES: {"a": ["sensor.one", "sensor.two"]},
            }
        )
        markers = {marker.schema: marker for marker in schema.schema}
        assert markers["room_temp_forwarding_a"].description["suggested_value"] == ["sensor.one", "sensor.two"]

    def test_clearing_a_circuit_source_removes_it_from_the_mapping(self):
        """An emptied multi-entity picker is omitted, and the omission clears the circuit."""
        options = {
            CONF_HEATING_CIRCUITS: ["a", "d"],
            CONF_ROOM_TEMP_FORWARDING_ENTITIES: {"a": ["sensor.one", "sensor.two"], "d": "sensor.hall"},
        }
        schema = _build_room_temp_forwarding_schema(options)
        # The frontend omits an emptied picker, and validation adds nothing back.
        cleared = schema({})
        assert not any(name.startswith("room_temp_forwarding_") for name in cleared)
        # The circuit the user left in place comes back as submitted.
        _store_room_temp_forwarding_entities(options, {**cleared, "room_temp_forwarding_d": "sensor.hall"})
        assert options[CONF_ROOM_TEMP_FORWARDING_ENTITIES] == {"d": ["sensor.hall"]}

    def test_season_field_default_omits_the_unset_zero(self):
        assert _season_field_default({}, CONF_ROOM_TEMP_FORWARDING_SEASON_START_MONTH) == {}
        assert _season_field_default(
            {CONF_ROOM_TEMP_FORWARDING_SEASON_START_MONTH: 10},
            CONF_ROOM_TEMP_FORWARDING_SEASON_START_MONTH,
        ) == {"default": 10}
        assert _season_field_default(
            {CONF_ROOM_TEMP_FORWARDING_SEASON_START_MONTH: "11"},
            CONF_ROOM_TEMP_FORWARDING_SEASON_START_MONTH,
        ) == {"default": 11}
        # Non-numeric junk must not crash the schema build.
        assert (
            _season_field_default(
                {CONF_ROOM_TEMP_FORWARDING_SEASON_START_MONTH: "soon"},
                CONF_ROOM_TEMP_FORWARDING_SEASON_START_MONTH,
            )
            == {}
        )

    def test_offset_field_default_omits_the_neutral_zero(self):
        assert _offset_field_default({}, "a") == {}
        assert _offset_field_default({CONF_ROOM_TEMP_FORWARDING_OFFSETS: {"a": 1.5}}, "a") == {"default": 1.5}
        assert _offset_field_default({CONF_ROOM_TEMP_FORWARDING_OFFSETS: {"a": 0.0}}, "a") == {}
        # A non-mapping stored option or junk values degrade to no default.
        assert _offset_field_default({CONF_ROOM_TEMP_FORWARDING_OFFSETS: "junk"}, "a") == {}
        assert _offset_field_default({CONF_ROOM_TEMP_FORWARDING_OFFSETS: {"a": "junk"}}, "a") == {}

    def test_options_schema_contains_season_and_offset_fields(self):
        schema = _build_options_schema({CONF_HEATING_CIRCUITS: ["a", "b"]})
        text = repr(schema.schema)
        assert CONF_ROOM_TEMP_FORWARDING_SEASON_START_MONTH in text
        assert CONF_ROOM_TEMP_FORWARDING_SEASON_END_DAY in text
        assert "room_temp_forwarding_offset_a" in text
        assert "room_temp_forwarding_offset_b" in text
        assert "room_temp_forwarding_offset_c" not in text

    def test_normalize_room_forwarding_options_composes_the_offset_dict(self):
        submitted = {
            CONF_HEATING_CIRCUITS: ["a", "b"],
            "room_temp_forwarding_offset_a": 1.5,
            "room_temp_forwarding_offset_b": 0.0,
            "room_temp_forwarding_offset_g": 9.9,
            CONF_ROOM_TEMP_FORWARDING_SEASON_START_MONTH: 10,
            CONF_ROOM_TEMP_FORWARDING_SEASON_START_DAY: 1,
            CONF_ROOM_TEMP_FORWARDING_SEASON_END_MONTH: 4,
            CONF_ROOM_TEMP_FORWARDING_SEASON_END_DAY: 30,
        }
        _normalize_room_forwarding_options(submitted)
        assert submitted[CONF_ROOM_TEMP_FORWARDING_OFFSETS] == {"a": 1.5}
        assert "room_temp_forwarding_offset_a" not in submitted
        assert submitted[CONF_ROOM_TEMP_FORWARDING_SEASON_START_MONTH] == 10

    def test_normalize_room_forwarding_options_defaults_a_cleared_season_to_zero(self):
        submitted = {CONF_HEATING_CIRCUITS: ["a"]}
        _normalize_room_forwarding_options(submitted)
        assert submitted[CONF_ROOM_TEMP_FORWARDING_SEASON_START_MONTH] == 0
        assert submitted[CONF_ROOM_TEMP_FORWARDING_SEASON_START_DAY] == 0
        assert submitted[CONF_ROOM_TEMP_FORWARDING_SEASON_END_MONTH] == 0
        assert submitted[CONF_ROOM_TEMP_FORWARDING_SEASON_END_DAY] == 0

    def test_normalize_room_forwarding_options_completes_half_filled_borders(self):
        for month_key, day_key in (
            (CONF_ROOM_TEMP_FORWARDING_SEASON_START_MONTH, CONF_ROOM_TEMP_FORWARDING_SEASON_START_DAY),
            (CONF_ROOM_TEMP_FORWARDING_SEASON_END_MONTH, CONF_ROOM_TEMP_FORWARDING_SEASON_END_DAY),
        ):
            # Month without day completes to the first of the month.
            submitted = {CONF_HEATING_CIRCUITS: ["a"], month_key: 10}
            _normalize_room_forwarding_options(submitted)
            assert submitted[month_key] == 10
            assert submitted[day_key] == 1
            # Day without month completes to January.
            submitted = {CONF_HEATING_CIRCUITS: ["a"], day_key: 15}
            _normalize_room_forwarding_options(submitted)
            assert submitted[month_key] == 1
            assert submitted[day_key] == 15

    def test_normalize_room_forwarding_options_skips_unparsable_offsets(self):
        submitted = {CONF_HEATING_CIRCUITS: ["a"], "room_temp_forwarding_offset_a": "warm"}
        _normalize_room_forwarding_options(submitted)
        assert submitted[CONF_ROOM_TEMP_FORWARDING_OFFSETS] == {}

    async def test_options_submit_stores_season_window_and_offsets(self):
        flow = _make_flow()
        flow._data = {"name": "IDM Test", "host": "192.168.1.100"}
        result = await flow.async_step_options(
            {
                CONF_SCAN_INTERVAL: 10,
                CONF_HIDE_UNUSED: True,
                CONF_HEATING_CIRCUITS: ["a"],
                CONF_ZONE_COUNT: 0,
                CONF_WEB_ENABLED: True,
                CONF_WEB_SCAN_INTERVAL: 30,
                CONF_ROOM_TEMP_FORWARDING: True,
                CONF_ROOM_TEMP_FORWARDING_INTERVAL: 300,
                CONF_ROOM_TEMP_FORWARDING_TOLERANCE: 0.2,
                CONF_ROOM_TEMP_FORWARDING_SEASON_START_MONTH: 10,
                CONF_ROOM_TEMP_FORWARDING_SEASON_START_DAY: 1,
                CONF_ROOM_TEMP_FORWARDING_SEASON_END_MONTH: 4,
                CONF_ROOM_TEMP_FORWARDING_SEASON_END_DAY: 30,
                "room_temp_forwarding_offset_a": -1.5,
            }
        )
        assert result["type"] == "form"
        assert result["step_id"] == "room_temp_forwarding"
        stored = flow._options
        assert stored[CONF_ROOM_TEMP_FORWARDING_SEASON_START_MONTH] == 10
        assert stored[CONF_ROOM_TEMP_FORWARDING_SEASON_START_DAY] == 1
        assert stored[CONF_ROOM_TEMP_FORWARDING_SEASON_END_MONTH] == 4
        assert stored[CONF_ROOM_TEMP_FORWARDING_SEASON_END_DAY] == 30
        assert stored[CONF_ROOM_TEMP_FORWARDING_OFFSETS] == {"a": -1.5}
        assert "room_temp_forwarding_offset_a" not in stored

    async def test_options_submit_completes_a_half_filled_season_start(self):
        flow = _make_flow()
        flow._data = {"name": "IDM Test", "host": "192.168.1.100"}
        result = await flow.async_step_options(
            {
                CONF_SCAN_INTERVAL: 10,
                CONF_HIDE_UNUSED: True,
                CONF_HEATING_CIRCUITS: ["a"],
                CONF_ZONE_COUNT: 0,
                CONF_WEB_ENABLED: True,
                CONF_WEB_SCAN_INTERVAL: 30,
                CONF_ROOM_TEMP_FORWARDING: True,
                CONF_ROOM_TEMP_FORWARDING_INTERVAL: 300,
                CONF_ROOM_TEMP_FORWARDING_TOLERANCE: 0.2,
                CONF_ROOM_TEMP_FORWARDING_SEASON_START_MONTH: 10,
            }
        )
        # A month without a day completes to the first of the month instead
        # of bouncing the form back.
        assert result["type"] == "form"
        assert result["step_id"] == "room_temp_forwarding"
        assert flow._options[CONF_ROOM_TEMP_FORWARDING_SEASON_START_MONTH] == 10
        assert flow._options[CONF_ROOM_TEMP_FORWARDING_SEASON_START_DAY] == 1

    async def test_options_submit_clears_a_previously_stored_season(self):
        flow = _make_flow()
        flow._data = {"name": "IDM Test", "host": "192.168.1.100"}
        flow._options = {
            CONF_ROOM_TEMP_FORWARDING_SEASON_START_MONTH: 10,
            CONF_ROOM_TEMP_FORWARDING_SEASON_START_DAY: 1,
            CONF_ROOM_TEMP_FORWARDING_SEASON_END_MONTH: 4,
            CONF_ROOM_TEMP_FORWARDING_SEASON_END_DAY: 30,
            CONF_ROOM_TEMP_FORWARDING_OFFSETS: {"a": 2.0},
        }
        result = await flow.async_step_options(
            {
                CONF_SCAN_INTERVAL: 10,
                CONF_HIDE_UNUSED: True,
                CONF_HEATING_CIRCUITS: ["a"],
                CONF_ZONE_COUNT: 0,
                CONF_WEB_ENABLED: True,
                CONF_WEB_SCAN_INTERVAL: 30,
                CONF_ROOM_TEMP_FORWARDING: True,
                CONF_ROOM_TEMP_FORWARDING_INTERVAL: 300,
                CONF_ROOM_TEMP_FORWARDING_TOLERANCE: 0.2,
            }
        )
        assert result["type"] == "form"
        assert result["step_id"] == "room_temp_forwarding"
        assert flow._options[CONF_ROOM_TEMP_FORWARDING_SEASON_START_MONTH] == 0
        assert flow._options[CONF_ROOM_TEMP_FORWARDING_SEASON_END_DAY] == 0
        # An offset left at its default on resubmit clears the stored value.
        assert flow._options[CONF_ROOM_TEMP_FORWARDING_OFFSETS] == {}

    def test_humidity_schema_has_no_default_when_unset(self):
        markers = {m.schema: m for m in _build_humidity_forwarding_schema({}).schema}
        assert markers[CONF_HUMIDITY_FORWARDING_ENTITY].default is vol.UNDEFINED

        configured = _build_humidity_forwarding_schema({CONF_HUMIDITY_FORWARDING_ENTITY: "sensor.hum"})
        markers = {m.schema: m for m in configured.schema}
        # A configured source is suggested so it can be cleared, never restored as a default.
        marker = markers[CONF_HUMIDITY_FORWARDING_ENTITY]
        assert marker.default is vol.UNDEFINED
        assert marker.description["suggested_value"] == "sensor.hum"

    def test_storage_schema_has_no_default_for_unset_keys(self):
        markers = {m.schema: m for m in _build_storage_temp_forwarding_schema({}).schema}
        for key in ("heat_storage", "cold_storage", "dhw_bottom", "dhw_top"):
            assert markers[f"storage_temp_forwarding_{key}"].default is vol.UNDEFINED

    def test_external_power_schema_has_no_default_for_unset_keys(self):
        markers = {m.schema: m for m in _build_external_power_forwarding_schema({}).schema}
        for key in (
            "pv_surplus",
            "pv_production",
            "house_consumption",
            "battery_discharge",
            "battery_soc",
            "electric_heater_power",
            "grid_power",
        ):
            marker = markers[f"external_power_forwarding_{key}"]
            assert marker.default is vol.UNDEFINED
            # Nor a suggestion: an empty one is sent back as "" inside the
            # power section, where the entity selector rejects it.
            assert marker.description is None

    def test_no_built_form_offers_an_empty_suggestion(self):
        """The frontend starts a field from an empty suggestion with "" and sends that back inside a section."""
        from custom_components.idm_heatpump.config_flow_options import (
            _AREAS,
            _area_schema,
            _build_advisor_room_sources_schema,
            _build_humidity_forwarding_schema,
            _build_knx_bridge_schema,
            _build_storage_temp_forwarding_schema,
            _optimizer_schema,
        )

        options = {CONF_HEATING_CIRCUITS: ["a", "d"], CONF_ZONE_COUNT: 2}
        schemas = [_area_schema(area, options) for area in _AREAS]
        schemas += [
            _build_options_schema({}),
            _build_options_schema({CONF_DYNAMIC_PRICE_ENTITY: "sensor.tariff"}),
            _build_advisor_room_sources_schema({CONF_HEATING_CIRCUITS: ["a"]}),
            _build_humidity_forwarding_schema({}),
            _build_room_temp_forwarding_schema({CONF_HEATING_CIRCUITS: ["a"]}),
            _build_storage_temp_forwarding_schema({}),
            _build_external_power_forwarding_schema({}),
            _build_knx_bridge_schema({}),
            _optimizer_schema({}),
        ]

        def markers(schema):
            for marker, validator in schema.schema.items():
                yield marker
                # A section wraps its inner schema; the stub maps it to that schema.
                if isinstance(validator, vol.Schema):
                    yield from markers(validator)

        offered = {
            str(marker.schema)
            for schema in schemas
            for marker in markers(schema)
            if (getattr(marker, "description", None) or {}).get("suggested_value") == ""
        }
        assert offered == set()


class TestBuildZonesSchema:
    def test_empty_zones(self):
        schema = _build_zones_schema({}, 0)
        assert schema is not None

    def test_one_zone(self):
        schema = _build_zones_schema({}, 1)
        assert schema is not None

    def test_uses_existing_room_counts(self):
        opts = {CONF_ZONE_ROOMS: {0: 3, 1: 4}}
        schema = _build_zones_schema(opts, 2)
        assert schema is not None


class TestConfigFlowInit:
    def test_initial_state(self):
        flow = _make_flow()
        assert flow._data == {}
        assert flow._options == {}

    def test_version(self):
        assert IdmHeatpumpConfigFlow.VERSION == 1
        assert IdmHeatpumpConfigFlow.MINOR_VERSION == 3

    def test_duplicate_detection_matches_host_port_and_slave_id(self):
        """The same endpoint is a duplicate; a different one is a second unit.

        Matching on the host alone made a second Navigator behind one Modbus
        TCP gateway impossible to add, although it differs by port or unit ID.
        """
        hass = MagicMock()
        hass.config_entries.async_entries = MagicMock(
            return_value=[_make_entry("entry-1", "192.168.1.100", port=502, slave_id=1)]
        )

        assert _has_duplicate_endpoint(hass, " 192.168.1.100 ", 502, 1, None)
        assert _has_duplicate_endpoint(hass, "192.168.1.100", 502, 1, "other-entry")
        assert not _has_duplicate_endpoint(hass, "192.168.1.100", 502, 1, "entry-1")
        hass.config_entries.async_entries.assert_called_with("idm_heatpump")

    def test_a_second_unit_behind_one_gateway_is_not_a_duplicate(self):
        hass = MagicMock()
        hass.config_entries.async_entries = MagicMock(
            return_value=[_make_entry("entry-1", "192.168.1.100", port=502, slave_id=1)]
        )

        assert not _has_duplicate_endpoint(hass, "192.168.1.100", 503, 1, None), "a different port is a second unit"
        assert not _has_duplicate_endpoint(hass, "192.168.1.100", 502, 2, None), "a different unit ID is a second unit"

    def test_duplicate_check_skips_an_entry_with_unusable_connection_data(self):
        hass = MagicMock()
        broken = _make_entry("broken", "192.168.1.100")
        broken.data = {"host": "192.168.1.100", "port": "not-a-port", "slave_id": 1}
        hass.config_entries.async_entries = MagicMock(return_value=[broken])

        assert _has_duplicate_endpoint(hass, "192.168.1.100", 502, 1, None) is False


class TestAsyncStepUser:
    async def test_first_step_shows_manual_or_scan_menu(self):
        flow = _make_flow()
        result = await flow.async_step_user(None)
        assert result["type"] == "menu"
        assert result["step_id"] == "user"
        assert set(result["menu_options"]) == {"manual", "scan"}

    async def test_shows_form_without_input(self):
        flow = _make_flow()
        result = await flow.async_step_manual(None)
        assert result["type"] == "form"
        assert result["step_id"] == "manual"

    async def test_empty_name_shows_error(self):
        flow = _make_flow()
        result = await flow.async_step_manual(
            {
                "name": "",
                "host": "192.168.1.100",
                "port": 502,
            }
        )
        assert result["type"] == "form"
        assert "name" in result["errors"]

    async def test_empty_host_shows_error(self):
        flow = _make_flow()
        result = await flow.async_step_manual(
            {
                "name": "IDM",
                "host": "",
                "port": 502,
            }
        )
        assert result["type"] == "form"
        assert "host" in result["errors"]

    async def test_default_web_setup_requires_pin_or_explicit_opt_out(self):
        flow = _make_flow()
        with patch.object(flow, "_test_connection", return_value=True) as test_connection:
            result = await flow.async_step_manual(
                {
                    "name": "IDM",
                    "host": "192.168.1.100",
                    "port": 502,
                    "setup_web_access": True,
                    CONF_WEB_PIN: "",
                }
            )

        assert result["errors"] == {CONF_WEB_PIN: "web_pin_required_or_disable"}
        test_connection.assert_not_awaited()

    async def test_explicit_modbus_only_setup_skips_web_detection(self):
        flow = _make_flow()
        with (
            patch.object(flow, "_test_connection", return_value=True),
            patch.object(flow, "_async_detect_web_supplement", return_value={}) as detect_web,
        ):
            result = await flow.async_step_manual(
                {
                    "name": "IDM",
                    "host": "192.168.1.100",
                    "port": 502,
                    "setup_web_access": False,
                    CONF_WEB_PIN: "ignored",
                    CONF_MODBUS_PROXY: True,
                    CONF_WEB_HOST: "ignored.local",
                }
            )

        assert result["step_id"] == "setup_review"
        detect_web.assert_awaited_once_with("192.168.1.100", "", model_hint=None, required=False)
        assert flow._data[CONF_WEB_PIN] == ""
        assert flow._data[CONF_MODBUS_PROXY] is False
        assert flow._data[CONF_WEB_HOST] == ""

    async def test_connection_failure_shows_error(self):
        flow = _make_flow()
        with patch.object(flow, "_test_connection", return_value=False):
            result = await flow.async_step_manual(
                {
                    "name": "IDM",
                    "host": "192.168.1.100",
                    "port": 502,
                    "slave_id": 1,
                }
            )
        assert result["type"] == "form"
        assert result["errors"].get("base") == "cannot_connect"

    async def test_unreachable_endpoint_shows_specific_error(self):
        flow = _make_flow()
        with patch.object(flow, "_test_connection", return_value=_ModbusConnectionStatus.UNREACHABLE):
            result = await flow.async_step_manual(
                {
                    "name": "IDM",
                    "host": "192.168.1.100",
                    "port": 502,
                    "slave_id": 1,
                }
            )

        assert result["errors"]["base"] == "modbus_unreachable"

    async def test_connected_endpoint_without_register_data_shows_specific_error(self):
        flow = _make_flow()
        with patch.object(flow, "_test_connection", return_value=_ModbusConnectionStatus.NO_RESPONSE):
            result = await flow.async_step_manual(
                {
                    "name": "IDM",
                    "host": "192.168.1.100",
                    "port": 502,
                    "slave_id": 1,
                }
            )

        assert result["errors"]["base"] == "modbus_no_response"

    async def test_failed_proxy_connection_requires_original_web_host_for_fallback(self):
        flow = _make_flow()
        with patch.object(flow, "_test_connection", return_value=_ModbusConnectionStatus.UNREACHABLE):
            result = await flow.async_step_manual(
                {
                    "name": "IDM",
                    "host": "modbus-proxy.local",
                    "port": 502,
                    "slave_id": 1,
                    CONF_WEB_PIN: "1234",
                    CONF_MODBUS_PROXY: True,
                    CONF_WEB_HOST: "",
                }
            )

        assert result["step_id"] == "manual"
        assert result["errors"][CONF_WEB_HOST] == "web_host_required"

    async def test_the_same_endpoint_is_rejected_as_already_configured(self):
        flow = _make_flow()
        flow.hass.config_entries.async_entries.return_value = [
            _make_entry("entry-1", "192.168.1.100", port=502, slave_id=1)
        ]

        with patch.object(flow, "_test_connection", return_value=True) as test_connection:
            result = await flow.async_step_manual(
                {
                    "name": "IDM Duplicate",
                    "host": "192.168.1.100",
                    "port": 502,
                    "slave_id": 1,
                }
            )

        assert result["type"] == "form"
        assert result["errors"]["host"] == "already_configured"
        test_connection.assert_not_awaited()

    async def test_a_second_unit_on_the_same_host_is_accepted(self):
        """Two Navigator units behind one Modbus gateway must both be addable.

        They share a host and differ only in the TCP port or the unit ID, so a
        host-only duplicate check refused the second one outright.
        """
        flow = _make_flow()
        flow.hass.config_entries.async_entries.return_value = [
            _make_entry("entry-1", "192.168.1.100", port=502, slave_id=1)
        ]

        with patch.object(flow, "_test_connection", return_value=True):
            result = await flow.async_step_manual(
                {
                    "name": "IDM Second Unit",
                    "host": "192.168.1.100",
                    "port": 1502,
                    "slave_id": 2,
                }
            )

        assert result["step_id"] == "setup_review"

    async def test_successful_connection_goes_to_setup_review(self):
        flow = _make_flow()
        with (
            patch.object(flow, "_test_connection", return_value=True),
        ):
            result = await flow.async_step_manual(
                {
                    "name": "IDM Test",
                    "host": "192.168.1.100",
                    "port": 502,
                    "slave_id": 1,
                }
            )
        assert result["step_id"] == "setup_review"

    async def test_successful_connection_stores_detected_web_metadata(self):
        flow = _make_flow()
        detected = {
            CONF_DETECTED_NAVIGATOR_VERSION: "Navigator 10",
            CONF_DETECTED_SOFTWARE_VERSION: "NAV10_20.23",
        }
        with (
            patch.object(flow, "_test_connection", return_value=True),
            patch.object(flow, "_async_detect_web_supplement", return_value=detected),
        ):
            result = await flow.async_step_manual(
                {
                    "name": "IDM Test",
                    "host": "192.168.1.100",
                    "port": 502,
                    "slave_id": 1,
                    CONF_WEB_PIN: " 1234 ",
                }
            )

        assert result["step_id"] == "setup_review"
        assert flow._data[CONF_WEB_PIN] == "1234"
        assert flow._data[CONF_DETECTED_NAVIGATOR_VERSION] == "Navigator 10"
        assert flow._data[CONF_DETECTED_SOFTWARE_VERSION] == "NAV10_20.23"

    async def test_web_detection_stores_successful_factory_variant(self):
        flow = _make_flow()
        supplement = IdmWebSupplement(
            navigator_version="Navigator 2.0",
            software_version="2.35",
            web_variant="nav20",
        )

        with patch(
            "custom_components.idm_heatpump.config_flow_probe.async_read_web_supplement",
            return_value=supplement,
        ) as read_web:
            detected = await flow._async_detect_web_supplement(
                "192.168.1.100",
                "1234",
                model_hint="Navigator 10",
                required=True,
            )

        read_web.assert_awaited_once_with(
            "192.168.1.100",
            "1234",
            model_hint="Navigator 10",
            hass=flow.hass,
        )
        assert detected[CONF_DETECTED_WEB_VARIANT] == "nav20"

    async def test_successful_connection_uses_separate_web_host_for_detection(self):
        flow = _make_flow()
        flow._async_abort_entries_match = MagicMock()

        with (
            patch.object(flow, "_test_connection", return_value=True),
            patch.object(flow, "_async_detect_web_supplement", return_value={}) as detect_web,
        ):
            result = await flow.async_step_manual(
                {
                    "name": "IDM Test",
                    "host": "192.0.2.11",
                    "port": 502,
                    "slave_id": 1,
                    CONF_WEB_PIN: "1234",
                    CONF_MODBUS_PROXY: True,
                    CONF_WEB_HOST: "192.0.2.10",
                }
            )

        assert result["step_id"] == "setup_review"
        detect_web.assert_awaited_once_with("192.0.2.10", "1234", model_hint=None, required=True)
        assert flow._data[CONF_MODBUS_PROXY] is True
        assert flow._data[CONF_WEB_HOST] == "192.0.2.10"

    async def test_successful_connection_ignores_web_host_without_proxy_checkbox(self):
        flow = _make_flow()
        flow._async_abort_entries_match = MagicMock()

        with (
            patch.object(flow, "_test_connection", return_value=True),
            patch.object(flow, "_async_detect_web_supplement", return_value={}) as detect_web,
            patch.object(
                flow,
                "async_step_options",
                return_value={"type": "form", "step_id": "options", "errors": {}},
            ),
        ):
            await flow.async_step_manual(
                {
                    "name": "IDM Test",
                    "host": "192.0.2.11",
                    "port": 502,
                    "slave_id": 1,
                    CONF_WEB_PIN: "1234",
                    CONF_MODBUS_PROXY: False,
                    CONF_WEB_HOST: "192.0.2.10",
                }
            )

        detect_web.assert_awaited_once_with("192.0.2.11", "1234", model_hint=None, required=True)
        assert flow._data[CONF_MODBUS_PROXY] is False
        assert flow._data[CONF_WEB_HOST] == ""

    async def test_proxy_checkbox_requires_web_host_when_pin_is_set(self):
        flow = _make_flow()
        flow._async_abort_entries_match = MagicMock()

        with patch.object(flow, "_test_connection", return_value=True):
            result = await flow.async_step_manual(
                {
                    "name": "IDM Test",
                    "host": "192.0.2.11",
                    "port": 502,
                    "slave_id": 1,
                    CONF_WEB_PIN: "1234",
                    CONF_MODBUS_PROXY: True,
                    CONF_WEB_HOST: "",
                }
            )

        assert result["type"] == "form"
        assert result["errors"][CONF_WEB_HOST] == "web_host_required"

    async def test_invalid_web_pin_shows_field_error(self):
        flow = _make_flow()
        with (
            patch.object(flow, "_test_connection", return_value=True),
            patch.object(
                flow,
                "_async_detect_web_supplement",
                side_effect=IdmWebAuthenticationFailed("bad pin"),
            ),
        ):
            result = await flow.async_step_manual(
                {
                    "name": "IDM Test",
                    "host": "192.168.1.100",
                    "port": 502,
                    "slave_id": 1,
                    CONF_WEB_PIN: "0000",
                }
            )

        assert result["type"] == "form"
        assert result["errors"][CONF_WEB_PIN] == "invalid_web_pin"

    async def test_unreachable_web_interface_shows_actionable_error(self):
        flow = _make_flow()
        with (
            patch.object(flow, "_test_connection", return_value=True),
            patch.object(
                flow,
                "_async_detect_web_supplement",
                side_effect=_WebSupplementConnectionFailed,
            ),
        ):
            result = await flow.async_step_manual(
                {
                    "name": "IDM Test",
                    "host": "192.168.1.100",
                    "port": 502,
                    "slave_id": 1,
                    CONF_WEB_PIN: "1234",
                }
            )

        assert result["type"] == "form"
        assert result["errors"]["base"] == "web_cannot_connect"

    async def test_successful_connection_defaults_model_override_to_auto(self):
        flow = _make_flow()
        flow._data = {"name": "IDM Test", "host": "192.168.1.100"}

        await flow.async_step_setup_review({})

        assert flow._data[CONF_MODEL_OVERRIDE] == MODEL_OVERRIDE_AUTO

    async def test_explicit_model_override_is_stored(self):
        flow = _make_flow()
        flow._data = {"name": "IDM Test", "host": "192.168.1.100"}

        await flow.async_step_setup_review({CONF_MODEL_OVERRIDE: MODEL_OVERRIDE_NAVIGATOR_10})

        assert flow._data[CONF_MODEL_OVERRIDE] == MODEL_OVERRIDE_NAVIGATOR_10

    async def test_invalid_model_override_falls_back_to_auto(self):
        flow = _make_flow()
        flow._data = {"name": "IDM Test", "host": "192.168.1.100"}

        await flow.async_step_setup_review({CONF_MODEL_OVERRIDE: "navigator_99_bogus"})

        assert flow._data[CONF_MODEL_OVERRIDE] == MODEL_OVERRIDE_AUTO


class TestNetworkScanSteps:
    async def test_scan_form_suggests_default_subnet_from_adapters(self, monkeypatch):
        default_subnet = AsyncMock(return_value="10.0.0.0/24")
        monkeypatch.setattr(flow_module, "async_get_default_subnet", default_subnet)
        flow = _make_flow()

        result = await flow.async_step_scan(None)

        assert result["type"] == "form"
        assert result["step_id"] == "scan"
        default_subnet.assert_awaited_once_with(flow.hass)

    async def test_scan_form_falls_back_to_default_subnet(self, monkeypatch):
        monkeypatch.setattr(flow_module, "async_get_default_subnet", AsyncMock(return_value=None))
        flow = _make_flow()

        result = await flow.async_step_scan(None)

        assert result["type"] == "form"
        assert result["step_id"] == "scan"

    async def test_invalid_subnet_shows_error(self, monkeypatch):
        async def _reject(_subnet):
            raise flow_module.InvalidSubnetError("bad subnet")

        monkeypatch.setattr(flow_module, "async_scan_modbus_tcp_hosts", _reject)
        flow = _make_flow()

        result = await flow.async_step_scan({"scan_subnet": "not-a-subnet"})

        assert result["type"] == "form"
        assert result["step_id"] == "scan"
        assert result["errors"]["base"] == "invalid_subnet"

    async def test_scan_without_candidates_shows_error(self, monkeypatch):
        monkeypatch.setattr(flow_module, "async_scan_modbus_tcp_hosts", AsyncMock(return_value=[]))
        flow = _make_flow()

        result = await flow.async_step_scan({"scan_subnet": "192.168.1.0/24"})

        assert result["type"] == "form"
        assert result["errors"]["base"] == "no_candidates"

    async def test_scan_lists_candidates_and_selection_prefills_manual(self, monkeypatch):
        hosts = [
            flow_module.ModbusTcpHost("192.168.1.20", "wp-keller.fritz.box"),
            flow_module.ModbusTcpHost("192.168.1.10"),
        ]
        monkeypatch.setattr(flow_module, "async_scan_modbus_tcp_hosts", AsyncMock(return_value=hosts))
        flow = _make_flow()

        result = await flow.async_step_scan({"scan_subnet": "192.168.1.0/24"})

        assert result["type"] == "form"
        assert result["step_id"] == "scan_results"
        assert flow._scan_results == hosts

        result = await flow.async_step_scan_results({CONF_HOST: "192.168.1.20"})

        assert result["type"] == "form"
        assert result["step_id"] == "manual"
        assert flow._discovered_host == "192.168.1.20"
        assert flow._discovered_hostname == "wp-keller.fritz.box"

    async def test_selection_continues_setup_with_discovered_host(self, monkeypatch):
        hosts = [flow_module.ModbusTcpHost("192.168.1.20", "wp-keller.fritz.box")]
        monkeypatch.setattr(flow_module, "async_scan_modbus_tcp_hosts", AsyncMock(return_value=hosts))
        flow = _make_flow()
        await flow.async_step_scan({"scan_subnet": "192.168.1.0/24"})
        await flow.async_step_scan_results({CONF_HOST: "192.168.1.20"})

        with (
            patch.object(flow, "_test_connection", return_value=True),
            patch.object(flow, "_async_detect_web_supplement", return_value={}) as detect_web,
        ):
            result = await flow.async_step_manual(
                {
                    CONF_NAME: "IDM",
                    CONF_HOST: "",
                    "port": 502,
                    "setup_web_access": False,
                }
            )

        assert result["step_id"] == "setup_review"
        detect_web.assert_awaited_once_with("192.168.1.20", "", model_hint=None, required=False)
        assert flow._data[CONF_HOST] == "192.168.1.20"

    async def test_unknown_selection_yields_manual_without_hostname(self, monkeypatch):
        monkeypatch.setattr(flow_module, "async_scan_modbus_tcp_hosts", AsyncMock(return_value=[]))
        flow = _make_flow()
        await flow.async_step_scan({"scan_subnet": "192.168.1.0/24"})

        result = await flow.async_step_scan_results({CONF_HOST: "192.168.1.200"})

        assert result["step_id"] == "manual"
        assert flow._discovered_host == "192.168.1.200"
        assert flow._discovered_hostname is None


class TestAsyncStepOptions:
    async def test_shows_form_without_input(self):
        flow = _make_flow()
        flow._data = {"name": "IDM"}
        result = await flow.async_step_options(None)
        assert result["type"] == "form"
        assert result["step_id"] == "options"

    def test_options_schema_exposes_modbus_timeout_and_retries(self):
        """Timeout/retries must be user-tunable in the options step."""
        schema = _build_options_schema({})
        schema_dict = dict(schema.schema["advanced_modbus"].schema)
        assert CONF_MODBUS_TIMEOUT in schema_dict
        assert CONF_MODBUS_MAX_RETRIES in schema_dict
        assert CONF_MODBUS_MESSAGE_SPACING in schema_dict
        assert CONF_MODBUS_CONNECT_DELAY in schema_dict
        assert CONF_POLLING_JITTER in schema_dict
        assert CONF_COMMUNICATION_DIAGNOSTICS in schema_dict
        assert CONF_WRITE_COOLDOWN in schema_dict

    def test_options_schema_applies_defaults_for_timeout_and_retries(self):
        schema = _build_options_schema({})
        defaults = _marker_defaults(schema.schema["advanced_modbus"])
        assert defaults[CONF_MODBUS_TIMEOUT] == DEFAULT_MODBUS_TIMEOUT
        assert defaults[CONF_MODBUS_MAX_RETRIES] == DEFAULT_MODBUS_MAX_RETRIES
        # Pacing stays off unless the user asks for it, so an update never
        # slows down an installation that polls fine today.
        assert defaults[CONF_MODBUS_MESSAGE_SPACING] == DEFAULT_MODBUS_MESSAGE_SPACING == 0.0
        assert defaults[CONF_MODBUS_CONNECT_DELAY] == DEFAULT_MODBUS_CONNECT_DELAY == 0.0
        assert defaults[CONF_POLLING_JITTER] == DEFAULT_POLLING_JITTER
        assert defaults[CONF_COMMUNICATION_DIAGNOSTICS] == DEFAULT_COMMUNICATION_DIAGNOSTICS
        assert defaults[CONF_WRITE_COOLDOWN] == DEFAULT_WRITE_COOLDOWN

    def test_options_schema_exposes_connection_mode(self):
        """The connection mode selector lives in the advanced Modbus section."""
        schema = _build_options_schema({})
        schema_dict = dict(schema.schema["advanced_modbus"].schema)
        assert CONF_CONNECTION_MODE in schema_dict

    def test_options_schema_connection_mode_defaults_to_auto(self):
        schema = _build_options_schema({})
        defaults = _marker_defaults(schema.schema["advanced_modbus"])
        assert defaults[CONF_CONNECTION_MODE] == DEFAULT_CONNECTION_MODE == CONNECTION_MODE_AUTO

    def test_options_schema_connection_mode_keeps_stored_choice(self):
        schema = _build_options_schema({CONF_CONNECTION_MODE: CONNECTION_MODE_MODBUS_ONLY})
        defaults = _marker_defaults(schema.schema["advanced_modbus"])
        assert defaults[CONF_CONNECTION_MODE] == CONNECTION_MODE_MODBUS_ONLY

    async def test_options_flow_submission_round_trips_connection_mode(self):
        """A submitted sectioned form stores the chosen mode as a flat option."""
        flow = _make_flow()
        flow._data = {"name": "IDM Test", "host": "192.168.1.100"}
        result = await flow.async_step_options(
            {
                CONF_SCAN_INTERVAL: 10,
                CONF_HIDE_UNUSED: True,
                CONF_HEATING_CIRCUITS: ["a"],
                CONF_ZONE_COUNT: 0,
                "advanced_modbus": {CONF_CONNECTION_MODE: CONNECTION_MODE_WEB_ONLY},
            }
        )
        assert result["type"] == "create_entry"
        assert flow._options[CONF_CONNECTION_MODE] == CONNECTION_MODE_WEB_ONLY

    async def test_no_zones_creates_entry(self):
        flow = _make_flow()
        flow._data = {"name": "IDM Test", "host": "192.168.1.100"}
        result = await flow.async_step_options(
            {
                CONF_SCAN_INTERVAL: 10,
                CONF_HIDE_UNUSED: True,
                CONF_HEATING_CIRCUITS: ["a"],
                CONF_ZONE_COUNT: 0,
            }
        )
        assert result["type"] == "create_entry"
        assert result["title"] == "IDM Test"
        assert result["options"][CONF_ROOM_TEMP_FORWARDING_ENTITIES] == {}

    async def test_invalid_multiple_comfort_windows_are_rejected(self):
        flow = _make_flow()
        flow._data = {"name": "IDM", "host": "192.168.1.100"}
        result = await flow.async_step_options(
            {
                CONF_HEATING_CIRCUITS: ["a"],
                CONF_COMFORT_WINDOWS: "a,06:00,09:00,21\na,08:00,10:00,22",
            }
        )
        assert result["step_id"] == "options"
        assert result["errors"] == {CONF_COMFORT_WINDOWS: "invalid_comfort_windows"}

    async def test_room_temp_forwarding_goes_to_sensor_mapping_step(self):
        flow = _make_flow()
        flow._data = {"name": "IDM Test", "host": "192.168.1.100"}
        result = await flow.async_step_options(
            {
                CONF_SCAN_INTERVAL: 10,
                CONF_HIDE_UNUSED: True,
                CONF_HEATING_CIRCUITS: ["a", "b"],
                CONF_ZONE_COUNT: 0,
                CONF_WEB_ENABLED: True,
                CONF_WEB_SCAN_INTERVAL: 30,
                CONF_ROOM_TEMP_FORWARDING: True,
                CONF_ROOM_TEMP_FORWARDING_INTERVAL: 300,
                CONF_ROOM_TEMP_FORWARDING_TOLERANCE: 0.2,
            }
        )
        assert result["type"] == "form"
        assert result["step_id"] == "room_temp_forwarding"

        result = await flow.async_step_room_temp_forwarding(
            {
                "room_temp_forwarding_a": ["sensor.living_room_temperature", "sensor.living_room_temperature"],
                "room_temp_forwarding_b": "",
            }
        )
        assert result["type"] == "create_entry"
        # Legacy single-entity strings normalize to a one-entry list, and a
        # repeated source de-duplicates instead of double-counting.
        assert result["options"][CONF_ROOM_TEMP_FORWARDING_ENTITIES] == {
            "a": ["sensor.living_room_temperature"],
        }

    async def test_room_temp_forwarding_accepts_subset_of_circuits(self):
        flow = _make_flow()
        flow._data = {"name": "IDM Test", "host": "192.168.1.100"}
        flow._options = {CONF_HEATING_CIRCUITS: ["a", "d"], CONF_ROOM_TEMP_FORWARDING: True}
        result = await flow.async_step_room_temp_forwarding({"room_temp_forwarding_d": "sensor.gang_gang_temperatur"})
        assert result["type"] == "create_entry"
        assert result["options"][CONF_ROOM_TEMP_FORWARDING_ENTITIES] == {
            "d": ["sensor.gang_gang_temperatur"],
        }

    async def test_humidity_forwarding_goes_to_sensor_selection_step(self):
        flow = _make_flow()
        flow._data = {"name": "IDM Test", "host": "192.168.1.100"}
        result = await flow.async_step_options(
            {
                CONF_SCAN_INTERVAL: 10,
                CONF_HIDE_UNUSED: True,
                CONF_HEATING_CIRCUITS: ["a"],
                CONF_ZONE_COUNT: 0,
                CONF_WEB_ENABLED: True,
                CONF_WEB_SCAN_INTERVAL: 30,
                CONF_HUMIDITY_FORWARDING: True,
                CONF_HUMIDITY_FORWARDING_INTERVAL: 300,
                CONF_HUMIDITY_FORWARDING_TOLERANCE: 2.0,
            }
        )
        assert result["type"] == "form"
        assert result["step_id"] == "humidity_forwarding"

        result = await flow.async_step_humidity_forwarding(
            {CONF_HUMIDITY_FORWARDING_ENTITY: "sensor.living_room_humidity"}
        )
        assert result["type"] == "create_entry"
        assert result["options"][CONF_HUMIDITY_FORWARDING_ENTITY] == "sensor.living_room_humidity"

    async def test_humidity_forwarding_entity_left_empty_is_stored_as_empty(self):
        flow = _make_flow()
        flow._data = {"name": "IDM Test", "host": "192.168.1.100"}
        flow._options = {CONF_HEATING_CIRCUITS: ["a"], CONF_HUMIDITY_FORWARDING: True}
        result = await flow.async_step_humidity_forwarding({CONF_HUMIDITY_FORWARDING_ENTITY: ""})
        assert result["type"] == "create_entry"
        assert result["options"][CONF_HUMIDITY_FORWARDING_ENTITY] == ""

    async def test_storage_temp_forwarding_goes_to_sensor_mapping_step(self):
        flow = _make_flow()
        flow._data = {"name": "IDM Test", "host": "192.168.1.100"}
        result = await flow.async_step_options(
            {
                CONF_SCAN_INTERVAL: 10,
                CONF_HIDE_UNUSED: True,
                CONF_HEATING_CIRCUITS: ["a"],
                CONF_ZONE_COUNT: 0,
                CONF_WEB_ENABLED: True,
                CONF_WEB_SCAN_INTERVAL: 30,
                CONF_STORAGE_TEMP_FORWARDING: True,
                CONF_STORAGE_TEMP_FORWARDING_INTERVAL: 300,
                CONF_STORAGE_TEMP_FORWARDING_TOLERANCE: 0.5,
            }
        )
        assert result["type"] == "form"
        assert result["step_id"] == "storage_temp_forwarding"

        result = await flow.async_step_storage_temp_forwarding(
            {
                "storage_temp_forwarding_heat_storage": "sensor.heat_storage_temperature",
                "storage_temp_forwarding_cold_storage": "",
                "storage_temp_forwarding_dhw_bottom": "",
                "storage_temp_forwarding_dhw_top": "",
            }
        )
        assert result["type"] == "create_entry"
        assert result["options"][CONF_STORAGE_TEMP_FORWARDING_ENTITIES] == {
            "heat_storage": "sensor.heat_storage_temperature",
        }

    async def test_knx_bridge_goes_to_the_group_address_step(self):
        flow = _make_flow()
        flow._data = {"name": "IDM Test", "host": "192.168.1.100"}
        result = await flow.async_step_options(
            {
                CONF_SCAN_INTERVAL: 10,
                CONF_HIDE_UNUSED: True,
                CONF_HEATING_CIRCUITS: ["a"],
                CONF_ZONE_COUNT: 0,
                CONF_WEB_ENABLED: True,
                CONF_WEB_SCAN_INTERVAL: 30,
                CONF_KNX_BRIDGE: True,
            }
        )
        assert result["type"] == "form"
        assert result["step_id"] == "knx_bridge"

        result = await flow.async_step_knx_bridge(
            {
                CONF_KNX_BASE_ADDRESS: "8/0/0",
                CONF_KNX_GROUPS: ["system", "heating_circuits"],
                CONF_KNX_OVERRIDES: "outdoor_temp = 1/2/3\n# a comment\n",
            }
        )
        assert result["type"] == "create_entry"
        assert result["options"][CONF_KNX_BASE_ADDRESS] == "8/0/0"
        assert result["options"][CONF_KNX_GROUPS] == ["system", "heating_circuits"]
        assert result["options"][CONF_KNX_OVERRIDES] == {"outdoor_temp": "1/2/3"}

    async def test_knx_bridge_step_is_skipped_when_disabled(self):
        flow = _make_flow()
        flow._data = {"name": "IDM Test", "host": "192.168.1.100"}
        flow._options = {CONF_HEATING_CIRCUITS: ["a"], CONF_KNX_BRIDGE: False}
        result = await flow._async_continue_optional_steps()
        assert result["type"] == "create_entry"

    async def test_knx_bridge_rejects_an_unusable_base_address(self):
        flow = _make_flow()
        flow._data = {"name": "IDM Test", "host": "192.168.1.100"}
        flow._options = {CONF_HEATING_CIRCUITS: ["a"], CONF_KNX_BRIDGE: True}
        result = await flow.async_step_knx_bridge(
            {
                CONF_KNX_BASE_ADDRESS: "0/0/0",
                CONF_KNX_GROUPS: ["system"],
                CONF_KNX_OVERRIDES: "",
            }
        )
        assert result["type"] == "form"
        assert result["errors"] == {CONF_KNX_BASE_ADDRESS: "invalid_knx_base_address"}

    async def test_knx_bridge_rejects_an_unreadable_override_list(self):
        flow = _make_flow()
        flow._data = {"name": "IDM Test", "host": "192.168.1.100"}
        flow._options = {CONF_HEATING_CIRCUITS: ["a"], CONF_KNX_BRIDGE: True}
        result = await flow.async_step_knx_bridge(
            {
                CONF_KNX_BASE_ADDRESS: "8/0/0",
                CONF_KNX_GROUPS: ["system"],
                CONF_KNX_OVERRIDES: "not_a_register = 1/2/3",
            }
        )
        assert result["type"] == "form"
        assert result["errors"] == {CONF_KNX_OVERRIDES: "invalid_knx_overrides"}

    async def test_knx_bridge_rejects_an_override_colliding_with_a_derived_address(self):
        flow = _make_flow()
        flow._data = {"name": "IDM Test", "host": "192.168.1.100"}
        flow._options = {CONF_HEATING_CIRCUITS: ["a"], CONF_KNX_BRIDGE: True}
        result = await flow.async_step_knx_bridge(
            {
                CONF_KNX_BASE_ADDRESS: "8/0/0",
                CONF_KNX_GROUPS: ["system", "heating_circuits"],
                # 8/0/222 is the derived address of hc_a_mode.
                CONF_KNX_OVERRIDES: "outdoor_temp = 8/0/222",
            }
        )
        assert result["type"] == "form"
        assert result["errors"] == {CONF_KNX_OVERRIDES: "invalid_knx_overrides"}

    async def test_knx_bridge_requires_at_least_one_object_group(self):
        flow = _make_flow()
        flow._data = {"name": "IDM Test", "host": "192.168.1.100"}
        flow._options = {CONF_HEATING_CIRCUITS: ["a"], CONF_KNX_BRIDGE: True}
        result = await flow.async_step_knx_bridge(
            {
                CONF_KNX_BASE_ADDRESS: "8/0/0",
                CONF_KNX_GROUPS: [],
                CONF_KNX_OVERRIDES: "",
            }
        )
        assert result["type"] == "form"
        assert result["errors"] == {CONF_KNX_GROUPS: "no_knx_groups"}

    async def test_storage_temp_forwarding_entities_left_empty_are_cleared_on_finish(self):
        flow = _make_flow()
        flow._data = {"name": "IDM Test", "host": "192.168.1.100"}
        flow._options = {CONF_HEATING_CIRCUITS: ["a"], CONF_STORAGE_TEMP_FORWARDING: False}
        result = await flow._async_continue_optional_steps()
        assert result["type"] == "create_entry"
        assert result["options"][CONF_STORAGE_TEMP_FORWARDING_ENTITIES] == {}

    async def test_room_temp_then_humidity_forwarding_when_both_enabled(self):
        """Both forwarding steps must chain in sequence when both are enabled."""
        flow = _make_flow()
        flow._data = {"name": "IDM Test", "host": "192.168.1.100"}
        result = await flow.async_step_options(
            {
                CONF_SCAN_INTERVAL: 10,
                CONF_HIDE_UNUSED: True,
                CONF_HEATING_CIRCUITS: ["a"],
                CONF_ZONE_COUNT: 0,
                CONF_WEB_ENABLED: True,
                CONF_WEB_SCAN_INTERVAL: 30,
                CONF_ROOM_TEMP_FORWARDING: True,
                CONF_ROOM_TEMP_FORWARDING_INTERVAL: 300,
                CONF_ROOM_TEMP_FORWARDING_TOLERANCE: 0.2,
                CONF_HUMIDITY_FORWARDING: True,
                CONF_HUMIDITY_FORWARDING_INTERVAL: 300,
                CONF_HUMIDITY_FORWARDING_TOLERANCE: 2.0,
            }
        )
        assert result["step_id"] == "room_temp_forwarding"

        result = await flow.async_step_room_temp_forwarding({"room_temp_forwarding_a": ""})
        assert result["type"] == "form"
        assert result["step_id"] == "humidity_forwarding"

        result = await flow.async_step_humidity_forwarding(
            {CONF_HUMIDITY_FORWARDING_ENTITY: "sensor.living_room_humidity"}
        )
        assert result["type"] == "create_entry"
        assert result["options"][CONF_HUMIDITY_FORWARDING_ENTITY] == "sensor.living_room_humidity"

    async def test_room_temp_then_humidity_then_storage_temp_when_all_enabled(self):
        """All three optional forwarding steps must chain in table order."""
        flow = _make_flow()
        flow._data = {"name": "IDM Test", "host": "192.168.1.100"}
        result = await flow.async_step_options(
            {
                CONF_SCAN_INTERVAL: 10,
                CONF_HIDE_UNUSED: True,
                CONF_HEATING_CIRCUITS: ["a"],
                CONF_ZONE_COUNT: 0,
                CONF_WEB_ENABLED: True,
                CONF_WEB_SCAN_INTERVAL: 30,
                CONF_ROOM_TEMP_FORWARDING: True,
                CONF_ROOM_TEMP_FORWARDING_INTERVAL: 300,
                CONF_ROOM_TEMP_FORWARDING_TOLERANCE: 0.2,
                CONF_HUMIDITY_FORWARDING: True,
                CONF_HUMIDITY_FORWARDING_INTERVAL: 300,
                CONF_HUMIDITY_FORWARDING_TOLERANCE: 2.0,
                CONF_STORAGE_TEMP_FORWARDING: True,
                CONF_STORAGE_TEMP_FORWARDING_INTERVAL: 300,
                CONF_STORAGE_TEMP_FORWARDING_TOLERANCE: 0.5,
            }
        )
        assert result["step_id"] == "room_temp_forwarding"

        result = await flow.async_step_room_temp_forwarding({"room_temp_forwarding_a": ""})
        assert result["type"] == "form"
        assert result["step_id"] == "humidity_forwarding"

        result = await flow.async_step_humidity_forwarding({CONF_HUMIDITY_FORWARDING_ENTITY: ""})
        assert result["type"] == "form"
        assert result["step_id"] == "storage_temp_forwarding"

        result = await flow.async_step_storage_temp_forwarding(
            {"storage_temp_forwarding_heat_storage": "sensor.heat_storage_temperature"}
        )
        assert result["type"] == "create_entry"
        assert result["options"][CONF_STORAGE_TEMP_FORWARDING_ENTITIES] == {
            "heat_storage": "sensor.heat_storage_temperature",
        }

    async def test_with_zones_goes_to_zones_step(self):
        flow = _make_flow()
        flow._data = {"name": "IDM Test", "host": "192.168.1.100"}
        with patch.object(flow, "async_step_zones", return_value={"type": "form", "step_id": "zones", "errors": {}}):
            result = await flow.async_step_options(
                {
                    CONF_SCAN_INTERVAL: 10,
                    CONF_HIDE_UNUSED: True,
                    CONF_HEATING_CIRCUITS: ["a"],
                    CONF_ZONE_COUNT: 2,
                }
            )
        assert result["step_id"] == "zones"


class TestContinueOptionalSteps:
    """Direct coverage of the table-driven optional-step dispatcher itself.

    The higher-level chaining tests above already exercise this indirectly
    through async_step_options/zones/room_temp_forwarding/humidity_forwarding;
    these test the dispatcher's own contract (unknown step id, all-disabled).
    """

    async def test_unknown_after_step_id_raises(self):
        flow = _make_flow()
        flow._options = {}
        try:
            await flow._async_continue_optional_steps("not_a_real_step")
        except ValueError as err:
            assert "not_a_real_step" in str(err)
        else:
            raise AssertionError("expected ValueError for an unknown step id")

    async def test_creates_entry_when_every_optional_step_is_disabled(self):
        flow = _make_flow()
        flow._data = {"name": "IDM Test", "host": "192.168.1.100"}
        flow._options = {
            CONF_ROOM_TEMP_FORWARDING: False,
            CONF_HUMIDITY_FORWARDING: False,
            CONF_STORAGE_TEMP_FORWARDING: False,
        }

        result = await flow._async_continue_optional_steps()

        assert result["type"] == "create_entry"


class TestAsyncStepZones:
    async def test_shows_form_without_input(self):
        flow = _make_flow()
        flow._data = {"name": "IDM"}
        flow._options = {CONF_ZONE_COUNT: 2}
        result = await flow.async_step_zones(None)
        assert result["type"] == "form"
        assert result["step_id"] == "zones"

    async def test_creates_entry_with_zone_rooms(self):
        flow = _make_flow()
        flow._data = {"name": "IDM Test", "host": "192.168.1.100"}
        flow._options = {
            CONF_SCAN_INTERVAL: 10,
            CONF_HEATING_CIRCUITS: ["a"],
            CONF_ZONE_COUNT: 2,
        }
        result = await flow.async_step_zones(
            {
                "zone_0_rooms": 3,
                "zone_1_rooms": 4,
            }
        )
        assert result["type"] == "create_entry"
        assert result["options"][CONF_ZONE_ROOMS] == {0: 3, 1: 4}

    async def test_zones_then_room_temp_forwarding_step(self):
        flow = _make_flow()
        flow._data = {"name": "IDM Test", "host": "192.168.1.100"}
        flow._options = {
            CONF_SCAN_INTERVAL: 10,
            CONF_HEATING_CIRCUITS: ["a"],
            CONF_ZONE_COUNT: 1,
            CONF_ROOM_TEMP_FORWARDING: True,
        }
        result = await flow.async_step_zones({"zone_0_rooms": 3})
        assert result["type"] == "form"
        assert result["step_id"] == "room_temp_forwarding"
        assert flow._options[CONF_ZONE_ROOMS] == {0: 3}

    async def test_zones_then_humidity_forwarding_step_when_room_temp_disabled(self):
        flow = _make_flow()
        flow._data = {"name": "IDM Test", "host": "192.168.1.100"}
        flow._options = {
            CONF_SCAN_INTERVAL: 10,
            CONF_HEATING_CIRCUITS: ["a"],
            CONF_ZONE_COUNT: 1,
            CONF_HUMIDITY_FORWARDING: True,
        }
        result = await flow.async_step_zones({"zone_0_rooms": 3})
        assert result["type"] == "form"
        assert result["step_id"] == "humidity_forwarding"
        assert flow._options[CONF_ZONE_ROOMS] == {0: 3}

    async def test_zones_then_storage_temp_forwarding_step_when_others_disabled(self):
        flow = _make_flow()
        flow._data = {"name": "IDM Test", "host": "192.168.1.100"}
        flow._options = {
            CONF_SCAN_INTERVAL: 10,
            CONF_HEATING_CIRCUITS: ["a"],
            CONF_ZONE_COUNT: 1,
            CONF_STORAGE_TEMP_FORWARDING: True,
        }
        result = await flow.async_step_zones({"zone_0_rooms": 3})
        assert result["type"] == "form"
        assert result["step_id"] == "storage_temp_forwarding"
        assert flow._options[CONF_ZONE_ROOMS] == {0: 3}


class TestAsyncStepReconfigure:
    async def test_shows_connection_and_diagnostics_menu_without_input(self):
        flow = _make_flow()
        entry = MagicMock()
        entry.data = {"host": "192.168.1.100", "port": 502, "slave_id": 1}
        entry.title = "IDM"
        with patch.object(flow, "_get_reconfigure_entry", return_value=entry):
            result = await flow.async_step_reconfigure(None)
        assert result["type"] == "menu"
        assert result["step_id"] == "reconfigure"
        assert result["menu_options"] == [
            "connection",
            "features",
            "plant_model_family",
            "diagnostics",
            "telemetry",
            "firmware",
        ]

    async def test_features_menu_updates_options_and_preserves_connection(self):
        flow = _make_flow()
        entry = _make_entry("entry-1", "192.168.1.100")
        entry.options = {CONF_FEATURE_PROFILE: "vanilla", CONF_HEALTH_MONITOR: False}
        update_and_abort = MagicMock(return_value={"type": "abort", "reason": "reconfigure_successful"})
        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "async_update_and_abort", update_and_abort),
        ):
            form = await flow.async_step_features()
            assert form["step_id"] == "features"
            notice = await flow.async_step_advice({"health": {CONF_HEALTH_MONITOR: True}})
            assert notice["step_id"] == "feature_notice"
            rejected = await flow.async_step_feature_notice({"confirm_new_features": False})
            assert rejected["errors"] == {"base": "feature_notice_required"}
            result = await flow.async_step_feature_notice({"confirm_new_features": True})

        assert result["type"] == "abort"
        update_and_abort.assert_called_once_with(entry, data_updates=entry.data, options=flow._options)
        assert flow._options[CONF_HEALTH_MONITOR] is True
        assert flow._options[CONF_FEATURE_PROFILE] == "vanilla"

    async def test_connection_menu_option_shows_edit_form(self):
        flow = _make_flow()
        entry = _make_entry("entry-1", "192.168.1.100")
        with patch.object(flow, "_get_reconfigure_entry", return_value=entry):
            result = await flow.async_step_connection()

        assert result["type"] == "form"
        assert result["step_id"] == "connection"

    async def test_empty_host_shows_error(self):
        flow = _make_flow()
        entry = MagicMock()
        entry.data = {"host": "192.168.1.100", "port": 502, "slave_id": 1}
        entry.title = "IDM"
        with patch.object(flow, "_get_reconfigure_entry", return_value=entry):
            result = await flow.async_step_reconfigure(
                {
                    "host": "",
                    "port": 502,
                }
            )
        assert result["type"] == "form"
        assert "host" in result["errors"]

    async def test_duplicate_endpoint_blocks_reconfigure_onto_another_entry(self):
        flow = _make_flow()
        entry = _make_entry("entry-1", "192.168.1.100")
        flow.hass.config_entries.async_entries.return_value = [
            entry,
            _make_entry("entry-2", "192.168.1.101", port=502, slave_id=1),
        ]

        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "_test_connection", return_value=True) as test_connection,
        ):
            result = await flow.async_step_reconfigure(
                {
                    "host": "192.168.1.101",
                    "port": 502,
                    "slave_id": 1,
                }
            )

        assert result["type"] == "form"
        assert result["errors"]["host"] == "already_configured"
        test_connection.assert_not_awaited()

    async def test_reconfigure_onto_a_free_endpoint_of_a_known_host_is_allowed(self):
        flow = _make_flow()
        entry = _make_entry("entry-1", "192.168.1.100")
        flow.hass.config_entries.async_entries.return_value = [
            entry,
            _make_entry("entry-2", "192.168.1.101", port=502, slave_id=1),
        ]

        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "_test_connection", return_value=True) as test_connection,
        ):
            await flow.async_step_reconfigure(
                {
                    "host": "192.168.1.101",
                    "port": 1502,
                    "slave_id": 2,
                }
            )

        test_connection.assert_awaited()

    async def test_connection_failure_shows_error(self):
        flow = _make_flow()
        entry = MagicMock()
        entry.data = {"host": "192.168.1.100", "port": 502, "slave_id": 1}
        entry.title = "IDM"
        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "_test_connection", return_value=False),
        ):
            result = await flow.async_step_reconfigure(
                {
                    "host": "10.0.0.1",
                    "port": 502,
                }
            )
        assert result["errors"].get("base") == "cannot_connect"

    async def test_successful_reconfigure(self):
        flow = _make_flow()
        entry = MagicMock()
        entry.data = {"host": "192.168.1.100", "port": 502, "slave_id": 1}
        entry.title = "IDM"
        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "_test_connection", return_value=True),
        ):
            result = await flow.async_step_reconfigure(
                {
                    "host": "10.0.0.1",
                    "port": 502,
                    "slave_id": 1,
                }
            )
        assert result["type"] in ("abort", "create_entry")

    async def test_successful_reconfigure_updates_network_fields(self):
        flow = _make_flow()
        entry = MagicMock()
        entry.data = {"host": "192.168.1.100", "port": 502, "slave_id": 1}
        entry.title = "IDM"
        update_and_abort = MagicMock(return_value={"type": "abort", "reason": "reconfigure_successful"})

        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "_test_connection", return_value=True) as test_connection,
            patch.object(flow, "async_update_and_abort", update_and_abort),
        ):
            result = await flow.async_step_reconfigure(
                {
                    "host": "idm.local",
                    "port": 5020,
                    "slave_id": 2,
                }
            )

        assert result == {"type": "abort", "reason": "reconfigure_successful"}
        test_connection.assert_awaited_once_with(
            {
                "host": "idm.local",
                "port": 5020,
                "slave_id": 2,
            }
        )
        update_and_abort.assert_called_once_with(
            entry,
            data_updates={
                "host": "idm.local",
                "port": 5020,
                "slave_id": 2,
                "web_pin": "",
                "modbus_proxy": False,
                "web_host": "",
                CONF_MODEL_OVERRIDE: MODEL_OVERRIDE_AUTO,
                CONF_WEB_ONLY: False,
            },
        )

    async def test_reconfigure_defaults_missing_slave_id(self):
        flow = _make_flow()
        entry = MagicMock()
        entry.data = {"host": "192.168.1.100", "port": 502, "slave_id": 7}
        entry.title = "IDM"
        update_and_abort = MagicMock(return_value={"type": "abort", "reason": "reconfigure_successful"})

        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "_test_connection", return_value=True),
            patch.object(flow, "async_update_and_abort", update_and_abort),
        ):
            await flow.async_step_reconfigure(
                {
                    "host": "idm.local",
                    "port": 5020,
                }
            )

        update_and_abort.assert_called_once_with(
            entry,
            data_updates={
                "host": "idm.local",
                "port": 5020,
                "slave_id": 1,
                "web_pin": "",
                "modbus_proxy": False,
                "web_host": "",
                CONF_MODEL_OVERRIDE: MODEL_OVERRIDE_AUTO,
                CONF_WEB_ONLY: False,
            },
        )

    async def test_reconfigure_updates_separate_web_host(self):
        flow = _make_flow()
        entry = MagicMock()
        entry.data = {"host": "192.0.2.11", "port": 502, "slave_id": 1, "web_pin": "1234"}
        entry.title = "IDM"
        update_and_abort = MagicMock(return_value={"type": "abort", "reason": "reconfigure_successful"})

        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "_test_connection", return_value=True),
            patch.object(flow, "_async_detect_web_supplement", return_value={}) as detect_web,
            patch.object(flow, "async_update_and_abort", update_and_abort),
        ):
            await flow.async_step_reconfigure(
                {
                    "host": "192.0.2.11",
                    "port": 502,
                    "slave_id": 1,
                    CONF_WEB_PIN: "1234",
                    CONF_MODBUS_PROXY: True,
                    CONF_WEB_HOST: "192.0.2.10",
                }
            )

        detect_web.assert_awaited_once_with("192.0.2.10", "1234", model_hint=None, required=True)
        update_and_abort.assert_called_once_with(
            entry,
            data_updates={
                "host": "192.0.2.11",
                "port": 502,
                "slave_id": 1,
                "web_pin": "1234",
                "modbus_proxy": True,
                "web_host": "192.0.2.10",
                CONF_MODEL_OVERRIDE: MODEL_OVERRIDE_AUTO,
                CONF_WEB_ONLY: False,
            },
        )

    async def test_reconfigure_adding_pin_enables_web_without_resetting_options(self):
        flow = _make_flow()
        entry = MagicMock()
        entry.data = {"host": "192.0.2.11", "port": 502, "slave_id": 1}
        entry.title = "IDM"
        entry.options = {CONF_WEB_ENABLED: False, CONF_SCAN_INTERVAL: 35}
        update_and_abort = MagicMock(return_value={"type": "abort", "reason": "reconfigure_successful"})

        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "_test_connection", return_value=True),
            patch.object(flow, "_async_detect_web_supplement", return_value={}) as detect_web,
            patch.object(flow, "async_update_and_abort", update_and_abort),
        ):
            await flow.async_step_reconfigure(
                {
                    "host": "192.0.2.11",
                    "port": 502,
                    "slave_id": 1,
                    CONF_WEB_PIN: "1234",
                    CONF_MODBUS_PROXY: True,
                    CONF_WEB_HOST: "192.0.2.10",
                }
            )

        detect_web.assert_awaited_once_with("192.0.2.10", "1234", model_hint=None, required=True)
        update_and_abort.assert_called_once_with(
            entry,
            options={CONF_WEB_ENABLED: True, CONF_SCAN_INTERVAL: 35},
            data_updates={
                "host": "192.0.2.11",
                "port": 502,
                "slave_id": 1,
                "web_pin": "1234",
                "modbus_proxy": True,
                "web_host": "192.0.2.10",
                CONF_MODEL_OVERRIDE: MODEL_OVERRIDE_AUTO,
                CONF_WEB_ONLY: False,
            },
        )

    async def test_reconfigure_invalid_web_pin_shows_field_error(self):
        flow = _make_flow()
        entry = MagicMock()
        entry.data = {"host": "192.168.1.100", "port": 502, "slave_id": 1}
        entry.title = "IDM"

        # Spy on add_suggested_values_to_schema (the stub is a passthrough
        # that drops data_schema from the returned form result, so the
        # suggested values must be captured at the call site instead).
        captured_suggested = {}
        original_add_suggested = flow.add_suggested_values_to_schema

        def _capture_suggested(schema, suggested_values):
            captured_suggested.update(suggested_values)
            return original_add_suggested(schema, suggested_values)

        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "_test_connection", return_value=True),
            patch.object(flow, "add_suggested_values_to_schema", side_effect=_capture_suggested),
            patch.object(
                flow,
                "_async_detect_web_supplement",
                side_effect=IdmWebAuthenticationFailed("bad pin"),
            ),
        ):
            result = await flow.async_step_reconfigure(
                {
                    "host": "idm.local",
                    "port": 502,
                    "slave_id": 1,
                    CONF_WEB_PIN: "0000",
                }
            )

        assert result["type"] == "form"
        assert result["errors"][CONF_WEB_PIN] == "invalid_web_pin"
        # The just-typed host must survive the error round-trip, not revert to
        # the entry's stale stored host (self._data is only populated on
        # success paths, so falling back to it/entry.data here would
        # silently discard the user's correction).
        assert captured_suggested["host"] == "idm.local"

    async def test_reconfigure_unreachable_web_interface_shows_error(self):
        flow = _make_flow()
        entry = _make_entry("entry-1", "192.168.1.100")

        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "_test_connection", return_value=True),
            patch.object(
                flow,
                "_async_detect_web_supplement",
                side_effect=_WebSupplementConnectionFailed,
            ),
        ):
            result = await flow.async_step_reconfigure(
                {
                    "host": "192.168.1.100",
                    "port": 502,
                    "slave_id": 1,
                    CONF_WEB_PIN: "1234",
                }
            )

        assert result["type"] == "form"
        assert result["errors"]["base"] == "web_cannot_connect"

    async def test_reconfigure_passes_stored_model_hint_to_web_detection(self) -> None:
        """When a stored Navigator version exists, it must be forwarded as
        a model_hint to the web supplement detection so the correct web
        variant is tried first."""
        flow = _make_flow()
        entry = MagicMock()
        entry.data = {
            "host": "192.168.1.100",
            "port": 502,
            "slave_id": 1,
            "web_pin": "1234",
            CONF_DETECTED_NAVIGATOR_VERSION: "Navigator 2.0",
        }
        entry.title = "IDM"
        update_and_abort = MagicMock(return_value={"type": "abort", "reason": "reconfigure_successful"})

        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "_test_connection", return_value=True),
            patch.object(flow, "_async_detect_web_supplement", return_value={}) as detect_web,
            patch.object(flow, "async_update_and_abort", update_and_abort),
        ):
            await flow.async_step_reconfigure(
                {
                    "host": "192.168.1.100",
                    "port": 502,
                    "slave_id": 1,
                    CONF_WEB_PIN: "1234",
                }
            )

        detect_web.assert_awaited_once_with(
            "192.168.1.100",
            "1234",
            model_hint="Navigator 2.0",
            required=True,
        )

    async def test_reconfigure_modbus_failure_offers_web_only_fallback(self) -> None:
        """When Modbus fails during reconfigure but a web PIN is set, the
        integration must route to the modbus_failed step (web-only fallback)
        instead of showing a dead-end 'cannot_connect' error."""
        flow = _make_flow()
        entry = MagicMock()
        entry.data = {"host": "192.168.1.100", "port": 502, "slave_id": 1}
        entry.title = "IDM"
        entry.entry_id = "test-id"

        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "_test_connection", return_value=False),
            patch.object(flow, "async_step_modbus_failed", return_value={"type": "form", "step_id": "modbus_failed"}),
        ):
            result = await flow.async_step_reconfigure(
                {
                    "host": "192.168.1.100",
                    "port": 502,
                    "slave_id": 1,
                    CONF_WEB_PIN: "1234",
                }
            )

        assert result["step_id"] == "modbus_failed"

    async def test_reconfigure_modbus_failure_without_pin_shows_error(self) -> None:
        """Without a web PIN, a failed Modbus connection during reconfigure
        must still show 'cannot_connect' (no web-only fallback)."""
        flow = _make_flow()
        entry = MagicMock()
        entry.data = {"host": "192.168.1.100", "port": 502, "slave_id": 1}
        entry.title = "IDM"
        entry.entry_id = "test-id"

        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "_test_connection", return_value=False),
        ):
            result = await flow.async_step_reconfigure(
                {
                    "host": "192.168.1.100",
                    "port": 502,
                    "slave_id": 1,
                }
            )

        assert result["errors"]["base"] == "cannot_connect"


class TestConnectionDiagnostics:
    async def test_modbus_only_success_does_not_change_entry(self):
        flow = _make_flow()
        entry = _make_entry("entry-1", "192.168.1.100")
        entry.data[CONF_WEB_PIN] = ""

        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "_test_connection", return_value=_ModbusConnectionStatus.SUCCESS),
        ):
            result = await flow.async_step_diagnostics()

        assert result["type"] == "form"
        assert result["step_id"] == "diagnostics_modbus_success"
        flow.hass.config_entries.async_update_entry.assert_not_called()

    async def test_modbus_and_web_success(self):
        flow = _make_flow()
        entry = _make_entry("entry-1", "192.168.1.100")
        entry.data[CONF_WEB_PIN] = "1234"

        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "_test_connection", return_value=_ModbusConnectionStatus.SUCCESS),
            patch.object(flow, "_async_detect_web_supplement", return_value={}) as detect_web,
        ):
            result = await flow.async_step_diagnostics()

        assert result["step_id"] == "diagnostics_success"
        detect_web.assert_awaited_once_with(
            "192.168.1.100",
            "1234",
            model_hint=None,
            required=True,
        )

    async def test_modbus_failure_shows_specific_reason(self):
        flow = _make_flow()
        entry = _make_entry("entry-1", "192.168.1.100")

        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "_test_connection", return_value=_ModbusConnectionStatus.CONNECTION_REFUSED),
        ):
            result = await flow.async_step_diagnostics()

        assert result["step_id"] == "diagnostics_failed"
        assert result["errors"] == {"base": "modbus_connection_refused"}

    async def test_invalid_web_pin_shows_specific_reason(self):
        flow = _make_flow()
        entry = _make_entry("entry-1", "192.168.1.100")
        entry.data[CONF_WEB_PIN] = "0000"

        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "_test_connection", return_value=_ModbusConnectionStatus.SUCCESS),
            patch.object(
                flow,
                "_async_detect_web_supplement",
                side_effect=IdmWebAuthenticationFailed("bad pin"),
            ),
        ):
            result = await flow.async_step_diagnostics()

        assert result["step_id"] == "diagnostics_failed"
        assert result["errors"] == {"base": "invalid_web_pin"}


class TestModbusFailureRecovery:
    async def test_retry_returns_to_reconfigure_form_for_existing_entry(self):
        flow = _make_flow()
        entry = _make_entry("entry-1", "192.168.1.100")
        flow._reconfigure_entry = entry
        flow._data = {
            "name": "IDM",
            "host": "192.168.1.100",
            "port": 502,
            "slave_id": 1,
            CONF_WEB_PIN: "1234",
        }

        with patch.object(flow, "_get_reconfigure_entry", return_value=entry):
            result = await flow.async_step_modbus_failed(
                {
                    "action": "retry",
                    CONF_WEB_PIN: "1234",
                }
            )

        assert result["step_id"] == "connection"

    async def test_invalid_web_pin_can_be_corrected_in_recovery_form(self):
        flow = _make_flow()
        flow._data = {
            "name": "IDM",
            "host": "192.168.1.100",
            CONF_WEB_PIN: "0000",
        }

        with patch.object(
            flow,
            "_async_detect_web_supplement",
            side_effect=IdmWebAuthenticationFailed("bad pin"),
        ):
            result = await flow.async_step_modbus_failed(
                {
                    "action": "web_only",
                    CONF_WEB_PIN: "0000",
                }
            )

        assert result["step_id"] == "modbus_failed"
        assert result["errors"] == {CONF_WEB_PIN: "invalid_web_pin"}

    async def test_web_only_mode_is_not_created_when_web_interface_is_unreachable(self):
        flow = _make_flow()
        flow._data = {
            "name": "IDM",
            "host": "192.168.1.100",
            CONF_WEB_PIN: "1234",
        }

        with patch.object(
            flow,
            "_async_detect_web_supplement",
            side_effect=_WebSupplementConnectionFailed,
        ) as detect_web:
            result = await flow.async_step_modbus_failed(
                {
                    "action": "web_only",
                    CONF_WEB_PIN: "1234",
                }
            )

        assert result["step_id"] == "modbus_failed"
        assert result["errors"] == {"base": "web_cannot_connect"}
        detect_web.assert_awaited_once_with(
            "192.168.1.100",
            "1234",
            model_hint=None,
            required=True,
        )

    async def test_web_only_reconfigure_updates_existing_entry_and_options(self):
        flow = _make_flow()
        entry = _make_entry("entry-1", "192.168.1.100")
        entry.options = {
            CONF_HEATING_CIRCUITS: ["a", "b"],
            CONF_ZONE_COUNT: 2,
            CONF_WEB_SCAN_INTERVAL: 120,
        }
        flow._reconfigure_entry = entry
        flow._data = {
            "name": "IDM",
            "host": "192.168.1.100",
            "port": 502,
            "slave_id": 1,
            CONF_WEB_PIN: "1234",
        }

        with patch.object(flow, "_async_detect_web_supplement", return_value={}):
            recovery_result = await flow.async_step_modbus_failed(
                {
                    "action": "web_only",
                    CONF_WEB_PIN: "1234",
                }
            )
        assert recovery_result["step_id"] == "web_only_options"

        update_and_abort = MagicMock(return_value={"type": "abort", "reason": "reconfigure_successful"})
        with patch.object(flow, "async_update_and_abort", update_and_abort):
            result = await flow.async_step_web_only_options({CONF_WEB_SCAN_INTERVAL: 60})

        assert result["type"] == "abort"
        assert flow._data[CONF_WEB_ONLY] is True
        assert flow._options[CONF_HEATING_CIRCUITS] == ["a", "b"]
        assert flow._options[CONF_ZONE_COUNT] == 2
        assert flow._options[CONF_WEB_SCAN_INTERVAL] == 60
        update_and_abort.assert_called_once_with(
            entry,
            data_updates=flow._data,
            options=flow._options,
        )


def _connection_form(extra: dict[str, Any] | None = None) -> dict[str, Any]:
    """A connection form with web access requested, extended by ``extra``."""
    from custom_components.idm_heatpump.config_flow import _SETUP_WEB_ACCESS

    return {
        CONF_HOST: "192.168.1.100",
        CONF_PORT: 502,
        CONF_SLAVE_ID: 1,
        _SETUP_WEB_ACCESS: True,
        CONF_WEB_PIN: "1234",
        **(extra or {}),
    }


class TestWebOnlyFallbackKeepsWhatTheUserChose:
    """The fallback paths honour what the user decided in the form before.

    The web-only fallback skips the steps that normally carry a submitted
    value into the entry, and a retry re-shows the form from stored state.
    Nothing the user typed may disappear on either path.
    """

    async def test_web_only_setup_stores_the_typed_model_override(self):
        """No setup review follows on this path, so the override must travel with it."""
        flow = _make_flow()
        with (
            patch.object(flow, "_test_connection", return_value=_ModbusConnectionStatus.FAILED),
            patch.object(flow, "_async_detect_web_supplement", return_value={}),
        ):
            recovery = await flow.async_step_manual(
                _connection_form({CONF_NAME: "Heizraum", CONF_MODEL_OVERRIDE: MODEL_OVERRIDE_NAVIGATOR_10})
            )
            assert recovery["step_id"] == "modbus_failed"
            form = await flow.async_step_modbus_failed({"action": "web_only", CONF_WEB_PIN: "1234"})
            assert form["step_id"] == "web_only_options"
        flow.async_create_entry = MagicMock(return_value={"type": "create_entry"})

        await flow.async_step_web_only_options({CONF_WEB_SCAN_INTERVAL: 45})

        _, kwargs = flow.async_create_entry.call_args
        assert kwargs["data"][CONF_MODEL_OVERRIDE] == MODEL_OVERRIDE_NAVIGATOR_10
        assert kwargs["data"][CONF_WEB_ONLY] is True

    async def test_reconfigure_web_only_fallback_stores_the_typed_model_override(self):
        flow = _make_flow()
        entry = _make_entry("entry-1", "192.168.1.100")
        entry.options = {}
        update_and_abort = MagicMock(return_value={"type": "abort", "reason": "reconfigure_successful"})
        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "_test_connection", return_value=_ModbusConnectionStatus.FAILED),
            patch.object(flow, "_async_detect_web_supplement", return_value={}),
            patch.object(flow, "async_update_and_abort", update_and_abort),
        ):
            recovery = await flow.async_step_connection(
                _connection_form({CONF_MODEL_OVERRIDE: MODEL_OVERRIDE_NAVIGATOR_10})
            )
            assert recovery["step_id"] == "modbus_failed"
            form = await flow.async_step_modbus_failed({"action": "web_only", CONF_WEB_PIN: "1234"})
            assert form["step_id"] == "web_only_options"
            result = await flow.async_step_web_only_options({CONF_WEB_SCAN_INTERVAL: 60})

        assert result["type"] == "abort"
        data_updates = update_and_abort.call_args.kwargs["data_updates"]
        assert data_updates[CONF_MODEL_OVERRIDE] == MODEL_OVERRIDE_NAVIGATOR_10
        assert data_updates[CONF_WEB_ONLY] is True

    async def test_reconfigure_retry_offers_the_typed_model_override(self):
        """The retry re-shows the connection form with what was typed, not a reset to auto."""
        flow = _make_flow()
        entry = _make_entry("entry-1", "192.168.1.100")
        entry.data[CONF_MODEL_OVERRIDE] = MODEL_OVERRIDE_AUTO
        suggested = MagicMock(side_effect=lambda schema, values: schema)
        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "_test_connection", return_value=_ModbusConnectionStatus.FAILED),
            patch.object(flow, "add_suggested_values_to_schema", suggested),
        ):
            await flow.async_step_connection(_connection_form({CONF_MODEL_OVERRIDE: MODEL_OVERRIDE_NAVIGATOR_10}))
            retry = await flow.async_step_modbus_failed({"action": "retry", CONF_WEB_PIN: "1234"})

        assert retry["step_id"] == "connection"
        offered = suggested.call_args.args[1]
        assert offered[CONF_MODEL_OVERRIDE] == MODEL_OVERRIDE_NAVIGATOR_10
        assert offered[CONF_HOST] == "192.168.1.100"

    async def test_a_connection_form_without_the_override_field_keeps_the_stored_one(self):
        """Leaving the advanced field out is not a request to return to auto."""
        flow = _make_flow()
        entry = _make_entry("entry-1", "192.168.1.100")
        entry.data[CONF_MODEL_OVERRIDE] = MODEL_OVERRIDE_NAVIGATOR_10
        update_and_abort = MagicMock(return_value={"type": "abort", "reason": "reconfigure_successful"})
        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "_test_connection", return_value=True),
            patch.object(flow, "_async_detect_web_supplement", return_value={}),
            patch.object(flow, "async_update_and_abort", update_and_abort),
        ):
            result = await flow.async_step_connection(_connection_form())

        assert result["type"] == "abort"
        assert update_and_abort.call_args.kwargs["data_updates"][CONF_MODEL_OVERRIDE] == MODEL_OVERRIDE_NAVIGATOR_10

    @pytest.mark.parametrize(
        ("submitted", "stored", "expected"),
        [
            ({}, {CONF_MODEL_OVERRIDE: MODEL_OVERRIDE_NAVIGATOR_10}, MODEL_OVERRIDE_NAVIGATOR_10),
            ({}, {}, MODEL_OVERRIDE_AUTO),
            ({}, {CONF_MODEL_OVERRIDE: "bogus_family"}, MODEL_OVERRIDE_AUTO),
            ({CONF_MODEL_OVERRIDE: ""}, {CONF_MODEL_OVERRIDE: MODEL_OVERRIDE_NAVIGATOR_10}, MODEL_OVERRIDE_AUTO),
            (
                {CONF_MODEL_OVERRIDE: MODEL_OVERRIDE_NAVIGATOR_20},
                {CONF_MODEL_OVERRIDE: MODEL_OVERRIDE_NAVIGATOR_10},
                MODEL_OVERRIDE_NAVIGATOR_20,
            ),
        ],
    )
    def test_reconfigure_model_override_rule(self, submitted, stored, expected):
        from custom_components.idm_heatpump.config_flow_probe import _reconfigure_model_override

        assert _reconfigure_model_override(submitted, stored) == expected

    async def test_web_only_reconfigure_keeps_the_sources_of_paused_forwardings(self):
        """Paused features keep their sources while web-only mode is active (0.44.3 rule)."""
        from custom_components.idm_heatpump.const import CONF_ADVISOR_ROOM_TEMP_ENTITIES

        flow = _make_flow()
        entry = _make_entry("entry-1", "192.168.1.100")
        entry.options = {
            CONF_ROOM_TEMP_FORWARDING: False,
            CONF_ROOM_TEMP_FORWARDING_ENTITIES: {"a": ["sensor.hall"]},
            CONF_STORAGE_TEMP_FORWARDING: False,
            CONF_STORAGE_TEMP_FORWARDING_ENTITIES: {"dhw_top": "sensor.top"},
            CONF_HUMIDITY_FORWARDING: True,
            CONF_HUMIDITY_FORWARDING_ENTITY: "sensor.hum",
            CONF_ADVISOR_ROOM_TEMP_ENTITIES: {"a": "sensor.room"},
        }
        flow._reconfigure_entry = entry
        flow._data = {
            CONF_NAME: "IDM",
            CONF_HOST: "192.168.1.100",
            CONF_PORT: 502,
            CONF_SLAVE_ID: 1,
            CONF_WEB_PIN: "1234",
            CONF_WEB_ONLY: True,
        }
        update_and_abort = MagicMock(return_value={"type": "abort", "reason": "reconfigure_successful"})

        with patch.object(flow, "async_update_and_abort", update_and_abort):
            result = await flow.async_step_web_only_options({CONF_WEB_SCAN_INTERVAL: 60})

        assert result["type"] == "abort"
        options = update_and_abort.call_args.kwargs["options"]
        assert options[CONF_ROOM_TEMP_FORWARDING_ENTITIES] == {"a": ["sensor.hall"]}
        assert options[CONF_STORAGE_TEMP_FORWARDING_ENTITIES] == {"dhw_top": "sensor.top"}
        assert options[CONF_HUMIDITY_FORWARDING_ENTITY] == "sensor.hum"
        assert options[CONF_ADVISOR_ROOM_TEMP_ENTITIES] == {"a": "sensor.room"}
        # The entry itself is untouched until Home Assistant applies the update.
        assert CONF_WEB_SCAN_INTERVAL not in entry.options

    @pytest.mark.parametrize("stored_mode", [CONNECTION_MODE_MODBUS_WEB, CONNECTION_MODE_MODBUS_ONLY])
    async def test_web_only_reconfigure_returns_an_explicit_modbus_mode_to_auto(self, stored_mode):
        """The user chose web-only operation; an explicit Modbus mode would ignore that."""
        from custom_components.idm_heatpump.const import resolve_connection_mode

        flow = _make_flow()
        entry = _make_entry("entry-1", "192.168.1.100")
        entry.options = {CONF_CONNECTION_MODE: stored_mode}
        flow._reconfigure_entry = entry
        flow._data = {CONF_HOST: "192.168.1.100", CONF_WEB_PIN: "1234", CONF_WEB_ONLY: True}
        update_and_abort = MagicMock(return_value={"type": "abort", "reason": "reconfigure_successful"})

        with patch.object(flow, "async_update_and_abort", update_and_abort):
            await flow.async_step_web_only_options({CONF_WEB_SCAN_INTERVAL: 60})

        options = update_and_abort.call_args.kwargs["options"]
        assert options[CONF_CONNECTION_MODE] == CONNECTION_MODE_AUTO
        assert resolve_connection_mode(options, flow._data) == CONNECTION_MODE_WEB_ONLY
        # The stored entry is not mutated by the flow.
        assert entry.options[CONF_CONNECTION_MODE] == stored_mode

    @pytest.mark.parametrize("stored_mode", [CONNECTION_MODE_AUTO, CONNECTION_MODE_WEB_ONLY])
    async def test_web_only_reconfigure_leaves_other_modes_alone(self, stored_mode):
        flow = _make_flow()
        entry = _make_entry("entry-1", "192.168.1.100")
        entry.options = {CONF_CONNECTION_MODE: stored_mode}
        flow._reconfigure_entry = entry
        flow._data = {CONF_HOST: "192.168.1.100", CONF_WEB_PIN: "1234", CONF_WEB_ONLY: True}
        update_and_abort = MagicMock(return_value={"type": "abort", "reason": "reconfigure_successful"})

        with patch.object(flow, "async_update_and_abort", update_and_abort):
            await flow.async_step_web_only_options({CONF_WEB_SCAN_INTERVAL: 60})

        assert update_and_abort.call_args.kwargs["options"][CONF_CONNECTION_MODE] == stored_mode


class TestTestConnection:
    async def test_tcp_preflight_accepts_reachable_endpoint(self):
        flow = _make_flow()
        writer = MagicMock()
        writer.wait_closed = AsyncMock()
        with patch(
            "custom_components.idm_heatpump.config_flow_probe.asyncio.open_connection",
            return_value=(MagicMock(), writer),
        ):
            result = await IdmHeatpumpConfigFlow._test_tcp_endpoint(flow, "idm.local", 502)

        assert result is _ModbusConnectionStatus.SUCCESS
        writer.close.assert_called_once()
        writer.wait_closed.assert_awaited_once()

    async def test_tcp_preflight_reports_unknown_hostname(self):
        flow = _make_flow()
        with patch(
            "custom_components.idm_heatpump.config_flow_probe.asyncio.open_connection",
            side_effect=socket.gaierror("name not known"),
        ):
            result = await IdmHeatpumpConfigFlow._test_tcp_endpoint(flow, "unknown.invalid", 502)

        assert result is _ModbusConnectionStatus.HOST_NOT_FOUND

    async def test_tcp_preflight_reports_connection_refused(self):
        flow = _make_flow()
        with patch(
            "custom_components.idm_heatpump.config_flow_probe.asyncio.open_connection",
            side_effect=ConnectionRefusedError("connection refused"),
        ):
            result = await IdmHeatpumpConfigFlow._test_tcp_endpoint(flow, "192.168.1.100", 502)

        assert result is _ModbusConnectionStatus.CONNECTION_REFUSED

    async def test_tcp_preflight_reports_timeout(self):
        flow = _make_flow()
        with patch(
            "custom_components.idm_heatpump.config_flow_probe.asyncio.open_connection",
            side_effect=TimeoutError,
        ):
            result = await IdmHeatpumpConfigFlow._test_tcp_endpoint(flow, "192.168.1.100", 502)

        assert result is _ModbusConnectionStatus.TIMEOUT

    async def test_returns_true_on_success(self):
        flow = _make_flow()
        mock_client = AsyncMock()
        mock_client.is_connected = True
        mock_client.probe_register = AsyncMock(return_value=[0, 0])
        with patch(
            "custom_components.idm_heatpump.config_flow_probe.get_idm_client",
            return_value=mock_client,
        ):
            result = await flow._test_connection(
                {
                    "host": "192.168.1.100",
                    "port": 502,
                    "slave_id": 1,
                }
            )
        assert result is _ModbusConnectionStatus.SUCCESS
        flow._test_tcp_endpoint.assert_not_awaited()

    async def test_returns_false_on_exception(self):
        flow = _make_flow()
        mock_client = AsyncMock()
        mock_client.connect = AsyncMock(side_effect=Exception("connection refused"))
        with patch(
            "custom_components.idm_heatpump.config_flow_probe.get_idm_client",
            return_value=mock_client,
        ):
            result = await flow._test_connection(
                {
                    "host": "192.168.1.100",
                    "port": 502,
                    "slave_id": 1,
                }
            )
        assert result is _ModbusConnectionStatus.FAILED
        flow._test_tcp_endpoint.assert_awaited_once_with("192.168.1.100", 502)

    async def test_returns_false_on_test_failure(self):
        flow = _make_flow()
        mock_client = AsyncMock()
        mock_client.is_connected = True
        mock_client.probe_register = AsyncMock(return_value=None)
        with patch(
            "custom_components.idm_heatpump.config_flow_probe.get_idm_client",
            return_value=mock_client,
        ):
            result = await flow._test_connection(
                {
                    "host": "192.168.1.100",
                    "port": 502,
                    "slave_id": 1,
                }
            )
        assert result is _ModbusConnectionStatus.NO_RESPONSE

    async def test_disconnected_modbus_client_uses_tcp_check_for_specific_error(self):
        flow = _make_flow()
        flow._test_tcp_endpoint.return_value = _ModbusConnectionStatus.CONNECTION_REFUSED
        mock_client = AsyncMock()
        mock_client.is_connected = False

        with patch(
            "custom_components.idm_heatpump.config_flow_probe.get_idm_client",
            return_value=mock_client,
        ):
            result = await flow._test_connection(
                {
                    "host": "192.168.1.100",
                    "port": 502,
                    "slave_id": 1,
                }
            )

        assert result is _ModbusConnectionStatus.CONNECTION_REFUSED
        flow._test_tcp_endpoint.assert_awaited_once_with("192.168.1.100", 502)

    async def test_connection_refused_is_reported_as_modbus_disabled_or_wrong_port(self):
        flow = _make_flow()
        mock_client = AsyncMock()
        mock_client.connect = AsyncMock(side_effect=ConnectionRefusedError("connection refused"))
        with patch(
            "custom_components.idm_heatpump.config_flow_probe.get_idm_client",
            return_value=mock_client,
        ):
            result = await flow._test_connection(
                {
                    "host": "192.168.1.100",
                    "port": 502,
                    "slave_id": 1,
                }
            )

        assert result is _ModbusConnectionStatus.CONNECTION_REFUSED

    async def test_timeout_is_reported_separately(self):
        flow = _make_flow()
        mock_client = AsyncMock()
        mock_client.connect = AsyncMock(side_effect=TimeoutError("timed out"))
        with patch(
            "custom_components.idm_heatpump.config_flow_probe.get_idm_client",
            return_value=mock_client,
        ):
            result = await flow._test_connection(
                {
                    "host": "192.168.1.100",
                    "port": 502,
                    "slave_id": 1,
                }
            )

        assert result is _ModbusConnectionStatus.TIMEOUT

    async def test_disconnects_after_success(self):
        flow = _make_flow()
        mock_client = AsyncMock()
        mock_client.is_connected = True
        mock_client.probe_register = AsyncMock(return_value=[0, 0])
        with patch(
            "custom_components.idm_heatpump.config_flow_probe.get_idm_client",
            return_value=mock_client,
        ):
            await flow._test_connection(
                {
                    "host": "192.168.1.100",
                    "port": 502,
                    "slave_id": 1,
                }
            )
        mock_client.disconnect.assert_awaited_once()

    async def test_disconnects_after_exception(self):
        flow = _make_flow()
        mock_client = AsyncMock()
        mock_client.connect = AsyncMock(side_effect=Exception("connection refused"))
        with patch(
            "custom_components.idm_heatpump.config_flow_probe.get_idm_client",
            return_value=mock_client,
        ):
            await flow._test_connection(
                {
                    "host": "192.168.1.100",
                    "port": 502,
                    "slave_id": 1,
                }
            )
        mock_client.disconnect.assert_awaited_once()


class TestOptionsFlow:
    async def test_write_protection_switch_survives_the_options_submit(self):
        """A protection switched on in the options lands in the stored options."""
        from custom_components.idm_heatpump.const import (
            CONF_COMFORT_WINDOWS,
            CONF_DYNAMIC_PRICE_ENTITY,
            CONF_HEALTH_MONITOR,
            CONF_WEATHER_ENTITY,
            CONF_WRITE_PROTECTION,
        )

        flow = IdmHeatpumpOptionsFlow()
        flow.config_entry = MagicMock(title="IDM")
        flow.config_entry.options = {
            CONF_HEALTH_MONITOR: False,
            CONF_DYNAMIC_PRICE_ENTITY: "",
            CONF_WEATHER_ENTITY: "",
            CONF_COMFORT_WINDOWS: "",
            CONF_WRITE_PROTECTION: False,
        }
        await flow.async_step_init()
        result = await flow.async_step_options(
            {CONF_HEALTH_MONITOR: False, CONF_ZONE_COUNT: 0, CONF_WRITE_PROTECTION: True}
        )
        if result["type"] == "form":
            result = await flow.async_step_feature_notice({"confirm_new_features": True})
        assert result["type"] == "create_entry"
        assert result["data"][CONF_WRITE_PROTECTION] is True

    async def test_health_only_can_be_enabled_with_blank_optional_fields(self):
        flow = IdmHeatpumpOptionsFlow()
        flow.config_entry = MagicMock(title="IDM")
        flow.config_entry.options = {
            CONF_HEALTH_MONITOR: False,
            CONF_DYNAMIC_PRICE_ENTITY: "sensor.old_tariff",
            CONF_WEATHER_ENTITY: "weather.old",
            CONF_COMFORT_WINDOWS: "a,06:00,09:00,21",
        }
        await flow.async_step_init()
        result = await flow.async_step_options({CONF_HEALTH_MONITOR: True, CONF_ZONE_COUNT: 0})
        assert result["step_id"] == "feature_notice"
        result = await flow.async_step_feature_notice({"confirm_new_features": True})
        assert result["type"] == "create_entry"
        assert result["data"][CONF_HEALTH_MONITOR] is True
        for key in (CONF_DYNAMIC_PRICE_ENTITY, CONF_WEATHER_ENTITY, CONF_COMFORT_WINDOWS):
            assert result["data"][key] == ""

    def test_init(self):
        flow = IdmHeatpumpOptionsFlow()
        assert flow._options == {}

    async def test_step_init_calls_step_options(self):
        flow = IdmHeatpumpOptionsFlow()
        flow.config_entry = MagicMock()
        flow.config_entry.options = {
            CONF_SCAN_INTERVAL: 20,
            CONF_HEATING_CIRCUITS: ["a"],
            CONF_ZONE_COUNT: 0,
        }
        result = await flow.async_step_init(None)
        assert result["type"] == "menu"
        result = await flow.async_step_configuration()
        assert result["step_id"] == "init"

    async def test_step_options_no_zones_creates_entry(self):
        flow = IdmHeatpumpOptionsFlow()
        flow.config_entry = MagicMock()
        flow.config_entry.options = {}
        flow._options = {}
        result = await flow.async_step_options(
            {
                CONF_SCAN_INTERVAL: 15,
                CONF_HIDE_UNUSED: True,
                CONF_HEATING_CIRCUITS: ["a"],
                CONF_ZONE_COUNT: 0,
            }
        )
        assert result["type"] == "create_entry"

    async def test_step_options_with_zones_goes_to_zones(self):
        flow = IdmHeatpumpOptionsFlow()
        flow.config_entry = MagicMock()
        flow.config_entry.options = {}
        flow._options = {}
        with patch.object(flow, "async_step_zones", return_value={"type": "form", "step_id": "zones", "errors": {}}):
            result = await flow.async_step_options(
                {
                    CONF_SCAN_INTERVAL: 15,
                    CONF_HIDE_UNUSED: True,
                    CONF_HEATING_CIRCUITS: ["a"],
                    CONF_ZONE_COUNT: 1,
                }
            )
        assert result["step_id"] == "zones"

    async def test_knx_bridge_step_is_reachable_from_the_options_flow(self):
        """Reconfiguring an existing entry reaches the same KNX step."""
        flow = IdmHeatpumpOptionsFlow()
        flow.config_entry = MagicMock()
        flow.config_entry.title = "IDM"
        flow.config_entry.options = {}
        flow._options = {}
        result = await flow.async_step_options(
            {
                CONF_SCAN_INTERVAL: 15,
                CONF_HIDE_UNUSED: True,
                CONF_HEATING_CIRCUITS: ["a"],
                CONF_ZONE_COUNT: 0,
                CONF_KNX_BRIDGE: True,
            }
        )
        assert result["type"] == "form"
        assert result["step_id"] == "knx_bridge"

    async def test_knx_settings_survive_a_second_options_run(self):
        """Re-opening the options keeps the addresses already configured."""
        flow = IdmHeatpumpOptionsFlow()
        flow.config_entry = MagicMock()
        flow.config_entry.title = "IDM"
        flow.config_entry.options = {
            CONF_KNX_BRIDGE: True,
            CONF_KNX_BASE_ADDRESS: "3/0/0",
            CONF_KNX_GROUPS: ["solar"],
            CONF_KNX_OVERRIDES: {"outdoor_temp": "1/2/3"},
        }
        await flow.async_step_init(None)
        assert flow._options[CONF_KNX_BASE_ADDRESS] == "3/0/0"
        assert flow._options[CONF_KNX_OVERRIDES] == {"outdoor_temp": "1/2/3"}

    async def test_disabling_the_knx_bridge_keeps_the_configured_addresses(self):
        """Unlike forwarding entities, addresses are worth keeping.

        A forwarding entity that is switched off points at a sensor the user
        may remove, so the options flow clears it. Group addresses describe
        the KNX installation, not this integration, so switching the bridge
        off and on again must not cost the user their ETS mapping.
        """
        flow = IdmHeatpumpOptionsFlow()
        flow.config_entry = MagicMock()
        flow.config_entry.title = "IDM"
        flow.config_entry.options = {}
        flow._options = {
            CONF_KNX_BASE_ADDRESS: "3/0/0",
            CONF_KNX_OVERRIDES: {"outdoor_temp": "1/2/3"},
        }
        result = await flow.async_step_options(
            {
                CONF_SCAN_INTERVAL: 15,
                CONF_HIDE_UNUSED: True,
                CONF_HEATING_CIRCUITS: ["a"],
                CONF_ZONE_COUNT: 0,
                CONF_KNX_BRIDGE: False,
            }
        )
        assert result["type"] == "create_entry"
        assert result["data"][CONF_KNX_BASE_ADDRESS] == "3/0/0"
        assert result["data"][CONF_KNX_OVERRIDES] == {"outdoor_temp": "1/2/3"}

    async def test_step_zones_no_input_shows_form(self):
        flow = IdmHeatpumpOptionsFlow()
        flow._options = {CONF_ZONE_COUNT: 2}
        result = await flow.async_step_zones(None)
        assert result["type"] == "form"
        assert result["step_id"] == "zones"

    async def test_step_zones_with_input_creates_entry(self):
        flow = IdmHeatpumpOptionsFlow()
        flow._options = {CONF_ZONE_COUNT: 1}
        result = await flow.async_step_zones({"zone_0_rooms": 5})
        assert result["type"] == "create_entry"
        assert result["data"][CONF_ZONE_ROOMS] == {0: 5}

    async def test_get_options_flow(self):
        entry = MagicMock()
        options_flow = IdmHeatpumpConfigFlow.async_get_options_flow(entry)
        assert isinstance(options_flow, IdmHeatpumpOptionsFlow)


class TestConfigFlowZoneBoundaries:
    async def test_max_zones_accepted(self):
        """zone_count=10 with 10 rooms each should not error."""
        flow = _make_flow()
        flow._data = {"name": "IDM Test", "host": "192.168.1.100"}
        flow._options = {
            CONF_SCAN_INTERVAL: 10,
            CONF_HEATING_CIRCUITS: ["a"],
            CONF_ZONE_COUNT: 10,
        }
        zone_input = {f"zone_{i}_rooms": 8 for i in range(10)}
        result = await flow.async_step_zones(zone_input)
        assert result["type"] == "create_entry"
        zone_rooms = result["options"][CONF_ZONE_ROOMS]
        assert zone_rooms == {i: 8 for i in range(10)}

    async def test_zone_count_zero_skips_zones_step(self):
        """zone_count=0 creates entry directly from options step."""
        flow = _make_flow()
        flow._data = {"name": "IDM", "host": "10.0.0.1"}
        result = await flow.async_step_options(
            {
                CONF_SCAN_INTERVAL: 10,
                CONF_HIDE_UNUSED: True,
                CONF_HEATING_CIRCUITS: ["a"],
                CONF_ZONE_COUNT: 0,
            }
        )
        assert result["type"] == "create_entry"

    async def test_all_seven_heating_circuits(self):
        """Selecting all 7 circuits proceeds to entry creation."""
        flow = _make_flow()
        flow._data = {"name": "IDM", "host": "10.0.0.1"}
        result = await flow.async_step_options(
            {
                CONF_SCAN_INTERVAL: 10,
                CONF_HIDE_UNUSED: True,
                CONF_HEATING_CIRCUITS: ["a", "b", "c", "d", "e", "f", "g"],
                CONF_ZONE_COUNT: 0,
            }
        )
        assert result["type"] == "create_entry"
        assert result["options"][CONF_HEATING_CIRCUITS] == ["a", "b", "c", "d", "e", "f", "g"]

    async def test_zone_rooms_stored_correctly(self):
        flow = _make_flow()
        flow._data = {"name": "IDM", "host": "10.0.0.1"}
        flow._options = {
            CONF_SCAN_INTERVAL: 10,
            CONF_HEATING_CIRCUITS: ["a"],
            CONF_ZONE_COUNT: 3,
        }
        result = await flow.async_step_zones(
            {
                "zone_0_rooms": 1,
                "zone_1_rooms": 4,
                "zone_2_rooms": 8,
            }
        )
        assert result["type"] == "create_entry"
        assert result["options"][CONF_ZONE_ROOMS] == {0: 1, 1: 4, 2: 8}


class TestConfigFlowFullFlow:
    async def test_user_to_options_to_create_entry(self):
        """Full custom path: user → review → options → create entry."""
        flow = _make_flow()
        # Step 1: user
        with patch.object(flow, "_test_connection", return_value=True):
            step1 = await flow.async_step_manual(
                {
                    "name": "IDM Heat",
                    "host": "192.168.1.100",
                    "port": 502,
                    "slave_id": 1,
                }
            )
        assert step1["type"] == "form"
        assert step1["step_id"] == "setup_review"

        created = await flow.async_step_setup_review({"write_protection": True})
        assert created["type"] == "create_entry"
        assert created["title"] == "IDM Heat"
        assert created["options"]["write_protection"] is True

    async def test_setup_defaults_finish_without_optional_features(self):
        flow = _make_flow()
        flow._data = {"name": "IDM"}
        result = await flow.async_step_setup_review({})
        assert result["type"] == "create_entry"
        assert result["options"][CONF_SCAN_INTERVAL] == 10
        assert result["options"][CONF_HEATING_CIRCUITS] == ["a"]
        assert result["options"][CONF_ZONE_COUNT] == 0

    async def test_user_to_options_to_zones_to_create_entry(self):
        """Full happy path with zones: user → options → zones → create_entry."""
        flow = _make_flow()
        with patch.object(flow, "_test_connection", return_value=True):
            await flow.async_step_manual(
                {
                    "name": "IDM Zone",
                    "host": "192.168.1.200",
                    "port": 502,
                    "slave_id": 1,
                }
            )

        step2 = await flow.async_step_options(
            {
                CONF_SCAN_INTERVAL: 10,
                CONF_HIDE_UNUSED: False,
                CONF_HEATING_CIRCUITS: ["a"],
                CONF_ZONE_COUNT: 2,
            }
        )
        assert step2["type"] == "form"
        assert step2["step_id"] == "zones"

        step3 = await flow.async_step_zones(
            {
                "zone_0_rooms": 3,
                "zone_1_rooms": 5,
            }
        )
        assert step3["type"] == "create_entry"
        assert step3["options"][CONF_ZONE_ROOMS] == {0: 3, 1: 5}
        assert step3["options"][CONF_ZONE_COUNT] == 2


class TestOptionsFlowFull:
    async def test_options_store_solar_thermal(self):
        flow = IdmHeatpumpOptionsFlow()
        flow.config_entry = MagicMock()
        flow.config_entry.options = {
            CONF_SCAN_INTERVAL: 10,
            CONF_HEATING_CIRCUITS: ["a"],
            CONF_ZONE_COUNT: 0,
        }
        result = await flow.async_step_options(
            {
                CONF_SCAN_INTERVAL: 30,
                CONF_HIDE_UNUSED: False,
                CONF_HEATING_CIRCUITS: ["a"],
                CONF_ZONE_COUNT: 0,
                CONF_SOLAR_THERMAL: False,
            }
        )
        assert result["type"] == "create_entry"
        assert result["data"][CONF_SOLAR_THERMAL] is False

    async def test_options_change_scan_interval(self):
        flow = IdmHeatpumpOptionsFlow()
        flow.config_entry = MagicMock()
        flow.config_entry.options = {
            CONF_SCAN_INTERVAL: 10,
            CONF_HEATING_CIRCUITS: ["a"],
            CONF_ZONE_COUNT: 0,
        }
        result = await flow.async_step_options(
            {
                CONF_SCAN_INTERVAL: 30,
                CONF_HIDE_UNUSED: False,
                CONF_HEATING_CIRCUITS: ["a"],
                CONF_ZONE_COUNT: 0,
            }
        )
        assert result["type"] == "create_entry"
        assert result["data"][CONF_SCAN_INTERVAL] == 30
        assert result["data"][CONF_ROOM_TEMP_FORWARDING_ENTITIES] == {}

    async def test_options_defaults_loaded_from_entry(self):
        """async_step_init loads existing options as defaults."""
        flow = IdmHeatpumpOptionsFlow()
        flow.config_entry = MagicMock()
        flow.config_entry.options = {
            CONF_SCAN_INTERVAL: 25,
            CONF_HEATING_CIRCUITS: ["a", "b"],
            CONF_ZONE_COUNT: 1,
            CONF_HIDE_UNUSED: False,
        }
        result = await flow.async_step_init(None)
        assert result["type"] == "menu"
        result = await flow.async_step_configuration()
        assert result["type"] == "menu"
        assert result["step_id"] == "init"


class TestConfigFlowCoverageGaps:
    """Paths that only run on failure, recovery or malformed input.

    The Bronze rule ``config-flow-test-coverage`` asks for a fully covered
    config flow: every branch a user can reach while setting the integration up
    or repairing it must be exercised, not only the happy path.
    """

    def test_modbus_failed_schema_asks_for_the_web_host_behind_a_proxy(self):
        schema = _build_modbus_failed_schema({CONF_MODBUS_PROXY: True, CONF_WEB_HOST: "navigator.local"})

        assert CONF_WEB_HOST in schema.schema

    def test_modbus_failed_schema_omits_the_web_host_without_a_proxy(self):
        schema = _build_modbus_failed_schema({CONF_MODBUS_PROXY: False})

        assert CONF_WEB_HOST not in schema.schema

    def test_duplicate_check_ignores_entries_without_a_data_mapping(self):
        hass = MagicMock()
        broken = MagicMock()
        broken.entry_id = "broken"
        broken.data = None
        hass.config_entries.async_entries = MagicMock(return_value=[broken])

        assert _has_duplicate_endpoint(hass, "192.168.1.100", 502, 1, None) is False

    def test_duplicate_check_ignores_an_entry_without_a_host(self):
        """A half-written entry carries no endpoint and collides with nothing."""
        hass = MagicMock()
        hostless = _make_entry("hostless", "")
        hass.config_entries.async_entries = MagicMock(return_value=[hostless])

        assert _has_duplicate_endpoint(hass, "192.168.1.100", 502, 1, None) is False

    def test_duplicate_check_ignores_an_empty_host(self):
        hass = MagicMock()
        hass.config_entries.async_entries = MagicMock(return_value=[_make_entry("entry-1", "192.168.1.100")])

        assert _has_duplicate_endpoint(hass, "   ", 502, 1, None) is False

    def test_knx_override_without_an_address_is_rejected(self):
        with pytest.raises(InvalidGroupAddressError):
            _parse_knx_overrides("outdoor_temp =")

    def test_shared_step_bodies_require_a_concrete_flow(self):
        shared = _IdmOptionsStepsMixin()

        with pytest.raises(NotImplementedError):
            shared._flow_name_placeholder()
        with pytest.raises(NotImplementedError):
            shared._create_flow_entry()


class TestWebOnlyFallbackDuringSetup:
    """A failed Modbus check must offer web-only setup instead of dead-ending."""

    async def test_failed_modbus_with_a_pin_offers_the_web_only_form(self):
        flow = _make_flow()

        with patch.object(flow, "_test_connection", return_value=_ModbusConnectionStatus.CONNECTION_REFUSED):
            result = await flow.async_step_manual(
                {
                    "name": "IDM",
                    "host": "192.168.1.100",
                    "port": 502,
                    "setup_web_access": True,
                    CONF_WEB_PIN: "1234",
                }
            )

        assert result["step_id"] == "modbus_failed"
        assert flow._data[CONF_WEB_PIN] == "1234"
        assert flow._data[CONF_WEB_HOST] == ""

    async def test_failed_modbus_behind_a_proxy_requires_the_web_host(self):
        flow = _make_flow()

        with patch.object(flow, "_test_connection", return_value=_ModbusConnectionStatus.CONNECTION_REFUSED):
            result = await flow.async_step_manual(
                {
                    "name": "IDM",
                    "host": "192.168.1.100",
                    "port": 502,
                    "setup_web_access": True,
                    CONF_WEB_PIN: "1234",
                    CONF_MODBUS_PROXY: True,
                    CONF_WEB_HOST: "",
                }
            )

        assert result["step_id"] == "manual"
        assert result["errors"] == {CONF_WEB_HOST: "web_host_required"}

    async def test_successful_modbus_behind_a_proxy_requires_the_web_host(self):
        flow = _make_flow()

        with patch.object(flow, "_test_connection", return_value=_ModbusConnectionStatus.SUCCESS):
            result = await flow.async_step_manual(
                {
                    "name": "IDM",
                    "host": "192.168.1.100",
                    "port": 502,
                    "setup_web_access": True,
                    CONF_WEB_PIN: "1234",
                    CONF_MODBUS_PROXY: True,
                    CONF_WEB_HOST: "  ",
                }
            )

        assert result["step_id"] == "manual"
        assert result["errors"] == {CONF_WEB_HOST: "web_host_required"}

    async def test_retry_returns_to_the_setup_form(self):
        flow = _make_flow()
        flow._data = {CONF_NAME: "IDM", CONF_HOST: "192.168.1.100", CONF_WEB_PIN: "1234"}

        result = await flow.async_step_modbus_failed({"action": "retry", CONF_WEB_PIN: "1234"})

        assert result["type"] == "form"
        assert result["step_id"] == "manual"

    async def test_retry_during_reconfigure_returns_to_the_connection_step(self):
        flow = _make_flow()
        flow._data = {CONF_NAME: "IDM", CONF_HOST: "192.168.1.100"}
        flow._reconfigure_entry = _make_entry("entry-1", "192.168.1.100")

        with patch.object(flow, "async_step_connection", AsyncMock(return_value={"step_id": "connection"})) as step:
            result = await flow.async_step_modbus_failed({"action": "retry", CONF_WEB_PIN: "1234"})

        assert result["step_id"] == "connection"
        step.assert_awaited_once()

    async def test_web_only_without_a_pin_asks_for_one(self):
        flow = _make_flow()
        flow._data = {CONF_NAME: "IDM", CONF_HOST: "192.168.1.100"}

        result = await flow.async_step_modbus_failed({"action": "web_only", CONF_WEB_PIN: ""})

        assert result["step_id"] == "modbus_failed"
        assert result["errors"] == {CONF_WEB_PIN: "web_pin_required"}

    async def test_web_only_stores_the_proxy_web_host(self):
        flow = _make_flow()
        flow._data = {CONF_NAME: "IDM", CONF_HOST: "192.168.1.100", CONF_MODBUS_PROXY: True}

        with patch.object(
            flow,
            "_async_detect_web_supplement",
            return_value={CONF_DETECTED_NAVIGATOR_VERSION: "Navigator 10"},
        ):
            result = await flow.async_step_modbus_failed(
                {"action": "web_only", CONF_WEB_PIN: "1234", CONF_WEB_HOST: " navigator.local "}
            )

        assert result["step_id"] == "web_only_options"
        assert flow._data[CONF_WEB_HOST] == "navigator.local"
        assert flow._data[CONF_WEB_ONLY] is True
        assert flow._data[CONF_DETECTED_NAVIGATOR_VERSION] == "Navigator 10"

    async def test_web_only_setup_creates_the_entry_with_default_options(self):
        flow = _make_flow()
        flow._data = {CONF_NAME: "IDM", CONF_HOST: "192.168.1.100", CONF_WEB_PIN: "1234", CONF_WEB_ONLY: True}
        flow.async_create_entry = MagicMock(return_value={"type": "create_entry"})

        result = await flow.async_step_web_only_options({CONF_WEB_SCAN_INTERVAL: 45})
        assert result["type"] == "create_entry"
        _, kwargs = flow.async_create_entry.call_args
        assert kwargs["options"][CONF_WEB_ENABLED] is True
        assert kwargs["options"][CONF_WEB_SCAN_INTERVAL] == 45
        assert kwargs["options"]["feature_profile"] == "vanilla"
        assert CONF_SCAN_INTERVAL in kwargs["options"], "web-only entries still need the Modbus defaults"


class TestReconfigureValidation:
    async def test_web_setup_without_a_pin_is_rejected(self):
        flow = _make_flow()
        entry = _make_entry("entry-1", "192.168.1.100")

        with patch.object(flow, "_get_reconfigure_entry", return_value=entry):
            result = await flow.async_step_connection(
                {
                    "host": "192.168.1.100",
                    "port": 502,
                    "slave_id": 1,
                    "setup_web_access": True,
                    CONF_WEB_PIN: "",
                }
            )

        assert result["errors"] == {CONF_WEB_PIN: "web_pin_required_or_disable"}

    async def test_web_setup_behind_a_proxy_requires_the_web_host(self):
        flow = _make_flow()
        entry = _make_entry("entry-1", "192.168.1.100")

        with patch.object(flow, "_get_reconfigure_entry", return_value=entry):
            result = await flow.async_step_connection(
                {
                    "host": "192.168.1.100",
                    "port": 502,
                    "slave_id": 1,
                    "setup_web_access": True,
                    CONF_WEB_PIN: "1234",
                    CONF_MODBUS_PROXY: True,
                    CONF_WEB_HOST: "",
                }
            )

        assert result["errors"] == {CONF_WEB_HOST: "web_host_required"}

    async def test_failed_modbus_behind_a_proxy_requires_the_web_host(self):
        flow = _make_flow()
        entry = _make_entry("entry-1", "192.168.1.100")

        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "_test_connection", return_value=_ModbusConnectionStatus.CONNECTION_REFUSED),
        ):
            result = await flow.async_step_connection(
                {
                    "host": "192.168.1.100",
                    "port": 502,
                    "slave_id": 1,
                    "setup_web_access": True,
                    CONF_WEB_PIN: "1234",
                    CONF_MODBUS_PROXY: True,
                    CONF_WEB_HOST: "   ",
                }
            )

        assert result["errors"] == {CONF_WEB_HOST: "web_host_required"}

    async def test_successful_modbus_behind_a_proxy_requires_the_web_host(self):
        flow = _make_flow()
        entry = _make_entry("entry-1", "192.168.1.100")

        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "_test_connection", return_value=_ModbusConnectionStatus.SUCCESS),
        ):
            result = await flow.async_step_connection(
                {
                    "host": "192.168.1.100",
                    "port": 502,
                    "slave_id": 1,
                    "setup_web_access": True,
                    CONF_WEB_PIN: "1234",
                    CONF_MODBUS_PROXY: True,
                    CONF_WEB_HOST: "",
                }
            )

        assert result["step_id"] == "connection"
        assert result["errors"] == {CONF_WEB_HOST: "web_host_required"}


class TestDiagnosticsRepeatSteps:
    async def test_web_unavailable_is_reported_as_a_failed_diagnostics_run(self):
        flow = _make_flow()
        entry = _make_entry("entry-1", "192.168.1.100")
        entry.data[CONF_WEB_PIN] = "1234"

        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "_test_connection", return_value=_ModbusConnectionStatus.SUCCESS),
            patch.object(flow, "_async_detect_web_supplement", side_effect=_WebSupplementConnectionFailed),
        ):
            result = await flow.async_step_diagnostics()

        assert result["step_id"] == "diagnostics_failed"

    async def test_every_result_form_can_repeat_the_test(self):
        flow = _make_flow()

        with patch.object(flow, "async_step_diagnostics", AsyncMock(return_value={"step_id": "diagnostics"})) as step:
            assert (await flow.async_step_diagnostics_success())["step_id"] == "diagnostics"
            assert (await flow.async_step_diagnostics_modbus_success())["step_id"] == "diagnostics"
            assert (await flow.async_step_diagnostics_failed())["step_id"] == "diagnostics"

        assert step.await_count == 3


class TestConnectionTestFailureModes:
    async def test_tcp_preflight_reports_an_unreachable_endpoint(self):
        flow = _make_flow()
        with patch(
            "custom_components.idm_heatpump.config_flow_probe.asyncio.open_connection",
            side_effect=OSError("no route to host"),
        ):
            result = await IdmHeatpumpConfigFlow._test_tcp_endpoint(flow, "192.168.1.100", 502)

        assert result is _ModbusConnectionStatus.UNREACHABLE

    async def test_tcp_preflight_survives_a_failing_close(self):
        flow = _make_flow()
        writer = MagicMock()
        writer.wait_closed = AsyncMock(side_effect=OSError("already closed"))
        with patch(
            "custom_components.idm_heatpump.config_flow_probe.asyncio.open_connection",
            return_value=(MagicMock(), writer),
        ):
            result = await IdmHeatpumpConfigFlow._test_tcp_endpoint(flow, "192.168.1.100", 502)

        assert result is _ModbusConnectionStatus.SUCCESS

    async def _run_test_connection(self, flow, client):
        with patch("custom_components.idm_heatpump.config_flow_probe.get_idm_client", return_value=client):
            return await flow._test_connection({"host": "192.168.1.100", "port": 502, "slave_id": 1})

    async def test_reachable_tcp_without_a_modbus_connection_is_no_response(self):
        flow = _make_flow()
        client = AsyncMock()
        client.is_connected = False

        result = await self._run_test_connection(flow, client)

        assert result is _ModbusConnectionStatus.NO_RESPONSE
        flow._test_tcp_endpoint.assert_awaited_once()

    async def test_unreachable_tcp_keeps_the_preflight_reason(self):
        flow = _make_flow()
        flow._test_tcp_endpoint = AsyncMock(return_value=_ModbusConnectionStatus.CONNECTION_REFUSED)
        client = AsyncMock()
        client.is_connected = False

        result = await self._run_test_connection(flow, client)

        assert result is _ModbusConnectionStatus.CONNECTION_REFUSED

    async def test_unresolvable_host_during_the_protocol_check(self):
        flow = _make_flow()
        client = AsyncMock()
        client.connect = AsyncMock(side_effect=socket.gaierror("name not known"))

        assert await self._run_test_connection(flow, client) is _ModbusConnectionStatus.HOST_NOT_FOUND

    async def test_unreachable_endpoint_during_the_protocol_check(self):
        flow = _make_flow()
        client = AsyncMock()
        client.connect = AsyncMock(side_effect=OSError("network is unreachable"))

        assert await self._run_test_connection(flow, client) is _ModbusConnectionStatus.UNREACHABLE

    async def test_unexpected_error_with_reachable_tcp_is_a_generic_failure(self):
        flow = _make_flow()
        client = AsyncMock()
        client.connect = AsyncMock(side_effect=RuntimeError("library exploded"))

        assert await self._run_test_connection(flow, client) is _ModbusConnectionStatus.FAILED

    async def test_unexpected_error_with_unreachable_tcp_keeps_the_preflight_reason(self):
        flow = _make_flow()
        flow._test_tcp_endpoint = AsyncMock(return_value=_ModbusConnectionStatus.TIMEOUT)
        client = AsyncMock()
        client.connect = AsyncMock(side_effect=RuntimeError("library exploded"))

        assert await self._run_test_connection(flow, client) is _ModbusConnectionStatus.TIMEOUT

    async def test_a_failing_disconnect_does_not_break_the_result(self):
        flow = _make_flow()
        client = AsyncMock()
        client.is_connected = True
        client.probe_register = AsyncMock(return_value=[0, 0])
        client.disconnect = AsyncMock(side_effect=Exception("already gone"))

        assert await self._run_test_connection(flow, client) is _ModbusConnectionStatus.SUCCESS


class TestWebSupplementDetection:
    async def test_a_rejected_pin_is_raised_to_the_caller(self):
        flow = _make_flow()

        with (
            patch(
                "custom_components.idm_heatpump.config_flow_probe.async_read_web_supplement",
                AsyncMock(side_effect=IdmWebAuthenticationFailed("nope")),
            ),
            pytest.raises(IdmWebAuthenticationFailed),
        ):
            await flow._async_detect_web_supplement("192.168.1.100", "1234")

    async def test_an_optional_detection_failure_is_swallowed(self):
        flow = _make_flow()

        with patch(
            "custom_components.idm_heatpump.config_flow_probe.async_read_web_supplement",
            AsyncMock(side_effect=OSError("unreachable")),
        ):
            assert await flow._async_detect_web_supplement("192.168.1.100", "1234") == {}

    async def test_a_required_detection_failure_is_reported(self):
        flow = _make_flow()

        with (
            patch(
                "custom_components.idm_heatpump.config_flow_probe.async_read_web_supplement",
                AsyncMock(side_effect=OSError("unreachable")),
            ),
            pytest.raises(_WebSupplementConnectionFailed),
        ):
            await flow._async_detect_web_supplement("192.168.1.100", "1234", required=True)

    async def test_a_missing_snapshot_is_optional_by_default(self):
        flow = _make_flow()

        with patch(
            "custom_components.idm_heatpump.config_flow_probe.async_read_web_supplement",
            AsyncMock(return_value=None),
        ):
            assert await flow._async_detect_web_supplement("192.168.1.100", "1234") == {}

    async def test_a_missing_snapshot_fails_a_required_detection(self):
        flow = _make_flow()

        with (
            patch(
                "custom_components.idm_heatpump.config_flow_probe.async_read_web_supplement",
                AsyncMock(return_value=None),
            ),
            pytest.raises(_WebSupplementConnectionFailed),
        ):
            await flow._async_detect_web_supplement("192.168.1.100", "1234", required=True)


async def test_external_power_forwarding_option_step_keeps_selected_sources() -> None:
    flow = _make_flow()
    flow._data = {"name": "IDM Test", "host": "192.168.1.100"}
    flow._options = {CONF_HEATING_CIRCUITS: ["a"], CONF_EXTERNAL_POWER_FORWARDING: True}
    schema = _build_external_power_forwarding_schema(flow._options)
    assert schema is not None

    form = await flow.async_step_external_power_forwarding()
    assert form["type"] == "form"
    assert form["step_id"] == "external_power_forwarding"

    result = await flow.async_step_external_power_forwarding(
        {
            "external_power_forwarding_pv_production": " sensor.pv_power ",
            "external_power_forwarding_battery_soc": "sensor.battery_soc",
            CONF_EXTERNAL_POWER_BATTERY_SIGN: "invert",
        }
    )
    assert result["step_id"] == "feature_notice"
    result = await flow.async_step_feature_notice({"confirm_new_features": True})
    assert result["type"] == "create_entry"
    assert result["options"][CONF_EXTERNAL_POWER_FORWARDING_ENTITIES] == {
        "pv_production": "sensor.pv_power",
        "battery_soc": "sensor.battery_soc",
    }
    assert result["options"][CONF_EXTERNAL_POWER_BATTERY_SIGN] == "invert"


async def test_external_power_forwarding_option_step_stores_grid_meter_and_sign() -> None:
    flow = _make_flow()
    flow._data = {"name": "IDM Test", "host": "192.168.1.100"}
    flow._options = {CONF_HEATING_CIRCUITS: ["a"], CONF_EXTERNAL_POWER_FORWARDING: True}

    result = await flow.async_step_external_power_forwarding(
        {
            "external_power_forwarding_grid_power": "sensor.grid_power",
            "external_power_forwarding_pv_production": "sensor.pv_power",
            CONF_EXTERNAL_POWER_GRID_SIGN: "export",
        }
    )
    assert result["step_id"] == "feature_notice"
    result = await flow.async_step_feature_notice({"confirm_new_features": True})
    assert result["type"] == "create_entry"
    assert result["options"][CONF_EXTERNAL_POWER_FORWARDING_ENTITIES] == {
        "grid_power": "sensor.grid_power",
        "pv_production": "sensor.pv_power",
    }
    assert result["options"][CONF_EXTERNAL_POWER_GRID_SIGN] == "export"
    assert result["options"][CONF_EXTERNAL_POWER_BATTERY_SIGN] == "as_is"


@pytest.mark.parametrize(
    ("extra_fields", "used"),
    [
        # Without an explicit surplus source the grid meter derives it.
        ({"external_power_forwarding_house_consumption": "sensor.house"}, True),
        # Explicit surplus keeps the surplus register, and a PV production
        # source lets the grid meter derive house consumption.
        (
            {
                "external_power_forwarding_pv_surplus": "sensor.net",
                "external_power_forwarding_pv_production": "sensor.pv",
            },
            True,
        ),
        # Explicit surplus and house leave the grid meter nothing to derive.
        (
            {
                "external_power_forwarding_pv_surplus": "sensor.net",
                "external_power_forwarding_house_consumption": "sensor.house",
            },
            False,
        ),
        # Without a PV production source the house derivation cannot run either.
        ({"external_power_forwarding_pv_surplus": "sensor.net"}, False),
    ],
)
async def test_external_power_step_rejects_unused_grid_meter(extra_fields, used: bool) -> None:
    flow = _make_flow()
    flow._data = {"name": "IDM Test", "host": "192.168.1.100"}
    flow._options = {CONF_HEATING_CIRCUITS: ["a"], CONF_EXTERNAL_POWER_FORWARDING: True}

    result = await flow.async_step_external_power_forwarding(
        {"external_power_forwarding_grid_power": "sensor.grid_power", **extra_fields}
    )
    if used:
        assert result["step_id"] == "feature_notice"
    else:
        assert result["type"] == "form"
        assert result["step_id"] == "external_power_forwarding"
        assert result["errors"] == {"base": "grid_power_unused"}


class TestExternalPowerForwardingIntervalRemoved:
    """External power forwarding has no interval option (0.28.4).

    Some Navigator firmwares drop GLT RAM inputs about ten seconds after the
    last write (#493), so an interval of 30 s and above can never keep them
    present. The forwarder refreshed at a fixed cadence and never read the
    option, while the options page and the guided flow kept offering it as a
    "fallback cycle" up to 0.28.3. Issue #471's rule still holds — a guided
    detail key has to exist on the options page — because the key left both.
    """

    def test_field_is_gone_from_the_options_page(self):
        defaults = _marker_defaults(_build_options_schema({}).schema["features"])
        assert _LEGACY_OPTION_KEYS == ("external_power_forwarding_interval",)
        for key in _LEGACY_OPTION_KEYS:
            assert key not in defaults
        # The feature toggle itself is still offered.
        assert CONF_EXTERNAL_POWER_FORWARDING in defaults

    async def test_stored_value_is_dropped_when_the_options_are_saved(self):
        flow = IdmHeatpumpOptionsFlow()
        flow.config_entry = MagicMock()
        flow.config_entry.options = {
            CONF_SCAN_INTERVAL: 10,
            CONF_HEATING_CIRCUITS: ["a"],
            CONF_ZONE_COUNT: 0,
            "external_power_forwarding_interval": 3600,
        }
        result = await flow.async_step_options(
            {
                CONF_SCAN_INTERVAL: 30,
                CONF_HIDE_UNUSED: False,
                CONF_HEATING_CIRCUITS: ["a"],
                CONF_ZONE_COUNT: 0,
            }
        )
        assert result["type"] == "create_entry"
        assert "external_power_forwarding_interval" not in result["data"]
        assert result["data"][CONF_SCAN_INTERVAL] == 30


class TestFlowFieldLabelCoverage:
    """Every field a flow can show must carry a label in all three files.

    The guided flow resolves its detail keys against the options schema (the
    #471 regression test); this walks the other direction — every key of the
    options page (top level and each section), of each optional follow-up
    step and of each config-flow form must be labeled in strings, en and de,
    or Home Assistant renders the raw key. Found the 17 AI fields unlabeled
    on the options page while the guided pages were fine (2026-10-12).
    """

    @staticmethod
    def _names(schema: vol.Schema) -> set[str]:
        return {str(getattr(marker, "key", getattr(marker, "schema", marker))) for marker in schema.schema}

    def test_options_page_fields_are_labeled(self) -> None:
        schema = _build_options_schema({})
        section_keys: dict[str, set[str]] = {}
        top_keys: set[str] = set()
        for marker in schema.schema:
            name = str(getattr(marker, "key", getattr(marker, "schema", marker)))
            if name in _OPTIONS_SECTION_KEYS:
                nested = schema.schema[marker].schema
                if not isinstance(nested, dict):
                    nested = nested.schema
                section_keys[name] = self._names(vol.Schema(nested))
            else:
                top_keys.add(name)

        for path in TRANSLATION_FILES:
            step = json.loads(path.read_text(encoding="utf-8"))["options"]["step"]["options"]
            top = set(step.get("data", {}))
            sections = {sec: set(body.get("data", {})) for sec, body in step.get("sections", {}).items()}
            for key in top_keys:
                assert key in top, f"{path.name}: options field {key} has no label"
            for sec, keys in section_keys.items():
                for key in keys:
                    assert key in (sections.get(sec) or set()) or key in top, (
                        f"{path.name}: options section field {sec}.{key} has no label"
                    )

    @pytest.mark.parametrize(
        ("builder", "step_id", "zone_count"),
        [
            (_build_zones_schema, "zones", 2),
            (_build_room_temp_forwarding_schema, "room_temp_forwarding", 0),
            (_build_humidity_forwarding_schema, "humidity_forwarding", 0),
            (_build_storage_temp_forwarding_schema, "storage_temp_forwarding", 0),
            (_build_external_power_forwarding_schema, "external_power_forwarding", 0),
            (_build_knx_bridge_schema, "knx_bridge", 0),
        ],
    )
    def test_optional_step_fields_are_labeled(self, builder, step_id: str, zone_count: int) -> None:
        schema = builder({}, zone_count) if step_id == "zones" else builder({})
        keys = self._names(schema)
        for path in TRANSLATION_FILES:
            data = json.loads(path.read_text(encoding="utf-8"))["options"]["step"].get(step_id, {}).get("data", {})
            missing = keys - set(data)
            assert not missing, f"{path.name}: options step {step_id} fields without label: {sorted(missing)}"

    @pytest.mark.parametrize(
        ("schema", "step_id"),
        [
            (flow_module.STEP_USER_DATA_SCHEMA, "manual"),
            (flow_module.STEP_RECONFIGURE_SCHEMA, "connection"),
            (_build_setup_review_schema({}), "setup_review"),
            (_build_modbus_failed_schema({}), "modbus_failed"),
        ],
    )
    def test_config_step_fields_are_labeled(self, schema, step_id: str) -> None:
        keys = self._names(schema)
        for path in TRANSLATION_FILES:
            data = json.loads(path.read_text(encoding="utf-8"))["config"]["step"].get(step_id, {}).get("data", {})
            missing = keys - set(data)
            assert not missing, f"{path.name}: config step {step_id} fields without label: {sorted(missing)}"


@pytest.mark.parametrize("role", flow_module._EXTERNAL_POWER_KEYS)
def test_configured_power_source_is_suggested_and_can_be_omitted_to_clear(role):
    options = {CONF_EXTERNAL_POWER_FORWARDING_ENTITIES: {role: "sensor.previous"}}
    schema = _build_external_power_forwarding_schema(options)
    marker = next(marker for marker in schema.schema if marker.schema == f"external_power_forwarding_{role}")
    assert marker.default is vol.UNDEFINED
    assert marker.description["suggested_value"] == "sensor.previous"
    submitted = schema({})
    assert f"external_power_forwarding_{role}" not in submitted
    flow_module._store_external_power_forwarding_entities(options, submitted)
    assert options[CONF_EXTERNAL_POWER_FORWARDING_ENTITIES] == {}


def _only_marker(schema: vol.Schema, name: str):
    return next(marker for marker in schema.schema if marker.schema == name)


def test_a_configured_advisor_room_source_is_suggested_and_can_be_cleared():
    from custom_components.idm_heatpump.config_flow import _build_advisor_room_sources_schema
    from custom_components.idm_heatpump.const import CONF_ADVISOR_ROOM_TEMP_ENTITIES

    options = {CONF_HEATING_CIRCUITS: ["a", "d"], CONF_ADVISOR_ROOM_TEMP_ENTITIES: {"d": "sensor.hall"}}
    schema = _build_advisor_room_sources_schema(options)
    marker = _only_marker(schema, "advisor_room_temp_d")
    assert marker.default is vol.UNDEFINED
    assert marker.description["suggested_value"] == "sensor.hall"

    # The user empties the picker: the frontend omits the field.
    _store_advisor_room_temp_entities(options, schema({}))
    assert options[CONF_ADVISOR_ROOM_TEMP_ENTITIES] == {}


def test_a_configured_humidity_source_is_suggested_and_can_be_cleared():
    options = {CONF_HUMIDITY_FORWARDING_ENTITY: "sensor.hum"}
    schema = _build_humidity_forwarding_schema(options)
    marker = _only_marker(schema, CONF_HUMIDITY_FORWARDING_ENTITY)
    assert marker.default is vol.UNDEFINED
    assert marker.description["suggested_value"] == "sensor.hum"

    # An untouched picker submits the suggested value and keeps the source...
    _store_humidity_forwarding_entity(options, {CONF_HUMIDITY_FORWARDING_ENTITY: "sensor.hum"})
    assert options[CONF_HUMIDITY_FORWARDING_ENTITY] == "sensor.hum"
    # ...an emptied one is omitted — validation adds nothing back — and clears it.
    submitted = schema({})
    assert CONF_HUMIDITY_FORWARDING_ENTITY not in submitted
    _store_humidity_forwarding_entity(options, submitted)
    assert options[CONF_HUMIDITY_FORWARDING_ENTITY] == ""


def test_a_configured_storage_source_is_suggested_and_can_be_cleared():
    options = {CONF_STORAGE_TEMP_FORWARDING_ENTITIES: {"dhw_top": "sensor.top", "dhw_bottom": "sensor.bottom"}}
    schema = _build_storage_temp_forwarding_schema(options)
    marker = _only_marker(schema, "storage_temp_forwarding_dhw_top")
    assert marker.default is vol.UNDEFINED
    assert marker.description["suggested_value"] == "sensor.top"

    # The user clears only the top sensor and leaves the bottom one untouched:
    # the cleared field is omitted, the other comes back as submitted.
    cleared = schema({})
    assert "storage_temp_forwarding_dhw_top" not in cleared
    _store_storage_temp_forwarding_entities(options, {**cleared, "storage_temp_forwarding_dhw_bottom": "sensor.bottom"})
    assert options[CONF_STORAGE_TEMP_FORWARDING_ENTITIES] == {"dhw_bottom": "sensor.bottom"}


@pytest.mark.parametrize(
    ("area", "submitted", "expected"),
    [
        ("energy", {}, {CONF_DYNAMIC_PRICE_ENTITY: "", CONF_ADVISOR_PV_FORECAST_ENTITY: ""}),
        (
            "energy",
            {CONF_DYNAMIC_PRICE_ENTITY: "sensor.tariff", CONF_ADVISOR_PV_FORECAST_ENTITY: "sensor.pv"},
            {CONF_DYNAMIC_PRICE_ENTITY: "sensor.tariff", CONF_ADVISOR_PV_FORECAST_ENTITY: "sensor.pv"},
        ),
        ("advice", {"building": {}}, {CONF_WEATHER_ENTITY: ""}),
        (
            "advice",
            {"building": {CONF_WEATHER_ENTITY: "weather.home"}},
            {CONF_WEATHER_ENTITY: "weather.home"},
        ),
        ("advice", {"provider": {}}, {CONF_AI_TASK_ENTITY: ""}),
        ("advice", {"provider": {CONF_AI_TASK_ENTITY: "ai_task.report"}}, {CONF_AI_TASK_ENTITY: "ai_task.report"}),
    ],
)
def test_an_omitted_feature_entity_picker_in_a_submitted_area_is_cleared(area, submitted, expected):
    """Omitting a picker means the user cleared it; a submitted value is kept."""
    from custom_components.idm_heatpump.config_flow_options import _apply_area

    stored = {
        CONF_DYNAMIC_PRICE_ENTITY: "sensor.old",
        CONF_ADVISOR_PV_FORECAST_ENTITY: "sensor.old",
        CONF_WEATHER_ENTITY: "weather.old",
        CONF_AI_TASK_ENTITY: "ai_task.old",
    }
    candidate, errors = _apply_area(area, stored, submitted)

    assert errors == {}
    for key, value in expected.items():
        assert candidate[key] == value


@pytest.mark.parametrize("cleared", [None, "", "   "])
def test_cleared_battery_mapping_does_not_become_none_entity_and_keeps_other_sources(cleared):
    options = {CONF_EXTERNAL_POWER_FORWARDING_ENTITIES: {"battery_soc": "sensor.old", "pv_surplus": "sensor.pv"}}
    flow_module._store_external_power_forwarding_entities(
        options,
        {
            "external_power_forwarding_battery_soc": cleared,
            "external_power_forwarding_pv_surplus": "sensor.pv",
        },
    )
    assert options[CONF_EXTERNAL_POWER_FORWARDING_ENTITIES] == {"pv_surplus": "sensor.pv"}


async def test_advisor_room_sources_step_stores_the_mapping():
    """The step appears for advisor plants and stores a cleaned circuit map."""
    from custom_components.idm_heatpump.config_flow import (
        _build_advisor_room_sources_schema,
        _store_advisor_room_temp_entities,
    )
    from custom_components.idm_heatpump.const import CONF_ADVISOR_ROOM_TEMP_ENTITIES, CONF_PREDICTIVE_ADVISOR

    schema = _build_advisor_room_sources_schema({CONF_HEATING_CIRCUITS: ["a", "d"]})
    markers = {marker.schema: marker for marker in schema.schema}
    assert markers["advisor_room_temp_a"].default is vol.UNDEFINED
    assert markers["advisor_room_temp_d"].default is vol.UNDEFINED

    options: dict[str, object] = {CONF_HEATING_CIRCUITS: ["a", "d"]}
    _store_advisor_room_temp_entities(options, {"advisor_room_temp_a": " sensor.room ", "advisor_room_temp_d": ""})
    assert options[CONF_ADVISOR_ROOM_TEMP_ENTITIES] == {"a": "sensor.room"}

    flow = _make_flow()
    flow._data = {"name": "IDM Test", "host": "192.0.2.10"}
    result = await flow.async_step_options(
        {
            CONF_SCAN_INTERVAL: 10,
            CONF_HIDE_UNUSED: True,
            CONF_HEATING_CIRCUITS: ["a"],
            CONF_ZONE_COUNT: 0,
            CONF_WEB_ENABLED: True,
            CONF_WEB_SCAN_INTERVAL: 30,
            CONF_PREDICTIVE_ADVISOR: True,
        }
    )
    assert result["type"] == "form"
    assert result["step_id"] == "advisor_room_sources"

    submitted = await flow.async_step_advisor_room_sources({"advisor_room_temp_a": "sensor.room_a"})
    assert submitted["type"] != "form" or submitted["step_id"] != "advisor_room_sources"
    assert flow._options[CONF_ADVISOR_ROOM_TEMP_ENTITIES] == {"a": "sensor.room_a"}


async def test_advisor_room_sources_step_is_skipped_without_the_advisor():
    from custom_components.idm_heatpump.const import CONF_PREDICTIVE_ADVISOR

    flow = _make_flow()
    flow._data = {"name": "IDM Test", "host": "192.0.2.10"}
    result = await flow.async_step_options(
        {
            CONF_SCAN_INTERVAL: 10,
            CONF_HIDE_UNUSED: True,
            CONF_HEATING_CIRCUITS: ["a"],
            CONF_ZONE_COUNT: 0,
            CONF_WEB_ENABLED: True,
            CONF_WEB_SCAN_INTERVAL: 30,
            CONF_PREDICTIVE_ADVISOR: False,
        }
    )
    assert result["type"] != "form" or result["step_id"] != "advisor_room_sources"


class TestPlantTopologyDetection:
    """Live plant detection during the connection test and the review step."""

    @staticmethod
    def _model_info(**overrides):
        from idm_heatpump import MODEL_NAVIGATOR_10, IdmModelInfo

        values = {
            "model_name": MODEL_NAVIGATOR_10,
            "active_heating_circuits": ["A", "C", "D"],
            "zone_modules": 2,
            "has_solar": True,
            "has_isc": False,
            "has_pv": True,
            "has_cascade": True,
            "firmware_version": 20.23,
        }
        values.update(overrides)
        return IdmModelInfo(**values)

    @staticmethod
    def _client_with(model_info):
        client = AsyncMock()
        client.is_connected = True
        client.probe_register = AsyncMock(return_value=[0, 0])
        client.detect_model = AsyncMock(return_value=model_info)
        return client

    async def test_connection_test_reads_plant_topology(self):
        flow = _make_flow()
        client = self._client_with(self._model_info())
        with patch(
            "custom_components.idm_heatpump.config_flow_probe.get_idm_client",
            return_value=client,
        ):
            result = await flow._test_connection({"host": "192.168.1.100", "port": 502, "slave_id": 1})

        assert result is _ModbusConnectionStatus.SUCCESS
        assert flow._detected_plant == {
            "model": flow._detected_plant["model"],
            "circuits": ["a", "c", "d"],
            "zone_count": 2,
            "cascade": True,
            "firmware": 20.23,
        }
        client.detect_model.assert_awaited_once()

    async def test_connection_test_survives_detection_failure(self):
        flow = _make_flow()
        client = self._client_with(self._model_info())
        client.detect_model = AsyncMock(side_effect=TimeoutError("probe timed out"))
        with patch(
            "custom_components.idm_heatpump.config_flow_probe.get_idm_client",
            return_value=client,
        ):
            result = await flow._test_connection({"host": "192.168.1.100", "port": 502, "slave_id": 1})

        assert result is _ModbusConnectionStatus.SUCCESS
        assert flow._detected_plant is None

    async def test_detection_rejects_implausible_answers(self):
        flow = _make_flow()
        client = self._client_with(self._model_info(active_heating_circuits=[], zone_modules=None))
        with patch(
            "custom_components.idm_heatpump.config_flow_probe.get_idm_client",
            return_value=client,
        ):
            await flow._test_connection({"host": "192.168.1.100", "port": 502, "slave_id": 1})

        assert flow._detected_plant is None

    async def test_setup_review_shows_detected_plant(self):
        flow = _make_flow()
        flow._detected_plant = {
            "model": "Navigator 10",
            "circuits": ["a", "c", "d"],
            "zone_count": 2,
            "cascade": True,
            "firmware": 20.23,
        }
        captured: dict[str, Any] = {}
        original_show_form = flow.async_show_form

        def _capture(**kwargs: Any) -> dict[str, Any]:
            captured.update(kwargs)
            return original_show_form(**kwargs)

        with patch.object(flow, "async_show_form", side_effect=_capture):
            result = await flow.async_step_setup_review(None)

        assert result["step_id"] == "setup_review"
        summary = captured["description_placeholders"]["plant"]
        assert "Navigator 10" in summary
        assert "A, C, D" in summary
        assert "2 zone modules" in summary
        assert "cascade" in summary

    async def test_setup_review_without_detection_says_not_detected(self):
        flow = _make_flow()
        flow._detected_plant = None
        captured: dict[str, Any] = {}
        original_show_form = flow.async_show_form

        def _capture(**kwargs: Any) -> dict[str, Any]:
            captured.update(kwargs)
            return original_show_form(**kwargs)

        with patch.object(flow, "async_show_form", side_effect=_capture):
            await flow.async_step_setup_review(None)

        assert captured["description_placeholders"]["plant"] == "not detected"

    async def test_setup_finishes_with_detected_topology(self):
        flow = _make_flow()
        flow._detected_plant = {
            "model": "Navigator 10",
            "circuits": ["a", "c", "d"],
            "zone_count": 2,
            "cascade": True,
            "firmware": None,
        }
        flow._data = {"name": "IDM"}
        result = await flow.async_step_setup_review({"model_override": "auto"})
        assert result["type"] == "create_entry"
        assert flow._options[CONF_HEATING_CIRCUITS] == ["a", "c", "d"]
        assert flow._options[CONF_ZONE_COUNT] == 2
        assert flow._options[CONF_ENABLE_CASCADE] is True

    async def test_setup_seeds_detected_topology(self):
        flow = _make_flow()
        flow._detected_plant = {
            "model": "Navigator 10",
            "circuits": ["a"],
            "zone_count": 0,
            "cascade": False,
            "firmware": None,
        }
        with (
            patch.object(flow, "_new_features_enabled", return_value=False),
            patch.object(flow, "_create_flow_entry", return_value="created") as create,
        ):
            result = await flow.async_step_setup_review({"model_override": "auto"})

        assert result == "created"
        assert flow._options[CONF_HEATING_CIRCUITS] == ["a"]
        assert flow._options[CONF_ZONE_COUNT] == 0
        create.assert_called_once()

    async def test_missing_detection_keeps_safe_defaults(self):
        flow = _make_flow()
        with (
            patch.object(flow, "_new_features_enabled", return_value=False),
            patch.object(flow, "_create_flow_entry", return_value="created"),
        ):
            await flow.async_step_setup_review({"model_override": "auto"})

        assert flow._options[CONF_HEATING_CIRCUITS] == ["a"]
        assert flow._options[CONF_ZONE_COUNT] == 0

    async def test_setup_adds_required_circuit_a(self):
        flow = _make_flow()
        flow._detected_plant = {
            "model": "Navigator 10",
            "circuits": ["b", "e"],
            "zone_count": 1,
            "cascade": False,
            "firmware": None,
        }
        flow._data = {"name": "IDM"}
        result = await flow.async_step_setup_review({"model_override": "auto"})
        assert result["type"] == "create_entry"
        assert flow._options[CONF_HEATING_CIRCUITS] == ["a", "b", "e"]
        assert flow._options[CONF_ZONE_COUNT] == 1


class TestPlantModelSelection:
    """The heat-pump model is picked as series, then model; reports take it over."""

    @staticmethod
    def _review_flow(web_model=None):
        flow = _make_flow()
        flow._data = {"name": "IDM Test", "host": "192.168.1.100"}
        flow._web_heatpump_model = web_model
        return flow

    @staticmethod
    def _form(step_id):
        return {"type": "form", "step_id": step_id, "errors": {}}

    async def test_review_offers_the_series_and_nothing_is_forced(self):
        flow = self._review_flow()
        with patch.object(flow, "async_show_form", return_value=self._form("setup_review")) as form:
            await flow.async_step_setup_review()
        schema = form.call_args.kwargs["data_schema"]
        assert _marker_defaults(schema)["plant_model_family"] == "none"
        assert "plant_model" not in _marker_defaults(schema)

    async def test_a_series_without_a_known_model_asks_for_the_model_first(self):
        flow = self._review_flow()
        with patch.object(flow, "async_show_form", return_value=self._form("plant_model")) as form:
            result = await flow.async_step_setup_review({"plant_model_family": "AERO ALM"})
        assert result["step_id"] == "plant_model"
        assert _marker_defaults(form.call_args.kwargs["data_schema"]) == {"plant_model": "AERO ALM 2-8"}
        flow._options = {}

        result = await flow.async_step_plant_model({"plant_model": "AERO ALM 6-15"})
        assert result["type"] == "create_entry"
        assert flow._options["plant_model"] == "AERO ALM 6-15"
        assert flow._data[CONF_MODEL_OVERRIDE] == MODEL_OVERRIDE_AUTO

    async def test_a_reported_model_of_the_same_series_needs_no_extra_step(self):
        flow = self._review_flow(web_model="aero alm6-15")
        with patch.object(flow, "async_show_form", return_value=self._form("setup_review")) as form:
            await flow.async_step_setup_review()
        assert _marker_defaults(form.call_args.kwargs["data_schema"])["plant_model_family"] == "AERO ALM"
        result = await flow.async_step_setup_review({"plant_model_family": "AERO ALM"})
        assert result["type"] == "create_entry"
        assert flow._options["plant_model"] == "AERO ALM 6-15"

    @pytest.mark.parametrize("family", ["none", "bogus"])
    async def test_no_series_stores_no_model(self, family):
        flow = self._review_flow(web_model="AERO ALM 6-15")
        with patch.object(flow, "async_step_options", side_effect=AsyncMock()):
            await flow.async_step_setup_review({"plant_model_family": family})
        # An unknown value is not a series either, so nothing is forced.
        assert flow._options["plant_model"] == ""

    async def test_another_series_still_asks_for_the_model(self):
        flow = self._review_flow(web_model="aero alm6-15")
        with (
            patch.object(flow, "async_show_form", return_value=self._form("plant_model")) as form,
            patch.object(flow, "_create_flow_entry") as options_step,
        ):
            await flow.async_step_setup_review({"plant_model_family": "TERRA SWM"})
            await flow.async_step_plant_model({"plant_model": "TERRA SWM 6-17"})
        assert _marker_defaults(form.call_args.kwargs["data_schema"]) == {"plant_model": "TERRA SWM 3-13"}
        options_step.assert_called_once()
        assert flow._options["plant_model"] == "TERRA SWM 6-17"

    async def test_another_model_asks_for_text_and_rejects_what_the_report_cannot_carry(self):
        flow = self._review_flow()
        with patch.object(flow, "async_show_form", return_value=self._form("plant_model_other")) as form:
            await flow.async_step_setup_review({"plant_model_family": "other"})
        assert form.call_args.kwargs["step_id"] == "plant_model_other"
        assert _marker_defaults(form.call_args.kwargs["data_schema"]) == {"plant_model_other": ""}

        async def options_step():
            return self._form("options")

        with (
            patch.object(flow, "async_step_options", side_effect=options_step) as options,
            patch.object(flow, "async_show_form", return_value=self._form("plant_model_other")) as form,
        ):
            await flow.async_step_plant_model_other({"plant_model_other": "bad\x00char"})
            assert form.call_args.kwargs["errors"] == {"plant_model_other": "plant_model_invalid"}
            options.assert_not_awaited()
            await flow.async_step_plant_model_other({"plant_model_other": "  IDM   Custom 9 "})
        assert flow._options["plant_model"] == "IDM Custom 9"

    async def test_the_same_series_preselects_the_stored_model_and_keeping_it_changes_nothing(self):
        flow = _make_flow()
        entry = MagicMock(options={"plant_model": "TERRA SWM 3-13"})
        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "async_show_form", return_value=self._form("plant_model")) as form,
            patch.object(flow, "async_update_and_abort", return_value={"type": "abort"}) as save,
        ):
            await flow.async_step_plant_model_family({"plant_model_family": "TERRA SWM"})
            assert _marker_defaults(form.call_args.kwargs["data_schema"]) == {"plant_model": "TERRA SWM 3-13"}
            await flow.async_step_plant_model({"plant_model": "terra swm 3-13"})
        assert save.call_args.kwargs["options"] == {"plant_model": "TERRA SWM 3-13"}

    async def test_an_unlisted_model_is_saved_again_when_no_new_text_comes(self):
        flow = _make_flow()
        entry = MagicMock(options={"plant_model": "My old IDM 2011"})
        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "async_show_form", return_value=self._form("plant_model_other")),
            patch.object(flow, "async_update_and_abort", return_value={"type": "abort"}) as save,
        ):
            await flow.async_step_plant_model_family({"plant_model_family": "other"})
            await flow.async_step_plant_model({})
        assert save.call_args.kwargs["options"] == {"plant_model": "My old IDM 2011"}

    async def test_reconfigure_menu_lists_the_model_and_dispatches_to_its_series_step(self):
        flow = _make_flow()
        entry = MagicMock(options={"plant_model": "TERRA SWM 3-13", "unrelated": 1})
        with patch.object(flow, "_get_reconfigure_entry", return_value=entry):
            result = await flow.async_step_reconfigure()
            assert "plant_model_family" in result["menu_options"]
            with patch.object(flow, "async_show_form", return_value=self._form("plant_model_family")) as form:
                await flow.async_step_reconfigure({"next_step_id": "plant_model_family"})
        assert form.call_args.kwargs["step_id"] == "plant_model_family"
        assert _marker_defaults(form.call_args.kwargs["data_schema"]) == {"plant_model_family": "TERRA SWM"}

    async def test_reconfigure_saves_the_picked_model_and_keeps_every_other_option(self):
        flow = _make_flow()
        entry = MagicMock(options={"plant_model": "TERRA SWM 3-13", "unrelated": 1})
        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "async_show_form", return_value=self._form("plant_model")) as form,
            patch.object(flow, "async_update_and_abort", return_value={"type": "abort"}) as save,
        ):
            await flow.async_step_plant_model_family({"plant_model_family": "AERO SLM"})
            assert _marker_defaults(form.call_args.kwargs["data_schema"]) == {"plant_model": "AERO SLM 3-11"}
            await flow.async_step_plant_model({"plant_model": "AERO SLM 6-17"})
        assert save.call_args.kwargs["options"] == {"plant_model": "AERO SLM 6-17", "unrelated": 1}

    async def test_reconfigure_clears_or_types_the_model(self):
        flow = _make_flow()
        entry = MagicMock(options={"plant_model": "AERO SLM 6-17"})
        with (
            patch.object(flow, "_get_reconfigure_entry", side_effect=lambda: entry),
            patch.object(flow, "async_update_and_abort", return_value={"type": "abort"}) as save,
            patch.object(flow, "async_show_form", return_value=self._form("plant_model_other")) as form,
        ):
            await flow.async_step_plant_model_family({"plant_model_family": "none"})
            assert save.call_args.kwargs["options"] == {"plant_model": ""}
            entry = MagicMock(options={"plant_model": "My old IDM 2011"})
            await flow.async_step_plant_model_family({"plant_model_family": "bogus"})
            assert save.call_args.kwargs["options"] == {"plant_model": ""}
            await flow.async_step_plant_model_family({"plant_model_family": "other"})
            assert form.call_args.kwargs["step_id"] == "plant_model_other"
            assert _marker_defaults(form.call_args.kwargs["data_schema"]) == {"plant_model_other": "My old IDM 2011"}
            result = await flow.async_step_plant_model_other({"plant_model_other": "  "})
        assert result["type"] == "abort"
        assert save.call_args.kwargs["options"] == {"plant_model": ""}

    @pytest.mark.parametrize("step", ["telemetry", "firmware"])
    async def test_consent_forms_show_the_model_on_file_and_keep_it(self, step):
        flow = _make_flow()
        entry = MagicMock(options={"plant_model": "AERO ALM 6-15"})
        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "async_show_form") as form,
        ):
            await getattr(flow, f"async_step_{step}")()
        assert form.call_args.kwargs["description_placeholders"]["plant_model"] == "AERO ALM 6-15"
        assert "plant_model" not in _marker_defaults(form.call_args.kwargs["data_schema"])
        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "async_update_and_abort") as save,
        ):
            await getattr(flow, f"async_step_{step}")({"telemetry": False, "firmware_check": False})
        assert save.call_args.kwargs["options"]["plant_model"] == "AERO ALM 6-15"


class TestTelemetryConsent:
    async def test_form_is_off_by_default(self):
        flow = _make_flow()
        entry = MagicMock(options={})
        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "async_show_form") as form,
        ):
            await flow.async_step_telemetry()
        assert form.call_args.kwargs["step_id"] == "telemetry"
        assert form.call_args.kwargs["description_placeholders"] == {
            "privacy_url": "https://idmtools.xerolux.de/telemetry.html",
            "plant_model": "—",
        }
        assert _marker_defaults(form.call_args.kwargs["data_schema"])["telemetry"] is False
        # The model is chosen in its own steps, not in the consent form.
        assert "plant_model" not in _marker_defaults(form.call_args.kwargs["data_schema"])

    async def test_myidm_required_only_when_enabled(self):
        flow = _make_flow()
        entry = MagicMock(options={"unrelated": "preserved"})
        with patch.object(flow, "_get_reconfigure_entry", return_value=entry):
            result = await flow.async_step_telemetry({"telemetry": True})
        assert result["errors"] == {"telemetry_myidm_id": "telemetry_myidm_required"}

    @pytest.mark.parametrize("enabled", [False, True])
    async def test_saves_exact_consent_and_preserves_other_options(self, enabled):
        flow = _make_flow()
        entry = MagicMock(options={"unrelated": "preserved"})
        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "async_update_and_abort") as save,
        ):
            await flow.async_step_telemetry({"telemetry": enabled, "telemetry_myidm_id": "TEST-Serial-123"})
        options = save.call_args.kwargs["options"]
        assert options["unrelated"] == "preserved"
        assert options["telemetry"] is enabled
        assert options["telemetry_myidm_id"] == ("TEST-Serial-123" if enabled else "")
        assert bool(options["telemetry_consent_at"]) is enabled

    async def test_fleet_requires_its_own_consent_and_clears_on_withdrawal(self):
        flow = _make_flow()
        entry = MagicMock(options={})
        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "async_update_and_abort") as save,
        ):
            data = {"telemetry": True, "telemetry_myidm_id": "TEST-Serial-123", "fleet_comparison": True}
            await flow.async_step_telemetry(data)
            entry.options = save.call_args.kwargs["options"]
            stamp = entry.options["fleet_consent_at"]
            assert stamp and entry.options["fleet_policy"] == "idm-fleet-v1"
            await flow.async_step_telemetry(data)
            assert save.call_args.kwargs["options"]["fleet_consent_at"] == stamp
            await flow.async_step_telemetry({**data, "telemetry": False})
            assert "fleet_consent_at" not in save.call_args.kwargs["options"]

    async def test_resubmitting_an_unchanged_consent_keeps_its_stamp(self):
        flow = _make_flow()
        stamp = "2026-11-05T10:00:00+00:00"
        entry = MagicMock(
            options={
                "telemetry": True,
                "telemetry_policy": "idm-telemetry-v3",
                "telemetry_consent_at": stamp,
                "telemetry_myidm_id": "TEST-Serial-123",
            }
        )
        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "async_update_and_abort") as save,
        ):
            # Resubmitting the same consent is not a new one: that would discard
            # the window collected since the last report and delay the next one.
            await flow.async_step_telemetry({"telemetry": True, "telemetry_myidm_id": "TEST-Serial-123"})
        options = save.call_args.kwargs["options"]
        assert options["telemetry_consent_at"] == stamp

    @pytest.mark.parametrize(
        "stored",
        [
            {"telemetry": False, "telemetry_consent_at": ""},
            {
                "telemetry": True,
                "telemetry_policy": "idm-telemetry-v2",
                "telemetry_consent_at": "2026-11-05T10:00:00+00:00",
            },
            {"telemetry": True, "telemetry_policy": "idm-telemetry-v3", "telemetry_consent_at": ""},
        ],
    )
    async def test_a_new_or_renewed_consent_gets_a_new_stamp(self, stored):
        flow = _make_flow()
        entry = MagicMock(options=dict(stored))
        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "async_update_and_abort") as save,
        ):
            await flow.async_step_telemetry({"telemetry": True, "telemetry_myidm_id": "TEST-Serial-123"})
        stamp = save.call_args.kwargs["options"]["telemetry_consent_at"]
        assert stamp and stamp != stored["telemetry_consent_at"]


async def test_telemetry_detects_myidm_without_requesting_a_serial():
    flow = _make_flow()
    entry = MagicMock(options={})
    entry.runtime_data.coordinator.myidm_id = "TEST-MYIDM-123"
    with (
        patch.object(flow, "_get_reconfigure_entry", return_value=entry),
        patch.object(flow, "async_update_and_abort") as save,
    ):
        await flow.async_step_telemetry({"telemetry": True})
    assert save.call_args.kwargs["options"]["telemetry_myidm_id"] == "TEST-MYIDM-123"


async def test_changed_telemetry_notice_never_preselects_new_consent():
    flow = _make_flow()
    entry = MagicMock(options={"telemetry": True, "telemetry_policy": "previous-notice"})
    with (
        patch.object(flow, "_get_reconfigure_entry", return_value=entry),
        patch.object(flow, "async_show_form") as form,
    ):
        await flow.async_step_telemetry()
    assert _marker_defaults(form.call_args.kwargs["data_schema"])["telemetry"] is False


async def test_firmware_consent_is_separate_and_never_inherited_from_telemetry():
    flow = _make_flow()
    entry = MagicMock(options={"telemetry": True, "telemetry_policy": "idm-telemetry-v3"})
    with (
        patch.object(flow, "_get_reconfigure_entry", return_value=entry),
        patch.object(flow, "async_show_form") as form,
    ):
        await flow.async_step_firmware()
    assert _marker_defaults(form.call_args.kwargs["data_schema"])["firmware_check"] is False
    assert form.call_args.kwargs["description_placeholders"]["privacy_url"].endswith("#firmware")
    for enabled in (True, False):
        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "async_update_and_abort") as save,
        ):
            await flow.async_step_firmware({"firmware_check": enabled})
        options = save.call_args.kwargs["options"]
        assert options["telemetry"] is True
        assert options["firmware_check"] is enabled
        assert bool(options["firmware_consent_at"]) is enabled
        assert bool(options["firmware_policy"]) is enabled


@pytest.mark.parametrize("kind", ["setup", "options", "reconfigure"])
@pytest.mark.parametrize("enabled", [False, True])
async def test_pv_zero_workaround_is_saved_by_all_feature_flows(kind: str, enabled: bool) -> None:
    flow = IdmHeatpumpOptionsFlow() if kind == "options" else _make_flow()
    flow.hass = MagicMock()
    flow._options = {CONF_EXTERNAL_POWER_FORWARDING: True}
    if kind == "options":
        flow.config_entry = MagicMock()
    if kind == "reconfigure":
        flow._reconfigure_entry = _make_entry("existing", "192.0.2.1")
    with patch.object(flow, "_async_continue_optional_steps", new=AsyncMock(return_value={"type": "done"})):
        form = await flow.async_step_external_power_forwarding()
        assert form["step_id"] == "external_power_forwarding"
        markers = {marker.schema: marker for marker in _build_external_power_forwarding_schema(flow._options).schema}
        assert markers[CONF_EXTERNAL_POWER_PV_ZERO_WORKAROUND].default() is False
        await flow.async_step_external_power_forwarding(
            {
                "external_power_forwarding_pv_production": "sensor.pv",
                CONF_EXTERNAL_POWER_PV_ZERO_WORKAROUND: enabled,
            }
        )
    assert flow._options[CONF_EXTERNAL_POWER_PV_ZERO_WORKAROUND] is enabled
    markers = {marker.schema: marker for marker in _build_external_power_forwarding_schema(flow._options).schema}
    assert markers[CONF_EXTERNAL_POWER_PV_ZERO_WORKAROUND].default() is enabled


def test_room_temp_forwarding_options_schema_unpacks_season_and_offset_defaults() -> None:
    """Season and offset markers must carry numeric defaults or vol.UNDEFINED, never dicts."""
    empty_schema = _build_options_schema({CONF_HEATING_CIRCUITS: ["a"]})
    empty_defaults = _marker_defaults(empty_schema.schema["room_temperature_forwarding"])
    for key in (
        CONF_ROOM_TEMP_FORWARDING_SEASON_START_MONTH,
        CONF_ROOM_TEMP_FORWARDING_SEASON_START_DAY,
        CONF_ROOM_TEMP_FORWARDING_SEASON_END_MONTH,
        CONF_ROOM_TEMP_FORWARDING_SEASON_END_DAY,
        "room_temp_forwarding_offset_a",
    ):
        assert empty_defaults[key] is vol.UNDEFINED

    configured_schema = _build_options_schema(
        {
            CONF_HEATING_CIRCUITS: ["a"],
            CONF_ROOM_TEMP_FORWARDING_SEASON_START_MONTH: 10,
            CONF_ROOM_TEMP_FORWARDING_SEASON_START_DAY: 1,
            CONF_ROOM_TEMP_FORWARDING_SEASON_END_MONTH: 4,
            CONF_ROOM_TEMP_FORWARDING_SEASON_END_DAY: 30,
            CONF_ROOM_TEMP_FORWARDING_OFFSETS: {"a": -1.5},
        }
    )
    configured_defaults = _marker_defaults(configured_schema.schema["room_temperature_forwarding"])
    assert configured_defaults[CONF_ROOM_TEMP_FORWARDING_SEASON_START_MONTH] == 10
    assert configured_defaults[CONF_ROOM_TEMP_FORWARDING_SEASON_START_DAY] == 1
    assert configured_defaults[CONF_ROOM_TEMP_FORWARDING_SEASON_END_MONTH] == 4
    assert configured_defaults[CONF_ROOM_TEMP_FORWARDING_SEASON_END_DAY] == 30
    assert configured_defaults["room_temp_forwarding_offset_a"] == -1.5


async def test_reconfigure_menu_dispatches_firmware_and_preserves_unchanged_consent():
    """Reconfigure menu routes to firmware and keeps an unchanged consent timestamp."""
    from custom_components.idm_heatpump.const import (
        CONF_FIRMWARE_CHECK,
        CONF_FIRMWARE_CONSENT_AT,
        CONF_FIRMWARE_POLICY,
        CONF_PORT,
        CONF_SLAVE_ID,
    )
    from custom_components.idm_heatpump.firmware_observations import FIRMWARE_POLICY

    flow = IdmHeatpumpConfigFlow()
    flow.hass = MagicMock()
    original_ts = "2026-10-01T12:00:00+00:00"
    entry = MagicMock(
        entry_id="entry-fw",
        title="IDM",
        data={CONF_HOST: "192.168.1.50", CONF_PORT: 502, CONF_SLAVE_ID: 1},
        options={
            CONF_FIRMWARE_CHECK: True,
            CONF_FIRMWARE_POLICY: FIRMWARE_POLICY,
            CONF_FIRMWARE_CONSENT_AT: original_ts,
        },
    )
    flow._get_reconfigure_entry = MagicMock(return_value=entry)
    flow.async_update_and_abort = MagicMock(return_value={"type": "abort", "reason": "reconfigure_successful"})

    form = await flow.async_step_reconfigure({"next_step_id": "firmware"})
    assert form["type"] == "form"
    assert form["step_id"] == "firmware"

    result = await flow.async_step_firmware({CONF_FIRMWARE_CHECK: True})
    assert result["type"] == "abort"
    saved_options = flow.async_update_and_abort.call_args.kwargs["options"]
    assert saved_options[CONF_FIRMWARE_CONSENT_AT] == original_ts


async def test_reconfigure_menu_dispatches_features_diagnostics_and_telemetry():
    """The reconfigure menu routes the remaining categories to their own steps."""
    from custom_components.idm_heatpump.config_flow import _ModbusConnectionStatus

    flow = IdmHeatpumpConfigFlow()
    flow.hass = MagicMock()
    flow._get_reconfigure_entry = MagicMock(return_value=MagicMock(entry_id="e", title="IDM", data={}, options={}))

    result = await flow.async_step_reconfigure({"next_step_id": "features"})
    assert result["step_id"] == "features"

    # Diagnostics runs the endpoint test and shows the result form.
    with (
        patch.object(flow, "_test_connection", new=AsyncMock(return_value=_ModbusConnectionStatus.SUCCESS)),
        patch.object(
            flow, "async_show_form", return_value={"type": "form", "step_id": "diagnostics_modbus_success"}
        ) as diag_form,
    ):
        result = await flow.async_step_reconfigure({"next_step_id": "diagnostics"})
    assert result["step_id"] == "diagnostics_modbus_success"
    assert diag_form.call_args.kwargs["step_id"] == "diagnostics_modbus_success"

    # Telemetry shows its consent form.
    with patch.object(flow, "async_show_form", return_value={"type": "form", "step_id": "telemetry"}) as tel_form:
        result = await flow.async_step_reconfigure({"next_step_id": "telemetry"})
    assert result["step_id"] == "telemetry"
    assert tel_form.call_args.kwargs["step_id"] == "telemetry"


async def test_reconfigure_connection_prefers_fresh_detected_model_hint():
    """Reconfigure connection passes the freshly probed model to web supplement detection."""
    from custom_components.idm_heatpump.config_flow import _SETUP_WEB_ACCESS
    from custom_components.idm_heatpump.const import CONF_PORT, CONF_SLAVE_ID

    flow = IdmHeatpumpConfigFlow()
    flow.hass = MagicMock()
    flow.hass.config_entries.async_entries.return_value = []
    entry = MagicMock(
        entry_id="entry-conn",
        title="IDM",
        data={
            CONF_HOST: "192.168.1.50",
            CONF_PORT: 502,
            CONF_SLAVE_ID: 1,
            CONF_DETECTED_NAVIGATOR_VERSION: "Navigator 2.0",
        },
        options={},
    )
    flow._get_reconfigure_entry = MagicMock(return_value=entry)
    flow.async_update_and_abort = MagicMock(return_value={"type": "abort", "reason": "reconfigure_successful"})

    async def _fake_test(_input):
        flow._detected_plant = {"model": "Navigator 10"}
        return True

    flow._test_connection = AsyncMock(side_effect=_fake_test)
    flow._async_detect_web_supplement = AsyncMock(return_value={})

    result = await flow.async_step_connection(
        {
            CONF_HOST: "192.168.1.50",
            CONF_PORT: 502,
            CONF_SLAVE_ID: 1,
            _SETUP_WEB_ACCESS: True,
            CONF_WEB_PIN: "1234",
        }
    )
    assert result["type"] == "abort"
    assert flow._async_detect_web_supplement.await_args.kwargs["model_hint"] == "Navigator 10"


async def test_dhcp_discovery_prefills_manual_form_and_aborts_duplicates():
    """DHCP discovery prefills the manual step and aborts already-configured hosts."""
    flow = IdmHeatpumpConfigFlow()
    flow.hass = MagicMock()
    flow.hass.config_entries.async_entries.return_value = []
    flow.context = {}

    discovery = MagicMock(ip="192.168.1.50", hostname="idm-navigator", macaddress="AA:BB:CC:DD:EE:FF")
    flow.async_set_unique_id = AsyncMock()
    result = await flow.async_step_dhcp(discovery)
    assert result["type"] == "form"
    assert result["step_id"] == "manual"
    # Hassfest: discoverable flows must set a unique ID (the DHCP MAC, normalized).
    flow.async_set_unique_id.assert_awaited_once_with("aabbccddeeff")
    assert flow._discovered_host == "192.168.1.50"
    assert flow._discovered_hostname == "idm-navigator"
    assert flow.context["title_placeholders"] == {"name": "idm-navigator", "host": "192.168.1.50"}

    # Without a MAC the endpoint forms the unique ID fallback.
    fallback_flow = IdmHeatpumpConfigFlow()
    fallback_flow.hass = MagicMock()
    fallback_flow.hass.config_entries.async_entries.return_value = []
    fallback_flow.context = {}
    fallback_flow.async_set_unique_id = AsyncMock()
    await fallback_flow.async_step_dhcp(MagicMock(ip="192.168.1.51", hostname="idm-navigator", macaddress=None))
    fallback_flow.async_set_unique_id.assert_awaited_once_with("192.168.1.51:502:1")

    # Missing IP aborts cleanly.
    empty_flow = IdmHeatpumpConfigFlow()
    empty_flow.hass = MagicMock()
    empty_flow.context = {}
    empty_result = await empty_flow.async_step_dhcp(MagicMock(ip="", hostname="idm"))
    assert empty_result["type"] == "abort"
    assert empty_result["reason"] == "cannot_connect"

    # A host that already has an entry with the same Modbus endpoint is ignored.
    duplicate_flow = IdmHeatpumpConfigFlow()
    duplicate_flow.hass = MagicMock()
    duplicate_flow.hass.config_entries.async_entries.return_value = [
        MagicMock(entry_id="existing", data=MappingProxyType({"host": "192.168.1.50", "port": 502, "slave_id": 1}))
    ]
    duplicate_flow.context = {}
    duplicate_result = await duplicate_flow.async_step_dhcp(discovery)
    assert duplicate_result["type"] == "abort"
    assert duplicate_result["reason"] == "already_configured"


class TestEnergyPeriodOptions:
    """Season start month and minimum period energy: defaults, guided flow, bounds."""

    def _options_flow(self) -> IdmHeatpumpOptionsFlow:
        flow = IdmHeatpumpOptionsFlow()
        flow.config_entry = MagicMock(title="IDM", options={})
        return flow

    def test_defaults_carry_both_period_options(self):
        from custom_components.idm_heatpump.const import (
            CONF_ENERGY_MIN_PERIOD_KWH,
            CONF_SEASON_START_MONTH,
            DEFAULT_ENERGY_MIN_PERIOD_KWH,
            DEFAULT_SEASON_START_MONTH,
        )

        defaults = flow_module._default_options()
        assert defaults[CONF_SEASON_START_MONTH] == DEFAULT_SEASON_START_MONTH
        assert defaults[CONF_ENERGY_MIN_PERIOD_KWH] == DEFAULT_ENERGY_MIN_PERIOD_KWH
        assert 1 <= defaults[CONF_SEASON_START_MONTH] <= 12
        assert defaults[CONF_ENERGY_MIN_PERIOD_KWH] >= 0.0

    def test_options_schema_offers_both_period_fields(self):
        from custom_components.idm_heatpump.const import (
            CONF_ENERGY_MIN_PERIOD_KWH,
            CONF_SEASON_START_MONTH,
            DEFAULT_SEASON_START_MONTH,
        )

        schema = _build_options_schema({})
        features = schema.schema["features"]
        markers = {getattr(marker, "key", getattr(marker, "schema", marker)): marker for marker in features.schema}
        assert isinstance(markers[CONF_SEASON_START_MONTH], vol.Required)
        assert isinstance(markers[CONF_ENERGY_MIN_PERIOD_KWH], vol.Required)
        assert markers[CONF_SEASON_START_MONTH].default() == DEFAULT_SEASON_START_MONTH

    async def test_guided_detail_saves_season_and_minimum(self):
        from custom_components.idm_heatpump.const import (
            CONF_ENERGY_CO2_FACTOR,
            CONF_ENERGY_MIN_PERIOD_KWH,
            CONF_ENERGY_PRICE,
            CONF_SEASON_START_MONTH,
            CONF_SETUP_LEVEL,
        )

        flow = self._options_flow()
        await flow.async_step_init()
        await flow.async_step_guided_mode({CONF_SETUP_LEVEL: "advanced"})
        await flow.async_step_guided_choose({"selected_features": ["energy"]})
        result = await flow.async_step_guided_detail(
            {
                CONF_ENERGY_PRICE: 0.28,
                CONF_ENERGY_CO2_FACTOR: 400.0,
                CONF_SEASON_START_MONTH: 9,
            }
        )
        assert result["step_id"] == "guided_review"
        assert flow._options[CONF_SEASON_START_MONTH] == 9
        # The expert key was not shown at the advanced level and stays unset.
        assert CONF_ENERGY_MIN_PERIOD_KWH not in flow._options

        flow = self._options_flow()
        await flow.async_step_init()
        await flow.async_step_guided_mode({CONF_SETUP_LEVEL: "expert"})
        await flow.async_step_guided_choose({"selected_features": ["energy"]})
        await flow.async_step_guided_detail(
            {
                CONF_ENERGY_PRICE: 0.28,
                CONF_ENERGY_CO2_FACTOR: 400.0,
                CONF_SEASON_START_MONTH: 9,
                CONF_ENERGY_MIN_PERIOD_KWH: 1.5,
            }
        )
        assert flow._options[CONF_ENERGY_MIN_PERIOD_KWH] == 1.5

    async def test_guided_detail_rejects_a_season_month_outside_a_year(self):
        from custom_components.idm_heatpump.const import (
            CONF_ENERGY_CO2_FACTOR,
            CONF_ENERGY_PRICE,
            CONF_SEASON_START_MONTH,
            CONF_SETUP_LEVEL,
        )

        # Out of range, not a number at all, and missing numerically (None).
        for bad_month in (0, 13, "autumn", None):
            flow = self._options_flow()
            await flow.async_step_init()
            await flow.async_step_guided_mode({CONF_SETUP_LEVEL: "advanced"})
            await flow.async_step_guided_choose({"selected_features": ["energy"]})
            result = await flow.async_step_guided_detail(
                {
                    CONF_ENERGY_PRICE: 0.28,
                    CONF_ENERGY_CO2_FACTOR: 400.0,
                    CONF_SEASON_START_MONTH: bad_month,
                }
            )
            assert result["errors"] == {CONF_SEASON_START_MONTH: "invalid_season_start_month"}
            # The form comes back and the rejected value has not landed in the options.
            assert result["type"] == "form"
            assert CONF_SEASON_START_MONTH not in flow._options

    async def test_options_step_schema_rejects_out_of_range_period_values(self):
        """The plain options step validates both period fields server-side."""
        from custom_components.idm_heatpump.const import (
            CONF_ENERGY_MIN_PERIOD_KWH,
            CONF_SEASON_START_MONTH,
        )

        # The stubbed flow result carries no data_schema, so validate the
        # schema the plain options step itself presents.
        flow = self._options_flow()
        result = await flow.async_step_options(None)
        assert result["step_id"] == "options"
        features = flow_module._build_options_schema({}).schema["features"]
        validators = {
            getattr(marker, "key", getattr(marker, "schema", marker)): features.schema[marker]
            for marker in features.schema
        }
        month = validators[CONF_SEASON_START_MONTH]
        min_kwh = validators[CONF_ENERGY_MIN_PERIOD_KWH]

        assert month(7) is not None
        for bad_month in (0, 13):
            with pytest.raises(vol.Invalid):
                month(bad_month)
        assert min_kwh(1.5) is not None
        for bad_kwh in (-0.5, 15):
            with pytest.raises(vol.Invalid):
                min_kwh(bad_kwh)


class TestSeasonalFiguresOptions:
    """Design point, rated power and the reference heater: defaults, fields, bounds."""

    def _options_flow(self) -> IdmHeatpumpOptionsFlow:
        flow = IdmHeatpumpOptionsFlow()
        flow.config_entry = MagicMock(title="IDM", options={})
        return flow

    def _field(self, schema: vol.Schema, key: str) -> Any:
        features = schema.schema["features"]
        for marker, validator in features.schema.items():
            name = getattr(marker, "key", getattr(marker, "schema", marker))
            if name == key:
                return marker, validator
        raise AssertionError(f"{key} is not part of the options schema")

    def _range(self, validator: Any) -> vol.Range:
        assert isinstance(validator, vol.All)
        ranges = [member for member in validator.validators if isinstance(member, vol.Range)]
        assert len(ranges) == 1
        return ranges[0]

    def test_defaults_carry_the_five_options(self):
        defaults = flow_module._default_options()
        assert defaults[CONF_ADVISOR_DESIGN_OUTDOOR_TEMP] == DEFAULT_ADVISOR_DESIGN_OUTDOOR_TEMP == -12.0
        assert defaults[CONF_ADVISOR_RATED_POWER_KW] == DEFAULT_ADVISOR_RATED_POWER_KW == 0.0
        assert defaults[CONF_REFERENCE_HEATER_FUEL] == DEFAULT_REFERENCE_HEATER_FUEL == "none"
        assert defaults[CONF_REFERENCE_HEATER_PRICE] == DEFAULT_REFERENCE_HEATER_PRICE == 0.0
        assert defaults[CONF_REFERENCE_HEATER_EFFICIENCY] == DEFAULT_REFERENCE_HEATER_EFFICIENCY == 90.0
        assert REFERENCE_HEATER_FUELS == ("gas", "oil")
        assert REFERENCE_HEATER_FUEL_NONE not in REFERENCE_HEATER_FUELS

    def test_options_schema_offers_the_five_fields(self):
        schema = _build_options_schema({})
        for key in (
            CONF_ADVISOR_DESIGN_OUTDOOR_TEMP,
            CONF_ADVISOR_RATED_POWER_KW,
            CONF_REFERENCE_HEATER_FUEL,
            CONF_REFERENCE_HEATER_PRICE,
            CONF_REFERENCE_HEATER_EFFICIENCY,
        ):
            marker, _validator = self._field(schema, key)
            assert isinstance(marker, vol.Required)

    def test_number_fields_carry_the_bounds_that_reject_out_of_range_input(self):
        """A real HA rejects design points above 10 °C and boilers below 50 %.

        The unit-test stubs replace the selectors with mocks, so the bounds
        are pinned two ways: the voluptuous Range the schema wraps around
        each selector — the same ``vol.All(vol.Coerce(...), vol.Range(...))``
        the bridge-control form uses, which is what the plain options flow
        validates with — and the guided-detail walk storing in-range values.
        """
        schema = _build_options_schema({})

        _marker, design = self._field(schema, CONF_ADVISOR_DESIGN_OUTDOOR_TEMP)
        design_range = self._range(design)
        assert design_range.min == -30.0
        assert design_range.max == 10.0

        _marker, rated = self._field(schema, CONF_ADVISOR_RATED_POWER_KW)
        rated_range = self._range(rated)
        assert rated_range.min == 0.0
        assert rated_range.max == 50.0

        _marker, price = self._field(schema, CONF_REFERENCE_HEATER_PRICE)
        price_range = self._range(price)
        assert price_range.min == 0.0
        assert price_range.max == 5.0

        _marker, efficiency = self._field(schema, CONF_REFERENCE_HEATER_EFFICIENCY)
        efficiency_range = self._range(efficiency)
        assert efficiency_range.min == 50.0
        assert efficiency_range.max == 110.0

    def test_stored_values_survive_the_schema_rebuild(self):
        stored = {
            CONF_ADVISOR_DESIGN_OUTDOOR_TEMP: -14.0,
            CONF_ADVISOR_RATED_POWER_KW: 7.5,
            CONF_REFERENCE_HEATER_FUEL: "oil",
            CONF_REFERENCE_HEATER_PRICE: 1.05,
            CONF_REFERENCE_HEATER_EFFICIENCY: 70.0,
        }
        defaults = _marker_defaults(_build_options_schema(stored).schema["features"])
        for key, value in stored.items():
            assert defaults[key] == value

    async def test_guided_detail_stores_advisor_and_reference_heater_values(self):
        flow = self._options_flow()
        await flow.async_step_init()
        await flow.async_step_guided_mode({CONF_SETUP_LEVEL: "expert"})
        await flow.async_step_guided_choose({"selected_features": ["predictive_advisor"]})
        await flow.async_step_guided_toggle({CONF_PREDICTIVE_ADVISOR: True})
        result = await flow.async_step_guided_detail(
            {
                CONF_ADVISOR_PV_FORECAST_ENTITY: "sensor.pv_forecast",
                CONF_ADVISOR_DESIGN_OUTDOOR_TEMP: -10.0,
                CONF_ADVISOR_RATED_POWER_KW: 8.0,
            }
        )
        # The advisor feature walks its room-sources step before the review.
        if result["step_id"] == "advisor_room_sources":
            result = await flow.async_step_advisor_room_sources({})
        assert result["step_id"] == "guided_review"
        assert flow._options[CONF_ADVISOR_DESIGN_OUTDOOR_TEMP] == -10.0
        assert flow._options[CONF_ADVISOR_RATED_POWER_KW] == 8.0

        flow = self._options_flow()
        await flow.async_step_init()
        await flow.async_step_guided_mode({CONF_SETUP_LEVEL: "expert"})
        await flow.async_step_guided_choose({"selected_features": ["energy"]})
        await flow.async_step_guided_detail(
            {
                CONF_ENERGY_PRICE: 0.28,
                CONF_ENERGY_CO2_FACTOR: 400.0,
                CONF_SEASON_START_MONTH: 9,
                CONF_REFERENCE_HEATER_FUEL: "gas",
                CONF_REFERENCE_HEATER_PRICE: 0.09,
                CONF_REFERENCE_HEATER_EFFICIENCY: 85.0,
            }
        )
        assert flow._options[CONF_REFERENCE_HEATER_FUEL] == "gas"
        assert flow._options[CONF_REFERENCE_HEATER_PRICE] == 0.09
        assert flow._options[CONF_REFERENCE_HEATER_EFFICIENCY] == 85.0


class TestConfigurationAreaSaves:
    """Each configuration area stages its own section and never touches the others.

    These tests pin the 0.44.3 persistence rules on the area forms: editing one
    area preserves the mappings and grants owned by other areas, a rejected
    submission stages nothing, and a validation re-show carries the typed
    section values back as suggestions.
    """

    def _options_flow(self, options: dict[str, Any]) -> IdmHeatpumpOptionsFlow:
        flow = IdmHeatpumpOptionsFlow()
        flow.config_entry = MagicMock(title="IDM", options=options)
        flow.config_entry.entry_id = "entry-1"
        return flow

    async def test_sensors_area_stores_humidity_and_storage_sources_without_touching_room_sources(self):
        """A sources-only submit maps the two global channels and keeps the room mapping."""
        flow = self._options_flow(
            {
                CONF_SCAN_INTERVAL: 20,
                CONF_HEATING_CIRCUITS: ["a"],
                CONF_ROOM_TEMP_FORWARDING: True,
                CONF_ROOM_TEMP_FORWARDING_ENTITIES: {"a": ["sensor.room"]},
            }
        )
        await flow.async_step_init()
        result = await flow.async_step_sensors(
            {
                "sources": {
                    "humidity_forwarding_entity": " sensor.humidity ",
                    "storage_temp_forwarding_dhw_top": " sensor.tank_top ",
                }
            }
        )
        assert result["type"] == "create_entry"
        assert result["data"]["humidity_forwarding_entity"] == "sensor.humidity"
        assert result["data"][CONF_STORAGE_TEMP_FORWARDING_ENTITIES] == {"dhw_top": "sensor.tank_top"}
        # The untouched room-forwarding mapping survives the area edit.
        assert result["data"][CONF_ROOM_TEMP_FORWARDING_ENTITIES] == {"a": ["sensor.room"]}
        assert result["data"][CONF_SCAN_INTERVAL] == 20

    async def test_sensors_area_knx_section_stores_base_address_groups_and_overrides(self):
        """The knx section of the sensors area saves the whole ETS mapping."""
        flow = self._options_flow({CONF_HEATING_CIRCUITS: ["a"], CONF_KNX_OVERRIDES: {}})
        await flow.async_step_init()
        result = await flow.async_step_sensors(
            {
                "knx": {
                    CONF_KNX_BRIDGE: True,
                    CONF_KNX_BASE_ADDRESS: "3/0/0",
                    CONF_KNX_GROUPS: ["solar"],
                    CONF_KNX_OVERRIDES: "outdoor_temp = 1/2/3",
                }
            }
        )
        # Enabling the KNX bridge is a new beta feature and asks for acknowledgement.
        assert result["step_id"] == "feature_notice"
        result = await flow.async_step_feature_notice({"confirm_new_features": True})
        assert result["type"] == "create_entry"
        assert result["data"][CONF_KNX_BRIDGE] is True
        assert result["data"][CONF_KNX_BASE_ADDRESS] == "3/0/0"
        assert result["data"][CONF_KNX_GROUPS] == ["solar"]
        assert result["data"][CONF_KNX_OVERRIDES] == {"outdoor_temp": "1/2/3"}

    async def test_sensors_area_knx_section_requires_at_least_one_group(self):
        """Without a served group the section is rejected and nothing is staged."""
        flow = self._options_flow({CONF_HEATING_CIRCUITS: ["a"]})
        await flow.async_step_init()
        result = await flow.async_step_sensors(
            {"knx": {CONF_KNX_BASE_ADDRESS: "3/0/0", CONF_KNX_OVERRIDES: "outdoor_temp = 1/2/3"}}
        )
        assert result["type"] == "form"
        assert result["step_id"] == "sensors"
        assert result["errors"] == {"base": "no_knx_groups"}
        assert CONF_KNX_GROUPS not in flow._options
        assert CONF_KNX_OVERRIDES not in flow._options

    async def test_energy_area_power_section_stores_forwarding_and_signs(self):
        """The power section maps sources and signs; an unrelated area key survives."""
        flow = self._options_flow(
            {
                CONF_HEATING_CIRCUITS: ["a"],
                CONF_SEASON_START_MONTH: 10,
                CONF_EXTERNAL_POWER_GRID_SIGN: "export",
            }
        )
        await flow.async_step_init()
        result = await flow.async_step_energy(
            {
                "power": {
                    CONF_EXTERNAL_POWER_FORWARDING: True,
                    "external_power_forwarding_grid_power": " sensor.grid ",
                    "external_power_forwarding_pv_production": "sensor.pv",
                    CONF_EXTERNAL_POWER_BATTERY_SIGN: "invert",
                    CONF_EXTERNAL_POWER_PV_ZERO_WORKAROUND: True,
                }
            }
        )
        assert result["step_id"] == "feature_notice"
        result = await flow.async_step_feature_notice({"confirm_new_features": True})
        assert result["type"] == "create_entry"
        assert result["data"][CONF_EXTERNAL_POWER_FORWARDING] is True
        assert result["data"][CONF_EXTERNAL_POWER_FORWARDING_ENTITIES] == {
            "grid_power": "sensor.grid",
            "pv_production": "sensor.pv",
        }
        assert result["data"][CONF_EXTERNAL_POWER_BATTERY_SIGN] == "invert"
        assert result["data"][CONF_EXTERNAL_POWER_PV_ZERO_WORKAROUND] is True
        # The grid sign was not part of this edit and must not be reset.
        assert result["data"][CONF_EXTERNAL_POWER_GRID_SIGN] == "export"
        assert result["data"][CONF_SEASON_START_MONTH] == 10

    async def test_energy_area_power_section_rejects_a_grid_meter_nothing_can_derive_from(self):
        """A grid meter with explicit surplus and house sources would feed nothing."""
        flow = self._options_flow({CONF_HEATING_CIRCUITS: ["a"]})
        await flow.async_step_init()
        result = await flow.async_step_energy(
            {
                "power": {
                    CONF_EXTERNAL_POWER_FORWARDING: True,
                    "external_power_forwarding_grid_power": "sensor.grid",
                    "external_power_forwarding_pv_surplus": "sensor.net",
                    "external_power_forwarding_house_consumption": "sensor.house",
                }
            }
        )
        assert result["type"] == "form"
        assert result["step_id"] == "energy"
        assert result["errors"] == {"base": "grid_power_unused"}
        # The rejected submission is not staged into the stored options.
        assert CONF_EXTERNAL_POWER_FORWARDING not in flow._options
        assert CONF_EXTERNAL_POWER_FORWARDING_ENTITIES not in flow._options

    async def test_advice_area_optimizer_mode_change_requires_the_acknowledgement(self):
        """Switching the optimizer on without typing PROGNOSE is rejected."""
        flow = self._options_flow({CONF_HEALTH_MONITOR: False})
        await flow.async_step_init()
        result = await flow.async_step_advice({"mode": "observe"})
        assert result["type"] == "form"
        assert result["step_id"] == "advice"
        assert result["errors"] == {"base": "optimizer_ack"}
        assert "optimizer_mode" not in flow._options
        assert CONF_HEALTH_MONITOR in flow._options

    async def test_advice_area_stores_a_confirmed_optimizer_mode_and_its_sources(self):
        """A confirmed mode stores the optimizer triple; the dropdown key itself is not saved."""
        flow = self._options_flow({})
        await flow.async_step_init()
        result = await flow.async_step_advice(
            {"mode": "observe", "optimizer": {"ack": "PROGNOSE", "weather": "weather.home"}}
        )
        assert result["type"] == "create_entry"
        assert result["data"]["optimizer_mode"] == "observe"
        assert result["data"]["optimizer_sources"] == {"weather": "weather.home"}
        assert result["data"]["optimizer_settings"]["alerts"] is False
        # The dropdown and the acknowledgement live only inside the optimizer keys.
        assert "mode" not in result["data"]
        assert "ack" not in result["data"]

    async def test_advice_area_rejects_an_unusable_ai_endpoint(self):
        """An invalid Ollama endpoint raises the translated AdvisorError on the area form."""
        flow = self._options_flow({})
        await flow.async_step_init()
        result = await flow.async_step_advice(
            {
                "ai_advisor": True,
                "provider": {"ai_unverified_text": True, "ai_provider": "ollama", "ai_url": "ftp://invalid"},
            }
        )
        assert result["type"] == "form"
        assert result["step_id"] == "advice"
        assert result["errors"] == {"base": "invalid_ai_endpoint"}
        # The rejected AI settings are not staged into the stored options.
        assert CONF_AI_ADVISOR not in flow._options

    async def test_area_validation_error_offers_the_submitted_section_values_back(self):
        """A validation re-show carries the typed section values as suggestions (0.44.1 class)."""
        flow = self._options_flow({"heating_circuits": ["a"]})
        await flow.async_step_init()

        class _Section:
            """Stand-in for Home Assistant's section wrapper, whose .schema is the nested schema."""

            def __init__(self, schema: vol.Schema) -> None:
                self.schema = schema

            def __call__(self, value: Any) -> Any:
                return self.schema(value)

        nested_calls: list[tuple[Any, dict[str, Any]]] = []
        returned: list[Any] = []

        def _add_suggestions(schema: Any, values: dict[str, Any]) -> Any:
            nested_calls.append((schema, dict(values)))
            rebuilt = vol.Schema(dict(schema.schema))
            returned.append(rebuilt)
            return rebuilt

        with (
            patch(
                "custom_components.idm_heatpump.config_flow_options.section",
                lambda schema, options=None: _Section(schema),
            ),
            patch.object(flow, "add_suggested_values_to_schema", side_effect=_add_suggestions),
            patch.object(flow, "async_show_form", wraps=flow.async_show_form) as show,
        ):
            result = await flow.async_step_plant(
                {"comfort": {"comfort_schedule_windows": "invalid", "comfort_schedule_target": 22.0}}
            )

        assert result["step_id"] == "plant"
        assert result["errors"] == {"base": "invalid_comfort_windows"}
        assert CONF_COMFORT_SCHEDULE_TARGET not in flow._options
        # The nested section's submitted values were offered back as suggestions.
        assert nested_calls[0][1] == {"comfort_schedule_windows": "invalid", "comfort_schedule_target": 22.0}
        # The re-shown form's comfort section carries the rebuilt schema.
        reshowed = show.call_args.kwargs["data_schema"]
        assert reshowed is returned[1]
        comfort_section = next(
            value for marker, value in reshowed.schema.items() if getattr(marker, "schema", None) == "comfort"
        )
        assert isinstance(comfort_section, _Section)
        assert comfort_section.schema is returned[0]


class TestBridgeAccessSteps:
    """Grant, rotate and revoke the experimental bridge keys through the interfaces menu.

    Only explicit revocation may remove a stored grant (0.44.0), so a disabled
    submit with a stored key must point at the revoke step instead of silently
    keeping or dropping it.
    """

    def _options_flow(self, options: dict[str, Any], entry_id: str = "entry-1") -> IdmHeatpumpOptionsFlow:
        flow = IdmHeatpumpOptionsFlow()
        flow.config_entry = MagicMock(title="IDM", options=options)
        flow.config_entry.entry_id = entry_id
        flow.config_entry.data = {"host": "192.168.1.100", "port": 502, "slave_id": 1}
        return flow

    async def test_bridge_api_form_offers_a_new_key_and_the_entry_id(self):
        flow = self._options_flow({})
        await flow.async_step_init()
        with patch.object(flow, "async_show_form", wraps=flow.async_show_form) as show:
            result = await flow.async_step_bridge_api()
        assert result["step_id"] == "bridge_api"
        placeholders = show.call_args.kwargs["description_placeholders"]
        assert placeholders["entry_id"] == "entry-1"
        assert placeholders["bridge_key"] == flow._bridge_key
        markers = _marker_defaults(show.call_args.kwargs["data_schema"])
        assert markers["enable"] is False
        assert markers["replace_key"] is False
        assert markers["diagnostics"] is False
        assert markers["rotation"] is False
        assert markers["forecast_consent"] is False
        assert markers["standstill"] == 0

    async def test_bridge_api_grant_stores_the_hash_and_the_consented_forecast(self):
        flow = self._options_flow({})
        await flow.async_step_init()
        await flow.async_step_bridge_api()
        result = await flow.async_step_bridge_api(
            {
                "enable": True,
                "forecast_consent": True,
                "weather": "weather.home",
                "pv": "sensor.pv",
                "standstill": 30,
                "diagnostics": True,
                "rotation": True,
            }
        )
        assert result["type"] == "create_entry"
        assert result["data"]["bridge_key_hash"] == bridge_key_hash(flow._bridge_key)
        assert result["data"]["bridge_forecast"] == {"weather": "weather.home", "pv": "sensor.pv"}
        assert result["data"]["bridge_rotation"] is True
        assert result["data"]["bridge_standstill"] == 30
        assert result["data"]["bridge_diagnostics"] is True

    async def test_bridge_api_disable_clears_the_key_and_every_grant(self):
        """A disabled submit clears leftover grants even when no key is stored."""
        flow = self._options_flow(
            {
                "scan_interval": 20,
                "bridge_forecast": {"weather": "weather.home"},
                "bridge_rotation": True,
                "bridge_diagnostics": True,
                "bridge_standstill": 15,
            }
        )
        await flow.async_step_init()
        await flow.async_step_bridge_api()
        result = await flow.async_step_bridge_api({"enable": False})
        assert result["type"] == "create_entry"
        # Nothing granted, nothing left stored — the data grants are cleared with the switch.
        assert result["data"] == {"scan_interval": 20}

    async def test_bridge_api_disable_with_a_stored_key_requires_explicit_revocation(self):
        flow = self._options_flow({"scan_interval": 20, "bridge_key_hash": "stored-read-hash"})
        await flow.async_step_init()
        result = await flow.async_step_bridge_api({"enable": False})
        assert result["type"] == "form"
        assert result["step_id"] == "bridge_api"
        assert result["errors"] == {"enable": "use_revoke"}
        assert flow._options["bridge_key_hash"] == "stored-read-hash"

    async def test_reconfigure_bridge_grant_updates_the_existing_entry(self):
        """The same grant step is reachable from a reconfigure flow and binds the key there."""
        flow = _make_flow()
        entry = _make_entry("entry-1", "192.168.1.100")
        entry.options = {}
        update_and_abort = MagicMock(return_value={"type": "abort", "reason": "reconfigure_successful"})
        with (
            patch.object(flow, "_get_reconfigure_entry", return_value=entry),
            patch.object(flow, "async_update_and_abort", update_and_abort),
        ):
            hub = await flow.async_step_features()
            assert hub["step_id"] == "features"
            interfaces = await flow.async_step_interfaces()
            assert interfaces["step_id"] == "interfaces"
            assert interfaces["menu_options"] == ["bridge_api", "bridge_control", "revoke"]
            with patch.object(flow, "async_show_form", wraps=flow.async_show_form) as show:
                await flow.async_step_bridge_api()
            key = show.call_args.kwargs["description_placeholders"]["bridge_key"]
            assert show.call_args.kwargs["description_placeholders"]["entry_id"] == "entry-1"
            result = await flow.async_step_bridge_api({"enable": True})

        assert result["type"] == "abort"
        options = update_and_abort.call_args.kwargs["options"]
        assert options["bridge_key_hash"] == bridge_key_hash(key)
        update_and_abort.assert_called_once_with(entry, data_updates=entry.data, options=flow._options)

    async def test_bridge_control_form_prefills_stored_values_and_offers_a_new_key(self):
        flow = self._options_flow({"bridge_control_ip": "192.168.1.50", "bridge_limit_w": 5000})
        await flow.async_step_init()
        with patch.object(flow, "async_show_form", wraps=flow.async_show_form) as show:
            result = await flow.async_step_bridge_control()
        assert result["step_id"] == "bridge_control"
        placeholders = show.call_args.kwargs["description_placeholders"]
        assert placeholders["entry_id"] == "entry-1"
        assert placeholders["control_key"] == flow._control_key
        markers = _marker_defaults(show.call_args.kwargs["data_schema"])
        assert markers["enable"] is False
        assert markers["replace_key"] is False
        assert markers["client_ip"] == "192.168.1.50"
        assert markers["min_w"] == 0
        assert markers["tls_port"] == 0
        assert markers["limit_w"] == 5000

    async def test_bridge_control_grant_stores_bound_key_ip_and_limit(self):
        flow = self._options_flow({})
        await flow.async_step_init()
        await flow.async_step_bridge_control()
        result = await flow.async_step_bridge_control(
            {"enable": True, "client_ip": "192.168.1.50", "limit_w": 4500, "min_w": 1200, "tls_port": 2443}
        )
        assert result["type"] == "create_entry"
        data = result["data"]
        first_hash = data["bridge_control_hash"]
        assert first_hash == bridge_key_hash(flow._control_key)
        assert data["bridge_control_target"] == bridge_target(flow.config_entry)
        assert data["bridge_control_ip"] == "192.168.1.50"
        assert data["bridge_limit_w"] == 4500
        assert data["bridge_min_w"] == 1200
        assert data["bridge_tls_port"] == 2443

        # A second grant without replacement keeps the displayed key valid and
        # drops the optional bounds that were left out this time.
        result = await flow.async_step_bridge_control({"enable": True, "client_ip": "192.168.1.50", "limit_w": 4600})
        assert result["type"] == "create_entry"
        assert result["data"]["bridge_control_hash"] == first_hash
        assert result["data"]["bridge_limit_w"] == 4600
        assert "bridge_min_w" not in result["data"]
        assert "bridge_tls_port" not in result["data"]

    async def test_bridge_control_rejects_public_peers_bad_ports_and_unusable_ranges(self):
        flow = self._options_flow({})
        await flow.async_step_init()
        await flow.async_step_bridge_control()
        rejected = await flow.async_step_bridge_control({"enable": True, "client_ip": "8.8.8.8", "limit_w": 4200})
        assert rejected["step_id"] == "bridge_control"
        assert rejected["errors"] == {"client_ip": "bridge_client_ip"}
        rejected = await flow.async_step_bridge_control(
            {"enable": True, "client_ip": "192.168.1.50", "tls_port": 80, "limit_w": 4200}
        )
        assert rejected["errors"] == {"tls_port": "bridge_port"}
        rejected = await flow.async_step_bridge_control(
            {"enable": True, "client_ip": "192.168.1.50", "min_w": 500, "limit_w": 4200}
        )
        assert rejected["errors"] == {"min_w": "bridge_range"}
        rejected = await flow.async_step_bridge_control(
            {"enable": True, "client_ip": "192.168.1.50", "min_w": 5000, "limit_w": 4200}
        )
        assert rejected["errors"] == {"min_w": "bridge_range"}
        # No rejected submission stored a grant.
        assert "bridge_control_hash" not in flow._options

    async def test_bridge_control_disable_without_a_stored_key_finishes_immediately(self):
        flow = self._options_flow({"scan_interval": 20})
        await flow.async_step_init()
        result = await flow.async_step_bridge_control({"enable": False, "client_ip": "192.168.1.50", "limit_w": 4200})
        assert result["type"] == "create_entry"
        assert result["data"] == {"scan_interval": 20}

    async def test_bridge_control_disable_with_a_stored_key_points_to_revocation(self):
        flow = self._options_flow(
            {"bridge_control_hash": "stored-control-hash", "bridge_control_ip": "192.168.1.50", "bridge_limit_w": 4200}
        )
        await flow.async_step_init()
        await flow.async_step_bridge_control()
        result = await flow.async_step_bridge_control({"enable": False})
        assert result["type"] == "form"
        assert result["step_id"] == "bridge_control"
        assert result["errors"] == {"enable": "use_revoke"}
        assert flow._options["bridge_control_hash"] == "stored-control-hash"

    async def test_revoke_removes_only_the_selected_grants(self):
        flow = self._options_flow(
            {
                "scan_interval": 20,
                "bridge_key_hash": "read-hash",
                "bridge_forecast": {"weather": "weather.home"},
                "bridge_diagnostics": True,
                "bridge_rotation": True,
                "bridge_standstill": 10,
                "bridge_control_hash": "control-hash",
                "bridge_control_ip": "192.168.1.50",
                "bridge_limit_w": 4200,
                "bridge_min_w": 1000,
                "bridge_tls_port": 2443,
                "bridge_control_target": "target",
            }
        )
        await flow.async_step_init()
        with patch.object(flow, "async_show_form", wraps=flow.async_show_form) as show:
            form = await flow.async_step_revoke()
        assert form["step_id"] == "revoke"
        markers = _marker_defaults(show.call_args.kwargs["data_schema"])
        assert markers["read"] is False
        assert markers["control"] is False

        result = await flow.async_step_revoke({"read": True, "control": False})
        assert result["type"] == "create_entry"
        data = result["data"]
        for key in ("bridge_key_hash", "bridge_forecast", "bridge_diagnostics", "bridge_rotation", "bridge_standstill"):
            assert key not in data
        for key, value in (
            ("bridge_control_hash", "control-hash"),
            ("bridge_control_ip", "192.168.1.50"),
            ("bridge_limit_w", 4200),
            ("bridge_min_w", 1000),
            ("bridge_tls_port", 2443),
            ("bridge_control_target", "target"),
        ):
            assert data[key] == value
        assert data["scan_interval"] == 20

        result = await flow.async_step_revoke({"read": False, "control": True})
        assert result["type"] == "create_entry"
        assert result["data"] == {"scan_interval": 20}


class TestOptimizerStep:
    """The dedicated optimizer step confirms, stores and retires the mode."""

    def _options_flow(self, options: dict[str, Any]) -> IdmHeatpumpOptionsFlow:
        flow = IdmHeatpumpOptionsFlow()
        flow.config_entry = MagicMock(title="IDM", options=options)
        flow.config_entry.entry_id = "entry-1"
        return flow

    async def test_optimizer_step_confirms_stores_and_retires(self):
        flow = self._options_flow({"bridge_forecast": {"weather": "weather.home"}, "scan_interval": 20})
        await flow.async_step_init()
        with patch.object(flow, "async_show_form", wraps=flow.async_show_form) as show:
            form = await flow.async_step_optimizer()
        assert form["step_id"] == "optimizer"
        assert show.call_args.kwargs["errors"] == {}

        rejected = await flow.async_step_optimizer({"mode": "observe"})
        assert rejected["step_id"] == "optimizer"
        assert rejected["errors"] == {"base": "optimizer_ack"}
        assert "optimizer_mode" not in flow._options

        saved = await flow.async_step_optimizer({"mode": "observe", "ack": "PROGNOSE", "weather": "weather.home"})
        assert saved["type"] == "create_entry"
        assert flow._options["optimizer_mode"] == "observe"
        assert flow._options["optimizer_sources"] == {"weather": "weather.home"}
        assert "optimizer_settings" in flow._options

        retired = await flow.async_step_optimizer({"mode": "off"})
        assert retired["type"] == "create_entry"
        for key in ("optimizer_mode", "optimizer_sources", "optimizer_settings"):
            assert key not in retired["data"]
        # Only an explicit retire drops the bridge forecast alongside the mode.
        assert retired["data"]["bridge_forecast"] == {"weather": "weather.home"}
        assert retired["data"]["scan_interval"] == 20


class TestFeatureNoticeComparisonBase:
    """The beta-feature notice compares against previous options in area-edit mode only.

    ``_new_features_enabled`` keeps a single non-area branch for a first setup.
    That is correct only because both flows that remember the previous options
    switch to area editing in the very same step: no state can reach the
    first-setup branch with a snapshot to compare against.
    """

    async def test_the_reconfigure_features_step_switches_to_area_editing_at_once(self):
        flow = _make_flow()
        entry = _make_entry("entry-1", "192.168.1.100")
        entry.options = {CONF_AI_ADVISOR: True}
        with patch.object(flow, "_get_reconfigure_entry", return_value=entry):
            await flow.async_step_features()

        assert flow._previous_options == {CONF_AI_ADVISOR: True}
        assert flow._area_edit is True

    async def test_the_options_flow_switches_to_area_editing_in_its_init_step(self):
        flow = IdmHeatpumpOptionsFlow()
        flow.config_entry = MagicMock(title="IDM", options={CONF_AI_ADVISOR: True})
        flow.config_entry.entry_id = "entry-1"

        await flow.async_step_init()

        assert flow._previous_options == {CONF_AI_ADVISOR: True}
        assert flow._area_edit is True

    def test_a_first_setup_without_previous_options_needs_the_notice_for_an_enabled_beta_feature(self):
        flow = _make_flow()
        flow._options = {CONF_AI_ADVISOR: True}

        assert flow._new_features_enabled() is True

        flow._options = {}
        assert flow._new_features_enabled() is False
