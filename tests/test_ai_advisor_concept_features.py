"""Tests for AI advisor, predictive advisor, health monitor, and telemetry concept features."""

from __future__ import annotations

from datetime import UTC, timedelta

from custom_components.idm_heatpump.ai_advisor import build_report_delta, build_short_summary
from custom_components.idm_heatpump.ai_cloud import compact_cloud_facts, preview_cloud_payload
from custom_components.idm_heatpump.ai_learning import deviation_significance
from custom_components.idm_heatpump.health_monitor import classify_health_finding, summarize_health_trend
from custom_components.idm_heatpump.predictive_advisor import season_profile
from custom_components.idm_heatpump.telemetry import preview_telemetry_payload
from scripts.eval_ai_advisor import evaluate


def test_deviation_significance_respects_min_effect_percent() -> None:
    """Large z-scores with tiny percentage changes stay normal."""
    assert deviation_significance(3.0) == "significant"
    assert deviation_significance(3.0, deviation_percent=2.0) == "normal"
    assert deviation_significance(3.0, deviation_percent=-6.0) == "significant"
    assert deviation_significance(2.0, deviation_percent=4.9, min_effect_percent=5.0) == "normal"
    assert deviation_significance(2.0, deviation_percent=5.0, min_effect_percent=5.0) == "notable"
    assert deviation_significance(None, deviation_percent=10.0) is None


def test_preview_cloud_payload_is_dry_run_allowlist() -> None:
    """Dry-run preview returns allowlisted numeric payload without extra strings or network I/O."""
    facts = {
        "purpose": "weekly",
        "secret_entity_id": "sensor.living_room_secret",
        "current": {"connected": True, "outdoor_temp": 2.5, "host": "192.168.1.50"},
        "period": {"cop_observed": 3.4},
    }
    preview = preview_cloud_payload(facts)
    assert preview["allowlist_only"] is True
    assert preview["network_call"] is False
    assert "current" in preview["groups"]
    assert "secret_entity_id" not in preview["payload"]
    assert "host" not in preview["payload"]["current"]
    assert preview["payload"]["current"]["outdoor_temp"] == 2.5
    assert preview["payload"]["period"]["cop_observed"] == 3.4


def test_build_short_summary_and_delta() -> None:
    """Compact summary and delta comparison work cleanly across missing and present metrics."""
    prev = {"period": {"cop_observed": 3.2}, "health_checks_current": {"old_issue": True}}
    curr = {
        "period": {"cop_observed": 3.6, "electrical_kwh_observed": 24.5, "energy_counter_coverage_percent": 98.0},
        "health_checks_current": {"old_issue": False, "new_issue": True},
    }
    summary_de = build_short_summary(curr, "de")
    assert "3,60" in summary_de
    assert "24,5 kWh" in summary_de
    assert "98 %" in summary_de
    delta = build_report_delta(prev, curr)
    assert delta["new_issues"] == ["new_issue"]
    assert delta["resolved_issues"] == ["old_issue"]
    assert delta["cop_diff"] == 0.4
    assert delta["has_changes"] is True


def test_season_profile_and_health_helpers() -> None:
    """Season classification, finding classification, and health score trends are deterministic."""
    assert season_profile(None) == "unknown"
    assert season_profile(-2.0) == "deep_winter"
    assert season_profile(2.0) == "heating"
    assert season_profile(10.0) == "transition"
    assert season_profile(18.0) == "warm"

    assert classify_health_finding("cop_low", None) == "sensor_or_data_unknown"
    assert classify_health_finding("cop_low", False) == "ok"
    assert classify_health_finding("modbus_comm_error", True) == "communication_issue"
    assert classify_health_finding("frozen_flow_sensor", True) == "sensor_issue"
    assert classify_health_finding("frequent_starts", True) == "plant_issue"

    assert summarize_health_trend([90.0]) == "unknown"
    assert summarize_health_trend([80.0, 86.0]) == "improving"
    assert summarize_health_trend([86.0, 80.0]) == "degrading"
    assert summarize_health_trend([80.0, 82.0]) == "stable"


def test_preview_telemetry_payload() -> None:
    """Telemetry dry-run preview summarizes fields without any network call."""
    preview = preview_telemetry_payload({"model": "AERO", "cop_bucket": 3.5})
    assert preview["network_call"] is False
    assert preview["field_count"] == 2
    assert preview["fields"] == ["cop_bucket", "model"]


def test_eval_ai_advisor_offline_scenarios() -> None:
    """Offline evaluator runs all built-in scenarios cleanly with passing guards."""
    summary = evaluate("de")
    assert summary["scenarios"] == 3
    assert summary["all_guards_passed"] is True
    for item in summary["results"].values():
        assert item["allowlist_only"] is True
        assert item["network_call"] is False


def test_eval_ai_advisor_main_prints_the_summary(capsys):
    """The script entry point prints the JSON summary and exits cleanly."""
    import json

    from scripts import eval_ai_advisor

    assert eval_ai_advisor.main() == 0
    assert json.loads(capsys.readouterr().out)["scenarios"] == 3


def test_compact_cloud_facts_drops_empty_values_but_keeps_the_allowlist() -> None:
    """Compacting removes None values and empty groups and nothing the allowlist did not pass."""
    facts = {
        "purpose": "weekly",
        "secret": "sensor.home",
        "period": {"cop_observed": 3.0},
        "current": {"connected": True, "outdoor_temp": None},
        "insights": [{"key": "defrost_monitor"}],
    }
    compact = compact_cloud_facts(facts)
    assert "current" not in compact and "learning" not in compact
    assert compact["period"] == {"cop_observed": 3.0} and compact["connected"] is True
    assert "secret" not in compact
    assert compact_cloud_facts({})["connected"] is False
    assert preview_cloud_payload(facts)["payload"]["current"]["outdoor_temp"] is None


def test_short_summary_and_delta_edge_cases() -> None:
    """A summary without numbers names the gap; a delta without comparable facts reports no change."""
    assert build_short_summary({}, "en") == "No observed energy summary yet."
    assert build_short_summary({"period": "x"}, "de") == "Noch keine beobachteten Energiedaten."
    summary = build_short_summary({"period": {"cop_observed": 3.0, "electrical_kwh_observed": 12.34}}, "en")
    assert summary == "COP 3.00 · 12.3 kWh"
    for previous, current in ((None, None), ({}, {"period": 3}), ("x", {"health_checks_current": [1]})):
        delta = build_report_delta(previous, current)  # type: ignore[arg-type]
        assert delta == {"new_issues": [], "resolved_issues": [], "cop_diff": None, "has_changes": False}
    small = build_report_delta({"period": {"cop_observed": 3.0}}, {"period": {"cop_observed": 3.05}})
    assert small["cop_diff"] == 0.05 and small["has_changes"] is False
    one_side = build_report_delta({"period": {"cop_observed": 3.0}}, {"period": {"electrical_kwh_observed": 1.0}})
    assert one_side["cop_diff"] is None


def test_top_focus_recommendation_ranks_warning_over_hint_over_info() -> None:
    """Only new and viewed recommendations qualify; severity first, confidence second."""
    from datetime import datetime

    from custom_components.idm_heatpump.predictive_advisor import (
        Recommendation,
        RecommendationCategory,
        RecommendationSeverity,
        RecommendationStatus,
        is_dismissed_suppressed,
        top_focus_recommendation,
    )

    def rec(rec_id: str, severity: RecommendationSeverity, confidence: float, status: RecommendationStatus):
        return Recommendation(
            id=rec_id,
            category=RecommendationCategory.ANOMALY,
            severity=severity,
            title=rec_id,
            confidence=confidence,
            status=status,
        )

    assert top_focus_recommendation([]) is None
    info = rec("info", RecommendationSeverity.INFO, 0.9, RecommendationStatus.NEW)
    hint = rec("hint", RecommendationSeverity.HINT, 0.4, RecommendationStatus.VIEWED)
    warning = rec("warning", RecommendationSeverity.WARNING, 0.2, RecommendationStatus.NEW)
    gone = rec("gone", RecommendationSeverity.WARNING, 1.0, RecommendationStatus.DISMISSED)
    done = rec("done", RecommendationSeverity.WARNING, 1.0, RecommendationStatus.ACCEPTED)
    assert top_focus_recommendation([info, hint, warning, gone, done]) is warning
    assert top_focus_recommendation([gone, done]) is None
    assert top_focus_recommendation([info, hint]) is hint
    lower = rec("lower", RecommendationSeverity.INFO, 0.3, RecommendationStatus.NEW)
    assert top_focus_recommendation([lower, info]) is info

    now = datetime(2026, 12, 30, 12, 0, tzinfo=UTC)
    assert is_dismissed_suppressed(None, now) is False
    assert is_dismissed_suppressed(now - timedelta(days=29), now) is True
    assert is_dismissed_suppressed(now - timedelta(days=30), now) is False
    assert is_dismissed_suppressed(now + timedelta(hours=1), now) is False
    assert is_dismissed_suppressed(now - timedelta(days=1), now, mute_days=0) is False


def test_health_helpers_and_season_edges() -> None:
    """Health helpers classify connection findings, ties and the season borders."""
    assert classify_health_finding("connection_lost", True) == "communication_issue"
    assert classify_health_finding("implausible_value", True) == "sensor_issue"
    assert summarize_health_trend([]) == "unknown"
    assert summarize_health_trend([80.0, 85.0]) == "improving"
    assert summarize_health_trend([85.0, 80.0]) == "degrading"
    assert season_profile(0.0) == "heating"
    assert season_profile(5.0) == "transition"
    assert season_profile(15.0) == "transition"


def test_assist_answer_and_focus_card() -> None:
    """The spoken answer covers both languages and the card template reads the report sensor."""
    from custom_components.idm_heatpump.assist_agent import build_top_focus_answer
    from custom_components.idm_heatpump.dashboard_generator import advisor_top_focus_card

    assert build_top_focus_answer(None, None, None, "en").endswith("recommendation.")
    answer = build_top_focus_answer("Lower the curve", 0.62, "Check the flow temperature", "de")
    assert answer == (
        "Wichtigste Empfehlung: Lower the curve. Vertrauen: 62 %. Erster Prüfschritt: Check the flow temperature."
    )
    assert build_top_focus_answer("Title", 40.0, None, "en") == "Top recommendation: Title. Confidence: 40%."
    assert build_top_focus_answer("Titel", None, None, "fr") == "Wichtigste Empfehlung: Titel."
    card = advisor_top_focus_card("sensor.ai_report")
    assert card["type"] == "markdown" and card["title"] == "Advisor Focus"
    assert "state_attr('sensor.ai_report', 'report_delta')" in card["content"]


def test_telemetry_preview_tolerates_a_missing_payload() -> None:
    """A missing or malformed aggregate previews as an empty payload, never as an error."""
    for payload in (None, "x", {"a": 1}):
        preview = preview_telemetry_payload(payload)  # type: ignore[arg-type]
        assert preview["network_call"] is False
        assert preview["field_count"] == (1 if payload == {"a": 1} else 0)
