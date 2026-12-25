"""Button platform for IDM Heatpump."""

from __future__ import annotations

# IDM Heatpump for Home Assistant
# © 2026 Xerolux — unofficial community integration for IDM Navigator 2.0 / 10 heat pumps
# Created by Xerolux | https://github.com/Xerolux/idm-heatpump-hass
# SPDX-License-Identifier: MIT
import logging
from typing import Any

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from idm_heatpump import RegisterDef

from .ai_advisor import REPORT_TYPES
from .ai_advisor_entities import IdmAiReportButton
from .connection_entities import connection_button_entities
from .const import (
    CONF_AI_ADVISOR,
    CONF_FEATURE_PROFILE,
    DEFAULT_FEATURE_PROFILE,
    DOMAIN,
    FEATURE_PROFILE_SMART,
)
from .coordinator import IdmCoordinator
from .device_hierarchy import build_subdevice_info
from .dhw_boost import DhwBoostError, DhwBoostManager, async_get_dhw_boost_manager
from .dhw_boost_services import (
    _translate_boost_error,
)
from .entity import build_device_info
from .error_messages import classify_write_error, write_error_placeholders
from .web_control_entities import web_control_button_entities

_LOGGER = logging.getLogger(__name__)

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the IDM button platform."""
    coordinator: IdmCoordinator = entry.runtime_data.coordinator

    entities: list[ButtonEntity] = []
    if getattr(coordinator, "update_interval", True) is not None:
        # The acknowledge is model-specific — holding register 1999 on the shared
        # 2.0/10 family, coil c3000 on Navigator 1.0/1.7 — and only the detected
        # map's own register is used. The former synthetic fallback wrote 1999
        # even on models where that address is undocumented, so a map without an
        # acknowledge gets no button at all instead of a wrong one (issue #319).
        acknowledge_register = coordinator.get_register("error_acknowledge")
        if isinstance(acknowledge_register, RegisterDef) and acknowledge_register.writable:
            entities.append(IdmAcknowledgeErrorsButton(coordinator, acknowledge_register))
        # Navigator 1.0/1.7 only: c3003 (Vorrangladung anfordern) is a momentary
        # command coil, so it is a button writing ON exactly once — a switch would
        # also write 0, which the coil must never receive (issue #319). Gated on
        # writability, the entity appears together with the idm-heatpump-api map
        # that makes the coil writable and write-only.
        priority_register = coordinator.get_register("demand_dhw_17")
        if isinstance(priority_register, RegisterDef) and priority_register.writable:
            entities.append(IdmDhwPriorityChargeButton(coordinator, priority_register))
        mode_register = coordinator.get_register("system_mode")
        setpoint_register = coordinator.get_register("dhw_setpoint")
        temperature_register = coordinator.get_register("dhw_temp_top")
        if (
            entry.options.get(CONF_FEATURE_PROFILE, DEFAULT_FEATURE_PROFILE) == FEATURE_PROFILE_SMART
            and isinstance(mode_register, RegisterDef)
            and mode_register.writable
            and isinstance(setpoint_register, RegisterDef)
            and setpoint_register.writable
            and isinstance(temperature_register, RegisterDef)
        ):
            boost = await async_get_dhw_boost_manager(coordinator)
            entities.extend(
                [
                    IdmDhwBoostStartButton(coordinator, boost),
                    IdmDhwBoostCancelButton(coordinator, boost),
                ]
            )
    if entry.options.get(CONF_AI_ADVISOR, False) is True:
        entities.extend(IdmAiReportButton(coordinator, kind) for kind in REPORT_TYPES)
        entities.extend(IdmAiReportButton(coordinator, kind, read_saved=True) for kind in REPORT_TYPES)
    if getattr(entry.runtime_data, "knx_bridge", None) is not None:
        entities.append(IdmKnxResendValuesButton(coordinator))
    entities.extend(web_control_button_entities(coordinator))
    entities += connection_button_entities(coordinator)

    if getattr(entry, "options", {}).get("bridge_diagnostics") is True:
        from .bridge_entities import BridgeRevoke

        if entry.options.get("bridge_control_hash"):
            entities.append(BridgeRevoke(entry))
    async_add_entities(entities)


class _IdmRegisterPulseButton(CoordinatorEntity[IdmCoordinator], ButtonEntity):
    """One-shot write of a fixed value to a register resolved by name.

    The coordinator's write path dispatches on the register type: holding
    registers go out as FC16 word writes, coils as FC05 single-coil writes.
    """

    _attr_has_entity_name = True

    def __init__(self, coordinator: IdmCoordinator, register: RegisterDef, unique_suffix: str) -> None:
        """Initialize the button with the model's own register."""
        super().__init__(coordinator)
        assert coordinator.config_entry is not None
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{unique_suffix}"
        self._register = register

    @property
    def device_info(self) -> DeviceInfo:
        return build_subdevice_info(self.coordinator, self._register.name) or build_device_info(self.coordinator)

    async def async_press(self) -> None:
        """Handle the button press."""
        try:
            await self.coordinator.async_write_register(self._register, 1)
            _LOGGER.debug("Pulsed %s via %s", type(self).__name__, self._register.name)
        except HomeAssistantError:
            # The coordinator already raised a translated, actionable error —
            # the write cooldown names the remaining wait. Reclassifying it
            # replaced that with the generic "could not be written" message and
            # hid the real reason from the user (#237).
            raise
        except Exception as err:
            translation_key = classify_write_error(err)
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key=translation_key,
                translation_placeholders=write_error_placeholders(self._register.name, err),
            ) from err


class IdmAcknowledgeErrorsButton(_IdmRegisterPulseButton):
    """Button to acknowledge errors on the heat pump.

    ``_register`` is the detected model's own acknowledge register: holding
    register 1999 on the shared Navigator 2.0/10 family (FC16 write of 1),
    coil c3000 on Navigator 1.0/1.7 (FC05 single-coil write of ON).
    """

    _attr_translation_key = "acknowledge_errors"
    _attr_icon = "mdi:alert-circle-check"

    def __init__(self, coordinator: IdmCoordinator, acknowledge_register: RegisterDef) -> None:
        """Initialize the button with the model's acknowledge register."""
        super().__init__(coordinator, acknowledge_register, "acknowledge_errors")


class IdmDhwPriorityChargeButton(_IdmRegisterPulseButton):
    """Button requesting a DHW priority charge on Navigator 1.0/1.7.

    ``_register`` is coil c3003 of the 1.x map (ma_de_812049 Rev.1,
    "Anforderung Vorrangladung"): a momentary command bit the controller
    executes immediately, so the button writes ON exactly once and never
    resets it. Manual use only — the official table puts the coil block
    under the EEPROM note, so no schedule or timed automation (issue #319).
    """

    _attr_translation_key = "dhw_priority_charge"
    _attr_icon = "mdi:water-plus"

    def __init__(self, coordinator: IdmCoordinator, priority_register: RegisterDef) -> None:
        """Initialize the button with the model's priority-charge register."""
        super().__init__(coordinator, priority_register, "dhw_priority_charge")


class _IdmDhwBoostButtonBase(
    CoordinatorEntity[IdmCoordinator],
    ButtonEntity,
):
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: IdmCoordinator,
        manager: DhwBoostManager,
        unique_suffix: str,
    ) -> None:
        super().__init__(coordinator)
        self._manager = manager
        assert coordinator.config_entry is not None
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{unique_suffix}"

    @property
    def device_info(self) -> DeviceInfo:
        return build_subdevice_info(self.coordinator, "dhw_boost") or build_device_info(self.coordinator)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return self._manager.state_attributes


class IdmDhwBoostStartButton(_IdmDhwBoostButtonBase):
    """Start DHW boost with the safe default target and timeout."""

    _attr_translation_key = "dhw_boost_start"
    _attr_icon = "mdi:water-boiler-alert"

    def __init__(self, coordinator: IdmCoordinator, manager: DhwBoostManager) -> None:
        super().__init__(coordinator, manager, "dhw_boost_start")

    async def async_press(self) -> None:
        try:
            await self._manager.async_start(
                target_temperature=self._manager.default_target_temperature,
                timeout_minutes=self._manager.default_timeout_minutes,
            )
        except DhwBoostError as err:
            raise _translate_boost_error(err) from err


class IdmDhwBoostCancelButton(_IdmDhwBoostButtonBase):
    """Cancel DHW boost and restore the exact previous values."""

    _attr_translation_key = "dhw_boost_cancel"
    _attr_icon = "mdi:water-boiler-off"

    def __init__(self, coordinator: IdmCoordinator, manager: DhwBoostManager) -> None:
        super().__init__(coordinator, manager, "dhw_boost_cancel")

    @property
    def available(self) -> bool:
        return super().available and self._manager.active

    async def async_press(self) -> None:
        try:
            await self._manager.async_cancel()
        except DhwBoostError as err:
            raise _translate_boost_error(err) from err


class IdmKnxResendValuesButton(CoordinatorEntity[IdmCoordinator], ButtonEntity):
    """Republish all currently known KNX object values onto the bus."""

    _attr_has_entity_name = True
    _attr_translation_key = "knx_resend_values"
    _attr_icon = "mdi:bus-clock"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: IdmCoordinator) -> None:
        super().__init__(coordinator)
        assert coordinator.config_entry is not None
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_knx_resend_values"

    @property
    def device_info(self) -> DeviceInfo:
        return build_device_info(self.coordinator)

    async def async_press(self) -> None:
        assert self.coordinator.config_entry is not None
        bridge = getattr(self.coordinator.config_entry.runtime_data, "knx_bridge", None)
        resend = getattr(bridge, "resend_all", None)
        if not callable(resend):
            raise HomeAssistantError("KNX bridge is not enabled or not running")
        resend()
