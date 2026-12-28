"""The read-only time-program observer against a mocked coordinator."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest
from idm_heatpump import (
    IdmWebResponseError,
    IdmWebSettingItem,
    IdmWebSettingPage,
    IdmWebSettingParameter,
    IdmWebSettingsTree,
    IdmWebSettingUnavailableError,
)

from custom_components.idm_heatpump import web_time_programs
from custom_components.idm_heatpump.coordinator import IdmCoordinator
from custom_components.idm_heatpump.time_programs import KIND_GRID_LOCK, KIND_HEATING
from custom_components.idm_heatpump.web_time_programs import TimeProgramObserver

# Measured on the owner's Navigator 10 (read-only captures, 2026-12-26).
HC_A_PROGRAM_DAY = "000000000000111111111111111111111111111111110000"
HC_A_TTW = ",".join([HC_A_PROGRAM_DAY] * 7)
EVU_TT1 = "000000000000000000000000000000000000000000000000"

T0 = datetime(2026, 3, 2, 12, 0, tzinfo=UTC)


def _param(setting_id: str, name: str, param: str, type_: str, value: str) -> IdmWebSettingParameter:
    return IdmWebSettingParameter(
        setting_id=setting_id,
        name=name,
        param=param,
        type=type_,
        value=value,
    )


PARAMS: dict[str, IdmWebSettingParameter] = {
    "6952": _param("6952", "N2_HC_A_PROGRAM", "HKA06", "ttw", HC_A_TTW),
    "10431": _param("10431", "N2_EVU_PROGRAM", "EV002", "tt1", EVU_TT1),
}


def _tree(*, truncated: bool = False) -> IdmWebSettingsTree:
    settings = IdmWebSettingPage(
        "-1",
        "N2_SETTINGS",
        (
            IdmWebSettingItem("6735", "N2_HEATING_CIRCUIT", "sub", 7),
            IdmWebSettingItem("10424", "N2_SMART_GRID", "sub", 13),
        ),
    )
    hc_page = IdmWebSettingPage(
        "6742",
        "N2_HEATING_CIRCUIT_A",
        (IdmWebSettingItem("6952", "N2_HC_A_PROGRAM", "hparam", 6),),
    )
    grid_page = IdmWebSettingPage(
        "10424",
        "N2_SMART_GRID",
        (
            IdmWebSettingItem("10438", "N2_EVU_BLOCK_TIME", "iparam", 4),
            IdmWebSettingItem("10431", "N2_EVU_PROGRAM", "hparam", 3),
        ),
    )
    return IdmWebSettingsTree(pages=(settings, hc_page, grid_page), truncated=truncated)


def _observer(
    *,
    tree: IdmWebSettingsTree | None = None,
    params: dict[str, IdmWebSettingParameter] | None = None,
    tree_error: Exception | None = None,
) -> tuple[TimeProgramObserver, MagicMock, MagicMock, MagicMock]:
    coordinator = MagicMock(spec=IdmCoordinator)
    coordinator.async_web_settings_tree = AsyncMock(return_value=tree if tree is not None else _tree())
    coordinator.async_web_setting_parameter = AsyncMock(
        side_effect=lambda setting_id: (params if params is not None else PARAMS)[setting_id]
    )
    if tree_error is not None:
        coordinator.async_web_settings_tree = AsyncMock(side_effect=tree_error)
    entry = MagicMock()
    entry.async_create_task = MagicMock(side_effect=lambda hass, coro, name=None: asyncio.create_task(coro, name=name))
    hass = MagicMock()
    hass.config.language = "en"
    observer = TimeProgramObserver(hass, entry, coordinator)
    return observer, coordinator, entry, hass


async def _drain() -> None:
    """Let a refresh task created by a tick run to completion."""
    for _ in range(20):
        await asyncio.sleep(0)


class _StructuralWebError(Exception):
    """A coordinator-reported structural reason carrying a translated key."""

    translation_key = "time_programs_not_a_navigator_10"


class TestFirstRefresh:
    async def test_the_first_tick_reads_tree_and_parameters(self):
        observer, coordinator, entry, _hass = _observer()

        await observer.async_tick(T0)
        await _drain()

        entry.async_create_task.assert_called_once()
        coordinator.async_web_settings_tree.assert_awaited_once()
        assert {call.args[0] for call in coordinator.async_web_setting_parameter.await_args_list} == {
            "6952",
            "10431",
        }
        assert observer.programs is not None
        assert [(program.slug, program.kind) for program in observer.programs] == [
            ("hc_a", KIND_HEATING),
            ("grid_lock", KIND_GRID_LOCK),
        ]
        assert observer.last_success == T0
        assert observer.last_error is None

    async def test_the_observer_only_uses_the_two_read_methods(self):
        observer, coordinator, _entry, _hass = _observer()
        await observer.async_refresh(T0)

        called_methods = {call[0] for call in coordinator.mock_calls}
        assert called_methods <= {"async_web_settings_tree", "async_web_setting_parameter"}


class TestTickScheduling:
    async def test_later_ticks_are_due_by_the_intervals_only(self):
        observer, coordinator, entry, _hass = _observer()
        await observer.async_tick(T0)
        await _drain()
        entry.async_create_task.reset_mock()

        # Five minutes later nothing is due.
        await observer.async_tick(T0 + timedelta(minutes=5))
        await _drain()
        entry.async_create_task.assert_not_called()

        # Ten minutes after the last parameter read the parameters are due;
        # the tree itself stays cached and is not asked again.
        await observer.async_tick(T0 + timedelta(minutes=10, seconds=1))
        await _drain()
        entry.async_create_task.assert_called_once()
        assert coordinator.async_web_settings_tree.await_count == 1

        # An hour after the tree read the tree is due again.
        entry.async_create_task.reset_mock()
        await observer.async_tick(T0 + timedelta(minutes=61))
        await _drain()
        entry.async_create_task.assert_called_once()
        assert coordinator.async_web_settings_tree.await_count == 2

    async def test_no_second_refresh_starts_while_one_runs(self):
        released = asyncio.Event()

        async def _slow_tree():
            await released.wait()
            return _tree()

        observer, coordinator, _entry, _hass = _observer()
        coordinator.async_web_settings_tree = AsyncMock(side_effect=_slow_tree)

        first = asyncio.create_task(observer.async_refresh(T0))
        await _drain()
        assert coordinator.async_web_settings_tree.await_count == 1

        # A second refresh while the first one waits on the controller is a no-op.
        assert await observer.async_refresh(T0) is False
        assert coordinator.async_web_settings_tree.await_count == 1

        released.set()
        assert await first is True


class TestFailures:
    async def test_a_controller_note_latches_the_setting_id(self):
        params = {
            "6952": PARAMS["6952"],
            "10431": PARAMS["10431"],
        }

        async def _unavailable(setting_id: str) -> IdmWebSettingParameter:
            if setting_id == "10431":
                raise IdmWebSettingUnavailableError(setting_id, "not_found", "no such item")
            return params[setting_id]

        observer, coordinator, _entry, _hass = _observer()
        coordinator.async_web_setting_parameter = AsyncMock(side_effect=_unavailable)

        assert await observer.async_refresh(T0) is True
        assert [program.slug for program in observer.programs] == ["hc_a"]

        first_calls = coordinator.async_web_setting_parameter.await_count
        assert await observer.async_refresh(T0 + timedelta(hours=1)) is True
        assert await observer.async_refresh(T0 + timedelta(hours=2)) is True
        # The refused id is never asked again.
        assert coordinator.async_web_setting_parameter.await_count == first_calls + 2

    async def test_a_transport_error_keeps_the_previous_programs(self):
        observer, coordinator, _entry, _hass = _observer()
        assert await observer.async_refresh(T0) is True
        previous = observer.programs

        coordinator.async_web_setting_parameter = AsyncMock(side_effect=IdmWebResponseError("broken frame"))
        assert await observer.async_refresh(T0 + timedelta(minutes=10, seconds=1)) is False
        assert observer.programs == previous
        assert observer.last_error == "IdmWebResponseError"
        assert observer.last_success == T0
        assert observer.is_stale(T0 + timedelta(hours=1)) is False
        assert observer.is_stale(T0 + timedelta(hours=2)) is True

    async def test_an_unparsable_value_is_skipped(self):
        params = {
            "6952": _param("6952", "N2_HC_A_PROGRAM", "HKA06", "ttw", "garbage"),
            "10431": PARAMS["10431"],
        }
        observer, _coordinator, _entry, _hass = _observer(params=params)
        assert await observer.async_refresh(T0) is True
        assert [program.slug for program in observer.programs] == ["grid_lock"]

    async def test_a_structural_reason_is_named_and_warned_only_once(self, caplog):
        """A translated structural key is recorded, warned once, and re-logged hourly."""
        observer, _coordinator, _entry, _hass = _observer(tree_error=_StructuralWebError())
        with caplog.at_level("DEBUG"):
            assert await observer.async_refresh(T0) is False
            assert observer.last_error == "time_programs_not_a_navigator_10"

            # The same known reason five minutes later stays quiet (debug).
            assert await observer.async_refresh(T0 + timedelta(minutes=5)) is False

            # An hour later the situation is worth an info line again - and
            # still no second warning for the key the user was already told about.
            assert await observer.async_refresh(T0 + timedelta(hours=1, minutes=6)) is False

        warnings = [record for record in caplog.records if record.levelno == logging.WARNING]
        assert len(warnings) == 1
        assert "time_programs_not_a_navigator_10" in warnings[0].getMessage()
        infos = [
            record
            for record in caplog.records
            if record.levelno == logging.INFO and "read failed" in record.getMessage()
        ]
        assert len(infos) == 2
        quiets = [
            record
            for record in caplog.records
            if record.levelno == logging.DEBUG and "read failed" in record.getMessage()
        ]
        assert len(quiets) == 1


class TestTruncatedTree:
    async def test_a_truncated_tree_is_used_and_logged_once(self, caplog):
        observer, _coordinator, _entry, _hass = _observer(tree=_tree(truncated=True))
        with caplog.at_level("INFO"):
            assert await observer.async_refresh(T0) is True
        assert [program.slug for program in observer.programs] == ["hc_a", "grid_lock"]
        notes = [record for record in caplog.records if "truncated" in record.getMessage().lower()]
        assert len(notes) == 1

        # A second full refresh does not repeat the note.
        await observer.async_refresh(T0 + timedelta(hours=1))
        notes = [record for record in caplog.records if "truncated" in record.getMessage().lower()]
        assert len(notes) == 1


class TestListeners:
    async def test_listeners_fire_once_per_success_and_can_unsubscribe(self):
        observer, _coordinator, _entry, _hass = _observer()
        calls: list[int] = []
        unsubscribe = observer.add_listener(lambda: calls.append(1))

        assert await observer.async_refresh(T0) is True
        assert len(calls) == 1
        assert await observer.async_refresh(T0 + timedelta(minutes=10, seconds=1)) is True
        assert len(calls) == 2

        unsubscribe()
        assert await observer.async_refresh(T0 + timedelta(minutes=20, seconds=2)) is True
        assert len(calls) == 2

    async def test_a_failing_refresh_does_not_notify(self):
        observer, _coordinator, _entry, _hass = _observer(tree_error=IdmWebResponseError("broken frame"))
        calls: list[int] = []
        observer.add_listener(lambda: calls.append(1))
        assert await observer.async_refresh(T0) is False
        assert calls == []

    async def test_a_failing_listener_does_not_skip_the_rest(self, caplog):
        """One broken listener is noted in the debug log; the others still run."""
        observer, _coordinator, _entry, _hass = _observer()
        seen: list[str] = []

        def _failing() -> None:
            raise RuntimeError("listener broke")

        observer.add_listener(_failing)
        observer.add_listener(lambda: seen.append("second"))
        with caplog.at_level("DEBUG"):
            assert await observer.async_refresh(T0) is True
        assert seen == ["second"]
        assert observer.last_success == T0
        assert any("listener failed" in record.getMessage() for record in caplog.records)


class TestLevelLabels:
    def test_missing_labels_fall_back_to_the_level_keys(self):
        observer, _coordinator, _entry, _hass = _observer()
        labels = observer.level_labels()
        assert labels["reduced"] == "reduced"
        assert labels["normal"] == "normal"
        assert labels["comfort"] == "comfort"
        assert labels["off"] == "off"
        assert labels["charging"] == "charging"
        assert labels["boost"] == "boost"
        assert labels["on"] == "on"
        assert labels["other"] == "other"

    async def test_unavailable_translations_fall_back_to_the_level_keys(self, monkeypatch, caplog):
        """A failing translation load is noted once and the level keys stay the labels."""
        observer, _coordinator, _entry, _hass = _observer()

        async def _raise(*_args, **_kwargs):
            raise RuntimeError("translation service down")

        monkeypatch.setattr(web_time_programs, "async_get_translations", _raise)
        with caplog.at_level("DEBUG"):
            # The label failure must not fail the read itself.
            assert await observer.async_refresh(T0) is True
        assert observer.last_success == T0
        labels = observer.level_labels()
        assert labels["normal"] == "normal"
        assert labels["other"] == "other"
        assert any("labels are unavailable" in record.getMessage() for record in caplog.records)


class TestStaleness:
    def test_a_fresh_observer_is_stale_before_its_first_read(self):
        observer, _coordinator, _entry, _hass = _observer()
        assert observer.last_success is None
        assert observer.is_stale(T0) is True


class TestNoWrites:
    async def test_the_observer_never_touches_a_write_method(self):
        observer, coordinator, entry, _hass = _observer()
        await observer.async_refresh(T0)
        for call in coordinator.mock_calls:
            assert "write" not in call[0] and "save" not in call[0] and "set_" not in call[0]
        # The only entry interaction is the per-tick task creation (stubbed
        # on the entry mock, so no direct entry method call is recorded).
        assert entry.mock_calls == []


async def test_release_during_direct_refresh_discards_result():
    observer, coordinator, _, _ = _observer()
    calls = []
    observer.add_listener(lambda: calls.append(True))

    async def release():
        observer.release()
        return _tree()

    coordinator.async_web_settings_tree = AsyncMock(side_effect=release)
    assert not await observer.async_refresh(T0)
    assert observer.last_success is None and not observer.programs and not calls and not observer._listeners


async def test_release_cancels_a_refresh_started_by_a_tick():
    """Unload never waits on a refresh stuck on the controller: the task is cancelled."""
    released = asyncio.Event()

    async def _slow_tree():
        await released.wait()
        return _tree()

    observer, coordinator, entry, _hass = _observer()
    coordinator.async_web_settings_tree = AsyncMock(side_effect=_slow_tree)

    await observer.async_tick(T0)
    await _drain()
    task = observer._refresh_task
    assert task is not None and not task.done()

    observer.release()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert task.cancelled()
    assert observer.last_success is None and observer.programs == ()

    # A released observer schedules nothing further.
    await observer.async_tick(T0 + timedelta(minutes=1))
    await _drain()
    entry.async_create_task.assert_called_once()
