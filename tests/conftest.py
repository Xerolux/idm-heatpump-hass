"""Shared fixtures and HA mocks for IDM Heatpump tests."""

import asyncio
import math
import struct
import sys
import warnings
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import Enum, IntEnum
from types import ModuleType
from typing import Any, ClassVar
from unittest.mock import AsyncMock, MagicMock

import pytest

# ``vol`` is bound by _stub_voluptuous() below: the real library when it is
# installed (it ships with Home Assistant), the built-in stub otherwise. The
# import must not be at module top level, or environments without voluptuous
# — like the API repository's contract CI — cannot import this conftest at
# all and the stub below is dead code.
vol = None

# ---------------------------------------------------------------------------
# Cross-platform event loop setup (Windows uses SelectorEventLoop; Linux is fine)
# ---------------------------------------------------------------------------
try:
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=DeprecationWarning)
        _LOOP_POLICY = asyncio.WindowsSelectorEventLoopPolicy()
        asyncio.set_event_loop_policy(_LOOP_POLICY)

    # Stub homeassistant.runner to prevent HassEventLoopPolicy from overriding ours
    _runner_mod = ModuleType("homeassistant.runner")
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=DeprecationWarning)
        _runner_mod.HassEventLoopPolicy = type("HassEventLoopPolicy", (asyncio.WindowsSelectorEventLoopPolicy,), {})
    sys.modules["homeassistant.runner"] = _runner_mod

    @pytest.fixture(scope="session")
    def event_loop_policy():
        return _LOOP_POLICY

except AttributeError:
    # Not on Windows – no special policy needed
    pass


# ---------------------------------------------------------------------------
# Stub modbus-connection so tests run without the optional runtime package
# ---------------------------------------------------------------------------


def _stub_modbus_connection() -> None:
    if "modbus_connection" in sys.modules:
        return

    modbus_connection = ModuleType("modbus_connection")
    sys.modules["modbus_connection"] = modbus_connection

    @dataclass(frozen=True, kw_only=True)
    class _ModbusTcpParams:
        host: str
        port: int = 502
        framer: str = "socket"

    class _ModbusError(Exception):
        pass

    class _ModbusConnectionError(_ModbusError):
        pass

    class _ClientClosedError(_ModbusConnectionError):
        pass

    class _ModbusTimeoutError(_ModbusError, TimeoutError):
        pass

    class _ModbusProtocolError(_ModbusError):
        pass

    class _ModbusDesyncError(_ModbusProtocolError):
        pass

    class _ExceptionCode(IntEnum):
        """Mirror of the library enum, so ``exception_code`` is not a plain int."""

        ILLEGAL_FUNCTION = 1
        ILLEGAL_DATA_ADDRESS = 2
        ILLEGAL_DATA_VALUE = 3
        SERVER_DEVICE_FAILURE = 4
        ACKNOWLEDGE = 5
        SERVER_DEVICE_BUSY = 6
        MEMORY_PARITY_ERROR = 8
        GATEWAY_PATH_UNAVAILABLE = 10
        GATEWAY_TARGET_DEVICE_FAILED_TO_RESPOND = 11

    class _ModbusExceptionError(_ModbusError):
        def __init__(self, exception_code: int | None = None, message: str | None = None) -> None:
            code: int | _ExceptionCode | None = exception_code
            if code is None:
                code = getattr(self, "code", None)
            if code is not None and code in _ExceptionCode._value2member_map_:
                code = _ExceptionCode(code)
            self.exception_code = code
            super().__init__(message or f"Device returned Modbus exception code {code}")

    def _coded_error(name: str, code: _ExceptionCode) -> type[_ModbusExceptionError]:
        """Build one fixed-code subclass, as the library does."""
        return type(name, (_ModbusExceptionError,), {"code": code})

    _IllegalFunctionError = _coded_error("IllegalFunctionError", _ExceptionCode.ILLEGAL_FUNCTION)
    _IllegalDataAddressError = _coded_error("IllegalDataAddressError", _ExceptionCode.ILLEGAL_DATA_ADDRESS)
    _IllegalDataValueError = _coded_error("IllegalDataValueError", _ExceptionCode.ILLEGAL_DATA_VALUE)
    _ServerDeviceFailureError = _coded_error("ServerDeviceFailureError", _ExceptionCode.SERVER_DEVICE_FAILURE)
    _AcknowledgeError = _coded_error("AcknowledgeError", _ExceptionCode.ACKNOWLEDGE)
    _ServerDeviceBusyError = _coded_error("ServerDeviceBusyError", _ExceptionCode.SERVER_DEVICE_BUSY)
    _MemoryParityError = _coded_error("MemoryParityError", _ExceptionCode.MEMORY_PARITY_ERROR)
    _GatewayPathUnavailableError = _coded_error("GatewayPathUnavailableError", _ExceptionCode.GATEWAY_PATH_UNAVAILABLE)
    _GatewayTargetError = _coded_error("GatewayTargetError", _ExceptionCode.GATEWAY_TARGET_DEVICE_FAILED_TO_RESPOND)

    class _ModbusUnit:
        def __init__(self, connection: "_ModbusConnection", unit_id: int) -> None:
            self._connection = connection
            self.unit_id = unit_id

        @property
        def connected(self) -> bool:
            return self._connection.connected

        async def read_holding_registers(self, address: int, count: int) -> list[int]:
            raise _ModbusConnectionError("test Modbus unit has no configured holding data")

        async def read_input_registers(self, address: int, count: int) -> list[int]:
            raise _ModbusConnectionError("test Modbus unit has no configured input data")

        async def write_registers(self, address: int, values: list[int]) -> None:
            raise _ModbusConnectionError("test Modbus unit has no configured write target")

        async def read_coils(self, address: int, count: int) -> list[bool]:
            raise _ModbusConnectionError("test Modbus unit has no configured coil data")

        async def write_coil(self, address: int, value: bool) -> None:
            raise _ModbusConnectionError("test Modbus unit has no configured coil write target")

    class _ModbusConnection:
        def __init__(
            self,
            params: _ModbusTcpParams,
            *,
            timeout: float = 3,
            message_spacing: float = 0.0,
            connect_delay: float = 0.0,
        ) -> None:
            self.params = params
            self.timeout = timeout
            self.message_spacing = message_spacing
            self.connect_delay = connect_delay
            self.connected = False
            self.closed = False

        def for_unit(self, unit_id: int) -> _ModbusUnit:
            return _ModbusUnit(self, unit_id)

        async def connect(self) -> None:
            if self.closed:
                raise _ClientClosedError("connection is closed")
            self.connected = True

        async def close(self) -> None:
            self.connected = False
            self.closed = True

    modbus_connection.ModbusTcpParams = _ModbusTcpParams
    modbus_connection.ModbusUnit = _ModbusUnit
    modbus_connection.ModbusError = _ModbusError
    modbus_connection.ModbusConnectionError = _ModbusConnectionError
    modbus_connection.ClientClosedError = _ClientClosedError
    modbus_connection.ModbusTimeoutError = _ModbusTimeoutError
    modbus_connection.ModbusProtocolError = _ModbusProtocolError
    modbus_connection.ModbusDesyncError = _ModbusDesyncError
    modbus_connection.ModbusExceptionError = _ModbusExceptionError
    modbus_connection.ExceptionCode = _ExceptionCode
    modbus_connection.IllegalFunctionError = _IllegalFunctionError
    modbus_connection.IllegalDataAddressError = _IllegalDataAddressError
    modbus_connection.IllegalDataValueError = _IllegalDataValueError
    modbus_connection.ServerDeviceFailureError = _ServerDeviceFailureError
    modbus_connection.AcknowledgeError = _AcknowledgeError
    modbus_connection.ServerDeviceBusyError = _ServerDeviceBusyError
    modbus_connection.MemoryParityError = _MemoryParityError
    modbus_connection.GatewayPathUnavailableError = _GatewayPathUnavailableError
    modbus_connection.GatewayTargetError = _GatewayTargetError

    exceptions_mod = ModuleType("modbus_connection.exceptions")
    sys.modules["modbus_connection.exceptions"] = exceptions_mod
    for name in (
        "ModbusError",
        "ModbusConnectionError",
        "ClientClosedError",
        "ModbusTimeoutError",
        "ModbusProtocolError",
        "ModbusDesyncError",
        "ModbusExceptionError",
        "ExceptionCode",
        "IllegalFunctionError",
        "IllegalDataAddressError",
        "IllegalDataValueError",
        "ServerDeviceFailureError",
        "AcknowledgeError",
        "ServerDeviceBusyError",
        "MemoryParityError",
        "GatewayPathUnavailableError",
        "GatewayTargetError",
    ):
        setattr(exceptions_mod, name, getattr(modbus_connection, name))

    tmodbus_mod = ModuleType("modbus_connection.tmodbus")
    tmodbus_mod.ModbusConnection = _ModbusConnection
    sys.modules["modbus_connection.tmodbus"] = tmodbus_mod
    modbus_connection.tmodbus = tmodbus_mod


_stub_modbus_connection()


# ---------------------------------------------------------------------------
# Stub voluptuous
# ---------------------------------------------------------------------------


def _stub_voluptuous() -> None:
    global vol

    # Prefer the real library when it is installed. It ships with Home
    # Assistant, so CI always has it, and the stub below only validates by
    # returning its input unchanged — against it a service schema that
    # rejected valid calls would look exactly like a correct one.
    try:
        import voluptuous as _real_voluptuous

        vol = _real_voluptuous
        return
    except ImportError:
        pass

    vol = ModuleType("voluptuous")
    sys.modules["voluptuous"] = vol

    def _schema_factory(schema):
        return schema

    class _Required:
        def __init__(self, key, default=None, msg=None, description=None, **kwargs):
            self.key = key
            self.default = default
            self.description = description

        def __hash__(self):
            return hash(self.key)

        def __eq__(self, other):
            if isinstance(other, _Required):
                return self.key == other.key
            return self.key == other

    class _Optional:
        def __init__(self, key, default=None, msg=None, description=None, **kwargs):
            self.key = key
            self.default = default
            # Real voluptuous accepts ``description`` (used by HA to mark fields
            # as advanced, set suggested values, etc.). The stub ignores the
            # contents but must accept the argument so schema definitions that
            # use it load under the test stub.
            self.description = description

        def __hash__(self):
            return hash(self.key)

        def __eq__(self, other):
            if isinstance(other, _Optional):
                return self.key == other.key
            return self.key == other

    class _Schema:
        def __init__(self, schema, extra=None):
            self._schema = schema
            self.extra = extra

        @property
        def schema(self):
            """Mirror voluptuous, which exposes the raw schema mapping."""
            return self._schema

        def __call__(self, data):
            return data

        def extend(self, schema, extra=None):
            combined = {**self._schema, **schema}
            return _Schema(combined, extra=extra)

    vol.Schema = _Schema
    vol.Required = _Required
    vol.Optional = _Optional
    vol.ALLOW_EXTRA = "allow_extra"
    vol.All = lambda *a, **kw: a[0] if a else None
    vol.Coerce = lambda t: t
    vol.In = lambda values: values
    vol.Range = lambda **kw: None
    vol.Invalid = type("Invalid", (Exception,), {})


_stub_voluptuous()


# ---------------------------------------------------------------------------
# Stub out the entire homeassistant package tree so tests run without HA
# ---------------------------------------------------------------------------


def _make_module(name: str) -> ModuleType:
    mod = ModuleType(name)
    sys.modules[name] = mod
    return mod


def _stub_homeassistant() -> None:
    if "homeassistant" in sys.modules:
        return

    # Top-level
    ha = _make_module("homeassistant")
    ha.config_entries = _make_module("homeassistant.config_entries")
    ha.data_entry_flow = _make_module("homeassistant.data_entry_flow")
    ha.const = _make_module("homeassistant.const")
    ha.core = _make_module("homeassistant.core")
    ha.exceptions = _make_module("homeassistant.exceptions")
    ha.loader = _make_module("homeassistant.loader")
    ha.util = _make_module("homeassistant.util")
    ha.util.json = _make_module("homeassistant.util.json")
    ha.util.dt = _make_module("homeassistant.util.dt")
    ha.util.dt.DEFAULT_TIME_ZONE = None
    ha.util.dt.get_default_time_zone = lambda: ha.util.dt.DEFAULT_TIME_ZONE
    ha.util.dt.as_utc = lambda value: (
        value.replace(tzinfo=UTC).astimezone(UTC) if value.tzinfo is None else value.astimezone(UTC)
    )
    ha.util.dt.now = lambda time_zone=None: datetime.now(time_zone).astimezone(
        time_zone or ha.util.dt.DEFAULT_TIME_ZONE
    )
    ha.util.dt.as_local = lambda value: (
        value.replace(tzinfo=UTC).astimezone(ha.util.dt.DEFAULT_TIME_ZONE)
        if value.tzinfo is None
        else value.astimezone(ha.util.dt.DEFAULT_TIME_ZONE)
    )

    # homeassistant.util.unit_conversion.TemperatureConverter, reproduced from
    # the real implementation: the temperature scales
    # do not share a zero point, so each pair has its own formula, and an
    # unknown unit raises rather than returning a wrong number.
    ha.util.unit_conversion = _make_module("homeassistant.util.unit_conversion")

    class _TemperatureConverter:
        @staticmethod
        def convert(value: float, from_unit: str, to_unit: str) -> float:
            if from_unit == to_unit:
                return value
            as_celsius = {
                "°C": lambda temperature: temperature,
                "°F": lambda temperature: (temperature - 32.0) / 1.8,
                "K": lambda temperature: temperature - 273.15,
            }
            from_celsius = {
                "°C": lambda temperature: temperature,
                "°F": lambda temperature: temperature * 1.8 + 32.0,
                "K": lambda temperature: temperature + 273.15,
            }
            if from_unit not in as_celsius or to_unit not in from_celsius:
                raise ValueError(f"{from_unit} is not a recognized temperature unit")
            return from_celsius[to_unit](as_celsius[from_unit](value))

    ha.util.unit_conversion.TemperatureConverter = _TemperatureConverter
    ha.components = _make_module("homeassistant.components")
    ha.components.repairs = _make_module("homeassistant.components.repairs")

    # homeassistant.components.network — the config flow's network scan asks
    # for the default-routed adapter to pre-fill the scan subnet. The stub
    # answers from STUB_ADAPTERS so tests can shape the adapter list; tests
    # that need finer control monkeypatch the `async_get_adapters` name
    # imported into custom_components.idm_heatpump.network_scan.
    network_mod = _make_module("homeassistant.components.network")
    network_mod.STUB_ADAPTERS = [
        {
            "name": "eth0",
            "enabled": True,
            "auto": True,
            "default": True,
            "ipv4": [{"address": "192.168.1.10", "network_prefix": 24}],
            "ipv6": [],
        }
    ]

    async def _async_get_adapters(_hass: object) -> list[dict[str, object]]:
        return list(network_mod.STUB_ADAPTERS)

    network_mod.async_get_adapters = _async_get_adapters
    ha.components.network = network_mod

    # homeassistant.components.device_automation and the event trigger the
    # integration's device triggers delegate to
    device_automation_mod = _make_module("homeassistant.components.device_automation")
    ha.components.device_automation = device_automation_mod
    device_automation_mod.DEVICE_TRIGGER_BASE_SCHEMA = vol.Schema(
        {vol.Required("platform"): str, vol.Required("domain"): str, vol.Required("device_id"): str}
    )
    homeassistant_mod = _make_module("homeassistant.components.homeassistant")
    ha.components.homeassistant = homeassistant_mod
    triggers_mod = _make_module("homeassistant.components.homeassistant.triggers")
    homeassistant_mod.triggers = triggers_mod
    event_trigger_mod = _make_module("homeassistant.components.homeassistant.triggers.event")
    triggers_mod.event = event_trigger_mod
    event_trigger_mod.TRIGGER_SCHEMA = vol.Schema({vol.Required("platform"): str}, extra=vol.ALLOW_EXTRA)

    async def _async_attach_event_trigger(hass, config, action, trigger_info, *, platform_type="event"):
        return lambda: None

    event_trigger_mod.async_attach_trigger = _async_attach_event_trigger

    # homeassistant.const values used in the integration
    ha.const.CONF_HOST = "host"
    ha.const.CONF_PORT = "port"
    ha.const.CONF_NAME = "name"
    ha.const.CONF_DEVICE_ID = "device_id"
    ha.const.CONF_DOMAIN = "domain"
    ha.const.CONF_PLATFORM = "platform"
    ha.const.CONF_TYPE = "type"
    ha.const.Platform = MagicMock()
    ha.const.PERCENTAGE = "%"
    ha.const.ATTR_UNIT_OF_MEASUREMENT = "unit_of_measurement"

    class _UnitOfTemperature:
        CELSIUS = "°C"
        FAHRENHEIT = "°F"
        KELVIN = "K"

    class _UnitOfPower:
        KILO_WATT = "kW"
        WATT = "W"

    class _UnitOfEnergy:
        KILO_WATT_HOUR = "kWh"

    class _UnitOfTime:
        MINUTES = "min"

    units = sys.modules["homeassistant.const"]
    units.CONF_HOST = "host"
    units.CONF_PORT = "port"
    units.CONF_NAME = "name"
    units.CONF_DEVICE_ID = "device_id"
    units.CONF_DOMAIN = "domain"
    units.CONF_PLATFORM = "platform"
    units.CONF_TYPE = "type"
    units.Platform = MagicMock()
    units.PERCENTAGE = "%"
    units.ATTR_UNIT_OF_MEASUREMENT = "unit_of_measurement"
    units.UnitOfTemperature = _UnitOfTemperature
    units.UnitOfPower = _UnitOfPower
    units.UnitOfEnergy = _UnitOfEnergy
    units.UnitOfTime = _UnitOfTime

    # homeassistant.core
    ha.core.HomeAssistant = MagicMock

    def _callback(func):
        """Mirror homeassistant.core.callback: mark the function as loop-safe.

        Home Assistant decides from this marker whether a listener runs on the
        event loop or in an executor thread, so the stub has to set it too or
        tests cannot tell a decorated listener from an undecorated one.
        """
        func._hass_callback = True
        return func

    ha.core.callback = _callback
    ha.core.ServiceCall = MagicMock
    ha.core.ServiceResponse = MagicMock
    ha.core.SupportsResponse = MagicMock()
    ha.core.SupportsResponse.OPTIONAL = "optional"
    ha.core.SupportsResponse.ONLY = "only"

    class _Event:
        """Minimal stand-in for homeassistant.core.Event."""

        def __init__(self, event_type="", data=None):
            self.event_type = event_type
            self.data = data or {}

    ha.core.Event = _Event
    ha.util.json.JsonValueType = object
    ha.data_entry_flow.section = lambda schema, options=None: schema

    class _RepairsFlow:
        def async_show_form(self, *, step_id, data_schema=None, errors=None, description_placeholders=None):
            return {
                "type": "form",
                "step_id": step_id,
                "errors": errors or {},
                "data_schema": data_schema,
                "description_placeholders": description_placeholders,
            }

        def async_create_entry(self, title="", data=None):
            return {"type": "create_entry", "title": title, "data": data or {}}

        def async_abort(self, *, reason):
            return {"type": "abort", "reason": reason}

    ha.components.repairs.RepairsFlow = _RepairsFlow
    ha.components.repairs.RepairsFlowResult = dict

    # homeassistant.exceptions
    class _HomeAssistantError(Exception):
        def __init__(
            self, *args, translation_domain=None, translation_key=None, translation_placeholders=None, **kwargs
        ):
            super().__init__(*args)
            self.translation_domain = translation_domain
            self.translation_key = translation_key
            self.translation_placeholders = translation_placeholders or {}

    class _ServiceValidationError(_HomeAssistantError):
        pass

    class _ConfigEntryNotReady(Exception):
        pass

    class _ConfigEntryError(_HomeAssistantError):
        pass

    ha.exceptions.HomeAssistantError = _HomeAssistantError
    ha.exceptions.ServiceValidationError = _ServiceValidationError
    ha.exceptions.ConfigEntryNotReady = _ConfigEntryNotReady
    ha.exceptions.ConfigEntryError = _ConfigEntryError
    sys.modules["homeassistant.exceptions"] = ha.exceptions

    # homeassistant.config_entries
    class _ConfigEntryState(Enum):
        LOADED = "loaded"
        NOT_LOADED = "not_loaded"
        SETUP_ERROR = "setup_error"
        MIGRATION_ERROR = "migration_error"
        SETUP_RETRY = "setup_retry"
        FAILED_UNLOAD = "failed_unload"

    class _ConfigEntry:
        def __init__(self):
            self.entry_id = "test_entry_id"
            self.data = {}
            self.options = {}
            self.title = "Test IDM"
            self.runtime_data = None
            self.state = _ConfigEntryState.LOADED
            self.unique_id = None
            self.version = 1
            self.minor_version = 1

        def __class_getitem__(cls, item):
            return cls

        def as_dict(self):
            return {"data": self.data, "options": self.options}

        def add_update_listener(self, *a, **kw):
            return lambda: None

        def async_on_unload(self, *a, **kw):
            pass

    class _ConfigEntryBaseFlow:
        """Mirror of homeassistant.config_entries.ConfigEntryBaseFlow.

        Home Assistant shares the form helpers between config and options flows
        through this base, and the integration builds its own shared option
        steps on it, so the stub needs the same hierarchy.
        """

        def __init__(self):
            self._data = {}
            self._options = {}
            self.hass = None

        def async_show_form(self, *, step_id, data_schema=None, errors=None, description_placeholders=None):
            return {
                "type": "form",
                "step_id": step_id,
                "errors": errors or {},
                "data_schema": data_schema,
                "description_placeholders": description_placeholders,
            }

        def async_show_menu(self, *, step_id, menu_options, description_placeholders=None, **kwargs):
            return {
                "type": "menu",
                "step_id": step_id,
                "menu_options": menu_options,
            }

        def async_abort(self, reason):
            return {"type": "abort", "reason": reason}

        def add_suggested_values_to_schema(self, schema, suggested_values):
            return schema

    class _ConfigFlow(_ConfigEntryBaseFlow):
        VERSION = 1
        MINOR_VERSION = 1

        def __init_subclass__(cls, domain=None, **kwargs):
            super().__init_subclass__(**kwargs)
            if domain:
                cls.DOMAIN = domain

        def async_create_entry(self, title="", data=None, options=None):
            return {"type": "create_entry", "title": title, "data": data or {}, "options": options or {}}

        def async_update_reload_and_abort(self, entry, data_updates=None, **kwargs):
            return {"type": "abort", "reason": "reconfigure_successful"}

        def async_update_and_abort(self, entry, data_updates=None, **kwargs):
            return {"type": "abort", "reason": "reconfigure_successful"}

        async def async_set_unique_id(self, unique_id):
            pass

        def _abort_if_unique_id_configured(self):
            pass

        def _async_abort_entries_match(self, match_dict=None):
            pass

        def _get_reconfigure_entry(self):
            return MagicMock()

        @staticmethod
        def async_get_options_flow(config_entry):
            return MagicMock()

    class _OptionsFlow(_ConfigEntryBaseFlow):
        def __init__(self):
            super().__init__()
            self.config_entry = MagicMock()

        def async_create_entry(self, data=None):
            return {"type": "create_entry", "data": data or {}}

    ha.config_entries.ConfigEntry = _ConfigEntry
    ha.config_entries.ConfigEntryBaseFlow = _ConfigEntryBaseFlow
    ha.config_entries.ConfigFlowResult = dict
    ha.config_entries.ConfigFlow = _ConfigFlow
    ha.config_entries.OptionsFlow = _OptionsFlow
    ha.config_entries.ConfigEntryState = _ConfigEntryState
    sys.modules["homeassistant.config_entries"] = ha.config_entries

    # homeassistant.helpers
    helpers = _make_module("homeassistant.helpers")

    # homeassistant.helpers.intent (used by the conversation agent)
    intent_mod = _make_module("homeassistant.helpers.intent")
    helpers.intent = intent_mod

    class _IntentResponse:
        def __init__(self, language: str | None = None) -> None:
            self.language = language
            self.speech = {}

        def async_set_speech(self, text: str, *args, **kwargs) -> None:
            self.speech["plain"] = text

    intent_mod.IntentResponse = _IntentResponse

    # homeassistant.helpers.storage
    storage_mod = _make_module("homeassistant.helpers.storage")
    helpers.storage = storage_mod

    class _Store:
        def __init__(self, hass, version, key):
            self.hass = hass
            self.version = version
            self.key = key
            self.data = None

        def __class_getitem__(cls, item):
            return cls

        async def async_load(self):
            return self.data

        async def async_save(self, data):
            self.data = data

        def async_delay_save(self, data_func, delay):
            self.data = data_func()

    storage_mod.Store = _Store

    # homeassistant.helpers.aiohttp_client
    aiohttp_client_mod = _make_module("homeassistant.helpers.aiohttp_client")
    helpers.aiohttp_client = aiohttp_client_mod

    def _async_get_clientsession(hass, *args, **kwargs):
        """Return one shared session per stubbed hass, like Home Assistant does."""
        session = getattr(hass, "_stub_shared_session", None)
        if session is None:
            session = MagicMock(name="shared_clientsession")
            session.close = AsyncMock()
            try:
                hass._stub_shared_session = session
            except AttributeError:
                pass
        return session

    def _async_create_clientsession(hass, *args, **kwargs):
        """Return a fresh session that the caller owns, like Home Assistant does."""
        session = MagicMock(name="created_clientsession")
        session.close = AsyncMock()
        return session

    aiohttp_client_mod.async_get_clientsession = _async_get_clientsession
    aiohttp_client_mod.async_create_clientsession = _async_create_clientsession

    # homeassistant.helpers.update_coordinator
    update_coordinator_mod = _make_module("homeassistant.helpers.update_coordinator")
    helpers.update_coordinator = update_coordinator_mod

    class _DataUpdateCoordinator:
        def __init__(self, hass, logger, *, config_entry=None, name="", update_interval=None):
            self.hass = hass
            self.name = name
            self.update_interval = update_interval
            self.config_entry = config_entry
            self.data = None
            self.last_update_success = True
            self._listeners = []
            # Mirrors homeassistant.helpers.update_coordinator: async_shutdown
            # sets the flag, and a refresh requested afterwards is ignored.
            # Without this the stub hid the missing super().async_shutdown()
            # call that let a scheduled poll outlive a config entry unload.
            self._shutdown_requested = False
            self.shutdown_called = False
            self.refresh_requests = 0

        def __class_getitem__(cls, item):
            return cls

        def async_update_listeners(self):
            for listener in self._listeners:
                listener()

        def async_add_listener(self, update_callback):
            self._listeners.append(update_callback)

            def _remove_listener() -> None:
                if update_callback in self._listeners:
                    self._listeners.remove(update_callback)

            return _remove_listener

        async def async_config_entry_first_refresh(self):
            pass

        async def async_request_refresh(self):
            if self._shutdown_requested:
                return
            self.refresh_requests += 1

        async def async_shutdown(self):
            self._shutdown_requested = True
            self.shutdown_called = True

    class _CoordinatorEntity:
        _attr_has_entity_name = False

        def __init__(self, coordinator):
            self.coordinator = coordinator
            self._attr_unique_id = None
            self._attr_device_info = None
            self._on_remove_callbacks: list[Any] = []

        def __class_getitem__(cls, item):
            return cls

        @property
        def available(self) -> bool:
            return self.coordinator.last_update_success

        async def async_added_to_hass(self) -> None:
            pass

        def async_on_remove(self, callback) -> None:
            """Collect removal callbacks like the real Home Assistant base."""
            self._on_remove_callbacks.append(callback)

        def _handle_coordinator_update(self) -> None:
            """Refresh the entity state, as the real Home Assistant base does."""
            self.async_write_ha_state()

        def async_write_ha_state(self):
            pass

    class _UpdateFailed(Exception):
        pass

    update_coordinator_mod.DataUpdateCoordinator = _DataUpdateCoordinator
    update_coordinator_mod.CoordinatorEntity = _CoordinatorEntity
    update_coordinator_mod.UpdateFailed = _UpdateFailed

    # homeassistant.helpers.selector
    selector_mod = _make_module("homeassistant.helpers.selector")
    helpers.selector = selector_mod
    for cls_name in [
        "BooleanSelector",
        "BooleanSelectorConfig",
        "EntitySelector",
        "EntitySelectorConfig",
        "NumberSelector",
        "NumberSelectorConfig",
        "NumberSelectorMode",
        "SelectOptionDict",
        "SelectSelector",
        "SelectSelectorConfig",
        "SelectSelectorMode",
        "TextSelector",
        "TextSelectorConfig",
        "TextSelectorType",
    ]:
        setattr(selector_mod, cls_name, MagicMock())

    # homeassistant.helpers.entity
    entity_mod = _make_module("homeassistant.helpers.entity")
    helpers.entity = entity_mod

    class _EntityCategory(Enum):
        CONFIG = "config"
        DIAGNOSTIC = "diagnostic"

    class _EntityDescription:
        def __init__(self, key="", name="", **kwargs):
            self.key = key
            self.name = name
            for k, v in kwargs.items():
                setattr(self, k, v)

    entity_mod.EntityCategory = _EntityCategory
    ha.const.EntityCategory = _EntityCategory
    entity_mod.EntityDescription = _EntityDescription

    # homeassistant.helpers.device_registry
    device_registry_mod = _make_module("homeassistant.helpers.device_registry")
    helpers.device_registry = device_registry_mod

    class _DeviceInfo(dict):
        def __init__(self, identifiers=None, name=None, manufacturer=None, model=None, sw_version=None, **kwargs):
            super().__init__(
                identifiers=identifiers or set(),
                name=name,
                manufacturer=manufacturer,
                model=model,
                **kwargs,
            )
            if sw_version is not None:
                self["sw_version"] = sw_version

    device_registry_mod.DeviceInfo = _DeviceInfo

    class _ChildDeviceInfo(dict):
        """Child device info, as Home Assistant 2026.11 defines it.

        A child device is a logical part of its parent, so it carries no
        manufacturer, model, connections or via_device_id. The real class is a
        dataclass since 2026.11 (a TypedDict before); the integration only ever
        constructs it with keyword arguments, which both shapes accept, so a
        dict subclass mirrors what entity code observes.
        """

        def __init__(self, identifiers=None, name=None, parent_device_id=None, **kwargs):
            super().__init__(
                identifiers=identifiers or set(),
                name=name,
                parent_device_id=parent_device_id,
                **kwargs,
            )

    device_registry_mod.ChildDeviceInfo = _ChildDeviceInfo

    class _DeviceRegistry:
        def __init__(self):
            self.devices = {}
            self._by_identifiers = {}
            self._counter = 0
            self.removed = []

        def _new_entry(self, identifiers, config_entry_id):
            class _DeviceEntry:
                pass

            self._counter += 1
            entry = _DeviceEntry()
            entry.id = f"test-device-{self._counter}"
            entry.config_entries = {config_entry_id} - {None}
            entry.identifiers = set(identifiers)
            entry.parent_device_id = None
            self.devices[entry.id] = entry
            self._by_identifiers[frozenset(identifiers)] = entry.id
            return entry

        def async_get_or_create(self, **kwargs):
            # Minimal stub mirroring HA's registry: one device per distinct
            # identifiers set (not per config entry), with a stable, unique
            # id, so precreate_main_device can cache distinct parent links for
            # the main device and each sub-device.
            identifiers = frozenset(kwargs.get("identifiers") or ())
            config_entry_id = kwargs.get("config_entry_id")
            existing_id = self._by_identifiers.get(identifiers)
            if existing_id is not None:
                entry = self.devices[existing_id]
                if entry.parent_device_id is not None:
                    # Home Assistant refuses to re-register a child device as a
                    # main device instead of silently converting it back.
                    raise AssertionError(f"identifiers {sorted(identifiers)} belong to child device {entry.id}")
                if config_entry_id is not None:
                    entry.config_entries.add(config_entry_id)
                return entry

            return self._new_entry(identifiers, config_entry_id)

        def async_get_or_create_child(self, **kwargs):
            # Mirrors the 2026.9 contract: the parent must already exist and
            # must not itself be a child, a device whose identifiers already
            # exist is converted while keeping its id, and reparenting is
            # rejected.
            identifiers = frozenset(kwargs.get("identifiers") or ())
            config_entry_id = kwargs.get("config_entry_id")
            parent_device_id = kwargs["parent_device_id"]

            parent = self.devices.get(parent_device_id)
            if parent is None:
                raise AssertionError(f"parent_device_id {parent_device_id} is not a registered device id")
            if parent.parent_device_id is not None:
                raise AssertionError("a child device can't be the parent of another child device")

            existing_id = self._by_identifiers.get(identifiers)
            if existing_id is not None:
                entry = self.devices[existing_id]
                if entry.parent_device_id not in (None, parent_device_id):
                    raise AssertionError("reparenting is not supported")
                entry.parent_device_id = parent_device_id
                if config_entry_id is not None:
                    entry.config_entries.add(config_entry_id)
                return entry

            entry = self._new_entry(identifiers, config_entry_id)
            entry.parent_device_id = parent_device_id
            return entry

        def async_update_device(self, device_id, **kwargs):
            return None

        def async_remove_device(self, device_id):
            self.removed.append(device_id)
            entry = self.devices.pop(device_id, None)
            if entry is None:
                return
            self._by_identifiers.pop(frozenset(entry.identifiers), None)
            for child_id in [child.id for child in list(self.devices.values()) if child.parent_device_id == device_id]:
                self.async_remove_device(child_id)

    device_registry_mod.async_get = MagicMock(return_value=_DeviceRegistry())
    device_registry_mod.async_entries_for_config_entry = lambda registry, entry_id: [
        device
        for device in registry.devices.values()
        if entry_id in getattr(device, "config_entries", set()) and device.parent_device_id is None
    ]
    device_registry_mod.async_child_entries_for_config_entry = lambda registry, entry_id: [
        device
        for device in registry.devices.values()
        if entry_id in getattr(device, "config_entries", set()) and device.parent_device_id is not None
    ]
    device_registry_mod.async_entries_for_parent_device = lambda registry, parent_device_id: [
        device for device in registry.devices.values() if device.parent_device_id == parent_device_id
    ]

    # homeassistant.helpers.entity_registry
    entity_registry_mod = _make_module("homeassistant.helpers.entity_registry")
    helpers.entity_registry = entity_registry_mod

    class _RegistryEntry:
        def __init__(self, entity_id="sensor.test", unique_id="test", config_entry_id=None):
            self.entity_id = entity_id
            self.unique_id = unique_id
            self.config_entry_id = config_entry_id

    class _EntityRegistry:
        def __init__(self):
            self.entities = {}

        def async_get(self, entity_id):
            return self.entities.get(entity_id)

        def async_get_entity_id(self, domain, platform, unique_id):
            return next((entry.entity_id for entry in self.entities.values() if entry.unique_id == unique_id), None)

        def async_remove(self, entity_id):
            self.entities.pop(entity_id, None)

        def async_update_entity(self, entity_id, *, new_unique_id):
            entry = self.entities[entity_id]
            entry.unique_id = new_unique_id
            return entry

    entity_registry_mod.async_get = MagicMock(return_value=_EntityRegistry())
    entity_registry_mod.async_entries_for_config_entry = lambda registry, entry_id: [
        entry for entry in registry.entities.values() if entry.config_entry_id == entry_id
    ]
    entity_registry_mod.async_entries_for_device = lambda registry, device_id, include_disabled_entities=False: [
        entry
        for entry in registry.entities.values()
        if getattr(entry, "device_id", None) == device_id
        and (include_disabled_entities or not getattr(entry, "disabled_by", None))
    ]

    # homeassistant.helpers.issue_registry
    issue_registry_mod = _make_module("homeassistant.helpers.issue_registry")
    helpers.issue_registry = issue_registry_mod

    class _IssueSeverity(Enum):
        CRITICAL = "critical"
        ERROR = "error"
        WARNING = "warning"

    issue_registry_mod.IssueSeverity = _IssueSeverity
    issue_registry_mod.async_create_issue = MagicMock()
    issue_registry_mod.async_delete_issue = MagicMock()
    issue_registry = MagicMock()
    issue_registry.async_get_issue.return_value = None
    issue_registry_mod.async_get = MagicMock(return_value=issue_registry)

    # homeassistant.helpers.entity_platform
    entity_platform_mod = _make_module("homeassistant.helpers.entity_platform")
    helpers.entity_platform = entity_platform_mod
    entity_platform_mod.AddEntitiesCallback = MagicMock

    # homeassistant.helpers.event
    event_mod = _make_module("homeassistant.helpers.event")
    helpers.event = event_mod
    event_mod.async_track_time_interval = MagicMock(return_value=MagicMock())
    event_mod.async_track_state_change_event = MagicMock(return_value=MagicMock())

    # homeassistant.helpers.config_validation
    cv_mod = _make_module("homeassistant.helpers.config_validation")
    helpers.config_validation = cv_mod
    cv_mod.config_entry_only_config_schema = lambda domain: {}
    # Mirrors homeassistant.helpers.config_validation: the fields a service
    # declared with ``target:`` receives alongside its own, plus the handful of
    # validators the service schemas use.
    cv_mod.string = str
    cv_mod.boolean = bool
    cv_mod.ensure_list = lambda value: value if isinstance(value, list) else [] if value is None else [value]
    cv_mod.entity_ids = lambda value: value
    cv_mod.TARGET_SERVICE_FIELDS = {
        vol.Optional("entity_id"): object,
        vol.Optional("device_id"): object,
        vol.Optional("area_id"): object,
        vol.Optional("floor_id"): object,
        vol.Optional("label_id"): object,
    }

    # homeassistant.components stubs
    components = _make_module("homeassistant.components")
    components.http = _make_module("homeassistant.components.http")
    components.http.HomeAssistantView = type("HomeAssistantView", (), {})
    helpers_http = _make_module("homeassistant.helpers.http")
    helpers_http.KEY_HASS = "hass"
    components.ai_task = _make_module("homeassistant.components.ai_task")
    components.ai_task.async_generate_data = AsyncMock()

    # homeassistant.components.conversation (agent platform base classes)
    conversation_mod = _make_module("homeassistant.components.conversation")
    components.conversation = conversation_mod

    class _ConversationEntity:
        """Minimal stand-in for the real ConversationEntity base class."""

        _attr_supported_languages: ClassVar[list[str]] = []

        def __init_subclass__(cls, **kwargs) -> None:
            super().__init_subclass__(**kwargs)

        @property
        def supported_languages(self) -> list[str]:
            """Mirror the real base class's attribute-backed property."""
            return self._attr_supported_languages

    class _ConversationInput:
        def __init__(
            self,
            text: str,
            conversation_id: str | None = None,
            language: str = "de",
            context=None,
        ) -> None:
            self.text = text
            self.conversation_id = conversation_id
            self.language = language
            self.context = context

    class _ConversationResult:
        def __init__(self, conversation_id: str | None, response=None) -> None:
            self.conversation_id = conversation_id
            self.response = response

    conversation_mod.ConversationEntity = _ConversationEntity
    conversation_mod.ConversationInput = _ConversationInput
    conversation_mod.ConversationResult = _ConversationResult

    for platform in ["sensor", "binary_sensor", "number", "select", "switch", "diagnostics"]:
        mod = _make_module(f"homeassistant.components.{platform}")

        class _FakeEntityDescription:
            def __init__(self, key="", name="", **kwargs):
                self.key = key
                self.name = name
                for k, v in kwargs.items():
                    setattr(self, k, v)

        mod.SensorEntityDescription = type("SensorEntityDescription", (), {"__init__": _FakeEntityDescription.__init__})
        mod.BinarySensorEntityDescription = type(
            "BinarySensorEntityDescription", (), {"__init__": _FakeEntityDescription.__init__}
        )
        mod.NumberEntityDescription = type("NumberEntityDescription", (), {"__init__": _FakeEntityDescription.__init__})
        mod.SelectEntityDescription = type("SelectEntityDescription", (), {"__init__": _FakeEntityDescription.__init__})
        mod.SwitchEntityDescription = type("SwitchEntityDescription", (), {"__init__": _FakeEntityDescription.__init__})

        # Device/state class enums
        mod.SensorDeviceClass = MagicMock()
        mod.SensorDeviceClass.TEMPERATURE = "temperature"
        mod.SensorDeviceClass.TEMPERATURE_DELTA = "temperature_delta"
        mod.SensorDeviceClass.POWER = "power"
        mod.SensorDeviceClass.ENERGY = "energy"
        mod.SensorDeviceClass.HUMIDITY = "humidity"
        mod.SensorDeviceClass.ENUM = "enum"
        mod.SensorDeviceClass.VOLUME_FLOW_RATE = "volume_flow_rate"
        mod.SensorStateClass = MagicMock()
        mod.SensorStateClass.MEASUREMENT = "measurement"
        mod.SensorStateClass.TOTAL_INCREASING = "total_increasing"
        mod.BinarySensorDeviceClass = MagicMock()
        mod.NumberDeviceClass = MagicMock()
        mod.NumberMode = MagicMock()
        mod.NumberMode.BOX = "box"
        mod.NumberMode.SLIDER = "slider"

        # Entity base classes for each platform
        class _SensorEntity:
            pass

        class _BinarySensorEntity:
            pass

        class _NumberEntity:
            pass

        class _SelectEntity:
            pass

        class _SwitchEntity:
            pass

        mod.SensorEntity = _SensorEntity
        mod.BinarySensorEntity = _BinarySensorEntity
        mod.NumberEntity = _NumberEntity
        mod.SelectEntity = _SelectEntity
        mod.SwitchEntity = _SwitchEntity

        def _redact(data, keys):
            if not isinstance(data, dict):
                return data
            return {k: _redact(v, keys) for k, v in data.items() if k not in keys}

        mod.async_redact_data = _redact
        setattr(components, platform, mod)

    # ------------------------------------------------------------------
    # Additional platform stubs: button / climate / water_heater
    # These three are registered in PLATFORMS but were not previously
    # stubbed, so they could not be unit-tested (0 % coverage). The base
    # classes are trivial mixins over CoordinatorEntity; the real behaviour
    # lives in the integration code, so plain stubs suffice.
    # ------------------------------------------------------------------

    # homeassistant.const attribute used by climate.set_temperature
    ha.const.ATTR_TEMPERATURE = "temperature"
    sys.modules["homeassistant.const"].ATTR_TEMPERATURE = "temperature"

    # Button
    button_mod = _make_module("homeassistant.components.button")

    class _ButtonEntity:
        pass

    button_mod.ButtonEntity = _ButtonEntity
    components.button = button_mod

    # Climate
    climate_mod = _make_module("homeassistant.components.climate")

    class _HVACMode:
        OFF = "off"
        AUTO = "auto"
        HEAT = "heat"
        COOL = "cool"

    class _HVACAction:
        OFF = "off"
        IDLE = "idle"
        HEATING = "heating"
        COOLING = "cooling"

    class _ClimateEntityFeature:
        TARGET_TEMPERATURE = 1
        PRESET_MODE = 2
        TURN_OFF = 4
        TURN_ON = 8

    class _ClimateEntity:
        @property
        def current_temperature(self):
            return getattr(self, "native_current_temperature", None)

        @property
        def target_temperature(self):
            return getattr(self, "native_target_temperature", None)

        @property
        def temperature_unit(self):
            return getattr(self, "native_temperature_unit", getattr(self, "_attr_native_temperature_unit", None))

    climate_mod.ClimateEntity = _ClimateEntity
    # Real HA re-exports climate.const symbols onto the climate module, so mirror
    # that here — platform code and tests may import from either location.
    climate_mod.HVACMode = _HVACMode
    climate_mod.HVACAction = _HVACAction
    climate_mod.PRESET_NONE = "none"
    climate_mod.PRESET_ECO = "eco"
    climate_mod.PRESET_COMFORT = "comfort"
    climate_mod.ClimateEntityFeature = _ClimateEntityFeature
    components.climate = climate_mod

    climate_const_mod = _make_module("homeassistant.components.climate.const")
    climate_const_mod.HVACMode = _HVACMode
    climate_const_mod.HVACAction = _HVACAction
    climate_const_mod.PRESET_NONE = "none"
    climate_const_mod.PRESET_ECO = "eco"
    climate_const_mod.PRESET_COMFORT = "comfort"
    climate_const_mod.ClimateEntityFeature = _ClimateEntityFeature

    # Water heater
    water_heater_mod = _make_module("homeassistant.components.water_heater")

    class _WaterHeaterEntityFeature:
        TARGET_TEMPERATURE = 1

    class _WaterHeaterEntity:
        @property
        def current_temperature(self):
            return getattr(self, "native_current_temperature", None)

        @property
        def target_temperature(self):
            return getattr(self, "native_target_temperature", None)

        @property
        def temperature_unit(self):
            return getattr(self, "native_temperature_unit", getattr(self, "_attr_native_temperature_unit", None))

    water_heater_mod.STATE_HEAT_PUMP = "performance"
    water_heater_mod.WaterHeaterEntity = _WaterHeaterEntity
    water_heater_mod.WaterHeaterEntityFeature = _WaterHeaterEntityFeature
    components.water_heater = water_heater_mod

    # Per-component const modules: Home Assistant moved the component enums
    # into them (2026.10+) and ha_compat re-exports from there.
    binary_sensor_const_mod = _make_module("homeassistant.components.binary_sensor.const")
    binary_sensor_const_mod.BinarySensorDeviceClass = MagicMock()
    components.binary_sensor.BinarySensorDeviceClass = binary_sensor_const_mod.BinarySensorDeviceClass

    water_heater_const_mod = _make_module("homeassistant.components.water_heater.const")
    water_heater_const_mod.WaterHeaterEntityFeature = _WaterHeaterEntityFeature
    water_heater_mod.WaterHeaterEntityFeature = _WaterHeaterEntityFeature

    # Calendar (controller time programs, read-only)
    calendar_mod = _make_module("homeassistant.components.calendar")

    @dataclass(frozen=True)
    class _CalendarEvent:
        start: Any
        end: Any
        summary: str
        description: str | None = None
        uid: str | None = None

    class _CalendarEntity:
        @property
        def event(self):
            raise NotImplementedError

        async def async_get_events(self, hass, start, end):
            raise NotImplementedError

    calendar_mod.CalendarEntity = _CalendarEntity
    calendar_mod.CalendarEvent = _CalendarEvent
    components.calendar = calendar_mod

    # homeassistant.helpers.translation — the time-program observer loads its
    # level labels through it. The AsyncMock lets tests shape the answers.
    translation_mod = _make_module("homeassistant.helpers.translation")
    translation_mod.async_get_translations = AsyncMock(return_value={})
    helpers.translation = translation_mod

    ha.loader.async_get_integration = AsyncMock(return_value=MagicMock(manifest={"version": "0.5.0"}))


_stub_homeassistant()


# ---------------------------------------------------------------------------
# Stub idm_heatpump library when the pinned-compatible API is unavailable
# ---------------------------------------------------------------------------


def _stub_idm_heatpump() -> None:
    """Stub idm_heatpump when the installed package lacks the pinned API contract."""
    try:
        import idm_heatpump

        if all(
            hasattr(idm_heatpump, attribute)
            for attribute in (
                "DataType",
                "RegisterDef",
                "RegisterType",
                "IllegalAddressError",
                "RETRY_BACKOFF_BASE",
                "ModbusErrorContext",
            )
        ):
            return  # Real library installed — don't override
    except ImportError:
        pass

    # A locally installed but incompatible API may already have populated
    # package submodules before the capability check above rejected it. Purge
    # the whole tree so later imports cannot mix those modules with this stub.
    for module_name in tuple(sys.modules):
        if module_name == "idm_heatpump" or module_name.startswith("idm_heatpump."):
            sys.modules.pop(module_name, None)

    class DataType(Enum):
        FLOAT = "FLOAT"
        UCHAR = "UCHAR"
        INT8 = "INT8"
        INT16 = "INT16"
        UINT16 = "UINT16"
        BOOL = "BOOL"
        BITFLAG = "BITFLAG"

    class RegisterType(Enum):
        INPUT = "input"
        HOLDING = "holding"

    from idm_heatpump import IdmModbusError

    class IllegalAddressError(IdmModbusError):
        is_illegal_address = True

    # Mirror of idm_heatpump.client.DATATYPE_SENTINEL_DEFAULTS (Phase 6 / SENT-01).
    _STUB_DATATYPE_SENTINEL_DEFAULTS: dict[Any, tuple[int | float, ...]] = {
        DataType.FLOAT: (-1.0,),
        DataType.UCHAR: (255,),
        DataType.UINT16: (65535,),
        DataType.INT16: (-1, -32768),
    }

    @dataclass
    class RegisterDef:
        address: int
        datatype: DataType
        name: str
        unit: str | None = None
        multiplier: float = 1.0
        enum_options: dict[int, str] | None = None
        writable: bool = False
        binary: bool = False
        write_only: bool = False
        exclude_from_write: set[int] | None = None
        icon: str | None = None
        min_val: float | None = None
        max_val: float | None = None
        sentinel_values: tuple[int | float | str, ...] = ()
        enabled_by_default: bool = True
        state_class: Any = None

        @property
        def size(self) -> int:
            return 2 if self.datatype == DataType.FLOAT else 1

        @property
        def effective_sentinel_values(self) -> tuple[int | float | str, ...]:
            if self.sentinel_values:
                return self.sentinel_values
            return _STUB_DATATYPE_SENTINEL_DEFAULTS.get(self.datatype, ())

    @dataclass
    class IdmModelInfo:
        """Minimal model information compatible with idm-heatpump-api."""

        model_name: str
        active_heating_circuits: list[str]
        zone_modules: int
        has_solar: bool
        has_isc: bool
        has_pv: bool
        has_cascade: bool
        features: set[str] = field(default_factory=set)
        firmware_version: float | None = None

    @dataclass(frozen=True)
    class WriteSafetyResult:
        """Validated write plan before any Modbus packet is sent."""

        register: RegisterDef
        requested_value: Any
        encoded_registers: tuple[int, ...]
        dry_run: bool = False

    @dataclass(frozen=True)
    class IdmClientDiagnostics:
        """Sanitized diagnostics for the Modbus backend."""

        navigator_type: str
        modbus_connected: bool
        firmware: str | None = None
        last_error: str | None = None
        permanently_failed_registers: tuple[str, ...] = ()
        connection_suspect: bool = False

    @dataclass(frozen=True)
    class ModbusErrorContext:
        operation: str
        address: int
        count: int
        register_type: str
        error_type: str
        message: str
        attempt: int

    class IdmModbusClient:
        def __init__(
            self,
            host: str = "",
            port: int = 502,
            slave_id: int = 1,
            timeout: float = 10.0,
            max_retries: int = 3,
        ) -> None:
            self.host = host
            self.port = port
            self.slave_id = slave_id
            self.timeout = timeout
            self._model_info: IdmModelInfo | None = None
            self._client = None
            self._max_retries = max_retries
            self._lock = asyncio.Lock()
            self._register_failures: dict[str, int] = {}
            self._permanently_failed_registers: set[str] = set()

        @property
        def model_info(self) -> IdmModelInfo | None:
            return self._model_info

        def set_model_info(self, model_info: IdmModelInfo) -> None:
            self._model_info = model_info

        async def connect(self) -> None:
            if self._client is not None and getattr(self._client, "connected", False):
                return
            from idm_heatpump.client import AsyncModbusTcpClient

            self._client = AsyncModbusTcpClient(self.host, port=self.port)
            await self._client.connect()

        async def disconnect(self) -> None:
            if self._client is not None:
                self._client.close()
                self._client = None

        def _require_client(self) -> Any:
            from idm_heatpump import IdmConnectionError

            if self._client is None or not getattr(self._client, "connected", False):
                raise IdmConnectionError("Modbus client is not connected")
            return self._client

        def decode_value(self, registers: list[int], reg: RegisterDef) -> Any:
            if reg.datatype == DataType.FLOAT:
                if len(registers) < 2:
                    raise ValueError("not enough registers for float")
                raw = struct.pack("<HH", registers[0], registers[1])
                value = struct.unpack("<f", raw)[0]
                if math.isnan(value):
                    return None
                return value * reg.multiplier
            if reg.datatype in (DataType.UCHAR, DataType.BITFLAG):
                return registers[0] & 0xFF
            if reg.datatype == DataType.INT8:
                value = registers[0] & 0xFF
                return value - 0x100 if value & 0x80 else value
            if reg.datatype == DataType.INT16:
                value = registers[0] & 0xFFFF
                return value - 0x10000 if value & 0x8000 else value
            if reg.datatype == DataType.UINT16:
                return registers[0] & 0xFFFF
            if reg.datatype == DataType.BOOL:
                return bool(registers[0])
            return registers[0]

        def encode_value(self, value: Any, reg: RegisterDef) -> list[int]:
            numeric = float(value) / reg.multiplier if reg.multiplier else float(value)
            if reg.datatype == DataType.FLOAT:
                return list(struct.unpack("<HH", struct.pack("<f", numeric)))
            if reg.datatype in (DataType.UCHAR, DataType.INT8, DataType.BITFLAG):
                return [int(value) & 0xFF]
            if reg.datatype in (DataType.INT16, DataType.UINT16):
                return [int(value) & 0xFFFF]
            if reg.datatype == DataType.BOOL:
                return [1 if value else 0]
            return [int(value)]

        async def read_register(self, reg: RegisterDef) -> Any:
            client = self._require_client()
            result = await client.read_input_registers(reg.address, reg.size, slave=self.slave_id)
            if result.isError():
                from idm_heatpump import IdmDeviceError

                raise IdmDeviceError("Modbus read error")
            return self.decode_value(result.registers, reg)

        def simulate_write(self, reg: RegisterDef, value: Any, *, dry_run: bool = True) -> WriteSafetyResult:
            if not reg.writable:
                raise ValueError(f"Register {reg.name} is read-only")
            if reg.min_val is not None and value < reg.min_val:
                raise ValueError(f"Value below minimum {reg.min_val}")
            if reg.max_val is not None and value > reg.max_val:
                raise ValueError(f"Value above maximum {reg.max_val}")
            return WriteSafetyResult(reg, value, tuple(self.encode_value(value, reg)), dry_run=dry_run)

        def get_last_error_context(self) -> ModbusErrorContext | None:
            return None

        def get_diagnostics(self) -> IdmClientDiagnostics:
            return IdmClientDiagnostics(
                navigator_type="unknown",
                modbus_connected=bool(self._client and getattr(self._client, "connected", False)),
                permanently_failed_registers=tuple(sorted(self._permanently_failed_registers)),
            )

        async def write_register(self, reg: RegisterDef, value: Any) -> None:
            plan = self.simulate_write(reg, value, dry_run=False)
            client = self._require_client()
            result = await client.write_registers(
                reg.address,
                list(plan.encoded_registers),
                slave=self.slave_id,
            )
            if result.isError():
                from idm_heatpump import IdmDeviceError

                raise IdmDeviceError("Modbus write error")

        def _group_registers(self, regs: list[RegisterDef]) -> list[list[RegisterDef]]:
            groups: list[list[RegisterDef]] = []
            current: list[RegisterDef] = []
            current_end = 0
            for reg in sorted(regs, key=lambda item: item.address):
                if not current:
                    current = [reg]
                    current_end = reg.address + reg.size
                    continue
                group_start = current[0].address
                proposed_end = max(current_end, reg.address + reg.size)
                if reg.address > current_end + 10 or proposed_end - group_start > 40:
                    groups.append(current)
                    current = [reg]
                    current_end = reg.address + reg.size
                else:
                    current.append(reg)
                    current_end = proposed_end
            if current:
                groups.append(current)
            return groups

        async def _read_group(self, regs: list[RegisterDef]) -> dict[str, Any]:
            if not regs:
                return {}
            client = self._require_client()
            start = min(reg.address for reg in regs)
            end = max(reg.address + reg.size for reg in regs)
            result = None
            for attempt in range(self._max_retries + 1):
                try:
                    result = await client.read_input_registers(start, end - start, slave=self.slave_id)
                    if result.isError():
                        from idm_heatpump import IdmDeviceError

                        raise IdmDeviceError("Modbus read error")
                    break
                except Exception:  # noqa: BLE001
                    if attempt < self._max_retries:
                        continue
                    for reg in regs:
                        failures = self._register_failures.get(reg.name, 0) + 1
                        self._register_failures[reg.name] = failures
                        if failures >= 3:
                            self._permanently_failed_registers.add(reg.name)
                    return {}

            data = {}
            for reg in regs:
                offset = reg.address - start
                raw = result.registers[offset : offset + reg.size]
                if len(raw) < reg.size:
                    continue
                data[reg.name] = self.decode_value(raw, reg)
                self._register_failures.pop(reg.name, None)
            return data

        async def read_batch(self, regs: Any) -> dict[str, Any]:
            readable = [reg for reg in regs if reg.name not in self._permanently_failed_registers]
            data: dict[str, Any] = {}
            for group in self._group_registers(readable):
                data.update(await self._read_group(group))
            return data

        def reset_failed_registers(self) -> None:
            self._register_failures.clear()
            self._permanently_failed_registers.clear()

        def get_unsupported_registers(self) -> tuple[str, ...]:
            return tuple(sorted(self._permanently_failed_registers))

    _SYS_MODE = {0: "Standby", 1: "Automatic", 2: "Absent", 4: "Hot Water Only", 5: "Heating/Cooling Only"}
    _CIRCUIT_MODE = {
        0: "Off",
        1: "Time Program",
        2: "Normal",
        3: "Eco",
        4: "Manual Heat",
        5: "Manual Cool",
        255: "Not Configured",
    }
    # Read-only active-mode status (1498–1504): its own value set, matching
    # ACTIVE_HC_MODE_OPTIONS of idm-heatpump-api.
    _CIRCUIT_ACTIVE_MODE = {
        0: "Off",
        1: "Heating",
        2: "Cooling",
        255: "Not configured / Unavailable",
    }
    _ROOM_MODE = {0: "Off", 1: "Automatic", 2: "Eco", 3: "Normal", 4: "Comfort"}
    _SOLAR_MODE = {0: "Automatic", 1: "Hot Water", 2: "Heating", 3: "Hot Water + Heating", 4: "Source/Pool"}
    _HP_STATUS = {0: "Off", 1: "Heating", 2: "Cooling", 4: "DHW", 8: "Defrost"}

    _BASE: list[RegisterDef] = [
        RegisterDef(1000, DataType.FLOAT, "outdoor_temp", unit="°C"),
        RegisterDef(1002, DataType.FLOAT, "outdoor_temp_avg", unit="°C"),
        RegisterDef(1005, DataType.UCHAR, "system_mode", writable=True, enum_options=_SYS_MODE),
        RegisterDef(1006, DataType.UCHAR, "smart_grid_status"),
        RegisterDef(1008, DataType.FLOAT, "storage_temp", unit="°C"),
        RegisterDef(1010, DataType.FLOAT, "cold_storage_temp", unit="°C"),
        RegisterDef(1012, DataType.FLOAT, "dhw_temp_bottom", unit="°C"),
        RegisterDef(1014, DataType.FLOAT, "dhw_temp_top", unit="°C"),
        RegisterDef(1050, DataType.FLOAT, "hp_flow_temp", unit="°C"),
        RegisterDef(1052, DataType.FLOAT, "hp_return_temp", unit="°C"),
        RegisterDef(1068, DataType.FLOAT, "heat_sink_return_temp", unit="°C"),
        RegisterDef(1070, DataType.FLOAT, "heat_sink_flow_temp", unit="°C"),
        RegisterDef(1072, DataType.FLOAT, "heat_sink_flow_rate", unit="L/min"),
        RegisterDef(
            1074,
            DataType.INT16,
            "heat_sink_charging_pump_signal",
            unit="%",
            sentinel_values=(-32768, 65535, 255),
        ),
        RegisterDef(
            1104,
            DataType.INT16,
            "charging_pump_status",
            unit="%",
            sentinel_values=(-32768, 65535, 255),
        ),
        RegisterDef(
            1105,
            DataType.INT16,
            "brine_pump_status",
            unit="%",
            sentinel_values=(-32768, 65535, 255),
        ),
        RegisterDef(
            1106,
            DataType.INT16,
            "heat_source_pump_status",
            unit="%",
            sentinel_values=(-32768, 65535, 255),
        ),
        RegisterDef(
            1108,
            DataType.INT16,
            "isc_cold_storage_pump_status",
            unit="%",
            sentinel_values=(-32768, 65535, 255),
        ),
        RegisterDef(
            1109,
            DataType.INT16,
            "isc_recooling_pump_status",
            unit="%",
            sentinel_values=(-32768, 65535, 255),
        ),
        RegisterDef(
            1047,
            DataType.INT16,
            "booster_a_source_pump",
            unit="%",
            sentinel_values=(-32768, 65535, 255),
        ),
        RegisterDef(
            1055,
            DataType.INT16,
            "booster_a_charging_pump",
            unit="%",
            sentinel_values=(-32768, 65535, 255),
        ),
        RegisterDef(
            1099,
            DataType.INT16,
            "booster_b_source_pump",
            unit="%",
            sentinel_values=(-32768, 65535, 255),
        ),
        RegisterDef(
            1107,
            DataType.INT16,
            "booster_b_charging_pump",
            unit="%",
            sentinel_values=(-32768, 65535, 255),
        ),
        RegisterDef(1090, DataType.BITFLAG, "hp_operating_mode", enum_options=_HP_STATUS),
        RegisterDef(1098, DataType.BOOL, "evu_lock", binary=True),
        RegisterDef(1099, DataType.BOOL, "hp_sum_alarm", binary=True),
        RegisterDef(1250, DataType.FLOAT, "dhw_setpoint", unit="°C", writable=True, min_val=45.0, max_val=65.0),
        RegisterDef(1300, DataType.FLOAT, "bivalence_point_1_2nd_gen", unit="°C", writable=True),
        RegisterDef(1352, DataType.UCHAR, "solar_mode", writable=True, enum_options=_SOLAR_MODE),
        RegisterDef(1650, DataType.FLOAT, "pv_surplus", unit="kW", writable=True),
        RegisterDef(1652, DataType.FLOAT, "pv_production", unit="kW", writable=True),
        RegisterDef(1654, DataType.FLOAT, "house_consumption", unit="kW", writable=True),
        RegisterDef(1656, DataType.FLOAT, "battery_discharge", unit="kW", writable=True),
        RegisterDef(1658, DataType.INT16, "battery_soc", unit="%", writable=True, sentinel_values=(-1,)),
        RegisterDef(1660, DataType.FLOAT, "electric_heater_power", unit="kW", writable=True),
        RegisterDef(1662, DataType.FLOAT, "pv_target_value", unit="kW", writable=True),
        RegisterDef(1670, DataType.FLOAT, "variable_input"),
        RegisterDef(1680, DataType.UCHAR, "ext_demand_groundwater_pump_m15_sw_max", writable=True),
        RegisterDef(1690, DataType.FLOAT, "ext_outdoor_temp", unit="°C"),
        RegisterDef(1692, DataType.FLOAT, "ext_humidity", unit="%"),
        RegisterDef(1710, DataType.BOOL, "demand_heating", writable=True),
        RegisterDef(1711, DataType.BOOL, "demand_cooling", writable=True),
        RegisterDef(1712, DataType.BOOL, "demand_dhw_charging", writable=True),
        RegisterDef(1713, DataType.BOOL, "demand_onetime_dhw", writable=True),
        RegisterDef(1748, DataType.FLOAT, "energy_heating", unit="kWh"),
        RegisterDef(1750, DataType.FLOAT, "energy_total", unit="kWh"),
        RegisterDef(1752, DataType.FLOAT, "energy_cooling", unit="kWh"),
        RegisterDef(1754, DataType.FLOAT, "energy_dhw", unit="kWh"),
        RegisterDef(1756, DataType.FLOAT, "energy_defrost", unit="kWh"),
        RegisterDef(1790, DataType.FLOAT, "current_power", unit="kW"),
        RegisterDef(1850, DataType.FLOAT, "solar_collector_temp", unit="°C"),
        RegisterDef(4108, DataType.FLOAT, "power_limit_hp", unit="kW", writable=True, enabled_by_default=False),
        RegisterDef(4112, DataType.FLOAT, "power_limit_cascade", unit="kW", writable=True, enabled_by_default=False),
        RegisterDef(4120, DataType.FLOAT, "power_consumption_hp", unit="kW"),
        RegisterDef(4126, DataType.FLOAT, "thermal_power", unit="kW"),
    ]

    def _circuit_regs(circuit: str) -> list[RegisterDef]:
        base = {"a": 1400, "b": 1420, "c": 1440, "d": 1460, "e": 1480, "f": 1500, "g": 1520}.get(circuit, 1400)
        return [
            RegisterDef(base, DataType.FLOAT, f"hc_{circuit}_flow_temp", unit="°C"),
            RegisterDef(base + 2, DataType.FLOAT, f"hc_{circuit}_room_temp", unit="°C"),
            RegisterDef(base + 4, DataType.UCHAR, f"hc_{circuit}_active_mode", enum_options=dict(_CIRCUIT_ACTIVE_MODE)),
            RegisterDef(
                base + 5,
                DataType.UCHAR,
                f"hc_{circuit}_mode",
                writable=True,
                enum_options=dict(_CIRCUIT_MODE),
                exclude_from_write={255},
            ),
            RegisterDef(
                base + 6,
                DataType.FLOAT,
                f"hc_{circuit}_room_setpoint_heat_normal",
                unit="°C",
                writable=True,
                min_val=16.0,
                max_val=28.0,
            ),
            RegisterDef(
                base + 8,
                DataType.FLOAT,
                f"hc_{circuit}_room_setpoint_heat_eco",
                unit="°C",
                writable=True,
                min_val=10.0,
                max_val=22.0,
            ),
            RegisterDef(
                base + 10, DataType.FLOAT, f"hc_{circuit}_heating_curve", writable=True, min_val=0.1, max_val=3.0
            ),
            RegisterDef(base + 12, DataType.FLOAT, f"hc_{circuit}_ext_room_temp", unit="°C", writable=True),
        ]

    def _zone_regs(zone_idx: int, room_count: int) -> list[RegisterDef]:
        regs = []
        base = 2000 + (zone_idx - 1) * 100
        for r in range(1, room_count + 1):
            off = base + (r - 1) * 10
            regs += [
                RegisterDef(off, DataType.FLOAT, f"zm{zone_idx}_room{r}_temp", unit="°C", writable=True),
                RegisterDef(off + 2, DataType.FLOAT, f"zm{zone_idx}_room{r}_setpoint", unit="°C", writable=True),
                RegisterDef(off + 4, DataType.UINT16, f"zm{zone_idx}_room{r}_humidity", unit="%", writable=True),
                RegisterDef(
                    off + 5, DataType.UCHAR, f"zm{zone_idx}_room{r}_mode", writable=True, enum_options=dict(_ROOM_MODE)
                ),
                RegisterDef(off + 6, DataType.UCHAR, f"zm{zone_idx}_room{r}_relay", binary=True),
            ]
        return regs

    def build_register_map(
        model_info: Any = None,
        circuits: list[str] | None = None,
        zone_modules: int = 0,
    ) -> dict[str, RegisterDef]:
        regs = list(_BASE)
        for c in circuits or []:
            regs.extend(_circuit_regs(c))
        result: dict[str, RegisterDef] = {}
        for r in regs:
            if r.name not in result:
                result[r.name] = r
        return result

    def get_heating_circuit_registers(circuit: str) -> dict[str, RegisterDef]:
        return {r.name: r for r in _circuit_regs(circuit)}

    def get_zone_module_registers(zone_idx: int, room_count: int = 6) -> dict[str, RegisterDef]:
        return {r.name: r for r in _zone_regs(zone_idx, room_count)}

    idm_mod = ModuleType("idm_heatpump")
    idm_mod.DataType = DataType  # type: ignore[attr-defined]
    idm_mod.RegisterType = RegisterType  # type: ignore[attr-defined]
    idm_mod.RegisterDef = RegisterDef  # type: ignore[attr-defined]
    idm_mod.IdmModbusClient = IdmModbusClient  # type: ignore[attr-defined]
    idm_mod.IdmModelInfo = IdmModelInfo  # type: ignore[attr-defined]
    idm_mod.WriteSafetyResult = WriteSafetyResult  # type: ignore[attr-defined]
    idm_mod.IdmClientDiagnostics = IdmClientDiagnostics  # type: ignore[attr-defined]
    idm_mod.ModbusErrorContext = ModbusErrorContext  # type: ignore[attr-defined]
    idm_mod.IllegalAddressError = IllegalAddressError  # type: ignore[attr-defined]
    idm_mod.RETRY_BACKOFF_BASE = 0.001  # type: ignore[attr-defined]
    # Match real idm-heatpump-api human-readable model labels used in production
    # and asserted by the unit tests (not the config-flow override slugs).
    idm_mod.MODEL_NAVIGATOR_10 = "Navigator 10"  # type: ignore[attr-defined]
    idm_mod.MODEL_NAVIGATOR_20 = "Navigator 2.0"  # type: ignore[attr-defined]
    idm_mod.MODEL_NAVIGATOR_PRO = "Navigator Pro"  # type: ignore[attr-defined]
    idm_mod.MODEL_UNKNOWN = "unknown"  # type: ignore[attr-defined]
    idm_mod.FEATURE_CASCADE = "cascade"  # type: ignore[attr-defined]
    idm_mod.FEATURE_HEATING_CIRCUITS = "heating_circuits"  # type: ignore[attr-defined]
    idm_mod.FEATURE_ISC = "isc"  # type: ignore[attr-defined]
    idm_mod.FEATURE_PV = "pv"  # type: ignore[attr-defined]
    idm_mod.FEATURE_SOLAR = "solar"  # type: ignore[attr-defined]
    idm_mod.FEATURE_ZONE_MODULES = "zone_modules"  # type: ignore[attr-defined]
    idm_mod.build_register_map = build_register_map  # type: ignore[attr-defined]
    idm_mod.get_heating_circuit_registers = get_heating_circuit_registers  # type: ignore[attr-defined]
    idm_mod.get_zone_module_registers = get_zone_module_registers  # type: ignore[attr-defined]
    idm_mod.RECOMMENDED_WEB_SCAN_INTERVAL = 30.0  # type: ignore[attr-defined]
    idm_mod.WEB_VALUE_DESCRIPTIONS = {}  # type: ignore[attr-defined]
    sys.modules["idm_heatpump"] = idm_mod

    registers_mod = ModuleType("idm_heatpump.registers")

    def get_register(name: str, model_info: Any = None) -> RegisterDef | None:
        return build_register_map(model_info=model_info).get(name)

    registers_mod.get_register = get_register  # type: ignore[attr-defined]
    sys.modules["idm_heatpump.registers"] = registers_mod
    idm_mod.registers = registers_mod  # type: ignore[attr-defined]

    client_mod = ModuleType("idm_heatpump.client")
    client_mod.DataType = DataType  # type: ignore[attr-defined]
    client_mod.IdmModelInfo = IdmModelInfo  # type: ignore[attr-defined]
    client_mod.AsyncModbusTcpClient = MagicMock  # type: ignore[attr-defined]
    sys.modules["idm_heatpump.client"] = client_mod
    idm_mod.client = client_mod  # type: ignore[attr-defined]

    const_mod = ModuleType("idm_heatpump.const")
    const_mod.MODEL_NAVIGATOR_10 = "Navigator 10"  # type: ignore[attr-defined]
    const_mod.MODEL_NAVIGATOR_20 = "Navigator 2.0"  # type: ignore[attr-defined]
    const_mod.MODEL_NAVIGATOR_PRO = "Navigator Pro"  # type: ignore[attr-defined]
    const_mod.MODEL_UNKNOWN = "unknown"  # type: ignore[attr-defined]
    sys.modules["idm_heatpump.const"] = const_mod
    idm_mod.const = const_mod  # type: ignore[attr-defined]


_stub_idm_heatpump()


# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_hass():
    hass = MagicMock()
    hass.data = {}
    hass.services = MagicMock()
    hass.services.has_service = MagicMock(return_value=False)
    hass.services.async_register = MagicMock()
    hass.services.async_remove = MagicMock()
    hass.async_add_executor_job = AsyncMock()
    hass.config_entries = MagicMock()
    hass.config_entries.async_forward_entry_setups = AsyncMock()
    hass.config_entries.async_unload_platforms = AsyncMock(return_value=True)
    hass.config_entries.async_unload_platforms_or_raise = AsyncMock(return_value=None)
    hass.config_entries.async_reload = AsyncMock()
    hass.config_entries.async_entries = MagicMock(return_value=[])
    hass.config_entries.async_update_entry = MagicMock()
    return hass


@pytest.fixture
def mock_config_entry():
    from homeassistant.config_entries import ConfigEntryState

    entry = MagicMock()
    entry.entry_id = "test_entry_id"
    entry.data = {
        "host": "192.168.1.100",
        "port": 502,
        "slave_id": 1,
        "name": "IDM Test",
    }
    entry.options = {
        "scan_interval": 10,
        "heating_circuits": ["a"],
        "zone_count": 0,
        "zone_rooms": {},
        "hide_unused_registers": True,
    }
    entry.title = "IDM Test"
    entry.state = ConfigEntryState.LOADED
    entry.runtime_data = MagicMock()
    entry.add_update_listener = MagicMock(return_value=lambda: None)
    entry.async_on_unload = MagicMock()
    return entry


@pytest.fixture
def mock_modbus_client():
    """Yield (client, transport_mock) wired through the API 1.0 transport seam.

    The mock acts as an ``IdmModbusTransport`` (returns raw ``list[int]``,
    raises exceptions on device errors) rather than a pymodbus client
    (response objects). Tests set ``tcp.read_input_registers.return_value``
    to a raw register list, or ``.side_effect`` to an exception.
    """
    from idm_heatpump import IdmModbusClient
    from idm_heatpump.transport import IdmModbusTransport

    # spec=IdmModbusTransport so runtime_checkable isinstance() accepts it.
    transport = AsyncMock(spec=IdmModbusTransport)
    transport.connected = True
    # Default happy-path: return an empty list so calls without an explicit
    # return_value don't blow up with "object of type 'MagicMock' has no len()".
    transport.read_input_registers.return_value = []
    transport.read_holding_registers.return_value = []
    transport.write_registers.return_value = None

    client = IdmModbusClient(host="192.168.1.100", port=502, slave_id=1, transport=transport)
    yield client, transport


@pytest.fixture(scope="session")
def bind_coordinator_device_info():
    """Give a mock coordinator the real ``device_info`` implementation.

    ``build_device_info`` delegates to the coordinator, so a bare MagicMock
    would answer with another MagicMock and the assertions would pass on
    nothing. Binding the real method to the mock keeps the logic under test
    while the metadata it reads stays mock-controlled.
    """
    return _bind_coordinator_device_info


def _bind_coordinator_device_info(coordinator):
    from custom_components.idm_heatpump.coordinator import IdmCoordinator

    coordinator._device_info_cache = None
    coordinator.device_info = lambda: IdmCoordinator.device_info(coordinator)
    return coordinator
