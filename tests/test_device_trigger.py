"""Tests for the plant-event device triggers."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.idm_heatpump import device_trigger
from custom_components.idm_heatpump.const import DOMAIN
from custom_components.idm_heatpump.ha_compat import vol
from custom_components.idm_heatpump.plant_events import EVENT_IDM_HEATPUMP_EVENT
from custom_components.idm_heatpump.predictive_advisor import (
    EVENT_IDM_ADVISOR_ANOMALY,
    EVENT_IDM_ADVISOR_EFFICIENCY_WARNING,
    EVENT_IDM_ADVISOR_HEALTH_WARNING,
)

MAIN_DEVICE_ID = "main-device"
ENTRY_ID = "entry-1"


def _hass(device_ids: dict[str, set[tuple[str, str]]]) -> tuple[MagicMock, SimpleNamespace]:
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


async def test_main_device_lists_every_plant_and_advisor_trigger_type(monkeypatch: pytest.MonkeyPatch) -> None:
    hass, registry = _hass({MAIN_DEVICE_ID: {(DOMAIN, ENTRY_ID)}})
    monkeypatch.setattr(device_trigger.dr, "async_get", lambda _hass: registry)
    triggers = await device_trigger.async_get_triggers(hass, MAIN_DEVICE_ID)
    assert triggers == [
        {"platform": "device", "domain": DOMAIN, "device_id": MAIN_DEVICE_ID, "type": event_type}
        for event_type in device_trigger.TRIGGER_TYPES
    ]


async def test_sub_devices_and_unknown_devices_get_no_triggers(monkeypatch: pytest.MonkeyPatch) -> None:
    hass, registry = _hass({"child": {(DOMAIN, ENTRY_ID + ":hc_a")}})
    monkeypatch.setattr(device_trigger.dr, "async_get", lambda _hass: registry)
    assert await device_trigger.async_get_triggers(hass, "child") == []
    assert await device_trigger.async_get_triggers(hass, "missing") == []


async def test_sub_device_in_the_registry_shape_gets_no_triggers(monkeypatch: pytest.MonkeyPatch) -> None:
    """Optional sub-devices carry ``<entry_id>_heating_circuit_a`` identifiers."""
    hass, registry = _hass({"child-real": {(DOMAIN, f"{ENTRY_ID}_heating_circuit_a")}})
    monkeypatch.setattr(device_trigger.dr, "async_get", lambda _hass: registry)
    assert await device_trigger.async_get_triggers(hass, "child-real") == []


async def test_device_of_another_integration_gets_no_triggers(monkeypatch: pytest.MonkeyPatch) -> None:
    """A foreign identifier must not be answered with this integration's triggers."""
    hass, registry = _hass({"foreign": {("hue", "light-1")}})
    monkeypatch.setattr(device_trigger.dr, "async_get", lambda _hass: registry)
    hass.config_entries.async_get_entry = MagicMock(return_value=SimpleNamespace(domain="hue"))
    assert await device_trigger.async_get_triggers(hass, "foreign") == []
    hass.config_entries.async_get_entry.assert_not_called()


def test_trigger_schema_rejects_unknown_type_and_accepts_every_event_type() -> None:
    base = {"platform": "device", "domain": DOMAIN, "device_id": MAIN_DEVICE_ID}
    with pytest.raises(vol.Invalid):
        device_trigger.TRIGGER_SCHEMA({**base, "type": "not_a_plant_event"})
    for event_type in device_trigger.TRIGGER_TYPES:
        assert device_trigger.TRIGGER_SCHEMA({**base, "type": event_type})["type"] == event_type


@pytest.mark.parametrize(
    ("trigger_type", "event_type"),
    [
        ("defrost_started", EVENT_IDM_HEATPUMP_EVENT),
        ("advisor_anomaly", EVENT_IDM_ADVISOR_ANOMALY),
        ("advisor_health", EVENT_IDM_ADVISOR_HEALTH_WARNING),
        ("advisor_efficiency", EVENT_IDM_ADVISOR_EFFICIENCY_WARNING),
    ],
)
async def test_attach_delegates_to_the_event_trigger(
    monkeypatch: pytest.MonkeyPatch, trigger_type: str, event_type: str
) -> None:
    """Each trigger type subscribes to its own bus event, filtered to the device."""
    attach = AsyncMock(return_value=lambda: None)
    monkeypatch.setattr(device_trigger.event_trigger, "async_attach_trigger", attach)
    hass = MagicMock()
    action = MagicMock()
    trigger_info = MagicMock()
    remove = await device_trigger.async_attach_trigger(
        hass, {"device_id": MAIN_DEVICE_ID, "type": trigger_type}, action, trigger_info
    )
    assert remove is attach.return_value
    config = attach.await_args.args[1]
    assert config == {
        "platform": "event",
        "event_type": event_type,
        "event_data": {"device_id": MAIN_DEVICE_ID, "type": trigger_type},
    }
    assert attach.await_args.args[2:] == (action, trigger_info)
    assert attach.await_args.kwargs == {"platform_type": "device"}


def test_advisor_trigger_types_map_one_to_one_onto_their_bus_events() -> None:
    assert set(device_trigger.ADVISOR_TRIGGER_TYPES) == {"advisor_anomaly", "advisor_health", "advisor_efficiency"}
    assert set(device_trigger.ADVISOR_TRIGGER_TYPES.values()) == {
        EVENT_IDM_ADVISOR_ANOMALY,
        EVENT_IDM_ADVISOR_HEALTH_WARNING,
        EVENT_IDM_ADVISOR_EFFICIENCY_WARNING,
    }
    # The plant and advisor trigger types never collide.
    assert len(set(device_trigger.TRIGGER_TYPES)) == len(device_trigger.TRIGGER_TYPES)
