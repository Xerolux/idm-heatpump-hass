"""Tests for the optional read-only IDM health checks."""

from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from custom_components.idm_heatpump import health_monitor as module
from custom_components.idm_heatpump.energy_ledger import DayRecord
from custom_components.idm_heatpump.energy_statistics import EnergyStatistics
from custom_components.idm_heatpump.plant_history import HistoryDay, PlantHistory


def _coordinator(data, failures=0):
    return SimpleNamespace(
        data=data,
        poll_statistics=SimpleNamespace(consecutive_failures=failures),
    )


def test_communication_issue_after_three_consecutive_failures():
    assert module._communication(_coordinator({}, failures=3), None) is True
    assert module._communication(_coordinator({}, failures=2), None) is False


def test_low_cop_and_dhw_target_checks():
    coordinator = _coordinator(
        {
            "power_consumption_hp": 2.0,
            "thermal_power_flow_sensor": 3.0,
            "dhw_temp_top": 45.0,
            "dhw_setpoint": 55.0,
        }
    )
    assert module._low_cop(coordinator, None) is True
    assert module._dhw_not_reaching_target(coordinator, None) is True


def _charge_coordinator(top: float, demand: int) -> object:
    """A Navigator-10 style plant with charge hysteresis registers (#713)."""
    return _coordinator(
        {
            "dhw_temp_top": top,
            "dhw_setpoint": 55.0,
            "dhw_charge_on_temp": 46,
            "dhw_charge_off_temp": 50,
            "dhw_demand": demand,
        }
    )


def test_dhw_target_resting_tank_is_not_a_fault():
    """Normal cooling between charges must not flag (#713: setpoint 55, off 50)."""
    # The reporter's own snapshot: charge correctly completed, demand idle.
    assert module._dhw_not_reaching_target(_charge_coordinator(51.36, demand=0), None) is False
    # Cooling below the switch-off temperature on the way to the next charge.
    assert module._dhw_not_reaching_target(_charge_coordinator(48.9, demand=0), None) is False
    # Even resting inside the hysteresis band is normal between charges.
    assert module._dhw_not_reaching_target(_charge_coordinator(45.5, demand=0), None) is False


def test_dhw_target_stuck_charge_flags_only_after_grace_period():
    analysis = SimpleNamespace(dhw_charge_minutes=lambda: 95.0, dhw_consecutive_charge_failures=0)
    # A charge stuck for over 90 minutes below the switch-on temperature flags.
    assert module._dhw_not_reaching_target(_charge_coordinator(45.2, demand=1), analysis) is True
    # A freshly started charge is granted its grace period.
    fresh = SimpleNamespace(dhw_charge_minutes=lambda: 30.0, dhw_consecutive_charge_failures=0)
    assert module._dhw_not_reaching_target(_charge_coordinator(45.2, demand=1), fresh) is False
    # A long charge that lifted the tank above the switch-on temperature is healthy.
    lifted = SimpleNamespace(dhw_charge_minutes=lambda: 120.0, dhw_consecutive_charge_failures=0)
    assert module._dhw_not_reaching_target(_charge_coordinator(47.5, demand=1), lifted) is False
    # Without an analysis duration the stuck rule stays conservative.
    assert module._dhw_not_reaching_target(_charge_coordinator(45.2, demand=1), None) is False


def test_dhw_target_flags_after_repeated_failed_charges():
    failed = SimpleNamespace(dhw_charge_minutes=lambda: 0.0, dhw_consecutive_charge_failures=2)
    single = SimpleNamespace(dhw_charge_minutes=lambda: 0.0, dhw_consecutive_charge_failures=1)
    # Two consecutive charges that missed the switch-off temperature and a tank
    # still below the switch-on temperature: a real problem.
    assert module._dhw_not_reaching_target(_charge_coordinator(44.5, demand=0), failed) is True
    assert module._dhw_not_reaching_target(_charge_coordinator(44.5, demand=1), failed) is True
    # One failed charge alone is not enough evidence.
    assert module._dhw_not_reaching_target(_charge_coordinator(44.5, demand=0), single) is False
    # A tank that recovered above the switch-on temperature is fine again.
    assert module._dhw_not_reaching_target(_charge_coordinator(47.0, demand=0), failed) is False


def test_dhw_target_unknown_without_demand_signal():
    coordinator = _coordinator(
        {
            "dhw_temp_top": 45.0,
            "dhw_setpoint": 55.0,
            "dhw_charge_on_temp": 46,
            "dhw_charge_off_temp": 50,
        }
    )
    # Without the demand bit a resting tank and a failing charge are indistinguishable.
    assert module._dhw_not_reaching_target(coordinator, None) is None


def test_implausible_sensor_check_ignores_normal_sentinels():
    assert module._implausible_sensor(_coordinator({"hp_flow_temp": -1.0}), None) is False
    assert module._implausible_sensor(_coordinator({"hp_flow_temp": 150.0}), None) is True


def test_implausible_sensor_check_ignores_unwired_sensor_memory():
    """Uninitialized memory from an unwired sensor is "not present", not a fault (#668)."""
    plant = {
        "hc_a_room_temp": -327.22,
        "outdoor_temp": 4.8,
        "hp_flow_temp": 34.1,
        "dhw_temp_top": 48.0,
    }
    assert module._implausible_sensor(_coordinator(plant), None) is False
    assert module._implausible_sensor(_coordinator({"hc_a_room_temp": -327.68}), None) is False
    # A reading that is merely out of band — not uninitialized memory — still trips.
    assert module._implausible_sensor(_coordinator({"outdoor_temp": -60.0}), None) is True


def test_long_defrost_check_is_conservative():
    analysis = SimpleNamespace(current_defrost_minutes=lambda: 46.0)
    assert module._long_defrost(_coordinator({}), analysis) is True
    analysis.current_defrost_minutes = lambda: 45.0
    assert module._long_defrost(_coordinator({}), analysis) is False


def test_shortening_cycle_anomaly_requires_history_and_own_baseline() -> None:
    analysis = SimpleNamespace(supports_compressor=True, completed_cycle_durations=[1800.0] * 15 + [300.0] * 5)
    assert module._shortening_cycles(_coordinator({}), analysis) is True
    analysis.completed_cycle_durations = [1800.0] * 15 + [1200.0] * 5
    assert module._shortening_cycles(_coordinator({}), analysis) is False
    analysis.completed_cycle_durations = [300.0] * 10
    assert module._shortening_cycles(_coordinator({}), analysis) is None
    analysis.completed_cycle_durations = [0.0] * 20
    assert module._shortening_cycles(_coordinator({}), analysis) is None
    analysis.supports_compressor = False
    assert module._shortening_cycles(_coordinator({}), analysis) is None
    assert module._shortening_cycles(_coordinator({}), None) is None


def test_missing_inputs_are_conservative() -> None:
    empty = _coordinator({})
    assert module._many_starts(empty, None) is None
    assert module._low_cop(empty, None) is None
    assert module._dhw_not_reaching_target(empty, None) is None
    assert module._implausible_sensor(empty, None) is None
    assert module._long_defrost(empty, None) is None

    analysis = SimpleNamespace(supports_compressor=True, compressor_starts_last_hours=lambda _: 7)
    assert module._many_starts(empty, analysis) is True
    analysis.supports_compressor = False
    assert module._many_starts(empty, analysis) is None
    assert module._dhw_not_reaching_target(_coordinator({"dhw_temp_top": "bad", "dhw_setpoint": 50}), None) is None
    assert module._dhw_not_reaching_target(_coordinator({"dhw_temp_top": 50, "dhw_setpoint": -1}), None) is None
    assert module._implausible_sensor(_coordinator({"outdoor_temp": True, "room_temp": "bad"}), None) is False
    assert module._long_defrost(empty, SimpleNamespace(current_defrost_minutes=lambda: None)) is None


def test_dhw_hysteresis_settings_must_be_usable_or_the_setpoint_rule_applies() -> None:
    # A register the plant reports as unused must not drive the hysteresis rule;
    # such a plant keeps the legacy setpoint rule instead.
    unused = _charge_coordinator(45.0, demand=0)
    unused.unused_registers = frozenset({"dhw_charge_on_temp"})
    assert module._dhw_not_reaching_target(unused, None) is True
    # A setting that is not a usable positive number falls back as well.
    for bad in (0, -5.0, float("nan")):
        coordinator = _charge_coordinator(45.0, demand=0)
        coordinator.data["dhw_charge_on_temp"] = bad
        assert module._dhw_not_reaching_target(coordinator, None) is True


def test_dhw_check_is_unknown_when_the_tank_registers_are_unused() -> None:
    coordinator = _charge_coordinator(45.0, demand=0)
    coordinator.unused_registers = frozenset({"dhw_temp_top"})
    assert module._dhw_not_reaching_target(coordinator, None) is None


def test_dhw_demand_is_taken_from_the_register_map_when_it_is_available() -> None:
    analysis = SimpleNamespace(dhw_charge_minutes=lambda: 95.0, dhw_consecutive_charge_failures=0)
    coordinator = _charge_coordinator(45.2, demand=1)
    coordinator.get_register = lambda key: SimpleNamespace(name=key)
    # The demand bit read through the register map: a stuck charge flags.
    assert module._dhw_not_reaching_target(coordinator, analysis) is True
    # And an idle demand bit keeps a resting tank healthy.
    resting = _charge_coordinator(51.36, demand=0)
    resting.get_register = lambda key: SimpleNamespace(name=key)
    assert module._dhw_not_reaching_target(resting, None) is False


def test_dhw_demand_falls_back_to_the_snapshot_value() -> None:
    analysis = SimpleNamespace(dhw_charge_minutes=lambda: 95.0, dhw_consecutive_charge_failures=0)
    boolean = _charge_coordinator(45.2, demand=True)
    assert module._dhw_not_reaching_target(boolean, analysis) is True
    # A missing or non-numeric demand value leaves the verdict unknown.
    for demand in (None, "yes"):
        coordinator = _charge_coordinator(45.2, demand=demand)
        assert module._dhw_not_reaching_target(coordinator, analysis) is None


def test_unusable_analysis_charge_minutes_never_cause_a_false_alarm() -> None:
    raising_value = SimpleNamespace(
        dhw_charge_minutes=MagicMock(side_effect=ValueError("unusable")),
        dhw_consecutive_charge_failures=0,
    )
    raising_type = SimpleNamespace(
        dhw_charge_minutes=MagicMock(side_effect=TypeError("unusable")),
        dhw_consecutive_charge_failures=0,
    )
    textual = SimpleNamespace(dhw_charge_minutes=lambda: "very long", dhw_consecutive_charge_failures=0)
    infinite = SimpleNamespace(dhw_charge_minutes=lambda: float("nan"), dhw_consecutive_charge_failures=0)
    for broken in (raising_value, raising_type, textual, infinite):
        # A broken analysis keeps the stuck-charge rule conservative.
        assert module._dhw_not_reaching_target(_charge_coordinator(45.2, demand=1), broken) is False


def test_unusable_failed_charge_counters_count_as_zero() -> None:
    assert module._analysis_dhw_failed_charges(SimpleNamespace(dhw_consecutive_charge_failures="many")) == 0
    assert module._analysis_dhw_failed_charges(SimpleNamespace(dhw_consecutive_charge_failures=float("nan"))) == 0
    broken = SimpleNamespace(dhw_charge_minutes=lambda: 0.0, dhw_consecutive_charge_failures="many")
    assert module._dhw_not_reaching_target(_charge_coordinator(44.5, demand=0), broken) is False


def test_recurrent_alarm_check_counts_alarm_starts_within_a_week() -> None:
    analysis = SimpleNamespace(supports_alarm=True, alarm_starts_last_days=lambda days: 3)
    assert module._recurrent_alarms(_coordinator({}), analysis) is True
    analysis.alarm_starts_last_days = lambda days: 2
    assert module._recurrent_alarms(_coordinator({}), analysis) is False
    analysis.supports_alarm = False
    assert module._recurrent_alarms(_coordinator({}), analysis) is None
    assert module._recurrent_alarms(_coordinator({}), None) is None


def test_health_entities_publish_problem_and_report_without_writes() -> None:
    coordinator = MagicMock()
    coordinator.config_entry.entry_id = "entry"
    coordinator.data = {"dhw_temp_top": 40, "dhw_setpoint": 50}
    coordinator.poll_statistics.consecutive_failures = 3
    coordinator.last_update_success = True
    coordinator.model_name = "Navigator 10"
    coordinator.firmware_version = "test"
    checks = module.health_binary_entities(coordinator)
    assert len(checks) == len(module.HEALTH_CHECKS) + 1
    assert checks[0].is_on is True
    assert checks[0].available is True
    report = module.health_report_entities(coordinator)[0]
    assert report.native_value == "problem"
    attrs = report.extra_state_attributes
    assert "health_communication" in attrs["active_checks"]
    assert attrs["write_actions"] is False
    coordinator.async_write_register.assert_not_called()


def _score_coordinator(data, *, failures=0, last_update_success=True):
    coordinator = MagicMock()
    coordinator.data = data
    coordinator.poll_statistics.consecutive_failures = failures
    coordinator.last_update_success = last_update_success
    coordinator.unused_registers = frozenset()
    return coordinator


def test_health_score_is_100_for_a_healthy_plant() -> None:
    coordinator = _score_coordinator({"power_consumption_hp": 2.0, "thermal_power_flow_sensor": 5.0})
    score, active, _unknown = module.health_score(coordinator)
    assert score == 100
    assert active == []


def test_health_score_deducts_communication_failure_most() -> None:
    coordinator = _score_coordinator({}, failures=3)
    score, active, _unknown = module.health_score(coordinator)
    assert score == 50
    assert active == ["health_communication"]


def test_health_score_is_none_without_data_or_problems() -> None:
    coordinator = _score_coordinator({})
    score, active, _unknown = module.health_score(coordinator)
    assert score is None
    assert active == []


def test_health_score_deducts_a_single_symptom() -> None:
    coordinator = _score_coordinator({"power_consumption_hp": 2.0, "thermal_power_flow_sensor": 3.0})
    score, active, _unknown = module.health_score(coordinator)
    assert score == 90
    assert active == ["health_low_cop"]


def test_health_score_sensor_publishes_score_and_top_issues() -> None:
    coordinator = MagicMock()
    coordinator.config_entry.entry_id = "entry"
    coordinator.data = {"power_consumption_hp": 2.0, "thermal_power_flow_sensor": 5.0}
    coordinator.poll_statistics.consecutive_failures = 0
    coordinator.last_update_success = True
    coordinator.unused_registers = frozenset()
    sensor = module.health_score_entities(coordinator)[0]
    assert sensor.native_value == 100
    attrs = sensor.extra_state_attributes
    assert attrs["top_issues"] == []
    assert attrs["write_actions"] is False
    coordinator.async_write_register.assert_not_called()


# ---------------------------------------------------------------------------
# Seasonal checks over the energy ledger
# ---------------------------------------------------------------------------


def _standby_day(power_w: float, hours: float = 24.0) -> DayRecord:
    return DayRecord(hours=hours, standby_hours=hours, standby_electrical_kwh=power_w * hours / 1000.0)


def _season_day(mean_c: float, electrical: float, thermal: float) -> DayRecord:
    return DayRecord(
        hours=24.0,
        electrical_kwh=electrical,
        thermal_kwh=thermal,
        outdoor_hours=18.0,
        outdoor_temp_hours=mean_c * 18.0,
    )


def _stats_coordinator(stats: EnergyStatistics) -> SimpleNamespace:
    return SimpleNamespace(
        data={"power_consumption_hp": 2.0},
        poll_statistics=SimpleNamespace(consecutive_failures=0),
        last_update_success=True,
        unused_registers=frozenset(),
        energy_statistics=stats,
    )


def _season_ledger_records() -> tuple[list, list]:
    """Current season clearly worse than the previous one, bin 2 (4 °C)."""
    today = module.date(2026, 12, 26)
    current = [(today - timedelta(days=offset), _season_day(4.0, 0.9, 3.0)) for offset in range(1, 15)]
    previous = [(module.date(2026, 1, 10 + offset), _season_day(4.0, 0.75, 3.0)) for offset in range(14)]
    return current, previous


def _fake_stats_ledger(current: list, previous: list, *, heater_supported: bool = True) -> SimpleNamespace:
    """A ledger whose season records are fixed dates, immune to the wall clock."""
    ledger = SimpleNamespace(
        today=lambda now=None: module.date(2026, 12, 26),
        day_records=lambda start, end: [],
        season_records=lambda now=None: current,
        previous_season_records=lambda now=None: previous,
    )
    return SimpleNamespace(ledger=ledger, heater_energy_supported=heater_supported)


def test_standby_power_rise_check_verdicts() -> None:
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30, min_period_energy_kwh=0.0)
    today = stats.ledger.today()
    days = {today - timedelta(days=offset): _standby_day(20.0) for offset in range(8, 38)}
    days.update({today - timedelta(days=offset): _standby_day(30.0) for offset in range(1, 6)})
    stats.ledger._days = days
    coordinator = _stats_coordinator(stats)

    assert module._standby_power_risen(coordinator, None) is True

    # A flat standby power is no rise.
    flat = EnergyStatistics(SimpleNamespace(), "entry", 30, min_period_energy_kwh=0.0)
    flat.ledger._days = {today - timedelta(days=offset): _standby_day(20.0) for offset in range(8, 38)}
    flat.ledger._days.update({today - timedelta(days=offset): _standby_day(20.0) for offset in range(1, 6)})
    assert module._standby_power_risen(_stats_coordinator(flat), None) is False

    # Too few standby days in one window: no verdict.
    young = EnergyStatistics(SimpleNamespace(), "entry", 30, min_period_energy_kwh=0.0)
    young.ledger._days = {today - timedelta(days=offset): _standby_day(30.0) for offset in range(1, 6)}
    assert module._standby_power_risen(_stats_coordinator(young), None) is None


def test_heater_on_mild_days_check_verdicts() -> None:
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30, min_period_energy_kwh=0.0)
    today = stats.ledger.today()
    mild = DayRecord(
        hours=24.0,
        outdoor_hours=18.0,
        outdoor_temp_hours=6.0 * 18.0,
        heater_kwh=1.5,
        heater_hours=5.0,
    )
    stats.ledger._days = {today - timedelta(days=offset): DayRecord(**mild.to_dict()) for offset in range(1, 4)}
    stats._heater_supported = True
    coordinator = _stats_coordinator(stats)
    assert module._heater_runs_on_mild_days(coordinator, None) is True

    # Without heater support the check stays silent.
    stats._heater_supported = False
    assert module._heater_runs_on_mild_days(coordinator, None) is None
    stats._heater_supported = True

    # Below three mild days there is no verdict.
    stats.ledger._days = {today - timedelta(days=offset): DayRecord(**mild.to_dict()) for offset in range(1, 3)}
    assert module._heater_runs_on_mild_days(coordinator, None) is None

    # A healthy plant (no heater work on mild days) is fine.
    quiet = DayRecord(hours=24.0, outdoor_hours=18.0, outdoor_temp_hours=6.0 * 18.0, heater_hours=2.0)
    stats.ledger._days = {today - timedelta(days=offset): DayRecord(**quiet.to_dict()) for offset in range(1, 4)}
    assert module._heater_runs_on_mild_days(coordinator, None) is False


def test_season_efficiency_drop_check_verdicts() -> None:
    current, previous = _season_ledger_records()
    stats = _fake_stats_ledger(current, previous)
    coordinator = SimpleNamespace(energy_statistics=stats)
    assert module._efficiency_below_previous_season(coordinator, None) is True

    # Previous season no worse: no problem.
    better = _fake_stats_ledger(previous, previous)
    assert module._efficiency_below_previous_season(SimpleNamespace(energy_statistics=better), None) is False

    # Too little overlapping data: no verdict.
    short = _fake_stats_ledger(current[:5], previous)
    assert module._efficiency_below_previous_season(SimpleNamespace(energy_statistics=short), None) is None


def test_dhw_efficiency_drop_check_verdicts() -> None:
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30, min_period_energy_kwh=0.0)
    today = stats.ledger.today()
    dhw_today = DayRecord(hours=24.0, dhw_electrical_kwh=15.0, dhw_thermal_kwh=30.0)  # COP 2.0
    dhw_year_ago = DayRecord(hours=24.0, dhw_electrical_kwh=12.0, dhw_thermal_kwh=48.0)  # COP 4.0
    stats.ledger._days = {
        today - timedelta(days=1): dhw_today,
        today - timedelta(days=380): dhw_year_ago,
    }
    coordinator = _stats_coordinator(stats)
    # 50 % below last year: a real drop.
    assert module._dhw_efficiency_below_last_year(coordinator, None) is True

    # Same COP both years: fine.
    stats.ledger._days = {
        today - timedelta(days=1): dhw_today,
        today - timedelta(days=380): DayRecord(hours=24.0, dhw_electrical_kwh=15.0, dhw_thermal_kwh=30.0),
    }
    assert module._dhw_efficiency_below_last_year(coordinator, None) is False

    # No data from last year: no verdict.
    stats.ledger._days = {today - timedelta(days=1): dhw_today}
    assert module._dhw_efficiency_below_last_year(coordinator, None) is None


def test_seasonal_checks_stay_conservative_without_a_ledger() -> None:
    coordinator = SimpleNamespace(data={}, poll_statistics=SimpleNamespace(consecutive_failures=0))
    assert module._standby_power_risen(coordinator, None) is None
    assert module._heater_runs_on_mild_days(coordinator, None) is None
    assert module._efficiency_below_previous_season(coordinator, None) is None
    assert module._dhw_efficiency_below_last_year(coordinator, None) is None
    # A statistics object without a ledger keeps every check conservative.
    naked = SimpleNamespace(energy_statistics=SimpleNamespace())
    assert module._standby_power_risen(naked, None) is None
    assert module._dhw_efficiency_below_last_year(naked, None) is None


def test_seasonal_checks_publish_evidence_attributes() -> None:
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30, min_period_energy_kwh=0.0)
    today = stats.ledger.today()
    days: dict = {today - timedelta(days=offset): _standby_day(20.0) for offset in range(8, 38)}
    # The five recent days carry the risen standby power AND the mild-day
    # heater work in one record each — the ledger keeps one record per day.
    recent = DayRecord(
        hours=24.0,
        standby_hours=24.0,
        standby_electrical_kwh=30.0 * 24.0 / 1000.0,
        outdoor_hours=18.0,
        outdoor_temp_hours=6.0 * 18.0,
        heater_kwh=1.5,
        heater_hours=5.0,
    )
    days.update({today - timedelta(days=offset): DayRecord(**recent.to_dict()) for offset in range(1, 6)})
    stats.ledger._days = days
    stats._heater_supported = True
    current, previous = _season_ledger_records()
    stats.ledger.season_records = lambda now=None: current
    stats.ledger.previous_season_records = lambda now=None: previous
    coordinator = MagicMock()
    coordinator.config_entry.entry_id = "entry"
    coordinator.data = {"power_consumption_hp": 2.0}
    coordinator.poll_statistics.consecutive_failures = 0
    coordinator.last_update_success = True
    coordinator.unused_registers = frozenset()
    coordinator.energy_statistics = stats

    checks = {sensor._check.key: sensor for sensor in module.health_binary_entities(coordinator)}

    from unittest.mock import patch

    with patch.object(module, "standby_trend", wraps=module.standby_trend) as trend:
        assert checks["health_standby_power_rise"].is_on is True
        standby = checks["health_standby_power_rise"].extra_state_attributes
        trend.assert_called_once()
    assert standby["recent_power_w"] == 30.0
    assert standby["reference_power_w"] == 20.0
    assert standby["recent_days"] == 5
    assert standby["reference_days"] == 30
    assert standby["recent_window_days"] == 7
    assert standby["reference_window_days"] == 30

    heater = checks["health_heater_on_mild_days"].extra_state_attributes
    assert heater["heater_kwh"] == pytest.approx(7.5)
    assert heater["mild_days"] == 5
    assert heater["mild_from_c"] == 5.0
    assert heater["limit_kwh"] == 2.0

    efficiency = checks["health_efficiency_drop"].extra_state_attributes
    assert efficiency["compared_days"] == 14
    assert efficiency["compared_electrical_kwh"] == pytest.approx(12.6)
    assert efficiency["drop_percent"] == pytest.approx((1.0 - 10.5 / 12.6) * 100.0, rel=1e-6)

    dhw = checks["health_dhw_efficiency_drop"].extra_state_attributes
    assert dhw["window_days"] == 30

    # Established checks without evidence keep their empty attribute dict.
    assert checks["health_low_cop"].extra_state_attributes == {}


def test_seasonal_check_weights_deduct_from_the_score() -> None:
    current, previous = _season_ledger_records()
    stats = _fake_stats_ledger(current, previous)
    coordinator = MagicMock()
    coordinator.data = {"power_consumption_hp": 2.0}
    coordinator.poll_statistics.consecutive_failures = 0
    coordinator.last_update_success = True
    coordinator.unused_registers = frozenset()
    coordinator.energy_statistics = stats
    score, active, _unknown = module.health_score(coordinator)
    assert active == ["health_efficiency_drop"]
    assert score == 85

    score_sensor = module.health_score_entities(coordinator)[0]
    assert score_sensor.extra_state_attributes["top_issues"] == ["Efficiency below the previous season"]


def test_seasonal_checks_stay_unknown_and_evidence_stays_empty_while_statistics_are_absent() -> None:
    coordinator = MagicMock()
    coordinator.config_entry.entry_id = "entry"
    coordinator.data = {"power_consumption_hp": 2.0}
    coordinator.poll_statistics.consecutive_failures = 0
    coordinator.last_update_success = True
    coordinator.unused_registers = frozenset()
    coordinator.energy_statistics = None
    checks = {sensor._check.key: sensor for sensor in module.health_binary_entities(coordinator)}
    for key in (
        "health_standby_power_rise",
        "health_heater_on_mild_days",
        "health_efficiency_drop",
        "health_dhw_efficiency_drop",
    ):
        # Without the statistics package every seasonal verdict stays unknown
        # and every evidence attribute stays empty — never silently healthy.
        assert checks[key].is_on is None
        assert checks[key].extra_state_attributes == {}


def test_a_heater_capable_plant_without_a_ledger_stays_unknown() -> None:
    coordinator = MagicMock()
    coordinator.config_entry.entry_id = "entry"
    coordinator.data = {"power_consumption_hp": 2.0}
    coordinator.poll_statistics.consecutive_failures = 0
    coordinator.last_update_success = True
    coordinator.unused_registers = frozenset()
    coordinator.energy_statistics = SimpleNamespace(heater_energy_supported=True)
    checks = {sensor._check.key: sensor for sensor in module.health_binary_entities(coordinator)}
    assert checks["health_heater_on_mild_days"].is_on is None
    assert checks["health_heater_on_mild_days"].extra_state_attributes == {}


def test_other_checks_are_unknown_while_communication_has_failed() -> None:
    coordinator = _score_coordinator({"power_consumption_hp": 2.0, "thermal_power_flow_sensor": 3.0}, failures=3)
    coordinator.last_update_success = False
    score, active, unknown = module.health_score(coordinator)
    assert score == 50
    assert active == ["health_communication"]
    # The stale snapshot is not evaluated while the last update failed — the
    # low-COP check would have flagged this data with a working connection.
    assert unknown == [check.key for check in module.HEALTH_CHECKS if check.key != "health_communication"]


def test_health_binary_sensor_availability_requires_a_verdict() -> None:
    coordinator = MagicMock()
    coordinator.config_entry.entry_id = "entry"
    coordinator.data = {}
    coordinator.poll_statistics.consecutive_failures = 3
    coordinator.last_update_success = False
    checks = {sensor._check.key: sensor for sensor in module.health_binary_entities(coordinator)}
    communication = checks["health_communication"]
    low_cop = checks["health_low_cop"]
    assert communication.is_on is True
    assert communication.available is True
    # While the update failed the stale snapshot checks stay unknown and unavailable.
    assert low_cop.is_on is None
    assert low_cop.available is False
    # With updates working, an unanswered check stays unavailable while an
    # answered one is available.
    coordinator.last_update_success = True
    assert low_cop.is_on is None
    assert low_cop.available is False
    coordinator.data = {"power_consumption_hp": 2.0, "thermal_power_flow_sensor": 3.0}
    assert low_cop.is_on is True
    assert low_cop.available is True


def test_health_report_sensor_is_always_available_and_needs_a_verdict_or_snapshot() -> None:
    coordinator = MagicMock()
    coordinator.config_entry.entry_id = "entry"
    coordinator.data = {}
    coordinator.poll_statistics.consecutive_failures = 3
    coordinator.last_update_success = True
    report = module.health_report_entities(coordinator)[0]
    assert report.available is True
    # An active communication problem is reported even without a snapshot.
    assert report.native_value == "problem"
    # No problem and no snapshot: no verdict instead of a misleading "ok".
    coordinator.poll_statistics.consecutive_failures = 0
    assert report.native_value is None
    # A failed update reports the outage itself, or nothing while it is unclear.
    coordinator.poll_statistics.consecutive_failures = 3
    coordinator.last_update_success = False
    assert report.native_value == "problem"
    coordinator.poll_statistics.consecutive_failures = 0
    assert report.native_value is None


def test_health_score_sensor_availability_follows_the_score() -> None:
    healthy = _score_coordinator({"power_consumption_hp": 2.0, "thermal_power_flow_sensor": 5.0})
    sensor = module.health_score_entities(healthy)[0]
    assert sensor.native_value == 100
    assert sensor.available is True
    # Without data (and without problems) there is no score, so no availability.
    empty = _score_coordinator({})
    empty_sensor = module.health_score_entities(empty)[0]
    assert empty_sensor.native_value is None
    assert empty_sensor.available is False
    # A failed update also leaves the score undefined and the sensor unavailable.
    failing = _score_coordinator({"power_consumption_hp": 2.0, "thermal_power_flow_sensor": 3.0}, failures=3)
    failing.last_update_success = False
    failing_sensor = module.health_score_entities(failing)[0]
    assert failing_sensor.available is False


# ----------------------------------------------------------------------
# Checks over the daily plant history and the winter-readiness sensor
# ----------------------------------------------------------------------


def _history_coordinator(data, days: dict[int, HistoryDay] | None = None, options: dict | None = None):
    """A coordinator whose plant history holds ``days`` (offset -> record) before today."""
    today = module._history_today()
    history = PlantHistory(SimpleNamespace(), "entry", lambda key: None, expected_poll_interval=30)
    for offset, record in (days or {}).items():
        history._days[today - timedelta(days=offset)] = record
    coordinator = MagicMock()
    coordinator.config_entry.entry_id = "entry"
    coordinator.config_entry.options = options or {}
    coordinator.data = data
    coordinator.poll_statistics.consecutive_failures = 0
    coordinator.last_update_success = True
    coordinator.unused_registers = frozenset()
    coordinator.plant_history = history
    return coordinator


def _tank_day(top_bin: int = 50) -> HistoryDay:
    """A day whose tank top stood at ``top_bin`` °C all day."""
    bins = [0.0] * 101
    bins[top_bin] = 24.0 * 60.0
    return HistoryDay(observed_hours=24.0, dhw_hours=24.0, dhw_bins=bins)


def _history_checks(coordinator) -> dict:
    return {sensor._check.key: sensor for sensor in module.health_binary_entities(coordinator)}


def test_history_checks_stay_unknown_without_a_plant_history() -> None:
    coordinator = _score_coordinator({"power_consumption_hp": 2.0})
    assert isinstance(coordinator.plant_history, MagicMock)  # a mock is no history
    # Without the energy statistics there are no outdoor means to look up.
    assert module._outdoor_means(SimpleNamespace(), module._history_today()) == {}
    checks = _history_checks(coordinator)

    for key in ("health_legionella_hold", "health_recurrent_fault_flags"):
        assert checks[key].is_on is None
        assert checks[key].available is False
        assert checks[key].extra_state_attributes == {}
    assert "health_legionella_hold" not in module._HEALTH_CHECK_WEIGHTS
    assert "health_recurrent_fault_flags" in module._HEALTH_CHECK_WEIGHTS


def test_legionella_check_flags_a_week_without_the_hygiene_temperature() -> None:
    cold = {offset: _tank_day() for offset in range(1, 8)}
    coordinator = _history_coordinator({"dhw_temp_top": 50.0}, cold)
    sensor = _history_checks(coordinator)["health_legionella_hold"]

    assert sensor.is_on is True
    assert sensor.extra_state_attributes == {
        "threshold_c": 60.0,
        "hold_minutes": 10.0,
        "measurement_scope": "tank_top_only",
        "duration_basis": "daily_sum",
        "drinking_water_hygiene_assessed": False,
        "window_days": 7,
        "complete_days": 7,
        "best_day": None,  # nothing reached 60 °C, so no day is the best one
        "best_minutes": 0.0,
        "minutes_by_day": {
            (module._history_today() - timedelta(days=offset)).isoformat(): 0.0 for offset in range(1, 8)
        },
    }

    # One day that held 60 °C for twelve minutes clears the finding.
    hot = {**cold, 3: _tank_day()}
    hot[3].dhw_bins[50] = 0.0
    hot[3].dhw_bins[62] = 12.0
    assert _history_checks(_history_coordinator({"dhw_temp_top": 50.0}, hot))["health_legionella_hold"].is_on is False

    # Fewer than five complete days: no verdict.
    short = {offset: _tank_day() for offset in (1, 2, 3, 4)}
    assert _history_checks(_history_coordinator({}, short))["health_legionella_hold"].is_on is None


def test_legionella_check_clamps_the_options_to_their_ranges() -> None:
    days = {offset: _tank_day() for offset in range(1, 8)}
    days[2].dhw_bins = [0.0] * 101
    days[2].dhw_bins[70] = 30.0
    coordinator = _history_coordinator(
        {}, days, options={"legionella_temperature": 999.0, "legionella_hold_minutes": -5.0}
    )
    sensor = _history_checks(coordinator)["health_legionella_hold"]

    # Clamped to 75 °C, which the 70 °C day misses: the finding stays.
    assert sensor.is_on is True
    assert sensor.extra_state_attributes["threshold_c"] == 75.0
    assert sensor.extra_state_attributes["hold_minutes"] == 1.0

    coordinator = _history_coordinator(
        {}, days, options={"legionella_temperature": 70.0, "legionella_hold_minutes": 30.0}
    )
    assert _history_checks(coordinator)["health_legionella_hold"].is_on is False


def test_fault_flag_check_names_the_flag_and_its_outdoor_bands() -> None:
    days: dict[int, HistoryDay] = {}
    for offset in range(1, 31):
        record = HistoryDay(observed_hours=24.0, flag_hours={"fault_heat_source_pressure_switch": 24.0})
        if offset in (2, 9, 21):
            record.flag_starts["fault_heat_source_pressure_switch"] = 1
            record.flag_minutes["fault_heat_source_pressure_switch"] = 900.0
        days[offset] = record
    coordinator = _history_coordinator({}, days)
    # Without the energy ledger the bands stay unknown and the verdict stands.
    without_ledger = _history_checks(coordinator)["health_recurrent_fault_flags"]
    assert without_ledger.is_on is True
    assert without_ledger.extra_state_attributes["flags"]["fault_heat_source_pressure_switch"]["bands"] == {
        "unknown": 3
    }
    means = {2: -3.0, 9: 4.0}  # day 21 has no ledger record: band unknown

    def _records(start, end):
        # ``start`` is thirty days before today; the history keeps its days by
        # offset from today.
        records = []
        for index in range(30):
            mean = means.get(30 - index)
            records.append(
                (
                    start + timedelta(days=index),
                    SimpleNamespace(outdoor_temp_hours=mean * 24.0, outdoor_hours=24.0)
                    if mean is not None
                    else SimpleNamespace(outdoor_temp_hours=0.0, outdoor_hours=0.0),
                )
            )
        return records

    coordinator.energy_statistics = SimpleNamespace(ledger=SimpleNamespace(day_records=_records))
    sensor = _history_checks(coordinator)["health_recurrent_fault_flags"]

    assert sensor.is_on is True
    assert sensor.extra_state_attributes == {
        "window_days": 30,
        "observed_days": 30,
        "flag_observed_days": {"fault_heat_source_pressure_switch": 30},
        "starts_limit": 3,
        "flags": {
            "fault_heat_source_pressure_switch": {
                "starts": 3,
                "minutes": 2700.0,
                "bands": {"below_0": 1, "0_to_10": 1, "unknown": 1},
            }
        },
    }

    # Below the limit the check passes; with too few observed days it stays unknown.
    days[21].flag_starts.clear()
    assert _history_checks(coordinator)["health_recurrent_fault_flags"].is_on is False
    for record in days.values():
        record.observed_hours = 1.0
    assert _history_checks(coordinator)["health_recurrent_fault_flags"].is_on is None
    assert _history_checks(coordinator)["health_recurrent_fault_flags"].extra_state_attributes["flags"] != {}


def test_health_entities_never_write_for_the_history_checks() -> None:
    coordinator = _history_coordinator({"dhw_temp_top": 50.0}, {offset: _tank_day() for offset in range(1, 8)})
    for entity in (*module.health_binary_entities(coordinator), *module.health_report_entities(coordinator)):
        entity.is_on if hasattr(entity, "is_on") else entity.native_value
        _ = entity.extra_state_attributes
    coordinator.async_write_register.assert_not_called()


def test_winter_readiness_sensor_summarises_its_checks() -> None:
    cold_week = {offset: _tank_day() for offset in range(1, 8)}
    coordinator = _history_coordinator({"dhw_temp_top": 50.0, "dhw_setpoint": 48.0}, cold_week)
    sensor = module.health_report_entities(coordinator)[1]

    assert sensor.entity_description.device_class == "enum"
    assert sensor.entity_description.translation_key == "health_winter_readiness"
    assert sensor._attr_options == ["ok", "problem", "unknown"]
    assert sensor.native_value == "ok"
    attributes = sensor.extra_state_attributes
    assert attributes["problem_checks"] == []
    assert "health_legionella_hold" not in attributes["checks"]
    assert attributes["checks"]["health_communication"] is False
    assert attributes["checks"]["health_heater_on_mild_days"] is None
    assert attributes["evaluated_checks"] >= 3
    assert attributes["write_actions"] is False
    assert set(attributes["checks"]) == set(module._WINTER_CHECKS)

    # The tank observation does not influence winter readiness.
    coordinator.plant_history._days[module._history_today() - timedelta(days=1)].dhw_bins[62] = 12.0
    assert sensor.native_value == "ok"
    assert sensor.extra_state_attributes["problem_checks"] == []
    unknown = sensor.extra_state_attributes["unknown_checks"]
    # The alarm history is not attached and seven history days are fewer than
    # the fault-flag check needs; the tank observation is separate.
    assert {"health_recurrent_alarms", "health_recurrent_fault_flags"} <= set(unknown)
    assert "health_legionella_hold" not in unknown
    assert "health_communication" not in unknown

    # A real communication failure still makes the readiness check fail.
    coordinator.poll_statistics.consecutive_failures = 3
    assert sensor.native_value == "problem"
    assert sensor.extra_state_attributes["problem_checks"] == ["health_communication"]

    # Without a history and without a snapshot only the communication check has a verdict.
    bare = MagicMock()
    bare.config_entry.entry_id = "entry"
    bare.config_entry.options = {}
    bare.data = {}
    bare.poll_statistics.consecutive_failures = 0
    bare.last_update_success = True
    assert module.health_report_entities(bare)[1].native_value == "unknown"


def test_tank_top_observation_is_not_a_plant_health_or_hygiene_verdict() -> None:
    cold = {offset: _tank_day() for offset in range(1, 8)}
    coordinator = _history_coordinator({"dhw_temp_top": 50.0, "dhw_setpoint": 48.0}, cold)
    sensor = _history_checks(coordinator)["health_legionella_hold"]
    assert sensor.is_on is True
    assert sensor.entity_description.device_class is None
    assert sensor.extra_state_attributes["drinking_water_hygiene_assessed"] is False
    assert module.health_score(coordinator)[0] == 100
    report, winter = module.health_report_entities(coordinator)
    assert report.native_value == winter.native_value == "ok"
    assert "health_legionella_hold" not in report.extra_state_attributes["active_checks"]
    assert "health_legionella_hold" not in report.extra_state_attributes["finding_classes"]
    # The histogram sums intervals at different times of day; this is not a continuous hold.
    cold[3].dhw_bins[50] -= 10.0
    cold[3].dhw_bins[60] = 6.0
    cold[3].dhw_bins[61] = 4.0
    assert sensor.is_on is False
    assert sensor.extra_state_attributes["best_minutes"] == 10.0
    assert sensor.extra_state_attributes["duration_basis"] == "daily_sum"
