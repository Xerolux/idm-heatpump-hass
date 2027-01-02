"""Tests for the plant dashboard generator service."""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import ServiceValidationError

from custom_components.idm_heatpump.dashboard_generator import (
    PlantDashboardBuilder,
    build_plant_dashboard,
)
from custom_components.idm_heatpump.services import _handle_generate_dashboard


def _registry(entities: dict[tuple[str, str], str]) -> Any:
    """Fake the entity-registry lookup the handler builds."""

    def lookup(unique_id: str, domain: str) -> str | None:
        return entities.get((domain, unique_id))

    return lookup


def _full_plant() -> dict[tuple[str, str], str]:
    entry = "test_entry"
    entities: dict[tuple[str, str], str] = {
        ("sensor", f"{entry}_outdoor_temp"): "sensor.outdoor",
        ("sensor", f"{entry}_hp_flow_temp"): "sensor.flow",
        ("sensor", f"{entry}_hp_return_temp"): "sensor.return",
        ("sensor", f"{entry}_hp_operating_mode"): "sensor.mode",
        ("sensor", f"{entry}_power_consumption_hp"): "sensor.power",
        ("sensor", f"{entry}_calculated_cop"): "sensor.cop",
        ("sensor", f"{entry}_dhw_temp_top"): "sensor.dhw",
        ("climate", f"{entry}_climate_hc_a"): "climate.heating_a",
        ("climate", f"{entry}_climate_hc_c"): "climate.heating_c",
        ("sensor", f"{entry}_hc_a_flow_temp"): "sensor.hc_a_flow",
        ("sensor", f"{entry}_hc_a_room_temp"): "sensor.hc_a_room",
        ("water_heater", f"{entry}_water_heater"): "water_heater.dhw",
        ("button", f"{entry}_dhw_boost_start"): "button.boost_start",
        ("button", f"{entry}_dhw_boost_cancel"): "button.boost_cancel",
        ("sensor", f"{entry}_energy_electrical_total"): "sensor.energy_electrical",
        ("sensor", f"{entry}_energy_thermal_total"): "sensor.energy_thermal",
        ("sensor", f"{entry}_energy_cop_total"): "sensor.energy_cop",
        ("sensor", f"{entry}_connection_mode"): "sensor.connection_mode",
        ("sensor", f"{entry}_web_last_success"): "sensor.web_last_success",
        ("button", f"{entry}_connection_reload"): "button.connection_reload",
        ("button", f"{entry}_acknowledge_errors"): "button.acknowledge",
    }
    return entities


def test_builder_skips_missing_entities_and_views() -> None:
    dashboard = PlantDashboardBuilder("test_entry", _registry({}), ["a"]).build()
    assert dashboard["views"] == []
    with pytest.raises(ValueError):
        build_plant_dashboard("test_entry", _registry({}), ["a"])


def test_advisor_view_uses_actual_registry_ids_and_shared_explanations() -> None:
    entities = {
        ("sensor", "test_entry_advisor_changes"): "sensor.renamed_changes",
        ("sensor", "test_entry_advisor_optimization_review"): "sensor.renamed_review",
    }
    dashboard = build_plant_dashboard("test_entry", _registry(entities), ["a"])
    view = dashboard["views"][0]
    assert view["path"] == "idm-advisor"
    assert view["cards"][0]["entities"] == ["sensor.renamed_changes", "sensor.renamed_review"]
    assert "sensor.renamed_review" in view["cards"][2]["content"]


def test_builder_composes_all_views_for_full_plant() -> None:
    dashboard = build_plant_dashboard("test_entry", _registry(_full_plant()), ["a", "c"])
    paths = [view["path"] for view in dashboard["views"]]
    assert paths == ["idm-overview", "idm-heating", "idm-hot-water", "idm-energy", "idm-diagnostics"]

    overview = dashboard["views"][0]
    overview_entities = [
        entity for card in overview["cards"] if card["type"] == "entities" for entity in card["entities"]
    ]
    assert "sensor.outdoor" in overview_entities
    assert "sensor.dhw" in overview_entities

    heating = dashboard["views"][1]
    thermostats = [card["entity"] for card in heating["cards"] if card["type"] == "thermostat"]
    assert thermostats == ["climate.heating_a", "climate.heating_c"]

    hot_water = dashboard["views"][2]
    hot_water_entities = [entity for card in hot_water["cards"] for entity in card.get("entities", [])]
    assert "water_heater.dhw" in hot_water_entities
    assert "button.boost_start" in hot_water_entities

    diagnostics = dashboard["views"][4]
    diagnostics_entities = diagnostics["cards"][0]["entities"]
    assert "sensor.connection_mode" in diagnostics_entities
    assert "button.acknowledge" in diagnostics_entities


def test_builder_prefers_register_entities_over_web() -> None:
    entry = "test_entry"
    entities = {
        ("climate", f"{entry}_climate_hc_a"): "climate.register_a",
        ("water_heater", f"{entry}_water_heater"): "water_heater.register",
    }
    dashboard = build_plant_dashboard(entry, _registry(entities), ["a"])
    heating = dashboard["views"][0]
    assert [card["entity"] for card in heating["cards"] if card["type"] == "thermostat"] == ["climate.register_a"]
    hot_water = dashboard["views"][1]
    assert hot_water["cards"][0]["entities"] == ["water_heater.register"]


def test_builder_falls_back_to_web_climate() -> None:
    entry = "test_entry"
    entities = {("climate", f"{entry}_web_climate_hc_a"): "climate.web_a"}
    dashboard = build_plant_dashboard(entry, _registry(entities), ["a"])
    heating = dashboard["views"][0]
    assert [card["entity"] for card in heating["cards"] if card["type"] == "thermostat"] == ["climate.web_a"]


def _make_call(entry_id: str) -> Any:
    call = MagicMock()
    call.data = {"entry_id": entry_id}
    return call


def _make_hass(entry: Any) -> Any:
    hass = MagicMock()
    hass.config_entries.async_get_entry.return_value = entry
    return hass


def _loaded_entry(circuits: list[str] | None = None) -> Any:
    entry = MagicMock()
    entry.domain = "idm_heatpump"
    entry.entry_id = "test_entry"
    entry.state = ConfigEntryState.LOADED
    entry.options = {"heating_circuits": circuits} if circuits is not None else {}
    entry.data = {}
    return entry


async def test_handler_returns_dashboard_and_yaml() -> None:
    entry = _loaded_entry(["a"])
    hass = _make_hass(entry)
    with patch(
        "homeassistant.helpers.entity_registry.async_get",
        return_value=MagicMock(
            async_get_entity_id=lambda domain, platform, unique_id: {
                ("sensor", f"{entry.entry_id}_outdoor_temp"): "sensor.outdoor",
                ("sensor", f"{entry.entry_id}_hp_flow_temp"): "sensor.flow",
            }.get((domain, unique_id)),
        ),
    ):
        response = await _handle_generate_dashboard(hass, _make_call("test_entry"))

    assert "dashboard" in response and "dashboard_yaml" in response
    dashboard = response["dashboard"]
    assert dashboard["views"], "overview needs at least one sensor card"
    assert "sensor.outdoor" in response["dashboard_yaml"]
    assert "lovelace" in response["dashboard_yaml"]  # registration snippet included


async def test_handler_rejects_unloaded_entry() -> None:
    entry = _loaded_entry()
    entry.state = ConfigEntryState.NOT_LOADED
    hass = _make_hass(entry)
    with pytest.raises(ServiceValidationError):
        await _handle_generate_dashboard(hass, _make_call("test_entry"))


async def test_handler_rejects_empty_plant() -> None:
    hass = _make_hass(_loaded_entry(["a"]))
    with (
        patch(
            "homeassistant.helpers.entity_registry.async_get",
            return_value=MagicMock(async_get_entity_id=lambda domain, platform, unique_id: None),
        ),
        pytest.raises(ServiceValidationError),
    ):
        await _handle_generate_dashboard(hass, _make_call("test_entry"))


def test_health_view_composes_score_checks_and_report() -> None:
    entry = "test_entry"
    entities = {
        ("sensor", f"{entry}_health_score"): "sensor.health_score",
        ("sensor", f"{entry}_health_report"): "sensor.health_report",
        ("binary_sensor", f"{entry}_health_communication"): "binary_sensor.health_communication",
        ("binary_sensor", f"{entry}_health_low_cop"): "binary_sensor.health_low_cop",
    }
    dashboard = build_plant_dashboard(entry, _registry(entities), ["a"])
    health = next(view for view in dashboard["views"] if view["path"] == "idm-health")
    assert health["cards"][0]["type"] == "gauge"
    assert health["cards"][0]["entity"] == "sensor.health_score"
    checks = health["cards"][1]["entities"]
    assert "binary_sensor.health_communication" in checks
    assert "binary_sensor.health_low_cop" in checks
    assert health["cards"][2]["type"] == "markdown"


def test_flow_card_and_knx_resend_button_inclusion() -> None:
    from custom_components.idm_heatpump.dashboard_generator import build_plant_dashboard

    mapping = {
        ("test_entry_outdoor_temp", "sensor"): "sensor.idm_outdoor",
        ("test_entry_hp_flow_temp", "sensor"): "sensor.idm_flow",
        ("test_entry_calculated_cop", "sensor"): "sensor.idm_cop",
        ("test_entry_knx_resend_values", "button"): "button.idm_knx_resend",
    }
    dashboard = build_plant_dashboard(
        "test_entry",
        lambda uid, domain: mapping.get((uid, domain)),
        ["a"],
        include_flow_card=True,
    )
    overview = next(v for v in dashboard["views"] if v["path"] == "idm-overview")
    flow_cards = [c for c in overview["cards"] if c.get("type") == "custom:heatpump-flow-card"]
    assert len(flow_cards) == 1
    assert flow_cards[0] == {
        "type": "custom:heatpump-flow-card",
        "title": "IDM Heatpump",
        "layout": "direct",
        "controls": False,
        "circuits": False,
        "heatpump": {
            "outside_temp": "sensor.idm_outdoor",
            "flow_temp": "sensor.idm_flow",
            "cop": "sensor.idm_cop",
        },
    }
    diag = next(v for v in dashboard["views"] if v["path"] == "idm-diagnostics")
    assert "button.idm_knx_resend" in diag["cards"][0]["entities"]


def test_flow_card_uses_actual_sensor_ids_without_inventing_topology() -> None:
    entities = _full_plant()
    entities[("sensor", "test_entry_pv_surplus")] = "sensor.surplus_not_production"
    for circuits in ([], ["a", "c"]):
        card = PlantDashboardBuilder("test_entry", _registry(entities), circuits).flow_card()
        assert card is not None
        assert card["heatpump"] == {
            "outside_temp": "sensor.outdoor",
            "flow_temp": "sensor.flow",
            "return_temp": "sensor.return",
            "status": "sensor.mode",
            "power": "sensor.power",
            "cop": "sensor.cop",
        }
        assert card["dhw"] == {"top": "sensor.dhw"}
        assert card["circuits"] is False
        assert "pv" not in card
        assert "buffer" not in card
        assert "entities" not in card
        assert not card["controls"]
    assert (
        PlantDashboardBuilder(
            "test_entry", _registry({("sensor", "test_entry_pv_surplus"): "sensor.surplus"}), []
        ).flow_card()
        is None
    )


def test_flow_card_accepts_only_known_hot_water_sensor() -> None:
    entities = {("sensor", "test_entry_dhw_temp_top"): "sensor.renamed_dhw"}
    card = PlantDashboardBuilder("test_entry", _registry(entities), ["c"]).flow_card()
    assert card is not None
    assert card["heatpump"] == {}
    assert card["dhw"] == {"top": "sensor.renamed_dhw"}
    assert card["circuits"] is False


@pytest.mark.skipif(not os.environ.get("FLOW_CARD_BUNDLE"), reason="requires the pinned companion Card bundle")
async def test_real_flow_card_consumer_contract() -> None:
    """Pass the actual service's YAML card to the companion's real setConfig."""
    import yaml

    entry = _loaded_entry(["a", "c"])
    hass = _make_hass(entry)
    call = _make_call("test_entry")
    call.data["include_flow_card"] = True
    full = _full_plant()
    full[("sensor", "test_entry_pv_surplus")] = "sensor.surplus_not_production"
    partial = {
        ("sensor", "test_entry_outdoor_temp"): "sensor.renamed_outdoor",
        ("sensor", "test_entry_hp_flow_temp"): "sensor.renamed_flow",
        ("sensor", "test_entry_calculated_cop"): "sensor.renamed_cop",
    }
    cases = []
    for entities, expected, dhw in (
        (
            full,
            {
                "outside_temp": "sensor.outdoor",
                "flow_temp": "sensor.flow",
                "return_temp": "sensor.return",
                "status": "sensor.mode",
                "power": "sensor.power",
                "cop": "sensor.cop",
            },
            "sensor.dhw",
        ),
        (
            partial,
            {
                "outside_temp": "sensor.renamed_outdoor",
                "flow_temp": "sensor.renamed_flow",
                "cop": "sensor.renamed_cop",
            },
            None,
        ),
        (
            {("sensor", "test_entry_dhw_temp_top"): "sensor.renamed_dhw"},
            {},
            "sensor.renamed_dhw",
        ),
    ):
        with patch(
            "homeassistant.helpers.entity_registry.async_get",
            return_value=MagicMock(
                async_get_entity_id=lambda domain, platform, unique_id, entities=entities: entities.get(
                    (domain, unique_id)
                )
            ),
        ):
            response = await _handle_generate_dashboard(hass, call)
        info = yaml.safe_load(response["dashboard_yaml"])
        assert info["views"] == response["dashboard"]["views"]
        config = next(
            card for view in info["views"] for card in view["cards"] if card["type"] == "custom:heatpump-flow-card"
        )
        cases.append({"config": config, "expected": expected, "dhw": dhw})
    result = await asyncio.to_thread(
        subprocess.run,
        [
            "node",
            str(Path(__file__).with_name("check_flow_card_contract.cjs")),
            os.environ["FLOW_CARD_BUNDLE"],
        ],
        input=json.dumps(cases),
        capture_output=True,
        text=True,
        check=False,
        timeout=20,
    )
    assert result.returncode == 0, f"{result.stdout}\n{result.stderr}"
    assert "Flow Card consumer contract passed" in result.stdout


def test_flow_card_is_omitted_when_the_plant_has_no_flow_entities() -> None:
    """A plant without flow-card entities gets no empty flow card, even when
    the dashboard is generated with include_flow_card=True."""
    assert PlantDashboardBuilder("test_entry", _registry({}), ["a"]).flow_card() is None

    # Every overview sensor key is also a flow-card key, so a plant whose only
    # entity is a climate card has no flow entities at all: the overview view
    # collapses to its markdown intro and is dropped instead of shipping an
    # empty custom:heatpump-flow-card.
    entities = {("climate", "test_entry_climate_hc_a"): "climate.heating_a"}
    dashboard = build_plant_dashboard("test_entry", _registry(entities), ["a"], include_flow_card=True)
    assert [view["path"] for view in dashboard["views"]] == ["idm-heating"]


def test_energy_flow_card_renders_live_mermaid_nodes() -> None:
    """The overview carries a Mermaid card whose nodes show live values; missing entities drop nodes."""
    entities = _full_plant()
    entities[("sensor", "test_entry_hc_a_flow_temp")] = "sensor.hc_a_flow"
    builder = PlantDashboardBuilder("test_entry", _registry(entities), ["a", "c"])
    card = builder.energy_flow_card()
    assert card is not None and card["type"] == "markdown" and card["title"] == "Energy flow"
    content = card["content"]
    assert content.startswith("```mermaid\nflowchart LR\n")
    assert content.endswith("\n```")
    assert "OUT[\"Outdoor<br>{{ states('sensor.outdoor') }} °C\"]" in content
    assert (
        "HP[\"Heat pump<br>{{ states('sensor.power') }} kW · COP {{ states('sensor.cop') }}<br>"
        "{{ states('sensor.flow') }} °C · {{ states('sensor.return') }} °C\"]" in content
    )
    assert "DHW[\"Hot water<br>{{ states('sensor.dhw') }} °C\"]" in content
    assert "HC0[\"Heating A<br>{{ states('sensor.hc_a_flow') }} °C\"]" in content
    assert "OUT --> HP" in content and "HP --> DHW" in content and "HP --> HC0" in content
    # Circuit C has no flow sensor: no node, and the ids stay contiguous.
    assert "HC1" not in content and "Heating C" not in content
    overview = builder.build()["views"][0]
    assert overview["path"] == "idm-overview"
    assert overview["cards"][1] == card


def test_energy_flow_card_needs_the_heat_pump_flow_temperature() -> None:
    """Without the heat-pump flow sensor there is no diagram, even with other temperatures present."""
    entities = {
        ("sensor", "test_entry_outdoor_temp"): "sensor.outdoor",
        ("sensor", "test_entry_dhw_temp_top"): "sensor.dhw",
    }
    builder = PlantDashboardBuilder("test_entry", _registry(entities), ["a"])
    assert builder.energy_flow_card() is None
    # With the flow sensor but nothing else, a bare heat-pump node remains.
    bare = PlantDashboardBuilder("test_entry", _registry({("sensor", "test_entry_hp_flow_temp"): "sensor.flow"}), ["a"])
    card = bare.energy_flow_card()
    assert card is not None
    assert card["content"] == "```mermaid\nflowchart LR\n    HP[\"Heat pump<br>{{ states('sensor.flow') }} °C\"]\n```"
