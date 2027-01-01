"""Data update coordinator for IDM Navigator heat pump."""

from __future__ import annotations

# IDM Heatpump for Home Assistant
# © 2026 Xerolux — unofficial community integration for IDM Navigator 2.0 / 10 heat pumps
# Created by Xerolux | https://github.com/Xerolux/idm-heatpump-hass
# SPDX-License-Identifier: MIT
import asyncio
import logging
import math
import random
import time
from collections import deque
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any, cast

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from idm_heatpump import (
    IdmModbusClient,
    IdmModbusError,
    IdmModelInfo,
    IdmWebSettingParameter,
    IdmWebSettingsTree,
    ModbusErrorContext,
    RegisterDef,
)
from idm_heatpump import (
    get_register as _api_get_register,
)

from .adapter_glt import is_external_power_measurement
from .config_guard import ConfigGuard, evaluate_config_drift, setpoint_invalidation_addresses
from .const import (
    CONF_DETECTED_NAVIGATOR_VERSION,
    CONF_DETECTED_SOFTWARE_VERSION,
    CONF_DETECTED_WEB_VARIANT,
    DEFAULT_UNUSED_MODULE_SUGGESTION_SECONDS,
    DOMAIN,
    ISSUE_SOLAR_MODULE_UNUSED,
    MANUFACTURER,
    MODEL,
    SCAN_INTERVAL_MAX,
    SCAN_INTERVAL_SUGGESTION_STEP,
    WEB_READ_TIMEOUT,
    connection_state_label,
)
from .error_messages import (
    classify_communication_error as _repair_issue_for_error,
)
from .error_messages import (
    classify_web_error,
    classify_write_error,
    friendly_web_error,
    scoped_issue_id,
    write_error_detail,
)
from .error_messages import (
    friendly_communication_error as _friendly_communication_error,
)
from .manual_writes import AcceptedWrite, ManualWrites
from .registers import (
    collect_alias_map,
    collect_aliases_from_descriptions,
    collect_all_registers,
    collect_registers_from_descriptions,
)

if TYPE_CHECKING:
    from .advisor_evidence import AnalysisHistory
    from .dhw_boost import DhwBoostManager
    from .energy_statistics import EnergyStatistics

from .controller_stats_reference import LIFETIME_ENERGY_COUNTER_REGISTERS
from .maintenance import MaintenanceTracker, interval_hours_from_options, maintenance_counter_snapshot
from .operation_analysis import OperationAnalysis
from .plant_events import PlantEventTracker
from .plant_history import PlantHistory

if TYPE_CHECKING:
    from .polling_plan import EntityAwarePollingManager

from .web_data import (
    IdmWebAuthenticationFailed,
    IdmWebClientPool,
    IdmWebSensorValue,
    IdmWebSupplement,
    _firmware_indicates_nav10,
    async_read_web_supplement,
    guard_heat_quantity_rollover,
)

_LOGGER = logging.getLogger(__name__)

# Lifetime web counters covered by the transient-zero guard. Today's values
# reset to zero by design and must never be suppressed.
_WEB_LIFETIME_COUNTER_KEYS: frozenset[str] = frozenset(
    {
        "heat_quantity_heating_total",
        "heat_quantity_hotwater_total",
        "hotwater_tapping_heat_quantity",
        "hotwater_circulation_heat_quantity",
    }
)
# The controller integrates lifetime kWh itself and serves the totals as
# FLOAT32, so consecutive polls can wobble in the second decimal (observed
# ±0.01 kWh at ~19 000 kWh, #578). A step back within this band is rounding
# noise, not a meter reset; the relative term keeps covering the FLOAT32
# resolution as totals grow.
_COUNTER_JITTER_ABS_KWH = 0.05
_COUNTER_JITTER_RELATIVE = 1e-6


def _counter_jitter_tolerance(last: float) -> float:
    """Return the band a lifetime counter may step back without being a reset."""
    return max(_COUNTER_JITTER_ABS_KWH, abs(last) * _COUNTER_JITTER_RELATIVE)


_ILLEGAL_ADDRESS_MARKERS = ("exception_code=2", "illegal data address")
_CONNECTIVITY_REPAIR_ISSUES = (
    "cannot_connect",
    "modbus_degraded_web_active",
    "host_not_found",
    "modbus_connection_refused",
    "modbus_timeout",
    "wrong_slave_id",
    "incompatible_firmware",
    "no_data_received",
)
_WEB_SUPPLEMENT_FAILED_ISSUE = "web_supplement_failed"
_WEB_AUTH_FAILED_ISSUE = "web_authentication_failed"
_WEB_REPAIR_ISSUES = (
    _WEB_SUPPLEMENT_FAILED_ISSUE,
    _WEB_AUTH_FAILED_ISSUE,
    "web_host_not_found",
    "web_connection_refused",
    "web_timeout",
    "web_invalid_response",
)
_WEB_CORE_VALUE_KEYS = ("navigator_version", "software_version", "heatpump_model")
_SCAN_INTERVAL_TOO_LOW_ISSUE = "scan_interval_too_low"
# A poll that occupies most of its own interval leaves the controller no idle
# time between requests: the next poll starts almost immediately after the
# previous one finished. Warn only on a sustained streak so a single slow poll
# (a retry, a reconnect, an unrelated network hiccup) never raises an issue,
# and require an equally long fast streak before clearing it so the issue
# cannot flap around the threshold.
_SLOW_POLL_RATIO = 0.8
_SLOW_POLL_STREAK_TO_WARN = 10
_FAST_POLL_STREAK_TO_CLEAR = 10
# Recent poll durations kept for the scan-interval suggestion: enough cycles
# to see the poll pattern across fast and slow rounds, bounded so the memory
# never grows with uptime.
_POLL_DURATION_HISTORY_SIZE = 20
# A rebooting proxy, a switching hiccup or a short network partition lasts
# seconds to minutes and self-heals. Raising a repair issue, an error line
# and unavailable entities for every such blip trained users to read the log
# history, see a red error and file a report for an outage that had long
# recovered. Connection-class failures now stay quiet for this long before
# the coordinator escalates to the visible repair and error line; failures
# the controller itself answers (wrong slave ID, firmware, empty data) still
# escalate immediately because a quiet window cannot heal them.
_QUIET_OUTAGE_PERIOD = 300.0
_QUIET_OUTAGE_ISSUES = frozenset({"cannot_connect", "modbus_connection_refused", "modbus_timeout", "host_not_found"})
_ZONE_ROOM_MODE_PREFIX = "zm"
_ZONE_ROOM_MODE_MARKER = "_room"
_ZONE_ROOM_MODE_SUFFIX = "_mode"


def _is_illegal_address_error(err: IdmModbusError) -> bool:
    """Return whether a Modbus exception reports an unsupported address."""
    if bool(getattr(err, "is_illegal_address", False)):
        return True
    message = str(err).casefold()
    return any(marker in message for marker in _ILLEGAL_ADDRESS_MARKERS)


def _is_zone_room_mode_register(reg: RegisterDef) -> bool:
    """Return whether a register stores a zone-room operating mode.

    Navigator 2.0 systems have been observed to return invalid decoded values
    for these UCHAR registers when they are read as part of larger batches,
    while direct single-register reads remain stable.
    """
    name = reg.name
    return (
        name.startswith(_ZONE_ROOM_MODE_PREFIX)
        and _ZONE_ROOM_MODE_MARKER in name
        and name.endswith(_ZONE_ROOM_MODE_SUFFIX)
    )


def navigator_family(model_name: str | None) -> str | None:
    """Return a coarse Navigator generation identifier for conflict checks."""
    if not isinstance(model_name, str):
        return None
    normalized = model_name.casefold().replace("-", "_").replace(" ", "_")
    # Collapse repeated underscores from mixed human/slug names.
    while "__" in normalized:
        normalized = normalized.replace("__", "_")
    if normalized in {MODEL.casefold().replace(" ", "_"), "navigator_2.0_/_10", "navigator_2_0_/_10"}:
        return None
    # Accept human labels ("Navigator 2.0") and slug constants ("navigator_20").
    has_navigator_20 = (
        "navigator_20" in normalized
        or "navigator_2.0" in normalized
        or "navigator_2_0" in normalized
        or normalized.endswith("navigator_2")
    )
    has_navigator_10 = "navigator_10" in normalized
    has_navigator_pro = "navigator_pro" in normalized
    # The 1.x protocol family is its own generation; it must not fall through
    # to the shared-family None, or 1.7/stored conflicts would be invisible.
    if "navigator_1.7" in normalized or "navigator_1_7" in normalized or normalized.endswith("navigator_17"):
        return "navigator_17"
    if has_navigator_20 and has_navigator_10:
        return None
    if has_navigator_20:
        return "navigator_20"
    if has_navigator_10:
        return "navigator_10"
    if has_navigator_pro:
        return "navigator_pro"
    return None


def _web_variant_from_family(family: str | None) -> str | None:
    """Return the local web access variant for a Navigator family."""
    if family == "navigator_20":
        return "nav20"
    if family in ("navigator_10", "navigator_pro"):
        return "nav10"
    return None


def _expected_web_variant(families: set[str]) -> str | None:
    """Return the web variant the detected families imply, or None if ambiguous.

    Pro zoning can accompany HTTP or WebSocket. A default connection order
    is not evidence for a protocol conflict. Return None for Pro alone,
    or when the families disagree among themselves or imply
    nothing, so the caller does not read a second conflict out of the first.
    """
    variants = {
        variant for family in families - {"navigator_pro"} if (variant := _web_variant_from_family(family)) is not None
    }
    if len(variants) != 1:
        return None
    return variants.pop()


def _web_variant_from_supplement(supplement: IdmWebSupplement) -> str | None:
    """Return the best web access variant detected from a web supplement."""
    if supplement.web_variant in ("nav10", "nav20"):
        return supplement.web_variant
    family = navigator_family(supplement.navigator_version) or navigator_family(supplement.heatpump_model)
    return _web_variant_from_family(family)


@dataclass(frozen=True, slots=True)
class PollStatistics:
    """One snapshot of how polling is going, for diagnostics and sensors.

    Grouping these keeps the reporting surface one property instead of nine
    private attributes read from three other modules.
    """

    last_success: datetime | None
    last_duration: float | None
    consecutive_failures: int
    total_polls: int
    total_failures: int
    planned_registers: int
    known_registers: int
    jitter_percent: int
    write_cooldown_seconds: float


class IdmCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Coordinator to manage data fetching from IDM heat pump."""

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: ConfigEntry,
        client: IdmModbusClient,
        scan_interval: timedelta | None,
        sensor_descriptions: list[dict[str, Any]],
        binary_sensor_descriptions: list[dict[str, Any]],
        number_descriptions: list[dict[str, Any]],
        select_descriptions: list[dict[str, Any]],
        switch_descriptions: list[dict[str, Any]],
        hide_unused: bool = True,
        model_name: str = MODEL,
        firmware_version: str | None = None,
        model_info: IdmModelInfo | None = None,
        web_pin: str | None = None,
        web_host: str | None = None,
        web_supplement: IdmWebSupplement | None = None,
        web_variant: str | None = None,
        web_differential_circuits: frozenset[str] = frozenset(),
        device_hierarchy_enabled: bool = False,
        polling_jitter_percent: int = 0,
        unused_module_suggestion_seconds: float = DEFAULT_UNUSED_MODULE_SUGGESTION_SECONDS,
        write_cooldown_seconds: float = 5.0,
        write_protection: bool = False,
    ) -> None:
        self._client = client
        self._web_differential_circuits = web_differential_circuits
        self._write_protection = bool(write_protection)
        from .differential_circuits import differential_circuits, filter_descriptions

        differential = differential_circuits(config_entry.options) | web_differential_circuits
        self._sensor_descs = filter_descriptions(sensor_descriptions, differential, sensors=True)
        self._binary_descs = filter_descriptions(binary_sensor_descriptions, differential)
        self._number_descs = filter_descriptions(number_descriptions, differential)
        self._select_descs = filter_descriptions(select_descriptions, differential)
        self._switch_descs = filter_descriptions(switch_descriptions, differential)
        self._registers: list[RegisterDef] = []
        self._hide_unused = hide_unused
        self._model_name = model_name
        self._firmware_version = firmware_version
        self._model_info = model_info
        if model_info is not None:
            # Keep API-side model-gated register and write validation aligned
            # with the final model resolved by Home Assistant.
            self._client.set_model_info(model_info)
        self._web_pin = web_pin
        self._web_host = web_host or client.host
        self._web_supplement = (
            guard_heat_quantity_rollover(web_supplement, None) if web_supplement is not None else None
        )
        self._web_variant = web_variant if web_variant in ("nav10", "nav20") else None
        self._device_hierarchy_enabled = device_hierarchy_enabled
        if web_supplement is not None:
            self._web_variant = _web_variant_from_supplement(web_supplement) or self._web_variant
        self._last_web_error: str | None = None
        self._last_web_success: datetime | None = None
        self._web_alive: bool | None = None
        self._last_connection_state: str | None = None
        self._unused_registers: set[str] = set()
        self._web_fallback_registers: set[str] = set()
        self._logged_web_fallback: frozenset[str] = frozenset()
        self._unused_module_suggestion_seconds = unused_module_suggestion_seconds
        self._solar_unused_since: float | None = None
        self._solar_suggestion_dismissed: bool = False
        self._unsupported_registers: set[str] = set()
        self._alias_map: dict[int, list[str]] = {}
        self._register_by_name: dict[str, RegisterDef] = {}
        self._alias_primary_map: dict[int, str] | None = None
        self._room_mode_registers: list[RegisterDef] = []
        self._all_room_mode_registers: list[RegisterDef] = []
        self._device_info_cache: tuple[tuple[Any, ...], Any] | None = None
        self._hierarchy_device_ids: dict[tuple[str, str], str] = {}
        self._operation_analysis: OperationAnalysis | None = None
        self._plant_history: PlantHistory | None = None
        self._maintenance: MaintenanceTracker | None = None

        self._config_guard: ConfigGuard | None = None
        self._config_guard_data: dict[str, Any] | None = None
        self._config_guard_addresses: frozenset[int] = frozenset()
        self._config_drift: list[dict[str, Any]] | None = None
        self._plant_events: PlantEventTracker | None = None
        self._plant_event_error: str | None = None
        self._energy_statistics: EnergyStatistics | None = None
        self.analysis_history: AnalysisHistory | None = None
        self._entity_aware_polling_manager: EntityAwarePollingManager | None = None
        self._external_register_demand: dict[str, frozenset[str]] = {}
        self._polling_plan_total_count: int = 0
        self._polling_plan_active_count: int = 0
        self._polling_jitter_percent = max(0, min(20, polling_jitter_percent))
        self._refresh_is_on_demand = False
        self._last_poll_duration: float | None = None
        self._last_poll_success: datetime | None = None
        self._consecutive_poll_failures = 0
        self._quiet_outage_period = _QUIET_OUTAGE_PERIOD
        self._outage_started: float | None = None
        self._outage_escalated = False
        self._pending_web_writes: list[tuple[str, Any]] = []
        self._transient_zero_suppressed = 0
        self._counter_jitter_suppressed = 0
        self._total_poll_count = 0
        self._total_poll_failures = 0
        self._slow_poll_streak = 0
        self._fast_poll_streak = 0
        self._scan_interval_issue_active = False
        self._poll_duration_history: deque[float] = deque(maxlen=_POLL_DURATION_HISTORY_SIZE)
        self._dhw_boost_manager: DhwBoostManager | None = None
        self._delayed_refresh_task: asyncio.Task[None] | None = None
        # True while the pending write-confirmation task is inside its
        # refresh. Cancelling it there aborts Home Assistant's debounced
        # refresh, which the DataUpdateCoordinator records as a silently
        # failed update: last_update_success drops without any log line and
        # every coordinator entity reports unavailable for one poll cycle
        # (#537). The write path therefore only cancels while the task is
        # still in its sleep phase.
        self._confirmation_refresh_running = False
        self._refreshing_confirmation_tasks: set[asyncio.Task[None]] = set()
        self.manual_writes = ManualWrites(self)
        self._write_timestamps: dict[int, float] = {}
        # The last write the integration delivered per register, with the
        # content before it: the controller echoes the previous value for a
        # poll or two, and a deferred selection must not mistake that echo
        # for a change made elsewhere.
        self.last_written: dict[int, AcceptedWrite] = {}
        self._last_write_error: dict[str, Any] | None = None
        self._web_variant_conflict_logged = False
        # The (web, Modbus) model pair whose conflict warning was already
        # logged; the web poll loop would repeat the identical warning every
        # cycle otherwise (#381).
        self._web_model_conflict_logged: tuple[str, str] | None = None
        self._web_auth_blocked = False
        self.power_limit_lock = asyncio.Lock()
        self._write_cooldown_seconds = max(0.0, min(600.0, write_cooldown_seconds))
        # Room-mode individual validation is expensive (one Modbus read per
        # register). Run it on the first poll, then only every Nth poll.
        self._room_mode_validation_counter = 0
        self._room_mode_validation_interval = 6
        # Persistent web client pool: keeps the Navigator web client across
        # polls so the TCP+auth overhead is paid once per session instead of
        # every 30s. Invalidated on failure and closed in async_shutdown.
        self._web_client_pool = IdmWebClientPool()

        super().__init__(
            hass,
            _LOGGER,
            config_entry=config_entry,
            name="IDM Heatpump",
            update_interval=scan_interval,
        )

    def register_required_registers(self, owner: str, names: Iterable[str]) -> Callable[[], None]:
        """Declare registers a non-entity consumer needs polled, and how to undo it.

        Entity-aware polling narrows the poll to what enabled entities need.
        Consumers that read ``self.data`` without owning an entity — the KNX
        bridge above all, which serves 654 objects — are invisible to that plan,
        so a register whose Home Assistant entity the user disabled silently
        stopped being polled and the bridge published nothing for it. Declaring
        the demand here keeps those registers in the plan.

        Returns the callable that withdraws this owner's demand again.
        """
        self._external_register_demand[owner] = frozenset(names)
        self._notify_register_demand_changed()

        def _release() -> None:
            if self._external_register_demand.pop(owner, None) is not None:
                self._notify_register_demand_changed()

        return _release

    @property
    def externally_required_registers(self) -> frozenset[str]:
        """Return every register a non-entity consumer declared it needs."""
        if not self._external_register_demand:
            return frozenset()
        return frozenset().union(*self._external_register_demand.values())

    def _notify_register_demand_changed(self) -> None:
        """Re-plan polling so a demand change takes effect on the next poll."""
        manager = self._entity_aware_polling_manager
        if manager is not None:
            manager.schedule_replan()

    @property
    def active_registers(self) -> tuple[RegisterDef, ...]:
        """Return the registers the next poll will read."""
        return tuple(self._registers)

    @property
    def register_map_names(self) -> frozenset[str]:
        """Return every register name of the configured map, polled or not.

        ``active_registers`` narrows with the polling plan; this set keeps the
        full map a model resolution produced, so setup-time decisions (such as
        stale-entity cleanup) are not fooled by a narrowed poll.
        """
        return frozenset(self._register_by_name)

    def set_active_registers(self, registers: Sequence[RegisterDef], *, total: int) -> None:
        """Narrow the poll to ``registers`` out of ``total`` known ones.

        Owned by the coordinator because the room-mode subset and the counters
        diagnostics reports have to stay consistent with the register list; a
        caller assigning the list directly had to remember all three.
        """
        self._registers = list(registers)
        self._alias_primary_map = None
        selected_names = {register.name for register in self._registers}
        self._room_mode_registers = [
            register for register in self._all_room_mode_registers if register.name in selected_names
        ]
        self._polling_plan_total_count = total
        self._polling_plan_active_count = len(self._registers)

    @property
    def alias_map(self) -> Mapping[int, Sequence[str]]:
        """Return the register names that share one Modbus address."""
        return self._alias_map

    @property
    def poll_statistics(self) -> PollStatistics:
        """Return a snapshot of the polling counters for diagnostics."""
        return PollStatistics(
            last_success=self._last_poll_success,
            last_duration=self._last_poll_duration,
            consecutive_failures=self._consecutive_poll_failures,
            total_polls=self._total_poll_count,
            total_failures=self._total_poll_failures,
            planned_registers=self._polling_plan_active_count,
            known_registers=self._polling_plan_total_count,
            jitter_percent=self._polling_jitter_percent,
            write_cooldown_seconds=self._write_cooldown_seconds,
        )

    @property
    def request_metrics(self) -> dict[str, Any]:
        """Return the request-level transport metrics snapshot for diagnostics.

        The entry setup wraps its transport in the passive request-metrics
        decorator; clients without that wrapper (web-only entries, stubs in
        tests) answer an empty snapshot instead of failing diagnostics.
        """
        raw = getattr(self._client, "request_metrics", None)
        if callable(raw):
            raw = raw()
        if isinstance(raw, dict):
            return raw
        return {}

    @property
    def hierarchy_device_ids(self) -> Mapping[tuple[str, str], str]:
        """Return the device registry IDs of the entry's sub-devices."""
        return self._hierarchy_device_ids

    def set_hierarchy_device_ids(self, device_ids: Mapping[tuple[str, str], str]) -> None:
        """Remember the sub-device IDs so a later model correction can update them."""
        self._hierarchy_device_ids = dict(device_ids)

    @property
    def entity_aware_polling_manager(self) -> EntityAwarePollingManager | None:
        """Return the polling manager, if one has been attached."""
        return self._entity_aware_polling_manager

    def attach_entity_aware_polling_manager(self, manager: EntityAwarePollingManager) -> None:
        """Attach the one polling manager this coordinator answers to."""
        self._entity_aware_polling_manager = manager

    @property
    def dhw_boost_manager(self) -> DhwBoostManager | None:
        """Return the domestic hot water boost manager, if one was created."""
        return self._dhw_boost_manager

    def attach_dhw_boost_manager(self, manager: DhwBoostManager) -> None:
        """Attach the one boost manager this coordinator answers to."""
        self._dhw_boost_manager = manager

    def setup_registers(
        self,
        circuits: list[str],
        zone_count: int,
        zone_rooms: dict[int, int],
        enable_cascade: bool = False,
        model_info: IdmModelInfo | None = None,
        descriptions: list[dict[str, Any]] | None = None,
    ) -> None:
        if descriptions is not None:
            self._registers = collect_registers_from_descriptions(descriptions)
            self._alias_map = collect_aliases_from_descriptions(descriptions)
        elif model_info is None:
            self._registers = collect_all_registers(circuits, zone_count, zone_rooms, enable_cascade)
            self._alias_map = collect_alias_map(circuits, zone_count, zone_rooms, enable_cascade)
        else:
            self._registers = collect_all_registers(
                circuits, zone_count, zone_rooms, enable_cascade, model_info=model_info
            )
            self._alias_map = collect_alias_map(circuits, zone_count, zone_rooms, enable_cascade, model_info=model_info)
        from .differential_circuits import configured_differential_circuits, register_allowed

        differential = configured_differential_circuits(self)
        self._registers = [reg for reg in self._registers if register_allowed(reg.name, differential)]
        self._alias_map = {
            address: [name for name in names if register_allowed(name, differential)]
            for address, names in self._alias_map.items()
        }
        self._register_by_name = {reg.name: reg for reg in self._registers}
        self._alias_primary_map = None
        # Room-mode registers only depend on the register set (fixed at setup
        # time), so precompute them once instead of re-scanning all registers
        # on every poll.
        self._room_mode_registers = [reg for reg in self._registers if _is_zone_room_mode_register(reg)]
        self._all_room_mode_registers = list(self._room_mode_registers)
        self._polling_plan_total_count = len(self._registers)
        self._polling_plan_active_count = len(self._registers)
        # Reset so the next poll always individually validates the (possibly
        # new) room-mode register set, instead of picking up mid-cycle where
        # a reconfigure (e.g. adding a zone) could skip a newly added
        # register's first read for up to _room_mode_validation_interval polls.
        self._room_mode_validation_counter = 0
        self._invalidate_device_info_cache()

    def attach_operation_analysis(self, analysis: OperationAnalysis) -> None:
        """Attach the restart-safe operating analysis before first refresh."""
        self._operation_analysis = analysis

    @property
    def operation_analysis(self) -> OperationAnalysis | None:
        return self._operation_analysis

    def attach_plant_history(self, history: PlantHistory) -> None:
        """Attach the daily tank-temperature and fault-flag history before first refresh."""
        self._plant_history = history

    @property
    def plant_history(self) -> PlantHistory | None:
        return self._plant_history

    def attach_plant_events(self, tracker: PlantEventTracker) -> None:
        """Attach the bus-event tracker before the first refresh."""
        self._plant_events = tracker

    def _publish_plant_events(self, data: Mapping[str, Any]) -> None:
        """Fire plant events for the edges between the previous and this snapshot.

        Called while ``self.data`` still is the previous complete snapshot.
        A failure warns once per distinct error: a broken tracker must not
        repeat the same warning on every poll, but a changed error is a new
        situation worth reporting again.
        """
        if self._plant_events is None:
            return
        try:
            self._plant_events.process(self.data, data, self._unused_registers)
        except Exception as err:  # noqa: BLE001 - a CancelledError must propagate
            error = f"{err.__class__.__name__}: {err}"
            if error != self._plant_event_error:
                self._plant_event_error = error
                _LOGGER.warning(
                    "Could not publish IDM plant events (%s); normal polling continues",
                    error,
                )
        else:
            self._plant_event_error = None

    def attach_energy_statistics(self, statistics: EnergyStatistics) -> None:
        """Attach persistent energy statistics before first refresh."""
        self._energy_statistics = statistics
        # The accumulator lives for this coordinator's lifetime, independently
        # of whether its raw power entities remain enabled in the registry.
        self.register_required_registers("energy_statistics", statistics.required_registers)

    def attach_maintenance(self, tracker: MaintenanceTracker) -> None:
        """Attach the maintenance interval before first refresh."""
        self._maintenance = tracker

    @property
    def maintenance(self) -> MaintenanceTracker | None:
        return self._maintenance

    def _evaluate_maintenance(self, data: Mapping[str, Any] | None = None) -> None:
        """Evaluate the service interval after every snapshot; read-only and never fatal."""
        if self._maintenance is None:
            return
        try:
            self._maintenance.observe(
                maintenance_counter_snapshot(self, data),
                interval_hours_from_options(self.config_entry.options if self.config_entry is not None else None),
            )
        except Exception:
            _LOGGER.warning("Could not evaluate the IDM maintenance interval; normal polling continues", exc_info=True)

    def _process_plant_history(self, data: Mapping[str, Any]) -> None:
        """Fold one complete snapshot into the daily tank-temperature and fault-flag history.

        A failure warns on every poll like the other snapshot consumers; the
        history is diagnostic and must not stop the poll.
        """
        if self._plant_history is None:
            return
        try:
            self._plant_history.process_snapshot(data, self._unused_registers)
        except Exception:
            _LOGGER.warning("Could not update IDM plant history; normal polling continues", exc_info=True)

    def attach_config_guard(self, guard: ConfigGuard) -> None:
        """Attach the saved setpoint reference before first refresh."""
        self._config_guard = guard
        self._config_guard_data = None
        self._config_guard_addresses = frozenset()
        self._config_drift = None

    @property
    def config_guard(self) -> ConfigGuard | None:
        return self._config_guard

    @property
    def config_guard_data(self) -> Mapping[str, Any] | None:
        """Latest confirmed plant snapshot, never an optimistic write overlay."""
        return self._config_guard_data

    @property
    def config_drift(self) -> list[dict[str, Any]] | None:
        """The current deviations from the saved setpoints, None without a reference."""
        return self._config_drift

    def _evaluate_config_drift(self, data: Mapping[str, Any]) -> None:
        """Compare the live setpoints with the saved reference after every snapshot.

        A failure warns like the other snapshot consumers and never stops
        the poll; the guard is diagnostic and writes nothing.
        """
        if self._config_guard is None:
            return
        try:
            self._config_guard_data = dict(data)
            self._config_guard_addresses = setpoint_invalidation_addresses(self)
            # A persisted boost may own targets from before a reload. Wait for
            # its manager to load before judging the first Modbus snapshot.
            if self._config_guard.configured and self.update_interval is not None and self._dhw_boost_manager is None:
                self._config_drift = None
                return
            self._config_drift = evaluate_config_drift(self, data)
        except Exception:
            self._config_guard_data = None
            self._config_guard_addresses = frozenset()
            self._config_drift = None
            _LOGGER.warning("Could not compare the IDM setpoints; normal polling continues", exc_info=True)

    @property
    def energy_statistics(self) -> EnergyStatistics | None:
        return self._energy_statistics

    @property
    def sensor_descriptions(self) -> list[dict[str, Any]]:
        return self._sensor_descs

    @property
    def binary_sensor_descriptions(self) -> list[dict[str, Any]]:
        return self._binary_descs

    @property
    def number_descriptions(self) -> list[dict[str, Any]]:
        return self._number_descs

    @property
    def select_descriptions(self) -> list[dict[str, Any]]:
        return self._select_descs

    @property
    def switch_descriptions(self) -> list[dict[str, Any]]:
        return self._switch_descs

    @property
    def client(self) -> IdmModbusClient:
        return self._client

    @property
    def hide_unused(self) -> bool:
        return self._hide_unused

    @property
    def device_hierarchy_enabled(self) -> bool:
        """Return whether entities should be organized into subdevices."""
        return self._device_hierarchy_enabled

    @property
    def write_protection(self) -> bool:
        """Whether this entry refuses every plant write.

        With the option on, ordinary writes (Modbus, the register-named web
        path, the four web write methods) raise a translated error before any
        transport call. Writes that end a change this integration started
        earlier — ending a hot-water boost, releasing a leased bridge limit —
        pass ``restoring=True`` and stay possible.
        """
        return self._write_protection

    def _refuse_write(self, restoring: bool) -> None:
        """Raise when a write must not reach the plant under write protection."""
        if self._write_protection and not restoring:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="write_protection_active",
            )

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def firmware_version(self) -> str | None:
        return self._firmware_version

    @property
    def model_info(self) -> IdmModelInfo | None:
        return self._model_info

    @property
    def web_alive(self) -> bool | None:
        """Whether the last web-supplement refresh answered (None: never ran)."""
        return self._web_alive

    @property
    def web_last_success(self) -> datetime | None:
        """Timestamp of the last successful web-supplement refresh."""
        return self._last_web_success

    @property
    def web_supplement(self) -> IdmWebSupplement | None:
        return self._web_supplement

    @property
    def web_differential_circuits(self) -> frozenset[str]:
        """Circuits detected as differential through the web supplement."""
        return self._web_differential_circuits

    def set_web_differential_circuits(self, detected: frozenset[str]) -> None:
        """Update the web-detected differential circuits.

        A change cannot reshape the already built entities, so it is logged
        with a reload hint; the manual option and the next setup apply it.
        """
        if detected == self._web_differential_circuits:
            return
        self._web_differential_circuits = detected
        _LOGGER.info(
            "IDM web supplement reports differential heating circuits: %s"
            " (reload the entry to apply the entity shaping)",
            ", ".join(sorted(c.upper() for c in detected)) or "none",
        )

    @property
    def myidm_id(self) -> str | None:
        """Return the latest known compact myIDM ID."""
        if self._web_supplement is None:
            return None
        return self._web_supplement.myidm_id

    @property
    def web_enabled(self) -> bool:
        return bool(self._web_pin)

    @property
    def web_host(self) -> str:
        return self._web_host

    @property
    def web_variant(self) -> str | None:
        """Return the cached web client variant ('nav10' or 'nav20')."""
        return self._web_variant

    @property
    def model_conflict_summary(self) -> dict[str, Any]:
        """Read-only summary of model detection sources for diagnostics (#170).

        Derives only from existing detection fields; performs no I/O, model
        selection, or persistence. Used by diagnostics to classify a conflicting
        model report without exposing private connection data.
        """
        from .const import CONF_MODEL_OVERRIDE

        entry = self.config_entry
        entry_data = getattr(entry, "data", None) if entry is not None else None
        if not isinstance(entry_data, dict):
            entry_data = {}
        stored_version = entry_data.get(CONF_DETECTED_NAVIGATOR_VERSION)
        modbus_family = navigator_family(self._model_name)
        stored_family = navigator_family(stored_version) if isinstance(stored_version, str) else None
        detected_families = {family for family in (modbus_family, stored_family) if family is not None}
        conflict = len(detected_families) > 1

        # The web variant is independent hard evidence and must be weighed here.
        # The nav10 client speaks a WebSocket on port 61220, the nav20 client
        # local HTTP with CSRF handling - the one that actually connected
        # identifies the controller generation. Comparing only the Modbus and
        # stored families left exactly the mismatch this summary exists to
        # surface invisible (#192): a controller answering the nav20 web client
        # while Modbus detection reported Navigator 10 was summarized as
        # "conflict: false", so every bug report filed with it looked clean.
        expected_web_variant = _expected_web_variant(detected_families)
        web_variant_conflict = (
            expected_web_variant is not None
            and self._web_variant is not None
            and expected_web_variant != self._web_variant
        )
        return {
            "selected_family": modbus_family,
            "stored_family": stored_family,
            "web_variant": self._web_variant,
            "expected_web_variant": expected_web_variant,
            "web_variant_conflict": web_variant_conflict,
            "software_version": self._firmware_version,
            "manual_override": entry_data.get(CONF_MODEL_OVERRIDE),
            "conflict": conflict or web_variant_conflict,
        }

    @property
    def last_web_error(self) -> str | None:
        return self._last_web_error

    @property
    def web_auth_blocked(self) -> bool:
        """Whether web polling stopped because the controller rejected the PIN.

        Navigator firmware locks the local login after repeated failed attempts,
        so retrying a PIN the controller has already refused is how this
        integration would cause the lockout it then reports. Cleared by a
        reload, which is what applying a new PIN triggers.
        """
        return self._web_auth_blocked

    @property
    def web_value_keys(self) -> tuple[str, ...]:
        """Return currently available optional web value keys."""
        if self._web_supplement is None:
            return ()
        return tuple(sorted(self._web_supplement.sensor_values))

    @property
    def transient_zero_suppressed(self) -> int:
        """Return how many single-poll zero readings were suppressed."""
        return self._transient_zero_suppressed

    @property
    def counter_jitter_suppressed(self) -> int:
        """Return how many sub-tolerance counter step-backs were held."""
        return self._counter_jitter_suppressed

    def _suppress_transient_counter_zeros(self, data: dict[str, Any]) -> None:
        """Guard lifetime energy counters against device-side glitches.

        Two glitches on the same counter family, both read by Home Assistant
        as a meter reset on a ``total_increasing`` state, which books the
        whole lifetime counter as fresh consumption:

        * a single-poll 0.0 answer on a monotonic kWh counter
          (kodebach/hacs-idm-heatpump#322): the key is dropped for one poll —
          a genuine device-side reset then appears one cycle later, when the
          previous snapshot no longer carries the key;
        * a step back within FLOAT32 rounding noise (#578): the controller
          integrates the totals itself and wobbles in the second decimal
          between polls. The previous value is held; a real reset drops far
          below the tolerance and passes through unchanged.
        """
        previous = self.data if isinstance(self.data, dict) else {}
        for name in LIFETIME_ENERGY_COUNTER_REGISTERS:
            if name not in data:
                continue
            value = data[name]
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                continue
            last = previous.get(name)
            if isinstance(last, bool) or not isinstance(last, (int, float)) or last <= 0:
                continue
            if value == 0:
                del data[name]
                self._transient_zero_suppressed += 1
                _LOGGER.debug(
                    "Suppressing transient zero on lifetime counter %s (was %s last poll)",
                    name,
                    last,
                )
                continue
            if 0 < last - value <= _counter_jitter_tolerance(last):
                data[name] = last
                self._counter_jitter_suppressed += 1
                _LOGGER.debug(
                    "Holding lifetime counter %s at %s; the controller answered %s within rounding noise",
                    name,
                    last,
                    value,
                )

    @staticmethod
    def _web_counter_dropped_keys(supplement: Any, previous: Any) -> set[str]:
        """Return lifetime web counters whose new reading is a transient zero."""
        if previous is None:
            return set()
        new_values = getattr(supplement, "sensor_values", None) or {}
        old_values = getattr(previous, "sensor_values", None) or {}
        dropped: set[str] = set()
        for key in _WEB_LIFETIME_COUNTER_KEYS:
            entry = new_values.get(key)
            if entry is None:
                continue
            value = entry.native_value
            if isinstance(value, bool) or not isinstance(value, (int, float)) or value != 0:
                continue
            old_entry = old_values.get(key)
            last = getattr(old_entry, "native_value", None) if old_entry is not None else None
            if isinstance(last, bool) or not isinstance(last, (int, float)) or last <= 0:
                continue
            dropped.add(key)
        return dropped

    @staticmethod
    def _web_counter_held_values(supplement: Any, previous: Any) -> dict[str, IdmWebSensorValue]:
        """Return lifetime web counters whose new reading is rounding jitter.

        Same tolerance as the Modbus path (#578): a step back within the
        band keeps the previous entry so the entity state never decreases.
        """
        if previous is None:
            return {}
        new_values = getattr(supplement, "sensor_values", None) or {}
        old_values = getattr(previous, "sensor_values", None) or {}
        held: dict[str, IdmWebSensorValue] = {}
        for key in _WEB_LIFETIME_COUNTER_KEYS:
            entry = new_values.get(key)
            if entry is None:
                continue
            value = entry.native_value
            if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
                continue
            old_entry = old_values.get(key)
            if not isinstance(old_entry, IdmWebSensorValue):
                continue
            last = old_entry.native_value
            if isinstance(last, bool) or not isinstance(last, (int, float)) or last <= 0:
                continue
            if 0 < last - value <= _counter_jitter_tolerance(last):
                held[key] = old_entry
        return held

    def _suppress_transient_web_counter_zeros(self, supplement: Any) -> Any:
        """Apply the counter glitch guards to lifetime web energy counters.

        Same rationale as ``_suppress_transient_counter_zeros``: the
        device-side heat-quantity totals arrive as ``total_increasing`` kWh
        values, and a single-poll zero would corrupt downstream meter
        statistics, while a sub-tolerance step back is held at the previous
        value so the state never decreases. Today's counters are deliberately
        excluded — they legitimately return to zero at day boundaries.
        """
        dropped = self._web_counter_dropped_keys(supplement, self._web_supplement)
        held = self._web_counter_held_values(supplement, self._web_supplement)
        if not dropped and not held:
            return supplement
        if dropped:
            self._transient_zero_suppressed += len(dropped)
            _LOGGER.debug("Suppressing transient zero on web lifetime counters %s", sorted(dropped))
        if held:
            self._counter_jitter_suppressed += len(held)
            _LOGGER.debug("Holding web lifetime counters within rounding noise: %s", sorted(held))
        sensor_values = {
            name: value
            for name, value in (getattr(supplement, "sensor_values", None) or {}).items()
            if name not in dropped
        }
        values = {
            name: value for name, value in (getattr(supplement, "values", None) or {}).items() if name not in dropped
        }
        for name, entry in held.items():
            sensor_values[name] = entry
            values[name] = entry.value
        return replace(supplement, values=values, sensor_values=sensor_values)

    def _effective_sentinels_of(self, register_name: str) -> tuple[int | float | str, ...]:
        """Return the register's effective sentinel set, empty when unknown."""
        register = self._register_by_name.get(register_name)
        if register is None and not self._register_by_name and self._registers:
            register = next((reg for reg in self._registers if reg.name == register_name), None)
        sentinels = getattr(register, "effective_sentinel_values", None)
        if sentinels is None:
            sentinels = getattr(register, "sentinel_values", ())
        return tuple(sentinels or ())

    @property
    def hp_flow_sentinels(self) -> tuple[int | float | str, ...]:
        """Identify absent flow readings even when unused registers are shown."""
        return self._effective_sentinels_of("hp_flow_temp")

    def _register_reports_not_present(self, register_name: str, value: Any, data: dict[str, Any]) -> bool:
        """Whether a register reading means "no value" rather than a measurement.

        Either the value is one of the register's documented not-present
        sentinels, or — for the heat-sink flow rate — the reading is the
        spurious UCHAR 0.0 that plants without a plate heat exchanger decode
        from the FLOAT -1.0 pattern (Known Limitations, discussion #516):
        there the sibling flow temperature still reporting the sentinel is
        the signature.
        """
        if value in self._effective_sentinels_of(register_name):
            return True
        if register_name == "heat_sink_flow_rate":
            sibling = data.get("heat_sink_flow_temp")
            sibling_is_sentinel = sibling is None or sibling in self._effective_sentinels_of("heat_sink_flow_temp")
            if (
                sibling_is_sentinel
                and isinstance(value, (int, float))
                and not isinstance(value, bool)
                and float(value) == 0.0
            ):
                return True
        return False

    @property
    def web_fallback_registers(self) -> set[str]:
        """Return registers whose not-present Modbus reading was filled from the web supplement."""
        return set(self._web_fallback_registers)

    def _apply_web_not_present_fallback(
        self, data: dict[str, Any], *, from_modbus_poll: bool = False
    ) -> dict[str, Any]:
        """Fill registers that report "not present" from the web supplement (#516).

        In auto mode the Modbus poll owns register values, and an existing
        register that reports its not-present pattern keeps its entity
        unavailable even when the controller's web interface serves a live
        value for the same quantity — the reporter of discussion #516 read a
        permanent 0 L/min while the web flowmeter showed the real flow. Only
        not-present readings are replaced; a real Modbus value always wins
        over the slower web supplement. Web-only mode bridges these values
        wholesale already and never runs this method.

        The debug line names the filled registers once per change: a plant
        that never serves a register over Modbus fills it on every poll and
        every web refresh, and repeating the line made it most of the log
        (#804).
        """
        supplement = self._web_supplement
        if from_modbus_poll:
            data.pop("web_hp_flow_temperature_source", None)
        if supplement is None or self.update_interval is None:
            if from_modbus_poll:
                self._web_fallback_registers.clear()
                self._logged_web_fallback = frozenset()
            return data
        from .web_data import web_to_register_value

        if from_modbus_poll:
            self._web_fallback_registers.clear()
        for name, entry in (supplement.sensor_values or {}).items():
            register_name = web_to_register_value(name)
            if register_name is None or register_name not in data:
                continue
            value = getattr(entry, "native_value", None)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
                continue
            if (
                not from_modbus_poll and register_name in self._web_fallback_registers
            ) or self._register_reports_not_present(register_name, data[register_name], data):
                data[register_name] = value
                self._web_fallback_registers.add(register_name)
                if register_name == "hp_flow_temp":
                    data["web_hp_flow_temperature_source"] = name
        filled = frozenset(self._web_fallback_registers)
        if filled != self._logged_web_fallback:
            self._logged_web_fallback = filled
            if filled:
                _LOGGER.debug("Web supplement fills not-present registers: %s", ", ".join(sorted(filled)))
        return data

    def _web_register_bridge_data(self) -> dict[str, Any]:
        """Bridge web values into register-named coordinator data.

        Only meaningful without a Modbus connection (web-only mode): the
        web supplement's values are copied under their Modbus register
        names (``web_data.WEB_TO_REGISTER_ALIASES`` plus the per-circuit
        keys), together with the heating-circuit flow setpoints and the
        hot-water setpoint from the web detail frames. Register-keyed
        consumers - calculated sensors, the KNX bridge, the operating
        analysis - keep working from the web snapshot alone. Values the
        web interface does not deliver simply stay absent, exactly like a
        register the controller never answers.
        """
        supplement = self._web_supplement
        if supplement is None:
            return {}
        from .web_data import web_to_register_value

        bridged: dict[str, Any] = {}
        sensor_values = supplement.sensor_values or {}
        for name, item in sensor_values.items():
            register_name = web_to_register_value(name)
            if register_name is None:
                continue
            value = getattr(item, "native_value", None)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
                continue
            bridged[register_name] = value
            if register_name == "hp_flow_temp":
                bridged["web_hp_flow_temperature_source"] = name
        # #598: web-only dual-label plants keep the intermediate-loop proxy,
        # but never mix that loop with a partial plain B33/B34 pair (#887).
        # In mixed mode the distinct dual-label sensors never fill Modbus HP registers.
        if "hp_flow_temp" not in bridged and "hp_return_temp" not in bridged:
            for name, register_name in (
                ("intermediate_flow_temperature", "hp_flow_temp"),
                ("intermediate_return_temperature", "hp_return_temp"),
            ):
                value = getattr(sensor_values.get(name), "native_value", None)
                if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
                    continue
                bridged[register_name] = value
                if register_name == "hp_flow_temp":
                    bridged["web_hp_flow_temperature_source"] = name
        # Navigator 10 flow setpoints (temperatures.set of the detail frame)
        # and the hot-water setpoint (FW030) have no plain web value entry.
        for circuit in supplement.heating_circuits or ():
            hc_id = str(getattr(circuit, "hc_id", "")).lower()
            setpoint = getattr(circuit, "flow_setpoint", None)
            if hc_id and isinstance(setpoint, (int, float)) and not isinstance(setpoint, bool):
                bridged[f"hc_{hc_id}_setpoint_flow_temp"] = float(setpoint)
        dhw = supplement.dhw_setpoint
        if dhw is not None:
            value = getattr(dhw, "value", None)
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                bridged["dhw_setpoint"] = value
        return bridged

    def _web_metadata_data(self) -> dict[str, str]:
        """Return web metadata stored alongside the Modbus data snapshot."""
        supplement = self._web_supplement
        if supplement is None:
            return {}
        values = {
            "web_navigator_version": supplement.navigator_version,
            "web_software_version": supplement.software_version,
            "web_heatpump_model": supplement.heatpump_model,
            "web_myidm_id": supplement.myidm_id,
        }
        return {key: value for key, value in values.items() if value}

    @property
    def missing_web_core_values(self) -> tuple[str, ...]:
        """Return core web metadata keys missing from the latest successful snapshot."""
        if self._web_supplement is None:
            return ()
        values = self._web_supplement.sensor_values
        return tuple(key for key in _WEB_CORE_VALUE_KEYS if key not in values)

    @property
    def unused_registers(self) -> set[str]:
        return self._unused_registers

    @property
    def unsupported_registers(self) -> set[str]:
        """Registers rejected by the device with Modbus exception code 2."""
        return self._unsupported_registers

    @property
    def registers_count(self) -> int:
        return len(self._registers)

    def get_register(self, register_name: str) -> RegisterDef | None:
        """Return a register by name via the cached name index (O(1)).

        Write-only action registers such as ``error_acknowledge`` carry no
        entity description, so they never enter the index that is built from
        entity descriptions. The model's full register map is the authority
        for those: when the family is known (``model_info``), the lookup
        falls back to the API's model-gated map - the Navigator 1.x map
        shadows the name with its coil c3000, so the write always targets
        the family's own address - and caches the result. Without a known
        model the lookup stays strict (issue #319: never write an address
        that is undocumented on the attached controller).
        """
        register = self._register_by_name.get(register_name)
        if register is not None:
            return register
        if self._model_info is None:
            return None
        try:
            resolved = _api_get_register(register_name, model_info=self._model_info)
        except ValueError:
            return None
        self._register_by_name[register_name] = resolved
        return resolved

    def is_register_unused(self, register_name: str, value: Any) -> bool:
        """Check if a register value indicates an unused/invalid register.

        SENT-02 (0.8.7): the API-declared ``effective_sentinel_values`` are the
        single authority. When a register resolves to a non-empty sentinel set
        (every FLOAT/UCHAR/UINT16/INT16 register does, either explicitly or via
        the API's datatype default), only those values — plus NaN/inf — count as
        unused. The previous numeric heuristic (-1/255/65535/-32768) and the
        ``NEGATIVE_ONE_VALID_REGISTERS`` exception list are now encoded in the
        API and no longer evaluated here; they remain in ``const.py`` for
        backwards-compatibility/documentation only.
        """
        if not self._hide_unused:
            return False
        if value is None:
            return True
        register = self._register_by_name.get(register_name)
        if register is None and not self._register_by_name and self._registers:
            # Fallback for code paths that mutate _registers directly (e.g. tests)
            register = next((reg for reg in self._registers if reg.name == register_name), None)
        sentinel_values = getattr(register, "effective_sentinel_values", None)
        if sentinel_values is None:
            # Older API without effective_sentinel_values: fall back to raw field.
            sentinel_values = getattr(register, "sentinel_values", ())
        if sentinel_values:
            # A documented enum state (e.g. 255 = "Not configured" listed in
            # enum_options) is shown as a valid state rather than hidden, so the
            # enum membership takes precedence over the sentinel default.
            enum_options = getattr(register, "enum_options", None)
            if isinstance(enum_options, dict) and value in enum_options:
                return False
            if value in sentinel_values:
                return True
            return isinstance(value, float) and (math.isnan(value) or math.isinf(value))
        # Registers without a numeric sentinel (BOOL/BITFLAG): only NaN/inf count.
        return isinstance(value, float) and (math.isnan(value) or math.isinf(value))

    def _scoped_issue_id(self, issue_id: str) -> str:
        """Return `issue_id` scoped to this coordinator's config entry."""
        entry_id = self.config_entry.entry_id if self.config_entry is not None else None
        return scoped_issue_id(entry_id, issue_id)

    def dismiss_solar_suggestion(self) -> None:
        """Keep the solar module despite the unused-registers suggestion.

        Set by the repair flow's *keep* action; polls then stop re-raising
        the issue until a live solar value resets the whole mechanism.
        """
        self._solar_suggestion_dismissed = True

    def _evaluate_unused_solar_suggestion(self) -> None:
        """Suggest switching the solar module off when it never reports.

        A plant whose solar-thermal registers report the unused sentinel on
        every poll for a full day most likely has no collectors: the
        *Solaranlage* device then only carries permanently unavailable
        entities. The suggestion is a repair issue with a fix flow that
        turns the module off (or keeps it, which dismisses this round).
        The window is in-memory and starts over after a restart — the issue
        simply reappears a day later if nothing changed.
        """
        solar_names = [name for name in self._register_by_name if name.startswith("solar_")]
        if not solar_names:
            return
        issue_id = self._scoped_issue_id(ISSUE_SOLAR_MODULE_UNUSED)
        if not set(solar_names) <= self._unused_registers:
            self._solar_unused_since = None
            self._solar_suggestion_dismissed = False
            if ir.async_get(self.hass).async_get_issue(DOMAIN, issue_id) is not None:
                ir.async_delete_issue(self.hass, DOMAIN, issue_id)
            return
        if self._solar_suggestion_dismissed:
            return
        now = time.monotonic()
        if self._solar_unused_since is None:
            self._solar_unused_since = now
            return
        if now - self._solar_unused_since < self._unused_module_suggestion_seconds:
            return
        if ir.async_get(self.hass).async_get_issue(DOMAIN, issue_id) is not None:
            return
        entry_id = self.config_entry.entry_id if self.config_entry is not None else None
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            issue_id,
            config_entry_id=entry_id,
            is_fixable=True,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_SOLAR_MODULE_UNUSED,
            data={"entry_id": entry_id},
        )

    async def _async_read_registers_resilient(self, registers: list[RegisterDef]) -> dict[str, Any]:
        """Read every register the device still answers, skipping known-dead ones.

        Isolating an address the device rejects with Modbus exception code 2 is
        the API's job: ``read_batch`` falls back to individual reads for a group
        the device refuses and records the offending register, so the exception
        never reaches this method. The coordinator only keeps its own skip-list
        in step (see ``_merge_unsupported_registers``) and lets every other
        error through, because a connection fault must fail the poll rather than
        be mistaken for an unsupported register.
        """
        if not registers:
            return {}

        readable = [reg for reg in registers if reg.name not in self._unsupported_registers]
        if not readable:
            return {}

        return await self._client.read_batch(readable)

    def _log_unsupported_registers(self, register_names: list[str]) -> None:
        """Explain registers the heat pump does not implement.

        idm-heatpump-api answers ``Illegal Data Address`` inside ``read_batch``,
        marks the register permanently failed and logs that at debug level, so
        without this line nothing in a default installation's log explains why
        an entity went unavailable and stayed there.

        It is deliberately a log line and not a repair issue. A repair asks the
        user to act, and there is nothing to act on: the controller does not
        implement the address, which is simply what a model, firmware or
        hardware option without that function looks like. Presenting it as a
        warning card made a normal condition read like a defect. The full list
        is in the diagnostics download as ``unsupported_registers``.
        """
        for register_name in register_names:
            register = self._register_by_name.get(register_name)
            address = getattr(register, "address", None)
            _LOGGER.info(
                "IDM register %s at address %s is not implemented by this heat pump; "
                "skipping it and continuing with the supported registers. This is normal "
                "for a model or firmware without that function and needs no action",
                register_name,
                address if address is not None else "unknown",
            )

    def _merge_unsupported_registers(self) -> None:
        """Mirror the library's unsupported-register set into the coordinator.

        idm-heatpump-api marks registers that respond with Modbus ``Illegal Data
        Address`` (exception code 2) as permanently failed and skips them on
        subsequent ``read_batch`` calls. The coordinator keeps its own
        ``_unsupported_registers`` skip-list (used for the zone-room mode path
        and surfaced via the ``unsupported_registers`` property), so the two
        sets must stay in sync.

        This is also where a newly discovered unsupported register becomes
        visible to the user. The API swallows the exception inside
        ``read_batch`` and logs it at debug level, so nothing else in the poll
        can report it (see ``_log_unsupported_registers``).
        """
        library_unsupported = self._client.get_unsupported_registers()
        if not library_unsupported:
            return
        new_unsupported = [name for name in library_unsupported if name not in self._unsupported_registers]
        if not new_unsupported:
            return
        self._unsupported_registers.update(new_unsupported)
        _LOGGER.debug(
            "Library reported %d unsupported register(s); merged into coordinator skip-list: %s",
            len(new_unsupported),
            new_unsupported,
        )
        self._log_unsupported_registers(new_unsupported)

    async def _async_refresh_zone_room_modes(self, data: dict[str, Any]) -> None:
        """Refresh room mode registers individually to avoid faulty batch values.

        Room mode registers are read one-by-one because Navigator 2.0 firmware
        has been observed to return corrupt UCHAR values when they are part of
        larger batch reads. Reads stay sequential because the API serializes
        Modbus I/O on one connection; creating many waiting tasks would add no
        wire-level concurrency and would delay cancellation after a failure.
        """
        # The API already reads quarantined registers individually. Avoid a
        # second direct read on every poll once a room-mode register has been
        # proven batch-unsafe and handed over to that API path.
        get_batch_unsafe = getattr(self._client, "get_batch_unsafe_registers", None)
        batch_unsafe = set(get_batch_unsafe()) if callable(get_batch_unsafe) else set()

        # Reuse the cached register subset (built once in setup_registers) and
        # only filter out registers discovered unsupported at runtime.
        room_mode_registers = [
            reg
            for reg in self._room_mode_registers
            if reg.name not in self._unsupported_registers and reg.name not in batch_unsafe
        ]
        if not room_mode_registers:
            return

        # Skip most polls once batch-unsafe quarantine is established for a
        # register set; still re-check periodically for newly added rooms.
        self._room_mode_validation_counter += 1
        if (
            self._room_mode_validation_counter > 1
            and (self._room_mode_validation_counter - 1) % self._room_mode_validation_interval != 0
        ):
            return

        for reg in room_mode_registers:
            try:
                result = await self._client.read_register(reg)
            except asyncio.CancelledError:
                raise
            except IdmModbusError as err:
                if _is_illegal_address_error(err):
                    self._unsupported_registers.add(reg.name)
                    data.pop(reg.name, None)
                    self._log_unsupported_registers([reg.name])
                    continue
                raise
            except (OSError, TimeoutError):
                raise
            except Exception as err:  # noqa: BLE001
                data.pop(reg.name, None)
                _LOGGER.warning(
                    "Individual validation of zone room mode register %s at address %d failed; "
                    "omitting its batch value from this update: %s",
                    reg.name,
                    reg.address,
                    err,
                )
                continue

            batch_value = data.get(reg.name)
            if batch_value != result:
                mark_batch_unsafe = getattr(self._client, "mark_batch_unsafe", None)
                if callable(mark_batch_unsafe):
                    mark_batch_unsafe(reg)
                _LOGGER.debug(
                    "Zone room mode register %s differed between batch (%r) and individual (%r) read; "
                    "quarantining it from future grouped reads",
                    reg.name,
                    batch_value,
                    result,
                )
            data[reg.name] = result

    async def _async_update_data(self) -> dict[str, Any]:
        # Jitter exists to spread scheduled polls of several entries across the
        # interval. Applying it to a refresh someone asked for — the 0.5 s
        # confirmation after a write, or a manual refresh — only delayed the
        # confirmed value by up to the full jitter window.
        if self._polling_jitter_percent and self.update_interval is not None and not self._refresh_is_on_demand:
            maximum_delay = self.update_interval.total_seconds() * self._polling_jitter_percent / 100
            await asyncio.sleep(random.uniform(0, maximum_delay))

        poll_started = time.monotonic()
        self._total_poll_count += 1
        try:
            data = await self._async_read_registers_resilient(self._registers)
            self._suppress_transient_counter_zeros(data)

            # Keep the API and coordinator skip-lists synchronized before the
            # room-mode validation, then perform that validation in the same
            # communication error boundary as the main batch read.
            self._merge_unsupported_registers()
            await self._async_refresh_zone_room_modes(data)
        except (IdmModbusError, OSError) as err:
            self._last_poll_duration = time.monotonic() - poll_started
            self._consecutive_poll_failures += 1
            self._total_poll_failures += 1
            self._evaluate_maintenance()
            issue_id = _repair_issue_for_error(err)
            if issue_id in _QUIET_OUTAGE_ISSUES:
                self._note_connection_failure()
                if self._quiet_outage_active():
                    # Short outage: keep serving the last snapshot (the web
                    # supplement keeps refreshing on its own schedule), stay
                    # out of the repairs page and keep the log free of error
                    # lines. Blips inside the window self-heal; anything
                    # longer escalates below once the window has passed.
                    if self._consecutive_poll_failures == 1:
                        _LOGGER.info(
                            "Modbus connection to %s lost; retrying quietly before raising a repair issue",
                            self._client.host,
                        )
                    else:
                        _LOGGER.debug(
                            "Modbus connection to %s still down (failed poll %s)",
                            self._client.host,
                            self._consecutive_poll_failures,
                        )
                    data = dict(self.data or {})
                    data.update(self._web_metadata_data())
                    return data
            was_escalated = self._outage_escalated
            if self._outage_started is not None:
                self._outage_escalated = True
            friendly_error = _friendly_communication_error(
                issue_id,
                self._client.host,
                getattr(self._client, "port", None),
                err,
            )
            # While the web supplement keeps delivering, the outage is a
            # degradation, not an emergency: a calmer repair issue says the
            # data keeps flowing and auto-clears on the first successful
            # poll. The log stays quiet after the first failure per outage —
            # one error line informs, one per scan interval panics.
            web_data_active = bool(self._web_pin and self._web_alive and self._last_web_success is not None)
            if web_data_active:
                issue_id = "modbus_degraded_web_active"
            for stale_issue_id in _CONNECTIVITY_REPAIR_ISSUES:
                if stale_issue_id != issue_id:
                    ir.async_delete_issue(self.hass, DOMAIN, self._scoped_issue_id(stale_issue_id))
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                self._scoped_issue_id(issue_id),
                config_entry_id=(self.config_entry.entry_id if self.config_entry is not None else None),
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key=issue_id,
                translation_placeholders={"host": self._client.host},
            )
            if self._consecutive_poll_failures == 1 or (self._outage_started is not None and not was_escalated):
                _LOGGER.error(
                    "%s; created repair issue %s",
                    friendly_error,
                    issue_id,
                )
            else:
                _LOGGER.debug(
                    "%s; repair issue %s stays until the connection recovers",
                    friendly_error,
                    issue_id,
                )
            raise UpdateFailed(friendly_error) from err

        if not data:
            self._last_poll_duration = time.monotonic() - poll_started
            self._consecutive_poll_failures += 1
            self._total_poll_failures += 1
            self._evaluate_maintenance()
            issue_id = "no_data_received"
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                self._scoped_issue_id(issue_id),
                config_entry_id=(self.config_entry.entry_id if self.config_entry is not None else None),
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key=issue_id,
                translation_placeholders={"host": self._client.host},
            )
            raise UpdateFailed(
                "The IDM connection succeeded, but the heat pump returned no usable register data. "
                "Check the slave ID (normally 1), Modbus proxy target and Navigator model settings"
            )

        for issue_id in _CONNECTIVITY_REPAIR_ISSUES:
            ir.async_delete_issue(self.hass, DOMAIN, self._scoped_issue_id(issue_id))

        # Apply aliases: when multiple register names share an address,
        # ensure all names appear in the data dict.
        if self._alias_map:
            if self._alias_primary_map is None:
                self._alias_primary_map = {reg.address: reg.name for reg in self._registers}
            for addr, names in self._alias_map.items():
                primary = self._alias_primary_map.get(addr)
                if primary and primary in data:
                    val = data[primary]
                    for alias in names:
                        if alias != primary and alias not in data:
                            data[alias] = val

        # Preserve independently refreshed web metadata when the base
        # coordinator replaces self.data with this new Modbus snapshot.
        data.update(self._web_metadata_data())

        data = self._apply_web_not_present_fallback(data, from_modbus_poll=True)

        new_unused_registers: set[str] = set()
        for reg_name, value in data.items():
            if self.is_register_unused(reg_name, value):
                new_unused_registers.add(reg_name)
        self._unused_registers = new_unused_registers
        self.manual_writes.observe(data)
        self._evaluate_unused_solar_suggestion()
        self._publish_plant_events(data)

        if self._operation_analysis is not None:
            try:
                self._operation_analysis.process_snapshot(data, self._unused_registers)
            except Exception:
                _LOGGER.warning(
                    "Could not update IDM operation analysis; normal polling continues",
                    exc_info=True,
                )

        self._process_plant_history(data)
        self._evaluate_maintenance(data)

        if self._energy_statistics is not None:
            try:
                self._energy_statistics.process_snapshot(data)
                supplement = self._web_supplement
                sensor = getattr(supplement, "sensor_values", {}).get("heat_quantity_heating_total")
                self._energy_statistics.observe_heat(
                    data, getattr(sensor, "native_value", None), self._last_web_success if self._web_alive else None
                )
            except Exception:
                _LOGGER.warning(
                    "Could not update IDM energy statistics; normal polling continues",
                    exc_info=True,
                )

        self._last_poll_duration = time.monotonic() - poll_started
        self._last_poll_success = datetime.now(UTC)
        self._evaluate_config_drift(data)
        self._log_connection_state_change()
        self._finish_connection_outage()
        self._consecutive_poll_failures = 0
        self._evaluate_poll_duration(self._last_poll_duration)
        return data

    def _evaluate_poll_duration(self, duration: float) -> None:
        """Raise or clear a repair issue when polling saturates its own interval.

        The heat pump controller tolerates only a limited request rate. When a
        poll regularly needs most of the configured scan interval, the next poll
        starts almost immediately after the previous one — which shows up as
        timeouts, especially when a second Modbus client (an energy manager, a
        second Home Assistant integration) shares the controller. The user fix
        is a longer scan interval or fewer enabled entities, so the repair
        issue carries a concrete suggested interval (from the recorded poll
        durations) and a fix flow that applies it, instead of silently
        absorbing the saturation.
        """
        if self.update_interval is None:
            return
        interval = self.update_interval.total_seconds()
        if interval <= 0:
            return

        self._poll_duration_history.append(duration)
        if duration >= interval * _SLOW_POLL_RATIO:
            self._slow_poll_streak += 1
            self._fast_poll_streak = 0
        else:
            self._fast_poll_streak += 1
            self._slow_poll_streak = 0

        if not self._scan_interval_issue_active and self._slow_poll_streak >= _SLOW_POLL_STREAK_TO_WARN:
            self._scan_interval_issue_active = True
            suggested = self.suggested_scan_interval_seconds()
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                self._scoped_issue_id(_SCAN_INTERVAL_TOO_LOW_ISSUE),
                config_entry_id=(self.config_entry.entry_id if self.config_entry is not None else None),
                is_fixable=True,
                severity=ir.IssueSeverity.WARNING,
                translation_key=_SCAN_INTERVAL_TOO_LOW_ISSUE,
                data={
                    "entry_id": (self.config_entry.entry_id if self.config_entry is not None else None),
                    "suggested_interval": suggested,
                },
            )
            _LOGGER.warning(
                "IDM polling of %s took %.1fs of its %gs scan interval for %d consecutive polls; "
                "the repair suggests a %ss scan interval (or disable unused entities)",
                self._client.host,
                duration,
                interval,
                self._slow_poll_streak,
                suggested or 0,
            )
        elif self._scan_interval_issue_active and self._fast_poll_streak >= _FAST_POLL_STREAK_TO_CLEAR:
            self._scan_interval_issue_active = False
            ir.async_delete_issue(self.hass, DOMAIN, self._scoped_issue_id(_SCAN_INTERVAL_TOO_LOW_ISSUE))

    def suggested_scan_interval_seconds(self) -> int | None:
        """Return a concrete scan interval suggestion, or ``None`` without data.

        Derivation, deliberately conservative and explainable: the p95 of the
        recent poll durations divided by the slow-poll ratio, so the observed
        p95 would land exactly at the warning threshold, then rounded up to the
        next 5 s step. The result always exceeds the currently configured
        interval (otherwise the issue would not be active) and stays inside the
        options-flow bounds.
        """
        if self.update_interval is None or not self._poll_duration_history:
            return None
        interval = self.update_interval.total_seconds()
        if interval <= 0:
            return None
        ordered = sorted(self._poll_duration_history)
        rank = max(1, math.ceil(0.95 * len(ordered)))
        p95 = ordered[rank - 1]
        required = p95 / _SLOW_POLL_RATIO
        stepped = math.ceil(required / SCAN_INTERVAL_SUGGESTION_STEP) * SCAN_INTERVAL_SUGGESTION_STEP
        suggested = max(stepped, interval + SCAN_INTERVAL_SUGGESTION_STEP)
        return int(min(suggested, SCAN_INTERVAL_MAX))

    def _quiet_outage_active(self) -> bool:
        """Return whether a connection outage is still inside its quiet window."""
        return (
            self._outage_started is not None
            and not self._outage_escalated
            and (time.monotonic() - self._outage_started) < self._quiet_outage_period
        )

    def _note_connection_failure(self) -> None:
        """Start the shared outage clock on the first connection-class failure."""
        if self._outage_started is None:
            self._outage_started = time.monotonic()
            self._outage_escalated = False

    def _connection_quiet_for_writes(self) -> bool:
        """Fold a connection-class write failure into the quiet outage window.

        A write often meets a dead connection before the next poll does, so it
        starts the same clock the read path uses and both stay quiet together.
        """
        self._note_connection_failure()
        return self._quiet_outage_active()

    def _finish_connection_outage(self) -> None:
        """Reset the outage clock and log one recovery line if one was running."""
        if self._outage_started is None:
            return
        duration = time.monotonic() - self._outage_started
        escalated = self._outage_escalated
        self._outage_started = None
        self._outage_escalated = False
        if escalated:
            _LOGGER.info("Modbus connection to %s recovered after %.0f s", self._client.host, duration)
        else:
            _LOGGER.info(
                "Modbus connection to %s recovered after %.0f s; the short outage raised no repair issue",
                self._client.host,
                duration,
            )
        if self._release_registers_failed_during_outage():
            # The snapshot of the poll that ended the outage was read without
            # the released registers; ask for one that has them right away
            # instead of leaving their entities unavailable for a scan interval.
            self._delayed_refresh_task = self._create_confirmation_task()

    def _release_registers_failed_during_outage(self) -> bool:
        """Let the library read registers again that it gave up on during the outage.

        idm-heatpump-api stops reading a register for the rest of the session
        after three device-error answers (``permanently failed``). A controller
        that is restarting collects those for every register of a poll group
        while the connection is unstable; from then on each poll returns a
        snapshot without them and their entities are unavailable until the
        integration is reloaded (Xerolux/modbridge#278). Registers the
        controller does not implement stay skipped: the coordinator keeps them
        in its own list, which the library's reset does not touch.

        Returns whether any register was released.
        """
        failed = set(self._client.get_diagnostics().permanently_failed_registers) - self._unsupported_registers
        if not failed:
            return False
        self._client.reset_failed_registers()
        _LOGGER.info(
            "Reading %d IDM register(s) again that the library had given up on while the connection was down: %s",
            len(failed),
            ", ".join(sorted(failed)),
        )
        return True

    def _log_connection_state_change(self) -> None:
        """Log the effective transport combination whenever it changes.

        One INFO line per transition (plus one initial line) instead of one
        per failure: support cases ask "since when does the web path not
        answer", and the log should answer that without spamming it.
        """
        state = connection_state_label(self.update_interval is not None, self._web_alive is True)
        if state == self._last_connection_state:
            return
        if self._last_connection_state is None:
            _LOGGER.info("IDM connection state: %s", state)
        else:
            _LOGGER.info(
                "IDM connection state changed: %s -> %s",
                self._last_connection_state,
                state,
            )
        self._last_connection_state = state

    async def async_refresh_web_supplement(self) -> None:
        """Refresh optional local web data without affecting Modbus updates."""
        if not self._web_pin or self._web_auth_blocked:
            return

        try:
            await self._refresh_web_supplement_inner()
        finally:
            self._log_connection_state_change()

    async def _refresh_web_supplement_inner(self) -> None:
        """Read the web supplement and track its liveness."""
        try:
            web_supplement = await async_read_web_supplement(
                self._web_host,
                self._web_pin,
                model_hint=getattr(self._model_info, "model_name", None) or self._model_name,
                preferred_variant=self._web_variant,
                client_pool=self._web_client_pool,
                allow_variant_fallback=self._web_variant is None,
                hass=self.hass,
            )
        except IdmWebAuthenticationFailed as err:
            self._web_auth_blocked = True
            error = f"{err.__class__.__name__}: {err}"
            if error != self._last_web_error:
                _LOGGER.warning(
                    "IDM Navigator web authentication failed for %s. Re-enter the local web PIN in reconfigure",
                    self._web_host,
                )
            self._last_web_error = error
            self._web_alive = False
            self._evaluate_maintenance()
            for issue_id in _WEB_REPAIR_ISSUES:
                if issue_id != _WEB_AUTH_FAILED_ISSUE:
                    ir.async_delete_issue(self.hass, DOMAIN, self._scoped_issue_id(issue_id))
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                self._scoped_issue_id(_WEB_AUTH_FAILED_ISSUE),
                config_entry_id=(self.config_entry.entry_id if self.config_entry is not None else None),
                is_fixable=True,
                severity=ir.IssueSeverity.WARNING,
                translation_key=_WEB_AUTH_FAILED_ISSUE,
                data={"entry_id": self.config_entry.entry_id} if self.config_entry is not None else None,
                translation_placeholders={"host": self._web_host},
            )
            return
        except Exception as err:
            error = f"{err.__class__.__name__}: {err}"
            issue_id = classify_web_error(err)
            friendly_error = friendly_web_error(issue_id, self._web_host)
            if error != self._last_web_error:
                _LOGGER.warning(
                    "%s; Modbus polling continues",
                    friendly_error,
                )
                _LOGGER.debug("Technical Navigator web error", exc_info=True)
            self._last_web_error = error
            self._web_alive = False
            self._evaluate_maintenance()
            for stale_issue_id in _WEB_REPAIR_ISSUES:
                if stale_issue_id != issue_id:
                    ir.async_delete_issue(self.hass, DOMAIN, self._scoped_issue_id(stale_issue_id))
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                self._scoped_issue_id(issue_id),
                config_entry_id=(self.config_entry.entry_id if self.config_entry is not None else None),
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key=issue_id,
                translation_placeholders={"host": self._web_host},
            )
            return

        if web_supplement is None:
            self._last_web_error = "No web supplement data returned"
            self._web_alive = False
            self._evaluate_maintenance()
            return

        self._last_web_error = None
        self._web_alive = True
        self._last_web_success = datetime.now(UTC)
        for issue_id in _WEB_REPAIR_ISSUES:
            ir.async_delete_issue(self.hass, DOMAIN, self._scoped_issue_id(issue_id))
        previous_model_name = self._model_name
        previous_firmware_version = self._firmware_version
        previous_myidm_id = self.myidm_id
        web_supplement = guard_heat_quantity_rollover(web_supplement, self._web_supplement)
        web_supplement = self._suppress_transient_web_counter_zeros(web_supplement)
        self._web_supplement = web_supplement
        from .differential_circuits import web_detected_differential_circuits

        self.set_web_differential_circuits(
            web_detected_differential_circuits(getattr(web_supplement, "system_overview", None))
        )
        # Cache which web variant succeeded so the next poll skips the other
        # (WebSocket vs. HTTP have completely different login mechanisms).
        if web_variant := _web_variant_from_supplement(web_supplement):
            self._web_variant = web_variant
        self._warn_once_on_web_variant_conflict()
        web_model_name = web_supplement.model_name
        modbus_family = navigator_family(getattr(self._model_info, "model_name", None) or self._model_name)
        web_model_family = navigator_family(web_model_name)
        model_conflicts = (
            modbus_family is not None and web_model_family is not None and modbus_family != web_model_family
        )
        model_info_changed = False
        override_active = False
        if self.config_entry is not None:
            from .model_resolution import resolved_model_override

            override_active = bool(
                resolved_model_override(self.config_entry.options) or resolved_model_override(self.config_entry.data)
            )

        if web_model_name and not model_conflicts:
            self._model_name = web_model_name
            # Keep model_info consistent so future conflict checks and
            # diagnostics reflect the retroactively detected model.
            if (
                self._model_info is not None
                and web_model_family is not None
                and navigator_family(self._model_info.model_name) is None
            ):
                # Prefer a replaced model_info object over mutating a library
                # dataclass field in place (may be shared / frozen in future).
                try:
                    from dataclasses import replace

                    self._model_info = replace(self._model_info, model_name=web_model_name)
                except (TypeError, ValueError):
                    self._model_info.model_name = web_model_name
                model_info_changed = True
        elif web_model_name:
            # Web and Modbus disagree. Web evidence is definitive when the
            # firmware string carries a NAV10 prefix: the nav10 web variant
            # can only connect to a Navigator 10 controller. An explicit user
            # override in options or data must not be reversed (#M8).
            if not override_active and _firmware_indicates_nav10(web_supplement.software_version):
                _LOGGER.info(
                    "Correcting Modbus-detected model %s to %s based on web firmware string %s",
                    getattr(self._model_info, "model_name", None) or self._model_name,
                    web_model_name,
                    web_supplement.software_version,
                )
                self._model_name = web_model_name
                if self._model_info is not None:
                    try:
                        from dataclasses import replace

                        self._model_info = replace(self._model_info, model_name=web_model_name)
                    except (TypeError, ValueError):
                        self._model_info.model_name = web_model_name
                    model_info_changed = True
                if web_supplement.software_version:
                    self._firmware_version = web_supplement.software_version
                model_conflicts = False
            else:
                # The conflict is permanent on plants whose probe misreports
                # the family (e.g. a Navigator 2.0 Pro reporting as Navigator
                # 10): warn once per conflicting pair instead of on every web
                # poll (#381). A changed pair is a new situation and warns
                # again.
                modbus_model_name = getattr(self._model_info, "model_name", None) or self._model_name
                if self._web_model_conflict_logged != (web_model_name, modbus_model_name):
                    self._web_model_conflict_logged = (web_model_name, modbus_model_name)
                    _LOGGER.warning(
                        "Ignoring conflicting IDM web Navigator model %s because Modbus detected %s",
                        web_model_name,
                        modbus_model_name,
                    )
        if model_info_changed and self._model_info is not None:
            self._client.set_model_info(self._model_info)
        if web_supplement.software_version and not model_conflicts:
            self._firmware_version = web_supplement.software_version

        # Model metadata changed; invalidate cached device info so the next
        # entity state update publishes the new model/firmware/serial number.
        self._invalidate_device_info_cache()
        if (
            self._model_name != previous_model_name
            or self._firmware_version != previous_firmware_version
            or self.myidm_id != previous_myidm_id
        ):
            # Push the correction directly into the Device Registry too: it was
            # only populated once at entity-setup time, and this change alone
            # does not trigger a reload (see the docstring on
            # _sync_main_device_registry).
            self._sync_main_device_registry()

        # Persist retroactively detected model/firmware so it survives reloads.
        # Detection keys alone must not trigger a config-entry reload (see
        # async_reload_entry fingerprinting in __init__.py).
        self._persist_web_detection(web_supplement, model_conflicts)

        # Re-read live coordinator data after the await above. A concurrent
        # Modbus poll may have replaced self.data while the web call was in
        # flight; merging into a stale snapshot would drop those register values.
        if self.update_interval is not None:
            live_data = cast(dict[str, Any] | None, getattr(self, "data", None))
            if live_data is not None:
                merged = self._apply_web_not_present_fallback({**live_data, **self._web_metadata_data()})
                self._unused_registers = {
                    reg_name for reg_name, value in merged.items() if self.is_register_unused(reg_name, value)
                }
                # The Modbus poll already published the edges between the
                # previous and the current snapshot, and ``merged`` carries
                # the same Modbus values - so this cannot fire a Modbus edge
                # twice. A compressor state that only the web interface
                # bridges into the snapshot (the not-present fallback above)
                # is published here.
                self._publish_plant_events(merged)
                self.data = merged
                # This merge can carry optimistic control values from self.data.
                # Only a fresh Modbus poll is evidence for its setpoint guard.
        else:
            # Web-only operation: the web snapshot is the sole data source, so
            # the register bridge replaces (not merges into) the snapshot -
            # values that disappeared from the web must disappear here too.
            bridged = self._web_register_bridge_data()
            new_data = {**self._web_metadata_data(), **bridged}
            self._unused_registers = {
                reg_name for reg_name, value in new_data.items() if self.is_register_unused(reg_name, value)
            }
            self._publish_plant_events(new_data)
            self._process_plant_history(new_data)
            self.data = new_data
            self._evaluate_config_drift(new_data)
        # Web refreshes are independent even in mixed mode. The helper uses
        # only confirmed, source-specific counter observations.
        self._evaluate_maintenance()
        self.async_update_listeners()

    def _persist_web_detection(self, supplement: IdmWebSupplement, model_conflicts: bool) -> None:
        """Persist web-detected model/firmware so retroactive detection survives reloads.

        When the optional web supplement detects a definitive Navigator version
        that does not conflict with Modbus detection, we store it in the config
        entry data. This ensures a later HA reload can reuse the detection even
        when Modbus probing or web access is temporarily unavailable at setup.
        """
        if model_conflicts:
            return
        entry = self.config_entry
        if entry is None:
            return
        data = getattr(entry, "data", None)
        if not isinstance(data, dict):
            return

        updates: dict[str, Any] = {}
        web_nav = supplement.navigator_version
        if web_nav and data.get(CONF_DETECTED_NAVIGATOR_VERSION) != web_nav:
            updates[CONF_DETECTED_NAVIGATOR_VERSION] = web_nav
        web_sw = supplement.software_version
        if web_sw and data.get(CONF_DETECTED_SOFTWARE_VERSION) != web_sw:
            updates[CONF_DETECTED_SOFTWARE_VERSION] = web_sw
        web_variant = _web_variant_from_supplement(supplement)
        if web_variant and data.get(CONF_DETECTED_WEB_VARIANT) != web_variant:
            updates[CONF_DETECTED_WEB_VARIANT] = web_variant

        if not updates:
            return

        try:
            self.hass.config_entries.async_update_entry(
                entry,
                data={**data, **updates},
            )
        except Exception:
            _LOGGER.debug("Failed to persist retroactive IDM web detection", exc_info=True)
        else:
            _LOGGER.info(
                "Persisted retroactive IDM Navigator detection from web supplement: %s",
                ", ".join(sorted(updates)),
            )

    async def _delayed_refresh(self, delay: float = 0.5) -> None:
        try:
            await asyncio.sleep(delay)
            current = asyncio.current_task()
            if current is not None:
                self._refreshing_confirmation_tasks.add(current)
            self._confirmation_refresh_running = True
            self._refresh_is_on_demand = True
            try:
                await self.async_request_refresh()
            finally:
                if current is not None:
                    self._refreshing_confirmation_tasks.discard(current)
                still_running = bool(self._refreshing_confirmation_tasks)
                self._refresh_is_on_demand = still_running
                self._confirmation_refresh_running = still_running
        except asyncio.CancelledError:
            pass

    def _record_write_error(
        self,
        reg: RegisterDef,
        value: Any,
        err: Exception,
        *,
        reached_device: bool,
        quiet: bool = False,
    ) -> None:
        """Log and remember why a write failed, at a level bug reports capture.

        The technical reason used to exist only behind ``logger: debug``, which
        is exactly what a bug report filed against a default installation does
        not contain (#237). It is now logged at warning level and kept for the
        diagnostics download.
        """
        detail = write_error_detail(err)
        translation_key = classify_write_error(err)
        self._last_write_error = {
            "register": reg.name,
            "address": reg.address,
            "value": value,
            "reached_device": reached_device,
            "translation_key": translation_key,
            "detail": detail,
        }
        if translation_key == "write_eeprom_blocked":
            # Deliberate pacing that protects the controller's limited EEPROM
            # write cycles, not a fault. A caller that re-applies a value on
            # every poll (the DHW boost) hits it routinely, and reporting each
            # one as a warning buried the failures that do need attention.
            _LOGGER.debug(
                "The write of %s to %s (address %s) is waiting for the EEPROM write interval: %s",
                value,
                reg.name,
                reg.address,
                detail,
            )
        elif not reached_device:
            _LOGGER.warning(
                "The write of %s to %s (address %s) was blocked before it was sent: %s",
                value,
                reg.name,
                reg.address,
                detail,
            )
        elif translation_key == "write_connection_failed":
            # The request never got an answer, so this is not a refusal.
            if quiet:
                # Part of a connection outage inside its quiet window: the
                # read path already announced the outage once (or is staying
                # quiet itself), and one warning per failed write only
                # produced panic reports for blips that self-healed.
                _LOGGER.debug(
                    "The write of %s to %s (address %s) was not delivered during the Modbus outage: %s",
                    value,
                    reg.name,
                    reg.address,
                    detail,
                )
            else:
                _LOGGER.warning(
                    "The write of %s to %s (address %s) could not be delivered to the IDM controller: %s",
                    value,
                    reg.name,
                    reg.address,
                    detail,
                )
        else:
            _LOGGER.warning(
                "The IDM controller refused the write of %s to %s (address %s): %s",
                value,
                reg.name,
                reg.address,
                detail,
            )
        _LOGGER.debug("Technical IDM write error for %s", reg.name, exc_info=err)

    @property
    def last_write_error(self) -> dict[str, Any] | None:
        """Return the most recent write failure, or None after a successful write."""
        return self._last_write_error

    def simulate_write(
        self,
        reg: RegisterDef,
        value: Any,
        *,
        dry_run: bool = True,
        allow_custom_register: bool = False,
        allow_sentinel: bool = False,
    ) -> Any:
        """Validate a write through the API's write-safety hooks.

        ``allow_sentinel`` lets the register's own declared sentinel pass the
        range check; the API keeps every other validation (API 2.24.0, #819).
        """
        if allow_sentinel:
            return self._client.simulate_write(
                reg,
                value,
                dry_run=dry_run,
                allow_custom_register=allow_custom_register,
                allow_sentinel=True,
            )
        if allow_custom_register:
            return self._client.simulate_write(
                reg,
                value,
                dry_run=dry_run,
                allow_custom_register=True,
            )
        return self._client.simulate_write(reg, value, dry_run=dry_run)

    def client_diagnostics(self) -> Mapping[str, Any]:
        """Return the redaction-safe diagnostics the API and transport expose."""
        result: dict[str, Any] = asdict(self._client.get_diagnostics())
        # The API intentionally retains its last exception across successful
        # requests. Export only structured historical facts, never its message.
        # A device exception (e.g. illegal address) is not a network outage.
        context = self._client.get_last_error_context()
        result["last_error_context"] = None
        if isinstance(context, ModbusErrorContext):
            result["last_error"] = context.error_type
            result["last_error_context"] = {
                "error_type": context.error_type,
                "operation": context.operation,
                "address": context.address,
                "count": context.count,
                "register_type": context.register_type,
                "attempt": context.attempt,
            }
        result["last_error_scope"] = "historical"
        # This is instantaneous transport state, not the result of a wire
        # request. Shared/lazy sockets can be closed between successful polls.
        result["modbus_connected_scope"] = "socket_snapshot"

        # transport_diagnostics belongs to IdmModbusConnectionClient, not to the
        # API's base client, and a web-only entry holds a plain client.
        transport_getter = getattr(self._client, "transport_diagnostics", None)
        if callable(transport_getter):
            transport = transport_getter()
            if isinstance(transport, Mapping):
                result["transport"] = dict(transport)
                result["transport"]["connected_scope"] = "socket_snapshot"
        return result

    def _web_write_client(self) -> Any:
        """Return the pooled Navigator 10 web client for a web-only write.

        The pool holds the client of the last successful web read; using it
        keeps the write on the already authorized WebSocket session instead
        of opening (and PIN-logging-in) a second connection.
        """
        pooled = self._web_client_pool.get() if self._web_client_pool is not None else None
        if pooled is None:
            from homeassistant.exceptions import HomeAssistantError

            raise HomeAssistantError(
                "The Navigator web interface has no active session yet; wait for the first successful web poll"
            )
        client, _variant = pooled
        return client

    def _web_history_client(self) -> Any:
        """Return the pooled web client when it speaks the Navigator 10 protocol.

        The logged-history and statistic-history reads exist on the Navigator
        10 WebSocket only. Like :meth:`_web_write_client` this reuses the
        session of the last successful web poll instead of opening a second
        connection; a Navigator 2.0 pool or no session at all is an error.
        """
        pooled = self._web_client_pool.get() if self._web_client_pool is not None else None
        if pooled is None:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="web_history_no_session",
            )
        client, variant = pooled
        if variant != "nav10":
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="web_history_not_navigator10",
            )
        return client

    async def async_web_graph(self, seconds: int, graph_id: int) -> Any:
        """Read the logged history of one graph (``graph/detail``), read-only.

        The window ends at the controller's now and is ``seconds`` long; the
        controller caps it at 1,000,000 seconds and decimates it to roughly
        100-120 points per channel, an excerpt of the 16-second raw log.
        """
        return await self._web_history_client().read_graph(graph_id=graph_id, from_secs=seconds)

    async def async_web_statistic_series(self, statistic_type: int, period_type: int) -> Any:
        """Read one statistic history series (``statistic/detail``), read-only."""
        return await self._web_history_client().read_statistic_series(statistic_type, period_type)

    async def async_web_settings_tree(self) -> IdmWebSettingsTree:
        """Read the Navigator 10 settings tree once; the client caches a complete walk.

        Read-only: a ``setting/overview`` walk, paced by the client and
        answered from its cache on every later call of the same session.
        """
        client = self._web_history_client()
        async with asyncio.timeout(WEB_READ_TIMEOUT):
            return cast("IdmWebSettingsTree", await client.read_settings_tree())

    async def async_web_setting_parameter(self, setting_id: str) -> IdmWebSettingParameter:
        """Read one setting parameter definition and its current value (read-only)."""
        client = self._web_history_client()
        async with asyncio.timeout(WEB_READ_TIMEOUT):
            return cast("IdmWebSettingParameter", await client.read_setting_parameter(setting_id))

    async def async_web_set_system_mode(self, mode: int) -> None:
        """Set the operating mode through the local web interface.

        Web-only path of the WebSocket-first roadmap (Phase 4): the values
        follow the Modbus ``system_mode`` numbering and the API client
        validates them before sending; a controller rejection raises. Like
        the official web UI, the mode is read back after writing rather than
        assumed.
        """
        self._refuse_write(False)
        client = self._web_write_client()
        await client.set_system_mode(mode)
        await self.async_refresh_web_supplement()

    async def async_web_set_dhw_setpoint(self, value: float) -> None:
        """Set the hot-water setpoint through the local web interface.

        The API validates the value against the device's own declared range
        before sending; a rejection raises instead of silently failing.
        """
        self._refuse_write(False)
        client = self._web_write_client()
        await client.save_dhw_setpoint(value)
        await self.async_refresh_web_supplement()

    async def async_web_set_heatingcircuit_parameter(
        self,
        parameter_id: str,
        value: float,
        *,
        min_value: float | None = None,
        max_value: float | None = None,
    ) -> None:
        """Write one heating-circuit value through the local web interface.

        The bounds are the device-declared range of the parameter as read
        from the circuit detail; the API validates against them before
        sending and a rejection raises.
        """
        self._refuse_write(False)
        client = self._web_write_client()
        await client.save_heatingcircuit_parameter(parameter_id, value, min_value=min_value, max_value=max_value)
        await self.async_refresh_web_supplement()

    async def async_web_acknowledge_notifications(self) -> None:
        """Acknowledge every Navigator message through the web interface."""
        self._refuse_write(False)
        client = self._web_write_client()
        await client.acknowledge_all_notifications()
        await self.async_refresh_web_supplement()

    def _web_write_register_by_name(self, name: str, value: Any) -> bool:
        """Map a register-named write onto the local web write path.

        Returns True when the name has a web mapping (web-only operation);
        the caller must not fall through to Modbus then. The mapping covers
        the everyday controls the web interface validated on the confirmed
        firmware: system mode, hot-water setpoint, acknowledge, per-circuit
        mode and normal room setpoint. Everything else stays Modbus-only and
        reports unhandled here.
        """
        supplement = self._web_supplement
        if supplement is None:
            return False
        circuits = {str(getattr(c, "hc_id", "")).upper(): c for c in supplement.heating_circuits or ()}
        if name == "system_mode" and isinstance(value, int) and not isinstance(value, bool):
            self._pending_web_writes.append(("system_mode", int(value)))
            return True
        if name == "dhw_setpoint" and isinstance(value, (int, float)) and not isinstance(value, bool):
            self._pending_web_writes.append(("dhw_setpoint", float(value)))
            return True
        if name == "error_acknowledge":
            self._pending_web_writes.append(("error_acknowledge", None))
            return True
        if name.startswith("hc_") and name.endswith("_mode") and len(name) == len("hc_a_mode"):
            circuit = circuits.get(name[3].upper())
            parameter = getattr(circuit, "mode_parameter_id", None) if circuit is not None else None
            if parameter and isinstance(value, int) and not isinstance(value, bool):
                self._pending_web_writes.append(("hc_mode", (parameter, int(value))))
                return True
            return False
        if name.startswith("hc_") and name.endswith("_room_setpoint_heat_normal"):
            circuit = circuits.get(name[3].upper())
            setpoint = getattr(circuit, "setpoint_normal", None) if circuit is not None else None
            parameter = getattr(setpoint, "parameter_id", None) if setpoint is not None else None
            if parameter and isinstance(value, (int, float)) and not isinstance(value, bool):
                self._pending_web_writes.append(
                    (
                        "hc_setpoint",
                        (
                            parameter,
                            float(value),
                            getattr(setpoint, "min_value", None),
                            getattr(setpoint, "max_value", None),
                        ),
                    )
                )
                return True
            return False
        return False

    async def _async_flush_web_writes(self) -> None:
        """Execute the register-named writes queued by the web mapping."""
        pending, self._pending_web_writes = self._pending_web_writes, []
        if not pending:
            return
        client = self._web_write_client()
        for kind, payload in pending:
            if kind == "system_mode":
                await client.set_system_mode(payload)
            elif kind == "dhw_setpoint":
                await client.save_dhw_setpoint(payload)
            elif kind == "error_acknowledge":
                await client.acknowledge_all_notifications()
            elif kind == "hc_mode":
                parameter, mode = payload
                await client.save_heatingcircuit_parameter(parameter, float(mode))
            elif kind == "hc_setpoint":
                parameter, value, minimum, maximum = payload
                await client.save_heatingcircuit_parameter(parameter, value, min_value=minimum, max_value=maximum)
        await self.async_refresh_web_supplement()

    async def async_write_register(
        self,
        reg: RegisterDef,
        value: Any,
        *,
        allow_custom_register: bool = False,
        confirm: bool = True,
        allow_sentinel: bool = False,
        restoring: bool = False,
    ) -> Any:
        async with self.manual_writes.lock:
            return await self._async_write_checked(
                reg,
                value,
                allow_custom_register=allow_custom_register,
                confirm=confirm,
                allow_sentinel=allow_sentinel,
                restoring=restoring,
            )

    async def async_write_measurements(self, writes: list[tuple[RegisterDef, float]]) -> None:
        """Reject a locally blocked GLT batch before any of its samples reach the wire."""
        async with self.manual_writes.lock:
            self._refuse_write(False)
            for reg, value in writes:
                self._check_cooldown(reg)
                self.simulate_write(reg, value)
            for reg, value in writes:
                await self._async_write_checked(reg, value)

    async def _async_write_checked(
        self,
        reg: RegisterDef,
        value: Any,
        *,
        allow_custom_register: bool = False,
        confirm: bool = True,
        allow_sentinel: bool = False,
        restoring: bool = False,
    ) -> Any:
        """Keep grid status and both words of the bridge limit out of user writes."""
        self._refuse_write(restoring)

        datatype = getattr(reg, "datatype", None)
        width = max(
            getattr(reg, "size", 1), 2 if getattr(datatype, "name", datatype) in ("FLOAT", "INT32", "UINT32") else 1
        )
        protected = {4108, 4109}
        if allow_custom_register:
            protected.update({90, 1098})
            for name in ("smart_grid_status", "evu_lock"):
                signal = self.get_register(name)
                if signal:
                    protected.add(signal.address)
        if protected.intersection(range(reg.address, reg.address + width)) or reg.name in (
            "smart_grid_status",
            "evu_lock",
            "power_limit_hp",
        ):
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="write_reserved_registers",
            )
        return await self.async_write_locked(
            reg,
            value,
            allow_custom_register=allow_custom_register,
            confirm=confirm,
            allow_sentinel=allow_sentinel,
            restoring=restoring,
        )

    def _check_cooldown(self, reg: RegisterDef) -> None:
        now = time.monotonic()
        last = self._write_timestamps.get(reg.address)
        effective_cooldown = self._write_cooldown_seconds
        if is_external_power_measurement(reg.name) and effective_cooldown > 2.0:
            # GLT RAM inputs are cleared by the controller watchdog if not
            # refreshed cyclically. Cap the write cooldown to 2.0 s so cyclic
            # refresh (3.0 s cadence) is never throttled by a user-configured
            # 5-600 s general cooldown (#493).
            effective_cooldown = 2.0
        if effective_cooldown > 0 and last is not None and (elapsed := now - last) < effective_cooldown:
            remaining = effective_cooldown - elapsed
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="write_cooldown_active",
                translation_placeholders={
                    "register": reg.name,
                    "remaining": f"{remaining:.1f}",
                    "cooldown": f"{effective_cooldown:g}",
                },
            )

    async def async_write_locked(
        self,
        reg: RegisterDef,
        value: Any,
        *,
        allow_custom_register: bool = False,
        confirm: bool = True,
        allow_sentinel: bool = False,
        restoring: bool = False,
    ) -> Any:
        """Write one register after the API's local write safety has passed.

        ``allow_sentinel`` admits exactly the register's own declared sentinel,
        which lies outside its valid range: the "no value" state a forwarding
        hands back to the controller (#819). It relaxes nothing else, and an
        ordinary value write must never pass it. ``restoring`` marks a write
        that ends a change this integration started earlier (a hot-water boost
        or a leased bridge limit); it alone may pass the write protection.
        """
        self._refuse_write(restoring)
        self._check_cooldown(reg)
        if self.update_interval is None and self._web_write_register_by_name(reg.name, value):
            # Web-only operation: the write goes through the local web
            # interface exactly like the official UI (validated, confirmed
            # by a success note, state read back afterwards).
            await self._async_flush_web_writes()
            self._write_timestamps[reg.address] = time.monotonic()
            return value
        # Local write safety runs first and separately from the network write:
        # a value the library refuses never reaches the controller, so reporting
        # it as "the heat pump rejected the write" sent users hunting for a
        # device fault that does not exist (#237).
        try:
            safety_result = self.simulate_write(
                reg,
                value,
                allow_custom_register=allow_custom_register,
                allow_sentinel=allow_sentinel,
            )
        except Exception as err:
            self._record_write_error(reg, value, err, reached_device=False)
            raise
        try:
            if allow_sentinel:
                await self._client.write_register(
                    reg,
                    value,
                    allow_custom_register=allow_custom_register,
                    allow_sentinel=True,
                )
            elif allow_custom_register:
                await self._client.write_register(reg, value, allow_custom_register=True)
            else:
                await self._client.write_register(reg, value)
        except Exception as err:
            quiet = classify_write_error(err) == "write_connection_failed" and self._connection_quiet_for_writes()
            self._record_write_error(reg, value, err, reached_device=True, quiet=quiet)
            if not quiet:
                ir.async_create_issue(
                    self.hass,
                    DOMAIN,
                    self._scoped_issue_id("write_rejected"),
                    config_entry_id=(self.config_entry.entry_id if self.config_entry is not None else None),
                    is_fixable=False,
                    severity=ir.IssueSeverity.WARNING,
                    translation_key=(
                        "write_connection_failed"
                        if classify_write_error(err) == "write_connection_failed"
                        else "write_rejected"
                    ),
                    translation_placeholders={
                        "register": reg.name,
                        "address": str(reg.address),
                        "detail": write_error_detail(err),
                    },
                )
            raise
        # A delivered write proves the connection is back even before the next
        # poll confirms it, so it closes the outage clock (and its recovery
        # line) right here.
        self._finish_connection_outage()
        self.manual_writes.discard(reg.address)
        self._last_write_error = None
        self._clear_confirmed_write_issue(reg)
        self._write_timestamps[reg.address] = time.monotonic()
        self.last_written[reg.address] = AcceptedWrite(value, (self.data or {}).get(reg.name))
        if self._config_guard_data is not None and reg.address in self._config_guard_addresses:
            # A delivered command is not yet a controller reading. Do not
            # replace the reference or report a match until the next poll.
            self._config_guard_data = None
            self._config_drift = None
        # Optimistic update so entities reflect the new value immediately.
        # Replace the snapshot dict (do not mutate in place) so concurrent web
        # merges that re-read self.data cannot race mid-mutation.
        if self.data is not None:
            updated = dict(self.data)
            alias_names = self._alias_map.get(reg.address)
            if alias_names:
                for name in alias_names:
                    updated[name] = value
            else:
                updated[reg.name] = value
            self.data = updated
        self.async_update_listeners()
        if confirm and not is_external_power_measurement(reg.name):
            old_task = self._delayed_refresh_task
            old_refreshing = old_task in self._refreshing_confirmation_tasks or (
                self._confirmation_refresh_running and not self._refreshing_confirmation_tasks
            )
            if old_task is not None and not old_task.done() and not old_refreshing:
                # Cancel only the sleep phase: a cancellation landing inside
                # the refresh makes the coordinator record a silent failed
                # update and every entity flaps unavailable (#537).
                old_task.cancel()
            self._delayed_refresh_task = self._create_confirmation_task()
        return safety_result

    def _clear_confirmed_write_issue(self, reg: RegisterDef) -> None:
        """Clear a persisted warning only after its own register writes successfully."""
        issue_id = self._scoped_issue_id("write_rejected")
        issue = ir.async_get(self.hass).async_get_issue(DOMAIN, issue_id)
        if (
            issue is not None
            and issue.translation_placeholders is not None
            and issue.translation_placeholders.get("address") == str(reg.address)
        ):
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)

    def _create_confirmation_task(self) -> asyncio.Task[None]:
        """Start the short confirmation refresh as a task the entry owns.

        A bare ``asyncio.create_task`` is invisible to Home Assistant, so the
        entry could finish unloading while this refresh was still pending.
        ``async_create_background_task`` is looked up on the entry class so a
        ``MagicMock`` entry in the tests falls through to a real task instead of
        swallowing the coroutine.
        """
        coro = self._delayed_refresh()
        entry = self.config_entry
        if entry is not None:
            create_bg = getattr(type(entry), "async_create_background_task", None)
            if callable(create_bg):
                return cast(
                    "asyncio.Task[None]",
                    create_bg(entry, self.hass, coro, f"{DOMAIN}_write_confirmation_{entry.entry_id}"),
                )
        return asyncio.create_task(coro)

    def _warn_once_on_web_variant_conflict(self) -> None:
        """Log once when the connected web client contradicts the detected model.

        The controller answers only one of the two web protocols, so this is the
        clearest evidence available that model detection picked the wrong
        generation. It was previously visible nowhere - not in the log, and not
        in diagnostics, which summarized it as "conflict: false" (#192).
        """
        if self._web_variant_conflict_logged:
            return
        summary = self.model_conflict_summary
        if not summary.get("web_variant_conflict"):
            return
        self._web_variant_conflict_logged = True
        _LOGGER.warning(
            "IDM model detection selected %s, but the controller answered the %s web client "
            "(expected %s). The register map may not match this controller. "
            "Please report this with diagnostics; a manual model override is available in the options",
            self._model_name,
            summary.get("web_variant"),
            summary.get("expected_web_variant"),
        )

    def _invalidate_device_info_cache(self) -> None:
        """Clear cached DeviceInfo so the next access reflects fresh metadata."""
        self._device_info_cache = None

    def device_info(self) -> DeviceInfo:
        """Return the main device's info, cached on the metadata it derives from.

        Home Assistant asks every entity for this on every state update, so it
        is cached; the key covers everything that can change without a reload,
        including a config-entry rename.
        """
        entry = self.config_entry
        assert entry is not None
        cache_key = (self.model_name, self.firmware_version, self.myidm_id, entry.title)
        cache = self._device_info_cache
        if cache is not None and cache[0] == cache_key:
            return cast("DeviceInfo", cache[1])
        # Set every field at construction: assigning DeviceInfo["…"] afterwards
        # is deprecated since Home Assistant 2026.12.
        device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer=MANUFACTURER,
            model=self.model_name,
            **cast("DeviceInfo", {"sw_version": self.firmware_version} if self.firmware_version else {}),
            **cast("DeviceInfo", {"serial_number": self.myidm_id} if self.myidm_id else {}),
        )
        self._device_info_cache = (cache_key, device_info)
        return device_info

    def _sync_main_device_registry(self) -> None:
        """Push a corrected model/firmware/serial to the already-registered main device.

        Home Assistant copies an entity's ``device_info`` into the Device
        Registry once, when platforms are set up. A later retroactive model
        correction (e.g. from the web supplement) only updates this
        coordinator's in-memory state — ``CONF_DETECTED_NAVIGATOR_VERSION`` is
        deliberately excluded from the reload fingerprint (see
        ``_entry_reload_fingerprint`` in ``__init__.py``) so persisting it does
        not tear down active Modbus/web connections, but that also means no
        reload re-runs entity setup to refresh the registry. Without this, the
        Home Assistant device page keeps showing the original, possibly wrong,
        model indefinitely while diagnostics (which reads live coordinator
        state) already shows the corrected one (#192).
        """
        entry = self.config_entry
        if entry is None:
            return
        device_id = self._hierarchy_device_ids.get((DOMAIN, entry.entry_id))
        if device_id is None:
            return
        registry = dr.async_get(self.hass)
        updates: dict[str, Any] = {"model": self.model_name}
        if self.firmware_version:
            updates["sw_version"] = self.firmware_version
        if self.myidm_id:
            updates["serial_number"] = self.myidm_id
        registry.async_update_device(device_id, **updates)

    async def async_shutdown(self) -> None:
        """Cancel pending background tasks and release resources.

        Called during config entry unload to prevent delayed refresh tasks
        from running after the coordinator is no longer active.

        ``DataUpdateCoordinator.async_shutdown`` runs first because it owns the
        parts of the lifecycle this class cannot see: it sets the shutdown flag
        that makes later refresh requests no-ops, unsubscribes the scheduled
        refresh timer and shuts the request debouncer down. Without that call
        the timer armed by the last poll fired after unload and polled a client
        that ``async_unload_entry`` had already disconnected, which raised a
        connectivity repair issue for an entry that no longer existed and kept
        the coordinator alive next to the one a reload had just created.
        """
        self.manual_writes.close()
        await super().async_shutdown()
        tasks = set(self._refreshing_confirmation_tasks)
        if self._delayed_refresh_task is not None:
            tasks.add(self._delayed_refresh_task)
        for task in tasks:
            if not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
        # Release any held web client so the persistent connection is closed.
        await self._web_client_pool.close()
        if self._plant_history is not None:
            try:
                await self._plant_history.async_save()
            except Exception:
                _LOGGER.warning("Failed to persist IDM plant history during unload", exc_info=True)
