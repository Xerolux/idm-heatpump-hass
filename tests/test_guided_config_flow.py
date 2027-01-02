"""Configuration areas and backwards compatibility of the earlier step handlers."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import voluptuous as vol

from custom_components.idm_heatpump import config_flow as flow_module
from custom_components.idm_heatpump.config_flow import (
    _GUIDED_FEATURES,
    _GUIDED_LEVELS,
    IdmHeatpumpConfigFlow,
    IdmHeatpumpOptionsFlow,
    _build_guided_field_schema,
    _build_setup_review_schema,
    _guided_detail_keys,
)
from custom_components.idm_heatpump.const import (
    CONF_ADVISOR_DESIGN_OUTDOOR_TEMP,
    CONF_ADVISOR_RATED_POWER_KW,
    CONF_COMFORT_SCHEDULE,
    CONF_COMFORT_WINDOWS,
    CONF_CYCLING_CRITICAL_RUN_MINUTES,
    CONF_CYCLING_STARTS_PER_DAY,
    CONF_CYCLING_STARTS_PER_HOUR,
    CONF_HEALTH_MONITOR,
    CONF_KNX_BRIDGE,
    CONF_KNX_GROUPS,
    CONF_MODBUS_TIMEOUT,
    CONF_PREDICTIVE_ADVISOR,
    CONF_REFERENCE_HEATER_EFFICIENCY,
    CONF_REFERENCE_HEATER_FUEL,
    CONF_REFERENCE_HEATER_PRICE,
    CONF_ROOM_TEMP_FORWARDING,
    CONF_ROOM_TEMP_FORWARDING_ENTITIES,
    CONF_SCAN_INTERVAL,
    CONF_SETUP_LEVEL,
    CONF_SHORT_CYCLE_MINUTES,
    CONF_STORAGE_TEMP_FORWARDING_ENTITIES,
    CONF_WEATHER_ENTITY,
    CONF_WEATHER_PREHEAT,
    CONF_ZONE_COUNT,
    CONF_ZONE_ROOMS,
)


def _options_flow(options: dict[str, object] | None = None) -> IdmHeatpumpOptionsFlow:
    flow = IdmHeatpumpOptionsFlow()
    flow.config_entry = MagicMock(title="IDM", options=options or {})
    return flow


def _markers(schema: vol.Schema) -> dict[str, vol.Marker]:
    return {str(getattr(marker, "key", getattr(marker, "schema", marker))): marker for marker in schema.schema}


def test_all_setup_levels_offer_the_same_functions() -> None:
    schema = _build_setup_review_schema({})
    assert "profile" not in schema.schema and "write_protection" in schema.schema
    assert _GUIDED_LEVELS == ("standard", "advanced", "expert")
    for language in ("strings", "translations/en", "translations/de"):
        data = json.loads(Path(f"custom_components/idm_heatpump/{language}.json").read_text(encoding="utf-8"))
        assert set(data["selector"]["guided_features"]["options"]) == set(_GUIDED_FEATURES)
        assert set(data["selector"]["guided_level"]["options"]) == {"standard", "advanced", "expert"}
        for root in ("config", "options"):
            assert {"guided_mode", "guided_choose", "guided_toggle", "guided_detail", "guided_review"} <= set(
                data[root]["step"]
            )


def test_wizard_reuses_validated_fields_and_reaches_every_option() -> None:
    assert CONF_SCAN_INTERVAL in _markers(_build_guided_field_schema({}, (CONF_SCAN_INTERVAL,)))
    assert CONF_HEALTH_MONITOR in _markers(_build_guided_field_schema({}, (CONF_HEALTH_MONITOR,)))
    assert CONF_MODBUS_TIMEOUT not in _guided_detail_keys("modbus", "standard")
    assert CONF_MODBUS_TIMEOUT in _guided_detail_keys("modbus", "advanced")
    assert len(_guided_detail_keys("modbus", "expert")) > len(_guided_detail_keys("modbus", "advanced"))


def test_guided_fields_accept_home_assistant_section_schema() -> None:
    nested = vol.Schema({vol.Optional(CONF_HEALTH_MONITOR): bool})
    schema = MagicMock()
    schema.schema = {vol.Optional("features"): MagicMock(schema=nested)}
    with patch.object(flow_module, "_build_options_schema", return_value=schema):
        assert CONF_HEALTH_MONITOR in _markers(_build_guided_field_schema({}, (CONF_HEALTH_MONITOR,)))


async def test_mapping_step_returns_to_next_selected_feature() -> None:
    flow = _options_flow()
    await flow.async_step_init()
    await flow.async_step_guided_mode({CONF_SETUP_LEVEL: "standard"})
    await flow.async_step_guided_choose({"selected_features": ["room_forwarding"]})
    result = await flow.async_step_guided_toggle({CONF_ROOM_TEMP_FORWARDING: True})
    assert result["step_id"] == "room_temp_forwarding"
    with patch.object(flow, "_async_guided_next", return_value={"step_id": "guided_toggle"}) as next_step:
        result = await flow._async_continue_optional_steps("room_temp_forwarding")
    assert result["step_id"] == "guided_toggle"
    next_step.assert_awaited_once()


async def test_predictive_advisor_reaches_advisor_room_sources() -> None:
    """Regression for #527: the guided walk must offer the advisor room sources step."""
    flow = _options_flow()
    await flow.async_step_init()
    await flow.async_step_guided_mode({CONF_SETUP_LEVEL: "standard"})
    result = await flow.async_step_guided_choose({"selected_features": ["predictive_advisor"]})
    assert result["step_id"] == "guided_toggle"
    result = await flow.async_step_guided_toggle({CONF_PREDICTIVE_ADVISOR: True})
    assert result["step_id"] == "guided_detail"
    result = await flow.async_step_guided_detail({})
    assert result["step_id"] == "advisor_room_sources"
    result = await flow.async_step_advisor_room_sources({})
    assert result["step_id"] == "guided_review"


async def test_health_only_reconfigure_skips_unchanged_knx() -> None:
    flow = IdmHeatpumpConfigFlow()
    entry = MagicMock()
    entry.data = {"host": "192.168.1.100", "name": "IDM"}
    entry.options = {CONF_KNX_BRIDGE: True, CONF_KNX_GROUPS: ["energy"], CONF_HEALTH_MONITOR: False}
    entry.title = "IDM"
    with (
        patch.object(flow, "_get_reconfigure_entry", return_value=entry),
        patch.object(flow, "async_update_and_abort", return_value={"type": "abort"}) as update,
    ):
        result = await flow.async_step_features()
        assert result["step_id"] == "features"
        result = await flow.async_step_advice({"health": {CONF_HEALTH_MONITOR: True}})
        assert result["step_id"] == "feature_notice"
        result = await flow.async_step_feature_notice({"confirm_new_features": True})
    assert result["type"] == "abort"
    assert update.call_args.kwargs["options"][CONF_KNX_BRIDGE] is True
    assert update.call_args.kwargs["options"][CONF_HEALTH_MONITOR] is True
    assert CONF_SETUP_LEVEL not in update.call_args.kwargs["options"]


async def test_switching_levels_keeps_hidden_values_and_disabled_sensor_mapping() -> None:
    options = {
        CONF_MODBUS_TIMEOUT: 17.0,
        CONF_ROOM_TEMP_FORWARDING: True,
        CONF_ROOM_TEMP_FORWARDING_ENTITIES: {"a": "sensor.living"},
        CONF_STORAGE_TEMP_FORWARDING_ENTITIES: {"dhw_top": "sensor.tank"},
    }
    flow = _options_flow(options)
    await flow.async_step_init()
    await flow.async_step_guided_mode({CONF_SETUP_LEVEL: "standard"})
    result = await flow.async_step_guided_choose({"selected_features": ["room_forwarding"]})
    assert result["step_id"] == "guided_toggle"
    result = await flow.async_step_guided_toggle({CONF_ROOM_TEMP_FORWARDING: False})
    assert result["step_id"] == "guided_review"
    result = await flow.async_step_guided_review({"save_configuration": True})
    assert result["type"] == "create_entry"
    assert result["data"][CONF_MODBUS_TIMEOUT] == 17.0
    assert result["data"][CONF_ROOM_TEMP_FORWARDING_ENTITIES] == {"a": "sensor.living"}
    assert result["data"][CONF_STORAGE_TEMP_FORWARDING_ENTITIES] == {"dhw_top": "sensor.tank"}


async def test_setup_finishes_with_write_protection() -> None:
    flow = IdmHeatpumpConfigFlow()
    flow._data = {"name": "IDM"}
    result = await flow.async_step_setup_review({"write_protection": True})
    assert result["options"]["write_protection"] is True


async def test_standard_installation_needs_no_extra_steps() -> None:
    flow = IdmHeatpumpConfigFlow()
    flow._data = {"name": "IDM"}
    field = next(key for key in _build_setup_review_schema({}).schema if key == "feature_profile")
    assert field.default() == "vanilla"
    result = await flow.async_step_setup_review({})
    options = result["options"]
    assert options["feature_profile"] == "vanilla"
    assert options["write_protection"] is False
    assert not options["ai_advisor"] and not options.get("telemetry") and not options.get("fleet_comparison")


async def test_advanced_installation_preserves_read_only_through_model_selection() -> None:
    flow = IdmHeatpumpConfigFlow()
    flow._data = {"name": "IDM"}
    result = await flow.async_step_setup_review(
        {"feature_profile": "smart", "plant_model_family": "other", "write_protection": True}
    )
    assert result["step_id"] == "plant_model_other"
    result = await flow.async_step_plant_model_other({"plant_model_other": "My model"})
    assert result["step_id"] == "feature_notice"
    result = await flow.async_step_feature_notice({"confirm_new_features": True})
    options = result["options"]
    assert options["feature_profile"] == "smart" and options["write_protection"]
    assert options["predictive_advisor"]
    assert not options["ai_advisor"] and not options.get("telemetry") and not options.get("fleet_comparison")


async def test_plant_zones_are_configured_and_cleared() -> None:
    flow = _options_flow({CONF_ZONE_COUNT: 0})
    await flow.async_step_init()
    await flow.async_step_guided_mode({CONF_SETUP_LEVEL: "standard"})
    await flow.async_step_guided_choose({"selected_features": ["plant"]})
    result = await flow.async_step_guided_detail({"heating_circuits": ["a"], CONF_ZONE_COUNT: 1})
    assert result["step_id"] == "zones"
    result = await flow.async_step_zones({"zone_0_rooms": 3})
    assert result["step_id"] == "guided_review"
    assert flow._options[CONF_ZONE_ROOMS] == {0: 3}

    flow = _options_flow({CONF_ZONE_COUNT: 1, CONF_ZONE_ROOMS: {0: 3}})
    await flow.async_step_init()
    await flow.async_step_guided_mode({CONF_SETUP_LEVEL: "standard"})
    await flow.async_step_guided_choose({"selected_features": ["plant"]})
    result = await flow.async_step_guided_detail({"heating_circuits": ["a"], CONF_ZONE_COUNT: 0})
    assert result["step_id"] == "guided_review"
    assert flow._options[CONF_ZONE_ROOMS] == {}


async def test_weather_requires_entity_and_comfort_windows_are_validated() -> None:
    flow = _options_flow()
    await flow.async_step_init()
    await flow.async_step_guided_mode({CONF_SETUP_LEVEL: "standard"})
    await flow.async_step_guided_choose({"selected_features": ["weather"]})
    assert (await flow.async_step_guided_toggle({CONF_WEATHER_PREHEAT: True}))["step_id"] == "guided_detail"
    result = await flow.async_step_guided_detail({})
    assert result["errors"] == {CONF_WEATHER_ENTITY: "weather_entity_required"}
    result = await flow.async_step_guided_detail({CONF_WEATHER_ENTITY: "weather.home"})
    assert result["step_id"] == "guided_review"

    flow = _options_flow()
    await flow.async_step_init()
    await flow.async_step_guided_mode({CONF_SETUP_LEVEL: "advanced"})
    await flow.async_step_guided_choose({"selected_features": ["comfort"]})
    assert (await flow.async_step_guided_toggle({CONF_COMFORT_SCHEDULE: True}))["step_id"] == "guided_detail"
    result = await flow.async_step_guided_detail({CONF_COMFORT_WINDOWS: "a,06:00,09:00,21\na,08:00,10:00,22"})
    assert result["errors"] == {CONF_COMFORT_WINDOWS: "invalid_comfort_windows"}

    # AI advisor guided detail with invalid Ollama URL triggers AdvisorError form
    flow = _options_flow()
    await flow.async_step_init()
    await flow.async_step_guided_mode({CONF_SETUP_LEVEL: "expert"})
    await flow.async_step_guided_choose({"selected_features": ["ai_advisor"]})
    assert (await flow.async_step_guided_toggle({"ai_advisor": True}))["step_id"] == "guided_detail"
    result = await flow.async_step_guided_detail(
        {
            "ai_unverified_text": True,
            "ai_provider": "ollama",
            "ai_url": "ftp://bad-url",
            "ai_openai_key": "-",
        }
    )
    assert "base" in result["errors"]

    # AI advisor with valid settings and cloud validation
    result = await flow.async_step_guided_detail(
        {
            "ai_unverified_text": True,
            "ai_provider": "ha_task",
            "ai_cloud_consent_incl_forecast": True,
            "ai_task_entity": "ai_task.test",
            "ai_api_key": "-",
        }
    )
    assert result["step_id"] == "guided_review"

    # AI advisor without unverified text skips validation
    flow = _options_flow()
    await flow.async_step_init()
    await flow.async_step_guided_mode({CONF_SETUP_LEVEL: "expert"})
    await flow.async_step_guided_choose({"selected_features": ["ai_advisor"]})
    assert (await flow.async_step_guided_toggle({"ai_advisor": True}))["step_id"] == "guided_detail"
    result = await flow.async_step_guided_detail(
        {
            "ai_unverified_text": False,
            "ai_provider": "ollama",
        }
    )
    assert result["step_id"] == "guided_review"


@pytest.mark.parametrize("level", ["standard", "advanced", "expert"])
async def test_every_level_can_enable_every_switch(level: str) -> None:
    for feature, (toggle, _, _, _) in _GUIDED_FEATURES.items():
        if toggle is None:
            continue
        flow = _options_flow()
        await flow.async_step_init()
        await flow.async_step_guided_mode({CONF_SETUP_LEVEL: level})
        result = await flow.async_step_guided_choose({"selected_features": [feature]})
        assert result["step_id"] == "guided_toggle"
        assert toggle in _markers(_build_guided_field_schema(flow._options, (toggle,)))


@pytest.mark.parametrize("level", ["standard", "advanced", "expert"])
def test_every_guided_detail_key_resolves_in_the_options_schema(level: str) -> None:
    """Every guided detail field must exist on the full options page.

    Issue #471: the external power feature advertised
    ``external_power_forwarding_interval`` as an advanced detail, but the
    options schema never defined the field — ``_build_guided_field_schema``
    then raised ``KeyError`` and the guided flow died with an "Unknown
    error" the moment that feature was configured on the advanced level.
    Walking every feature at every level keeps future option additions from
    reintroducing that gap.
    """
    for feature in flow_module._GUIDED_FEATURES:
        keys = flow_module._guided_detail_keys(feature, level)
        schema = flow_module._build_guided_field_schema({}, keys)
        assert set(_markers(schema)) == set(keys)


def test_cycling_limits_sit_in_the_health_feature_tiers() -> None:
    """The two rolling limits are advanced details; the daily limit is expert."""
    advanced = flow_module._guided_detail_keys("health", "advanced")
    assert CONF_SHORT_CYCLE_MINUTES in advanced
    assert CONF_CYCLING_STARTS_PER_HOUR in advanced
    assert CONF_CYCLING_CRITICAL_RUN_MINUTES in advanced
    assert CONF_CYCLING_STARTS_PER_DAY not in advanced

    expert = flow_module._guided_detail_keys("health", "expert")
    assert CONF_CYCLING_STARTS_PER_DAY in expert

    # The standard level exposes none of the health details.
    standard = flow_module._guided_detail_keys("health", "standard")
    assert CONF_CYCLING_STARTS_PER_HOUR not in standard
    assert CONF_CYCLING_STARTS_PER_DAY not in standard


def test_seasonal_figures_sit_in_their_feature_tiers() -> None:
    """The advisor read-outs are advanced; the reference heater includes fuel and price."""
    advisor_advanced = flow_module._guided_detail_keys("predictive_advisor", "advanced")
    assert CONF_ADVISOR_DESIGN_OUTDOOR_TEMP in advisor_advanced
    assert CONF_ADVISOR_RATED_POWER_KW in advisor_advanced
    assert CONF_ADVISOR_DESIGN_OUTDOOR_TEMP not in flow_module._guided_detail_keys("predictive_advisor", "standard")

    energy_advanced = flow_module._guided_detail_keys("energy", "advanced")
    assert CONF_REFERENCE_HEATER_FUEL in energy_advanced
    assert CONF_REFERENCE_HEATER_PRICE in energy_advanced
    assert CONF_REFERENCE_HEATER_EFFICIENCY in energy_advanced

    energy_expert = flow_module._guided_detail_keys("energy", "expert")
    assert CONF_REFERENCE_HEATER_PRICE in energy_expert
    assert CONF_REFERENCE_HEATER_EFFICIENCY in energy_expert


async def test_guided_health_detail_stores_the_cycling_limits() -> None:
    flow = _options_flow()
    await flow.async_step_init()
    await flow.async_step_guided_mode({CONF_SETUP_LEVEL: "advanced"})
    await flow.async_step_guided_choose({"selected_features": ["health"]})
    assert (await flow.async_step_guided_toggle({CONF_HEALTH_MONITOR: True}))["step_id"] == "guided_detail"
    result = await flow.async_step_guided_detail(
        {
            CONF_SHORT_CYCLE_MINUTES: 12,
            CONF_CYCLING_STARTS_PER_HOUR: 4,
            CONF_CYCLING_CRITICAL_RUN_MINUTES: 8,
        }
    )
    assert result["step_id"] == "guided_review"
    assert flow._options[CONF_SHORT_CYCLE_MINUTES] == 12
    assert flow._options[CONF_CYCLING_STARTS_PER_HOUR] == 4
    assert flow._options[CONF_CYCLING_CRITICAL_RUN_MINUTES] == 8


async def test_direct_write_lock_preserves_options():
    flow = _options_flow({"other": 1})
    await flow.async_step_init()
    assert (await flow.async_step_write_protection())["step_id"] == "write_protection"
    result = await flow.async_step_write_protection({"write_protection": True})
    assert result["data"] == {"other": 1, "write_protection": True}


async def test_guided_room_window_and_offset():
    flow = _options_flow({"heating_circuits": ["a", "b"]})
    await flow.async_step_init()
    await flow.async_step_guided_mode({CONF_SETUP_LEVEL: "advanced"})
    await flow.async_step_guided_choose({"selected_features": ["room_forwarding"]})
    with patch.object(flow, "async_show_form", wraps=flow.async_show_form) as form:
        await flow.async_step_guided_toggle({CONF_ROOM_TEMP_FORWARDING: True})
    assert "room_temp_forwarding_offset_b" in _markers(form.call_args.kwargs["data_schema"])
    await flow.async_step_guided_detail(
        {"room_temp_forwarding_offset_b": -0.5, "room_temp_forwarding_season_start_month": 9}
    )
    assert flow._options["room_temp_forwarding_offsets"] == {"b": -0.5}
    assert flow._options["room_temp_forwarding_season_start_day"] == 1


async def test_complete_form_checks_model_settings():
    flow = _options_flow()
    await flow.async_step_init()
    result = await flow.async_step_options(
        {"ai_unverified_text": True, "ai_provider": "ollama", "ai_url": "ftp://invalid"}
    )
    assert result["step_id"] == "options" and result["errors"]["base"]


async def test_area_menu_validates_and_preserves_unrelated_options() -> None:
    flow = _options_flow({"bridge_key_hash": "unchanged", "room_temp_forwarding_entities": {"a": "sensor.room"}})
    menu = await flow.async_step_init()
    assert menu["menu_options"] == ["plant", "energy", "sensors", "advice", "interfaces"]
    for step in menu["menu_options"]:
        assert (await getattr(flow, f"async_step_{step}")())["step_id"] == step
    assert (await flow.async_step_revoke())["step_id"] == "revoke"
    invalid = await flow.async_step_plant({"heating_circuits": ["b"], "write_protection": True})
    assert invalid["errors"] == {"heating_circuits": "circuit_a_required"}
    assert "write_protection" not in flow._options
    result = await flow.async_step_plant({"scan_interval": 25, "equipment": {"zone_count": 2, "zone_0_rooms": 3}})
    assert result["data"]["scan_interval"] == 25
    assert result["data"][CONF_ZONE_ROOMS] == {0: 3, 1: 1}
    assert result["data"]["bridge_key_hash"] == "unchanged"
    assert result["data"]["room_temp_forwarding_entities"] == {"a": "sensor.room"}


async def test_area_sources_and_validation() -> None:
    flow = _options_flow({"heating_circuits": ["a"], "ai_openai_key": "stored"})
    await flow.async_step_init()
    assert (await flow.async_step_energy({"season_start_month": 13}))["errors"]
    assert (await flow.async_step_plant({"comfort": {"comfort_schedule_windows": "invalid"}}))["errors"]
    with patch.object(flow, "async_show_form", wraps=flow.async_show_form) as show:
        await flow.async_step_sensors()
        placeholders = show.call_args.kwargs["description_placeholders"]
        assert placeholders["generator_url"].endswith("/docs/knx-generator/")
        assert (await flow.async_step_sensors({"knx": {"knx_base_address": "bad"}}))["errors"]
        assert show.call_args.kwargs["description_placeholders"] == placeholders
    assert (await flow.async_step_advice({"building": {"weather_preheat_advisory": True}}))["errors"]
    saved = await flow.async_step_sensors(
        {
            "rooms": {
                "room_temp_forwarding_a": "sensor.room",
                "room_temp_forwarding_offset_a": 1.5,
                "room_temp_forwarding_season_start_month": 10,
            }
        }
    )
    assert saved["data"]["room_temp_forwarding_offsets"] == {"a": 1.5}
    assert saved["data"]["room_temp_forwarding_season_start_day"] == 1
    assert saved["data"]["room_temp_forwarding_entities"] == {"a": ["sensor.room"]}
    assert (await flow.async_step_sensors({"rooms": {}}))["data"]["room_temp_forwarding_offsets"] == {}
    assert (await flow.async_step_advice({"ai_advisor": True, "provider": {"ai_openai_key": ""}}))[
        "step_id"
    ] == "feature_notice"
    assert flow._options["ai_openai_key"] == "stored"


def test_every_area_control_has_bilingual_labels_and_a_single_location() -> None:
    from custom_components.idm_heatpump.config_flow_options import _AREAS, _area_schema

    options = {"heating_circuits": list("abcdefg"), "zone_count": 10}
    for path in ("strings", "translations/en", "translations/de"):
        catalog = json.loads(Path(f"custom_components/idm_heatpump/{path}.json").read_text(encoding="utf-8"))
        for flow_name in ("config", "options"):
            steps = catalog[flow_name]["step"]
            seen = set()
            for area, groups in _AREAS.items():
                step = steps[area]
                for marker, field in _area_schema(area, options).schema.items():
                    key = str(marker.schema)
                    if key in groups:
                        group = step["sections"][key]
                        assert group["name"]
                        nested = field.schema
                        if isinstance(nested, vol.Schema):
                            nested = nested.schema
                        keys = {str(k.schema) for k in nested}
                        assert keys <= group["data"].keys()
                    else:
                        assert step["data"][key]
                        keys = {key}
                    assert not seen.intersection(keys)
                    seen.update(keys)
            assert {
                "web_extra_data",
                "advisor_pv_forecast_entity",
                "zone_9_rooms",
                "room_temp_forwarding_offset_g",
            } <= seen


@pytest.mark.parametrize("enabled", [False, True])
async def test_area_provider_key_changes_are_independent_of_advisor_switch(enabled: bool) -> None:
    flow = _options_flow({"ai_advisor": enabled, "ai_openai_key": "previous", "ai_zai_key": "untouched"})
    await flow.async_step_init()
    for value, expected in (("", "previous"), ("replacement", "replacement"), ("-", "")):
        saved = await flow.async_step_advice({"ai_advisor": enabled, "provider": {"ai_openai_key": value}})
        assert saved["data"]["ai_openai_key"] == expected
        assert saved["data"]["ai_zai_key"] == "untouched"
        assert saved["data"]["ai_advisor"] is enabled


async def test_guided_mode_form_prefills_the_stored_level() -> None:
    """Opening the depth chooser without input shows the level the entry already uses."""
    flow = _options_flow({CONF_SETUP_LEVEL: "advanced"})
    await flow.async_step_init()
    with patch.object(flow, "async_show_form", wraps=flow.async_show_form) as show:
        result = await flow.async_step_guided_mode()
    assert result["step_id"] == "guided_mode"
    assert result["errors"] == {}
    marker = _markers(show.call_args.kwargs["data_schema"])[CONF_SETUP_LEVEL]
    default = marker.default
    if callable(default):
        default = default()
    assert default == "advanced"


async def test_guided_review_sends_newly_enabled_features_to_the_notice() -> None:
    """Confirming the summary with a new beta feature still asks for the safety notice."""
    flow = _options_flow({CONF_HEALTH_MONITOR: False})
    await flow.async_step_init()
    await flow.async_step_guided_mode({CONF_SETUP_LEVEL: "standard"})
    await flow.async_step_guided_choose({"selected_features": ["health"]})
    # Health has no standard-level detail fields, so enabling it goes straight to the review.
    assert (await flow.async_step_guided_toggle({CONF_HEALTH_MONITOR: True}))["step_id"] == "guided_review"
    result = await flow.async_step_guided_review({"save_configuration": True})
    assert result["step_id"] == "feature_notice"
    result = await flow.async_step_feature_notice({"confirm_new_features": True})
    assert result["type"] == "create_entry"
    assert result["data"][CONF_HEALTH_MONITOR] is True
    assert result["data"][CONF_SETUP_LEVEL] == "standard"
