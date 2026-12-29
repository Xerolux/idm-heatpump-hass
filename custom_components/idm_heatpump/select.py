"""Select platform for IDM Heatpump."""

from __future__ import annotations

# IDM Heatpump for Home Assistant
# © 2026 Xerolux — unofficial community integration for IDM Navigator 2.0 / 10 heat pumps
# Created by Xerolux | https://github.com/Xerolux/idm-heatpump-hass
# SPDX-License-Identifier: MIT
import re
from typing import Any

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .adapter_enums import get_slug_map_and_key
from .const import DOMAIN, CircuitMode
from .coordinator import IdmCoordinator
from .entity import IdmEntity, async_write_translated, should_add_entity
from .manual_writes import displayed_value
from .registers import sort_entity_descriptions
from .web_control_entities import (
    web_control_heatingcircuit_select_entities,
    web_control_select_entities,
)
from .web_data import manual_cooling_offered

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: IdmCoordinator = entry.runtime_data.coordinator
    entities: list[SelectEntity] = [
        IdmSelect(coordinator, desc_info["register"], desc_info["description"])
        for desc_info in sort_entity_descriptions(coordinator.select_descriptions)
        if should_add_entity(coordinator, desc_info["register"], as_writable_control=True)
        and desc_info["register"].enum_options
    ]
    entities.extend(web_control_select_entities(coordinator))
    entities.extend(web_control_heatingcircuit_select_entities(coordinator))
    async_add_entities(entities)


class IdmSelect(IdmEntity, SelectEntity):
    _writable_control = True

    _enum_slug_map: dict[int, str] | None
    _enum_slug_reverse: dict[str, int] | None

    def __init__(self, coordinator: IdmCoordinator, reg: Any, entity_desc: Any) -> None:
        super().__init__(coordinator, reg, entity_desc)
        slug_map, t_key = get_slug_map_and_key(reg.name)
        excluded: set[int] = set(getattr(reg, "exclude_from_write", None) or [])
        self._excluded_write_values: frozenset[int] = frozenset(excluded)
        circuit_match = re.fullmatch(r"hc_([a-g])_mode", reg.name)
        self._mode_circuit = circuit_match[1].upper() if circuit_match else None
        self._enum_slug_map = slug_map
        self._enum_slug_reverse = (
            {v: k for k, v in slug_map.items() if k not in excluded} if slug_map is not None else None
        )

        if slug_map is not None:
            self._attr_options = [v for k, v in slug_map.items() if k not in excluded]
            self._attr_translation_key = t_key
        elif reg.enum_options is not None:
            # Mirror the slug-map branch above: exclude_from_write must be
            # honored regardless of whether this register has a translation
            # slug map, or a forbidden/reserved enum value becomes selectable
            # and writable here even though library_adapter.py's own
            # description builder already filters it out.
            self._attr_options = [v for k, v in reg.enum_options.items() if k not in excluded]
        else:
            self._attr_options = []

    @property
    def options(self) -> list[str]:
        """Keep the current mode visible but don't offer unsupported cooling."""
        if (
            self._mode_circuit is not None
            and manual_cooling_offered(self.coordinator.web_supplement, self._mode_circuit) is False
            and self.current_option != "manual_cooling"
        ):
            return [option for option in self._attr_options if option != "manual_cooling"]
        return self._attr_options

    @property
    def current_option(self) -> str | None:
        if not self.coordinator.data:
            return None
        if self.is_writable_control() and self._value_is_sentinel():
            return None
        raw = displayed_value(self.coordinator, self._register)
        if raw is None or isinstance(raw, bool):
            return None
        try:
            int_raw = int(raw)
        except (TypeError, ValueError, OverflowError):
            return None
        if self._enum_slug_map is not None:
            return self._enum_slug_map.get(int_raw)
        options = self._register.enum_options
        if options is None:
            return None
        return options.get(int_raw)

    def _option_to_value(self, option: str) -> int:
        normalized_option = option.casefold()
        if self._enum_slug_reverse is not None:
            if option in self._enum_slug_reverse:
                return self._enum_slug_reverse[option]
            if normalized_option in self._enum_slug_reverse:
                return self._enum_slug_reverse[normalized_option]
            raise ValueError(f"Unknown option: {option}")
        options = self._register.enum_options
        if options is None:
            raise ValueError(f"No options defined: {option}")
        for key, val in options.items():
            if key in self._excluded_write_values:
                continue
            if val == option or str(val).casefold() == normalized_option:
                return key
        raise ValueError(f"Unknown option: {option}")

    async def async_select_option(self, option: str) -> None:
        value = self._option_to_value(option)
        if self._mode_circuit is not None and value == CircuitMode.MANUAL_COOL:
            circuit = self._mode_circuit

            def ensure_cooling_offered() -> None:
                if manual_cooling_offered(self.coordinator.web_supplement, circuit) is False:
                    raise HomeAssistantError(
                        translation_domain=DOMAIN,
                        translation_key="climate_cooling_not_offered",
                        translation_placeholders={"circuit": circuit},
                    )

            await async_write_translated(
                self.coordinator,
                self._register,
                value,
                action_label=f"select {self._register.name}={option}",
                manual=True,
                precondition=ensure_cooling_offered,
            )
            return
        await self._async_write_register(value, action_label=f"select {self._register.name}={option}")
