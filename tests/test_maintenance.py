"""Tests for the maintenance interval: counter choice, baseline, reminder, sensor, service and fix flow."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import MappingProxyType, SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from homeassistant.helpers import issue_registry as ir

from custom_components.idm_heatpump import maintenance as module
from custom_components.idm_heatpump.maintenance import (
    MAX_INTERVAL_HOURS,
    MaintenanceTracker,
    counter_reading,
    interval_hours_from_options,
    maintenance_status,
    reset_maintenance,
)
from custom_components.idm_heatpump.maintenance_entities import IdmMaintenanceSensor, maintenance_sensor_entities


@pytest.fixture(autouse=True)
def _fresh_issue_registry():
    ir.async_create_issue.reset_mock()
    ir.async_delete_issue.reset_mock()


def _registry(existing: bool):
    registry = SimpleNamespace(async_get_issue=MagicMock(return_value=object() if existing else None))
    return patch.object(module.ir, "async_get", MagicMock(return_value=registry))


def _coordinator(data, *, options=None):
    return SimpleNamespace(
        data=data,
        unused_registers=frozenset(),
        last_update_success=True,
        update_interval=timedelta(seconds=10),
        poll_statistics=SimpleNamespace(last_success=datetime.now(UTC), consecutive_failures=0),
        config_entry=SimpleNamespace(entry_id="entry", options=options or {}),
    )


def test_interval_option_is_clamped_and_tolerates_rubbish() -> None:
    assert interval_hours_from_options(None) == 0.0
    assert interval_hours_from_options({}) == 0.0
    assert interval_hours_from_options({"maintenance_interval_hours": 5000}) == 5000.0
    assert interval_hours_from_options(MappingProxyType({"maintenance_interval_hours": 500})) == 500.0
    assert interval_hours_from_options({"maintenance_interval_hours": "12000"}) == 12000.0
    assert interval_hours_from_options({"maintenance_interval_hours": 10**9}) == MAX_INTERVAL_HOURS
    for bad in (-5, "soon", True, float("inf"), float("nan"), None):
        assert interval_hours_from_options({"maintenance_interval_hours": bad}) == 0.0


def test_counter_reading_prefers_the_compressor_runtime_and_skips_unusable_values() -> None:
    both = {"web_runtime_stage_1_hours": 1200.0, "heat_source_pump_operating_hours": 9000}
    assert counter_reading(both) == ("web_runtime_stage_1_hours", 1200.0)
    assert counter_reading(both, {"web_runtime_stage_1_hours"}) == ("heat_source_pump_operating_hours", 9000.0)
    assert counter_reading({"web_runtime_stage_1_hours": -1, "heat_source_pump_operating_hours": "n/a"}) == (None, None)
    assert counter_reading({"web_runtime_stage_1_hours": True}) == (None, None)
    assert counter_reading({}) == (None, None)
    assert counter_reading(None) == (None, None)


def test_status_counts_from_the_baseline_and_follows_a_reset_counter() -> None:
    status = maintenance_status(
        {"heat_source_pump_operating_hours": 9200.0},
        {"counter_key": module.MODBUS_COUNTER, "baseline_hours": 9000.0},
        500.0,
    )
    assert status.counter_key == "heat_source_pump_operating_hours"
    assert status.hours_since_baseline == 200.0
    assert status.hours_remaining == 300.0
    assert status.due is False

    due = maintenance_status(
        {"heat_source_pump_operating_hours": 9500.0},
        {"counter_key": module.MODBUS_COUNTER, "baseline_hours": 9000.0},
        500.0,
    )
    assert due.hours_remaining == 0.0 and due.due is True

    # A lower counter cannot establish that maintenance took place.
    reset = maintenance_status(
        {"heat_source_pump_operating_hours": 10.0},
        {"counter_key": module.MODBUS_COUNTER, "baseline_hours": 9000.0, "last_reset": "x"},
        500.0,
    )
    assert reset.baseline_hours == 9000.0 and reset.hours_remaining is None and reset.last_reset == "x"
    assert reset.baseline_state == "counter_rollback"

    unknown = maintenance_status({}, {"baseline_hours": "n/a", "last_reset": 5}, 500.0)
    assert unknown.counter_key is None and unknown.hours_remaining is None and unknown.due is None
    assert unknown.baseline_hours is None and unknown.last_reset is None


@pytest.mark.asyncio
async def test_tracker_loads_the_baseline_and_tolerates_bad_stores() -> None:
    tracker = MaintenanceTracker(SimpleNamespace(), "entry")
    await tracker.async_load()
    assert tracker.stored == {}

    tracker._store.data = {"version": 1, "baseline_hours": 9000.0, "last_reset": "2026-12-31T10:00:00+00:00"}
    await tracker.async_load()
    assert tracker.stored["baseline_hours"] == 9000.0

    class _Broken(type(tracker._store)):  # type: ignore[misc]
        async def async_load(self) -> None:
            raise OSError("disk")

    broken = MaintenanceTracker(SimpleNamespace(), "entry")
    broken._store.__class__ = _Broken
    await broken.async_load()
    assert broken.stored == {}


def test_observe_creates_and_deletes_the_issue() -> None:
    tracker = MaintenanceTracker(MagicMock(), "entry")
    tracker.stored = {"counter_key": module.MODBUS_COUNTER, "baseline_hours": 9000.0}

    with _registry(existing=False):
        status = tracker.observe({"heat_source_pump_operating_hours": 9600.0}, 500.0)
    assert status.due is True
    ir.async_create_issue.assert_called_once()
    kwargs = ir.async_create_issue.call_args.kwargs
    assert kwargs["is_fixable"] is True and kwargs["translation_key"] == "maintenance_due"
    assert kwargs["translation_placeholders"] == {
        "interval": "500",
        "counter": "heat_source_pump_operating_hours",
        "since": "600.0",
    }

    with _registry(existing=True):
        tracker.observe({"heat_source_pump_operating_hours": 9600.0}, 500.0)
    assert ir.async_create_issue.call_count == 1  # not twice

    with _registry(existing=True):
        assert tracker.observe({"heat_source_pump_operating_hours": 9100.0}, 500.0).due is False
    ir.async_delete_issue.assert_called_once_with(tracker.hass, module.DOMAIN, "maintenance_due_entry")

    # A switched-off interval never raises the reminder.
    with _registry(existing=True):
        ir.async_create_issue.reset_mock()
        ir.async_delete_issue.reset_mock()
        tracker.observe({"heat_source_pump_operating_hours": 99999.0}, 0.0)
    ir.async_create_issue.assert_not_called()
    ir.async_delete_issue.assert_called_once()


@pytest.mark.asyncio
async def test_reset_starts_the_interval_again_and_needs_a_tracker() -> None:
    coordinator = _coordinator(
        {"heat_source_pump_operating_hours": 9800.0}, options={"maintenance_interval_hours": 500}
    )
    coordinator.maintenance = MaintenanceTracker(MagicMock(), "entry")
    with _registry(existing=True):
        result = await reset_maintenance(coordinator)
    assert result["counter"] == "heat_source_pump_operating_hours"
    assert result["baseline_hours"] == 9800.0
    assert result["interval_hours"] == 500.0
    assert result["write_actions"] is False
    assert coordinator.maintenance.status.hours_remaining == 500.0
    assert coordinator.maintenance._store.data["baseline_hours"] == 9800.0
    assert coordinator.maintenance._store.data["counter_key"] == module.MODBUS_COUNTER

    with pytest.raises(TypeError):
        await reset_maintenance(SimpleNamespace())


def test_sensor_shows_the_hours_left_only_with_an_interval_and_a_counter() -> None:
    tracker = MaintenanceTracker(MagicMock(), "entry")
    tracker.stored = {"counter_key": module.MODBUS_COUNTER, "baseline_hours": 9000.0}
    off = _coordinator({"heat_source_pump_operating_hours": 9200.0})
    off.maintenance = tracker
    off.config_entry.entry_id = "entry"
    sensor = maintenance_sensor_entities(off)[0]
    assert sensor.entity_description.native_unit_of_measurement == "h"
    assert sensor.native_value is None and sensor.available is False

    on = _coordinator({"heat_source_pump_operating_hours": 9200.0}, options={"maintenance_interval_hours": 500})
    on.maintenance = tracker
    on.config_entry.entry_id = "entry"
    with _registry(existing=False):
        tracker.observe(on.data, 500.0)
    sensor = maintenance_sensor_entities(on)[0]
    assert sensor.native_value == 300.0
    assert sensor.extra_state_attributes == {
        "counter": "heat_source_pump_operating_hours",
        "current_hours": 9200.0,
        "baseline_hours": 9000.0,
        "interval_hours": 500.0,
        "hours_since_baseline": 200.0,
        "due": False,
        "last_reset": None,
        "baseline_state": "ready",
        "write_actions": False,
    }
    # A plant without any counter stays unavailable.
    bare = _coordinator({}, options={"maintenance_interval_hours": 500})
    bare.config_entry.entry_id = "entry"
    assert IdmMaintenanceSensor(bare).native_value is None


@pytest.mark.asyncio
async def test_service_resets_and_rejects_unloaded_entries() -> None:
    from homeassistant.exceptions import ServiceValidationError

    from custom_components.idm_heatpump import services as service_module

    hass = MagicMock()
    coordinator = _coordinator({"heat_source_pump_operating_hours": 10.0}, options={"maintenance_interval_hours": 500})
    coordinator.maintenance = MaintenanceTracker(MagicMock(), "entry")
    entry = SimpleNamespace(
        domain=module.DOMAIN,
        state=service_module.ConfigEntryState.LOADED,
        runtime_data=SimpleNamespace(coordinator=coordinator),
    )
    hass.config_entries.async_get_entry.return_value = entry
    with _registry(existing=False):
        result = await service_module._handle_reset_maintenance(hass, SimpleNamespace(data={"entry_id": "entry"}))
    assert result["baseline_hours"] == 10.0

    hass.config_entries.async_get_entry.return_value = None
    with pytest.raises(ServiceValidationError):
        await service_module._handle_reset_maintenance(hass, SimpleNamespace(data={"entry_id": "entry"}))


@pytest.mark.asyncio
async def test_fix_flow_resets_the_interval_or_aborts_without_the_entry(mock_hass) -> None:
    from custom_components.idm_heatpump.repairs import async_create_fix_flow

    coordinator = _coordinator({"heat_source_pump_operating_hours": 10.0}, options={"maintenance_interval_hours": 500})
    coordinator.maintenance = MaintenanceTracker(mock_hass, "entry")
    mock_hass.config_entries.async_get_entry.return_value = SimpleNamespace(
        entry_id="entry", runtime_data=SimpleNamespace(coordinator=coordinator)
    )
    with _registry(existing=False):
        flow = await async_create_fix_flow(mock_hass, "maintenance_due_entry", {"entry_id": "entry"})
        form = await flow.async_step_init()
        assert form["type"] == "form" and form["step_id"] == "init"
        assert (await flow.async_step_init({}))["type"] == "create_entry"
    assert coordinator.maintenance.stored["baseline_hours"] == 10.0

    mock_hass.config_entries.async_get_entry.return_value = None
    flow = await async_create_fix_flow(mock_hass, "maintenance_due_entry", {"entry_id": "gone"})
    assert (await flow.async_step_init({}))["type"] == "abort"
    flow = await async_create_fix_flow(mock_hass, "maintenance_due_entry", {})
    assert (await flow.async_step_init({}))["type"] == "abort"


def test_source_bound_baseline_never_subtracts_unrelated_counters() -> None:
    stored = {"counter_key": module.WEB_COUNTER, "baseline_hours": 1200.0, "last_reset": "stamp"}
    status = maintenance_status({module.MODBUS_COUNTER: 9000.0}, stored, 500.0)
    assert status.counter_key == module.WEB_COUNTER
    assert status.current_hours is None and status.hours_remaining is None and status.due is None
    assert status.baseline_state == "counter_unavailable"
    recovered = maintenance_status({module.WEB_COUNTER: 1210.0, module.MODBUS_COUNTER: 9000.0}, stored, 500.0)
    assert recovered.hours_remaining == 490.0
    assert recovered.counter_key == module.WEB_COUNTER
    assert stored["baseline_hours"] == 1200.0


def test_missing_or_unlabelled_baseline_is_not_lifetime_maintenance() -> None:
    for stored in ({}, {"baseline_hours": 0.0}, {"counter_key": "unknown", "baseline_hours": 1.0}):
        status = maintenance_status({module.WEB_COUNTER: 1200.0}, stored, 500.0)
        assert status.hours_remaining is None and status.due is None
        assert status.baseline_state == "baseline_required"


def test_due_repair_is_retained_across_unavailable_and_rolled_back_counters() -> None:
    tracker = MaintenanceTracker(MagicMock(), "entry")
    tracker.stored = {"counter_key": module.WEB_COUNTER, "baseline_hours": 1200.0, "last_reset": "stamp"}
    with _registry(existing=False):
        assert tracker.observe({module.WEB_COUNTER: 1700.0}, 500.0).due
    with _registry(existing=True):
        assert tracker.observe({module.MODBUS_COUNTER: 9000.0}, 500.0).due is None
        assert tracker.observe({module.WEB_COUNTER: 10.0}, 500.0).hours_remaining is None
        assert tracker.observe({module.WEB_COUNTER: 20.0}, 500.0).hours_remaining is None
    assert tracker.stored["baseline_hours"] == 1200.0
    assert ir.async_delete_issue.call_count == 0


@pytest.mark.asyncio
async def test_reset_requires_fresh_reading_and_retains_previous_reference() -> None:
    from homeassistant.exceptions import ServiceValidationError

    coordinator = _coordinator({module.MODBUS_COUNTER: 9000.0}, options={"maintenance_interval_hours": 500})
    coordinator.maintenance = MaintenanceTracker(MagicMock(), "entry")
    previous = {"counter_key": module.WEB_COUNTER, "baseline_hours": 1200.0, "last_reset": "stamp"}
    coordinator.maintenance.stored = previous.copy()
    coordinator.poll_statistics.consecutive_failures = 1
    with pytest.raises(ServiceValidationError):
        await reset_maintenance(coordinator)
    coordinator.poll_statistics.consecutive_failures = 0
    coordinator.poll_statistics.last_success = datetime.now(UTC) - timedelta(hours=1)
    with pytest.raises(ServiceValidationError):
        await reset_maintenance(coordinator)
    coordinator.poll_statistics.last_success = datetime.now(UTC)
    coordinator.data = {}
    with pytest.raises(ServiceValidationError):
        await reset_maintenance(coordinator)
    assert coordinator.maintenance.stored == previous
    assert ir.async_delete_issue.call_count == 0


@pytest.mark.asyncio
async def test_reset_accepts_real_zero_and_can_explicitly_choose_a_new_source() -> None:
    coordinator = _coordinator({module.MODBUS_COUNTER: 0.0}, options={"maintenance_interval_hours": 500})
    coordinator.maintenance = MaintenanceTracker(MagicMock(), "entry")
    coordinator.maintenance.stored = {"counter_key": module.WEB_COUNTER, "baseline_hours": 1200.0}
    with _registry(existing=True):
        result = await reset_maintenance(coordinator)
    assert result["counter"] == module.MODBUS_COUNTER
    assert result["baseline_hours"] == 0.0
    assert coordinator.maintenance.status.hours_remaining == 500.0


@pytest.mark.asyncio
async def test_repair_does_not_close_without_a_fresh_counter(mock_hass) -> None:
    from custom_components.idm_heatpump.repairs import async_create_fix_flow

    coordinator = _coordinator({}, options={"maintenance_interval_hours": 500})
    coordinator.maintenance = MaintenanceTracker(mock_hass, "entry")
    mock_hass.config_entries.async_get_entry.return_value = SimpleNamespace(
        entry_id="entry", runtime_data=SimpleNamespace(coordinator=coordinator)
    )
    flow = await async_create_fix_flow(mock_hass, "maintenance_due_entry", {"entry_id": "entry"})
    result = await flow.async_step_init({})
    assert result["type"] == "form"
    assert result["errors"] == {"base": "maintenance_reading_unavailable"}
    ir.async_delete_issue.assert_not_called()


def test_web_freshness_is_independent_of_modbus_and_validates_native_values() -> None:
    coordinator = _coordinator({module.MODBUS_COUNTER: 9000.0})
    coordinator.web_alive = True
    coordinator.web_last_success = datetime.now(UTC)
    coordinator.web_supplement = SimpleNamespace(
        sensor_values={"runtime_stage_1_hours": SimpleNamespace(native_value=1200.0)}
    )
    assert module.maintenance_counter_snapshot(coordinator) == {
        module.WEB_COUNTER: 1200.0,
        module.MODBUS_COUNTER: 9000.0,
    }
    coordinator.last_update_success = False
    assert module.maintenance_counter_snapshot(coordinator) == {module.WEB_COUNTER: 1200.0}
    for timestamp in (None, datetime.now(UTC).replace(tzinfo=None), datetime.now(UTC) + timedelta(hours=2)):
        coordinator.web_last_success = timestamp
        assert module.maintenance_counter_snapshot(coordinator) == {}
    coordinator.web_last_success = datetime.now(UTC) - timedelta(hours=2)
    assert module.maintenance_counter_snapshot(coordinator) == {}
    coordinator.web_last_success = datetime.now(UTC)
    coordinator.web_supplement.sensor_values["runtime_stage_1_hours"].native_value = "n/a"
    assert module.maintenance_counter_snapshot(coordinator) == {}


def test_web_backed_countdown_stays_available_only_while_web_reading_is_current() -> None:
    coordinator = _coordinator({}, options={"maintenance_interval_hours": 500})
    coordinator.last_update_success = False  # independent Modbus connection is down
    coordinator.web_alive = True
    coordinator.web_last_success = datetime.now(UTC)
    coordinator.web_supplement = SimpleNamespace(
        sensor_values={"runtime_stage_1_hours": SimpleNamespace(native_value=1200.0)}
    )
    coordinator.maintenance = MaintenanceTracker(MagicMock(), "entry")
    coordinator.maintenance.stored = {"counter_key": module.WEB_COUNTER, "baseline_hours": 1190.0}
    with _registry(existing=False):
        coordinator.maintenance.observe(module.maintenance_counter_snapshot(coordinator), 500.0)
    sensor = IdmMaintenanceSensor(coordinator)
    assert sensor.available and sensor.native_value == 490.0
    coordinator.web_last_success = datetime.now(UTC) - timedelta(hours=2)
    assert not sensor.available and sensor.native_value is None
