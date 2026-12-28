"""Deferred control changes survive the controller's echo of the previous value.

After an accepted write the controller reports the previous value for a poll
or two (documented in the 2026-09 audit). ``ManualWrites`` took its baseline
from the coordinator snapshot, so a second selection made inside the EEPROM
window was discarded as an "external change" as soon as the snapshot ran
from the new value to the echo and back. These tests pin the baseline to the
value the integration itself wrote, while a genuine change made elsewhere
still cancels the selection.
"""

from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import AsyncMock

import pytest
from idm_heatpump import DataType, RegisterDef

from tests.test_coordinator import _make_coordinator

_GUARD = ValueError("EEPROM-sensitive register was written too recently (try again in 0.0s)")
_REG = RegisterDef(1032, DataType.UCHAR, "dhw_setpoint", writable=True, eeprom_sensitive=True)


def _ready(mock_hass: Any, mock_config_entry: Any) -> tuple[Any, Any]:
    """A connected coordinator holding 50 in the register, with a live retry task factory."""
    coord, client = _make_coordinator(mock_hass, mock_config_entry, write_cooldown_seconds=0)
    coord.data = {_REG.name: 50}
    coord.last_update_success = True
    coord.async_request_refresh = AsyncMock()
    mock_config_entry.async_create_background_task.side_effect = lambda hass, coro, name: asyncio.create_task(coro)
    client.simulate_write.side_effect = [None, _GUARD, None]
    client.read_register = AsyncMock(return_value=52)
    return coord, client


def _pending(coord: Any) -> dict[int, Any]:
    return coord.manual_writes.pending


async def test_the_echo_after_an_accepted_write_does_not_cancel_the_selection(
    mock_hass: Any, mock_config_entry: Any
) -> None:
    coord, client = _ready(mock_hass, mock_config_entry)

    await coord.async_write_register(_REG, 52, confirm=False)
    coord.data = {_REG.name: 50}  # the confirmation poll echoes the previous value
    await coord.manual_writes.submit(_REG, 53)
    assert _pending(coord)[_REG.address].value == 53

    coord.manual_writes.observe({_REG.name: 52})  # the controller catches up with the accepted write

    assert _REG.address in _pending(coord)
    await _pending(coord)[_REG.address].task
    assert client.write_register.await_args_list[-1].args == (_REG, 53)
    await coord.async_shutdown()


async def test_the_echo_while_the_snapshot_holds_the_accepted_value_does_not_cancel(
    mock_hass: Any, mock_config_entry: Any
) -> None:
    coord, client = _ready(mock_hass, mock_config_entry)

    await coord.async_write_register(_REG, 52, confirm=False)  # snapshot: optimistic 52
    await coord.manual_writes.submit(_REG, 53)
    coord.manual_writes.observe({_REG.name: 50})  # the confirmation refresh echoes 50

    assert _REG.address in _pending(coord)
    await _pending(coord)[_REG.address].task
    assert client.write_register.await_args_list[-1].args == (_REG, 53)
    await coord.async_shutdown()


async def test_a_value_changed_elsewhere_still_cancels_the_selection(mock_hass: Any, mock_config_entry: Any) -> None:
    coord, client = _ready(mock_hass, mock_config_entry)

    await coord.async_write_register(_REG, 52, confirm=False)
    coord.data = {_REG.name: 50}
    await coord.manual_writes.submit(_REG, 53)
    task = _pending(coord)[_REG.address].task
    coord.manual_writes.observe({_REG.name: 55})  # someone changed it at the controller

    assert _REG.address not in _pending(coord)
    with pytest.raises(asyncio.CancelledError):
        await task
    assert client.write_register.await_count == 1
    await coord.async_shutdown()


async def test_a_snapshot_that_matches_no_written_value_keeps_the_strict_baseline(
    mock_hass: Any, mock_config_entry: Any
) -> None:
    """The written value and its predecessor only count while the snapshot shows one of them."""
    coord, _client = _ready(mock_hass, mock_config_entry)

    await coord.async_write_register(_REG, 52, confirm=False)
    coord.data = {_REG.name: 55}  # changed elsewhere before the selection
    await coord.manual_writes.submit(_REG, 53)
    task = _pending(coord)[_REG.address].task
    coord.manual_writes.observe({_REG.name: 52})

    assert _REG.address not in _pending(coord)
    with pytest.raises(asyncio.CancelledError):
        await task
    await coord.async_shutdown()


async def test_reselecting_the_value_the_integration_wrote_writes_nothing(
    mock_hass: Any, mock_config_entry: Any
) -> None:
    """The snapshot shows the echo 50, the register holds our 52: 52 is already in place."""
    coord, client = _ready(mock_hass, mock_config_entry)

    await coord.async_write_register(_REG, 52, confirm=False)
    coord.data = {_REG.name: 50}
    await coord.manual_writes.submit(_REG, 52)

    assert not _pending(coord)
    assert client.write_register.await_count == 1
    await coord.async_shutdown()


async def test_selecting_the_echoed_previous_value_is_written(mock_hass: Any, mock_config_entry: Any) -> None:
    """The snapshot shows the echo 50, the register holds our 52: choosing 50 is a real change."""
    coord, client = _ready(mock_hass, mock_config_entry)

    await coord.async_write_register(_REG, 52, confirm=False)
    coord.data = {_REG.name: 50}
    await coord.manual_writes.submit(_REG, 50)
    coord.manual_writes.observe({_REG.name: 52})

    assert _pending(coord)[_REG.address].value == 50
    await _pending(coord)[_REG.address].task
    assert client.write_register.await_args_list[-1].args == (_REG, 50)
    await coord.async_shutdown()


async def test_a_readback_that_still_echoes_at_retry_time_cancels_with_a_log(
    mock_hass: Any, mock_config_entry: Any, caplog: pytest.LogCaptureFixture
) -> None:
    coord, client = _ready(mock_hass, mock_config_entry)
    client.read_register = AsyncMock(return_value=50)

    await coord.async_write_register(_REG, 52, confirm=False)
    coord.data = {_REG.name: 50}
    await coord.manual_writes.submit(_REG, 53)
    coord.manual_writes.observe({_REG.name: 52})

    await _pending(coord)[_REG.address].task

    assert not _pending(coord)
    assert client.write_register.await_count == 1
    assert any("still reports" in record.message for record in caplog.records)
    await coord.async_shutdown()
