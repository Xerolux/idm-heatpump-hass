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
    for invalid in ("invalid", float("inf")):
        coordinator.data["hc_a_mode"] = invalid
        assert "hc_a_mode" not in setpoint_items(coordinator)


def test_readings_do_not_depend_on_optimistic_coordinator_data() -> None:
    coordinator = _coordinator({**DATA, "hc_a_heating_curve": 1.2})
    coordinator.config_guard_data = DATA.copy()
    assert setpoint_items(coordinator)["hc_a_heating_curve"].value == 0.8
    assert setpoint_items(coordinator, {**DATA, "hc_a_heating_curve": 1.0})["hc_a_heating_curve"].value == 1.0
    assert coordinator.data["hc_a_heating_curve"] == 1.2
    coordinator.config_guard_data = None
    assert setpoint_items(coordinator) == {}


def test_automation_owned_keys_follow_the_switched_on_automations() -> None:
    bare = SimpleNamespace()
    assert module.automation_owned_keys(bare) == frozenset()
    assert module.automation_owned_keys(SimpleNamespace(config_entry=SimpleNamespace(options="nope"))) == frozenset()

    boost = SimpleNamespace(dhw_boost_manager=SimpleNamespace(active=True))
    assert module.automation_owned_keys(boost) == frozenset({"dhw_setpoint", "system_mode", "demand_onetime_dhw"})
    idle = SimpleNamespace(dhw_boost_manager=SimpleNamespace(active=False))
    assert module.automation_owned_keys(idle) == frozenset()

    options = {
        "comfort_schedule": True,
        "comfort_schedule_exclusive_control": True,
        "comfort_schedule_circuit": "A",
        "energy_manager": True,
    }
    assert module.automation_owned_keys(SimpleNamespace(config_entry=SimpleNamespace(options=options))) == frozenset(
        {"hc_a_room_setpoint_heat_normal"}
    )
    for change in (
        {"comfort_schedule_exclusive_control": False},
        {"write_protection": True},
        {"feature_profile": "vanilla"},
        {"comfort_schedule": False},
    ):
        assert (
            module.automation_owned_keys(SimpleNamespace(config_entry=SimpleNamespace(options=options | change)))
            == frozenset()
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
    coordinator.hass = mock_hass
    ir.async_delete_issue.reset_mock()

    flow = await async_create_fix_flow(mock_hass, "config_drift_entry", {"entry_id": "entry"})
    form = await flow.async_step_init()
    assert form["type"] == "form"
    assert form["step_id"] == "init"

    with _issue_registry(existing=True)[0]:
        result = await flow.async_step_init({})
    assert result["type"] == "create_entry"
    assert coordinator.config_guard.values["hc_a_heating_curve"] == 1.4
    ir.async_delete_issue.assert_called_once_with(mock_hass, module.DOMAIN, "config_drift_entry")
    assert coordinator.config_guard.saved_at is not None


@pytest.mark.asyncio
async def test_config_drift_fix_flow_aborts_without_an_entry(mock_hass) -> None:
    from custom_components.idm_heatpump.repairs import async_create_fix_flow

    mock_hass.config_entries.async_get_entry.return_value = None
    flow = await async_create_fix_flow(mock_hass, "config_drift_entry", {"entry_id": "gone"})
    assert (await flow.async_step_init({}))["type"] == "abort"
    flow = await async_create_fix_flow(mock_hass, "config_drift_entry", {})
    assert (await flow.async_step_init({}))["type"] == "abort"


def test_missing_saved_registers_do_not_clear_existing_drift() -> None:
    coordinator = _coordinator({}, saved={"hc_a_heating_curve": 0.8})
    with _issue_registry(existing=True)[0]:
        assert evaluate_config_drift(coordinator) is None
    ir.async_delete_issue.assert_not_called()


def test_pending_control_value_is_not_confirmed_setpoint_evidence() -> None:
    from datetime import UTC, datetime

    from custom_components.idm_heatpump.manual_writes import ManualWrites, PendingWrite

    coordinator = _coordinator(DATA, saved={"hc_a_heating_curve": 0.8})
    register = coordinator.number_descriptions[0]["register"]
    coordinator.manual_writes = ManualWrites(coordinator)
    coordinator.manual_writes.pending[register.address] = PendingWrite(register, 1.2, 0.8, datetime.now(UTC))

    assert setpoint_items(coordinator)["hc_a_heating_curve"].value == 0.8
    assert module.config_drift(coordinator) == []


def test_multi_window_schedule_ownership_matches_runtime() -> None:
    options = {
        "comfort_schedule": True,
        "comfort_schedule_exclusive_control": True,
        "comfort_schedule_circuit": "a",
        "heating_circuits": ["a", "b", "d"],
        "comfort_schedule_windows": "b,06:00,08:00,22\nd,17:00,19:00,21",
    }
    coordinator = _coordinator(DATA)
    coordinator.config_entry.options = options
    coordinator.number_descriptions.extend(
        {"register": _register(f"hc_{circuit}_room_setpoint_heat_normal")} for circuit in ("a", "b", "d")
    )
    assert module.automation_owned_keys(coordinator) == frozenset(
        {"hc_b_room_setpoint_heat_normal", "hc_d_room_setpoint_heat_normal"}
    )


@pytest.mark.asyncio
async def test_empty_snapshot_cannot_erase_reference() -> None:
    from homeassistant.exceptions import ServiceValidationError

    coordinator = _coordinator({}, saved={"hc_a_heating_curve": 0.8})
    with pytest.raises(ServiceValidationError):
        await save_setpoint_snapshot(coordinator)
    assert coordinator.config_guard.values == {"hc_a_heating_curve": 0.8}


def test_partial_saved_readings_are_unknown_but_known_drift_is_still_reported() -> None:
    coordinator = _coordinator(
        {"hc_a_heating_curve": 0.8},
        saved={"hc_a_heating_curve": 0.8, "dhw_setpoint": 48.0},
    )
    with _issue_registry(existing=True)[0]:
        assert evaluate_config_drift(coordinator) is None
    ir.async_delete_issue.assert_not_called()
    coordinator.data["hc_a_heating_curve"] = 1.0
    assert module.config_drift(coordinator)[0]["current"] == 1.0
    coordinator.data.update({"dhw_setpoint": 48.0, "hc_a_heating_curve": 0.8})
    assert module.config_drift(coordinator) == []


@pytest.mark.asyncio
async def test_partial_or_stale_snapshot_preserves_existing_reference() -> None:
    from homeassistant.exceptions import ServiceValidationError

    coordinator = _coordinator(
        {"hc_a_heating_curve": 0.8},
        saved={"hc_a_heating_curve": 0.8, "dhw_setpoint": 48.0},
    )
    reference = coordinator.config_guard.values.copy()
    with pytest.raises(ServiceValidationError):
        await save_setpoint_snapshot(coordinator)
    coordinator.data = DATA.copy()
    coordinator.last_update_success = False
    with pytest.raises(ServiceValidationError):
        await save_setpoint_snapshot(coordinator)
    coordinator.last_update_success = True
    coordinator.poll_statistics = SimpleNamespace(consecutive_failures=1)
    with pytest.raises(ServiceValidationError):
        await save_setpoint_snapshot(coordinator)
    assert coordinator.config_guard.values == reference


@pytest.mark.asyncio
async def test_storage_failure_leaves_previous_reference_in_memory() -> None:
    coordinator = _coordinator(DATA, saved={"hc_a_heating_curve": 0.7})
    guard = coordinator.config_guard
    from unittest.mock import AsyncMock

    guard._store.async_save = AsyncMock(side_effect=OSError("disk"))
    with pytest.raises(OSError):
        await guard.async_save(setpoint_items(coordinator))
    assert guard.values == {"hc_a_heating_curve": 0.7}
    assert guard.saved_at == "2026-12-31T10:00:00+00:00"


def test_invalid_schedule_rows_use_same_legacy_fallback() -> None:
    options = {
        "comfort_schedule": True,
        "comfort_schedule_exclusive_control": True,
        "comfort_schedule_windows": "invalid",
    }
    coordinator = _coordinator(DATA)
    coordinator.config_entry.options = options
    assert module.automation_owned_keys(coordinator) == frozenset({"hc_a_room_setpoint_heat_normal"})


def test_stale_data_never_displays_ok_even_with_cached_result() -> None:
    coordinator = _coordinator(DATA, saved={"hc_a_heating_curve": 0.8})
    coordinator.config_drift = []
    sensor = IdmConfigDriftSensor(coordinator)
    assert sensor.native_value == "ok"
    coordinator.poll_statistics = SimpleNamespace(consecutive_failures=1)
    assert sensor.native_value is None
    coordinator.update_interval = None
    coordinator.web_alive = False
    assert sensor.native_value is None
    coordinator.web_alive = True
    assert sensor.native_value == "ok"


@pytest.mark.asyncio
async def test_fix_flow_retains_reference_and_issue_without_current_readings(mock_hass) -> None:
    from custom_components.idm_heatpump.repairs import async_create_fix_flow

    coordinator = _coordinator({}, saved={"hc_a_heating_curve": 0.8})
    entry = SimpleNamespace(entry_id="entry", runtime_data=SimpleNamespace(coordinator=coordinator))
    mock_hass.config_entries.async_get_entry.return_value = entry
    flow = await async_create_fix_flow(mock_hass, "config_drift_entry", {"entry_id": "entry"})
    result = await flow.async_step_init({})
    assert result["type"] == "form"
    assert result["errors"] == {"base": "setpoint_snapshot_incomplete"}
    assert coordinator.config_guard.values == {"hc_a_heating_curve": 0.8}
    ir.async_delete_issue.assert_not_called()


@pytest.mark.asyncio
async def test_empty_storage_save_is_refused() -> None:
    from homeassistant.exceptions import ServiceValidationError

    coordinator = _coordinator(DATA, saved={"hc_a_heating_curve": 0.8})
    with pytest.raises(ServiceValidationError):
        await coordinator.config_guard.async_save({})
    assert coordinator.config_guard.values == {"hc_a_heating_curve": 0.8}


def test_invalidation_addresses_exclude_forwarded_measurements_even_during_boost() -> None:
    coordinator = _coordinator(
        DATA,
        registers=[
            {"register": RegisterDef(3000, DataType.FLOAT, "dhw_setpoint", writable=True)},
            {"register": RegisterDef(3002, DataType.FLOAT, "hc_a_ext_room_temp", writable=True)},
        ],
    )
    coordinator.dhw_boost_manager = SimpleNamespace(active=True)
    assert module.setpoint_invalidation_addresses(coordinator) == frozenset({3000})


@pytest.mark.asyncio
async def test_resave_during_boost_retains_the_original_dhw_reference() -> None:
    coordinator = _coordinator(
        {**DATA, "dhw_setpoint": 55.0, "hc_a_heating_curve": 0.9},
        saved={"dhw_setpoint": 48.0, "hc_a_heating_curve": 0.8},
    )
    coordinator.dhw_boost_manager = SimpleNamespace(active=True)
    with _issue_registry(existing=True)[0]:
        result = await save_setpoint_snapshot(coordinator)
    assert coordinator.config_guard.values["dhw_setpoint"] == 48.0
    assert result["retained"] == 1
    assert result["saved"] == len(coordinator.config_guard.values)
    assert coordinator.config_guard.values["hc_a_heating_curve"] == 0.9
    assert module.config_drift(coordinator) == []
    coordinator.dhw_boost_manager.active = False
    coordinator.data["dhw_setpoint"] = 50.0
    assert module.config_drift(coordinator) == [{"key": "dhw_setpoint", "saved": 48.0, "current": 50.0, "unit": None}]


@pytest.mark.asyncio
async def test_resave_retains_only_previously_saved_still_mapped_owned_settings() -> None:
    coordinator = _coordinator(
        {
            "hc_b_room_setpoint_heat_normal": 24.0,
            "hc_d_room_setpoint_heat_normal": 23.0,
            "hc_a_heating_curve": 1.0,
            "dhw_setpoint": 55.0,
        },
        saved={"hc_b_room_setpoint_heat_normal": 21.0, "hc_a_heating_curve": 0.8, "system_mode": 1},
        registers=[
            {"register": _register("hc_b_room_setpoint_heat_normal")},
            {"register": _register("hc_d_room_setpoint_heat_normal")},
            {"register": _register("hc_a_heating_curve")},
            {"register": _register("dhw_setpoint")},
        ],
    )
    coordinator.config_entry.options = {
        "comfort_schedule": True,
        "comfort_schedule_exclusive_control": True,
        "heating_circuits": ["b", "d"],
        "comfort_schedule_windows": "b,06:00,08:00,24\nd,17:00,19:00,23",
    }
    coordinator.dhw_boost_manager = SimpleNamespace(active=True)
    with _issue_registry(existing=False)[0]:
        result = await save_setpoint_snapshot(coordinator)
    assert result["retained"] == 1
    assert coordinator.config_guard.values == {
        "hc_b_room_setpoint_heat_normal": 21.0,
        "hc_a_heating_curve": 1.0,
    }
    assert module.config_drift(coordinator) == []
    coordinator.config_entry.options["comfort_schedule"] = False
    coordinator.data["hc_b_room_setpoint_heat_normal"] = 22.0
    assert module.config_drift(coordinator)[0]["saved"] == 21.0


@pytest.mark.asyncio
async def test_initial_snapshot_during_boost_does_not_invent_a_baseline() -> None:
    coordinator = _coordinator({**DATA, "dhw_setpoint": 55.0})
    coordinator.dhw_boost_manager = SimpleNamespace(active=True)
    with _issue_registry(existing=False)[0]:
        result = await save_setpoint_snapshot(coordinator)
    assert result["retained"] == 0
    assert "dhw_setpoint" not in coordinator.config_guard.values


@pytest.mark.asyncio
async def test_repairs_resave_during_boost_preserves_previous_reference(mock_hass) -> None:
    from custom_components.idm_heatpump.repairs import async_create_fix_flow

    coordinator = _coordinator(
        {**DATA, "dhw_setpoint": 55.0, "hc_a_heating_curve": 1.0},
        saved={"dhw_setpoint": 48.0, "hc_a_heating_curve": 0.8},
    )
    coordinator.hass = mock_hass
    coordinator.dhw_boost_manager = SimpleNamespace(active=True)
    entry = SimpleNamespace(entry_id="entry", runtime_data=SimpleNamespace(coordinator=coordinator))
    mock_hass.config_entries.async_get_entry.return_value = entry
    with _issue_registry(existing=True)[0]:
        flow = await async_create_fix_flow(mock_hass, "config_drift_entry", {"entry_id": "entry"})
        assert (await flow.async_step_init({}))["type"] == "create_entry"
    assert coordinator.config_guard.values["dhw_setpoint"] == 48.0
    assert coordinator.config_guard.values["hc_a_heating_curve"] == 1.0
    coordinator.dhw_boost_manager.active = False
    coordinator.data["dhw_setpoint"] = 50.0
    assert module.config_drift(coordinator)[0]["key"] == "dhw_setpoint"


@pytest.mark.asyncio
async def test_resave_with_only_temporarily_owned_values_preserves_reference() -> None:
    from homeassistant.exceptions import ServiceValidationError

    coordinator = _coordinator(
        {"dhw_setpoint": 55.0},
        saved={"dhw_setpoint": 48.0},
        registers=[{"register": _register("dhw_setpoint")}],
    )
    coordinator.dhw_boost_manager = SimpleNamespace(active=True)
    with pytest.raises(ServiceValidationError):
        await save_setpoint_snapshot(coordinator)
    assert coordinator.config_guard.values == {"dhw_setpoint": 48.0}
