"""Tests for AI advisor, predictive advisor, health monitor, and telemetry concept features."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import MagicMock

from homeassistant.components.conversation import ConversationInput

from custom_components.idm_heatpump.ai_advisor import build_report_delta, build_short_summary
from custom_components.idm_heatpump.ai_cloud import compact_cloud_facts, preview_cloud_payload
from custom_components.idm_heatpump.ai_learning import deviation_significance
from custom_components.idm_heatpump.health_monitor import HEALTH_CHECKS, classify_health_finding, summarize_health_trend
from custom_components.idm_heatpump.predictive_advisor import (
    PredictiveAdvisor,
    Recommendation,
    RecommendationCategory,
    RecommendationSeverity,
    RecommendationStatus,
    season_profile,
)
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


def _advisor() -> PredictiveAdvisor:
    coordinator = MagicMock()
    coordinator.hass = MagicMock()
    coordinator.data = {}
    coordinator.config_entry = SimpleNamespace(entry_id="entry1", options={})
    coordinator.web_variant = None
    coordinator.get_register = MagicMock(return_value=None)
    coordinator.last_update_success = True
    return PredictiveAdvisor(coordinator)


def test_dismissed_topic_stays_muted_until_its_window_passes() -> None:
    """A dismissed topic is not re-issued as new until its mute window has passed."""
    advisor = _advisor()
    now = datetime.now(UTC)

    def rec(day: str, value: float) -> Recommendation:
        return Recommendation(
            id=f"heating_curve_{day}",
            category=RecommendationCategory.HEATING_CURVE,
            severity=RecommendationSeverity.WARNING,
            title="Lower the heating curve",
            recommended_value=value,
            created_at=now,
            refreshed_at=now,
        )

    assert advisor.is_topic_muted("heating_curve") is False
    assert advisor.submit(rec("20261228", 0.5)) is True
    assert advisor.mark("heating_curve_20261228", RecommendationStatus.DISMISSED) is True
    dismissed_at = advisor.history[-1].refreshed_at
    assert dismissed_at is not None and dismissed_at >= now
    # A changed value does not get past the mute window.
    assert advisor.submit(rec("20261229", 0.4)) is False
    assert advisor.active_recommendations == ()
    assert len(advisor.history) == 1 and advisor.is_topic_muted("heating_curve") is True
    assert advisor.is_topic_muted("dhw") is False
    assert advisor.is_topic_muted("heating_curve", dismissed_at - timedelta(days=1)) is False
    assert advisor.is_topic_muted("heating_curve", dismissed_at + timedelta(days=1), mute_days=0) is False
    assert advisor.is_topic_muted("heating_curve", dismissed_at + timedelta(days=31)) is False
    # After the window the topic returns; obsolete or expired entries never mute it.
    advisor._history[-1] = replace(advisor._history[-1], refreshed_at=now - timedelta(days=31))
    assert advisor.submit(rec("20261230", 0.4)) is True
    assert advisor.mark("heating_curve_20261230", RecommendationStatus.DISMISSED) is True
    advisor._history[-1] = replace(advisor._history[-1], status=RecommendationStatus.EXPIRED)
    assert advisor.is_topic_muted("heating_curve") is False


def test_learning_significance_applies_the_minimum_effect() -> None:
    """A large z-score over a tiny percentage stays normal now that the caller passes the size."""
    from custom_components.idm_heatpump.ai_learning import LearningHistory

    history = LearningHistory()
    now = 20000 * 86400
    for day in (19999, 19998, 19997):
        history.buckets[f"{day}:1:1"] = [2.0, 6.0, 21600.0, 72, 3.0 * 21600.0, 9.0 * 21600.0]
    sample = {"at": float(now), "mode": 1, "outdoor_temp": 5.0, "connected": True}
    # A 1 % COP drop on a zero-dispersion baseline is a z-score of -0.5 scaled by 2 %: large, but tiny.
    history.buckets["20000:1:1"] = [2.0, 5.94, 21600.0, 72, 2.97 * 21600.0, 8.8209 * 21600.0]
    result = history.comparison(sample)
    assert result["deviation_percent"] == -1.0
    assert result["deviation_z"] == -0.5 and result["deviation_significance"] == "normal"
    history.buckets["20000:1:1"] = [2.0, 4.8, 21600.0, 72, 2.4 * 21600.0, 5.76 * 21600.0]
    assert history.comparison(sample)["deviation_significance"] == "significant"


def test_report_input_sends_the_compact_allowlist() -> None:
    """The prompt payload carries the allowlist without None values or empty groups."""
    import json

    from custom_components.idm_heatpump.ai_cloud import report_input

    facts = {"purpose": "daily", "period": {"cop_observed": 3.0}, "insights": [{"key": "x"}], "secret": "sensor.home"}
    _prompt, content = report_input("en", facts)
    payload = json.loads(content)
    assert payload["period"] == {"cop_observed": 3.0}
    assert "learning" not in payload and "insights" not in payload and "secret" not in payload


def test_dashboard_advisor_view_carries_the_focus_card() -> None:
    """The generated advisor view adds the AI report focus card when that sensor exists."""
    from custom_components.idm_heatpump.dashboard_generator import build_plant_dashboard

    def lookup(unique_id: str, domain: str) -> str | None:
        return "sensor.ai_report" if unique_id == "test_entry_ai_report" else None

    view = build_plant_dashboard("test_entry", lookup, ["a"])["views"][0]
    assert view["path"] == "idm-advisor"
    assert view["cards"] == [{"type": "markdown", "title": "Advisor Focus", "content": view["cards"][0]["content"]}]
    assert "state_attr('sensor.ai_report', 'short_summary')" in view["cards"][0]["content"]


def test_health_report_classifies_every_finding() -> None:
    """The health report names plant, sensor and communication findings separately."""
    from custom_components.idm_heatpump.health_monitor import IdmHealthReportSensor

    sensor = IdmHealthReportSensor.__new__(IdmHealthReportSensor)
    coordinator = MagicMock(data={"outdoor_temp": 5.0}, last_update_success=True)
    coordinator.poll_statistics.consecutive_failures = 0
    sensor.coordinator = coordinator
    sensor._analysis = None
    classes = sensor.extra_state_attributes["finding_classes"]
    assert set(classes) == {check.key for check in HEALTH_CHECKS}
    assert classes["health_communication"] == "ok"
    assert set(classes.values()) <= {
        "ok",
        "plant_issue",
        "sensor_issue",
        "communication_issue",
        "sensor_or_data_unknown",
    }


def test_diagnostics_preview_the_outbound_payloads() -> None:
    """Diagnostics show the cloud and telemetry dry runs only for the features that are set up."""
    from custom_components.idm_heatpump.diagnostics import _outbound_payload_previews

    entry = SimpleNamespace(runtime_data=SimpleNamespace(ai_advisor=None, telemetry=None))
    assert _outbound_payload_previews(entry) == {}
    entry.runtime_data.ai_advisor = SimpleNamespace(facts={"period": {"cop_observed": 3.2}})
    entry.runtime_data.telemetry = SimpleNamespace(payload=lambda: {"myidm_id": "ID-123", "consent_at": "x"})
    previews = _outbound_payload_previews(entry)
    assert previews["ai_cloud"]["payload"]["period"]["cop_observed"] == 3.2
    assert previews["ai_cloud"]["network_call"] is False
    assert previews["telemetry"]["field_count"] == 2
    assert "ID-123" not in json.dumps(previews) and "consent_at" not in previews["telemetry"]["payload"]


async def test_assist_answers_the_top_focus_question() -> None:
    """The Top-1 question names the most severe recommendation, confidence and first check."""
    from custom_components.idm_heatpump.assist_agent import IdmHeatpumpConversationEntity, _route_intent

    assert _route_intent("Was ist die wichtigste Empfehlung?") == "top_focus"
    assert _route_intent("Give me the top recommendation") == "top_focus"
    assert _route_intent("Welche Empfehlung gibt es?") == "recommendation"
    now = datetime.now(UTC)

    def rec(rec_id: str, severity: RecommendationSeverity, confidence: float) -> Recommendation:
        return Recommendation(
            id=rec_id,
            category=RecommendationCategory.ANOMALY,
            severity=severity,
            title=rec_id,
            confidence=confidence,
            created_at=now,
            refreshed_at=now,
        )

    coordinator = SimpleNamespace(
        data={},
        last_update_success=True,
        config_entry=SimpleNamespace(entry_id="test_entry", options={}),
    )
    info = rec("info", RecommendationSeverity.INFO, 0.9)
    warning = rec("warning", RecommendationSeverity.WARNING, 0.62)
    entity = IdmHeatpumpConversationEntity(coordinator, SimpleNamespace(active_recommendations=[info, warning]))
    result = await entity.async_process(ConversationInput(text="Was ist die wichtigste Empfehlung?", language="de"))
    answer = str(result.response.speech["plain"])
    assert answer.startswith("Wichtigste Empfehlung: warning.")
    assert "Vertrauen: 62 %" in answer
    alone = IdmHeatpumpConversationEntity(coordinator, SimpleNamespace(active_recommendations=[]))
    empty = await alone.async_process(ConversationInput(text="top recommendation", language="de"))
    assert "keine aktive Empfehlung" in str(empty.response.speech["plain"])
