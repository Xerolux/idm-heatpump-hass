"""Fleet report snapshots through actual HA Store and the local consent gate."""

import time
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from custom_components.idm_heatpump import fleet
from custom_components.idm_heatpump.ai_advisor import CONF_AI_LANGUAGE, AiAdvisor
from custom_components.idm_heatpump.const import (
    CONF_AI_ADVISOR,
    CONF_TELEMETRY,
    CONF_TELEMETRY_CONSENT_AT,
    CONF_TELEMETRY_MYIDM,
    CONF_TELEMETRY_POLICY,
)
from custom_components.idm_heatpump.telemetry import TELEMETRY_POLICY, Telemetry


@pytest.mark.parametrize("withdrawn", [False, True])
async def test_real_store_retains_dated_archive_without_live_comparison(smoke_hass, withdrawn):
    now = datetime.now(UTC)
    consent_at = (now - timedelta(days=3)).isoformat()
    entry = SimpleNamespace(
        entry_id="synthetic_fleet_archive",
        options={
            CONF_AI_ADVISOR: True,
            CONF_AI_LANGUAGE: "en",
            CONF_TELEMETRY: True,
            CONF_TELEMETRY_CONSENT_AT: consent_at,
            CONF_TELEMETRY_MYIDM: "test-plant",
            CONF_TELEMETRY_POLICY: TELEMETRY_POLICY,
            fleet.TOGGLE: True,
            fleet.STAMP: consent_at,
            fleet.NOTICE: fleet.POLICY,
        },
    )
    entry.runtime_data = SimpleNamespace()
    coord = SimpleNamespace(
        config_entry=entry,
        last_update_success=True,
        data={},
        myidm_id=None,
        energy_statistics=None,
        operation_analysis=None,
        poll_statistics=SimpleNamespace(consecutive_failures=0, last_success=now, total_polls=1, total_failures=0),
    )
    collector = Telemetry(smoke_hass, entry, coord, "0.48.0-b5")
    # Never start the collector, schedule a send, or contact the server. Seed
    # the exact local shape returned by the already validated receipt parser.
    collector._fleet_at = (now - timedelta(hours=1)).timestamp()
    collector._fleet_result = {"status": "ready", "own": {"band": 5, "cop": 320}, "medians": {"cop": 400}}
    entry.runtime_data.telemetry = collector
    assert collector.fleet_status()["status"] == "ready"
    advisor = AiAdvisor(smoke_hass, entry, coord)
    result = await advisor.async_generate()
    assert "Fleet comparison (archive, not live)" in result["report"]
    assert datetime.fromtimestamp(collector._fleet_at, UTC).strftime("%Y-%m-%d %H:%M UTC") in result["report"]
    assert "3.20" in result["report"] and "4.00" in result["report"]
    assert "fleet" not in result["facts"]
    await advisor.async_stop()

    if withdrawn:
        entry.options[fleet.TOGGLE] = False
    else:
        collector._fleet_at = time.time() - 49 * 3600
    assert collector.fleet_status()["status"] == ("off" if withdrawn else "waiting")
    restored = AiAdvisor(smoke_hass, entry, coord)
    await restored.async_load()
    assert restored.report == result["report"]
    assert restored.reports["daily"]["report"] == result["report"]
    assert restored.reports["daily"]["facts"] == result["facts"]
    regenerated = await restored.async_generate()
    assert "Fleet comparison" not in regenerated["report"]
    await restored.async_stop()
