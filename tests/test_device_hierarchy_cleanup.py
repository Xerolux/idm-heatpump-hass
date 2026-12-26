"""Tests for controlled cleanup of IDM hierarchy devices."""

from __future__ import annotations

from types import MappingProxyType
from unittest.mock import MagicMock, patch

from idm_heatpump import DataType, RegisterDef

from custom_components.idm_heatpump.const import DOMAIN
from custom_components.idm_heatpump.coordinator import IdmCoordinator
from custom_components.idm_heatpump.device_hierarchy import (
    cleanup_deconfigured_heating_circuit_entities,
    cleanup_disabled_feature_entities,
    cleanup_stale_hierarchy_devices,
    expected_subdevice_identifiers,
)


def _register(name: str) -> RegisterDef:
    return RegisterDef(address=100, datatype=DataType.FLOAT, name=name)


def _coordinator(*, enabled: bool, register_names: tuple[str, ...] = ()) -> MagicMock:
    coordinator = MagicMock(spec=IdmCoordinator)
    coordinator.device_hierarchy_enabled = enabled
    coordinator.config_entry = MagicMock()
    coordinator.config_entry.entry_id = "entry"
    coordinator.active_registers = [_register(name) for name in register_names]
    coordinator.web_value_keys = ()
    return coordinator


def _device(identifier: tuple[str, str], device_id: str) -> MagicMock:
    """Build an ordinary device double.

    ``parent_device_id`` is set explicitly: production code tells an ordinary
    device from a child device by that attribute, and a bare ``MagicMock``
    would answer every ``getattr`` with a truthy mock.
    """
    device = MagicMock()
    device.id = device_id
    device.identifiers = {identifier}
    device.parent_device_id = None
    return device


def _child_device(identifier: tuple[str, str], device_id: str, parent_device_id: str) -> MagicMock:
    """Build a child device double, as Home Assistant 2026.9 and newer create."""
    device = MagicMock()
    device.id = device_id
    device.identifiers = {identifier}
    device.parent_device_id = parent_device_id
    return device


def test_expected_identifiers_include_zone_parent_for_room() -> None:
    coordinator = _coordinator(
        enabled=True,
        register_names=("hc_b_flow_temp", "zm2_room4_temp"),
    )

    assert expected_subdevice_identifiers(coordinator) == {
        (DOMAIN, "entry_heating_circuit_b"),
        (DOMAIN, "entry_zone_module_2"),
        (DOMAIN, "entry_zone_module_2_room_4"),
        (DOMAIN, "entry_module_diagnostics"),
    }


def test_disabled_hierarchy_has_no_expected_subdevices() -> None:
    coordinator = _coordinator(enabled=False, register_names=("hc_a_flow_temp",))

    assert expected_subdevice_identifiers(coordinator) == set()


def test_cleanup_detaches_only_stale_hierarchy_devices() -> None:
    coordinator = _coordinator(enabled=True, register_names=("hc_a_flow_temp",))
    registry = MagicMock()
    current = _device((DOMAIN, "entry_heating_circuit_a"), "current")
    stale = _device((DOMAIN, "entry_zone_module_3"), "stale")
    main = _device((DOMAIN, "entry"), "main")
    unrelated = _device(("other", "entry_zone_module_3"), "unrelated")

    with (
        patch(
            "custom_components.idm_heatpump.device_hierarchy.dr.async_get",
            return_value=registry,
        ),
        patch(
            "custom_components.idm_heatpump.device_hierarchy.dr.async_entries_for_config_entry",
            return_value=[current, stale, main, unrelated],
        ),
        patch(
            "custom_components.idm_heatpump.device_hierarchy.er.async_get",
            return_value=MagicMock(),
        ),
        patch(
            "custom_components.idm_heatpump.device_hierarchy.er.async_entries_for_device",
            return_value=[MagicMock()],
        ),
    ):
        cleanup_stale_hierarchy_devices(MagicMock(), coordinator)

    registry.async_update_device.assert_called_once_with(
        "stale",
        remove_config_entry_id="entry",
    )


def test_disabling_hierarchy_detaches_all_subdevices_but_not_main() -> None:
    coordinator = _coordinator(enabled=False)
    registry = MagicMock()
    heating = _device((DOMAIN, "entry_heating_circuit_a"), "heating")
    room = _device((DOMAIN, "entry_zone_module_1_room_1"), "room")
    main = _device((DOMAIN, "entry"), "main")

    with (
        patch(
            "custom_components.idm_heatpump.device_hierarchy.dr.async_get",
            return_value=registry,
        ),
        patch(
            "custom_components.idm_heatpump.device_hierarchy.dr.async_entries_for_config_entry",
            return_value=[heating, room, main],
        ),
    ):
        cleanup_stale_hierarchy_devices(MagicMock(), coordinator)

    assert registry.async_update_device.call_count == 2
    registry.async_update_device.assert_any_call(
        "heating",
        remove_config_entry_id="entry",
    )
    registry.async_update_device.assert_any_call(
        "room",
        remove_config_entry_id="entry",
    )


def _entity(unique_id: str, entity_id: str) -> MagicMock:
    entity = MagicMock()
    entity.unique_id = unique_id
    entity.entity_id = entity_id
    return entity


def _circuit_coordinator(circuits: list[str]) -> MagicMock:
    coordinator = MagicMock(spec=IdmCoordinator)
    coordinator.config_entry = MagicMock()
    coordinator.config_entry.entry_id = "entry"
    coordinator.config_entry.options = {"heating_circuits": circuits}
    coordinator.active_registers = []
    return coordinator


def _run_entity_cleanup(coordinator: MagicMock, entities: list[MagicMock]) -> MagicMock:
    registry = MagicMock()
    with (
        patch(
            "custom_components.idm_heatpump.device_hierarchy.er.async_get",
            return_value=registry,
        ),
        patch(
            "custom_components.idm_heatpump.device_hierarchy.er.async_entries_for_config_entry",
            return_value=entities,
        ),
    ):
        cleanup_deconfigured_heating_circuit_entities(MagicMock(), coordinator)
    return registry


def _run_feature_cleanup(options: dict[str, object], entities: list[MagicMock]) -> MagicMock:
    coordinator = _circuit_coordinator(["a"])
    coordinator.config_entry.options = MappingProxyType(options)
    registry = MagicMock()
    with (
        patch("custom_components.idm_heatpump.device_hierarchy.er.async_get", return_value=registry),
        patch(
            "custom_components.idm_heatpump.device_hierarchy.er.async_entries_for_config_entry",
            return_value=entities,
        ),
    ):
        cleanup_disabled_feature_entities(MagicMock(), coordinator)
    return registry


def test_reconfigure_removes_only_switched_off_feature_entities() -> None:
    entities = [
        _entity("entry_health_report", "sensor.health"),
        _entity("entry_health_low_cop", "binary_sensor.health"),
        _entity("entry_weather_preheat_advice", "sensor.weather"),
        _entity("entry_heating_curve_advice", "sensor.curve"),
        _entity("entry_energy_cop_total", "sensor.energy"),
        _entity("entry_idm_api_version", "sensor.version"),
        _entity("other_health_report", "sensor.foreign"),
    ]
    registry = _run_feature_cleanup({"health_monitor": False, "weather_preheat_advisory": False}, entities)

    assert {call.args[0] for call in registry.async_remove.call_args_list} == {
        "sensor.health",
        "binary_sensor.health",
        "sensor.weather",
        "sensor.curve",
    }


def test_reconfigure_keeps_reenabled_health_and_weather_entities() -> None:
    entities = [
        _entity("entry_health_report", "sensor.health"),
        _entity("entry_weather_preheat_advice", "sensor.weather"),
    ]
    registry = _run_feature_cleanup(
        {
            "health_monitor": True,
            "weather_preheat_advisory": True,
            "weather_entity": "weather.home",
        },
        entities,
    )

    registry.async_remove.assert_not_called()


def test_vanilla_profile_removes_smart_analysis_entities() -> None:
    entities = [
        _entity("entry_analysis_heat_pump_cycles_recorded", "sensor.cycles"),
        _entity("entry_energy_cost_today", "sensor.cost"),
        _entity("entry_calculated_cop", "sensor.cop"),
        _entity("entry_advisor_status", "sensor.advisor"),
        _entity("entry_idm_api_version", "sensor.version"),
    ]
    registry = _run_feature_cleanup({"feature_profile": "vanilla"}, entities)

    assert {call.args[0] for call in registry.async_remove.call_args_list} == {
        "sensor.cycles",
        "sensor.cost",
        "sensor.cop",
        "sensor.advisor",
    }


def test_disabling_the_advisor_removes_its_entities() -> None:
    """Smart profile stays on; only the advisor toggle is off."""
    entities = [
        _entity("entry_advisor_status", "sensor.advisor_status"),
        _entity("entry_advisor_hc_a_curve_recommendation", "sensor.advisor_curve"),
        _entity("entry_calculated_cop", "sensor.cop"),
    ]
    registry = _run_feature_cleanup({"feature_profile": "smart", "predictive_advisor": False}, entities)
    assert {call.args[0] for call in registry.async_remove.call_args_list} == {
        "sensor.advisor_status",
        "sensor.advisor_curve",
    }


def test_enabling_the_advisor_keeps_its_entities() -> None:
    entities = [_entity("entry_advisor_status", "sensor.advisor_status")]
    registry = _run_feature_cleanup({"feature_profile": "smart", "predictive_advisor": True}, entities)
    assert registry.async_remove.call_count == 0


def test_disabling_time_programs_removes_their_entities() -> None:
    """The controller time-program entities follow their own option, not the profile."""
    entities = [
        _entity("entry_web_time_program_calendar_hc_a", "calendar.hc_a"),
        _entity("entry_web_time_program_level_hc_a", "sensor.level"),
        _entity("entry_web_controller_clock", "sensor.clock"),
    ]
    registry = _run_feature_cleanup({"web_time_programs": False}, entities)

    assert {call.args[0] for call in registry.async_remove.call_args_list} == {
        "calendar.hc_a",
        "sensor.level",
    }


def test_enabled_time_programs_keep_their_entities() -> None:
    entities = [_entity("entry_web_time_program_calendar_hc_a", "calendar.hc_a")]
    registry = _run_feature_cleanup({"web_time_programs": True}, entities)
    registry.async_remove.assert_not_called()


def test_entities_of_deconfigured_circuits_are_removed() -> None:
    """Unchecking a circuit must not leave permanently unavailable entities behind."""
    coordinator = _circuit_coordinator(["a", "d"])
    entities = [
        _entity("entry_hc_a_flow_temp", "sensor.a_flow"),
        _entity("entry_hc_d_heating_curve", "number.d_curve"),
        _entity("entry_hc_b_heating_curve", "number.b_curve"),
        _entity("entry_hc_g_mode", "select.g_mode"),
        # Calculated sensors of a circuit go the same way as its registers.
        _entity("entry_calculated_hc_b_flow_deviation", "sensor.calc_b"),
        _entity("entry_calculated_hc_d_flow_deviation", "sensor.calc_d"),
    ]

    registry = _run_entity_cleanup(coordinator, entities)

    removed = {call.args[0] for call in registry.async_remove.call_args_list}
    assert removed == {"number.b_curve", "select.g_mode", "sensor.calc_b"}


def test_cleanup_keeps_entities_that_are_not_heating_circuit_registers() -> None:
    """Only heating-circuit registers are in scope — nothing else is touched."""
    coordinator = _circuit_coordinator(["a"])
    entities = [
        _entity("entry_pv_surplus", "sensor.pv"),
        _entity("entry_web_compressor_1", "binary_sensor.compressor"),
        _entity("other_entry_hc_b_flow_temp", "sensor.foreign"),
    ]

    registry = _run_entity_cleanup(coordinator, entities)

    registry.async_remove.assert_not_called()


def test_cleanup_is_a_no_op_without_a_config_entry() -> None:
    coordinator = _circuit_coordinator(["a"])
    coordinator.config_entry = None

    registry = _run_entity_cleanup(coordinator, [])

    registry.async_remove.assert_not_called()


def test_cleanup_detaches_expected_subdevices_that_never_got_an_entity() -> None:
    """A pre-created sub-device without entities shows up as 'Unnamed device'.

    Sub-devices are created before the platforms so ``via_device`` links
    resolve; their name only arrives with the first entity. One that never gets
    an entity would otherwise linger unnamed and empty.
    """
    coordinator = _coordinator(enabled=True, register_names=("hc_a_flow_temp", "cascade_req_heating_temp"))
    registry = MagicMock()
    populated = _device((DOMAIN, "entry_heating_circuit_a"), "populated")
    empty = _device((DOMAIN, "entry_module_cascade"), "empty")
    main = _device((DOMAIN, "entry"), "main")

    def _entries_for_device(_registry, device_id, include_disabled_entities=False):
        return [] if device_id == "empty" else [MagicMock()]

    with (
        patch(
            "custom_components.idm_heatpump.device_hierarchy.dr.async_get",
            return_value=registry,
        ),
        patch(
            "custom_components.idm_heatpump.device_hierarchy.dr.async_entries_for_config_entry",
            return_value=[populated, empty, main],
        ),
        patch(
            "custom_components.idm_heatpump.device_hierarchy.er.async_get",
            return_value=MagicMock(),
        ),
        patch(
            "custom_components.idm_heatpump.device_hierarchy.er.async_entries_for_device",
            side_effect=_entries_for_device,
        ),
    ):
        cleanup_stale_hierarchy_devices(MagicMock(), coordinator)

    registry.async_update_device.assert_called_once_with("empty", remove_config_entry_id="entry")


def test_cleanup_keeps_a_subdevice_whose_entities_are_all_disabled() -> None:
    """Disabled entities are still the user's entities — the device stays."""
    coordinator = _coordinator(enabled=True, register_names=("hc_a_flow_temp",))
    registry = MagicMock()
    device = _device((DOMAIN, "entry_heating_circuit_a"), "circuit_a")

    with (
        patch(
            "custom_components.idm_heatpump.device_hierarchy.dr.async_get",
            return_value=registry,
        ),
        patch(
            "custom_components.idm_heatpump.device_hierarchy.dr.async_entries_for_config_entry",
            return_value=[device],
        ),
        patch(
            "custom_components.idm_heatpump.device_hierarchy.er.async_get",
            return_value=MagicMock(),
        ),
        patch(
            "custom_components.idm_heatpump.device_hierarchy.er.async_entries_for_device",
            return_value=[MagicMock()],
        ) as entries_for_device,
    ):
        cleanup_stale_hierarchy_devices(MagicMock(), coordinator)

    registry.async_update_device.assert_not_called()
    assert entries_for_device.call_args.kwargs["include_disabled_entities"] is True


def test_cleanup_stale_web_sensor_entities():
    """Old sensor-domain entities for keys migrated to binary_sensor must be removed."""
    from custom_components.idm_heatpump.device_hierarchy import cleanup_stale_web_sensor_entities

    coordinator = _circuit_coordinator(["a"])
    entities = [
        _entity("entry_web_failure_eheating", "sensor.eheating"),
        _entity("entry_web_dewpoint_humidity_alarm", "sensor.dewpoint"),
        _entity("entry_web_compressor_1", "sensor.comp1"),
        _entity("entry_web_outside_air_temperature", "sensor.outside_temp"),
        _entity("other_entry_web_failure_eheating", "sensor.other_eheating"),
    ]
    for ent in entities[:3]:
        ent.domain = "sensor"
    entities[3].domain = "sensor"  # not in WEB_BINARY_VALUE_KEYS
    entities[4].domain = "sensor"  # different entry

    registry = MagicMock()
    with (
        patch(
            "custom_components.idm_heatpump.device_hierarchy.er.async_get",
            return_value=registry,
        ),
        patch(
            "custom_components.idm_heatpump.device_hierarchy.er.async_entries_for_config_entry",
            return_value=entities,
        ),
    ):
        cleanup_stale_web_sensor_entities(MagicMock(), coordinator)

    removed = {call.args[0] for call in registry.async_remove.call_args_list}
    assert removed == {"sensor.eheating", "sensor.dewpoint", "sensor.comp1"}


def _run_hierarchy_cleanup(
    coordinator: MagicMock,
    *,
    devices: list[MagicMock],
    child_devices: list[MagicMock],
    devices_without_entities: set[str],
) -> MagicMock:
    """Run the hierarchy cleanup against explicit ordinary and child device sets."""
    registry = MagicMock()

    def _entries_for_device(_registry, device_id, include_disabled_entities=False):
        return [] if device_id in devices_without_entities else [MagicMock()]

    with (
        patch(
            "custom_components.idm_heatpump.device_hierarchy.dr.async_get",
            return_value=registry,
        ),
        patch(
            "custom_components.idm_heatpump.device_hierarchy.dr.async_entries_for_config_entry",
            return_value=devices,
        ),
        patch(
            "custom_components.idm_heatpump.device_hierarchy.dr.async_child_entries_for_config_entry",
            return_value=child_devices,
        ),
        patch(
            "custom_components.idm_heatpump.device_hierarchy.er.async_get",
            return_value=MagicMock(),
        ),
        patch(
            "custom_components.idm_heatpump.device_hierarchy.er.async_entries_for_device",
            side_effect=_entries_for_device,
        ),
    ):
        cleanup_stale_hierarchy_devices(MagicMock(), coordinator)

    return registry


def test_stale_child_devices_are_removed_not_detached() -> None:
    """A child device has no config entry membership of its own to drop."""
    coordinator = _coordinator(enabled=True, register_names=("hc_a_flow_temp",))
    main = _device((DOMAIN, "entry"), "main")
    stale = _child_device((DOMAIN, "entry_heating_circuit_g"), "circuit_g", "main")

    registry = _run_hierarchy_cleanup(
        coordinator,
        devices=[main],
        child_devices=[stale],
        devices_without_entities=set(),
    )

    registry.async_remove_device.assert_called_once_with("circuit_g")
    registry.async_update_device.assert_not_called()


def test_zone_module_without_own_entities_is_kept_while_its_rooms_live() -> None:
    """Deleting a module cascades to its rooms, so an in-use module must survive.

    Some installations only expose room registers below a zone module. The
    module then never receives an entity of its own, but removing it would take
    the rooms — and the user's entities — with it.
    """
    coordinator = _coordinator(enabled=True, register_names=("zm2_room4_temp",))
    main = _device((DOMAIN, "entry"), "main")
    module = _device((DOMAIN, "entry_zone_module_2"), "module_2")
    room = _child_device((DOMAIN, "entry_zone_module_2_room_4"), "room_4", "module_2")

    registry = _run_hierarchy_cleanup(
        coordinator,
        devices=[main, module],
        child_devices=[room],
        devices_without_entities={"module_2"},
    )

    registry.async_update_device.assert_not_called()
    registry.async_remove_device.assert_not_called()


def test_zone_module_is_collected_once_its_last_room_goes() -> None:
    """When the rooms disappear in the same pass, the empty module goes with them."""
    coordinator = _coordinator(enabled=True, register_names=("hc_a_flow_temp",))
    main = _device((DOMAIN, "entry"), "main")
    module = _device((DOMAIN, "entry_zone_module_2"), "module_2")
    room = _child_device((DOMAIN, "entry_zone_module_2_room_4"), "room_4", "module_2")

    registry = _run_hierarchy_cleanup(
        coordinator,
        devices=[main, module],
        child_devices=[room],
        devices_without_entities={"module_2"},
    )

    registry.async_remove_device.assert_called_once_with("room_4")
    registry.async_update_device.assert_called_once_with("module_2", remove_config_entry_id="entry")


def test_cleanup_never_touches_the_main_device() -> None:
    coordinator = _coordinator(enabled=False)
    main = _device((DOMAIN, "entry"), "main")

    registry = _run_hierarchy_cleanup(
        coordinator,
        devices=[main],
        child_devices=[],
        devices_without_entities={"main"},
    )

    registry.async_remove_device.assert_not_called()
    registry.async_update_device.assert_not_called()


# --- cleanup_stale_model_entities -----------------------------------------
#
# A model switch (for example a Navigator 1.7 that earlier setups mapped to
# the shared Navigator 2.0/10 register map) leaves register-backed entities
# behind that no platform recreates. Home Assistant keeps their registry
# entries as unavailable forever, and dashboard suggestions for the device
# then offer "entity not found" entries (issue #319).


def _model_coordinator(register_map_names: tuple[str, ...]) -> MagicMock:
    coordinator = MagicMock(spec=IdmCoordinator)
    coordinator.config_entry = MagicMock()
    coordinator.config_entry.entry_id = "entry"
    coordinator.register_map_names = frozenset(register_map_names)
    return coordinator


def _run_model_cleanup(coordinator: MagicMock, entities: list[MagicMock]) -> MagicMock:
    from custom_components.idm_heatpump.device_hierarchy import cleanup_stale_model_entities

    registry = MagicMock()
    with (
        patch(
            "custom_components.idm_heatpump.device_hierarchy.er.async_get",
            return_value=registry,
        ),
        patch(
            "custom_components.idm_heatpump.device_hierarchy.er.async_entries_for_config_entry",
            return_value=entities,
        ),
    ):
        cleanup_stale_model_entities(MagicMock(), coordinator)
    return registry


def test_model_switch_to_navigator_17_removes_shared_family_orphans() -> None:
    """The #319 case: 1.7 detected after an earlier shared-family setup."""
    coordinator = _model_coordinator(("dhw_temp", "dhw_tapping_temp", "outdoor_temp", "error_number"))
    entities = [
        _entity("entry_dhw_temp", "sensor.dhw_temp"),
        _entity("entry_outdoor_temp", "sensor.outdoor"),
        _entity("entry_acknowledge_errors", "button.acknowledge"),
        _entity("entry_dhw_temp_top", "sensor.dhw_top"),
        _entity("entry_dhw_temp_bottom", "sensor.dhw_bottom"),
        _entity("entry_water_heater", "water_heater.warmwasser"),
        _entity("entry_dhw_boost_start", "button.boost_start"),
        _entity("entry_dhw_boost_cancel", "button.boost_cancel"),
    ]

    registry = _run_model_cleanup(coordinator, entities)

    removed = {call.args[0] for call in registry.async_remove.call_args_list}
    assert removed == {
        "sensor.dhw_top",
        "sensor.dhw_bottom",
        "water_heater.warmwasser",
        "button.boost_start",
        "button.boost_cancel",
    }


def test_model_switch_back_to_shared_family_removes_navigator_17_orphans() -> None:
    """The reverse direction: a manual override away from 1.7 orphans its entities."""
    coordinator = _model_coordinator(
        (
            "dhw_temp_top",
            "dhw_setpoint",
            "system_mode",
            "outdoor_temp",
            "hc_a_mode",
            "hc_a_room_setpoint_heat_normal",
        )
    )
    entities = [
        _entity("entry_dhw_temp", "sensor.dhw_temp"),
        _entity("entry_hc_a_room_device_temp", "sensor.room_device"),
        _entity("entry_water_heater", "water_heater.warmwasser"),
        _entity("entry_dhw_boost_start", "button.boost_start"),
        _entity("entry_acknowledge_errors", "button.acknowledge"),
    ]

    registry = _run_model_cleanup(coordinator, entities)

    removed = {call.args[0] for call in registry.async_remove.call_args_list}
    assert removed == {"sensor.dhw_temp", "sensor.room_device"}


def test_model_cleanup_keeps_entities_that_are_not_register_backed() -> None:
    """Derived, web and diagnostic entities are out of scope."""
    coordinator = _model_coordinator(("dhw_temp_top", "dhw_setpoint"))
    entities = [
        _entity("entry_calculated_cop", "sensor.cop"),
        _entity("entry_energy_electrical_total", "sensor.energy"),
        _entity("entry_web_compressor_1", "binary_sensor.compressor"),
        _entity("entry_health_report", "sensor.health"),
        _entity("entry_navigator_version", "sensor.navigator"),
        _entity("entry_water_heater", "water_heater.warmwasser"),
    ]

    registry = _run_model_cleanup(coordinator, entities)

    registry.async_remove.assert_not_called()


def test_model_cleanup_removes_climate_entities_of_vanished_scopes() -> None:
    """Climates follow their registers: gone circuit/room registers mean gone climates."""
    coordinator = _model_coordinator(
        (
            "hc_a_mode",
            "hc_a_room_setpoint_heat_normal",
            "hc_a_room_temp",
            "zm1_room1_mode",
            "zm1_room1_setpoint",
            "zm1_room1_temp",
        )
    )
    entities = [
        _entity("entry_climate_hc_a", "climate.hc_a"),
        _entity("entry_climate_hc_b", "climate.hc_b"),
        _entity("entry_climate_zm1_room1", "climate.zm1_room1"),
        _entity("entry_climate_zm2_room1", "climate.zm2_room1"),
        _entity("entry_hc_b_flow_temp", "sensor.hc_b_flow"),
        _entity("entry_zm2_room1_temp", "sensor.zm2_room1"),
    ]

    registry = _run_model_cleanup(coordinator, entities)

    removed = {call.args[0] for call in registry.async_remove.call_args_list}
    assert removed == {
        "climate.hc_b",
        "climate.zm2_room1",
        "sensor.hc_b_flow",
        "sensor.zm2_room1",
    }


def test_model_cleanup_is_a_no_op_without_a_register_map() -> None:
    """A web-only entry has an empty register map and must keep its entities."""
    coordinator = _model_coordinator(())
    entities = [
        _entity("entry_dhw_temp_top", "sensor.dhw_top"),
        _entity("entry_water_heater", "water_heater.warmwasser"),
    ]

    registry = _run_model_cleanup(coordinator, entities)

    registry.async_remove.assert_not_called()


def test_model_cleanup_is_a_no_op_without_a_config_entry() -> None:
    coordinator = _model_coordinator(("dhw_temp",))
    coordinator.config_entry = None

    registry = _run_model_cleanup(coordinator, [])

    registry.async_remove.assert_not_called()


def test_model_cleanup_ignores_entities_of_other_entries() -> None:
    coordinator = _model_coordinator(("dhw_temp",))
    entities = [_entity("other_entry_dhw_temp_top", "sensor.foreign")]

    registry = _run_model_cleanup(coordinator, entities)

    registry.async_remove.assert_not_called()


def test_cleanup_removes_registered_station_entities_when_the_plant_has_no_station() -> None:
    """Entities an older version registered survive an update until the setup removes them (#809)."""
    from custom_components.idm_heatpump.device_hierarchy import cleanup_stale_web_sensor_entities
    from custom_components.idm_heatpump.web_data import IdmWebSupplement

    coordinator = MagicMock(spec=IdmCoordinator)
    coordinator.config_entry = MagicMock()
    coordinator.config_entry.entry_id = "entry"
    coordinator.config_entry.options = {}
    coordinator.active_registers = []
    coordinator.web_variant = "nav10"
    coordinator.model_name = "Navigator 10"

    entities = []
    for unique_id, entity_id, domain in (
        ("entry_web_hotwater_station_flowmeter", "sensor.station_flow", "sensor"),
        ("entry_web_hotwater_station_pump_percentage", "sensor.station_pump", "sensor"),
        ("entry_web_hotwater_station_flow_switch", "binary_sensor.station_flow_switch", "binary_sensor"),
        ("entry_web_hotwater_temperature", "sensor.hotwater_temperature", "sensor"),
        ("entry_web_dhw_circulation_active", "binary_sensor.dhw_circulation", "binary_sensor"),
        ("other_entry_web_hotwater_station_flowmeter", "sensor.other_station_flow", "sensor"),
    ):
        entity = _entity(unique_id, entity_id)
        entity.domain = domain
        entities.append(entity)

    def removed(station: bool | None) -> set[str]:
        coordinator.web_supplement = IdmWebSupplement(hotwater_station=station)
        registry = MagicMock()
        with (
            patch("custom_components.idm_heatpump.device_hierarchy.er.async_get", return_value=registry),
            patch(
                "custom_components.idm_heatpump.device_hierarchy.er.async_entries_for_config_entry",
                return_value=entities,
            ),
        ):
            cleanup_stale_web_sensor_entities(MagicMock(), coordinator)
        return {call.args[0] for call in registry.async_remove.call_args_list}

    assert removed(None) == set()
    assert removed(True) == set()
    assert removed(False) == {
        "sensor.station_flow",
        "sensor.station_pump",
        "binary_sensor.station_flow_switch",
    }


def test_web_sensor_cleanup_removes_heatpump_model_and_nav20_stats_on_nav10() -> None:
    """Retired web_heatpump_model and Nav 2.0 stat_* sensors are removed on Navigator 10."""
    from custom_components.idm_heatpump.device_hierarchy import cleanup_stale_web_sensor_entities
    from custom_components.idm_heatpump.sensor import _web_sensor_definitions

    coordinator = MagicMock(spec=IdmCoordinator)
    coordinator.config_entry = MagicMock()
    coordinator.config_entry.entry_id = "entry"
    coordinator.config_entry.options = {}
    coordinator.active_registers = []
    coordinator.web_variant = "nav10"
    coordinator.model_name = "Navigator 10"

    nav10_keys = {defn.key for defn in _web_sensor_definitions(coordinator)}
    assert "stat_elcons_total_heating" not in nav10_keys

    entities = []
    for uid, eid in (
        ("entry_web_heatpump_model", "sensor.web_model"),
        ("entry_web_stat_elcons_total_heating", "sensor.web_stat_heating"),
        ("entry_web_compressor_1", "sensor.web_compressor"),
        ("entry_web_navigator_version", "sensor.web_nav_version"),
    ):
        entity = _entity(uid, eid)
        entity.domain = "sensor"
        entities.append(entity)

    registry = MagicMock()
    with (
        patch("custom_components.idm_heatpump.device_hierarchy.er.async_get", return_value=registry),
        patch(
            "custom_components.idm_heatpump.device_hierarchy.er.async_entries_for_config_entry",
            return_value=entities,
        ),
    ):
        cleanup_stale_web_sensor_entities(MagicMock(), coordinator)

    removed = {call.args[0] for call in registry.async_remove.call_args_list}
    assert removed == {
        "sensor.web_model",
        "sensor.web_stat_heating",
        "sensor.web_compressor",
    }

    # On Navigator 2.0, stat_* web sensors remain valid and are kept.
    coordinator.web_variant = "nav20"
    coordinator.model_name = "Navigator 2.0"
    nav20_keys = {defn.key for defn in _web_sensor_definitions(coordinator)}
    assert "stat_elcons_total_heating" in nav20_keys

    registry_nav20 = MagicMock()
    with (
        patch("custom_components.idm_heatpump.device_hierarchy.er.async_get", return_value=registry_nav20),
        patch(
            "custom_components.idm_heatpump.device_hierarchy.er.async_entries_for_config_entry",
            return_value=entities,
        ),
    ):
        cleanup_stale_web_sensor_entities(MagicMock(), coordinator)

    removed_nav20 = {call.args[0] for call in registry_nav20.async_remove.call_args_list}
    assert removed_nav20 == {
        "sensor.web_model",
        "sensor.web_compressor",
    }


def test_model_cleanup_keeps_water_heater_on_navigator_17_with_dhw_temp() -> None:
    """Navigator 1.7 provides dhw_temp instead of dhw_temp_top; water_heater stays."""
    coordinator = _model_coordinator(("dhw_temp", "dhw_setpoint", "outdoor_temp"))
    entities = [
        _entity("entry_dhw_temp", "sensor.dhw_temp"),
        _entity("entry_water_heater", "water_heater.warmwasser"),
        _entity("entry_dhw_priority_charge", "button.dhw_priority"),
        _entity("entry_battery_soc_set", "number.battery_soc_set"),
    ]

    registry = _run_model_cleanup(coordinator, entities)

    removed = {call.args[0] for call in registry.async_remove.call_args_list}
    assert "water_heater.warmwasser" not in removed
    assert "button.dhw_priority" in removed  # demand_dhw_17 not in map
    assert "number.battery_soc_set" in removed  # battery_soc not in map


def test_model_cleanup_skipped_in_web_only_mode() -> None:
    """When running web_only, Modbus entities must not be wiped."""
    coordinator = _model_coordinator(("outdoor_temp",))
    coordinator.update_interval = None
    entities = [
        _entity("entry_water_heater", "water_heater.warmwasser"),
        _entity("entry_dhw_temp_top", "sensor.dhw_temp_top"),
    ]

    registry = _run_model_cleanup(coordinator, entities)

    assert not registry.async_remove.called


def test_retired_technician_cleanup_is_scoped_and_runs_once() -> None:
    from custom_components.idm_heatpump.device_hierarchy import cleanup_removed_technician_entities

    coordinator = _coordinator(enabled=False)
    coordinator.config_entry.data = {}
    hass = MagicMock()
    registry = MagicMock()
    rows = []
    for unique_id, platform in (
        ("entry_technician_level_1", DOMAIN),
        ("entry_technician_level_2", DOMAIN),
        ("entry_technician_codes", DOMAIN),
        ("entry_controller_clock", DOMAIN),
        ("entry_technician_level_1", "other"),
        ("other_technician_level_1", DOMAIN),
    ):
        row = MagicMock(unique_id=unique_id, platform=platform)
        row.entity_id = unique_id + platform
        rows.append(row)
    with (
        patch("custom_components.idm_heatpump.device_hierarchy.er.async_get", return_value=registry),
        patch("custom_components.idm_heatpump.device_hierarchy.er.async_entries_for_config_entry", return_value=rows),
    ):
        cleanup_removed_technician_entities(hass, coordinator)
        assert registry.async_remove.call_count == 3
        update = hass.config_entries.async_update_entry.call_args.kwargs["data"]
        coordinator.config_entry.data = update
        cleanup_removed_technician_entities(hass, coordinator)
        assert registry.async_remove.call_count == 3
        assert hass.config_entries.async_update_entry.call_count == 1


def test_retired_technician_cleanup_without_entry() -> None:
    from custom_components.idm_heatpump.device_hierarchy import cleanup_removed_technician_entities

    coordinator = _coordinator(enabled=False)
    coordinator.config_entry = None
    cleanup_removed_technician_entities(MagicMock(), coordinator)


def test_disabling_room_temp_forwarding_or_removing_source_cleans_up_switch_entities() -> None:
    entities = [
        _entity("entry_room_temp_forwarding_active", "switch.room_master"),
        _entity("entry_room_temp_source_a_sensor_one", "switch.room_a_one"),
        _entity("entry_room_temp_source_a_sensor_two", "switch.room_a_two"),
        _entity("entry_idm_api_version", "sensor.version"),
    ]
    # Keep only sensor.one on circuit a -> sensor.two switch is removed, master and sensor.one stay.
    partial_registry = _run_feature_cleanup(
        {
            "heating_circuits": ["a"],
            "room_temp_forwarding": True,
            "room_temp_forwarding_entities": {"a": ["sensor.one"]},
        },
        entities,
    )
    assert {call.args[0] for call in partial_registry.async_remove.call_args_list} == {"switch.room_a_two"}

    # Disabling room_temp_forwarding removes master and all source switches.
    disabled_registry = _run_feature_cleanup(
        {
            "heating_circuits": ["a"],
            "room_temp_forwarding": False,
            "room_temp_forwarding_entities": {"a": ["sensor.one"]},
        },
        entities,
    )
    assert {call.args[0] for call in disabled_registry.async_remove.call_args_list} == {
        "switch.room_master",
        "switch.room_a_one",
        "switch.room_a_two",
    }
