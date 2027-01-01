"""Day-by-day energy ledger behind the period figures of the energy statistics."""

from __future__ import annotations

import logging
import math
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, fields
from datetime import UTC, date, datetime, timedelta
from typing import Any, Final, TypeVar, cast

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DEFAULT_SEASON_START_MONTH, DOMAIN

_LOGGER = logging.getLogger(__name__)
_T = TypeVar("_T")

_STORAGE_VERSION: Final = 1
#: Days kept in the store; older days are pruned on every recorded interval.
#: 740 days so the previous season (365 + d days back) survives a whole
#: current season.
_RETENTION_DAYS: Final = 740
_SAVE_DELAY: Final = 30.0
_SAVE_THROTTLE: Final = 30.0
#: A day only feeds the degree-day figures when the outdoor temperature was
#: observed for at least this many hours.
_MIN_OUTDOOR_HOURS_PER_DAY: Final = 18.0
#: The standby power figure needs a full observed standby day.
_MIN_STANDBY_HOURS: Final = 24.0
#: A day contributes to the heat-per-degree-day figure only with real demand.
_MIN_DAY_HEAT_KWH: Final = 1.0
_DEGREE_DAY_INDOOR_C: Final = 20.0
_DEGREE_DAY_HALF_FROM_C: Final = 13.0
_DEGREE_DAY_LIMIT_C: Final = 15.0


def _utcnow() -> datetime:
    """Return an aware UTC timestamp."""
    return datetime.now(UTC)


def _parse_date(value: Any) -> date | None:
    """Parse one persisted ISO calendar date."""
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


@dataclass(frozen=True)
class EnergyInterval:
    """One integrated polling interval with everything the ledger keeps per day."""

    # Interval end, timezone-aware UTC.
    observed_at: datetime
    hours: float
    electrical_kwh: float
    thermal_kwh: float
    # "heating" or "dhw" when the operating mode was unambiguous across the
    # whole interval; mixed, defrost, cooling and unknown intervals stay None.
    domain: str | None
    # The raw operating mode was Off at both interval ends.
    standby: bool
    # Outdoor temperature in °C at the interval end, None when unusable.
    outdoor_temp: float | None
    # Ideal COP at the interval's temperatures; never set for standby.
    carnot_cop: float | None
    # Backup-heater counter difference, None when unknown.
    heater_kwh: float | None
    # Electricity cost of the interval, None when it was unpriced.
    cost_eur: float | None


@dataclass
class DayRecord:
    """Everything the ledger keeps for one calendar day."""

    electrical_kwh: float = 0.0
    thermal_kwh: float = 0.0
    heating_electrical_kwh: float = 0.0
    heating_thermal_kwh: float = 0.0
    dhw_electrical_kwh: float = 0.0
    dhw_thermal_kwh: float = 0.0
    standby_electrical_kwh: float = 0.0
    standby_hours: float = 0.0
    heater_kwh: float = 0.0
    heater_hours: float = 0.0
    cost_eur: float = 0.0
    unpriced_kwh: float = 0.0
    # Weighted outdoor temperature (Σ T·h) with the observed hours behind it.
    outdoor_temp_hours: float = 0.0
    outdoor_hours: float = 0.0
    # Ideal (Carnot) electricity demand with the observations behind it.
    carnot_ideal_kwh: float = 0.0
    carnot_electrical_kwh: float = 0.0
    carnot_thermal_kwh: float = 0.0
    hours: float = 0.0

    @classmethod
    def from_interval(cls, interval: EnergyInterval) -> DayRecord:
        """Bucket one integrated interval into a day record.

        Domain-dependent buckets only fill for an unambiguous interval,
        standby buckets only for standby, carnot buckets only for a finite
        ideal COP above 1 and heater buckets only for a known difference.
        """
        record = cls(hours=interval.hours)
        record.electrical_kwh = interval.electrical_kwh
        record.thermal_kwh = interval.thermal_kwh
        if interval.domain == "heating":
            record.heating_electrical_kwh = interval.electrical_kwh
            record.heating_thermal_kwh = interval.thermal_kwh
        elif interval.domain == "dhw":
            record.dhw_electrical_kwh = interval.electrical_kwh
            record.dhw_thermal_kwh = interval.thermal_kwh
        if interval.standby:
            record.standby_electrical_kwh = interval.electrical_kwh
            record.standby_hours = interval.hours
        if interval.heater_kwh is not None:
            record.heater_kwh = interval.heater_kwh
            record.heater_hours = interval.hours
        if interval.cost_eur is not None:
            record.cost_eur = interval.cost_eur
        else:
            record.unpriced_kwh = interval.electrical_kwh
        if interval.outdoor_temp is not None:
            record.outdoor_temp_hours = interval.outdoor_temp * interval.hours
            record.outdoor_hours = interval.hours
        if interval.carnot_cop is not None and math.isfinite(interval.carnot_cop) and interval.carnot_cop > 1.0:
            record.carnot_ideal_kwh = interval.thermal_kwh / interval.carnot_cop
            record.carnot_electrical_kwh = interval.electrical_kwh
            record.carnot_thermal_kwh = interval.thermal_kwh
        return record

    def to_dict(self) -> dict[str, float]:
        """Return the JSON-serializable record."""
        return {field.name: getattr(self, field.name) for field in fields(self)}

    @classmethod
    def from_dict(cls, value: Any) -> DayRecord:
        """Restore a record; bools, non-finite and negative values are ignored.

        ``outdoor_temp_hours`` (Σ T·h) is the one exception to the
        non-negative rule: it is negative on every day below 0 °C, and
        rejecting it would turn the day's outdoor mean into 0 °C on every
        restart.
        """
        record = cls()
        if not isinstance(value, dict):
            return record
        for field in fields(cls):
            raw = value.get(field.name)
            if isinstance(raw, bool) or not isinstance(raw, (int, float)):
                continue
            try:
                number = float(raw)
            except OverflowError:
                # An integer too large for a float; JSON parses one fine.
                continue
            if not math.isfinite(number):
                continue
            if number < 0 and field.name != "outdoor_temp_hours":
                continue
            setattr(record, field.name, number)
        return record

    def __add__(self, other: DayRecord) -> DayRecord:
        """Return the field-wise sum of two records."""
        return DayRecord(
            **{field.name: getattr(self, field.name) + getattr(other, field.name) for field in fields(self)}
        )


@dataclass
class DayTotals:
    """Field-wise sum of the day records of one period."""

    # Days that recorded at least one integrated interval.
    days: int = 0
    electrical_kwh: float = 0.0
    thermal_kwh: float = 0.0
    heating_electrical_kwh: float = 0.0
    heating_thermal_kwh: float = 0.0
    dhw_electrical_kwh: float = 0.0
    dhw_thermal_kwh: float = 0.0
    standby_electrical_kwh: float = 0.0
    standby_hours: float = 0.0
    heater_kwh: float = 0.0
    heater_hours: float = 0.0
    cost_eur: float = 0.0
    unpriced_kwh: float = 0.0
    outdoor_temp_hours: float = 0.0
    outdoor_hours: float = 0.0
    carnot_ideal_kwh: float = 0.0
    carnot_electrical_kwh: float = 0.0
    carnot_thermal_kwh: float = 0.0
    hours: float = 0.0

    @classmethod
    def from_records(cls, records: Iterable[DayRecord]) -> DayTotals:
        """Sum day records field by field."""
        totals = cls()
        for record in records:
            for field in fields(DayRecord):
                setattr(totals, field.name, getattr(totals, field.name) + getattr(record, field.name))
            if record.hours > 0:
                totals.days += 1
        return totals

    @staticmethod
    def _ratio(thermal: float, electrical: float, min_energy_kwh: float) -> float | None:
        """COP behind the minimum-energy guard; a minimum of 0 accepts any positive energy."""
        if min_energy_kwh > 0:
            if electrical < min_energy_kwh or thermal <= 0:
                return None
        elif electrical <= 0 or thermal <= 0:
            return None
        return round(thermal / electrical, 2)

    def cop(self, min_energy_kwh: float) -> float | None:
        """All-mode COP of the period, once the period holds enough electricity."""
        return self._ratio(self.thermal_kwh, self.electrical_kwh, min_energy_kwh)

    def heating_cop(self, min_energy_kwh: float) -> float | None:
        """Space-heating COP of the period behind the same guard."""
        return self._ratio(self.heating_thermal_kwh, self.heating_electrical_kwh, min_energy_kwh)

    def dhw_cop(self, min_energy_kwh: float) -> float | None:
        """Hot-water COP of the period behind the same guard."""
        return self._ratio(self.dhw_thermal_kwh, self.dhw_electrical_kwh, min_energy_kwh)

    def standby_power_w(self) -> float | None:
        """Mean electrical power while the heat pump was off, after a full standby day."""
        if self.standby_hours < _MIN_STANDBY_HOURS:
            return None
        return round(self.standby_electrical_kwh / self.standby_hours * 1000.0, 1)

    def outdoor_mean_c(self) -> float | None:
        """Observed-hours weighted outdoor mean of the period."""
        if self.outdoor_hours <= 0:
            return None
        return self.outdoor_temp_hours / self.outdoor_hours

    def heater_share_percent(self) -> float | None:
        """Backup-heater share of the electricity, once heater time was observed."""
        if self.heater_hours <= 0 or self.electrical_kwh <= 0:
            return None
        return round(self.heater_kwh / self.electrical_kwh * 100.0, 1)

    def carnot_factor_percent(self, min_energy_kwh: float) -> float | None:
        """Real electricity as a share of the ideal (Carnot) demand, in percent.

        A share above 100 percent is physically impossible and rejected.
        """
        if min_energy_kwh > 0:
            if self.carnot_electrical_kwh < min_energy_kwh:
                return None
        elif self.carnot_electrical_kwh <= 0:
            return None
        if self.carnot_thermal_kwh <= 0:
            return None
        factor = self.carnot_ideal_kwh / self.carnot_electrical_kwh * 100.0
        if factor > 100.0:
            return None
        return round(factor, 1)

    def cost_reliable(self) -> bool:
        """Whether enough of the period's electricity carried a price."""
        return self.electrical_kwh > 0 and self.unpriced_kwh <= 0.1 * self.electrical_kwh

    def heat_cost_per_kwh(self, min_energy_kwh: float) -> float | None:
        """Heat cost per produced kilowatt hour, once the costs are reliable."""
        if not self.cost_reliable() or self.thermal_kwh <= 0 or self.thermal_kwh < min_energy_kwh:
            return None
        return round(self.cost_eur / self.thermal_kwh, 3)


def heating_degree_days(outdoor_mean_c: float, heating_limit_c: float | None = None) -> float:
    """Heating degree days of one day after VDI 3807: indoor 20 °C, heating limit 15 °C.

    ``heating_limit_c`` moves the heating limit to the building's own fitted
    limit while keeping the VDI shape (full weight below limit - 2 K, half
    weight from there up to the limit).
    """
    limit = _DEGREE_DAY_LIMIT_C if heating_limit_c is None else heating_limit_c
    if outdoor_mean_c >= limit:
        return 0.0
    if outdoor_mean_c < limit - (_DEGREE_DAY_LIMIT_C - _DEGREE_DAY_HALF_FROM_C):
        return _DEGREE_DAY_INDOOR_C - outdoor_mean_c
    return (_DEGREE_DAY_INDOOR_C - outdoor_mean_c) / 2.0


@dataclass(frozen=True)
class DegreeDays:
    """Degree days and specific heat of one period of full days."""

    # None when no day counts.
    degree_days: float | None
    counted_days: int
    # Days with energy recorded but too little outdoor coverage.
    excluded_days: int
    heat_kwh: float
    heat_per_degree_day: float | None


def degree_days(records: list[tuple[date, DayRecord]], heating_limit_c: float | None = None) -> DegreeDays:
    """Degree days of a period, with the specific heat of its cold days.

    A day counts when it recorded intervals and the outdoor temperature was
    observed for enough hours; a day with energy but too little outdoor
    coverage is excluded. Only counted days with real degree days and real
    heating demand feed the specific heat. ``heating_limit_c`` replaces the
    standard 15 °C limit with the building's own (see
    :func:`heating_degree_days`).
    """
    degree_day_sum = 0.0
    counted_days = 0
    excluded_days = 0
    heat_kwh = 0.0
    heat_degree_days = 0.0
    for _day, record in records:
        if record.hours <= 0:
            continue
        if record.outdoor_hours < _MIN_OUTDOOR_HOURS_PER_DAY:
            excluded_days += 1
            continue
        counted_days += 1
        # outdoor_hours is at least _MIN_OUTDOOR_HOURS_PER_DAY here, so the
        # weighted mean is defined.
        day_degree_days = heating_degree_days(record.outdoor_temp_hours / record.outdoor_hours, heating_limit_c)
        degree_day_sum += day_degree_days
        if day_degree_days > 0 and record.heating_thermal_kwh >= _MIN_DAY_HEAT_KWH:
            heat_kwh += record.heating_thermal_kwh
            heat_degree_days += day_degree_days
    return DegreeDays(
        degree_days=degree_day_sum if counted_days else None,
        counted_days=counted_days,
        excluded_days=excluded_days,
        heat_kwh=heat_kwh,
        heat_per_degree_day=(heat_kwh / heat_degree_days) if heat_degree_days > 0 else None,
    )


class EnergyLedger:
    """Keep validated polling intervals as per-day energy records.

    The ledger is the data source behind yesterday, season and rolling
    figures; it stores one :class:`DayRecord` per local calendar day and
    prunes anything older than the 740-day retention window, so the previous
    season survives a whole current season.
    """

    def __init__(
        self, hass: HomeAssistant, entry_id: str, *, season_start_month: int = DEFAULT_SEASON_START_MONTH
    ) -> None:
        self._hass = hass
        self._store: Store[dict[str, Any]] = Store(hass, _STORAGE_VERSION, f"{DOMAIN}.energy_ledger.{entry_id}")
        self._season_start_month = max(1, min(12, int(season_start_month)))
        self._days: dict[date, DayRecord] = {}
        self._last_save_schedule: float | None = None
        self._trend_source = self._days
        self._trend_day: date | None = None
        self._trends: dict[str, Any] = {}

    def cached_trend(self, name: str, compute: Callable[[], _T]) -> _T:
        """Share a verdict and its evidence until midnight or a new ledger snapshot.

        Each load and recorded interval replaces the days mapping in _prune.
        """
        today = self.today()
        if self._trend_source is not self._days or self._trend_day != today:
            self._trend_source = self._days
            self._trend_day = today
            self._trends.clear()
        if name not in self._trends:
            self._trends[name] = compute()
        return cast(_T, self._trends[name])

    async def async_load(self) -> None:
        """Load persisted days; a failing or foreign store leaves the ledger empty."""
        try:
            stored = await self._store.async_load()
        except Exception:
            _LOGGER.warning("Could not load the IDM energy ledger", exc_info=True)
            return
        if not isinstance(stored, dict):
            return
        stored_days = stored.get("days")
        if not isinstance(stored_days, dict):
            return
        for key, value in stored_days.items():
            day = _parse_date(key)
            if day is None:
                continue
            self._days[day] = DayRecord.from_dict(value)
        self._prune(_utcnow())

    async def async_save(self) -> None:
        """Persist the ledger immediately, e.g. during config-entry unload."""
        await self._store.async_save(self._serialize())

    def record_interval(self, interval: EnergyInterval) -> None:
        """File one integrated interval under the local day of its end.

        An interval never spans a day in practice; it is assigned whole to
        the day of its end. Every recording prunes the retention window
        relative to the interval's own end (a stale interval must not prune
        by wall clock what it is about to file) and schedules a throttled
        save.
        """
        day = self._local_date(interval.observed_at)
        record = self._days.get(day) or DayRecord()
        self._days[day] = record + DayRecord.from_interval(interval)
        self._prune(interval.observed_at)
        scheduled = time.monotonic()
        if self._last_save_schedule is None or scheduled - self._last_save_schedule >= _SAVE_THROTTLE:
            self._last_save_schedule = scheduled
            self._store.async_delay_save(self._serialize, _SAVE_DELAY)

    def _prune(self, now: datetime) -> None:
        """Drop days older than ``now``'s local day minus the retention window."""
        cutoff = self._local_date(now) - timedelta(days=_RETENTION_DAYS)
        self._days = {day: record for day, record in self._days.items() if day >= cutoff}

    def _serialize(self) -> dict[str, Any]:
        """Return the JSON-serializable ledger state."""
        return {
            "version": _STORAGE_VERSION,
            "days": {day.isoformat(): record.to_dict() for day, record in sorted(self._days.items())},
        }

    @staticmethod
    def _local_date(moment: datetime) -> date:
        """Calendar date of a moment in Home Assistant's local time."""
        return dt_util.as_local(moment).date()

    def today(self, now: datetime | None = None) -> date:
        """Current local calendar date."""
        return self._local_date(now or _utcnow())

    def season_bounds(self, now: datetime | None = None) -> tuple[date, date]:
        """First day of the current season and the day after it ends.

        The season covers twelve months from the configured start month; its
        end is exclusive (the first day of the next season).
        """
        local_day = self.today(now)
        start = date(local_day.year, self._season_start_month, 1)
        if start > local_day:
            start = date(local_day.year - 1, self._season_start_month, 1)
        return start, date(start.year + 1, self._season_start_month, 1)

    def season_start(self, now: datetime | None = None) -> date:
        """First day of the current season."""
        return self.season_bounds(now)[0]

    def day_records(self, start: date, end: date) -> list[tuple[date, DayRecord]]:
        """Stored records of the half-open date range, sorted by date."""
        return [(day, self._days[day]) for day in sorted(self._days) if start <= day < end]

    def totals(self, start: date, end: date, now: datetime | None = None) -> DayTotals:
        """Field-wise sum of the records in the half-open date range.

        ``now`` exists for call-site symmetry with the period helpers; the
        given range is always summed as it stands.
        """
        _ = now
        return DayTotals.from_records(record for _day, record in self.day_records(start, end))

    def yesterday(self, now: datetime | None = None) -> DayTotals:
        """Totals of the complete day before today."""
        day = self.today(now) - timedelta(days=1)
        return self.totals(day, day + timedelta(days=1), now)

    def last_days(self, days: int, now: datetime | None = None) -> DayTotals:
        """Totals of the ``days`` complete days before today."""
        count = max(1, int(days))
        end = self.today(now)
        return self.totals(end - timedelta(days=count), end, now)

    def season(self, now: datetime | None = None) -> DayTotals:
        """Totals of the current season up to and including today."""
        start, end = self.season_bounds(now)
        today_end = self.today(now) + timedelta(days=1)
        return self.totals(start, min(end, today_end), now)

    def previous_season(self, now: datetime | None = None) -> DayTotals:
        """Totals of the completed season before the current one."""
        start, _end = self.season_bounds(now)
        previous_start = date(start.year - 1, start.month, 1)
        return self.totals(previous_start, start, now)

    def season_records(self, now: datetime | None = None) -> list[tuple[date, DayRecord]]:
        """Day records of the current season up to and including today."""
        start, end = self.season_bounds(now)
        today_end = self.today(now) + timedelta(days=1)
        return self.day_records(start, min(end, today_end))

    def previous_season_records(self, now: datetime | None = None) -> list[tuple[date, DayRecord]]:
        """Day records of the completed season before the current one."""
        start, _end = self.season_bounds(now)
        return self.day_records(date(start.year - 1, start.month, 1), start)
