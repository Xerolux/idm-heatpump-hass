"""Entry lifecycle against a genuine Home Assistant (audit package E1).

Everything the stubbed suite cannot see lives here: the real config-entry
machinery, entity and device registries, stores and the background-task
bookkeeping. One walk through setup, reload and unload catches the lifecycle
bugs the audit was written for.
"""

from __future__ import annotations

import asyncio

import pytest
from homeassistant.components import repairs
from homeassistant.components.device_automation import DeviceAutomationType, async_get_device_automations
from homeassistant.components.repairs import issue_handler, repairs_flow_manager
from homeassistant.config_entries import SOURCE_DHCP, SOURCE_USER, ConfigEntry, ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers import trigger as trigger_helper
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
from homeassistant.helpers.trigger import async_initialize_triggers, async_validate_trigger_config

from custom_components.idm_heatpump.plant_events import EVENT_IDM_HEATPUMP_EVENT, PLANT_EVENT_TYPES
from custom_components.idm_heatpump.repairs import async_create_fix_flow


async def test_dhcp_skips_existing_manual_entry(smoke_hass, patched_client, smoke_entry) -> None:
    """A manual entry without a MAC must suppress rediscovery after setup (#801)."""
    entries = smoke_hass.config_entries
    await entries.async_add(smoke_entry)
    await smoke_hass.async_block_till_done()
    assert smoke_entry.state is ConfigEntryState.LOADED
    assert smoke_entry.unique_id is None
    result = await entries.flow.async_init(
        smoke_entry.domain,
        context={"source": SOURCE_DHCP},
        data=DhcpServiceInfo(ip=smoke_entry.data["host"], hostname="idm-navigator", macaddress="020000000001"),
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert entries.async_entries(smoke_entry.domain) == [smoke_entry]
    assert not entries.flow.async_progress_by_handler(smoke_entry.domain)
    assert await entries.async_unload(smoke_entry.entry_id)


async def test_differential_circuit_reload_preserves_temperature_ids(
    smoke_hass, patched_client, smoke_entry, fake_client
) -> None:
    """Real frozen descriptions and registry migration for issue #429."""

    def read(registers):
        values = {"hc_d_flow_temp": 41.83, "hc_d_room_temp": 22.63, "hc_d_active_mode": 255}
        return {register.name: values.get(register.name, 20.0) for register in registers}

    fake_client.read_batch.side_effect = read
    fake_client.detect_model.return_value.active_heating_circuits = ["a", "d"]
    await smoke_hass.config_entries.async_add(smoke_entry)
    await smoke_hass.async_block_till_done()
    assert smoke_entry.state is ConfigEntryState.LOADED
    smoke_hass.config_entries.async_update_entry(smoke_entry, options={"heating_circuits": ["a", "d"]})
    await smoke_hass.config_entries.async_reload(smoke_entry.entry_id)
    await smoke_hass.async_block_till_done()
    registry = er.async_get(smoke_hass)
    prefix = smoke_entry.entry_id + "_"

    def entries():
        return {
            e.unique_id.removeprefix(prefix): e
            for e in er.async_entries_for_config_entry(registry, smoke_entry.entry_id)
        }

    original = entries()
    temperature_ids = {key: original[key].entity_id for key in ("hc_d_flow_temp", "hc_d_room_temp")}
    smoke_hass.config_entries.async_update_entry(
        smoke_entry, options={"heating_circuits": ["a", "d"], "differential_circuits": ["d"]}
    )
    await smoke_hass.config_entries.async_reload(smoke_entry.entry_id)
    await smoke_hass.async_block_till_done()
    assert smoke_entry.state is ConfigEntryState.LOADED
    differential = entries()
    assert {key: differential[key].entity_id for key in temperature_ids} == temperature_ids
    assert "hc_d_heating_curve" not in differential
    assert "climate_hc_d" not in differential
    assert "hc_d_temperature_difference" in differential
    status = smoke_hass.states.get(differential["hc_d_active_mode"].entity_id)
    assert status is not None and status.state == "standby"
    delta = smoke_hass.states.get(differential["hc_d_temperature_difference"].entity_id)
    assert delta is not None and float(delta.state) == -19.2
    smoke_hass.config_entries.async_update_entry(smoke_entry, options={"heating_circuits": ["a", "d"]})
    await smoke_hass.config_entries.async_reload(smoke_entry.entry_id)
    await smoke_hass.async_block_till_done()
    assert "hc_d_heating_curve" in entries()
    assert "hc_d_temperature_difference" not in entries()
    assert await smoke_hass.config_entries.async_unload(smoke_entry.entry_id)
    await smoke_hass.async_block_till_done()


async def test_setup_reload_and_unload_leave_no_tasks_behind(smoke_hass, patched_client, smoke_entry) -> None:
    # async_add sets the entry up right away in current Home Assistant.
    await smoke_hass.config_entries.async_add(smoke_entry)
    await smoke_hass.async_block_till_done()
    assert smoke_entry.state is ConfigEntryState.LOADED

    registry = er.async_get(smoke_hass)
    entities = er.async_entries_for_config_entry(registry, smoke_entry.entry_id)
    # A Navigator 10 with heating circuit A carries hundreds of register
    # entities; a number this small means the platforms never attached.
    assert len(entities) > 50, f"only {len(entities)} entities were created"
    assert len({entity.unique_id for entity in entities}) == len(entities)
    live_states = [smoke_hass.states.get(entity.entity_id) for entity in entities]
    assert any(state is not None and state.state != "unavailable" for state in live_states)

    # Reload through the public path: unload plus setup again.
    await smoke_hass.config_entries.async_reload(smoke_entry.entry_id)
    await smoke_hass.async_block_till_done()
    assert smoke_entry.state is ConfigEntryState.LOADED
    reloaded = er.async_entries_for_config_entry(registry, smoke_entry.entry_id)
    assert {entity.unique_id for entity in reloaded} == {entity.unique_id for entity in entities}

    assert await smoke_hass.config_entries.async_unload(smoke_entry.entry_id)
    await smoke_hass.async_block_till_done()
    assert smoke_entry.state is ConfigEntryState.NOT_LOADED

    # The audit's core concern: nothing the integration started may outlive
    # the entry. Only the test's own task may remain on the loop.
    pending = [task for task in asyncio.all_tasks() if task is not asyncio.current_task()]
    assert not pending, f"leaked tasks after unload: {[task.get_coro() for task in pending]}"


async def test_shared_advisor_readback_review_survives_real_ha_reload(
    smoke_hass, patched_client, smoke_entry, fake_client
) -> None:
    """Exercise the actual Store, new entity registration and listener teardown."""
    from custom_components.idm_heatpump.advisor_evidence import AnalysisHistory

    values = {
        "hc_a_heating_curve": 1.0,
        "hp_operating_mode": 1,
        "power_consumption_hp": 2.0,
        "thermal_power_flow_sensor": 6.0,
        "outdoor_temp": 5.0,
        "hc_a_room_temp": 21.0,
        "hc_a_room_setpoint_heat_normal": 21.0,
    }
    fake_client.read_batch.side_effect = lambda registers: {
        register.name: values.get(register.name, 20.0) for register in registers
    }
    await smoke_hass.config_entries.async_add(smoke_entry)
    await smoke_hass.async_block_till_done()
    assert smoke_entry.state is ConfigEntryState.LOADED
    coordinator = smoke_entry.runtime_data.coordinator
    history = coordinator.analysis_history
    assert isinstance(history, AnalysisHistory)
    registry = er.async_get(smoke_hass)
    entities = {entry.unique_id: entry for entry in er.async_entries_for_config_entry(registry, smoke_entry.entry_id)}
    review_id = entities[f"{smoke_entry.entry_id}_advisor_optimization_review"].entity_id
    assert smoke_hass.states.get(review_id).state == "no_change_recorded"
    assert f"{smoke_entry.entry_id}_advisor_changes" in entities

    values["hc_a_heating_curve"] = 0.98
    await coordinator.async_request_refresh()
    await smoke_hass.async_block_till_done()
    assert len(history.changes) == 1
    assert history.changes[0]["after"] == 0.98
    await smoke_hass.config_entries.async_reload(smoke_entry.entry_id)
    await smoke_hass.async_block_till_done()
    reloaded = smoke_entry.runtime_data.coordinator.analysis_history
    assert isinstance(reloaded, AnalysisHistory) and reloaded is not history
    assert len(reloaded.changes) == 1 and reloaded.changes[0]["after"] == 0.98
    assert smoke_hass.states.get(review_id).state == "collecting_after"
    assert await smoke_hass.config_entries.async_unload(smoke_entry.entry_id)
    await smoke_hass.async_block_till_done()
    assert not [task for task in asyncio.all_tasks() if task is not asyncio.current_task()]


async def test_existing_ai_measurements_survive_shared_history_upgrade(smoke_hass, patched_client, smoke_entry) -> None:
    """Use actual HA storage and platform setup to exercise upgrade backfill."""
    import time

    from homeassistant.helpers.storage import Store

    from custom_components.idm_heatpump.const import CONF_AI_ADVISOR, DOMAIN

    now = time.time()
    records = [
        {
            "at": now - offset * 300,
            "connected": True,
            "mode": 1,
            "outdoor_temp": 5,
            "total_electrical_kwh": 1000 - offset,
            "total_thermal_kwh": 3000 - 3 * offset,
        }
        for offset in reversed(range(577))
    ]
    store = Store(smoke_hass, 1, f"{DOMAIN}.ai_advisor.{smoke_entry.entry_id}")
    await store.async_save({"records": records})
    await smoke_hass.config_entries.async_add(smoke_entry)
    await smoke_hass.async_block_till_done()
    smoke_hass.config_entries.async_update_entry(smoke_entry, options={CONF_AI_ADVISOR: True})
    await smoke_hass.async_block_till_done()
    assert smoke_entry.state is ConfigEntryState.LOADED
    advisor = smoke_entry.runtime_data.ai_advisor
    facts = advisor.build_facts("daily", now)
    assert facts["period"]["energy_counter_coverage_percent"] > 99
    assert facts["previous_period"]["cop_observed"] == 3
    await smoke_hass.config_entries.async_reload(smoke_entry.entry_id)
    await smoke_hass.async_block_till_done()
    facts = smoke_entry.runtime_data.ai_advisor.build_facts("daily", now)
    assert facts["period"]["energy_counter_coverage_percent"] > 99
    assert await smoke_hass.config_entries.async_unload(smoke_entry.entry_id)
    await smoke_hass.async_block_till_done()
    assert not [task for task in asyncio.all_tasks() if task is not asyncio.current_task()]


async def test_connection_entities_register_as_diagnostics(smoke_hass, patched_client, smoke_entry) -> None:
    """The connection entities must land in the device page's Diagnose section.

    Found in the wild: an installation carried none of the connection
    entities in its diagnostics card. The entity registry is what the device
    page groups by, so the smoke leg pins presence, diagnostic category and
    enabled state against a genuine Home Assistant. (web_last_success needs a
    configured web PIN and is not part of the web-less smoke entry.)
    """
    await smoke_hass.config_entries.async_add(smoke_entry)
    await smoke_hass.async_block_till_done()
    assert smoke_entry.state is ConfigEntryState.LOADED

    registry = er.async_get(smoke_hass)
    by_unique_id = {
        entity.unique_id: entity for entity in er.async_entries_for_config_entry(registry, smoke_entry.entry_id)
    }

    for suffix in ("connection_mode", "connection_reload"):
        unique_id = f"{smoke_entry.entry_id}_{suffix}"
        entry = by_unique_id.get(unique_id)
        assert entry is not None, f"{unique_id} was not registered"
        assert entry.entity_category is er.EntityCategory.DIAGNOSTIC, unique_id
        assert entry.disabled_by is None, unique_id

    assert await smoke_hass.config_entries.async_unload(smoke_entry.entry_id)
    await smoke_hass.async_block_till_done()


async def test_write_protected_entry_loads_and_never_writes(
    smoke_hass, patched_client, fake_client, smoke_entry
) -> None:
    """A protected entry loads on a real HA, reports the diagnostic and writes nothing.

    The write protection is a safety option: no setup or poll path may reach a
    plant write while it is on, the diagnostic binary sensor must report it,
    and unloading must leave no task behind.
    """
    from homeassistant.config_entries import ConfigEntry

    from custom_components.idm_heatpump.const import DOMAIN

    protected = ConfigEntry(
        version=1,
        minor_version=3,
        domain=DOMAIN,
        entry_id="idm_write_protected_entry",
        title="IDM Protected",
        data={"host": "192.0.2.1", "port": 502, "slave_id": 1, "name": "IDM Protected"},
        source="user",
        unique_id=None,
        options={"write_protection": True},
        discovery_keys={},
        subentries_data={},
    )
    await smoke_hass.config_entries.async_add(protected)
    await smoke_hass.async_block_till_done()
    assert protected.state is ConfigEntryState.LOADED
    assert protected.runtime_data.coordinator.write_protection is True
    # Setup and the first poll performed no plant write at all.
    assert fake_client.write_register.await_count == 0

    registry = er.async_get(smoke_hass)
    unique_id = f"{protected.entry_id}_write_protection_active"
    registry_entry = next(
        (e for e in er.async_entries_for_config_entry(registry, protected.entry_id) if e.unique_id == unique_id),
        None,
    )
    assert registry_entry is not None, f"{unique_id} was not registered"
    assert registry_entry.entity_category is er.EntityCategory.DIAGNOSTIC
    entity_id = registry_entry.entity_id
    state = smoke_hass.states.get(entity_id)
    assert state is not None and state.state == "on"
    assert state.attributes["background_writers_running"] is False
    assert state.attributes["restores_own_changes"] is True

    await smoke_hass.config_entries.async_reload(protected.entry_id)
    await smoke_hass.async_block_till_done()
    assert protected.state is ConfigEntryState.LOADED
    assert fake_client.write_register.await_count == 0

    assert await smoke_hass.config_entries.async_unload(protected.entry_id)
    await smoke_hass.async_block_till_done()
    pending = [task for task in asyncio.all_tasks() if task is not asyncio.current_task()]
    assert not pending, f"leaked tasks after unload: {[task.get_coro() for task in pending]}"


async def test_whats_new_notice_lands_in_repairs(smoke_hass, patched_client, smoke_entry) -> None:
    """The one-time what's-new notice must reach the Repairs roll-up card.

    The settings page's "N Reparaturen" card lists every active, non-dismissed
    issue of the issue registry. This pins the real-registry behaviour: the
    notice is there after setup, and once the user dismisses it, a reload (or
    restart) must not bring it back — Home Assistant preserves the dismissal
    because the issue is persistent.
    """
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.helpers import issue_registry as ir

    from custom_components.idm_heatpump.const import DOMAIN
    from custom_components.idm_heatpump.whats_new import LAST_RUN_VERSION_DATA_KEY, WHATS_NEW_ISSUE_ID

    # Simulate the update case: this entry last ran an older release. A
    # fresh install (no stamp) must never produce the notice.
    updated_entry = ConfigEntry(
        version=1,
        minor_version=1,
        domain=DOMAIN,
        title="IDM Update",
        data={
            "host": "192.0.2.1",
            "port": 502,
            "slave_id": 1,
            "name": "IDM Update",
            LAST_RUN_VERSION_DATA_KEY: "0.19.0",
        },
        options={},
        unique_id="idm-heatpump-update-smoke",
        source="user",
        state=ConfigEntryState.NOT_LOADED,
        discovery_keys={},
        subentries_data={},
    )
    await smoke_hass.config_entries.async_add(updated_entry)
    await smoke_hass.async_block_till_done()
    assert updated_entry.state is ConfigEntryState.LOADED

    registry = ir.async_get(smoke_hass)
    issue = registry.async_get_issue(DOMAIN, WHATS_NEW_ISSUE_ID)
    assert issue is not None, "the what's-new notice never reached the issue registry"
    assert issue.is_persistent is True
    assert issue.is_fixable is True  # the Fix button opens the model selection
    assert issue.learn_more_url is None  # hassfest: a fix flow replaces the link
    assert issue.severity is ir.IssueSeverity.WARNING
    assert issue.translation_key == WHATS_NEW_ISSUE_ID
    assert issue.dismissed_version is None  # visible in the Repairs card

    # The Fix button leads to the series form with the single entry preselected.
    fix_flow = await async_create_fix_flow(smoke_hass, WHATS_NEW_ISSUE_ID, {})
    assert isinstance(fix_flow, repairs.RepairsFlow)
    fix_step = await fix_flow.async_step_init()
    assert fix_step["type"] == "form"
    assert fix_step["step_id"] == "init"
    fix_schema = fix_step["data_schema"].schema
    assert "none" in fix_schema["plant_model_family"].config["options"]
    assert "AERO ALM" in fix_schema["plant_model_family"].config["options"]

    # The user dismisses the notice once …
    registry.async_ignore(DOMAIN, WHATS_NEW_ISSUE_ID, True)
    dismissed = registry.async_get_issue(DOMAIN, WHATS_NEW_ISSUE_ID)
    assert dismissed is not None and dismissed.dismissed_version is not None

    # … and neither a reload nor a fresh setup may resurrect it: the entry
    # now carries the current version stamp, so the notice code never even
    # runs again for this release.
    assert updated_entry.data[LAST_RUN_VERSION_DATA_KEY] != "0.19.0"
    await smoke_hass.config_entries.async_reload(updated_entry.entry_id)
    await smoke_hass.async_block_till_done()
    after_reload = registry.async_get_issue(DOMAIN, WHATS_NEW_ISSUE_ID)
    assert after_reload is not None and after_reload.dismissed_version is not None

    assert await smoke_hass.config_entries.async_unload(updated_entry.entry_id)
    await smoke_hass.async_block_till_done()

    # A second, fresh entry on the same installation gets no notice at all.
    fresh = ConfigEntry(
        version=1,
        minor_version=1,
        domain=DOMAIN,
        title="IDM Fresh",
        data={"host": "192.0.2.2", "port": 502, "slave_id": 1, "name": "IDM Fresh"},
        options={},
        unique_id="idm-heatpump-fresh-smoke",
        source="user",
        state=ConfigEntryState.NOT_LOADED,
        discovery_keys={},
        subentries_data={},
    )
    await smoke_hass.config_entries.async_add(fresh)
    await smoke_hass.async_block_till_done()
    fresh_issue = registry.async_get_issue(DOMAIN, "whats_new_0_21_0")
    assert fresh_issue is None or fresh_issue.dismissed_version is not None
    await smoke_hass.config_entries.async_unload(fresh.entry_id)
    await smoke_hass.async_block_till_done()


@pytest.mark.parametrize(
    ("family", "step", "model"),
    [("AERO ALM", "plant_model", "AERO ALM 6-15"), ("other", "plant_model_other", "Custom 9")],
)
async def test_whats_new_notice_stays_away_after_its_fix_flow_and_later_updates(
    smoke_hass, patched_client, smoke_entry, family, step, model
) -> None:
    """The notice the user handled must not return on the next update.

    Field report on 0.30.4: *Choose the heat pump model from the list* came
    back after every update although the model had been chosen in the notice.
    Home Assistant deletes an issue — and with it its dismissal — the moment a
    repair flow completes, so the old "persistent keeps the dismissal" idea
    never covered the *Fix* path. This walks that path on a real registry:
    update, notice, fix flow, then two more updates.
    """
    from homeassistant.config_entries import SOURCE_USER, ConfigEntry

    from custom_components.idm_heatpump.const import CONF_PLANT_MODEL, DOMAIN
    from custom_components.idm_heatpump.whats_new import (
        LAST_RUN_VERSION_DATA_KEY,
        NOTICE_SHOWN_DATA_KEY,
        WHATS_NEW_ISSUE_ID,
    )

    updated_entry = ConfigEntry(
        version=1,
        minor_version=1,
        domain=DOMAIN,
        title="IDM Update",
        data={
            "host": "192.0.2.1",
            "port": 502,
            "slave_id": 1,
            "name": "IDM Update",
            LAST_RUN_VERSION_DATA_KEY: "0.19.0",
        },
        options={},
        unique_id="idm-heatpump-notice-once-smoke",
        source="user",
        state=ConfigEntryState.NOT_LOADED,
        discovery_keys={},
        subentries_data={},
    )
    await smoke_hass.config_entries.async_add(updated_entry)
    await smoke_hass.async_block_till_done()
    assert updated_entry.state is ConfigEntryState.LOADED

    registry = ir.async_get(smoke_hass)
    assert registry.async_get_issue(DOMAIN, WHATS_NEW_ISSUE_ID) is not None

    # The user picks a model through the notice's own *Fix* dialog, the way
    # the frontend starts it: the repairs flow manager builds the integration's
    # flow from the issue and removes the issue when the flow completes.
    # (the component's own setup also registers its HTTP views, which this
    # bare instance without the http component cannot host).
    smoke_hass.data[repairs.DOMAIN] = {}
    issue_handler.async_setup(smoke_hass)
    flow_manager = repairs_flow_manager(smoke_hass)
    assert flow_manager is not None
    flow_result = await flow_manager.async_init(
        DOMAIN,
        context={"source": SOURCE_USER, "issue_id": WHATS_NEW_ISSUE_ID},
    )
    assert flow_result["step_id"] == "init"
    flow_id = flow_result["flow_id"]
    flow_result = await flow_manager.async_configure(flow_id, {"plant_model_family": family})
    assert flow_result["step_id"] == step
    flow_result = await flow_manager.async_configure(flow_id, {step: model})
    assert flow_result["type"] == "create_entry"
    await smoke_hass.async_block_till_done()

    # Home Assistant removed the issue and with it any dismissal record …
    assert registry.async_get_issue(DOMAIN, WHATS_NEW_ISSUE_ID) is None
    assert updated_entry.options[CONF_PLANT_MODEL] == model
    # … which is why the entry has to remember the notice itself.
    assert updated_entry.data[NOTICE_SHOWN_DATA_KEY] == WHATS_NEW_ISSUE_ID

    # Two more updates of the same notice line (0.30.1 → 0.30.2 → 0.30.4).
    for previous in ("0.30.1", "0.30.2"):
        smoke_hass.config_entries.async_update_entry(
            updated_entry, data={**updated_entry.data, LAST_RUN_VERSION_DATA_KEY: previous}
        )
        await smoke_hass.config_entries.async_reload(updated_entry.entry_id)
        await smoke_hass.async_block_till_done()
        assert updated_entry.state is ConfigEntryState.LOADED
        assert registry.async_get_issue(DOMAIN, WHATS_NEW_ISSUE_ID) is None, f"notice returned after {previous}"


async def test_update_retires_a_leftover_notice_once_a_model_is_stored(smoke_hass, patched_client, smoke_entry) -> None:
    """A model chosen elsewhere (options, setup) ends the notice as well.

    Entries that chose the model under *Reconfigure* kept the notice on
    screen because nothing removed it. The next update now takes it away.
    """
    from homeassistant.config_entries import ConfigEntry

    from custom_components.idm_heatpump.const import CONF_PLANT_MODEL, DOMAIN
    from custom_components.idm_heatpump.whats_new import LAST_RUN_VERSION_DATA_KEY, WHATS_NEW_ISSUE_ID

    updated_entry = ConfigEntry(
        version=1,
        minor_version=1,
        domain=DOMAIN,
        title="IDM Chosen",
        data={
            "host": "192.0.2.3",
            "port": 502,
            "slave_id": 1,
            "name": "IDM Chosen",
            LAST_RUN_VERSION_DATA_KEY: "0.19.0",
        },
        options={CONF_PLANT_MODEL: "TERRA SWM 3-13"},
        unique_id="idm-heatpump-notice-chosen-smoke",
        source="user",
        state=ConfigEntryState.NOT_LOADED,
        discovery_keys={},
        subentries_data={},
    )
    await smoke_hass.config_entries.async_add(updated_entry)
    await smoke_hass.async_block_till_done()
    assert updated_entry.state is ConfigEntryState.LOADED

    registry = ir.async_get(smoke_hass)
    # Left over from an earlier release that showed the notice regardless.
    registry.async_get_or_create(
        DOMAIN,
        WHATS_NEW_ISSUE_ID,
        data=None,
        is_fixable=True,
        is_persistent=True,
        severity=ir.IssueSeverity.WARNING,
        translation_key=WHATS_NEW_ISSUE_ID,
    )
    assert registry.async_get_issue(DOMAIN, WHATS_NEW_ISSUE_ID) is not None

    # The next update (0.30.3 → the running release) takes it away.
    smoke_hass.config_entries.async_update_entry(
        updated_entry, data={**updated_entry.data, LAST_RUN_VERSION_DATA_KEY: "0.30.3"}
    )
    await smoke_hass.config_entries.async_reload(updated_entry.entry_id)
    await smoke_hass.async_block_till_done()
    assert registry.async_get_issue(DOMAIN, WHATS_NEW_ISSUE_ID) is None


async def test_repair_dialogs_render_their_texts(smoke_hass, patched_client, smoke_entry) -> None:
    """The Repairs dialog finds a text for every step it shows, and can format it.

    The frontend resolves ``component.<domain>.issues.<key>.fix_flow.*`` in
    the translations Home Assistant loads and formats them with the issue's
    placeholders under the step's. A missing text shows as a raw lookup path,
    a missing placeholder as ``format.js Error: MISSING_VALUE``: the release
    notice printed the latter under its series field in 0.30.0 to 0.30.2, and
    the rejected-PIN notice never had dialog texts at all. The unit suite
    renders every flow against the files; this checks the two that failed
    against what the real loader hands to the frontend.
    """
    import re

    from homeassistant.data_entry_flow import FlowResultType
    from homeassistant.helpers import issue_registry as ir
    from homeassistant.helpers.translation import async_get_translations

    from custom_components.idm_heatpump.const import DOMAIN
    from custom_components.idm_heatpump.whats_new import WHATS_NEW_ISSUE_ID, ensure_whats_new_issue

    await smoke_hass.config_entries.async_add(smoke_entry)
    await smoke_hass.async_block_till_done()

    # Two issues as Repairs lists them: the release notice through its own
    # code, the rejected PIN as the coordinator creates it.
    ensure_whats_new_issue(smoke_hass)
    rejected_id = f"web_authentication_failed_{smoke_entry.entry_id}"
    ir.async_create_issue(
        smoke_hass,
        DOMAIN,
        rejected_id,
        config_entry_id=smoke_entry.entry_id,
        is_fixable=True,
        severity=ir.IssueSeverity.WARNING,
        translation_key="web_authentication_failed",
        translation_placeholders={"host": "192.0.2.1"},
        data={"entry_id": smoke_entry.entry_id},
    )
    registry = ir.async_get(smoke_hass)
    tables = {
        language: await async_get_translations(smoke_hass, language, "issues", {DOMAIN}) for language in ("en", "de")
    }

    # Each flow is built as the repairs manager builds it, from the issue's
    # own data, and opened through every form it starts with.
    dialogs: list[tuple[str, object]] = []
    openings = {
        WHATS_NEW_ISSUE_ID: (None, {"plant_model_family": "AERO ALM"}, {"plant_model_family": "other"}),
        rejected_id: (None, {"action": "set_pin"}, {"action": "disable_web"}),
    }
    for issue_id, choices in openings.items():
        issue = registry.async_get_issue(DOMAIN, issue_id)
        assert issue is not None and issue.is_fixable, issue_id
        for choice in choices:
            flow = await async_create_fix_flow(smoke_hass, issue_id, dict(issue.data or {}))
            dialogs.append((issue_id, await flow.async_step_init(choice)))

    placeholder = re.compile(r"\{([a-z_]+)\}")
    problems: list[str] = []
    for issue_id, form in dialogs:
        assert form["type"] == FlowResultType.FORM, (issue_id, form)
        issue = registry.async_get_issue(DOMAIN, issue_id)
        base = f"component.{DOMAIN}.issues.{issue.translation_key}.fix_flow."
        # The step's placeholders win over the issue's, as in the frontend.
        supplied = {**(issue.translation_placeholders or {}), **(form["description_placeholders"] or {})}
        schema = form["data_schema"].schema
        fields = [getattr(key, "schema", key) for key in schema]
        for language, table in tables.items():
            prefix = f"{base}step.{form['step_id']}."
            texts = {key[len(base) :]: value for key, value in table.items() if key.startswith(prefix)}
            if not texts:
                problems.append(f"[{language}] {issue.translation_key} has no text for step '{form['step_id']}'")
            for field in fields:
                if f"step.{form['step_id']}.data.{field}" not in texts:
                    problems.append(
                        f"[{language}] {issue.translation_key} step '{form['step_id']}' has no label for '{field}'"
                    )
            for lookup, template in texts.items():
                missing = sorted(set(placeholder.findall(template)) - set(supplied))
                if missing:
                    problems.append(
                        f"[{language}] {issue.translation_key}.{lookup} needs {missing}, supplied {sorted(supplied)}"
                    )
    assert not problems, "\n".join(problems)

    assert await smoke_hass.config_entries.async_unload(smoke_entry.entry_id)
    await smoke_hass.async_block_till_done()


async def test_external_power_source_can_be_cleared_with_real_ha_selectors() -> None:
    """A cleared suggested entity must stay absent after actual HA validation."""
    from custom_components.idm_heatpump.config_flow import (
        _build_external_power_forwarding_schema,
        _store_external_power_forwarding_entities,
    )
    from custom_components.idm_heatpump.const import CONF_EXTERNAL_POWER_FORWARDING_ENTITIES

    options = {CONF_EXTERNAL_POWER_FORWARDING_ENTITIES: {"battery_soc": "sensor.battery_soc"}}
    schema = _build_external_power_forwarding_schema(options)
    submitted = schema({"external_power_forwarding_pv_production": "sensor.pv"})
    assert "external_power_forwarding_battery_soc" not in submitted
    _store_external_power_forwarding_entities(options, submitted)
    assert options[CONF_EXTERNAL_POWER_FORWARDING_ENTITIES] == {"pv_production": "sensor.pv"}


async def test_telemetry_reload_preserves_aggregates_and_refusal_erases_them(
    smoke_hass, patched_client, smoke_entry
) -> None:
    """Exercise real HA Store and lifecycle; never contact an external endpoint."""
    from datetime import UTC, datetime
    from pathlib import Path
    from unittest.mock import patch

    from custom_components.idm_heatpump.telemetry import TELEMETRY_POLICY

    with patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession") as session:
        await smoke_hass.config_entries.async_add(smoke_entry)
        await smoke_hass.async_block_till_done()
        assert smoke_entry.runtime_data.telemetry is None
        smoke_hass.config_entries.async_update_entry(
            smoke_entry,
            options={
                "telemetry": True,
                "telemetry_myidm_id": "TEST-Smoke-123",
                "telemetry_consent_at": datetime.now(UTC).isoformat(),
                "telemetry_policy": TELEMETRY_POLICY,
                "firmware_check": True,
                "firmware_policy": "idm-firmware-v1",
                "firmware_consent_at": datetime.now(UTC).isoformat(),
            },
        )
        await smoke_hass.config_entries.async_reload(smoke_entry.entry_id)
        await smoke_hass.async_block_till_done()
        telemetry = smoke_entry.runtime_data.telemetry
        assert telemetry is not None
        firmware_entities = [
            e
            for e in er.async_entries_for_config_entry(er.async_get(smoke_hass), smoke_entry.entry_id)
            if e.unique_id.endswith("_telemetry_latest_firmware")
        ]
        assert len(firmware_entities) == 1
        firmware_entity_id = firmware_entities[0].entity_id
        smoke_entry.runtime_data.firmware.firmware_result = {
            "status": "no_matching_observations",
            "latest_firmware": None,
        }
        for listener in tuple(smoke_entry.runtime_data.firmware._firmware_listeners):
            listener()
        await smoke_hass.async_block_till_done()
        firmware_state = smoke_hass.states.get(firmware_entity_id)
        assert firmware_state is not None and firmware_state.state == "unknown"
        assert firmware_state.attributes["status"] == "no_matching_observations"
        telemetry._pending["modbus_polls"] = 7
        await smoke_hass.config_entries.async_reload(smoke_entry.entry_id)
        await smoke_hass.async_block_till_done()
        restored = smoke_entry.runtime_data.telemetry
        assert restored is not None and restored is not telemetry
        assert restored.payload()["counters"]["modbus_polls"] >= 7
        path = Path(smoke_hass.config.path(".storage", "idm_heatpump.telemetry." + smoke_entry.entry_id))
        assert path.exists()
        smoke_hass.config_entries.async_update_entry(smoke_entry, options={"telemetry": False})
        await smoke_hass.config_entries.async_reload(smoke_entry.entry_id)
        await smoke_hass.async_block_till_done()
        assert smoke_entry.runtime_data.telemetry is None
        assert er.async_get(smoke_hass).async_get(firmware_entity_id) is None
        assert smoke_hass.states.get(firmware_entity_id) is None
        assert not path.exists()
        session.assert_not_called()  # Even opted-in startup queries are spread over time.
        assert await smoke_hass.config_entries.async_unload(smoke_entry.entry_id)
        await smoke_hass.async_block_till_done()
    pending = [task for task in asyncio.all_tasks() if task is not asyncio.current_task()]
    assert not pending


async def test_firmware_only_works_without_identity_or_telemetry_store(smoke_hass, patched_client, smoke_entry) -> None:
    """Exercise both independent consent boundaries in a genuine HA lifecycle."""
    from datetime import UTC, datetime
    from pathlib import Path
    from unittest.mock import patch

    options = {
        "firmware_check": True,
        "firmware_policy": "idm-firmware-v1",
        "firmware_consent_at": datetime.now(UTC).isoformat(),
        "telemetry": False,
    }
    with (
        patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession") as firmware_session,
        patch("custom_components.idm_heatpump.telemetry.async_get_clientsession") as analytics_session,
    ):
        await smoke_hass.config_entries.async_add(smoke_entry)
        await smoke_hass.async_block_till_done()
        smoke_hass.config_entries.async_update_entry(smoke_entry, options=options)
        await smoke_hass.config_entries.async_reload(smoke_entry.entry_id)
        await smoke_hass.async_block_till_done()
        assert smoke_entry.runtime_data.telemetry is None
        assert smoke_entry.runtime_data.firmware is not None
        firmware_session.assert_not_called()
        await smoke_entry.runtime_data.firmware.async_refresh_firmware()
        assert set(firmware_session.return_value.post.call_args.kwargs["json"]) == {
            "navigator",
            "navigator_model",
            "heatpump_model",
            "firmware",
        }
        analytics_session.assert_not_called()
        store = Path(smoke_hass.config.path(".storage", "idm_heatpump.telemetry." + smoke_entry.entry_id))
        assert not store.exists()
        entities = [
            e
            for e in er.async_entries_for_config_entry(er.async_get(smoke_hass), smoke_entry.entry_id)
            if e.unique_id.endswith("_telemetry_latest_firmware")
        ]
        assert len(entities) == 1
        entity_id = entities[0].entity_id
        options.update(
            {
                "firmware_check": False,
                "telemetry": True,
                "telemetry_myidm_id": "TEST-INDEPENDENT",
                "telemetry_policy": "idm-telemetry-v3",
                "telemetry_consent_at": datetime.now(UTC).isoformat(),
            }
        )
        count = firmware_session.call_count
        smoke_hass.config_entries.async_update_entry(smoke_entry, options=dict(options))
        await smoke_hass.config_entries.async_reload(smoke_entry.entry_id)
        await smoke_hass.async_block_till_done()
        assert smoke_entry.runtime_data.firmware is None
        assert smoke_entry.runtime_data.telemetry is not None
        assert er.async_get(smoke_hass).async_get(entity_id) is None
        assert smoke_hass.states.get(entity_id) is None
        assert firmware_session.call_count == count
        assert store.exists()
        analytics_session.assert_not_called()
        assert await smoke_hass.config_entries.async_unload(smoke_entry.entry_id)
        await smoke_hass.async_block_till_done()


async def test_retired_technician_registry_cleanup_once(smoke_hass, patched_client, smoke_entry) -> None:
    """Remove historical unique IDs in a real registry, including renamed sensors."""
    from types import SimpleNamespace

    from custom_components.idm_heatpump.device_hierarchy import cleanup_removed_technician_entities

    await smoke_hass.config_entries.async_add(smoke_entry)
    await smoke_hass.async_block_till_done()
    smoke_hass.config_entries.async_update_entry(
        smoke_entry, data={k: v for k, v in smoke_entry.data.items() if k != "technician_entities_removed_0263"}
    )
    registry = er.async_get(smoke_hass)
    old = registry.async_get_or_create(
        "sensor",
        "idm_heatpump",
        f"{smoke_entry.entry_id}_technician_level_1",
        config_entry=smoke_entry,
        suggested_object_id="renamed_old_installer",
    )
    keep = registry.async_get_or_create(
        "sensor", "idm_heatpump", f"{smoke_entry.entry_id}_controller_clock", config_entry=smoke_entry
    )
    coordinator = SimpleNamespace(config_entry=smoke_entry)
    cleanup_removed_technician_entities(smoke_hass, coordinator)
    assert registry.async_get(old.entity_id) is None
    assert registry.async_get(keep.entity_id) is not None
    assert smoke_entry.data["technician_entities_removed_0263"] is True
    cleanup_removed_technician_entities(smoke_hass, coordinator)
    assert registry.async_get(keep.entity_id) is not None


async def test_external_power_entities_survive_forwarding_reload(
    smoke_hass, patched_client, smoke_entry, fake_client
) -> None:
    """Unset GLT startup must not strand the sensor; manual Number stays polled."""
    values = {"battery_soc": -1}
    fake_client.read_batch.side_effect = lambda registers: {
        register.name: values.get(register.name, 20.0) for register in registers
    }
    await smoke_hass.config_entries.async_add(smoke_entry)
    await smoke_hass.async_block_till_done()
    registry = er.async_get(smoke_hass)
    prefix = smoke_entry.entry_id + "_"

    def glt_entries():
        return {
            e.unique_id.removeprefix(prefix): e
            for e in er.async_entries_for_config_entry(registry, smoke_entry.entry_id)
            if e.unique_id in {prefix + "battery_soc", prefix + "battery_soc_set"}
        }

    entries = glt_entries()
    assert set(entries) == {"battery_soc", "battery_soc_set"}
    for entity in entries.values():
        registry.async_update_entity(entity.entity_id, disabled_by=None)
    ids = {key: entity.entity_id for key, entity in entries.items()}
    smoke_hass.states.async_set("sensor.test_battery", "73", {"unit_of_measurement": "%"})
    for enabled in (False, True, False):
        smoke_hass.config_entries.async_update_entry(
            smoke_entry,
            options={
                "hide_unused": True,
                "external_power_forwarding": enabled,
                "external_power_forwarding_entities": {"battery_soc": "sensor.test_battery"},
            },
        )
        await smoke_hass.config_entries.async_reload(smoke_entry.entry_id)
        await smoke_hass.async_block_till_done()
        assert smoke_entry.state is ConfigEntryState.LOADED
        assert {key: entity.entity_id for key, entity in glt_entries().items()} == ids
        coord = smoke_entry.runtime_data.coordinator
        # Apply the real plan immediately rather than waiting for the debounce.
        await coord.entity_aware_polling_manager._async_apply_plan(request_refresh=False)
        assert "battery_soc" in {reg.name for reg in coord.active_registers}
        values["battery_soc"] = 73
        await coord.async_refresh()
        assert smoke_hass.states.get(ids["battery_soc"]).state == "73"
        values["battery_soc"] = -1
        await coord.async_refresh()
        assert smoke_hass.states.get(ids["battery_soc"]).state == "unavailable"
        assert smoke_hass.states.get(ids["battery_soc_set"]).state == "unknown"
    assert await smoke_hass.config_entries.async_unload(smoke_entry.entry_id)
    await smoke_hass.async_block_till_done()


async def test_room_forwarding_switches_exist_after_a_real_setup(smoke_hass, patched_client, smoke_entry) -> None:
    """The runtime switches must come out of a real setup (0.28.4-b1).

    The switch platform builds the master and per-source switches from
    ``entry.runtime_data.room_temp_forwarder`` during its own setup, so the
    forwarder object has to exist before the platforms are forwarded. The
    stubbed suite sets the forwarder by hand and could not see that 0.28.3
    created it only afterwards: forwarding ran, the switches never appeared.
    """
    from custom_components.idm_heatpump.const import (
        CONF_ROOM_TEMP_FORWARDING,
        CONF_ROOM_TEMP_FORWARDING_ENTITIES,
    )

    await smoke_hass.config_entries.async_add(smoke_entry)
    await smoke_hass.async_block_till_done()
    smoke_hass.config_entries.async_update_entry(
        smoke_entry,
        options={
            CONF_ROOM_TEMP_FORWARDING: True,
            CONF_ROOM_TEMP_FORWARDING_ENTITIES: {"a": ["sensor.room_a", "sensor.room_b"]},
        },
    )
    await smoke_hass.config_entries.async_reload(smoke_entry.entry_id)
    await smoke_hass.async_block_till_done()
    assert smoke_entry.state is ConfigEntryState.LOADED

    registry = er.async_get(smoke_hass)
    unique_ids = {
        entity.unique_id.removeprefix(smoke_entry.entry_id + "_")
        for entity in er.async_entries_for_config_entry(registry, smoke_entry.entry_id)
    }
    assert {
        "room_temp_forwarding_active",
        "room_temp_source_a_sensor_room_a",
        "room_temp_source_a_sensor_room_b",
    } <= unique_ids, f"room forwarding switches missing: {sorted(unique_ids)[:5]} ..."

    assert await smoke_hass.config_entries.async_unload(smoke_entry.entry_id)
    await smoke_hass.async_block_till_done()
    pending = [task for task in asyncio.all_tasks() if task is not asyncio.current_task()]
    assert not pending, f"leaked tasks after unload: {[task.get_coro() for task in pending]}"


async def test_heater_share_sensors_exist_after_a_real_setup(smoke_hass, patched_client, smoke_entry) -> None:
    """The backup-heater share sensors must come out of a real setup.

    The sensor platform is built exactly once at entry setup, long before any
    integrated interval could carry a backup-heater counter difference.
    Gating the two share sensors on that flag meant they never existed in a
    real setup; the gate is the plant's snapshot carrying the heater register
    (1762), which the fake Navigator answers like every other register. The
    sensors may stay unavailable until the first usable counter difference.
    """
    await smoke_hass.config_entries.async_add(smoke_entry)
    await smoke_hass.async_block_till_done()
    assert smoke_entry.state is ConfigEntryState.LOADED

    coord = smoke_entry.runtime_data.coordinator
    assert "energy_electric_heater" in (coord.data or {}), (
        "fake plant does not answer the heater counter; the smoke premise is broken"
    )

    registry = er.async_get(smoke_hass)
    unique_ids = {
        entity.unique_id.removeprefix(smoke_entry.entry_id + "_")
        for entity in er.async_entries_for_config_entry(registry, smoke_entry.entry_id)
    }
    assert {"energy_heater_share_month", "energy_heater_share_season"} <= unique_ids, (
        f"heater-share sensors missing: {sorted(unique_ids)[:5]} ..."
    )
    # The rest of the energy-statistics group came up alongside them.
    assert "energy_cop_season" in unique_ids

    assert await smoke_hass.config_entries.async_unload(smoke_entry.entry_id)
    await smoke_hass.async_block_till_done()
    pending = [task for task in asyncio.all_tasks() if task is not asyncio.current_task()]
    assert not pending, f"leaked tasks after unload: {[task.get_coro() for task in pending]}"


async def test_resend_knx_values_service_registered_and_dhcp_flow_starts(
    smoke_hass, patched_client, smoke_entry
) -> None:
    """Verify resend_knx_values is registered and DHCP discovery opens the manual form."""
    from types import SimpleNamespace

    from custom_components.idm_heatpump.const import DOMAIN

    await smoke_hass.config_entries.async_add(smoke_entry)
    await smoke_hass.async_block_till_done()
    assert smoke_hass.services.has_service(DOMAIN, "resend_knx_values")

    result = await smoke_hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": "dhcp"},
        data=SimpleNamespace(ip="192.0.2.99", hostname="idm-navigator"),
    )
    assert result["type"] == "form"
    assert result["step_id"] == "manual"

    assert await smoke_hass.config_entries.async_unload(smoke_entry.entry_id)
    await smoke_hass.async_block_till_done()


async def test_plant_events_are_device_triggers_on_real_ha(smoke_hass, patched_client, smoke_entry) -> None:
    """The automation editor lists the plant events, and one fires an automation action."""
    # async_add sets the entry up right away in current Home Assistant.
    await smoke_hass.config_entries.async_add(smoke_entry)
    await smoke_hass.async_block_till_done()
    assert smoke_entry.state is ConfigEntryState.LOADED
    device_registry = dr.async_get(smoke_hass)
    # async_get_device is deprecated in 2026.11 (and errors without the frame
    # helper); the identifier lookup is the replacement for main devices.
    device = device_registry.async_get_device_by_identifier(
        (smoke_entry.domain, smoke_entry.entry_id), smoke_entry.entry_id
    )
    assert device is not None
    # 2026.11 takes an iterable of device ids and answers per device id.
    triggers = await async_get_device_automations(smoke_hass, DeviceAutomationType.TRIGGER, [device.id])
    listed = sorted(
        trigger["type"]
        for trigger in triggers[device.id]
        if isinstance(trigger.get("type"), str) and trigger["type"] in PLANT_EVENT_TYPES
    )
    assert listed == sorted(PLANT_EVENT_TYPES)

    fired: list[dict] = []
    # The bare smoke instance skips core's bootstrap, which is what normally
    # initializes the trigger helper before any automation can attach one.
    await trigger_helper.async_setup(smoke_hass)
    remove = await async_initialize_triggers(
        smoke_hass,
        [{"platform": "device", "domain": smoke_entry.domain, "device_id": device.id, "type": "defrost_started"}],
        # Home Assistant runs the action with (variables, context).
        lambda variables, context=None: fired.append(variables),
        "test",
        "plant event test",
        lambda level, msg: None,
    )
    smoke_hass.bus.async_fire(EVENT_IDM_HEATPUMP_EVENT, {"device_id": device.id, "type": "defrost_started"})
    await smoke_hass.async_block_till_done()
    remove()
    assert fired
    assert fired[0]["trigger"]["event"].data["type"] == "defrost_started"

    # The automation editor stores the trigger with alias, id, variables and
    # metadata around the platform keys; such a UI-shaped config must attach
    # and fire exactly once as well. Production validates the config before
    # initializing (the automation component does it first) — validation
    # compiles `variables` into the ScriptVariables object the trigger
    # wrapper renders, so the raw dict alone would break the action.
    ui_trigger = {
        "alias": "Compressor started",
        "id": "1672531200000",
        "platform": "device",
        "domain": smoke_entry.domain,
        "device_id": device.id,
        "type": "compressor_started",
        "variables": {"outdoor_sensor": "sensor.outdoor_temperature"},
        "metadata": {},
    }
    validated_ui = await async_validate_trigger_config(smoke_hass, [ui_trigger])
    fired_ui: list[dict] = []
    remove_ui = await async_initialize_triggers(
        smoke_hass,
        validated_ui,
        lambda variables, context=None: fired_ui.append(variables),
        "test",
        "plant event UI test",
        lambda level, msg: None,
    )
    smoke_hass.bus.async_fire(
        EVENT_IDM_HEATPUMP_EVENT,
        {"device_id": device.id, "type": "compressor_started", "compressors_on": [1]},
    )
    await smoke_hass.async_block_till_done()
    remove_ui()
    assert len(fired_ui) == 1
    assert fired_ui[0]["trigger"]["event"].data["type"] == "compressor_started"
    assert fired_ui[0]["trigger"]["event"].data["compressors_on"] == [1]

    assert await smoke_hass.config_entries.async_unload(smoke_entry.entry_id)
    await smoke_hass.async_block_till_done()


async def test_time_program_calendars_and_level_sensors(smoke_hass, patched_client) -> None:
    """The read-only controller time programs render in a genuine Home Assistant.

    The entry is set up the way every real entry is: the platforms run once
    while the observer has read nothing yet. Only the coordinator's two read
    accessors answer with the measured Navigator 10 values. One refresh of
    the setup-created observer must then make the calendars and the level
    sensors appear — without forwarding any platform a second time, which is
    what an installation never does.
    """
    from datetime import timedelta
    from unittest.mock import AsyncMock, MagicMock, patch

    from homeassistant.components.calendar.const import SERVICE_GET_EVENTS
    from homeassistant.const import Platform
    from homeassistant.util import dt as dt_util
    from idm_heatpump import (
        IdmWebSettingItem,
        IdmWebSettingPage,
        IdmWebSettingParameter,
        IdmWebSettingsTree,
    )

    from custom_components.idm_heatpump.const import (
        CONF_WEB_TIME_PROGRAM_CALENDARS,
        CONF_WEB_TIME_PROGRAMS,
        DOMAIN,
    )
    from custom_components.idm_heatpump.coordinator import IdmCoordinator

    # The calendar component registers HTTP views; a mock keeps it installable
    # in the bare test instance (no HTTP server is started here). Marking the
    # http dependency as loaded skips the real component setup, which would
    # demand the auth stack this bare instance does not boot.
    smoke_hass.http = MagicMock()
    smoke_hass.config.components.add("http")

    # Measured on the owner's Navigator 10 (read-only captures, 2026-12-26).
    hc_day = "000000000000111111111111111111111111111111110000"
    tree = IdmWebSettingsTree(
        pages=(
            IdmWebSettingPage(
                "6742", "N2_HEATING_CIRCUIT_A", (IdmWebSettingItem("6952", "N2_HC_A_PROGRAM", "hparam", 6),)
            ),
            IdmWebSettingPage("10424", "N2_SMART_GRID", (IdmWebSettingItem("10431", "N2_EVU_PROGRAM", "hparam", 3),)),
        )
    )
    params = {
        "6952": IdmWebSettingParameter(
            setting_id="6952",
            name="N2_HC_A_PROGRAM",
            param="HKA06",
            type="ttw",
            value=",".join([hc_day] * 7),
        ),
        "10431": IdmWebSettingParameter(
            setting_id="10431",
            name="N2_EVU_PROGRAM",
            param="EV002",
            type="tt1",
            value="0" * 48,
        ),
    }
    # The entry's web path needs a PIN; the host points at a closed local port
    # so the setup supplement read fails fast, offline.
    entry = ConfigEntry(
        version=1,
        minor_version=3,
        domain=DOMAIN,
        entry_id="idm_time_program_entry",
        title="IDM Time Programs",
        data={
            "host": "192.0.2.1",
            "port": 502,
            "slave_id": 1,
            "name": "IDM Time Programs",
            "web_pin": "0000",
            "web_host": "127.0.0.1",
        },
        source=SOURCE_USER,
        unique_id=None,
        options={CONF_WEB_TIME_PROGRAMS: True, CONF_WEB_TIME_PROGRAM_CALENDARS: True},
        discovery_keys={},
        subentries_data={},
    )
    await smoke_hass.config_entries.async_add(entry)
    await smoke_hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED

    coordinator = entry.runtime_data.coordinator
    assert isinstance(coordinator, IdmCoordinator)
    # Nothing has been read at setup: no calendar, no level sensor yet.
    registry = er.async_get(smoke_hass)

    def registered_keys() -> set[str]:
        return {
            entity.unique_id.removeprefix(entry.entry_id + "_")
            for entity in er.async_entries_for_config_entry(registry, entry.entry_id)
        }

    assert "web_time_program_calendar_hc_a" not in registered_keys()
    assert "web_time_program_level_hc_a" not in registered_keys()

    # The real observer now reads the measured answers through the real
    # coordinator; only its two accessors are answered.
    with (
        patch.object(IdmCoordinator, "async_web_settings_tree", AsyncMock(return_value=tree)),
        patch.object(
            IdmCoordinator, "async_web_setting_parameter", AsyncMock(side_effect=lambda setting_id: params[setting_id])
        ),
    ):
        observer = entry.runtime_data.time_program_observer
        assert observer is not None
        assert await observer.async_refresh() is True
    await smoke_hass.async_block_till_done()

    keys = registered_keys()
    assert "web_time_program_calendar_hc_a" in keys
    assert "web_time_program_calendar_grid_lock" in keys
    assert "web_time_program_level_hc_a" in keys
    assert "web_time_program_level_grid_lock" in keys
    # Setup forwarded the calendar platform once; nothing was forwarded again
    # for this test — the entities came from the observer's factories alone.
    forwarded = entry.runtime_data.loaded_platforms
    assert Platform.CALENDAR in forwarded

    calendar_entity_id = next(
        entity.entity_id
        for entity in er.async_entries_for_config_entry(registry, entry.entry_id)
        if entity.unique_id.endswith("web_time_program_calendar_hc_a")
    )
    level_entity_id = next(
        entity.entity_id
        for entity in er.async_entries_for_config_entry(registry, entry.entry_id)
        if entity.unique_id.endswith("web_time_program_level_hc_a")
    )

    level_state = smoke_hass.states.get(level_entity_id)
    assert level_state is not None
    assert level_state.state in {"reduced", "normal", "comfort", "other"}

    response = await smoke_hass.services.async_call(
        "calendar",
        SERVICE_GET_EVENTS,
        {
            "entity_id": calendar_entity_id,
            "start_date_time": dt_util.now(),
            "end_date_time": dt_util.now() + timedelta(days=1),
        },
        blocking=True,
        return_response=True,
    )
    events = next(iter(response.values()))["events"]
    assert events, "the calendar served no events"
    heating_blocks = [event for event in events if event.get("description", "").startswith("N2_HC_A_PROGRAM")]
    assert heating_blocks, f"no heating-circuit block in {events!r}"
    normal = next(event for event in heating_blocks if event["summary"] == "Normal")
    assert "T06:00:00" in normal["start"]
    assert "T22:00:00" in normal["end"]

    assert await smoke_hass.config_entries.async_unload(entry.entry_id)
    await smoke_hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED
    pending = [task for task in asyncio.all_tasks() if task is not asyncio.current_task()]
    assert not pending, f"leaked tasks after unload: {[task.get_coro() for task in pending]}"


async def test_real_free_text_reconfigure_and_write_protection(smoke_hass, patched_client, smoke_entry):
    """Submit actual form IDs through HA, including the direct write protection option."""
    from homeassistant.config_entries import SOURCE_RECONFIGURE

    from custom_components.idm_heatpump.const import CONF_PLANT_MODEL, CONF_WRITE_PROTECTION, DOMAIN

    entries = smoke_hass.config_entries
    await entries.async_add(smoke_entry)
    await smoke_hass.async_block_till_done()
    flow = await entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_RECONFIGURE, "entry_id": smoke_entry.entry_id}
    )
    fid = flow["flow_id"]
    family = await entries.flow.async_configure(fid, {"next_step_id": "plant_model_family"})
    assert family["step_id"] == "plant_model_family"
    other = await entries.flow.async_configure(fid, {"plant_model_family": "other"})
    assert other["step_id"] == "plant_model_other"
    result = await entries.flow.async_configure(fid, {"plant_model_other": "Custom 9"})
    assert result["type"] == FlowResultType.ABORT
    await smoke_hass.async_block_till_done()
    assert smoke_entry.options[CONF_PLANT_MODEL] == "Custom 9"
    options = await entries.options.async_init(smoke_entry.entry_id)
    fid = options["flow_id"]
    lock = await entries.options.async_configure(fid, {"next_step_id": "plant"})
    assert lock["step_id"] == "plant"
    result = await entries.options.async_configure(fid, lock["data_schema"]({CONF_WRITE_PROTECTION: True}))
    assert result["type"] == FlowResultType.CREATE_ENTRY
    await smoke_hass.async_block_till_done()
    assert smoke_entry.options[CONF_PLANT_MODEL] == "Custom 9"
    assert smoke_entry.runtime_data.coordinator.write_protection is True


async def test_real_bridge_forms_keep_existing_grants(smoke_hass, patched_client, smoke_entry, frontend):
    """Edit only diagnostics or watts; every other field goes back as the frontend sends it."""
    from secrets import token_urlsafe

    from custom_components.idm_heatpump.bridge_api import bridge_key_hash, bridge_target

    entries = smoke_hass.config_entries
    await entries.async_add(smoke_entry)
    await smoke_hass.async_block_till_done()
    grants = {
        "bridge_key_hash": bridge_key_hash(token_urlsafe(32)),
        "bridge_control_hash": bridge_key_hash(token_urlsafe(32)),
        "bridge_control_target": bridge_target(smoke_entry),
        "bridge_control_ip": "192.0.2.8",
        "bridge_limit_w": 4200,
        "bridge_forecast": {"weather": "weather.example"},
    }
    entries.async_update_entry(smoke_entry, options={**smoke_entry.options, **grants})
    await smoke_hass.async_block_till_done()
    for step, change in (("bridge_api", {"diagnostics": True}), ("bridge_control", {"limit_w": 4000})):
        options = await entries.options.async_init(smoke_entry.entry_id)
        fid = options["flow_id"]
        await entries.options.async_configure(fid, {"next_step_id": "interfaces"})
        form = await entries.options.async_configure(fid, {"next_step_id": step})
        submitted = form["data_schema"](frontend(form["data_schema"], change))
        assert submitted["enable"] is True and submitted["replace_key"] is False
        result = await entries.options.async_configure(fid, submitted)
        assert result["type"] == FlowResultType.CREATE_ENTRY
        await smoke_hass.async_block_till_done()
    for key in ("bridge_key_hash", "bridge_control_hash", "bridge_forecast"):
        assert smoke_entry.options[key] == grants[key]
    assert smoke_entry.options["bridge_diagnostics"] is True
    assert smoke_entry.options["bridge_limit_w"] == 4000


async def test_real_bridge_form_drops_a_forecast_source_the_picker_dropped(
    smoke_hass, patched_client, smoke_entry, frontend
):
    """A forecast source the user cleared is omitted by the frontend and removed (#489)."""
    from custom_components.idm_heatpump.bridge_api import bridge_key_hash, bridge_target

    entries = smoke_hass.config_entries
    await entries.async_add(smoke_entry)
    await smoke_hass.async_block_till_done()
    entries.async_update_entry(
        smoke_entry,
        options={
            **smoke_entry.options,
            "bridge_key_hash": bridge_key_hash("0123456789abcdef0123456789abcdef"),
            "bridge_control_hash": bridge_key_hash("0123456789abcdef0123456789abcdef"),
            "bridge_control_target": bridge_target(smoke_entry),
            "bridge_forecast": {"weather": "weather.example"},
        },
    )
    await smoke_hass.async_block_till_done()
    menu = await entries.options.async_init(smoke_entry.entry_id)
    fid = menu["flow_id"]
    await entries.options.async_configure(fid, {"next_step_id": "interfaces"})
    form = await entries.options.async_configure(fid, {"next_step_id": "bridge_api"})
    change = {"diagnostics": True, "weather": frontend.CLEARED}
    # The real schema accepts the form without the cleared picker: nothing
    # validates an empty entity ID, and nothing fills the stored one back in.
    submitted = form["data_schema"](frontend(form["data_schema"], change))
    assert "weather" not in submitted
    result = await entries.options.async_configure(fid, submitted)
    assert result["type"] == FlowResultType.CREATE_ENTRY, result.get("errors")
    await smoke_hass.async_block_till_done()
    assert "bridge_forecast" not in smoke_entry.options
    assert smoke_entry.options["bridge_diagnostics"] is True


async def test_real_configuration_sections(smoke_hass, patched_client, smoke_entry, frontend):
    """Submit every expanded section through the actual HA flow manager."""
    from custom_components.idm_heatpump.config_flow_options import _AREAS

    entries = smoke_hass.config_entries
    await entries.async_add(smoke_entry)
    await smoke_hass.async_block_till_done()
    for area, groups in _AREAS.items():
        menu = await entries.options.async_init(smoke_entry.entry_id)
        fid = menu["flow_id"]
        form = await entries.options.async_configure(fid, {"next_step_id": area})
        # Every section is expanded and goes back, with the values the
        # frontend starts each field from where it starts one at all.
        inputs = {**{g: {} for g in groups if g}, **frontend(form["data_schema"])}
        if area == "plant":
            invalid = await entries.options.async_configure(
                fid, form["data_schema"]({**inputs, "heating_circuits": ["b"]})
            )
            assert invalid["errors"]["heating_circuits"] == "circuit_a_required"
        submitted = form["data_schema"](inputs)
        result = await entries.options.async_configure(fid, submitted)
        assert result["type"] == FlowResultType.CREATE_ENTRY, result.get("errors")
        await smoke_hass.async_block_till_done()


async def test_real_area_form_removes_the_sources_the_user_cleared(smoke_hass, patched_client, smoke_entry, frontend):
    """Clearing a picker removes that source and nothing else (#489, real schema)."""
    entries = smoke_hass.config_entries
    await entries.async_add(smoke_entry)
    await smoke_hass.async_block_till_done()
    entries.async_update_entry(
        smoke_entry,
        options={
            **smoke_entry.options,
            "heating_circuits": ["a", "c"],
            "room_temp_forwarding_entities": {"a": ["sensor.hall"], "c": ["sensor.room"]},
            "humidity_forwarding_entity": "sensor.hum",
            "storage_temp_forwarding_entities": {"dhw_top": "sensor.top", "dhw_bottom": "sensor.bottom"},
            "advisor_room_temp_entities": {"a": "sensor.living"},
        },
    )
    await smoke_hass.async_block_till_done()
    cleared = {
        "sensors": {
            "rooms": {"room_temp_forwarding_a": frontend.CLEARED},
            "sources": {
                "humidity_forwarding_entity": frontend.CLEARED,
                "storage_temp_forwarding_dhw_top": frontend.CLEARED,
            },
        },
        "advice": {"advisor_room_temp_a": frontend.CLEARED},
    }
    for area, change in cleared.items():
        menu = await entries.options.async_init(smoke_entry.entry_id)
        fid = menu["flow_id"]
        form = await entries.options.async_configure(fid, {"next_step_id": area})
        submitted = form["data_schema"](frontend(form["data_schema"], change))
        result = await entries.options.async_configure(fid, submitted)
        assert result["type"] == FlowResultType.CREATE_ENTRY, result.get("errors")
        await smoke_hass.async_block_till_done()
    options = smoke_entry.options
    assert options["room_temp_forwarding_entities"] == {"c": ["sensor.room"]}
    assert options["humidity_forwarding_entity"] == ""
    assert options["storage_temp_forwarding_entities"] == {"dhw_bottom": "sensor.bottom"}
    assert options["advisor_room_temp_entities"] == {}


async def test_climate_eco_target_and_deferred_mode(smoke_hass, patched_client, smoke_entry, fake_client) -> None:
    """Check actual HA state, service routing and unload during EEPROM protection (#890)."""
    values = {"hc_a_mode": 3, "hc_a_room_setpoint_heat_normal": 22.0, "hc_a_room_setpoint_heat_eco": 18.0}
    fake_client.read_batch.side_effect = lambda registers: {
        register.name: values.get(register.name, 20.0) for register in registers
    }
    await smoke_hass.config_entries.async_add(smoke_entry)
    await smoke_hass.async_block_till_done()
    registry = er.async_get(smoke_hass)
    entity_id = registry.async_get_entity_id("climate", smoke_entry.domain, f"{smoke_entry.entry_id}_climate_hc_a")
    state = smoke_hass.states.get(entity_id)
    assert state.attributes["temperature"] == 18
    assert state.attributes["min_temp"] == 10
    assert state.attributes["max_temp"] == 25
    await smoke_hass.services.async_call(
        "climate", "set_temperature", {"entity_id": entity_id, "temperature": 18.5}, blocking=True
    )
    assert fake_client.write_register.await_args.args[0].name == "hc_a_room_setpoint_heat_eco"
    fake_client.simulate_write.side_effect = RuntimeError(
        "EEPROM-sensitive register 'hc_a_mode' was written too recently (try again in 52.3s)"
    )
    await smoke_hass.services.async_call(
        "climate", "set_preset_mode", {"entity_id": entity_id, "preset_mode": "none"}, blocking=True
    )
    assert smoke_hass.states.get(entity_id).attributes["temperature"] == 22
    assert smoke_entry.runtime_data.coordinator.data["hc_a_mode"] == 3
    sensor_id = registry.async_get_entity_id(
        "binary_sensor", smoke_entry.domain, f"{smoke_entry.entry_id}_write_protection_active"
    )
    status = smoke_hass.states.get(sensor_id)
    assert status.attributes["pending_write_count"] == 1
    assert status.attributes["pending_writes"]["hc_a_mode"]["value"] == 2
    assert await smoke_hass.config_entries.async_unload(smoke_entry.entry_id)
    await smoke_hass.async_block_till_done()
    assert not [task for task in asyncio.all_tasks() if task is not asyncio.current_task()]


@pytest.mark.parametrize("fail", [False, True])
async def test_climate_retry_readback(smoke_hass, patched_client, smoke_entry, fake_client, fail) -> None:
    """The card follows the controller after a deferred service call succeeds or fails."""
    values = {"hc_c_mode": 2, "hc_c_room_setpoint_heat_normal": 22.0, "hc_c_room_setpoint_heat_eco": 18.0}
    fake_client.detect_model.return_value.active_heating_circuits = ["c"]
    fake_client.read_batch.side_effect = lambda registers: {
        register.name: values.get(register.name, 20.0) for register in registers
    }
    await smoke_hass.config_entries.async_add(smoke_entry)
    await smoke_hass.async_block_till_done()
    registry = er.async_get(smoke_hass)
    entity_id = registry.async_get_entity_id("climate", smoke_entry.domain, f"{smoke_entry.entry_id}_climate_hc_c")
    assert smoke_hass.states.get(entity_id).attributes["temperature"] == 22
    fake_client.simulate_write.side_effect = [
        RuntimeError("EEPROM-sensitive register 'hc_c_mode' was written too recently (try again in 0.1s)"),
        None,
    ]
    completed = asyncio.Event()

    async def write(register, value, **kwargs):
        completed.set()
        if fail:
            raise ConnectionError("controller unavailable")
        values[register.name] = value

    fake_client.write_register.side_effect = write
    fake_client.read_register.side_effect = lambda reg: values[reg.name]
    await smoke_hass.services.async_call(
        "climate", "set_preset_mode", {"entity_id": entity_id, "preset_mode": "eco"}, blocking=True
    )
    assert smoke_hass.states.get(entity_id).attributes["temperature"] == 18
    fake_client.write_register.assert_not_awaited()
    await asyncio.wait_for(completed.wait(), timeout=5)
    await smoke_hass.async_block_till_done()
    fake_client.write_register.assert_awaited_once()
    assert values["hc_c_mode"] == (2 if fail else 3)
    assert smoke_hass.states.get(entity_id).attributes["temperature"] == (22 if fail else 18)
    assert await smoke_hass.config_entries.async_unload(smoke_entry.entry_id)


async def test_manual_setpoint_shared_across_number_and_climate(smoke_hass, patched_client, smoke_entry, fake_client):
    """Two cards share one intention and respect a controller change between polls."""
    values = {"hc_a_mode": 2, "hc_a_room_setpoint_heat_normal": 22.0}
    fake_client.read_batch.side_effect = lambda regs: {r.name: values.get(r.name, 20.0) for r in regs}
    fake_client.read_register.side_effect = lambda reg: values[reg.name]
    await smoke_hass.config_entries.async_add(smoke_entry)
    await smoke_hass.async_block_till_done()
    registry = er.async_get(smoke_hass)
    climate = registry.async_get_entity_id("climate", smoke_entry.domain, f"{smoke_entry.entry_id}_climate_hc_a")
    number = next(
        e.entity_id
        for e in er.async_entries_for_config_entry(registry, smoke_entry.entry_id)
        if e.entity_id.startswith("number.") and e.unique_id.endswith("_hc_a_room_setpoint_heat_normal")
    )
    guard = ValueError("EEPROM-sensitive register was written too recently (try again in 0.3s)")
    fake_client.simulate_write.side_effect = [guard, guard, None]
    await smoke_hass.services.async_call(
        "climate", "set_temperature", {"entity_id": climate, "temperature": 21}, blocking=True
    )
    assert float(smoke_hass.states.get(number).state) == 21
    await smoke_hass.services.async_call("number", "set_value", {"entity_id": number, "value": 20}, blocking=True)
    assert smoke_hass.states.get(climate).attributes["temperature"] == 20
    coordinator = smoke_entry.runtime_data.coordinator
    assert len(coordinator.manual_writes.pending) == 1
    values["hc_a_room_setpoint_heat_normal"] = 23
    await asyncio.wait_for(next(iter(coordinator.manual_writes.pending.values())).task, timeout=5)
    await smoke_hass.async_block_till_done()
    fake_client.write_register.assert_not_awaited()
    assert not coordinator.manual_writes.pending
    assert smoke_hass.states.get(climate).attributes["temperature"] == 23
    assert await smoke_hass.config_entries.async_unload(smoke_entry.entry_id)


async def test_real_options_preserve_write_guards_and_sources(
    smoke_hass, patched_client, smoke_entry, fake_client, frontend
):
    """Round-trip non-default controls through HA, options persistence and reload."""
    from custom_components.idm_heatpump.config_flow_options import _AREAS

    entries = smoke_hass.config_entries
    await entries.async_add(smoke_entry)
    await smoke_hass.async_block_till_done()
    entries.async_update_entry(
        smoke_entry,
        options={
            "write_protection": True,
            "write_cooldown": 0,
            "eeprom_write_interval": 125,
            "heating_circuits": ["a", "c"],
            "room_temp_forwarding_entities": {"c": ["sensor.room"]},
            "room_temp_forwarding_offsets": {"c": 1.5},
            "advisor_room_temp_entities": {"a": "sensor.living"},
            "ai_advisor": False,
            "ai_openai_key": "fixture",
            "ai_zai_key": "retained",
            "zone_count": 2,
            "zone_rooms": {"0": 2, "1": 3},
        },
    )
    await smoke_hass.async_block_till_done()
    for area in _AREAS:
        menu = await entries.options.async_init(smoke_entry.entry_id)
        fid = menu["flow_id"]
        form = await entries.options.async_configure(fid, {"next_step_id": area})
        # Every area goes back as the frontend sends an untouched form: each
        # field with its suggested or default value, sources included.
        inputs = frontend(form["data_schema"])
        if area == "advice":
            inputs["provider"] = {**inputs["provider"], "ai_openai_key": "-"}
        result = await entries.options.async_configure(fid, form["data_schema"](inputs))
        assert result["type"] == FlowResultType.CREATE_ENTRY, result.get("errors")
        await smoke_hass.async_block_till_done()
        options = smoke_entry.options
        assert options["write_protection"] is True
        assert options["write_cooldown"] == 0 and options["eeprom_write_interval"] == 125
        assert options["room_temp_forwarding_entities"] == {"c": ["sensor.room"]}
        assert options["room_temp_forwarding_offsets"] == {"c": 1.5}
        assert options["advisor_room_temp_entities"] == {"a": "sensor.living"}
        assert options["ai_zai_key"] == "retained"
        assert {int(k): v for k, v in options["zone_rooms"].items()} == {0: 2, 1: 3}
    assert smoke_entry.options["ai_openai_key"] == ""
    await entries.async_reload(smoke_entry.entry_id)
    await smoke_hass.async_block_till_done()
    coordinator = smoke_entry.runtime_data.coordinator
    assert coordinator.write_protection and coordinator.poll_statistics.write_cooldown_seconds == 0
    assert fake_client.eeprom_write_interval == 125
    fake_client.write_register.assert_not_awaited()
    assert await entries.async_unload(smoke_entry.entry_id)


@pytest.mark.parametrize("fail", [False, True])
async def test_climate_temperature_rejected_during_deferred_profile_change(
    smoke_hass, patched_client, smoke_entry, fake_client, fail
):
    """The actual HA service must never write an inactive provisional profile."""
    from homeassistant.exceptions import HomeAssistantError

    values = {"hc_c_mode": 2, "hc_c_room_setpoint_heat_normal": 22.0, "hc_c_room_setpoint_heat_eco": 18.0}
    fake_client.detect_model.return_value.active_heating_circuits = ["c"]
    fake_client.read_batch.side_effect = lambda regs: {r.name: values.get(r.name, 20.0) for r in regs}
    fake_client.read_register.side_effect = lambda reg: values[reg.name]
    # Disable only the independent per-address cooldown in this fixture;
    # the simulated EEPROM preflight below still blocks the mode write.
    await smoke_hass.config_entries.async_add(smoke_entry)
    await smoke_hass.async_block_till_done()
    smoke_hass.config_entries.async_update_entry(smoke_entry, options={"write_cooldown": 0})
    await smoke_hass.async_block_till_done()
    registry = er.async_get(smoke_hass)
    entity_id = registry.async_get_entity_id("climate", smoke_entry.domain, f"{smoke_entry.entry_id}_climate_hc_c")

    def state():
        return smoke_hass.states.get(entity_id)

    assert state().attributes["temperature"] == 22
    writes = []
    first_mode = True

    def simulate(reg, value, **kwargs):
        nonlocal first_mode
        if reg.name == "hc_c_mode" and first_mode:
            first_mode = False
            raise RuntimeError("EEPROM-sensitive register 'hc_c_mode' was written too recently (try again in 1.0s)")

    async def write(reg, value, **kwargs):
        writes.append((reg.name, value))
        if reg.name == "hc_c_mode" and fail:
            raise ConnectionError("simulated mode transmission failed")
        values[reg.name] = value

    fake_client.simulate_write.side_effect = simulate
    fake_client.write_register.side_effect = write
    await smoke_hass.services.async_call(
        "climate", "set_preset_mode", {"entity_id": entity_id, "preset_mode": "eco"}, blocking=True
    )
    coordinator = smoke_entry.runtime_data.coordinator
    task = next(iter(coordinator.manual_writes.pending.values())).task
    assert state().attributes["temperature"] == 18
    assert state().attributes["min_temp"] == 10
    assert state().attributes["max_temp"] == 25
    assert values["hc_c_mode"] == 2
    with pytest.raises(HomeAssistantError) as error:
        await smoke_hass.services.async_call(
            "climate", "set_temperature", {"entity_id": entity_id, "temperature": 19}, blocking=True
        )
    assert error.value.translation_key == "climate_profile_changed"
    assert not writes
    assert values["hc_c_room_setpoint_heat_eco"] == 18
    assert values["hc_c_room_setpoint_heat_normal"] == 22
    assert len(coordinator.manual_writes.pending) == 1

    # A user intentionally editing the Eco number entity is not targeting the
    # active climate profile. It must remain independent of the mode selection.
    number = next(
        e.entity_id
        for e in er.async_entries_for_config_entry(registry, smoke_entry.entry_id)
        if e.entity_id.startswith("number.") and e.unique_id.endswith("_hc_c_room_setpoint_heat_eco")
    )
    await smoke_hass.services.async_call("number", "set_value", {"entity_id": number, "value": 20}, blocking=True)
    assert writes == [("hc_c_room_setpoint_heat_eco", 20)]
    await asyncio.wait_for(task, timeout=5)
    await smoke_hass.async_block_till_done()
    assert writes == [("hc_c_room_setpoint_heat_eco", 20), ("hc_c_mode", 3)]
    assert values["hc_c_mode"] == (2 if fail else 3)
    assert state().attributes["temperature"] == (22 if fail else 20)
    # Once the transition has completed (or failed), the climate service
    # uses the correct range and register in either profile.
    expected = "hc_c_room_setpoint_heat_normal" if fail else "hc_c_room_setpoint_heat_eco"
    temperature = 26 if fail else 12
    await smoke_hass.services.async_call(
        "climate", "set_temperature", {"entity_id": entity_id, "temperature": temperature}, blocking=True
    )
    assert writes[-1] == (expected, temperature)
    assert values["hc_c_room_setpoint_heat_normal"] == (26 if fail else 22)
    assert values["hc_c_room_setpoint_heat_eco"] == (20 if fail else 12)
    assert state().attributes["temperature"] == temperature
    assert await smoke_hass.config_entries.async_unload(smoke_entry.entry_id)


async def test_heating_circuit_preset_capability_follows_mode(smoke_hass, patched_client, smoke_entry, fake_client):
    """Actual HA state advertises only currently usable climate service features (#890)."""
    from homeassistant.components.climate import ClimateEntityFeature
    from homeassistant.exceptions import HomeAssistantError

    values = {
        "hc_c_mode": 2,
        "hc_c_room_setpoint_heat_normal": 22.0,
        "hc_c_room_setpoint_heat_eco": 18.0,
        "hc_c_room_setpoint_cool_normal": 24.0,
    }
    fake_client.detect_model.return_value.active_heating_circuits = ["c"]
    fake_client.read_batch.side_effect = lambda regs: {r.name: values.get(r.name, 20.0) for r in regs}
    await smoke_hass.config_entries.async_add(smoke_entry)
    await smoke_hass.async_block_till_done()
    registry = er.async_get(smoke_hass)
    entity_id = registry.async_get_entity_id("climate", smoke_entry.domain, f"{smoke_entry.entry_id}_climate_hc_c")
    coordinator = smoke_entry.runtime_data.coordinator

    async def write(reg, value, **kwargs):
        values[reg.name] = value

    fake_client.write_register.side_effect = write

    def state():
        return smoke_hass.states.get(entity_id)

    presets = ClimateEntityFeature.PRESET_MODE
    assert state().attributes["supported_features"] & presets
    assert state().attributes["preset_modes"] == ["none", "eco"]
    for raw, hvac_mode, target in [(5, "cool", 24), (0, "off", 22), (1, "auto", 22), (2, "heat", 22)]:
        values["hc_c_mode"] = raw
        await coordinator.async_refresh()
        await smoke_hass.async_block_till_done()
        attrs = state().attributes
        assert state().state == hvac_mode
        assert attrs["temperature"] == target
        assert bool(attrs["supported_features"] & presets) == (hvac_mode == "heat")
        if hvac_mode != "heat":
            assert not attrs.get("preset_modes")
            assert not attrs.get("preset_mode")
            with pytest.raises(HomeAssistantError):
                await smoke_hass.services.async_call(
                    "climate", "set_preset_mode", {"entity_id": entity_id, "preset_mode": "eco"}, blocking=True
                )
            fake_client.write_register.assert_not_awaited()
        else:
            assert attrs["preset_modes"] == ["none", "eco"]
    await smoke_hass.services.async_call(
        "climate", "set_preset_mode", {"entity_id": entity_id, "preset_mode": "eco"}, blocking=True
    )
    assert fake_client.write_register.await_args.args[0].name == "hc_c_mode"
    assert values["hc_c_mode"] == 3
    assert state().attributes["temperature"] == 18
    assert state().attributes["supported_features"] & presets
    assert await smoke_hass.config_entries.async_unload(smoke_entry.entry_id)


async def test_heating_circuit_cooling_capability_from_web_chooselist(
    smoke_hass, patched_client, smoke_entry, fake_client
):
    """The actual HA mode services honor each simulated Navigator circuit's choices."""
    from homeassistant.exceptions import HomeAssistantError
    from idm_heatpump import IdmWebHeatingCircuit, IdmWebHeatingCircuitChoice

    from custom_components.idm_heatpump.web_data import IdmWebSupplement

    values = {
        f"hc_{circuit}_{suffix}": value
        for circuit in ("a", "c")
        for suffix, value in (("mode", 2), ("room_setpoint_heat_normal", 22.0), ("room_setpoint_cool_normal", 24.0))
    }
    fake_client.detect_model.return_value.active_heating_circuits = ["a", "c"]
    fake_client.read_batch.side_effect = lambda regs: {r.name: values.get(r.name, 20.0) for r in regs}
    fake_client.read_register.side_effect = lambda reg: values[reg.name]
    await smoke_hass.config_entries.async_add(smoke_entry)
    await smoke_hass.async_block_till_done()
    registry = er.async_get(smoke_hass)
    coordinator = smoke_entry.runtime_data.coordinator

    def climate_id(circuit):
        return registry.async_get_entity_id(
            "climate", smoke_entry.domain, f"{smoke_entry.entry_id}_climate_hc_{circuit}"
        )

    def supplement(cool_c):
        return IdmWebSupplement(
            web_variant="nav10",
            heating_circuits=tuple(
                IdmWebHeatingCircuit(
                    hc_id=circuit,
                    mode_parameter_id=f"HK{circuit}01",
                    mode_value=2,
                    mode_options=tuple(IdmWebHeatingCircuitChoice(key=key) for key in range(6 if cooling else 5)),
                )
                for circuit, cooling in (("A", True), ("C", cool_c))
            ),
        )

    def assert_cooling(circuit, allowed):
        state = smoke_hass.states.get(climate_id(circuit))
        assert ("cool" in state.attributes["hvac_modes"]) is allowed

    # Modbus-only or missing Web details must not be interpreted as a known
    # negative capability. Positive cooling setpoints cannot prove permission.
    assert_cooling("c", True)
    coordinator._web_supplement = supplement(False)
    coordinator.async_update_listeners()
    await smoke_hass.async_block_till_done()
    assert_cooling("a", True)
    assert_cooling("c", False)

    with pytest.raises(HomeAssistantError):
        await smoke_hass.services.async_call(
            "climate", "set_hvac_mode", {"entity_id": climate_id("c"), "hvac_mode": "cool"}, blocking=True
        )
    fake_client.write_register.assert_not_awaited()

    selection = registry.async_get_entity_id("select", smoke_entry.domain, f"{smoke_entry.entry_id}_hc_c_mode")
    assert selection
    assert "manual_cooling" not in smoke_hass.states.get(selection).attributes["options"]
    with pytest.raises(HomeAssistantError):
        await smoke_hass.services.async_call(
            "select", "select_option", {"entity_id": selection, "option": "manual_cooling"}, blocking=True
        )
    fake_client.write_register.assert_not_awaited()

    # Controller capability changes are reflected on the next snapshot; the
    # existing central write guards are still used.
    coordinator._web_supplement = supplement(True)
    coordinator.async_update_listeners()
    await smoke_hass.async_block_till_done()
    assert_cooling("c", True)
    assert "manual_cooling" in smoke_hass.states.get(selection).attributes["options"]

    writes = []

    async def write(reg, value, **kwargs):
        writes.append((reg.name, value))
        values[reg.name] = value

    fake_client.write_register.side_effect = write

    # A true capability at submission is not enough for a pending operation.
    fake_client.simulate_write.side_effect = RuntimeError(
        "EEPROM-sensitive register 'hc_c_mode' was written too recently (try again in 0.1s)"
    )
    await smoke_hass.services.async_call(
        "climate", "set_hvac_mode", {"entity_id": climate_id("c"), "hvac_mode": "cool"}, blocking=True
    )
    pending = next(iter(coordinator.manual_writes.pending.values()))
    assert not writes
    coordinator._web_supplement = supplement(False)
    coordinator.async_update_listeners()
    fake_client.simulate_write.side_effect = None
    await asyncio.wait_for(pending.task, timeout=5)
    await smoke_hass.async_block_till_done()
    assert not writes
    assert not coordinator.manual_writes.pending
    assert_cooling("c", False)

    coordinator._web_supplement = supplement(True)
    coordinator.async_update_listeners()
    await smoke_hass.async_block_till_done()
    await smoke_hass.services.async_call(
        "climate", "set_hvac_mode", {"entity_id": climate_id("c"), "hvac_mode": "cool"}, blocking=True
    )
    assert writes == [("hc_c_mode", 5)]
    assert await smoke_hass.config_entries.async_unload(smoke_entry.entry_id)


async def test_nav20_mixed_mode_web_flowmeter_is_registered(smoke_hass, patched_client, smoke_entry, fake_client):
    """Issue #909: the actual Navigator 2.0 register map has no B2 flow register."""
    from unittest.mock import AsyncMock, patch

    from custom_components.idm_heatpump.web_data import IdmWebSensorValue, IdmWebSupplement

    entry = ConfigEntry(
        version=smoke_entry.version,
        minor_version=smoke_entry.minor_version,
        domain=smoke_entry.domain,
        entry_id=smoke_entry.entry_id,
        title=smoke_entry.title,
        data={**smoke_entry.data, "web_pin": "test-pin"},
        source=SOURCE_USER,
        unique_id=None,
        options={"web_extra_data": True},
        discovery_keys={},
        subentries_data={},
    )
    fake_client.detect_model.return_value.model_name = "Navigator 2.0"
    supplement = IdmWebSupplement(
        navigator_version="Navigator 2.0",
        web_variant="nav20",
        sensor_values={"flowmeter": IdmWebSensorValue("17.5 L/min", 17.5, "L/min")},
    )
    reader = AsyncMock(return_value=supplement)
    with (
        patch("custom_components.idm_heatpump.async_read_web_supplement", reader),
        patch("custom_components.idm_heatpump.coordinator.async_read_web_supplement", reader),
    ):
        await smoke_hass.config_entries.async_add(entry)
        await smoke_hass.async_block_till_done()
        assert entry.state is ConfigEntryState.LOADED
        assert "heat_sink_flow_rate" not in {r.name for r in entry.runtime_data.coordinator.active_registers}
        registry = er.async_get(smoke_hass)
        entity_id = registry.async_get_entity_id("sensor", entry.domain, f"{entry.entry_id}_web_flowmeter")
        assert entity_id is not None
        state = smoke_hass.states.get(entity_id)
        assert state is not None and float(state.state) == 17.5
        assert state.attributes["unit_of_measurement"].lower() == "l/min"
        assert await smoke_hass.config_entries.async_unload(entry.entry_id)
        fake_client.write_register.assert_not_awaited()
