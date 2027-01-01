"""Tests for the daily tank-temperature and fault-flag history behind two health checks."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from homeassistant.util import dt as dt_util

from custom_components.idm_heatpump import plant_history as module
from custom_components.idm_heatpump.plant_history import (
    FAULT_FLAG_KEYS,
    HistoryDay,
    PlantHistory,
    fault_flag_frequency,
    legionella_hold,
    outdoor_band,
)

TODAY = date(2026, 12, 26)
T0 = datetime(2026, 12, 20, 10, 0, tzinfo=UTC)


def _day(offset: int, *, dhw_hours: float = 24.0, bins: dict[int, float] | None = None) -> HistoryDay:
    """A complete day ``offset`` days before ``TODAY`` with tank minutes per band."""
    record = HistoryDay(observed_hours=24.0, dhw_hours=dhw_hours)
    for index, minutes in (bins or {}).items():
        record.dhw_bins[index] = minutes
    return record


def _history(data_by_time: dict[datetime, dict], **kwargs: object) -> PlantHistory:
    """A history fed with ``data`` at the given moments, in order."""
    history = PlantHistory(SimpleNamespace(), "entry", lambda key: None, expected_poll_interval=600)
    history.process_snapshot({}, frozenset(), now=T0 - timedelta(minutes=1))
    for moment in sorted(data_by_time):
        history.process_snapshot(data_by_time[moment], frozenset(), now=moment, **kwargs)  # type: ignore[arg-type]
    return history


# ----------------------------------------------------------------------
# Pure evaluations
# ----------------------------------------------------------------------


def test_legionella_hold_passes_when_one_complete_day_reached_the_threshold() -> None:
    days = {TODAY - timedelta(days=offset): _day(offset) for offset in range(1, 8)}
    # 45 °C for most of day 2, 60 °C and more for twelve minutes of day 5.
    days[TODAY - timedelta(days=2)].dhw_bins[45] = 24 * 60
    hot = days[TODAY - timedelta(days=5)]
    hot.dhw_bins[60] = 5.0
    hot.dhw_bins[63] = 7.0

    result = legionella_hold(days, today=TODAY, temperature_c=60.0, hold_minutes=10.0)

    assert result.complete_days == 7
    assert result.reached is True
    assert result.best_day == (TODAY - timedelta(days=5)).isoformat()
    assert result.best_minutes == 12.0
    assert result.minutes_by_day[(TODAY - timedelta(days=2)).isoformat()] == 0.0
    # Today never counts.
    assert TODAY.isoformat() not in result.minutes_by_day


def test_legionella_hold_fails_a_week_without_the_threshold_and_stays_silent_on_few_days() -> None:
    days = {TODAY - timedelta(days=offset): _day(offset, bins={52: 24 * 60}) for offset in range(1, 8)}

    missed = legionella_hold(days, today=TODAY, temperature_c=60.0, hold_minutes=10.0)
    assert missed.reached is False
    assert missed.best_minutes == 0.0

    # A day with too little tank observation is not complete; five are needed.
    short = {day: record for day, record in days.items()}
    short[TODAY - timedelta(days=1)].dhw_hours = 12.0
    short[TODAY - timedelta(days=2)].dhw_hours = 19.9
    assert legionella_hold(short, today=TODAY, temperature_c=60.0, hold_minutes=10.0).complete_days == 5
    del short[TODAY - timedelta(days=3)]
    assert legionella_hold(short, today=TODAY, temperature_c=60.0, hold_minutes=10.0).reached is None


def test_outdoor_band_names_three_bands_and_the_unknown_case() -> None:
    assert outdoor_band(-5.0) == "below_0"
    assert outdoor_band(0.0) == "0_to_10"
    assert outdoor_band(9.99) == "0_to_10"
    assert outdoor_band(10.0) == "from_10"
    assert outdoor_band(None) == "unknown"


def _flag_day(starts: dict[str, int], minutes: dict[str, float], hours: float = 24.0) -> HistoryDay:
    return HistoryDay(
        observed_hours=hours, flag_starts=starts, flag_minutes=minutes, flag_hours={"booster_fault": hours}
    )


def test_fault_flag_frequency_names_the_flag_and_its_outdoor_bands() -> None:
    days = {TODAY - timedelta(days=offset): _flag_day({}, {}) for offset in range(1, 31)}
    days[TODAY - timedelta(days=3)] = _flag_day(
        {"fault_heat_source_pressure_switch": 1}, {"fault_heat_source_pressure_switch": 600}
    )
    days[TODAY - timedelta(days=12)] = _flag_day({"fault_heat_source_pressure_switch": 2}, {})
    days[TODAY - timedelta(days=20)] = _flag_day({"booster_fault": 1}, {"booster_fault": 120})
    means = {
        TODAY - timedelta(days=3): -2.0,
        TODAY - timedelta(days=12): 7.0,
        TODAY - timedelta(days=20): None,
    }

    result = fault_flag_frequency(days, today=TODAY, outdoor_means=means)

    assert result.observed_days == 30
    assert result.problem is True
    assert result.flags == {
        "fault_heat_source_pressure_switch": {
            "starts": 3,
            "minutes": 600.0,
            "bands": {"below_0": 1, "0_to_10": 2},
        },
        "booster_fault": {"starts": 1, "minutes": 120.0, "bands": {"unknown": 1}},
    }


def test_fault_flag_frequency_is_false_below_the_limit_and_silent_on_few_days() -> None:
    days = {TODAY - timedelta(days=offset): _flag_day({}, {}, hours=6.0) for offset in range(1, 31)}
    days[TODAY - timedelta(days=2)] = _flag_day({"booster_fault": 2}, {"booster_fault": 60})
    assert fault_flag_frequency(days, today=TODAY).problem is None  # six observed hours only

    for record in days.values():
        record.observed_hours = 12.0
        record.flag_hours["booster_fault"] = 12.0
    assert fault_flag_frequency(days, today=TODAY).problem is False
    assert fault_flag_frequency({}, today=TODAY).problem is None


# ----------------------------------------------------------------------
# Snapshot folding
# ----------------------------------------------------------------------


@pytest.mark.asyncio
async def test_process_snapshot_accumulates_minutes_starts_and_the_message() -> None:
    history = PlantHistory(SimpleNamespace(), "entry", lambda key: None, expected_poll_interval=600)
    # The first sample reconciles the flags: no start is counted from it.
    history.process_snapshot({"dhw_temp_top": 47.0, "fault_heat_source_circuit": False, "internal_message": 0}, now=T0)
    history.process_snapshot(
        {"dhw_temp_top": 47.9, "fault_heat_source_circuit": True, "internal_message": 302},
        now=T0 + timedelta(minutes=10),
    )
    history.process_snapshot(
        {"dhw_temp_top": -999.0, "fault_heat_source_circuit": True, "internal_message": 302},
        now=T0 + timedelta(minutes=30),
    )

    day = history.days[T0.date()]
    assert day.observed_hours == pytest.approx(0.5)
    assert day.dhw_hours == pytest.approx(0.5)  # the third interval still uses the second sample
    # The values of a sample count for the interval that ends with the next one:
    # ten minutes at 47.0 °C, then twenty at 47.9 °C; the flag is on from the second interval.
    assert day.dhw_bins[47] == pytest.approx(30.0)
    assert day.flag_minutes == {"fault_heat_source_circuit": 20.0}
    assert day.flag_hours == {"fault_heat_source_circuit": 0.5}
    assert day.flag_starts == {"fault_heat_source_circuit": 1}
    assert day.message_minutes == {"302": 20.0}
    # An unload flush persists all the latest samples, including those after the last scheduled save.
    await history.async_save()
    assert history._store.data["days"][T0.date().isoformat()]["t"][47] == 30.0


def test_process_snapshot_ignores_gaps_unused_registers_and_bad_values() -> None:
    history = PlantHistory(SimpleNamespace(), "entry", lambda key: None, expected_poll_interval=600)
    history.process_snapshot(
        {"dhw_temp_top": "n/a", "web_high_pressure_error": 1, "fault_heat_source_circuit": None}, now=T0
    )
    # Longer than the tolerated gap: nothing accumulates, and the flag state
    # of the earlier sample is kept, so the still-active flag is no new start.
    history.process_snapshot({"dhw_temp_top": 50.0, "web_high_pressure_error": 1}, now=T0 + timedelta(hours=2))
    history.process_snapshot(
        {"dhw_temp_top": 50.0, "web_high_pressure_error": 1}, now=T0 + timedelta(hours=2, minutes=10)
    )

    day = history.days[T0.date()]
    assert day.observed_hours == pytest.approx(1 / 6)
    assert day.dhw_hours == pytest.approx(1 / 6)
    assert day.flag_starts == {}
    assert "fault_heat_source_circuit" not in day.flag_hours  # None is no defined flag state
    assert day.flag_minutes == {"web_high_pressure_error": 10.0}

    unused_history = PlantHistory(SimpleNamespace(), "entry", lambda key: None, expected_poll_interval=600)
    unused_history.process_snapshot(
        {"dhw_temp_top": 50.0, "web_high_pressure_error": 1}, {"dhw_temp_top", "web_high_pressure_error"}, now=T0
    )
    unused_history.process_snapshot(
        {"dhw_temp_top": 50.0, "web_high_pressure_error": 1},
        {"dhw_temp_top", "web_high_pressure_error"},
        now=T0 + timedelta(minutes=1),
    )
    unused_day = unused_history.days[T0.date()]
    assert unused_day.dhw_hours == 0.0
    assert unused_day.flag_minutes == {}


def test_process_snapshot_splits_the_interval_at_midnight_and_prunes_old_days() -> None:
    # Local days, whatever zone the test machine or the stubbed Home Assistant uses.
    noon = dt_util.as_local(datetime(2026, 12, 20, 12, 0, tzinfo=UTC))
    late = noon.replace(hour=23, minute=45).astimezone(UTC)
    early = (noon.replace(hour=0, minute=15) + timedelta(days=1)).astimezone(UTC)
    history = _history({late: {"dhw_temp_top": 40.0}, early: {"dhw_temp_top": 40.0}})

    before = history.days[noon.date()]
    after = history.days[noon.date() + timedelta(days=1)]
    assert before.dhw_bins[40] == pytest.approx(15.0)
    assert after.dhw_bins[40] == pytest.approx(15.0)
    assert set(history.days) == {noon.date(), noon.date() + timedelta(days=1)}

    history.process_snapshot({"dhw_temp_top": 40.0}, now=datetime(2027, 3, 1, 12, 0, tzinfo=UTC))
    assert set(history.days) == {dt_util.as_local(datetime(2027, 3, 1, 12, 0, tzinfo=UTC)).date()}


def test_a_second_sample_at_the_same_moment_accumulates_nothing() -> None:
    history = _history({T0: {"dhw_temp_top": 40.0}, T0 + timedelta(minutes=1): {"dhw_temp_top": 40.0}})
    assert history.days[T0.date()].dhw_bins[40] == pytest.approx(1.0)
    history.process_snapshot({"dhw_temp_top": 40.0}, frozenset(), now=T0 + timedelta(minutes=1))
    assert history.days[T0.date()].dhw_bins[40] == pytest.approx(1.0)


def test_message_codes_are_bounded_per_day() -> None:
    samples = {T0 - timedelta(minutes=2): {"internal_message": 0}}
    for index in range(module._MAX_MESSAGE_CODES + 5):
        samples[T0 + timedelta(minutes=index)] = {"internal_message": 100 + index}
    history = _history(samples)

    codes = history.days[T0.date()].message_minutes
    assert len(codes) == module._MAX_MESSAGE_CODES
    assert "100" in codes and str(100 + module._MAX_MESSAGE_CODES) not in codes
    # A code already present keeps counting after the bound is reached; an
    # unknown code beyond the bound does not appear.
    history.process_snapshot({"internal_message": 100}, now=T0 + timedelta(minutes=36))
    history.process_snapshot({"internal_message": 500}, now=T0 + timedelta(minutes=37))
    assert codes["100"] == 1.0 + 1.0
    assert "500" not in codes
    # A message of 0 means "no message" and is not a code.
    history.process_snapshot({"internal_message": 0}, now=T0 + timedelta(minutes=38))
    history.process_snapshot({"internal_message": "x"}, now=T0 + timedelta(minutes=39))
    assert "0" not in codes and "-1" not in codes


# ----------------------------------------------------------------------
# Persistence
# ----------------------------------------------------------------------


@pytest.mark.asyncio
async def test_async_load_restores_days_and_skips_malformed_entries() -> None:
    history = PlantHistory(SimpleNamespace(), "entry", lambda key: None, expected_poll_interval=600)
    good = HistoryDay(
        observed_hours=20.0,
        dhw_hours=18.0,
        flag_starts={"booster_fault": 2},
        flag_minutes={"booster_fault": 600.0},
        flag_hours={"booster_fault": 18.0},
        message_minutes={"302": 60.0},
    )
    good.dhw_bins[55] = 300.0
    history._store.data = {
        "version": 1,
        "days": {
            "2026-12-24": good.to_dict(),
            "not-a-date": good.to_dict(),
            "2026-12-25": {"t": [1, 2, 3]},
            "2026-12-26": "nope",
            "2026-12-23": {**good.to_dict(), "fs": {"booster_fault": -4, 5: 1}, "fh": None, "o": "x", "t": ["a"] * 101},
        },
    }

    await history.async_load()

    restored = history.days[date(2026, 12, 24)]
    assert restored.dhw_hours == 18.0
    assert restored.dhw_bins[55] == 300.0
    assert restored.flag_starts == {"booster_fault": 2}
    assert restored.flag_minutes == {"booster_fault": 600.0}
    assert restored.message_minutes == {"302": 60.0}
    degraded = history.days[date(2026, 12, 23)]
    assert degraded.flag_starts == {}
    assert degraded.flag_hours == {}
    assert degraded.observed_hours == 0.0
    assert degraded.dhw_bins == [0.0] * 101
    assert set(history.days) == {date(2026, 12, 24), date(2026, 12, 23)}


@pytest.mark.asyncio
async def test_async_load_tolerates_an_empty_or_failing_store() -> None:
    history = PlantHistory(SimpleNamespace(), "entry", lambda key: None, expected_poll_interval=600)
    await history.async_load()
    assert history.days == {}

    history._store.data = {"version": 1, "days": ["nope"]}
    await history.async_load()
    assert history.days == {}

    class _Broken(type(history._store)):  # type: ignore[misc]
        async def async_load(self) -> None:
            raise OSError("disk")

    history._store.__class__ = _Broken
    await history.async_load()
    assert history.days == {}


def test_history_methods_evaluate_their_own_days() -> None:
    history = PlantHistory(SimpleNamespace(), "entry", lambda key: None, expected_poll_interval=600)
    history._days[TODAY - timedelta(days=1)] = _flag_day({"booster_fault": 3}, {}, hours=24.0)
    assert set(history.days) == {TODAY - timedelta(days=1)}

    assert history.legionella_hold(today=TODAY, temperature_c=60.0, hold_minutes=10.0).complete_days == 0
    result = history.fault_flag_frequency(today=TODAY, outdoor_means={})
    assert result.observed_days == 1
    assert result.problem is None


def test_fault_flag_keys_exclude_the_aggregate_alarm() -> None:
    assert "hp_sum_alarm" not in FAULT_FLAG_KEYS
    assert "internal_message" not in FAULT_FLAG_KEYS
    assert len(FAULT_FLAG_KEYS) == 10


def test_process_snapshot_dated_the_sample_itself_when_no_moment_is_given() -> None:
    history = PlantHistory(SimpleNamespace(), "entry", lambda key: None, expected_poll_interval=600)
    history.process_snapshot({"dhw_temp_top": 50.0})  # the wall clock stands in
    assert set(history.days) == {dt_util.as_local(datetime.now(UTC)).date()}


def test_stored_values_reject_negative_non_finite_and_boolean_entries() -> None:
    assert module._finite(-1.0) is None
    assert module._finite(float("inf")) is None
    assert module._finite(float("nan")) is None
    assert module._finite(True) is None
    assert module._finite("5") is None
    assert module._finite(5) == 5.0
    assert module._stored_minutes(None) == {}
    assert module._stored_counts({"a": 2.7, "b": -1, 3: 4}) == {"a": 2}


def test_a_register_whose_binary_state_cannot_be_decoded_is_no_flag_sample() -> None:
    class _BrokenRegister:
        @property
        def sentinel_values(self) -> set[int]:
            raise ValueError("unsupported metadata")

    history = PlantHistory(SimpleNamespace(), "entry", lambda key: _BrokenRegister(), expected_poll_interval=600)
    history.process_snapshot({"booster_fault": 1, "dhw_temp_top": 50.0}, now=T0)
    history.process_snapshot({"booster_fault": 1, "dhw_temp_top": 50.0}, now=T0 + timedelta(minutes=5))

    day = history.days[T0.date()]
    assert day.flag_hours == {}
    assert day.flag_minutes == {}
    assert day.dhw_bins[50] == pytest.approx(5.0)


def test_a_temperature_above_the_band_range_is_no_tank_sample() -> None:
    history = _history(
        {
            T0: {"dhw_temp_top": 101.0},
            T0 + timedelta(minutes=5): {"dhw_temp_top": 55.0},
            T0 + timedelta(minutes=10): {"dhw_temp_top": 55.0},
        }
    )

    day = history.days[T0.date()]
    assert day.observed_hours == pytest.approx(11 / 60)
    assert day.dhw_hours == pytest.approx(5 / 60)  # only the interval that starts at 55 °C
    assert day.dhw_bins[55] == pytest.approx(5.0)
    assert day.dhw_bins[100] == 0.0


def test_fault_frequency_needs_observed_flags_not_only_snapshots() -> None:
    days = {TODAY - timedelta(days=i): HistoryDay(observed_hours=24) for i in range(1, 31)}
    result = fault_flag_frequency(days, today=TODAY)
    assert result.problem is None
    assert result.flag_observed_days == {}
    for i, record in enumerate(days.values()):
        if i < 10:
            record.flag_hours["booster_fault"] = 12
    result = fault_flag_frequency(days, today=TODAY)
    assert result.problem is False
    assert result.flag_observed_days == {"booster_fault": 10}
    days[TODAY - timedelta(days=1)].flag_hours["web_high_pressure_error"] = 1
    assert fault_flag_frequency(days, today=TODAY).problem is None
    days[TODAY - timedelta(days=1)].flag_starts["booster_fault"] = 3
    assert fault_flag_frequency(days, today=TODAY).problem is True


def test_frequent_polling_does_not_indefinitely_defer_storage(monkeypatch) -> None:
    time_now = 0.0
    monkeypatch.setattr(module, "time", SimpleNamespace(monotonic=lambda: time_now))
    history = PlantHistory(SimpleNamespace(), "entry", lambda _: None, expected_poll_interval=10)
    history._store.async_delay_save = Mock()
    for i in range(13):
        time_now = float(10 * i)
        history.process_snapshot({"dhw_temp_top": 60.0}, now=T0 + timedelta(seconds=10 * i))
    assert history._store.async_delay_save.call_count == 2
    for call in history._store.async_delay_save.call_args_list:
        assert call.args[1] == module._STORAGE_SAVE_DELAY
    assert module._STORAGE_SAVE_THROTTLE > module._STORAGE_SAVE_DELAY
    assert history._store.async_delay_save.call_args.args[0]()["days"][T0.date().isoformat()]["t"][60] == 2.0
