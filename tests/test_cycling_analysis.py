"""Tests for the pure cycling figures behind the conspicuous-cycling marker."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone

import pytest

from custom_components.idm_heatpump import cycling_analysis
from custom_components.idm_heatpump.cycling_analysis import (
    CycleRecord,
    CyclingAssessment,
    assess_cycling,
    max_starts_in_any_hour,
    minutes_per_start,
    short_runs,
    shortest_pause_minutes,
    starts_since,
)

#: A fixed UTC+1 zone so the local calendar day differs from the UTC day.
LOCAL_ZONE = timezone(timedelta(hours=1))


@pytest.fixture
def local_zone(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pin the local conversion the way the integration reads it."""
    monkeypatch.setattr(cycling_analysis.dt_util, "as_local", lambda value: value.astimezone(LOCAL_ZONE))


def _record(ended: datetime, minutes: float) -> CycleRecord:
    return CycleRecord(ended=ended, duration_seconds=minutes * 60)


def _starts(*moments: datetime) -> list[datetime]:
    return list(moments)


def test_starts_since_counts_the_inclusive_window() -> None:
    now = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
    events = _starts(now - timedelta(hours=2), now - timedelta(minutes=30), now - timedelta(minutes=10), now)

    assert starts_since(events, now - timedelta(hours=1)) == 3
    assert starts_since(events, now - timedelta(hours=3)) == 4
    assert starts_since([], now - timedelta(hours=1)) == 0
    # An event exactly at ``since`` counts: the lower bound is inclusive.
    assert starts_since([now - timedelta(hours=1)], now - timedelta(hours=1)) == 1


def test_max_starts_in_any_hour_counts_rolling_windows() -> None:
    now = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
    events = _starts(
        now - timedelta(hours=2),
        now - timedelta(minutes=50),
        now - timedelta(minutes=20),
        now - timedelta(minutes=5),
    )

    assert max_starts_in_any_hour(events, now, timedelta(days=1)) == 3
    # Events outside the observed window never enter a rolling hour.
    assert max_starts_in_any_hour(events, now, timedelta(hours=1)) == 3
    assert max_starts_in_any_hour(_starts(now - timedelta(hours=2), now), now, timedelta(hours=1)) == 1
    assert max_starts_in_any_hour([], now, timedelta(days=1)) == 0


def test_exactly_n_starts_in_an_hour_are_not_conspicuous_n_plus_one_are() -> None:
    now = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
    three = _starts(now - timedelta(minutes=59), now - timedelta(minutes=30), now)

    at_limit = assess_cycling(three, [], now, starts_per_hour=3, critical_run_minutes=6, starts_per_day=0)
    assert at_limit.conspicuous is False
    assert at_limit.max_starts_any_hour_24h == 3

    over_limit = assess_cycling(
        [three[0], three[1], three[2], now - timedelta(minutes=10)],
        [],
        now,
        starts_per_hour=3,
        critical_run_minutes=6,
        starts_per_day=0,
    )
    assert over_limit.conspicuous is True
    assert over_limit.triggers == ("starts_per_hour",)
    assert over_limit.starts_last_hour == 4


def test_four_starts_across_the_hour_boundary_stay_quiet_at_limit_three() -> None:
    """The rolling hour is half-open: a start one hour old has left every later window."""
    now = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
    starts = _starts(
        datetime(2026, 12, 1, 8, 0, tzinfo=UTC),
        datetime(2026, 12, 1, 8, 20, tzinfo=UTC),
        datetime(2026, 12, 1, 8, 40, tzinfo=UTC),
        now,
    )

    quiet = assess_cycling(starts, [], now, starts_per_hour=3, critical_run_minutes=6, starts_per_day=0)
    assert quiet.conspicuous is False
    assert quiet.max_starts_any_hour_24h == 3

    # An extra start at 08:55 fills the 08:20 window to four.
    over = assess_cycling(
        [*starts[:3], datetime(2026, 12, 1, 8, 55, tzinfo=UTC), now],
        [],
        now,
        starts_per_hour=3,
        critical_run_minutes=6,
        starts_per_day=0,
    )
    assert over.conspicuous is True
    assert over.triggers == ("starts_per_hour",)
    assert over.max_starts_any_hour_24h == 4


def test_shortest_pause_minutes_reports_the_rounded_minimum(local_zone: None) -> None:
    now = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
    stops = [datetime(2026, 12, 1, 10, 0, tzinfo=UTC), datetime(2026, 12, 1, 11, 0, tzinfo=UTC)]
    starts = _starts(datetime(2026, 12, 1, 10, 25, tzinfo=UTC), datetime(2026, 12, 1, 11, 4, 30, tzinfo=UTC))

    assert shortest_pause_minutes(starts, stops, now) == 4.5


def test_shortest_pause_ignores_pairs_across_midnight(local_zone: None) -> None:
    """A stop that fell yesterday has no "next start" of today."""
    # Local midnight is 23:00 UTC: the compressor stopped 23:50 local, the
    # next compressor start came 00:05 local the following day.
    stop = datetime(2026, 12, 1, 22, 50, tzinfo=UTC)
    next_start = datetime(2026, 12, 1, 23, 5, tzinfo=UTC)
    now = datetime(2026, 12, 1, 23, 10, tzinfo=UTC)

    assert shortest_pause_minutes(_starts(next_start), [stop], now) is None

    # The same pause inside the local day of ``now`` is measured.
    same_day_stop = datetime(2026, 12, 1, 23, 2, tzinfo=UTC)
    same_day_start = datetime(2026, 12, 1, 23, 9, tzinfo=UTC)
    assert shortest_pause_minutes(_starts(same_day_start), [same_day_stop], now) == 7.0


def test_shortest_pause_returns_none_without_a_usable_pair(local_zone: None) -> None:
    now = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
    stop = now - timedelta(minutes=30)

    assert shortest_pause_minutes([], [], now) is None
    assert shortest_pause_minutes([], [stop], now) is None
    # A start before the stop is not a pause.
    assert shortest_pause_minutes(_starts(now - timedelta(minutes=40)), [stop], now) is None


def test_short_runs_counts_only_runs_below_the_threshold_ended_since() -> None:
    now = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
    since = now - timedelta(days=1)
    records = [
        _record(since, 5.0),
        _record(now - timedelta(hours=2), 6.0),
        _record(now - timedelta(hours=1), 5.9),
        _record(now - timedelta(days=2), 4.0),
    ]

    # A run of exactly six minutes is not short below a six-minute threshold.
    assert short_runs(records, since, shorter_than_minutes=6) == 2
    assert short_runs(records, now - timedelta(minutes=90), shorter_than_minutes=6) == 1
    assert short_runs([], since, shorter_than_minutes=6) == 0


def test_runs_are_evaluated_in_stored_order_and_out_of_order_input(local_zone: None) -> None:
    now = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
    starts = _starts(now - timedelta(minutes=10), now - timedelta(minutes=25))
    stops = [now - timedelta(minutes=20), now - timedelta(minutes=5)]
    records = [_record(now - timedelta(minutes=20), 5.0), _record(now - timedelta(minutes=5), 8.0)]

    assert shortest_pause_minutes(starts, stops, now) == 10.0
    shuffled = [records[1], records[0]]
    assert short_runs(shuffled, now - timedelta(hours=1), shorter_than_minutes=6) == 1


def test_minutes_per_start_needs_the_minimum_sample(local_zone: None) -> None:
    now = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
    records = [
        _record(now - timedelta(hours=5), 10.0),
        _record(now - timedelta(hours=3), 20.0),
        _record(now - timedelta(hours=1), 30.0),
    ]

    assert minutes_per_start(records, now) == 20.0
    assert minutes_per_start(records[:2], now) is None
    assert minutes_per_start(records[:2], now, minimum_runs=2) == 15.0


def test_minutes_per_start_window_limits_the_sample(local_zone: None) -> None:
    now = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
    records = [
        _record(now - timedelta(days=3), 5.0),
        _record(now - timedelta(hours=6), 10.0),
        _record(now - timedelta(hours=2), 40.0),
    ]

    assert minutes_per_start(records, now, window=timedelta(days=1), minimum_runs=2) == 25.0
    # A window this short only holds the most recent record.
    assert minutes_per_start(records, now, window=timedelta(hours=5), minimum_runs=1) == 40.0
    assert minutes_per_start(records[:1], now, window=timedelta(days=1)) is None


def test_window_boundary_record_at_the_exact_horizon_counts(local_zone: None) -> None:
    now = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
    boundary = _record(now - timedelta(days=1), 12.0)
    older = _record(now - timedelta(days=2), 99.0)

    assert minutes_per_start([boundary, older], now, window=timedelta(days=1), minimum_runs=1) == 12.0


def test_assess_cycling_empty_inputs_stay_quiet() -> None:
    now = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)

    assert assess_cycling(
        [], [], now, starts_per_hour=3, critical_run_minutes=6, starts_per_day=0
    ) == CyclingAssessment(
        conspicuous=False,
        triggers=(),
        starts_last_hour=0,
        max_starts_any_hour_24h=0,
        starts_last_day=0,
        critical_runs_last_day=0,
    )


def test_a_run_of_exactly_the_critical_minutes_is_not_critical() -> None:
    now = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)

    at_threshold = [_record(now - timedelta(hours=2), 6.0)]
    assessment = assess_cycling([], at_threshold, now, starts_per_hour=3, critical_run_minutes=6, starts_per_day=0)
    assert assessment.conspicuous is False
    assert assessment.critical_runs_last_day == 0

    below = [_record(now - timedelta(hours=2), 5.9)]
    assessment = assess_cycling([], below, now, starts_per_hour=3, critical_run_minutes=6, starts_per_day=0)
    assert assessment.conspicuous is True
    assert assessment.triggers == ("critical_run",)
    assert assessment.critical_runs_last_day == 1


def test_daily_start_limit_triggers_only_above_the_mark_and_only_when_on() -> None:
    now = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
    six_starts = [now - timedelta(hours=3, minutes=m) for m in range(0, 60, 10)]

    at_limit = assess_cycling(six_starts, [], now, starts_per_hour=6, critical_run_minutes=1, starts_per_day=6)
    assert at_limit.starts_last_day == 6
    assert at_limit.conspicuous is False

    over_limit = assess_cycling(
        [*six_starts, now - timedelta(hours=2)], [], now, starts_per_hour=6, critical_run_minutes=1, starts_per_day=6
    )
    assert "starts_per_day" in over_limit.triggers
    assert over_limit.conspicuous is True

    # 0 switches the daily limit off.
    off = assess_cycling(six_starts, [], now, starts_per_hour=6, critical_run_minutes=1, starts_per_day=0)
    assert off.conspicuous is False


def test_multiple_triggers_are_reported_together() -> None:
    now = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
    starts = [
        now - timedelta(minutes=50),
        now - timedelta(minutes=40),
        now - timedelta(minutes=30),
        now - timedelta(minutes=20),
    ]
    records = [_record(now - timedelta(minutes=25), 2.0)]

    assessment = assess_cycling(starts, records, now, starts_per_hour=3, critical_run_minutes=6, starts_per_day=99)

    assert assessment.triggers == ("starts_per_hour", "critical_run")
    assert assessment.starts_last_hour == 4
    assert assessment.max_starts_any_hour_24h == 4
    assert assessment.starts_last_day == 4
