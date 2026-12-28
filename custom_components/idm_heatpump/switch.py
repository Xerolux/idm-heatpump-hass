"""Switch platform for IDM Heatpump."""

from __future__ import annotations

# IDM Heatpump for Home Assistant
# © 2026 Xerolux — unofficial community integration for IDM Navigator 2.0 / 10 heat pumps
# Created by Xerolux | https://github.com/Xerolux/idm-heatpump-hass
# SPDX-License-Identifier: MIT
from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import IdmCoordinator
from .entity import IdmEntity, should_add_entity
from .manual_writes import displayed_value
from .registers import sort_entity_descriptions
from .room_forwarding_entities import room_forwarding_switch_entities
from .room_temp_forwarding import RoomTempForwarder

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: IdmCoordinator = entry.runtime_data.coordinator
    entities: list[SwitchEntity] = [
        IdmSwitch(coordinator, desc_info["register"], desc_info["description"])
        for desc_info in sort_entity_descriptions(coordinator.switch_descriptions)
        if should_add_entity(coordinator, desc_info["register"], as_writable_control=True)
    ]
    # isinstance (not a truthiness check): runtime data is absent in web-only
    # mode and mocked wholesale in tests, and neither may grow switches.
    forwarder = getattr(entry.runtime_data, "room_temp_forwarder", None)
    if isinstance(forwarder, RoomTempForwarder):
        entities.extend(room_forwarding_switch_entities(coordinator, forwarder))
    async_add_entities(entities)


class IdmSwitch(IdmEntity, SwitchEntity):
    _writable_control = True

    @property
    def is_on(self) -> bool | None:
        if not self.coordinator.data:
            return False
        if self.is_writable_control() and self._value_is_sentinel():
            return None
        value = displayed_value(self.coordinator, self._register)
        return bool(value) if value is not None else False

    async def _async_turn(self, state: bool) -> None:
        action = "on" if state else "off"
        await self._async_write_register(state, action_label=f"turn {action} {self._register.name}")

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._async_turn(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._async_turn(False)
