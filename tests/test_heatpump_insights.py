"""Unit tests for the six pure read-only heat pump insights."""

from __future__ import annotations

from custom_components.idm_heatpump.heatpump_insights import (
    analyze_bivalence_and_lockout,
    analyze_defrost_cycles,
    analyze_dhw_hygiene_and_loss,
    analyze_hydraulic_balance,
    analyze_immersion_heater,
    analyze_passive_preheat_outlook,
)


def test_analyze_defrost_cycles() -> None:
    assert analyze_defrost_cycles(outdoor_temp_c=None, defrost_count_24h=None).status == "unknown"
    assert analyze_defrost_cycles(outdoor_temp_c=2.0, defrost_count_24h=3).status == "ok"
    assert analyze_defrost_cycles(outdoor_temp_c=2.0, defrost_count_24h=8).status == "hint"
    assert analyze_defrost_cycles(outdoor_temp_c=1.0, defrost_count_24h=14).status == "warning"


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
    assert (
        analyze_hydraulic_balance(flow_temp_c=35.0, return_temp_c=25.0, compressor_running=True).status == "hint"
    )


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
