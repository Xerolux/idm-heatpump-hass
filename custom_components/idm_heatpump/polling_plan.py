"""Entity-aware Modbus polling plan for IDM Heatpump."""

from __future__ import annotations

import asyncio
import logging
import re
from collections.abc import Callable, Iterable
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er

from .adapter_glt import is_glt_measurement
from .calculated_sensors import (
    CALCULATED_SENSOR_DEFINITIONS,
    DIFFERENTIAL_TEMPERATURE_DEFINITIONS,
    FLOW_DEVIATION_DEFINITIONS,
    HP_FLOW_DEVIATION_DEFINITION,
)
from .const import THERMAL_POWER_REGISTERS
from .coordinator import IdmCoordinator

_LOGGER = logging.getLogger(__name__)

# Communication, alarm, operating-analysis and safe DHW restore registers are
# intentionally retained even when their UI entities are disabled. The DHW
# charge-hysteresis registers and demand bit feed the hot-water health check
# and its operation-analysis charge tracking (#713); they sit in batches next
# to always-required registers, so they add no physical Modbus request.
_ALWAYS_REQUIRED = frozenset(
    {
        "outdoor_temp",
        "internal_message",
        "system_mode",
        "dhw_temp_top",
        "dhw_setpoint",
        "demand_onetime_dhw",
        "dhw_charge_on_temp",
        "dhw_charge_off_temp",
        "dhw_demand",
        "hp_operating_mode",
        "hp_sum_alarm",
        "compressor_status_1",
        "compressor_status_2",
        "compressor_status_3",
        "compressor_status_4",
    }
)

# Derived from the calculated-sensor definitions themselves so a new derived
# sensor can never be silently starved of its source registers: an entry
# missing here would drop those registers from the entity-aware poll plan and
# leave the calculated sensor permanently unavailable.
_CALCULATED_DEPENDENCIES: dict[str, frozenset[str]] = {
    definition.key: frozenset((*definition.sources, *definition.any_of_sources))
    for definition in (
        *CALCULATED_SENSOR_DEFINITIONS,
        HP_FLOW_DEVIATION_DEFINITION,
        *FLOW_DEVIATION_DEFINITIONS,
        *DIFFERENTIAL_TEMPERATURE_DEFINITIONS,
    )
}
# OR-shaped sources (issue #353): the derived PV-surplus binary sensor
# evaluates whichever source half exists, so every candidate source register
# must stay polled while the entity is enabled.
_CALCULATED_DEPENDENCIES["calculated_pv_surplus_operation"] = frozenset(
    {"pv_surplus", "smart_grid_status", "power_consumption_hp", "hp_operating_mode"}
)

_HEATING_CLIMATE = re.compile(r"^climate_hc_([a-g])$")
_ZONE_CLIMATE = re.compile(r"^climate_zm(\d+)_room(\d+)$")


def _entity_dependencies(unique_suffix: str) -> set[str]:
    """Return register dependencies for non-register entity unique IDs."""
    if unique_suffix.endswith("_set") and is_glt_measurement(name := unique_suffix.removesuffix("_set")):
        # GLT Numbers have a distinct ID from their read-only Sensors. Keep
        # their readback even when no Sensor or automatic forwarder needs it.
        return {name}
    if unique_suffix == "heat_sink_flow_rate":
        return {"heat_sink_flow_temp"}
    if unique_suffix in _CALCULATED_DEPENDENCIES:
        return set(_CALCULATED_DEPENDENCIES[unique_suffix])
    if unique_suffix in {"energy_heater_share_month", "energy_heater_share_season"}:
        # The heater-share figures derive from the backup-heater energy
        # counter; without it the derived sensors would be starved of their
        # only source and stay permanently unavailable.
        return {"energy_electric_heater"}
    if unique_suffix.startswith("ai_"):
        return {"outdoor_temp", "hp_flow_temp", "hp_return_temp", "hp_operating_mode", "dhw_temp_top", "dhw_setpoint"}
    if unique_suffix == "assist_agent":
        return {
            "outdoor_temp",
            "hp_flow_temp",
            "hp_return_temp",
            "dhw_temp_top",
            "dhw_setpoint",
            "power_consumption_hp",
            *THERMAL_POWER_REGISTERS,
            "calculated_cop",
            "hp_operating_mode",
            "hp_sum_alarm",
            "error_number",
        }
    if unique_suffix == "water_heater":
        # dhw_temp is the Navigator 1.0/1.7 equivalent of the shared family's
        # dhw_temp_top; the intersection with the known register names keeps
        # whichever sensor the detected map actually offers.
        return {"dhw_temp_top", "dhw_temp", "dhw_setpoint"}
    if match := _HEATING_CLIMATE.fullmatch(unique_suffix):
        circuit = match.group(1)
        return {
            f"hc_{circuit}_mode",
            f"hc_{circuit}_room_setpoint_heat_normal",
            f"hc_{circuit}_room_setpoint_heat_eco",
            f"hc_{circuit}_room_setpoint_cool_normal",
            f"hc_{circuit}_room_temp",
            # hvac_action reports what this circuit is doing.
            f"hc_{circuit}_active_mode",
            # Fallback for a circuit that does not report its own state.
            "hp_operating_mode",
        }
    if match := _ZONE_CLIMATE.fullmatch(unique_suffix):
        zone, room = match.groups()
        prefix = f"zm{zone}_room{room}"
        return {
            f"{prefix}_mode",
            f"{prefix}_setpoint",
            f"{prefix}_temp",
            "hp_operating_mode",
        }
    return set()


def build_required_register_names(
    registry: Any,
    entry_id: str,
    known_register_names: Iterable[str],
    externally_required: Iterable[str] = (),
) -> set[str] | None:
    """Build the required register set or return None until registry data exists.

    ``externally_required`` carries the demand of consumers that read the
    coordinator snapshot without owning a Home Assistant entity — the KNX
    bridge above all. Without it, a register whose entity the user disabled
    dropped out of the poll and the bridge published nothing for that object,
    with no error anywhere to explain it.
    """
    known = set(known_register_names)
    entries = list(er.async_entries_for_config_entry(registry, entry_id))
    if not entries:
        return None

    required = (set(_ALWAYS_REQUIRED) | set(externally_required)) & known
    prefix = f"{entry_id}_"
    for registry_entry in entries:
        if getattr(registry_entry, "disabled_by", None) is not None:
            continue
        unique_id = getattr(registry_entry, "unique_id", None)
        if not isinstance(unique_id, str) or not unique_id.startswith(prefix):
            continue
        unique_suffix = unique_id.removeprefix(prefix)
        if unique_suffix in known:
            required.add(unique_suffix)
        required.update(_entity_dependencies(unique_suffix) & known)

    return required


class EntityAwarePollingManager:
    """Keep coordinator polling aligned with enabled entity registry entries."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        coordinator: IdmCoordinator,
        *,
        debounce_seconds: float = 1.0,
    ) -> None:
        self._hass = hass
        self._entry = entry
        self._coordinator = coordinator
        self._debounce_seconds = debounce_seconds
        # The full set as it stood before any narrowing; the coordinator keeps
        # the room-mode subset in step with whatever plan is applied.
        self._full_registers = coordinator.active_registers
        self._refresh_task: asyncio.Task[None] | None = None
        self._setup_task: asyncio.Task[None] | None = None
        self._unsub_registry: Callable[[], None] | None = None
        self._shutdown = False
        # Entity IDs this entry owned when the plan was last applied, so a
        # removal event can be attributed without a registry lookup.
        self._known_entity_ids: frozenset[str] = frozenset()

    def schedule_setup(self) -> None:
        """Start after all platforms had time to create registry entries."""
        if self._setup_task is None:
            self._setup_task = self._hass.async_create_task(self._async_delayed_setup())
            # async_on_unload accepts a coroutine function and awaits it, so the
            # unload waits for the listener to be removed. Scheduling the
            # shutdown as a fire-and-forget task instead let unload finish while
            # a debounced re-plan was still queued, and that re-plan then asked
            # a shut-down coordinator to refresh.
            self._entry.async_on_unload(self.async_shutdown)

    async def _async_delayed_setup(self) -> None:
        try:
            await asyncio.sleep(self._debounce_seconds)
            await self._async_apply_plan(request_refresh=False)
            event_name = getattr(
                er,
                "EVENT_ENTITY_REGISTRY_UPDATED",
                "entity_registry_updated",
            )
            self._unsub_registry = self._hass.bus.async_listen(
                event_name,
                self._handle_registry_event,
            )
        finally:
            self._setup_task = None

    async def async_shutdown(self) -> None:
        """Cancel pending work and remove the entity registry listener."""
        self._shutdown = True
        if self._unsub_registry is not None:
            self._unsub_registry()
            self._unsub_registry = None
        for task in (self._setup_task, self._refresh_task):
            if task is None:
                continue
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        self._setup_task = None
        self._refresh_task = None

    @callback
    def schedule_replan(self) -> None:
        """Re-plan after something other than the entity registry changed.

        A consumer declaring or withdrawing register demand (the KNX bridge
        starting or stopping) changes the plan without any registry event, so
        it has to ask for one. Debounced through the same path as a registry
        change, so a bridge declaring many objects re-plans once.
        """
        if self._shutdown:
            return
        if self._refresh_task is not None:
            self._refresh_task.cancel()
        self._refresh_task = self._hass.async_create_task(self._async_debounced_apply())

    @callback
    def _handle_registry_event(self, event: Any) -> None:
        """Debounce registry changes affecting this config entry.

        A ``remove`` event has no registry entry left to look up, so it used to
        fall through the ownership filter and schedule a re-plan for another
        integration's deletion — and each re-plan walks this entry's whole
        registry. Removals are matched against the entity IDs the last plan saw
        instead.
        """
        if self._shutdown:
            return
        entity_id = event.data.get("entity_id")
        if not isinstance(entity_id, str):
            return
        if event.data.get("action") == "remove":
            if entity_id not in self._known_entity_ids:
                return
        else:
            registry = er.async_get(self._hass)
            registry_entry = registry.async_get(entity_id)
            if registry_entry is not None and getattr(
                registry_entry,
                "config_entry_id",
                None,
            ) not in (None, self._entry.entry_id):
                return
        if self._refresh_task is not None:
            self._refresh_task.cancel()
        self._refresh_task = self._hass.async_create_task(self._async_debounced_apply())

    async def _async_debounced_apply(self) -> None:
        try:
            await asyncio.sleep(self._debounce_seconds)
            await self._async_apply_plan(request_refresh=True)
        finally:
            if self._refresh_task is asyncio.current_task():
                self._refresh_task = None

    def _expand_aliases(self, required: set[str]) -> set[str]:
        """Keep all configured names sharing a selected Modbus address."""
        expanded = set(required)
        for names in self._coordinator.alias_map.values():
            if expanded.intersection(names):
                expanded.update(names)
        return expanded

    async def _async_apply_plan(self, *, request_refresh: bool) -> None:
        registry = er.async_get(self._hass)
        self._known_entity_ids = frozenset(
            entity_id
            for registry_entry in er.async_entries_for_config_entry(registry, self._entry.entry_id)
            if isinstance(entity_id := getattr(registry_entry, "entity_id", None), str)
        )
        known = {register.name for register in self._full_registers}
        required = build_required_register_names(
            registry,
            self._entry.entry_id,
            known,
            self._coordinator.externally_required_registers,
        )
        if required is None:
            return
        required = self._expand_aliases(required)
        selected = [register for register in self._full_registers if register.name in required]
        if not selected:
            return
        current_names = {register.name for register in self._coordinator.active_registers}
        selected_names = {register.name for register in selected}
        if selected_names == current_names:
            return

        self._coordinator.set_active_registers(selected, total=len(self._full_registers))
        _LOGGER.info(
            "IDM entity-aware polling uses %d of %d registers",
            len(selected),
            len(self._full_registers),
        )
        if request_refresh:
            await self._coordinator.async_request_refresh()


def ensure_entity_aware_polling(
    coordinator: IdmCoordinator,
) -> EntityAwarePollingManager | None:
    """Create exactly one polling manager for a real Modbus coordinator."""
    # MagicMock(spec=IdmCoordinator) passes isinstance() via its synthetic
    # __class__. type() identifies the actual runtime object and prevents test,
    # legacy or placeholder coordinators from spawning background tasks.
    if type(coordinator) is not IdmCoordinator:
        return None
    config_entry = coordinator.config_entry
    if config_entry is None or not coordinator.active_registers:
        return None
    existing = coordinator.entity_aware_polling_manager
    if isinstance(existing, EntityAwarePollingManager):
        return existing
    manager = EntityAwarePollingManager(coordinator.hass, config_entry, coordinator)
    coordinator.attach_entity_aware_polling_manager(manager)
    manager.schedule_setup()
    return manager
