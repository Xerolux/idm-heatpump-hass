"""Tests for the advisor engine: producers, forecasts, windows, plan."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch
from zoneinfo import ZoneInfo

import pytest

from custom_components.idm_heatpump import advisor_engine as advisor_engine_module
from custom_components.idm_heatpump.advisor_analytics import AdvisorAnalytics
from custom_components.idm_heatpump.advisor_engine import (
    AdvisorEngine,
    advisor_forecast_loop,
    best_window,
    capacity_limit_finding,
    condensation_risk,
    dew_point_c,
    evaluate_score_warnings,
    forecast_summary,
    outdoor_sensor_offset,
    parse_hourly_temperatures,
    parse_price_hourly,
    parse_pv_hourly_kwh,
)
from custom_components.idm_heatpump.advisor_titles import TITLE_TEXTS
from custom_components.idm_heatpump.binary_sensor import async_setup_entry as async_setup_binary_sensors
from custom_components.idm_heatpump.const import HeatPumpStatus
from custom_components.idm_heatpump.predictive_advisor import (
    EVENT_IDM_ADVISOR_EFFICIENCY_WARNING,
    EVENT_IDM_ADVISOR_HEALTH_WARNING,
    PredictiveAdvisor,
    RecommendationCategory,
    RecommendationSeverity,
)
from custom_components.idm_heatpump.predictive_advisor_entities import (
    IdmAdvisorConfidenceSensor,
    IdmAdvisorCurveSensor,
    IdmAdvisorDhwWindowSensor,
    IdmAdvisorHeatDemandSensor,
    IdmAdvisorOperationReasonSensor,
    IdmAdvisorPlanSensor,
    predictive_advisor_anomaly_binary,
    predictive_advisor_producer_entities,
    runtime_advisor_engine,
)
from custom_components.idm_heatpump.sensor import async_setup_entry as async_setup_sensors

# Anchored to the real clock so the tests never decay: observation stages
# and status entities compare ``first_observed`` against ``datetime.now``,
# and a fixed past date flips those assertions one day after it is written.
# Floored to the hour: forecast parsing folds sub-hourly samples onto
# calendar hours, so the fixtures must sit on hour boundaries.
# Relative to the wall clock: the advisor lifecycle stages compare against
# the real now, so most tests seed their history from a moving T0. Tests that
# must not depend on the run time define their own fixed timestamps instead
# (issue #622).
T0 = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)


def _template_names(template: str) -> set[str]:
    """Placeholder names of one title template, for the key/value parity check."""
    from string import Formatter

    return {field for _, field, _, _ in Formatter().parse(template) if field}


def _day(offset: float) -> datetime:
    return T0 - timedelta(days=offset)


def _hour(offset: int) -> datetime:
    return T0 + timedelta(hours=offset)


def _iso(at: datetime) -> str:
    return at.isoformat()


_TEST_ZONE = ZoneInfo("Europe/Berlin")


def _pin_local_zone(monkeypatch: pytest.MonkeyPatch) -> None:
    """Render window times in a fixed zone, independent of the host clock."""
    monkeypatch.setattr(advisor_engine_module.dt_util, "as_local", lambda value: value.astimezone(_TEST_ZONE))


def _engine(
    data: dict[str, Any],
    *,
    circuits: tuple[str, ...] = ("a",),
    weather_entity: str | None = None,
    pv_forecast_entity: str | None = None,
    price_entity: str | None = None,
    starts_today: int = 12,
    dhw_share: float = 25.0,
    dhw_minutes: float | None = None,
) -> tuple[AdvisorEngine, PredictiveAdvisor, AdvisorAnalytics, MagicMock]:
    coordinator = MagicMock()
    coordinator.data = data
    coordinator.config_entry = SimpleNamespace(entry_id="entry1", options={})
    analysis: dict[str, Any] = {
        "compressor_starts_today": lambda: starts_today,
        "operating_share": lambda mode: dhw_share if mode == "dhw" else 0.0,
    }
    if dhw_minutes is not None:
        analysis["dhw_minutes_today"] = lambda now: dhw_minutes
    coordinator.operation_analysis = SimpleNamespace(**analysis)
    hass = MagicMock()
    advisor = PredictiveAdvisor(coordinator)
    advisor._first_observed = _day(8)  # stage: recommending
    analytics = AdvisorAnalytics(hass, "entry1")
    engine = AdvisorEngine(
        hass,
        coordinator,
        advisor,
        analytics,
        circuits=circuits,
        weather_entity=weather_entity,
        pv_forecast_entity=pv_forecast_entity,
        price_entity=price_entity,
    )
    return engine, advisor, analytics, coordinator


# ----------------------------------------------------------------------
# Pure forecast parsing and windows
# ----------------------------------------------------------------------


def test_parse_hourly_temperatures_filters_horizon_and_garbage() -> None:
    payload = [
        {"datetime": _iso(_hour(1)), "temperature": 5.0},
        {"datetime": _iso(_hour(2)), "temperature": 4.0},
        {"datetime": _iso(_hour(50)), "temperature": 1.0},  # beyond horizon
        {"datetime": "garbage", "temperature": 2.0},
        {"datetime": _iso(_hour(3)), "temperature": None},
        "nope",
    ]
    parsed = parse_hourly_temperatures(payload, T0)
    # Hour offsets from T0, not wall-clock hours: T0 follows the real clock.
    assert [((at - T0) // timedelta(hours=1), value) for at, value in parsed] == [(1, 5.0), (2, 4.0)]
    assert parse_hourly_temperatures("nope", T0) == []


def test_parse_pv_hourly_kwh_detailed_and_list_shapes() -> None:
    detailed = SimpleNamespace(attributes={"detailed_forecast": {_iso(_hour(1)): 1.5, _iso(_hour(2)): 2.0, "bad": 3.0}})
    parsed = parse_pv_hourly_kwh(detailed, T0)
    assert [round(value, 1) for _at, value in parsed] == [1.5, 2.0]

    solcast = SimpleNamespace(
        attributes={
            "forecast": [
                {"period_start": _iso(_hour(1)), "pv_estimate": 2.5},
                {"period_start": _iso(_hour(2)), "pv_estimate": 1.5},
            ]
        }
    )
    parsed = parse_pv_hourly_kwh(solcast, T0)
    assert [value for _at, value in parsed] == [2.5, 1.5]

    assert parse_pv_hourly_kwh(SimpleNamespace(attributes={}), T0) == []
    assert parse_pv_hourly_kwh(None, T0) == []
    # A list whose entries all fail to parse folds an empty grid.
    assert (
        parse_pv_hourly_kwh(
            SimpleNamespace(attributes={"forecast": [{"period_start": "garbage", "pv_estimate": 1.0}]}), T0
        )
        == []
    )


def test_parse_price_hourly_normalizes_cent_and_shapes() -> None:
    state = SimpleNamespace(
        attributes={
            "unit_of_measurement": "ct/kWh",
            "today": [
                {"start": _iso(_hour(1)), "price": 18.0},
                {"start": _iso(_hour(2)), "price": 24.0},
            ],
            "tomorrow": [{"start": _iso(_hour(20)), "price": 12.0}],
        }
    )
    parsed = parse_price_hourly(state, T0)
    assert [round(value, 3) for _at, value in parsed] == [0.18, 0.24, 0.12]
    assert parse_price_hourly(SimpleNamespace(attributes={"today": "nope"}), T0) == []
    assert parse_price_hourly(None, T0) == []


def test_best_window_requires_consecutive_hours() -> None:
    series = [(_hour(1), 1.0), (_hour(2), 4.0), (_hour(4), 4.0), (_hour(5), 1.0)]
    # The 2h/4h gap breaks the window in the middle; best is hours 1-2? No:
    # hours 1,2 are consecutive (sum 5), hours 4,5 consecutive (sum 5).
    window = best_window(series, hours=2, highest=True)
    assert window is not None
    assert round(window[2], 1) == 5.0
    # With a 3-hour requirement nothing consecutive exists.
    assert best_window(series, hours=3, highest=True) is None
    lowest = best_window([(_hour(1), 0.30), (_hour(2), 0.10), (_hour(3), 0.20)], hours=3, highest=False)
    assert lowest is not None
    assert round(lowest[1], 2) == 0.20


def test_cop_domain_maps_operating_modes() -> None:
    from custom_components.idm_heatpump.advisor_engine import _cop_domain

    assert _cop_domain(1) == "heating"
    assert _cop_domain(4) == "dhw"
    assert _cop_domain(8) == "total"  # defrost
    assert _cop_domain(9) == "total"  # heating + defrost
    assert _cop_domain(5) == "total"  # mixed heating + DHW
    assert _cop_domain(2) == "total"  # cooling
    assert _cop_domain(0) == "total"
    assert _cop_domain(-1) == "total"  # not a valid flag combination
    assert _cop_domain(None) == "total"
    assert _cop_domain("garbage") == "total"


def test_threshold_overshoot_scales_between_hint_and_warning() -> None:
    from custom_components.idm_heatpump.advisor_engine import _threshold_overshoot

    assert _threshold_overshoot(-2.5, -2.5) == 0.0  # at the hint threshold
    assert _threshold_overshoot(-3.75, -2.5) == 0.5  # halfway to the warning tier
    assert _threshold_overshoot(-5.0, -2.5) == 1.0  # the warning tier caps at full overshoot
    assert _threshold_overshoot(-7.5, -2.5) == 1.0
    assert _threshold_overshoot(2.4, 2.5) == 0.0  # works for positive thresholds too
    # A zero threshold cannot interpolate: any deviation is full overshoot.
    assert _threshold_overshoot(0.4, 0.0) == 1.0


def test_quarter_hour_price_grid_folds_onto_calendar_hours() -> None:
    """15-minute day-ahead grids must not read as full hours (post-2025 EU)."""
    quarter_hours = []
    for hour in range(1, 7):
        for quarter in range(4):
            price = 0.40 if hour in (2, 3, 4) else 0.10
            quarter_hours.append({"start": _iso(_hour(hour) + timedelta(minutes=15 * quarter)), "price": price})
    state = SimpleNamespace(attributes={"today": quarter_hours})
    parsed = parse_price_hourly(state, T0)
    assert len(parsed) == 6
    # Each hour carries the mean of its quarters (here: all quarters equal).
    assert [round(value, 2) for _at, value in parsed] == [0.10, 0.40, 0.40, 0.40, 0.10, 0.10]
    # A 3-hour window over the cheap tail (hours 4-6) sums hours, not slots.
    window = best_window(parsed, hours=3, highest=False)
    assert window is not None
    assert window[0] == _hour(4)
    assert round(window[1], 2) == 0.20


def _fragmented_tariff() -> list[dict[str, Any]]:
    """Only 45 cheap minutes, then three complete expensive hours."""
    return [
        {
            "start": _iso(_hour(hour) + timedelta(minutes=15 * quarter)),
            "end": _iso(_hour(hour) + timedelta(minutes=15 * (quarter + 1))),
            "price": 0.06 if hour <= 3 else 0.24,
        }
        for hour in range(1, 7)
        for quarter in (range(1) if hour <= 3 else range(4))
    ]


async def test_dhw_window_ignores_partially_priced_hours() -> None:
    engine, advisor, analytics, coordinator = _engine({}, price_entity="sensor.price")
    for _ in range(5):
        analytics.observe_cop_sample(5.0, 60.0, thermal_kw=2.0, electric_kw=1.0, hours=0.2, domain="dhw")
    price = SimpleNamespace(attributes={"unit_of_measurement": "EUR/kWh", "today": _fragmented_tariff()})
    _configure_hass(engine, price=price)
    await engine.async_refresh_forecasts(now=T0)
    assert engine.price_hours == [(_hour(i), pytest.approx(0.24)) for i in range(4, 7)]
    assert engine.dhw_window is not None
    assert datetime.fromisoformat(engine.dhw_window["start"]) == _hour(4)
    assert engine.dhw_window["heat_cost_eur_per_kwh"] == pytest.approx(0.12)
    assert any(rec.category is RecommendationCategory.DHW for rec in advisor.active_recommendations)
    price.attributes["today"] = _fragmented_tariff()[:3]
    await engine.async_refresh_forecasts(now=T0)
    assert engine.price_hours == []
    assert engine.dhw_window is None
    assert not any(rec.category is RecommendationCategory.DHW for rec in advisor.active_recommendations)
    coordinator.async_write_register.assert_not_called()


def test_price_explicit_intervals_weight_duration_and_reject_gaps_overlaps() -> None:
    def slot(hour: int, start: int, end: int, price: float) -> dict[str, Any]:
        return {
            "period_start": _iso(_hour(hour) + timedelta(minutes=start)),
            "period_end": _iso(_hour(hour) + timedelta(minutes=end)),
            "value": price,
        }

    state = SimpleNamespace(
        attributes={
            "unit_of_measurement": "ct/kWh",
            "data": [
                slot(1, 0, 15, -12),
                slot(1, 15, 60, 28),  # weighted = 18 ct
                slot(2, 0, 15, 1),
                slot(2, 30, 60, 1),  # gap
                slot(3, 0, 40, 1),
                slot(3, 30, 60, 1),  # overlap
                slot(4, 0, 60, -8),  # real negative hourly tariff
                slot(5, 0, 45, 1),  # last quarter missing
                slot(6, 0, 0, 1),  # empty interval
                slot(7, 0, 120, 25),  # crosses the hour boundary
                {"start": _iso(_hour(9)), "end": "bad", "price": 1},
                {"start": _iso(_hour(10)), "end": _iso(_hour(10) - timedelta(minutes=15)), "price": 1},
                {"start": _iso(_hour(11)), "price": 15},  # valid legacy hourly price
            ],
            "raw_today": [
                slot(4, 0, 60, 99),  # first source wins
            ],
        }
    )
    assert parse_price_hourly(state, T0) == [
        (_hour(1), pytest.approx(0.18)),
        (_hour(4), pytest.approx(-0.08)),
        (_hour(7), pytest.approx(0.25)),
        (_hour(8), pytest.approx(0.25)),
        (_hour(11), pytest.approx(0.15)),
    ]


def test_price_implicit_quarters_reject_missing_slots_and_preserve_signed_values() -> None:
    state = SimpleNamespace(
        attributes={
            "today": [
                {"start": _iso(_hour(hour) + timedelta(minutes=15 * quarter)), "price": price}
                for hour, quarters, price in ((1, range(3), 0.01), (2, range(4), -0.02), (3, range(1), 0.01))
                for quarter in quarters
            ]
        }
    )
    assert parse_price_hourly(state, T0) == [(_hour(2), pytest.approx(-0.02))]


def test_price_explicit_duplicate_end_and_implicit_invalid_slots() -> None:
    state = SimpleNamespace(
        attributes={
            "today": [
                {"start": _iso(_hour(1)), "price": 0.10},
                {"start": _iso(_hour(2)), "price": 0.20},
                {"start": _iso(_hour(3) + timedelta(minutes=15)), "price": None},
                {"start": _iso(_hour(4) + timedelta(seconds=1)), "price": 0.1},
                {"start": _iso(_hour(5)), "end": _iso(_hour(100)), "price": 0.30},
            ],
            "raw_today": [
                {"start": _iso(_hour(1)), "end": _iso(_hour(2)), "price": 0.99},
            ],
        }
    )
    parsed = parse_price_hourly(state, T0)
    assert parsed == [(_hour(1), pytest.approx(0.10))] + [(_hour(i), pytest.approx(0.30)) for i in range(5, 25)]


def test_duplicate_price_timestamps_across_attributes_dedupe() -> None:
    """The same hour under two attribute names must not kill the window."""
    hours = [{"start": _iso(_hour(i)), "price": 0.40 - 0.05 * i} for i in range(1, 7)]
    state = SimpleNamespace(attributes={"today": hours, "raw_today": [dict(entry) for entry in hours]})
    parsed = parse_price_hourly(state, T0)
    assert len(parsed) == 6
    assert best_window(parsed, hours=3, highest=False) is not None


def test_half_hourly_pv_grid_counts_real_kwh() -> None:
    """A 30-minute Solcast-style grid contributes half of each kW value."""
    entries = []
    for hour in range(1, 7):
        for half in range(2):
            entries.append({"period_start": _iso(_hour(hour) + timedelta(minutes=30 * half)), "pv_estimate": 1.0})
    state = SimpleNamespace(attributes={"forecast": entries})
    parsed = parse_pv_hourly_kwh(state, T0)
    assert len(parsed) == 6
    # 1 kW for 30 min twice = 1 kWh per hour, not 2.
    assert all(round(kwh, 3) == 1.0 for _at, kwh in parsed)


# ----------------------------------------------------------------------
# observe(): analytics feeding and cooldown episodes
# ----------------------------------------------------------------------


def test_observe_feeds_running_metrics_and_counters() -> None:
    data = {
        "outdoor_temp": 5.0,
        "power_consumption_hp": 2.0,
        "thermal_power_flow_sensor": 4.8,
        "hp_operating_mode": 1,
        "hc_a_active_mode": 1,
        "hp_flow_temp": 30.0,
        "hp_return_temp": 26.0,
        "heat_sink_flow_rate": 1.5,
        "hc_a_room_temp": 21.0,
        "hc_a_room_setpoint_heat_normal": 21.0,
        "hc_a_flow_temp": 29.0,
    }
    engine, _advisor, analytics, _coordinator = _engine(data)
    engine.observe(now=T0)
    model = analytics.building_model
    assert model["flow_curve_samples"] == 1
    assert model["heat_fit_samples"] == 1
    # Keyed like the analytics does, by the local date: T0's UTC date differs
    # from it for an hour or two after every local midnight.
    today = advisor_engine_module.dt_util.as_local(T0).date().isoformat()
    assert analytics._daily["heat_sink_flow_rate"][today][0] == 1.5
    assert analytics._daily["hp_temperature_spread"][today][0] == 4.0
    # max-mode counters keep the running maximum, not a mean.
    assert analytics._daily["compressor_starts"][today][0] == 12
    assert analytics._daily["dhw_charge_minutes"][today][0] == 360.0


def test_observe_prefers_the_dhw_minutes_callback_over_the_share() -> None:
    """A controller that reports measured charge minutes directly must not be
    re-estimated from the operating-mode share."""
    engine, _advisor, analytics, _coordinator = _engine({"power_consumption_hp": 2.0}, dhw_minutes=45.0)
    engine.observe(now=T0)
    today = advisor_engine_module.dt_util.as_local(T0).date().isoformat()
    # The share fallback would have recorded 25 % of 1440 minutes = 360.0.
    assert analytics._daily["dhw_charge_minutes"][today][0] == 45.0


def test_room_temperature_celsius_rejects_bools_and_unparseable_states() -> None:
    """A boolean state or unparseable text is present but unusable: the advisor
    quality classifier receives NaN, never a silent 0 or a fallback value."""
    import math

    from custom_components.idm_heatpump.advisor_inputs import room_temperature_celsius

    assert math.isnan(room_temperature_celsius(SimpleNamespace(state=True)))
    assert math.isnan(room_temperature_celsius(SimpleNamespace(state=[21.5])))
    assert math.isnan(room_temperature_celsius(SimpleNamespace(state="warm")))
    assert room_temperature_celsius(SimpleNamespace(state="21.5", attributes={})) == 21.5


def test_room_temperature_celsius_converts_units_and_rejects_unknown_ones() -> None:
    """Mapped sensors may report Fahrenheit or Kelvin; unknown units stay NaN."""
    import math

    from custom_components.idm_heatpump.advisor_inputs import room_temperature_celsius

    fahrenheit = room_temperature_celsius(SimpleNamespace(state="71.6", attributes={"unit_of_measurement": "°F"}))
    assert fahrenheit == pytest.approx(22.0)
    kelvin = room_temperature_celsius(SimpleNamespace(state="295.15", attributes={"unit_of_measurement": "K"}))
    assert kelvin == pytest.approx(22.0)
    assert math.isnan(room_temperature_celsius(SimpleNamespace(state="20", attributes={"unit_of_measurement": "°X"})))


def test_observe_records_cooldown_episode() -> None:
    engine, _advisor, analytics, coordinator = _engine({"power_consumption_hp": 2.0, "hc_a_room_temp": 21.0})
    engine.observe(now=T0)
    coordinator.data = {"power_consumption_hp": 0.0, "hc_a_room_temp": 21.0, "outdoor_temp": 0.0}
    engine.observe(now=_hour(4))
    coordinator.data = {"power_consumption_hp": 0.0, "hc_a_room_temp": 19.6, "outdoor_temp": 0.0}
    engine.observe(now=_hour(8))
    assert analytics.building_model["cooldown_episodes"] == 1


def test_observe_outage_breaks_the_running_intervals_and_feeds_nothing() -> None:
    """Across an unavailable coordinator the snapshot must not teach the
    models from repeated stale data: metrics stay untouched and the running
    interval state (sample anchor, compressor, cooldown episode) is broken."""
    data = {
        "outdoor_temp": 5.0,
        "power_consumption_hp": 2.0,
        "thermal_power_flow_sensor": 4.8,
        "hp_operating_mode": 1,
        "heat_sink_flow_rate": 1.5,
    }
    engine, _advisor, analytics, coordinator = _engine(data)
    engine.observe(now=T0)
    today = advisor_engine_module.dt_util.as_local(T0).date().isoformat()
    assert analytics._daily["heat_sink_flow_rate"][today][1] == 1.0

    coordinator.last_update_success = False
    coordinator.data["heat_sink_flow_rate"] = 2.5
    engine.observe(now=T0 + timedelta(minutes=5))
    # The outage snapshot never reached the analytics.
    assert analytics._daily["heat_sink_flow_rate"][today][1] == 1.0
    assert engine._compressor_on is None
    assert engine._last_sample_at is None
    assert engine._cooldown_recorded is True


def test_observe_ignores_empty_snapshots() -> None:
    engine, _advisor, analytics, _coordinator = _engine({})
    engine.observe(now=T0)
    assert analytics.building_model["heat_fit_samples"] == 0


def test_observe_falls_back_to_current_power_when_flow_sensor_is_zero() -> None:
    data = {
        "outdoor_temp": 5.0,
        "power_consumption_hp": 0.62,
        "thermal_power_flow_sensor": 0.0,
        "current_power": 3.46,
        "hp_operating_mode": 1,
        "hc_a_active_mode": 1,
        "hp_flow_temp": 30.0,
        "hp_return_temp": 26.0,
        "hc_a_room_temp": 21.0,
        "hc_a_room_setpoint_heat_normal": 21.0,
        "hc_a_flow_temp": 29.0,
    }
    engine, _advisor, analytics, _coordinator = _engine(data)
    engine.observe(now=T0)
    engine.observe(now=T0 + timedelta(minutes=1))
    assert analytics.building_model["heat_fit_samples"] == 2
    assert len(analytics._cop_map) == 1


def test_observe_uses_the_navigator_17_thermal_power() -> None:
    """Issue #838: 1072 is the only thermal source a Navigator 1.x offers."""
    data = {
        "outdoor_temp": 5.0,
        "power_consumption_hp": 1.67,
        "thermal_power_total": 8.56,
        "hp_operating_mode": 1,
        "hc_a_active_mode": 1,
        "hp_flow_temp": 32.4,
        "hp_return_temp": 28.0,
        "hc_a_room_temp": 21.0,
        "hc_a_room_setpoint_heat_normal": 21.0,
        "hc_a_flow_temp": 29.0,
    }
    engine, _advisor, analytics, _coordinator = _engine(data)
    engine.observe(now=T0)
    engine.observe(now=T0 + timedelta(minutes=1))
    assert analytics.building_model["heat_fit_samples"] == 2
    assert len(analytics._cop_map) == 1


def test_comfort_reading_and_planning_parameters_expose_the_engine_inputs() -> None:
    """The optimizer reads the plan's indoor assumption and comfort reference
    from these two read-outs — including the Eco target when selected."""
    data = {
        "outdoor_temp": 3.0,
        "hc_a_room_temp": 20.5,
        "hc_a_room_setpoint_heat_normal": 22.0,
    }
    engine, _advisor, _analytics, coordinator = _engine(data)
    assert engine.comfort_reading() == (20.5, 22.0)
    # The loss fit and heating COP are unlearned: they stay None.
    assert engine.planning_parameters() == (None, 20.5, None)

    # An explicit Eco selection moves the comfort reference with it.
    coordinator.data["hc_a_mode"] = 3
    coordinator.data["hc_a_room_setpoint_heat_eco"] = 19.0
    assert engine.comfort_reading() == (20.5, 19.0)

    # Outside the documented band the target is not a usable reference.
    coordinator.data["hc_a_mode"] = 1
    coordinator.data["hc_a_room_setpoint_heat_normal"] = 40.0
    assert engine.comfort_reading() == (20.5, None)


# ----------------------------------------------------------------------
# Anomaly producer
# ----------------------------------------------------------------------


def _seed_days(analytics: AdvisorAnalytics, key: str, value: float, days: int = 4) -> None:
    for offset in range(1, days + 1):
        analytics.observe_metric(key, value, _day(offset))


def _seed_today(analytics: AdvisorAnalytics, key: str, value: float, now: datetime = T0, times: int = 3) -> None:
    for _ in range(times):
        analytics.observe_metric(key, value, now)


def test_anomaly_producer_submits_and_retracts() -> None:
    data = {
        "power_consumption_hp": 2.0,
        "heat_sink_flow_rate": 1.0,
        "hp_operating_mode": int(HeatPumpStatus.HEATING),
    }
    engine, advisor, analytics, _coordinator = _engine(data)
    _seed_days(analytics, "heat_sink_flow_rate", 1.5)
    _seed_days(analytics, "heat_sink_flow_rate:heating", 1.5)
    _seed_today(analytics, "heat_sink_flow_rate:heating", 1.0)
    engine.observe(now=T0)  # first observe runs the producers
    anomaly_ids = [rec.id for rec in advisor.active_recommendations if rec.category is RecommendationCategory.ANOMALY]
    assert any("flow_rate_low" in rec_id for rec_id in anomaly_ids)
    assert engine.anomaly_active is True
    assert engine.anomaly_findings

    # Every anomaly recommendation names its localized rendering (0.27/WP3):
    # a stable title key plus pre-formatted placeholder values, while the
    # English title stays the machine-readable data field.
    for rec in advisor.active_recommendations:
        if rec.category is RecommendationCategory.ANOMALY:
            assert rec.title_key in TITLE_TEXTS, rec.title_key
            assert rec.title_key.startswith("anomaly_")
            assert set(rec.title_values) <= {
                name for template in TITLE_TEXTS[rec.title_key] for name in _template_names(template)
            }

    # A fresh engine on a healthy day withdraws the recommendation again.
    healthy_data = {
        "power_consumption_hp": 2.0,
        "heat_sink_flow_rate": 1.5,
        "hp_operating_mode": int(HeatPumpStatus.HEATING),
    }
    engine2, advisor2, analytics2, _coord2 = _engine(healthy_data)
    _seed_days(analytics2, "heat_sink_flow_rate", 1.5)
    _seed_days(analytics2, "heat_sink_flow_rate:heating", 1.5)
    _seed_today(analytics2, "heat_sink_flow_rate:heating", 1.5)
    stale = [rec for rec in advisor2.active_recommendations]
    assert stale == []
    engine2.observe(now=T0)
    assert not [rec for rec in advisor2.active_recommendations if rec.category is RecommendationCategory.ANOMALY]
    assert engine2.anomaly_active is False


def test_anomaly_flow_baseline_compares_same_demand_reason() -> None:
    """A DHW-heavy day compares against the DHW baseline, not heating's (#607)."""
    data = {
        "power_consumption_hp": 2.0,
        "heat_sink_flow_rate": 6.5,
        "hp_operating_mode": int(HeatPumpStatus.WATER),
    }
    engine, advisor, analytics, _coordinator = _engine(data)
    _seed_days(analytics, "heat_sink_flow_rate:heating", 25.0)
    _seed_days(analytics, "heat_sink_flow_rate:dhw", 6.5)
    _seed_today(analytics, "heat_sink_flow_rate:dhw", 6.5)
    engine.observe(now=T0)
    anomalies = [rec for rec in advisor.active_recommendations if rec.category is RecommendationCategory.ANOMALY]
    # 6.5 L/min is perfectly normal for DHW charging; against the combined
    # or heating baseline it would have fired the old false positive.
    assert not any("flow_rate_low" in rec.id for rec in anomalies)
    heating = analytics.metric_baseline("heat_sink_flow_rate:heating", T0)
    assert heating is not None and heating.today is None


def test_anomaly_flow_skips_without_mode_baseline() -> None:
    """A mode with no established baseline stays silent instead of guessing (#607)."""
    data = {
        "power_consumption_hp": 2.0,
        "heat_sink_flow_rate": 1.0,
        "hp_operating_mode": int(HeatPumpStatus.HEATING),
    }
    engine, advisor, analytics, _coordinator = _engine(data)
    _seed_days(analytics, "heat_sink_flow_rate", 1.5)  # combined history only
    _seed_today(analytics, "heat_sink_flow_rate:heating", 1.0)
    engine.observe(now=T0)
    assert not [rec for rec in advisor.active_recommendations if rec.category is RecommendationCategory.ANOMALY]
    assert engine.anomaly_active is False


def test_anomaly_producer_flags_starts_and_dhw_charge() -> None:
    data = {"power_consumption_hp": 2.0}
    engine, advisor, analytics, _coordinator = _engine(data, starts_today=19, dhw_share=62.5)
    _seed_days(analytics, "compressor_starts", 8.0)
    _seed_days(analytics, "dhw_charge_minutes", 60.0)
    engine.observe(now=T0)
    ids = [rec.id for rec in advisor.active_recommendations if rec.category is RecommendationCategory.ANOMALY]
    assert any("compressor_starts" in rec_id for rec_id in ids)
    assert any("dhw_charge_long" in rec_id for rec_id in ids)


def test_anomaly_starts_stays_silent_on_weather_mismatch() -> None:
    """A cold day with many starts has no mild-weather baseline to compare against."""
    data = {"power_consumption_hp": 2.0, "outdoor_temp": -5.0}
    engine, advisor, analytics, _coordinator = _engine(data, starts_today=30, dhw_share=0.0)
    for offset in (4, 3, 2):
        analytics.observe_metric("compressor_starts", 8.0, _day(offset), mode="max", outdoor=10.0)
    engine.observe(now=T0)
    ids = [rec.id for rec in advisor.active_recommendations if rec.category is RecommendationCategory.ANOMALY]
    assert not any("compressor_starts" in rec_id for rec_id in ids)
    assert engine.anomaly_active is False


def test_anomaly_producer_honors_snoozed_reason() -> None:
    """A snoozed reason (#612) is neither submitted nor left active."""
    data = {
        "power_consumption_hp": 2.0,
        "heat_sink_flow_rate": 1.0,
        "hp_operating_mode": int(HeatPumpStatus.HEATING),
    }
    engine, advisor, analytics, _coordinator = _engine(data)
    _seed_days(analytics, "heat_sink_flow_rate", 1.5)
    _seed_days(analytics, "heat_sink_flow_rate:heating", 1.5)
    _seed_today(analytics, "heat_sink_flow_rate:heating", 1.0)
    advisor.snooze("heat_circle_flow_below_baseline", 7, now=T0)
    engine.observe(now=T0)
    anomalies = [rec for rec in advisor.active_recommendations if rec.category is RecommendationCategory.ANOMALY]
    assert not any("flow_rate_low" in rec.id for rec in anomalies)
    assert engine.anomaly_active is False


def test_anomaly_suppressed_when_seasonally_normal() -> None:
    """A seasonal transition must not fire a rolling-window anomaly (#611)."""
    data = {
        "power_consumption_hp": 2.0,
        "heat_sink_flow_rate": 1.5,
        "hp_operating_mode": int(HeatPumpStatus.HEATING),
    }
    engine, advisor, analytics, _coordinator = _engine(data)
    # Same month last year ran at ~1.5: today's 1.5 is seasonally normal.
    for k in (3, 2, 1, 0):
        analytics.observe_metric("heat_sink_flow_rate:heating", 1.5, T0.replace(year=T0.year - 1) - timedelta(days=k))
    # Recent days ran at 2.0, so the rolling window alone would flag 1.5 as low.
    _seed_days(analytics, "heat_sink_flow_rate:heating", 2.0)
    _seed_today(analytics, "heat_sink_flow_rate:heating", 1.5)
    engine.observe(now=T0)
    anomalies = [rec for rec in advisor.active_recommendations if rec.category is RecommendationCategory.ANOMALY]
    assert not any("flow_rate_low" in rec.id for rec in anomalies)
    assert engine.anomaly_active is False


def test_anomaly_confidence_scales_with_threshold_overshoot() -> None:
    """A borderline finding is less confident than a far outlier."""
    for today_flow, expected_confidence in ((9.87, 0.66), (9.70, 0.8)):
        data = {
            "power_consumption_hp": 2.0,
            "heat_sink_flow_rate": today_flow,
            "hp_operating_mode": int(HeatPumpStatus.HEATING),
        }
        engine, advisor, analytics, _coordinator = _engine(data)
        # Prior days with MAD 0.05: median 10.0, so today 9.87 is z=-2.6
        # (barely past the -2.5 hint threshold) and 9.70 is z=-6.0 (far out).
        for offset, value in ((4, 9.925), (3, 10.0), (2, 10.075)):
            analytics.observe_metric("heat_sink_flow_rate:heating", value, _day(offset))
        _seed_today(analytics, "heat_sink_flow_rate:heating", today_flow)
        engine.observe(now=T0)
        rec = next(
            rec
            for rec in advisor.active_recommendations
            if rec.category is RecommendationCategory.ANOMALY and "flow_rate_low" in rec.id
        )
        assert rec.confidence == expected_confidence


def test_anomaly_producer_respects_observation_stage() -> None:
    data = {"power_consumption_hp": 2.0, "heat_sink_flow_rate": 1.0}
    engine, advisor, analytics, _coordinator = _engine(data)
    advisor._first_observed = T0  # collecting: no producers yet
    _seed_days(analytics, "heat_sink_flow_rate", 1.5)
    engine.observe(now=T0)
    assert advisor.recommendation_count == 0


# ----------------------------------------------------------------------
# Heating-curve producer
# ----------------------------------------------------------------------


@pytest.mark.asyncio
async def test_curve_change_isolated_across_restart_and_new_measurements() -> None:
    data = {
        "hc_a_heating_curve": 0.30,
        "hc_b_heating_curve": 0.45,
        "hc_a_room_temp": 20.0,
        "hc_a_room_setpoint_heat_normal": 21.0,
    }
    engine, advisor, analytics, _ = _engine(data, circuits=("a", "b"))
    for circuit in ("a", "b"):
        analytics.observe_curve(circuit, data[f"hc_{circuit}_heating_curve"], _day(10))
        _seed_days(analytics, f"room_deviation_{circuit}", -1, days=9)
    engine.observe(T0)
    assert engine.curve_recommendations["a"]["recommended"] == 0.32
    data["hc_a_heating_curve"] = 0.32
    start = T0 + timedelta(seconds=1)
    engine.observe(start)
    assert set(engine.curve_recommendations) == {"b"}
    assert not any(rec.id.startswith("heating_curve_a_") for rec in advisor.active_recommendations)
    assert engine.curve_observations["a"]["days"] == 0
    assert "b" not in engine.curve_observations

    restored, _, loaded, _ = _engine(data)
    loaded._store.async_load = AsyncMock(return_value=analytics._serialize())
    with patch("custom_components.idm_heatpump.advisor_analytics._utcnow", return_value=start):
        await loaded.async_load()
    data["hc_a_heating_curve"] = 0.31999999
    data["hc_a_room_temp"] = 22.0
    for day in range(1, 7):
        restored.observe(start + timedelta(days=day))
    restored.observe(T0 + timedelta(days=7))
    assert restored.curve_observations["a"]["started"] == start.timestamp()
    assert not restored.curve_recommendations
    restored.observe(start + timedelta(days=7))
    assert not restored.curve_observations
    assert restored.curve_recommendations["a"]["recommended"] == 0.30
    data["hc_a_heating_curve"] = 0.30
    restored.observe(start + timedelta(days=8))
    assert restored.curve_observations["a"]["days"] == 0


def test_unattributed_history_and_missing_days_cannot_trigger_curve_advice() -> None:
    data = {"hc_a_heating_curve": 0.32}
    engine, _, analytics, _ = _engine(data)
    _seed_days(analytics, "room_deviation_a", -1, days=10)
    engine.observe(T0)
    data.update(hc_a_heating_curve=0.0, hc_a_room_temp=19.0, hc_a_room_setpoint_heat_normal=21.0)
    for day in range(1, 9):
        engine.observe(T0 + timedelta(days=day))
    data["hc_a_heating_curve"] = 0.32
    engine.observe(T0 + timedelta(days=9))
    assert engine.curve_observations["a"]["days"] == 0
    assert not engine.curve_recommendations


def test_heating_curve_producer_recommends_and_retracts() -> None:
    data = {
        "power_consumption_hp": 2.0,
        "hc_a_heating_curve": 0.35,
        "hc_a_room_temp": 22.1,
        "hc_a_room_setpoint_heat_normal": 21.0,
        "hc_a_flow_temp": 32.0,
    }
    engine, advisor, analytics, _coordinator = _engine(data)
    analytics.observe_curve("a", 0.35, _day(8))
    _seed_days(analytics, "room_deviation_a", 0.9, days=8)
    engine.observe(now=T0)
    recs = [rec for rec in advisor.active_recommendations if rec.category is RecommendationCategory.HEATING_CURVE]
    assert len(recs) == 1
    assert recs[0].current_value == 0.35
    assert recs[0].recommended_value == 0.33
    assert "room_temperature_above_target" in recs[0].reasons
    assert recs[0].title_key == "advisor_heating_curve_review"
    assert recs[0].title_values == {"circuit": "A", "curve": "0.35", "recommended": "0.33"}
    assert recs[0].summary("de")["title_localized"] == "Heizkurve HK A prüfen: 0,35 → 0,33"
    assert engine.curve_recommendations["a"]["recommended"] == 0.33

    # Well-regulated rooms produce no recommendation.
    calm_data = dict(data, hc_a_room_temp=21.0)
    engine2, advisor2, analytics2, _coord2 = _engine(calm_data)
    analytics2.observe_curve("a", 0.35, _day(8))
    _seed_days(analytics2, "room_deviation_a", 0.1, days=8)
    engine2.observe(now=T0)
    assert not [rec for rec in advisor2.active_recommendations if rec.category is RecommendationCategory.HEATING_CURVE]
    assert engine2.curve_recommendations == {}


# ----------------------------------------------------------------------
# Forecast refresh: DHW window and 24 h plan
# ----------------------------------------------------------------------


def _weather_payload() -> dict[str, Any]:
    forecast = [{"datetime": _iso(_hour(i)), "temperature": 1.0} for i in range(1, 25)]
    return {"weather.home": {"forecast": forecast}}


def _configure_hass(
    engine: AdvisorEngine, *, pv: Any = None, price: Any = None, weather: dict[str, Any] | None = None
) -> None:
    engine._hass.services.async_call = AsyncMock(return_value=weather if weather is not None else _weather_payload())
    states: dict[str, Any] = {"weather.home": _weather_state(1.0)}
    if pv is not None:
        states["sensor.pv_forecast"] = pv
    if price is not None:
        states["sensor.price"] = price
    engine._hass.states.get = MagicMock(side_effect=lambda entity: states.get(entity))


async def test_dhw_window_prefers_pv_forecast(monkeypatch: pytest.MonkeyPatch) -> None:
    _pin_local_zone(monkeypatch)
    data = {"power_consumption_hp": 2.0}
    engine, advisor, _analytics, _coordinator = _engine(
        data, weather_entity="weather.home", pv_forecast_entity="sensor.pv_forecast"
    )
    pv = SimpleNamespace(
        attributes={"forecast": [{"period_start": _iso(_hour(i)), "pv_estimate": 0.2 + 0.6 * i} for i in range(1, 7)]}
    )
    _configure_hass(engine, pv=pv)
    await engine.async_refresh_forecasts(now=T0)

    window = engine.dhw_window
    assert window is not None
    assert window["source"] == "pv_surplus_forecast"
    assert datetime.fromisoformat(window["start"]) == _hour(4)
    recs = [rec for rec in advisor.active_recommendations if rec.category is RecommendationCategory.DHW]
    assert len(recs) == 1
    # The stored timestamps are UTC; the text is the user's wall clock.
    assert (
        recs[0].recommended_value == f"{_hour(4).astimezone(_TEST_ZONE):%H:%M}-{_hour(7).astimezone(_TEST_ZONE):%H:%M}"
    )


async def test_dhw_window_falls_back_to_price_forecast() -> None:
    data = {"power_consumption_hp": 2.0}
    engine, advisor, _analytics, _coordinator = _engine(
        data, weather_entity="weather.home", price_entity="sensor.price"
    )
    price = SimpleNamespace(
        attributes={
            "unit_of_measurement": "EUR/kWh",
            "today": [{"start": _iso(_hour(i)), "price": 0.40 - 0.05 * i} for i in range(1, 7)],
        }
    )
    _configure_hass(engine, price=price)
    await engine.async_refresh_forecasts(now=T0)

    window = engine.dhw_window
    assert window is not None
    assert window["source"] == "electricity_price_forecast"
    assert window["heat_cost_eur_per_kwh"] < 0.1
    assert advisor.active_recommendations


@pytest.mark.parametrize("source", ["price", "pv"])
async def test_dhw_window_excludes_already_started_forecast_hours(source: str) -> None:
    engine, _advisor, _analytics, _coordinator = _engine(
        {}, price_entity="sensor.price", pv_forecast_entity="sensor.pv_forecast"
    )
    price = SimpleNamespace(
        attributes={"today": [{"start": _iso(_hour(i)), "price": 0.10 + 0.05 * i} for i in range(5)]}
    )
    pv = SimpleNamespace(
        attributes={"forecast": [{"period_start": _iso(_hour(i)), "pv_estimate": 5 - i} for i in range(5)]}
    )
    _configure_hass(engine, **{source: price if source == "price" else pv})
    await engine.async_refresh_forecasts(now=T0 + timedelta(minutes=30))
    window = engine.dhw_window
    assert window is not None
    assert window["source"] == ("electricity_price_forecast" if source == "price" else "pv_surplus_forecast")
    assert datetime.fromisoformat(window["start"]) == _hour(1)


async def test_dhw_window_requires_recommending_stage() -> None:
    data = {"power_consumption_hp": 2.0}
    engine, advisor, _analytics, _coordinator = _engine(
        data, weather_entity="weather.home", pv_forecast_entity="sensor.pv_forecast"
    )
    advisor._first_observed = T0  # collecting
    pv = SimpleNamespace(
        attributes={"forecast": [{"period_start": _iso(_hour(i)), "pv_estimate": 3.0} for i in range(1, 7)]}
    )
    _configure_hass(engine, pv=pv)
    await engine.async_refresh_forecasts(now=T0)
    assert engine.dhw_window is None
    assert advisor.recommendation_count == 0


async def test_plan_joins_heat_demand_pv_price_and_conflict() -> None:
    data = {"power_consumption_hp": 2.0, "hc_a_room_temp": 21.0}
    engine, advisor, analytics, _coordinator = _engine(
        data, weather_entity="weather.home", pv_forecast_entity="sensor.pv_forecast", price_entity="sensor.price"
    )
    for delta in range(1, 61):
        # Advancing timestamps: each sample carries the hours it represents
        # (12 min), so the weighted fit has enough effective hours.
        analytics.observe_heating(float(delta), 0.2 * delta, T0 + timedelta(minutes=12 * delta))  # 200 W/K
    pv = SimpleNamespace(
        attributes={"forecast": [{"period_start": _iso(_hour(i)), "pv_estimate": 0.2 + 0.6 * i} for i in range(1, 7)]}
    )
    # Expensive hours exactly over the PV window (hours 4-6) force a conflict.
    price = SimpleNamespace(
        attributes={
            "today": [{"start": _iso(_hour(i)), "price": 0.90 if 4 <= i <= 6 else 0.10} for i in range(1, 7)],
        }
    )
    _configure_hass(engine, pv=pv, price=price)
    await engine.async_refresh_forecasts(now=T0)

    plan = engine.plan
    assert plan is not None
    assert plan["predicted_heat_demand_kwh"] == pytest.approx(96.0, abs=1.0)
    assert plan["expected_pv_kwh"] == pytest.approx(13.8, abs=0.1)
    assert plan["dhw_window_conflicts_with_expensive_hours"] is True
    assert any(rec.category is RecommendationCategory.ELECTRICITY_PRICE for rec in advisor.active_recommendations)


async def test_plan_without_conflict_reports_ok() -> None:
    data = {"power_consumption_hp": 2.0, "hc_a_room_temp": 21.0}
    engine, advisor, _analytics, _coordinator = _engine(
        data, weather_entity="weather.home", pv_forecast_entity="sensor.pv_forecast", price_entity="sensor.price"
    )
    pv = SimpleNamespace(
        attributes={"forecast": [{"period_start": _iso(_hour(i)), "pv_estimate": 0.2 + 0.6 * i} for i in range(1, 7)]}
    )
    price = SimpleNamespace(
        attributes={"today": [{"start": _iso(_hour(i)), "price": 0.90 if i <= 3 else 0.10} for i in range(1, 7)]}
    )
    _configure_hass(engine, pv=pv, price=price)
    await engine.async_refresh_forecasts(now=T0)
    plan = engine.plan
    assert plan is not None
    assert "dhw_window_conflicts_with_expensive_hours" not in plan
    assert not [
        rec for rec in advisor.active_recommendations if rec.category is RecommendationCategory.ELECTRICITY_PRICE
    ]


async def test_forecast_refresh_survives_service_failure() -> None:
    data = {"power_consumption_hp": 2.0}
    engine, _advisor, _analytics, _coordinator = _engine(data, weather_entity="weather.home")
    engine._hass.services.async_call = AsyncMock(side_effect=OSError("down"))
    engine._hass.states.get = MagicMock(return_value=_weather_state(1.0))
    await engine.async_refresh_forecasts(now=T0)
    assert engine.weather_hours == []
    assert engine.dhw_window is None
    assert engine.plan is None


async def test_forecast_units_feed_both_horizons_and_cop_lookup(monkeypatch) -> None:
    data = {"hc_a_room_temp": 21.0}
    for unit, raw in (("°C", 5.0), ("°F", 41.0)):
        engine, _advisor, analytics, _coordinator = _engine(data, weather_entity="weather.home")
        monkeypatch.setattr(type(analytics), "heat_loss_w_per_k", property(lambda self: 100.0))
        engine._hass.states.get = MagicMock(return_value=_weather_state(raw, unit))
        forecast = [{"datetime": _iso(_hour(hour)), "temperature": raw} for hour in range(1, 25)]
        forecast.append({"datetime": _iso(_hour(48)), "temperature": raw})
        engine._hass.services.async_call = AsyncMock(return_value={"weather.home": {"forecast": forecast}})
        await engine.async_refresh_forecasts(now=T0)
        assert engine.plan["predicted_heat_demand_kwh"] == 38.4
        assert engine.weather_hours == [(_hour(hour), 5.0) for hour in range(1, 25)]
        assert engine.outlook_weather[-1] == (_hour(48), 5.0)
        analytics.expected_cop = MagicMock(return_value=SimpleNamespace(cop=3.0))
        assert engine._expected_cop_for_hour(_hour(1)) == 3.0
        analytics.expected_cop.assert_called_once_with(5.0, 35.0)
        engine._hass.services.async_call.assert_awaited_once()


async def test_unknown_or_changed_forecast_unit_fails_closed() -> None:
    engine, _advisor, _analytics, _coordinator = _engine({}, weather_entity="weather.home")
    engine._hass.services.async_call = AsyncMock(return_value=_weather_payload())
    for state in (
        None,
        _weather_state(5.0, None),
        _weather_state(5.0, "K"),
        _weather_state(5.0, condition="unavailable"),
    ):
        engine._hass.states.get = MagicMock(return_value=state)
        await engine.async_refresh_forecasts(now=T0)
        assert engine.weather_hours == [] and engine.outlook_weather == []
    engine._hass.services.async_call.assert_not_called()
    engine._hass.states.get = MagicMock(side_effect=[_weather_state(5.0), _weather_state(41.0, "°F")])
    await engine.async_refresh_forecasts(now=T0)
    assert engine.weather_hours == [] and engine.outlook_weather == []
    assert parse_hourly_temperatures(_weather_payload()["weather.home"]["forecast"], T0, unit="K") == []


async def test_forecast_loop_runs_until_cancelled() -> None:
    engine, _advisor, _analytics, _coordinator = _engine({})
    refresh = AsyncMock()
    with (
        patch.object(AdvisorEngine, "async_refresh_forecasts", refresh),
        patch(
            "custom_components.idm_heatpump.advisor_engine.asyncio.sleep",
            AsyncMock(side_effect=[None, asyncio.CancelledError()]),
        ),
        pytest.raises(asyncio.CancelledError),
    ):
        await advisor_forecast_loop(engine, 60)
    assert refresh.await_count == 2


async def test_forecast_loop_survives_refresh_errors() -> None:
    engine, _advisor, _analytics, _coordinator = _engine({})
    refresh = AsyncMock(side_effect=[ValueError("boom")])
    with (
        patch.object(AdvisorEngine, "async_refresh_forecasts", refresh),
        patch(
            "custom_components.idm_heatpump.advisor_engine.asyncio.sleep",
            AsyncMock(side_effect=asyncio.CancelledError()),
        ),
        pytest.raises(asyncio.CancelledError),
    ):
        await advisor_forecast_loop(engine, 60)
    assert refresh.await_count == 1


# ----------------------------------------------------------------------
# Scores and entities
# ----------------------------------------------------------------------


def test_health_and_efficiency_need_data() -> None:
    engine, _advisor, analytics, _coordinator = _engine({"power_consumption_hp": 2.0})
    assert engine.health["score"] is None
    assert engine.efficiency["score"] is None

    _seed_days(analytics, "heat_sink_flow_rate", 1.5)
    _seed_days(analytics, "compressor_starts", 8.0)
    health = engine.health
    assert health["score"] == 100
    assert set(health["components"]) == {"hydraulics", "compressor"}

    for _ in range(20):
        analytics.observe_cop_sample(5.0, 30.0, thermal_kw=4.8, electric_kw=1.2, hours=0.2)
    efficiency = engine.efficiency
    assert efficiency["observed_cop"] == 4.0


def test_runtime_guard_rejects_mocks() -> None:
    assert runtime_advisor_engine(SimpleNamespace(advisor_engine=None)) is None
    assert runtime_advisor_engine(MagicMock()) is None


def test_producer_entity_factories_gate_on_engine() -> None:
    data = {"power_consumption_hp": 2.0}
    engine, advisor, _analytics, coordinator = _engine(data)
    assert predictive_advisor_producer_entities(coordinator, None, engine) == []
    assert predictive_advisor_producer_entities(coordinator, advisor, None) == []
    assert predictive_advisor_anomaly_binary(coordinator, None, engine) == []
    entities = predictive_advisor_producer_entities(coordinator, advisor, engine)
    keys = {entity.entity_description.key for entity in entities}
    assert "advisor_confidence" in keys
    assert "advisor_operation_reason" in keys
    assert "advisor_hc_a_curve_recommendation" in keys
    binaries = predictive_advisor_anomaly_binary(coordinator, advisor, engine)
    assert len(binaries) == 1


def test_producer_entity_values(monkeypatch: pytest.MonkeyPatch) -> None:
    _pin_local_zone(monkeypatch)
    data = {
        "hp_operating_mode": 1,
        "power_consumption_hp": 2.0,
        "outdoor_temp": 5.0,
        "hc_a_setpoint_flow_temp": 32.0,
        "hc_a_flow_temp": 28.7,
        "hc_a_room_temp": 21.5,
        "hc_a_room_setpoint_heat_normal": 22.0,
    }
    engine, advisor, _analytics, coordinator = _engine(data)
    coordinator.last_update_success = True

    reason = IdmAdvisorOperationReasonSensor(coordinator, engine)
    assert reason.native_value == "Heating circuit A"
    assert reason.extra_state_attributes["write_actions"] is False

    confidence = IdmAdvisorConfidenceSensor(coordinator, advisor)
    assert confidence.native_value == round(advisor.confidence * 100)

    curve = IdmAdvisorCurveSensor(coordinator, engine, "a")
    assert curve._attr_unique_id == "entry1_advisor_hc_a_curve_recommendation"
    assert curve._attr_translation_placeholders == {"circuit": "A"}
    assert curve.native_value is None
    engine._curve_recommendations = {"a": {"recommended": 0.33, "current": 0.35}}
    assert curve.native_value == 0.33

    dhw = IdmAdvisorDhwWindowSensor(coordinator, engine)
    engine._dhw_window = {"start": _iso(_hour(4)), "hours": 3, "source": "pv_surplus_forecast"}
    assert dhw.native_value == f"{_hour(4).astimezone(_TEST_ZONE):%H:%M}-{_hour(7).astimezone(_TEST_ZONE):%H:%M}"

    demand = IdmAdvisorHeatDemandSensor(coordinator, engine)
    engine._plan = {"predicted_heat_demand_kwh": 31.4}
    assert demand.native_value == 31.4

    plan = IdmAdvisorPlanSensor(coordinator, engine)
    assert plan.native_value == "ok"
    engine._plan = {"predicted_heat_demand_kwh": 31.4, "dhw_window_conflicts_with_expensive_hours": True}
    assert plan.native_value == "attention"


async def test_platforms_create_producer_entities() -> None:
    data = {"hp_operating_mode": 1, "power_consumption_hp": 2.0}
    engine, advisor, _analytics, coordinator = _engine(data)
    coordinator.sensor_descriptions = []
    entry = MagicMock()
    entry.options = {"feature_profile": "smart"}
    entry.runtime_data = SimpleNamespace(
        coordinator=coordinator,
        operation_analysis=None,
        predictive_advisor=advisor,
        advisor_engine=engine,
    )

    added_sensors: list[Any] = []
    await async_setup_sensors(MagicMock(), entry, MagicMock(side_effect=added_sensors.extend))
    sensor_keys = {entity.entity_description.key for entity in added_sensors}
    assert "advisor_operation_reason" in sensor_keys
    assert "advisor_confidence" in sensor_keys
    assert "advisor_hc_a_curve_recommendation" in sensor_keys
    assert "advisor_next_24h" in sensor_keys

    added_binaries: list[Any] = []
    await async_setup_binary_sensors(MagicMock(), entry, MagicMock(side_effect=added_binaries.extend))
    assert "advisor_anomaly_detected" in {entity.entity_description.key for entity in added_binaries}


# ----------------------------------------------------------------------
# Additional forecast-parsing shapes and window guards
# ----------------------------------------------------------------------


def test_parse_forecasts_accept_integer_hours_and_reject_naive_timestamps() -> None:
    # Integer keys are hour offsets from now (PVForecast detailed shape).
    detailed = SimpleNamespace(attributes={"detailed_forecast": {2: 1.25}})
    assert parse_pv_hourly_kwh(detailed, T0) == [
        (T0.replace(minute=0, second=0, microsecond=0) + timedelta(hours=2), 1.25)
    ]

    # Naive ISO timestamps are rejected, not silently read as UTC: feeds
    # stamping naive local time would otherwise shift the whole series.
    naive_stamp = _hour(3).replace(tzinfo=None).isoformat()
    assert parse_hourly_temperatures([{"datetime": naive_stamp, "temperature": 9.0}], T0) == []
    assert parse_price_hourly(SimpleNamespace(attributes={"today": [{"start": naive_stamp, "price": 0.2}]}), T0) == []


def test_parse_forecasts_skip_non_mapping_entries() -> None:
    pv = SimpleNamespace(attributes={"forecast": ["nope", {"period_start": _iso(_hour(1)), "pv_estimate": 2.0}]})
    assert parse_pv_hourly_kwh(pv, T0) == [(_hour(1), 2.0)]

    price = SimpleNamespace(attributes={"today": ["nope", {"start": _iso(_hour(1)), "price": 0.20}]})
    assert parse_price_hourly(price, T0) == [(_hour(1), 0.2)]


def test_best_window_none_for_a_too_short_series() -> None:
    assert best_window([(_hour(1), 1.0), (_hour(2), 2.0)], highest=True) is None
    assert best_window([], highest=False) is None


# ----------------------------------------------------------------------
# observe(): clock anchor, COP intervals and cooldown guards
# ----------------------------------------------------------------------


def test_observe_without_now_anchor_uses_the_clock() -> None:
    data = {
        "power_consumption_hp": 2.0,
        "hc_a_room_temp": 21.0,
        "outdoor_temp": 5.0,
        "thermal_power_flow_sensor": 4.8,
        "hp_operating_mode": 1,
        "hc_a_active_mode": 1,
    }
    engine, _advisor, analytics, _coordinator = _engine(data)

    engine.observe()  # no anchor: the engine stamps the sample from the clock

    assert analytics.building_model["heat_fit_samples"] == 1


def test_consecutive_running_samples_integrate_a_cop_interval() -> None:
    data = {
        "outdoor_temp": 5.0,
        "power_consumption_hp": 2.0,
        "thermal_power_flow_sensor": 4.8,
        "hp_operating_mode": 1,
        "hc_a_active_mode": 1,
        "hp_flow_temp": 30.0,
        "hp_return_temp": 26.0,
    }
    engine, _advisor, analytics, _coordinator = _engine(data)

    engine.observe(now=T0)
    engine.observe(now=_hour(1))
    engine.observe(now=_hour(2))

    # Two consecutive running samples close two half-hour-capped intervals, so
    # the operating point reaches the one-hour minimum of the COP map.
    assert analytics.building_model["cop_buckets"] == 1
    expected = analytics.expected_cop(5.0, 30.0)
    assert expected is not None
    assert expected.cop == 2.4  # 4.8 kW thermal / 2.0 kW electric
    assert expected.hours == 1.0


def test_observe_idle_guards_ignore_short_and_stable_episodes() -> None:
    engine, _advisor, analytics, coordinator = _engine(
        {"power_consumption_hp": 2.0, "hc_a_room_temp": 21.0, "outdoor_temp": 0.0}
    )
    engine.observe(now=T0)
    coordinator.data = {"power_consumption_hp": 0.0, "hc_a_room_temp": 21.0, "outdoor_temp": 0.0}
    engine.observe(now=_hour(1))  # compressor stops: episode bookkeeping starts
    engine.observe(now=_hour(2))  # one hour in: below the 3 h minimum, ignored
    coordinator.data = {"power_consumption_hp": 0.0, "hc_a_room_temp": 20.95, "outdoor_temp": 0.0}
    engine.observe(now=_hour(5))  # 4 h in but only 0.05 K drop: closed without a sample
    engine.observe(now=_hour(6))  # already recorded: nothing further happens

    assert analytics.building_model["cooldown_episodes"] == 0


def test_observe_ignores_cooldown_while_indoor_matches_outdoor() -> None:
    engine, _advisor, analytics, coordinator = _engine(
        {"power_consumption_hp": 2.0, "hc_a_room_temp": 5.2, "outdoor_temp": 5.0}
    )
    engine.observe(now=T0)
    coordinator.data = {"power_consumption_hp": 0.0, "hc_a_room_temp": 5.2, "outdoor_temp": 5.0}
    engine.observe(now=_hour(1))
    coordinator.data = {"power_consumption_hp": 0.0, "hc_a_room_temp": 1.0, "outdoor_temp": 5.0}
    engine.observe(now=_hour(5))  # 4.2 K drop, but the mean room is colder than outside

    assert analytics.building_model["cooldown_episodes"] == 0


# ----------------------------------------------------------------------
# Anomaly producer: spread baseline and withdrawal
# ----------------------------------------------------------------------


@pytest.mark.parametrize("hour", [12, 22])
def test_anomaly_producer_flags_high_spread_and_retracts_when_healed(hour: int) -> None:
    # Fixed times (issue #622): a wall-clock "now" made this test depend on
    # the run time — when now + 7 h crossed the UTC-day boundary the healed
    # samples landed on a fresh day and the anomaly retracted, at other run
    # times it stayed. Fixed noon and late evening exercise both the same-day
    # aggregate and the fresh bucket after UTC midnight.
    fixed_now = datetime(2026, 10, 15, hour, tzinfo=UTC)
    fixed_healed = fixed_now + timedelta(hours=7)
    data = {
        "power_consumption_hp": 2.0,
        "hp_flow_temp": 30.0,
        "hp_return_temp": 22.0,
        "hp_operating_mode": int(HeatPumpStatus.HEATING),
    }
    engine, advisor, analytics, coordinator = _engine(data)
    for offset in range(1, 5):  # prior full days relative to the fixed date
        analytics.observe_metric("hp_temperature_spread", 4.0, fixed_now - timedelta(days=offset))
        analytics.observe_metric("hp_temperature_spread:heating", 4.0, fixed_now - timedelta(days=offset))
    _seed_today(analytics, "hp_temperature_spread:heating", 8.0, now=fixed_now)
    engine.observe(now=fixed_now)
    spread_recs = [
        rec
        for rec in advisor.active_recommendations
        if rec.category is RecommendationCategory.ANOMALY and "spread_high" in rec.id
    ]
    assert len(spread_recs) == 1
    assert spread_recs[0].severity == RecommendationSeverity.WARNING  # ~13 MAD above baseline

    # Seven hours later the spread normalized for the rest of the day: the
    # day aggregate (the baseline compares prior days' median against
    # today's MEAN) drops back inside the band and the recommendation is
    # withdrawn. In the same-day case, four anomalous observations (three seeds plus the firing
    # snapshot) against twelve healed samples put today's mean at 4.2 K
    # against a 4.0 K baseline — z ≈ 0.9, well below the 2.5 threshold
    # (issue #622).
    coordinator.data = {
        "power_consumption_hp": 2.0,
        "hp_flow_temp": 30.0,
        "hp_return_temp": 27.0,
        "hp_operating_mode": int(HeatPumpStatus.HEATING),
    }
    _seed_today(analytics, "hp_temperature_spread:heating", 3.0, now=fixed_healed, times=12)
    engine.observe(now=fixed_healed)
    assert not [rec for rec in advisor.active_recommendations if rec.category is RecommendationCategory.ANOMALY]
    assert engine.anomaly_active is False


# ----------------------------------------------------------------------
# Heating-curve producer: raise recommendation and flow excess
# ----------------------------------------------------------------------


def test_heating_curve_producer_recommends_raise_and_notes_flow_excess() -> None:
    data = {
        "power_consumption_hp": 2.0,
        "outdoor_temp": 0.0,
        "hc_a_heating_curve": 1.20,
        "hc_a_room_temp": 20.2,
        "hc_a_room_setpoint_heat_normal": 21.0,
        "hc_a_flow_temp": 45.0,
    }
    engine, advisor, analytics, _coordinator = _engine(data)
    analytics.observe_curve("a", 1.2, _day(8))
    _seed_days(analytics, "room_deviation_a", -0.9, days=8)
    # Learned flow curve: flow falls 0.5 K per K outdoor, so 40 degC at 0 degC.
    for outdoor in range(60):
        analytics.observe_flow_pair(float(outdoor), 40.0 - 0.5 * outdoor, T0 + timedelta(minutes=12 * outdoor))

    engine.observe(now=T0)

    recs = [rec for rec in advisor.active_recommendations if rec.category is RecommendationCategory.HEATING_CURVE]
    assert len(recs) == 1
    assert recs[0].current_value == 1.20
    assert recs[0].recommended_value == 1.22
    assert "room_temperature_below_target" in recs[0].reasons
    # The measured flow runs 5 K above the estimated requirement at 0 degC.
    assert "flow_temperature_above_estimated_requirement" in recs[0].reasons
    assert engine.curve_recommendations["a"]["recommended"] == 1.22


# ----------------------------------------------------------------------
# Forecast refresh without a weather entity
# ----------------------------------------------------------------------


async def test_dhw_price_window_without_weather_uses_cop_fallback() -> None:
    data = {"power_consumption_hp": 2.0}
    engine, advisor, _analytics, _coordinator = _engine(data, price_entity="sensor.price")
    price = SimpleNamespace(
        attributes={
            "unit_of_measurement": "EUR/kWh",
            "today": [{"start": _iso(_hour(i)), "price": 0.40 - 0.05 * i} for i in range(1, 7)],
        }
    )
    _configure_hass(engine, price=price)

    await engine.async_refresh_forecasts(now=T0)

    # No weather entity is configured, so the weather leg stays empty and every
    # price hour falls back to the typical COP of 3.5.
    assert engine.weather_hours == []
    assert engine.pv_hours == []
    assert len(engine.price_hours) == 6
    window = engine.dhw_window
    assert window is not None
    assert window["source"] == "electricity_price_forecast"
    assert window["heat_cost_eur_per_kwh"] < 0.1
    assert any(rec.category is RecommendationCategory.DHW for rec in advisor.active_recommendations)


async def test_dhw_price_window_prefers_the_observed_dhw_cop() -> None:
    data = {"power_consumption_hp": 2.0}
    engine, advisor, analytics, _coordinator = _engine(data, price_entity="sensor.price")
    # Observed DHW charging runs at COP 2.0 — well below the map's heating
    # expectation; the heat cost must be scored with the honest number.
    for _ in range(5):
        analytics.observe_cop_sample(5.0, 60.0, thermal_kw=2.0, electric_kw=1.0, hours=0.2, domain="dhw")
    price = SimpleNamespace(
        attributes={
            "unit_of_measurement": "EUR/kWh",
            "today": [{"start": _iso(_hour(i)), "price": 0.40 - 0.05 * i} for i in range(1, 7)],
        }
    )
    _configure_hass(engine, price=price)

    await engine.async_refresh_forecasts(now=T0)

    window = engine.dhw_window
    assert window is not None
    assert window["assumed_cop"] == 2.0
    # Cheapest hours 4-6 at 0.20/0.15/0.10 EUR with COP 2 -> mean 0.075.
    assert window["heat_cost_eur_per_kwh"] == pytest.approx(0.075, abs=0.001)
    assert any(rec.category is RecommendationCategory.DHW for rec in advisor.active_recommendations)


async def test_dhw_window_confidence_treats_zero_quality_as_zero() -> None:
    data = {"power_consumption_hp": 2.0}
    engine, advisor, _analytics, _coordinator = _engine(data, price_entity="sensor.price")
    # Every watched sample implausible: usable_fraction is 0.0, which must
    # lower the confidence, not read as "full quality" via `or`.
    for _ in range(3):
        advisor.observe(now=T0)
    advisor._quality = {
        key: type(quality)(samples=10, usable=0, unavailable=0, implausible=10, frozen=0)
        for key, quality in advisor._quality.items()
    }
    assert advisor.usable_fraction == 0.0
    price = SimpleNamespace(
        attributes={
            "unit_of_measurement": "EUR/kWh",
            "today": [{"start": _iso(_hour(i)), "price": 0.40 - 0.05 * i} for i in range(1, 7)],
        }
    )
    _configure_hass(engine, price=price)
    await engine.async_refresh_forecasts(now=T0)

    recs = [rec for rec in advisor.active_recommendations if rec.category is RecommendationCategory.DHW]
    assert recs
    assert recs[0].confidence == 0.25  # 0.55 * 0.0 + 0.25


def test_health_penalties_match_reason_codes_not_titles() -> None:
    engine, advisor, analytics, _coordinator = _engine({"power_consumption_hp": 2.0})
    for days_ago in range(1, 4):
        at = T0 - timedelta(days=days_ago)
        analytics.observe_metric("heat_sink_flow_rate", 1.2, at)
        analytics.observe_metric("compressor_starts", 10.0, at, mode="max")
    # A warning finding whose title shares no keyword with the domain name
    # must still penalize it through its machine reason code.
    from custom_components.idm_heatpump.predictive_advisor import Recommendation as _Recommendation
    from custom_components.idm_heatpump.predictive_advisor import RecommendationCategory as _Category
    from custom_components.idm_heatpump.predictive_advisor import RecommendationSeverity as _Severity

    advisor.submit(
        _Recommendation(
            id=f"anomaly_flow_rate_low_{T0:%Y%m%d}",
            category=_Category.ANOMALY,
            severity=_Severity.WARNING,
            title="Volumenstrom weit unterBaseline",
            reasons=("heat_circle_flow_below_baseline",),
        )
    )
    health = engine.health
    assert health["components"]["hydraulics"] == 70.0
    assert health["components"]["compressor"] == 100.0


# ----------------------------------------------------------------------
# Derived scores and pass-through properties
# ----------------------------------------------------------------------


def test_engine_exposes_analytics_and_demand_reason_guard() -> None:
    engine, _advisor, analytics, coordinator = _engine({"power_consumption_hp": 2.0})
    assert engine.analytics is analytics

    coordinator.web_supplement = None
    assert engine.demand_reason_label is None


def test_health_and_efficiency_scores_compose_every_domain() -> None:
    data = {"power_consumption_hp": 2.0, "outdoor_temp": 5.0, "hp_flow_temp": 30.0}
    engine, _advisor, analytics, _coordinator = _engine(data)
    _seed_days(analytics, "heat_sink_flow_rate", 1.5)
    _seed_days(analytics, "compressor_starts", 8.0)
    _seed_days(analytics, "dhw_charge_minutes", 60.0)
    for _ in range(10):
        analytics.observe_cop_sample(5.0, 30.0, thermal_kw=4.8, electric_kw=1.2, hours=0.2)

    efficiency = engine.efficiency
    assert efficiency["expected_cop"] == 4.0
    assert efficiency["observed_cop"] == 4.0
    assert efficiency["deviation_percent"] == 0.0
    assert efficiency["score"] == 100

    health = engine.health
    assert set(health["components"]) == {"hydraulics", "compressor", "dhw", "efficiency"}
    assert health["components"]["dhw"] == 100
    assert health["score"] == 100
    assert health["write_actions"] is False


class TestImplausibleRoomTemperature:
    """A circuit without a wired room sensor reports uninitialized memory (#504).

    -327.33 is finite and slipped through ``_number()``, so the engine fed it
    to the heat-loss regression, the room-deviation metric and the heat-demand
    plan while the advisor's quality tracker correctly reported 0 % usable.
    """

    def test_implausible_room_temp_is_treated_as_missing(self) -> None:
        engine, _advisor, analytics, _coordinator = _engine(
            {
                "outdoor_temp": 5.0,
                "power_consumption_hp": 2.0,
                "thermal_power_flow_sensor": 6.0,
                "hc_a_room_temp": -327.33,
                "hc_a_room_setpoint_heat_normal": 21.0,
            }
        )

        engine.observe()

        assert analytics.metric_baseline("room_deviation_a", T0) is None
        assert analytics.heat_loss_w_per_k is None  # no observe_heating sample

    def test_implausible_room_temp_never_reaches_the_plan_indoor_temperature(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        engine, _advisor, analytics, _coordinator = _engine(
            {"outdoor_temp": 5.0, "power_consumption_hp": 0.0, "hc_a_room_temp": -327.33}
        )
        engine._weather_hours = [(T0 + timedelta(hours=index), 5.0) for index in range(24)]
        monkeypatch.setattr(type(analytics), "heat_loss_w_per_k", property(lambda self: 2000.0))

        engine._compute_plan(T0)

        # indoor falls back to the 21 C default: 2 kW/K * (21-5) K * 24 h
        assert engine._plan == {"predicted_heat_demand_kwh": round(2.0 * 16.0 * 24.0, 1)}

    def test_polluted_room_deviation_storage_never_recommends(self) -> None:
        engine, advisor, _analytics, _coordinator = _engine(
            {"hc_a_heating_curve": 1.2, "hc_a_room_temp": -327.33, "hc_a_room_setpoint_heat_normal": 21.0}
        )
        # Simulate storage polluted before the plausibility filter existed.
        baseline = SimpleNamespace(days=10, median=-349.0)
        engine._analytics.metric_baseline = lambda name, now: baseline if name == "room_deviation_a" else None

        engine._produce_heating_curve(T0)

        assert not [
            recommendation
            for recommendation in advisor.active_recommendations
            if recommendation.category is RecommendationCategory.HEATING_CURVE
        ]

    def test_plausible_room_temp_still_feeds_the_models(self) -> None:
        engine, _advisor, analytics, _coordinator = _engine(
            {
                "outdoor_temp": 5.0,
                "power_consumption_hp": 2.0,
                "thermal_power_flow_sensor": 6.0,
                "hc_a_room_temp": 22.0,
                "hc_a_room_setpoint_heat_normal": 21.0,
            }
        )

        for offset in (5, 4, 3, 2, 1, 0):
            engine.observe(T0 - timedelta(days=offset))

        assert analytics.metric_baseline("room_deviation_a", T0) is not None


class TestAdvisorRoomTemperatureSources:
    """Read-only HA sensors stand in for circuits without a wired sensor (#504)."""

    def test_mapped_source_overrides_the_garbage_register(self) -> None:
        engine, _advisor, analytics, _coordinator = _engine(
            {
                "outdoor_temp": 5.0,
                "power_consumption_hp": 2.0,
                "thermal_power_flow_sensor": 6.0,
                "hc_a_room_temp": -327.33,  # uninitialized memory, no sensor wired
                "hc_a_room_setpoint_heat_normal": 21.0,
            }
        )
        engine._room_temp_entities = {"a": "sensor.room_a"}
        engine._hass.states.get = lambda entity_id: SimpleNamespace(state="22.0")

        engine.observe()

        # The deviation comes from the HA source, not the register garbage.
        for offset in (5, 4, 3, 2, 1, 0):
            engine.observe(T0 - timedelta(days=offset))
        baseline = analytics.metric_baseline("room_deviation_a", T0)
        assert baseline is not None
        assert abs(baseline.median - 1.0) < 0.2

    def test_unavailable_source_does_not_fall_back_to_the_garbage_register(self) -> None:
        engine, _advisor, analytics, _coordinator = _engine(
            {"outdoor_temp": 5.0, "power_consumption_hp": 2.0, "hc_a_room_temp": -327.33}
        )
        engine._room_temp_entities = {"a": "sensor.room_a"}
        engine._hass.states.get = lambda entity_id: None

        engine.observe()

        assert analytics.heat_loss_w_per_k is None

    def test_no_source_keeps_the_register_behaviour(self) -> None:
        engine, _advisor, analytics, _coordinator = _engine(
            {"outdoor_temp": 5.0, "power_consumption_hp": 2.0, "hc_a_room_temp": 22.0}
        )

        engine.observe()

        assert analytics.heat_loss_w_per_k is None  # needs thermal power; just no crash


@pytest.mark.parametrize("mode", [None, 0, 2, 4, 8, 5, 9, True, "1", float("nan")])
def test_building_model_rejects_nonexclusive_heating(mode: Any) -> None:
    data = {
        "hp_operating_mode": mode,
        "power_consumption_hp": 2.0,
        "thermal_power_flow_sensor": 8.0,
        "outdoor_temp": 5.0,
        "hc_a_room_temp": 21.0,
        "hc_a_room_setpoint_heat_normal": 21.0,
        "hc_a_flow_temp": 24.0,
        "hc_a_active_mode": 1,
        "hp_flow_temp": 50.0,
        "hp_return_temp": 45.0,
    }
    engine, _, analytics, _ = _engine(data)
    engine.observe(now=T0)
    engine.observe(now=T0 + timedelta(minutes=1))
    assert analytics.building_model["heat_fit_samples"] == 0
    assert analytics.building_model["flow_curve_samples"] == 0
    # The building-model gate does not disable general operating analytics.
    assert analytics._cop_map


@pytest.mark.parametrize(
    ("active", "setpoint", "expected"),
    [
        (1, 30.0, 1),
        (0, 30.0, 0),
        (2, 30.0, 0),
        (255, 30.0, 0),
        (True, 30.0, 0),
        ("1", 30.0, 0),
        (None, 30.0, 1),
        (None, 0.0, 0),
        (None, None, 0),
        (None, float("nan"), 0),
    ],
)
def test_building_model_requires_an_active_heating_circuit(active: Any, setpoint: Any, expected: int) -> None:
    data = {
        "hp_operating_mode": 1,
        "power_consumption_hp": 2.0,
        "thermal_power_flow_sensor": 4.0,
        "outdoor_temp": 5.0,
        "hc_a_room_temp": 21.0,
        "hc_a_room_setpoint_heat_normal": 21.0,
        "hc_a_flow_temp": 30.0,
        "hc_a_active_mode": active,
        "hc_a_setpoint_flow_temp": setpoint,
    }
    engine, _, analytics, _ = _engine(data)
    engine.observe(now=T0)
    assert analytics.building_model["heat_fit_samples"] == expected
    assert analytics.building_model["flow_curve_samples"] == expected


def test_building_model_uses_room_and_flow_only_from_the_heating_circuit() -> None:
    engine, _, analytics, coordinator = _engine(
        {
            "hp_operating_mode": 1,
            "power_consumption_hp": 2.0,
            "thermal_power_flow_sensor": 4.0,
            "outdoor_temp": 5.0,
            "hc_a_room_temp": 25.0,
            "hc_a_room_setpoint_heat_normal": 25.0,
            "hc_a_flow_temp": 20.0,
            "hc_a_active_mode": 0,
            "hc_b_room_temp": 21.0,
            "hc_b_room_setpoint_heat_normal": 21.0,
            "hc_b_flow_temp": 30.0,
            "hc_b_active_mode": 1,
        },
        circuits=("a", "b"),
    )
    engine.observe(now=T0)
    assert analytics._heat_fit.sx == 16.0
    assert analytics._flow_fit.sy == 30.0
    coordinator.data["hp_operating_mode"] = 4
    engine.observe(now=T0 + timedelta(minutes=1))
    assert analytics.building_model["heat_fit_samples"] == 1
    coordinator.data["hp_operating_mode"] = 1
    engine.observe(now=T0 + timedelta(minutes=2))
    assert analytics.building_model["heat_fit_samples"] == 2


# ----------------------------------------------------------------------
# Forecast.Solar core-integration source (hourly service, no attributes)
# ----------------------------------------------------------------------


class _FakeForecastSolarEntry:
    def __init__(self, config_entry_id: str) -> None:
        self.entity_id = "sensor.power_production_now"
        self.config_entry_id = config_entry_id
        self.domain = "forecast_solar"


class _FakeEntityRegistry:
    def __init__(self, entry: _FakeForecastSolarEntry | None) -> None:
        self._entry = entry

    def async_get(self, entity_id: str) -> _FakeForecastSolarEntry | None:
        return self._entry if entity_id == "sensor.power_production_now" else None


def _forecast_solar_response() -> dict[str, Any]:
    return {"service_response": {}, "wh_period": {_iso(_hour(i)): 1000.0 * i for i in range(1, 7)}}


async def test_pv_forecast_reads_the_forecast_solar_service(monkeypatch: pytest.MonkeyPatch) -> None:
    """Core Forecast.Solar sensors carry no hourly attributes; the advisor
    reads the integration's get_forecast service through the entity's
    config entry instead."""
    data = {"power_consumption_hp": 2.0}
    engine, _advisor, _analytics, _coordinator = _engine(data, pv_forecast_entity="sensor.power_production_now")

    registry = _FakeEntityRegistry(_FakeForecastSolarEntry("fs_entry"))
    # The engine resolves the registry module lazily; patch the stub module.
    import homeassistant.helpers.entity_registry as er_stub

    monkeypatch.setattr(er_stub, "async_get", lambda hass: registry)

    calls: dict[str, Any] = {}

    async def fake_call(domain, service, payload, blocking=False, return_response=False):
        calls["payload"] = payload
        response = _forecast_solar_response()
        response["wh_period"][_iso(_hour(28))] = 0.0
        response["wh_period"][_iso(_hour(34))] = 500.0
        return response

    engine._hass.services.async_call = fake_call
    await engine.async_refresh_forecasts(now=T0)
    assert [v for _, v in engine.outlook_pv[-2:]] == [0.0, 0.5]
    assert calls["payload"] == {"config_entry": "fs_entry", "resolution": "hourly"}
    # wh_period 1000..6000 Wh become 1..6 kWh per calendar hour.
    assert [(at - T0) // timedelta(hours=1) for at, _kwh in engine.pv_hours] == [1, 2, 3, 4, 5, 6]
    assert [round(kwh, 2) for _at, kwh in engine.pv_hours] == [1.0, 2.0, 3.0, 4.0, 5.0, 6.0]


async def test_pv_forecast_falls_back_when_the_entity_is_not_forecast_solar(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import homeassistant.helpers.entity_registry as er_stub

    data = {"power_consumption_hp": 2.0}
    engine, _advisor, _analytics, _coordinator = _engine(data, pv_forecast_entity="sensor.pv_forecast")
    # Registry knows the entity but it belongs to another integration.
    monkeypatch.setattr(er_stub, "async_get", lambda hass: _FakeEntityRegistry(None))
    service_called = False

    async def fake_call(*args: Any, **kwargs: Any) -> None:
        nonlocal service_called
        service_called = True

    engine._hass.services.async_call = fake_call
    # The state carries a Solcast-style attribute list the fallback parses.
    engine._hass.states.get = MagicMock(
        return_value=SimpleNamespace(
            attributes={"forecast": [{"period_start": _iso(_hour(i)), "pv_estimate": 1.0} for i in range(1, 4)]}
        )
    )
    await engine.async_refresh_forecasts(now=T0)

    assert service_called is False
    assert len(engine.pv_hours) == 3


async def test_pv_forecast_service_errors_fall_back_silently(monkeypatch: pytest.MonkeyPatch) -> None:
    import homeassistant.helpers.entity_registry as er_stub

    data = {"power_consumption_hp": 2.0}
    engine, _advisor, _analytics, _coordinator = _engine(data, pv_forecast_entity="sensor.power_production_now")
    monkeypatch.setattr(er_stub, "async_get", lambda hass: _FakeEntityRegistry(_FakeForecastSolarEntry("fs_entry")))

    async def failing_call(*args: Any, **kwargs: Any) -> None:
        raise OSError("service down")

    engine._hass.services.async_call = failing_call
    engine._hass.states.get = MagicMock(return_value=None)
    await engine.async_refresh_forecasts(now=T0)

    assert engine.pv_hours == []


async def test_pv_forecast_recognizes_the_live_registry_entry_shape(monkeypatch: pytest.MonkeyPatch) -> None:
    """Live shape on HA 2026.10: platform holds the integration, domain is
    the entity domain ("sensor"). The lookup must use the platform."""
    import homeassistant.helpers.entity_registry as er_stub

    class _LiveShapedEntry:
        entity_id = "sensor.power_production_now"
        config_entry_id = "fs_entry"
        domain = "sensor"  # entity domain, NOT the integration
        platform = "forecast_solar"

    data = {"power_consumption_hp": 2.0}
    engine, _advisor, _analytics, _coordinator = _engine(data, pv_forecast_entity="sensor.power_production_now")
    monkeypatch.setattr(er_stub, "async_get", lambda hass: _FakeEntityRegistry(_LiveShapedEntry()))

    async def fake_call(domain, service, payload, blocking=False, return_response=False):
        return _forecast_solar_response()

    engine._hass.services.async_call = fake_call
    await engine.async_refresh_forecasts(now=T0)
    assert [round(kwh, 1) for _at, kwh in engine.pv_hours] == [1.0, 2.0, 3.0, 4.0, 5.0, 6.0]


async def test_pv_forecast_service_without_wh_period_falls_back_to_the_sensor(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A service response without an hourly grid falls back to the attribute parsers."""
    import homeassistant.helpers.entity_registry as er_stub

    engine, _advisor, _analytics, _coordinator = _engine(
        {"power_consumption_hp": 2.0}, pv_forecast_entity="sensor.power_production_now"
    )
    monkeypatch.setattr(er_stub, "async_get", lambda hass: _FakeEntityRegistry(_FakeForecastSolarEntry("fs_entry")))

    async def empty_response(domain, service, payload, blocking=False, return_response=False):
        return {"service_response": {}}  # no wh_period at all

    engine._hass.services.async_call = empty_response
    engine._hass.states.get = MagicMock(
        return_value=SimpleNamespace(
            attributes={"forecast": [{"period_start": _iso(_hour(i)), "pv_estimate": 1.0} for i in range(1, 4)]}
        )
    )
    await engine.async_refresh_forecasts(now=T0)
    assert [round(kwh, 1) for _at, kwh in engine.pv_hours] == [1.0, 1.0, 1.0]


async def test_pv_forecast_service_skips_unreadable_wh_period_entries(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Negative watt-hours, booleans and unparseable stamps are not forecast
    data: the hourly grid is built from the readable entries alone."""
    import homeassistant.helpers.entity_registry as er_stub

    engine, _advisor, _analytics, _coordinator = _engine(
        {"power_consumption_hp": 2.0}, pv_forecast_entity="sensor.power_production_now"
    )
    monkeypatch.setattr(er_stub, "async_get", lambda hass: _FakeEntityRegistry(_FakeForecastSolarEntry("fs_entry")))

    async def noisy_response(domain, service, payload, blocking=False, return_response=False):
        return {
            "wh_period": {
                _iso(_hour(1)): 1000.0,
                _iso(_hour(2)): -5.0,  # negative: not a production forecast
                _iso(_hour(3)): True,  # boolean: not a number
                "garbage": 2000.0,  # unparseable stamp
                _iso(_hour(4)): 1000.0,
            }
        }

    engine._hass.services.async_call = noisy_response
    await engine.async_refresh_forecasts(now=T0)
    assert [(at - T0) // timedelta(hours=1) for at, _kwh in engine.pv_hours] == [1, 4]
    assert [kwh for _at, kwh in engine.pv_hours] == [1.0, 1.0]
    # The 8-day outlook is empty: hours 2-4 were dropped, nothing else was in range.
    assert engine.outlook_pv == [(T0 + timedelta(hours=1), 1.0), (T0 + timedelta(hours=4), 1.0)]


async def test_forecast_solar_lookup_declines_without_a_configured_entity() -> None:
    """Defensive guard: the service lookup refuses to run without an entity,
    even when the helper is called directly instead of through the refresh."""
    engine, _advisor, _analytics, _coordinator = _engine({"power_consumption_hp": 2.0})
    engine._pv_forecast_entity = None
    assert await engine._fetch_forecast_solar_hourly_kwh(T0) is None


# ----------------------------------------------------------------------
# Score warning events (idm_advisor_health_warning / _efficiency_warning)
# ----------------------------------------------------------------------


def test_evaluate_score_warnings_fires_once_with_hysteresis() -> None:
    state: dict[str, bool] = {}
    low = {"score": 59.0, "components": {"hydraulics": 40.0}}
    healthy = {"score": 75.0, "components": {"hydraulics": 100.0}}
    borderline = {"score": 65.0, "components": {"hydraulics": 90.0}}

    first = evaluate_score_warnings(state, health=low, efficiency={"score": 90})
    assert [event_type for event_type, _payload in first] == [EVENT_IDM_ADVISOR_HEALTH_WARNING]
    assert first[0][1] == {
        "type": "advisor_health",
        "active": True,
        "score": 59.0,
        "threshold": 60.0,
        "rearm_at": 70.0,
        "components": {"hydraulics": 40.0},
        "write_actions": False,
    }
    # Still low, or hovering between the two thresholds: nothing new.
    assert evaluate_score_warnings(state, health=low, efficiency={"score": 90}) == []
    assert evaluate_score_warnings(state, health=borderline, efficiency={"score": 90}) == []
    # Above the re-arm threshold the warning ends with active=False.
    recovered = evaluate_score_warnings(state, health=healthy, efficiency={"score": 90})
    assert [(event_type, payload["active"]) for event_type, payload in recovered] == [
        (EVENT_IDM_ADVISOR_HEALTH_WARNING, False)
    ]
    assert state == {"advisor_health": False}


def test_evaluate_score_warnings_covers_efficiency_and_ignores_missing_scores() -> None:
    state: dict[str, bool] = {"advisor_health": True}
    efficiency = {
        "score": 45,
        "expected_cop": 3.5,
        "observed_cop": 2.1,
        "deviation_percent": -40.0,
    }

    events = evaluate_score_warnings(state, health={"score": None, "components": {}}, efficiency=efficiency)

    assert [event_type for event_type, _payload in events] == [EVENT_IDM_ADVISOR_EFFICIENCY_WARNING]
    payload = events[0][1]
    assert payload["active"] is True
    assert payload["score"] == 45.0
    assert payload["expected_cop"] == 3.5
    assert payload["observed_cop"] == 2.1
    assert payload["deviation_percent"] == -40.0
    # A missing health score neither fires nor re-arms the existing warning.
    assert state == {"advisor_health": True, "advisor_efficiency": True}


def test_engine_fires_score_warnings_through_the_bus(monkeypatch: pytest.MonkeyPatch) -> None:
    engine, _advisor, _analytics, _coordinator = _engine({"power_consumption_hp": 2.0})
    monkeypatch.setattr(
        AdvisorEngine,
        "health",
        property(lambda self: {"score": 30.0, "components": {"compressor": 30.0}}),
    )
    monkeypatch.setattr(
        AdvisorEngine,
        "efficiency",
        property(
            lambda self: {
                "score": 55,
                "expected_cop": 4.0,
                "observed_cop": 3.0,
                "deviation_percent": -25.0,
            }
        ),
    )

    engine._produce_score_warnings()

    fired = [call.args for call in engine._hass.bus.async_fire.call_args_list]
    assert [event_type for event_type, _payload in fired] == [
        EVENT_IDM_ADVISOR_HEALTH_WARNING,
        EVENT_IDM_ADVISOR_EFFICIENCY_WARNING,
    ]
    assert all(payload["write_actions"] is False for _event_type, payload in fired)
    # Device trigger fields: the payload type is the trigger type of the device.
    assert [payload["type"] for _event_type, payload in fired] == ["advisor_health", "advisor_efficiency"]
    assert all("device_id" in payload for _event_type, payload in fired)

    # The second producer run stays silent: the warnings are already active.
    engine._hass.bus.async_fire.reset_mock()
    engine._produce_score_warnings()
    engine._hass.bus.async_fire.assert_not_called()


# ----------------------------------------------------------------------
# Dew point and condensation risk
# ----------------------------------------------------------------------


def test_dew_point_magnus_formula() -> None:
    assert dew_point_c(24.0, 70.0) == pytest.approx(18.2, abs=0.15)
    assert dew_point_c(20.0, 100.0) == pytest.approx(20.0, abs=0.05)
    assert dew_point_c(20.0, 0.0) is None
    assert dew_point_c(None, 50.0) is None
    assert dew_point_c(20.0, 150.0) is None
    assert dew_point_c(float("nan"), 50.0) is None
    assert dew_point_c(-243.04, 70.0) is None


def test_condensation_risk_needs_cooling_water_below_dew_point_plus_margin() -> None:
    risk = condensation_risk(water_temp_c=16.0, room_temp_c=24.0, humidity_pct=70.0, humidity_source="zone_room")

    assert risk is not None
    assert risk["dew_point_c"] == pytest.approx(18.2, abs=0.15)
    assert risk["margin_k"] == 1.0
    assert risk["humidity_pct"] == 70.0
    assert risk["humidity_source"] == "zone_room"
    # Below dew point plus the 1 K margin (18.2 + 1.0) there is a finding; at or above it none.
    assert condensation_risk(19.1, 24.0, 70.0, "zone_room") is not None
    assert condensation_risk(19.3, 24.0, 70.0, "zone_room") is None
    assert condensation_risk(16.0, 24.0, None, "none") is None
    assert condensation_risk(None, 24.0, 70.0, "zone_room") is None
    assert condensation_risk(-100.0, 24.0, 70.0, "zone_room") is None
    dew_point = dew_point_c(24.0, 70.0)
    assert dew_point is not None
    assert condensation_risk(dew_point + 1.0, 24.0, 70.0, "zone_room") is None


def _cooling_data(**overrides: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "hc_a_mode": 5,  # manual cooling
        "hc_a_setpoint_flow_cooling": 16.0,
        "hc_a_flow_temp": 17.0,
        "hc_a_room_temp": 24.0,
        "zm1_room1_humidity": 70.0,
        "zm1_room1_temp": 24.0,
    }
    data.update(overrides)
    return data


def test_condensation_producer_raises_and_retracts_the_finding() -> None:
    engine, advisor, _analytics, _coordinator = _engine(_cooling_data())
    data = dict(_cooling_data())

    engine._produce_condensation(data, T0)

    findings = [rec for rec in advisor.active_recommendations if rec.category is RecommendationCategory.ANOMALY]
    assert [rec.id for rec in findings] == [f"anomaly_condensation_risk_a_{T0.strftime('%Y%m%d')}"]
    finding = findings[0]
    assert finding.reasons == ("cooling_surface_below_dew_point",)
    assert finding.severity is RecommendationSeverity.WARNING
    assert finding.title_key == "anomaly_condensation_risk"
    assert finding.title_values == {"circuit": "A", "water": "17.0", "dew_point": "18.2"}
    assert finding.current_value == pytest.approx(18.2, abs=0.15)
    assert finding.recommended_value == pytest.approx(19.2, abs=0.15)
    assert "Measured cooling flow 17.0" in finding.description
    assert "70" in finding.description and "zm1_room1" in finding.description
    assert "Plant-wide estimate" in finding.description and "not a measured surface" in finding.description
    assert {"water", "dew_point", "circuit"} <= _template_names(TITLE_TEXTS["anomaly_condensation_risk"][0])

    # A warmer cooling setpoint resolves the condition: the finding is withdrawn.
    engine._produce_condensation(_cooling_data(hc_a_setpoint_flow_cooling=21.0, hc_a_flow_temp=21.5), T0)
    assert engine.anomaly_active is False


@pytest.mark.parametrize(
    "overrides",
    [
        {"hc_a_mode": 2},  # heating: no cooled surface
        {"hc_a_mode": 0},  # off
        {"hc_a_mode": None},  # no mode reading
        {"hc_a_mode": "nope"},  # unreadable mode
        {"hc_a_mode": 1, "hc_a_active_mode": 1},  # time program, currently heating
        {"hc_a_setpoint_flow_cooling": None, "hc_a_flow_temp": None},  # no surface temperature
        {"zm1_room1_temp": None},  # no paired zone-room temperature
        {"zm1_room1_humidity": None, "ext_humidity": None},  # no humidity
        {"zm1_room1_humidity": 250.0},  # implausible humidity
        {"zm1_room1_humidity": 0.0},  # undefined dew point
        {"zm1_room1_temp": None, "zm1_room2_temp": 24.0},  # unpaired room observations
        {"zm1_room1_humidity": None, "ext_humidity": 75.0},  # global GLT input is not a room pair
        {"zm1_room1_temp": -327.33},  # uninitialized room temperature
        {"zm1_room1_humidity": 40.0},  # dry enough: dew point far below the surface
    ],
)
def test_condensation_producer_stays_silent_without_a_risk(overrides: dict[str, Any]) -> None:
    engine, _advisor, _analytics, _coordinator = _engine(_cooling_data(**overrides))

    engine._produce_condensation(dict(engine._coordinator.data), T0)

    assert engine.anomaly_active is False


def test_condensation_producer_uses_paired_rooms_in_time_program_cooling() -> None:
    data = _cooling_data(hc_a_mode=1, hc_a_active_mode=2, ext_humidity=25.0)
    engine, advisor, _analytics, _coordinator = _engine(data)
    engine._produce_condensation(data, T0)
    finding = next(rec for rec in advisor.active_recommendations if rec.category is RecommendationCategory.ANOMALY)
    assert "zm1_room1" in finding.description and "70" in finding.description


def test_condensation_does_not_average_humidity_or_assume_room_assignment() -> None:
    data = _cooling_data(
        hc_a_flow_temp=17.5,
        hc_a_setpoint_flow_cooling=25.0,
        zm1_room1_humidity=80.0,
        zm1_room2_humidity=40.0,
        zm1_room2_temp=24.0,
    )
    engine, advisor, _analytics, _coordinator = _engine(data)
    engine._produce_condensation(data, T0)
    finding = advisor.active_recommendations[0]
    assert finding.current_value == pytest.approx(20.3, abs=0.15)
    assert "zm1_room1" in finding.description
    assert "room-to-circuit assignment unknown" in finding.description


@pytest.mark.parametrize(
    ("water", "requested", "phrase", "title_key"),
    [
        (23.0, 24.0, "less than 1 K above", "anomaly_condensation_risk"),
        (22.3, 24.0, "at the highest", "anomaly_condensation_risk"),
        (21.5, 24.0, "below", "anomaly_condensation_risk"),
        (25.0, 21.0, "Requested cooling flow (prospective)", "anomaly_condensation_setpoint_risk"),
        (None, 21.0, "Requested cooling flow (prospective)", "anomaly_condensation_setpoint_risk"),
    ],
)
def test_condensation_measured_and_prospective_risk_are_distinct(water, requested, phrase, title_key) -> None:
    data = _cooling_data(
        hc_a_flow_temp=water,
        hc_a_setpoint_flow_cooling=requested,
        zm1_room1_temp=25.0,
        zm1_room1_humidity=85.0,
    )
    engine, advisor, _analytics, _coordinator = _engine(data)
    engine._produce_condensation(data, T0)
    finding = advisor.active_recommendations[0]
    assert finding.title_key == title_key
    assert phrase in finding.description
    assert "not a measured surface" in finding.description
    assert finding.current_value == pytest.approx(22.3, abs=0.02)


def test_condensation_retracts_previous_day_and_can_be_snoozed() -> None:
    data = _cooling_data()
    engine, advisor, _analytics, _coordinator = _engine(data)
    engine._produce_condensation(data, T0)
    assert engine.anomaly_active
    engine._produce_condensation(_cooling_data(hc_a_mode=0), T0 + timedelta(days=1))
    assert not engine.anomaly_active
    engine._produce_condensation(data, T0 + timedelta(days=1))
    assert engine.anomaly_active
    advisor.is_snoozed = MagicMock(return_value=True)
    engine._produce_condensation(data, T0 + timedelta(days=1))
    assert not engine.anomaly_active


# ----------------------------------------------------------------------
# Outdoor sensor plausibility (plant outdoor vs. a weather entity)
# ----------------------------------------------------------------------


def _offset_days(count: int, delta: float, samples: int = 24) -> list[tuple[float, float, int, int]]:
    """``count`` qualified prior days whose plant-vs-weather delta is ``delta``."""
    return [(10.0 + delta / 2, 10.0 - delta / 2, samples, samples) for _ in range(count)]


def test_outdoor_sensor_offset_rule_and_windows() -> None:
    # 14 qualified days at exactly +3.0 K reach the documented threshold.
    finding = outdoor_sensor_offset(_offset_days(14, 3.0))
    assert finding == {"offset_k": 3.0, "days": 14}
    # A negative offset (weather warmer than the plant sensor) fires as well.
    negative = outdoor_sensor_offset(_offset_days(14, -4.5))
    assert negative == {"offset_k": -4.5, "days": 14}
    # Below the threshold, below the day floor or under-sampled: silent.
    assert outdoor_sensor_offset(_offset_days(14, 2.9)) is None
    assert outdoor_sensor_offset(_offset_days(13, 5.0)) is None
    assert outdoor_sensor_offset(_offset_days(13, 5.0) + [(15.0, 10.0, 1, 24)]) is None
    assert outdoor_sensor_offset(_offset_days(13, 5.0) + [(15.0, 10.0, 24, 2)]) is None
    # Only the last 30 days form the window.
    assert outdoor_sensor_offset(_offset_days(35, 5.0)) == {"offset_k": 5.0, "days": 30}


def test_outdoor_offset_producer_raises_and_retracts_the_finding() -> None:
    engine, advisor, analytics, _coordinator = _engine({"outdoor_temp": 25.0}, weather_entity="weather.home")
    engine._hass.states.get = lambda entity_id: SimpleNamespace(attributes={"temperature": "20.0"})
    for offset in range(1, 15):
        for hour in range(12):
            analytics.observe_outdoor_pair(25.0, 20.0, _day(offset).replace(hour=hour))

    engine._produce_outdoor_offset(T0)

    findings = [rec for rec in advisor.active_recommendations if rec.category is RecommendationCategory.ANOMALY]
    assert [rec.id for rec in findings] == [f"anomaly_outdoor_sensor_offset_{T0.strftime('%Y%m%d')}"]
    finding = findings[0]
    assert finding.reasons == ("outdoor_sensor_offset_vs_weather",)
    assert finding.severity is RecommendationSeverity.HINT
    assert finding.title_key == "anomaly_outdoor_sensor_offset"
    assert finding.title_values == {"offset": "+5.00", "days": "14"}
    assert finding.unit == "K"
    assert finding.current_value == 5.0
    # The weather source is no reference sensor: confidence is capped.
    assert finding.confidence == 0.5
    assert "weather.home" in finding.description
    assert "not a reference sensor" in finding.description
    assert finding.title_key in TITLE_TEXTS

    # Once the offset closes the finding is withdrawn, across day stamps.
    analytics._outdoor_pairs.clear()
    engine._produce_outdoor_offset(T0 + timedelta(days=1))
    assert engine.anomaly_active is False


def test_outdoor_offset_producer_stays_silent_without_usable_pairs() -> None:
    engine, _advisor, analytics, _coordinator = _engine({"outdoor_temp": 25.0}, weather_entity="weather.home")
    # An unavailable weather entity records no weather samples: no day
    # qualifies, whatever the plant sensor reported.
    for offset in range(1, 15):
        for hour in range(12):
            analytics.observe_outdoor_pair(25.0, None, _day(offset).replace(hour=hour))
    engine._produce_outdoor_offset(T0)
    assert engine.anomaly_active is False

    # Without a configured weather entity the finding is never produced.
    engine2, advisor2, analytics2, _coordinator2 = _engine({"outdoor_temp": 25.0})
    for offset in range(1, 15):
        for hour in range(12):
            analytics2.observe_outdoor_pair(25.0, 20.0, _day(offset).replace(hour=hour))
    engine2._produce_outdoor_offset(T0)
    assert advisor2.active_recommendations == ()


def _weather_state(temperature, unit="°C", *, reported=T0, condition="cloudy"):
    return SimpleNamespace(
        state=condition, last_reported=reported, attributes={"temperature": temperature, "temperature_unit": unit}
    )


def test_weather_temperature_reads_only_plausible_current_conditions() -> None:
    engine, _advisor, _analytics, _coordinator = _engine({}, weather_entity="weather.home")
    engine._hass.states.get = lambda entity_id: _weather_state(4.5)
    assert engine._weather_temperature(T0) == 4.5
    engine._hass.states.get = lambda entity_id: _weather_state(41.0, "°F")
    assert engine._weather_temperature(T0) == 5.0
    engine._hass.states.get = lambda entity_id: _weather_state(104.0, "°F")
    assert engine._weather_temperature(T0) == 40.0  # range applies after conversion
    for state in (
        _weather_state(500.0),
        _weather_state("-6.0"),
        _weather_state(5.0, None),
        _weather_state(5.0, "K"),
        _weather_state(5.0, condition="unavailable"),
        _weather_state(5.0, condition="unknown"),
        _weather_state(5.0, reported=None),
        _weather_state(5.0, reported=T0.replace(tzinfo=None)),
        _weather_state(5.0, reported=T0 - timedelta(hours=3)),
        _weather_state(5.0, reported=T0 + timedelta(minutes=1)),
        SimpleNamespace(state="cloudy", last_reported=T0, attributes=None),
        None,
        "not-a-state",
    ):
        engine._hass.states.get = lambda entity_id, state=state: state
        assert engine._weather_temperature(T0) is None

    engine2, _advisor2, _analytics2, _coordinator2 = _engine({})
    engine2._hass.states.get = lambda entity_id: _weather_state(4.5)
    assert engine2._weather_temperature(T0) is None


def test_equivalent_fahrenheit_weather_and_nonoverlapping_sources_never_flag_offset() -> None:
    engine, _advisor, analytics, _coordinator = _engine({"outdoor_temp": 5.0}, weather_entity="weather.home")
    for offset in range(1, 15):
        for hour in range(12):
            at = _day(offset).replace(hour=hour)
            engine._hass.states.get = lambda entity_id, at=at: _weather_state(41.0, "°F", reported=at)
            analytics.observe_outdoor_pair(5.0, engine._weather_temperature(at), at)
    assert len(analytics.outdoor_pair_days(T0)) == 14
    engine._produce_outdoor_offset(T0)
    assert not engine.anomaly_active
    analytics._outdoor_pairs.clear()
    for offset in range(1, 15):
        for hour in range(12):
            analytics.observe_outdoor_pair(0.0, None, _day(offset).replace(hour=hour))
            analytics.observe_outdoor_pair(None, 10.0, _day(offset).replace(hour=hour + 12))
    engine._produce_outdoor_offset(T0)
    assert not engine.anomaly_active
    assert analytics.outdoor_pair_days(T0) == []


def test_outdoor_offset_producer_honors_snoozed_reason() -> None:
    engine, advisor, analytics, _coordinator = _engine({"outdoor_temp": 25.0}, weather_entity="weather.home")
    engine._hass.states.get = lambda entity_id: SimpleNamespace(attributes={"temperature": "20.0"})
    for offset in range(1, 15):
        for hour in range(12):
            analytics.observe_outdoor_pair(25.0, 20.0, _day(offset).replace(hour=hour))
    engine._produce_outdoor_offset(T0)
    assert engine.anomaly_active
    assert advisor.snooze("outdoor_sensor_offset_vs_weather", 7, now=T0) is True
    engine._produce_outdoor_offset(T0 + timedelta(days=1))
    assert engine.anomaly_active is False


def test_baseline_anomaly_producer_leaves_the_new_findings_active() -> None:
    """The dedicated producers own their lifecycle; the blanket retraction must not touch them."""
    data = {"outdoor_temp": 25.0, "power_consumption_hp": 2.0, "heat_sink_flow_rate": 1.0}
    engine, advisor, analytics, _coordinator = _engine(data, weather_entity="weather.home")
    engine._hass.states.get = lambda entity_id: SimpleNamespace(attributes={"temperature": "20.0"})
    _seed_days(analytics, "heat_sink_flow_rate", 1.5)
    _seed_days(analytics, "heat_sink_flow_rate:heating", 1.5)
    _seed_today(analytics, "heat_sink_flow_rate:heating", 1.0)
    for offset in range(1, 15):
        for hour in range(12):
            analytics.observe_supply_outdoor(-5.0, _day(offset).replace(hour=hour))
        for hour in range(12):
            analytics.observe_outdoor_pair(25.0, 20.0, _day(offset).replace(hour=hour))
        for _ in range(24):
            analytics.observe_supply_sample("a", 2.0, _day(offset))
    engine.observe(now=T0)  # first observe runs all producers
    assert engine.anomaly_active
    categories = {rec.id.rsplit("_", 1)[0] for rec in advisor.active_recommendations}
    assert any(rec_id.startswith("anomaly_outdoor_sensor_offset") for rec_id in categories)
    assert any(rec_id.startswith("anomaly_capacity_limit") for rec_id in categories)
    assert any(rec_id.startswith("anomaly_flow_rate_low") for rec_id in categories)
    # A second producer run must not withdraw the dedicated findings.
    engine._last_producer_run = None
    engine.observe(now=T0 + timedelta(minutes=30))
    topics = {rec.id.rsplit("_", 1)[0] for rec in advisor.active_recommendations}
    assert "anomaly_outdoor_sensor_offset" in topics
    assert "anomaly_capacity_limit_a" in topics


# ----------------------------------------------------------------------
# Capacity limit (cold-day undersupply per circuit)
# ----------------------------------------------------------------------


def test_capacity_limit_rule_and_windows() -> None:
    # Three undersupplied cold days reach the documented rule.
    cold = [(-5.0, 24, 24, 48.0)]
    finding = capacity_limit_finding(cold * 3)
    assert finding is not None
    assert finding["cold_days"] == 3
    assert finding["undersupplied_days"] == 3
    assert finding["required_days"] == 2
    assert finding["mean_shortfall_k"] == 2.0
    assert finding["coldest_mean_c"] == -5.0
    # Fewer than three cold days: silent, even when all are undersupplied.
    assert capacity_limit_finding(cold * 2) is None
    # Three cold days but only one undersupplied: below the required two.
    mixed = cold + [(-5.0, 24, 2, 3.0), (-5.0, 24, 2, 3.0)]
    assert capacity_limit_finding(mixed) is None
    # Only the last 14 days form the window: cold days older than that are out.
    history = [(-20.0, 24, 24, 24.0)] * 5 + [(10.0, 24, 24, 24.0)] * 14
    assert capacity_limit_finding(history) is None
    # A day with too few samples cannot qualify, whatever its share.
    assert capacity_limit_finding([(-5.0, 4, 4, 8.0)] * 5) is None
    # A day without an outdoor mean cannot be classified as cold.
    assert capacity_limit_finding([(None, 24, 24, 24.0)] * 5) is None


def test_capacity_limit_producer_flags_and_retracts_per_circuit() -> None:
    engine, advisor, analytics, _coordinator = _engine(
        {"outdoor_temp": -5.0, "hc_a_room_temp": 19.0, "hc_a_room_setpoint_heat_normal": 21.0},
        circuits=("a", "b"),
    )
    for offset in (3, 2, 1):
        day = T0.astimezone(_TEST_ZONE).replace(hour=12) - timedelta(days=offset)
        for hour in range(6, 18):
            analytics.observe_supply_outdoor(-5.0, day.replace(hour=hour))
        for _ in range(24):
            analytics.observe_supply_sample("a", 2.0, day)
            analytics.observe_supply_sample("b", 0.2, day)

    engine._produce_capacity_limits(T0)

    findings = [rec for rec in advisor.active_recommendations if rec.category is RecommendationCategory.ANOMALY]
    assert [rec.id for rec in findings] == [f"anomaly_capacity_limit_a_{T0.strftime('%Y%m%d')}"]
    finding = findings[0]
    assert finding.reasons == ("room_setpoint_unmet_on_cold_days",)
    assert finding.severity is RecommendationSeverity.WARNING
    assert finding.title_key == "anomaly_capacity_limit"
    assert finding.title_values == {"circuit": "A", "undersupplied": "3", "cold_days": "3"}
    assert finding.current_value == 2.0
    assert finding.confidence <= 0.7
    assert "no max-flow or capacity register" in finding.description
    assert "not a diagnosis" in finding.description
    assert "coldest day mean -5.0 °C" in finding.description
    assert "mean shortfall 2.0 K" in finding.description

    # Without undersupplied days the finding is withdrawn, per circuit.
    analytics._supply_days.clear()
    engine._produce_capacity_limits(T0 + timedelta(days=1))
    assert engine.anomaly_active is False


def test_capacity_limit_producer_honors_snoozed_reason() -> None:
    engine, advisor, analytics, _coordinator = _engine(
        {"outdoor_temp": -5.0, "hc_a_room_temp": 19.0, "hc_a_room_setpoint_heat_normal": 21.0}
    )
    for offset in (3, 2, 1):
        day = T0.astimezone(_TEST_ZONE).replace(hour=12) - timedelta(days=offset)
        for hour in range(6, 18):
            analytics.observe_supply_outdoor(-5.0, day.replace(hour=hour))
        for _ in range(24):
            analytics.observe_supply_sample("a", 2.0, day)
    engine._produce_capacity_limits(T0)
    assert engine.anomaly_active
    assert advisor.snooze("room_setpoint_unmet_on_cold_days", 7, now=T0) is True
    engine._produce_capacity_limits(T0 + timedelta(days=1))
    assert engine.anomaly_active is False


def test_observe_feeds_the_offset_and_supply_stores() -> None:
    data = {
        "outdoor_temp": -3.0,
        "power_consumption_hp": 2.0,
        "hc_a_room_temp": 19.5,
        "hc_a_room_setpoint_heat_normal": 21.0,
    }
    engine, _advisor, analytics, _coordinator = _engine(data, weather_entity="weather.home")
    engine._hass.states.get = lambda entity_id: _weather_state(-6.0)

    engine.observe(now=T0)

    # Today is a partial day and stays out of the accessors, but the stores
    # hold its aggregates: one plant sample, one weather sample, and a 1.5 K
    # undersupplied heating sample for circuit a.
    assert analytics.outdoor_pair_days(T0) == []
    assert list(analytics._outdoor_pairs.values()) == [[-3.0, 1.0, -6.0, T0.timestamp() // 3600]]
    assert list(analytics._supply_days["a"].values()) == [[1.0, 1.0, 1.5]]
    assert list(analytics._supply_day_outdoor.values()) == [[-3.0, 1.0, T0.timestamp() // 3600]]

    # A circuit that does not heat to its setpoint contributes no sample.
    engine._coordinator.data["hc_a_mode"] = 0  # off
    engine.observe(now=T0 + timedelta(minutes=1))
    assert sum(row[0] for row in analytics._supply_days["a"].values()) == 1.0


# ----------------------------------------------------------------------
# Forecast summary for the AI report facts
# ----------------------------------------------------------------------


def test_forecast_summary_summarizes_the_cached_hours() -> None:
    engine, _advisor, _analytics, _coordinator = _engine({})
    engine._weather_hours = [(_hour(1), 5.0), (_hour(2), 3.0), (_hour(30), -8.0)]
    engine._price_hours = [(_hour(1), 0.2), (_hour(2), 0.06), (_hour(26), 0.4)]
    engine._pv_hours = [(_hour(1), 1.0), (_hour(30), 9.0)]

    summary = forecast_summary(
        now=T0,
        weather_hours=engine.weather_hours,
        price_hours=engine.price_hours,
        pv_hours=engine.pv_hours,
    )

    assert summary == {
        "weather_24h_min_c": 3.0,
        "weather_24h_max_c": 5.0,
        "weather_24h_mean_c": 4.0,
        "weather_8d_min_c": -8.0,
        "price_24h_min_eur_per_kwh": 0.06,
        "price_24h_max_eur_per_kwh": 0.2,
        "price_24h_mean_eur_per_kwh": 0.13,
        "price_cheapest_hour_utc": _hour(2).hour,
        "pv_24h_kwh": 1.0,
    }
    assert engine.forecast_summary(now=T0) == summary


def test_forecast_summary_leaves_missing_sources_empty() -> None:
    assert forecast_summary(now=T0, weather_hours=[], price_hours=[], pv_hours=[]) == {
        "weather_24h_min_c": None,
        "weather_24h_max_c": None,
        "weather_24h_mean_c": None,
        "weather_8d_min_c": None,
        "price_24h_min_eur_per_kwh": None,
        "price_24h_max_eur_per_kwh": None,
        "price_24h_mean_eur_per_kwh": None,
        "price_cheapest_hour_utc": None,
        "pv_24h_kwh": None,
    }
