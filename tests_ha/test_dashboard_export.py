"""The real HA dashboard service exports renamed IDs, not inferred topology."""

import yaml
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import entity_registry as er

from custom_components.idm_heatpump.const import DOMAIN
from custom_components.idm_heatpump.entity import build_entity_unique_id


async def test_dashboard_flow_card_uses_registry_renames(smoke_hass, patched_client, smoke_entry, fake_client):
    entries = smoke_hass.config_entries
    await entries.async_add(smoke_entry)
    await smoke_hass.async_block_till_done()
    assert smoke_entry.state is ConfigEntryState.LOADED
    registry = er.async_get(smoke_hass)

    try:
        # Use the real entity-registry API and the service, just as a user
        # would after renaming an entity in Home Assistant.
        expected = {}
        for key, field, new_id in (
            ("outdoor_temp", "outside_temp", "sensor.renamed_outdoor"),
            ("hp_flow_temp", "flow_temp", "sensor.renamed_supply"),
        ):
            old_id = registry.async_get_entity_id("sensor", DOMAIN, build_entity_unique_id(smoke_entry.entry_id, key))
            assert old_id is not None
            registry.async_update_entity(old_id, new_entity_id=new_id)
            expected[field] = new_id
        await smoke_hass.async_block_till_done()

        async def generate(include_flow_card):
            return await smoke_hass.services.async_call(
                DOMAIN,
                "generate_dashboard",
                {"entry_id": smoke_entry.entry_id, "include_flow_card": include_flow_card},
                blocking=True,
                return_response=True,
            )

        default_response = await generate(False)
        assert not any(
            card["type"] == "custom:heatpump-flow-card"
            for view in default_response["dashboard"]["views"]
            for card in view["cards"]
        )
        response = await generate(True)
        parsed = yaml.safe_load(response["dashboard_yaml"])
        assert parsed["views"] == response["dashboard"]["views"]
        card = next(
            card for view in parsed["views"] for card in view["cards"] if card["type"] == "custom:heatpump-flow-card"
        )
        assert all(card["heatpump"][field] == entity_id for field, entity_id in expected.items())
        assert card["circuits"] is False
        assert card["controls"] is False
        assert "entities" not in card and "pv" not in card
        assert fake_client.write_register.await_count == 0
    finally:
        await entries.async_unload(smoke_entry.entry_id)
