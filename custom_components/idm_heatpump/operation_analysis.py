"""Restart-safe compressor, defrost and operating-mode analysis."""

from __future__ import annotations

import logging
import math
from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime, timedelta
from datetime import time as local_time
from typing import Any, Final

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .binary_semantics import binary_value_is_on
from .const import (
    DEFAULT_CYCLING_CRITICAL_RUN_MINUTES,
    DEFAULT_CYCLING_STARTS_PER_DAY,
    DEFAULT_CYCLING_STARTS_PER_HOUR,
    DEFAULT_SEASON_START_MONTH,
    DOMAIN,
)
from .cycling_analysis import (
    CycleRecord,
    CyclingAssessment,
    assess_cycling,
    minutes_per_start,
    short_runs,
    shortest_pause_minutes,
)

_LOGGER = logging.getLogger(__name__)

_STORAGE_VERSION: Final = 1
_STORAGE_SAVE_DELAY: Final = 30.0
_EVENT_RETENTION: Final = timedelta(days=8)
_MAX_COMPLETED_CYCLES: Final = 100
#: Completed-cycle records and daily defrost seconds are kept for this long so
#: season figures and pause pairs have data without growing the store forever.
_CYCLE_RECORD_RETENTION: Final = timedelta(days=35)
_MAX_CYCLE_RECORDS: Final = 2000
#: Local "YYYY-MM" start counts kept for the season figure.
_MONTHLY_RETENTION_MONTHS: Final = 25
#: Cycle durations recorded before this version include defrost runs (#757).
#: They are discarded once on load; the counters are kept as recorded.
_CYCLE_ACCOUNTING_VERSION: Final = 2
_COMPRESSOR_KEYS: Final = tuple(f"compressor_status_{index}" for index in range(1, 5))
#: A completed hot-water charge must reach the switch-off temperature; this
#: tolerance absorbs sampling and sensor offsets when judging it (#713).
_DHW_CHARGE_TARGET_TOLERANCE_K: Final = 1.0
_MODE_NAMES: Final = {
    1: "heating",
    2: "cooling",
    4: "dhw",
    8: "defrost",
}
#: Fingerprint of the inputs of ``conspicuous_cycling``: last mode sample,
#: event and record counts, the three option values and an explicit query time.
_CyclingCacheKey = tuple[datetime | None, int, int, int, int, int, int, datetime | None]


def _is_sentinel(register: Any, value: Any) -> bool:
    """Return whether a reading is the register's not-initialized value.

    An absent compressor or alarm keeps answering the sentinel (255). With
    unused-register filtering switched off nothing removes it from the
    snapshot, and the binary decode alone would read it as "on".
    """
    sentinels = getattr(register, "effective_sentinel_values", None) or getattr(register, "sentinel_values", None)
    if sentinels is None:
        return False
    try:
        return value in sentinels
    except TypeError:
        return False


def _utcnow() -> datetime:
    """Return an aware UTC timestamp."""
    return datetime.now(UTC)


def _parse_datetime(value: Any) -> datetime | None:
    """Parse one persisted ISO timestamp defensively."""
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _parse_datetime_list(value: Any) -> list[datetime]:
    """Parse a persisted timestamp list and discard malformed values."""
    if not isinstance(value, list):
        return []
    parsed = [_parse_datetime(item) for item in value]
    return [item for item in parsed if item is not None]


def _timestamp_to_datetime(value: Any) -> datetime | None:
    """Return an aware UTC datetime for a persisted unix timestamp.

    Unusable values (wrong type, not finite, out of range) return ``None``
    the same way ``_parse_datetime`` treats a broken ISO string, so a corrupt
    store cannot make the readers throw on every update.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        # An integer too large for a float raises here; JSON parses one fine.
        numeric = float(value)
        if not math.isfinite(numeric):
            return None
        return datetime.fromtimestamp(numeric, tz=UTC)
    except (OverflowError, OSError, ValueError):
        return None


def _finite_non_negative(value: Any) -> float | None:
    """Return a finite non-negative number."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        numeric = float(value)
    except OverflowError:
        return None
    if numeric < 0 or math.isnan(numeric) or numeric in (float("inf"), float("-inf")):
        return None
    return numeric


def _non_negative_int(value: Any) -> int:
    """Return a persisted non-negative integer or zero for malformed data."""
    if isinstance(value, bool):
        return 0
    try:
        numeric = int(value)
    except (TypeError, ValueError):
        return 0
    return max(0, numeric)


class OperationAnalysis:
    """Track observed heat-pump operating events without inventing missed edges."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry_id: str,
        register_getter: Callable[[str], Any | None],
        *,
        short_cycle_minutes: int,
        expected_poll_interval: float,
        cycling_starts_per_hour: int = DEFAULT_CYCLING_STARTS_PER_HOUR,
        cycling_critical_run_minutes: int = DEFAULT_CYCLING_CRITICAL_RUN_MINUTES,
        cycling_starts_per_day: int = DEFAULT_CYCLING_STARTS_PER_DAY,
        season_start_month: int = DEFAULT_SEASON_START_MONTH,
    ) -> None:
        self._store: Store[dict[str, Any]] = Store(
            hass,
            _STORAGE_VERSION,
            f"{DOMAIN}.operation_analysis.{entry_id}",
        )
        self._register_getter = register_getter
        self.short_cycle_minutes = max(5, min(60, int(short_cycle_minutes)))
        # The conspicuous-cycling limits use the same clamps as the options:
        # 1..12 starts per hour, 1..30 critical run minutes, 0 (off) or more
        # starts per day and a season month of 1..12.
        self.cycling_starts_per_hour = max(1, min(12, int(cycling_starts_per_hour)))
        self.cycling_critical_run_minutes = max(1, min(30, int(cycling_critical_run_minutes)))
        self.cycling_starts_per_day = max(0, int(cycling_starts_per_day))
        self.season_start_month = max(1, min(12, int(season_start_month)))
        self._max_sample_gap = max(60.0, expected_poll_interval * 3.0)

        self.total_compressor_starts = 0
        self.total_defrost_starts = 0
        self.total_alarm_starts = 0
        self.compressor_start_events: list[datetime] = []
        # Observed off edges, including the end of a defrost-born run: they
        # pair the real compressor pauses (#757), which cycle records cannot.
        self.compressor_stop_events: list[datetime] = []
        self.defrost_start_events: list[datetime] = []
        self.alarm_start_events: list[datetime] = []
        self.completed_cycle_durations: list[float] = []
        # Completed runs as [end_unix_timestamp, duration_seconds] pairs so the
        # cycling figures can place runs on the calendar.
        self.completed_cycle_records: list[list[float]] = []
        self.mode_durations: dict[str, float] = {name: 0.0 for name in _MODE_NAMES.values()}
        # Local "YYYY-MM" -> observed compressor starts outside defrost runs.
        self._monthly_compressor_starts: dict[str, int] = {}
        # Local ISO date -> observed defrost seconds.
        self._daily_defrost: dict[str, float] = {}

        self.last_compressor_start: datetime | None = None
        self.current_cycle_started: datetime | None = None
        self.last_cycle_duration: float | None = None
        self.last_cycle_ended: datetime | None = None
        self.last_defrost_start: datetime | None = None

        # Hot-water charge-cycle tracking (#713): a charge is the observed
        # dhw_demand on-phase; its outcome compares the highest tank-top
        # temperature seen during the charge with the configured switch-off
        # temperature. Only outcomes persist, never the in-flight charge.
        self.last_dhw_charge_reached_target: bool | None = None
        self.last_dhw_charge_ended: datetime | None = None

        self._compressor_on: bool | None = None
        self._cycle_in_defrost = False
        self._defrost_left_at: datetime | None = None
        self._defrost_on: bool | None = None
        self._alarm_on: bool | None = None
        self._alarm_reconciled = False
        self._last_mode: int | None = None
        self._last_sample_at: datetime | None = None
        # Every processed snapshot, with or without a valid operating mode;
        # the cycling assessment caches under it.
        self._last_processed_at: datetime | None = None
        self._compressor_reconciled = False
        self._defrost_reconciled = False
        self._mode_reconciled = False
        self._daily_dhw: dict[str, float] = {}
        self._save_scheduled = False
        self._dhw_consecutive_charge_failures = 0
        self._dhw_demand_on: bool | None = None
        self._dhw_charge_started: datetime | None = None
        self._dhw_charge_peak_top: float | None = None
        self._dhw_charge_interrupted = False
        self._dhw_last_sample_at: datetime | None = None
        self._dhw_reconciled = False
        # Last cycling assessment with the input fingerprint it was computed
        # from, so the marker's properties share one computation per update.
        self._cycling_cache: tuple[_CyclingCacheKey, CyclingAssessment] | None = None

    @property
    def compressor_running(self) -> bool | None:
        """Latest observed state of the compressor group."""
        return self._compressor_on if self.supports_compressor else None

    @property
    def supports_compressor(self) -> bool:
        """Return whether at least one verified compressor status register exists."""
        return any(self._register_getter(key) is not None for key in _COMPRESSOR_KEYS)

    @property
    def compressor_reconciled(self) -> bool:
        """Return whether the compressor state has been observed at least once."""
        return self._compressor_reconciled

    @property
    def supports_operating_mode(self) -> bool:
        """Return whether the verified operating-mode register exists."""
        return self._register_getter("hp_operating_mode") is not None

    @property
    def supports_alarm(self) -> bool:
        """Return whether the verified aggregate alarm register exists."""
        return self._register_getter("hp_sum_alarm") is not None

    async def async_load(self) -> None:
        """Load persisted observations without treating startup as a state edge."""
        try:
            stored = await self._store.async_load()
        except Exception:
            _LOGGER.warning("Could not load persisted IDM operation analysis", exc_info=True)
            return
        if not isinstance(stored, dict):
            return

        self.total_compressor_starts = _non_negative_int(stored.get("total_compressor_starts"))
        self.total_defrost_starts = _non_negative_int(stored.get("total_defrost_starts"))
        self.total_alarm_starts = _non_negative_int(stored.get("total_alarm_starts"))
        self.compressor_start_events = _parse_datetime_list(stored.get("compressor_start_events"))
        self.compressor_stop_events = _parse_datetime_list(stored.get("compressor_stop_events"))
        self.defrost_start_events = _parse_datetime_list(stored.get("defrost_start_events"))
        self.alarm_start_events = _parse_datetime_list(stored.get("alarm_start_events"))
        self.last_compressor_start = _parse_datetime(stored.get("last_compressor_start"))
        self.current_cycle_started = _parse_datetime(stored.get("current_cycle_started"))
        self.last_defrost_start = _parse_datetime(stored.get("last_defrost_start"))

        if stored.get("cycle_accounting") == _CYCLE_ACCOUNTING_VERSION:
            self.last_cycle_ended = _parse_datetime(stored.get("last_cycle_ended"))
            self.last_cycle_duration = _finite_non_negative(stored.get("last_cycle_duration"))
            cycle_values = stored.get("completed_cycle_durations")
            if isinstance(cycle_values, list):
                parsed_cycles = [_finite_non_negative(item) for item in cycle_values]
                self.completed_cycle_durations = [item for item in parsed_cycles if item is not None][
                    -_MAX_COMPLETED_CYCLES:
                ]
            stored_records = stored.get("completed_cycle_records")
            if isinstance(stored_records, list):
                parsed_records: list[list[float]] = []
                for item in stored_records:
                    if not isinstance(item, (list, tuple)) or len(item) != 2:
                        continue
                    ended = _finite_non_negative(item[0])
                    duration = _finite_non_negative(item[1])
                    if ended is None or duration is None:
                        continue
                    parsed_records.append([ended, duration])
                self.completed_cycle_records = parsed_records[-_MAX_CYCLE_RECORDS:]

        stored_modes = stored.get("mode_durations")
        if isinstance(stored_modes, dict):
            for name in self.mode_durations:
                value = _finite_non_negative(stored_modes.get(name))
                if value is not None:
                    self.mode_durations[name] = value

        stored_compressor = stored.get("compressor_on")
        if isinstance(stored_compressor, bool):
            self._compressor_on = stored_compressor
        stored_defrost = stored.get("defrost_on")
        if isinstance(stored_defrost, bool):
            self._defrost_on = stored_defrost
        stored_alarm = stored.get("alarm_on")
        if isinstance(stored_alarm, bool):
            self._alarm_on = stored_alarm

        stored_dhw = stored.get("daily_dhw")
        if isinstance(stored_dhw, dict):
            for day, val in stored_dhw.items():
                num = _finite_non_negative(val)
                if num is not None:
                    self._daily_dhw[str(day)] = num

        stored_monthly = stored.get("monthly_compressor_starts")
        if isinstance(stored_monthly, dict):
            for month, count in stored_monthly.items():
                self._monthly_compressor_starts[str(month)] = _non_negative_int(count)

        stored_defrost = stored.get("daily_defrost")
        if isinstance(stored_defrost, dict):
            for day, val in stored_defrost.items():
                num = _finite_non_negative(val)
                if num is not None:
                    self._daily_defrost[str(day)] = num

        stored_dhw_target = stored.get("last_dhw_charge_reached_target")
        if isinstance(stored_dhw_target, bool):
            self.last_dhw_charge_reached_target = stored_dhw_target
        self.last_dhw_charge_ended = _parse_datetime(stored.get("last_dhw_charge_ended"))
        self._dhw_consecutive_charge_failures = _non_negative_int(stored.get("dhw_consecutive_charge_failures"))

        self._prune_events(_utcnow())

    async def async_save(self) -> None:
        """Persist observations immediately during config-entry unload."""
        await self._store.async_save(self._serialize_for_save())

    def _schedule_save(self) -> None:
        """Batch changes without postponing an already scheduled checkpoint."""
        if not self._save_scheduled:
            self._save_scheduled = True
            self._store.async_delay_save(self._serialize_for_save, _STORAGE_SAVE_DELAY)

    def _serialize_for_save(self) -> dict[str, Any]:
        """Release the pending flag when the store snapshots the latest state."""
        self._save_scheduled = False
        return self._serialize()

    def _serialize(self) -> dict[str, Any]:
        """Return JSON-serializable tracker state."""
        return {
            "total_compressor_starts": self.total_compressor_starts,
            "total_defrost_starts": self.total_defrost_starts,
            "total_alarm_starts": self.total_alarm_starts,
            "compressor_start_events": [event.isoformat() for event in self.compressor_start_events],
            "compressor_stop_events": [event.isoformat() for event in self.compressor_stop_events],
            "defrost_start_events": [event.isoformat() for event in self.defrost_start_events],
            "alarm_start_events": [event.isoformat() for event in self.alarm_start_events],
            "completed_cycle_durations": self.completed_cycle_durations[-_MAX_COMPLETED_CYCLES:],
            "completed_cycle_records": self.completed_cycle_records[-_MAX_CYCLE_RECORDS:],
            "cycle_accounting": _CYCLE_ACCOUNTING_VERSION,
            "monthly_compressor_starts": dict(self._monthly_compressor_starts),
            "daily_defrost": dict(self._daily_defrost),
            "mode_durations": dict(self.mode_durations),
            "last_compressor_start": self._iso(self.last_compressor_start),
            "current_cycle_started": self._iso(self.current_cycle_started),
            "last_cycle_duration": self.last_cycle_duration,
            "last_cycle_ended": self._iso(self.last_cycle_ended),
            "last_defrost_start": self._iso(self.last_defrost_start),
            "compressor_on": self._compressor_on,
            "defrost_on": self._defrost_on,
            "alarm_on": self._alarm_on,
            "daily_dhw": dict(self._daily_dhw),
            "last_dhw_charge_reached_target": self.last_dhw_charge_reached_target,
            "last_dhw_charge_ended": self._iso(self.last_dhw_charge_ended),
            "dhw_consecutive_charge_failures": self._dhw_consecutive_charge_failures,
        }

    @staticmethod
    def _iso(value: datetime | None) -> str | None:
        return value.isoformat() if value is not None else None

    def _compressor_state(
        self,
        data: Mapping[str, Any],
        unused_registers: set[str],
    ) -> bool | None:
        """Return aggregate compressor state when at least one source is valid."""
        states: list[bool] = []
        for key in _COMPRESSOR_KEYS:
            register = self._register_getter(key)
            if register is None or key not in data or key in unused_registers:
                continue
            value = data.get(key)
            if value is None:
                continue
            if _is_sentinel(register, value):
                # An absent compressor answers the sentinel forever; that is
                # neither on nor off and never a valid state for the register.
                continue
            states.append(binary_value_is_on(register, value))
        return any(states) if states else None

    @staticmethod
    def _operating_mode(
        data: Mapping[str, Any],
        unused_registers: set[str],
    ) -> int | None:
        """Return one documented IDM operating-mode value."""
        if "hp_operating_mode" not in data or "hp_operating_mode" in unused_registers:
            return None
        value = data.get("hp_operating_mode")
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
        if not math.isfinite(value):
            return None
        numeric = int(value)
        return numeric if numeric in {0, 1, 2, 4, 8} else None

    @staticmethod
    def _snapshot_temperature(
        data: Mapping[str, Any],
        unused_registers: set[str],
        key: str,
    ) -> float | None:
        """Return one finite plausible temperature reading from a snapshot."""
        if key not in data or key in unused_registers:
            return None
        value = data.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
        if not math.isfinite(value) or value <= -1.0:
            # Negative bands are sentinels or uninitialized sensor memory
            # (see temperature_plausibility), never a usable reading.
            return None
        return float(value)

    def process_snapshot(
        self,
        data: Mapping[str, Any],
        unused_registers: set[str],
        *,
        now: datetime | None = None,
    ) -> None:
        """Process one successful coordinator snapshot.

        The first valid observation for each source only reconciles persisted and
        live state. It never creates a start event, preventing false starts after
        Home Assistant restarts or communication gaps.

        A compressor run that begins while the operating mode is defrost belongs
        to the defrost event (#757): it is no compressor start and leaves no
        cycle duration. The defrost itself is counted by the defrost trackers.
        """
        observed_at = (now or _utcnow()).astimezone(UTC)
        self._last_processed_at = observed_at
        changed = False

        alarm_register = self._register_getter("hp_sum_alarm")
        if alarm_register is not None and "hp_sum_alarm" in data and "hp_sum_alarm" not in unused_registers:
            alarm_value = data["hp_sum_alarm"]
            if alarm_value is not None and not _is_sentinel(alarm_register, alarm_value):
                alarm_on = binary_value_is_on(alarm_register, alarm_value)
                if not self._alarm_reconciled:
                    self._alarm_on = alarm_on
                    self._alarm_reconciled = True
                    changed = True
                elif alarm_on != self._alarm_on:
                    if alarm_on:
                        self.total_alarm_starts += 1
                        self.alarm_start_events.append(observed_at)
                    self._alarm_on = alarm_on
                    changed = True

        mode = self._operating_mode(data, unused_registers)
        defrost_now = mode == 8

        compressor_on = self._compressor_state(data, unused_registers)
        if compressor_on is not None:
            if not self._compressor_reconciled:
                if compressor_on:
                    tracked_cycle = self._compressor_on is True and self.current_cycle_started is not None
                    if not tracked_cycle and defrost_now:
                        # A run that is in progress at startup began during a defrost.
                        self._cycle_in_defrost = True
                    elif not tracked_cycle:
                        self.current_cycle_started = observed_at
                else:
                    # A cycle that ended while Home Assistant was down leaves no duration.
                    self.current_cycle_started = None
                self._compressor_on = compressor_on
                self._compressor_reconciled = True
                changed = True
            elif compressor_on != self._compressor_on:
                if compressor_on:
                    # The controller stops the compressor for the defrost reversal and
                    # restarts it for the defrost itself. That run belongs to the
                    # defrost event: it is neither a compressor start nor a cycle (#757).
                    self._cycle_in_defrost = defrost_now
                    self._defrost_left_at = None
                    if not defrost_now:
                        self.total_compressor_starts += 1
                        month_key = dt_util.as_local(observed_at).strftime("%Y-%m")
                        self._monthly_compressor_starts[month_key] = (
                            self._monthly_compressor_starts.get(month_key, 0) + 1
                        )
                        self.compressor_start_events.append(observed_at)
                        self.last_compressor_start = observed_at
                        self.current_cycle_started = observed_at
                else:
                    # The observed off edge is a real compressor stop even
                    # when the run was born in a defrost and leaves no cycle
                    # record; it pairs the shortest-pause figure (#757).
                    self.compressor_stop_events.append(observed_at)
                    self._complete_cycle(observed_at)
                self._compressor_on = compressor_on
                changed = True
            elif self._cycle_in_defrost and mode is not None:
                if defrost_now:
                    self._defrost_left_at = None
                elif self._defrost_left_at is None:
                    self._defrost_left_at = observed_at
                elif (observed_at - self._defrost_left_at).total_seconds() >= self._max_sample_gap:
                    # The compressor ran on from the defrost and outlasted the
                    # controller's restart delay: a cycle starts when the defrost
                    # ended, but no start edge was observed.
                    self._cycle_in_defrost = False
                    self.current_cycle_started = self._defrost_left_at
                    changed = True

        if mode is not None:
            if not self._mode_reconciled:
                self._last_mode = mode
                self._last_sample_at = observed_at
                self._mode_reconciled = True
                changed = True
            else:
                changed |= self._accumulate_previous_mode(observed_at)
                self._last_mode = mode
                self._last_sample_at = observed_at

            defrost_on = mode == 8
            if not self._defrost_reconciled:
                if defrost_on and (self._defrost_on is not True or self.last_defrost_start is None):
                    self.last_defrost_start = observed_at
                self._defrost_on = defrost_on
                self._defrost_reconciled = True
                changed = True
            elif defrost_on != self._defrost_on:
                if defrost_on:
                    self.total_defrost_starts += 1
                    self.defrost_start_events.append(observed_at)
                    self.last_defrost_start = observed_at
                self._defrost_on = defrost_on
                changed = True
        elif self._mode_reconciled:
            # A successful snapshot with an unavailable mode pauses accounting;
            # the missing interval is never assigned to the previous mode.
            self._last_mode = None
            self._last_sample_at = observed_at

        changed |= self._process_dhw_charge(data, unused_registers, observed_at=observed_at)
        changed |= self._prune_events(observed_at)
        if changed:
            self._schedule_save()

    def _complete_cycle(self, observed_at: datetime) -> None:
        """Close the running cycle; a defrost run leaves no cycle duration."""
        if self.current_cycle_started is not None and not self._cycle_in_defrost:
            duration = (observed_at - self.current_cycle_started).total_seconds()
            if duration >= 0:
                self.last_cycle_duration = duration
                self.last_cycle_ended = observed_at
                self.completed_cycle_durations.append(duration)
                self.completed_cycle_durations = self.completed_cycle_durations[-_MAX_COMPLETED_CYCLES:]
                self.completed_cycle_records.append([observed_at.timestamp(), duration])
                self.completed_cycle_records = self.completed_cycle_records[-_MAX_CYCLE_RECORDS:]
        self.current_cycle_started = None
        self._cycle_in_defrost = False
        self._defrost_left_at = None

    def _process_dhw_charge(
        self,
        data: Mapping[str, Any],
        unused_registers: set[str],
        *,
        observed_at: datetime,
    ) -> bool:
        """Track observed hot-water charge cycles from ``dhw_demand`` edges (#713).

        The first valid observation only reconciles persisted and live state,
        so a Home Assistant restart never invents a charge completion. Snapshots
        without a usable demand value pause the tracker instead of ending a
        running charge.
        """
        demand_register = self._register_getter("dhw_demand")
        demand_on: bool | None = None
        if demand_register is not None and "dhw_demand" in data and "dhw_demand" not in unused_registers:
            value = data["dhw_demand"]
            if value is not None and not _is_sentinel(demand_register, value):
                demand_on = binary_value_is_on(demand_register, value)
        if demand_on is None:
            return False

        top = self._snapshot_temperature(data, unused_registers, "dhw_temp_top")
        charge_off = self._snapshot_temperature(data, unused_registers, "dhw_charge_off_temp")
        changed = False

        if not self._dhw_reconciled:
            self._dhw_demand_on = demand_on
            self._dhw_charge_started = observed_at if demand_on else None
            self._dhw_charge_peak_top = top if demand_on else None
            self._dhw_reconciled = True
            self._dhw_last_sample_at = observed_at
            return True

        gap = (
            self._dhw_last_sample_at is not None
            and (observed_at - self._dhw_last_sample_at).total_seconds() > self._max_sample_gap
        )
        if gap and self._dhw_demand_on:
            # The missing interval may contain the target temperature or even
            # another charge. Resume the timer, but discard the outcome.
            self._dhw_charge_interrupted = True
            self._dhw_charge_started = observed_at if demand_on else None
            self._dhw_charge_peak_top = None

        if demand_on != self._dhw_demand_on:
            if demand_on:
                self._dhw_charge_started = observed_at
                self._dhw_charge_peak_top = top
                self._dhw_charge_interrupted = False
            else:
                if not self._dhw_charge_interrupted:
                    self._complete_dhw_charge(top, charge_off, observed_at)
                self._dhw_charge_started = None
                self._dhw_charge_peak_top = None
            self._dhw_demand_on = demand_on
            changed = True
        elif demand_on and top is not None and (self._dhw_charge_peak_top is None or top > self._dhw_charge_peak_top):
            self._dhw_charge_peak_top = top

        self._dhw_last_sample_at = observed_at
        return changed

    def _complete_dhw_charge(
        self,
        top: float | None,
        charge_off: float | None,
        observed_at: datetime,
    ) -> None:
        """Judge one completed charge against its switch-off temperature."""
        peak = self._dhw_charge_peak_top
        if top is not None and (peak is None or top > peak):
            peak = top
        if peak is None or charge_off is None or charge_off <= 0.0:
            # Without an observed peak or configured switch-off temperature
            # the outcome stays unknown; no failure is invented.
            return
        reached = peak >= charge_off - _DHW_CHARGE_TARGET_TOLERANCE_K
        self.last_dhw_charge_reached_target = reached
        self.last_dhw_charge_ended = observed_at
        if reached:
            self._dhw_consecutive_charge_failures = 0
        else:
            self._dhw_consecutive_charge_failures += 1

    def _accumulate_previous_mode(self, observed_at: datetime) -> bool:
        """Accumulate only a normal polling interval, never a communication gap."""
        if self._last_sample_at is None or self._last_mode not in _MODE_NAMES:
            return False
        elapsed = (observed_at - self._last_sample_at).total_seconds()
        if not 0 <= elapsed <= self._max_sample_gap:
            return False
        name = _MODE_NAMES[self._last_mode]
        self.mode_durations[name] += elapsed
        if self._last_mode == 4:
            self._add_daily_seconds(self._daily_dhw, start=self._last_sample_at, end=observed_at)
        elif self._last_mode == 8:
            self._add_daily_seconds(self._daily_defrost, start=self._last_sample_at, end=observed_at)
        return elapsed > 0

    def _add_daily_seconds(self, table: dict[str, float], *, start: datetime, end: datetime) -> None:
        """Record observed seconds under their local calendar dates.

        A range across local midnight is split so every calendar day keeps
        only the seconds observed inside it.
        """
        if end <= start:
            return
        local_start = dt_util.as_local(start)
        local_end = dt_util.as_local(end)
        day = local_start.date()
        cursor = start
        while day < local_end.date():
            next_day = day + timedelta(days=1)
            midnight = datetime.combine(next_day, local_time.min, local_start.tzinfo).astimezone(UTC)
            self._add_seconds(table, day.isoformat(), (midnight - cursor).total_seconds())
            day = next_day
            cursor = midnight
        self._add_seconds(table, day.isoformat(), (end - cursor).total_seconds())

    @staticmethod
    def _add_seconds(table: dict[str, float], day: str, seconds: float) -> None:
        """Record positive seconds under one local calendar date."""
        if seconds > 0:
            table[day] = table.get(day, 0.0) + seconds

    def _prune_events(self, now: datetime) -> bool:
        """Keep enough event history for day and rolling-window calculations."""
        cutoff = now - _EVENT_RETENTION
        cutoff_date = (dt_util.as_local(now) - _EVENT_RETENTION).date().isoformat()
        record_cutoff = (now - _CYCLE_RECORD_RETENTION).timestamp()
        defrost_cutoff_date = (dt_util.as_local(now) - _CYCLE_RECORD_RETENTION).date().isoformat()
        self._daily_dhw = {day: val for day, val in self._daily_dhw.items() if day >= cutoff_date}
        self._daily_defrost = {day: val for day, val in self._daily_defrost.items() if day >= defrost_cutoff_date}
        self.completed_cycle_records = [
            record for record in self.completed_cycle_records if record[0] >= record_cutoff
        ][-_MAX_CYCLE_RECORDS:]
        if len(self._monthly_compressor_starts) > _MONTHLY_RETENTION_MONTHS:
            keep = sorted(self._monthly_compressor_starts)[-_MONTHLY_RETENTION_MONTHS:]
            self._monthly_compressor_starts = {
                month: count for month, count in self._monthly_compressor_starts.items() if month in keep
            }
        before = (
            len(self.compressor_start_events),
            len(self.compressor_stop_events),
            len(self.defrost_start_events),
            len(self.alarm_start_events),
        )
        self.compressor_start_events = [event for event in self.compressor_start_events if event >= cutoff]
        self.compressor_stop_events = [event for event in self.compressor_stop_events if event >= cutoff]
        self.defrost_start_events = [event for event in self.defrost_start_events if event >= cutoff]
        self.alarm_start_events = [event for event in self.alarm_start_events if event >= cutoff]
        return before != (
            len(self.compressor_start_events),
            len(self.compressor_stop_events),
            len(self.defrost_start_events),
            len(self.alarm_start_events),
        )

    def alarm_starts_last_days(self, days: int, now: datetime | None = None) -> int:
        """Count observed alarm transitions within the retained window."""
        current = (now or _utcnow()).astimezone(UTC)
        return self._count_since(self.alarm_start_events, current - timedelta(days=days))

    @staticmethod
    def _count_since(events: list[datetime], since: datetime) -> int:
        return sum(event >= since for event in events)

    @staticmethod
    def _count_today(events: list[datetime], now: datetime) -> int:
        return OperationAnalysis._count_on(events, dt_util.as_local(now).date())

    @staticmethod
    def _count_on(events: list[datetime], day: date) -> int:
        """Count the events observed on one local calendar date."""
        return sum(dt_util.as_local(event).date() == day for event in events)

    def compressor_starts_today(self, now: datetime | None = None) -> int:
        current = (now or _utcnow()).astimezone(UTC)
        return self._count_today(self.compressor_start_events, current)

    def compressor_starts_yesterday(self, now: datetime | None = None) -> int:
        """Compressor starts observed on the local calendar day before today."""
        current = (now or _utcnow()).astimezone(UTC)
        yesterday = dt_util.as_local(current).date() - timedelta(days=1)
        return self._count_on(self.compressor_start_events, yesterday)

    def compressor_starts_last_hours(self, hours: int, now: datetime | None = None) -> int:
        current = (now or _utcnow()).astimezone(UTC)
        return self._count_since(self.compressor_start_events, current - timedelta(hours=hours))

    def defrost_starts_today(self, now: datetime | None = None) -> int:
        current = (now or _utcnow()).astimezone(UTC)
        return self._count_today(self.defrost_start_events, current)

    def defrost_starts_yesterday(self, now: datetime | None = None) -> int:
        """Defrost starts observed on the local calendar day before today."""
        current = (now or _utcnow()).astimezone(UTC)
        yesterday = dt_util.as_local(current).date() - timedelta(days=1)
        return self._count_on(self.defrost_start_events, yesterday)

    def cycle_records(self) -> list[CycleRecord]:
        """Typed view over the stored completed-cycle records.

        Records with an unusable timestamp are skipped, so a corrupt store
        degrades to fewer figures instead of throwing on every update.
        """
        records: list[CycleRecord] = []
        for record in self.completed_cycle_records:
            ended = _timestamp_to_datetime(record[0])
            if ended is None:
                continue
            records.append(CycleRecord(ended=ended, duration_seconds=record[1]))
        return records

    def season_start(self, now: datetime | None = None) -> date:
        """First day of the current twelve-month season.

        Same rule as the energy ledger: the most recent first day of the
        season month.
        """
        local_day = dt_util.as_local(now or _utcnow()).date()
        start = date(local_day.year, self.season_start_month, 1)
        if start > local_day:
            start = date(local_day.year - 1, self.season_start_month, 1)
        return start

    def compressor_starts_season(self, now: datetime | None = None) -> int:
        """Sum of the monthly start counts of the season's months to date."""
        current = (now or _utcnow()).astimezone(UTC)
        local_month = dt_util.as_local(current).date()
        total = 0
        year, month = self.season_start(current).year, self.season_start_month
        while (year, month) <= (local_month.year, local_month.month):
            total += self._monthly_compressor_starts.get(f"{year:04d}-{month:02d}", 0)
            month += 1
            if month > 12:
                month, year = 1, year + 1
        return total

    def defrost_seconds_today(self, now: datetime | None = None) -> float:
        """Observed defrost seconds of the local calendar day of ``now``."""
        current = (now or _utcnow()).astimezone(UTC)
        local_day = dt_util.as_local(current).date().isoformat()
        return self._daily_defrost.get(local_day, 0.0)

    def defrost_seconds_yesterday(self, now: datetime | None = None) -> float:
        """Observed defrost seconds of the local calendar day before today."""
        current = (now or _utcnow()).astimezone(UTC)
        local_day = (dt_util.as_local(current).date() - timedelta(days=1)).isoformat()
        return self._daily_defrost.get(local_day, 0.0)

    def shortest_pause_today(self, now: datetime | None = None) -> float | None:
        """Shortest real compressor off-time today, in minutes.

        Pairs every observed stop that fell today with the first start after
        it; the stop of a defrost-born run counts too, so a defrost no longer
        disguises the pause (#757).
        """
        current = (now or _utcnow()).astimezone(UTC)
        return shortest_pause_minutes(self.compressor_start_events, self.compressor_stop_events, current)

    def short_runs_today(self, now: datetime | None = None) -> int:
        """Runs shorter than the short-cycle threshold that ended today."""
        current = (now or _utcnow()).astimezone(UTC)
        local_midnight = dt_util.as_local(current).replace(hour=0, minute=0, second=0, microsecond=0).astimezone(UTC)
        return short_runs(self.cycle_records(), local_midnight, shorter_than_minutes=self.short_cycle_minutes)

    def critical_runs_last_day(self, now: datetime | None = None) -> int:
        """Runs of the last 24 h shorter than the critical run minutes."""
        current = (now or _utcnow()).astimezone(UTC)
        return short_runs(
            self.cycle_records(), current - timedelta(days=1), shorter_than_minutes=self.cycling_critical_run_minutes
        )

    def minutes_per_start_week(self, now: datetime | None = None) -> float | None:
        """Mean run minutes of the records that ended within the last seven days."""
        current = (now or _utcnow()).astimezone(UTC)
        return minutes_per_start(self.cycle_records(), current, window=timedelta(days=7))

    def minutes_per_start_month(self, now: datetime | None = None) -> float | None:
        """Mean run minutes of the records that ended in the current local month."""
        current = (now or _utcnow()).astimezone(UTC)
        month_start = dt_util.as_local(current).date().replace(day=1)
        selected = [record for record in self.cycle_records() if dt_util.as_local(record.ended).date() >= month_start]
        return minutes_per_start(selected, current)

    def conspicuous_cycling(self, now: datetime | None = None) -> CyclingAssessment:
        """Judge the recorded starts and runs against the cycling limits.

        The marker's ``is_on`` and attributes each read the assessment, so the
        entity path (``now=None``) computes it once per recorder update and
        caches it under the time of the last processed snapshot, the event
        counts, the option values and the query time until one of them
        changes. The processed time is used rather than the last mode sample:
        a plant whose operating mode never answers keeps no mode sample, and
        its assessment must still follow the snapshots. An explicitly passed
        ``now`` carries its own moment in the key and recomputes.
        """
        current = (now or _utcnow()).astimezone(UTC)
        key = (
            self._last_processed_at,
            len(self.compressor_start_events),
            len(self.compressor_stop_events),
            len(self.completed_cycle_records),
            self.cycling_starts_per_hour,
            self.cycling_critical_run_minutes,
            self.cycling_starts_per_day,
            current if now is not None else None,
        )
        if self._cycling_cache is not None and self._cycling_cache[0] == key:
            return self._cycling_cache[1]
        assessment = assess_cycling(
            self.compressor_start_events,
            self.cycle_records(),
            current,
            starts_per_hour=self.cycling_starts_per_hour,
            critical_run_minutes=self.cycling_critical_run_minutes,
            starts_per_day=self.cycling_starts_per_day,
        )
        self._cycling_cache = (key, assessment)
        return assessment

    def dhw_minutes_today(self, now: datetime | None = None) -> float:
        current = (now or _utcnow()).astimezone(UTC)
        local_day = dt_util.as_local(current).date().isoformat()
        return round(self._daily_dhw.get(local_day, 0.0) / 60.0, 1)

    @property
    def dhw_consecutive_charge_failures(self) -> int:
        """Return consecutive completed charges that missed their switch-off temperature."""
        return self._dhw_consecutive_charge_failures

    def dhw_charge_minutes(self, now: datetime | None = None) -> float | None:
        """Return the duration of the currently observed hot-water charge.

        ``None`` means no demand observation was reconciled yet; ``0.0`` means
        no charge is running.
        """
        if not self._dhw_reconciled:
            return None
        if self._dhw_demand_on is not True or self._dhw_charge_started is None:
            return 0.0
        current = (now or _utcnow()).astimezone(UTC)
        elapsed = (current - self._dhw_charge_started).total_seconds()
        return round(max(0.0, elapsed) / 60.0, 1)

    def current_cycle_minutes(self, now: datetime | None = None) -> float | None:
        if not self._compressor_reconciled:
            return None
        if self._compressor_on is not True or self.current_cycle_started is None:
            return 0.0
        current = (now or _utcnow()).astimezone(UTC)
        elapsed = (current - self.current_cycle_started).total_seconds()
        return round(max(0.0, elapsed) / 60.0, 1)

    def average_cycle_minutes(self) -> float | None:
        if not self.completed_cycle_durations:
            return None
        return round(
            sum(self.completed_cycle_durations) / len(self.completed_cycle_durations) / 60.0,
            1,
        )

    def minutes_since_last_defrost(self, now: datetime | None = None) -> float | None:
        if self.last_defrost_start is None:
            return None
        current = (now or _utcnow()).astimezone(UTC)
        elapsed = (current - self.last_defrost_start).total_seconds()
        return round(max(0.0, elapsed) / 60.0, 1)

    def current_defrost_minutes(self, now: datetime | None = None) -> float | None:
        """Return the duration of the currently observed defrost cycle."""
        if self._defrost_on is not True or self.last_defrost_start is None:
            return 0.0 if self._defrost_reconciled else None
        current = (now or _utcnow()).astimezone(UTC)
        elapsed = (current - self.last_defrost_start).total_seconds()
        return round(max(0.0, elapsed) / 60.0, 1)

    def operating_share(self, mode_name: str) -> float | None:
        """Return percentage of tracked active runtime for one documented mode."""
        if mode_name not in self.mode_durations:
            return None
        total = sum(self.mode_durations.values())
        if total <= 0:
            return None
        return round(self.mode_durations[mode_name] / total * 100.0, 1)

    @property
    def last_cycle_was_short(self) -> bool | None:
        """Return whether the last fully observed cycle was below the threshold."""
        if self.last_cycle_duration is None:
            return None
        return self.last_cycle_duration < self.short_cycle_minutes * 60
