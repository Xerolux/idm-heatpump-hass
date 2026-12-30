"""Tests for AI advisor, predictive advisor, health monitor, and telemetry concept features."""

from __future__ import annotations

from custom_components.idm_heatpump.ai_advisor import build_report_delta, build_short_summary
from custom_components.idm_heatpump.ai_cloud import preview_cloud_payload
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
