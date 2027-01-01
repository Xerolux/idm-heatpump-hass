"""Service handlers for IDM Heatpump integration."""

from __future__ import annotations

# IDM Heatpump for Home Assistant
# © 2026 Xerolux — unofficial community integration for IDM Navigator 2.0 / 10 heat pumps
# Created by Xerolux | https://github.com/Xerolux/idm-heatpump-hass
# SPDX-License-Identifier: MIT
import logging
import math
from collections.abc import Mapping, Sequence
from datetime import datetime
from functools import partial
from typing import TYPE_CHECKING

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import issue_registry as ir
from homeassistant.util.json import JsonValueType

from idm_heatpump import DataType, RegisterDef

from .adapter_glt import EXTERNAL_POWER_MEASUREMENT_NAMES
from .ai_advisor import REPORT_TYPES, AdvisorError, AiAdvisor
from .const import (
    CONF_KNX_BASE_ADDRESS,
    CONF_KNX_GROUPS,
    CONF_KNX_OVERRIDES,
    DEFAULT_KNX_BASE_ADDRESS,
    DOMAIN,
    HEATING_CIRCUITS,
    REGISTER_ADDRESS_SYSTEM_MODE,
)
from .coordinator import IdmCoordinator
from .dhw_boost_services import async_setup_dhw_boost_services
from .error_messages import (
    classify_write_error,
    scoped_issue_id,
    write_error_detail,
    write_error_placeholders,
)
from .ha_compat import vol
from .knx_catalog import (
    KNX_OBJECTS,
    OBJECT_GROUPS,
    InvalidGroupAddressError,
    resolve_group_addresses,
)
from .manual_writes import async_manual_write
from .predictive_advisor import ANOMALY_REASONS, PredictiveAdvisor
from .telemetry import RESULT_ACCEPTED
from .web_history import (
    DEFAULT_LOGGED_HISTORY_GRAPH_ID,
    DEFAULT_LOGGED_HISTORY_WINDOW,
    DEFAULT_STATISTIC_BLOCK,
    DEFAULT_STATISTIC_PERIOD,
    LOGGED_HISTORY_WINDOWS,
    STATISTIC_BLOCKS,
    STATISTIC_PERIODS,
    read_logged_history,
    read_statistic_history,
)

if TYPE_CHECKING:
    from homeassistant.helpers.typing import VolDictType

_LOGGER = logging.getLogger(__name__)

# Services declared with ``target:`` in services.yaml receive entity_id,
# device_id, area_id, floor_id and label_id alongside their own fields, so every
# schema has to accept them.
_TARGET = cv.TARGET_SERVICE_FIELDS

# The schemas validate shape only: types, ranges and the option sets that
# services.yaml already advertises. Whether a register exists, is writable or
# accepts a value stays with the handlers, which answer with a translated,
# actionable message — a voluptuous error would replace those with
# "required key not provided".
_SET_SYSTEM_MODE_SCHEMA = vol.Schema({**_TARGET, vol.Optional("mode"): cv.string})

_WRITE_REGISTER_SCHEMA = vol.Schema(
    {
        **_TARGET,
        vol.Optional("address"): vol.All(vol.Coerce(int), vol.Range(min=0, max=65535)),
        vol.Optional("value"): vol.Any(cv.string, int, float, bool),
        vol.Optional("datatype"): cv.string,
        vol.Optional("acknowledge_risk"): cv.boolean,
    }
)

_SET_EXTERNAL_CLIMATE_SCHEMA = vol.Schema(
    {
        **_TARGET,
        vol.Optional("heating_circuit"): cv.string,
        vol.Optional("room_temperature"): vol.Coerce(float),
        vol.Optional("humidity"): vol.Coerce(float),
    }
)

# Annotated explicitly: a bare comprehension over vol.Optional markers gives
# mypy no key type to infer under strict mode.
_EXTERNAL_POWER_FIELDS: VolDictType = {
    vol.Optional(field): vol.Coerce(float) for field in EXTERNAL_POWER_MEASUREMENT_NAMES
}
_SET_EXTERNAL_POWER_SCHEMA = vol.Schema({**_TARGET, **_EXTERNAL_POWER_FIELDS})

_EXPORT_KNX_SCHEMA = vol.Schema(
    {
        **_TARGET,
        vol.Optional(CONF_KNX_BASE_ADDRESS): cv.string,
        vol.Optional(CONF_KNX_GROUPS): vol.All(cv.ensure_list, [cv.string]),
    }
)

_CHANNEL_ID = vol.All(vol.Coerce(int), vol.Range(min=0))
_GET_LOGGED_HISTORY_SCHEMA = vol.Schema(
    {
        **_TARGET,
        vol.Optional("window", default=DEFAULT_LOGGED_HISTORY_WINDOW): vol.In(LOGGED_HISTORY_WINDOWS),
        vol.Optional("graph_id", default=DEFAULT_LOGGED_HISTORY_GRAPH_ID): _CHANNEL_ID,
        vol.Optional("channels"): vol.All(cv.ensure_list, [_CHANNEL_ID]),
    }
)
_GET_STATISTIC_HISTORY_SCHEMA = vol.Schema(
    {
        **_TARGET,
        vol.Optional("block", default=DEFAULT_STATISTIC_BLOCK): vol.In(STATISTIC_BLOCKS),
        vol.Optional("period", default=DEFAULT_STATISTIC_PERIOD): vol.In(STATISTIC_PERIODS),
    }
)
_GENERATE_PLANT_REPORT_SCHEMA = vol.Schema({vol.Required("entry_id"): cv.string})


def _encoded_registers_from_safety_result(safety_result: object) -> list[JsonValueType] | None:
    """Extract dry-run encoded registers from idm-heatpump-api write-safety results."""
    if safety_result is None:
        return None
    if isinstance(safety_result, Mapping):
        encoded = safety_result.get("encoded_registers")
    else:
        encoded = getattr(safety_result, "encoded_registers", None)
    if not isinstance(encoded, Sequence) or isinstance(encoded, (str, bytes, bytearray)):
        return None
    return [int(value) for value in encoded]


async def async_setup_services(hass: HomeAssistant) -> None:
    """Register services. Called from async_setup (once per domain load)."""
    if hass.services.has_service(DOMAIN, "set_system_mode"):
        return

    for action in ("send_telemetry", "check_firmware"):
        hass.services.async_register(
            DOMAIN,
            action,
            partial(_handle_plant_cloud_action, hass),
            schema=vol.Schema({vol.Required("entry_id"): cv.string}),
            supports_response=SupportsResponse.OPTIONAL,
        )
    hass.services.async_register(
        DOMAIN,
        "set_system_mode",
        partial(_handle_set_system_mode, hass),
        schema=_SET_SYSTEM_MODE_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        "set_controller_clock",
        partial(_handle_set_controller_clock, hass),
        schema=vol.Schema(
            {
                vol.Optional("datetime"): vol.Any(vol.Coerce(str)),
                vol.Optional("entity_id"): cv.entity_ids,
                vol.Optional("entry_id"): cv.string,
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        "acknowledge_errors",
        partial(_handle_acknowledge_errors, hass),
        schema=vol.Schema(dict(_TARGET)),
    )
    hass.services.async_register(
        DOMAIN,
        "write_register",
        partial(_handle_write_register, hass),
        schema=_WRITE_REGISTER_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        "set_external_climate",
        partial(_handle_set_external_climate, hass),
        schema=_SET_EXTERNAL_CLIMATE_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        "set_external_power",
        partial(_handle_set_external_power, hass),
        schema=_SET_EXTERNAL_POWER_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        "export_knx_group_addresses",
        partial(_handle_export_knx_group_addresses, hass),
        schema=_EXPORT_KNX_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        "resend_knx_values",
        partial(_handle_resend_knx_values, hass),
        schema=vol.Schema(_TARGET),
        supports_response=SupportsResponse.OPTIONAL,
    )
    # Read-only history reads over the Navigator 10 WebSocket; they answer
    # only with a response, so a call without `return_response` is a misuse.
    for action, handler, schema in (
        ("get_logged_history", _handle_get_logged_history, _GET_LOGGED_HISTORY_SCHEMA),
        ("get_statistic_history", _handle_get_statistic_history, _GET_STATISTIC_HISTORY_SCHEMA),
    ):
        hass.services.async_register(
            DOMAIN,
            action,
            partial(handler, hass),
            schema=schema,
            supports_response=SupportsResponse.ONLY,
        )
    # Registered here rather than from the button platform: the action-setup
    # rule wants every action available as soon as the domain loads, and the
    # handlers resolve their config entry per call anyway.
    await async_setup_dhw_boost_services(hass)
    hass.services.async_register(
        DOMAIN,
        "export_ai_dashboard",
        partial(_handle_export_ai_dashboard, hass),
        schema=vol.Schema({vol.Required("entry_id"): cv.string}),
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        "generate_dashboard",
        partial(_handle_generate_dashboard, hass),
        schema=vol.Schema(
            {
                vol.Required("entry_id"): cv.string,
                vol.Optional("include_flow_card", default=False): cv.boolean,
            }
        ),
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        "export_heatpump_monitor",
        partial(_handle_export_heatpump_monitor, hass),
        schema=vol.Schema({vol.Required("entry_id"): cv.string}),
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        "reset_maintenance",
        partial(_handle_reset_maintenance, hass),
        schema=_GENERATE_PLANT_REPORT_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        "generate_plant_report",
        partial(_handle_generate_plant_report, hass),
        schema=_GENERATE_PLANT_REPORT_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        "save_setpoint_snapshot",
        partial(_handle_save_setpoint_snapshot, hass),
        schema=_GENERATE_PLANT_REPORT_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        "generate_ai_report",
        partial(_handle_generate_ai_report, hass),
        schema=vol.Schema(
            {vol.Required("entry_id"): cv.string, vol.Optional("report_type", default="daily"): vol.In(REPORT_TYPES)}
        ),
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        "snooze_anomaly",
        partial(_handle_snooze_anomaly, hass),
        schema=vol.Schema(
            {
                vol.Required("entry_id"): cv.string,
                vol.Required("reason"): vol.In(sorted(ANOMALY_REASONS)),
                vol.Optional("days", default=7): vol.All(vol.Coerce(int), vol.Range(min=1, max=365)),
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        "unsnooze_anomaly",
        partial(_handle_unsnooze_anomaly, hass),
        schema=vol.Schema(
            {
                vol.Required("entry_id"): cv.string,
                vol.Required("reason"): vol.In(sorted(ANOMALY_REASONS)),
            }
        ),
    )


async def _get_coordinator(hass: HomeAssistant, call: ServiceCall) -> IdmCoordinator:
    """Return the first loaded IDM coordinator."""
    from homeassistant.helpers import device_registry as dr
    from homeassistant.helpers import entity_registry as er

    call_data = call.data if isinstance(call.data, Mapping) else {}

    requested_entry_id = None
    entity_ids = call_data.get("entity_id")
    if isinstance(entity_ids, list) and len(entity_ids) > 0:
        registry = er.async_get(hass)
        for entity_id in entity_ids:
            entity_entry = registry.async_get(entity_id)
            if entity_entry and entity_entry.config_entry_id:
                requested_entry_id = entity_entry.config_entry_id
                break
    elif isinstance(entity_ids, str):
        registry = er.async_get(hass)
        entity_entry = registry.async_get(entity_ids)
        if entity_entry and entity_entry.config_entry_id:
            requested_entry_id = entity_entry.config_entry_id

    if requested_entry_id is None:
        device_ids = call_data.get("device_id")
        if device_ids:
            device_registry = dr.async_get(hass)
            device_id_list = [device_ids] if isinstance(device_ids, str) else list(device_ids)
            idm_entries = {entry.entry_id for entry in hass.config_entries.async_entries(DOMAIN)}
            for d_id in device_id_list:
                dev = device_registry.async_get(d_id)
                if dev and dev.config_entries:
                    for entry_id in dev.config_entries:
                        if entry_id in idm_entries:
                            requested_entry_id = entry_id
                            break
                if requested_entry_id is not None:
                    break

    if requested_entry_id is None:
        requested_entry_id = call_data.get("entry_id")
        if requested_entry_id is not None:
            requested_entry_id = str(requested_entry_id).strip()
            if not requested_entry_id:
                requested_entry_id = None

    loaded_entries = [
        entry for entry in hass.config_entries.async_entries(DOMAIN) if entry.state == ConfigEntryState.LOADED
    ]

    if requested_entry_id is not None:
        for entry in loaded_entries:
            if str(entry.entry_id) != requested_entry_id:
                continue
            try:
                coordinator = entry.runtime_data.coordinator
                if isinstance(coordinator, IdmCoordinator):
                    return coordinator
            except AttributeError:
                break
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="entry_not_loaded",
            translation_placeholders={"entry_id": requested_entry_id},
        )

    if len(loaded_entries) > 1:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="multiple_entries_select_entry",
        )

    for entry in loaded_entries:
        try:
            coordinator = entry.runtime_data.coordinator
            if isinstance(coordinator, IdmCoordinator):
                return coordinator
        except AttributeError:
            continue
    raise ServiceValidationError(
        translation_domain=DOMAIN,
        translation_key="no_device_configured",
    )


async def _async_write_register(
    coordinator: IdmCoordinator,
    reg: RegisterDef,
    value: object,
    *,
    allow_custom_register: bool = False,
) -> None:
    """Write a known register and expose communication failures consistently."""
    try:
        if reg.name in ("system_mode", "system_mode_17") and not allow_custom_register:
            await async_manual_write(coordinator, reg, value)
            return
        await coordinator.async_write_register(
            reg,
            value,
            allow_custom_register=allow_custom_register,
        )
    except HomeAssistantError:
        raise
    except Exception as err:
        translation_key = classify_write_error(err)
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key=translation_key,
            translation_placeholders=write_error_placeholders(reg.name, err),
        ) from err


def _entry_is_web_only(coordinator: IdmCoordinator) -> bool:
    """Return whether this entry controls the plant through the web interface."""
    from .const import CONNECTION_MODE_WEB_ONLY, resolve_connection_mode

    entry = coordinator.config_entry
    if entry is None:
        return False
    return resolve_connection_mode(entry.options, entry.data) == CONNECTION_MODE_WEB_ONLY


async def _handle_set_system_mode(hass: HomeAssistant, call: ServiceCall) -> None:
    coordinator = await _get_coordinator(hass, call)

    mode_map = {
        # German
        "standby": 0,
        "automatik": 1,
        "abwesend": 2,
        "urlaub": 3,
        "nur warmwasser": 4,
        "nur heizung/kuehlung": 5,
        # English aliases
        "automatic": 1,
        "away": 2,
        "holiday": 3,
        "hot water only": 4,
        "heating/cooling only": 5,
    }

    mode_str = call.data.get("mode", "").lower()
    mode_val = mode_map.get(mode_str)

    if mode_val is None:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_mode",
            translation_placeholders={"mode": mode_str},
        )

    if _entry_is_web_only(coordinator):
        # Web-only entries have no Modbus register map: the mode write goes
        # through the local Navigator 10 web interface instead (Phase 4).
        try:
            await coordinator.async_web_set_system_mode(mode_val)
        except HomeAssistantError:
            raise
        except Exception as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key=classify_write_error(err),
                translation_placeholders=write_error_placeholders("system_mode", err),
            ) from err
        return

    reg = coordinator.get_register("system_mode") or coordinator.get_register("system_mode_17")
    allow_custom = False
    if not isinstance(reg, RegisterDef) or not getattr(reg, "writable", False):
        reg = RegisterDef(
            address=REGISTER_ADDRESS_SYSTEM_MODE,
            datatype=DataType.UCHAR,
            name="system_mode",
            writable=True,
        )
        allow_custom = True
    await _async_write_register(coordinator, reg, mode_val, allow_custom_register=allow_custom)


async def _handle_set_controller_clock(hass: HomeAssistant, call: ServiceCall) -> None:
    """Set the Navigator clock to a given time (default: now).

    The write goes through the local web interface on both variants
    (Navigator 10: WebSocket setting 4537; Navigator 2.0: the SSETDATETIME
    settings item) - there is no Modbus register for the clock.
    """
    coordinator = await _get_coordinator(hass, call)
    if coordinator.write_protection:
        # The clock is a plant write like any other; the write protection
        # refuses it before the web client is even looked up.
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="write_protection_active",
        )
    supplement = coordinator.web_supplement
    if supplement is None or supplement.web_variant not in ("nav10", "nav20"):
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="web_clock_requires_web_supplement",
        )
    moment = call.data.get("datetime")
    if isinstance(moment, str) and moment.strip():
        try:
            moment = datetime.fromisoformat(moment.strip())
        except ValueError as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="invalid_datetime",
                translation_placeholders={"value": str(moment)},
            ) from err
    from homeassistant.util import dt as dt_util

    if not isinstance(moment, datetime):
        # The controller clock stores local wall time (verified live: the
        # status timestamp runs exactly the local offset ahead of UTC), so
        # the default must be Home Assistant's local time, not UTC.
        moment = dt_util.now()
    elif moment.tzinfo is None:
        # Home Assistant's datetime selector (and the services.yaml example)
        # passes a naive ISO string representing local wall time. dt_util.as_local
        # treats naive datetimes as UTC, which would shift the clock by the local
        # offset; attach the configured local time zone directly instead.
        local_tz = getattr(dt_util, "DEFAULT_TIME_ZONE", None)
        moment = moment.replace(tzinfo=local_tz) if local_tz is not None else moment.astimezone()
        moment = dt_util.as_local(moment)
    else:
        # An offset-bearing value is converted to Home Assistant local time so
        # the library receives an explicit local offset in isoformat().
        moment = dt_util.as_local(moment)
    try:
        client = coordinator._web_write_client()
        await client.set_datetime(moment)
        await coordinator.async_refresh_web_supplement()
    except HomeAssistantError:
        raise
    except Exception as err:
        issue_id = classify_write_error(err)
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key=issue_id,
            translation_placeholders=write_error_placeholders("set_controller_clock", err),
        ) from err


async def _handle_acknowledge_errors(hass: HomeAssistant, call: ServiceCall) -> None:
    coordinator = await _get_coordinator(hass, call)
    if _entry_is_web_only(coordinator):
        # Web-only entries acknowledge through the web interface (Phase 4):
        # the Navigator 1.x coil and the 2.0/10 holding register do not exist
        # without a Modbus register map.
        try:
            await coordinator.async_web_acknowledge_notifications()
        except HomeAssistantError:
            raise
        except Exception as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key=classify_write_error(err),
                translation_placeholders=write_error_placeholders("error_acknowledge", err),
            ) from err
        return
    # The acknowledge is model-specific: holding register 1999 on the shared
    # 2.0/10 family, coil c3000 on Navigator 1.0/1.7. Only the detected map's
    # own register is used — the former synthetic fallback wrote 1999 even on
    # models where that address is undocumented (issue #319).
    reg = coordinator.get_register("error_acknowledge")
    if not isinstance(reg, RegisterDef) or not getattr(reg, "writable", False):
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="error_acknowledge_unavailable",
        )
    await _async_write_register(coordinator, reg, 1)


async def _handle_write_register(hass: HomeAssistant, call: ServiceCall) -> ServiceResponse:
    coordinator = await _get_coordinator(hass, call)

    if call.data.get("acknowledge_risk") is not True:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="acknowledge_risk_required",
        )

    _MISSING = object()
    address_raw = call.data.get("address", _MISSING)
    value = call.data.get("value", _MISSING)
    if address_raw is _MISSING or value is _MISSING:
        # services.yaml marks both required, but hass.services.async_register
        # is called below without a schema=, so that is UI-only guidance, not
        # a server-side guarantee (e.g. a script/automation calling the
        # service directly can omit either field).
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="write_register_missing_fields",
        )

    try:
        address = int(address_raw)
    except (ValueError, TypeError) as err:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_address",
            translation_placeholders={"value": str(address_raw)},
        ) from err

    _DATATYPE_MAP = {
        "uint16": DataType.UINT16,
        "int16": DataType.INT16,
        "float": DataType.FLOAT,
        "uchar": DataType.UCHAR,
        "bool": DataType.BOOL,
    }
    datatype_str = str(call.data.get("datatype", "uint16")).lower()
    datatype = _DATATYPE_MAP.get(datatype_str)
    if datatype is None:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_datatype",
            translation_placeholders={"datatype": datatype_str},
        )

    try:
        if datatype == DataType.BOOL:
            if isinstance(value, str):
                v_lower = value.strip().lower()
                if v_lower in ("true", "1", "on", "yes", "wahr", "ein"):
                    value = True
                elif v_lower in ("false", "0", "off", "no", "falsch", "aus"):
                    value = False
                else:
                    raise ValueError(f"Cannot parse boolean from {value}")
            else:
                value = bool(value)
        elif datatype == DataType.FLOAT:
            f_val = float(value)
            if not math.isfinite(f_val):
                raise ValueError("Float value must be finite")
            value = f_val
        else:
            value = int(value)
    except (ValueError, TypeError, OverflowError) as err:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_value",
            translation_placeholders={"value": str(value), "datatype": datatype_str},
        ) from err

    reg = RegisterDef(
        address=address,
        datatype=datatype,
        name=f"manual_{address}",
        writable=True,
    )

    try:
        safety_result = await coordinator.async_write_register(
            reg,
            value,
            allow_custom_register=True,
        )
        _LOGGER.warning("Manual register write: address=%d value=%s", address, value)
        response: dict[str, JsonValueType] = {"success": True, "address": address, "value": str(value)}
        encoded_registers = _encoded_registers_from_safety_result(safety_result)
        if encoded_registers is not None:
            response["encoded_registers"] = encoded_registers
        return response
    except HomeAssistantError:
        raise
    except Exception as err:
        entry_id = coordinator.config_entry.entry_id if coordinator.config_entry is not None else None
        ir.async_create_issue(
            hass,
            DOMAIN,
            scoped_issue_id(entry_id, "write_rejected"),
            config_entry_id=entry_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="write_rejected",
            translation_placeholders={
                "register": reg.name,
                "address": str(reg.address),
                "detail": write_error_detail(err),
            },
        )
        translation_key = classify_write_error(err)
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key=translation_key,
            translation_placeholders=write_error_placeholders(reg.name, err),
        ) from err


def _coerce_float_field(call: ServiceCall, field: str) -> float:
    """Return a finite float from service data or raise a translated validation error."""
    raw_value = call.data.get(field)
    if raw_value is None:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_value",
            translation_placeholders={"value": str(raw_value), "datatype": "float"},
        )
    try:
        value = float(raw_value)
    except (TypeError, ValueError, OverflowError) as err:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_value",
            translation_placeholders={"value": str(raw_value), "datatype": "float"},
        ) from err
    if math.isnan(value) or math.isinf(value):
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_value",
            translation_placeholders={"value": str(raw_value), "datatype": "float"},
        )
    return value


def _writable_library_register(coordinator: IdmCoordinator, register_name: str) -> RegisterDef:
    """Return a writable register exposed by the library map."""
    reg = coordinator.get_register(register_name)
    if reg is None or not reg.writable:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="write_not_supported",
            translation_placeholders=write_error_placeholders(register_name),
        )
    return reg


async def _async_write_measurements(coordinator: IdmCoordinator, writes: list[tuple[RegisterDef, float]]) -> None:
    try:
        await coordinator.async_write_measurements(writes)
    except HomeAssistantError:
        raise
    except Exception as err:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key=classify_write_error(err),
            translation_placeholders=write_error_placeholders(", ".join(reg.name for reg, _ in writes), err),
        ) from err


async def _handle_set_external_climate(hass: HomeAssistant, call: ServiceCall) -> None:
    """Write external room temperature and optional humidity via known GLT registers."""
    coordinator = await _get_coordinator(hass, call)

    circuit = str(call.data.get("heating_circuit", "")).strip().lower()
    if circuit not in HEATING_CIRCUITS:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_heating_circuit",
            translation_placeholders={"heating_circuit": str(call.data.get("heating_circuit", ""))},
        )

    room_temperature = _coerce_float_field(call, "room_temperature")
    if not -20.0 <= room_temperature <= 60.0:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="external_climate_temperature_out_of_range",
            translation_placeholders={"value": str(room_temperature)},
        )

    writes: list[tuple[RegisterDef, float]] = [
        (_writable_library_register(coordinator, f"hc_{circuit}_ext_room_temp"), room_temperature)
    ]

    if "humidity" in call.data and call.data.get("humidity") is not None:
        humidity = _coerce_float_field(call, "humidity")
        if not 0.0 <= humidity <= 100.0:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="external_climate_humidity_out_of_range",
                translation_placeholders={"value": str(humidity)},
            )
        writes.append((_writable_library_register(coordinator, "ext_humidity"), humidity))

    await _async_write_measurements(coordinator, writes)


async def _handle_set_external_power(hass: HomeAssistant, call: ServiceCall) -> None:
    """Write the supplied external energy measurements via known GLT registers."""
    coordinator = await _get_coordinator(hass, call)
    supplied_fields = [
        field for field in EXTERNAL_POWER_MEASUREMENT_NAMES if field in call.data and call.data.get(field) is not None
    ]
    if not supplied_fields:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="external_power_no_values",
        )

    writes: list[tuple[RegisterDef, float]] = []
    for field in supplied_fields:
        value = _coerce_float_field(call, field)
        # The pinned API enforces the 0..100 write range, including for a
        # register whose read-side unavailable sentinel is -1.
        if field == "battery_soc" and (not value.is_integer() or not 0.0 <= value <= 100.0):
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="external_power_battery_soc_out_of_range",
                translation_placeholders={"value": str(value)},
            )
        if field == "battery_soc":
            value = int(value)

        reg = _writable_library_register(coordinator, field)
        if (reg.min_val is not None and value < reg.min_val) or (reg.max_val is not None and value > reg.max_val):
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="write_out_of_range",
                translation_placeholders=write_error_placeholders(field),
            )
        writes.append((reg, value))

    await _async_write_measurements(coordinator, writes)


async def _handle_resend_knx_values(hass: HomeAssistant, call: ServiceCall) -> ServiceResponse:
    """Queue all currently known KNX object values for immediate republishing."""
    coordinator = await _get_coordinator(hass, call)
    entry = coordinator.config_entry
    runtime_data = getattr(entry, "runtime_data", None)
    bridge = getattr(runtime_data, "knx_bridge", None)
    if bridge is None or not callable(getattr(bridge, "resend_all", None)):
        raise HomeAssistantError("KNX bridge is not enabled or not running for this entry")
    queued = int(bridge.resend_all())
    diag = bridge.diagnostics() if callable(getattr(bridge, "diagnostics", None)) else {}
    return {"queued": queued, "diagnostics": diag}


async def _handle_export_knx_group_addresses(hass: HomeAssistant, call: ServiceCall) -> ServiceResponse:
    """Return the KNX object table so it can be imported into ETS.

    Answers for the objects this controller actually exposes, which is the
    list a fresh ETS project needs: object number, IDM label, datapoint
    type, direction and the group address the bridge uses.
    """
    coordinator = await _get_coordinator(hass, call)
    call_data = call.data if isinstance(call.data, Mapping) else {}

    # The coordinator already holds its entry; going back through
    # hass.config_entries would only re-find the same object. It is typed
    # optional, so fall back to the defaults when it is not there.
    config_entry = coordinator.config_entry
    options: Mapping[str, object] = config_entry.options if config_entry is not None else {}

    base_address = str(call_data.get(CONF_KNX_BASE_ADDRESS) or options.get(CONF_KNX_BASE_ADDRESS) or "").strip()
    if not base_address:
        base_address = DEFAULT_KNX_BASE_ADDRESS
    requested_groups = call_data.get(CONF_KNX_GROUPS) or options.get(CONF_KNX_GROUPS) or list(OBJECT_GROUPS)
    # A single group may arrive as a bare string from a YAML call. str is a
    # Sequence, so iterating it would silently ask for the groups "s", "o",
    # "l", "a", "r" and answer with nothing.
    if isinstance(requested_groups, str):
        groups = [requested_groups]
    elif isinstance(requested_groups, Sequence):
        groups = [str(group) for group in requested_groups]
    else:
        groups = list(OBJECT_GROUPS)
    overrides = options.get(CONF_KNX_OVERRIDES) or {}

    # Availability follows the register map and the addresses the controller
    # rejected, not the current snapshot: entity-aware polling narrows that
    # snapshot to the enabled entities, so an export taken after a user
    # disabled entities silently omitted their group addresses.
    available = {
        obj.register
        for obj in KNX_OBJECTS
        if coordinator.get_register(obj.register) is not None and obj.register not in coordinator.unsupported_registers
    }

    try:
        addresses = resolve_group_addresses(
            base_address,
            overrides=overrides if isinstance(overrides, Mapping) else {},
            registers=available,
            groups=groups,
        )
    except InvalidGroupAddressError as err:
        raise ServiceValidationError(str(err)) from err

    rows: list[JsonValueType] = []
    for obj in KNX_OBJECTS:
        address = addresses.get(obj.register)
        if address is None:
            continue
        definition = coordinator.get_register(obj.register)
        rows.append(
            {
                "object": obj.number,
                "group_address": address,
                "register": obj.register,
                "dpt": obj.dpt or "1.001",
                "group": obj.group,
                "writable": bool(obj.writable and definition is not None and definition.writable),
                "unit": (definition.unit or "") if definition is not None else "",
            }
        )

    return {
        "base_address": base_address,
        "count": len(rows),
        "objects": rows,
    }


async def _handle_get_logged_history(hass: HomeAssistant, call: ServiceCall) -> ServiceResponse:
    """Return the controller's logged history as a decimated graph excerpt.

    Reads ``graph/detail`` over the Navigator 10 WebSocket the web supplement
    already holds open. The window ends at the controller's now and is at
    most 1,000,000 seconds long; the controller decimates it to roughly
    100-120 points per channel, so the answer is an excerpt of the 16-second
    raw log and not the log itself.
    """
    coordinator = await _get_coordinator(hass, call)
    channels = call.data.get("channels")
    return await read_logged_history(
        coordinator,
        window=str(call.data["window"]),
        graph_id=int(call.data["graph_id"]),
        channel_ids=[int(channel) for channel in channels] if isinstance(channels, list) else None,
    )


async def _handle_get_statistic_history(hass: HomeAssistant, call: ServiceCall) -> ServiceResponse:
    """Return the controller's statistic history as dated rows.

    Reads ``statistic/detail``: 31 daily rows or the weekly rows back to the
    first recorded week, oldest first. Read-only like every web read.
    """
    coordinator = await _get_coordinator(hass, call)
    return await read_statistic_history(
        coordinator,
        block=str(call.data["block"]),
        period=str(call.data["period"]),
    )


async def _get_advisor(hass: HomeAssistant, call: ServiceCall) -> PredictiveAdvisor:
    """Resolve the predictive advisor of an explicitly selected, loaded entry."""
    entry = hass.config_entries.async_get_entry(call.data["entry_id"])
    if entry is None or entry.domain != DOMAIN or entry.state != ConfigEntryState.LOADED:
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="advisor_disabled")
    advisor = getattr(entry.runtime_data, "predictive_advisor", None)
    if not isinstance(advisor, PredictiveAdvisor):
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="advisor_disabled")
    return advisor


async def _handle_snooze_anomaly(hass: HomeAssistant, call: ServiceCall) -> None:
    """Suppress one anomaly reason for a number of days."""
    advisor = await _get_advisor(hass, call)
    if not advisor.snooze(call.data["reason"], int(call.data.get("days", 7))):
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="advisor_bad_reason")


async def _handle_unsnooze_anomaly(hass: HomeAssistant, call: ServiceCall) -> None:
    """Cancel an anomaly snooze early."""
    advisor = await _get_advisor(hass, call)
    if not advisor.unsnooze(call.data["reason"]):
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="advisor_bad_reason")


async def _handle_generate_dashboard(hass: HomeAssistant, call: ServiceCall) -> ServiceResponse:
    """Return a ready-to-use plant dashboard built from current entity IDs.

    Home Assistant has no API for an integration to create dashboards, so the
    response carries the dashboard (structured plus YAML) for the user to
    register or copy; existing dashboards are never touched.
    """
    import yaml  # type: ignore[import-untyped]  # types-PyYAML is not a pinned dev dependency
    from homeassistant.helpers import entity_registry as er

    from .dashboard_generator import build_plant_dashboard

    entry = hass.config_entries.async_get_entry(call.data["entry_id"])
    if entry is None or entry.domain != DOMAIN or entry.state != ConfigEntryState.LOADED:
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="entry_not_loaded")
    circuits = entry.options.get("heating_circuits") or entry.data.get("heating_circuits") or ["a"]
    registry = er.async_get(hass)

    def lookup(unique_id: str, domain: str) -> str | None:
        return registry.async_get_entity_id(domain, DOMAIN, unique_id)

    try:
        dashboard = build_plant_dashboard(
            entry.entry_id,
            lookup,
            circuits,
            include_flow_card=bool(call.data.get("include_flow_card", False)),
        )
    except ValueError as err:
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="dashboard_no_entities") from err
    return {
        "dashboard": dashboard,
        "dashboard_yaml": yaml.dump(
            {
                "lovelace": {
                    "mode": "yaml",
                    "dashboards": {
                        "idm-lovelace": {
                            "mode": "yaml",
                            "title": dashboard["title"],
                            "file": "lovelace/idm-heatpump.yaml",
                        }
                    },
                }
            },
            sort_keys=False,
        )
        + yaml.dump(dashboard, sort_keys=False, allow_unicode=True),
    }


async def _handle_reset_maintenance(hass: HomeAssistant, call: ServiceCall) -> ServiceResponse:
    """Start the maintenance interval again from the current counter reading (local only)."""
    from .maintenance import reset_maintenance

    entry = hass.config_entries.async_get_entry(call.data["entry_id"])
    if entry is None or entry.domain != DOMAIN or entry.state != ConfigEntryState.LOADED:
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="entry_not_loaded")
    return await reset_maintenance(entry.runtime_data.coordinator)


async def _handle_generate_plant_report(hass: HomeAssistant, call: ServiceCall) -> ServiceResponse:
    """Return a read-only summary of the observed energy and operation trackers."""
    from .annual_report import build_plant_report

    entry = hass.config_entries.async_get_entry(call.data["entry_id"])
    if entry is None or entry.domain != DOMAIN or entry.state != ConfigEntryState.LOADED:
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="entry_not_loaded")
    return build_plant_report(entry.runtime_data.coordinator)


async def _handle_save_setpoint_snapshot(hass: HomeAssistant, call: ServiceCall) -> ServiceResponse:
    """Store the plant's current setpoints as the reference of the configuration guard."""
    from .config_guard import save_setpoint_snapshot

    entry = hass.config_entries.async_get_entry(call.data["entry_id"])
    if entry is None or entry.domain != DOMAIN or entry.state != ConfigEntryState.LOADED:
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="entry_not_loaded")
    return await save_setpoint_snapshot(entry.runtime_data.coordinator)


async def _handle_generate_ai_report(hass: HomeAssistant, call: ServiceCall) -> ServiceResponse:
    """Resolve an explicitly selected, loaded entry; no fallback to another plant."""
    entry = hass.config_entries.async_get_entry(call.data["entry_id"])
    if entry is None or entry.domain != DOMAIN or entry.state != ConfigEntryState.LOADED:
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="ai_disabled")
    manager = getattr(entry.runtime_data, "ai_advisor", None)
    if not isinstance(manager, AiAdvisor):
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="ai_disabled")
    try:
        return await manager.async_generate(call.data.get("report_type", "daily"))
    except AdvisorError as err:
        raise HomeAssistantError(translation_domain=DOMAIN, translation_key=str(err)) from err


async def _handle_export_ai_dashboard(hass: HomeAssistant, call: ServiceCall) -> ServiceResponse:
    """Export a complete dashboard using registered IDs, including user renames."""
    from homeassistant.helpers import entity_registry as er

    from .entity import build_entity_unique_id

    entry = hass.config_entries.async_get_entry(call.data["entry_id"])
    if entry is None or entry.domain != DOMAIN or entry.state != ConfigEntryState.LOADED:
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="ai_disabled")
    if not isinstance(getattr(entry.runtime_data, "ai_advisor", None), AiAdvisor):
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="ai_disabled")
    registry = er.async_get(hass)

    def entity(key: str, domain: str = "sensor") -> str | None:
        return registry.async_get_entity_id(domain, DOMAIN, build_entity_unique_id(entry.entry_id, key))

    report = entity("ai_report")
    if report is None:
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="ai_disabled")
    metrics = [
        e for k in ("ai_learning_status", "ai_storage_used", "ai_coverage", "ai_observed_cop") if (e := entity(k))
    ]
    buttons = [e for k in REPORT_TYPES if (e := entity(f"ai_report_{k}", "button"))]
    cards: list[JsonValueType] = [
        {
            "type": "markdown",
            "content": "# iDM AI adviser (experimental)\nRead-only measurement reports by default, without model calls. Optional AI highlights prioritize measured topics. All figures and advice are rendered locally. Learning compares observed operating conditions; it does not train the model.",
        },
        {"type": "entities", "entities": [report, *metrics, *buttons]},
    ]
    for kind in REPORT_TYPES:
        content = "{% set r = (state_attr('" + report + "', 'reports') or {}).get('" + kind + "', {}) %}\n"
        content += "{{ r.get('generated_at', 'No report yet') | e }}\n\n{{ r.get('report', '') | e }}\n\n"
        content += "Observed coverage: {{ r.get('facts', {}).get('period', {}).get('energy_counter_coverage_percent', '—') }} %\n\n"
        content += "{% set q = r.get('quality', {}) %}\n"
        content += "{% if q.get('stale_input') %}⚠ Input measurements were unavailable or stale.\n{% endif %}"
        content += "{% if q.get('partial_coverage') %}⚠ Incomplete observation period; totals are partial.\n{% endif %}"
        content += "{% if q.get('unsupported_numbers') %}⚠ Check unsupported numerical claims: {{ q.unsupported_numbers | e }}\n{% endif %}"
        content += "Model explanations are experimental and have not been verified."
        cards.append({"type": "markdown", "title": kind.capitalize(), "content": content})
    for key in ("ai_coverage", "ai_observed_cop", "ai_storage_used"):
        if metric := entity(key):
            cards.append({"type": "history-graph", "entities": [metric], "hours_to_show": 168})
    return {"dashboard": {"title": "iDM AI", "views": [{"title": "AI adviser", "path": "ai", "cards": cards}]}}


async def _handle_plant_cloud_action(hass: HomeAssistant, call: ServiceCall) -> ServiceResponse:
    """Run an explicitly requested plant-only submission after its own consent."""
    coordinator = await _get_coordinator(hass, call)
    entry = coordinator.config_entry
    if entry is None:
        return {"accepted": False, "status": "entry_not_loaded"}
    runtime = entry.runtime_data
    if call.service == "send_telemetry":
        if runtime.telemetry is None or not runtime.telemetry.consent_active:
            return {"accepted": False, "status": "consent_required"}
        if (cooldown := runtime.telemetry.manual_cooldown) > 0:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="telemetry_cooldown_active",
                translation_placeholders={"seconds": str(int(cooldown) + 1)},
            )
        # The outcome is the delivery result of this submission; a rejected
        # report must never reach the caller as accepted.
        outcome = await runtime.telemetry.async_send_now()
        return {"accepted": outcome == RESULT_ACCEPTED, "status": outcome or "not_sent"}
    if runtime.firmware is None or not runtime.firmware.enabled:
        return {"accepted": False, "status": "consent_required"}
    check = await runtime.firmware.async_refresh_firmware()
    return {"status": str(runtime.firmware.firmware_result.get("status", "unavailable")), "check": check}


async def _handle_export_heatpump_monitor(hass: HomeAssistant, call: ServiceCall) -> ServiceResponse:
    """Return a standardized OpenEnergyMonitor / HeatpumpMonitor.org JSON snapshot."""
    from datetime import UTC, datetime

    from .calculated_sensors import _carnot_efficiency, _cop, _power, _temperature, _thermal_power

    coordinator = await _get_coordinator(hass, call)
    data = coordinator.data or {}
    payload: dict[str, JsonValueType] = {
        "timestamp": datetime.now(UTC).isoformat(),
        "flowT": _temperature(data, "hp_flow_temp"),
        "returnT": _temperature(data, "hp_return_temp"),
        "outsideT": _temperature(data, "outdoor_temp"),
        "sourceT": _temperature(data, "heat_source_inlet_temp"),
        "dhwT": _temperature(data, "dhw_temp_top"),
        "elec_kw": _power(data, "power_consumption_hp"),
        "heat_kw": _thermal_power(data),
        "cop": _cop(data),
        "carnot_efficiency_pct": _carnot_efficiency(data),
    }
    stats = getattr(coordinator, "energy_statistics", None)
    if stats is not None:
        payload.update(
            {
                "total_elec_kwh": round(float(stats.total_electrical_kwh), 3),
                "total_heat_kwh": round(float(stats.total_thermal_kwh), 3),
                "total_cop": stats.total_cop,
                "heating_cop": stats.heating_cop_total,
                "dhw_cop": stats.dhw_cop_total,
            }
        )
    return payload
