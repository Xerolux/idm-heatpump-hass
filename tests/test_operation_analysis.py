"""Tests for restart-safe compressor and operating-mode analysis."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Any

import pytest
from idm_heatpump import DataType, RegisterDef

from custom_components.idm_heatpump import operation_analysis as module
from custom_components.idm_heatpump.operation_analysis import OperationAnalysis


class FakeStore:
    """In-memory Home Assistant Store replacement."""

    def __init__(self, loaded: dict[str, Any] | None = None) -> None:
        self.loaded = loaded
        self.saved: dict[str, Any] | None = None
        self._delayed: Callable[[], dict[str, Any]] | None = None
        self.scheduled = 0

    @property
    def delayed(self) -> dict[str, Any] | None:
        return self._delayed() if self._delayed is not None else None

    async def async_load(self) -> dict[str, Any] | None:
        return self.loaded

    async def async_save(self, data: dict[str, Any]) -> None:
        self.saved = data

    def async_delay_save(self, data_func, delay: float) -> None:
        assert delay > 0
        self.scheduled += 1
        self._delayed = data_func


def _registers() -> dict[str, RegisterDef]:
    registers = {
        f"compressor_status_{index}": RegisterDef(
            address=1099 + index,
            datatype=DataType.UCHAR,
            name=f"compressor_status_{index}",
            binary=True,
        )
        for index in range(1, 5)
    }
    registers["hp_operating_mode"] = RegisterDef(
        address=1090,
        datatype=DataType.UCHAR,
        name="hp_operating_mode",
        enum_options={0: "Standby", 1: "Heating", 2: "Cooling", 4: "DHW", 8: "Defrost"},
    )
    registers["hp_sum_alarm"] = RegisterDef(
        address=1091,
        datatype=DataType.UCHAR,
        name="hp_sum_alarm",
        binary=True,
    )
    registers["dhw_demand"] = RegisterDef(
        address=1093,
        datatype=DataType.UCHAR,
        name="dhw_demand",
        binary=True,
    )
    registers["dhw_temp_top"] = RegisterDef(
        address=1014,
        datatype=DataType.FLOAT,
        name="dhw_temp_top",
    )
    registers["dhw_charge_off_temp"] = RegisterDef(
        address=1034,
        datatype=DataType.UCHAR,
        name="dhw_charge_off_temp",
    )
    return registers


def _analysis(
    monkeypatch,
    *,
    loaded: dict[str, Any] | None = None,
    expected_poll_interval: float = 10,
) -> tuple[OperationAnalysis, FakeStore]:
    fake_store = FakeStore(loaded)
    monkeypatch.setattr(module, "Store", lambda *args, **kwargs: fake_store)
    registers = _registers()
    analysis = OperationAnalysis(
        object(),
        "entry",
        registers.get,
        short_cycle_minutes=15,
        expected_poll_interval=expected_poll_interval,
    )
    return analysis, fake_store


def _dhw_analysis(
    monkeypatch,
    *,
    loaded: dict[str, Any] | None = None,
) -> tuple[OperationAnalysis, FakeStore]:
    """Analysis with a ten-minute poll cadence, as a DHW charge cycle sees it (#713)."""
    return _analysis(monkeypatch, loaded=loaded, expected_poll_interval=600)


def _snapshot(*, compressor: int = 0, mode: int = 0) -> dict[str, int]:
    return {
        "compressor_status_1": compressor,
        "compressor_status_2": 0,
        "compressor_status_3": 0,
        "compressor_status_4": 0,
        "hp_operating_mode": mode,
    }


def _dhw_snapshot(*, demand: int, top: float = 48.0, charge_off: float = 50.0) -> dict[str, Any]:
    """One snapshot of a Navigator-10 style plant with charge hysteresis (#713)."""
    return {
        **_snapshot(mode=4 if demand else 0),
        "dhw_demand": demand,
        "dhw_temp_top": top,
        "dhw_charge_off_temp": charge_off,
    }


@pytest.mark.asyncio
async def test_alarm_edges_persist_and_restart_reconciles_without_false_event(monkeypatch) -> None:
    analysis, store = _analysis(monkeypatch)
    assert analysis.supports_alarm is True
    now = datetime(2026, 9, 17, 8, tzinfo=UTC)
    analysis.process_snapshot({**_snapshot(), "hp_sum_alarm": 0}, set(), now=now)
    for minute, value in enumerate((1, 1, 0, 1, 0, 1), start=1):
        analysis.process_snapshot({**_snapshot(), "hp_sum_alarm": value}, set(), now=now + timedelta(minutes=minute))
    assert analysis.total_alarm_starts == 3
    assert analysis.alarm_starts_last_days(7, now + timedelta(minutes=6)) == 3
    assert store.delayed is not None

    restarted, _ = _analysis(monkeypatch, loaded=store.delayed)
    await restarted.async_load()
    restarted.process_snapshot({**_snapshot(), "hp_sum_alarm": 1}, set(), now=now + timedelta(minutes=7))
    assert restarted.total_alarm_starts == 3
    restarted.process_snapshot({**_snapshot(), "hp_sum_alarm": 0}, set(), now=now + timedelta(minutes=8))
    restarted.process_snapshot({**_snapshot(), "hp_sum_alarm": 1}, set(), now=now + timedelta(minutes=9))
    assert restarted.total_alarm_starts == 4


@pytest.mark.asyncio
async def test_first_snapshot_establishes_baseline_without_counting(monkeypatch) -> None:
    analysis, _store = _analysis(monkeypatch)
    await analysis.async_load()
    now = datetime(2026, 7, 20, 8, 0, tzinfo=UTC)

    analysis.process_snapshot(_snapshot(compressor=1, mode=1), set(), now=now)

    assert analysis.total_compressor_starts == 0
    assert analysis.last_compressor_start is None
    assert analysis.current_cycle_started == now


@pytest.mark.asyncio
async def test_observed_off_to_on_edge_counts_one_start(monkeypatch) -> None:
    analysis, store = _analysis(monkeypatch)
    await analysis.async_load()
    start = datetime(2026, 7, 20, 8, 0, tzinfo=UTC)
    analysis.process_snapshot(_snapshot(), set(), now=start)

    analysis.process_snapshot(
        _snapshot(compressor=1, mode=1),
        set(),
        now=start + timedelta(seconds=10),
    )

    assert analysis.total_compressor_starts == 1
    assert analysis.compressor_starts_today(start + timedelta(seconds=10)) == 1
    assert analysis.compressor_starts_last_hours(2, start + timedelta(seconds=10)) == 1
    assert store.delayed is not None


@pytest.mark.asyncio
async def test_restart_reconciliation_does_not_invent_start(monkeypatch) -> None:
    loaded = {
        "total_compressor_starts": 7,
        "compressor_on": False,
        "defrost_on": False,
        "compressor_start_events": [],
        "defrost_start_events": [],
    }
    analysis, _store = _analysis(monkeypatch, loaded=loaded)
    await analysis.async_load()
    now = datetime(2026, 7, 20, 8, 0, tzinfo=UTC)

    analysis.process_snapshot(_snapshot(compressor=1, mode=1), set(), now=now)

    assert analysis.total_compressor_starts == 7
    assert analysis.last_compressor_start is None
    assert analysis.current_cycle_started == now


@pytest.mark.asyncio
async def test_continuing_cycle_survives_restart(monkeypatch) -> None:
    started = datetime(2026, 7, 20, 7, 45, tzinfo=UTC)
    loaded = {
        "compressor_on": True,
        "defrost_on": False,
        "current_cycle_started": started.isoformat(),
        "compressor_start_events": [],
        "defrost_start_events": [],
    }
    analysis, _store = _analysis(monkeypatch, loaded=loaded)
    await analysis.async_load()

    analysis.process_snapshot(
        _snapshot(compressor=1, mode=1),
        set(),
        now=started + timedelta(minutes=15),
    )

    assert analysis.current_cycle_started == started
    assert analysis.current_cycle_minutes(started + timedelta(minutes=15)) == 15.0


@pytest.mark.asyncio
async def test_completed_cycles_feed_last_and_average_duration(monkeypatch) -> None:
    analysis, _store = _analysis(monkeypatch)
    await analysis.async_load()
    start = datetime(2026, 7, 20, 8, 0, tzinfo=UTC)
    analysis.process_snapshot(_snapshot(), set(), now=start)
    analysis.process_snapshot(_snapshot(compressor=1, mode=1), set(), now=start + timedelta(minutes=1))
    analysis.process_snapshot(_snapshot(), set(), now=start + timedelta(minutes=11))
    analysis.process_snapshot(_snapshot(compressor=1, mode=1), set(), now=start + timedelta(minutes=20))
    analysis.process_snapshot(_snapshot(), set(), now=start + timedelta(minutes=40))

    assert analysis.last_cycle_duration == 20 * 60
    assert analysis.average_cycle_minutes() == 15.0
    assert analysis.last_cycle_was_short is False


@pytest.mark.asyncio
async def test_short_cycle_warning_uses_configured_threshold(monkeypatch) -> None:
    analysis, _store = _analysis(monkeypatch)
    await analysis.async_load()
    start = datetime(2026, 7, 20, 8, 0, tzinfo=UTC)
    analysis.process_snapshot(_snapshot(), set(), now=start)
    analysis.process_snapshot(_snapshot(compressor=1, mode=1), set(), now=start + timedelta(minutes=1))
    analysis.process_snapshot(_snapshot(), set(), now=start + timedelta(minutes=10))

    assert analysis.last_cycle_duration == 9 * 60
    assert analysis.last_cycle_was_short is True


@pytest.mark.asyncio
async def test_defrost_false_to_true_edge_counts_once(monkeypatch) -> None:
    analysis, _store = _analysis(monkeypatch)
    await analysis.async_load()
    start = datetime(2026, 7, 20, 8, 0, tzinfo=UTC)
    analysis.process_snapshot(_snapshot(mode=1), set(), now=start)
    analysis.process_snapshot(_snapshot(mode=8), set(), now=start + timedelta(minutes=1))
    analysis.process_snapshot(_snapshot(mode=8), set(), now=start + timedelta(minutes=2))

    assert analysis.total_defrost_starts == 1
    assert analysis.defrost_starts_today(start + timedelta(minutes=2)) == 1
    assert analysis.last_defrost_start == start + timedelta(minutes=1)


@pytest.mark.asyncio
async def test_defrost_run_is_not_a_compressor_cycle(monkeypatch) -> None:
    """Replay a Navigator 10 defrost as recorded in the field (#757).

    The compressor status drops when the defrost starts, runs for about five
    minutes in defrost and drops again before heating resumes. Only the two
    heating runs are cycles; the defrost run belongs to the defrost counters.
    """
    analysis, _store = _analysis(monkeypatch)
    await analysis.async_load()
    start = datetime(2026, 11, 27, 15, 37, tzinfo=UTC)
    defrost = start + timedelta(minutes=96)
    analysis.process_snapshot(_snapshot(mode=1), set(), now=start)
    analysis.process_snapshot(_snapshot(compressor=1, mode=1), set(), now=start + timedelta(minutes=1))

    # The defrost starts: the heating cycle ends, the compressor restarts in defrost.
    analysis.process_snapshot(_snapshot(mode=8), set(), now=defrost)
    analysis.process_snapshot(_snapshot(compressor=1, mode=8), set(), now=defrost + timedelta(seconds=63))
    assert analysis.total_compressor_starts == 1
    assert analysis.current_cycle_minutes(defrost + timedelta(minutes=2, seconds=63)) == 0.0

    # The defrost ends and heating resumes.
    analysis.process_snapshot(_snapshot(mode=1), set(), now=defrost + timedelta(minutes=6, seconds=7))
    analysis.process_snapshot(_snapshot(compressor=1, mode=1), set(), now=defrost + timedelta(minutes=9, seconds=21))

    assert analysis.total_compressor_starts == 2
    assert analysis.total_defrost_starts == 1
    assert analysis.completed_cycle_durations == [95 * 60]
    assert analysis.last_cycle_duration == 95 * 60
    assert analysis.last_cycle_was_short is False
    assert analysis.current_cycle_minutes(defrost + timedelta(minutes=19, seconds=21)) == 10.0


@pytest.mark.asyncio
async def test_restart_during_a_defrost_run_does_not_invent_a_cycle(monkeypatch) -> None:
    """A defrost run in progress at startup is still no cycle when it ends."""
    loaded = {
        "compressor_on": True,
        "defrost_on": True,
        "compressor_start_events": [],
        "defrost_start_events": [],
        "cycle_accounting": 2,
    }
    analysis, _store = _analysis(monkeypatch, loaded=loaded)
    await analysis.async_load()
    now = datetime(2026, 11, 27, 15, 40, tzinfo=UTC)
    analysis.process_snapshot(_snapshot(compressor=1, mode=8), set(), now=now)
    analysis.process_snapshot(_snapshot(mode=1), set(), now=now + timedelta(minutes=3))

    assert analysis.total_compressor_starts == 0
    assert analysis.completed_cycle_durations == []
    assert analysis.last_cycle_duration is None
    assert analysis.last_cycle_was_short is None


@pytest.mark.asyncio
async def test_run_continuing_from_defrost_becomes_a_cycle_without_a_start(monkeypatch) -> None:
    """A unit that keeps the compressor running from the defrost into heating."""
    analysis, _store = _analysis(monkeypatch)
    await analysis.async_load()
    start = datetime(2026, 11, 27, 15, 37, tzinfo=UTC)
    analysis.process_snapshot(_snapshot(mode=1), set(), now=start)
    analysis.process_snapshot(_snapshot(compressor=1, mode=8), set(), now=start + timedelta(seconds=60))

    heating = start + timedelta(minutes=6)
    analysis.process_snapshot(_snapshot(compressor=1, mode=1), set(), now=heating)
    assert analysis.current_cycle_minutes(heating) == 0.0
    analysis.process_snapshot(_snapshot(compressor=1, mode=1), set(), now=heating + timedelta(minutes=1))
    assert analysis.current_cycle_minutes(heating + timedelta(minutes=1)) == 1.0
    analysis.process_snapshot(_snapshot(mode=1), set(), now=heating + timedelta(minutes=40))

    assert analysis.total_compressor_starts == 0
    assert analysis.last_compressor_start is None
    assert analysis.completed_cycle_durations == [40 * 60]
    assert analysis.last_cycle_was_short is False


@pytest.mark.asyncio
async def test_stop_right_after_the_defrost_leaves_no_cycle(monkeypatch) -> None:
    """The mode can leave Defrost one sample before the controller stops the compressor."""
    analysis, _store = _analysis(monkeypatch)
    await analysis.async_load()
    start = datetime(2026, 11, 27, 15, 37, tzinfo=UTC)
    analysis.process_snapshot(_snapshot(mode=1), set(), now=start)
    analysis.process_snapshot(_snapshot(compressor=1, mode=8), set(), now=start + timedelta(seconds=60))
    left = start + timedelta(minutes=6)
    analysis.process_snapshot(_snapshot(compressor=1, mode=1), set(), now=left)
    analysis.process_snapshot(_snapshot(mode=1), set(), now=left + timedelta(seconds=6))

    assert analysis.completed_cycle_durations == []
    assert analysis.last_cycle_duration is None


@pytest.mark.asyncio
async def test_mode_flicker_back_into_defrost_does_not_start_a_cycle(monkeypatch) -> None:
    """A mode reading that dips out of Defrost and back must not open the delay window."""
    analysis, _store = _analysis(monkeypatch)
    await analysis.async_load()
    start = datetime(2026, 11, 27, 15, 37, tzinfo=UTC)
    analysis.process_snapshot(_snapshot(mode=1), set(), now=start)
    analysis.process_snapshot(_snapshot(compressor=1, mode=8), set(), now=start + timedelta(seconds=10))

    flicker = start + timedelta(minutes=6, seconds=10)
    analysis.process_snapshot(_snapshot(compressor=1, mode=1), set(), now=flicker)
    analysis.process_snapshot(_snapshot(compressor=1, mode=8), set(), now=flicker + timedelta(seconds=10))
    left = flicker + timedelta(minutes=1, seconds=20)
    analysis.process_snapshot(_snapshot(compressor=1, mode=1), set(), now=left)
    analysis.process_snapshot(_snapshot(compressor=1, mode=1), set(), now=left + timedelta(seconds=30))
    assert analysis.current_cycle_minutes(left + timedelta(seconds=30)) == 0.0
    analysis.process_snapshot(_snapshot(mode=1), set(), now=left + timedelta(seconds=50))

    assert analysis.completed_cycle_durations == []
    assert analysis.last_cycle_duration is None


@pytest.mark.asyncio
async def test_cycle_running_into_a_restart_during_defrost_keeps_its_start(monkeypatch) -> None:
    """A tracked heating cycle survives a restart that lands inside a defrost."""
    started = datetime(2026, 11, 27, 15, 38, tzinfo=UTC)
    loaded = {
        "compressor_on": True,
        "defrost_on": False,
        "current_cycle_started": started.isoformat(),
        "compressor_start_events": [],
        "defrost_start_events": [],
        "cycle_accounting": 2,
    }
    analysis, _store = _analysis(monkeypatch, loaded=loaded)
    await analysis.async_load()
    defrost = datetime(2026, 11, 27, 15, 50, tzinfo=UTC)
    analysis.process_snapshot(_snapshot(compressor=1, mode=8), set(), now=defrost)
    analysis.process_snapshot(_snapshot(mode=1), set(), now=defrost + timedelta(minutes=5))

    assert analysis.total_compressor_starts == 0
    assert analysis.completed_cycle_durations == [17 * 60]


@pytest.mark.asyncio
async def test_legacy_cycle_history_is_discarded_once(monkeypatch) -> None:
    """Durations recorded before #757 include defrost runs and cannot be told apart."""
    loaded = {
        "total_compressor_starts": 871,
        "compressor_on": False,
        "compressor_start_events": [],
        "defrost_start_events": [],
        "completed_cycle_durations": [300.0, 5400.0],
        "last_cycle_duration": 306.0,
        "last_cycle_ended": "2026-11-27T16:29:52+00:00",
    }
    analysis, store = _analysis(monkeypatch, loaded=loaded)
    await analysis.async_load()

    assert analysis.total_compressor_starts == 871
    assert analysis.completed_cycle_durations == []
    assert analysis.last_cycle_duration is None
    assert analysis.last_cycle_ended is None
    assert analysis.last_cycle_was_short is None

    await analysis.async_save()
    assert store.saved is not None
    assert store.saved["cycle_accounting"] == 2


@pytest.mark.asyncio
async def test_cycle_records_without_the_accounting_gate_are_not_restored(monkeypatch) -> None:
    """Records from a store without the #757 accounting version restore none."""
    loaded = {
        "cycle_accounting": 1,
        # Recent, so the real-clock pruning on reload is not what keeps it out.
        "completed_cycle_records": [[(module._utcnow() - timedelta(hours=1)).timestamp(), 300.0]],
        "completed_cycle_durations": [300.0],
    }
    analysis, _store = _analysis(monkeypatch, loaded=loaded)
    await analysis.async_load()

    assert analysis.completed_cycle_records == []
    assert analysis.cycle_records() == []


@pytest.mark.asyncio
async def test_long_communication_gap_is_not_assigned_to_previous_mode(monkeypatch) -> None:
    analysis, _store = _analysis(monkeypatch)
    await analysis.async_load()
    start = datetime(2026, 7, 20, 8, 0, tzinfo=UTC)
    analysis.process_snapshot(_snapshot(mode=1), set(), now=start)
    analysis.process_snapshot(_snapshot(mode=1), set(), now=start + timedelta(seconds=10))
    analysis.process_snapshot(_snapshot(mode=4), set(), now=start + timedelta(minutes=5))
    analysis.process_snapshot(_snapshot(mode=4), set(), now=start + timedelta(minutes=5, seconds=10))

    assert analysis.mode_durations["heating"] == 10
    assert analysis.mode_durations["dhw"] == 10
    assert analysis.operating_share("heating") == 50.0
    assert analysis.operating_share("dhw") == 50.0


@pytest.mark.asyncio
async def test_unused_sources_do_not_change_state(monkeypatch) -> None:
    analysis, _store = _analysis(monkeypatch)
    await analysis.async_load()
    now = datetime(2026, 7, 20, 8, 0, tzinfo=UTC)

    analysis.process_snapshot(
        _snapshot(compressor=1, mode=8),
        {"compressor_status_1", "hp_operating_mode"},
        now=now,
    )

    assert analysis.total_compressor_starts == 0
    assert analysis.total_defrost_starts == 0
    assert analysis.current_cycle_started is None


@pytest.mark.asyncio
async def test_any_compressor_stage_marks_aggregate_running(monkeypatch) -> None:
    analysis, _store = _analysis(monkeypatch)
    await analysis.async_load()
    start = datetime(2026, 7, 20, 8, 0, tzinfo=UTC)
    analysis.process_snapshot(_snapshot(), set(), now=start)
    data = _snapshot()
    data["compressor_status_3"] = 1

    analysis.process_snapshot(data, set(), now=start + timedelta(seconds=10))

    assert analysis.total_compressor_starts == 1


@pytest.mark.asyncio
async def test_async_save_serializes_observations(monkeypatch) -> None:
    analysis, store = _analysis(monkeypatch)
    await analysis.async_load()
    now = datetime(2026, 7, 20, 8, 0, tzinfo=UTC)
    analysis.process_snapshot(_snapshot(), set(), now=now)

    await analysis.async_save()

    assert store.saved is not None
    assert store.saved["total_compressor_starts"] == 0
    assert store.saved["compressor_on"] is False


@pytest.mark.asyncio
async def test_malformed_persisted_counts_are_reset_safely(monkeypatch) -> None:
    analysis, _store = _analysis(
        monkeypatch,
        loaded={
            "total_compressor_starts": "broken",
            "total_defrost_starts": None,
        },
    )

    await analysis.async_load()

    assert analysis.total_compressor_starts == 0
    assert analysis.total_defrost_starts == 0


@pytest.mark.asyncio
async def test_current_cycle_duration_is_zero_while_reconciled_off(monkeypatch) -> None:
    analysis, _store = _analysis(monkeypatch)
    await analysis.async_load()
    now = datetime(2026, 7, 20, 8, 0, tzinfo=UTC)

    analysis.process_snapshot(_snapshot(), set(), now=now)

    assert analysis.current_cycle_minutes(now) == 0.0


def test_short_cycle_threshold_is_clamped(monkeypatch) -> None:
    fake_store = FakeStore()
    monkeypatch.setattr(module, "Store", lambda *args, **kwargs: fake_store)
    analysis = OperationAnalysis(
        object(),
        "entry",
        _registers().get,
        short_cycle_minutes=999,
        expected_poll_interval=10,
    )

    assert analysis.short_cycle_minutes == 60


@pytest.mark.asyncio
async def test_persisted_values_are_validated(monkeypatch) -> None:
    """Restored state is untrusted: broken values must not corrupt the counters."""
    loaded = {
        "total_compressor_starts": True,  # a bool is not a counter
        "cycle_accounting": 2,
        "completed_cycle_durations": [120.0, "nonsense", -5, float("inf"), 240.0],
        "mode_durations": {"heating": 600.0, "cooling": "nope", "unknown_mode": 10.0},
        "last_compressor_start": "not-a-timestamp",
        "last_defrost_start": "2026-07-20T08:00:00",
    }
    analysis, _store = _analysis(monkeypatch, loaded=loaded)

    await analysis.async_load()

    assert analysis.total_compressor_starts == 0
    assert analysis.completed_cycle_durations == [120.0, 240.0]
    assert analysis.mode_durations["heating"] == 600.0
    assert analysis.mode_durations["cooling"] == 0.0
    assert "unknown_mode" not in analysis.mode_durations
    assert analysis.last_compressor_start is None
    assert analysis.last_defrost_start == datetime(2026, 7, 20, 8, 0, tzinfo=UTC)


@pytest.mark.asyncio
async def test_an_unreadable_store_keeps_the_analysis_empty(monkeypatch) -> None:
    class _BrokenStore(FakeStore):
        async def async_load(self):
            raise RuntimeError("store is corrupt")

    monkeypatch.setattr(module, "Store", lambda *args, **kwargs: _BrokenStore())
    registers = _registers()
    analysis = OperationAnalysis(object(), "entry", registers.get, short_cycle_minutes=15, expected_poll_interval=10)

    await analysis.async_load()

    assert analysis.total_compressor_starts == 0


@pytest.mark.asyncio
async def test_non_dict_state_is_ignored(monkeypatch) -> None:
    analysis, _store = _analysis(monkeypatch, loaded=["not", "a", "dict"])  # type: ignore[arg-type]

    await analysis.async_load()

    assert analysis.total_compressor_starts == 0


def test_source_capabilities_follow_the_register_map(monkeypatch) -> None:
    registers = _registers()
    with_sources = OperationAnalysis(
        object(), "entry", registers.get, short_cycle_minutes=15, expected_poll_interval=10
    )
    without_sources = OperationAnalysis(
        object(), "entry", lambda name: None, short_cycle_minutes=15, expected_poll_interval=10
    )

    assert with_sources.supports_compressor is True
    assert with_sources.supports_operating_mode is True
    assert without_sources.supports_compressor is False
    assert without_sources.supports_operating_mode is False


@pytest.mark.asyncio
async def test_unusable_samples_pause_the_accounting(monkeypatch) -> None:
    analysis, _store = _analysis(monkeypatch)
    await analysis.async_load()
    start = datetime(2026, 7, 20, 8, 0, tzinfo=UTC)
    analysis.process_snapshot(_snapshot(compressor=1, mode=1), set(), now=start)

    # A snapshot whose compressor and mode values are missing keeps the previous
    # state instead of inventing an off edge or a mode interval.
    analysis.process_snapshot(
        {"compressor_status_1": None, "hp_operating_mode": None},
        set(),
        now=start + timedelta(seconds=10),
    )

    assert analysis.total_compressor_starts == 0
    assert analysis._last_mode is None


def test_derived_values_are_none_without_data(monkeypatch) -> None:
    registers = _registers()
    analysis = OperationAnalysis(object(), "entry", registers.get, short_cycle_minutes=15, expected_poll_interval=10)

    assert analysis.current_cycle_minutes() is None
    assert analysis.average_cycle_minutes() is None
    assert analysis.minutes_since_last_defrost() is None
    assert analysis.operating_share("nonexistent_mode") is None
    assert analysis.operating_share("heating") is None
    assert analysis.last_cycle_was_short is None


def test_defrost_age_and_operating_share_are_rounded(monkeypatch) -> None:
    registers = _registers()
    analysis = OperationAnalysis(object(), "entry", registers.get, short_cycle_minutes=15, expected_poll_interval=10)
    now = datetime(2026, 7, 20, 9, 0, tzinfo=UTC)
    analysis.last_defrost_start = now - timedelta(minutes=42, seconds=30)
    analysis.mode_durations["heating"] = 300.0
    analysis.mode_durations["cooling"] = 100.0

    assert analysis.minutes_since_last_defrost(now) == 42.5
    assert analysis.operating_share("heating") == 75.0


def test_value_helpers_reject_unusable_input() -> None:
    assert module._parse_datetime("not-a-timestamp") is None
    naive = module._parse_datetime("2026-07-20T08:00:00")
    assert naive is not None and naive.tzinfo is UTC
    assert module._finite_non_negative(-1) is None
    assert module._finite_non_negative(float("nan")) is None
    assert module._finite_non_negative(float("inf")) is None
    assert module._finite_non_negative(3.5) == 3.5
    assert module._non_negative_int(True) == 0


def test_current_defrost_minutes_reports_the_observed_cycle(monkeypatch) -> None:
    analysis, _store = _analysis(monkeypatch)

    # Before the first mode snapshot the defrost state is undecidable, not zero.
    assert analysis.current_defrost_minutes() is None

    now = datetime(2026, 7, 20, 8, 0, tzinfo=UTC)
    # First mode snapshot only reconciles: defrost is off afterwards.
    analysis.process_snapshot(_snapshot(mode=1), set(), now=now)
    assert analysis.current_defrost_minutes(now=now) == 0.0

    # The observed off -> defrost edge starts the clock.
    analysis.process_snapshot(_snapshot(mode=8), set(), now=now + timedelta(minutes=10))
    assert analysis.last_defrost_start == now + timedelta(minutes=10)
    assert analysis.current_defrost_minutes(now=now + timedelta(minutes=40)) == 30.0
    # Never negative, even when queried with an earlier timestamp.
    assert analysis.current_defrost_minutes(now=now) == 0.0

    # Leaving defrost reconciles again: the cycle is over, so zero, not None.
    analysis.process_snapshot(_snapshot(mode=1), set(), now=now + timedelta(minutes=45))
    assert analysis.current_defrost_minutes(now=now + timedelta(minutes=50)) == 0.0


@pytest.mark.asyncio
async def test_dhw_charge_outcome_follows_the_switch_off_temperature(monkeypatch) -> None:
    """A completed charge is judged against dhw_charge_off_temp, not dhw_setpoint (#713)."""
    analysis, store = _dhw_analysis(monkeypatch)
    await analysis.async_load()
    now = datetime(2026, 11, 16, 5, 0, tzinfo=UTC)

    # First observation reconciles: a running charge starts at the first sample.
    analysis.process_snapshot(_dhw_snapshot(demand=0, top=49.9), set(), now=now)
    analysis.process_snapshot(_dhw_snapshot(demand=1, top=46.2), set(), now=now + timedelta(minutes=10))
    assert analysis.dhw_charge_minutes(now + timedelta(minutes=10)) == 0.0
    analysis.process_snapshot(_dhw_snapshot(demand=1, top=49.4), set(), now=now + timedelta(minutes=40))
    assert analysis.dhw_charge_minutes(now + timedelta(minutes=40)) == 30.0
    # Demand clears with the tank above the switch-off temperature: success.
    analysis.process_snapshot(_dhw_snapshot(demand=0, top=50.1), set(), now=now + timedelta(minutes=45))

    assert analysis.last_dhw_charge_reached_target is True
    assert analysis.last_dhw_charge_ended == now + timedelta(minutes=45)
    assert analysis.dhw_consecutive_charge_failures == 0
    assert analysis.dhw_charge_minutes(now + timedelta(minutes=45)) == 0.0
    assert store.delayed is not None


@pytest.mark.asyncio
async def test_dhw_charge_failures_accumulate_and_reset(monkeypatch) -> None:
    analysis, _store = _dhw_analysis(monkeypatch)
    await analysis.async_load()
    now = datetime(2026, 11, 16, 5, 0, tzinfo=UTC)

    analysis.process_snapshot(_dhw_snapshot(demand=0, top=47.9), set(), now=now)
    # First failed charge: peak 47.9 never reaches 50 - 1.0.
    analysis.process_snapshot(_dhw_snapshot(demand=1, top=46.4), set(), now=now + timedelta(minutes=5))
    analysis.process_snapshot(_dhw_snapshot(demand=0, top=47.1), set(), now=now + timedelta(minutes=35))
    assert analysis.last_dhw_charge_reached_target is False
    assert analysis.dhw_consecutive_charge_failures == 1
    # Second failed charge: two in a row.
    analysis.process_snapshot(_dhw_snapshot(demand=1, top=45.8), set(), now=now + timedelta(minutes=40))
    analysis.process_snapshot(_dhw_snapshot(demand=0, top=46.9), set(), now=now + timedelta(minutes=70))
    assert analysis.dhw_consecutive_charge_failures == 2
    # A successful charge clears the streak.
    analysis.process_snapshot(_dhw_snapshot(demand=1, top=46.1), set(), now=now + timedelta(minutes=75))
    analysis.process_snapshot(_dhw_snapshot(demand=0, top=50.3), set(), now=now + timedelta(minutes=105))
    assert analysis.dhw_consecutive_charge_failures == 0
    assert analysis.last_dhw_charge_reached_target is True


@pytest.mark.asyncio
async def test_dhw_charge_outcome_survives_restart_without_false_edges(monkeypatch) -> None:
    analysis, store = _dhw_analysis(monkeypatch)
    await analysis.async_load()
    now = datetime(2026, 11, 16, 5, 0, tzinfo=UTC)

    analysis.process_snapshot(_dhw_snapshot(demand=0, top=47.5), set(), now=now)
    analysis.process_snapshot(_dhw_snapshot(demand=1, top=46.0), set(), now=now + timedelta(minutes=5))
    analysis.process_snapshot(_dhw_snapshot(demand=0, top=47.2), set(), now=now + timedelta(minutes=30))
    assert analysis.dhw_consecutive_charge_failures == 1

    restarted, _store = _dhw_analysis(monkeypatch, loaded=store.delayed)
    await restarted.async_load()
    assert restarted.dhw_consecutive_charge_failures == 1
    assert restarted.last_dhw_charge_reached_target is False
    # The first snapshot after the restart only reconciles: a running charge
    # re-anchors at the observation and no completion is invented.
    restarted.process_snapshot(_dhw_snapshot(demand=1, top=46.0), set(), now=now + timedelta(minutes=35))
    assert restarted.dhw_consecutive_charge_failures == 1
    assert restarted.last_dhw_charge_reached_target is False
    assert restarted.dhw_charge_minutes(now + timedelta(minutes=35)) == 0.0


@pytest.mark.asyncio
async def test_dhw_charge_gap_never_implies_a_stuck_charge(monkeypatch) -> None:
    analysis, _store = _dhw_analysis(monkeypatch)
    await analysis.async_load()
    now = datetime(2026, 11, 16, 5, 0, tzinfo=UTC)

    analysis.process_snapshot(_dhw_snapshot(demand=0, top=49.5), set(), now=now)
    analysis.process_snapshot(_dhw_snapshot(demand=1, top=46.0), set(), now=now + timedelta(minutes=1))
    # A communication gap of hours must not be charged to the running charge.
    analysis.process_snapshot(_dhw_snapshot(demand=1, top=46.4), set(), now=now + timedelta(hours=3))
    assert analysis.dhw_charge_minutes(now + timedelta(hours=3, minutes=1)) == 1.0


@pytest.mark.asyncio
async def test_dhw_charge_paused_when_demand_register_unavailable(monkeypatch) -> None:
    analysis, _store = _dhw_analysis(monkeypatch)
    await analysis.async_load()
    now = datetime(2026, 11, 16, 5, 0, tzinfo=UTC)

    analysis.process_snapshot(_dhw_snapshot(demand=0, top=49.5), set(), now=now)
    analysis.process_snapshot(_dhw_snapshot(demand=1, top=46.0), set(), now=now + timedelta(minutes=1))
    # A snapshot without the demand bit neither completes nor anchors a charge.
    analysis.process_snapshot(_snapshot(mode=4), set(), now=now + timedelta(minutes=10))
    assert analysis.dhw_charge_minutes(now + timedelta(minutes=10)) == 9.0
    assert analysis.last_dhw_charge_reached_target is None
    # Unused registers are treated like missing data: no invented outcome.
    analysis.process_snapshot(_dhw_snapshot(demand=0, top=50.2), {"dhw_demand"}, now=now + timedelta(minutes=11))
    assert analysis.last_dhw_charge_reached_target is None


@pytest.mark.asyncio
async def test_dhw_charge_without_peak_or_target_stays_unknown(monkeypatch) -> None:
    analysis, _store = _dhw_analysis(monkeypatch)
    await analysis.async_load()
    now = datetime(2026, 11, 16, 5, 0, tzinfo=UTC)

    analysis.process_snapshot(_dhw_snapshot(demand=0, top=49.5), set(), now=now)
    # No usable tank temperature during the whole charge: no invented outcome.
    analysis.process_snapshot(_dhw_snapshot(demand=1, top=-327.2), set(), now=now + timedelta(minutes=1))
    analysis.process_snapshot(_dhw_snapshot(demand=0, top=-327.2), set(), now=now + timedelta(minutes=30))
    assert analysis.last_dhw_charge_reached_target is None
    assert analysis.dhw_consecutive_charge_failures == 0


def test_continuous_polling_does_not_postpone_storage(monkeypatch) -> None:
    analysis, store = _analysis(monkeypatch, expected_poll_interval=5)
    now = datetime(2026, 11, 16, tzinfo=UTC)
    for seconds in range(0, 31, 5):
        analysis.process_snapshot(_snapshot(mode=1), set(), now=now + timedelta(seconds=seconds))
        assert store.scheduled == 1
    checkpoint = store.delayed
    assert checkpoint is not None
    assert checkpoint["mode_durations"]["heating"] == 30

    analysis.process_snapshot(_snapshot(mode=1), set(), now=now + timedelta(seconds=35))
    assert store.scheduled == 2
    checkpoint = store.delayed
    assert checkpoint is not None
    assert checkpoint["mode_durations"]["heating"] == 35


@pytest.mark.parametrize("demand_after_gap", [0, 1])
def test_dhw_gap_discards_the_interrupted_outcome(monkeypatch, demand_after_gap: int) -> None:
    analysis, _ = _analysis(monkeypatch)
    now = datetime(2026, 11, 16, 5, tzinfo=UTC)
    analysis.process_snapshot(_dhw_snapshot(demand=0), set(), now=now)
    analysis.process_snapshot(_dhw_snapshot(demand=1, top=46), set(), now=now + timedelta(seconds=10))
    resumed = now + timedelta(hours=3)
    analysis.process_snapshot(_dhw_snapshot(demand=demand_after_gap, top=46), set(), now=resumed)
    analysis.process_snapshot(_dhw_snapshot(demand=0, top=47), set(), now=resumed + timedelta(seconds=10))
    assert analysis.last_dhw_charge_reached_target is None
    assert analysis.dhw_consecutive_charge_failures == 0
    analysis.process_snapshot(_dhw_snapshot(demand=1, top=46), set(), now=resumed + timedelta(seconds=20))
    analysis.process_snapshot(_dhw_snapshot(demand=0, top=47), set(), now=resumed + timedelta(seconds=30))
    assert analysis.dhw_consecutive_charge_failures == 1


def test_dhw_runtime_is_split_at_local_midnight(monkeypatch) -> None:
    local_zone = timezone(timedelta(hours=1))
    monkeypatch.setattr(module.dt_util, "as_local", lambda value: value.astimezone(local_zone))
    analysis, store = _analysis(monkeypatch)
    before_midnight = datetime(2026, 11, 16, 22, 59, 55, tzinfo=UTC)
    analysis.process_snapshot(_snapshot(mode=4), set(), now=before_midnight)
    analysis.process_snapshot(_snapshot(mode=4), set(), now=before_midnight + timedelta(seconds=10))
    assert store.delayed is not None
    assert store.delayed["daily_dhw"] == {"2026-11-16": 5.0, "2026-11-17": 5.0}


def _library_registers() -> dict[str, Any]:
    """The real Navigator 10 register map, as a field plant answers it."""
    from idm_heatpump import MODEL_NAVIGATOR_10, IdmModelInfo, build_register_map

    return build_register_map(
        model_info=IdmModelInfo(
            model_name=MODEL_NAVIGATOR_10,
            active_heating_circuits=["A"],
            zone_modules=0,
            has_solar=False,
            has_isc=False,
            has_pv=False,
            has_cascade=False,
        )
    )


@pytest.mark.asyncio
async def test_a_completed_run_appends_a_cycle_record(monkeypatch) -> None:
    analysis, _store = _analysis(monkeypatch)
    await analysis.async_load()
    start = datetime(2026, 7, 20, 8, 0, tzinfo=UTC)
    analysis.process_snapshot(_snapshot(), set(), now=start)
    analysis.process_snapshot(_snapshot(compressor=1, mode=1), set(), now=start + timedelta(minutes=1))
    stop = start + timedelta(minutes=11)
    analysis.process_snapshot(_snapshot(), set(), now=stop)

    records = analysis.cycle_records()
    assert len(records) == 1
    assert records[0].ended == stop
    assert records[0].duration_seconds == 600.0
    assert analysis.completed_cycle_durations == [600.0]


@pytest.mark.asyncio
async def test_a_defrost_born_run_appends_neither_record_nor_duration(monkeypatch) -> None:
    """The #757 replay: only the heating run before the defrost becomes a record."""
    analysis, _store = _analysis(monkeypatch)
    await analysis.async_load()
    start = datetime(2026, 11, 27, 15, 37, tzinfo=UTC)
    defrost = start + timedelta(minutes=96)
    analysis.process_snapshot(_snapshot(mode=1), set(), now=start)
    analysis.process_snapshot(_snapshot(compressor=1, mode=1), set(), now=start + timedelta(minutes=1))
    analysis.process_snapshot(_snapshot(mode=8), set(), now=defrost)
    analysis.process_snapshot(_snapshot(compressor=1, mode=8), set(), now=defrost + timedelta(seconds=63))
    analysis.process_snapshot(_snapshot(mode=1), set(), now=defrost + timedelta(minutes=6, seconds=7))
    analysis.process_snapshot(_snapshot(compressor=1, mode=1), set(), now=defrost + timedelta(minutes=9, seconds=21))

    assert [record.duration_seconds for record in analysis.cycle_records()] == [95 * 60]
    assert analysis.cycle_records()[0].ended == defrost
    assert analysis.completed_cycle_durations == [95 * 60]


@pytest.mark.asyncio
async def test_new_figures_survive_save_load_and_a_restart_creates_no_event(monkeypatch) -> None:
    analysis, store = _analysis(monkeypatch)
    await analysis.async_load()
    # Anchor on the real clock: async_load prunes with _utcnow() against the
    # 35-day cutoff, so a fixed start date would fall out of the window and
    # the round trip would start failing a few weeks after it was written.
    start = module._utcnow()
    analysis.process_snapshot(_snapshot(), set(), now=start)
    analysis.process_snapshot(_snapshot(compressor=1, mode=1), set(), now=start + timedelta(minutes=1))
    analysis.process_snapshot(_snapshot(mode=8), set(), now=start + timedelta(minutes=5))
    analysis.process_snapshot(_snapshot(), set(), now=start + timedelta(minutes=15))
    assert store.delayed is not None

    restarted, _store = _analysis(monkeypatch, loaded=store.delayed)
    await restarted.async_load()
    assert restarted.total_compressor_starts == analysis.total_compressor_starts
    assert restarted.cycle_records() == analysis.cycle_records()
    assert restarted.compressor_starts_season(start) == analysis.compressor_starts_season(start)
    assert restarted.defrost_seconds_today(start + timedelta(minutes=15)) == analysis.defrost_seconds_today(
        start + timedelta(minutes=15)
    )
    # The first snapshot after the restart only reconciles.
    restarted.process_snapshot(_snapshot(compressor=1, mode=1), set(), now=start + timedelta(minutes=20))
    assert restarted.total_compressor_starts == analysis.total_compressor_starts


def test_conspicuous_cycling_is_computed_once_per_recorder_update(monkeypatch) -> None:
    """The marker's properties share one assessment until a snapshot changes the input."""
    analysis, _store = _analysis(monkeypatch)
    calls = 0
    real_assess = module.assess_cycling

    def counting_assess(*args: Any, **kwargs: Any):
        nonlocal calls
        calls += 1
        return real_assess(*args, **kwargs)

    monkeypatch.setattr(module, "assess_cycling", counting_assess)
    start = datetime(2026, 12, 1, 8, 0, tzinfo=UTC)
    analysis.process_snapshot(_snapshot(), set(), now=start)
    analysis.process_snapshot(_snapshot(compressor=1, mode=1), set(), now=start + timedelta(seconds=10))
    calls = 0

    first = analysis.conspicuous_cycling()
    second = analysis.conspicuous_cycling()
    assert calls == 1
    assert second is first

    # A new snapshot recomputes.
    analysis.process_snapshot(_snapshot(), set(), now=start + timedelta(minutes=11))
    analysis.conspicuous_cycling()
    assert calls == 2


def test_conspicuous_cycling_recomputes_on_every_snapshot_without_a_mode(monkeypatch) -> None:
    """A plant whose operating mode never answers still gets a fresh assessment per snapshot.

    Without a valid mode no sample time is kept and no edge is counted, so the
    rolling windows would otherwise keep the first assessment until the next
    compressor edge.
    """
    analysis, _store = _analysis(monkeypatch)
    calls = 0
    real_assess = module.assess_cycling

    def counting_assess(*args: Any, **kwargs: Any):
        nonlocal calls
        calls += 1
        return real_assess(*args, **kwargs)

    monkeypatch.setattr(module, "assess_cycling", counting_assess)
    start = module._utcnow()
    for index in range(3):
        moment = start + timedelta(minutes=10 * index)
        monkeypatch.setattr(module, "_utcnow", lambda moment=moment: moment)
        analysis.process_snapshot({**_snapshot(), "hp_operating_mode": None}, set(), now=moment)
        analysis.conspicuous_cycling()
    assert calls == 3


@pytest.mark.asyncio
async def test_a_corrupt_cycle_record_timestamp_cannot_break_the_readers(monkeypatch) -> None:
    """An absurd stored timestamp is skipped like a broken ISO string."""
    valid = (module._utcnow() - timedelta(hours=1)).timestamp()
    loaded = {
        "cycle_accounting": 2,
        "completed_cycle_records": [[10**30, 300.0], [valid, 300.0]],
    }
    analysis, _store = _analysis(monkeypatch, loaded=loaded)
    await analysis.async_load()

    records = analysis.cycle_records()

    assert [record.duration_seconds for record in records] == [300.0]
    assert records[0].ended == datetime.fromtimestamp(valid, tz=UTC)


@pytest.mark.asyncio
async def test_shortest_pause_today_measures_the_real_stops_across_a_defrost(monkeypatch) -> None:
    """Pair the observed stops with the starts, not the cycle records (#757).

    The heating run ends 17:13:00 at the defrost start and the defrost-born
    run ends 17:19:07; the next real start comes 17:22:21. Pairing the record
    end would report 9.4 minutes, but the compressor was really off for only
    about 3.2 minutes after the defrost-born run stopped.
    """
    local_zone = timezone(timedelta(hours=1))
    monkeypatch.setattr(module.dt_util, "as_local", lambda value: value.astimezone(local_zone))
    analysis, store = _analysis(monkeypatch)
    await analysis.async_load()
    start = datetime(2026, 11, 27, 15, 37, tzinfo=UTC)
    defrost = start + timedelta(minutes=96)  # 17:13:00, heating stops at the defrost start
    analysis.process_snapshot(_snapshot(mode=1), set(), now=start)
    analysis.process_snapshot(_snapshot(compressor=1, mode=1), set(), now=start + timedelta(minutes=1))
    analysis.process_snapshot(_snapshot(mode=8), set(), now=defrost)
    analysis.process_snapshot(_snapshot(compressor=1, mode=8), set(), now=defrost + timedelta(seconds=63))
    defrost_run_ends = defrost + timedelta(minutes=6, seconds=7)  # 17:19:07
    analysis.process_snapshot(_snapshot(mode=1), set(), now=defrost_run_ends)
    now = defrost + timedelta(minutes=9, seconds=21)  # 17:22:21, heating starts again
    analysis.process_snapshot(_snapshot(compressor=1, mode=1), set(), now=now)

    # Both off edges were observed, including the one of the defrost-born run.
    assert analysis.compressor_stop_events == [defrost, defrost_run_ends]
    assert analysis.shortest_pause_today(now) == 3.2

    # The stops survive save -> load like the starts do.
    await analysis.async_save()
    monkeypatch.setattr(module, "_utcnow", lambda: now)
    restarted, _store = _analysis(monkeypatch, loaded=store.saved)
    await restarted.async_load()
    assert restarted.compressor_stop_events == analysis.compressor_stop_events
    assert restarted.shortest_pause_today(now) == 3.2


@pytest.mark.asyncio
async def test_cycle_records_are_pruned_to_the_retention_window_and_cap(monkeypatch) -> None:
    analysis, _store = _analysis(monkeypatch)
    await analysis.async_load()
    now = datetime(2026, 12, 1, 8, 0, tzinfo=UTC)
    old = (now - timedelta(days=36)).timestamp()
    keep = [(now - timedelta(days=1)).timestamp(), 300.0]
    analysis.completed_cycle_records = [[old, 300.0], keep] + [[now.timestamp(), 300.0]] * 2000

    analysis.process_snapshot(_snapshot(mode=1), set(), now=now)

    assert all(record[0] >= (now - timedelta(days=35)).timestamp() for record in analysis.completed_cycle_records)
    assert len(analysis.completed_cycle_records) == 2000
    assert analysis.completed_cycle_records[-1] == [now.timestamp(), 300.0]


@pytest.mark.asyncio
async def test_monthly_starts_are_pruned_to_25_months(monkeypatch) -> None:
    analysis, _store = _analysis(monkeypatch)
    await analysis.async_load()
    now = datetime(2026, 12, 1, 8, 0, tzinfo=UTC)
    analysis._monthly_compressor_starts = {f"2024-{month:02d}": month for month in range(1, 13)}
    analysis._monthly_compressor_starts.update({f"2025-{month:02d}": month for month in range(1, 13)})
    analysis._monthly_compressor_starts["2026-01"] = 1
    analysis._monthly_compressor_starts["2026-11"] = 7

    analysis.process_snapshot(_snapshot(mode=1), set(), now=now)

    assert len(analysis._monthly_compressor_starts) == 25
    assert "2024-01" not in analysis._monthly_compressor_starts
    assert "2024-12" in analysis._monthly_compressor_starts
    assert analysis._monthly_compressor_starts["2026-11"] == 7


@pytest.mark.asyncio
async def test_daily_defrost_is_pruned_to_35_days(monkeypatch) -> None:
    analysis, _store = _analysis(monkeypatch)
    await analysis.async_load()
    now = datetime(2026, 12, 1, 8, 0, tzinfo=UTC)
    # The cutoff in _prune_events is a local date while the keys below are
    # built from UTC dates; pin the zone so the test does not depend on the
    # host's time zone.
    monkeypatch.setattr(module.dt_util, "as_local", lambda value: value.astimezone(timezone(timedelta(hours=1))))
    analysis._daily_defrost = {
        (now - timedelta(days=36)).date().isoformat(): 60.0,
        (now - timedelta(days=1)).date().isoformat(): 120.0,
    }

    analysis.process_snapshot(_snapshot(mode=1), set(), now=now)

    assert set(analysis._daily_defrost) == {(now - timedelta(days=1)).date().isoformat()}


@pytest.mark.asyncio
async def test_daily_defrost_survives_the_save_load_round_trip(monkeypatch) -> None:
    """A slow-polling plant accumulates defrost seconds that survive a restart."""
    local_zone = timezone(timedelta(hours=1))
    monkeypatch.setattr(module.dt_util, "as_local", lambda value: value.astimezone(local_zone))
    analysis, store = _dhw_analysis(monkeypatch)
    await analysis.async_load()
    now = datetime(2026, 11, 16, 5, 0, tzinfo=UTC)
    analysis.process_snapshot(_snapshot(mode=1), set(), now=now)
    analysis.process_snapshot(_snapshot(mode=8), set(), now=now + timedelta(minutes=10))
    analysis.process_snapshot(_snapshot(mode=8), set(), now=now + timedelta(minutes=20))
    analysis.process_snapshot(_snapshot(mode=1), set(), now=now + timedelta(minutes=30))
    query = now + timedelta(minutes=30)
    assert analysis.defrost_seconds_today(query) == 20 * 60

    await analysis.async_save()
    # Pin the reload's prune clock to the capture's day, like a real restart
    # a few minutes later would see it.
    monkeypatch.setattr(module, "_utcnow", lambda: query)
    restarted, _store = _dhw_analysis(monkeypatch, loaded=store.saved)
    await restarted.async_load()
    assert restarted._daily_defrost.get("2026-11-16") == 20 * 60
    assert restarted.defrost_seconds_today(query) == 20 * 60


def test_season_start_and_season_starts_follow_the_season_month(monkeypatch) -> None:
    analysis = OperationAnalysis(
        object(),
        "entry",
        _registers().get,
        short_cycle_minutes=15,
        expected_poll_interval=10,
        season_start_month=10,
    )
    analysis._monthly_compressor_starts = {
        "2025-10": 3,
        "2025-11": 4,
        "2025-12": 5,
        "2026-01": 6,
        "2026-08": 1,
        "2026-09": 2,
        "2026-10": 7,
        "2026-11": 8,
        "2026-12": 9,
    }

    december = datetime(2026, 12, 15, tzinfo=UTC)
    assert analysis.season_start(december) == date(2026, 10, 1)
    assert analysis.compressor_starts_season(december) == 24

    september = datetime(2026, 9, 15, tzinfo=UTC)
    assert analysis.season_start(september) == date(2025, 10, 1)
    assert analysis.compressor_starts_season(september) == 21


def test_cycling_limits_and_season_month_are_clamped(monkeypatch) -> None:
    analysis = OperationAnalysis(
        object(),
        "entry",
        _registers().get,
        short_cycle_minutes=15,
        expected_poll_interval=10,
        cycling_starts_per_hour=0,
        cycling_critical_run_minutes=99,
        cycling_starts_per_day=-5,
        season_start_month=13,
    )

    assert analysis.cycling_starts_per_hour == 1
    assert analysis.cycling_critical_run_minutes == 30
    assert analysis.cycling_starts_per_day == 0
    assert analysis.season_start_month == 12


def test_defrost_seconds_today_and_yesterday_split_at_local_midnight(monkeypatch) -> None:
    local_zone = timezone(timedelta(hours=1))
    monkeypatch.setattr(module.dt_util, "as_local", lambda value: value.astimezone(local_zone))
    analysis, _store = _analysis(monkeypatch)
    # Local midnight is 23:00 UTC: the defrost starts 23:59:55 local and ends
    # shortly after local midnight, so its seconds split across two days.
    before_midnight = datetime(2026, 11, 16, 22, 59, 45, tzinfo=UTC)
    analysis.process_snapshot(_snapshot(mode=1), set(), now=before_midnight)
    analysis.process_snapshot(_snapshot(mode=8), set(), now=before_midnight + timedelta(seconds=10))
    during = before_midnight + timedelta(seconds=20)
    analysis.process_snapshot(_snapshot(mode=8), set(), now=during)
    after = before_midnight + timedelta(seconds=30)
    analysis.process_snapshot(_snapshot(mode=1), set(), now=after)

    assert analysis.defrost_seconds_today(now=after) == 15.0
    assert analysis.defrost_seconds_yesterday(now=after) == 5.0
    assert analysis.mode_durations["defrost"] == 20.0
    assert analysis._daily_defrost == {"2026-11-16": 5.0, "2026-11-17": 15.0}


@pytest.mark.asyncio
async def test_old_stores_without_the_new_keys_load_unchanged(monkeypatch) -> None:
    loaded = {
        "total_compressor_starts": 5,
        "compressor_on": False,
        "compressor_start_events": [],
        "defrost_start_events": [],
    }
    analysis, store = _analysis(monkeypatch, loaded=loaded)
    now = datetime(2026, 12, 1, 8, 0, tzinfo=UTC)

    await analysis.async_load()

    assert analysis.completed_cycle_records == []
    assert analysis.cycle_records() == []
    assert analysis.compressor_starts_season(now) == 0
    assert analysis.defrost_seconds_today(now) == 0.0
    assert analysis.defrost_seconds_yesterday(now) == 0.0

    analysis.process_snapshot(_snapshot(mode=1), set(), now=now)
    await analysis.async_save()
    assert store.saved is not None
    assert store.saved["completed_cycle_records"] == []
    assert store.saved["monthly_compressor_starts"] == {}
    assert store.saved["daily_defrost"] == {}


@pytest.mark.asyncio
async def test_absent_compressors_reading_255_do_not_count_as_running(monkeypatch) -> None:
    """With unused-register filtering off, an absent compressor keeps answering 255."""
    registers = _library_registers()
    fake_store = FakeStore()
    monkeypatch.setattr(module, "Store", lambda *args, **kwargs: fake_store)
    analysis = OperationAnalysis(object(), "entry", registers.get, short_cycle_minutes=15, expected_poll_interval=10)
    await analysis.async_load()
    start = datetime(2026, 12, 1, 8, 0, tzinfo=UTC)

    def snapshot(compressor: int) -> dict[str, Any]:
        return {
            "compressor_status_1": compressor,
            "compressor_status_2": 255,
            "compressor_status_3": 255,
            "compressor_status_4": 255,
            "hp_operating_mode": 1,
        }

    analysis.process_snapshot(snapshot(0), set(), now=start)
    analysis.process_snapshot(snapshot(1), set(), now=start + timedelta(minutes=1))
    assert analysis.total_compressor_starts == 1

    analysis.process_snapshot(snapshot(0), set(), now=start + timedelta(minutes=11))
    assert analysis.completed_cycle_durations == [600.0]
    assert len(analysis.cycle_records()) == 1


@pytest.mark.asyncio
async def test_a_real_edge_after_reconciliation_counts_once_with_absent_compressors(monkeypatch) -> None:
    """Absent compressors stay at 255 throughout; the present unit's real edge counts once."""
    registers = _library_registers()
    fake_store = FakeStore()
    monkeypatch.setattr(module, "Store", lambda *args, **kwargs: fake_store)
    analysis = OperationAnalysis(object(), "entry", registers.get, short_cycle_minutes=15, expected_poll_interval=10)
    await analysis.async_load()
    start = module._utcnow().replace(microsecond=0)

    def snapshot(compressor: int) -> dict[str, Any]:
        return {
            "compressor_status_1": compressor,
            "compressor_status_2": 255,
            "compressor_status_3": 255,
            "compressor_status_4": 255,
            "hp_operating_mode": 1,
        }

    # The first observation only reconciles the running state.
    analysis.process_snapshot(snapshot(1), set(), now=start)
    assert analysis.total_compressor_starts == 0
    analysis.process_snapshot(snapshot(0), set(), now=start + timedelta(seconds=10))
    analysis.process_snapshot(snapshot(1), set(), now=start + timedelta(seconds=20))
    assert analysis.total_compressor_starts == 1
    assert analysis.compressor_starts_today(start + timedelta(seconds=20)) == 1


@pytest.mark.asyncio
async def test_only_sentinel_compressors_leave_the_state_undecided(monkeypatch) -> None:
    """A compressor register at its sentinel is neither on nor off."""
    registers = _library_registers()
    fake_store = FakeStore()
    monkeypatch.setattr(module, "Store", lambda *args, **kwargs: fake_store)
    analysis = OperationAnalysis(object(), "entry", registers.get, short_cycle_minutes=15, expected_poll_interval=10)
    await analysis.async_load()
    start = datetime(2026, 12, 1, 8, 0, tzinfo=UTC)
    data = {
        "compressor_status_1": 255,
        "compressor_status_2": 255,
        "compressor_status_3": 255,
        "compressor_status_4": 255,
        "hp_operating_mode": 1,
    }

    analysis.process_snapshot(data, set(), now=start)
    analysis.process_snapshot(data, set(), now=start + timedelta(seconds=10))

    assert analysis.compressor_reconciled is False
    assert analysis.total_compressor_starts == 0
    assert analysis.current_cycle_minutes() is None


@pytest.mark.asyncio
async def test_sentinel_alarm_and_dhw_demand_are_ignored(monkeypatch) -> None:
    """255 from an absent alarm or demand register invents neither state."""
    registers = _library_registers()
    fake_store = FakeStore()
    monkeypatch.setattr(module, "Store", lambda *args, **kwargs: fake_store)
    analysis = OperationAnalysis(object(), "entry", registers.get, short_cycle_minutes=15, expected_poll_interval=10)
    await analysis.async_load()
    start = datetime(2026, 12, 1, 8, 0, tzinfo=UTC)

    analysis.process_snapshot(
        {**_snapshot(mode=1), "hp_sum_alarm": 0, "dhw_demand": 255, "dhw_temp_top": 46.0, "dhw_charge_off_temp": 50.0},
        set(),
        now=start,
    )
    # An absent alarm and demand keep answering the sentinel; neither may
    # raise an alarm edge nor anchor a hot-water charge.
    analysis.process_snapshot(
        {
            **_snapshot(mode=1),
            "hp_sum_alarm": 255,
            "dhw_demand": 255,
            "dhw_temp_top": 51.0,
            "dhw_charge_off_temp": 50.0,
        },
        set(),
        now=start + timedelta(seconds=10),
    )
    analysis.process_snapshot(
        {**_snapshot(mode=1), "hp_sum_alarm": 255, "dhw_demand": 0, "dhw_temp_top": 51.0, "dhw_charge_off_temp": 50.0},
        set(),
        now=start + timedelta(seconds=20),
    )

    assert analysis.total_alarm_starts == 0
    assert analysis.alarm_start_events == []
    # No charge was ever anchored, so none could complete against the switch-off temperature.
    assert analysis.last_dhw_charge_reached_target is None
    assert analysis.last_dhw_charge_ended is None
    assert analysis.dhw_charge_minutes(start + timedelta(seconds=20)) == 0.0


def test_sentinel_helper_handles_registers_without_sentinels_and_unhashable_values() -> None:
    """A register without sentinel metadata answers no sentinel; bad samples stay safe."""
    assert module._is_sentinel(object(), 255) is False
    assert module._is_sentinel(SimpleNamespace(sentinel_values={255}), 255) is True
    assert module._is_sentinel(SimpleNamespace(sentinel_values={255}), 0) is False
    # An unhashable reading against a set of sentinels must not raise.
    assert module._is_sentinel(SimpleNamespace(sentinel_values={255}), [255]) is False


def test_timestamp_helper_rejects_unusable_persisted_values() -> None:
    """A corrupt store must not feed the cycle readers unusable timestamps."""
    assert module._timestamp_to_datetime(True) is None
    assert module._timestamp_to_datetime("1760000000") is None
    assert module._timestamp_to_datetime(None) is None
    assert module._timestamp_to_datetime(float("nan")) is None
    assert module._timestamp_to_datetime(float("inf")) is None
    assert module._timestamp_to_datetime(0) == datetime(1970, 1, 1, tzinfo=UTC)


def test_numeric_helpers_survive_an_integer_too_large_for_a_float() -> None:
    """JSON parses a 400-digit integer; converting it raises instead of yielding a number."""
    huge = 10**400

    assert module._timestamp_to_datetime(huge) is None
    assert module._finite_non_negative(huge) is None


def test_compressor_running_reports_the_latest_observed_group_state(monkeypatch) -> None:
    analysis, _store = _analysis(monkeypatch)
    now = datetime(2026, 7, 20, 8, 0, tzinfo=UTC)

    # Before any snapshot the aggregate state is undecided, not off.
    assert analysis.compressor_running is None
    analysis.process_snapshot(_snapshot(compressor=1, mode=1), set(), now=now)
    assert analysis.compressor_running is True

    # Without compressor registers there is nothing to report, however the mode answers.
    without_sources = OperationAnalysis(
        object(), "entry", lambda name: None, short_cycle_minutes=15, expected_poll_interval=10
    )
    without_sources.process_snapshot({"hp_operating_mode": 1}, set(), now=now)
    assert without_sources.compressor_running is None


@pytest.mark.asyncio
async def test_a_corrupt_record_list_keeps_only_usable_records(monkeypatch) -> None:
    """Malformed entries and entries with unusable numbers are dropped on load."""
    valid = (module._utcnow() - timedelta(hours=1)).timestamp()
    loaded = {
        "cycle_accounting": 2,
        "completed_cycle_records": [
            "junk",  # not a list or tuple
            [1.0, 2.0, 3.0],  # wrong arity
            ["not-a-number", 300.0],  # unusable end timestamp
            [valid, "nonsense"],  # unusable duration
            [valid, 300.0],  # the one usable record
        ],
    }
    analysis, _store = _analysis(monkeypatch, loaded=loaded)
    await analysis.async_load()

    records = analysis.cycle_records()

    assert [record.duration_seconds for record in records] == [300.0]
    assert records[0].ended == datetime.fromtimestamp(valid, tz=UTC)


@pytest.mark.asyncio
async def test_a_non_finite_operating_mode_is_unusable(monkeypatch) -> None:
    """A NaN operating mode is no mode: it starts no defrost and pauses accounting."""
    analysis, _store = _analysis(monkeypatch)
    await analysis.async_load()
    now = datetime(2026, 7, 20, 8, 0, tzinfo=UTC)
    analysis.process_snapshot(_snapshot(mode=1), set(), now=now)

    analysis.process_snapshot(
        {**_snapshot(), "hp_operating_mode": float("nan")}, set(), now=now + timedelta(seconds=10)
    )

    assert analysis._last_mode is None
    assert analysis.total_defrost_starts == 0


@pytest.mark.asyncio
async def test_an_unusable_tank_temperature_keeps_the_charge_outcome_unknown(monkeypatch) -> None:
    """A missing or non-numeric tank-top reading invents no charge outcome."""
    analysis, _store = _dhw_analysis(monkeypatch)
    await analysis.async_load()
    now = datetime(2026, 11, 16, 5, 0, tzinfo=UTC)

    analysis.process_snapshot(_dhw_snapshot(demand=0, top=49.5), set(), now=now)
    # A charge without any tank-top key never observes a peak.
    analysis.process_snapshot(
        {**_snapshot(mode=4), "dhw_demand": 1, "dhw_charge_off_temp": 50.0}, set(), now=now + timedelta(minutes=1)
    )
    analysis.process_snapshot(
        {**_snapshot(mode=4), "dhw_demand": 0, "dhw_charge_off_temp": 50.0}, set(), now=now + timedelta(minutes=30)
    )
    assert analysis.last_dhw_charge_reached_target is None
    assert analysis.dhw_consecutive_charge_failures == 0

    # A tank-top value that is not a number is no reading either.
    analysis.process_snapshot(
        {**_snapshot(mode=4), "dhw_demand": 1, "dhw_temp_top": "46.0", "dhw_charge_off_temp": 50.0},
        set(),
        now=now + timedelta(minutes=31),
    )
    analysis.process_snapshot(
        {**_snapshot(mode=4), "dhw_demand": 0, "dhw_temp_top": "46.0", "dhw_charge_off_temp": 50.0},
        set(),
        now=now + timedelta(minutes=60),
    )
    assert analysis.last_dhw_charge_reached_target is None
    assert analysis.dhw_consecutive_charge_failures == 0


@pytest.mark.asyncio
async def test_zero_length_mode_intervals_record_no_daily_seconds(monkeypatch) -> None:
    """Duplicate samples at one timestamp add no DHW or defrost seconds to any day."""
    local_zone = timezone(timedelta(hours=1))
    monkeypatch.setattr(module.dt_util, "as_local", lambda value: value.astimezone(local_zone))
    # The ten-minute poll cadence so the later real intervals accumulate.
    analysis, _store = _dhw_analysis(monkeypatch)
    await analysis.async_load()
    now = datetime(2026, 11, 16, 10, 0, 0, tzinfo=UTC)

    analysis.process_snapshot(_snapshot(mode=4), set(), now=now)
    analysis.process_snapshot(_snapshot(mode=4), set(), now=now)
    analysis.process_snapshot(_snapshot(mode=8), set(), now=now)
    analysis.process_snapshot(_snapshot(mode=8), set(), now=now)

    assert analysis.mode_durations["dhw"] == 0.0
    assert analysis.mode_durations["defrost"] == 0.0
    assert analysis.dhw_minutes_today(now) == 0.0
    assert analysis.defrost_seconds_today(now) == 0.0

    # Real observed minutes land under their local calendar day.
    analysis.process_snapshot(_snapshot(mode=4), set(), now=now + timedelta(minutes=10))
    analysis.process_snapshot(_snapshot(mode=4), set(), now=now + timedelta(minutes=20))
    assert analysis.dhw_minutes_today(now + timedelta(minutes=20)) == 10.0


def test_compressor_starts_today_and_yesterday_split_at_local_midnight(monkeypatch) -> None:
    local_zone = timezone(timedelta(hours=1))
    monkeypatch.setattr(module.dt_util, "as_local", lambda value: value.astimezone(local_zone))
    analysis, _store = _analysis(monkeypatch)
    before = datetime(2026, 11, 16, 22, 59, 50, tzinfo=UTC)  # 23:59:50 local
    analysis.process_snapshot(_snapshot(), set(), now=before)
    analysis.process_snapshot(_snapshot(compressor=1, mode=1), set(), now=before + timedelta(seconds=5))
    analysis.process_snapshot(_snapshot(), set(), now=before + timedelta(seconds=15))
    after = datetime(2026, 11, 16, 23, 0, 5, tzinfo=UTC)  # 00:00:05 local on the next day
    analysis.process_snapshot(_snapshot(compressor=1, mode=1), set(), now=after)
    query = after + timedelta(minutes=5)

    assert analysis.compressor_starts_today(query) == 1
    assert analysis.compressor_starts_yesterday(query) == 1


def test_defrost_starts_today_and_yesterday_split_at_local_midnight(monkeypatch) -> None:
    local_zone = timezone(timedelta(hours=1))
    monkeypatch.setattr(module.dt_util, "as_local", lambda value: value.astimezone(local_zone))
    analysis, _store = _analysis(monkeypatch)
    before = datetime(2026, 11, 16, 22, 59, 45, tzinfo=UTC)  # 23:59:45 local
    analysis.process_snapshot(_snapshot(mode=1), set(), now=before)
    analysis.process_snapshot(_snapshot(mode=8), set(), now=before + timedelta(seconds=10))
    analysis.process_snapshot(_snapshot(mode=1), set(), now=before + timedelta(seconds=20))
    after = datetime(2026, 11, 16, 23, 0, 10, tzinfo=UTC)  # 00:00:10 local on the next day
    analysis.process_snapshot(_snapshot(mode=8), set(), now=after)
    query = after + timedelta(minutes=5)

    assert analysis.total_defrost_starts == 2
    assert analysis.defrost_starts_today(query) == 1
    assert analysis.defrost_starts_yesterday(query) == 1


def test_cycle_window_figures_follow_their_own_windows(monkeypatch) -> None:
    """Short runs, critical runs and the weekly mean each select their own records."""
    local_zone = timezone(timedelta(hours=1))
    monkeypatch.setattr(module.dt_util, "as_local", lambda value: value.astimezone(local_zone))
    analysis, _store = _analysis(monkeypatch)
    now = datetime(2026, 12, 1, 8, 0, tzinfo=UTC)  # 09:00 local

    def record(hours_ago: float, minutes: float) -> list[float]:
        return [(now - timedelta(hours=hours_ago)).timestamp(), minutes * 60]

    analysis.completed_cycle_records = [
        record(2, 5),  # short, critical and inside every window
        record(3, 20),  # long enough for neither figure
        record(30, 9),  # short, but outside today and the 24 h window
        record(48, 12),  # inside the seven-day window only
    ]

    assert analysis.short_runs_today(now) == 1
    assert analysis.critical_runs_last_day(now) == 1
    assert analysis.minutes_per_start_week(now) == (5 + 20 + 9 + 12) / 4

    # Below three runs in the window there is no mean, only silence.
    fresh, _fresh_store = _analysis(monkeypatch)
    assert fresh.minutes_per_start_week(now) is None


def test_minutes_per_start_month_counts_only_the_current_month(monkeypatch) -> None:
    local_zone = timezone(timedelta(hours=1))
    monkeypatch.setattr(module.dt_util, "as_local", lambda value: value.astimezone(local_zone))
    analysis, _store = _analysis(monkeypatch)
    now = datetime(2026, 12, 15, 8, 0, tzinfo=UTC)

    def record(days_ago: float, minutes: float) -> list[float]:
        return [(now - timedelta(days=days_ago)).timestamp(), minutes * 60]

    analysis.completed_cycle_records = [
        record(1, 10),  # 14 Dec
        record(3, 20),  # 12 Dec
        record(5, 40),  # 10 Dec
        record(20, 90),  # 25 Nov, before the month started
    ]

    assert analysis.minutes_per_start_month(now) == round((10 + 20 + 40) / 3, 1)


def test_dhw_charge_minutes_is_undecided_before_the_first_observation(monkeypatch) -> None:
    analysis, _store = _analysis(monkeypatch)

    assert analysis.dhw_charge_minutes() is None
