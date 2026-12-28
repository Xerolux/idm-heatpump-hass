"""Endpoint identity, web access and shared validation before connection probes."""

from __future__ import annotations

# IDM Heatpump for Home Assistant
# © 2026 Xerolux — unofficial community integration for IDM Navigator 2.0 / 10 heat pumps
# Created by Xerolux | https://github.com/Xerolux/idm-heatpump-hass
# SPDX-License-Identifier: MIT
import asyncio
import logging
import socket
from collections.abc import Mapping
from enum import StrEnum
from typing import Any

from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_PORT

from .const import (
    CONF_DETECTED_NAVIGATOR_VERSION,
    CONF_DETECTED_SOFTWARE_VERSION,
    CONF_DETECTED_WEB_VARIANT,
    CONF_MODBUS_PROXY,
    CONF_MODEL_OVERRIDE,
    CONF_SLAVE_ID,
    CONF_WEB_HOST,
    CONF_WEB_PIN,
    CONFIG_FLOW_TCP_TIMEOUT,
    DEFAULT_MODEL_OVERRIDE,
    DEFAULT_PORT,
    DEFAULT_SLAVE_ID,
    DOMAIN,
    MAX_ZONE_COUNT,
    MODEL_OVERRIDE_OPTIONS,
    REGISTER_ADDRESS_CONNECTION_PROBE,
    REGISTER_COUNT_CONNECTION_PROBE,
)
from .library_adapter import get_idm_client
from .log_filter import install_library_log_filter
from .web_data import IdmWebAuthenticationFailed, async_read_web_supplement, web_pin_configured

_LOGGER = logging.getLogger(__name__)
_SETUP_WEB_ACCESS = "setup_web_access"


def _clean_pin(value: Any) -> str:
    """Normalize an optional local web PIN from flow input."""
    return str(value or "").strip()


def _web_access_requested(data: Mapping[str, Any]) -> bool:
    """Return whether setup should require and verify local Navigator web access."""
    if _SETUP_WEB_ACCESS in data:
        return bool(data[_SETUP_WEB_ACCESS])
    # Config-flow schemas always submit the required toggle. The fallback keeps
    # older imported/reconfigure data compatible and treats a stored PIN as the
    # user's existing web-access choice.
    return web_pin_configured(_clean_pin(data.get(CONF_WEB_PIN)))


def _without_setup_fields(data: dict[str, Any]) -> dict[str, Any]:
    """Remove transient form controls before persisting config-entry data."""
    return {key: value for key, value in data.items() if key not in {_SETUP_WEB_ACCESS, CONF_MODEL_OVERRIDE}}


def _uses_modbus_proxy(data: dict[str, Any]) -> bool:
    """Return whether local web access should use a host separate from Modbus."""
    return bool(data.get(CONF_MODBUS_PROXY))


def _web_host_for_input(user_input: dict[str, Any], host: str) -> str:
    if not _uses_modbus_proxy(user_input):
        return host
    return str(user_input.get(CONF_WEB_HOST, "")).strip()


def _stored_web_host(web_host: str, host: str) -> str:
    return "" if web_host == host else web_host


def _normalize_model_override(user_input: Mapping[str, Any]) -> str:
    """Return a valid model override value, defaulting to ``auto``.

    The field is marked advanced and optional; missing/empty/invalid values
    always fall back to automatic detection so a misconfigured entry never
    forces a wrong Navigator family.
    """
    raw = str(user_input.get(CONF_MODEL_OVERRIDE, DEFAULT_MODEL_OVERRIDE) or "").strip()
    return raw if raw in MODEL_OVERRIDE_OPTIONS else DEFAULT_MODEL_OVERRIDE


def _reconfigure_model_override(user_input: Mapping[str, Any], stored: Mapping[str, Any]) -> str:
    """Return the model override a reconfiguration keeps.

    The connection form preselects the stored override, so the frontend always
    submits the field. A submission that leaves it out did not mean to change
    it: the stored value stays instead of the entry silently returning to
    automatic detection.
    """
    if CONF_MODEL_OVERRIDE in user_input:
        return _normalize_model_override(user_input)
    return _normalize_model_override(stored)


def _host_key(host: str) -> str:
    """Return a stable key for duplicate host checks."""
    return host.strip().casefold()


def _endpoint_key(host: str, port: int, slave_id: int) -> tuple[str, int, int]:
    """Return the identity of one Modbus endpoint.

    Matches ``ModbusTcpEndpoint.connection_key``: a heat pump is identified by
    host, TCP port and unit ID together, not by host alone. Two Navigator units
    reached through one Modbus TCP gateway differ only in the port or the unit
    ID, and both are legitimate second entries.
    """
    return (_host_key(host), port, slave_id)


def _has_duplicate_endpoint(
    hass: Any,
    host: str,
    port: int,
    slave_id: int,
    current_entry_id: str | None = None,
) -> bool:
    """Return whether another IDM entry already uses this Modbus endpoint."""
    if not _host_key(host):
        return False
    target = _endpoint_key(host, port, slave_id)

    entries = hass.config_entries.async_entries(DOMAIN)
    for entry in entries:
        if current_entry_id is not None and getattr(entry, "entry_id", None) == current_entry_id:
            continue
        data = getattr(entry, "data", {})
        # Home Assistant exposes ConfigEntry.data as a read-only mapping.
        if not isinstance(data, Mapping):
            continue
        entry_host = str(data.get(CONF_HOST, "")).strip()
        if not entry_host:
            # A half-written entry without a host cannot collide with anything.
            continue
        try:
            entry_port = int(data.get(CONF_PORT, DEFAULT_PORT))
            entry_slave_id = int(data.get(CONF_SLAVE_ID, DEFAULT_SLAVE_ID))
        except (TypeError, ValueError):
            continue
        if _endpoint_key(entry_host, entry_port, entry_slave_id) == target:
            return True
    return False


def _connection_errors(
    hass: Any, data: dict[str, Any], host: str, current_entry_id: str | None = None
) -> dict[str, str]:
    """Apply identical validation before the manual and reconfiguration probes."""
    if not host:
        return {CONF_HOST: "host_required"}
    if _web_access_requested(data):
        if not web_pin_configured(_clean_pin(data.get(CONF_WEB_PIN))):
            return {CONF_WEB_PIN: "web_pin_required_or_disable"}
        if not _web_host_for_input(data, host):
            return {CONF_WEB_HOST: "web_host_required"}
    if _has_duplicate_endpoint(
        hass,
        host,
        int(data.get(CONF_PORT, DEFAULT_PORT)),
        int(data.get(CONF_SLAVE_ID, DEFAULT_SLAVE_ID)),
        current_entry_id,
    ):
        return {CONF_HOST: "already_configured"}
    return {}


class _ModbusConnectionStatus(StrEnum):
    """Result of the setup-time Modbus connection check."""

    SUCCESS = "success"
    HOST_NOT_FOUND = "host_not_found"
    CONNECTION_REFUSED = "modbus_connection_refused"
    TIMEOUT = "modbus_timeout"
    UNREACHABLE = "modbus_unreachable"
    NO_RESPONSE = "modbus_no_response"
    FAILED = "cannot_connect"


class _WebSupplementConnectionFailed(Exception):
    """Raised when web-only setup cannot read the local Navigator web UI."""


class ConnectionProbe(config_entries.ConfigEntryBaseFlow):
    """Short-lived read-only probes for setup and connection diagnostics."""

    _detected_plant: dict[str, Any] | None
    _web_heatpump_model: str | None

    async def _test_tcp_endpoint(self, host: str, port: int) -> _ModbusConnectionStatus:
        """Check DNS and TCP separately so setup can show an actionable cause."""
        writer: asyncio.StreamWriter | None = None
        try:
            async with asyncio.timeout(CONFIG_FLOW_TCP_TIMEOUT):
                _, writer = await asyncio.open_connection(host, port)
        except socket.gaierror as err:
            _LOGGER.warning(
                "IDM setup could not resolve host %s: %s. Check the hostname or use the heat pump IP address",
                host,
                err,
            )
            return _ModbusConnectionStatus.HOST_NOT_FOUND
        except ConnectionRefusedError as err:
            _LOGGER.warning(
                "IDM Modbus TCP connection to %s:%d was refused: %s. "
                "Modbus TCP may be disabled on the heat pump or the configured port may be wrong",
                host,
                port,
                err,
            )
            return _ModbusConnectionStatus.CONNECTION_REFUSED
        except TimeoutError:
            _LOGGER.warning(
                "IDM Modbus TCP connection to %s:%d timed out after %.1f seconds. "
                "Check the IP address, device power, routing and firewall",
                host,
                port,
                CONFIG_FLOW_TCP_TIMEOUT,
            )
            return _ModbusConnectionStatus.TIMEOUT
        except OSError as err:
            _LOGGER.warning(
                "IDM Modbus TCP endpoint %s:%d is unreachable: %s: %s",
                host,
                port,
                err.__class__.__name__,
                err,
            )
            return _ModbusConnectionStatus.UNREACHABLE
        finally:
            if writer is not None:
                writer.close()
                try:
                    await writer.wait_closed()
                except OSError:
                    _LOGGER.debug("TCP preflight connection to %s:%d closed with an error", host, port)

        _LOGGER.debug("IDM Modbus TCP endpoint %s:%d accepted a connection", host, port)
        return _ModbusConnectionStatus.SUCCESS

    async def _test_connection(self, data: dict[str, Any]) -> _ModbusConnectionStatus:
        install_library_log_filter()
        host = str(data[CONF_HOST]).strip()
        port = int(data.get(CONF_PORT, DEFAULT_PORT))
        slave_id = int(data.get(CONF_SLAVE_ID, DEFAULT_SLAVE_ID))
        client = get_idm_client(
            host=host,
            port=port,
            slave_id=slave_id,
        )
        try:
            await client.connect()
            if not client.is_connected:
                tcp_status = await self._test_tcp_endpoint(host, port)
                if tcp_status is not _ModbusConnectionStatus.SUCCESS:
                    return tcp_status
                _LOGGER.warning(
                    "IDM Modbus connection test to %s:%d (slave %s) failed: TCP is reachable but "
                    "the Modbus client is not connected; check Modbus activation and the slave ID",
                    host,
                    port,
                    slave_id,
                )
                return _ModbusConnectionStatus.NO_RESPONSE
            value = await client.probe_register(
                REGISTER_ADDRESS_CONNECTION_PROBE,
                REGISTER_COUNT_CONNECTION_PROBE,
            )
            if value is not None:
                _LOGGER.info(
                    "IDM Modbus connection test to %s:%d (slave %s) succeeded",
                    host,
                    port,
                    slave_id,
                )
                # The probe client is connected and validated: read the plant
                # topology now (read-only) so the following setup steps open
                # with the real configuration instead of safe defaults.
                self._detected_plant = await self._async_detect_plant(client)
                return _ModbusConnectionStatus.SUCCESS
            _LOGGER.warning(
                "IDM Modbus connection test to %s:%d (slave %s) failed: probe register returned no data",
                host,
                port,
                slave_id,
            )
            return _ModbusConnectionStatus.NO_RESPONSE
        except socket.gaierror as err:
            _LOGGER.warning("IDM Modbus host %s could not be resolved during protocol check: %s", host, err)
            return _ModbusConnectionStatus.HOST_NOT_FOUND
        except ConnectionRefusedError as err:
            _LOGGER.warning(
                "IDM Modbus connection to %s:%d was refused during protocol check: %s",
                host,
                port,
                err,
            )
            return _ModbusConnectionStatus.CONNECTION_REFUSED
        except TimeoutError as err:
            _LOGGER.warning(
                "IDM Modbus connection test to %s:%d (slave %s) timed out: %s",
                host,
                port,
                slave_id,
                err,
            )
            return _ModbusConnectionStatus.TIMEOUT
        except (ConnectionError, OSError) as err:
            _LOGGER.warning(
                "IDM Modbus endpoint %s:%d (slave %s) is unreachable: %s",
                host,
                port,
                slave_id,
                err,
            )
            return _ModbusConnectionStatus.UNREACHABLE
        except Exception as err:  # noqa: BLE001
            tcp_status = await self._test_tcp_endpoint(host, port)
            if tcp_status is not _ModbusConnectionStatus.SUCCESS:
                return tcp_status
            _LOGGER.warning(
                "IDM Modbus connection test to %s:%d (slave %s) failed although TCP is reachable: %s: %s",
                host,
                port,
                slave_id,
                err.__class__.__name__,
                err,
            )
            return _ModbusConnectionStatus.FAILED
        finally:
            try:
                await client.disconnect()
            except Exception:
                _LOGGER.debug("Error closing connection test client", exc_info=True)

    async def _async_detect_plant(self, client: Any) -> dict[str, Any] | None:
        """Read the plant topology from the connected controller (read-only).

        Uses the library's model detection — the same probes the runtime
        entry relies on — and returns ``None`` on any failure or implausible
        answer, so detection is always best-effort and never gates setup.
        """
        try:
            model_info = await client.detect_model()
        except Exception:
            _LOGGER.debug("IDM plant topology detection during setup did not answer", exc_info=True)
            return None
        model_name = getattr(model_info, "model_name", None)
        zone_modules = getattr(model_info, "zone_modules", None)
        has_cascade = getattr(model_info, "has_cascade", None)
        firmware = getattr(model_info, "firmware_version", None)
        circuits = sorted(
            {
                circuit.lower()
                for circuit in getattr(model_info, "active_heating_circuits", None) or []
                if isinstance(circuit, str) and len(circuit) == 1 and circuit.lower() in "abcdefg"
            }
        )
        if not isinstance(model_name, str) or not model_name:
            return None
        if not circuits or not isinstance(zone_modules, int) or isinstance(zone_modules, bool):
            return None
        return {
            "model": model_name,
            "circuits": circuits,
            "zone_count": max(0, min(zone_modules, MAX_ZONE_COUNT)),
            "cascade": bool(has_cascade),
            "firmware": firmware if isinstance(firmware, (int, float)) else None,
        }

    async def _async_detect_web_supplement(
        self,
        host: str,
        pin: str,
        model_hint: str | None = None,
        *,
        required: bool = False,
    ) -> dict[str, str]:
        """Detect optional web metadata during setup/reconfigure."""
        if not web_pin_configured(pin):
            return {}

        try:
            web_supplement = await async_read_web_supplement(host, pin, model_hint=model_hint, hass=self.hass)
        except IdmWebAuthenticationFailed:
            _LOGGER.error("IDM Navigator web PIN was rejected for %s; please re-enter the PIN", host)
            raise
        except Exception as err:
            _LOGGER.debug("Optional web supplement detection failed during config flow", exc_info=True)
            if required:
                raise _WebSupplementConnectionFailed from err
            return {}

        if web_supplement is None:
            if required:
                raise _WebSupplementConnectionFailed
            return {}

        detected: dict[str, str] = {}
        self._web_heatpump_model = getattr(web_supplement, "heatpump_model", None)
        if web_supplement.navigator_version:
            detected[CONF_DETECTED_NAVIGATOR_VERSION] = web_supplement.navigator_version
        if web_supplement.software_version:
            detected[CONF_DETECTED_SOFTWARE_VERSION] = web_supplement.software_version
        web_variant = getattr(web_supplement, "web_variant", None)
        if web_variant:
            detected[CONF_DETECTED_WEB_VARIANT] = web_variant
        return detected
