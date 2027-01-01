"""Shared evidence, restart-safe readback changes and matched optimization review."""

from __future__ import annotations

import time
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from custom_components.idm_heatpump import advisor_evidence as evidence
from custom_components.idm_heatpump.ai_advisor import fact_report
from custom_components.idm_heatpump.ai_cloud import cloud_facts
from custom_components.idm_heatpump.assist_agent import IdmHeatpumpConversationEntity, _route_intent
from custom_components.idm_heatpump.predictive_advisor import (
    Recommendation,
    RecommendationCategory,
    RecommendationSeverity,
)
from custom_components.idm_heatpump.predictive_advisor_entities import IdmAdvisorEvidenceSensor
from tests.test_ai_advisor import manager

NOW = 20000 * 86400.0


def test_non_energy_observations_and_changes_survive_missing_energy_counters() -> None:
    history = _history()
    day = 86400
    history.records = [
        {
            "at": NOW + offset,
            "connected": True,
            "compressor_starts_total": (offset // 300 if offset < -day else 2 * offset // 300 + 288) + 576,
            "mode": 1 if offset < -day else 4,
            "room_deviation_abs_k": 0.5 if offset < -day else 1.0,
        }
        for offset in range(-2 * day, 1, 300)
    ]
    result = history.analysis(NOW)
    period = result["period"]
    assert period["electrical_kwh_observed"] is None
    assert period["compressor_starts_observed"] == 576
    assert period["dhw_share_observed_percent"] == 100
    assert period["room_deviation_abs_k"] == 1
    assert {row["metric"] for row in result["changes"]} == {
        "compressor_starts_observed",
        "dhw_share_observed_percent",
        "room_deviation_abs_k",
    }
    assert "Previous window: 288" in evidence.render_analysis(result, topic="cycling")
    assert "No reliable energy comparison" in evidence.render_analysis(result)
    facts = manager().build_facts("daily", NOW)
    facts.update(period=period, analysis=result)
    assert "Observed hot-water time share: 100 %" in fact_report(facts, "en")


def test_weekly_five_minute_gap_cannot_round_to_complete_coverage() -> None:
    week = 7 * 86400
    rows = [
        {
            "at": offset,
            "connected": True,
            "total_electrical_kwh": offset / 3600,
            "total_thermal_kwh": offset / 1200,
        }
        for offset in range(0, week + 1, 300)
    ]
    assert evidence.summarize_period(rows, 0, week)["energy_counter_coverage_percent"] == 100
    incomplete = evidence.summarize_period(rows[1:], 0, week)
    assert incomplete["energy_counter_coverage_percent"] == 99.9
    assert incomplete["unobserved_energy_hours"] == 0.08


def _history() -> evidence.AnalysisHistory:
    obj = manager()
    obj._coordinator.unused_registers = set()
    obj._coordinator.data.update(
        hp_operating_mode=1, hc_a_heating_curve=1.0, hc_a_room_temp=21.2, hc_a_room_setpoint_heat_normal=21
    )
    obj._coordinator.operation_analysis = SimpleNamespace(total_compressor_starts=10, supports_compressor=True)
    obj._coordinator.register_required_registers = MagicMock()
    obj._coordinator.async_add_listener = MagicMock(return_value=lambda: None)
    obj._coordinator.config_entry.async_on_unload = MagicMock()
    return evidence.AnalysisHistory(SimpleNamespace(), "test", obj._coordinator, ("a",))


@pytest.mark.asyncio
@pytest.mark.parametrize("provider", ["ollama", "ha_task", "openai", "zai"])
async def test_upgrade_backfills_existing_ai_history_without_fabricating_evidence(provider) -> None:
    obj = manager()
    history = _history()
    obj._coordinator.analysis_history = history
    now = time.time()
    rows = [
        {
            "at": now - offset * 300,
            "connected": True,
            "total_electrical_kwh": 100 - offset,
            "total_thermal_kwh": 300 - 3 * offset,
            "outdoor_temp": 5,
            "mode": 1,
        }
        for offset in reversed(range(577))
    ]
    obj._store.async_load = AsyncMock(return_value={"records": rows})
    history.records = [{**rows[-1], "outdoor_temp": 6}]
    history._store.async_delay_save = MagicMock()
    await obj.async_load()
    facts = obj.build_facts("daily", now)
    assert facts["period"]["energy_counter_coverage_percent"] > 99
    assert facts["previous_period"]["energy_counter_coverage_percent"] > 99
    assert facts["period"]["cop_observed"] == 3
    assert history.records[-1]["outdoor_temp"] == 6
    assert facts["period"]["compressor_starts_observed"] is None
    assert facts["period"]["room_deviation_abs_k"] is None
    assert history.changes == []
    before = list(history.records)
    history.import_legacy_records(obj.records, now)
    assert history.records == before
    history._store.async_delay_save.assert_called_once()
    # Measured-data reports must work with no endpoint, key or AI Task entity,
    # regardless of a previously selected provider.
    obj._options.update(ai_provider=provider, ai_unverified_text=False, ai_url="")
    for kind in ("daily", "weekly", "health", "efficiency"):
        obj._last_request = float("-inf")
        with (
            patch("custom_components.idm_heatpump.ai_advisor.async_local_report", AsyncMock()) as local,
            patch("custom_components.idm_heatpump.ai_advisor.async_cloud_report", AsyncMock()) as cloud,
            patch("custom_components.idm_heatpump.ai_advisor.async_ha_task_report", AsyncMock()) as task,
        ):
            result = await obj.async_generate(kind)
        assert result["quality"]["output_source"] == "facts"
        assert result["quality"]["model_used"] is False
        for call in (local, cloud, task):
            call.assert_not_awaited()


def test_legacy_history_import_rejects_invalid_times_and_private_fields() -> None:
    history = _history()
    history._store.async_delay_save = MagicMock()
    history.import_legacy_records(
        [
            {"at": NOW + 1},
            {"at": NOW - 29 * 86400},
            {"at": True},
            {"at": NOW, "connected": "true", "outdoor_temp": float("nan"), "secret": "private"},
        ],
        NOW,
    )
    assert len(history.records) == 1
    assert history.records[0]["connected"] is False
    assert history.records[0]["outdoor_temp"] is None
    assert "secret" not in history.records[0]


def _records(
    *, after_cop: float = 3.6, after_comfort: float | None = 0.2, after_outdoor: float = 5, after_target: float = 21
) -> list[dict]:
    rows = []
    electric = thermal = 0.0
    for index, offset in enumerate(range(-72 * 3600, 78 * 3600 + 1, 600)):
        electric += 2 / 6
        thermal += (3 if offset <= 0 else after_cop) * 2 / 6
        rows.append(
            {
                "at": NOW + offset,
                "connected": True,
                "mode": 1,
                "total_electrical_kwh": electric,
                "total_thermal_kwh": thermal,
                "outdoor_temp": 5 if offset <= 0 else after_outdoor,
                "compressor_starts_total": index // 12,
                "hc_a_heating_curve": 1.0 if offset <= 0 else 0.98,
                "hc_a_room_setpoint_heat_normal": 21 if offset <= 0 else after_target,
                "hc_a_room_deviation_k": 0.2 if offset <= 0 else after_comfort,
                "room_deviation_abs_k": 0.2 if offset <= 0 else after_comfort,
            }
        )
    return rows


def _review(**kwargs) -> evidence.AnalysisHistory:
    history = _history()
    history.records = _records(**kwargs)
    history.changes = [{"at": NOW, "circuit": "a", "before": 1.0, "after": 0.98}]
    return history


@pytest.mark.parametrize(
    "cop,comfort,status",
    [
        (3.6, 0.2, "observed_improvement"),
        (2.4, 0.2, "observed_deterioration"),
        (3.6, 1.0, "mixed_outcome"),
        (3.0, 0.2, "no_clear_change"),
        (3.0, 1.0, "observed_deterioration"),
        (2.4, -0.01, "observed_deterioration"),
    ],
)
def test_review_reports_observed_outcome_without_causal_claim(cop, comfort, status) -> None:
    history = _review(after_cop=cop, after_comfort=comfort)
    result = history.optimization_review(NOW + 78 * 3600)
    assert result["status"] == status
    assert result["matched_heating_hours"] == pytest.approx(72)
    assert result["cause_verified"] is False
    assert result["cop_change_percent"] == pytest.approx(100 * (cop / 3 - 1), abs=0.1)
    assert result["before_metrics"]["starts_per_hour"] is not None


@pytest.mark.parametrize(
    "kwargs,reason",
    [
        ({"after_outdoor": 15}, "matched_heating_history"),
        ({"after_target": 22}, "room_target_changed"),
        ({"after_comfort": None}, "energy_or_comfort"),
    ],
)
def test_review_leaves_incomparable_or_missing_evidence_open(kwargs, reason) -> None:
    result = _review(**kwargs).optimization_review(NOW + 78 * 3600)
    assert result["status"] in ("not_comparable", "insufficient_data")
    assert result["reason"] == reason
    assert "cop_change_percent" not in result


def test_short_post_period_and_overlapping_changes_do_not_prove_improvement() -> None:
    history = _review()
    assert history.optimization_review(NOW + 24 * 3600)["status"] == "collecting_after"
    history.changes.insert(0, {"at": NOW - 86400, "circuit": "a", "before": 1.1, "after": 1.0})
    assert history.optimization_review(NOW + 78 * 3600)["reason"] == "overlapping_changes"


def test_review_requires_coverage_in_both_windows() -> None:
    history = _review()
    history.records = history.records[400:]
    assert history.optimization_review(NOW + 78 * 3600)["reason"] == "period_coverage"


def test_standby_or_mixed_mode_never_establishes_heating_improvement() -> None:
    history = _review()
    for row in history.records:
        row["mode"] = 5
    assert history.optimization_review(NOW + 78 * 3600)["status"] == "insufficient_data"


def test_recorded_change_and_reversal_within_sampling_interval_are_not_lost() -> None:
    history = _history()
    coordinator = history.coordinator
    coordinator.poll_statistics.last_success = datetime.fromtimestamp(NOW, UTC)
    history.observe(NOW)
    coordinator.data["hc_a_heating_curve"] = 0.98
    history.observe(NOW + 10)
    history.observe(NOW + 20)
    assert len(history.changes) == 1
    coordinator.data["hc_a_heating_curve"] = 1.0
    history.observe(NOW + 30)
    assert [row["after"] for row in history.changes] == [0.98, 1.0]
    assert len(history.records) == 1
    coordinator.last_update_success = False
    history.observe(NOW + 40)
    assert history.records[-1]["connected"] is False


async def test_history_is_allowlisted_restart_safe_and_bounded() -> None:
    history = _history()
    now = time.time()
    history._store.data = {
        "records": [
            None,
            {},
            {"at": now - 30 * 86400},
            {"at": now, "connected": True, "private": "SECRET", "outdoor_temp": 5},
        ],
        "changes": [
            None,
            {"at": now, "circuit": "bad"},
            {"at": now, "circuit": "a", "before": 1, "after": 0.98},
            {"at": now, "circuit": "a", "before": None},
        ],
    }
    await history.async_load()
    assert len(history.records) == len(history.changes) == 1
    assert "SECRET" not in str(history._serialize())
    await history.async_save()
    assert history._store.data["changes"][0]["after"] == 0.98
    history._store.async_load = AsyncMock(side_effect=OSError())
    await history.async_load()


async def test_single_owner_registers_consumers_and_survives_reload() -> None:
    history = _history()
    coordinator = history.coordinator
    entry = coordinator.config_entry
    coordinator.analysis_history = history
    assert await evidence.async_ensure_analysis(SimpleNamespace(), entry, coordinator) is history
    del coordinator.analysis_history
    created = await evidence.async_ensure_analysis(SimpleNamespace(), entry, coordinator)
    assert coordinator.analysis_history is created
    coordinator.register_required_registers.assert_called_once()
    entry.async_on_unload.assert_called_once()
    assert "hc_a_heating_curve" in created.required_registers


def test_one_analysis_is_consumed_by_reports_assist_and_entities() -> None:
    obj = manager()
    history = _review()
    now = NOW + 78 * 3600
    obj._coordinator.analysis_history = history
    shared = history.analysis(now)
    facts = obj.build_facts("daily", now)
    assert facts["analysis"] is shared
    assert facts["period"] is shared["period"]
    assert facts["optimization_review"]["status"] == "observed_improvement"
    for language in ("en", "de"):
        report = fact_report(facts, language)
        assert evidence.render_analysis(shared, language, topic="optimization") in report
        assert len(report) < 6000
    coordinator = history.coordinator
    coordinator.analysis_history = history
    coordinator.last_update_success = True
    agent = IdmHeatpumpConversationEntity(coordinator, None)
    with patch.object(evidence.time, "time", return_value=now):
        assert agent._answer("optimization", "en") == evidence.render_analysis(shared, "en", topic="optimization")
        for key in ("advisor_changes", "advisor_optimization_review"):
            sensor = IdmAdvisorEvidenceSensor(coordinator, key)
            assert sensor.native_value is not None
            assert sensor.extra_state_attributes["write_actions"] is False
    projected = cloud_facts(facts)
    assert projected["optimization_review_status"] == "observed_improvement"
    assert "circuit" not in projected["optimization_review"]


@pytest.mark.parametrize(
    "utterance,intent",
    [
        ("Warum ist der Verbrauch heute höher?", "changes"),
        ("What changed?", "changes"),
        ("Wie entwickelt sich die Taktung?", "cycling"),
        ("Welche Daten fehlen noch?", "data_quality"),
        ("Hat die Änderung geholfen?", "optimization"),
        ("Did it help?", "optimization"),
    ],
)
def test_new_questions_have_dedicated_intents(utterance: str, intent: str) -> None:
    assert _route_intent(utterance) == intent


@pytest.mark.parametrize("language", ["en", "de"])
def test_missing_history_is_explained_for_every_new_question(language: str) -> None:
    history = _history()
    analysis = history.analysis(NOW)
    for topic in ("changes", "cycling", "data_quality", "optimization"):
        assert evidence.render_analysis(analysis, language, topic=topic)
        agent = IdmHeatpumpConversationEntity(history.coordinator, None)
        assert agent._answer(topic, language)


def test_recommendation_explains_values_reasons_and_confidence_in_both_languages() -> None:
    recommendation = Recommendation(
        id="curve",
        category=RecommendationCategory.HEATING_CURVE,
        severity=RecommendationSeverity.HINT,
        title="Review heating curve",
        current_value=1.0,
        recommended_value=0.98,
        confidence=0.75,
        reasons=("room_temperature_above_target",),
    )
    for language in ("en", "de"):
        result = recommendation.summary(language)["explanation"]
        assert result["confidence_percent"] == 75
        assert result["current_value"] == 1.0 and result["suggested_value"] == 0.98
        assert result["first_check"] and result["missing_evidence"]
        assert result["reason_codes"] == ["room_temperature_above_target"]
    assert recommendation.summary("en")["explanation"] != recommendation.summary("de")["explanation"]
    for reason, marker in (
        ("outdoor_sensor_offset_vs_weather", "weather source may itself be off"),
        ("room_setpoint_unmet_on_cold_days", "no max-flow or capacity register"),
    ):
        finding = Recommendation(
            id=f"anomaly_{reason}_20261231",
            category=RecommendationCategory.ANOMALY,
            severity=RecommendationSeverity.HINT,
            title="Finding",
            confidence=0.4,
            reasons=(reason,),
        )
        english = finding.summary("en")["explanation"]
        german = finding.summary("de")["explanation"]
        assert marker in english["supporting_observations"][0]
        assert english["supporting_observations"] != german["supporting_observations"]
        assert german["reason_codes"] == [reason]
    window = Recommendation(
        id="window",
        category=RecommendationCategory.DHW,
        severity=RecommendationSeverity.INFO,
        title="DHW window",
        recommended_value="12:00-15:00",
    )
    agent = IdmHeatpumpConversationEntity(_history().coordinator, SimpleNamespace(active_recommendations=[window]))
    assert "None" not in agent._answer("recommendation", "en")
    assert "12:00-15:00" in agent._answer("recommendation", "en")


def test_period_changes_include_comfort_cycling_and_hot_water_context() -> None:
    history = _review()
    result = history.analysis(NOW + 78 * 3600)
    assert result["comparison"]["status"] == "observed_comparison"
    assert {"compressor_starts_observed", "dhw_share_observed_percent", "room_deviation_abs_k"} <= result[
        "period"
    ].keys()
    assert result["changes"] == []
    assert "keine deutlichen" in evidence.render_analysis(result, "de")
    assert "Previous window" in evidence.render_analysis(result, "en", topic="cycling")


def test_storage_budget_prunes_old_details_and_invalidates_cache(monkeypatch) -> None:
    history = _review()
    history.analysis(NOW + 78 * 3600)
    monkeypatch.setattr(evidence, "_MAX_STORAGE_BYTES", 20_000)
    before = len(history.records)
    payload = history._serialize()
    import json

    assert len(json.dumps(payload, ensure_ascii=True, indent=4).encode()) <= 20_000
    assert len(history.records) < before
    assert not history._cache
    assert history.changes


def test_clock_rollback_and_invalid_readback_do_not_create_changes() -> None:
    history = _history()
    history.coordinator.poll_statistics.last_success = datetime.fromtimestamp(NOW, UTC)
    history.observe(NOW)
    history.coordinator.data["hc_a_heating_curve"] = 0.98
    history.observe(NOW - 60)
    assert history.changes == []
    history.coordinator.data["hc_a_heating_curve"] = -1
    history.observe(NOW + 10)
    assert history.changes == []


def test_cop_improvement_with_worse_cycling_is_mixed() -> None:
    history = _review()
    for index, row in enumerate(history.records):
        if row["at"] > NOW:
            row["compressor_starts_total"] = index
    assert history.optimization_review(NOW + 78 * 3600)["status"] == "mixed_outcome"


def test_nonzero_changes_are_rendered_with_context_and_not_called_savings() -> None:
    history = _review()
    # Contrast the last 24 h with the preceding 24 h, preserving valid counters.
    now = NOW + 48 * 3600
    for row in history.records:
        if row["at"] >= NOW + 24 * 3600:
            row["total_electrical_kwh"] += (row["at"] - NOW - 24 * 3600) / 3600
            row["room_deviation_abs_k"] = 0.5
            row["mode"] = 4
    result = history.analysis(now)
    assert result["changes"]
    text = evidence.render_analysis(result, "en")
    assert "Electrical energy" in text and "outdoor temperature" in text
    assert "does not establish a cause or savings" in text


def test_eco_deviation_uses_selected_target_and_skips_missing_eco() -> None:
    history = _history()
    coord = history.coordinator
    coord.last_update_success = True
    coord.poll_statistics.last_success = datetime.fromtimestamp(100, UTC)
    coord.data.update(hc_a_mode=3, hc_a_room_temp=18, hc_a_room_setpoint_heat_normal=22, hc_a_room_setpoint_heat_eco=18)
    assert {"hc_a_mode", "hc_a_room_setpoint_heat_eco"} <= set(history.required_registers)
    row = evidence._sample(coord, ("a",), 100)
    assert row["hc_a_room_deviation_k"] == 0
    assert row["hc_a_heating_target"] == 18
    assert row["hc_a_room_setpoint_heat_normal"] == 22
    coord.unused_registers.add("hc_a_room_setpoint_heat_eco")
    assert evidence._sample(coord, ("a",), 101)["hc_a_room_deviation_k"] is None


def test_zero_length_window_has_zero_coverage() -> None:
    """A degenerate empty window reserves nothing, never 100 %."""
    summary = evidence.summarize_period([], NOW, NOW)
    assert summary["requested_hours"] == 0.0
    assert summary["energy_counter_coverage_percent"] == 0.0
    assert summary["starts_coverage_percent"] == 0.0


def test_gaps_and_outages_never_count_as_observed_energy() -> None:
    """Only bounded, connected counter intervals are observed energy."""
    rows = [
        {"at": NOW, "connected": True, "total_electrical_kwh": 1.0, "total_thermal_kwh": 3.0},
        # A 30-minute gap exceeds the bridging limit: not observed.
        {"at": NOW + 1800, "connected": True, "total_electrical_kwh": 2.0, "total_thermal_kwh": 6.0},
        # A disconnected sample breaks the interval chain on both sides.
        {"at": NOW + 2700, "connected": False, "total_electrical_kwh": 3.0, "total_thermal_kwh": 9.0},
        {"at": NOW + 3600, "connected": True, "total_electrical_kwh": 4.0, "total_thermal_kwh": 12.0},
    ]
    summary = evidence.summarize_period(rows, NOW, NOW + 3600)
    assert summary["valid_energy_intervals"] == 0
    assert summary["electrical_kwh_observed"] is None
    assert summary["thermal_kwh_observed"] is None
    assert summary["cop_observed"] is None
    assert summary["energy_counter_coverage_percent"] == 0.0


def test_period_comparison_rejects_windows_of_different_lengths() -> None:
    """A day compared against a week is never an observed comparison."""
    day = {"energy_counter_coverage_percent": 100.0, "valid_energy_intervals": 96, "requested_hours": 24.0}
    week = {**day, "requested_hours": 168.0, "valid_energy_intervals": 672}
    assert evidence.compare_periods(day, week)["status"] == "different_windows"


def test_period_comparison_rejects_windows_without_valid_intervals() -> None:
    """Nominal 100 % coverage with zero valid intervals is not comparable."""
    full = {"energy_counter_coverage_percent": 100.0, "valid_energy_intervals": 0, "requested_hours": 24.0}
    good = {**full, "valid_energy_intervals": 96}
    assert evidence.compare_periods(full, good)["status"] == "insufficient_coverage"
    assert evidence.compare_periods(good, full)["status"] == "insufficient_coverage"


def test_sample_drops_temperatures_outside_the_documented_band() -> None:
    history = _history()
    coord = history.coordinator
    coord.last_update_success = True
    coord.poll_statistics.last_success = datetime.fromtimestamp(100, UTC)
    coord.data.update(outdoor_temp=200.0, hp_flow_temp=-80.0, dhw_temp_top=48.0)
    row = evidence._sample(coord, ("a",), 100)
    # Out-of-band readings are not evidence; the plausible one survives.
    assert row["outdoor_temp"] is None
    assert row["hp_flow_temp"] is None
    assert row["dhw_temp_top"] == 48.0


def test_sample_reads_the_mapped_room_sensor_instead_of_the_register() -> None:
    history = _history()
    coord = history.coordinator
    coord.last_update_success = True
    coord.poll_statistics.last_success = datetime.fromtimestamp(100, UTC)
    coord.config_entry.options = {"advisor_room_temp_entities": {"a": "sensor.room_a"}}
    coord.data.update(hc_a_room_temp=30.0, hc_a_room_setpoint_heat_normal=22.0)
    coord.hass = SimpleNamespace(
        states=SimpleNamespace(
            get=lambda entity_id: SimpleNamespace(state="20.0", attributes={"unit_of_measurement": "°C"})
        )
    )
    row = evidence._sample(coord, ("a",), 100)
    # The register garbage (30 °C) never enters the deviation; the mapped 20 °C does.
    assert row["hc_a_room_deviation_k"] == -2.0


def test_curve_reversal_is_detected_even_after_the_curve_cache_is_lost() -> None:
    """A restart keeps records and the change log but not the in-memory curve
    cache; the change log still supplies the newer before value, so the revert
    is detected instead of silently compared against the stale baseline."""
    history = _history()
    coordinator = history.coordinator
    coordinator.poll_statistics.last_success = datetime.fromtimestamp(NOW, UTC)
    history.observe(NOW)
    coordinator.data["hc_a_heating_curve"] = 0.98
    history.observe(NOW + 10)
    assert [row["after"] for row in history.changes] == [0.98]
    # Simulate the restart: records and changes survive, the cache does not.
    history._curve_values.clear()
    coordinator.data["hc_a_heating_curve"] = 1.0
    history.observe(NOW + 20)
    assert history.changes[-1] == {"at": NOW + 20, "circuit": "a", "before": 0.98, "after": 1.0}


def test_analysis_names_incomparable_windows_as_missing_evidence() -> None:
    history = _review()
    # Three dropped samples leave the previous window near-full but outside
    # the two-point similarity band, so the windows are not comparable.
    drop = {NOW + 32 * 3600 + 600, NOW + 40 * 3600 + 600, NOW + 48 * 3600 + 600}
    history.records = [row for row in history.records if row["at"] not in drop]
    result = history.analysis(NOW + 78 * 3600)
    assert result["comparison"]["status"] == "different_coverage"
    assert result["missing_evidence"] == ["comparable_windows"]


def test_review_flags_a_weather_shift_as_not_comparable() -> None:
    """Only 18 of 72 after-hours run in the before-window's weather bin:
    matched heating hours cover too little of either side to compare."""
    history = _history()
    rows = []
    electric = thermal = 0.0
    for offset in range(-72 * 3600, 78 * 3600 + 1, 600):
        electric += 2 / 6
        thermal += 1.0
        rows.append(
            {
                "at": NOW + offset,
                "connected": True,
                "mode": 1,
                "total_electrical_kwh": electric,
                "total_thermal_kwh": thermal,
                "outdoor_temp": 5.0 if offset <= 24 * 3600 else 15.0,
                "compressor_starts_total": 10,
                "hc_a_heating_curve": 1.0 if offset <= 0 else 0.98,
                "hc_a_room_setpoint_heat_normal": 21,
                "hc_a_room_deviation_k": 0.2,
                "room_deviation_abs_k": 0.2,
            }
        )
    history.records = rows
    history.changes = [{"at": NOW, "circuit": "a", "before": 1.0, "after": 0.98}]
    result = history.optimization_review(NOW + 78 * 3600)
    assert result["status"] == "not_comparable"
    assert result["reason"] == "weather_distribution"
    assert result["matched_heating_hours"] == pytest.approx(18.0, abs=0.1)
    assert "cop_change_percent" not in result


def test_matched_intervals_skip_missing_and_implausible_intervals() -> None:
    """Readings that are missing, stalled or without a target never feed the
    matched comparison: each unusable interval is dropped from both sides."""
    history = _review()
    by_offset = {row["at"] - NOW: row for row in history.records}
    by_offset[-36 * 3600]["outdoor_temp"] = None  # no weather: interval unusable
    by_offset[-24 * 3600]["total_electrical_kwh"] = None  # counter gap kills both neighbours
    by_offset[-12 * 3600]["hc_a_room_setpoint_heat_normal"] = None  # no target
    # A stalled thermal counter (no heat delivered) is not a comparable interval.
    by_offset[-6 * 3600]["total_thermal_kwh"] = by_offset[-6 * 3600 - 600]["total_thermal_kwh"]
    result = history.optimization_review(NOW + 78 * 3600)
    assert result["status"] == "observed_improvement"
    assert result["matched_heating_hours"] == pytest.approx(72 - 5 / 6, abs=0.01)


def test_cycling_render_survives_a_missing_coverage_figure() -> None:
    """The renderer must answer usable text even when an analysis row lacks
    its coverage figure — never crash and never print None."""
    analysis = {
        "period": {"compressor_starts_observed": 5, "starts_coverage_percent": None},
        "previous_period": {},
    }
    text = evidence.render_analysis(analysis, "en", topic="cycling")
    assert "Observed compressor starts: 5" in text
    assert "with unknown% time coverage" in text
    assert "A reliable trend comparison is not available yet." in text
    assert evidence.render_analysis(analysis, "de", topic="cycling").startswith("Beobachtete Verdichterstarts: 5")


def test_evidence_sensor_without_history_publishes_nothing() -> None:
    """Without an analysis history the evidence sensors stay empty but safe."""
    coordinator = _history().coordinator
    for key in ("advisor_changes", "advisor_optimization_review"):
        sensor = IdmAdvisorEvidenceSensor(coordinator, key)
        assert sensor.native_value is None
        assert sensor.extra_state_attributes == {"write_actions": False}
