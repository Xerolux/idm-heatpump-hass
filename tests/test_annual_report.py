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
        carnot_factor_season=32.0,
        degree_days_season=SimpleNamespace(degree_days=2100.0, heat_per_degree_day=0.68),
        reference_heater_cost_season=220.0,
        reference_heater_savings_season=80.0,
        reference_heater_co2_savings_kg=900.0,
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
    assert report["energy"]["carnot_factor_season"] == 32.0
    assert report["energy"]["degree_days_season"] == 2100.0
    assert report["energy"]["heat_per_degree_day_season"] == 0.68
    assert report["energy"]["reference_heater"] == {
        "cost_eur": 220.0,
        "savings_eur": 80.0,
        "co2_savings_kg": 900.0,
        "estimate": True,
    }
    assert report["operation"]["compressor_starts_recorded"] == 1200
    assert report["operation"]["operating_share_percent"]["heating"] == 60.0
    assert "Electrical: 1000.0 kWh" in report["report_markdown"]
    assert "Overall COP: 3.0" in report["report_markdown"]
    assert "Operating share: heating 60.0 %, dhw 25.0 %, cooling 5.0 %, defrost 10.0 %" in report["report_markdown"]
    assert "Carnot efficiency factor (season): 32.0 %" in report["report_markdown"]
    assert "Heating degree days (season): 2100.0" in report["report_markdown"]
    assert "Heat per heating degree day (season): 0.68 kWh/K" in report["report_markdown"]
    assert "Estimated gas or oil heater cost (season): 220.0 EUR" in report["report_markdown"]
    assert "Estimated saving against that heater (season): 80.0 EUR" in report["report_markdown"]


def test_build_plant_report_reports_seasonal_figures_only_when_present() -> None:
    statistics = _statistics()
    statistics.carnot_factor_season = None
    statistics.degree_days_season = SimpleNamespace(degree_days=None, heat_per_degree_day=None)
    statistics.reference_heater_cost_season = None
    statistics.reference_heater_savings_season = None
    statistics.reference_heater_co2_savings_kg = None
    report = module.build_plant_report(SimpleNamespace(energy_statistics=statistics, operation_analysis=None))
    assert report["energy"]["carnot_factor_season"] is None
    assert report["energy"]["degree_days_season"] is None
    assert report["energy"]["heat_per_degree_day_season"] is None
    assert "reference_heater" not in report["energy"]
    assert "Carnot efficiency factor" not in report["report_markdown"]
    assert "Heating degree days" not in report["report_markdown"]
    assert "reference heater" not in report["report_markdown"]


def test_build_plant_report_handles_missing_trackers() -> None:
    coordinator = SimpleNamespace(energy_statistics=None, operation_analysis=None)
    report = module.build_plant_report(coordinator)
    assert report["energy"] == {}
    assert report["operation"] == {}
    assert "No energy statistics recorded yet." in report["report_markdown"]
    assert "No operating analysis recorded yet." in report["report_markdown"]
    assert report["write_actions"] is False


def test_build_plant_report_renders_unusable_measurements_as_missing() -> None:
    """Non-numeric and non-finite tracker values must not reach the report
    as figures; the report renders them as absent instead."""
    statistics = _statistics()
    statistics.total_electrical_kwh = "not a number"  # ValueError inside _rounded
    statistics.total_thermal_kwh = object()  # TypeError inside _rounded
    statistics.month_electrical_kwh = float("nan")
    statistics.month_thermal_kwh = float("inf")
    statistics.today_electrical_kwh = float("-inf")

    report = module.build_plant_report(SimpleNamespace(energy_statistics=statistics, operation_analysis=None))

    assert report["energy"]["electrical_kwh_total"] is None
    assert report["energy"]["thermal_kwh_total"] is None
    assert report["energy"]["electrical_kwh_month"] is None
    assert report["energy"]["thermal_kwh_month"] is None
    assert report["energy"]["electrical_kwh_today"] is None
    assert "Electrical:" not in report["report_markdown"]


def test_rounded_helper_rejects_unconvertible_and_non_finite_values() -> None:
    assert module._rounded("broken") is None
    assert module._rounded(object()) is None
    assert module._rounded(float("nan")) is None
    assert module._rounded(float("inf")) is None
    assert module._rounded(float("-inf")) is None
    assert module._rounded(None) is None
    assert module._rounded(True) is None
