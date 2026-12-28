"""Tests for calculated IDM heat-pump sensors."""

from __future__ import annotations

import math
from unittest.mock import MagicMock

import pytest
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import EntityCategory, UnitOfTemperature

from custom_components.idm_heatpump.calculated_sensors import (
    calculated_sensor_entities,
    differential_temperature_entities,
    evaluate_pv_surplus_state,
    pv_surplus_binary_entities,
)
from custom_components.idm_heatpump.coordinator import IdmCoordinator


def _coordinator(data: dict[str, object], unused: set[str] | None = None) -> MagicMock:
    coordinator = MagicMock()
    coordinator.data = data
    coordinator.unused_registers = unused or set()
    coordinator.last_update_success = True
    coordinator.config_entry.entry_id = "test_entry"
    coordinator.config_entry.title = "IDM"
    coordinator.model_name = "Navigator 10"
    coordinator.firmware_version = None
    coordinator.myidm_id = None
    # build_device_info delegates to the coordinator, and
    # set_hierarchy_device_ids has to land where hierarchy_device_ids reads, so
    # the mock gets the real implementations of both.
    coordinator._device_info_cache = None
    coordinator.device_info = lambda: IdmCoordinator.device_info(coordinator)
    coordinator.hierarchy_device_ids = {}
    coordinator.set_hierarchy_device_ids = lambda ids, _c=coordinator: setattr(_c, "hierarchy_device_ids", dict(ids))
    return coordinator


def _entities_by_key(coordinator: MagicMock):
    return {entity.entity_description.key: entity for entity in calculated_sensor_entities(coordinator)}


def test_creates_supported_calculated_sensors():
    entities = _entities_by_key(
        _coordinator(
            {
                "hp_flow_temp": 35.0,
                "hp_return_temp": 30.0,
                "heat_source_inlet_temp": 8.5,
                "heat_source_outlet_temp": 4.0,
                "dhw_temp_top": 48.0,
                "dhw_setpoint": 52.0,
            }
        )
    )

    assert entities["calculated_hp_temperature_delta"].native_value == 5.0
    assert entities["calculated_heat_source_temperature_delta"].native_value == 4.5
    assert entities["calculated_dhw_setpoint_deviation"].native_value == -4.0


def test_registers_only_sensors_with_all_sources_present():
    entities = _entities_by_key(_coordinator({"hp_flow_temp": 35.0, "hp_return_temp": 30.0}))

    assert set(entities) == {"calculated_hp_temperature_delta"}


def test_unused_source_prevents_registration():
    entities = _entities_by_key(
        _coordinator(
            {"hp_flow_temp": 35.0, "hp_return_temp": 30.0},
            unused={"hp_return_temp"},
        )
    )

    assert entities == {}


def test_invalid_value_makes_existing_sensor_unavailable():
    coordinator = _coordinator({"hp_flow_temp": 35.0, "hp_return_temp": 30.0})
    sensor = _entities_by_key(coordinator)["calculated_hp_temperature_delta"]

    coordinator.data["hp_return_temp"] = math.nan

    assert sensor.native_value is None
    assert sensor.available is False


def test_out_of_range_temperature_is_rejected():
    coordinator = _coordinator({"hp_flow_temp": 350.0, "hp_return_temp": 30.0})
    sensor = _entities_by_key(coordinator)["calculated_hp_temperature_delta"]

    # BL-003: source is present and finite, so the sensor stays available and
    # reports 'unknown' rather than the out-of-range delta.
    assert sensor.native_value is None
    assert sensor.available is True


def test_boolean_source_is_not_treated_as_temperature():
    coordinator = _coordinator({"hp_flow_temp": True, "hp_return_temp": 30.0})
    sensor = _entities_by_key(coordinator)["calculated_hp_temperature_delta"]

    assert sensor.native_value is None


def test_entity_metadata_and_unique_id():
    sensor = _entities_by_key(_coordinator({"hp_flow_temp": 35.0, "hp_return_temp": 30.0}))[
        "calculated_hp_temperature_delta"
    ]

    assert sensor._attr_unique_id == "test_entry_calculated_hp_temperature_delta"
    assert sensor.entity_description.native_unit_of_measurement == UnitOfTemperature.CELSIUS
    assert sensor.entity_description.device_class == SensorDeviceClass.TEMPERATURE_DELTA
    assert sensor.entity_description.state_class == SensorStateClass.MEASUREMENT
    assert sensor.entity_description.suggested_display_precision == 1


def test_values_are_recalculated_from_latest_snapshot():
    coordinator = _coordinator({"hp_flow_temp": 35.0, "hp_return_temp": 30.0})
    sensor = _entities_by_key(coordinator)["calculated_hp_temperature_delta"]

    assert sensor.native_value == 5.0
    coordinator.data = {"hp_flow_temp": 37.5, "hp_return_temp": 31.0}
    assert sensor.native_value == 6.5


def test_cop_is_thermal_over_electric_when_both_positive():
    coordinator = _coordinator(
        {
            "power_consumption_hp": 2.0,
            "thermal_power_flow_sensor": 8.0,
        }
    )
    sensor = _entities_by_key(coordinator)["calculated_cop"]

    assert sensor.native_value == 4.0
    assert sensor.available is True


def test_cop_suppressed_when_heat_pump_is_idle():
    """Issue #135 / BL-003: P_el = 0 (standby) yields state 'unknown', never
    division-by-zero. The sensor stays available (sources present) and reports
    no value while the heat pump is idle."""
    coordinator = _coordinator(
        {
            "power_consumption_hp": 0.0,
            "thermal_power_flow_sensor": 0.0,
        }
    )
    sensor = _entities_by_key(coordinator)["calculated_cop"]

    assert sensor.native_value is None
    assert sensor.available is True


def test_cop_suppressed_when_only_one_source_is_zero():
    coordinator = _coordinator(
        {
            "power_consumption_hp": 2.0,
            "thermal_power_flow_sensor": 0.0,
        }
    )
    sensor = _entities_by_key(coordinator)["calculated_cop"]

    assert sensor.native_value is None
    assert sensor.available is True


def test_cop_suppressed_below_meaningful_power_threshold():
    """Standby/commissioning band (<50 W) must not produce a misleading high COP."""
    coordinator = _coordinator(
        {
            "power_consumption_hp": 0.02,
            "thermal_power_flow_sensor": 0.1,
        }
    )
    sensor = _entities_by_key(coordinator)["calculated_cop"]

    assert sensor.native_value is None


def test_cop_handles_missing_and_nan_sources():
    # Missing source values -> unavailable
    coordinator = _coordinator({})
    assert "calculated_cop" not in _entities_by_key(coordinator)

    # NaN sentinel (unused register) -> treated as missing
    nan_coordinator = _coordinator(
        {
            "power_consumption_hp": math.nan,
            "thermal_power_flow_sensor": 1.0,
        }
    )
    sensor = _entities_by_key(nan_coordinator)["calculated_cop"]
    assert sensor.native_value is None
    assert sensor.available is False


def test_cop_entity_is_dimensionless():
    sensor = _entities_by_key(
        _coordinator(
            {
                "power_consumption_hp": 2.0,
                "thermal_power_flow_sensor": 8.0,
            }
        )
    )["calculated_cop"]

    assert sensor.entity_description.native_unit_of_measurement is None
    assert sensor.entity_description.device_class is None
    assert sensor.entity_description.state_class == SensorStateClass.MEASUREMENT
    assert sensor.entity_description.suggested_display_precision == 2
    assert sensor._attr_unique_id == "test_entry_calculated_cop"


def test_cop_not_registered_when_source_registers_unused():
    """If the installation reports a COP source register as unused, hide the sensor."""
    coordinator = _coordinator(
        {
            "power_consumption_hp": 2.0,
            "thermal_power_flow_sensor": 8.0,
        },
        unused={"thermal_power_flow_sensor"},
    )

    assert "calculated_cop" not in _entities_by_key(coordinator)


def test_cop_falls_back_to_current_power_when_flow_sensor_is_zero_or_missing():
    """Installations without a Vortex flow-sensor power reading report thermal output on current_power (1790)."""
    coordinator = _coordinator(
        {
            "power_consumption_hp": 0.62,
            "thermal_power_flow_sensor": 0.0,
            "current_power": 3.46,
        }
    )
    sensor = _entities_by_key(coordinator)["calculated_cop"]
    assert sensor.available is True
    assert sensor.native_value == 5.58

    # Also works when thermal_power_flow_sensor is marked unused or absent.
    fallback_only = _coordinator(
        {
            "power_consumption_hp": 0.62,
            "thermal_power_flow_sensor": 0.0,
            "current_power": 3.46,
        },
        unused={"thermal_power_flow_sensor"},
    )
    fallback_sensor = _entities_by_key(fallback_only)["calculated_cop"]
    assert fallback_sensor.available is True
    assert fallback_sensor.native_value == 5.58


def test_cop_uses_the_navigator_17_thermal_power():
    """Navigator 1.0/1.7 reports thermal output on thermal_power_total (1072)."""
    sensor = _entities_by_key(_coordinator({"power_consumption_hp": 2.0, "thermal_power_total": 9.0}))["calculated_cop"]
    assert sensor.available is True
    assert sensor.native_value == 4.5


def test_cop_entity_exists_on_navigator_17_while_idle():
    """The entity is created at idle and gets its value once the unit runs."""
    coordinator = _coordinator({"power_consumption_hp": 0.0, "thermal_power_total": 0.0})
    sensor = _entities_by_key(coordinator)["calculated_cop"]
    assert sensor.native_value is None
    coordinator.data = {"power_consumption_hp": 1.67, "thermal_power_total": 8.56}
    assert sensor.native_value == 5.13


def _flow_deviation_key(circuit: str) -> str:
    return f"calculated_hc_{circuit}_flow_deviation"


def test_flow_deviation_is_actual_minus_requested_setpoint():
    """Positive = the circuit runs above the flow setpoint it was asked for."""
    coordinator = _coordinator({"hc_a_flow_temp": 34.5, "hc_a_setpoint_flow_temp": 32.0})

    sensor = _entities_by_key(coordinator)[_flow_deviation_key("a")]

    assert sensor.native_value == 2.5
    assert sensor.available is True


def test_flow_deviation_is_negative_when_the_circuit_falls_short():
    coordinator = _coordinator({"hc_b_flow_temp": 28.0, "hc_b_setpoint_flow_temp": 32.0})

    sensor = _entities_by_key(coordinator)[_flow_deviation_key("b")]

    assert sensor.native_value == -4.0


def test_flow_deviation_created_for_every_configured_circuit_only():
    """Registers exist only for configured circuits, so only those get a sensor."""
    coordinator = _coordinator(
        {
            "hc_a_flow_temp": 34.0,
            "hc_a_setpoint_flow_temp": 32.0,
            "hc_c_flow_temp": 30.0,
            "hc_c_setpoint_flow_temp": 30.0,
        }
    )

    keys = set(_entities_by_key(coordinator))

    assert _flow_deviation_key("a") in keys
    assert _flow_deviation_key("c") in keys
    assert _flow_deviation_key("b") not in keys


def test_flow_deviation_needs_both_source_registers():
    coordinator = _coordinator({"hc_a_flow_temp": 34.0})

    assert _flow_deviation_key("a") not in _entities_by_key(coordinator)


def test_flow_deviation_survives_a_restart_while_the_circuit_is_idle():
    """An idle circuit reports the 0.0 sentinel; the entity must still exist.

    Creating it only when the plant happens to be running would make the
    entity's existence depend on the moment Home Assistant restarts.
    """
    coordinator = _coordinator(
        {"hc_a_flow_temp": 0.0, "hc_a_setpoint_flow_temp": 0.0},
        unused={"hc_a_flow_temp", "hc_a_setpoint_flow_temp"},
    )

    sensor = _entities_by_key(coordinator)[_flow_deviation_key("a")]

    assert sensor.available is False
    assert sensor.native_value is None


def test_flow_deviation_becomes_available_once_the_circuit_runs():
    coordinator = _coordinator(
        {"hc_a_flow_temp": 0.0, "hc_a_setpoint_flow_temp": 0.0},
        unused={"hc_a_flow_temp", "hc_a_setpoint_flow_temp"},
    )
    sensor = _entities_by_key(coordinator)[_flow_deviation_key("a")]

    coordinator.data = {"hc_a_flow_temp": 33.0, "hc_a_setpoint_flow_temp": 31.5}
    coordinator.unused_registers = set()

    assert sensor.available is True
    assert sensor.native_value == 1.5


def test_flow_deviation_is_suppressed_while_the_circuit_requests_nothing():
    """An idle circuit reports setpoint 0.0 — that must not become a deviation.

    0.0 is a normal operating state, not a declared sentinel, so the coordinator
    does not mark the register unused. Subtracting it published the measured
    flow temperature as if the circuit were overshooting by 26 K.
    """
    coordinator = _coordinator({"hc_d_flow_temp": 26.2, "hc_d_setpoint_flow_temp": 0.0})

    sensor = _entities_by_key(coordinator)[_flow_deviation_key("d")]

    # Sources are present and readable, so the entity stays available and
    # reports 'unknown' rather than dropping out entirely.
    assert sensor.available is True
    assert sensor.native_value is None


def test_flow_deviation_returns_once_the_circuit_requests_heat_again():
    coordinator = _coordinator({"hc_d_flow_temp": 26.2, "hc_d_setpoint_flow_temp": 0.0})
    sensor = _entities_by_key(coordinator)[_flow_deviation_key("d")]

    coordinator.data = {"hc_d_flow_temp": 33.0, "hc_d_setpoint_flow_temp": 35.0}

    assert sensor.native_value == -2.0


def test_flow_deviation_keeps_a_genuine_zero_deviation():
    """Flow exactly on setpoint is a real reading and must not be suppressed."""
    coordinator = _coordinator({"hc_a_flow_temp": 32.0, "hc_a_setpoint_flow_temp": 32.0})

    sensor = _entities_by_key(coordinator)[_flow_deviation_key("a")]

    assert sensor.native_value == 0.0


def test_flow_deviation_metadata():
    coordinator = _coordinator({"hc_a_flow_temp": 34.0, "hc_a_setpoint_flow_temp": 32.0})

    sensor = _entities_by_key(coordinator)[_flow_deviation_key("a")]

    assert sensor.entity_description.translation_key == "calculated_hc_flow_deviation"
    assert sensor._attr_translation_placeholders == {"circuit": "A"}
    assert sensor.entity_description.native_unit_of_measurement == UnitOfTemperature.CELSIUS
    assert sensor.entity_description.device_class == SensorDeviceClass.TEMPERATURE_DELTA
    assert sensor.entity_description.state_class == SensorStateClass.MEASUREMENT
    assert sensor._attr_unique_id == "test_entry_calculated_hc_a_flow_deviation"


_HP_FLOW_DEVIATION_KEY = "calculated_hp_flow_deviation"


def _hp_flow_coordinator(mode: object, hp_flow: float, setpoints: dict[str, float]):
    data: dict[str, object] = {
        "hp_flow_temp": hp_flow,
        "hp_operating_mode": mode,
    }
    data.update(setpoints)
    return _coordinator(data)


def test_hp_flow_deviation_tracks_the_highest_active_circuit_setpoint():
    """The heat pump serves the highest requesting circuit (probe 2026-10-20)."""
    coordinator = _hp_flow_coordinator(
        1,
        44.9,
        {"hc_a_setpoint_flow_temp": 47.5, "hc_d_setpoint_flow_temp": 28.0},
    )

    sensor = _entities_by_key(coordinator)[_HP_FLOW_DEVIATION_KEY]

    assert sensor.native_value == -2.6
    assert sensor.available is True


def test_hp_flow_deviation_is_suppressed_during_dhw_charge():
    """During a DHW charge the HP flow is charging temperature, not supply.

    Live probe: hp_flow 60-62 degC while the circuit setpoints stayed at
    their curve values — an unsuppressed deviation showed a ~+16 K overshoot.
    """
    coordinator = _hp_flow_coordinator(
        4,
        61.0,
        {"hc_a_setpoint_flow_temp": 44.7, "hc_d_setpoint_flow_temp": 25.9},
    )

    sensor = _entities_by_key(coordinator)[_HP_FLOW_DEVIATION_KEY]

    assert sensor.available is True
    assert sensor.native_value is None


def test_hp_flow_deviation_is_suppressed_outside_pure_heating_mode():
    """Standby, cooling, defrost and combined bitflags never publish."""
    setpoints = {"hc_a_setpoint_flow_temp": 44.7}
    for mode in (0, 2, 8, 5):
        coordinator = _hp_flow_coordinator(mode, 50.0, setpoints)

        sensor = _entities_by_key(coordinator)[_HP_FLOW_DEVIATION_KEY]

        assert sensor.native_value is None, f"mode {mode} must not publish"


def test_hp_flow_deviation_ignores_idle_circuit_setpoints():
    """A 0.0 no-request circuit must not cap the requested level."""
    coordinator = _hp_flow_coordinator(
        1,
        30.5,
        {"hc_a_setpoint_flow_temp": 0.0, "hc_d_setpoint_flow_temp": 28.0},
    )

    sensor = _entities_by_key(coordinator)[_HP_FLOW_DEVIATION_KEY]

    assert sensor.native_value == 2.5


def test_hp_flow_deviation_suppressed_when_no_circuit_requests_flow():
    coordinator = _hp_flow_coordinator(1, 40.0, {"hc_a_setpoint_flow_temp": 0.0})

    sensor = _entities_by_key(coordinator)[_HP_FLOW_DEVIATION_KEY]

    assert sensor.available is True
    assert sensor.native_value is None


def test_hp_flow_deviation_needs_flow_mode_and_a_usable_setpoint():
    coordinator = _coordinator({"hp_flow_temp": 40.0, "hp_operating_mode": 1})

    assert _HP_FLOW_DEVIATION_KEY not in _entities_by_key(coordinator)

    # A present-but-unused setpoint keeps the entity registered (register
    # presence governs existence, mirroring the circuit sensors) but it stays
    # unavailable until a usable setpoint exists.
    coordinator = _coordinator(
        {"hp_flow_temp": 40.0, "hp_operating_mode": 1, "hc_a_setpoint_flow_temp": 45.0},
        unused={"hc_a_setpoint_flow_temp"},
    )

    sensor = _entities_by_key(coordinator)[_HP_FLOW_DEVIATION_KEY]

    assert sensor.available is False
    assert sensor.native_value is None


def test_hp_flow_deviation_metadata():
    coordinator = _hp_flow_coordinator(1, 44.9, {"hc_a_setpoint_flow_temp": 47.5})

    sensor = _entities_by_key(coordinator)[_HP_FLOW_DEVIATION_KEY]

    assert sensor.entity_description.translation_key == _HP_FLOW_DEVIATION_KEY
    assert sensor.entity_description.native_unit_of_measurement == UnitOfTemperature.CELSIUS
    assert sensor.entity_description.device_class == SensorDeviceClass.TEMPERATURE_DELTA
    assert sensor.entity_description.state_class == SensorStateClass.MEASUREMENT
    assert sensor._attr_unique_id == f"test_entry_{_HP_FLOW_DEVIATION_KEY}"


def test_unconfigured_circuit_sentinel_stays_unavailable():
    """A circuit that is not configured reports -1.0 permanently."""
    coordinator = _coordinator(
        {"hc_g_flow_temp": -1.0, "hc_g_setpoint_flow_temp": -1.0},
        unused={"hc_g_flow_temp", "hc_g_setpoint_flow_temp"},
    )

    sensor = _entities_by_key(coordinator)[_flow_deviation_key("g")]

    assert sensor.available is False


def test_flow_deviation_joins_its_heating_circuit_subdevice():
    """With hierarchy enabled the sensor belongs next to its circuit's values."""
    coordinator = _coordinator({"hc_a_flow_temp": 34.0, "hc_a_setpoint_flow_temp": 32.0})
    coordinator.device_hierarchy_enabled = True

    sensor = _entities_by_key(coordinator)[_flow_deviation_key("a")]

    assert sensor.device_info["name"] == "Heizkreis A"


def test_flow_deviation_stays_on_the_main_device_without_hierarchy():
    coordinator = _coordinator({"hc_a_flow_temp": 34.0, "hc_a_setpoint_flow_temp": 32.0})
    coordinator.device_hierarchy_enabled = False

    sensor = _entities_by_key(coordinator)[_flow_deviation_key("a")]

    assert sensor.device_info["name"] == coordinator.config_entry.title


def test_existing_calculated_sensors_keep_the_main_device():
    """Moving an already-registered entity to another device is out of scope."""
    coordinator = _coordinator(
        {
            "hp_flow_temp": 35.0,
            "hp_return_temp": 30.0,
            "dhw_temp_top": 48.0,
            "dhw_setpoint": 52.0,
        }
    )
    coordinator.device_hierarchy_enabled = True

    entities = _entities_by_key(coordinator)

    for key in ("calculated_hp_temperature_delta", "calculated_dhw_setpoint_deviation"):
        assert entities[key].device_info["name"] == coordinator.config_entry.title


# ---------------------------------------------------------------------------
# PV surplus operation binary sensor (issue #353)
# ---------------------------------------------------------------------------


def _pv_entities(coordinator: MagicMock):
    return pv_surplus_binary_entities(coordinator)


def test_pv_surplus_not_created_without_any_source():
    assert _pv_entities(_coordinator({"outdoor_temp": 5.0})) == []


def test_pv_surplus_requires_surplus_and_consumption_half():
    only_surplus = _coordinator({"pv_surplus": 1.5})
    assert _pv_entities(only_surplus) == []

    only_consumption = _coordinator({"power_consumption_hp": 2.0})
    assert _pv_entities(only_consumption) == []

    both = _coordinator({"pv_surplus": 1.5, "hp_operating_mode": 1})
    assert len(_pv_entities(both)) == 1


def test_pv_surplus_on_when_surplus_signalled_and_heat_pump_running():
    sensor = _pv_entities(_coordinator({"pv_surplus": 1.5, "power_consumption_hp": 2.2}))[0]

    assert sensor.is_on is True
    assert sensor.available is True


def test_pv_surplus_off_below_surplus_threshold():
    sensor = _pv_entities(_coordinator({"pv_surplus": 0.02, "power_consumption_hp": 2.2}))[0]

    assert sensor.is_on is False


def test_pv_surplus_off_when_heat_pump_idle():
    sensor = _pv_entities(_coordinator({"pv_surplus": 1.5, "power_consumption_hp": 0.0}))[0]

    assert sensor.is_on is False


def test_pv_surplus_off_for_negative_surplus():
    """A negative GLT surplus value (grid draw) is finite and signals 'no surplus'."""
    sensor = _pv_entities(_coordinator({"pv_surplus": -1.2, "hp_operating_mode": 1}))[0]

    assert sensor.is_on is False


def test_pv_surplus_smart_grid_supergreen_counts_as_surplus():
    sensor = _pv_entities(_coordinator({"smart_grid_status": 4, "hp_operating_mode": 1}))[0]

    assert sensor.is_on is True


def test_pv_surplus_smart_grid_green_is_not_surplus():
    sensor = _pv_entities(_coordinator({"smart_grid_status": 2, "hp_operating_mode": 1}))[0]

    assert sensor.is_on is False


def test_pv_surplus_ignores_the_smart_grid_no_value_sentinel():
    """Issue #894: a controller with the utility lock program enabled answers 255 on
    register 90, the UCHAR "no value" sentinel. It is no traffic light — neither
    Supergreen nor a fault — so it decides nothing while the heat pump runs."""
    state = evaluate_pv_surplus_state({"smart_grid_status": 255, "hp_operating_mode": 1})

    assert state.surplus_available is None
    assert state.surplus_sources == ()
    assert state.heat_pump_running is True
    assert state.is_on is None


def test_pv_surplus_power_register_preferred_over_operating_mode():
    sensor = _pv_entities(_coordinator({"pv_surplus": 1.5, "power_consumption_hp": 0.0, "hp_operating_mode": 1}))[0]

    assert sensor.is_on is False
    assert sensor.extra_state_attributes["power_source"] == "power_consumption_hp"


def test_pv_surplus_unknown_when_operating_mode_undecidable():
    """BL-003: sources present and finite, but an undocumented mode value keeps
    the combined state 'unknown' instead of inventing a decision."""
    sensor = _pv_entities(_coordinator({"pv_surplus": 1.5, "hp_operating_mode": 5}))[0]

    assert sensor.is_on is None
    assert sensor.available is True


def test_pv_surplus_unavailable_when_all_surplus_sources_go_nan():
    """A NaN source mirrors the calculated-sensor contract: unavailable (BL-003)."""
    coordinator = _coordinator({"pv_surplus": 1.5, "hp_operating_mode": 1})
    sensor = _pv_entities(coordinator)[0]

    coordinator.data["pv_surplus"] = math.nan

    assert sensor.available is False


def test_pv_surplus_unavailable_when_all_sources_become_unused():
    coordinator = _coordinator({"pv_surplus": 1.5, "hp_operating_mode": 1})
    sensor = _pv_entities(coordinator)[0]

    coordinator.unused_registers = {"pv_surplus", "hp_operating_mode"}

    assert sensor.available is False


def test_pv_surplus_not_registered_when_sources_unused():
    coordinator = _coordinator(
        {"pv_surplus": 1.5, "hp_operating_mode": 1},
        unused={"hp_operating_mode"},
    )
    # No surplus replacement source either.
    assert _pv_entities(coordinator) == []


def test_pv_surplus_entity_metadata_and_attributes():
    sensor = _pv_entities(_coordinator({"pv_surplus": 1.5, "power_consumption_hp": 2.2}))[0]

    assert sensor._attr_unique_id == "test_entry_calculated_pv_surplus_operation"
    assert sensor.entity_description.translation_key == "calculated_pv_surplus_operation"
    assert sensor.entity_description.icon == "mdi:solar-power"
    assert sensor.entity_description.entity_category == EntityCategory.DIAGNOSTIC

    attributes = sensor.extra_state_attributes
    assert attributes["surplus_threshold_kw"] == 0.05
    assert attributes["min_power_kw"] == 0.05
    assert attributes["surplus_sources_active"] == ["pv_surplus"]
    assert attributes["pv_surplus_kw"] == 1.5
    assert attributes["power_consumption_kw"] == 2.2
    assert attributes["power_source"] == "power_consumption_hp"
    assert attributes["calculation"] == "surplus_signalled AND heat_pump_consuming_power"


def test_pv_surplus_joins_analytics_subdevice_in_hierarchy_mode():
    coordinator = _coordinator({"pv_surplus": 1.5, "hp_operating_mode": 1})
    coordinator.device_hierarchy_enabled = True
    sensor = _pv_entities(coordinator)[0]

    assert sensor.device_info["name"] != coordinator.config_entry.title


def test_pv_surplus_state_recalculated_from_latest_snapshot():
    coordinator = _coordinator({"pv_surplus": 1.5, "hp_operating_mode": 1})
    sensor = _pv_entities(coordinator)[0]

    assert sensor.is_on is True

    coordinator.data = {"pv_surplus": 0.0, "hp_operating_mode": 1}
    assert sensor.is_on is False


def test_flow_deviation_none_when_flow_temperature_implausible():
    """A valid setpoint with an implausible flow reading stays 'unknown' (BL-003)."""
    coordinator = _coordinator({"hc_a_flow_temp": 250.0, "hc_a_setpoint_flow_temp": 32.0})

    sensor = _entities_by_key(coordinator)[_flow_deviation_key("a")]

    assert sensor.native_value is None
    assert sensor.available is True


def test_cop_suppressed_for_negative_power_measurement():
    """A negative electrical power reading is an artefact, never a COP operand.

    Covers both guards: _power rejects the negative value and _cop then has no
    electrical operand left.
    """
    coordinator = _coordinator({"power_consumption_hp": -1.0, "thermal_power_flow_sensor": 4.0})

    sensor = _entities_by_key(coordinator)["calculated_cop"]

    assert sensor.native_value is None
    assert sensor.available is True


def test_existing_sensor_unavailable_when_the_snapshot_becomes_empty():
    coordinator = _coordinator({"hp_flow_temp": 35.0, "hp_return_temp": 30.0})
    sensor = _entities_by_key(coordinator)["calculated_hp_temperature_delta"]
    assert sensor.native_value == 5.0

    coordinator.data = {}

    assert sensor.available is False
    assert sensor.native_value is None


def test_differential_temperature_entities_for_selected_circuits():
    """The opt-in differential circuits get the reference-minus-storage sensor."""
    coordinator = _coordinator({"hc_a_flow_temp": 30.0, "hc_a_room_temp": 21.0})
    coordinator.config_entry.options = {"heating_circuits": ["a"], "differential_circuits": ["a"]}

    entities = differential_temperature_entities(coordinator)

    assert [entity.entity_description.key for entity in entities] == ["hc_a_temperature_difference"]
    sensor = entities[0]
    assert sensor.native_value == -9.0
    assert sensor.entity_description.translation_key == "hc_temperature_difference"
    assert sensor._attr_translation_placeholders == {"circuit": "A"}
    assert sensor.entity_description.native_unit_of_measurement == "K"
    # A differential circuit is served by the difference, not the flow deviation.
    assert _flow_deviation_key("a") not in _entities_by_key(coordinator)


def test_pv_surplus_evaluation_rejects_non_finite_sources():
    state = evaluate_pv_surplus_state({"pv_surplus": math.inf, "power_consumption_hp": 2.2})
    assert state.pv_surplus_kw is None
    assert state.surplus_available is None
    assert state.heat_pump_running is True
    assert state.is_on is None

    state = evaluate_pv_surplus_state({"smart_grid_status": math.inf, "hp_operating_mode": 1})
    assert state.surplus_available is None
    assert state.is_on is None

    state = evaluate_pv_surplus_state({"pv_surplus": 1.5, "hp_operating_mode": math.inf})
    assert state.surplus_available is True
    assert state.heat_pump_running is None
    assert state.power_source is None
    assert state.is_on is None


def test_pv_surplus_stays_on_the_main_device_without_hierarchy():
    coordinator = _coordinator({"pv_surplus": 1.5, "hp_operating_mode": 1})
    coordinator.device_hierarchy_enabled = False

    sensor = _pv_entities(coordinator)[0]

    assert sensor.device_info["name"] == coordinator.config_entry.title


def test_pv_surplus_unknown_with_bare_attributes_when_the_snapshot_becomes_empty():
    coordinator = _coordinator({"pv_surplus": 1.5, "hp_operating_mode": 1})
    sensor = _pv_entities(coordinator)[0]
    assert sensor.is_on is True

    coordinator.data = {}

    assert sensor.is_on is None
    assert sensor.extra_state_attributes == {}
    assert sensor.available is False


def test_uninitialized_temperature_sentinel_marks_calculated_sensor_unavailable():
    coordinator = _coordinator({"hp_flow_temp": 35.0, "hp_return_temp": -327.3})
    sensor = _entities_by_key(coordinator)["calculated_hp_temperature_delta"]

    assert sensor.available is False
    assert sensor.native_value is None


def test_pv_surplus_evaluation_ignores_unused_registers():
    state = evaluate_pv_surplus_state(
        {"pv_surplus": 1.5, "power_consumption_hp": 2.2},
        unused_registers={"pv_surplus"},
    )
    assert state.pv_surplus_kw is None
    assert state.surplus_available is None
    assert state.is_on is None


def test_carnot_efficiency_sensor_calculates_quality_grade() -> None:
    coordinator = _coordinator(
        {
            "power_consumption_hp": 4.47,
            "thermal_power_flow_sensor": 13.44,
            "hp_flow_temp": 49.32,
            "outdoor_temp": 5.03,
        }
    )
    sensors = {s.entity_description.key: s for s in calculated_sensor_entities(coordinator)}
    carnot = sensors["calculated_carnot_efficiency"]
    assert carnot.native_value is not None
    assert abs(carnot.native_value - 41.3) < 0.2
    attrs = carnot.extra_state_attributes
    assert attrs is not None
    assert attrs["source_register"] == "outdoor_temp"
    assert attrs["actual_cop"] == 3.01
    assert abs(attrs["carnot_cop"] - 7.28) < 0.05


def test_heating_curve_preview_sensor_projects_from_live_setpoint() -> None:
    coordinator = _coordinator(
        {
            "hc_a_setpoint_flow_temp": 46.78,
            "hc_a_heating_curve": 0.3,
            "outdoor_temp_avg": 6.36,
        }
    )
    sensors = {s.entity_description.key: s for s in calculated_sensor_entities(coordinator)}
    preview = sensors["calculated_hc_a_heating_curve_preview"]
    assert preview.native_value is not None
    assert abs(preview.native_value - 51.7) < 0.1
    attrs = preview.extra_state_attributes
    assert attrs is not None
    assert attrs["slope"] == 0.3
    assert abs(attrs["curve_points"]["-10"] - 51.7) < 0.1
    assert abs(attrs["curve_points"]["0"] - 48.7) < 0.1


def test_all_signed_temperature_differences_use_delta_device_class():
    """#886: only differences may use the offset-free temperature converter."""
    from custom_components.idm_heatpump.calculated_sensors import (
        CALCULATED_SENSOR_DEFINITIONS,
        DIFFERENTIAL_TEMPERATURE_DEFINITIONS,
        FLOW_DEVIATION_DEFINITIONS,
        HEATING_CURVE_PREVIEW_DEFINITIONS,
        HP_FLOW_DEVIATION_DEFINITION,
    )

    deltas = (*CALCULATED_SENSOR_DEFINITIONS[:3], *FLOW_DEVIATION_DEFINITIONS, HP_FLOW_DEVIATION_DEFINITION)
    assert len(deltas) == 11
    for definition in deltas:
        assert definition.device_class == SensorDeviceClass.TEMPERATURE_DELTA
        assert definition.native_unit_of_measurement == UnitOfTemperature.CELSIUS
    assert all(d.device_class == SensorDeviceClass.TEMPERATURE for d in HEATING_CURVE_PREVIEW_DEFINITIONS)
    assert all(
        d.device_class is None and d.native_unit_of_measurement == "K" for d in DIFFERENTIAL_TEMPERATURE_DEFINITIONS
    )


def test_hp_flow_deviation_exposes_operands_and_source():
    coordinator = _hp_flow_coordinator(1, 42.70, {"hc_a_setpoint_flow_temp": 37.95, "hc_c_setpoint_flow_temp": 50.0})
    coordinator.data["heat_sink_flow_temp"] = 38.85
    sensor = _entities_by_key(coordinator)[_HP_FLOW_DEVIATION_KEY]
    assert sensor.native_value == -7.30
    assert sensor.extra_state_attributes == {
        "flow_temperature_c": 42.70,
        "flow_temperature_source": "modbus:hp_flow_temp",
        "reference_temperature_c": 50.0,
        "reference_kind": "highest_heating_circuit_flow_setpoint",
        "reference_registers": ["hc_c_setpoint_flow_temp"],
    }
    coordinator.data["web_hp_flow_temperature_source"] = "intermediate_flow_temperature"
    assert sensor.extra_state_attributes["flow_temperature_source"] == "web:intermediate_flow_temperature"
    coordinator.data["hp_operating_mode"] = 0
    assert sensor.extra_state_attributes is None


def test_separated_loop_flow_diagnostic_887():
    coordinator = _hp_flow_coordinator(1, -1.0, {"hc_a_setpoint_flow_temp": 38.18, "hc_c_setpoint_flow_temp": 0.0})
    coordinator.data["heat_sink_flow_temp"] = 48.45
    coordinator.hp_flow_sentinels = (-1.0,)
    coordinator.unused_registers = {"hp_flow_temp"}
    coordinator.web_alive = True
    reading = MagicMock(native_value=50.90)
    coordinator.web_supplement.sensor_values = {"intermediate_flow_temperature": reading}
    sensor = _entities_by_key(coordinator)[_HP_FLOW_DEVIATION_KEY]
    original = coordinator.data.copy()
    assert sensor.available
    assert sensor.native_value == 12.72
    assert sensor.extra_state_attributes == {
        "flow_temperature_source": "web:intermediate_flow_temperature",
        "flow_temperature_c": 50.90,
        "reference_temperature_c": 38.18,
        "reference_kind": "highest_heating_circuit_flow_setpoint",
        "reference_registers": ["hc_a_setpoint_flow_temp"],
    }
    assert coordinator.data == original
    coordinator.unused_registers.clear()  # Displaying unused registers must not turn -1 into a reading.
    assert sensor.native_value == 12.72
    coordinator.data["hp_operating_mode"] = 2
    assert sensor.native_value is None
    assert sensor.extra_state_attributes is None
    coordinator.data["hp_operating_mode"] = 1
    coordinator.web_alive = False
    assert sensor.available
    assert sensor.native_value is None
    assert sensor.extra_state_attributes == {"diagnostic_reason": "no_usable_flow_temperature"}
    coordinator.web_alive = True
    for invalid in (None, True, math.nan, math.inf, -327.3, -1.0, 250.0):
        reading.native_value = invalid
        assert sensor.native_value is None
    reading.native_value = 50.90
    coordinator.data["hp_flow_temp"] = 40.0
    coordinator.data["web_hp_flow_temperature_source"] = "flow_temperature"
    assert sensor.native_value == 1.82
    assert sensor.extra_state_attributes["flow_temperature_source"] == "web:flow_temperature"
    del coordinator.data["web_hp_flow_temperature_source"]
    assert sensor.extra_state_attributes["flow_temperature_source"] == "modbus:hp_flow_temp"
    coordinator.data["hp_flow_temp"] = -1.0
    coordinator.update_interval = None
    assert sensor.native_value is None


def _carnot_data(flow: float, source: float, electric: float = 4.0, thermal: float = 8.0) -> dict[str, object]:
    return {
        "power_consumption_hp": electric,
        "thermal_power_flow_sensor": thermal,
        "hp_flow_temp": flow,
        "heat_source_inlet_temp": source,
    }


def test_carnot_efficiency_needs_a_usable_heat_source_temperature():
    """Neither heat-source register reports a value: no efficiency, no attributes."""
    coordinator = _coordinator(
        {
            "power_consumption_hp": 4.0,
            "thermal_power_flow_sensor": 8.0,
            "hp_flow_temp": 49.0,
        }
    )

    sensor = _entities_by_key(coordinator)["calculated_carnot_efficiency"]

    assert sensor.available is True
    assert sensor.native_value is None
    assert sensor.extra_state_attributes is None


def test_carnot_efficiency_needs_a_plausible_flow_temperature():
    """An out-of-band flow reading cannot anchor the ideal COP (BL-003)."""
    coordinator = _coordinator(_carnot_data(flow=350.0, source=8.0))

    sensor = _entities_by_key(coordinator)["calculated_carnot_efficiency"]

    assert sensor.native_value is None
    assert sensor.extra_state_attributes is None


def test_carnot_efficiency_needs_a_real_temperature_lift():
    """A 1 K lift stays below the guard: the ideal COP is refused, not divided by."""
    coordinator = _coordinator(_carnot_data(flow=45.0, source=44.0))

    sensor = _entities_by_key(coordinator)["calculated_carnot_efficiency"]

    assert sensor.native_value is None
    assert sensor.extra_state_attributes is None


def test_carnot_efficiency_is_suppressed_when_it_exceeds_100_percent():
    """A COP far above the ideal one is a corrupted sample, not a quality grade."""
    coordinator = _coordinator(_carnot_data(flow=-20.0, source=-23.0, electric=0.5, thermal=1000.0))

    sensor = _entities_by_key(coordinator)["calculated_carnot_efficiency"]

    assert sensor.native_value is None
    assert sensor.extra_state_attributes is None


def test_sensors_without_a_details_hook_publish_no_attributes():
    """The plain deltas carry no diagnostic attributes — none is not an empty dict."""
    coordinator = _coordinator({"hp_flow_temp": 35.0, "hp_return_temp": 30.0})

    sensor = _entities_by_key(coordinator)["calculated_hp_temperature_delta"]

    assert sensor.native_value == 5.0
    assert sensor.extra_state_attributes is None


def _preview_data(
    slope: object, setpoint: float = 46.78, outdoor_avg: object = 6.0, outdoor: object = None
) -> dict[str, object]:
    data: dict[str, object] = {
        "hc_a_setpoint_flow_temp": setpoint,
        "hc_a_heating_curve": slope,
    }
    if outdoor_avg is not None:
        data["outdoor_temp_avg"] = outdoor_avg
    if outdoor is not None:
        data["outdoor_temp"] = outdoor
    return data


def test_heating_curve_preview_is_suppressed_while_the_circuit_requests_nothing():
    """The idle 0.0 setpoint is "no request", never a curve anchored at 0 °C."""
    coordinator = _coordinator(_preview_data(slope=0.3, setpoint=0.0, outdoor_avg=None, outdoor=6.0))

    sensor = _entities_by_key(coordinator)["calculated_hc_a_heating_curve_preview"]

    assert sensor.available is True
    assert sensor.native_value is None
    assert sensor.extra_state_attributes is None


def test_heating_curve_preview_rejects_a_non_numeric_slope():
    """A text placeholder on the slope register keeps the preview unknown."""
    coordinator = _coordinator(_preview_data(slope="0.3"))

    sensor = _entities_by_key(coordinator)["calculated_hc_a_heating_curve_preview"]

    assert sensor.available is True
    assert sensor.native_value is None
    assert sensor.extra_state_attributes is None


@pytest.mark.parametrize("slope", [6.0, -0.5])
def test_heating_curve_preview_rejects_an_out_of_range_slope(slope):
    """Slopes outside the controller's 0..5 band are artefacts, not curves."""
    coordinator = _coordinator(_preview_data(slope=slope))

    sensor = _entities_by_key(coordinator)["calculated_hc_a_heating_curve_preview"]

    assert sensor.native_value is None
    assert sensor.extra_state_attributes is None


def test_heating_curve_preview_falls_back_to_the_instant_outdoor_temperature():
    """Without the averaged register the preview anchors on outdoor_temp itself.

    Design point (46.78 + 0.3 * (5 - (-10))) = 51.28 °C, rounded to one decimal.
    """
    coordinator = _coordinator(_preview_data(slope=0.3, outdoor_avg=None, outdoor=5.0))

    sensor = _entities_by_key(coordinator)["calculated_hc_a_heating_curve_preview"]

    assert sensor.native_value == 51.3
    attrs = sensor.extra_state_attributes
    assert attrs is not None
    assert attrs["anchor_outdoor_temp"] == 5.0
    assert attrs["anchor_flow_setpoint"] == 46.8
    # The design outdoor is a curve point, so both read the same value; one
    # colder step (+0.3 K per degree) confirms the slope came along.
    assert attrs["curve_points"]["-10"] == 51.3
    assert attrs["curve_points"]["-15"] == 52.8


def test_heating_curve_preview_is_unknown_without_a_usable_outdoor_temperature():
    """An implausible average with no fallback register anchors on nothing."""
    coordinator = _coordinator(_preview_data(slope=0.3, outdoor_avg=350.0))

    sensor = _entities_by_key(coordinator)["calculated_hc_a_heating_curve_preview"]

    assert sensor.available is True
    assert sensor.native_value is None
    assert sensor.extra_state_attributes is None
