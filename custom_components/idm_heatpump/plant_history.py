"""Daily history of the tank temperature and of fault flags behind two health checks.

The health monitor judged the tank-top temperature and the frequency of single
fault flags only from the current snapshot. This module keeps, per local day,
how many minutes the tank top spent in each one-kelvin band and how often and
how long each fault flag was active, for a rolling five weeks. It observes
snapshots only; nothing here writes to the plant.
"""

from __future__ import annotations

import logging
import math
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Any, Final

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .binary_semantics import binary_value_is_on
from .const import DOMAIN
from .temperature_plausibility import is_uninitialized_temperature

_LOGGER = logging.getLogger(__name__)

_STORAGE_VERSION: Final = 1
_STORAGE_SAVE_DELAY: Final = 30.0
#: Longer than the deferred write so ten-second polling cannot postpone it forever.
_STORAGE_SAVE_THROTTLE: Final = 60.0
#: Five weeks: the fault-frequency check compares thirty days.
_RETENTION_DAYS: Final = 35
#: Intervals between two polls longer than this accumulate nothing.
_MAX_SAMPLE_GAP: Final = 900.0
_BIN_WIDTH_K: Final = 1.0
#: One bin per kelvin from 0 to 100 °C.
_BIN_COUNT: Final = 101
#: Distinct internal-message codes kept per day.
_MAX_MESSAGE_CODES: Final = 30

#: Registers whose on-phase is tracked per day. The aggregate alarm
#: (``hp_sum_alarm``) stays with the operation analysis.
FAULT_FLAG_KEYS: Final[tuple[str, ...]] = (
    "fault_heat_source_circuit",
    "fault_heat_source_pressure_switch",
    "fault_charging_pump_1_intermediate",
    "fault_charging_pump_2_intermediate",
    "booster_fault",
    "booster_interlock",
    "web_failure_eheating",
    "web_high_pressure_error",
    "web_hotwater_station_flow_switch",
    "web_dewpoint_humidity_alarm",
)


async def async_remove_plant_history(hass: HomeAssistant, entry_id: str) -> None:
    """Remove only this entry’s local plant history when its config entry is removed."""
    store: Store[dict[str, Any]] = Store(hass, _STORAGE_VERSION, f"{DOMAIN}.plant_history.{entry_id}")
    await store.async_remove()


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _finite(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if math.isfinite(number) and number >= 0 else None


@dataclass
class HistoryDay:
    """One local day of tank-temperature and fault-flag observations."""

    #: Hours in which any snapshot arrived (the day's observation coverage).
    observed_hours: float = 0.0
    #: Hours in which the tank top read a plausible temperature.
    dhw_hours: float = 0.0
    #: Minutes per one-kelvin band, index 0 = 0 to 1 °C.
    dhw_bins: list[float] = field(default_factory=lambda: [0.0] * _BIN_COUNT)
    #: Hours in which each fault flag read a defined state.
    flag_hours: dict[str, float] = field(default_factory=dict)
    flag_minutes: dict[str, float] = field(default_factory=dict)
    flag_starts: dict[str, int] = field(default_factory=dict)
    #: Minutes per internal-message code of that day.
    message_minutes: dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "o": self.observed_hours,
            "h": self.dhw_hours,
            "t": [round(value, 2) for value in self.dhw_bins],
            "fh": self.flag_hours,
            "fm": self.flag_minutes,
            "fs": self.flag_starts,
            "m": self.message_minutes,
        }

    @classmethod
    def from_dict(cls, value: Any) -> HistoryDay | None:
        """Restore a stored day; a malformed entry is skipped."""
        if not isinstance(value, dict):
            return None
        bins = value.get("t")
        if not isinstance(bins, list) or len(bins) != _BIN_COUNT:
            return None
        day = cls(
            observed_hours=_finite(value.get("o")) or 0.0,
            dhw_hours=_finite(value.get("h")) or 0.0,
            dhw_bins=[round(_finite(item) or 0.0, 2) for item in bins],
        )
        for name, target in (
            ("fh", day.flag_hours),
            ("fm", day.flag_minutes),
            ("m", day.message_minutes),
        ):
            target.update(_stored_minutes(value.get(name)))
        day.flag_starts.update(_stored_counts(value.get("fs")))
        return day


def _stored_minutes(stored: Any) -> dict[str, float]:
    """The non-negative entries of one stored mapping, empty when malformed."""
    if not isinstance(stored, dict):
        return {}
    result: dict[str, float] = {}
    for key, item in stored.items():
        number = _finite(item)
        if number is not None and isinstance(key, str):
            result[key] = number
    return result


def _stored_counts(stored: Any) -> dict[str, int]:
    """The non-negative integer entries of one stored mapping."""
    return {key: int(number) for key, number in _stored_minutes(stored).items()}


@dataclass(frozen=True)
class _Sample:
    dhw_temp: float | None
    flags: dict[str, bool]
    message: str | None


def _flag_state(register: Any, value: Any) -> bool | None:
    """The on/off state of one fault flag, None while undefined."""
    if value is None:
        return None
    try:
        return binary_value_is_on(register, value)
    except (TypeError, ValueError):
        return None


def outdoor_band(mean_c: float | None) -> str:
    """The temperature band a daily outdoor mean falls into."""
    if mean_c is None:
        return "unknown"
    if mean_c < 0.0:
        return "below_0"
    if mean_c < 10.0:
        return "0_to_10"
    return "from_10"


@dataclass(frozen=True)
class LegionellaHold:
    """Whether the tank top reached a threshold for long enough on one day of a week."""

    window_days: int
    complete_days: int
    #: True when at least one complete day reached the threshold for the hold
    #: time; False when none did; None with too few complete days.
    reached: bool | None
    threshold_c: float
    hold_minutes: float
    #: ISO date -> minutes at or above the threshold.
    minutes_by_day: dict[str, float]
    best_day: str | None
    best_minutes: float


def legionella_hold(
    days: Mapping[date, HistoryDay],
    *,
    today: date,
    temperature_c: float,
    hold_minutes: float,
    window_days: int = 7,
    min_days: int = 5,
) -> LegionellaHold:
    """Evaluate the last ``window_days`` complete days before ``today``.

    A day is complete with twenty hours of tank observations. The verdict
    needs ``min_days`` complete days and is then whether any of them held the
    threshold for ``hold_minutes`` in total. It observes the tank top only:
    separate intervals add up. It is not a continuous hold or hygiene assessment.
    """
    first_bin = min(_BIN_COUNT, max(0, math.ceil(temperature_c / _BIN_WIDTH_K)))
    minutes_by_day: dict[str, float] = {}
    complete_days = 0
    best_day: str | None = None
    best_minutes = 0.0
    for offset in range(window_days, 0, -1):
        day = today - timedelta(days=offset)
        record = days.get(day)
        if record is None or record.dhw_hours < 20.0:
            continue
        complete_days += 1
        minutes = round(sum(record.dhw_bins[first_bin:]), 1)
        minutes_by_day[day.isoformat()] = minutes
        if minutes > best_minutes:
            best_day, best_minutes = day.isoformat(), minutes
    reached: bool | None = None
    if complete_days >= min_days:
        reached = best_minutes >= hold_minutes
    return LegionellaHold(
        window_days=window_days,
        complete_days=complete_days,
        reached=reached,
        threshold_c=temperature_c,
        hold_minutes=hold_minutes,
        minutes_by_day=minutes_by_day,
        best_day=best_day,
        best_minutes=best_minutes,
    )


@dataclass(frozen=True)
class FaultFlagFrequency:
    """Starts and active time of each fault flag over a rolling window."""

    window_days: int
    observed_days: int
    #: True when any flag started ``starts_limit`` times or more; False when
    #: none did with adequate coverage; None when flag coverage is insufficient.
    problem: bool | None
    starts_limit: int
    #: Register key -> starts, minutes and starts per outdoor band.
    flags: dict[str, dict[str, Any]]
    #: Number of days with at least twelve hours of defined samples per flag.
    flag_observed_days: dict[str, int]


def fault_flag_frequency(
    days: Mapping[date, HistoryDay],
    *,
    today: date,
    window_days: int = 30,
    min_days: int = 10,
    starts_limit: int = 3,
    outdoor_means: Mapping[date, float | None] | None = None,
) -> FaultFlagFrequency:
    """Summarise the fault flags of the last ``window_days`` complete days.

    A day is observed with twelve hours of snapshots. A negative verdict
    additionally requires at least that much actual coverage on ten days per
    observed flag (unsupported flags are not assumed to be present). Only flags with any
    activity in the window are reported; the aggregate alarm is not among
    them. The outdoor band of each start comes from ``outdoor_means`` (the
    energy ledger's day records) where that day has one.
    """
    means = outdoor_means or {}
    flags: dict[str, dict[str, Any]] = {}
    observed_days = 0
    flag_observed_days: dict[str, int] = {}
    for offset in range(window_days, 0, -1):
        day = today - timedelta(days=offset)
        record = days.get(day)
        if record is None:
            continue
        if record.observed_hours >= 12.0:
            observed_days += 1
        for key, hours in record.flag_hours.items():
            flag_observed_days[key] = flag_observed_days.get(key, 0) + int(hours >= 12.0)
        band = outdoor_band(means.get(day))
        for key, starts in record.flag_starts.items():
            entry = flags.setdefault(key, {"starts": 0, "minutes": 0.0, "bands": {}})
            entry["starts"] += starts
            if starts:
                entry["bands"][band] = entry["bands"].get(band, 0) + starts
        for key, minutes in record.flag_minutes.items():
            flags.setdefault(key, {"starts": 0, "minutes": 0.0, "bands": {}})
            flags[key]["minutes"] = round(flags[key]["minutes"] + minutes, 1)
    problem: bool | None = None
    if observed_days >= min_days:
        if any(entry["starts"] >= starts_limit for entry in flags.values()):
            problem = True
        elif flag_observed_days and all(days >= min_days for days in flag_observed_days.values()):
            problem = False
    return FaultFlagFrequency(
        window_days=window_days,
        observed_days=observed_days,
        problem=problem,
        starts_limit=starts_limit,
        flags=flags,
        flag_observed_days=flag_observed_days,
    )


class PlantHistory:
    """Keeps the per-day observations of one config entry in Home Assistant storage."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry_id: str,
        register_getter: Callable[[str], Any | None],
        *,
        expected_poll_interval: float,
    ) -> None:
        self._store: Store[dict[str, Any]] = Store(hass, _STORAGE_VERSION, f"{DOMAIN}.plant_history.{entry_id}")
        self._register_getter = register_getter
        self._max_sample_gap = max(60.0, expected_poll_interval * 3.0)
        self._days: dict[date, HistoryDay] = {}
        self._last_sample: tuple[datetime, _Sample] | None = None
        self._previous_flags: dict[str, bool] = {}
        self._last_save_schedule: float | None = None

    @property
    def days(self) -> Mapping[date, HistoryDay]:
        return self._days

    def _serialize(self) -> dict[str, Any]:
        return {
            "version": _STORAGE_VERSION,
            "days": {day.isoformat(): record.to_dict() for day, record in self._days.items()},
        }

    async def async_load(self) -> None:
        """Load the stored days; an unreadable store starts empty."""
        try:
            stored = await self._store.async_load()
        except Exception:
            _LOGGER.warning("Could not load the persisted IDM plant history", exc_info=True)
            return
        if not isinstance(stored, dict):
            return
        raw_days = stored.get("days")
        if not isinstance(raw_days, dict):
            return
        for key, value in raw_days.items():
            try:
                day = date.fromisoformat(key)
            except (TypeError, ValueError):
                continue
            record = HistoryDay.from_dict(value)
            if record is not None:
                self._days[day] = record

    async def async_save(self) -> None:
        """Flush the latest accumulated day records before entry reload/unload."""
        await self._store.async_save(self._serialize())

    def _schedule_save(self) -> None:
        scheduled = time.monotonic()
        if self._last_save_schedule is None or scheduled - self._last_save_schedule >= _STORAGE_SAVE_THROTTLE:
            self._last_save_schedule = scheduled
            self._store.async_delay_save(self._serialize, _STORAGE_SAVE_DELAY)

    def _prune(self, now: date) -> None:
        for day in [day for day in self._days if day < now - timedelta(days=_RETENTION_DAYS)]:
            del self._days[day]

    def _day(self, day: date) -> HistoryDay:
        return self._days.setdefault(day, HistoryDay())

    @staticmethod
    def _accumulate(record: HistoryDay, hours: float, sample: _Sample) -> None:
        record.observed_hours += hours
        if sample.dhw_temp is not None:
            record.dhw_hours += hours
            index = min(_BIN_COUNT - 1, max(0, int(sample.dhw_temp // _BIN_WIDTH_K)))
            record.dhw_bins[index] += hours * 60.0
        for key, on in sample.flags.items():
            record.flag_hours[key] = record.flag_hours.get(key, 0.0) + hours
            if on:
                record.flag_minutes[key] = record.flag_minutes.get(key, 0.0) + hours * 60.0
        if sample.message is not None:
            codes = record.message_minutes
            if sample.message in codes or len(codes) < _MAX_MESSAGE_CODES:
                codes[sample.message] = codes.get(sample.message, 0.0) + hours * 60.0

    def process_snapshot(
        self,
        data: Mapping[str, Any],
        unused_registers: set[str] | frozenset[str] = frozenset(),
        *,
        now: datetime | None = None,
    ) -> None:
        """Fold one successful snapshot into the day records.

        The interval since the previous sample is split at local midnight. A
        gap longer than the tolerated one accumulates nothing, and the first
        sample after a restart counts no flag start.
        """
        observed_at = (now or _utcnow()).astimezone(UTC)
        local_day = dt_util.as_local(observed_at).date()
        self._prune(local_day)

        dhw_temp: float | None = None
        raw = data.get("dhw_temp_top")
        if raw is not None and "dhw_temp_top" not in unused_registers:
            number = _finite(raw)
            if number is not None and not is_uninitialized_temperature(number) and number < _BIN_COUNT:
                dhw_temp = number
        flags: dict[str, bool] = {}
        for key in FAULT_FLAG_KEYS:
            if key in unused_registers or key not in data:
                continue
            state = _flag_state(self._register_getter(key), data.get(key))
            if state is not None:
                flags[key] = state
        message_raw = data.get("internal_message")
        message: str | None = None
        if message_raw is not None and "internal_message" not in unused_registers:
            try:
                code = int(message_raw)
            except (TypeError, ValueError):
                code = -1
            if code > 0:
                message = str(code)
        sample = _Sample(dhw_temp=dhw_temp, flags=flags, message=message)

        today_record = self._day(local_day)
        for key, on in flags.items():
            previous = self._previous_flags.get(key)
            if previous is False and on:
                today_record.flag_starts[key] = today_record.flag_starts.get(key, 0) + 1
        self._previous_flags = dict(flags)

        previous_sample = self._last_sample
        self._last_sample = (observed_at, sample)
        if previous_sample is None:
            return
        started_at, earlier = previous_sample
        elapsed = (observed_at - started_at).total_seconds()
        if elapsed <= 0 or elapsed > self._max_sample_gap:
            return
        self._allocate(started_at, observed_at, earlier)
        self._schedule_save()

    def _allocate(self, started_at: datetime, ended_at: datetime, sample: _Sample) -> None:
        """Add one interval to its day, split at local midnight."""
        cursor = started_at
        remaining = (ended_at - cursor).total_seconds()
        while remaining > 0:
            local_cursor = dt_util.as_local(cursor)
            day_end = datetime.combine(
                local_cursor.date() + timedelta(days=1), datetime.min.time(), tzinfo=local_cursor.tzinfo
            )
            chunk = min(remaining, (day_end - local_cursor).total_seconds())
            if chunk > 0:
                self._accumulate(self._day(local_cursor.date()), chunk / 3600.0, sample)
            cursor = cursor + timedelta(seconds=chunk)
            remaining -= chunk

    def legionella_hold(self, *, today: date, temperature_c: float, hold_minutes: float) -> LegionellaHold:
        return legionella_hold(self._days, today=today, temperature_c=temperature_c, hold_minutes=hold_minutes)

    def fault_flag_frequency(
        self, *, today: date, outdoor_means: Mapping[date, float | None] | None = None
    ) -> FaultFlagFrequency:
        return fault_flag_frequency(self._days, today=today, outdoor_means=outdoor_means)
