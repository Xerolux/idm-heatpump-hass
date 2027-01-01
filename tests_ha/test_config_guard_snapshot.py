"""Exercise the reference snapshot through actual Home Assistant services and fake controller."""

from pathlib import Path

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import issue_registry as ir


async def test_setpoint_reference_requires_observed_values(smoke_hass, patched_client, smoke_entry, fake_client):
    values = {"dhw_setpoint": 48.0}
    omitted = set()

    def read(registers):
        return {
            register.name: values.get(register.name, 20.0) for register in registers if register.name not in omitted
        }

    async def write(register, value):
        values[register.name] = value

    fake_client.read_batch.side_effect = read
    fake_client.write_register.side_effect = write
    entries = smoke_hass.config_entries
    await entries.async_add(smoke_entry)
    await smoke_hass.async_block_till_done()
    assert smoke_entry.state is ConfigEntryState.LOADED
    coordinator = smoke_entry.runtime_data.coordinator
    guard = coordinator.config_guard
    data = {"entry_id": smoke_entry.entry_id}
    issue_id = f"config_drift_{smoke_entry.entry_id}"

    async def save():
        return await smoke_hass.services.async_call(
            "idm_heatpump", "save_setpoint_snapshot", data, blocking=True, return_response=True
        )

    try:
        assert (await save())["saved"] > 0
        reference = guard.values.copy()
        # The first refresh includes registers later pruned by entity-aware
        # polling. Keep the fixture's reference observed so the recovery
        # scenario tests the guard, not a deliberate polling-plan change.
        coordinator.register_required_registers("test_fixture", reference)
        await coordinator._entity_aware_polling_manager._async_apply_plan(request_refresh=False)
        assert reference["dhw_setpoint"] == 48.0
        path = Path(guard._store.path)
        assert path.is_file()
        assert coordinator.config_drift == []

        # Delivery only updates the UI optimistically; the next controller
        # poll, not the command echo, establishes the changed setpoint.
        register = coordinator.get_register("dhw_setpoint")
        await coordinator.async_write_register(register, 55)
        assert coordinator.data["dhw_setpoint"] == 55
        assert coordinator.config_guard_data is None
        with pytest.raises(ServiceValidationError):
            await save()
        assert guard.values == reference
        await coordinator.async_refresh()
        assert any(item["key"] == "dhw_setpoint" and item["current"] == 55 for item in coordinator.config_drift)
        assert ir.async_get(smoke_hass).async_get_issue("idm_heatpump", issue_id) is not None

        # A partial but successful controller poll cannot clear a real drift
        # or replace the saved reference by silently omitting that register.
        omitted.add("dhw_setpoint")
        await coordinator.async_refresh()
        assert coordinator.config_drift is None
        assert ir.async_get(smoke_hass).async_get_issue("idm_heatpump", issue_id) is not None
        with pytest.raises(ServiceValidationError):
            await save()
        assert guard.values == reference

        omitted.clear()
        values["dhw_setpoint"] = 48.0
        await coordinator.async_refresh()
        assert coordinator.config_drift == []
        assert ir.async_get(smoke_hass).async_get_issue("idm_heatpump", issue_id) is None

        assert await entries.async_reload(smoke_entry.entry_id)
        await smoke_hass.async_block_till_done()
        restored = smoke_entry.runtime_data.coordinator.config_guard
        assert restored.values == reference
        assert smoke_entry.runtime_data.coordinator.config_drift == []
        assert fake_client.write_register.await_count == 1
        await entries.async_remove(smoke_entry.entry_id)
        await smoke_hass.async_block_till_done()
        assert not path.exists()
    finally:
        if entries.async_get_entry(smoke_entry.entry_id) is not None:
            await entries.async_unload(smoke_entry.entry_id)


async def test_resave_during_temporary_ownership_keeps_original_reference(
    smoke_hass, patched_client, smoke_entry, fake_client
):
    """Actual HA service and storage with a simulated ownership transition, no writes."""
    from unittest.mock import patch

    values = {"dhw_setpoint": 48.0}
    fake_client.read_batch.side_effect = lambda regs: {reg.name: values.get(reg.name, 20.0) for reg in regs}
    entries = smoke_hass.config_entries
    await entries.async_add(smoke_entry)
    await smoke_hass.async_block_till_done()
    assert smoke_entry.state is ConfigEntryState.LOADED
    coordinator = smoke_entry.runtime_data.coordinator
    guard = coordinator.config_guard
    data = {"entry_id": smoke_entry.entry_id}
    issue_id = f"config_drift_{smoke_entry.entry_id}"

    async def save():
        return await smoke_hass.services.async_call(
            "idm_heatpump", "save_setpoint_snapshot", data, blocking=True, return_response=True
        )

    try:
        assert (await save())["retained"] == 0
        reference = guard.values.copy()
        coordinator.register_required_registers("test_fixture", reference)
        await coordinator._entity_aware_polling_manager._async_apply_plan(request_refresh=False)
        assert reference["dhw_setpoint"] == 48.0
        manager = coordinator.dhw_boost_manager
        assert not manager.active

        # Simulate ownership and the observed controller state, not the
        # boost's real write paths. The inactive manager has no boost timer.
        with patch.object(manager, "active", True):
            values["dhw_setpoint"] = 55.0
            await coordinator.async_refresh()
            assert coordinator.config_drift == []
            result = await save()
            assert result["retained"] >= 1
            assert guard.values["dhw_setpoint"] == 48.0
            assert coordinator.config_drift == []

        values["dhw_setpoint"] = 50.0
        await coordinator.async_refresh()
        assert any(
            item["key"] == "dhw_setpoint" and item["saved"] == 48.0 and item["current"] == 50.0
            for item in coordinator.config_drift
        )
        assert ir.async_get(smoke_hass).async_get_issue("idm_heatpump", issue_id) is not None
        assert fake_client.write_register.await_count == 0
    finally:
        await entries.async_unload(smoke_entry.entry_id)
