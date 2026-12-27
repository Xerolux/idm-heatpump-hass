import asyncio

from homeassistant.config_entries import ConfigEntryState


async def test_live_opt(smoke_hass, patched_client, smoke_entry):
    h = smoke_hass
    entries = h.config_entries
    await entries.async_add(smoke_entry)
    await h.async_block_till_done()
    assert smoke_entry.state is ConfigEntryState.LOADED
    assert smoke_entry.runtime_data.optimizer is None
    r = await entries.options.async_init(smoke_entry.entry_id)
    r = await entries.options.async_configure(r["flow_id"], {"next_step_id": "advice"})
    assert r["step_id"] == "advice"
    r = await entries.options.async_configure(
        r["flow_id"],
        r["data_schema"]({"mode": "simulate", "optimizer": {"ack": "PROGNOSE", "weather": "weather.test"}}),
    )
    assert r["type"] == "create_entry"
    await h.async_block_till_done()
    observer = smoke_entry.runtime_data.optimizer
    assert observer is not None
    await asyncio.sleep(0.2)
    assert observer.rows[-1]["reason"] in ("limit", "missing", "unavailable")
    assert observer.rows[-1]["trial"]["action"] == "wait"
    assert observer.mode == "simulate"
    await entries.async_unload(smoke_entry.entry_id)
    assert observer.task.done()
