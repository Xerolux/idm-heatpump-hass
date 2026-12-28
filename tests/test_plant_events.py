"""Tests for plant events: the edges between two coordinator snapshots."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest
from idm_heatpump import MODEL_NAVIGATOR_10, DataType, IdmModelInfo, RegisterDef, build_register_map

from custom_components.idm_heatpump import plant_events
from custom_components.idm_heatpump.const import DOMAIN
from custom_components.idm_heatpump.plant_events import (
    COMPRESSOR_STARTED,
    COMPRESSOR_STOPPED,
    DEFROST_ENDED,
    DEFROST_STARTED,
    EVENT_IDM_HEATPUMP_EVENT,
    FAULT_CLEARED,
    FAULT_RAISED,
    INTERNAL_MESSAGE_CHANGED,
    OPERATING_MODE_CHANGED,
    PLANT_EVENT_TYPES,
    PlantEventTracker,
    detect_plant_events,
)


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
        address=1099,
        datatype=DataType.UCHAR,
        name="hp_sum_alarm",
        binary=True,
    )
    return registers


_REGISTERS = _registers()
_UNUSED: set[str] = set()


def _snapshot(
    *,
    compressor: int = 0,
    mode: int = 1,
    alarm: int = 0,
    message: float = 0.0,
) -> dict[str, Any]:
    return {
        "compressor_status_1": compressor,
        "compressor_status_2": 0,
        "compressor_status_3": 0,
        "compressor_status_4": 0,
        "hp_operating_mode": mode,
        "hp_sum_alarm": alarm,
        "internal_message": message,
    }


def _events(previous: Any, current: Any) -> list[dict[str, Any]]:
    return detect_plant_events(previous, current, _UNUSED, _REGISTERS.get)


def test_event_types_are_unique_and_stable() -> None:
    assert len(set(PLANT_EVENT_TYPES)) == len(PLANT_EVENT_TYPES) == 8


def test_first_observation_reports_no_edge() -> None:
    assert _events(None, _snapshot(compressor=1, alarm=1)) == []


def test_empty_previous_snapshot_reports_no_edge() -> None:
    assert _events({}, _snapshot(compressor=1)) == []


def test_compressor_start_and_stop() -> None:
    assert _events(_snapshot(), _snapshot(compressor=1)) == [{"type": COMPRESSOR_STARTED, "compressors_on": [1]}]
    assert _events(_snapshot(compressor=1), _snapshot()) == [{"type": COMPRESSOR_STOPPED, "compressors_on": []}]


def test_cascade_lists_every_compressor_that_runs() -> None:
    after = {**_snapshot(), "compressor_status_2": 1, "compressor_status_3": 1}
    assert _events(_snapshot(), after) == [{"type": COMPRESSOR_STARTED, "compressors_on": [2, 3]}]


def test_restart_inside_a_defrost_is_not_a_compressor_start() -> None:
    """The controller restarts the compressor for the defrost itself (#757)."""
    assert _events(_snapshot(compressor=0, mode=8), _snapshot(compressor=1, mode=8)) == []


def test_defrost_started_and_ended_with_the_mode_change() -> None:
    heating = _snapshot(compressor=1, mode=1)
    defrost = _snapshot(compressor=0, mode=8)
    assert _events(heating, defrost) == [
        {"type": COMPRESSOR_STOPPED, "compressors_on": []},
        {"type": OPERATING_MODE_CHANGED, "previous_mode": "heating", "mode": "defrost"},
        {"type": DEFROST_STARTED},
    ]
    assert _events(defrost, heating) == [
        {"type": COMPRESSOR_STARTED, "compressors_on": [1]},
        {"type": OPERATING_MODE_CHANGED, "previous_mode": "defrost", "mode": "heating"},
        {"type": DEFROST_ENDED},
    ]


def test_operating_mode_change_without_defrost() -> None:
    assert _events(_snapshot(mode=1), _snapshot(mode=4)) == [
        {"type": OPERATING_MODE_CHANGED, "previous_mode": "heating", "mode": "dhw"}
    ]


def test_fault_raised_and_cleared() -> None:
    assert _events(_snapshot(), _snapshot(alarm=1)) == [{"type": FAULT_RAISED}]
    assert _events(_snapshot(alarm=1), _snapshot()) == [{"type": FAULT_CLEARED}]


def test_internal_message_change_carries_code_and_text() -> None:
    payload = _events(_snapshot(), _snapshot(message=234))[0]
    assert payload["type"] == INTERNAL_MESSAGE_CHANGED
    assert payload["message_code"] == 234
    assert payload["message_text"]
    assert "warning" in payload
    assert _events(_snapshot(message=234), _snapshot(message=234.0)) == []


def test_undocumented_mode_value_is_no_mode_change() -> None:
    assert _events(_snapshot(mode=1), _snapshot(mode=5)) == []
    assert _events(_snapshot(mode=5), _snapshot(mode=1)) == []


def test_unused_and_missing_registers_report_no_edge() -> None:
    before, after = _snapshot(), _snapshot(compressor=1, alarm=1)
    unused = {"compressor_status_1", "hp_sum_alarm"}
    assert detect_plant_events(before, after, unused, _REGISTERS.get) == []
    assert _events({"hp_operating_mode": 1}, {"hp_operating_mode": 4}) == [
        {"type": OPERATING_MODE_CHANGED, "previous_mode": "heating", "mode": "dhw"}
    ]


def test_tracker_fires_one_event_per_edge_with_the_main_device_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    hass = MagicMock()
    main = SimpleNamespace(id="device-1", identifiers={(DOMAIN, "entry-1")})
    child = SimpleNamespace(id="device-2", identifiers={(DOMAIN, "entry-1:hc_a")})
    monkeypatch.setattr(plant_events.dr, "async_get", lambda _hass: object())
    monkeypatch.setattr(plant_events.dr, "async_entries_for_config_entry", lambda _registry, _entry_id: [child, main])
    tracker = PlantEventTracker(hass, "entry-1", _REGISTERS.get)
    fired = tracker.process(_snapshot(), _snapshot(compressor=1, alarm=1), _UNUSED)
    assert [event["type"] for event in fired] == [COMPRESSOR_STARTED, FAULT_RAISED]
    assert [call.args for call in hass.bus.async_fire.call_args_list] == [
        (EVENT_IDM_HEATPUMP_EVENT, {"device_id": "device-1", "type": COMPRESSOR_STARTED, "compressors_on": [1]}),
        (EVENT_IDM_HEATPUMP_EVENT, {"device_id": "device-1", "type": FAULT_RAISED}),
    ]
    # The device lookup is cached after the first batch.
    monkeypatch.setattr(plant_events.dr, "async_entries_for_config_entry", lambda *_args: [])
    assert tracker.process(_snapshot(alarm=1), _snapshot(), _UNUSED) == [{"type": FAULT_CLEARED}]


def test_staging_a_cascade_is_no_start_unless_a_compressor_comes_on() -> None:
    """A stage-down step stops compressors but starts none; a stage-up starts one."""
    three = {**_snapshot(compressor=1), "compressor_status_2": 1, "compressor_status_3": 1}
    one = _snapshot(compressor=1)
    assert _events(three, one) == []
    assert _events(three, _snapshot()) == [{"type": COMPRESSOR_STOPPED, "compressors_on": []}]
    # A further compressor coming on is a start; the payload lists all that run now.
    assert _events(one, {**one, "compressor_status_2": 1}) == [{"type": COMPRESSOR_STARTED, "compressors_on": [1, 2]}]


def test_restart_with_the_defrost_bit_set_is_not_a_compressor_start() -> None:
    """The suppression follows the defrost bit, also in undocumented combinations."""
    assert _events(_snapshot(compressor=0, mode=9), _snapshot(compressor=1, mode=9)) == []


def test_undefined_registers_report_no_edge() -> None:
    before, after = _snapshot(), _snapshot(compressor=1, alarm=1)
    undefined = {"compressor_status_1", "hp_sum_alarm"}

    def getter(name: str) -> RegisterDef | None:
        return None if name in undefined else _REGISTERS.get(name)

    assert detect_plant_events(before, after, set(), getter) == []


def test_unused_mode_and_message_registers_report_no_edge() -> None:
    before, after = _snapshot(mode=1, message=0.0), _snapshot(mode=4, message=234)
    unused = {"hp_operating_mode", "internal_message"}
    assert detect_plant_events(before, after, unused, _REGISTERS.get) == []


def test_unreadable_mode_values_report_no_mode_edge() -> None:
    before = _snapshot(mode=4)
    assert _events(before, {**_snapshot(), "hp_operating_mode": True}) == []
    assert _events(before, {**_snapshot(), "hp_operating_mode": "heating"}) == []
    assert _events(before, {**_snapshot(), "hp_operating_mode": float("nan")}) == []


def test_absent_compressors_reading_255_do_not_count_as_running() -> None:
    """With unused-register filtering off, an absent compressor keeps answering 255."""
    registers = build_register_map(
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

    def detect(previous: Any, current: Any) -> list[dict[str, Any]]:
        return detect_plant_events(previous, current, set(), registers.get)

    off = _snapshot()
    running = _snapshot(compressor=1)
    for snapshot in (off, running):
        snapshot.update({key: 255 for key in ("compressor_status_2", "compressor_status_3", "compressor_status_4")})
    assert detect(off, running) == [{"type": COMPRESSOR_STARTED, "compressors_on": [1]}]
    assert detect(running, off) == [{"type": COMPRESSOR_STOPPED, "compressors_on": []}]


def test_tracker_looks_the_main_device_up_again_until_it_exists(monkeypatch: pytest.MonkeyPatch) -> None:
    hass = MagicMock()
    devices: list[SimpleNamespace] = []
    monkeypatch.setattr(plant_events.dr, "async_get", lambda _hass: object())
    monkeypatch.setattr(plant_events.dr, "async_entries_for_config_entry", lambda *_args: devices)
    tracker = PlantEventTracker(hass, "entry-1", _REGISTERS.get)
    tracker.process(_snapshot(), _snapshot(compressor=1), _UNUSED)
    devices.append(SimpleNamespace(id="device-1", identifiers={(DOMAIN, "entry-1")}))
    tracker.process(_snapshot(), _snapshot(compressor=1), _UNUSED)
    assert [call.args[1]["device_id"] for call in hass.bus.async_fire.call_args_list] == [None, "device-1"]


def test_combined_defrost_edges_are_independent_of_named_modes():
    assert _events(_snapshot(mode=1), _snapshot(mode=9)) == [{"type": DEFROST_STARTED}]
    assert _events(_snapshot(mode=9), _snapshot(mode=8)) == []
    assert _events(_snapshot(mode=9), _snapshot(mode=1)) == [{"type": DEFROST_ENDED}]
    assert _events(_snapshot(mode=255), _snapshot(mode=1)) == []


def test_a_register_without_sentinel_metadata_filters_nothing() -> None:
    """Without sentinel metadata nothing counts as absent; the plain decode decides."""
    registers = {key: SimpleNamespace(name=key) for key in _REGISTERS}

    def detect(previous: Any, current: Any) -> list[dict[str, Any]]:
        return detect_plant_events(previous, current, set(), registers.get)

    # A register that carries no sentinel values cannot hide the running bit.
    assert detect(_snapshot(), _snapshot(compressor=1)) == [{"type": COMPRESSOR_STARTED, "compressors_on": [1]}]
    # The absent-compressor reading 255 is decoded as "on" instead, so the
    # edge is reported the same way - visible instead of silently dropped.
    started = detect(_snapshot(), _snapshot(compressor=255))
    assert started == [{"type": COMPRESSOR_STARTED, "compressors_on": [1]}]


def test_an_unhashable_reading_is_no_sentinel_and_no_edge() -> None:
    """A reading the sentinel lookup cannot hash is kept, decoded, and no edge lies."""
    registers = {key: SimpleNamespace(name=key, sentinel_values={255}) for key in _REGISTERS}

    def detect(previous: Any, current: Any) -> list[dict[str, Any]]:
        return detect_plant_events(previous, current, set(), registers.get)

    # The undecodable list reading is not a sentinel and decodes to "off",
    # so no compressor start is fabricated - and nothing raises.
    assert detect(_snapshot(), {**_snapshot(), "compressor_status_1": [1]}) == []
    assert detect(_snapshot(), _snapshot(compressor=1)) == [{"type": COMPRESSOR_STARTED, "compressors_on": [1]}]


def test_a_non_numeric_message_change_still_fires_the_change_event() -> None:
    """A message the code cannot parse as a number fires the edge without code or text."""
    before = _snapshot(message=0.0)
    after = {**_snapshot(), "internal_message": "F23"}
    assert _events(before, after) == [{"type": INTERNAL_MESSAGE_CHANGED}]
