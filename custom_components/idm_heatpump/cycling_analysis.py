"""Cycling figures computed from the recorded compressor starts and runs."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from homeassistant.util import dt as dt_util


@dataclass(frozen=True)
class CycleRecord:
    """One completed compressor run with its end time."""

    # Timezone-aware UTC.
    ended: datetime
    duration_seconds: float


@dataclass(frozen=True)
class CyclingAssessment:
    """Result of judging the recorded starts and runs against the limits."""

    conspicuous: bool
    # Subset of "starts_per_hour", "critical_run", "starts_per_day".
    triggers: tuple[str, ...]
    starts_last_hour: int
    max_starts_any_hour_24h: int
    starts_last_day: int
    critical_runs_last_day: int


def starts_since(events: Sequence[datetime], since: datetime) -> int:
    """Count the start events in ``[since, now]``."""
    return sum(event >= since for event in events)


def max_starts_in_any_hour(events: Sequence[datetime], now: datetime, within: timedelta) -> int:
    """Return the busiest rolling hour among the events inside ``within``.

    Among the events in ``[now - within, now]``, the maximum over every event
    ``t`` of the number of events in ``[t, t + 1 h)``; 0 without events.
    """
    relevant = [event for event in events if now - within <= event <= now]
    maximum = 0
    for start in relevant:
        horizon = start + timedelta(hours=1)
        count = sum(start <= event < horizon for event in relevant)
        maximum = max(maximum, count)
    return maximum


def shortest_pause_minutes(
    starts: Sequence[datetime],
    stops: Sequence[datetime],
    now: datetime,
) -> float | None:
    """Shortest pause between a compressor stop observed today and the next start.

    For every stop that fell on the local calendar day of ``now`` at ``S``,
    the first start after it up to ``now``; the pause in minutes; the
    minimum, rounded to 1 decimal; ``None`` without a pair. Pairing the
    observed stops keeps a defrost-born run — which leaves no cycle record —
    from disguising the real off time (#757).
    """
    local_day = dt_util.as_local(now).date()
    best: float | None = None
    for stop in stops:
        if dt_util.as_local(stop).date() != local_day:
            continue
        following = [start for start in starts if stop < start <= now]
        if not following:
            continue
        pause = (min(following) - stop).total_seconds() / 60.0
        if best is None or pause < best:
            best = pause
    return None if best is None else round(best, 1)


def short_runs(records: Sequence[CycleRecord], since: datetime, *, shorter_than_minutes: int) -> int:
    """Count the records that ended at or after ``since`` and ran too briefly."""
    return sum(record.ended >= since and record.duration_seconds < shorter_than_minutes * 60 for record in records)


def minutes_per_start(
    records: Sequence[CycleRecord],
    now: datetime,
    *,
    window: timedelta | None = None,
    minimum_runs: int = 3,
) -> float | None:
    """Mean run duration in minutes of the records ended within the window.

    ``None`` below ``minimum_runs`` records. ``window=None`` means all records.
    """
    if window is None:
        selected = list(records)
    else:
        selected = [record for record in records if now - window <= record.ended <= now]
    if len(selected) < minimum_runs:
        return None
    return round(sum(record.duration_seconds for record in selected) / len(selected) / 60.0, 1)


def assess_cycling(
    starts: Sequence[datetime],
    records: Sequence[CycleRecord],
    now: datetime,
    *,
    starts_per_hour: int,
    critical_run_minutes: int,
    starts_per_day: int,
) -> CyclingAssessment:
    """Judge the recorded starts and runs against the configured limits.

    ``starts_per_day`` 0 means off. A rolling hour with more than
    ``starts_per_hour`` starts, one run of the last 24 h shorter than
    ``critical_run_minutes``, or more than ``starts_per_day`` starts within
    24 hours mark conspicuous cycling.
    """
    day_window = timedelta(days=1)
    max_starts = max_starts_in_any_hour(starts, now, day_window)
    starts_last_day = starts_since(starts, now - day_window)
    critical_runs = short_runs(records, now - day_window, shorter_than_minutes=critical_run_minutes)

    triggers: list[str] = []
    if max_starts > starts_per_hour:
        triggers.append("starts_per_hour")
    if critical_runs >= 1:
        triggers.append("critical_run")
    if starts_per_day > 0 and starts_last_day > starts_per_day:
        triggers.append("starts_per_day")

    return CyclingAssessment(
        conspicuous=bool(triggers),
        triggers=tuple(triggers),
        starts_last_hour=starts_since(starts, now - timedelta(hours=1)),
        max_starts_any_hour_24h=max_starts,
        starts_last_day=starts_last_day,
        critical_runs_last_day=critical_runs,
    )
