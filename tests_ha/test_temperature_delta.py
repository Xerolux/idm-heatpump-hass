"""Regression for #886 using genuine HA entity registry and conversion."""

from __future__ import annotations

import pytest
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import UnitOfTemperature
from homeassistant.helpers import entity_registry as er


async def test_calculated_temperature_delta_conversion(smoke_hass, patched_client, smoke_entry, fake_client):
    """Signed intervals convert without an offset; absolute temperatures keep it."""
    values = {
        "hp_flow_temp": 35.43,
        "hp_return_temp": 35.0,
        "hc_a_flow_temp": 30.0,
        "hc_a_setpoint_flow_temp": 30.0,
        "dhw_temp_top": 49.57,
        "dhw_setpoint": 50.0,
    }
    fake_client.read_batch.side_effect = lambda registers: {
        register.name: values.get(register.name, 20.0) for register in registers
    }
    await smoke_hass.config_entries.async_add(smoke_entry)
    await smoke_hass.async_block_till_done()
    registry = er.async_get(smoke_hass)
    prefix = smoke_entry.entry_id + "_"
    entities = {
        entry.unique_id.removeprefix(prefix): entry.entity_id
        for entry in er.async_entries_for_config_entry(registry, smoke_entry.entry_id)
    }
    keys = {
        "calculated_hp_temperature_delta": 0.43,
        "calculated_hc_a_flow_deviation": 0.0,
        "calculated_dhw_setpoint_deviation": -0.43,
        "hp_flow_temp": 35.43,
    }

    def assert_values(unit):
        for key, native in keys.items():
            state = smoke_hass.states.get(entities[key])
            assert state is not None
            expected = native
            if unit == UnitOfTemperature.FAHRENHEIT:
                expected *= 1.8
                if key == "hp_flow_temp":
                    expected += 32
            elif unit == UnitOfTemperature.KELVIN and key == "hp_flow_temp":
                expected += 273.15
            assert float(state.state) == pytest.approx(expected)
            assert state.attributes["unit_of_measurement"] == unit
            assert state.attributes["device_class"] == (
                SensorDeviceClass.TEMPERATURE if key == "hp_flow_temp" else SensorDeviceClass.TEMPERATURE_DELTA
            )

    for unit in (UnitOfTemperature.CELSIUS, UnitOfTemperature.KELVIN, UnitOfTemperature.FAHRENHEIT):
        for key in keys:
            entity_id = entities[key]
            entry = registry.async_get(entity_id)
            assert entry is not None
            options = dict(entry.options.get("sensor", {}))
            options["unit_of_measurement"] = unit
            registry.async_update_entity_options(entity_id, "sensor", options)
        await smoke_hass.async_block_till_done()
        assert_values(unit)

    # Existing Fahrenheit selections and IDs survive a reload.
    await smoke_hass.config_entries.async_reload(smoke_entry.entry_id)
    await smoke_hass.async_block_till_done()
    assert_values(UnitOfTemperature.FAHRENHEIT)
    assert await smoke_hass.config_entries.async_unload(smoke_entry.entry_id)
