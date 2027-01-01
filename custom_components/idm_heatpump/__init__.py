"""IDM Heatpump integration for Home Assistant."""

from __future__ import annotations

# IDM Heatpump for Home Assistant
# © 2026 Xerolux — unofficial community integration for IDM Navigator 2.0 / 10 heat pumps
# Created by Xerolux | https://github.com/Xerolux/idm-heatpump-hass
# SPDX-License-Identifier: MIT
import asyncio
import json
import logging
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import timedelta
from typing import Any, TypeAlias, cast

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady, HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.loader import async_get_integration

from idm_heatpump import (
    MODEL_UNKNOWN,
    IdmModbusClient,
    IdmModelInfo,
)

from .advisor_analytics import AdvisorAnalytics
from .advisor_engine import AdvisorEngine, advisor_forecast_loop
from .advisor_evidence import AnalysisHistory, async_ensure_analysis
from .ai_advisor import AiAdvisor
from .cloud_scheduler import CloudTickScheduler, entry_cloud_scheduler
from .comfort_scheduler import ComfortScheduler, parse_schedule_rows
from .config_guard import ConfigGuard, async_remove_config_guard
from .const import (
    CONF_ADVISOR_PV_FORECAST_ENTITY,
    CONF_ADVISOR_ROOM_TEMP_ENTITIES,
    CONF_COMFORT_SCHEDULE,
    CONF_COMFORT_SCHEDULE_CIRCUIT,
    CONF_COMFORT_SCHEDULE_END,
    CONF_COMFORT_SCHEDULE_EXCLUSIVE,
    CONF_COMFORT_SCHEDULE_START,
    CONF_COMFORT_SCHEDULE_TARGET,
    CONF_COMFORT_WINDOWS,
    CONF_CYCLING_CRITICAL_RUN_MINUTES,
    CONF_CYCLING_STARTS_PER_DAY,
    CONF_CYCLING_STARTS_PER_HOUR,
    CONF_DETECTED_NAVIGATOR_VERSION,
    CONF_DETECTED_SOFTWARE_VERSION,
    CONF_DETECTED_WEB_VARIANT,
    CONF_DEVICE_HIERARCHY,
    CONF_DYNAMIC_PRICE_ENTITY,
    CONF_EEPROM_WRITE_INTERVAL,
    CONF_ENABLE_CASCADE,
    CONF_ENERGY_CO2_FACTOR,
    CONF_ENERGY_ELECTRIC_POWER_SOURCE,
    CONF_ENERGY_MANAGER,
    CONF_ENERGY_MANAGER_COOLDOWN,
    CONF_ENERGY_MANAGER_EXCLUSIVE,
    CONF_ENERGY_MANAGER_MIN_SOC,
    CONF_ENERGY_MANAGER_MIN_SURPLUS,
    CONF_ENERGY_MANAGER_TARGET,
    CONF_ENERGY_MANAGER_TIMEOUT,
    CONF_ENERGY_MIN_PERIOD_KWH,
    CONF_ENERGY_PRICE,
    CONF_EXTERNAL_POWER_BATTERY_SIGN,
    CONF_EXTERNAL_POWER_FORWARDING,
    CONF_EXTERNAL_POWER_FORWARDING_ENTITIES,
    CONF_EXTERNAL_POWER_GRID_SIGN,
    CONF_EXTERNAL_POWER_PV_ZERO_WORKAROUND,
    CONF_FEATURE_PROFILE,
    CONF_HEALTH_MONITOR,
    CONF_HEATING_CIRCUITS,
    CONF_HIDE_UNUSED,
    CONF_HUMIDITY_FORWARDING,
    CONF_HUMIDITY_FORWARDING_ENTITY,
    CONF_HUMIDITY_FORWARDING_INTERVAL,
    CONF_HUMIDITY_FORWARDING_TOLERANCE,
    CONF_KNX_BASE_ADDRESS,
    CONF_KNX_BRIDGE,
    CONF_KNX_GROUPS,
    CONF_KNX_OVERRIDES,
    CONF_KNX_RECEIVE,
    CONF_KNX_RESEND_INTERVAL,
    CONF_KNX_RESPOND_TO_READ,
    CONF_KNX_SEND,
    CONF_KNX_TOLERANCE,
    CONF_MODBUS_CONNECT_DELAY,
    CONF_MODBUS_MAX_RETRIES,
    CONF_MODBUS_MESSAGE_SPACING,
    CONF_MODBUS_TIMEOUT,
    CONF_POLLING_JITTER,
    CONF_PREDICTIVE_ADVISOR,
    CONF_REFERENCE_HEATER_EFFICIENCY,
    CONF_REFERENCE_HEATER_FUEL,
    CONF_REFERENCE_HEATER_PRICE,
    CONF_ROOM_TEMP_FORWARDING,
    CONF_ROOM_TEMP_FORWARDING_ENTITIES,
    CONF_ROOM_TEMP_FORWARDING_INTERVAL,
    CONF_ROOM_TEMP_FORWARDING_TOLERANCE,
    CONF_SCAN_INTERVAL,
    CONF_SEASON_START_MONTH,
    CONF_SHORT_CYCLE_MINUTES,
    CONF_SLAVE_ID,
    CONF_SOLAR_THERMAL,
    CONF_STORAGE_TEMP_FORWARDING,
    CONF_STORAGE_TEMP_FORWARDING_ENTITIES,
    CONF_STORAGE_TEMP_FORWARDING_INTERVAL,
    CONF_STORAGE_TEMP_FORWARDING_TOLERANCE,
    CONF_WEATHER_ENTITY,
    CONF_WEB_ENABLED,
    CONF_WEB_HOST,
    CONF_WEB_PIN,
    CONF_WEB_SCAN_INTERVAL,
    CONF_WEB_TIME_PROGRAM_CALENDARS,
    CONF_WEB_TIME_PROGRAMS,
    CONF_WRITE_COOLDOWN,
    CONF_WRITE_PROTECTION,
    CONF_ZONE_COUNT,
    CONF_ZONE_ROOMS,
    CONNECTION_MODE_AUTO,
    CONNECTION_MODE_MODBUS_WEB,
    CONNECTION_MODE_WEB_ONLY,
    DEFAULT_COMFORT_SCHEDULE,
    DEFAULT_COMFORT_SCHEDULE_CIRCUIT,
    DEFAULT_COMFORT_SCHEDULE_END,
    DEFAULT_COMFORT_SCHEDULE_EXCLUSIVE,
    DEFAULT_COMFORT_SCHEDULE_START,
    DEFAULT_COMFORT_SCHEDULE_TARGET,
    DEFAULT_CYCLING_CRITICAL_RUN_MINUTES,
    DEFAULT_CYCLING_STARTS_PER_DAY,
    DEFAULT_CYCLING_STARTS_PER_HOUR,
    DEFAULT_DEVICE_HIERARCHY,
    DEFAULT_EEPROM_WRITE_INTERVAL,
    DEFAULT_ENABLE_CASCADE,
    DEFAULT_ENERGY_CO2_FACTOR,
    DEFAULT_ENERGY_MANAGER,
    DEFAULT_ENERGY_MANAGER_COOLDOWN,
    DEFAULT_ENERGY_MANAGER_EXCLUSIVE,
    DEFAULT_ENERGY_MANAGER_MIN_SOC,
    DEFAULT_ENERGY_MANAGER_MIN_SURPLUS,
    DEFAULT_ENERGY_MANAGER_TARGET,
    DEFAULT_ENERGY_MANAGER_TIMEOUT,
    DEFAULT_ENERGY_MIN_PERIOD_KWH,
    DEFAULT_ENERGY_PRICE,
    DEFAULT_EXTERNAL_POWER_BATTERY_SIGN,
    DEFAULT_EXTERNAL_POWER_FORWARDING,
    DEFAULT_EXTERNAL_POWER_GRID_SIGN,
    DEFAULT_EXTERNAL_POWER_PV_ZERO_WORKAROUND,
    DEFAULT_FEATURE_PROFILE,
    DEFAULT_HEALTH_MONITOR,
    DEFAULT_HIDE_UNUSED,
    DEFAULT_HUMIDITY_FORWARDING,
    DEFAULT_HUMIDITY_FORWARDING_INTERVAL,
    DEFAULT_HUMIDITY_FORWARDING_TOLERANCE,
    DEFAULT_KNX_BASE_ADDRESS,
    DEFAULT_KNX_BRIDGE,
    DEFAULT_KNX_RECEIVE,
    DEFAULT_KNX_RESEND_INTERVAL,
    DEFAULT_KNX_RESPOND_TO_READ,
    DEFAULT_KNX_SEND,
    DEFAULT_KNX_TOLERANCE,
    DEFAULT_MODBUS_CONNECT_DELAY,
    DEFAULT_MODBUS_MAX_RETRIES,
    DEFAULT_MODBUS_MESSAGE_SPACING,
    DEFAULT_MODBUS_TIMEOUT,
    DEFAULT_POLLING_JITTER,
    DEFAULT_PREDICTIVE_ADVISOR,
    DEFAULT_REFERENCE_HEATER_EFFICIENCY,
    DEFAULT_REFERENCE_HEATER_FUEL,
    DEFAULT_REFERENCE_HEATER_PRICE,
    DEFAULT_ROOM_TEMP_FORWARDING,
    DEFAULT_ROOM_TEMP_FORWARDING_INTERVAL,
    DEFAULT_ROOM_TEMP_FORWARDING_TOLERANCE,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_SEASON_START_MONTH,
    DEFAULT_SHORT_CYCLE_MINUTES,
    DEFAULT_SLAVE_ID,
    DEFAULT_SOLAR_THERMAL,
    DEFAULT_STORAGE_TEMP_FORWARDING,
    DEFAULT_STORAGE_TEMP_FORWARDING_INTERVAL,
    DEFAULT_STORAGE_TEMP_FORWARDING_TOLERANCE,
    DEFAULT_WEATHER_ENTITY,
    DEFAULT_WEB_ENABLED,
    DEFAULT_WEB_SCAN_INTERVAL,
    DEFAULT_WEB_TIME_PROGRAM_CALENDARS,
    DEFAULT_WEB_TIME_PROGRAMS,
    DEFAULT_WRITE_COOLDOWN,
    DEFAULT_WRITE_PROTECTION,
    DOMAIN,
    FEATURE_PROFILE_SMART,
    MAX_WEB_BACKOFF_FACTOR,
    MODEL,
    NAME,
    REFERENCE_HEATER_FUELS,
    WEB_SETUP_READ_TIMEOUT,
    resolve_connection_mode,
)
from .coordinator import IdmCoordinator
from .device_hierarchy import (
    cleanup_deconfigured_heating_circuit_entities,
    cleanup_disabled_feature_entities,
    cleanup_removed_technician_entities,
    cleanup_stale_hierarchy_devices,
    cleanup_stale_model_entities,
    cleanup_stale_web_sensor_entities,
    precreate_main_device,
    shorten_legacy_differential_entity_ids,
)
from .dhw_boost import async_get_dhw_boost_manager
from .energy_manager import EnergyManager, EnergyManagerConfig
from .energy_statistics import EnergyStatistics
from .error_messages import (
    classify_communication_error,
    classify_web_error,
    friendly_communication_error,
    friendly_web_error,
    scoped_issue_id,
)
from .external_power_forwarding import ExternalPowerForwarder, ExternalPowerForwardingConfig
from .firmware_notice import ACK_KEY as FIRMWARE_ACK_DATA_KEY
from .firmware_observations import FIRMWARE_CHECK_DATA_KEY, FIRMWARE_RESULT_DATA_KEY, FirmwareObservations
from .internal_messages import warm_error_code_database
from .knx_bridge import KnxBridge, KnxBridgeConfig
from .knx_catalog import OBJECT_GROUPS, InvalidGroupAddressError
from .library_adapter import get_idm_client
from .maintenance import MaintenanceTracker, async_remove_maintenance
from .modbus_shared_transport import HaModbusTransport, create_shared_modbus_transport
from .modbus_transport import ModbusConnectionTransport, ModbusTcpEndpoint
from .model_resolution import (
    DetectionResult,
    StoredDetection,
    plan_web_read,
    plant_shape,
    resolve_model,
    resolved_model_override,
    without_solar,
)
from .operation_analysis import OperationAnalysis
from .plant_events import PlantEventTracker
from .plant_history import PlantHistory, async_remove_plant_history
from .polling_plan import ensure_entity_aware_polling
from .predictive_advisor import PredictiveAdvisor
from .reference_heater import ReferenceHeaterConfig
from .registers import (
    get_all_binary_sensor_descriptions,
    get_all_number_descriptions,
    get_all_select_descriptions,
    get_all_sensor_descriptions,
    get_all_switch_descriptions,
    normalize_zone_rooms,
)
from .request_metrics import RequestMetricsTransport
from .room_temp_forwarding import (
    HumidityForwarder,
    HumidityForwardingConfig,
    RoomTempForwarder,
    RoomTempForwardingConfig,
    normalize_sources,
    offsets_from_options,
    register_for_storage_temp_key,
    season_window_from_options,
)
from .telemetry import Telemetry
from .versions import async_runtime_versions
from .web_data import (
    IdmWebAuthenticationFailed,
    async_read_web_supplement,
    hotwater_station_absent,
    web_pin_configured,
)
from .web_time_programs import TimeProgramObserver
from .whats_new import LAST_RUN_VERSION_DATA_KEY, NOTICE_SHOWN_DATA_KEY, async_note_release

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

PLATFORMS = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SWITCH,
    Platform.CLIMATE,
    Platform.WATER_HEATER,
    Platform.BUTTON,
]
#: The Assist agent needs Home Assistant's ``conversation`` component and the
#: controller time programs need the ``calendar`` component — both require
#: the http/auth stack. They are forwarded whenever their component is
#: available and skipped with one info line on minimal cores that cannot load
#: it, instead of failing the whole entry as a manifest dependency would.
#: ``Platform.CALENDAR`` is additionally gated per entry: only entries with
#: the time-program option forward it.
_OPTIONAL_PLATFORMS: tuple[Platform, ...] = (Platform.CONVERSATION, Platform.CALENDAR)

_LOGGER = logging.getLogger(__name__)
_LEGACY_ENTITY_UNIQUE_ID = re.compile(r"^.+:\d+_(?P<entity_key>.+)$")


# Config-entry data keys that only store retroactive detection metadata.
# Changing them must not force a full integration reload.
_DETECTION_ONLY_DATA_KEYS = frozenset(
    {
        CONF_DETECTED_NAVIGATOR_VERSION,
        CONF_DETECTED_SOFTWARE_VERSION,
        CONF_DETECTED_WEB_VARIANT,
        # The what's-new stamp: bookkeeping, not a setting.
        LAST_RUN_VERSION_DATA_KEY,
        NOTICE_SHOWN_DATA_KEY,
        FIRMWARE_ACK_DATA_KEY,
        # The last firmware-observation answer: cached display data, not a
        # setting — writing it must never reload the entry.
        FIRMWARE_RESULT_DATA_KEY,
        # The outcome and time of the last catalog check: the same kind of
        # cached display data for the *Firmware check status* sensor.
        FIRMWARE_CHECK_DATA_KEY,
    }
)


@dataclass
class IdmHeatpumpData:
    """Runtime data stored in ConfigEntry.runtime_data."""

    coordinator: IdmCoordinator
    client: IdmModbusClient
    web_task: asyncio.Task[None] | None = None
    room_temp_forwarding_task: asyncio.Task[None] | None = None
    humidity_forwarding_task: asyncio.Task[None] | None = None
    storage_temp_forwarding_task: asyncio.Task[None] | None = None
    external_power_forwarding_task: asyncio.Task[None] | None = None
    firmware: FirmwareObservations | None = None
    telemetry: Telemetry | None = None
    cloud_scheduler: CloudTickScheduler | None = None
    energy_manager: EnergyManager | None = None
    ai_advisor: AiAdvisor | None = None
    energy_statistics: EnergyStatistics | None = None
    comfort_scheduler: ComfortScheduler | None = None
    comfort_schedulers: tuple[ComfortScheduler, ...] = ()
    knx_bridge: KnxBridge | None = None
    room_temp_forwarder: RoomTempForwarder | None = None
    operation_analysis: OperationAnalysis | None = None
    predictive_advisor: PredictiveAdvisor | None = None
    advisor_analytics: AdvisorAnalytics | None = None
    advisor_engine: AdvisorEngine | None = None
    advisor_forecast_task: asyncio.Task[None] | None = None
    reload_fingerprint: str | None = None
    loaded_platforms: tuple[Platform, ...] = ()
    bridge_limit: Any = None
    optimizer: Any = None
    time_program_observer: TimeProgramObserver | None = None


IdmConfigEntry: TypeAlias = ConfigEntry[IdmHeatpumpData]


def _entry_reload_fingerprint(entry: ConfigEntry) -> str:
    """Return a stable fingerprint of settings that require a reload.

    Detection-only keys (navigator version, software version, web variant)
    are excluded so ``IdmCoordinator._persist_web_detection`` can update
    ``entry.data`` without tearing down Modbus, web polls, or active writes.
    """
    data = {key: value for key, value in dict(entry.data).items() if key not in _DETECTION_ONLY_DATA_KEYS}
    options = {key: value for key, value in entry.options.items() if key != "bridge_key_hash"}
    # Rotation updates the manager in place. Enabling or revoking still reloads.
    if "bridge_control_hash" in options:
        options["bridge_control_hash"] = bool(options["bridge_control_hash"])
    return json.dumps({"data": data, "options": options}, sort_keys=True, default=str)


def _create_entry_background_task(
    hass: HomeAssistant,
    entry: ConfigEntry,
    coro: Any,
    *,
    name: str,
) -> asyncio.Task[None]:
    """Create a background task tracked by the config entry when supported.

    Looks up ``async_create_background_task`` on the entry **class** so unit
    tests that pass a MagicMock entry still fall back to ``asyncio.create_task``
    instead of swallowing the coroutine into another MagicMock.
    """
    create_bg = getattr(type(entry), "async_create_background_task", None)
    if callable(create_bg):
        return cast("asyncio.Task[None]", create_bg(entry, hass, coro, name))
    create_task = getattr(hass, "async_create_task", None)
    if callable(create_task):
        return cast("asyncio.Task[None]", create_task(coro))
    return asyncio.create_task(coro)


def _register_update_listener(entry: IdmConfigEntry) -> None:
    """Store the reload fingerprint and attach the update listener."""
    entry.runtime_data.reload_fingerprint = _entry_reload_fingerprint(entry)
    entry.async_on_unload(entry.add_update_listener(async_reload_entry))


def _web_detected_differential_circuits(web_supplement: Any) -> frozenset[str]:
    """Differential circuits from a setup-time web read (never raises)."""
    if web_supplement is None:
        return frozenset()
    from .differential_circuits import web_detected_differential_circuits

    return web_detected_differential_circuits(getattr(web_supplement, "system_overview", None))


def _reference_heater_from_options(options: Any) -> ReferenceHeaterConfig | None:
    """The configured reference heater, None while no fuel is chosen.

    An unsupported fuel or unusable numbers stay None: the estimate and its
    entities simply remain off instead of inventing a comparison.
    """
    fuel = str(options.get(CONF_REFERENCE_HEATER_FUEL, DEFAULT_REFERENCE_HEATER_FUEL)).strip().lower()
    if fuel not in REFERENCE_HEATER_FUELS:
        return None
    return ReferenceHeaterConfig(
        fuel=fuel,
        price=float(options.get(CONF_REFERENCE_HEATER_PRICE, DEFAULT_REFERENCE_HEATER_PRICE)),
        efficiency_percent=float(options.get(CONF_REFERENCE_HEATER_EFFICIENCY, DEFAULT_REFERENCE_HEATER_EFFICIENCY)),
    )


async def _detect_model_info(client: IdmModbusClient) -> tuple[str, str | None, IdmModelInfo | None]:
    """Probe the heat pump for its model and firmware version.

    Returns (model_name, firmware_version, model_info). detect_model() reads
    only the model-probe registers to distinguish Navigator 2.0, Navigator 10
    and Navigator Pro. It intentionally skips the optional firmware register
    probe because register 4120 is unreliable on some Navigator 10 firmwares.
    model_name falls back to the generic MODEL constant if detection fails
    (e.g. older firmware, transient Modbus error) or is inconclusive, so setup
    never fails because of this.

    firmware_version is read via getattr defensively so a test double or a
    future IdmModelInfo shape that omits the field never raises here.
    """
    try:
        model_info = await client.detect_model(read_firmware=False)
    except Exception:
        _LOGGER.warning(
            "IDM Modbus model detection failed; using generic model %s and isolating unsupported registers during polling",
            MODEL,
            exc_info=True,
        )
        return MODEL, None, None

    model_name = getattr(model_info, "model_name", None)
    if not (isinstance(model_name, str) and model_name and model_name != MODEL_UNKNOWN):
        fallback_model_name = getattr(client, "model_name", None)
        if isinstance(fallback_model_name, str) and fallback_model_name and fallback_model_name != MODEL_UNKNOWN:
            model_name = fallback_model_name
        else:
            model_name = MODEL

    firmware_value = getattr(model_info, "firmware_version", None)
    firmware_version = str(firmware_value) if firmware_value is not None else None
    if not firmware_version:
        firmware_version = None

    detected_model_info = model_info if isinstance(model_info, IdmModelInfo) else None
    return model_name, firmware_version, detected_model_info


async def _web_poll_loop(coordinator: IdmCoordinator, interval: int) -> None:
    """Poll optional web supplement data independently from Modbus.

    Backs off on repeated failures. A Navigator that is switched off, or a web
    host that is simply wrong, used to be retried at the full rate forever, and
    every attempt paid the connect timeout of both protocol variants. The loop
    also stops entirely once the controller has rejected the PIN: Navigator
    firmware locks the local login after repeated failures, so continuing to
    retry is how the integration would cause the lockout it then reports. The
    repair issue asks the user for a new PIN, and applying one reloads the entry
    and restarts this loop.
    """
    await asyncio.sleep(0.3)
    failures = 0
    station_checked = False
    while True:
        try:
            await coordinator.async_refresh_web_supplement()
        except Exception:
            _LOGGER.exception("Unhandled error in IDM web poll loop; retrying next cycle")
            failures += 1
        else:
            failures = 0 if coordinator.last_web_error is None else failures + 1
            # Setup usually knows the settings tree before the platforms are
            # loaded. When the web supplement only arrived later and its tree
            # shows no hot water station, the station entities registered
            # meanwhile are removed once (#809).
            if not station_checked and hotwater_station_absent(coordinator.web_supplement):
                station_checked = True
                cleanup_stale_web_sensor_entities(coordinator.hass, coordinator)

        if coordinator.web_auth_blocked:
            _LOGGER.warning(
                "IDM Navigator web polling stopped: the local web PIN was rejected. "
                "Enter a valid PIN through the repair issue or reconfigure to resume"
            )
            return

        delay = interval * min(2**failures, MAX_WEB_BACKOFF_FACTOR)
        await asyncio.sleep(delay)


async def async_setup(hass: HomeAssistant, config: dict[str, Any]) -> bool:
    """Set up the IDM Heatpump component.

    Services are registered here (action-setup rule) so they are available
    as soon as the domain loads, independently of config entries.
    """
    from .bridge_api import (
        IdmBridgeForecastView,
        IdmBridgeLimitView,
        IdmBridgePowerView,
        IdmBridgePricesView,
        IdmBridgeRotateView,
    )
    from .ha_compat import (
        MIN_HA_VERSION_LABEL,
        ha_running_version,
        ha_version_supported,
    )
    from .log_filter import install_library_log_filter
    from .services import async_setup_services

    if not ha_version_supported():
        raise HomeAssistantError(
            f"IDM Heatpump requires Home Assistant {MIN_HA_VERSION_LABEL} or "
            f"newer; found {ha_running_version() or 'an unknown version'}. "
            "Update Home Assistant, or use integration 0.24.x for the "
            "2026.8-2026.10 line."
        )

    install_library_log_filter()

    await async_setup_services(hass)
    if hass.http is not None:
        hass.http.register_view(IdmBridgePowerView)
        hass.http.register_view(IdmBridgePricesView)
        hass.http.register_view(IdmBridgeLimitView)
        hass.http.register_view(IdmBridgeRotateView)
        hass.http.register_view(IdmBridgeForecastView)
        from .optimizer import OptimizerScript, OptimizerView

        hass.http.register_view(OptimizerView)
        hass.http.register_view(OptimizerScript)
    return True


async def _async_start_entry_telemetry(entry: IdmConfigEntry) -> None:
    """Keep optional telemetry failure independent of either local transport mode."""
    if entry.runtime_data.firmware is not None and not await entry.runtime_data.firmware.async_start():
        entry.runtime_data.firmware = None
    if entry.runtime_data.telemetry is not None:
        try:
            if not await entry.runtime_data.telemetry.async_start():
                entry.runtime_data.telemetry = None
        except OSError:
            _LOGGER.warning("IDM telemetry storage unavailable; local plant integration remains active")
            entry.runtime_data.telemetry = None


async def _async_attach_plant_history(
    hass: HomeAssistant, entry: IdmConfigEntry, coordinator: IdmCoordinator, expected_poll_interval: float
) -> None:
    """Give the health monitor its daily tank-temperature and fault-flag history.

    The history observes snapshots only and stays in Home Assistant's own
    storage; it exists exactly when the monitor is switched on.
    """
    if not entry.options.get(CONF_HEALTH_MONITOR, DEFAULT_HEALTH_MONITOR):
        return
    plant_history = PlantHistory(
        hass, entry.entry_id, coordinator.get_register, expected_poll_interval=expected_poll_interval
    )
    await plant_history.async_load()
    coordinator.attach_plant_history(plant_history)


async def _async_attach_maintenance(hass: HomeAssistant, entry: IdmConfigEntry, coordinator: IdmCoordinator) -> None:
    """Load the stored service baseline; the reminder itself needs a non-zero interval option."""
    tracker = MaintenanceTracker(hass, entry.entry_id)
    await tracker.async_load()
    coordinator.attach_maintenance(tracker)


async def _async_attach_config_guard(hass: HomeAssistant, entry: IdmConfigEntry, coordinator: IdmCoordinator) -> None:
    """Load the saved setpoint reference of the entry, when one was saved.

    The guard compares the live setpoints against that reference after
    every snapshot; it writes nothing and needs no option.
    """
    guard = ConfigGuard(hass, entry.entry_id)
    await guard.async_load()
    coordinator.attach_config_guard(guard)


async def _async_setup_web_only_entry(
    hass: HomeAssistant,
    entry: IdmConfigEntry,
    host: str,
    port: int,
    slave_id: int,
    scan_interval: int,
    web_pin: str | None,
    web_host: str,
    web_scan_interval: int,
    device_hierarchy_enabled: bool,
    circuits: list[str] | None = None,
    zone_count: int = 0,
    zone_rooms: dict[int, int] | None = None,
    enable_cascade: bool = False,
) -> None:
    """Set up a web-only integration entry (no Modbus)."""
    _LOGGER.info(
        "Setting up IDM heat pump %s in web-only mode via %s (Modbus will not be used)",
        entry.title,
        web_host,
    )
    ir.async_delete_issue(hass, DOMAIN, scoped_issue_id(entry.entry_id, "web_pin_missing"))

    web_supplement = None
    model_name: str = MODEL
    firmware_version: str | None = None
    stored_web_variant = entry.data.get(CONF_DETECTED_WEB_VARIANT)
    if stored_web_variant not in ("nav10", "nav20"):
        stored_web_variant = None

    try:
        web_supplement = await async_read_web_supplement(
            web_host,
            web_pin,
            model_hint=entry.data.get(CONF_DETECTED_NAVIGATOR_VERSION),
            preferred_variant=stored_web_variant,
            allow_variant_fallback=stored_web_variant is None,
            hass=hass,
            read_timeout=WEB_SETUP_READ_TIMEOUT,
        )
    except Exception as err:
        issue_id = classify_web_error(err)
        _LOGGER.warning(
            "%s. Continuing with a generic model; the web polling loop will retry automatically",
            friendly_web_error(issue_id, web_host),
        )
        _LOGGER.debug("Technical Navigator web-only setup error", exc_info=True)

    if web_supplement is not None:
        model_name = web_supplement.model_name or MODEL
        firmware_version = web_supplement.software_version
        _LOGGER.info(
            "IDM web-only setup for %s detected model=%s firmware=%s",
            web_host,
            model_name,
            firmware_version or "unknown",
        )
    else:
        _LOGGER.warning(
            "IDM web-only setup for %s could not detect the heat pump model; using generic %s",
            web_host,
            MODEL,
        )

    # A user-configured override is authoritative even in web-only mode (it
    # only affects the device model label here, since web-only has no Modbus
    # register map). The web-supplement firmware version is still kept.
    override_model_name = resolved_model_override(entry.data)
    if override_model_name is not None:
        _LOGGER.warning(
            "IDM Navigator model override active in web-only mode: using %s",
            override_model_name,
        )
        model_name = override_model_name

    detected_model_info = None
    web_circuits = circuits if circuits is not None else ["a"]
    web_zone_rooms = zone_rooms if zone_rooms is not None else {}
    if web_supplement is not None:
        from .coordinator import navigator_family

        family = navigator_family(model_name)
        if family is not None:
            detected_model_info = IdmModelInfo(
                model_name=model_name,
                active_heating_circuits=[c.upper() for c in web_circuits],
                zone_modules=zone_count,
                has_solar=True,
                has_isc=False,
                has_pv=True,
                has_cascade=bool(enable_cascade),
            )

    client = get_idm_client(host=host, port=port, slave_id=slave_id)

    empty_descriptions: list[dict[str, Any]] = []
    coordinator = IdmCoordinator(
        hass=hass,
        config_entry=entry,
        client=client,
        # A web-only entry reads no Modbus registers at all, but the register
        # map is loaded metadata-only so register-keyed consumers (the unused
        # filter, calculated sensors, the KNX bridge) resolve names against the
        # real map; the web snapshot feeds their values through the web register
        # web register bridge. No register entities are created and nothing polls
        # Modbus. Disabling the
        # DataUpdateCoordinator scheduler prevents empty Modbus polls from
        # marking all web entities unavailable.
        scan_interval=None,
        sensor_descriptions=empty_descriptions,
        binary_sensor_descriptions=empty_descriptions,
        number_descriptions=empty_descriptions,
        select_descriptions=empty_descriptions,
        switch_descriptions=empty_descriptions,
        hide_unused=False,
        model_name=model_name,
        firmware_version=firmware_version,
        model_info=detected_model_info,
        web_pin=web_pin,
        web_host=web_host,
        web_supplement=web_supplement,
        web_variant=getattr(web_supplement, "web_variant", None) or stored_web_variant,
        web_differential_circuits=_web_detected_differential_circuits(web_supplement),
        device_hierarchy_enabled=device_hierarchy_enabled,
        write_protection=bool(entry.options.get(CONF_WRITE_PROTECTION, DEFAULT_WRITE_PROTECTION)),
    )
    # Metadata-only register map: register-keyed consumers (the unused filter,
    # calculated sensors, the KNX bridge) resolve names against the real map
    # while the web snapshot feeds their values through the web register
    # bridge. No register entities exist and nothing polls Modbus.
    coordinator.setup_registers(web_circuits, zone_count, web_zone_rooms, model_info=detected_model_info)
    coordinator.attach_plant_events(PlantEventTracker(hass, entry.entry_id, coordinator.get_register))
    await _async_attach_plant_history(hass, entry, coordinator, float(web_scan_interval))
    await _async_attach_maintenance(hass, entry, coordinator)
    coordinator.data = {}
    await _async_attach_config_guard(hass, entry, coordinator)

    optional_platforms = await _async_optional_platforms(hass)
    # The web-only entry reaches the same local Navigator interface, so the
    # read-only time programs are offered here too. The calendar platform is
    # forwarded only when the observer exists and the calendars are switched
    # on — they are their own option so they never appear uninvited in the
    # Home Assistant calendar panel.
    time_program_observer: TimeProgramObserver | None = None
    if entry.options.get(CONF_WEB_TIME_PROGRAMS, DEFAULT_WEB_TIME_PROGRAMS) is True and web_pin_configured(web_pin):
        time_program_observer = TimeProgramObserver(hass, entry, coordinator)
    calendars_enabled = entry.options.get(CONF_WEB_TIME_PROGRAM_CALENDARS, DEFAULT_WEB_TIME_PROGRAM_CALENDARS) is True
    platforms_to_load = (
        Platform.SENSOR,
        Platform.BINARY_SENSOR,
        Platform.SELECT,
        Platform.NUMBER,
        Platform.BUTTON,
        Platform.CLIMATE,
        Platform.WATER_HEATER,
        *(
            platform
            for platform in optional_platforms
            if platform is not Platform.CALENDAR or (time_program_observer is not None and calendars_enabled)
        ),
    )

    entry.runtime_data = IdmHeatpumpData(
        coordinator=coordinator,
        client=client,
        loaded_platforms=platforms_to_load,
        time_program_observer=time_program_observer,
    )
    if time_program_observer is not None:
        entry.async_on_unload(entry_cloud_scheduler(hass, entry).subscribe(time_program_observer.async_tick))
        entry.async_on_unload(time_program_observer.release)

    from .const import CONF_FIRMWARE_CHECK, CONF_TELEMETRY

    if entry.options.get(CONF_FIRMWARE_CHECK) is True:
        entry.runtime_data.firmware = FirmwareObservations(hass, entry, coordinator)

    if entry.options.get(CONF_TELEMETRY) is True:
        integration = await async_get_integration(hass, DOMAIN)
        entry.runtime_data.telemetry = Telemetry(hass, entry, coordinator, str(integration.manifest.get("version", "")))

    try:
        # Same lazy database as the Modbus path: warm it off the loop before any
        # sensor entity writes its first state.
        await hass.async_add_executor_job(warm_error_code_database)
        precreate_main_device(hass, coordinator)
        await hass.config_entries.async_forward_entry_setups(entry, list(platforms_to_load))
        cleanup_removed_technician_entities(hass, coordinator)
        cleanup_disabled_feature_entities(hass, coordinator)
        cleanup_stale_model_entities(hass, coordinator)
        cleanup_deconfigured_heating_circuit_entities(hass, coordinator)
        shorten_legacy_differential_entity_ids(hass, coordinator)
        cleanup_stale_web_sensor_entities(hass, coordinator)
        cleanup_stale_hierarchy_devices(hass, coordinator)

        await _async_start_entry_telemetry(entry)

        if bool(entry.options.get(CONF_KNX_BRIDGE, DEFAULT_KNX_BRIDGE)):
            # The bridge serves register-named values from the web register
            # bridge; bus commands route through the same register-named web
            # writes (system mode, hot-water setpoint, circuit mode/setpoint,
            # acknowledge). Commands for registers without a web mapping are
            # rejected by the coordinator's write path. Write protection: the
            # receive path is not subscribed, serving values to the bus keeps
            # working.
            knx_receive = bool(entry.options.get(CONF_KNX_RECEIVE, DEFAULT_KNX_RECEIVE)) and not bool(
                entry.options.get(CONF_WRITE_PROTECTION, DEFAULT_WRITE_PROTECTION)
            )
            groups = tuple(str(group) for group in (entry.options.get(CONF_KNX_GROUPS) or OBJECT_GROUPS))
            overrides = entry.options.get(CONF_KNX_OVERRIDES) or {}
            bridge = KnxBridge(
                hass,
                coordinator,
                KnxBridgeConfig(
                    base_address=str(entry.options.get(CONF_KNX_BASE_ADDRESS, DEFAULT_KNX_BASE_ADDRESS)).strip(),
                    send_enabled=bool(entry.options.get(CONF_KNX_SEND, DEFAULT_KNX_SEND)),
                    receive_enabled=knx_receive,
                    respond_to_read=bool(entry.options.get(CONF_KNX_RESPOND_TO_READ, DEFAULT_KNX_RESPOND_TO_READ)),
                    groups=groups,
                    overrides=dict(overrides) if isinstance(overrides, Mapping) else {},
                    resend_interval=int(entry.options.get(CONF_KNX_RESEND_INTERVAL, DEFAULT_KNX_RESEND_INTERVAL)),
                    tolerance=float(entry.options.get(CONF_KNX_TOLERANCE, DEFAULT_KNX_TOLERANCE)),
                ),
                entry_id=entry.entry_id,
            )
            entry.runtime_data.knx_bridge = bridge
            try:
                await bridge.async_start()
            except InvalidGroupAddressError:
                entry.runtime_data.knx_bridge = None
                _LOGGER.warning(
                    "KNX bridge for %s could not start in web-only mode: invalid base address",
                    entry.title,
                )

        entry.runtime_data.web_task = _create_entry_background_task(
            hass,
            entry,
            _web_poll_loop(coordinator, web_scan_interval),
            name=f"{DOMAIN}_web_poll_{entry.entry_id}",
        )

        _register_update_listener(entry)
    except Exception:
        await _async_teardown_partial_setup(hass, entry)
        raise


async def async_migrate_entry(hass: HomeAssistant, entry: IdmConfigEntry) -> None:
    """Migrate entity IDs and preserve existing device placement safely."""
    if entry.version != 1:
        return
    if entry.minor_version >= 3:
        return

    if entry.minor_version < 2:
        entity_registry = er.async_get(hass)
        for entity in er.async_entries_for_config_entry(entity_registry, entry.entry_id):
            match = _LEGACY_ENTITY_UNIQUE_ID.fullmatch(entity.unique_id)
            if match is None:
                continue
            new_unique_id = f"{entry.entry_id}_{match.group('entity_key')}"
            entity_registry.async_update_entity(entity.entity_id, new_unique_id=new_unique_id)

    options = dict(entry.options)
    if entry.minor_version < 3 and CONF_DEVICE_HIERARCHY not in options:
        # Existing users keep the previous single-device layout until they
        # explicitly opt in. New entries default to the hierarchy in the flow.
        options[CONF_DEVICE_HIERARCHY] = False

    hass.config_entries.async_update_entry(
        entry,
        unique_id=None,
        options=options,
        version=1,
        minor_version=3,
    )
    return


async def _async_optional_platforms(hass: HomeAssistant) -> tuple[Platform, ...]:
    """Return optional platforms whose host component could be loaded.

    The Assist agent lives on Home Assistant's ``conversation`` entity
    platform. A manifest dependency would make every entry fail on cores
    without the http/auth stack, so the component is set up here on demand
    and the platform is skipped with one info line when that is impossible.
    """
    available: list[Platform] = []
    for platform in _OPTIONAL_PLATFORMS:
        domain = str(platform.value) if hasattr(platform, "value") else str(platform)
        if domain in hass.config.components:
            available.append(platform)
            continue
        try:
            from homeassistant.setup import async_setup_component

            if bool(await async_setup_component(hass, domain, {})):
                available.append(platform)
            else:
                _LOGGER.info(
                    "Home Assistant's %s component is not available; its optional platform is skipped",
                    domain,
                )
        except Exception:  # noqa: BLE001 - minimal cores lack the http/auth stack
            _LOGGER.info(
                "Home Assistant's %s component could not be set up; its optional platform is skipped",
                domain,
            )
    return tuple(available)


async def async_setup_entry(hass: HomeAssistant, entry: IdmConfigEntry) -> None:
    integration = await async_get_integration(hass, DOMAIN)
    await async_note_release(hass, entry, str(integration.manifest.get("version") or "") or None)
    versions = await async_runtime_versions(integration.manifest.get("version"))
    _LOGGER.info(
        "Setting up %s v%s (idm-heatpump-api v%s, modbus-connection v%s, tmodbus v%s)",
        NAME,
        versions.integration,
        versions.api,
        versions.modbus_connection,
        versions.tmodbus,
    )
    # The vendor error-code database loads lazily inside the API; warm it in
    # an executor so the first error-code state write never blocks the loop.
    await hass.async_add_executor_job(warm_error_code_database)

    host = str(entry.data[CONF_HOST])
    port = int(entry.data.get(CONF_PORT, 502))
    slave_id = int(entry.data.get(CONF_SLAVE_ID, DEFAULT_SLAVE_ID))
    scan_interval = int(entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))
    circuits = entry.options.get(CONF_HEATING_CIRCUITS, ["a"])
    zone_count = int(entry.options.get(CONF_ZONE_COUNT, 0))
    zone_rooms = normalize_zone_rooms(entry.options.get(CONF_ZONE_ROOMS, {}))
    hide_unused = entry.options.get(CONF_HIDE_UNUSED, DEFAULT_HIDE_UNUSED)
    short_cycle_minutes = int(entry.options.get(CONF_SHORT_CYCLE_MINUTES, DEFAULT_SHORT_CYCLE_MINUTES))
    device_hierarchy_enabled = bool(entry.options.get(CONF_DEVICE_HIERARCHY, DEFAULT_DEVICE_HIERARCHY))
    enable_cascade = entry.options.get(CONF_ENABLE_CASCADE, DEFAULT_ENABLE_CASCADE)
    web_pin = str(entry.data.get(CONF_WEB_PIN, "")).strip() or None
    web_host = str(entry.data.get(CONF_WEB_HOST, "")).strip() or host
    web_enabled = bool(entry.options.get(CONF_WEB_ENABLED, DEFAULT_WEB_ENABLED))
    web_scan_interval = int(entry.options.get(CONF_WEB_SCAN_INTERVAL, DEFAULT_WEB_SCAN_INTERVAL))
    stored_web_variant = entry.data.get(CONF_DETECTED_WEB_VARIANT)
    if stored_web_variant not in ("nav10", "nav20"):
        stored_web_variant = None
    room_temp_forwarding_enabled = bool(entry.options.get(CONF_ROOM_TEMP_FORWARDING, DEFAULT_ROOM_TEMP_FORWARDING))
    room_temp_forwarding_entities = entry.options.get(CONF_ROOM_TEMP_FORWARDING_ENTITIES, {})
    room_temp_forwarding_interval = int(
        entry.options.get(CONF_ROOM_TEMP_FORWARDING_INTERVAL, DEFAULT_ROOM_TEMP_FORWARDING_INTERVAL)
    )
    room_temp_forwarding_tolerance = float(
        entry.options.get(CONF_ROOM_TEMP_FORWARDING_TOLERANCE, DEFAULT_ROOM_TEMP_FORWARDING_TOLERANCE)
    )
    humidity_forwarding_enabled = bool(entry.options.get(CONF_HUMIDITY_FORWARDING, DEFAULT_HUMIDITY_FORWARDING))
    humidity_forwarding_entity = str(entry.options.get(CONF_HUMIDITY_FORWARDING_ENTITY, "")).strip()
    humidity_forwarding_interval = int(
        entry.options.get(CONF_HUMIDITY_FORWARDING_INTERVAL, DEFAULT_HUMIDITY_FORWARDING_INTERVAL)
    )
    humidity_forwarding_tolerance = float(
        entry.options.get(CONF_HUMIDITY_FORWARDING_TOLERANCE, DEFAULT_HUMIDITY_FORWARDING_TOLERANCE)
    )
    storage_temp_forwarding_enabled = bool(
        entry.options.get(CONF_STORAGE_TEMP_FORWARDING, DEFAULT_STORAGE_TEMP_FORWARDING)
    )
    storage_temp_forwarding_entities = entry.options.get(CONF_STORAGE_TEMP_FORWARDING_ENTITIES, {})
    storage_temp_forwarding_interval = int(
        entry.options.get(CONF_STORAGE_TEMP_FORWARDING_INTERVAL, DEFAULT_STORAGE_TEMP_FORWARDING_INTERVAL)
    )
    storage_temp_forwarding_tolerance = float(
        entry.options.get(CONF_STORAGE_TEMP_FORWARDING_TOLERANCE, DEFAULT_STORAGE_TEMP_FORWARDING_TOLERANCE)
    )
    external_power_forwarding_enabled = bool(
        entry.options.get(CONF_EXTERNAL_POWER_FORWARDING, DEFAULT_EXTERNAL_POWER_FORWARDING)
    )
    external_power_forwarding_entities = entry.options.get(CONF_EXTERNAL_POWER_FORWARDING_ENTITIES, {})
    external_power_battery_sign = str(
        entry.options.get(CONF_EXTERNAL_POWER_BATTERY_SIGN, DEFAULT_EXTERNAL_POWER_BATTERY_SIGN)
    )
    external_power_grid_sign = str(entry.options.get(CONF_EXTERNAL_POWER_GRID_SIGN, DEFAULT_EXTERNAL_POWER_GRID_SIGN))
    energy_manager_enabled = bool(entry.options.get(CONF_ENERGY_MANAGER, DEFAULT_ENERGY_MANAGER))
    energy_manager_exclusive = bool(entry.options.get(CONF_ENERGY_MANAGER_EXCLUSIVE, DEFAULT_ENERGY_MANAGER_EXCLUSIVE))
    knx_bridge_enabled = bool(entry.options.get(CONF_KNX_BRIDGE, DEFAULT_KNX_BRIDGE))
    knx_base_address = str(entry.options.get(CONF_KNX_BASE_ADDRESS, DEFAULT_KNX_BASE_ADDRESS)).strip()
    knx_send = bool(entry.options.get(CONF_KNX_SEND, DEFAULT_KNX_SEND))
    knx_receive = bool(entry.options.get(CONF_KNX_RECEIVE, DEFAULT_KNX_RECEIVE))
    knx_respond_to_read = bool(entry.options.get(CONF_KNX_RESPOND_TO_READ, DEFAULT_KNX_RESPOND_TO_READ))
    knx_groups = tuple(str(group) for group in (entry.options.get(CONF_KNX_GROUPS) or OBJECT_GROUPS))
    knx_overrides = entry.options.get(CONF_KNX_OVERRIDES) or {}
    knx_resend_interval = int(entry.options.get(CONF_KNX_RESEND_INTERVAL, DEFAULT_KNX_RESEND_INTERVAL))
    knx_tolerance = float(entry.options.get(CONF_KNX_TOLERANCE, DEFAULT_KNX_TOLERANCE))
    modbus_timeout = float(entry.options.get(CONF_MODBUS_TIMEOUT, DEFAULT_MODBUS_TIMEOUT))
    modbus_max_retries = int(entry.options.get(CONF_MODBUS_MAX_RETRIES, DEFAULT_MODBUS_MAX_RETRIES))
    modbus_message_spacing = float(entry.options.get(CONF_MODBUS_MESSAGE_SPACING, DEFAULT_MODBUS_MESSAGE_SPACING))
    modbus_connect_delay = float(entry.options.get(CONF_MODBUS_CONNECT_DELAY, DEFAULT_MODBUS_CONNECT_DELAY))
    polling_jitter = int(entry.options.get(CONF_POLLING_JITTER, DEFAULT_POLLING_JITTER))
    write_cooldown = float(entry.options.get(CONF_WRITE_COOLDOWN, DEFAULT_WRITE_COOLDOWN))
    eeprom_write_interval = float(entry.options.get(CONF_EEPROM_WRITE_INTERVAL, DEFAULT_EEPROM_WRITE_INTERVAL))
    smart_features_enabled = entry.options.get(CONF_FEATURE_PROFILE, DEFAULT_FEATURE_PROFILE) == FEATURE_PROFILE_SMART
    # The plant write protection refuses every write this integration would
    # otherwise make; the coordinator refuses them at the write path and the
    # setup below never starts an automatic writer.
    write_protection = bool(entry.options.get(CONF_WRITE_PROTECTION, DEFAULT_WRITE_PROTECTION))

    # The connection mode decides which data paths this entry may use. An
    # explicit selection wins; ``auto`` keeps the historical behaviour,
    # including the web-only fallback the setup flow may have persisted.
    connection_mode = resolve_connection_mode(entry.options, entry.data)
    web_paths_allowed = connection_mode in (CONNECTION_MODE_AUTO, CONNECTION_MODE_MODBUS_WEB)
    # ``web_enabled`` is the effective web-supplement decision: the toggle
    # alone is not enough when the connection mode excludes the web path.
    web_enabled = web_enabled and web_paths_allowed

    if web_pin_configured(web_pin):
        ir.async_delete_issue(hass, DOMAIN, scoped_issue_id(entry.entry_id, "web_pin_missing"))
    elif web_enabled:
        ir.async_create_issue(
            hass,
            DOMAIN,
            scoped_issue_id(entry.entry_id, "web_pin_missing"),
            config_entry_id=entry.entry_id,
            is_fixable=True,
            severity=ir.IssueSeverity.WARNING,
            translation_key="web_pin_missing",
            data={"entry_id": entry.entry_id},
            translation_placeholders={"name": entry.title},
        )
    else:
        ir.async_delete_issue(hass, DOMAIN, scoped_issue_id(entry.entry_id, "web_pin_missing"))

    if connection_mode == CONNECTION_MODE_WEB_ONLY:
        await _async_setup_web_only_entry(
            hass,
            entry,
            host,
            port,
            slave_id,
            scan_interval,
            web_pin,
            web_host,
            web_scan_interval,
            device_hierarchy_enabled,
            circuits=circuits,
            zone_count=zone_count,
            zone_rooms=zone_rooms,
            enable_cascade=enable_cascade,
        )
        return

    # Use the library via the adapter (migration Option B). Home Assistant
    # shares one Modbus socket between entries and integrations; the entry
    # claims that connection when available and keeps its own private socket
    # otherwise (unloadable modbus component, conflicting link settings).
    endpoint = ModbusTcpEndpoint(
        host=host,
        port=port,
        slave_id=slave_id,
        timeout=modbus_timeout,
        retries=modbus_max_retries,
        message_spacing=modbus_message_spacing,
        connect_delay=modbus_connect_delay,
    )
    shared_transport = await create_shared_modbus_transport(hass, entry, endpoint)
    base_transport: HaModbusTransport = shared_transport or ModbusConnectionTransport(endpoint)
    # Passive request-level timing around whichever transport serves this
    # entry (shared claim or private socket).  The wrapper performs no I/O of
    # its own; it only observes request durations and outcomes for the
    # communication diagnostics and the diagnostics export (0.27/WP1).
    metrics_transport = RequestMetricsTransport(base_transport)
    client = get_idm_client(
        host=host,
        port=port,
        slave_id=slave_id,
        timeout=modbus_timeout,
        max_retries=modbus_max_retries,
        message_spacing=modbus_message_spacing,
        connect_delay=modbus_connect_delay,
        transport=metrics_transport,
    )
    # Apply the per-entry EEPROM write interval (power-user override; default
    # stays 60s to protect the EEPROM's limited write cycles).
    try:
        client.eeprom_write_interval = eeprom_write_interval
    except (AttributeError, ValueError) as err:  # older API without the setter
        _LOGGER.debug("Could not apply eeprom_write_interval=%.1f: %s", eeprom_write_interval, err)

    try:
        await client.connect()
    except Exception as err:
        issue_id = classify_communication_error(err)
        friendly_error = friendly_communication_error(issue_id, host, port, err)
        try:
            await client.disconnect()
        except Exception:
            _LOGGER.warning("Failed to clean up client for %s:%d", host, port, exc_info=True)
        _LOGGER.error("%s", friendly_error)
        _LOGGER.debug("Technical IDM Modbus setup error", exc_info=True)
        # Home Assistant retries a NotReady entry with exponential backoff
        # (up to ~30 minutes). The recovery watchdog probes the endpoint in
        # the background and reloads the entry as soon as it answers again,
        # so a transient outage heals itself instead of leaving a stale
        # repair card.
        from .recovery_watchdog import ensure_recovery_watchdog

        ensure_recovery_watchdog(hass)
        raise ConfigEntryNotReady(friendly_error) from err

    try:
        model_name, firmware_version, detected_model_info = await _detect_model_info(client)
        _LOGGER.info(
            "IDM Modbus model detection result: model=%s firmware=%s model_info=%s",
            model_name,
            firmware_version or "unknown",
            "available" if detected_model_info is not None else "unavailable",
        )

        client_model_info = getattr(client, "model_info", None)
        detection = DetectionResult(
            model_name=model_name,
            firmware_version=firmware_version,
            model_info=detected_model_info,
            client_model_info=client_model_info if isinstance(client_model_info, IdmModelInfo) else None,
        )
        stored_detection = StoredDetection.from_entry_data(entry.data)
        override_model_name = resolved_model_override(entry.data)
        plant = plant_shape(circuits, zone_count, enable_cascade)

        # The web read is the only I/O in the middle of the decision, so the
        # plan for it is computed first and its answer handed back below.
        web_plan = plan_web_read(detection, stored_detection, override_model_name)
        web_supplement = None
        if web_enabled and web_pin_configured(web_pin):
            try:
                web_supplement = await async_read_web_supplement(
                    web_host,
                    web_pin,
                    model_hint=web_plan.model_hint,
                    preferred_variant=web_plan.preferred_variant,
                    allow_variant_fallback=web_plan.allow_variant_fallback,
                    hass=hass,
                    # Setup must not wait on the optional supplement; the poll
                    # loop finishes detection later.
                    read_timeout=WEB_SETUP_READ_TIMEOUT,
                )
            except IdmWebAuthenticationFailed:
                _LOGGER.warning(
                    "IDM Navigator web PIN was rejected by %s during setup. "
                    "Modbus setup continues; update or clear the PIN in reconfigure",
                    web_host,
                )
            except Exception as err:
                issue_id = classify_web_error(err)
                _LOGGER.warning(
                    "%s; Modbus setup continues",
                    friendly_web_error(issue_id, web_host),
                )
                _LOGGER.debug("Technical initial Navigator web error", exc_info=True)

        resolution = resolve_model(
            detection,
            stored_detection,
            web_supplement,
            override_model_name,
            plant,
        )
        for level, message, args in resolution.log_lines:
            _LOGGER.log(level, message, *args)
        model_name = resolution.model_name
        firmware_version = resolution.firmware_version
        detected_model_info = resolution.model_info
        # The solar-thermal option is the user's statement about the plant and
        # outranks every detection source, so it is applied to the final
        # resolution before anything consumes it.
        if not entry.options.get(CONF_SOLAR_THERMAL, DEFAULT_SOLAR_THERMAL):
            detected_model_info = without_solar(detected_model_info)
        runtime_web_variant = (
            resolution.data_updates.get(CONF_DETECTED_WEB_VARIANT)
            or getattr(web_supplement, "web_variant", None)
            or web_plan.preferred_variant
        )

        if resolution.data_updates or resolution.data_removals:
            updated_data = {**entry.data, **resolution.data_updates}
            for key in resolution.data_removals:
                updated_data.pop(key, None)
            hass.config_entries.async_update_entry(entry, data=updated_data)

        sensor_descs = get_all_sensor_descriptions(
            circuits, zone_count, zone_rooms, enable_cascade, detected_model_info
        )
        binary_descs = get_all_binary_sensor_descriptions(
            circuits, zone_count, zone_rooms, enable_cascade, detected_model_info
        )
        number_descs = get_all_number_descriptions(
            circuits, zone_count, zone_rooms, enable_cascade, detected_model_info
        )
        select_descs = get_all_select_descriptions(
            circuits, zone_count, zone_rooms, enable_cascade, detected_model_info
        )
        switch_descs = get_all_switch_descriptions(
            circuits, zone_count, zone_rooms, enable_cascade, detected_model_info
        )

        coordinator = IdmCoordinator(
            hass=hass,
            config_entry=entry,
            client=client,
            scan_interval=timedelta(seconds=scan_interval),
            sensor_descriptions=sensor_descs,
            binary_sensor_descriptions=binary_descs,
            number_descriptions=number_descs,
            select_descriptions=select_descs,
            switch_descriptions=switch_descs,
            hide_unused=hide_unused,
            model_name=model_name,
            firmware_version=firmware_version,
            model_info=detected_model_info,
            web_pin=web_pin if web_enabled else None,
            web_host=web_host,
            web_supplement=web_supplement,
            web_variant=runtime_web_variant,
            web_differential_circuits=_web_detected_differential_circuits(web_supplement),
            device_hierarchy_enabled=device_hierarchy_enabled,
            polling_jitter_percent=polling_jitter,
            write_cooldown_seconds=write_cooldown,
            write_protection=write_protection,
        )
        coordinator.setup_registers(
            circuits,
            zone_count,
            zone_rooms,
            enable_cascade,
            model_info=detected_model_info,
            descriptions=sensor_descs + binary_descs + number_descs + select_descs + switch_descs,
        )
        coordinator.attach_plant_events(PlantEventTracker(hass, entry.entry_id, coordinator.get_register))
        await _async_attach_plant_history(hass, entry, coordinator, float(scan_interval))
        await _async_attach_maintenance(hass, entry, coordinator)

        await _async_attach_config_guard(hass, entry, coordinator)

        operation_analysis = None
        energy_statistics = None
        predictive_advisor = None
        advisor_analytics = None
        advisor_engine = None
        if smart_features_enabled:
            operation_analysis = OperationAnalysis(
                hass,
                entry.entry_id,
                coordinator.get_register,
                short_cycle_minutes=short_cycle_minutes,
                expected_poll_interval=float(scan_interval),
                cycling_starts_per_hour=int(
                    entry.options.get(CONF_CYCLING_STARTS_PER_HOUR, DEFAULT_CYCLING_STARTS_PER_HOUR)
                ),
                cycling_critical_run_minutes=int(
                    entry.options.get(CONF_CYCLING_CRITICAL_RUN_MINUTES, DEFAULT_CYCLING_CRITICAL_RUN_MINUTES)
                ),
                cycling_starts_per_day=int(
                    entry.options.get(CONF_CYCLING_STARTS_PER_DAY, DEFAULT_CYCLING_STARTS_PER_DAY)
                ),
                season_start_month=int(entry.options.get(CONF_SEASON_START_MONTH, DEFAULT_SEASON_START_MONTH)),
            )
            await operation_analysis.async_load()
            coordinator.attach_operation_analysis(operation_analysis)
            energy_statistics = EnergyStatistics(
                hass,
                entry.entry_id,
                float(scan_interval),
                price_per_kwh=float(entry.options.get(CONF_ENERGY_PRICE, DEFAULT_ENERGY_PRICE)),
                price_source=str(entry.options.get(CONF_DYNAMIC_PRICE_ENTITY, "")).strip() or None,
                co2_g_per_kwh=float(entry.options.get(CONF_ENERGY_CO2_FACTOR, DEFAULT_ENERGY_CO2_FACTOR)),
                season_start_month=int(entry.options.get(CONF_SEASON_START_MONTH, DEFAULT_SEASON_START_MONTH)),
                min_period_energy_kwh=float(
                    entry.options.get(CONF_ENERGY_MIN_PERIOD_KWH, DEFAULT_ENERGY_MIN_PERIOD_KWH)
                ),
                reference_heater=_reference_heater_from_options(entry.options),
                pv_source=(
                    external_power_forwarding_entities.get("pv_production")
                    if isinstance(external_power_forwarding_entities, dict)
                    else None
                ),
                electric_power_source=str(entry.options.get(CONF_ENERGY_ELECTRIC_POWER_SOURCE, "")).strip() or None,
            )
            await energy_statistics.async_load()
            coordinator.attach_energy_statistics(energy_statistics)
            # The predictive advisor is strictly read-only (see
            # docs/dev/predictive-advisor-roadmap.md): it observes snapshots,
            # manages recommendations and fires events, and never writes.
            # On by default within the Smart profile; the options toggle
            # removes it completely, entities included. The one-time
            # what's-new notice points upgrade users at the feature.
            if bool(entry.options.get(CONF_PREDICTIVE_ADVISOR, DEFAULT_PREDICTIVE_ADVISOR)):
                predictive_advisor = PredictiveAdvisor(coordinator)
                await async_ensure_analysis(hass, entry, coordinator)
                await predictive_advisor.async_load()
                coordinator.register_required_registers("predictive_advisor", predictive_advisor.required_registers)
                entry.async_on_unload(coordinator.async_add_listener(predictive_advisor.observe))
                predictive_advisor.observe()
                # Producers (phases 2-9): analytics models plus the engine
                # that turns them, the web demand reason and external
                # forecasts into recommendations. Still strictly read-only.
                advisor_analytics = AdvisorAnalytics(hass, entry.entry_id)
                await advisor_analytics.async_load()
                if energy_statistics is not None:
                    # The building model's heating limit feeds the plant-specific
                    # degree days (attributes of the two degree-day sensors).
                    energy_statistics.heating_limit_provider = advisor_analytics.heating_limit_c
                advisor_engine = AdvisorEngine(
                    hass,
                    coordinator,
                    predictive_advisor,
                    advisor_analytics,
                    circuits=tuple(str(circuit).lower() for circuit in circuits),
                    weather_entity=str(entry.options.get(CONF_WEATHER_ENTITY, DEFAULT_WEATHER_ENTITY)).strip() or None,
                    pv_forecast_entity=str(entry.options.get(CONF_ADVISOR_PV_FORECAST_ENTITY, "")).strip() or None,
                    price_entity=str(entry.options.get(CONF_DYNAMIC_PRICE_ENTITY, "")).strip() or None,
                    room_temp_entities=dict(
                        entry.options.get(CONF_ADVISOR_ROOM_TEMP_ENTITIES, {})
                        if isinstance(entry.options.get(CONF_ADVISOR_ROOM_TEMP_ENTITIES, {}), dict)
                        else {}
                    ),
                )
                entry.async_on_unload(coordinator.async_add_listener(advisor_engine.observe))
                advisor_engine.observe()

        comfort_scheduler = None
        comfort_schedulers: list[ComfortScheduler] = []
        if (
            smart_features_enabled
            and bool(entry.options.get(CONF_COMFORT_SCHEDULE, DEFAULT_COMFORT_SCHEDULE))
            and bool(
                entry.options.get(
                    CONF_COMFORT_SCHEDULE_EXCLUSIVE,
                    DEFAULT_COMFORT_SCHEDULE_EXCLUSIVE,
                )
            )
        ):
            configured_circuits = {str(c).lower() for c in circuits}
            try:
                windows = parse_schedule_rows(str(entry.options.get(CONF_COMFORT_WINDOWS, "")), configured_circuits)
            except ValueError:
                _LOGGER.warning("Ignoring invalid IDM comfort windows saved in the config entry")
                windows = []
            schedules = (
                [
                    (circuit, [window for window in windows if window.circuit == circuit])
                    for circuit in sorted({w.circuit for w in windows})
                ]
                if windows
                else [(str(entry.options.get(CONF_COMFORT_SCHEDULE_CIRCUIT, DEFAULT_COMFORT_SCHEDULE_CIRCUIT)), [])]
            )
            for circuit, circuit_windows in schedules:
                scheduler = ComfortScheduler(
                    hass,
                    coordinator,
                    circuit,
                    str(entry.options.get(CONF_COMFORT_SCHEDULE_START, DEFAULT_COMFORT_SCHEDULE_START)),
                    str(entry.options.get(CONF_COMFORT_SCHEDULE_END, DEFAULT_COMFORT_SCHEDULE_END)),
                    float(entry.options.get(CONF_COMFORT_SCHEDULE_TARGET, DEFAULT_COMFORT_SCHEDULE_TARGET)),
                    windows=circuit_windows or None,
                )
                if coordinator.get_register(scheduler.register_name) is not None:
                    comfort_schedulers.append(scheduler)
            comfort_scheduler = comfort_schedulers[0] if comfort_schedulers else None

        # Controller time programs (read-only, Navigator 10 web): the
        # observer is created before the platforms are forwarded. Its first
        # read runs on the first per-minute tick — the web client pool that
        # the read needs is filled by the web poll loop, which starts after
        # the platforms — and the calendar and level-sensor platforms add
        # their entities through the observer's factories once it succeeds.
        time_program_observer: TimeProgramObserver | None = None
        if (
            entry.options.get(CONF_WEB_TIME_PROGRAMS, DEFAULT_WEB_TIME_PROGRAMS) is True
            and web_enabled
            and web_pin_configured(web_pin)
        ):
            time_program_observer = TimeProgramObserver(hass, entry, coordinator)

        # Optional platforms (the Assist agent's conversation platform) join
        # only when their host component could actually be loaded. The
        # calendar platform is additionally gated per entry on the
        # time-program option and the calendar option — the calendars are
        # their own switch so they never appear uninvited in the Home
        # Assistant calendar panel.
        calendars_enabled = (
            entry.options.get(CONF_WEB_TIME_PROGRAM_CALENDARS, DEFAULT_WEB_TIME_PROGRAM_CALENDARS) is True
        )
        platforms: tuple[Platform, ...] = (
            *PLATFORMS,
            *(
                platform
                for platform in await _async_optional_platforms(hass)
                if platform is not Platform.CALENDAR or (time_program_observer is not None and calendars_enabled)
            ),
        )

        entry.runtime_data = IdmHeatpumpData(
            coordinator=coordinator,
            client=client,
            operation_analysis=operation_analysis,
            energy_statistics=energy_statistics,
            predictive_advisor=predictive_advisor,
            advisor_analytics=advisor_analytics,
            advisor_engine=advisor_engine,
            comfort_scheduler=comfort_scheduler,
            comfort_schedulers=tuple(comfort_schedulers),
            loaded_platforms=(),
            time_program_observer=time_program_observer,
        )
        if time_program_observer is not None:
            # After ``runtime_data`` exists: the shared per-minute scheduler
            # rides on it, and telemetry or firmware checks must reuse this
            # one instead of creating a second timer.
            entry.async_on_unload(entry_cloud_scheduler(hass, entry).subscribe(time_program_observer.async_tick))
            entry.async_on_unload(time_program_observer.release)
        for scheduler in comfort_schedulers:
            if write_protection:
                # Write protection: the scheduler objects exist for the
                # runtime data, but their evaluating/writing loop never
                # starts. A setpoint a comfort window raised before the
                # protection was switched on is still given back — the one
                # write the protection allows — so the controller does not
                # keep a scheduled value until the option is switched off.
                try:
                    await scheduler.async_restore_under_protection()
                except Exception as err:  # noqa: BLE001 - a failed restoration is retried on the next setup; setup must not fail
                    _LOGGER.warning(
                        "IDM comfort schedule for heating circuit %s could not give back its setpoint "
                        "under the write protection (%s); it is retried on the next reload",
                        scheduler._circuit,
                        type(err).__name__,
                    )
                continue
            scheduler.start()

        from .const import CONF_FIRMWARE_CHECK, CONF_TELEMETRY

        if entry.options.get(CONF_FIRMWARE_CHECK) is True:
            entry.runtime_data.firmware = FirmwareObservations(hass, entry, coordinator)

        if entry.options.get(CONF_TELEMETRY) is True:
            entry.runtime_data.telemetry = Telemetry(hass, entry, coordinator, versions.integration)

        # The room temperature forwarder object has to exist before the
        # platforms are set up: the switch platform builds the master and
        # per-source switches from ``entry.runtime_data.room_temp_forwarder``
        # during its own setup. Building it after the platforms (as 0.28.3
        # did) left the switches out of every real setup, because the
        # platform had already run with no forwarder to read. Only the object
        # is created here; its loop starts below, after the first refresh.
        room_temp_forwarder: RoomTempForwarder | None = None
        if room_temp_forwarding_enabled and isinstance(room_temp_forwarding_entities, dict):
            # Both storage shapes are accepted: the legacy single entity id
            # per circuit and the multi-source list (averaged per circuit).
            room_sources: dict[str, str | list[str]] = {
                str(circuit): normalize_sources(entity_id)
                for circuit, entity_id in room_temp_forwarding_entities.items()
                if normalize_sources(entity_id)
            }
            if room_sources:
                room_temp_forwarder = RoomTempForwarder(
                    hass,
                    coordinator,
                    RoomTempForwardingConfig(
                        entities=room_sources,
                        interval=room_temp_forwarding_interval,
                        tolerance=room_temp_forwarding_tolerance,
                        offsets=offsets_from_options(entry.options),
                        season=season_window_from_options(entry.options),
                    ),
                    persist_key=f"{DOMAIN}.room_forwarding.{entry.entry_id}",
                )
                # Load the persisted switch states before the platforms are
                # set up so the control entities render the restored state.
                await room_temp_forwarder.async_load_controls()
                entry.runtime_data.room_temp_forwarder = room_temp_forwarder

        await coordinator.async_config_entry_first_refresh()
        # Pending restoration belongs to the entry even when the Smart profile or its buttons are disabled.
        await async_get_dhw_boost_manager(coordinator)
        if coordinator.config_guard_data is not None:
            coordinator._evaluate_config_drift(coordinator.config_guard_data)
        precreate_main_device(hass, coordinator)
        entry.runtime_data.loaded_platforms = platforms
        await hass.config_entries.async_forward_entry_setups(entry, platforms)
        cleanup_removed_technician_entities(hass, coordinator)
        cleanup_disabled_feature_entities(hass, coordinator)
        cleanup_stale_model_entities(hass, coordinator)
        cleanup_deconfigured_heating_circuit_entities(hass, coordinator)
        shorten_legacy_differential_entity_ids(hass, coordinator)
        cleanup_stale_web_sensor_entities(hass, coordinator)
        cleanup_stale_hierarchy_devices(hass, coordinator)

        # Activate entity-aware polling after platforms have created registry
        # entries. Idempotent — subsequent calls from operation_entities.py are no-ops.
        ensure_entity_aware_polling(coordinator)

        await _async_start_entry_telemetry(entry)

        if advisor_engine is not None:
            entry.runtime_data.advisor_forecast_task = _create_entry_background_task(
                hass,
                entry,
                advisor_forecast_loop(advisor_engine, 3 * 3600.0),
                name=f"{DOMAIN}_advisor_forecast_{entry.entry_id}",
            )
        if web_enabled and web_pin_configured(web_pin):
            entry.runtime_data.web_task = _create_entry_background_task(
                hass,
                entry,
                _web_poll_loop(coordinator, web_scan_interval),
                name=f"{DOMAIN}_web_poll_{entry.entry_id}",
            )

        if room_temp_forwarder is not None and not write_protection:
            # Write protection: the forwarder object stays (the runtime
            # switches render its restored state), but its GLT write loop
            # never starts.
            entry.runtime_data.room_temp_forwarding_task = _create_entry_background_task(
                hass,
                entry,
                room_temp_forwarder.async_run(),
                name=f"{DOMAIN}_room_temp_{entry.entry_id}",
            )

        if humidity_forwarding_enabled and humidity_forwarding_entity and not write_protection:
            # Write protection: the humidity forwarder never starts.
            humidity_forwarder = HumidityForwarder(
                hass,
                coordinator,
                HumidityForwardingConfig(
                    entity_id=humidity_forwarding_entity,
                    interval=humidity_forwarding_interval,
                    tolerance=humidity_forwarding_tolerance,
                ),
            )
            entry.runtime_data.humidity_forwarding_task = _create_entry_background_task(
                hass,
                entry,
                humidity_forwarder.async_run(),
                name=f"{DOMAIN}_humidity_{entry.entry_id}",
            )

        if (
            storage_temp_forwarding_enabled
            and isinstance(storage_temp_forwarding_entities, dict)
            and not write_protection
        ):
            # Write protection: the storage-temperature forwarder never starts.
            storage_forwarding_entities: dict[str, str | list[str]] = {
                str(key): str(entity_id)
                for key, entity_id in storage_temp_forwarding_entities.items()
                if str(entity_id).strip()
            }
            if storage_forwarding_entities:
                storage_forwarder = RoomTempForwarder(
                    hass,
                    coordinator,
                    RoomTempForwardingConfig(
                        entities=storage_forwarding_entities,
                        interval=storage_temp_forwarding_interval,
                        tolerance=storage_temp_forwarding_tolerance,
                    ),
                    register_for_key=register_for_storage_temp_key,
                    key_label="storage key",
                    value_label="storage temperature",
                )
                entry.runtime_data.storage_temp_forwarding_task = _create_entry_background_task(
                    hass,
                    entry,
                    storage_forwarder.async_run(),
                    name=f"{DOMAIN}_storage_temp_{entry.entry_id}",
                )
        if (
            external_power_forwarding_enabled
            and isinstance(external_power_forwarding_entities, dict)
            and not write_protection
        ):
            # Write protection: the external power (PV/house/battery) forwarder never starts.
            forwarding_entities = {
                str(name): str(entity_id)
                for name, entity_id in external_power_forwarding_entities.items()
                if str(entity_id).strip()
            }
            if forwarding_entities:
                external_forwarder = ExternalPowerForwarder(
                    hass,
                    coordinator,
                    ExternalPowerForwardingConfig(
                        entities=forwarding_entities,
                        battery_sign=external_power_battery_sign,
                        grid_sign=external_power_grid_sign,
                        pv_zero_workaround=bool(
                            entry.options.get(
                                CONF_EXTERNAL_POWER_PV_ZERO_WORKAROUND, DEFAULT_EXTERNAL_POWER_PV_ZERO_WORKAROUND
                            )
                        ),
                    ),
                )
                entry.runtime_data.external_power_forwarding_task = _create_entry_background_task(
                    hass,
                    entry,
                    external_forwarder.async_run(),
                    name=f"{DOMAIN}_external_power_{entry.entry_id}",
                )

        # The energy manager consumes the same explicitly selected source
        # entities as the GLT forwarder. It never writes those GLT registers;
        # its only automatic action is the transactional DHW boost path.
        if (
            smart_features_enabled
            and energy_manager_enabled
            and energy_manager_exclusive
            and isinstance(external_power_forwarding_entities, dict)
        ):
            energy_sources = {
                str(name): str(entity_id)
                for name, entity_id in external_power_forwarding_entities.items()
                if str(entity_id).strip()
            }
            if energy_sources:
                energy_manager = EnergyManager(
                    hass,
                    coordinator,
                    EnergyManagerConfig(
                        sources=energy_sources,
                        minimum_surplus_kw=float(
                            entry.options.get(CONF_ENERGY_MANAGER_MIN_SURPLUS, DEFAULT_ENERGY_MANAGER_MIN_SURPLUS)
                        ),
                        minimum_battery_soc=float(
                            entry.options.get(CONF_ENERGY_MANAGER_MIN_SOC, DEFAULT_ENERGY_MANAGER_MIN_SOC)
                        ),
                        target_temperature=int(
                            entry.options.get(CONF_ENERGY_MANAGER_TARGET, DEFAULT_ENERGY_MANAGER_TARGET)
                        ),
                        timeout_minutes=int(
                            entry.options.get(CONF_ENERGY_MANAGER_TIMEOUT, DEFAULT_ENERGY_MANAGER_TIMEOUT)
                        ),
                        cooldown_minutes=int(
                            entry.options.get(CONF_ENERGY_MANAGER_COOLDOWN, DEFAULT_ENERGY_MANAGER_COOLDOWN)
                        ),
                    ),
                )
                entry.runtime_data.energy_manager = energy_manager
                # Write protection: the manager object stays reachable for the
                # teardown, but its DHW-boost automation never starts.
                if not write_protection:
                    energy_manager.start()

        if knx_bridge_enabled and (knx_send or knx_receive):
            bridge = KnxBridge(
                hass,
                coordinator,
                KnxBridgeConfig(
                    base_address=knx_base_address,
                    send_enabled=knx_send,
                    # Write protection: serving register values to the bus is
                    # read-only and keeps working, but bus commands must not
                    # reach the plant, so the receive path is not subscribed.
                    receive_enabled=knx_receive and not write_protection,
                    respond_to_read=knx_respond_to_read,
                    groups=knx_groups,
                    overrides=dict(knx_overrides) if isinstance(knx_overrides, Mapping) else {},
                    resend_interval=knx_resend_interval,
                    tolerance=knx_tolerance,
                    write_cooldown=write_cooldown,
                    eeprom_write_interval=eeprom_write_interval,
                ),
                entry_id=entry.entry_id,
            )
            # Store it before starting: async_start registers register demand
            # and event listeners as it goes, so a bridge that fails halfway
            # still has to be reachable for the teardown below to stop it.
            entry.runtime_data.knx_bridge = bridge
            try:
                await bridge.async_start()
            except InvalidGroupAddressError as err:
                entry.runtime_data.knx_bridge = None
                await bridge.async_stop()
                _LOGGER.error(
                    "KNX bridge for %s not started: %s",
                    entry.title,
                    err,
                )

        from .bridge_api import BridgeLimit

        manager = BridgeLimit(hass, entry)
        # Write protection: the command listener stays off (no new limit can
        # be leased), while the recovery below still releases a limit this
        # integration leased earlier — that release is a restoration write.
        await manager.start(control=not write_protection)
        entry.runtime_data.bridge_limit = manager
        from .advisor_simulation import selected

        if entry.options.get("optimizer_sources") and selected(entry.options) != "off":
            from .optimizer import Optimizer

            observer = Optimizer(hass, entry)
            entry.runtime_data.optimizer = observer
            try:
                await observer.start()
            except Exception:  # noqa: BLE001 - optional panel cannot prevent setup
                await observer.stop()
                entry.runtime_data.optimizer = None
                _LOGGER.warning("Unable to start optimizer")

    except Exception:
        # Everything after async_forward_entry_setups can still fail — the KNX
        # bridge raising something other than InvalidGroupAddressError, a
        # malformed option reaching int()/float(). Home Assistant then marks the
        # entry failed, but the platforms stay registered against a coordinator
        # whose client this handler is about to close, leaving the user a wall
        # of unavailable entities and a connection error on every poll. Take the
        # platforms and the background tasks down before re-raising.
        await _async_teardown_partial_setup(hass, entry)
        try:
            await client.disconnect()
        except Exception:
            _LOGGER.warning("Failed to clean up client for %s:%d", host, port, exc_info=True)
        raise

    _register_update_listener(entry)

    return


async def _async_teardown_partial_setup(hass: HomeAssistant, entry: IdmConfigEntry) -> None:
    """Undo whatever a failed ``async_setup_entry`` had already brought up.

    Best-effort throughout: this runs while an exception is propagating, so a
    secondary failure here must not replace the original one.
    """
    runtime = getattr(entry, "runtime_data", None)
    if runtime is None:
        return

    manager = getattr(runtime, "bridge_limit", None)
    if manager is not None:
        try:
            if not await manager.stop():
                _LOGGER.error("Bridge limit release unconfirmed during setup cleanup")
        except Exception:
            _LOGGER.exception("Error stopping the bridge listener during setup cleanup")

    bridge = getattr(runtime, "knx_bridge", None)
    if bridge is not None:
        try:
            await bridge.async_stop()
        except Exception:
            _LOGGER.debug("Error stopping the KNX bridge while unwinding setup", exc_info=True)

    firmware = getattr(runtime, "firmware", None)
    if isinstance(firmware, FirmwareObservations):
        await firmware.async_stop()

    telemetry = getattr(runtime, "telemetry", None)
    if isinstance(telemetry, Telemetry):
        try:
            await telemetry.async_stop()
        except OSError:
            _LOGGER.warning("IDM telemetry storage could not be updated during unload")

    await _async_cancel_entry_tasks(runtime)

    coordinator = getattr(runtime, "coordinator", None)
    dhw_boost_mgr = getattr(coordinator, "dhw_boost_manager", None)
    if dhw_boost_mgr is not None:
        try:
            await dhw_boost_mgr.async_shutdown()
        except Exception:
            _LOGGER.debug("Error shutting down DHW boost manager while unwinding setup", exc_info=True)
    shutdown = getattr(coordinator, "async_shutdown", None)
    if callable(shutdown):
        try:
            await shutdown()
        except TypeError:
            pass
        except Exception:
            _LOGGER.debug("Error shutting the coordinator down while unwinding setup", exc_info=True)

    platforms = getattr(runtime, "loaded_platforms", None)
    if platforms:
        try:
            await hass.config_entries.async_unload_platforms(entry, list(platforms))
        except Exception:
            _LOGGER.warning("Failed to unload platforms while unwinding a failed setup", exc_info=True)


async def _async_cancel_entry_tasks(runtime: Any) -> None:
    """Cancel and await every background task an entry owns."""
    from .optimizer import Optimizer

    observer = getattr(runtime, "optimizer", None)
    if isinstance(observer, Optimizer):
        await observer.stop()
    for attribute in (
        "advisor_forecast_task",
        "web_task",
        "room_temp_forwarding_task",
        "humidity_forwarding_task",
        "storage_temp_forwarding_task",
        "external_power_forwarding_task",
    ):
        task = getattr(runtime, attribute, None)
        if isinstance(task, asyncio.Task):
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            except Exception:
                _LOGGER.debug("Background task %s ended with an error during teardown", attribute, exc_info=True)
    advisor = getattr(runtime, "ai_advisor", None)
    if isinstance(advisor, AiAdvisor):
        await advisor.async_stop()
    manager = getattr(runtime, "energy_manager", None)
    if isinstance(manager, EnergyManager):
        await manager.async_stop()
    schedulers = getattr(runtime, "comfort_schedulers", ())
    if schedulers:
        for scheduler in schedulers:
            await scheduler.async_stop()
    else:
        scheduler = getattr(runtime, "comfort_scheduler", None)
        if isinstance(scheduler, ComfortScheduler):
            await scheduler.async_stop()


async def async_unload_entry(hass: HomeAssistant, entry: IdmConfigEntry) -> None:
    platforms = getattr(entry.runtime_data, "loaded_platforms", None) or tuple(PLATFORMS)
    # Raises a translated ConfigEntryError instead of reporting a bare False,
    # so a platform that refuses to unload fails the entry loudly (2026.11).
    manager = getattr(entry.runtime_data, "bridge_limit", None)
    from .bridge_api import BridgeLimit

    if isinstance(manager, BridgeLimit) and not await manager.stop():
        raise HomeAssistantError("Cannot verify release of experimental power limit. Check register 4108 and retry.")
    await hass.config_entries.async_unload_platforms_or_raise(entry, list(platforms))
    firmware = getattr(entry.runtime_data, "firmware", None)
    if isinstance(firmware, FirmwareObservations):
        await firmware.async_stop()

    telemetry = getattr(entry.runtime_data, "telemetry", None)
    if isinstance(telemetry, Telemetry):
        try:
            await telemetry.async_stop()
        except OSError:
            _LOGGER.warning("IDM telemetry storage could not be updated during unload")
    history = getattr(entry.runtime_data.coordinator, "analysis_history", None)
    if isinstance(history, AnalysisHistory):
        try:
            await history.async_save()
        except Exception:
            _LOGGER.warning("Failed to persist shared advisor evidence during unload", exc_info=True)
    operation_analysis = getattr(entry.runtime_data, "operation_analysis", None)
    if isinstance(operation_analysis, OperationAnalysis):
        try:
            await operation_analysis.async_save()
        except Exception:
            _LOGGER.warning("Failed to persist IDM operation analysis during unload", exc_info=True)
    energy_statistics = getattr(entry.runtime_data, "energy_statistics", None)
    if isinstance(energy_statistics, EnergyStatistics):
        try:
            await energy_statistics.async_save()
        except Exception:
            _LOGGER.warning("Failed to persist IDM energy statistics during unload", exc_info=True)
    predictive_advisor = getattr(entry.runtime_data, "predictive_advisor", None)
    if isinstance(predictive_advisor, PredictiveAdvisor):
        try:
            await predictive_advisor.async_save()
        except Exception:
            _LOGGER.warning("Failed to persist IDM predictive advisor during unload", exc_info=True)
    advisor_analytics = getattr(entry.runtime_data, "advisor_analytics", None)
    if isinstance(advisor_analytics, AdvisorAnalytics):
        try:
            await advisor_analytics.async_save()
        except Exception:
            _LOGGER.warning("Failed to persist IDM advisor analytics during unload", exc_info=True)
    ai_advisor = getattr(entry.runtime_data, "ai_advisor", None)
    if isinstance(ai_advisor, AiAdvisor):
        save_advisor = getattr(ai_advisor, "async_save", None)
        if callable(save_advisor):
            try:
                await save_advisor()
            except Exception:
                _LOGGER.warning("Failed to persist IDM AI advisor during unload", exc_info=True)
    await _async_cancel_entry_tasks(entry.runtime_data)
    knx_bridge = getattr(entry.runtime_data, "knx_bridge", None)
    if knx_bridge is not None:
        try:
            await knx_bridge.async_stop()
        except Exception:
            _LOGGER.debug("Error stopping the KNX bridge for %s", entry.title, exc_info=True)
    coordinator = getattr(entry.runtime_data, "coordinator", None)
    dhw_boost_mgr = getattr(coordinator, "dhw_boost_manager", None)
    if dhw_boost_mgr is not None:
        try:
            await dhw_boost_mgr.async_shutdown()
        except Exception:
            _LOGGER.debug("Error shutting down DHW boost manager during unload", exc_info=True)
    shutdown = getattr(coordinator, "async_shutdown", None)
    if callable(shutdown):
        try:
            await shutdown()
        except TypeError:
            # Non-awaitable mock or sync cleanup callback; not fatal on unload.
            pass
    try:
        await entry.runtime_data.client.disconnect()
    except Exception:
        _LOGGER.debug("Error disconnecting client for %s", entry.title, exc_info=True)


async def async_remove_entry(hass: HomeAssistant, entry: IdmConfigEntry) -> None:
    """Discard this entry's local history and reference on explicit removal."""
    await async_remove_plant_history(hass, entry.entry_id)
    await async_remove_config_guard(hass, entry.entry_id)
    await async_remove_maintenance(hass, entry.entry_id)


async def async_reload_entry(hass: HomeAssistant, entry: IdmConfigEntry) -> None:
    """Reload the config entry when structural settings change.

    Retroactive web detection only updates detection metadata in ``entry.data``.
    Those keys are excluded from the fingerprint so a successful web poll does
    not unload platforms, cancel DHW boost / room-temp tasks, or reconnect.
    """
    new_fingerprint = _entry_reload_fingerprint(entry)
    runtime = getattr(entry, "runtime_data", None)
    previous = getattr(runtime, "reload_fingerprint", None) if runtime is not None else None
    manager = getattr(runtime, "bridge_limit", None)
    # A key replaced in the options form has not yet been adopted by the listener.
    from .bridge_api import BridgeLimit

    stale_key = isinstance(manager, BridgeLimit) and manager.digest != entry.options.get("bridge_control_hash")
    if previous is not None and previous == new_fingerprint and not stale_key:
        _LOGGER.debug(
            "Skipping IDM config entry reload for %s; only detection metadata changed",
            entry.entry_id,
        )
        return
    if runtime is not None:
        runtime.reload_fingerprint = new_fingerprint
    await hass.config_entries.async_reload(entry.entry_id)
