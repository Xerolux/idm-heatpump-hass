"""Tests for binary sensors backed by Navigator web values."""

from __future__ import annotations

import json
import math
from pathlib import Path
from unittest.mock import MagicMock

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.helpers.entity import EntityCategory

from custom_components.idm_heatpump.web_binary_sensors import (
    WEB_BINARY_SENSOR_DEFINITIONS,
    WEB_BINARY_VALUE_KEYS,
    normalize_web_binary_value,
    web_binary_sensor_entities,
)
from custom_components.idm_heatpump.web_data import IdmWebSensorValue, IdmWebSupplement

# One heating-circuit pump entity is created per configured circuit.
_SINGLE_CIRCUIT_ENTITY_COUNT = len(WEB_BINARY_SENSOR_DEFINITIONS) + 1


def _translated_sensor_names(language: str) -> dict[str, str]:
    """Return the shipped sensor entity names of one language."""
    path = (
        Path(__file__).resolve().parents[1] / "custom_components" / "idm_heatpump" / "translations" / f"{language}.json"
    )
    entity_block = json.loads(path.read_text(encoding="utf-8"))["entity"]["sensor"]
    return {key: payload["name"] for key, payload in entity_block.items() if "name" in payload}


def _coordinator(
    sensor_values: dict[str, IdmWebSensorValue],
    circuits: list[str] | None = None,
) -> MagicMock:
    coordinator = MagicMock()
    coordinator.web_supplement = IdmWebSupplement(sensor_values=sensor_values)
    coordinator.config_entry.options = {"heating_circuits": circuits if circuits is not None else ["a"]}
    coordinator._registers = []
    coordinator.last_update_success = True
    coordinator.config_entry.entry_id = "test_entry"
    coordinator.config_entry.title = "IDM"
    coordinator.model_name = "Navigator 10"
    coordinator.firmware_version = None
    coordinator.myidm_id = None
    return coordinator


def _entities_by_key(coordinator: MagicMock):
    return {entity.entity_description.key: entity for entity in web_binary_sensor_entities(coordinator)}


def test_normalizes_numeric_and_boolean_values():
    assert normalize_web_binary_value(True) is True
    assert normalize_web_binary_value(False) is False
    assert normalize_web_binary_value(1) is True
    assert normalize_web_binary_value(0.0) is False


def test_normalizes_known_text_values():
    for value in ("Ein", "AN", "aktiv", "running", "true", "Ja"):
        assert normalize_web_binary_value(value) is True
    for value in ("Aus", "inaktiv", "stopped", "false", "Nein"):
        assert normalize_web_binary_value(value) is False


def test_unknown_values_remain_unknown():
    assert normalize_web_binary_value(2) is None
    assert normalize_web_binary_value(-1) is None
    assert normalize_web_binary_value(math.nan) is None
    assert normalize_web_binary_value("Automatik") is None
    assert normalize_web_binary_value(None) is None


def test_creates_all_definitions_and_availability_tracks_values():
    entities = _entities_by_key(
        _coordinator(
            {
                "compressor_1": IdmWebSensorValue("Ein", 1.0),
                "high_pressure_error": IdmWebSensorValue("Ein", 1.0),
                "hotgas_temperature": IdmWebSensorValue("72.5°C", 72.5, "°C"),
            }
        )
    )

    assert "web_compressor_1" in entities
    assert "web_high_pressure_error" in entities
    assert len(entities) == _SINGLE_CIRCUIT_ENTITY_COUNT
    assert entities["web_compressor_1"].is_on is True
    assert entities["web_compressor_1"].available is True
    # Closed contact (1) on a healthy plant: the NC high-pressure switch is fine.
    assert entities["web_high_pressure_error"].is_on is False
    # Definitions without a current value stay unavailable until web provides them.
    assert entities["web_flow_pump_on"].available is False


def test_problem_sensor_has_diagnostic_metadata():
    sensor = _entities_by_key(_coordinator({"high_pressure_error": IdmWebSensorValue("Ein", 1.0)}))[
        "web_high_pressure_error"
    ]

    assert sensor.entity_description.device_class == BinarySensorDeviceClass.PROBLEM
    assert sensor.entity_description.entity_category == EntityCategory.DIAGNOSTIC
    assert sensor.entity_description.translation_key == "web_high_pressure_error"
    assert sensor._attr_unique_id == "test_entry_web_high_pressure_error"


def test_running_sensor_has_running_device_class():
    sensor = _entities_by_key(_coordinator({"compressor_1": IdmWebSensorValue("Ein", 1.0)}))["web_compressor_1"]

    assert sensor.entity_description.device_class == BinarySensorDeviceClass.RUNNING
    assert sensor.entity_description.entity_category is None


def test_unknown_runtime_value_makes_entity_unavailable():
    coordinator = _coordinator({"compressor_1": IdmWebSensorValue("Automatik", None)})
    sensor = _entities_by_key(coordinator)["web_compressor_1"]

    assert sensor.is_on is None
    assert sensor.available is False


def test_missing_web_supplement_keeps_entities_unavailable():
    coordinator = _coordinator({})
    coordinator.web_supplement = None
    entities = web_binary_sensor_entities(coordinator)

    assert len(entities) == _SINGLE_CIRCUIT_ENTITY_COUNT
    assert all(entity.available is False for entity in entities)


def test_web_binary_available_when_modbus_update_failed():
    coordinator = _coordinator({"compressor_1": IdmWebSensorValue("Ein", 1.0)})
    coordinator.last_update_success = False
    sensor = _entities_by_key(coordinator)["web_compressor_1"]

    assert sensor.available is True
    assert sensor.is_on is True


def test_binary_keys_cover_every_heating_circuit_pump():
    # 16 shared values plus one pump key per heating circuit A-G.
    assert len(WEB_BINARY_VALUE_KEYS) == 23
    assert {f"pump_heating_circuit{letter}" for letter in "ABCDEFG"} <= WEB_BINARY_VALUE_KEYS


def test_circuit_enabled_later_gets_its_pump_entity():
    entities = _entities_by_key(
        _coordinator(
            {"pump_heating_circuitD": IdmWebSensorValue("Ein", 1.0)},
            circuits=["a", "d"],
        )
    )

    assert "web_pump_heating_circuitD" in entities
    assert entities["web_pump_heating_circuitD"].is_on is True
    pump = entities["web_pump_heating_circuitD"]
    assert pump.entity_description.translation_key == "web_pump_heating_circuit"
    assert pump._attr_translation_placeholders == {"circuit": "D"}
    # Circuits that are not configured stay out of the entity list.
    assert "web_pump_heating_circuitB" not in entities


def test_circuits_are_derived_from_modbus_registers_without_options():
    coordinator = _coordinator({})
    coordinator.config_entry.options = {}
    register = MagicMock(name="reg")
    register.name = "hc_d_flow_temp"
    coordinator.active_registers = (register,)

    entities = _entities_by_key(coordinator)

    assert "web_pump_heating_circuitA" in entities
    assert "web_pump_heating_circuitD" in entities


def test_binary_web_values_are_not_created_as_regular_sensors():
    from custom_components.idm_heatpump.sensor import _web_sensor_definitions

    coordinator = _coordinator(
        {
            "compressor_1": IdmWebSensorValue("Ein", 1.0),
            "high_pressure_error": IdmWebSensorValue("Aus", 0.0),
            "hotgas_temperature": IdmWebSensorValue("72.5°C", 72.5, "°C"),
        }
    )
    keys = {definition.key for definition in _web_sensor_definitions(coordinator)}

    assert "compressor_1" not in keys
    assert "high_pressure_error" not in keys
    assert "hotgas_temperature" in keys


def test_mixer_sensor_is_created_for_every_configured_circuit():
    from custom_components.idm_heatpump.sensor import _web_sensor_definitions

    coordinator = _coordinator({}, circuits=["a", "d"])

    definitions = {definition.key: definition for definition in _web_sensor_definitions(coordinator)}

    assert "mixer_heating_circuitD" in definitions
    assert "mixer_heating_circuitA" in definitions
    assert "mixer_heating_circuitB" not in definitions
    # Web flow temperatures duplicate the Modbus registers only when Modbus is used.
    assert "flow_temp_HK_D" in definitions


def test_camel_case_source_key_uses_normalized_translation_key():
    sensor = _entities_by_key(_coordinator({"pump_heating_circuitA": IdmWebSensorValue("Ein", 1.0)}))[
        "web_pump_heating_circuitA"
    ]

    assert sensor._attr_unique_id == "test_entry_web_pump_heating_circuitA"
    assert sensor.entity_description.translation_key == "web_pump_heating_circuit"
    assert sensor._attr_translation_placeholders == {"circuit": "A"}


def test_inverted_nc_binary_sensors():
    """Normally closed contacts (1=OK/closed, 0=Alarm/open) must invert their state."""
    entities = _entities_by_key(
        _coordinator(
            {
                "dewpoint_humidity_alarm": IdmWebSensorValue("1", 1.0),
                "ew_evu_lock_contact": IdmWebSensorValue("1", 1.0),
                "failure_eheating": IdmWebSensorValue("1", 1.0),
                "high_pressure_error": IdmWebSensorValue("1", 1.0),
            }
        )
    )

    # 1.0 = closed / normal operation -> is_on must be False (no alarm/lock/failure)
    assert entities["web_dewpoint_humidity_alarm"].is_on is False
    assert entities["web_ew_evu_lock_contact"].is_on is False
    assert entities["web_failure_eheating"].is_on is False
    assert entities["web_high_pressure_error"].is_on is False

    # 0.0 = open / triggered -> is_on must be True (alarm/lock/failure active)
    tripped_entities = _entities_by_key(
        _coordinator(
            {
                "dewpoint_humidity_alarm": IdmWebSensorValue("0", 0.0),
                "ew_evu_lock_contact": IdmWebSensorValue("0", 0.0),
                "failure_eheating": IdmWebSensorValue("0", 0.0),
                "high_pressure_error": IdmWebSensorValue("0", 0.0),
            }
        )
    )

    assert tripped_entities["web_dewpoint_humidity_alarm"].is_on is True
    assert tripped_entities["web_ew_evu_lock_contact"].is_on is True
    assert tripped_entities["web_failure_eheating"].is_on is True
    assert tripped_entities["web_high_pressure_error"].is_on is True


class TestExpectedPowerNaming:
    """The three "mom./prog. Leistung" web values are not live measurements.

    IDM reports the current *or projected* power for a mode, so the value stays
    non-zero while that mode is idle. Naming them "Momentane Leistung ..."
    promised a measurement the value does not deliver and read as a fault
    (#237).
    """

    def test_expected_power_names_do_not_promise_a_live_measurement(self):
        names = _translated_sensor_names("de")

        for key, mode in (
            ("web_current_expected_power_heating", "Heizen"),
            ("web_current_expected_power_cooling", "Kühlen"),
            ("web_current_expected_power_hotwater", "Warmwasser"),
        ):
            assert names[key] == f"Momentane/prognostizierte Leistung {mode} (Web)"

    def test_actual_electrical_power_stays_distinct(self):
        assert "prognostiziert" not in _translated_sensor_names("de")["web_current_electrical_power"]
        assert "projected" not in _translated_sensor_names("en")["web_current_electrical_power"]


def test_dhw_circulation_resolves_from_freshwater_values():
    """The circulation state arrives as on/off from the freshwater frame."""
    coordinator = _coordinator(
        {
            "dhw_circulation_active": IdmWebSensorValue(value="on", native_value=1.0),
        }
    )
    entities = _entities_by_key(coordinator)
    circulation = entities["web_dhw_circulation_active"]

    assert circulation.is_on is True
    assert circulation.available is True

    coordinator.web_supplement = IdmWebSupplement(
        sensor_values={"dhw_circulation_active": IdmWebSensorValue(value="off", native_value=0.0)}
    )
    assert circulation.is_on is False


def test_diff_temp_pump_resolves_from_system_overview_values():
    """The differential-temperature pump arrives as on/off (#750 capture)."""
    coordinator = _coordinator(
        {
            "diff_temp_pump_active": IdmWebSensorValue(value="on", native_value=1.0),
        }
    )
    entities = _entities_by_key(coordinator)
    pump = entities["web_diff_temp_pump_active"]

    assert pump.is_on is True
    assert pump.available is True

    coordinator.web_supplement = IdmWebSupplement(
        sensor_values={"diff_temp_pump_active": IdmWebSensorValue(value="off", native_value=0.0)}
    )
    assert pump.is_on is False
    assert pump.available is True


def test_state_stays_unknown_once_the_supplement_disappears():
    """``is_on`` must resolve to unknown, not keep the last boolean, without web."""
    coordinator = _coordinator({"compressor_1": IdmWebSensorValue("Ein", 1.0)})
    sensor = _entities_by_key(coordinator)["web_compressor_1"]
    coordinator.web_supplement = None

    assert sensor.is_on is None
    assert sensor.available is False


def test_device_info_falls_back_to_the_main_device():
    coordinator = _coordinator({"compressor_1": IdmWebSensorValue("Ein", 1.0)})
    main_info = {"identifiers": {("idm_heatpump", "test_entry")}}
    coordinator.device_info = MagicMock(return_value=main_info)

    sensor = _entities_by_key(coordinator)["web_compressor_1"]

    assert sensor.device_info is main_info


def test_pump_sensor_lands_on_its_heating_circuit_subdevice():
    """With the device hierarchy on, the pump belongs to its circuit device."""
    coordinator = _coordinator({"pump_heating_circuitA": IdmWebSensorValue("Ein", 1.0)})
    coordinator.device_hierarchy_enabled = True
    coordinator.hierarchy_device_ids = {}

    sensor = _entities_by_key(coordinator)["web_pump_heating_circuitA"]
    info = sensor.device_info

    assert info["name"] == "Heizkreis A"
    assert info["model"] == "Heizkreis"
    assert info["identifiers"] == {("idm_heatpump", "test_entry_heating_circuit_a")}


def test_hotwater_station_entities_need_a_station_in_the_settings():
    """Flow B108, flow switch B1 and pump M22 are listed whether or not a station exists (#809).

    The controller lists the rows on a storage-tank plant too, and an idle
    station reads like a missing one, so only the settings tree decides.
    """
    from custom_components.idm_heatpump.sensor import _web_sensor_definitions
    from custom_components.idm_heatpump.web_data import HOTWATER_STATION_VALUE_KEYS

    listed = {
        "hotwater_station_flowmeter": IdmWebSensorValue("0.0", 0.0, "L/min"),
        "hotwater_station_flow_switch": IdmWebSensorValue("Aus", 0),
        "hotwater_station_pump_percentage": IdmWebSensorValue("0.0", 0.0, "%"),
        "hotgas_temperature": IdmWebSensorValue("72.5°C", 72.5, "°C"),
    }

    def created(station: bool | None) -> set[str]:
        coordinator = _coordinator(listed)
        coordinator.web_supplement = IdmWebSupplement(sensor_values=listed, hotwater_station=station)
        sensors = {definition.key for definition in _web_sensor_definitions(coordinator)}
        binaries = {key.removeprefix("web_") for key in _entities_by_key(coordinator)}
        return sensors | binaries

    # Not determined and "has a station": the entities exist as before.
    assert set(HOTWATER_STATION_VALUE_KEYS) <= created(None)
    assert set(HOTWATER_STATION_VALUE_KEYS) <= created(True)
    without_station = created(False)
    assert not (set(HOTWATER_STATION_VALUE_KEYS) & without_station)
    assert {"hotgas_temperature", "compressor_1", "pump_heating_circuitA"} <= without_station
