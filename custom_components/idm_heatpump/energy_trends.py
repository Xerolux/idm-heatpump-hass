"""Trends and comparisons over the energy ledger's day records."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, timedelta
from statistics import median
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from .energy_ledger import DayRecord

#: A day feeds the mild-day figure only when the outdoor temperature was
#: observed for at least this many hours (the ledger's own coverage rule).
_MIN_OUTDOOR_HOURS_PER_DAY: Final = 18.0
#: A day counts as a standby day when the heat pump stood still this long.
_MIN_STANDBY_HOURS: Final = 4.0
_RECENT_WINDOW_DAYS: Final = 7
_REFERENCE_WINDOW_DAYS: Final = 30
_MILD_DAYS_NEEDED: Final = 3
_DROP_ON_PERCENT: Final = 15.0
_DROP_OFF_PERCENT: Final = 10.0


def _window(records: list[tuple[date, DayRecord]], start: date, end: date) -> list[tuple[date, DayRecord]]:
    """The records of the half-open date range, in any input order."""
    return [(day, record) for day, record in records if start <= day < end]


def _shift_year(day: date) -> date:
    """The same calendar day one year earlier, clamping February 29."""
    try:
        return day.replace(year=day.year - 1)
    except ValueError:  # February 29 in a year without it
        return day.replace(year=day.year - 1, day=28)


def _outdoor_mean_c(record: DayRecord) -> float | None:
    """Observed-hours weighted outdoor mean of one day, if any was observed."""
    if record.outdoor_hours <= 0:
        return None
    return record.outdoor_temp_hours / record.outdoor_hours


@dataclass(frozen=True)
class StandbyTrend:
    """Standby power of the last week against the month before it."""

    # Mean over the recent window, None without qualifying days.
    recent_power_w: float | None
    # Median over the reference window.
    reference_power_w: float | None
    recent_days: int
    reference_days: int
    # None when a window has too few days.
    risen: bool | None


def standby_trend(records: list[tuple[date, DayRecord]], *, today: date, min_days: int = 5) -> StandbyTrend:
    """Compare the last week's standby power with the previous month's.

    A day counts when the heat pump stood still for at least four hours; its
    power is the standby electricity over those hours. The verdict needs
    ``min_days`` qualifying days in both windows and rises only above both a
    1.5x ratio and a 10 W gap, so meter noise never flags a trend.
    """
    recent = [
        record.standby_electrical_kwh / record.standby_hours * 1000.0
        for _day, record in _window(records, today - timedelta(days=_RECENT_WINDOW_DAYS), today)
        if record.standby_hours >= _MIN_STANDBY_HOURS
    ]
    reference = [
        record.standby_electrical_kwh / record.standby_hours * 1000.0
        for _day, record in _window(
            records,
            today - timedelta(days=_RECENT_WINDOW_DAYS + _REFERENCE_WINDOW_DAYS),
            today - timedelta(days=_RECENT_WINDOW_DAYS),
        )
        if record.standby_hours >= _MIN_STANDBY_HOURS
    ]
    recent_power_w = round(sum(recent) / len(recent), 1) if recent else None
    reference_power_w = round(median(reference), 1) if reference else None
    enough = len(recent) >= min_days and len(reference) >= min_days
    if enough and recent_power_w is not None and reference_power_w is not None:
        risen = recent_power_w >= reference_power_w * 1.5 and recent_power_w - reference_power_w >= 10.0
    else:
        risen = None
    return StandbyTrend(
        recent_power_w=recent_power_w,
        reference_power_w=reference_power_w,
        recent_days=len(recent),
        reference_days=len(reference),
        risen=risen,
    )


@dataclass(frozen=True)
class MildDayHeater:
    """Backup-heater work of the last week's mild days."""

    heater_kwh: float
    mild_days: int
    # None below three mild days.
    problem: bool | None


def mild_day_heater(
    records: list[tuple[date, DayRecord]],
    *,
    today: date,
    mild_from_c: float = 5.0,
    limit_kwh: float = 2.0,
) -> MildDayHeater:
    """How much backup heater ran on the last week's mild days.

    A mild day has a fully observed outdoor mean of at least ``mild_from_c``
    and real heater time. A healthy plant covers such days without the
    backup heater; a few hundred watt hours of it is meter noise, so the
    verdict opens only from the third mild day.
    """
    mild = [
        record
        for _day, record in _window(records, today - timedelta(days=_RECENT_WINDOW_DAYS), today)
        if record.heater_hours > 0
        and (mean := _outdoor_mean_c(record)) is not None
        and record.outdoor_hours >= _MIN_OUTDOOR_HOURS_PER_DAY
        and mean >= mild_from_c
    ]
    heater_kwh = sum(record.heater_kwh for record in mild)
    return MildDayHeater(
        heater_kwh=heater_kwh,
        mild_days=len(mild),
        problem=None if len(mild) < _MILD_DAYS_NEEDED else heater_kwh >= limit_kwh,
    )


@dataclass(frozen=True)
class EfficiencyDrop:
    """Current-season electricity against the previous season's efficiency."""

    # 1 - expected/used electricity, heat-weighted, in percent.
    drop_percent: float | None
    compared_days: int
    compared_electrical_kwh: float
    # None in the dead band between the thresholds or with too little data.
    problem: bool | None


def efficiency_drop(
    current: list[tuple[date, DayRecord]],
    previous: list[tuple[date, DayRecord]],
    *,
    min_days: int = 14,
    min_kwh: float = 10.0,
    bin_k: float = 2.0,
) -> EfficiencyDrop:
    """Compare this season's electricity use against the previous season's.

    The days of both seasons go into ``bin_k`` wide bins of their daily
    outdoor mean. Every bin present in both seasons compares like for like:
    the previous season's kWh of electricity per kWh of heat, applied to the
    current season's heat, is the expected electricity. The verdict opens
    only with enough compared days, enough compared electricity and enough
    previous-season heat behind the overlapping bins; it switches on above
    15 % and off below 10 % so a borderline season does not flap.
    """
    current_bins: dict[int, list[float]] = {}
    for _day, record in current:
        if record.hours <= 0 or (mean := _outdoor_mean_c(record)) is None:
            continue
        bucket = current_bins.setdefault(math.floor(mean / bin_k), [0.0, 0.0, 0.0])
        bucket[0] += record.electrical_kwh
        bucket[1] += record.thermal_kwh
        bucket[2] += 1.0
    previous_bins: dict[int, list[float]] = {}
    for _day, record in previous:
        if record.hours <= 0 or (mean := _outdoor_mean_c(record)) is None:
            continue
        bucket = previous_bins.setdefault(math.floor(mean / bin_k), [0.0, 0.0, 0.0])
        bucket[0] += record.electrical_kwh
        bucket[1] += record.thermal_kwh
        bucket[2] += 1.0

    expected_kwh = 0.0
    used_kwh = 0.0
    compared_days = 0.0
    previous_thermal_kwh = 0.0
    for bin_index, (electrical, thermal, days) in current_bins.items():
        earlier = previous_bins.get(bin_index)
        if earlier is None:
            continue
        compared_days += days
        used_kwh += electrical
        previous_thermal_kwh += earlier[1]
        if earlier[1] > 0:
            expected_kwh += thermal * (earlier[0] / earlier[1])
    drop_percent = (1.0 - expected_kwh / used_kwh) * 100.0 if used_kwh > 0 else None
    enough = compared_days >= min_days and used_kwh >= min_kwh and previous_thermal_kwh >= min_kwh
    if not enough or drop_percent is None:
        problem = None
    elif drop_percent >= _DROP_ON_PERCENT:
        problem = True
    elif drop_percent < _DROP_OFF_PERCENT:
        problem = False
    else:
        problem = None
    return EfficiencyDrop(
        drop_percent=drop_percent,
        compared_days=int(compared_days),
        compared_electrical_kwh=used_kwh,
        problem=problem,
    )


@dataclass(frozen=True)
class DhwEfficiencyDrop:
    """Hot-water COP of the last month against the same month last year."""

    current_cop: float | None
    previous_cop: float | None
    drop_percent: float | None
    # On at 15 %, never without both sides.
    problem: bool | None


def dhw_efficiency_drop(
    records: list[tuple[date, DayRecord]],
    *,
    today: date,
    days: int = 30,
    min_kwh: float = 10.0,
) -> DhwEfficiencyDrop:
    """Compare the hot-water COP with the same days one year earlier.

    Both windows are the ``days`` complete days before ``today`` and the
    same calendar window shifted one year back, so a seasonal effect (a
    colder tank room, different tariffs) cannot masquerade as ageing.
    """
    current_start = today - timedelta(days=days)
    previous_start = _shift_year(current_start)
    current = _window(records, current_start, today)
    year_ago = _window(records, previous_start, _shift_year(today))

    def _cop(window: list[tuple[date, DayRecord]]) -> float | None:
        electrical = sum(record.dhw_electrical_kwh for _day, record in window)
        thermal = sum(record.dhw_thermal_kwh for _day, record in window)
        if electrical < min_kwh or thermal <= 0:
            return None
        return thermal / electrical

    current_cop = _cop(current)
    previous_cop = _cop(year_ago)
    if current_cop is None or previous_cop is None:
        return DhwEfficiencyDrop(
            current_cop=None if current_cop is None else round(current_cop, 2),
            previous_cop=None if previous_cop is None else round(previous_cop, 2),
            drop_percent=None,
            problem=None,
        )
    drop_percent = (1.0 - current_cop / previous_cop) * 100.0
    return DhwEfficiencyDrop(
        current_cop=round(current_cop, 2),
        previous_cop=round(previous_cop, 2),
        drop_percent=round(drop_percent, 1),
        problem=drop_percent >= _DROP_ON_PERCENT,
    )
