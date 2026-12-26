"""Tests for the plant-event device triggers."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.idm_heatpump import device_trigger
from custom_components.idm_heatpump.const import DOMAIN
from custom_components.idm_heatpump.plant_events import EVENT_IDM_HEATPUMP_EVENT, PLANT_EVENT_TYPES

MAIN_DEVICE_ID = "main-device"
ENTRY_ID = "entry-1"


def _hass(device_ids: dict[str, set[tuple[str, str]]]) -> tuple[MagicMock, MagicMock]:
    hass = MagicMock()
    registry = SimpleNamespace(
        devices=device_ids,
        async_get=lambda device_id: (
            SimpleNamespace(identifiers=device_ids.get(device_id, set())) if device_id in device_ids else None
        ),
    )
    entries = {ENTRY_ID: SimpleNamespace(domain=DOMAIN)}
    hass.config_entries.async_get_entry = lambda entry_id: entries.get(entry_id)
    return hass, registry


async def test_main_device_lists_every_plant_event_type(monkeypatch: pytest.MonkeyPatch) -> None:
    hass, registry = _hass({MAIN_DEVICE_ID: {(DOMAIN, ENTRY_ID)}})
    monkeypatch.setattr(device_trigger.dr, "async_get", lambda _hass: registry)
    triggers = await device_trigger.async_get_triggers(hass, MAIN_DEVICE_ID)
    assert triggers == [
        {"platform": "device", "domain": DOMAIN, "device_id": MAIN_DEVICE_ID, "type": event_type}
        for event_type in PLANT_EVENT_TYPES
    ]


async def test_sub_devices_and_unknown_devices_get_no_triggers(monkeypatch: pytest.MonkeyPatch) -> None:
    hass, registry = _hass({"child": {(DOMAIN, ENTRY_ID + ":hc_a")}})
    monkeypatch.setattr(device_trigger.dr, "async_get", lambda _hass: registry)
    assert await device_trigger.async_get_triggers(hass, "child") == []
    assert await device_trigger.async_get_triggers(hass, "missing") == []


async def test_attach_delegates_to_the_event_trigger(monkeypatch: pytest.MonkeyPatch) -> None:
    attach = AsyncMock(return_value=lambda: None)
    monkeypatch.setattr(device_trigger.event_trigger, "async_attach_trigger", attach)
    hass = MagicMock()
    action = MagicMock()
    trigger_info = MagicMock()
    remove = await device_trigger.async_attach_trigger(
        hass, {"device_id": MAIN_DEVICE_ID, "type": "defrost_started"}, action, trigger_info
    )
    assert remove is attach.return_value
    config = attach.await_args.args[1]
    assert config == {
        "platform": "event",
        "event_type": EVENT_IDM_HEATPUMP_EVENT,
        "event_data": {"device_id": MAIN_DEVICE_ID, "type": "defrost_started"},
    }
    assert attach.await_args.args[2:] == (action, trigger_info)
    assert attach.await_args.kwargs == {"platform_type": "device"}
