"""Real HA tariff state feeding the advisor, with a simulated Navigator."""

from datetime import UTC, datetime, timedelta

import pytest
from homeassistant.config_entries import ConfigEntryState

from custom_components.idm_heatpump.const import CONF_DYNAMIC_PRICE_ENTITY, CONF_PREDICTIVE_ADVISOR


async def test_real_tariff_state_omits_incomplete_windows(smoke_hass, patched_client, smoke_entry, fake_client):
    entries = smoke_hass.config_entries
    await entries.async_add(smoke_entry)
    await smoke_hass.async_block_till_done()
    entries.async_update_entry(
        smoke_entry, options={CONF_PREDICTIVE_ADVISOR: True, CONF_DYNAMIC_PRICE_ENTITY: "sensor.tariff_test"}
    )
    assert await entries.async_reload(smoke_entry.entry_id)
    await smoke_hass.async_block_till_done()
    assert smoke_entry.state is ConfigEntryState.LOADED
    engine = smoke_entry.runtime_data.advisor_engine
    assert engine is not None
    now = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    engine._advisor._first_observed = now - timedelta(days=8)
    for _ in range(5):
        engine._analytics.observe_cop_sample(5.0, 60.0, thermal_kw=2.0, electric_kw=1.0, hours=0.2, domain="dhw")
    slots = []
    for hour in range(1, 7):
        for quarter in range(1) if hour <= 3 else range(4):
            start = now + timedelta(hours=hour, minutes=15 * quarter)
            slots.append(
                {
                    "start": start.isoformat(),
                    "end": (start + timedelta(minutes=15)).isoformat(),
                    "price": 6 if hour <= 3 else 24,
                }
            )
    try:
        smoke_hass.states.async_set("sensor.tariff_test", "6", {"unit_of_measurement": "ct/kWh", "today": slots})
        await engine.async_refresh_forecasts(now=now)
        assert [price for _, price in engine.price_hours] == pytest.approx([0.24] * 3)
        assert engine.dhw_window["start"] == (now + timedelta(hours=4)).isoformat()
        assert engine.dhw_window["heat_cost_eur_per_kwh"] == pytest.approx(0.12)
        smoke_hass.states.async_set("sensor.tariff_test", "6", {"unit_of_measurement": "ct/kWh", "today": slots[:3]})
        await engine.async_refresh_forecasts(now=now)
        assert engine.price_hours == []
        assert engine.dhw_window is None
        fake_client.write_register.assert_not_called()
    finally:
        await entries.async_unload(smoke_entry.entry_id)
