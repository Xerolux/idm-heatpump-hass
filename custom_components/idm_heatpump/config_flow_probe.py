"""Endpoint identity, web access and shared validation before connection probes."""

from __future__ import annotations

# IDM Heatpump for Home Assistant
# © 2026 Xerolux — unofficial community integration for IDM Navigator 2.0 / 10 heat pumps
# Created by Xerolux | https://github.com/Xerolux/idm-heatpump-hass
# SPDX-License-Identifier: MIT
from collections.abc import Mapping
from typing import Any

from homeassistant.const import CONF_HOST, CONF_PORT

from .const import (
    CONF_MODBUS_PROXY,
    CONF_MODEL_OVERRIDE,
    CONF_SLAVE_ID,
    CONF_WEB_HOST,
    CONF_WEB_PIN,
    DEFAULT_MODEL_OVERRIDE,
    DEFAULT_PORT,
    DEFAULT_SLAVE_ID,
    DOMAIN,
    MODEL_OVERRIDE_OPTIONS,
)
from .web_data import web_pin_configured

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


def _normalize_model_override(user_input: dict[str, Any]) -> str:
    """Return a valid model override value, defaulting to ``auto``.

    The field is marked advanced and optional; missing/empty/invalid values
    always fall back to automatic detection so a misconfigured entry never
    forces a wrong Navigator family.
    """
    raw = str(user_input.get(CONF_MODEL_OVERRIDE, DEFAULT_MODEL_OVERRIDE) or "").strip()
    return raw if raw in MODEL_OVERRIDE_OPTIONS else DEFAULT_MODEL_OVERRIDE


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
