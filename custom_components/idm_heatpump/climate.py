"""Climate platform for IDM Heatpump."""

from __future__ import annotations

# IDM Heatpump for Home Assistant
# © 2026 Xerolux — unofficial community integration for IDM Navigator 2.0 / 10 heat pumps
# Created by Xerolux | https://github.com/Xerolux/idm-heatpump-hass
# SPDX-License-Identifier: MIT
import logging
import math
import re
from typing import Any, Final

from homeassistant.components.climate import ClimateEntity
from homeassistant.components.climate.const import (
    PRESET_COMFORT,
    PRESET_ECO,
    PRESET_NONE,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from idm_heatpump import RegisterDef

from .adapter_metadata import native_step_for_register
from .const import DOMAIN, CircuitMode, HeatPumpStatus, RoomMode
from .coordinator import IdmCoordinator
from .device_hierarchy import build_subdevice_info
from .differential_circuits import configured_differential_circuits
from .entity import async_write_translated, build_device_info
from .manual_writes import displayed_value
from .temperature_plausibility import is_uninitialized_temperature
from .web_climate_entities import web_climate_entities
from .web_data import manual_cooling_offered

_LOGGER = logging.getLogger(__name__)

PARALLEL_UPDATES = 0

_HC_REGEX = re.compile(r"^hc_([a-g])_")
_ZM_ROOM_REGEX = re.compile(r"^zm(\d+)_room(\d+)_")


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the IDM climate platform."""
    coordinator: IdmCoordinator = entry.runtime_data.coordinator

    entities: list[ClimateEntity] = []

    entities.extend(web_climate_entities(coordinator))

    if getattr(coordinator, "update_interval", True) is not None:
        # Find heating circuits
        circuits = set()
        for reg in coordinator.active_registers:
            match = _HC_REGEX.search(reg.name)
            if match:
                circuits.add(match.group(1))

        differential = configured_differential_circuits(coordinator)
        for circuit in circuits:
            if circuit in differential:
                continue
            mode_reg = coordinator.get_register(f"hc_{circuit}_mode")
            target_reg = coordinator.get_register(f"hc_{circuit}_room_setpoint_heat_normal")
            current_reg = coordinator.get_register(f"hc_{circuit}_room_temp")

            if mode_reg and target_reg:
                entities.append(IdmHeatingCircuitClimate(coordinator, circuit, mode_reg, target_reg, current_reg))

        # Find zone rooms
        zone_rooms = set()
        for reg in coordinator.active_registers:
            match = _ZM_ROOM_REGEX.search(reg.name)
            if match:
                zone_rooms.add((int(match.group(1)), int(match.group(2))))

        for zone, room in zone_rooms:
            prefix = f"zm{zone}_room{room}"
            mode_reg = coordinator.get_register(f"{prefix}_mode")
            target_reg = coordinator.get_register(f"{prefix}_setpoint")
            current_reg = coordinator.get_register(f"{prefix}_temp")

            if mode_reg and target_reg and current_reg:
                entities.append(IdmZoneRoomClimate(coordinator, zone, room, mode_reg, target_reg, current_reg))

    if entities:
        async_add_entities(entities)


class IdmClimateBase(CoordinatorEntity[IdmCoordinator], ClimateEntity):
    """Base class for IDM climate entities."""

    _attr_has_entity_name = True
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS

    def __init__(
        self,
        coordinator: IdmCoordinator,
        mode_reg: RegisterDef,
        target_reg: RegisterDef,
        current_reg: RegisterDef | None,
        unique_id: str,
    ) -> None:
        """Initialize."""
        super().__init__(coordinator)
        self._mode_reg = mode_reg
        self._target_reg = target_reg
        self._current_reg = current_reg
        assert coordinator.config_entry is not None
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{unique_id}"
        self._attr_min_temp = min_val if (min_val := self._target_reg.min_val) is not None else 10.0
        self._attr_max_temp = max_val if (max_val := self._target_reg.max_val) is not None else 35.0
        self._attr_target_temperature_step = native_step_for_register(self._target_reg)

    @property
    def device_info(self) -> DeviceInfo:
        return build_subdevice_info(self.coordinator, self._mode_reg.name) or build_device_info(self.coordinator)

    @property
    def available(self) -> bool:
        if not super().available:
            return False
        data = self.coordinator.data
        if not data:
            return False
        # A usable Eco/cooling target may exist without a normal setpoint.
        # Keep mode selection available if the active target alone is absent.
        target = self._selected_target()
        if target is None or target.name not in data or target.name in self.coordinator.unused_registers:
            target = self._target_reg
        for reg in (self._mode_reg, target):
            if reg.name not in data:
                return False
            if reg.name in self.coordinator.unused_registers:
                return False
        return True

    async def _async_write_register(self, reg: RegisterDef, value: Any, *, action_label: str) -> None:
        await async_write_translated(self.coordinator, reg, value, action_label=action_label, manual=True)

    def _usable_temperature(self, reg: RegisterDef | None) -> float | None:
        """Return one register value that is safe to publish as a temperature.

        A circuit without a physical room sensor still answers its register,
        with the unused sentinel the API declares for it (often NaN, an
        infinity or -1). Publishing that produced a room temperature of ``nan``
        or ``-1 °C`` on the climate card. The register set is the authority on
        what counts as unused, so this reuses the coordinator's per-poll result
        instead of introducing sentinel literals here. A sensor that is not
        wired at all answers with uninitialized memory (about -327 °C, #668);
        that band is equally not a publishable temperature.
        """
        data = self.coordinator.data
        if reg is None or not data:
            return None
        value = displayed_value(self.coordinator, reg)
        if value is None or reg.name in self.coordinator.unused_registers:
            return None
        if is_uninitialized_temperature(value):
            return None
        try:
            numeric = float(value)
        except (TypeError, ValueError):
            return None
        return numeric if math.isfinite(numeric) else None

    @property
    def native_current_temperature(self) -> float | None:
        """Return the current temperature."""
        return self._usable_temperature(self._current_reg)

    def _selected_target(self) -> RegisterDef | None:
        return self._target_reg

    def _mode_target_name(self) -> str | None:
        """The register the selected mode keeps its room target in, if the mode has its own."""
        return None

    @property
    def native_target_temperature(self) -> float | None:
        """Return the target temperature."""
        return self._usable_temperature(self._selected_target())

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Set new target temperature.

        Routed through the coordinator's centralized write path (see
        ``IdmCoordinator.async_write_register``) so optimistic updates, alias
        handling, the write_rejected repair issue and the background refresh
        are all handled in one place.
        """
        temp = kwargs.get(ATTR_TEMPERATURE)
        if temp is None:
            return

        target = self._selected_target()
        if target is None or (target is not self._target_reg and self._usable_temperature(target) is None):
            # Name the register that is unusable: the Eco or cooling target of
            # the selected mode. Only a mode the integration does not know
            # leaves the mode register as the one to report.
            if target is not None:
                unsupported = target.name
            else:
                unsupported = self._mode_target_name() or self._mode_reg.name
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="write_not_supported",
                translation_placeholders={"register": unsupported},
            )
        await self._async_write_target(target, temp)
        _LOGGER.debug("Set %s target temperature to %s", self._attr_unique_id, temp)

    async def _async_write_target(self, target: RegisterDef, value: Any) -> None:
        await self._async_write_register(target, value, action_label="set target temperature for")

    async def _async_write_mode(self, value: int) -> None:
        """Write a mode-register value through the centralized coordinator path.

        Subclasses translate their HVAC/preset selection into a raw register
        value and delegate here so optimistic updates, alias handling, the
        write_rejected repair issue and the background refresh stay consistent
        with every other writable platform.
        """
        await self._async_write_register(self._mode_reg, value, action_label="set mode for")

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Set new target hvac mode."""
        raise NotImplementedError()


_HEATING_CIRCUIT_HVAC_MODES: Final[list[HVACMode]] = [
    HVACMode.OFF,
    HVACMode.AUTO,
    HVACMode.HEAT,
    HVACMode.COOL,
]
_HEATING_CIRCUIT_PRESET_MODES: Final[list[str]] = [PRESET_NONE, PRESET_ECO]

# Values of hc_<x>_active_mode. 0 is off and 255 means "not configured", both
# of which read as idle for a circuit whose mode is not OFF.
_CIRCUIT_ACTIVE_HEATING: Final = 1
_CIRCUIT_ACTIVE_COOLING: Final = 2


class IdmHeatingCircuitClimate(IdmClimateBase):
    """Climate entity for a heating circuit."""

    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.PRESET_MODE
        | ClimateEntityFeature.TURN_OFF
        | ClimateEntityFeature.TURN_ON
    )

    def __init__(
        self,
        coordinator: IdmCoordinator,
        circuit: str,
        mode_reg: RegisterDef,
        target_reg: RegisterDef,
        current_reg: RegisterDef | None,
    ) -> None:
        """Initialize the heating circuit climate."""
        super().__init__(coordinator, mode_reg, target_reg, current_reg, f"climate_hc_{circuit}")
        self._attr_hvac_modes = _HEATING_CIRCUIT_HVAC_MODES
        self._attr_preset_modes = _HEATING_CIRCUIT_PRESET_MODES
        self._circuit = circuit.upper()
        self._attr_translation_key = "heating_circuit"
        self._attr_translation_placeholders = {"circuit": self._circuit}
        # Per-circuit state: 0 off, 1 heating, 2 cooling, 255 not configured.
        # hvac_action used the plant-wide hp_operating_mode, which reports what
        # the heat pump is doing, not this circuit — so every circuit showed
        # "heating" while one was heating, and during a hot water charge as
        # well, although no circuit water was moving.
        self._active_mode_register = f"hc_{circuit.lower()}_active_mode"

    @property
    def hvac_modes(self) -> list[HVACMode]:
        """Match explicit per-circuit cooling capability, when known."""
        if (
            manual_cooling_offered(self.coordinator.web_supplement, self._circuit) is False
            and self.hvac_mode != HVACMode.COOL
        ):
            return [mode for mode in self._attr_hvac_modes if mode != HVACMode.COOL]
        return self._attr_hvac_modes

    def _mode_value(self) -> Any:
        return displayed_value(self.coordinator, self._mode_reg)

    def _selected_target(self) -> RegisterDef | None:
        return self._target_for_mode(self._mode_value())

    def _target_for_mode(self, mode: Any) -> RegisterDef | None:
        if mode is not None and (isinstance(mode, bool) or mode not in tuple(CircuitMode)):
            return None
        if mode == CircuitMode.ECO:
            suffix = "heat_eco"
        elif mode == CircuitMode.MANUAL_COOL:
            suffix = "cool_normal"
        else:
            return self._target_reg
        return self.coordinator.get_register(f"hc_{self._circuit.lower()}_room_setpoint_{suffix}")

    def _mode_target_name(self) -> str | None:
        """The register the selected mode keeps its room target in, if mode-specific.

        Names the unusable register when a write is refused; every other mode,
        including one the integration does not know, answers ``None``.
        """
        mode = self._mode_value()
        if mode == CircuitMode.ECO:
            return f"hc_{self._circuit.lower()}_room_setpoint_heat_eco"
        if mode == CircuitMode.MANUAL_COOL:
            return f"hc_{self._circuit.lower()}_room_setpoint_cool_normal"
        return None

    async def _async_write_target(self, target: RegisterDef, value: Any) -> None:
        def ensure_profile() -> None:
            # The card may display a requested mode that has not been sent
            # yet. Never edit its dormant profile, or silently redirect the
            # user's temperature to the currently active profile.
            confirmed = self._target_for_mode((self.coordinator.data or {}).get(self._mode_reg.name))
            displayed = self._selected_target()
            if confirmed != target or displayed != target:
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="climate_profile_changed",
                    translation_placeholders={"circuit": self._circuit},
                )

        # Checked under the same queue lock as mode writes and again before a
        # deferred target write, so an intervening transition cannot redirect
        # the user's intended setpoint. Explicit number entities stay independent.
        await async_write_translated(
            self.coordinator,
            target,
            value,
            action_label="set target temperature for",
            manual=True,
            precondition=ensure_profile,
        )

    @property
    def min_temp(self) -> float:
        target = self._selected_target()
        return target.min_val if target and target.min_val is not None else self._attr_min_temp

    @property
    def max_temp(self) -> float:
        target = self._selected_target()
        return target.max_val if target and target.max_val is not None else self._attr_max_temp

    @property
    def hvac_mode(self) -> HVACMode | None:
        if not self.coordinator.data:
            return None
        val = self._mode_value()
        if val == CircuitMode.OFF:
            return HVACMode.OFF
        if val == CircuitMode.TIMED:
            return HVACMode.AUTO
        if val in (CircuitMode.NORMAL, CircuitMode.ECO, CircuitMode.MANUAL_HEAT):
            return HVACMode.HEAT
        if val == CircuitMode.MANUAL_COOL:
            return HVACMode.COOL
        return None

    @property
    def supported_features(self) -> ClimateEntityFeature:
        """Advertise presets only when selecting one cannot switch HVAC mode."""
        features = self._attr_supported_features
        if self.hvac_mode != HVACMode.HEAT:
            features &= ~ClimateEntityFeature.PRESET_MODE
        return features

    @property
    def preset_modes(self) -> list[str] | None:
        """Follow the current displayed heating profile, including queued modes."""
        return self._attr_preset_modes if self.hvac_mode == HVACMode.HEAT else None

    @property
    def preset_mode(self) -> str | None:
        if not self.coordinator.data:
            return None
        val = self._mode_value()
        if val == CircuitMode.ECO:
            return PRESET_ECO
        if val in (CircuitMode.NORMAL, CircuitMode.MANUAL_HEAT):
            return PRESET_NONE
        return None

    @property
    def hvac_action(self) -> HVACAction | None:
        """Report what this circuit is doing, not what the plant is doing."""
        data = self.coordinator.data
        if not data:
            return None
        if self.hvac_mode == HVACMode.OFF:
            return HVACAction.OFF

        active_mode = data.get(self._active_mode_register)
        if active_mode is not None and self._active_mode_register not in self.coordinator.unused_registers:
            try:
                active = int(active_mode)
            except (TypeError, ValueError, OverflowError):
                return HVACAction.IDLE
            if active == _CIRCUIT_ACTIVE_HEATING:
                return HVACAction.HEATING
            if active == _CIRCUIT_ACTIVE_COOLING:
                return HVACAction.COOLING
            return HVACAction.IDLE

        # The circuit does not report its own state (older firmware, or the
        # register is not polled). Fall back to the plant status, which at
        # least distinguishes an idle plant from a running one.
        status_val = data.get("hp_operating_mode")
        if status_val is not None:
            try:
                status = HeatPumpStatus(int(status_val))
            except (TypeError, ValueError, OverflowError):
                return HVACAction.IDLE
            if HeatPumpStatus.HEATING in status:
                return HVACAction.HEATING
            if HeatPumpStatus.COOLING in status:
                return HVACAction.COOLING
        return HVACAction.IDLE

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        if hvac_mode == HVACMode.OFF:
            val = CircuitMode.OFF
        elif hvac_mode == HVACMode.AUTO:
            val = CircuitMode.TIMED
        elif hvac_mode == HVACMode.HEAT:
            val = CircuitMode.NORMAL
        elif hvac_mode == HVACMode.COOL:
            # Recheck inside the shared queue and before a deferred write;
            # a controller may have changed its offered modes in the meantime.
            def ensure_cooling_offered() -> None:
                if manual_cooling_offered(self.coordinator.web_supplement, self._circuit) is False:
                    raise HomeAssistantError(
                        translation_domain=DOMAIN,
                        translation_key="climate_cooling_not_offered",
                        translation_placeholders={"circuit": self._circuit},
                    )

            await async_write_translated(
                self.coordinator,
                self._mode_reg,
                CircuitMode.MANUAL_COOL,
                action_label="set mode for",
                manual=True,
                precondition=ensure_cooling_offered,
            )
            return
        else:
            return

        await self._async_write_mode(val)

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        """Set the preset mode without changing how the circuit is operated.

        ECO/NORMAL are heating-only register values (see ``hvac_mode``); there
        is no cooling-side ECO. Writing either while the circuit is in
        ``MANUAL_COOL`` would silently switch it from cooling to heating, so
        that case is rejected instead of overwritten. A circuit that is off or
        follows its time program is rejected for the same reason: the write
        would start it or leave the program. A preset is a comfort level, not
        an operating mode — the HVAC mode is the way to change that.
        """
        hvac_mode = self.hvac_mode
        if hvac_mode == HVACMode.COOL:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="preset_mode_unavailable_while_cooling",
                translation_placeholders={"circuit": self._circuit},
            )
        if hvac_mode in (HVACMode.OFF, HVACMode.AUTO):
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key=(
                    "preset_mode_unavailable_while_off"
                    if hvac_mode == HVACMode.OFF
                    else "preset_mode_unavailable_on_time_program"
                ),
                translation_placeholders={"circuit": self._circuit},
            )

        if preset_mode == PRESET_ECO:
            val = CircuitMode.ECO
        else:
            val = CircuitMode.NORMAL

        await self._async_write_mode(val)


_ZONE_ROOM_HVAC_MODES: Final[list[HVACMode]] = [HVACMode.OFF, HVACMode.AUTO, HVACMode.HEAT]
_ZONE_ROOM_PRESET_MODES: Final[list[str]] = [PRESET_NONE, PRESET_ECO, PRESET_COMFORT]


class IdmZoneRoomClimate(IdmClimateBase):
    """Climate entity for a zone module room."""

    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.PRESET_MODE
        | ClimateEntityFeature.TURN_OFF
        | ClimateEntityFeature.TURN_ON
    )

    def __init__(
        self,
        coordinator: IdmCoordinator,
        zone: int,
        room: int,
        mode_reg: RegisterDef,
        target_reg: RegisterDef,
        current_reg: RegisterDef,
    ) -> None:
        """Initialize the zone room climate."""
        super().__init__(coordinator, mode_reg, target_reg, current_reg, f"climate_zm{zone}_room{room}")
        self._attr_hvac_modes = _ZONE_ROOM_HVAC_MODES
        self._attr_preset_modes = _ZONE_ROOM_PRESET_MODES
        self._zone = zone
        self._room = room
        self._attr_translation_key = "zone_room"
        self._attr_translation_placeholders = {"zone": str(zone), "room": str(room)}

    @property
    def hvac_mode(self) -> HVACMode | None:
        if not self.coordinator.data:
            return None
        val = displayed_value(self.coordinator, self._mode_reg)
        if val == RoomMode.OFF:
            return HVACMode.OFF
        if val == RoomMode.AUTOMATIC:
            return HVACMode.AUTO
        if val in (RoomMode.NORMAL, RoomMode.ECO, RoomMode.COMFORT):
            return HVACMode.HEAT
        return None

    @property
    def preset_mode(self) -> str | None:
        if not self.coordinator.data:
            return None
        val = displayed_value(self.coordinator, self._mode_reg)
        if val == RoomMode.ECO:
            return PRESET_ECO
        if val == RoomMode.COMFORT:
            return PRESET_COMFORT
        if val == RoomMode.NORMAL:
            return PRESET_NONE
        return None

    @property
    def hvac_action(self) -> HVACAction | None:
        if not self.coordinator.data:
            return None
        if self.hvac_mode == HVACMode.OFF:
            return HVACAction.OFF
        # We assume heating if target > current + some tolerance, else idle
        target = self.native_target_temperature
        current = self.native_current_temperature
        if target is not None and current is not None and target > current + 0.2:
            return HVACAction.HEATING
        return HVACAction.IDLE

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        if hvac_mode == HVACMode.OFF:
            val = RoomMode.OFF
        elif hvac_mode == HVACMode.AUTO:
            val = RoomMode.AUTOMATIC
        elif hvac_mode == HVACMode.HEAT:
            val = RoomMode.NORMAL
        else:
            return

        await self._async_write_mode(val)

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        """Set the comfort level without switching the room on or off its program.

        ECO/COMFORT/NORMAL are manual levels. Written to a room that is off or
        follows the automatic program they would start it or leave the program,
        so the HVAC mode has to be chosen first.
        """
        hvac_mode = self.hvac_mode
        if hvac_mode in (HVACMode.OFF, HVACMode.AUTO):
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key=(
                    "zone_room_preset_mode_unavailable_while_off"
                    if hvac_mode == HVACMode.OFF
                    else "zone_room_preset_mode_unavailable_on_time_program"
                ),
                translation_placeholders={"zone": str(self._zone), "room": str(self._room)},
            )

        if preset_mode == PRESET_ECO:
            val = RoomMode.ECO
        elif preset_mode == PRESET_COMFORT:
            val = RoomMode.COMFORT
        else:
            val = RoomMode.NORMAL

        await self._async_write_mode(val)
