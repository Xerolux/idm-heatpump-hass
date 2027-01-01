"""Tests for the trends and comparisons over the energy ledger's day records."""

from __future__ import annotations

import random
from dataclasses import replace
from datetime import date, timedelta

import pytest

from custom_components.idm_heatpump.energy_ledger import DayRecord
from custom_components.idm_heatpump.energy_trends import (
    dhw_efficiency_drop,
    efficiency_drop,
    energy_bridge,
    mild_day_heater,
    standby_trend,
)

TODAY = date(2026, 12, 26)


def _standby_record(power_w: float, hours: float = 24.0) -> DayRecord:
    """A day that stood still for ``hours`` at ``power_w``."""
    return DayRecord(hours=hours, standby_hours=hours, standby_electrical_kwh=power_w * hours / 1000.0)


def _mild_record(
    mean_c: float,
    heater_kwh: float = 0.0,
    heater_hours: float = 5.0,
    outdoor_hours: float = 18.0,
) -> DayRecord:
    """A day with an outdoor mean, optional backup-heater work."""
    return DayRecord(
        hours=24.0,
        outdoor_hours=outdoor_hours,
        outdoor_temp_hours=mean_c * outdoor_hours,
        heater_kwh=heater_kwh,
        heater_hours=heater_hours,
    )


def _season_record(mean_c: float, electrical: float, thermal: float, outdoor_hours: float = 18.0) -> DayRecord:
    """One heating day of a season with its energies and outdoor coverage."""
    return DayRecord(
        hours=24.0,
        electrical_kwh=electrical,
        thermal_kwh=thermal,
        outdoor_hours=outdoor_hours,
        outdoor_temp_hours=mean_c * outdoor_hours,
    )


def _dhw_record(dhw_electrical: float, dhw_thermal: float) -> DayRecord:
    """One day of pure hot-water charging."""
    return DayRecord(hours=24.0, dhw_electrical_kwh=dhw_electrical, dhw_thermal_kwh=dhw_thermal)


# ----------------------------------------------------------------------
# Standby trend
# ----------------------------------------------------------------------


def test_standby_trend_flags_a_rise_at_exactly_both_thresholds() -> None:
    records: list[tuple[date, DayRecord]] = []
    for offset in range(8, 38):  # 30 reference days at 20 W
        records.append((TODAY - timedelta(days=offset), _standby_record(20.0)))
    for offset in range(1, 6):  # 5 recent days at 30 W: +50 % and +10 W
        records.append((TODAY - timedelta(days=offset), _standby_record(30.0)))

    trend = standby_trend(records, today=TODAY)

    assert trend.recent_power_w == pytest.approx(30.0)
    assert trend.reference_power_w == pytest.approx(20.0)
    assert trend.recent_days == 5
    assert trend.reference_days == 30
    assert trend.risen is True


def test_standby_trend_needs_both_the_ratio_and_the_watt_gap() -> None:
    records: list[tuple[date, DayRecord]] = []
    for offset in range(8, 38):
        records.append((TODAY - timedelta(days=offset), _standby_record(20.0)))
    for offset in range(1, 6):
        records.append((TODAY - timedelta(days=offset), _standby_record(29.9)))
    # +49.5 % is short of both the ratio and the 10 W gap.
    assert standby_trend(records, today=TODAY).risen is False

    small = [(TODAY - timedelta(days=offset), _standby_record(4.0)) for offset in range(8, 38)]
    small += [(TODAY - timedelta(days=offset), _standby_record(6.0)) for offset in range(1, 6)]
    # Exactly the ratio but only a 2 W gap: not a rise.
    assert standby_trend(small, today=TODAY).risen is False


def test_standby_trend_is_conservative_below_five_days_per_window() -> None:
    reference = [(TODAY - timedelta(days=offset), _standby_record(20.0)) for offset in range(8, 38)]
    # Four qualifying recent days: too few, even with a large rise.
    four_recent = reference + [(TODAY - timedelta(days=offset), _standby_record(60.0)) for offset in range(1, 5)]
    trend = standby_trend(four_recent, today=TODAY)
    assert trend.risen is None
    assert trend.recent_days == 4
    assert trend.reference_days == 30

    # Four qualifying reference days.
    four_reference = [(TODAY - timedelta(days=offset), _standby_record(20.0)) for offset in range(8, 12)]
    five_recent = four_reference + [(TODAY - timedelta(days=offset), _standby_record(60.0)) for offset in range(1, 6)]
    assert standby_trend(five_recent, today=TODAY).risen is None


def test_standby_trend_counts_only_real_standby_days_and_skips_today() -> None:
    records: list[tuple[date, DayRecord]] = [
        (TODAY - timedelta(days=offset), _standby_record(20.0)) for offset in range(8, 38)
    ]
    for offset in range(1, 8):
        if offset == 2:
            # 3.9 h of standby is not a standby day.
            records.append((TODAY - timedelta(days=2), _standby_record(500.0, hours=3.9)))
        else:
            records.append((TODAY - timedelta(days=offset), _standby_record(20.0)))
    # Today is never in a window.
    records.append((TODAY, _standby_record(500.0)))
    trend = standby_trend(records, today=TODAY)
    assert trend.recent_days == 6
    assert trend.reference_days == 30
    assert trend.risen is False


def test_standby_trend_on_empty_and_unsorted_input() -> None:
    trend = standby_trend([], today=TODAY)
    assert trend.recent_power_w is None
    assert trend.reference_power_w is None
    assert trend.recent_days == 0
    assert trend.reference_days == 0
    assert trend.risen is None

    records: list[tuple[date, DayRecord]] = []
    for offset in range(8, 38):
        records.append((TODAY - timedelta(days=offset), _standby_record(20.0)))
    for offset in range(1, 6):
        records.append((TODAY - timedelta(days=offset), _standby_record(30.0)))
    shuffled = list(records)
    random.Random(7).shuffle(shuffled)
    assert standby_trend(shuffled, today=TODAY).risen is True


# ----------------------------------------------------------------------
# Backup heater on mild days
# ----------------------------------------------------------------------


def test_mild_day_heater_sums_only_mild_days_and_flags_above_two_kwh() -> None:
    records: list[tuple[date, DayRecord]] = [
        (TODAY - timedelta(days=1), _mild_record(6.0, heater_kwh=0.8)),
        (TODAY - timedelta(days=2), _mild_record(5.0, heater_kwh=0.6)),
        (TODAY - timedelta(days=3), _mild_record(7.5, heater_kwh=0.7)),
        # A cold day and a warm day without heater time carry nothing in.
        (TODAY - timedelta(days=4), _mild_record(-2.0, heater_kwh=4.0)),
        (TODAY - timedelta(days=5), _mild_record(8.0, heater_hours=0.0)),
    ]

    result = mild_day_heater(records, today=TODAY)

    assert result.mild_days == 3
    assert result.heater_kwh == pytest.approx(2.1)
    assert result.problem is True


def test_mild_day_heater_boundary_at_two_kwh_and_three_days() -> None:
    two_days = [(TODAY - timedelta(days=1), _mild_record(6.0, heater_kwh=1.0))]
    two_days.append((TODAY - timedelta(days=2), _mild_record(6.0, heater_kwh=0.99)))
    result = mild_day_heater(two_days, today=TODAY)
    # 2.99 mild days: the verdict stays open below three mild days.
    assert result.mild_days == 2
    assert result.problem is None
    assert result.heater_kwh == pytest.approx(1.99)

    three_days = two_days + [(TODAY - timedelta(days=3), _mild_record(6.0, heater_kwh=0.01))]
    result = mild_day_heater(three_days, today=TODAY)
    assert result.mild_days == 3
    # Exactly 2 kWh is already a problem.
    assert result.heater_kwh == pytest.approx(2.0)
    assert result.problem is True

    below = two_days + [(TODAY - timedelta(days=3), _mild_record(6.0, heater_kwh=0.005))]
    assert mild_day_heater(below, today=TODAY).problem is False


def test_mild_day_heater_needs_warm_enough_fully_observed_days() -> None:
    records: list[tuple[date, DayRecord]] = [
        # 4.9 °C is below the mild threshold.
        (TODAY - timedelta(days=1), _mild_record(4.9, heater_kwh=3.0)),
        # 17.9 h of outdoor coverage is not enough for a valid mean.
        (TODAY - timedelta(days=2), _mild_record(9.0, heater_kwh=3.0, outdoor_hours=17.9)),
        # Zero heater time is not heater work.
        (TODAY - timedelta(days=3), _mild_record(9.0, heater_hours=0.0, heater_kwh=3.0)),
    ]
    result = mild_day_heater(records, today=TODAY)
    assert result.mild_days == 0
    assert result.heater_kwh == 0.0
    assert result.problem is None


def test_mild_day_heater_looks_only_at_the_seven_days_before_today() -> None:
    records = [(TODAY - timedelta(days=8), _mild_record(9.0, heater_kwh=9.0))]
    result = mild_day_heater(records, today=TODAY)
    assert result.mild_days == 0
    assert result.heater_kwh == 0.0
    assert result.problem is None


# ----------------------------------------------------------------------
# Season-to-season efficiency drop
# ----------------------------------------------------------------------


def test_efficiency_drop_flags_a_real_drop() -> None:
    # Bin 2 (4 °C mean): previous season 0.75 kWh/kWh, current 0.9 kWh/kWh.
    current = [(TODAY - timedelta(days=offset), _season_record(4.0, 0.9, 3.0)) for offset in range(1, 15)]
    previous = [(TODAY - timedelta(days=offset), _season_record(4.0, 0.75, 3.0)) for offset in range(1, 15)]

    result = efficiency_drop(current, previous)

    assert result.compared_days == 14
    assert result.compared_electrical_kwh == pytest.approx(12.6)
    assert result.drop_percent == pytest.approx((1.0 - 10.5 / 12.6) * 100.0, rel=1e-6)
    assert result.problem is True


def test_efficiency_drop_thresholds() -> None:
    def _season(electric_per_kwh_heat: float, days: int = 14) -> list[tuple[date, DayRecord]]:
        return [
            (TODAY - timedelta(days=offset), _season_record(4.0, electric_per_kwh_heat * 1.0, 1.0))
            for offset in range(1, days + 1)
        ]

    # Exactly 15 %: expected 0.85 kWh per used kWh.
    at_threshold = efficiency_drop(_season(1.0), _season(0.85))
    assert at_threshold.drop_percent == pytest.approx(15.0, abs=1e-6)
    assert at_threshold.problem is True

    # 14.9 % sits in the dead band: no verdict.
    between = efficiency_drop(_season(1.0), _season(0.851))
    assert between.drop_percent == pytest.approx(14.9, abs=0.05)
    assert between.problem is None

    # 9.9 %: below the off threshold.
    below = efficiency_drop(_season(1.0), _season(0.901))
    assert below.drop_percent == pytest.approx(9.9, abs=0.05)
    assert below.problem is False

    # A negative drop (the plant got better) is not a problem.
    better = efficiency_drop(_season(0.9), _season(1.0))
    assert better.problem is False


def test_efficiency_drop_gates_on_days_and_energies() -> None:
    current = [(TODAY - timedelta(days=offset), _season_record(4.0, 0.9, 3.0)) for offset in range(1, 15)]
    previous = [(TODAY - timedelta(days=offset), _season_record(4.0, 0.75, 3.0)) for offset in range(1, 15)]
    # 13 compared days: below the 14-day gate.
    short = efficiency_drop(current[1:], previous)
    assert short.problem is None
    assert short.compared_days == 13

    # 13 days is exactly at the gate when the minimum is lowered.
    relaxed = efficiency_drop(current[1:], previous, min_days=13)
    assert relaxed.problem is True

    # Compared electricity below 10 kWh.
    tiny = efficiency_drop(
        current,
        [(TODAY - timedelta(days=offset), _season_record(4.0, 0.075, 0.3)) for offset in range(1, 15)],
    )
    assert tiny.compared_electrical_kwh == pytest.approx(12.6)
    assert tiny.problem is None

    # Previous season with less than 10 kWh of heat behind the overlapping bins.
    thin_previous = efficiency_drop(
        current,
        [(TODAY - timedelta(days=offset), _season_record(4.0, 0.02, 0.5)) for offset in range(1, 15)],
    )
    assert thin_previous.problem is None


def test_efficiency_drop_ignores_bins_present_on_one_side_only() -> None:
    current = [(TODAY - timedelta(days=offset), _season_record(4.0, 0.9, 3.0)) for offset in range(1, 15)]
    current += [(TODAY - timedelta(days=offset), _season_record(12.0, 5.0, 2.0)) for offset in range(20, 27)]
    previous = [(TODAY - timedelta(days=offset), _season_record(4.0, 0.75, 3.0)) for offset in range(1, 15)]
    previous += [(TODAY - timedelta(days=offset), _season_record(2.5, 5.0, 2.0)) for offset in range(20, 27)]

    result = efficiency_drop(current, previous)

    assert result.compared_days == 14
    assert result.compared_electrical_kwh == pytest.approx(12.6)
    assert result.drop_percent == pytest.approx((1.0 - 10.5 / 12.6) * 100.0, rel=1e-6)
    assert result.problem is True


def test_efficiency_drop_without_usable_input() -> None:
    result = efficiency_drop([], [])
    assert result.drop_percent is None
    assert result.compared_days == 0
    assert result.compared_electrical_kwh == 0.0
    assert result.problem is None

    # Days without outdoor coverage or operating hours never enter a bin.
    no_outdoor = [(TODAY, DayRecord(hours=24.0, electrical_kwh=5.0, thermal_kwh=5.0))]
    result = efficiency_drop(no_outdoor, no_outdoor)
    assert result.compared_days == 0
    assert result.problem is None

    # Unsorted input is tolerated.
    current = [(TODAY - timedelta(days=offset), _season_record(4.0, 0.9, 3.0)) for offset in range(1, 15)]
    previous = [(TODAY - timedelta(days=offset), _season_record(4.0, 0.75, 3.0)) for offset in range(1, 15)]
    shuffled_current = list(current)
    random.Random(11).shuffle(shuffled_current)
    shuffled_previous = list(previous)
    random.Random(3).shuffle(shuffled_previous)
    result = efficiency_drop(shuffled_current, shuffled_previous)
    assert result.problem is True


# ----------------------------------------------------------------------
# Hot-water efficiency against last year
# ----------------------------------------------------------------------


def test_dhw_efficiency_drop_compares_shifted_one_year_windows() -> None:
    today = date(2027, 3, 10)
    records = [
        # Current window (30 days before today).
        (today - timedelta(days=1), _dhw_record(15.0, 45.0)),
        # Previous window: the same days one year earlier.
        (date(2026, 3, 1), _dhw_record(12.0, 42.0)),
    ]

    result = dhw_efficiency_drop(records, today=today)

    assert result.current_cop == pytest.approx(3.0)
    assert result.previous_cop == pytest.approx(3.5)
    assert result.drop_percent == pytest.approx((1.0 - 3.0 / 3.5) * 100.0, abs=0.1)
    assert result.problem is False


def test_dhw_efficiency_drop_flags_a_drop_of_15_percent() -> None:
    today = date(2027, 1, 15)
    records = [
        (today - timedelta(days=1), _dhw_record(10.0, 30.0)),
        (date(2026, 1, 2), _dhw_record(12.0, 48.0)),
    ]

    result = dhw_efficiency_drop(records, today=today)

    assert result.current_cop == pytest.approx(3.0)
    assert result.previous_cop == pytest.approx(4.0)
    assert result.drop_percent == pytest.approx(25.0)
    assert result.problem is True


def test_dhw_efficiency_drop_needs_both_sides_with_enough_energy() -> None:
    today = date(2027, 1, 15)
    # Current side below the 10 kWh minimum.
    result = dhw_efficiency_drop([(today - timedelta(days=1), _dhw_record(9.9, 30.0))], today=today)
    assert result.current_cop is None
    assert result.previous_cop is None
    assert result.drop_percent is None
    assert result.problem is None

    # Zero thermal energy on the previous side.
    result = dhw_efficiency_drop(
        [
            (today - timedelta(days=1), _dhw_record(10.0, 30.0)),
            (date(2026, 1, 2), _dhw_record(10.0, 0.0)),
        ],
        today=today,
    )
    assert result.problem is None

    # Empty input.
    assert dhw_efficiency_drop([], today=today).problem is None


def test_dhw_efficiency_drop_shifts_february_29_into_the_previous_year() -> None:
    today = date(2028, 3, 30)
    # Current window [2028-02-29, 2028-03-30); shifted: [2027-02-28, 2027-03-30).
    records = [
        (date(2028, 3, 1), _dhw_record(10.0, 30.0)),
        (date(2027, 2, 28), _dhw_record(10.0, 40.0)),
        # A decoy just outside the shifted window must not leak in.
        (date(2027, 2, 27), _dhw_record(100.0, 0.0)),
    ]

    result = dhw_efficiency_drop(records, today=today)

    assert result.current_cop == pytest.approx(3.0)
    assert result.previous_cop == pytest.approx(4.0)
    assert result.drop_percent == pytest.approx(25.0)
    assert result.problem is True


# ----------------------------------------------------------------------
# Week-over-week energy bridge
# ----------------------------------------------------------------------


def _bridge_day(
    mean_c: float,
    *,
    heating_electrical: float = 0.0,
    heating_thermal: float = 0.0,
    dhw_electrical: float = 0.0,
    dhw_thermal: float = 0.0,
    other_electrical: float = 0.0,
    hours: float = 24.0,
) -> DayRecord:
    """One complete day with its heating and hot-water energies."""
    return DayRecord(
        hours=hours,
        electrical_kwh=heating_electrical + dhw_electrical + other_electrical,
        heating_electrical_kwh=heating_electrical,
        heating_thermal_kwh=heating_thermal,
        dhw_electrical_kwh=dhw_electrical,
        dhw_thermal_kwh=dhw_thermal,
        outdoor_hours=hours,
        outdoor_temp_hours=mean_c * hours,
    )


def _two_weeks(previous: list[DayRecord], recent: list[DayRecord]) -> list[tuple[date, DayRecord]]:
    """The previous week and the recent week before ``TODAY``, plus a decoy today."""
    records = [(TODAY - timedelta(days=14 - i), record) for i, record in enumerate(previous)]
    records += [(TODAY - timedelta(days=7 - i), record) for i, record in enumerate(recent)]
    records.append((TODAY, _bridge_day(-20.0, other_electrical=1000.0)))
    random.Random(7).shuffle(records)
    return records


def test_energy_bridge_attributes_a_colder_week_to_the_weather() -> None:
    # 4 kWh of heat per degree day at a heating COP of 4; the colder week
    # needs 25 degree days instead of 15 per day, so 25 kWh instead of 15.
    result = energy_bridge(
        _two_weeks(
            [_bridge_day(5.0, heating_electrical=15.0, heating_thermal=60.0)] * 7,
            [_bridge_day(-5.0, heating_electrical=25.0, heating_thermal=100.0)] * 7,
        ),
        today=TODAY,
    )

    assert result.delta_kwh == pytest.approx(70.0)
    assert result.weather_kwh == pytest.approx(70.0)
    assert result.hot_water_kwh is None
    assert result.efficiency_kwh == pytest.approx(0.0)
    assert result.other_kwh == pytest.approx(0.0)
    assert result.recent_electrical_kwh == pytest.approx(175.0)
    assert result.previous_electrical_kwh == pytest.approx(105.0)
    assert result.degree_days_recent == pytest.approx(175.0)
    assert result.degree_days_previous == pytest.approx(105.0)


def test_energy_bridge_separates_efficiency_from_weather_and_hot_water() -> None:
    result = energy_bridge(
        _two_weeks(
            [_bridge_day(5.0, heating_electrical=15.0, heating_thermal=60.0, dhw_electrical=2.0, dhw_thermal=6.0)] * 7,
            [_bridge_day(-5.0, heating_electrical=30.0, heating_thermal=100.0, dhw_electrical=5.0, dhw_thermal=12.0)]
            * 7,
        ),
        today=TODAY,
    )

    # Weather explains 70 kWh (the colder week's degree days at the previous
    # efficiency), the changed hot-water demand 14 kWh (2 kWh more per day
    # expected at the previous hot-water COP), and efficiency 42 kWh (35 kWh
    # heating plus 7 kWh hot water beyond both expectations).
    assert result.delta_kwh == pytest.approx(126.0)
    assert result.weather_kwh == pytest.approx(70.0)
    assert result.hot_water_kwh == pytest.approx(14.0)
    assert result.efficiency_kwh == pytest.approx(42.0)
    assert result.other_kwh == pytest.approx(0.0)
    assert result.weather_kwh + result.hot_water_kwh + result.efficiency_kwh + result.other_kwh == pytest.approx(
        result.delta_kwh
    )


def test_energy_bridge_leaves_a_frost_free_week_wholly_in_the_remainder() -> None:
    result = energy_bridge(
        _two_weeks(
            [_bridge_day(20.0, other_electrical=3.0)] * 7,
            [_bridge_day(21.0, other_electrical=4.0)] * 7,
        ),
        today=TODAY,
    )

    assert result.delta_kwh == pytest.approx(7.0)
    assert result.weather_kwh is None
    assert result.hot_water_kwh is None
    assert result.efficiency_kwh == pytest.approx(0.0)
    assert result.other_kwh == pytest.approx(7.0)
    assert result.degree_days_recent == pytest.approx(0.0)


def test_energy_bridge_stays_silent_below_six_complete_days_per_window() -> None:
    short = [_bridge_day(0.0, other_electrical=1.0)] * 5 + [_bridge_day(0.0, other_electrical=1.0, hours=12.0)] * 2
    result = energy_bridge(_two_weeks([_bridge_day(5.0)] * 7, short), today=TODAY)

    assert result.delta_kwh is None
    assert result.weather_kwh is None
    assert result.other_kwh is None
    assert result.recent_electrical_kwh == pytest.approx(7.0)
    assert result.degree_days_recent == pytest.approx(100.0)

    assert energy_bridge([], today=TODAY).delta_kwh is None


def test_energy_bridge_missing_outdoor_data_does_not_invent_causes() -> None:
    day = _bridge_day(5.0, heating_electrical=15.0, heating_thermal=60.0)
    week = [day] * 6 + [replace(day, outdoor_hours=0.0, outdoor_temp_hours=0.0)]
    result = energy_bridge(_two_weeks(week, week), today=TODAY)
    assert result.delta_kwh == 0.0
    assert result.weather_kwh is None
    assert result.efficiency_kwh == 0.0
    assert result.other_kwh == 0.0
    assert result.degree_days_recent == result.degree_days_previous == 90.0


def test_energy_bridge_identical_mixed_heating_days_do_not_invent_causes() -> None:
    week = [_bridge_day(5.0, heating_thermal=60.0, heating_electrical=15.0)] * 6 + [_bridge_day(10.0)]
    result = energy_bridge(_two_weeks(week, week), today=TODAY)
    assert result.delta_kwh == result.weather_kwh == result.efficiency_kwh == result.other_kwh == 0.0


def test_energy_bridge_partial_window_keeps_unexplained_heating_in_remainder() -> None:
    day = _bridge_day(5.0, heating_thermal=60.0, heating_electrical=15.0)
    result = energy_bridge(_two_weeks([day] * 7, [day] * 6), today=TODAY)
    assert result.delta_kwh == -15.0
    assert result.weather_kwh is None
    assert result.efficiency_kwh == 0.0
    assert result.other_kwh == -15.0


def test_energy_bridge_missing_dhw_day_does_not_invent_demand_change() -> None:
    day = _bridge_day(20.0, dhw_electrical=2.0, dhw_thermal=8.0)
    for previous, recent, delta in (
        ([day] * 7, [day] * 6, -2.0),
        ([day] * 6, [day] * 7, 2.0),
        (
            [day] * 7,
            [day] * 6 + [replace(day, hours=12.0, dhw_electrical_kwh=1.0, dhw_thermal_kwh=4.0, electrical_kwh=1.0)],
            -1.0,
        ),
    ):
        result = energy_bridge(_two_weeks(previous, recent), today=TODAY)
        assert result.delta_kwh == delta
        assert result.hot_water_kwh is None
        assert result.efficiency_kwh == 0.0
        assert result.other_kwh == delta
