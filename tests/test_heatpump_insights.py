"""Unit tests for the six pure read-only heat pump insights."""

from __future__ import annotations

import time

import pytest

from custom_components.idm_heatpump.ai_advisor_entities import IdmAiReportSensor
from custom_components.idm_heatpump.heatpump_insights import (
    analyze_bivalence_and_lockout,
    analyze_defrost_cycles,
    analyze_dhw_hygiene_and_loss,
    analyze_hydraulic_balance,
    analyze_immersion_heater,
    analyze_passive_preheat_outlook,
)


def test_analyze_defrost_cycles() -> None:
    assert analyze_defrost_cycles(outdoor_temp_c=None, defrost_count=None).status == "unknown"
    assert analyze_defrost_cycles(outdoor_temp_c=2.0, defrost_count=3).status == "ok"
    assert analyze_defrost_cycles(outdoor_temp_c=2.0, defrost_count=8).status == "hint"
    assert analyze_defrost_cycles(outdoor_temp_c=1.0, defrost_count=14).status == "warning"


def test_analyze_immersion_heater() -> None:
    assert analyze_immersion_heater(heater_kwh=None, total_elec_kwh=100.0).status == "unknown"
    low = analyze_immersion_heater(heater_kwh=1.0, total_elec_kwh=100.0, electricity_price_eur_kwh=0.30)
    assert low.status == "ok"
    assert low.metrics["share_percent"] == 1.0
    high = analyze_immersion_heater(heater_kwh=15.0, total_elec_kwh=100.0, electricity_price_eur_kwh=0.30)
    assert high.status == "warning"
    assert high.metrics["extra_cost_eur"] == 3.0


def test_analyze_hydraulic_balance() -> None:
    assert analyze_hydraulic_balance(flow_temp_c=30.0, return_temp_c=28.0, compressor_running=False).status == "unknown"
    assert analyze_hydraulic_balance(flow_temp_c=30.0, return_temp_c=29.0, compressor_running=True).status == "warning"
    assert analyze_hydraulic_balance(flow_temp_c=35.0, return_temp_c=30.0, compressor_running=True).status == "ok"
    assert analyze_hydraulic_balance(flow_temp_c=35.0, return_temp_c=25.0, compressor_running=True).status == "hint"


def test_analyze_bivalence_and_lockout() -> None:
    assert analyze_bivalence_and_lockout(outdoor_temp_c=None, bivalence_temp_c=-5.0).status == "unknown"
    assert analyze_bivalence_and_lockout(outdoor_temp_c=2.0, bivalence_temp_c=-5.0).status == "ok"
    assert analyze_bivalence_and_lockout(outdoor_temp_c=-6.0, bivalence_temp_c=-5.0).status == "hint"
    assert (
        analyze_bivalence_and_lockout(outdoor_temp_c=0.0, bivalence_temp_c=-5.0, room_drop_during_lockout_k=1.8).status
        == "warning"
    )


def test_analyze_dhw_hygiene_and_loss() -> None:
    assert analyze_dhw_hygiene_and_loss(dhw_setpoint_c=None).status == "unknown"
    assert analyze_dhw_hygiene_and_loss(dhw_setpoint_c=48.0, overnight_drop_k=2.0).status == "ok"
    assert analyze_dhw_hygiene_and_loss(dhw_setpoint_c=58.0, overnight_drop_k=2.0).status == "hint"
    assert analyze_dhw_hygiene_and_loss(dhw_setpoint_c=50.0, overnight_drop_k=7.5).status == "warning"


def test_analyze_passive_preheat_outlook() -> None:
    assert analyze_passive_preheat_outlook(current_outdoor_c=None, forecast_min_outdoor_c=-4.0).status == "unknown"
    assert analyze_passive_preheat_outlook(current_outdoor_c=4.0, forecast_min_outdoor_c=2.0).status == "ok"
    assert (
        analyze_passive_preheat_outlook(current_outdoor_c=6.0, forecast_min_outdoor_c=-4.0, pv_forecast_kwh=5.0).status
        == "hint"
    )
    assert analyze_passive_preheat_outlook(current_outdoor_c=6.0, forecast_min_outdoor_c=-5.0).status == "hint"


def test_insight_branches_and_payload() -> None:
    """Every status branch of the six analyses is deterministic and the payload is plain data."""
    from custom_components.idm_heatpump.heatpump_insights import build_insights, insight_payload

    long_defrost = analyze_defrost_cycles(outdoor_temp_c=3.0, defrost_count=2, avg_defrost_minutes=14.0)
    assert long_defrost.status == "warning" and long_defrost.first_check
    assert analyze_defrost_cycles(outdoor_temp_c=12.0, defrost_count=30).status == "ok"
    assert analyze_defrost_cycles(outdoor_temp_c=2.0, defrost_count=2).metrics["defrost_window"] == "24h"

    assert analyze_immersion_heater(heater_kwh=5.0, total_elec_kwh=0.0).status == "unknown"
    no_price = analyze_immersion_heater(heater_kwh=5.0, total_elec_kwh=100.0)
    assert no_price.status == "hint" and no_price.metrics["extra_cost_eur"] is None
    cop_one = analyze_immersion_heater(
        heater_kwh=5.0, total_elec_kwh=100.0, electricity_price_eur_kwh=0.3, assumed_hp_cop=1.0
    )
    assert cop_one.metrics["extra_cost_eur"] is None

    unknown = analyze_hydraulic_balance(flow_temp_c=None, return_temp_c=None)
    assert unknown.status == "unknown"
    assert analyze_hydraulic_balance(flow_temp_c=30.0, return_temp_c=24.0, compressor_running=None).status == "unknown"
    rooms = analyze_hydraulic_balance(
        flow_temp_c=30.0, return_temp_c=26.0, compressor_running=True, lagging_rooms=["Bath"]
    )
    assert rooms.status == "hint" and rooms.metrics["lagging_rooms"] == ["Bath"]

    assert analyze_bivalence_and_lockout(outdoor_temp_c=None, bivalence_temp_c=None).status == "unknown"
    no_point = analyze_bivalence_and_lockout(outdoor_temp_c=2.0, bivalence_temp_c=None)
    assert no_point.status == "unknown" and no_point.first_check is None
    calm = analyze_bivalence_and_lockout(outdoor_temp_c=None, bivalence_temp_c=None, room_drop_during_lockout_k=0.4)
    assert calm.status == "unknown"

    only_drop = analyze_dhw_hygiene_and_loss(dhw_setpoint_c=None, overnight_drop_k=2.0)
    assert only_drop.status == "unknown"
    assert analyze_dhw_hygiene_and_loss(dhw_setpoint_c=None, avg_charge_minutes=90.0).status == "unknown"

    sunny = analyze_passive_preheat_outlook(current_outdoor_c=6.0, forecast_min_outdoor_c=2.0, pv_forecast_kwh=9.0)
    assert sunny.status == "ok"
    assert analyze_passive_preheat_outlook(current_outdoor_c=6.0, forecast_min_outdoor_c=1.0).status == "ok"

    results = build_insights({"outdoor_temp_c": True, "compressor_running": 1, "heater_cause": "legionella"})
    assert [result.status for result in results] == ["unknown"] * 6
    assert results[1].metrics["cause"] == "legionella"
    payload = insight_payload(results)
    assert payload[2]["key"] == "hydraulic_balance"
    assert payload[0]["metrics"]["defrost_window"] == "today"
    wired = build_insights(
        {"outdoor_temp_c": 2.0, "defrost_count": float("nan"), "heater_kwh": 15, "total_elec_kwh": 100}
    )
    assert wired[0].status == "unknown" and wired[1].status == "warning"


def test_insights_are_stored_with_the_report_facts() -> None:
    """The facts carry the six insights from the snapshot, the operation analysis and yesterday's ledger."""
    from datetime import UTC, datetime
    from types import SimpleNamespace

    from custom_components.idm_heatpump import ai_advisor as ai

    entry = SimpleNamespace(entry_id="test", options={ai.CONF_AI_ADVISOR: True})
    entry.runtime_data = SimpleNamespace(ai_advisor=None)
    yesterday = SimpleNamespace(days=1, heater_kwh=4.0, electrical_kwh=40.0)
    coordinator = SimpleNamespace(
        config_entry=entry,
        last_update_success=True,
        data={
            "outdoor_temp": 2.0,
            "hp_flow_temp": 40.0,
            "hp_return_temp": 36.0,
            "dhw_setpoint": 52.0,
            "hp_operating_mode": 1,
        },
        energy_statistics=SimpleNamespace(
            total_electrical_kwh=10.0,
            total_thermal_kwh=30.0,
            heater_energy_supported=True,
            yesterday_totals=yesterday,
        ),
        operation_analysis=SimpleNamespace(
            supports_compressor=False,
            supports_alarm=False,
            supports_operating_mode=True,
            compressor_running=True,
            defrost_starts_today=lambda: 9,
            defrost_seconds_today=lambda: 120.0,
            dhw_charge_minutes=lambda: None,
            compressor_starts_last_hours=lambda hours: 9,
        ),
        poll_statistics=SimpleNamespace(consecutive_failures=0, last_success=datetime.now(UTC)),
    )
    obj = ai.AiAdvisor(SimpleNamespace(), entry, coordinator)
    insights = {row["key"]: row for row in obj.build_facts("daily", time.time())["insights"]}
    assert set(insights) == {
        "defrost_monitor",
        "immersion_heater_tracker",
        "hydraulic_balance",
        "bivalence_lockout",
        "dhw_comfort_loss",
        "preheat_outlook",
    }
    assert insights["defrost_monitor"]["status"] == "hint"
    assert insights["defrost_monitor"]["metrics"]["avg_defrost_minutes"] is None
    assert insights["defrost_monitor"]["metrics"]["observed_defrost_minutes"] == 2.0
    assert insights["immersion_heater_tracker"]["status"] == "warning"
    assert insights["immersion_heater_tracker"]["metrics"]["share_percent"] == 10.0
    assert insights["hydraulic_balance"]["status"] == "ok"
    assert insights["dhw_comfort_loss"]["status"] == "unknown"
    assert insights["bivalence_lockout"]["status"] == "unknown"
    assert insights["preheat_outlook"]["status"] == "unknown"

    # Disconnected: the snapshot is empty and nothing is taken from the analysis or the ledger.
    coordinator.last_update_success = False
    offline = {row["key"]: row for row in obj.build_facts("daily", time.time())["insights"]}
    assert all(row["status"] == "unknown" for row in offline.values())

    # No ledger figures, a heater counter the plant does not report, and no analysis at all.
    coordinator.last_update_success = True
    yesterday.days = 0
    coordinator.energy_statistics.heater_energy_supported = False
    coordinator.operation_analysis = None
    bare = {row["key"]: row for row in obj.build_facts("daily", time.time())["insights"]}
    assert bare["defrost_monitor"]["status"] == "unknown"
    assert bare["immersion_heater_tracker"]["status"] == "unknown"
    yesterday.days = 1
    coordinator.energy_statistics.heater_energy_supported = True
    supported = {row["key"]: row for row in obj.build_facts("daily", time.time())["insights"]}
    assert supported["immersion_heater_tracker"]["metrics"]["heater_kwh"] == 4.0

    obj.facts = {"insights": [{"key": "defrost_monitor", "status": "ok"}]}
    sensor = IdmAiReportSensor(coordinator, obj)
    assert sensor.extra_state_attributes["insights"] == [{"key": "defrost_monitor", "status": "ok"}]
    assert sensor.extra_state_attributes["short_summary"] is None
    assert sensor.extra_state_attributes["report_delta"] is None


@pytest.mark.parametrize(
    "mode, running, expected",
    [
        (1, True, "warning"),
        (2, True, "unknown"),
        (4, True, "unknown"),
        (8, True, "unknown"),
        (0, True, "unknown"),
        (None, True, "unknown"),
        (1, None, "unknown"),
        (1, False, "unknown"),
    ],
)
def test_insight_observation_boundaries(mode, running, expected):
    """The real snapshot projection never turns another mode into a heat-only diagnosis."""
    from types import SimpleNamespace

    from custom_components.idm_heatpump.ai_advisor import _insight_source
    from custom_components.idm_heatpump.heatpump_insights import build_insights

    sample = {
        "connected": True,
        "outdoor_temp": 1.0,
        "hp_flow_temp": 30.0,
        "hp_return_temp": 29.0,
        "mode": mode,
        "dhw_setpoint": None,
    }
    operation = SimpleNamespace(
        supports_operating_mode=True,
        compressor_running=running,
        defrost_starts_today=lambda: 2,
        defrost_seconds_today=lambda: 840.0,
        dhw_charge_minutes=lambda: 28.0,
    )
    results = {r.key: r for r in build_insights(_insight_source(sample, operation, None))}
    assert results["defrost_monitor"].status == "ok"
    assert results["defrost_monitor"].metrics["observed_defrost_minutes"] == 14.0
    assert results["defrost_monitor"].metrics["avg_defrost_minutes"] is None
    assert results["hydraulic_balance"].status == expected
    assert results["dhw_comfort_loss"].status == "unknown"
    assert results["dhw_comfort_loss"].metrics["current_charge_minutes"] == 28.0
    assert results["dhw_comfort_loss"].metrics["avg_charge_minutes"] is None

    operation.supports_operating_mode = False
    insufficient = {r.key: r for r in build_insights(_insight_source(sample, operation, None))}
    assert insufficient["defrost_monitor"].status == "unknown"
    assert insufficient["defrost_monitor"].metrics["defrost_count"] is None


def test_duration_and_hydraulic_heuristics_keep_distinct_evidence():
    measured = analyze_defrost_cycles(
        outdoor_temp_c=1.0, defrost_count=2, avg_defrost_minutes=14.0, observed_defrost_minutes=28.0
    )
    assert measured.status == "warning"
    ordinary = analyze_defrost_cycles(
        outdoor_temp_c=1.0, defrost_count=2, avg_defrost_minutes=7.0, observed_defrost_minutes=14.0
    )
    assert ordinary.status == "ok"
    # A cycle can straddle midnight, giving observed duration with no observed starts.
    partial = analyze_defrost_cycles(outdoor_temp_c=1.0, defrost_count=0, observed_defrost_minutes=14.0)
    assert partial.status == "ok" and partial.metrics["avg_defrost_minutes"] is None
    assert analyze_hydraulic_balance(flow_temp_c=25.0, return_temp_c=30.0, compressor_running=True).status == "unknown"
    assert analyze_dhw_hygiene_and_loss(dhw_setpoint_c=49.0, current_charge_minutes=0.0).status == "unknown"
