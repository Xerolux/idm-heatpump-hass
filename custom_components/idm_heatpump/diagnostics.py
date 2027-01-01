"""Diagnostics support for IDM Heatpump integration."""

from __future__ import annotations

# IDM Heatpump for Home Assistant
# © 2026 Xerolux — unofficial community integration for IDM Navigator 2.0 / 10 heat pumps
# Created by Xerolux | https://github.com/Xerolux/idm-heatpump-hass
# SPDX-License-Identifier: MIT
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_integration

from .ai_advisor import CONF_AI_URL
from .ai_cloud import CLOUD_KEYS, preview_cloud_payload
from .config_guard import setpoint_items
from .const import (
    CONF_HOST,
    CONF_PORT,
    CONF_SLAVE_ID,
    CONF_WEB_HOST,
    CONF_WEB_PIN,
    CONNECTION_MODE_AUTO,
    CONNECTION_MODE_MODBUS_WEB,
    CONNECTION_MODE_WEB_ONLY,
    DOMAIN,
    resolve_connection_mode,
)
from .service_report import build_service_report
from .telemetry import preview_telemetry_payload
from .versions import async_runtime_versions
from .web_data import navigator10_clock_utc

TO_REDACT = {CONF_AI_URL, CONF_HOST, CONF_PORT, CONF_SLAVE_ID, CONF_WEB_HOST, CONF_WEB_PIN}
# Device identifiers must not leak into diagnostics either.
TO_REDACT.update(
    {"myidm_id", "serial_number", "serial", "telemetry_myidm_id", "telemetry_consent_at", "firmware_consent_at"}
)
TO_REDACT.update(CLOUD_KEYS)
TO_REDACT.update(
    {"bridge_forecast", "bridge_key_hash", "bridge_control_hash", "bridge_control_ip", "bridge_control_target"}
)


def _connection_diagnostics(entry: ConfigEntry, coordinator: Any) -> dict[str, Any]:
    """Summarize which data paths this entry uses and what was detected.

    Presence-only booleans — the PIN value itself stays redacted. This is the
    Phase 1 detection summary of the WebSocket-first roadmap: one block that
    answers "what is this integration talking to, and how" without hunting
    through the whole export. ``web_json_version`` / ``web_userlevel`` /
    ``controller_clock`` come from the Navigator 10 status/overview frame
    (Phase 2.3) and stay ``None`` when no frame has arrived yet.
    """
    mode = resolve_connection_mode(entry.options, entry.data)
    web_pin = str(entry.data.get(CONF_WEB_PIN, "") or "").strip()
    supplement = getattr(coordinator, "web_supplement", None)
    status = getattr(supplement, "status", None) if supplement is not None else None
    controller_clock = navigator10_clock_utc(getattr(status, "timestamp_ms", None))
    return {
        "mode": mode,
        "modbus_used": mode != CONNECTION_MODE_WEB_ONLY,
        "web_supplement_used": mode in (CONNECTION_MODE_AUTO, CONNECTION_MODE_MODBUS_WEB, CONNECTION_MODE_WEB_ONLY)
        and bool(getattr(coordinator, "web_enabled", False)),
        "web_pin_configured": bool(web_pin),
        "controller_family": coordinator.model_name,
        "firmware_version": coordinator.firmware_version,
        "web_json_version": getattr(status, "json_version", None),
        "web_userlevel": getattr(status, "userlevel", None),
        "controller_clock": controller_clock.isoformat() if controller_clock is not None else None,
    }


def _model_info_diagnostics(model_info: Any) -> dict[str, Any]:
    if model_info is None:
        return {
            "detected": False,
            "active_heating_circuits": [],
            "zone_modules": 0,
            "features": [],
            "capabilities": {},
        }

    return {
        "detected": True,
        "active_heating_circuits": list(getattr(model_info, "active_heating_circuits", []) or []),
        "zone_modules": int(getattr(model_info, "zone_modules", 0) or 0),
        "features": sorted(getattr(model_info, "features", set()) or []),
        "capabilities": {
            "solar": bool(getattr(model_info, "has_solar", False)),
            "isc": bool(getattr(model_info, "has_isc", False)),
            "pv": bool(getattr(model_info, "has_pv", False)),
            "cascade": bool(getattr(model_info, "has_cascade", False)),
        },
    }


def _sanitized_error_message(error: Any, *, fallback: str) -> str | None:
    """Return a useful error category without URLs, hosts, PINs or query data.

    Error strings from the underlying web or Modbus transport clients can
    embed host, IP, port or other connection details (e.g. "could not
    connect to 192.168.1.10:502"). Only a leading identifier-shaped
    ``SomeError: ...`` token is kept as a category label; anything else —
    which is exactly where private data would live — is replaced by
    ``fallback``.
    """
    if not isinstance(error, str) or not error.strip():
        return None
    clean_error = error.strip()
    if clean_error == "No web supplement data returned":
        return clean_error
    error_type, _, _details = clean_error.partition(":")
    clean_type = error_type.strip()
    if clean_type.isidentifier() and clean_type.endswith(("Error", "Exception", "Failed", "Failure")):
        return clean_type
    return fallback


def _last_write_error_diagnostics(coordinator: Any) -> dict[str, Any] | None:
    raw = getattr(coordinator, "last_write_error", None)
    if not isinstance(raw, dict):
        return None
    data = dict(raw)
    if "detail" in data:
        data["detail"] = _sanitized_error_message(data["detail"], fallback="Write error")
    return data


def _client_diagnostics(coordinator: Any) -> dict[str, Any]:
    """Return the API client's diagnostics with free-text error content sanitized.

    ``async_redact_data`` (applied by the caller) only redacts by dict key, so
    it cannot catch a host/port embedded inside ``last_error``'s free-text
    message (e.g. "could not connect to 192.168.1.10:502"). That field is
    sanitized here to a safe category label before redaction ever runs.
    """
    getter = getattr(coordinator, "client_diagnostics", None)
    if not callable(getter):
        return {}
    diagnostics = getter()
    if not isinstance(diagnostics, dict):
        return {}
    diagnostics = dict(diagnostics)
    if "last_error" in diagnostics:
        diagnostics["last_error"] = _sanitized_error_message(diagnostics["last_error"], fallback="Modbus request error")
    return diagnostics


def _sanitized_web_error(error: Any) -> str | None:
    """Return a useful error category without URLs, hosts, PINs or query data."""
    return _sanitized_error_message(error, fallback="Web supplement error")


def _web_supplement_diagnostics(coordinator: Any) -> dict[str, Any]:
    return {
        "enabled": bool(getattr(coordinator, "web_enabled", False)),
        "available": getattr(coordinator, "web_supplement", None) is not None,
        "last_error": _sanitized_web_error(getattr(coordinator, "last_web_error", None)),
        "navigator_pro_zones_observed": getattr(
            getattr(coordinator, "web_supplement", None), "navigator_pro_zones_observed", False
        )
        is True,
        "available_values": list(getattr(coordinator, "web_value_keys", ()) or ()),
        "missing_core_values": list(getattr(coordinator, "missing_web_core_values", ()) or ()),
        "unavailable_heating_circuits": [
            key
            for key in getattr(getattr(coordinator, "web_supplement", None), "unavailable_heating_circuits", ())
            if isinstance(key, str) and key in "ABCDEFG" and len(key) == 1
        ],
    }


def _model_conflict_diagnostics(coordinator: Any) -> dict[str, Any]:
    """Structured, redacted model-conflict summary for #170 diagnostics.

    Only detection-source fields are emitted (selected/stored family, web variant,
    firmware evidence, manual override, conflict flag). No host, PIN, serial, or
    other private connection data is included.
    """
    summary = getattr(coordinator, "model_conflict_summary", None)
    if not isinstance(summary, dict):
        return {
            "selected_family": None,
            "stored_family": None,
            "web_variant": None,
            "expected_web_variant": None,
            "web_variant_conflict": False,
            "software_version": None,
            "manual_override": None,
            "conflict": False,
        }
    return {
        "selected_family": summary.get("selected_family"),
        "stored_family": summary.get("stored_family"),
        "web_variant": summary.get("web_variant"),
        # Names which source disagrees, so a report shows whether the web
        # variant or the stored family drove the conflict (#192).
        "expected_web_variant": summary.get("expected_web_variant"),
        "web_variant_conflict": bool(summary.get("web_variant_conflict")),
        "software_version": summary.get("software_version"),
        "manual_override": summary.get("manual_override"),
        "conflict": bool(summary.get("conflict")),
    }


def _heating_circuit_type_diagnostics(coordinator: Any) -> dict[str, int] | None:
    """Emit the web-reported regulation type per heating circuit.

    Only circuit letters and the controller's raw type numbers are emitted —
    no names, hosts or identifiers. This is the field-confirmation basis for
    the differential-circuit detection mapping (#429): users can read the
    number their plant reports straight from the diagnostics download.
    """
    overview = getattr(getattr(coordinator, "web_supplement", None), "system_overview", None)
    circuits = getattr(overview, "heating_circuits", None)
    if not isinstance(circuits, (list, tuple)):
        return None
    types: dict[str, int] = {}
    for circuit in circuits:
        circuit_id = getattr(circuit, "circuit_id", None)
        circuit_type = getattr(circuit, "type", None)
        if isinstance(circuit_id, str) and circuit_id and isinstance(circuit_type, int):
            types[circuit_id.upper()] = circuit_type
    return types or None


def _controller_stats_cross_reference(coordinator: Any) -> dict[str, Any]:
    """Emit the syscount cross-reference for every known register that is
    currently present in the coordinator's data.

    Lets users correlate their Home Assistant reading with the controller's
    on-device ``syscount.ini`` counter and the KNX example-project object
    number, without having to pull the SD card. Only registers that are
    actually in ``coordinator.data`` are listed; absent registers are
    omitted so the diagnostics stay focused on what the integration can
    really see on this plant.

    No values are emitted here - this is purely a label cross-reference.
    """
    from .controller_stats_reference import SYSCOUNT_REGISTER_REFERENCE

    data = getattr(coordinator, "data", None) or {}
    rows: dict[str, Any] = {}
    for register_name in sorted(SYSCOUNT_REGISTER_REFERENCE):
        if register_name not in data:
            continue
        ref = SYSCOUNT_REGISTER_REFERENCE[register_name]
        rows[register_name] = {
            "syscount_key": ref.syscount_key,
            "internal_stats_id": ref.internal_stats_id,
            "knx_object": ref.knx_object,
            "label": ref.semantic_label,
        }
    return rows


def _thermal_power_comparison(coordinator: Any) -> dict[str, float] | None:
    """Compare two readings in the same snapshot without modifying energy totals."""
    from math import isfinite

    data = getattr(coordinator, "data", None)
    if not isinstance(data, dict):
        return None
    primary, meter = data.get("current_power"), data.get("thermal_power_flow_sensor")
    if not isinstance(primary, (int, float)) or not isinstance(meter, (int, float)):
        return None
    if any(isinstance(v, bool) or not isfinite(v) or v < 0 for v in (primary, meter)):
        return None
    return {
        "current_power_kw": primary,
        "thermal_power_flow_sensor_kw": meter,
        "primary_minus_meter_kw": round(primary - meter, 3),
    }


def _register_read_report(coordinator: Any) -> dict[str, Any]:
    """Per-register read report: what the controller answered, register by register.

    Every register of the resolved map gets one row with its address, type,
    documented range and a read status. Values come from the library's
    per-register read outcomes when available (idm-heatpump-api >= 2.4.2) —
    those keep the last decoded value and raw wire words even for reads that
    were rejected as outside the documented range, which is the evidence a
    maintainer needs to spot firmware quirks like a register documented as
    UINT16 that actually carries half of a 32-bit float (issue #364). With an
    older API the report degrades to names, addresses, ranges and the
    coordinator-side status mirror.

    All fields are structured values (numbers, fixed enum strings) — there is
    no free-text surface for private data.
    """
    map_names = getattr(coordinator, "register_map_names", None) or frozenset()
    if not map_names:
        # Web-only entries have an empty register map; nothing to report.
        return {"total": 0, "outcomes_available": False, "by_status": {}, "registers": []}

    data = getattr(coordinator, "data", None) or {}
    unused = set(getattr(coordinator, "unused_registers", None) or ())
    web_fallback = set(getattr(coordinator, "web_fallback_registers", None) or ())
    unsupported = set(getattr(coordinator, "unsupported_registers", None) or ())
    active_names = {reg.name for reg in (getattr(coordinator, "active_registers", None) or ())}

    client = getattr(coordinator, "client", None)
    outcomes: dict[str, dict[str, Any]] = {}
    outcomes_getter = getattr(client, "get_register_outcomes", None)
    if callable(outcomes_getter):
        raw_outcomes = outcomes_getter()
        if isinstance(raw_outcomes, dict):
            outcomes = raw_outcomes
    batch_unsafe: set[str] = set()
    batch_getter = getattr(client, "get_batch_unsafe_registers", None)
    if callable(batch_getter):
        batch_unsafe = set(batch_getter())

    get_register = getattr(coordinator, "get_register", None)

    def _row(name: str) -> dict[str, Any]:
        reg = get_register(name) if callable(get_register) else None
        raw_outcome = outcomes.get(name)
        outcome: dict[str, Any] = raw_outcome if isinstance(raw_outcome, dict) else {}
        outcome_status = outcome.get("status")
        value = outcome.get("value", data.get(name))
        reason = outcome.get("reason")

        if getattr(reg, "write_only", False):
            status = "write_only"
        elif name in unsupported or outcome_status == "unsupported":
            status = "unsupported"
        elif outcome_status == "suspect":
            status = "range_rejected"
        elif outcome_status == "device_error":
            status = "device_error"
        elif outcome_status == "decode_error":
            status = "decode_error"
        elif name in data:
            if name in unused:
                status = "unused_sentinel"
            elif name in web_fallback:
                status = "web_fallback"
            else:
                status = "ok"
        elif name in active_names:
            # Polled, but the poll returned nothing usable for it.
            status = "no_data"
        else:
            status = "not_polled"

        address = getattr(reg, "address", None)
        if address is None:
            address = outcome.get("address")
        row: dict[str, Any] = {"name": name, "address": address, "status": status}

        register_type = getattr(getattr(reg, "register_type", None), "value", None)
        if register_type is not None:
            row["type"] = register_type
        datatype = getattr(getattr(reg, "datatype", None), "value", None)
        if datatype is not None:
            row["datatype"] = datatype
        if value is not None:
            row["value"] = value
        if status == "web_fallback" and name in data:
            row["web_value"] = data[name]
        raw_words = outcome.get("raw_words")
        if raw_words:
            row["raw_words"] = list(raw_words)
        min_val = getattr(reg, "min_val", None)
        max_val = getattr(reg, "max_val", None)
        if min_val is not None or max_val is not None:
            row["documented_range"] = [min_val, max_val]
        unit = getattr(reg, "unit", None)
        if unit:
            row["unit"] = unit
        if reason:
            row["reason"] = reason
        if name in batch_unsafe:
            row["batch_unsafe"] = True
        return row

    def _sort_key(name: str) -> tuple[int, int, str]:
        reg = get_register(name) if callable(get_register) else None
        address = getattr(reg, "address", None)
        if address is None:
            outcome = outcomes.get(name) or {}
            address = outcome.get("address")
        return (address if isinstance(address, int) else 0, 0, name)

    rows = [_row(name) for name in sorted(map_names, key=_sort_key)]
    by_status: dict[str, int] = {}
    for row in rows:
        by_status[row["status"]] = by_status.get(row["status"], 0) + 1
    return {
        "total": len(rows),
        "outcomes_available": bool(outcomes),
        "by_status": by_status,
        "registers": rows,
    }


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, Any]:
    coordinator = entry.runtime_data.coordinator
    integration = await async_get_integration(hass, DOMAIN)
    versions = await async_runtime_versions(integration.manifest.get("version"))
    statistics = coordinator.poll_statistics

    return {
        "entry": async_redact_data(entry.as_dict(), TO_REDACT),
        "data": async_redact_data(
            {
                "scan_interval": (
                    coordinator.update_interval.total_seconds() if coordinator.update_interval is not None else None
                ),
                "registers_count": coordinator.registers_count,
                "last_update_success": coordinator.last_update_success,
                "communication": {
                    "last_poll_success": (statistics.last_success.isoformat() if statistics.last_success else None),
                    "last_poll_duration_seconds": statistics.last_duration,
                    "consecutive_failures": statistics.consecutive_failures,
                    "total_polls": statistics.total_polls,
                    "total_failures": statistics.total_failures,
                    "active_registers": statistics.planned_registers,
                    "total_registers_in_plan": statistics.known_registers,
                    "polling_jitter_percent": statistics.jitter_percent,
                    "write_cooldown_seconds": statistics.write_cooldown_seconds,
                    # Single-poll zero readings suppressed on lifetime energy
                    # counters (transient device glitch guard), and
                    # sub-tolerance step-backs held at the previous value
                    # (FLOAT32 rounding jitter guard, #578).
                    "transient_zero_suppressed": getattr(coordinator, "transient_zero_suppressed", 0),
                    "counter_jitter_suppressed": getattr(coordinator, "counter_jitter_suppressed", 0),
                },
                "model_name": coordinator.model_name,
                "firmware_version": coordinator.firmware_version,
                "connection": _connection_diagnostics(entry, coordinator),
                "heating_circuit_types": _heating_circuit_type_diagnostics(coordinator),
                "versions": {
                    "integration": versions.integration,
                    "idm_heatpump_api": versions.api,
                    "modbus_connection": versions.modbus_connection,
                    "tmodbus": versions.tmodbus,
                    "home_assistant": versions.home_assistant,
                    "python": versions.python,
                },
                "installer_report": build_service_report(coordinator, versions),
                "model_info": _model_info_diagnostics(coordinator.model_info),
                "model_conflict": _model_conflict_diagnostics(coordinator),
                "controller_stats_cross_reference": _controller_stats_cross_reference(coordinator),
                "client_diagnostics": async_redact_data(_client_diagnostics(coordinator), TO_REDACT),
                # The reason the last write failed. Without it a "write rejected"
                # bug report carries no evidence at all unless the reporter had
                # debug logging on before the failure (#237).
                "last_write_error": _last_write_error_diagnostics(coordinator),
                "web_supplement": _web_supplement_diagnostics(coordinator),
                "unused_registers": sorted(coordinator.unused_registers),
                "unsupported_registers": sorted(coordinator.unsupported_registers),
                "thermal_power_comparison": _thermal_power_comparison(coordinator),
                "equipment_codes": getattr(getattr(coordinator, "web_supplement", None), "observed_settings", {}),
                "register_read_report": _register_read_report(coordinator),
                "sensor_count": len(coordinator.sensor_descriptions),
                "binary_sensor_count": len(coordinator.binary_sensor_descriptions),
                "number_count": len(coordinator.number_descriptions),
                "select_count": len(coordinator.select_descriptions),
                "switch_count": len(coordinator.switch_descriptions),
                "predictive_advisor": _predictive_advisor_diagnostics(entry),
                "outbound_payload_previews": _outbound_payload_previews(entry),
                "energy_statistics": _energy_statistics_diagnostics(coordinator),
                # Every writable setpoint with value and range: the local
                # export of the plant's settings, read-only.
                "setpoints": [item.to_dict() for item in setpoint_items(coordinator).values()],
                "setpoint_snapshot": _setpoint_snapshot_diagnostics(coordinator),
                "knx_bridge": _knx_bridge_diagnostics(entry),
            },
            TO_REDACT,
        ),
    }


def _outbound_payload_previews(entry: ConfigEntry) -> dict[str, Any]:
    """Dry runs of the two consented outbound payloads, without any network call.

    Shown only for the optional features that are set up on this entry; device
    identifiers pass through the same redaction as the rest of the export.
    """
    runtime = getattr(entry, "runtime_data", None)
    previews: dict[str, Any] = {}
    advisor = getattr(runtime, "ai_advisor", None)
    if advisor is not None:
        previews["ai_cloud"] = preview_cloud_payload(advisor.facts)
    telemetry = getattr(runtime, "telemetry", None)
    if telemetry is not None:
        preview = preview_telemetry_payload(telemetry.payload())
        previews["telemetry"] = {
            **preview,
            "payload": async_redact_data(preview["payload"], TO_REDACT | {"consent_at"}),
        }
    return previews


def _predictive_advisor_diagnostics(entry: ConfigEntry) -> dict[str, Any] | None:
    """Advisor observation state and the full per-key quality table.

    The quality counters change with every snapshot, so they deliberately do
    not live in the status sensor's attributes (recorder churn); diagnostics
    is their home.
    """
    from .predictive_advisor import PredictiveAdvisor
    from .predictive_advisor_entities import runtime_advisor_engine, runtime_predictive_advisor

    advisor = runtime_predictive_advisor(entry.runtime_data)
    if not isinstance(advisor, PredictiveAdvisor):
        return None
    section: dict[str, Any] = {
        "stage": advisor.stage,
        "observation_days": advisor.observation_days,
        "confidence": advisor.confidence,
        "usable_fraction": advisor.usable_fraction,
        "data_quality": advisor.quality_summary(),
        "active_recommendations": [rec.id for rec in advisor.active_recommendations],
        "write_actions": False,
    }
    engine = runtime_advisor_engine(entry.runtime_data)
    if engine is not None:
        section["efficiency"] = engine.efficiency
    return section


def _setpoint_snapshot_diagnostics(coordinator: Any) -> dict[str, Any] | None:
    """The saved setpoint reference of the configuration guard, None without one."""
    guard = getattr(coordinator, "config_guard", None)
    if guard is None or not guard.configured:
        return None
    return {
        "saved_at": guard.saved_at,
        "values": dict(guard.values),
        "drift": getattr(coordinator, "config_drift", None),
    }


def _energy_statistics_diagnostics(coordinator: Any) -> dict[str, Any] | None:
    """Per-mode COP split of the persistent energy statistics."""
    statistics = getattr(coordinator, "energy_statistics", None)
    if statistics is None:
        return None
    return {
        "heat_comparison": getattr(statistics, "heat_comparison", {}),
        "total_cop": statistics.total_cop,
        "heating_cop_total": statistics.heating_cop_total,
        "dhw_cop_total": statistics.dhw_cop_total,
        "heating_electrical_kwh": round(statistics.heating_electrical_kwh, 2),
        "heating_thermal_kwh": round(statistics.heating_thermal_kwh, 2),
        "dhw_electrical_kwh": round(statistics.dhw_electrical_kwh, 2),
        "dhw_thermal_kwh": round(statistics.dhw_thermal_kwh, 2),
    }


def _knx_bridge_diagnostics(entry: ConfigEntry) -> dict[str, Any] | None:
    """Runtime status and telegram counters of the optional KNX bridge."""
    runtime_data = getattr(entry, "runtime_data", None)
    bridge = getattr(runtime_data, "knx_bridge", None)
    diag = getattr(bridge, "diagnostics", None)
    if not callable(diag):
        return None
    result = diag()
    return dict(result) if isinstance(result, dict) else None
