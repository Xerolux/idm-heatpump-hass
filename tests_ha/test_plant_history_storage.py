"""Exercise the daily plant history through the actual HA Store and entry lifecycle."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

from homeassistant.config_entries import ConfigEntryState


async def test_history_storage_survives_reload_and_is_removed_with_entry(smoke_hass, patched_client, smoke_entry):
    entries = smoke_hass.config_entries
    await entries.async_add(smoke_entry)
    await smoke_hass.async_block_till_done()
    entries.async_update_entry(smoke_entry, options={"health_monitor": True})
    assert await entries.async_reload(smoke_entry.entry_id)
    await smoke_hass.async_block_till_done()
    assert smoke_entry.state is ConfigEntryState.LOADED
    history = smoke_entry.runtime_data.coordinator.plant_history
    assert history is not None
    history._last_save_schedule = None
    now = datetime.now(UTC) + timedelta(seconds=10)
    history.process_snapshot({"dhw_temp_top": 60.0}, now=now)
    history.process_snapshot({"dhw_temp_top": 60.0}, now=now + timedelta(seconds=10))
    handle = history._store._delay_handle
    deadline = history._store._next_write_time
    assert handle is not None
    for i in range(2, 7):
        history.process_snapshot({"dhw_temp_top": 60.0}, now=now + timedelta(seconds=10 * i))
    # A real Store pushes its deadline back when async_delay_save is called
    # continuously; the history must not do that at the normal ten-second cadence.
    assert history._store._delay_handle is handle
    assert history._store._next_write_time == deadline
    total_minutes = sum(record.dhw_bins[60] for record in history.days.values())
    assert total_minutes >= 1.0

    assert await entries.async_reload(smoke_entry.entry_id)
    await smoke_hass.async_block_till_done()
    restored = smoke_entry.runtime_data.coordinator.plant_history
    assert restored is not None and restored is not history
    assert abs(sum(record.dhw_bins[60] for record in restored.days.values()) - total_minutes) < 0.02
    path = Path(restored._store.path)
    assert path.is_file()
    await entries.async_remove(smoke_entry.entry_id)
    await smoke_hass.async_block_till_done()
    assert entries.async_get_entry(smoke_entry.entry_id) is None
    assert not path.exists()
