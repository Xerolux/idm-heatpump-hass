"""Real HA weather entity state contract, with a simulated Navigator."""

from datetime import UTC, datetime, timedelta

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import UnitOfTemperature

from custom_components.idm_heatpump.const import CONF_PREDICTIVE_ADVISOR, CONF_WEATHER_ENTITY


async def test_weather_fahrenheit_and_report_freshness(smoke_hass, patched_client, smoke_entry, fake_client):
    entries = smoke_hass.config_entries
    await entries.async_add(smoke_entry)
    await smoke_hass.async_block_till_done()
    entries.async_update_entry(
        smoke_entry, options={CONF_PREDICTIVE_ADVISOR: True, CONF_WEATHER_ENTITY: "weather.test"}
    )
    assert await entries.async_reload(smoke_entry.entry_id)
    await smoke_hass.async_block_till_done()
    assert smoke_entry.state is ConfigEntryState.LOADED
    engine = smoke_entry.runtime_data.advisor_engine
    assert engine is not None
    try:
        smoke_hass.states.async_set(
            "weather.test", "cloudy", {"temperature": 41.0, "temperature_unit": UnitOfTemperature.FAHRENHEIT}
        )
        now = datetime.now(UTC)
        assert engine._weather_temperature(now) == 5.0
        assert engine._weather_temperature(now + timedelta(hours=3)) is None
        smoke_hass.states.async_set("weather.test", "unavailable", {"temperature": 41.0, "temperature_unit": "°F"})
        assert engine._weather_temperature(datetime.now(UTC)) is None
        smoke_hass.states.async_set("weather.test", "cloudy", {"temperature": 41.0})
        assert engine._weather_temperature(datetime.now(UTC)) is None
        fake_client.write_register.assert_not_called()
    finally:
        await entries.async_unload(smoke_entry.entry_id)
