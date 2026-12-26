"""Device hierarchy helpers for IDM Heatpump entities."""

from __future__ import annotations

import logging
import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Literal, cast

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo

from .const import (
    CONF_AI_ADVISOR,
    CONF_FEATURE_PROFILE,
    CONF_FIRMWARE_CHECK,
    CONF_FIRMWARE_CONSENT_AT,
    CONF_FIRMWARE_POLICY,
    CONF_HEALTH_MONITOR,
    CONF_HEATING_CIRCUITS,
    CONF_HEATING_CURVE_ASSISTANT,
    CONF_PREDICTIVE_ADVISOR,
    CONF_ROOM_TEMP_FORWARDING,
    CONF_ROOM_TEMP_FORWARDING_ENTITIES,
    CONF_TELEMETRY,
    CONF_TELEMETRY_CONSENT_AT,
    CONF_TELEMETRY_POLICY,
    CONF_WEATHER_ENTITY,
    CONF_WEATHER_PREHEAT,
    CONF_WEB_TIME_PROGRAMS,
    DEFAULT_FEATURE_PROFILE,
    DEFAULT_HEALTH_MONITOR,
    DEFAULT_HEATING_CURVE_ASSISTANT,
    DEFAULT_PREDICTIVE_ADVISOR,
    DEFAULT_ROOM_TEMP_FORWARDING,
    DEFAULT_WEATHER_ENTITY,
    DEFAULT_WEATHER_PREHEAT,
    DEFAULT_WEB_TIME_PROGRAMS,
    DOMAIN,
    FEATURE_PROFILE_SMART,
    MANUFACTURER,
)

if TYPE_CHECKING:
    from .coordinator import IdmCoordinator

_LOGGER = logging.getLogger(__name__)

DeviceScopeKind = Literal[
    "heating_circuit",
    "zone_module",
    "zone_room",
    "solar",
    "isc",
    "cascade",
    "auxiliary_heat",
    "domestic_hot_water",
    "pv",
    "diagnostics",
    "telemetry",
    "analytics",
    "health",
    "comfort",
    "ai",
]


@dataclass(frozen=True)
class DeviceScope:
    """Resolved subdevice scope for one IDM entity key."""

    kind: DeviceScopeKind
    primary: str
    secondary: int | None = None


_HEATING_CIRCUIT_REGISTER = re.compile(r"^hc_([a-g])_")
_ZONE_ROOM_REGISTER = re.compile(r"^zm(\d+)_room(\d+)_")
_ZONE_MODULE_REGISTER = re.compile(r"^zm(\d+)_")
_WEB_HEATING_CIRCUIT_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"^(?:flow_temp_HK_|room_temperature_HK_)([A-G])$"),
    re.compile(r"^(?:pump_heating_circuit|mixer_heating_circuit)([A-G])$"),
)
_OPTIONAL_MODULE_PREFIXES: tuple[tuple[str, DeviceScopeKind], ...] = (
    ("solar_", "solar"),
    ("isc_", "isc"),
    ("cascade_", "cascade"),
)
_AUXILIARY_HEAT_PREFIXES = (
    "bivalence_",
    "booster_",
    "second_heat_generator_",
    "eheating_",
    "electric_heater_",
)
_DHW_PREFIXES = ("dhw_", "hotwater_", "water_temp_")
_DHW_KEYS = frozenset(
    {
        "current_expected_power_hotwater",
        "energy_dhw",
        "glt_request_dhw",
        "glt_single_dhw",
        "request_dhw",
        "runtime_hotwater_hours",
        "valve_heating_hotwater",
        "ext_hotwater_signal",
    }
)
_DIAGNOSTIC_KEYS = frozenset(
    {
        "controller_online_hours",
        "error_acknowledge",
        "heatpump_model",
        "idm_api_version",
        "infosystem_notification_count",
        "infosystem_notifications",
        "internal_message",
        "myidm_id",
        "modbus_active_registers",
        "modbus_consecutive_failures",
        "modbus_last_success",
        "modbus_poll_duration",
        "modbus_request_metrics",
        "navigator_version",
        "software_version",
    }
)
# The cloud-consent entities share one dedicated subdevice: plant reports and
# the firmware observations grown from them are one feature family, separate
# from the controller's own diagnostic registers (installed software version
# stays in Diagnostics).
_TELEMETRY_KEYS = frozenset(
    {
        "telemetry_latest_firmware",
        "firmware_update_observed",
        "firmware_check_status",
        "telemetry_report_status",
    }
)

_AUXILIARY_HEAT_KEYS = frozenset(
    {
        "failure_eheating",
        "heat_generator_2nd",
        "heat_generator_2nd_3rd",
        "runtime_second_heat_generator_hours",
        "switch_cycles_second_heat_generator",
    }
)
_MODULE_DEVICE_METADATA: dict[DeviceScopeKind, tuple[str, str, str]] = {
    "solar": ("solar", "Solaranlage", "Solar"),
    "isc": ("isc", "IDM ISC", "ISC"),
    "cascade": ("cascade", "IDM Kaskade", "Kaskade"),
    "auxiliary_heat": (
        "auxiliary_heat",
        "Zusatzwärmeerzeuger",
        "Zusatzwärmeerzeuger",
    ),
    "domestic_hot_water": ("domestic_hot_water", "Warmwasser", "Warmwasserbereitung"),
    "pv": ("pv", "Photovoltaik", "PV & Energie"),
    "diagnostics": ("diagnostics", "Diagnose", "Diagnose"),
    "telemetry": ("telemetry", "Telemetrie", "Telemetry"),
    "analytics": ("analytics", "iDM Analytics", "Energieanalyse"),
    "health": ("health", "iDM Health Monitor", "Gesundheitsüberwachung"),
    "ai": ("ai", "iDM KI-Anlagenberater", "Experimental AI adviser"),
    "comfort": ("comfort", "iDM Comfort", "Komfortberatung"),
}

# Every sub-device except the zone module is a *logical part* of the controller
# it hangs under, not a device reached through it. Home Assistant draws exactly
# that line: ``via_device_id`` describes connectivity, a child device describes
# composition. A zone module is separate hardware wired to the controller, so it
# stays an ordinary device linked by ``via_device_id``; the rooms below it are
# logical parts of that module and become its children.
_CHILD_DEVICE_KINDS: frozenset[DeviceScopeKind] = frozenset(
    {
        "heating_circuit",
        "zone_room",
        "solar",
        "isc",
        "cascade",
        "auxiliary_heat",
        "domestic_hot_water",
        "pv",
        "diagnostics",
        "telemetry",
        "analytics",
        "health",
        "comfort",
        "ai",
    }
)


def resolve_device_scope(entity_key: str) -> DeviceScope | None:
    """Return the subdevice scope for a register or web-value key."""
    key = entity_key.removeprefix("web_")
    if key.startswith("ai_"):
        return DeviceScope("ai", "ai")

    if match := _ZONE_ROOM_REGISTER.match(key):
        return DeviceScope("zone_room", match.group(1), int(match.group(2)))
    if match := _ZONE_MODULE_REGISTER.match(key):
        return DeviceScope("zone_module", match.group(1))
    if match := _HEATING_CIRCUIT_REGISTER.match(key):
        return DeviceScope("heating_circuit", match.group(1).upper())
    for pattern in _WEB_HEATING_CIRCUIT_PATTERNS:
        if match := pattern.match(key):
            return DeviceScope("heating_circuit", match.group(1).upper())
    for prefix, kind in _OPTIONAL_MODULE_PREFIXES:
        if key.startswith(prefix):
            return DeviceScope(kind, prefix.removesuffix("_"))
    # PV group (issue #353): the PV GLT registers, the SG-Ready signal that
    # carries surplus requests, and the derived/web PV operation entities share
    # one subdevice. calculated_pv_surplus_operation was introduced in the
    # 0.19.0-b1 prerelease on the analytics device; moving it here so early in
    # the prerelease line keeps the blast radius at the beta testers.
    if key.startswith("pv_") or key in {
        "smart_grid_status",
        "calculated_pv_surplus_operation",
        # web_ prefixed in their entity keys, stripped above like all web keys
        "demand_reason",
        "demand_reason_pv",
        "energyflow_grid",
        "energyflow_pv",
    }:
        return DeviceScope("pv", "pv")
    if (
        key.startswith(
            (
                "calculated_",
                "analysis_",
                "energy_electrical_",
                "energy_thermal_",
                "energy_cop_",
                "energy_cost_",
                "energy_co2_",
                "energy_pv_self_consumed_",
                "energy_standby_",
                "energy_heater_",
                "energy_heat_cost_",
            )
        )
        or key == "analysis_last_cycle_short"
    ):
        return DeviceScope("analytics", "analytics")
    if key.startswith("health_"):
        return DeviceScope("health", "health")
    if key in {"heating_curve_advice", "weather_preheat_advice"}:
        return DeviceScope("comfort", "comfort")
    if key in _DHW_KEYS or key.startswith(_DHW_PREFIXES):
        return DeviceScope("domestic_hot_water", "domestic_hot_water")
    if key in _TELEMETRY_KEYS:
        return DeviceScope("telemetry", "telemetry")
    if key in _DIAGNOSTIC_KEYS:
        return DeviceScope("diagnostics", "diagnostics")
    if key in _AUXILIARY_HEAT_KEYS or key.startswith(_AUXILIARY_HEAT_PREFIXES):
        return DeviceScope("auxiliary_heat", "auxiliary_heat")
    return None


def main_device_identifier(coordinator: IdmCoordinator) -> tuple[str, str]:
    """Return the stable main-device identifier."""
    return DOMAIN, coordinator.config_entry.entry_id  # type: ignore[union-attr]


def precreate_main_device(hass: HomeAssistant, coordinator: IdmCoordinator) -> None:
    """Ensure the main device and every expected sub-device exist up front.

    Both link kinds need the parent's actual registry-assigned device ID rather
    than an identifier tuple: ``via_device_id`` names the registry device
    directly, and ``parent_device_id`` always does. Platforms are forwarded in
    an unspecified order, so the first entity added may be a sub-device (e.g. a
    binary_sensor) whose parent has not been created yet. Pre-creating the main
    device and every expected sub-device here — keyed by the same stable
    identifiers ``build_subdevice_info`` uses — guarantees every parent lookup
    resolves and caches the IDs on the coordinator so ``build_subdevice_info``
    stays a cheap, registry-free lookup. Names are enriched later when each
    device's first entity is added.

    Creation order is not cosmetic. A child device can only be created once its
    parent is registered, so the main device comes first, then the zone modules,
    then everything that hangs below one of them.
    """
    entry = coordinator.config_entry
    if entry is None:
        return
    registry = dr.async_get(hass)
    device_ids: dict[tuple[str, str], str] = {}

    main_identifier = main_device_identifier(coordinator)
    device_ids[main_identifier] = registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={main_identifier},
    ).id

    subdevices = expected_subdevices(coordinator)

    # Ordinary devices first — a zone module is the parent of its rooms.
    for identifier, placement in sorted(subdevices.items()):
        if placement.is_child_device:
            continue
        device_ids[identifier] = registry.async_get_or_create(
            config_entry_id=entry.entry_id,
            identifiers={identifier},
        ).id

    for identifier, placement in sorted(subdevices.items()):
        if not placement.is_child_device:
            continue
        parent_identifier = placement.parent
        parent_device_id = device_ids.get(parent_identifier)
        if parent_device_id is None:
            # The parent is missing from this round (a room whose zone module no
            # longer has any register of its own, say). Skip rather than raise:
            # ``build_subdevice_info`` then falls back to an unlinked ordinary
            # device, and the next reload/precreate pass creates the child once
            # the parent is back.
            _LOGGER.debug(
                "Skipping child device %s: parent %s was not created",
                identifier,
                parent_identifier,
            )
            continue
        device_ids[identifier] = registry.async_get_or_create_child(
            config_entry_id=entry.entry_id,
            identifiers={identifier},
            parent_device_id=parent_device_id,
        ).id

    coordinator.set_hierarchy_device_ids(device_ids)


HEATING_CIRCUIT_LETTERS: tuple[str, ...] = ("A", "B", "C", "D", "E", "F", "G")


def is_configured_heating_circuit_register(coordinator: IdmCoordinator, register_name: str) -> bool:
    """Return whether a register belongs to a heating circuit the user configured.

    Enabling a circuit is an explicit statement that it exists, so its registers
    must not disappear because a single poll happened to read an unused
    sentinel — see ``should_add_entity``.
    """
    match = _HEATING_CIRCUIT_REGISTER.match(register_name)
    if match is None:
        return False
    return match.group(1).upper() in active_heating_circuits(coordinator)


def active_heating_circuits(coordinator: IdmCoordinator) -> tuple[str, ...]:
    """Return the configured heating circuits as uppercase letters.

    Circuits can be enabled at any time through the options flow, so this
    reads the current config entry options and falls back to the Modbus
    register names when options are unavailable. Circuit A is always assumed
    because every IDM controller has it.
    """
    letters: set[str] = set()

    entry = getattr(coordinator, "config_entry", None)
    options: Any = getattr(entry, "options", None) or {}
    raw_circuits: Any = options.get(CONF_HEATING_CIRCUITS, ()) if hasattr(options, "get") else ()
    try:
        candidates = list(raw_circuits)
    except TypeError:
        candidates = []
    for candidate in candidates:
        if not isinstance(candidate, str):
            continue
        letter = candidate.strip().upper()
        if letter in HEATING_CIRCUIT_LETTERS:
            letters.add(letter)

    for register in coordinator.active_registers:
        match = _HEATING_CIRCUIT_REGISTER.match(str(getattr(register, "name", "")))
        if match is not None:
            letters.add(match.group(1).upper())

    letters.add("A")
    return tuple(sorted(letters))


def heating_circuit_identifier(coordinator: IdmCoordinator, circuit: str) -> tuple[str, str]:
    """Return the stable identifier for one heating circuit."""
    entry_id = coordinator.config_entry.entry_id  # type: ignore[union-attr]
    return DOMAIN, f"{entry_id}_heating_circuit_{circuit.casefold()}"


def zone_module_identifier(coordinator: IdmCoordinator, zone: str | int) -> tuple[str, str]:
    """Return the stable identifier for one zone module."""
    entry_id = coordinator.config_entry.entry_id  # type: ignore[union-attr]
    return DOMAIN, f"{entry_id}_zone_module_{int(zone)}"


def zone_room_identifier(coordinator: IdmCoordinator, zone: str | int, room: int) -> tuple[str, str]:
    """Return the stable identifier for one room below a zone module."""
    entry_id = coordinator.config_entry.entry_id  # type: ignore[union-attr]
    return DOMAIN, f"{entry_id}_zone_module_{int(zone)}_room_{room}"


def optional_module_identifier(coordinator: IdmCoordinator, module: str) -> tuple[str, str]:
    """Return the stable identifier for one detected optional module."""
    entry_id = coordinator.config_entry.entry_id  # type: ignore[union-attr]
    return DOMAIN, f"{entry_id}_module_{module}"


@dataclass(frozen=True)
class SubdevicePlacement:
    """Where one subdevice belongs in the hierarchy."""

    kind: DeviceScopeKind
    parent: tuple[str, str]

    @property
    def is_child_device(self) -> bool:
        """Return whether this subdevice is a logical part of its parent."""
        return self.kind in _CHILD_DEVICE_KINDS


def _scope_subdevices(
    coordinator: IdmCoordinator, scope: DeviceScope
) -> tuple[tuple[tuple[str, str], SubdevicePlacement], ...]:
    """Return every device one entity scope requires, with its placement.

    A room yields two entries, because the room cannot exist without its zone
    module: the module first, then the room. Callers that create devices rely on
    that order — a child device can only be created once its parent exists. The
    scope's own device is always the last entry.
    """
    main = main_device_identifier(coordinator)
    if scope.kind == "heating_circuit":
        placement = SubdevicePlacement(scope.kind, main)
        return ((heating_circuit_identifier(coordinator, scope.primary), placement),)
    if scope.kind in _MODULE_DEVICE_METADATA:
        placement = SubdevicePlacement(scope.kind, main)
        return ((optional_module_identifier(coordinator, scope.primary), placement),)

    zone = int(scope.primary)
    module_identifier = zone_module_identifier(coordinator, zone)
    module = (module_identifier, SubdevicePlacement("zone_module", main))
    if scope.kind == "zone_room" and scope.secondary is not None:
        room_identifier = zone_room_identifier(coordinator, zone, scope.secondary)
        return (module, (room_identifier, SubdevicePlacement(scope.kind, module_identifier)))
    return (module,)


def _scope_identifiers(coordinator: IdmCoordinator, scope: DeviceScope) -> set[tuple[str, str]]:
    """Return all device identifiers required by one entity scope."""
    return {identifier for identifier, _placement in _scope_subdevices(coordinator, scope)}


def expected_subdevices(coordinator: IdmCoordinator) -> dict[tuple[str, str], SubdevicePlacement]:
    """Map every justified subdevice identifier to its placement.

    The placement decides how the device is registered: a child device for the
    logical parts of a controller, an ordinary ``via_device_id``-linked device
    for the zone modules.
    """
    if coordinator.device_hierarchy_enabled is not True:
        options = getattr(coordinator.config_entry, "options", {})
        return (
            dict(_scope_subdevices(coordinator, DeviceScope("ai", "ai")))
            if options.get(CONF_AI_ADVISOR) is True
            else {}
        )

    entity_keys = {register.name for register in coordinator.active_registers}
    supplement = coordinator.web_supplement
    sensor_values = getattr(supplement, "sensor_values", None)
    if isinstance(sensor_values, dict):
        entity_keys.update(str(key) for key in sensor_values)
    options = getattr(coordinator.config_entry, "options", {}) if coordinator.config_entry is not None else {}
    # These entities are created by optional feature platforms rather than by
    # the register table, so seed their logical device groups explicitly.
    # Missing legacy options intentionally default to the historical Smart
    # profile and therefore do not make existing entities disappear.
    if (
        isinstance(options, Mapping)
        and options.get(CONF_FEATURE_PROFILE, FEATURE_PROFILE_SMART) == FEATURE_PROFILE_SMART
    ):
        entity_keys.update({"calculated_cop", "analysis_heat_pump_cycles_recorded", "energy_cop_total"})
        if options.get(CONF_HEALTH_MONITOR, False):
            entity_keys.add("health_report")
        if options.get(CONF_HEATING_CURVE_ASSISTANT, False) or options.get(CONF_WEATHER_PREHEAT, False):
            entity_keys.add("heating_curve_advice")
    if isinstance(options, Mapping) and options.get(CONF_AI_ADVISOR) is True:
        entity_keys.add("ai_report")
    # The cloud-consent entities are platform-gated, not register-gated: seed
    # their Telemetry subdevice with the exact gates their platforms use, so
    # the device exists for their entities and cleanup keeps it in step.
    if isinstance(options, Mapping):
        from .firmware_observations import FIRMWARE_POLICY
        from .telemetry import TELEMETRY_POLICY

        if (
            options.get(CONF_FIRMWARE_CHECK) is True
            and options.get(CONF_FIRMWARE_POLICY) == FIRMWARE_POLICY
            and options.get(CONF_FIRMWARE_CONSENT_AT)
        ):
            entity_keys.update({"telemetry_latest_firmware", "firmware_update_observed", "firmware_check_status"})
        if (
            options.get(CONF_TELEMETRY) is True
            and options.get(CONF_TELEMETRY_POLICY) == TELEMETRY_POLICY
            and options.get(CONF_TELEMETRY_CONSENT_AT)
        ):
            entity_keys.add("telemetry_report_status")
    entity_keys.add("error_acknowledge")
    # Seed the PV subdevice exactly when one of its entities can exist: the
    # derived Modbus diagnostic needs a surplus signal plus a consumption
    # source, the web demand reason entities need the Navigator 10 supplement.
    if any(entity_key.startswith("pv_") for entity_key in entity_keys) or "smart_grid_status" in entity_keys:
        entity_keys.add("calculated_pv_surplus_operation")
    if getattr(supplement, "web_variant", None) == "nav10":
        entity_keys.update({"web_demand_reason", "web_demand_reason_pv"})

    subdevices: dict[tuple[str, str], SubdevicePlacement] = {}
    for entity_key in sorted(entity_keys):
        if scope := resolve_device_scope(entity_key):
            for identifier, placement in _scope_subdevices(coordinator, scope):
                subdevices.setdefault(identifier, placement)
    return subdevices


def expected_subdevice_identifiers(coordinator: IdmCoordinator) -> set[tuple[str, str]]:
    """Return subdevices justified by the current register and web-value set."""
    return set(expected_subdevices(coordinator))


def _is_hierarchy_identifier(entry_id: str, identifier: tuple[str, str]) -> bool:
    """Return whether an identifier belongs to an IDM hierarchy subdevice."""
    domain, value = identifier
    return domain == DOMAIN and value.startswith(
        (
            f"{entry_id}_heating_circuit_",
            f"{entry_id}_zone_module_",
            f"{entry_id}_module_",
        )
    )


def _hierarchy_devices_for_entry(registry: dr.DeviceRegistry, entry_id: str) -> list[Any]:
    """Return every device of this entry that can hold a hierarchy identifier.

    ``async_entries_for_config_entry`` returns ordinary devices only, so the
    child devices — which is what the heating circuits, modules and rooms are —
    have to be collected separately.
    """
    devices: list[Any] = list(dr.async_entries_for_config_entry(registry, entry_id))
    devices.extend(dr.async_child_entries_for_config_entry(registry, entry_id))
    return devices


def _detach_hierarchy_device(registry: dr.DeviceRegistry, device: Any, entry_id: str) -> None:
    """Drop one stale hierarchy device from this config entry.

    A child device belongs to its parent's config entry and has no membership of
    its own to remove, so it is deleted outright. Removing an ordinary device
    from its only config entry deletes it as well.
    """
    if getattr(device, "parent_device_id", None) is not None:
        registry.async_remove_device(device.id)
        return
    registry.async_update_device(
        device.id,
        remove_config_entry_id=entry_id,
    )


def cleanup_stale_hierarchy_devices(hass: HomeAssistant, coordinator: IdmCoordinator) -> None:
    """Detach stale hierarchy devices without touching entities or the main device."""
    config_entry = coordinator.config_entry
    if config_entry is None:
        return

    entry_id = config_entry.entry_id
    expected = expected_subdevice_identifiers(coordinator)
    registry = dr.async_get(hass)

    entity_registry = er.async_get(hass)

    devices = _hierarchy_devices_for_entry(registry, entry_id)

    # Deleting an ordinary device cascades to its child devices, so a zone module
    # must not be collected while a room below it is still in use. Count the
    # children this config entry has per parent up front and decrement as they
    # are removed, rather than asking the registry again mid-pass: the count then
    # reflects this pass's own removals, so a module whose rooms all disappear in
    # the same run is still collected in that run.
    surviving_children: dict[str, int] = {}
    for device in devices:
        parent_device_id = getattr(device, "parent_device_id", None)
        if parent_device_id is not None:
            surviving_children[parent_device_id] = surviving_children.get(parent_device_id, 0) + 1

    # Children before parents, so the counts above are already settled when a
    # parent is considered.
    devices.sort(key=lambda device: getattr(device, "parent_device_id", None) is None)

    for device in devices:
        hierarchy_identifiers = {
            identifier for identifier in device.identifiers if _is_hierarchy_identifier(entry_id, identifier)
        }
        if not hierarchy_identifiers:
            continue

        parent_device_id = getattr(device, "parent_device_id", None)
        if parent_device_id is None and surviving_children.get(device.id):
            # A module that still carries rooms stays, even without an entity of
            # its own: the rooms below it are the reason it exists.
            continue

        stale = hierarchy_identifiers.isdisjoint(expected)
        # Sub-devices are pre-created without a name so the parent links resolve
        # regardless of platform order; the name arrives with the first entity.
        # One that never receives an entity — because its registers are filtered
        # out or its feature was turned off — would otherwise sit in the device
        # list forever as an unnamed, empty entry.
        if not stale and er.async_entries_for_device(entity_registry, device.id, include_disabled_entities=True):
            continue

        _detach_hierarchy_device(registry, device, entry_id)
        if parent_device_id is not None and parent_device_id in surviving_children:
            surviving_children[parent_device_id] -= 1


def cleanup_removed_technician_entities(hass: HomeAssistant, coordinator: IdmCoordinator) -> None:
    """Remove retired code sensors once per entry, preserving unrelated entities."""
    entry = coordinator.config_entry
    marker = "technician_entities_removed_0263"
    if entry is None or entry.data.get(marker) is True:
        return
    registry = er.async_get(hass)
    obsolete = {f"{entry.entry_id}_{key}" for key in ("technician_codes", "technician_level_1", "technician_level_2")}
    for entity in list(er.async_entries_for_config_entry(registry, entry.entry_id)):
        if entity.platform == DOMAIN and entity.unique_id in obsolete:
            registry.async_remove(entity.entity_id)
    # Persist only after successful removal, so an interrupted migration retries.
    hass.config_entries.async_update_entry(entry, data={**entry.data, marker: True})


def cleanup_disabled_feature_entities(hass: HomeAssistant, coordinator: IdmCoordinator) -> None:
    """Remove entities of switched-off optional features after an entry reload.

    The entity platform does not recreate these entities when a feature is off,
    but Home Assistant keeps their registry entries. Removing only known derived
    keys lets a later reconfigure recreate them with stable unique/entity IDs.
    """
    config_entry = coordinator.config_entry
    if config_entry is None:
        return

    options = config_entry.options
    smart = options.get(CONF_FEATURE_PROFILE, DEFAULT_FEATURE_PROFILE) == FEATURE_PROFILE_SMART
    advisor = smart and options.get(CONF_PREDICTIVE_ADVISOR, DEFAULT_PREDICTIVE_ADVISOR)
    health = smart and options.get(CONF_HEALTH_MONITOR, DEFAULT_HEALTH_MONITOR)
    heating_curve = smart and options.get(CONF_HEATING_CURVE_ASSISTANT, DEFAULT_HEATING_CURVE_ASSISTANT)
    weather = (
        smart
        and options.get(CONF_WEATHER_PREHEAT, DEFAULT_WEATHER_PREHEAT)
        and str(options.get(CONF_WEATHER_ENTITY, DEFAULT_WEATHER_ENTITY)).strip()
    )
    time_programs = options.get(CONF_WEB_TIME_PROGRAMS, DEFAULT_WEB_TIME_PROGRAMS) is True
    from .room_temp_forwarding import normalize_sources

    room_entities = options.get(CONF_ROOM_TEMP_FORWARDING_ENTITIES, {})
    active_room_source_keys: set[str] = set()
    if (
        getattr(coordinator, "update_interval", True) is not None
        and bool(options.get(CONF_ROOM_TEMP_FORWARDING, DEFAULT_ROOM_TEMP_FORWARDING))
        and isinstance(room_entities, Mapping)
    ):
        for circuit, raw_sources in room_entities.items():
            for source in normalize_sources(raw_sources):
                active_room_source_keys.add(f"room_temp_source_{circuit}_{source.replace('.', '_')}")
    room_forwarding_active = bool(active_room_source_keys)
    registry = er.async_get(hass)
    prefix = f"{config_entry.entry_id}_"

    for entity in list(er.async_entries_for_config_entry(registry, config_entry.entry_id)):
        if not entity.unique_id.startswith(prefix):
            continue
        key = entity.unique_id[len(prefix) :]
        disabled = (
            (key.startswith("ai_") and not options.get(CONF_AI_ADVISOR, False))
            or (key.startswith("advisor_") and not advisor)
            or (key.startswith("health_") and not health)
            or (key == "heating_curve_advice" and not heating_curve)
            or (key == "weather_preheat_advice" and not weather)
            or (key == "room_temp_forwarding_active" and not room_forwarding_active)
            or (key.startswith("room_temp_source_") and key not in active_room_source_keys)
            # The controller time programs (calendars and level sensors) live
            # or die with their option, independent of the feature profile.
            or (key.startswith("web_time_program_") and not time_programs)
            or (
                not smart
                and key.startswith(
                    (
                        "calculated_",
                        "analysis_",
                        "energy_electrical_",
                        "energy_thermal_",
                        "energy_cop_",
                        "energy_cost_",
                        "energy_co2_",
                        "energy_pv_self_consumed_",
                        "energy_standby_",
                        "energy_heater_",
                        "energy_heat_cost_",
                    )
                )
            )
        )
        if disabled:
            registry.async_remove(entity.entity_id)


def cleanup_deconfigured_heating_circuit_entities(hass: HomeAssistant, coordinator: IdmCoordinator) -> None:
    """Remove registry entries of heating circuits the user turned off.

    Unchecking a circuit in the options flow is an explicit statement that it
    does not exist on this installation. Its entities are no longer created, so
    without this they linger in the registry forever, permanently unavailable —
    exactly what happened to installations that were once configured with more
    circuits than they have.

    This is deliberately narrow. Only register-backed entities of *this* config
    entry whose register belongs to a heating circuit that is currently not
    configured are removed. Nothing keyed on a default, a profile or an entity
    category is touched, and re-enabling the circuit recreates the entities
    under their unchanged unique IDs.
    """
    config_entry = coordinator.config_entry
    if config_entry is None:
        return

    entry_id = config_entry.entry_id
    configured = set(active_heating_circuits(coordinator))
    from .differential_circuits import configured_differential_circuits, register_allowed, web_value_allowed

    differential = configured_differential_circuits(coordinator)
    registry = er.async_get(hass)
    prefix = f"{entry_id}_"

    for entity in list(er.async_entries_for_config_entry(registry, entry_id)):
        unique_id = entity.unique_id
        if not unique_id.startswith(prefix):
            continue
        entity_key = unique_id[len(prefix) :]
        # Selecting a differential circuit retires normal heating controls;
        # the two raw temperature IDs remain unchanged. Switching back retires
        # only the difference entity introduced for this circuit type.
        circuit_key = entity_key.removeprefix("calculated_")
        differential_obsolete = not register_allowed(circuit_key, differential)
        differential_obsolete |= not web_value_allowed(entity_key.removeprefix("web_"), differential)
        differential_obsolete |= any(
            entity_key in {f"climate_hc_{c}", f"web_climate_hc_{c}", f"web_hc_{c}_room_setpoint", f"web_hc_{c}_mode"}
            for c in differential
        )
        # The new difference is retained while the differential option is on.
        difference_match = re.fullmatch(r"hc_([a-g])_temperature_difference", entity_key)
        if difference_match:
            differential_obsolete = difference_match[1] not in differential
        if differential_obsolete:
            registry.async_remove(entity.entity_id)
            continue
        # Calculated sensors carry their circuit in the same shape behind a
        # prefix (``calculated_hc_b_flow_deviation``) and are just as absent
        # once the circuit is gone.
        register_name = entity_key.removeprefix("calculated_")
        register_name = register_name.removesuffix("_set")
        match = _HEATING_CIRCUIT_REGISTER.match(register_name)
        if match is None:
            continue
        if match.group(1).upper() in configured:
            continue
        _LOGGER.debug(
            "Removing entity %s of deconfigured heating circuit %s",
            entity.entity_id,
            match.group(1).upper(),
        )
        registry.async_remove(entity.entity_id)


#: Slug segment every entity ID of a differential circuit carried while the
#: device name still ended in "(Differenztemperaturgeregelt)" (0.20.1-b1…b4).
_LEGACY_DIFFERENTIAL_SLUG_SEGMENT = "_differenztemperaturgeregelt_"


def shorten_legacy_differential_entity_ids(hass: HomeAssistant, coordinator: IdmCoordinator) -> None:
    """Shorten entity IDs still carrying the retired differential name suffix.

    While a differential circuit was labelled ``Heizkreis D
    (Differenztemperaturgeregelt)``, Home Assistant derived every newly
    registered entity ID of the circuit from that device-name slug. Entities
    that existed earlier kept their short IDs, so only IDs registered during
    those prereleases carry the ``heizkreis_d_differenztemperaturgeregelt``
    segment. This rewrites that segment to ``heizkreis_d`` once per setup for
    circuits that are differential now, in whatever language the entity name
    was rendered. A circuit no longer marked differential needs no rename:
    its difference entity was just removed by
    :func:`cleanup_deconfigured_heating_circuit_entities`.
    """
    config_entry = coordinator.config_entry
    if config_entry is None:
        return

    from .differential_circuits import configured_differential_circuits

    differential = configured_differential_circuits(coordinator)
    if not differential:
        return

    registry = er.async_get(hass)
    legacy_segments = {
        f"heizkreis_{circuit}{_LEGACY_DIFFERENTIAL_SLUG_SEGMENT}": f"heizkreis_{circuit}_" for circuit in differential
    }
    for entity in list(er.async_entries_for_config_entry(registry, config_entry.entry_id)):
        old_entity_id = entity.entity_id
        for legacy_segment, short_segment in legacy_segments.items():
            if legacy_segment not in old_entity_id:
                continue
            new_entity_id = old_entity_id.replace(legacy_segment, short_segment, 1)
            try:
                registry.async_update_entity(old_entity_id, new_entity_id=new_entity_id)
            except ValueError:
                # Another entity already owns the short ID; the long one keeps
                # working, so leave it rather than invent a different name.
                _LOGGER.debug(
                    "Keeping entity ID %s: %s is already registered",
                    old_entity_id,
                    new_entity_id,
                )
            else:
                _LOGGER.info(
                    "Shortened differential-circuit entity ID %s to %s (#429)",
                    old_entity_id,
                    new_entity_id,
                )
            break


_CLIMATE_HC_ENTITY_KEY = re.compile(r"^climate_hc_([a-g])$")
_CLIMATE_ZM_ROOM_ENTITY_KEY = re.compile(r"^climate_zm(\d+)_room(\d+)$")

#: The water heater is only set up when both DHW registers exist.
_WATER_HEATER_REGISTERS: tuple[str, ...] = ("dhw_temp_top", "dhw_setpoint")
#: The DHW boost buttons additionally need the writable system mode.
_DHW_BOOST_REGISTERS: tuple[str, ...] = ("system_mode", "dhw_setpoint", "dhw_temp_top")

#: Lazily built union of the register names any supported Navigator family
#: can expose for the largest possible plant.
_REFERENCE_REGISTER_NAMES: frozenset[str] | None = None


def _reference_register_names() -> frozenset[str]:
    """Return every register name any supported Navigator family can expose.

    Built once per process from the library's own maps, so an entity key
    counts as register-backed when some model resolution could have created
    it — regardless of which model the current entry resolved to.
    """
    global _REFERENCE_REGISTER_NAMES
    if _REFERENCE_REGISTER_NAMES is not None:
        return _REFERENCE_REGISTER_NAMES

    from idm_heatpump import MODEL_NAVIGATOR_10, MODEL_NAVIGATOR_17, IdmModelInfo

    from .adapter_registers import model_info_from_flags
    from .const import MAX_ROOM_COUNT, MAX_ZONE_COUNT
    from .registers import collect_all_registers

    shared = collect_all_registers(
        list("abcdefg"),
        MAX_ZONE_COUNT,
        {zone: MAX_ROOM_COUNT for zone in range(MAX_ZONE_COUNT)},
        True,
        model_info=model_info_from_flags(list("abcdefg"), MAX_ZONE_COUNT, True, MODEL_NAVIGATOR_10),
    )
    navigator_17 = collect_all_registers(
        [],
        0,
        {},
        False,
        model_info=IdmModelInfo(
            model_name=MODEL_NAVIGATOR_17,
            active_heating_circuits=[],
            zone_modules=0,
            has_solar=False,
            has_isc=False,
            has_pv=True,
            has_cascade=False,
            features=set(),
        ),
    )
    _REFERENCE_REGISTER_NAMES = frozenset(register.name for register in (*shared, *navigator_17))
    return _REFERENCE_REGISTER_NAMES


def _entity_key_stale_after_model_change(
    key: str,
    current_names: frozenset[str],
    reference_names: frozenset[str],
) -> bool:
    """Return whether one entity key's registers vanished with the model switch."""
    if key == "acknowledge_errors":
        # The error-acknowledge button falls back to a constant register and
        # exists on every family; it is never a model-switch orphan.
        return False
    if key == "water_heater":
        has_current = "dhw_temp_top" in current_names or "dhw_temp" in current_names
        return not (has_current and "dhw_setpoint" in current_names)
    if key in ("dhw_boost_start", "dhw_boost_cancel"):
        return not all(name in current_names for name in _DHW_BOOST_REGISTERS)
    if key == "dhw_priority_charge":
        return "demand_dhw_17" not in current_names
    climate_hc = _CLIMATE_HC_ENTITY_KEY.match(key)
    if climate_hc is not None:
        circuit = climate_hc.group(1)
        return not (
            f"hc_{circuit}_mode" in current_names and f"hc_{circuit}_room_setpoint_heat_normal" in current_names
        )
    climate_zm = _CLIMATE_ZM_ROOM_ENTITY_KEY.match(key)
    if climate_zm is not None:
        room_prefix = f"zm{climate_zm.group(1)}_room{climate_zm.group(2)}"
        return not (
            f"{room_prefix}_mode" in current_names
            and f"{room_prefix}_setpoint" in current_names
            and f"{room_prefix}_temp" in current_names
        )
    base_key = key.removesuffix("_set")
    return base_key in reference_names and base_key not in current_names


def cleanup_stale_model_entities(hass: HomeAssistant, coordinator: IdmCoordinator) -> None:
    """Remove entities whose registers disappeared with a model change (#319).

    A Navigator 1.7 that an earlier setup mapped to the shared Navigator
    2.0/10 register map keeps its water heater, DHW tank sensors and boost
    buttons in the entity registry while no platform recreates them; Home
    Assistant renders them as permanently unavailable and dashboard
    suggestions offer them as "entity not found". The same happens in reverse
    when a manual override moves an entry away from 1.7.

    Deliberately narrow, like the heating-circuit cleanup: only entity keys
    that some supported model's register map could have created are
    considered, so derived, web and diagnostic entities are never
    touched, and a key whose register exists in the current map always stays.
    A web-only entry has an empty register map and is skipped: it knows
    nothing about the device's registers, and its entities may legitimately
    return with the next successful Modbus setup.
    """
    config_entry = coordinator.config_entry
    if config_entry is None:
        return

    if getattr(coordinator, "update_interval", True) is None:
        return

    current_names = coordinator.register_map_names
    if not current_names:
        return

    reference_names = _reference_register_names()
    registry = er.async_get(hass)
    prefix = f"{config_entry.entry_id}_"

    for entity in list(er.async_entries_for_config_entry(registry, config_entry.entry_id)):
        unique_id = entity.unique_id
        if not unique_id.startswith(prefix):
            continue
        key = unique_id[len(prefix) :]
        if _entity_key_stale_after_model_change(key, current_names, reference_names):
            _LOGGER.debug(
                "Removing entity %s whose register is not part of the resolved model's map",
                entity.entity_id,
            )
            registry.async_remove(entity.entity_id)


def cleanup_stale_web_sensor_entities(hass: HomeAssistant, coordinator: IdmCoordinator) -> None:
    """Remove orphaned sensor platform entities for retired or mismatched web keys."""
    config_entry = coordinator.config_entry
    if config_entry is None:
        return

    from .sensor import (
        _WEB_ATTRIBUTE_VALUE_NAMES,
        _WEB_NAV20_STAT_VALUE_NAMES,
        _is_confirmed_navigator_10,
    )
    from .web_binary_sensors import WEB_BINARY_VALUE_KEYS
    from .web_data import HOTWATER_STATION_VALUE_KEYS, hotwater_station_absent

    entry_id = config_entry.entry_id
    registry = er.async_get(hass)
    stale_keys = set(WEB_BINARY_VALUE_KEYS) | set(_WEB_ATTRIBUTE_VALUE_NAMES)
    if _is_confirmed_navigator_10(coordinator):
        stale_keys |= set(_WEB_NAV20_STAT_VALUE_NAMES)
    stale_unique_ids = {f"{entry_id}_web_{key}" for key in stale_keys}
    # Registered station entities outlive an update: the plant has no station,
    # so the platforms no longer add them (#809).
    station_unique_ids = (
        {f"{entry_id}_web_{key}" for key in HOTWATER_STATION_VALUE_KEYS}
        if hotwater_station_absent(coordinator.web_supplement)
        else set()
    )

    for entity in list(er.async_entries_for_config_entry(registry, entry_id)):
        if entity.unique_id in station_unique_ids:
            _LOGGER.info(
                "Removing hot water station entity %s: the controller's settings show no station",
                entity.entity_id,
            )
            registry.async_remove(entity.entity_id)
        elif entity.domain == "sensor" and entity.unique_id in stale_unique_ids:
            _LOGGER.debug(
                "Removing orphaned web sensor entity %s",
                entity.entity_id,
            )
            registry.async_remove(entity.entity_id)


def _via_device_id(coordinator: IdmCoordinator, parent_identifier: tuple[str, str]) -> str | None:
    """Return the cached registry device ID for a hierarchy parent, if known.

    Populated by :func:`precreate_main_device` before entities are added. A
    missing entry (e.g. hierarchy mode toggled on without a reload) simply
    means the sub-device is created without a ``via_device_id`` link this
    round; the next reload/precreate pass fills it in.
    """
    return coordinator.hierarchy_device_ids.get(parent_identifier)


def _subdevice_labels(coordinator: IdmCoordinator, scope: DeviceScope) -> tuple[str, str] | None:
    """Return the display name and model for one subdevice scope."""
    if scope.kind == "heating_circuit":
        circuit = scope.primary.upper()
        from .differential_circuits import configured_differential_circuits

        if circuit.lower() in configured_differential_circuits(coordinator):
            # The circuit type rides on the model, never on the name: Home
            # Assistant prefixes every new entity ID of the device with the
            # name slug, and the former "(Differenztemperaturgeregelt)" suffix
            # doubled those IDs (#429).
            return f"Heizkreis {circuit}", "Differential temperature control"
        return f"Heizkreis {circuit}", "Heizkreis"
    if scope.kind in _MODULE_DEVICE_METADATA:
        _module, name, model = _MODULE_DEVICE_METADATA[scope.kind]
        return name, model

    zone = int(scope.primary)
    if scope.kind == "zone_module":
        return f"Zonenmodul {zone}", "Zonenmodul"
    if scope.secondary is None:
        return None
    return f"Zonenmodul {zone} Raum {scope.secondary}", "Raumregelung"


def build_subdevice_info(coordinator: IdmCoordinator, entity_key: str) -> DeviceInfo | None:
    """Build subdevice information when hierarchy mode is enabled.

    Logical parts of a controller become ``ChildDeviceInfo`` instances — the
    class Home Assistant routes into child-device registration (a TypedDict on
    2026.9/2026.10, a dataclass since 2026.11; constructing it with keyword
    arguments yields the right shape on both generations). An upgrade from a
    pre-child-device release converts the previously ``via_device_id``-linked
    device in place, keeping its device ID. The zone module stays an ordinary
    ``DeviceInfo`` linked by ``via_device_id``. Both return types are typed as
    ``DeviceInfo`` here because that is what every caller assigns to
    ``_attr_device_info``, which Home Assistant itself types as
    ``DeviceInfo | ChildDeviceInfo``.
    """
    if coordinator.device_hierarchy_enabled is not True and not entity_key.startswith("ai_"):
        return None

    scope = resolve_device_scope(entity_key)
    if scope is None:
        return None

    labels = _subdevice_labels(coordinator, scope)
    if labels is None:
        return None
    name, model = labels

    identifier, placement = _scope_subdevices(coordinator, scope)[-1]
    parent_device_id = _via_device_id(coordinator, placement.parent)

    if placement.is_child_device and parent_device_id is not None:
        # A child device carries no hardware metadata of its own — no
        # manufacturer, model, connections or via_device_id — because it is a
        # part of the parent product rather than a device in its own right.
        # Home Assistant rejects those fields here, so the model label is
        # dropped deliberately, not by oversight.
        return cast(
            "DeviceInfo",
            dr.ChildDeviceInfo(
                identifiers={identifier},
                name=name,
                parent_device_id=parent_device_id,
            ),
        )

    if parent_device_id is not None:
        return DeviceInfo(
            identifiers={identifier},
            name=name,
            manufacturer=MANUFACTURER,
            model=model,
            via_device_id=parent_device_id,
        )
    return DeviceInfo(
        identifiers={identifier},
        name=name,
        manufacturer=MANUFACTURER,
        model=model,
    )
