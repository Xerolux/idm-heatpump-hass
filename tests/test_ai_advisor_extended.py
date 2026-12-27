"""Storage budget, persistence, scheduler and learning regression tests."""

from __future__ import annotations

import asyncio
import json
import time
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from custom_components.idm_heatpump import ai_advisor as ai
from custom_components.idm_heatpump.ai_advisor_entities import AI_METRICS, IdmAiMetricSensor, IdmAiReportButton
from custom_components.idm_heatpump.ai_learning import MAX_BUCKETS, LearningHistory
from custom_components.idm_heatpump.const import DOMAIN
from custom_components.idm_heatpump.device_hierarchy import (
    build_subdevice_info,
    expected_subdevices,
    resolve_device_scope,
)
from custom_components.idm_heatpump.services import _handle_export_ai_dashboard
from tests.test_ai_advisor import manager


def sample(at, electric=1.0, thermal=3.0, mode=1, outdoor=5.0):
    return {
        "at": at,
        "connected": True,
        "mode": mode,
        "outdoor_temp": outdoor,
        "total_electrical_kwh": electric,
        "total_thermal_kwh": thermal,
    }


def test_learning_separates_modes_weather_and_excludes_current_day():
    history = LearningHistory()
    now = 20000 * 86400 + 3600
    for day in reversed(range(4)):
        for interval in range(24):
            at = now - day * 86400 + interval * 300
            history.observe(sample(at, 1, 3), sample(at + 300, 2, 6))
    result = history.comparison(sample(now))
    assert result["days"] == 3 and result["hours"] == 6
    assert result["status"] == "ready" and result["baseline_cop"] == 3
    assert result["deviation_percent"] == 0
    assert history.comparison(sample(now, mode=4))["status"] == "collecting"
    assert history.comparison(sample(now, outdoor=15))["status"] == "collecting"
    assert history.comparison(sample(now, mode=None))["status"] == "collecting"
    history.prune(now + 366 * 86400)
    assert not history.buckets


def test_comparison_reports_dispersion_significance():
    history = LearningHistory()
    now = 20000 * 86400
    # Three prior DHW days with a perfectly stable COP of 3.0 over 6 h each.
    for day in (19999, 19998, 19997):
        history.buckets[f"{day}:1:1"] = [2.0, 6.0, 21600.0, 72, 3.0 * 21600.0, 9.0 * 21600.0]
    sample = {"at": float(now), "mode": 1, "outdoor_temp": 5.0, "connected": True}
    result = history.comparison(sample)
    assert result["status"] == "ready" and result["baseline_cop"] == 3.0
    assert result["baseline_std"] == 0.0
    assert "deviation_z" not in result  # today has no bucket yet

    # A 20 % COP drop on a zero-dispersion baseline is clearly significant.
    history.buckets["20000:1:1"] = [2.0, 4.8, 21600.0, 72, 2.4 * 21600.0, 5.76 * 21600.0]
    result = history.comparison(sample)
    assert result["current_cop"] == 2.4
    assert result["deviation_percent"] == -20.0
    assert result["deviation_z"] == -10.0  # (2.4 - 3.0) / (3.0 * 0.02)


@pytest.mark.parametrize(
    "changes",
    [
        {"mode": 4},
        {"mode": 0},
        {"outdoor_temp": float("nan")},
        {"connected": False},
        {"total_electrical_kwh": 0},
        {"total_thermal_kwh": 1},
        {"total_thermal_kwh": 100},
        {"at": 2000},
        {"outdoor_temp": 40},
        {"at": 0},
    ],
)
def test_learning_rejects_invalid_or_unmatched_intervals(changes):
    history = LearningHistory()
    history.observe(sample(0), sample(300, 2, 6) | changes)
    assert not history.buckets


def test_learning_load_validation_and_bound():
    obj = LearningHistory()
    obj.load(
        {"20000:1:1": [1, 3, 7200, 24], "bad": [1], "20000:4:1": [True, 1, 1, 1], "10000:1:1": [1, 2, 3, 4]},
        20000 * 86400,
    )
    assert list(obj.buckets) == ["20000:1:1"]
    obj.load(None, 20000 * 86400)
    assert len(obj.buckets) <= MAX_BUCKETS


async def test_four_reports_persist_and_invalid_rows_are_ignored():
    obj = manager()
    with patch.object(ai, "async_local_report", AsyncMock(return_value='["coverage"]')):
        for kind in ai.REPORT_TYPES:
            obj._last_request = -1e20
            await obj.async_generate(kind)
    await obj.async_stop()
    restored = manager()
    restored._store.data = obj._store.data
    await restored.async_load()
    assert set(restored.reports) == set(ai.REPORT_TYPES)
    assert restored.report == obj.report and restored.status == "ready"
    assert all(row["quality"]["model_highlights"] == ["coverage"] for row in restored.reports.values())
    assert restored.reports["daily"]["quality"]["partial_coverage"] is True
    restored._store.data = {"reports": {"daily": {"report": "bad", "generated_at": "invalid", "facts": {}}}}
    await restored.async_load()


def test_budget_trims_old_details_before_learning_and_reports():
    obj = manager()
    obj._options[ai.CONF_AI_STORAGE] = 5
    obj.records = [sample(i) | {"unused": "x" * 1000} for i in range(10000)]
    obj.learning.buckets = {"20000:1:1": [1, 3, 7200, 24]}
    obj.reports = {"daily": {"report": "latest"}}
    payload = obj.storage_payload()
    assert len(json.dumps(payload, ensure_ascii=True, indent=4).encode()) + 65536 <= 5 * 1024 * 1024
    assert obj.records[0]["at"] > 0 and obj.records[-1]["at"] == 9999
    assert obj.learning.buckets and obj.reports
    assert obj.storage_bytes <= obj.storage_limit
    obj._options[ai.CONF_AI_STORAGE] = 99999
    assert obj.storage_limit == 200 * 1024 * 1024
    obj._options[ai.CONF_AI_STORAGE] = -10
    assert obj.storage_limit == 5 * 1024 * 1024


async def test_observation_learns_only_after_opt_in_and_metrics_are_available():
    obj = manager()
    now = time.time()
    obj._coordinator.data["hp_operating_mode"] = 1
    obj.observe(now)
    obj._options[ai.CONF_AI_LEARNING] = True
    obj._coordinator.poll_statistics.last_success = datetime.fromtimestamp(now + 299, UTC)
    obj._coordinator.energy_statistics.total_electrical_kwh += 1
    obj._coordinator.energy_statistics.total_thermal_kwh += 3
    obj.observe(now + 300)
    assert obj.learning.buckets
    assert obj.build_facts("daily", now + 300)["learning"]["status"] == "collecting"
    for key in AI_METRICS:
        entity = IdmAiMetricSensor(obj._coordinator, obj, key)
        assert entity.available
        assert entity.native_value is not None
    obj._options[ai.CONF_AI_LEARNING] = False
    assert IdmAiMetricSensor(obj._coordinator, obj, "ai_learning_status").native_value == "disabled"


async def test_scheduler_manual_default_and_restart_safe_due_date():
    obj = manager()
    obj.start()
    assert obj._scheduler is None
    obj._options[ai.CONF_AI_INTERVAL] = 24
    obj.start()
    await asyncio.sleep(0)
    first = obj.next_run
    obj.start()
    assert first == obj.next_run and first > time.time()
    await obj.async_stop()
    restored = manager()
    restored._store.data = obj._store.data
    restored._options[ai.CONF_AI_INTERVAL] = 24
    await restored.async_load()
    restored.start()
    await asyncio.sleep(0)
    assert restored.next_run == first
    await restored.async_stop()


@pytest.mark.parametrize("error", [None, ai.AdvisorError("ai_unavailable"), OSError()])
async def test_scheduler_advances_before_attempt_without_retry_storm(error):
    obj = manager()
    obj.next_run = 1
    obj.async_generate = AsyncMock(side_effect=error)
    calls = 0

    async def tick(_seconds):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise asyncio.CancelledError

    with patch.object(ai.asyncio, "sleep", tick), pytest.raises(asyncio.CancelledError):
        await obj._schedule_loop(86400)
    obj.async_generate.assert_awaited_once_with("daily")
    assert obj.next_run > time.time()
    assert obj._store.data["next_run"] == obj.next_run


async def test_scheduler_survives_unexpected_failures():
    obj = manager()
    obj.next_run = 1
    generate = AsyncMock(side_effect=RuntimeError("unexpected"))
    obj.async_generate = generate
    sleeps = 0

    async def tick(_seconds):
        nonlocal sleeps
        sleeps += 1
        if sleeps == 2:
            raise asyncio.CancelledError

    with patch.object(ai.asyncio, "sleep", tick), pytest.raises(asyncio.CancelledError):
        await obj._schedule_loop(86400)
    generate.assert_awaited_once()
    assert sleeps == 2  # the loop reached its next cycle after the crash


async def test_async_stop_ignores_a_task_that_already_died():
    obj = manager()

    async def crash() -> None:
        raise ValueError("dead loop")

    dead = asyncio.create_task(crash())
    await asyncio.sleep(0)
    obj._scheduler = dead
    await obj.async_stop()  # a dead task must not break teardown
    assert obj._scheduler is None


def test_storage_payload_serializes_once_when_within_budget(monkeypatch):
    obj = manager()
    obj.records = [sample(i) for i in range(50)]
    real_dumps = ai.json.dumps
    dump_calls = []

    def counting_dumps(*args, **kwargs):
        dump_calls.append(1)
        return real_dumps(*args, **kwargs)

    monkeypatch.setattr(ai.json, "dumps", counting_dumps)
    payload = obj.storage_payload()
    assert len(payload["records"]) == 50
    assert sum(dump_calls) == 1
    assert obj.storage_bytes > 65536


def test_learning_enabled_property_mirrors_the_option():
    obj = manager()
    assert obj.learning_enabled is False
    obj._options[ai.CONF_AI_LEARNING] = True
    assert obj.learning_enabled is True


async def test_interval_restore_tolerates_numeric_types():
    obj = manager()
    obj._options[ai.CONF_AI_INTERVAL] = 24
    obj._store.data = {"interval_hours": 24.0, "next_run": 1789845354.238121}
    await obj.async_load()
    assert obj.next_run == 1789845354.238121
    # A different stored interval must not restore the deadline (fresh advisor,
    # as after a restart with a changed option).
    mismatched = manager()
    mismatched._options[ai.CONF_AI_INTERVAL] = 24
    mismatched._store.data = {"interval_hours": 12, "next_run": 1789845354.238121}
    await mismatched.async_load()
    assert mismatched.next_run is None


def test_cloud_budget_availability_follows_the_utc_day():
    obj = manager()
    yesterday = (datetime.now(UTC).date() - timedelta(days=1)).isoformat()
    today = datetime.now(UTC).date().isoformat()
    obj._cloud_budget_loaded = True
    obj.cloud_day = yesterday
    assert obj.cloud_budget_available_today is True
    obj.cloud_day = today
    obj.cloud_requests = 1
    assert obj.cloud_budget_available_today is True
    obj.cloud_requests = 2
    assert obj.cloud_budget_available_today is False
    obj.cloud_day = ""
    assert obj.cloud_budget_available_today is True
    obj._cloud_budget_loaded = False
    obj.cloud_day = yesterday
    assert obj.cloud_budget_available_today is False


@pytest.mark.parametrize(
    ("language", "needle"),
    [
        ("de", "Lernfortschritt im passenden Bereich: 2 Tage und 4,2 Stunden"),
        ("en", "in the matching bin: 2 days and 4.2 hours"),
    ],
)
def test_fact_report_shows_learning_progress_while_collecting(language, needle):
    facts = manager().build_facts("daily", time.time())
    facts["learning"] = {"status": "collecting", "days": 2, "hours": 4.2, "mode": 1}
    text = ai.fact_report(facts, language)
    assert needle in text
    facts["learning"] = {"status": "ready", "days": 5, "hours": 20.0, "mode": 1, "baseline_cop": 3.9}
    assert "Lernfortschritt" not in ai.fact_report(facts, "de")
    # While the plant idles there is no current operating point: the matching-bin
    # line must stay away even though the status is still "collecting".
    facts["learning"] = {"status": "collecting", "days": 0, "hours": 0.0, "mode": None}
    assert "Lernfortschritt im passenden Bereich" not in ai.fact_report(facts, "de")


def test_learning_summary_totals_across_modes_and_days():
    history = LearningHistory()
    now = 20000 * 86400 + 3600
    for day in range(1, 4):
        history.buckets[f"{20000 - day}:1:1"] = [1.0, 3.0, 3600.0, 12]
        history.buckets[f"{20000 - day}:4:2"] = [2.0, 6.0, 7200.0, 24]
    history.buckets[f"{20000}:1:1"] = [9.0, 9.0, 9999.0, 99]  # today never counts
    summary = history.summary(now)
    assert summary["total_days"] == 3 and summary["buckets"] == 6
    assert summary["ready_bins"] == 1  # DHW has 3 days and 6.0h; heating has only 3.0h
    assert summary["total_hours"] == 9.0  # 3x1h heating + 3x2h DHW
    assert summary["modes"] == ["dhw", "heating"]
    assert summary["oldest_learning_day_utc"] == datetime.fromtimestamp(19997 * 86400, UTC).date().isoformat()
    assert history.ready_bins(now) == [
        {"mode": "dhw", "outdoor_bin_c": 10, "days": 3, "hours": 6.0, "baseline_cop": 3.0}
    ]
    assert LearningHistory().summary(now) == {
        "total_days": 0,
        "buckets": 0,
        "ready_bins": 0,
        "total_hours": 0,
        "modes": [],
        "oldest_learning_day_utc": None,
    }


def test_fact_report_and_facts_carry_learning_totals():
    obj = manager()
    obj._options[ai.CONF_AI_LEARNING] = True
    obj.learning.buckets = {"20000:4:2": [2.0, 6.0, 7200.0, 24]}
    facts = obj.build_facts("daily", 20001 * 86400 + 3600)
    assert facts["learning_totals"]["total_days"] == 1
    assert facts["learning_totals"]["modes"] == ["dhw"]
    text = ai.fact_report(facts, "de")
    assert "Gelernte Grundlagen gesamt: 1 Tag und 2,0 Stunden" in text
    assert f"ältester Lerntag: {datetime.fromtimestamp(20000 * 86400, UTC).date().isoformat()}" in text
    obj._options[ai.CONF_AI_LEARNING] = False
    assert obj.build_facts("daily", 20001 * 86400 + 3600)["learning_totals"] == {"status": "disabled"}
    assert "Gelernte Grundlagen gesamt" not in ai.fact_report(obj.build_facts("daily", 20001 * 86400 + 3600), "de")


def test_cloud_facts_project_learning_totals():
    from custom_components.idm_heatpump.ai_cloud import cloud_facts

    facts = manager().build_facts("daily", time.time())
    facts["learning_totals"] = {"total_days": 2, "buckets": 5, "ready_bins": 1, "total_hours": 7.5, "modes": ["dhw"]}
    projected = cloud_facts(facts)
    assert projected["learning_totals"] == {"total_days": 2, "buckets": 5, "ready_bins": 1, "total_hours": 7.5}


def test_extended_highlights_and_json_code_fence_guard():
    facts = manager().build_facts("efficiency", time.time())
    facts["learning"] = {
        "status": "ready",
        "baseline_cop": 4.0,
        "baseline_std": 0.2,
        "current_cop": 3.4,
        "deviation_percent": -15.0,
        "deviation_z": -3.0,
        "deviation_significance": "significant",
    }
    facts["comparison"] = {
        "status": "observed_comparison",
        "electrical_kwh_observed_change_percent": -5.2,
        "thermal_kwh_observed_change_percent": 2.1,
        "cop_observed_change_percent": 7.7,
    }
    facts["period"]["compressor_starts_observed"] = 12
    facts["period"]["dhw_share_observed_percent"] = 18.5

    fenced = '```json\n["learning", "comparison", "operation"]\n```'
    report, quality = ai.guard_report(fenced, facts, "de")
    assert quality["model_highlights"] == ["learning", "comparison", "operation"]
    assert quality["fallback_reason"] is None
    assert "Lernvergleich: aktueller COP 3,40 vs. Basis 4,00 (-15,0 %)" in report
    assert "Vergleich zum vorherigen Fenster: Strom -5,2 %, Wärme +2,1 %, COP +7,7 %" in report
    assert "Betriebskennzahlen: Verdichterstarts 12, Warmwasseranteil 18,5 %" in report
    assert "Statistische Einordnung der COP-Abweichung: deutliche statistische Abweichung" in report

    # Surrounding prose around a code fence must still be rejected.
    rejected_report, rejected_quality = ai.guard_report(f"Here you go:\n{fenced}", facts, "de")
    assert rejected_quality["model_highlights"] == []
    assert rejected_quality["fallback_reason"] == "invalid_highlights"
    assert "ohne KI-Deutung" in rejected_report

    # New highlights are rejected when the backing facts are unavailable.
    empty_facts = manager().build_facts("daily", time.time())
    for topic in ("learning", "comparison", "operation", "optimization"):
        _, q = ai.guard_report(json.dumps([topic]), empty_facts, "en")
        assert q["model_highlights"] == []
        assert q["fallback_reason"] == "invalid_highlights"

    # Optimization highlight renders observed review metrics when available.
    facts["optimization_review"] = {
        "status": "improved",
        "cop_change_percent": 6.4,
        "comfort_change_k": -0.15,
        "matched_heating_hours": 14.5,
    }
    opt_report, opt_quality = ai.guard_report('["optimization"]', facts, "de")
    assert opt_quality["model_highlights"] == ["optimization"]
    assert "Optimierungsrückblick: COP +6,4 %, Komfort -0,15 K, 14,5 h" in opt_report


def test_health_report_prioritizes_measurement_checks_and_flagged_items():
    facts = manager().build_facts("health", time.time())
    facts["health_checks_current"] = {
        "health_communication": False,
        "health_low_cop": True,
        "health_long_defrost": None,
    }
    report = ai.fact_report(facts, "de")
    assert "#### Messprüfungen" in report
    assert "#### Datengrundlage" in report
    assert report.index("#### Messprüfungen") < report.index("#### Datengrundlage")
    assert report.index("Niedriger COP: auffällig") < report.index("Kommunikation: kein Hinweis")


def test_learning_metric_exposes_dispersion_and_ready_bins():
    obj = manager()
    obj._options[ai.CONF_AI_LEARNING] = True
    obj._coordinator.data["hp_operating_mode"] = 1
    obj._coordinator.data["outdoor_temp"] = 7.0
    day = int(time.time() // 86400)
    # 3 prior days with 2h each and COP moments (cop=4.0, 4.2, 3.8)
    for offset, cop in ((1, 4.0), (2, 4.2), (3, 3.8)):
        obj.learning.buckets[f"{day - offset}:1:1"] = [2.0, 2.0 * cop, 7200.0, 24, cop * 7200.0, cop * cop * 7200.0]
    # Today: 1h at COP 3.0 -> clear negative z-score
    obj.learning.buckets[f"{day}:1:1"] = [1.0, 3.0, 3600.0, 12, 3.0 * 3600.0, 9.0 * 3600.0]
    sensor = IdmAiMetricSensor(obj._coordinator, obj, "ai_learning_status")
    attrs = sensor.extra_state_attributes
    assert attrs["status"] == "ready"
    assert attrs["baseline_std"] is not None
    assert attrs["deviation_z"] is not None and attrs["deviation_z"] < -2.5
    assert attrs["deviation_significance"] == "significant"
    assert attrs["ready_bins"] == 1
    assert len(attrs["ready_bin_list"]) == 1
    assert attrs["ready_bin_list"][0]["mode"] == "heating"


def test_learning_metric_exposes_progress_attributes():
    obj = manager()
    obj._options[ai.CONF_AI_LEARNING] = True
    obj._coordinator.data["hp_operating_mode"] = 1
    day = int(time.time() // 86400)
    obj.learning.buckets = {f"{day - 1}:1:1": [1.0, 3.0, 7200.0, 24]}
    sensor = IdmAiMetricSensor(obj._coordinator, obj, "ai_learning_status")
    attributes = sensor.extra_state_attributes
    assert attributes["enabled"] is True and attributes["status"] == "collecting"
    assert attributes["days"] == 1 and attributes["hours"] == 2.0
    assert attributes["required_days"] == 3 and attributes["required_hours"] == 6.0
    # Totals are mode-independent: they are present even without a current mode.
    attributes.pop("mode", None)
    obj._coordinator.data["hp_operating_mode"] = 0
    standby = sensor.extra_state_attributes
    assert standby["mode"] is None and standby["days"] == 0
    assert standby["total_days"] == 1 and standby["total_hours"] == 2.0
    assert standby["modes"] == ["heating"]
    assert standby["oldest_learning_day_utc"] is not None
    obj._options[ai.CONF_AI_LEARNING] = False
    assert sensor.extra_state_attributes == {"enabled": False}


def test_plain_metric_sensors_carry_no_state_attributes():
    """Only the learning metric has attributes; the numbers stay history-clean."""
    obj = manager()
    obj._options[ai.CONF_AI_LEARNING] = True
    obj._coordinator.data["hp_operating_mode"] = 1
    for key in ("ai_storage_used", "ai_coverage", "ai_observed_cop"):
        sensor = IdmAiMetricSensor(obj._coordinator, obj, key)
        assert sensor.extra_state_attributes == {}


def test_report_sensor_next_run_utc_attribute():
    from custom_components.idm_heatpump.ai_advisor_entities import IdmAiReportSensor

    obj = manager()
    sensor = IdmAiReportSensor(obj._coordinator, obj)
    assert sensor.extra_state_attributes["next_run_utc"] is None
    obj.next_run = 1789845354.238121
    assert sensor.extra_state_attributes["next_run_utc"] == "2026-09-19T19:15:54.238121+00:00"
    assert sensor.extra_state_attributes["cloud_budget_available_today"] is False


async def test_notification_follows_report_language_with_readable_names():
    obj = manager()
    obj._hass.services = SimpleNamespace(async_call=AsyncMock())
    obj._options[ai.CONF_AI_NOTIFICATIONS] = True
    facts = {"health_checks_current": {"health_low_cop": True, "health_communication": True}}
    await obj._notify(facts)
    german = obj._hass.services.async_call.call_args_list[0].args[2]
    assert "experimenteller" in german["title"]
    assert "Niedriger COP" in german["message"] and "Kommunikation" in german["message"]
    assert "health_low_cop" not in german["message"]
    obj._notification_signature, obj._notification_at = "", 0
    obj._options[ai.CONF_AI_LANGUAGE] = "en"
    await obj._notify(facts)
    english = obj._hass.services.async_call.call_args_list[1].args[2]
    assert english["title"] == "iDM: experimental adviser"
    assert "Low COP" in english["message"] and "Communication" in english["message"]


async def test_notification_opt_in_deduplication_recovery_and_failures():
    obj = manager()
    obj._hass.services = SimpleNamespace(async_call=AsyncMock())
    facts = {"health_checks_current": {"health_test": True}}
    await obj._notify(facts)
    obj._hass.services.async_call.assert_not_called()
    obj._options[ai.CONF_AI_NOTIFICATIONS] = True
    await obj._notify(facts)
    await obj._notify(facts)
    obj._hass.services.async_call.assert_awaited_once()
    await obj._notify({"health_checks_current": {}})
    assert obj._notification_signature == ""
    await obj._notify(facts)
    assert obj._hass.services.async_call.await_count == 1
    obj._notification_at = 0
    obj._hass.services.async_call.side_effect = RuntimeError("private")
    await obj._notify(facts)
    assert obj._notification_signature == ""


def test_guard_rejects_correct_number_used_for_wrong_metric_and_invented_cause():
    facts = manager().build_facts("daily", time.time())
    facts["period"].update(electrical_kwh_observed=10.0, thermal_kwh_observed=35.0)
    text = "The plant consumed 35 kWh of electricity. A faulty compressor caused it."
    report, quality = ai.guard_report(text, facts, "en")
    assert quality["fallback_reason"] == "invalid_highlights"
    assert "faulty compressor" not in report
    assert "Observed electrical energy: 10 kWh" in report
    assert "Observed thermal energy: 35 kWh" in report


def test_ai_has_dedicated_device_even_without_general_hierarchy():
    obj = manager()
    coord = obj._coordinator
    coord.device_hierarchy_enabled = False
    coord.hass = MagicMock()
    coord.device_info = {}
    assert resolve_device_scope("ai_report").kind == "ai"
    assert expected_subdevices(coord)
    with patch("custom_components.idm_heatpump.device_hierarchy._via_device_id", return_value=None):
        info = build_subdevice_info(coord, "ai_report")
        assert "KI-Anlagenberater" in info["name"]
        assert IdmAiReportButton(coord, "daily").device_info == info


async def test_dashboard_resolves_renamed_entities_and_validates_entry(mock_hass):
    from homeassistant.config_entries import ConfigEntryState
    from homeassistant.exceptions import ServiceValidationError

    obj = manager()
    entry = obj._coordinator.config_entry
    entry.domain = DOMAIN
    entry.state = ConfigEntryState.LOADED
    mock_hass.config_entries.async_get_entry.return_value = entry
    registry = MagicMock()
    registry.async_get_entity_id.side_effect = lambda domain, platform, uid: domain + ".renamed_" + uid
    call = SimpleNamespace(data={"entry_id": "test"})
    with patch("homeassistant.helpers.entity_registry.async_get", return_value=registry):
        result = await _handle_export_ai_dashboard(mock_hass, call)
        assert len(result["dashboard"]["views"][0]["cards"]) == 9
        assert "renamed_" in json.dumps(result)
        registry.async_get_entity_id.return_value = None
        registry.async_get_entity_id.side_effect = None
        with pytest.raises(ServiceValidationError):
            await _handle_export_ai_dashboard(mock_hass, call)
    entry.runtime_data.ai_advisor = None
    with pytest.raises(ServiceValidationError):
        await _handle_export_ai_dashboard(mock_hass, call)
    mock_hass.config_entries.async_get_entry.return_value = None
    with pytest.raises(ServiceValidationError):
        await _handle_export_ai_dashboard(mock_hass, call)


async def test_interval_change_resets_deadline_and_ai_sources_remain_polled():
    from custom_components.idm_heatpump.polling_plan import _entity_dependencies

    obj = manager()
    obj._options[ai.CONF_AI_INTERVAL] = 1
    obj._store.data = {"interval_hours": 168, "next_run": time.time() + 168 * 3600}
    await obj.async_load()
    assert obj.next_run is None
    obj.start()
    await asyncio.sleep(0)
    assert 3590 < obj.next_run - time.time() <= 3600
    await obj.async_stop()
    assert {"hp_flow_temp", "hp_return_temp", "hp_operating_mode"} <= _entity_dependencies("ai_report")


@pytest.mark.parametrize("text", ["Coverage 20%", "Abdeckung 20 Prozent", "Coverage 20 percent", "Coverage +20 %"])
def test_percentage_guard_rejects_value_even_when_temperature_matches(text):
    facts = manager().build_facts("daily", time.time())
    facts["period"]["energy_counter_coverage_percent"] = 0.2
    facts["current"]["outdoor_temp"] = 20.0
    facts["previous_period"]["energy_counter_coverage_percent"] = 0.0
    report, quality = ai.guard_report(text, facts, "de")
    assert quality["output_source"] == "facts"
    assert quality["fallback_reason"] == "invalid_highlights"
    assert quality["unsupported_numbers"] == []
    assert "0,2 %" in report and "20%" not in report and text not in report
    assert quality["model_text_verified"] is False


@pytest.mark.parametrize("language,heading", [("de", "Schwerpunkte"), ("en", "Highlights")])
def test_guard_renders_only_validated_topics_in_model_order(language, heading):
    facts = manager().build_facts("daily", time.time())
    facts["period"]["energy_counter_coverage_percent"] = 0.2
    report, quality = ai.guard_report('["health","coverage"]', facts, language)
    assert heading in report and quality["output_source"] == "facts"
    assert quality["model_highlights"] == ["health", "coverage"]
    assert quality["fallback_reason"] is None


@pytest.mark.parametrize(
    "raw", ['["efficiency"]', '["energy"]', '["health","health"]', '["diagnosis"]', '[["health"]]', "[]"]
)
def test_guard_falls_back_on_invalid_topics_or_missing_evidence(raw):
    facts = manager().build_facts("daily", time.time())
    report, quality = ai.guard_report(raw, facts, "en")
    assert report == ai.fact_report(facts, "en")
    assert quality["fallback_reason"] == "invalid_highlights"


def test_fact_fallback_uses_period_energy_and_preserves_unknown_health():
    facts = manager().build_facts("daily", time.time())
    facts["period"].update(electrical_kwh_observed=0.015, thermal_kwh_observed=0.04, cop_observed=2.667)
    facts["current"]["total_electrical_kwh"] = 10000
    facts["current"]["connected"] = False
    facts["health_checks_current"] = {check.key: False for check in ai.HEALTH_CHECKS}
    facts["health_checks_current"].update(health_low_cop=True, health_long_defrost=None)
    report, quality = ai.guard_report("Invented savings: 987654 kWh.", facts, "en")
    assert quality["output_source"] == "facts"
    assert "0.015 kWh" in report and "10000" not in report
    assert "Checks without sufficient data: 1" in report
    assert "Flagged measurement checks: 1" in report
    assert "missing or stale" in report
    assert "987654" not in report


async def test_legacy_reports_are_replaced_before_display_and_preserved_on_next_reload():
    obj = manager()
    facts = obj.build_facts("weekly", time.time())
    stamp = datetime.now(UTC).isoformat()
    obj._store.data = {
        "reports": {
            "weekly": {"report": "UNREVIEWED OLD TEXT", "facts": facts, "generated_at": stamp},
            "daily": {"report": "BAD", "facts": {}, "generated_at": stamp},
            "health": {"report": "BAD", "facts": {"period": {}, "current": {}}, "generated_at": stamp},
        }
    }
    await obj.async_load()
    assert list(obj.reports) == ["weekly"]
    assert "UNREVIEWED" not in obj.report
    assert obj.generated_at == stamp
    assert obj.reports["weekly"]["quality"]["fallback_reason"] == "legacy_unverified"
    await obj.async_stop()
    restored = manager()
    restored._store.data = obj._store.data
    await restored.async_load()
    assert restored.reports == obj.reports


async def test_rejected_model_text_is_never_returned_or_persisted():
    obj = manager()
    with patch.object(ai, "async_local_report", AsyncMock(return_value="SECRET BAD OUTPUT: coverage 20%")):
        result = await obj.async_generate()
    assert result["quality"]["output_source"] == "facts"
    assert "SECRET BAD OUTPUT" not in json.dumps(result)
    assert "SECRET BAD OUTPUT" not in json.dumps(obj.storage_payload())
    assert obj.status == "ready"


def test_period_distinguishes_requested_window_from_first_observation():
    result = ai.summarize_period([sample(100)], 0, 200)
    assert result["start_utc"] != result["first_observation_utc"]
    assert result["first_observation_utc"] == datetime.fromtimestamp(100, UTC).isoformat()
    assert ai.summarize_period([], 0, 200)["first_observation_utc"] is None


def test_learning_best_bucket_reports_progress_independent_of_mode():
    history = LearningHistory()
    now = 20000 * 86400 + 3600
    for day in range(1, 3):  # two prior days of DHW in the 10-15 °C bin
        history.buckets[f"{20000 - day}:4:2"] = [2.0, 6.0, 7200.0, 24]
    history.buckets[f"{19999}:1:1"] = [1.0, 3.0, 3600.0, 12]  # one day heating
    history.buckets[f"{20000}:4:2"] = [9.0, 9.0, 9999.0, 99]  # today never counts
    assert history.best_bucket(now) == {"mode": "dhw", "outdoor_bin_c": 10, "days": 2, "hours": 4.0}
    assert LearningHistory().best_bucket(now) == {
        "mode": None,
        "outdoor_bin_c": None,
        "days": 0,
        "hours": 0.0,
    }


def test_comparison_distinguishes_idle_from_sparse_data():
    history = LearningHistory()
    now = 20000 * 86400 + 3600
    history.buckets[f"{19999}:1:1"] = [1.0, 3.0, 3600.0, 12]
    # Active mode with a thin matching bin: collecting because data is sparse.
    active = history.comparison(sample(now))
    assert active["status"] == "collecting" and active["status_reason"] == "sparse_data"
    assert active["days"] == 1
    assert active["best_bucket"]["days"] == 1
    # Idle plant: no current operating point, but progress stays visible.
    idle = history.comparison(sample(now, mode=None))
    assert idle["status"] == "collecting" and idle["status_reason"] == "idle"
    assert idle.get("mode") is None and idle["best_bucket"]["days"] == 1


@pytest.mark.parametrize(
    ("language", "needle"),
    [
        ("de", "Fortgeschrittenster Betriebsbereich: 2 Tage und 4,0 Stunden"),
        ("en", "Most advanced operating bin: 2 days and 4.0 hours"),
    ],
)
def test_fact_report_shows_best_bucket_progress(language, needle):
    facts = manager().build_facts("daily", time.time())
    facts["learning"] = {
        "status": "collecting",
        "days": 0,
        "hours": 0.0,
        "mode": None,
        "status_reason": "idle",
        "best_bucket": {"mode": "dhw", "outdoor_bin_c": 10, "days": 2, "hours": 4.0},
    }
    text = ai.fact_report(facts, language)
    assert needle in text
    idle_needle = "keinem bewerteten Betriebsmodus" if language == "de" else "not running in an evaluated mode"
    assert idle_needle in text


def test_fact_report_idle_line_only_for_idle_reason():
    facts = manager().build_facts("daily", time.time())
    facts["learning"] = {
        "status": "collecting",
        "days": 1,
        "hours": 1.0,
        "mode": 1,
        "status_reason": "sparse_data",
        "best_bucket": {"mode": "heating", "outdoor_bin_c": 5, "days": 1, "hours": 1.0},
    }
    assert "keinem bewerteten Betriebsmodus" not in ai.fact_report(facts, "de")


async def test_disabled_ai_text_is_explained_in_the_facts_report():
    obj = manager()
    obj._options[ai.CONF_AI_UNVERIFIED_TEXT] = False
    result = await obj.async_generate()
    assert result["quality"]["output_source"] == "facts"
    assert result["quality"]["fallback_reason"] == "ai_text_disabled"
    assert "KI-Schwerpunkte sind deaktiviert" in result["report"]
    assert obj.reports["daily"]["provider"] == "facts"


def test_local_day_and_model_check_selection():
    from zoneinfo import ZoneInfo

    from custom_components.idm_heatpump.ai_cloud import cloud_facts

    history = LearningHistory(ZoneInfo("Europe/Berlin"))
    now = datetime(2026, 7, 1, 22, 5, tzinfo=UTC).timestamp()
    history.observe(sample(now - 300), sample(now, 2, 6))
    assert next(iter(history.buckets)).startswith(f"{int(now // 86400) + 1}:")
    obj = manager()
    obj._coordinator.config_entry.runtime_data.predictive_advisor = SimpleNamespace(
        active_recommendations=[
            SimpleNamespace(title_key="anomaly_flow_rate_low", title_values={"percent": "15", "days": "7"})
        ]
    )
    facts = obj.build_facts("daily", time.time())
    assert "local_recommendations" not in cloud_facts(facts)
    facts["optimization_review"] = {"status": "no_change_recorded"}
    assert ai.guard_report('["optimization"]', facts, "de")[1]["model_highlights"] == []
    report, quality = ai.guard_report('{"summary":["health","coverage"],"top_action":"coverage"}', facts, "de")
    assert quality["model_highlights"] == ["coverage", "health"]
    assert "Prüfe die Zeiträume" in report and "15 % unter der 7-Tage-Baseline" in report
    assert "5,00 °C" in report
    assert "no_change_recorded" not in report
    assert not ai.guard_report('{"summary":["health"],"top_action":"unsupported"}', facts, "de")[1]["model_highlights"]
