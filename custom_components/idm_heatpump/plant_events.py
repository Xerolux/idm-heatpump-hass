"""Plant events: compressor, defrost, operating-mode and fault edges on the bus.

The tracker compares two coordinator snapshots and fires one
``idm_heatpump_event`` per edge. It keeps no state of its own: the previous
snapshot is the state, so the first poll after a reload or a communication gap
has nothing to compare against and never reports an edge.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping
from typing import Any, Final

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

from .binary_semantics import binary_value_is_on
from .const import DOMAIN
from .internal_messages import error_code_attributes, internal_message_text

EVENT_IDM_HEATPUMP_EVENT: Final = "idm_heatpump_event"

COMPRESSOR_STARTED: Final = "compressor_started"
COMPRESSOR_STOPPED: Final = "compressor_stopped"
DEFROST_STARTED: Final = "defrost_started"
DEFROST_ENDED: Final = "defrost_ended"
OPERATING_MODE_CHANGED: Final = "operating_mode_changed"
FAULT_RAISED: Final = "fault_raised"
FAULT_CLEARED: Final = "fault_cleared"
INTERNAL_MESSAGE_CHANGED: Final = "internal_message_changed"

#: Every event type, in the order the automation editor lists the triggers.
PLANT_EVENT_TYPES: Final = (
    COMPRESSOR_STARTED,
    COMPRESSOR_STOPPED,
    DEFROST_STARTED,
    DEFROST_ENDED,
    OPERATING_MODE_CHANGED,
    FAULT_RAISED,
    FAULT_CLEARED,
    INTERNAL_MESSAGE_CHANGED,
)

_COMPRESSOR_KEYS: Final = tuple(f"compressor_status_{index}" for index in range(1, 5))
#: Register 1090 is a bitflag; only its single documented values name a mode,
#: exactly as in the operation analysis.
_OPERATING_MODES: Final[dict[int, str]] = {
    0: "standby",
    1: "heating",
    2: "cooling",
    4: "dhw",
    8: "defrost",
}
_DEFROST: Final = 8

RegisterGetter = Callable[[str], Any]


def _compressors_on(
    data: Mapping[str, Any],
    unused_registers: set[str],
    register_getter: RegisterGetter,
) -> frozenset[int] | None:
    """Return the compressors reported on, or None when none of them is valid."""
    on: set[int] = set()
    seen = False
    for key in _COMPRESSOR_KEYS:
        value = data.get(key)
        if key in unused_registers or value is None:
            continue
        register = register_getter(key)
        if register is None:
            continue
        seen = True
        if binary_value_is_on(register, value):
            on.add(int(key[-1]))
    return frozenset(on) if seen else None


def _operating_mode(data: Mapping[str, Any], unused_registers: set[str]) -> int | None:
    """Return one documented operating-mode value, or None."""
    if "hp_operating_mode" in unused_registers:
        return None
    value = data.get("hp_operating_mode")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if not math.isfinite(value):
        return None
    numeric = int(value)
    return numeric if numeric in _OPERATING_MODES else None


def _is_on(
    key: str,
    data: Mapping[str, Any],
    unused_registers: set[str],
    register_getter: RegisterGetter,
) -> bool | None:
    """Return the decoded binary state of one register, or None when it is not valid."""
    value = data.get(key)
    if key in unused_registers or value is None:
        return None
    register = register_getter(key)
    if register is None:
        return None
    return binary_value_is_on(register, value)


def detect_plant_events(
    previous: Mapping[str, Any] | None,
    current: Mapping[str, Any],
    unused_registers: set[str],
    register_getter: RegisterGetter,
) -> list[dict[str, Any]]:
    """Return the plant events between two snapshots, in a stable order.

    ``previous`` is the last complete snapshot; ``None`` after a reload means
    every source only reconciles and nothing is reported.
    """
    if previous is None:
        return []

    events: list[dict[str, Any]] = []
    mode = _operating_mode(current, unused_registers)
    mode_before = _operating_mode(previous, unused_registers)

    compressors = _compressors_on(current, unused_registers, register_getter)
    compressors_before = _compressors_on(previous, unused_registers, register_getter)
    if compressors is not None and compressors_before is not None and compressors != compressors_before:
        if not compressors:
            events.append({"type": COMPRESSOR_STOPPED, "compressors_on": []})
        elif mode != _DEFROST:
            # The controller stops and restarts the compressor for every
            # defrost. Like the operation analysis, that restart belongs to
            # the defrost event and is not a compressor start (#757).
            events.append({"type": COMPRESSOR_STARTED, "compressors_on": sorted(compressors)})

    if mode is not None and mode_before is not None and mode != mode_before:
        events.append(
            {
                "type": OPERATING_MODE_CHANGED,
                "previous_mode": _OPERATING_MODES[mode_before],
                "mode": _OPERATING_MODES[mode],
            }
        )
        if mode == _DEFROST:
            events.append({"type": DEFROST_STARTED})
        elif mode_before == _DEFROST:
            events.append({"type": DEFROST_ENDED})

    alarm = _is_on("hp_sum_alarm", current, unused_registers, register_getter)
    alarm_before = _is_on("hp_sum_alarm", previous, unused_registers, register_getter)
    if alarm is not None and alarm_before is not None and alarm != alarm_before:
        events.append({"type": FAULT_RAISED if alarm else FAULT_CLEARED})

    message = current.get("internal_message")
    message_before = previous.get("internal_message")
    if (
        message is not None
        and message_before is not None
        and "internal_message" not in unused_registers
        and message != message_before
    ):
        payload: dict[str, Any] = {"type": INTERNAL_MESSAGE_CHANGED}
        try:
            payload["message_code"] = int(message)
        except (TypeError, ValueError, OverflowError):
            pass
        text = internal_message_text(message)
        if text is not None:
            payload["message_text"] = text
        payload.update(error_code_attributes(message) or {})
        events.append(payload)

    return events


class PlantEventTracker:
    """Fires every plant edge as ``idm_heatpump_event`` on the Home Assistant bus."""

    def __init__(self, hass: HomeAssistant, entry_id: str, register_getter: RegisterGetter) -> None:
        self._hass = hass
        self._entry_id = entry_id
        self._register_getter = register_getter
        self._device_id: str | None = None

    def device_id(self) -> str | None:
        """Return the registry id of the entry's main device once it exists."""
        if self._device_id is None:
            registry = dr.async_get(self._hass)
            device = next(
                (
                    candidate
                    for candidate in dr.async_entries_for_config_entry(registry, self._entry_id)
                    if (DOMAIN, self._entry_id) in candidate.identifiers
                ),
                None,
            )
            self._device_id = device.id if device is not None else None
        return self._device_id

    def process(
        self,
        previous: Mapping[str, Any] | None,
        current: Mapping[str, Any],
        unused_registers: set[str],
    ) -> list[dict[str, Any]]:
        """Fire one event per edge between the snapshots and return them."""
        events = detect_plant_events(previous, current, unused_registers, self._register_getter)
        if not events:
            return events
        device_id = self.device_id()
        for event in events:
            self._hass.bus.async_fire(EVENT_IDM_HEATPUMP_EVENT, {"device_id": device_id, **event})
        return events
