"""Tests for the configuration guard: saved setpoints, deviations, issue, service and export."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from homeassistant.helpers import issue_registry as ir
from idm_heatpump import DataType, RegisterDef

from custom_components.idm_heatpump import config_guard as module
from custom_components.idm_heatpump.config_guard import (
    ConfigGuard,
    evaluate_config_drift,
    save_setpoint_snapshot,
    setpoint_drift,
    setpoint_items,
    values_equal,
)
from custom_components.idm_heatpump.config_guard_entities import IdmConfigDriftSensor, config_drift_sensor_entities


@pytest.fixture(autouse=True)
def _fresh_issue_registry():
    """The issue registry is one global mock; other test modules leave calls on it."""
    ir.async_create_issue.reset_mock()
    ir.async_delete_issue.reset_mock()


def _register(name, *, writable=True, datatype=DataType.FLOAT, **kwargs):
    kwargs.setdefault("writable", writable)
    return RegisterDef(2000 + abs(hash(name)) % 900, datatype, name, **kwargs)


def _coordinator(data: dict, *, saved: dict | None = None, registers=None):
    """A coordinator with three writable setpoints and, optionally, a saved reference."""
    if registers is None:
        registers = [
            {"register": _register("hc_a_heating_curve", min_val=0.1, max_val=3.5, step=0.01, unit=None)},
            {"register": _register("hc_a_mode", datatype=DataType.UCHAR, enum_options={2: "Normal", 3: "Eco"})},
            {"register": _register("dhw_circulation_pump", datatype=DataType.BOOL, binary=True)},
            {"register": _register("hc_a_ext_room_temp", min_val=15, max_val=30), "description": "GLT"},
            {"register": _register("dhw_setpoint", min_val=30, max_val=65)},
            {"register": _register("hc_a_flow_temp", writable=False)},
        ]
    coordinator = SimpleNamespace(
        data=data,
        number_descriptions=[
            item for item in registers if item["register"].enum_options is None and not item["register"].binary
        ],
        select_descriptions=[item for item in registers if item["register"].enum_options is not None],
        switch_descriptions=[item for item in registers if item["register"].binary],
        unused_registers=frozenset(),
        manual_writes=None,
        hass=MagicMock(),
        config_entry=SimpleNamespace(entry_id="entry"),
        last_update_success=True,
    )
    guard = ConfigGuard(SimpleNamespace(), "entry")
    if saved is not None:
        guard.values = dict(saved)
        guard.saved_at = "2026-12-31T10:00:00+00:00"
    coordinator.config_guard = guard
    return coordinator


DATA = {
    "hc_a_heating_curve": 0.8,
    "hc_a_mode": 2,
    "dhw_circulation_pump": 1,
    "hc_a_ext_room_temp": 20.5,
    "dhw_setpoint": 48.0,
    "hc_a_flow_temp": 35.0,
}


# ----------------------------------------------------------------------
# Pure parts
# ----------------------------------------------------------------------


def test_setpoint_items_hold_the_writable_plant_settings_and_skip_the_rest() -> None:
    items = setpoint_items(_coordinator(DATA))

    assert set(items) == {"hc_a_heating_curve", "hc_a_mode", "dhw_circulation_pump", "dhw_setpoint"}
    assert items["hc_a_heating_curve"].to_dict() == {
        "key": "hc_a_heating_curve",
        "value": 0.8,
        "unit": None,
        "minimum": 0.1,
        "maximum": 3.5,
        "step": 0.01,
    }
    assert items["hc_a_mode"].value == 2
    assert items["dhw_circulation_pump"].value is True


def test_setpoint_items_skip_undefined_unused_and_non_finite_values() -> None:
    coordinator = _coordinator(
        {**DATA, "hc_a_heating_curve": "n/a", "hc_a_mode": None},
        registers=[
            {"register": _register("hc_a_heating_curve")},
            {"register": _register("hc_a_mode", datatype=DataType.UCHAR, enum_options={1: "Timed", 2: "Normal"})},
            {"register": _register("dhw_circulation_pump", datatype=DataType.BOOL, binary=True)},
            {"register": _register("hc_a_parallel_shift")},
            {"register": _register("broken")},
        ],
    )
    coordinator.unused_registers = frozenset({"hc_a_parallel_shift"})
    coordinator.data.update({"hc_a_parallel_shift": 3, "broken": float("nan")})

    items = setpoint_items(coordinator)

    assert set(items) == {"dhw_circulation_pump"}


def test_a_poll_that_is_not_published_yet_is_read_through_a_view() -> None:
    coordinator = _coordinator(DATA)
    view = module._with_data(coordinator, {"hc_a_heating_curve": 1.0})
    assert view is not coordinator
    # The view answers with the new snapshot and with everything else from the coordinator.
    assert view.data == {"hc_a_heating_curve": 1.0}
    assert view.number_descriptions is coordinator.number_descriptions
    assert module._with_data(coordinator, None) is coordinator
    assert module._with_data(coordinator, DATA) is coordinator


def test_automation_owned_keys_follow_the_switched_on_automations() -> None:
    bare = SimpleNamespace()
    assert module.automation_owned_keys(bare) == frozenset()
    assert module.automation_owned_keys(SimpleNamespace(config_entry=SimpleNamespace(options="nope"))) == frozenset()

    boost = SimpleNamespace(dhw_boost=SimpleNamespace(active=True))
    assert module.automation_owned_keys(boost) == frozenset({"dhw_setpoint", "system_mode"})
    idle = SimpleNamespace(dhw_boost=SimpleNamespace(active=False))
    assert module.automation_owned_keys(idle) == frozenset()

    options = {"comfort_schedule": True, "comfort_schedule_circuit": "A", "energy_manager": True}
    assert module.automation_owned_keys(SimpleNamespace(config_entry=SimpleNamespace(options=options))) == frozenset(
        {
            "hc_a_room_setpoint_heat_normal",
            "cascade_max_power_heating",
            "cascade_max_power_cooling",
            "cascade_max_power_dhw",
        }
    )
    assert (
        module.automation_owned_keys(SimpleNamespace(config_entry=SimpleNamespace(options={"comfort_schedule": True})))
        == frozenset()
    )


def test_setpoint_items_skip_a_switch_without_a_boolean_reading() -> None:
    coordinator = _coordinator({**DATA, "dhw_circulation_pump": "n/a"})
    assert "dhw_circulation_pump" not in setpoint_items(coordinator)


@pytest.mark.asyncio
async def test_save_setpoint_snapshot_clears_the_coordinator_drift_too() -> None:
    coordinator = _coordinator(DATA, saved={"hc_a_heating_curve": 0.5})
    coordinator._config_drift = [{"key": "hc_a_heating_curve"}]
    ir.async_delete_issue.reset_mock()
    with _issue_registry(existing=True)[0]:
        await save_setpoint_snapshot(coordinator)
    assert coordinator._config_drift == []


def test_values_equal_treats_wire_noise_as_equal_and_types_strictly() -> None:
    assert values_equal(0.8, 0.82) is True
    assert values_equal(0.8, 0.9) is False
    assert values_equal(2, 2) is True
    assert values_equal(2, 2.0) is True
    assert values_equal(2, 3) is False
    assert values_equal(True, 1) is False
    assert values_equal(False, 0) is False
    assert values_equal("a", "a") is True


def test_setpoint_drift_lists_changed_values_sorted_and_ignores_vanished_registers() -> None:
    items = setpoint_items(_coordinator(DATA))
    items["hc_a_mode"] = module.SetpointItem("hc_a_mode", 3, None, None, None, None)
    items["dhw_circulation_pump"] = module.SetpointItem("dhw_circulation_pump", False, None, None, None, None)

    changed = setpoint_drift(
        items,
        {"hc_a_mode": 2, "dhw_circulation_pump": True, "hc_a_heating_curve": 0.81, "gone_register": 5},
    )

    assert changed == [
        {"key": "dhw_circulation_pump", "saved": True, "current": False, "unit": None},
        {"key": "hc_a_mode", "saved": 2, "current": 3, "unit": None},
    ]


# ----------------------------------------------------------------------
# Reference storage, evaluation and issue
# ----------------------------------------------------------------------


@pytest.mark.asyncio
async def test_async_load_restores_a_saved_reference_and_tolerates_bad_stores() -> None:
    guard = ConfigGuard(SimpleNamespace(), "entry")
    await guard.async_load()
    assert guard.configured is False

    guard._store.data = {
        "version": 1,
        "saved_at": "2026-12-31T10:00:00+00:00",
        "values": {"a": 1.0, "b": True, "c": "x", 5: 1},
    }
    await guard.async_load()
    assert guard.configured is True
    assert guard.values == {"a": 1.0, "b": True}
    assert guard.saved_at == "2026-12-31T10:00:00+00:00"

    guard._store.data = {"version": 1, "values": []}
    await guard.async_load()
    assert guard.values == {"a": 1.0, "b": True}  # unchanged by a malformed store

    class _Broken(type(guard._store)):  # type: ignore[misc]
        async def async_load(self) -> None:
            raise OSError("disk")

    guard._store.__class__ = _Broken
    fresh = ConfigGuard(SimpleNamespace(), "entry")
    fresh._store.__class__ = _Broken
    await fresh.async_load()
    assert fresh.configured is False


@pytest.mark.asyncio
async def test_async_save_stores_the_current_values_as_the_reference() -> None:
    coordinator = _coordinator(DATA)
    guard = coordinator.config_guard

    result = await guard.async_save(setpoint_items(coordinator))

    assert result["saved"] == 4
    assert guard.configured is True
    assert guard.values == {
        "hc_a_heating_curve": 0.8,
        "hc_a_mode": 2,
        "dhw_circulation_pump": True,
        "dhw_setpoint": 48.0,
    }
    assert guard._store.data["values"] == guard.values
    assert guard._store.data["version"] == 1


def _issue_registry(existing: bool):
    registry = SimpleNamespace(async_get_issue=MagicMock(return_value=object() if existing else None))
    return patch.object(module.ir, "async_get", MagicMock(return_value=registry)), registry


def test_evaluate_config_drift_is_silent_without_a_reference_or_without_changes() -> None:
    ir.async_delete_issue.reset_mock()
    plain = _coordinator(DATA)
    assert evaluate_config_drift(plain) is None
    plain.config_guard = None
    assert evaluate_config_drift(plain) is None

    matching = _coordinator(DATA, saved={"hc_a_heating_curve": 0.8, "hc_a_mode": 2, "dhw_circulation_pump": True})
    with _issue_registry(existing=True)[0]:
        assert evaluate_config_drift(matching) == []
    ir.async_delete_issue.assert_called_once_with(matching.hass, module.DOMAIN, "config_drift_entry")
    ir.async_create_issue.assert_not_called()


def test_evaluate_config_drift_creates_one_fixable_issue_naming_the_registers() -> None:
    changed = _coordinator(
        {**DATA, "hc_a_heating_curve": 1.2, "hc_a_mode": 3, "dhw_circulation_pump": 0},
        saved={"hc_a_heating_curve": 0.8, "hc_a_mode": 2, "dhw_circulation_pump": True},
    )
    with _issue_registry(existing=False)[0]:
        result = evaluate_config_drift(changed)

    assert [entry["key"] for entry in result] == ["dhw_circulation_pump", "hc_a_heating_curve", "hc_a_mode"]
    assert result[1] == {"key": "hc_a_heating_curve", "saved": 0.8, "current": 1.2, "unit": None}
    ir.async_create_issue.assert_called_once()
    kwargs = ir.async_create_issue.call_args.kwargs
    assert kwargs["config_entry_id"] == "entry"
    assert kwargs["is_fixable"] is True
    assert kwargs["severity"] is ir.IssueSeverity.WARNING
    assert kwargs["translation_key"] == "config_drift"
    assert kwargs["translation_placeholders"]["count"] == "3"
    assert kwargs["translation_placeholders"]["sample"] == "dhw_circulation_pump, hc_a_heating_curve, hc_a_mode"
    assert kwargs["translation_placeholders"]["saved_at"] == "2026-12-31T10:00:00+00:00"
    assert kwargs["data"] == {"entry_id": "entry"}

    # An existing issue is not created twice.
    with _issue_registry(existing=True)[0]:
        assert len(evaluate_config_drift(changed)) == 3
    assert ir.async_create_issue.call_count == 1


def test_evaluate_config_drift_can_read_a_poll_that_is_not_published_yet() -> None:
    coordinator = _coordinator(DATA, saved={"hc_a_heating_curve": 0.8, "hc_a_mode": 2, "dhw_circulation_pump": True})

    with _issue_registry(existing=False)[0]:
        result = evaluate_config_drift(coordinator, {**DATA, "hc_a_heating_curve": 1.0})

    assert [entry["current"] for entry in result] == [1.0]
    assert coordinator.data["hc_a_heating_curve"] == 0.8  # the coordinator's own data is untouched


def test_evaluate_config_drift_needs_a_real_guard() -> None:
    coordinator = _coordinator(DATA)
    coordinator.config_guard = MagicMock()  # a mock is no reference
    assert evaluate_config_drift(coordinator) is None


@pytest.mark.asyncio
async def test_save_setpoint_snapshot_is_the_shared_action_and_needs_a_guard() -> None:
    coordinator = _coordinator(DATA)
    ir.async_delete_issue.reset_mock()
    with _issue_registry(existing=True)[0]:
        result = await save_setpoint_snapshot(coordinator)
    assert result["saved"] == 4
    ir.async_delete_issue.assert_called_once()

    with pytest.raises(TypeError):
        await save_setpoint_snapshot(SimpleNamespace())


# ----------------------------------------------------------------------
# Sensor, service and diagnostics export
# ----------------------------------------------------------------------


def test_config_drift_sensor_follows_the_reference() -> None:
    unavailable = config_drift_sensor_entities(_coordinator(DATA))[0]
    assert unavailable.native_value is None
    assert unavailable.available is False

    ok = _coordinator(DATA, saved={"hc_a_heating_curve": 0.8})
    ok.config_drift = []
    sensor = config_drift_sensor_entities(ok)[0]
    assert sensor.entity_description.device_class == "enum"
    assert sensor._attr_options == ["ok", "drift"]
    assert sensor.native_value == "ok"
    assert sensor.extra_state_attributes == {
        "changed": [],
        "changed_count": 0,
        "setpoint_count": 4,
        "saved_at": "2026-12-31T10:00:00+00:00",
        "write_actions": False,
    }

    drifted = _coordinator(DATA, saved={"hc_a_heating_curve": 0.5})
    drifted.config_drift = [{"key": "hc_a_heating_curve"}]
    assert config_drift_sensor_entities(drifted)[0].native_value == "drift"
    assert config_drift_sensor_entities(drifted)[0].extra_state_attributes["changed_count"] == 1


def test_sensor_survives_a_coordinator_without_drift_attribute() -> None:
    sensor = IdmConfigDriftSensor(_coordinator(DATA))
    assert sensor.extra_state_attributes["setpoint_count"] == 4


@pytest.mark.asyncio
async def test_service_saves_the_snapshot_and_rejects_unloaded_entries() -> None:
    from homeassistant.exceptions import ServiceValidationError

    from custom_components.idm_heatpump import services as service_module

    hass = MagicMock()
    entry = SimpleNamespace(
        domain=module.DOMAIN,
        state=service_module.ConfigEntryState.LOADED,
        runtime_data=SimpleNamespace(coordinator=_coordinator(DATA)),
    )
    hass.config_entries.async_get_entry.return_value = entry
    with _issue_registry(existing=True)[0]:
        result = await service_module._handle_save_setpoint_snapshot(hass, SimpleNamespace(data={"entry_id": "entry"}))
    assert result["saved"] == 4

    hass.config_entries.async_get_entry.return_value = None
    with pytest.raises(ServiceValidationError):
        await service_module._handle_save_setpoint_snapshot(hass, SimpleNamespace(data={"entry_id": "entry"}))


def test_diagnostics_export_every_setpoint_and_the_reference() -> None:
    from custom_components.idm_heatpump.diagnostics import _setpoint_snapshot_diagnostics

    coordinator = _coordinator(DATA, saved={"hc_a_heating_curve": 0.8})
    coordinator.config_drift = []
    assert _setpoint_snapshot_diagnostics(coordinator) == {
        "saved_at": "2026-12-31T10:00:00+00:00",
        "values": {"hc_a_heating_curve": 0.8},
        "drift": [],
    }
    assert _setpoint_snapshot_diagnostics(_coordinator(DATA)) is None
    assert _setpoint_snapshot_diagnostics(SimpleNamespace()) is None
    assert setpoint_items(SimpleNamespace(number_descriptions=MagicMock())) == {}


# ----------------------------------------------------------------------
# Repair flow
# ----------------------------------------------------------------------


@pytest.mark.asyncio
async def test_config_drift_fix_flow_accepts_the_current_values(mock_hass) -> None:
    from custom_components.idm_heatpump.repairs import async_create_fix_flow

    coordinator = _coordinator({**DATA, "hc_a_heating_curve": 1.4}, saved={"hc_a_heating_curve": 0.8})
    entry = SimpleNamespace(entry_id="entry", runtime_data=SimpleNamespace(coordinator=coordinator))
    mock_hass.config_entries.async_get_entry.return_value = entry
    ir.async_delete_issue.reset_mock()

    flow = await async_create_fix_flow(mock_hass, "config_drift_entry", {"entry_id": "entry"})
    form = await flow.async_step_init()
    assert form["type"] == "form"
    assert form["step_id"] == "init"

    with _issue_registry(existing=True)[0]:
        result = await flow.async_step_init({})
    assert result["type"] == "create_entry"
    assert coordinator.config_guard.values["hc_a_heating_curve"] == 1.4
    ir.async_delete_issue.assert_any_call(mock_hass, module.DOMAIN, "config_drift_entry")
    assert coordinator.config_guard.saved_at is not None


@pytest.mark.asyncio
async def test_config_drift_fix_flow_aborts_without_an_entry(mock_hass) -> None:
    from custom_components.idm_heatpump.repairs import async_create_fix_flow

    mock_hass.config_entries.async_get_entry.return_value = None
    flow = await async_create_fix_flow(mock_hass, "config_drift_entry", {"entry_id": "gone"})
    assert (await flow.async_step_init({}))["type"] == "abort"
    flow = await async_create_fix_flow(mock_hass, "config_drift_entry", {})
    assert (await flow.async_step_init({}))["type"] == "abort"
