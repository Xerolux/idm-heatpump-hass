"""Backend-neutral Modbus transport contract and tmodbus implementation.

The IDM device model remains in ``idm-heatpump-api``.  This module owns only
the physical connection and exposes raw register words so the API continues to
handle batching, decoding, model detection and write safety.

The transport implements the API 1.0 ``IdmModbusTransport`` protocol
(``connect``/``close``/``connected`` plus keyword-only ``read_*``/``write_*``
methods returning ``list[int]``) and, since idm-heatpump-api 2.5.0, its
optional ``IdmCoilTransportExtension`` (``read_coils``/``write_coil`` for
the Navigator 1.x FC01/FC05 coil block).  Backend-neutral ``ModbusError``
failures are translated to the API's established exception contract
(:class:`~idm_heatpump.IllegalAddressError` for code 2,
:class:`~idm_heatpump.IdmTransportError` for the gateway codes 10/11 that
report no device answer, :class:`~idm_heatpump.IdmDeviceError` carrying the
device's ``exception_code`` for any other refusal,
:class:`~idm_heatpump.IdmConnectionError` /
:class:`~idm_heatpump.IdmTransportError` / ``TimeoutError`` for transport
failures) before they leave the transport, so the API retry loop classifies
them correctly.

Since idm-heatpump-api 2.0.0 these are the library's own types rather than
pymodbus's, so this integration no longer carries a Modbus stack it does not
speak.  The code travels as ``IdmDeviceError.exception_code``; the rendered
``exception_code=<N>`` marker stays in the message for the log and for the
coordinator's bisect logic.

The endpoint also carries the connection-wide pacing the backend applies:
``message_spacing`` (minimum pause between two requests) and ``connect_delay``
(pause after every (re-)connect).  Both default to ``0``, so pacing is opt-in
for endpoints that answer badly under back-to-back requests.
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TypeVar

from modbus_connection import (
    IllegalDataAddressError,
    ModbusConnectionError,
    ModbusError,
    ModbusExceptionError,
    ModbusProtocolError,
    ModbusTcpParams,
    ModbusTimeoutError,
    ModbusUnit,
)
from modbus_connection.tmodbus import ModbusConnection

from idm_heatpump import (
    IdmConnectionError,
    IdmDeviceError,
    IdmTransportError,
    IllegalAddressError,
)

type ModbusTransportDiagnosticValue = bool | float | int | str

_LOGGER = logging.getLogger(__name__)

_ILLEGAL_DATA_ADDRESS_CODE = 2

# Gateway Path Unavailable (0x0A) and Gateway Target Device Failed To Respond
# (0x0B) come from the gateway in front of the controller - a Modbus proxy that
# cannot reach its target or has opened its circuit breaker - not from the
# controller. They say the request produced no device answer at all.
_GATEWAY_AVAILABILITY_CODES = frozenset({10, 11})

_T = TypeVar("_T")


def _exception_code(error: ModbusExceptionError) -> int | None:
    """Return the plain integer exception code carried by a device response.

    ``modbus-connection`` reports the code as an ``IntEnum`` member for the
    standard codes.  The coordinator matches the rendered ``exception_code=<N>``
    marker, so the integer is taken explicitly instead of relying on how the
    enum renders itself.
    """
    code = error.exception_code
    return int(code) if code is not None else None


def _translate_backend_error(error: ModbusError, operation: str, address: int) -> Exception:
    """Map a backend-neutral error to the API's established exception contract.

    The string markers (``exception_code=2``, ``exception_code=<N>``) are
    preserved verbatim because the Home Assistant coordinator matches on them
    to detect illegal-address responses and trigger batch bisect logic.
    """
    message = f"Modbus {operation} at address {address} failed: {error}"
    if isinstance(error, ModbusExceptionError):
        code = _exception_code(error)
        if isinstance(error, IllegalDataAddressError) or code == _ILLEGAL_DATA_ADDRESS_CODE:
            return IllegalAddressError(f"Illegal Data Address (exception_code=2): {message}")
        if code in _GATEWAY_AVAILABILITY_CODES:
            # No device answer: the gateway did not get one from the
            # controller. Reported as a transport failure, the API treats the
            # read like a lost link - retry, then reconnect - and leaves its
            # per-register fallback out. That fallback would count the
            # gateway's silence against every register of the group and stop
            # reading them for the rest of the session (Xerolux/modbridge#278).
            return IdmTransportError(f"{message} (exception_code={code})")
        # Acknowledge and Server Device Busy (codes 5/6) are transient for the
        # endpoint, but they are still a device answer: ``IdmDeviceError``
        # keeps them on the API's retry-in-place path (same connection,
        # backoff) without reconnecting.  Per the transport contract those
        # codes must never be classified as an unsupported individual
        # register.  Since idm-heatpump-api 2.26.0 the API raises them after
        # those retries instead of falling back to per-register reads, so
        # they retire no register either.
        return IdmDeviceError(f"{message} (exception_code={code})", exception_code=code)
    if isinstance(error, ModbusTimeoutError):
        return TimeoutError(message)
    if isinstance(error, ModbusConnectionError):
        return IdmConnectionError(message)
    if isinstance(error, ModbusProtocolError):
        # Includes ``ModbusDesyncError``: a reply that answers a different
        # exchange, which the backend already answers by dropping the link.
        # Retrying the same read is what the API does next, on a fresh socket.
        return IdmTransportError(message)
    return IdmDeviceError(message)


async def _invoke_backend(
    operation: str,
    address: int,
    coroutine: Awaitable[_T],
) -> _T:
    """Await a backend coroutine, translating ``ModbusError`` to API exceptions."""
    try:
        return await coroutine
    except ModbusError as error:
        raise _translate_backend_error(error, operation, address) from error


@dataclass(frozen=True, slots=True)
class ModbusTcpEndpoint:
    """Connection identity for an IDM Modbus TCP endpoint."""

    host: str
    port: int
    slave_id: int
    timeout: float
    retries: int
    #: Minimum pause between two requests on this link, measured from the end
    #: of one request to the start of the next.  ``0`` disables pacing and is
    #: the default, so an endpoint that answers back-to-back requests keeps its
    #: current poll duration.
    message_spacing: float = 0.0
    #: Pause after the link is established, before the first request uses it.
    #: Awaited on every (re-)connect, not per request.
    connect_delay: float = 0.0

    def __post_init__(self) -> None:
        """Validate the static endpoint definition before any transport uses it."""
        if not self.host.strip():
            raise ValueError("host must not be empty")
        if not 1 <= self.port <= 65535:
            raise ValueError("port must be between 1 and 65535")
        if not 1 <= self.slave_id <= 247:
            raise ValueError("slave_id must be between 1 and 247")
        if self.timeout <= 0:
            raise ValueError("timeout must be greater than 0")
        if self.retries < 0:
            raise ValueError("retries must not be negative")
        if self.message_spacing < 0:
            raise ValueError("message_spacing must not be negative")
        if self.connect_delay < 0:
            raise ValueError("connect_delay must not be negative")

    @property
    def connection_key(self) -> tuple[str, int, int]:
        """Return the stable key used to detect duplicate endpoint usage."""
        return (self.host.strip().lower(), self.port, self.slave_id)

    def as_redacted_diagnostics(self) -> dict[str, ModbusTransportDiagnosticValue]:
        """Return endpoint diagnostics without exposing the host name or IP address."""
        return {
            "host": "**REDACTED**",
            "port": self.port,
            "slave_id": self.slave_id,
            "timeout": self.timeout,
            "retries": self.retries,
            "message_spacing": self.message_spacing,
            "connect_delay": self.connect_delay,
        }


@dataclass(frozen=True, slots=True)
class ModbusTransportCapabilities:
    """Static capabilities of one concrete Modbus transport implementation."""

    source: str
    owns_socket: bool
    supports_shared_connection: bool = False

    def as_diagnostics(self) -> dict[str, ModbusTransportDiagnosticValue]:
        """Return diagnostics-safe static transport capabilities."""
        return {
            "source": self.source,
            "owns_socket": self.owns_socket,
            "supports_shared_connection": self.supports_shared_connection,
        }


type ModbusConnectionFactory = Callable[[ModbusTcpEndpoint], ModbusConnection]


def _create_tmodbus_connection(endpoint: ModbusTcpEndpoint) -> ModbusConnection:
    """Create the real backend connection without performing network I/O."""
    return ModbusConnection(
        ModbusTcpParams(host=endpoint.host.strip(), port=endpoint.port),
        timeout=endpoint.timeout,
        message_spacing=endpoint.message_spacing,
        connect_delay=endpoint.connect_delay,
    )


class ModbusConnectionTransport:
    """Raw IDM transport backed by ``modbus-connection`` and tmodbus.

    Implements the API 1.0 ``IdmModbusTransport`` protocol (``connect``/``close``/
    ``connected`` plus keyword-only ``read_*``/``write_*`` returning ``list[int]``)
    and the optional ``IdmCoilTransportExtension`` (``read_coils``/``write_coil``,
    FC01/FC05) since idm-heatpump-api 2.5.0.  One instance owns one connection
    for one Home Assistant config entry.  The upstream connection serializes
    requests, connects on demand and reconnects on the next request after a
    dropped link.  Cross-entry sharing is not claimed here because Home
    Assistant's central sharing layer is not public.

    Backend-neutral ``ModbusError`` failures are translated to the API's own
    exception contract (``IllegalAddressError``/``IdmDeviceError``/
    ``IdmConnectionError``/``IdmTransportError``) before they propagate, so the
    API retry loop classifies them correctly without private-method overrides.
    """

    capabilities = ModbusTransportCapabilities(
        source="modbus_connection.tmodbus",
        owns_socket=True,
        supports_shared_connection=False,
    )

    def __init__(
        self,
        endpoint: ModbusTcpEndpoint,
        *,
        connection_factory: ModbusConnectionFactory | None = None,
    ) -> None:
        self._endpoint = endpoint
        self._connection_factory = connection_factory or _create_tmodbus_connection
        self._connection, self._unit = self._new_connection()
        self._closed = False

    def _new_connection(self) -> tuple[ModbusConnection, ModbusUnit]:
        """Create one connection generation and bind the configured unit."""
        connection = self._connection_factory(self._endpoint)
        return connection, connection.for_unit(self._endpoint.slave_id)

    @property
    def endpoint(self) -> ModbusTcpEndpoint:
        """Return the immutable endpoint definition."""
        return self._endpoint

    @property
    def connected(self) -> bool:
        """Return the current connection state without opening the socket."""
        return not self._closed and self._connection.connected

    async def connect(self) -> None:
        """Establish the connection for setup-time validation.

        Re-opens a fresh connection generation after :meth:`close` so the
        transport is reusable.  Translates backend errors to the API contract.
        """
        if self._closed:
            self._connection, self._unit = self._new_connection()
            self._closed = False
        try:
            await self._connection.connect()
        except ModbusError as error:
            raise _translate_backend_error(error, "connect", 0) from error

    async def close(self) -> None:
        """Close the owned connection exactly once (idempotent)."""
        if self._closed:
            return
        self._closed = True
        try:
            await self._connection.close()
        except ModbusError as error:
            raise _translate_backend_error(error, "disconnect", 0) from error

    async def read_holding_registers(self, *, address: int, count: int) -> list[int]:
        """Read raw holding-register words (function code 03)."""
        words = await _invoke_backend(
            "read",
            address,
            self._unit.read_holding_registers(address, count),
        )
        return list(words)

    async def read_input_registers(self, *, address: int, count: int) -> list[int]:
        """Read raw input-register words (function code 04)."""
        words = await _invoke_backend(
            "read",
            address,
            self._unit.read_input_registers(address, count),
        )
        return list(words)

    async def write_registers(self, *, address: int, values: list[int]) -> None:
        """Write raw holding-register words with function code 16."""
        await _invoke_backend(
            "write",
            address,
            self._unit.write_registers(address, [int(value) for value in values]),
        )

    async def read_coils(self, *, address: int, count: int) -> list[bool]:
        """Read discrete coils with function code 01 (Navigator 1.x coil block)."""
        bits = await _invoke_backend(
            "read coils",
            address,
            self._unit.read_coils(address, count),
        )
        if len(bits) < count:
            # Same classification rule as a short register read: a device
            # answer with the wrong length, not a link failure, so the API's
            # batch fallback can isolate the address instead of reconnecting.
            raise IdmDeviceError(
                f"Incomplete coil response at address {address}: got {len(bits)} coils, expected {count}"
            )
        return [bool(bit) for bit in bits[:count]]

    async def write_coil(self, *, address: int, value: bool) -> None:
        """Write a single coil with function code 05 (error acknowledge)."""
        await _invoke_backend(
            "write coil",
            address,
            self._unit.write_coil(address, bool(value)),
        )

    def as_redacted_diagnostics(self) -> dict[str, object]:
        """Return connection diagnostics without exposing the host."""
        return {
            "endpoint": self._endpoint.as_redacted_diagnostics(),
            "capabilities": self.capabilities.as_diagnostics(),
            "connected": self.connected,
        }


__all__ = [
    "ModbusConnectionFactory",
    "ModbusConnectionTransport",
    "ModbusTcpEndpoint",
    "ModbusTransportCapabilities",
    "ModbusTransportDiagnosticValue",
]
