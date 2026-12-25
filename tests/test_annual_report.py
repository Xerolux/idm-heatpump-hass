"""Tests for the read-only plant summary report service."""

from __future__ import annotations

from types import SimpleNamespace

from custom_components.idm_heatpump import annual_report as module


def _statistics() -> SimpleNamespace:
    return SimpleNamespace(
        total_electrical_kwh=1000.0,
        total_thermal_kwh=3000.0,
        month_electrical_kwh=200.0,
        month_thermal_kwh=600.0,
        today_electrical_kwh=10.0,
        today_thermal_kwh=30.0,
        heating_electrical_kwh=600.0,
        heating_thermal_kwh=2400.0,
        dhw_electrical_kwh=400.0,
        dhw_thermal_kwh=600.0,
        total_cop=3.0,
        heating_cop_total=4.0,
        dhw_cop_total=1.5,
        total_cost=300.0,
        total_co2_kg=350.0,
        total_pv_self_consumed_kwh=100.0,
    )


def _analysis() -> SimpleNamespace:
    return SimpleNamespace(
        total_compressor_starts=1200,
        total_defrost_starts=80,
        total_alarm_starts=3,
        average_cycle_minutes=lambda: 42.0,
        operating_share=lambda name: {"heating": 60.0, "dhw": 25.0, "cooling": 5.0, "defrost": 10.0}[name],
    )


def test_build_plant_report_aggregates_energy_and_operation() -> None:
    coordinator = SimpleNamespace(
        energy_statistics=_statistics(),
        operation_analysis=_analysis(),
    )
    report = module.build_plant_report(coordinator)
    assert report["write_actions"] is False
    assert report["prediction"] is False
    assert report["observation_scope"] == "since_trackers_enabled"
    assert report["energy"]["cop_total"] == 3.0
    assert report["energy"]["electrical_kwh_total"] == 1000.0
    assert report["energy"]["heating_thermal_kwh_total"] == 2400.0
    assert report["operation"]["compressor_starts_recorded"] == 1200
    assert report["operation"]["operating_share_percent"]["heating"] == 60.0
    assert "Electrical: 1000.0 kWh" in report["report_markdown"]
    assert "Overall COP: 3.0" in report["report_markdown"]
    assert "Operating share: heating 60.0 %, dhw 25.0 %, cooling 5.0 %, defrost 10.0 %" in report["report_markdown"]


def test_build_plant_report_handles_missing_trackers() -> None:
    coordinator = SimpleNamespace(energy_statistics=None, operation_analysis=None)
    report = module.build_plant_report(coordinator)
    assert report["energy"] == {}
    assert report["operation"] == {}
    assert "No energy statistics recorded yet." in report["report_markdown"]
    assert "No operating analysis recorded yet." in report["report_markdown"]
    assert report["write_actions"] is False
