"""Passive bridge diagnostics and local revocation."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any

from homeassistant.components.button import ButtonEntity
from homeassistant.components.sensor import SensorEntity
from homeassistant.helpers.device_registry import DeviceInfo

from .const import DOMAIN

FIELDS = {
    "link": None,
    "phase": None,
    "requested": "W",
    "owned": "W",
    "actual": "W",
    "lease": "s",
    "heartbeat": "s",
    "failsafe": None,
    "comparison": None,
    "last_command": None,
    "manual": None,
    "restart": "s",
}


def device(entry: Any) -> DeviceInfo:
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id + "_eebus")},
        name="EEBUS & Netzsteuerung",
    )


class BridgeSensor(SensorEntity):
    _attr_has_entity_name = True
    _attr_should_poll = True

    def __init__(self, entry: Any, key: str) -> None:
        self.entry = entry
        self.key = key
        self._attr_device_info = device(entry)
        self._attr_unique_id = f"{entry.entry_id}_bridge_{key}"
        self._attr_translation_key = "bridge_" + key
        self._attr_native_unit_of_measurement = FIELDS[key]

    @property
    def native_value(self) -> str | int | None:
        manager = getattr(self.entry.runtime_data, "bridge_limit", None)
        if not manager:
            return None
        now = datetime.now(UTC).timestamp()
        sample = manager.sample
        fresh = 0 <= now - sample.get("at", 0) <= 35
        data = manager.coordinator.data or {}
        actual = data.get("power_consumption_hp")
        beat = sample.get("beat")
        timer = manager.timer
        restart = data.get("restart_lockout_seconds")
        analysis = getattr(self.entry.runtime_data, "operation_analysis", None)
        ended = getattr(analysis, "last_cycle_ended", None)
        minutes = self.entry.options.get("bridge_standstill", 0)
        if (
            restart is None
            and minutes
            and isinstance(ended, datetime)
            and ended.tzinfo
            and manager.coordinator.last_update_success
            and analysis is not None
            and analysis.current_cycle_started is None
            and data.get("compressor_status_1") in (False, 0)
            and not any(data.get(f"compressor_status_{n}") for n in range(2, 5))
        ):
            age = now - ended.timestamp()
            if 0 <= age < minutes * 60:
                restart = int(minutes * 60 - age + 0.999)

        values: dict[str, Any] = {
            "link": "online" if fresh else "offline",
            "phase": sample.get("state") if fresh else None,
            "requested": sample.get("watts") if fresh else None,
            "owned": manager.expected,
            "actual": round(actual * 1000)
            if isinstance(actual, (float, int))
            and not isinstance(actual, bool)
            and 0 <= actual <= 100000
            and manager.coordinator.last_update_success
            else None,
            "lease": max(0, int(timer.when() - asyncio.get_running_loop().time()))
            if timer and not manager.releasing
            else None,
            "heartbeat": max(0, int(now - beat)) if fresh and beat else None,
            "failsafe": ("active" if sample.get("state") == "failsafe" else "inactive") if fresh else None,
            "comparison": sample.get("comparison") if fresh else None,
            "last_command": manager.command,
            "manual": "check" if manager.releasing or manager.closed or manager.command == "external" else "clear",
            "restart": restart if type(restart) is int and restart >= 0 else None,
        }
        value = values[self.key]
        return value if isinstance(value, (str, int)) else None


class BridgeRevoke(ButtonEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "bridge_revoke"

    def __init__(self, entry: Any) -> None:
        self.entry = entry
        self._attr_device_info = device(entry)
        self._attr_unique_id = f"{entry.entry_id}_bridge_revoke"

    async def async_press(self) -> None:
        m = self.entry.runtime_data.bridge_limit
        m.closed = True
        options = dict(self.entry.options)
        options.pop("bridge_control_hash", None)
        try:
            await m.stop()
        finally:
            m.hass.config_entries.async_update_entry(self.entry, options=options)
