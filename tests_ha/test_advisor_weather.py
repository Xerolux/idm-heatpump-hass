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


async def test_real_weather_entity_display_override_has_identical_forecast_plan(
    smoke_hass, patched_client, smoke_entry, fake_client
):
    from unittest.mock import patch

    from homeassistant.components.weather import DATA_COMPONENT, WeatherEntity, WeatherEntityFeature
    from homeassistant.helpers import entity_registry as er
    from homeassistant.setup import async_setup_component
    from homeassistant.util.unit_system import METRIC_SYSTEM

    now = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)

    class SimulatedWeather(WeatherEntity):
        _attr_name = "IDM Forecast Test"
        _attr_unique_id = "idm_forecast_fixture"
        _attr_condition = "cloudy"
        _attr_native_temperature = 5.0
        _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
        _attr_supported_features = WeatherEntityFeature.FORECAST_HOURLY
        _attr_should_poll = False

        async def async_forecast_hourly(self):
            return [
                {"datetime": (now + timedelta(hours=hour)).isoformat(), "native_temperature": 5.0}
                for hour in (*range(1, 25), 48)
            ]

    # The system is metric throughout; only this entity's registry option changes.
    smoke_hass.config.units = METRIC_SYSTEM
    assert await async_setup_component(smoke_hass, "weather", {})
    station = SimulatedWeather()
    await smoke_hass.data[DATA_COMPONENT].async_add_entities([station])
    await smoke_hass.async_block_till_done()
    entity_id = station.entity_id
    assert smoke_hass.states.get(entity_id).attributes["temperature_unit"] == "°C"

    entries = smoke_hass.config_entries
    await entries.async_add(smoke_entry)
    await smoke_hass.async_block_till_done()
    entries.async_update_entry(smoke_entry, options={CONF_PREDICTIVE_ADVISOR: True, CONF_WEATHER_ENTITY: entity_id})
    assert await entries.async_reload(smoke_entry.entry_id)
    await smoke_hass.async_block_till_done()
    engine = smoke_entry.runtime_data.advisor_engine
    assert engine is not None
    registry = er.async_get(smoke_hass)
    try:
        with (
            patch.object(type(engine._analytics), "heat_loss_w_per_k", property(lambda self: 100.0)),
            patch.object(engine, "_primary_room_temp", return_value=(21.0, "a")),
        ):
            plans = []
            for unit, raw in (("°C", 5.0), ("°F", 41.0)):
                registry.async_update_entity_options(entity_id, "weather", {"temperature_unit": unit})
                await smoke_hass.async_block_till_done()
                assert smoke_hass.states.get(entity_id).attributes["temperature_unit"] == unit
                actual = await smoke_hass.services.async_call(
                    "weather",
                    "get_forecasts",
                    {"entity_id": entity_id, "type": "hourly"},
                    blocking=True,
                    return_response=True,
                )
                assert actual[entity_id]["forecast"][0]["temperature"] == raw
                await engine.async_refresh_forecasts(now=now)
                plans.append(engine.plan["predicted_heat_demand_kwh"])
                assert [value for _, value in engine.weather_hours] == [5.0] * 24
                assert engine.outlook_weather[-1] == (now + timedelta(hours=48), 5.0)
            assert plans == [38.4, 38.4]
        fake_client.write_register.assert_not_called()
    finally:
        await entries.async_unload(smoke_entry.entry_id)
