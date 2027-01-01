"""Actual HA maintenance service/Store with independent simulated counter sources."""

from pathlib import Path
from unittest.mock import patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import ServiceValidationError

from custom_components.idm_heatpump.maintenance import MODBUS_COUNTER, WEB_COUNTER
from custom_components.idm_heatpump.web_data import IdmWebSensorValue, IdmWebSupplement


async def test_service_binds_reference_to_live_web_counter_and_preserves_it_on_loss(
    smoke_hass, patched_client, smoke_entry, fake_client
):
    """No device writes or network reads; simulate the normalized Web supplement."""
    values = {MODBUS_COUNTER: 9000.0}
    omitted = set()

    def read(registers):
        return {
            register.name: values.get(register.name, 20.0) for register in registers if register.name not in omitted
        }

    fake_client.read_batch.side_effect = read
    entries = smoke_hass.config_entries
    await entries.async_add(smoke_entry)
    await smoke_hass.async_block_till_done()
    entries.async_update_entry(smoke_entry, options={"maintenance_interval_hours": 500})
    assert await entries.async_reload(smoke_entry.entry_id)
    await smoke_hass.async_block_till_done()
    assert smoke_entry.state is ConfigEntryState.LOADED
    coordinator = smoke_entry.runtime_data.coordinator
    tracker = coordinator.maintenance
    coordinator.register_required_registers("test_fixture", {MODBUS_COUNTER})
    await coordinator._entity_aware_polling_manager._async_apply_plan(request_refresh=False)
    await coordinator.async_refresh()
    assert tracker.status.baseline_state == "baseline_required"
    assert tracker.status.hours_remaining is None

    # Enable the test's synthetic Web refresh without starting another loop.
    coordinator._web_pin = "test-pin"
    initial = IdmWebSupplement(sensor_values={"runtime_stage_1_hours": IdmWebSensorValue("1200", 1200.0, "h")})
    recovered = IdmWebSupplement(sensor_values={"runtime_stage_1_hours": IdmWebSensorValue("1210", 1210.0, "h")})
    data = {"entry_id": smoke_entry.entry_id}

    async def reset():
        return await smoke_hass.services.async_call(
            "idm_heatpump", "reset_maintenance", data, blocking=True, return_response=True
        )

    try:
        with patch(
            "custom_components.idm_heatpump.coordinator.async_read_web_supplement",
            side_effect=[initial, OSError("web down"), recovered],
        ):
            await coordinator.async_refresh_web_supplement()
            result = await reset()
            assert result["counter"] == WEB_COUNTER and result["baseline_hours"] == 1200.0
            reference = tracker.stored.copy()
            path = Path(tracker._store.path)
            assert path.is_file()
            assert tracker.status.hours_remaining == 500.0

            await coordinator.async_refresh_web_supplement()
            assert tracker.status.counter_key == WEB_COUNTER
            assert tracker.status.hours_remaining is None
            # The other counter cannot substitute for Web. With neither
            # reading, the real service must also refuse to replace the reference.
            omitted.add(MODBUS_COUNTER)
            await coordinator.async_refresh()
            with pytest.raises(ServiceValidationError):
                await reset()
            assert tracker.stored == reference

            omitted.clear()
            await coordinator.async_refresh_web_supplement()
            assert tracker.status.hours_remaining == 490.0
        coordinator._web_pin = None
        assert await entries.async_reload(smoke_entry.entry_id)
        await smoke_hass.async_block_till_done()
        restored = smoke_entry.runtime_data.coordinator.maintenance
        assert restored.stored == {"version": 1, **reference}
        assert restored.status.hours_remaining is None  # other source still cannot substitute
        assert fake_client.write_register.await_count == 0
        await entries.async_remove(smoke_entry.entry_id)
        await smoke_hass.async_block_till_done()
        assert not path.exists()
    finally:
        if entries.async_get_entry(smoke_entry.entry_id) is not None:
            await entries.async_unload(smoke_entry.entry_id)
