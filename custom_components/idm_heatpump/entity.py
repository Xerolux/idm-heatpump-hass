"""Base entity for IDM Heatpump integration."""

from __future__ import annotations

# IDM Heatpump for Home Assistant
# © 2026 Xerolux — unofficial community integration for IDM Navigator 2.0 / 10 heat pumps
# Created by Xerolux | https://github.com/Xerolux/idm-heatpump-hass
# SPDX-License-Identifier: MIT
import logging
import math
from collections.abc import Callable
from typing import Any

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import EntityDescription
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from idm_heatpump import RegisterDef

from .adapter_glt import is_external_power_measurement
from .const import DOMAIN
from .coordinator import IdmCoordinator
from .device_hierarchy import build_subdevice_info, is_configured_heating_circuit_register
from .entity_names import translation_for_register
from .error_messages import classify_write_error, write_error_detail, write_error_placeholders
from .manual_writes import async_manual_write
from .temperature_plausibility import is_uninitialized_temperature

_LOGGER = logging.getLogger(__name__)


def build_entity_unique_id(entry_id: str, entity_key: str) -> str:
    """Build a stable entity unique ID independent of connection settings."""
    return f"{entry_id}_{entity_key}"


def build_device_info(coordinator: IdmCoordinator) -> DeviceInfo:
    """Return the main device's info.

    The cache and the metadata it is keyed on belong to the coordinator; this
    stays as the name every platform already imports.
    """
    return coordinator.device_info()


def should_add_entity(
    coordinator: IdmCoordinator,
    register: RegisterDef,
    *,
    as_writable_control: bool = False,
) -> bool:
    """Return whether a register should be exposed as an entity.

    When ``as_writable_control`` is True and the register is writable, a present
    writable target is still exposed even if its current value is an unset
    sentinel (#172): external inputs must remain addressable when unset. Absent
    and Illegal-Data-Address registers are never exposed.

    The same exemption applies to every register of a heating circuit the user
    configured. Entities are only built while the config entry loads, so a
    circuit that reports its unused sentinel in that one snapshot — the normal
    state right after enabling it, or while it sits idle — would lose its
    read-only sensors until some later reload happens to catch better values.
    Availability still follows the live value, so a circuit without a physical
    sensor keeps reporting unavailable instead of a made-up reading.
    """
    if not coordinator.hide_unused:
        return True

    data = coordinator.data
    if not data:
        return True
    if register.name not in data:
        return False
    if as_writable_control and getattr(register, "writable", False):
        # Unsupported (Illegal Data Address) registers are never exposed, even
        # as writable controls; a present, supported writable target stays.
        return register.name not in getattr(coordinator, "unsupported_registers", ())
    if is_external_power_measurement(register.name):
        # Volatile GLT inputs can be unset while forwarding is off or before
        # its first write. Keep the read-only entity across reloads so a later
        # valid readback can recover it; availability still follows each poll.
        return register.name not in getattr(coordinator, "unsupported_registers", ())
    if is_configured_heating_circuit_register(coordinator, register.name):
        return register.name not in getattr(coordinator, "unsupported_registers", ())
    return not coordinator.is_register_unused(register.name, data.get(register.name))


async def async_write_translated(
    coordinator: IdmCoordinator,
    register: RegisterDef,
    value: Any,
    *,
    action_label: str,
    restoring: bool = False,
    manual: bool = False,
    precondition: Callable[[], None] | None = None,
) -> None:
    """Write one register, reporting failures through the translation contract.

    Every writable platform routes through here, so the contract — pass an
    already-translated error straight through, and turn anything else into a
    HomeAssistantError carrying a classified key — is stated once instead of
    once per platform.

    ``restoring`` marks the one kind of write the plant write protection lets
    through: giving back a value this integration established earlier. Only
    internal callers set it; no platform, service or HTTP path exposes it.
    """
    try:
        if restoring:
            await coordinator.async_write_register(register, value, restoring=True)
        elif manual:
            await async_manual_write(coordinator, register, value, precondition=precondition)
        else:
            await coordinator.async_write_register(register, value)
    except HomeAssistantError:
        # The coordinator already raised a translated, actionable error — the
        # write cooldown names the remaining wait. Reclassifying it replaced
        # that with the generic "could not be written" message and hid the real
        # reason from the user (#237).
        raise
    except Exception as err:
        translation_key = classify_write_error(err)
        log = _LOGGER.debug if translation_key == "write_eeprom_blocked" else _LOGGER.error
        log(
            "Could not %s %s (%s); Home Assistant will show the actionable %s message",
            action_label,
            register.name,
            write_error_detail(err),
            translation_key,
        )
        _LOGGER.debug("Technical IDM register write error", exc_info=True)
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key=translation_key,
            translation_placeholders=write_error_placeholders(register.name, err),
        ) from err


class IdmCoordinatorEntityBase(CoordinatorEntity[IdmCoordinator]):
    """Common base for coordinator entities that are not register-backed.

    Provides the shared device_info so non-Modbus entities (web sensors)
    stay in sync with the device-info contract
    instead of each re-declaring it.
    """

    _attr_has_entity_name = True

    @property
    def device_info(self) -> DeviceInfo:
        description = getattr(self, "entity_description", None)
        key = getattr(description, "key", None)
        # Existing calculated sensors without an explicit scope retain their
        # current device. IdmCalculatedSensor routes circuit-scoped values.
        if (
            isinstance(key, str)
            and not key.startswith("calculated_")
            and (subdevice := build_subdevice_info(self.coordinator, key))
        ):
            return subdevice
        return build_device_info(self.coordinator)


class IdmEntity(IdmCoordinatorEntityBase):
    """Base class for all register-backed IDM Heatpump entities."""

    _writable_control: bool = False

    def __init__(
        self,
        coordinator: IdmCoordinator,
        reg: RegisterDef,
        entity_desc: EntityDescription,
    ) -> None:
        super().__init__(coordinator)
        self._register = reg
        self.entity_description = entity_desc
        entry_id = coordinator.config_entry.entry_id  # type: ignore[union-attr]
        self._attr_unique_id = build_entity_unique_id(entry_id, reg.name)
        # Heating circuits and zone rooms share one translation key per
        # measurement; the circuit letter and the zone/room indexes reach the
        # translated name as placeholders.
        _, placeholders = translation_for_register(reg.name)
        if placeholders:
            self._attr_translation_placeholders = placeholders

    @property
    def device_info(self) -> DeviceInfo:
        """Return a subdevice only when hierarchy mode is enabled."""
        return build_subdevice_info(self.coordinator, self._register.name) or build_device_info(self.coordinator)

    async def _async_write_register(self, value: Any, *, action_label: str) -> None:
        """Write a value to this entity's register with centralized error handling."""
        await async_write_translated(self.coordinator, self._register, value, action_label=action_label, manual=True)

    def is_writable_control(self) -> bool:
        """Whether this entity is a writable control that stays available under sentinel."""
        return self._writable_control and bool(getattr(self._register, "writable", False))

    def _value_is_sentinel(self) -> bool:
        """Return True if the current register value is an unset sentinel.

        Reuses ``unused_registers`` / ``is_register_unused`` so no new sentinel
        literals are introduced and the read-only filter stays the single
        authority. Returns False when ``hide_unused`` is off (the user has opted
        into showing raw values).
        """
        data = self.coordinator.data
        if not data:
            return False
        unused = getattr(self.coordinator, "unused_registers", None)
        if isinstance(unused, (set, frozenset)):
            return self._register.name in unused
        return self.coordinator.is_register_unused(self._register.name, data.get(self._register.name))

    def _value_out_of_documented_range(self) -> bool:
        """Whether the current reading violates the register's documented range.

        1.x firmware documented before a status word exists answers its address
        with uninitialized memory instead of an Illegal Data Address rejection
        (Rev.0-era firmware on register 1502, issue #364); a reading outside
        the official MIN/MAX columns is garbage, not a measurement. Like the
        sentinel filter, it stays out of the way when ``hide_unused`` is off:
        users who opted into raw values keep seeing them. Non-finite IEEE-754
        values (NaN / Inf) are never serializable by Home Assistant regardless
        of ``hide_unused``.
        """
        data = self.coordinator.data
        if not data:
            return False
        value = data.get(self._register.name)
        if value is None or isinstance(value, bool) or not isinstance(value, (int, float)):
            return False
        if not math.isfinite(float(value)):
            return True
        if not self.coordinator.hide_unused:
            return False
        min_val = self._register.min_val
        max_val = self._register.max_val
        if min_val is not None and value < min_val:
            return True
        return max_val is not None and value > max_val

    def _value_is_uninitialized_temperature(self) -> bool:
        """Whether a temperature register reports uninitialized memory.

        An input without a wired sensor answers with uninitialized controller
        memory (about -327 °C on room-temperature register 1364, issue #668)
        instead of a documented sentinel, and the register declares no
        MIN/MAX, so the documented-range guard above cannot catch it. The
        same ``hide_unused`` gate applies: users who opted into raw values
        keep seeing the reading.
        """
        if not self.coordinator.hide_unused:
            return False
        if getattr(self._register, "unit", None) != "°C":
            return False
        data = self.coordinator.data
        if not data:
            return False
        return is_uninitialized_temperature(data.get(self._register.name))

    @property
    def available(self) -> bool:
        if not super().available:
            return False
        if not self.coordinator.data or self._register.name not in self.coordinator.data:
            return False
        garbage_reading = self._value_out_of_documented_range() or self._value_is_uninitialized_temperature()
        if garbage_reading and not (self.is_writable_control() and self._value_is_sentinel()):
            # A reading beyond the documented range is garbage rather than an
            # unset control. A documented sentinel (e.g. -1 for battery SoC)
            # can be outside the normal range and still means an unset input.
            # Unlike that sentinel case, genuine out-of-range data also takes
            # writable controls offline: acting on (or writing against) a
            # register whose readback is random memory is never safe.
            return False
        if self.is_writable_control():
            # A present writable control stays available even when its value is
            # an unset sentinel; it reports unknown state instead of going
            # unavailable (#172).
            return True
        # The coordinator precomputes the set of unused registers on every
        # successful poll (see IdmCoordinator._async_update_data). Reusing that
        # set here is O(1) and avoids recomputing the unused check for every
        # entity on every state update.
        return self._register.name not in self.coordinator.unused_registers
