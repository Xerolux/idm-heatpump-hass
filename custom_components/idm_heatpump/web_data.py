"""Optional local web supplement support for IDM Navigator controllers."""

from __future__ import annotations

import asyncio
import inspect
import ipaddress
import json
import logging
import math
import re
import weakref
from collections.abc import Callable, Coroutine
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, Protocol

from homeassistant.helpers.aiohttp_client import async_create_clientsession, async_get_clientsession
from homeassistant.util import dt as dt_util

from .const import HEATING_CIRCUITS_OPTIONAL, MODEL, WEB_READ_TIMEOUT, CircuitMode
from .web_demand_reason import async_read_home_detail

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)


def navigator10_clock_utc(timestamp_ms: object) -> datetime | None:
    """Interpret the Navigator's epoch-encoded wall time in the plant's HA time zone."""
    if type(timestamp_ms) is not int:
        return None
    try:
        wall_time = datetime.fromtimestamp(timestamp_ms / 1000, tz=UTC).replace(tzinfo=None)
        return dt_util.as_utc(wall_time)
    except (OverflowError, OSError, ValueError):
        return None


class _ClosableSession(Protocol):
    async def close(self) -> None:
        """Close the HTTP session."""


#: Releases one aiohttp session. ``None`` where the session is not ours to release.
type _SessionRelease = Callable[[], Coroutine[Any, Any, None]]


class _IdmWebClient(Protocol):
    async def read_data(self) -> Any:
        """Read one web data snapshot."""

    async def close(self) -> None:
        """Close the web client."""


class IdmWebAuthenticationFailed(Exception):
    """Raised when the local Navigator web interface rejects the configured PIN."""


@dataclass(frozen=True)
class IdmWebSensorValue:
    """One normalized web supplement value for Home Assistant sensors.

    ``native_value`` is ``None`` when the controller's web page itself has no
    value for this slot: Navigator web interfaces render placeholders such as
    ``---`` while a demand is idle, and passing that text through as the state
    of a numeric sensor makes Home Assistant reject the entity on every
    update (issue #532: 273 listener errors on a kW power sensor).
    """

    value: str
    native_value: str | float | None
    unit: str | None = None


# Text the Navigator web pages emit for "this slot has no value right now".
# Kept deliberately small: only placeholders observed on real controllers
# belong here, so a legitimate text value can never be swallowed.
_NO_VALUE_TEXT_VALUES = frozenset({"---"})

# Both periods come from statistic/detail, in separate responses.
_HEAT_QUANTITIES = {"heating": "heat_quantity_heating", "priority": "heat_quantity_hotwater"}


@dataclass(frozen=True)
class IdmWebSupplement:
    """Normalized subset of optional local web data."""

    navigator_version: str | None = None
    software_version: str | None = None
    legacy_firmware: str | None = None
    heatpump_model: str | None = None
    web_variant: str | None = None
    myidm_id: str | None = None
    values: dict[str, str] = field(default_factory=dict)
    sensor_values: dict[str, IdmWebSensorValue] = field(default_factory=dict)
    observed_settings: dict[str, float] = field(default_factory=dict)
    demand_reason: Any | None = None
    # Navigator 10 status/overview snapshot (jsonVersion, userlevel,
    # controller clock); None on other variants or when the frame failed.
    status: Any | None = None
    # Navigator 10 system.freshwater/overview snapshot (circulation state,
    # status info, DHW system mode); None on other variants or on failure.
    freshwater: Any | None = None
    # Navigator 10 home/overview snapshot (operating-mode state with the
    # controller's own selectable values); None on other variants or failure.
    home_overview: Any | None = None
    # Navigator 10 hot-water setpoint parameter (the device's own declared
    # range with the current value); None on other variants or failure.
    dhw_setpoint: Any | None = None
    # Whether the Navigator 10 settings tree shows a hot water station
    # ("Warmwasserstation"). True: the tree lists the station page or its
    # tapping setpoint. False: a complete tree lists neither, so the plant has
    # none and the station's value entities are not created (#809). None: not
    # determined (other variant, older API, incomplete or failed tree read).
    hotwater_station: bool | None = None
    # Heating circuits of a Navigator 10 (system.heatingcircuit/detail per
    # configured circuit); empty on other variants or failure.
    heating_circuits: tuple[Any, ...] = ()
    unavailable_heating_circuits: tuple[str, ...] = ()
    # Navigator 10 system.heatpump.performance snapshot (live power figures:
    # consumption, environment/source side, heating rod, modes); None on
    # other variants or when the frame failed.
    performance: Any | None = None
    # Navigator 10 system/overview snapshot (complete plant). Carries every
    # configured heating circuit with its regulation type - the level-0
    # source for differential-circuit detection (the Heizsystem setting page
    # answers only while the controller is unlocked at the display). None on
    # other variants or when the frame failed.
    system_overview: Any | None = None
    # Navigator 10 weather/detail snapshot (the controller's own forecast via
    # the myiDM service: today plus up to six forecast days); None on other
    # variants or when the frame failed.
    weather: Any | None = None
    # Navigator 10 ion/overview snapshot (iON cloud energy-optimization
    # status); None on other variants or when the frame failed.
    ion: Any | None = None
    # Navigator 10 energyflow/overview snapshot (grid/PV power of the
    # energy-flow widget); None on other variants or when the frame failed.
    energyflow: Any | None = None
    navigator_pro_zones_observed: bool = False

    @property
    def model_name(self) -> str | None:
        """Return the best Home Assistant device model from the web snapshot."""
        if self.navigator_version:
            return self.navigator_version
        return self.heatpump_model


def manual_cooling_offered(supplement: IdmWebSupplement | None, circuit_id: str) -> bool | None:
    """Return the matching Navigator 10 circuit's explicit mode capability.

    Missing, incomplete or mismatched detail is unknown, not a negative
    capability. A saved cooling setpoint or current active-mode register
    says nothing about the controller's offered operating modes.
    """
    if supplement is None or supplement.web_variant != "nav10":
        return None
    for circuit in supplement.heating_circuits:
        if circuit.hc_id.upper() != circuit_id.upper():
            continue
        keys = {option.key for option in circuit.mode_options}
        if circuit.mode_parameter_id != f"HK{circuit_id.upper()}01" or circuit.mode_value not in keys:
            return None
        if CircuitMode.MANUAL_COOL in keys:
            return True
        # The captured read-only mode lists include at least these baseline
        # choices. A partial list containing only the current value is not
        # sufficient evidence to exclude cooling.
        if {CircuitMode.OFF, CircuitMode.TIMED, CircuitMode.NORMAL}.issubset(keys):
            return False
        return None
    return None


def _read_str_attr(source: Any, attr: str) -> str | None:
    value = getattr(source, attr, None)
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def _local_part(value: Any) -> str | None:
    """Return the compact ID part before @ for myIDM account values."""
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text:
        return None
    if "@" in text:
        text = text.split("@", 1)[0].strip()
    return text or None


def _read_myidm_id(data: Any, values: dict[Any, Any]) -> str | None:
    """Read the myIDM ID from common API fields and normalize mail-style IDs."""
    for attr in ("myidm_id", "myIDMId", "myidmId", "myidm_email", "myidmEmail"):
        value = _local_part(getattr(data, attr, None))
        if value is not None:
            return value

    for key, raw_value in values.items():
        key_text = str(key).casefold()
        value = _local_part(raw_value)
        if value is None:
            continue
        if key_text in {"myidm_id", "myidmid"} or "myidm" in key_text:
            return value
        if key_text in {"email", "user_email", "username"} and value.casefold().startswith("m"):
            return value
    return None


_UNIT_SUFFIX_RE = re.compile(r"^\s*(-?\d+(?:[.,]\d+)?)\s*([A-Za-z°/%]+(?:/[A-Za-z]+)?)?\s*$")


def _normalize_sensor_value(value: Any) -> IdmWebSensorValue:
    raw_value = getattr(value, "value", value)
    text_value = str(raw_value).strip()
    numeric_value = getattr(value, "numeric_value", None)
    unit = getattr(value, "unit", None)
    if text_value in _NO_VALUE_TEXT_VALUES:
        return IdmWebSensorValue(value=text_value, native_value=None, unit=unit)
    if not isinstance(numeric_value, bool) and isinstance(numeric_value, (int, float)) and math.isfinite(numeric_value):
        return IdmWebSensorValue(value=text_value, native_value=float(numeric_value), unit=unit)

    match = _UNIT_SUFFIX_RE.match(text_value)
    if match is not None:
        try:
            parsed = float(match.group(1).replace(",", "."))
        except ValueError:  # pragma: no cover - the unit suffix pattern only matches float syntax
            parsed = None
        if parsed is not None and math.isfinite(parsed):
            return IdmWebSensorValue(value=text_value, native_value=parsed, unit=unit or match.group(2))

    return IdmWebSensorValue(value=text_value, native_value=text_value, unit=unit)


_LEGACY_FIRMWARE_LABEL = re.compile(
    r"<b>\s*Navigator Version\s*:\s*(?:&nbsp;?)?\s*</b>\s*(n1\.[07][a-z]\d{1,4})\s*<",
    re.IGNORECASE | re.ASCII,
)


def _legacy_firmware_from_settings(raw: str) -> str | None:
    if len(raw) > 1024 * 1024:
        return None
    try:
        payload = json.loads(raw)
    except (ValueError, RecursionError):
        payload = raw
    pending = [payload]
    versions: set[str] = set()
    while pending:
        node = pending.pop()
        if isinstance(node, list):
            pending.extend(node)
        elif isinstance(node, dict):
            pending.extend(node[key] for key in ("items", "value") if key in node)
        elif isinstance(node, str):
            versions.update(match.casefold() for match in _LEGACY_FIRMWARE_LABEL.findall(node))
    return next(iter(versions)) if len(versions) == 1 else None


def _normalize_web_data(data: Any, web_variant: str | None = None) -> IdmWebSupplement:
    simple_values = getattr(data, "simple_values", None)
    values = dict(simple_values) if isinstance(simple_values, dict) else {}
    raw_values = getattr(data, "values", None)
    sensor_values = (
        {str(name): _normalize_sensor_value(value) for name, value in raw_values.items()}
        if isinstance(raw_values, dict)
        else {str(name): _normalize_sensor_value(value) for name, value in values.items()}
    )
    # Analogue pump signals use -1 as the controller's "output off" marker
    # (M73 station pump, M88 differential-temperature pump): drop the marker
    # so the numeric sensor does not report a bogus negative percentage. The
    # pump running state itself comes from the structured overview frames.
    for pump_key in ("hotwater_station_pump_percentage", "diff_temp_pump_signal"):
        if (pump := sensor_values.get(pump_key)) is not None and pump.native_value == -1:
            sensor_values.pop(pump_key)
            values.pop(pump_key, None)

    metadata_values = {
        "navigator_version": _read_str_attr(data, "navigator_version"),
        "software_version": _read_str_attr(data, "software_version"),
        "heatpump_model": _read_str_attr(data, "heatpump_model"),
    }
    myidm_id = _read_myidm_id(data, values)
    if myidm_id is not None:
        metadata_values["myidm_id"] = myidm_id
    for name, value in metadata_values.items():
        if value is None:
            continue
        values[name] = value
        sensor_values[name] = IdmWebSensorValue(value=value, native_value=value)

    raw = getattr(data, "raw_responses", None)
    settings = raw.get("/data/settings.php") if web_variant == "nav20" and isinstance(raw, dict) else None
    legacy_firmware = _legacy_firmware_from_settings(settings) if isinstance(settings, str) else None
    if web_variant == "nav20" and isinstance(raw, dict):
        # The API caches the result. Keep controller metadata, not raw web pages.
        raw.clear()
    return IdmWebSupplement(
        legacy_firmware=legacy_firmware,
        navigator_pro_zones_observed=web_variant == "nav20"
        and getattr(data, "navigator_pro_zones_observed", False) is True,
        navigator_version=_read_str_attr(data, "navigator_version"),
        software_version=_read_str_attr(data, "software_version"),
        heatpump_model=_read_str_attr(data, "heatpump_model"),
        web_variant=web_variant,
        myidm_id=myidm_id,
        values={str(key): str(value) for key, value in values.items()},
        sensor_values=sensor_values,
    )


def _add_web_notifications(
    supplement: IdmWebSupplement,
    notifications: Any,
) -> IdmWebSupplement:
    """Return a supplement enriched with Navigator 10 infosystem notifications."""
    count = getattr(notifications, "count", None)
    summary = getattr(notifications, "summary", None)
    if isinstance(count, bool) or not isinstance(count, int) or not isinstance(summary, str):
        return supplement

    values = dict(supplement.values)
    sensor_values = dict(supplement.sensor_values)
    values["infosystem_notification_count"] = str(count)
    values["infosystem_notifications"] = summary
    sensor_values["infosystem_notification_count"] = IdmWebSensorValue(
        value=str(count),
        native_value=float(count),
    )
    sensor_values["infosystem_notifications"] = IdmWebSensorValue(
        value=summary,
        native_value=summary,
    )
    return replace(supplement, values=values, sensor_values=sensor_values)


async def _read_optional_notifications(
    client: _IdmWebClient,
    supplement: IdmWebSupplement,
    *,
    read_timeout: float = WEB_READ_TIMEOUT,
) -> IdmWebSupplement:
    read_notifications = getattr(client, "read_notifications", None)
    if read_notifications is None:
        return supplement
    try:
        async with asyncio.timeout(read_timeout):
            notifications = await read_notifications()
    except Exception:
        _LOGGER.debug("IDM web notifications read failed", exc_info=True)
        return supplement
    return _add_web_notifications(supplement, notifications)


async def _read_optional_demand_reason(
    client: _IdmWebClient,
    supplement: IdmWebSupplement,
) -> IdmWebSupplement:
    """Augment a Navigator 10 snapshot with the home-screen demand reason.

    Uses the public API method (``read_home_detail``, idm-heatpump-api 2.3.0+)
    under the same hard time limit as the rest of the snapshot. Strictly
    optional: any failure keeps the supplement unchanged, and the Navigator
    2.0 PHP client has no home controller at all.
    """
    if supplement.web_variant != "nav10":
        return supplement
    try:
        async with asyncio.timeout(WEB_READ_TIMEOUT):
            detail = await async_read_home_detail(client)
    except Exception:
        _LOGGER.debug("IDM web home/detail read failed", exc_info=True)
        return supplement
    if detail is None:
        return supplement
    return replace(supplement, demand_reason=detail)


def _with_sensor_values(
    supplement: IdmWebSupplement,
    extra: dict[str, IdmWebSensorValue],
    **field_updates: Any,
) -> IdmWebSupplement:
    """Return a supplement with merged sensor values and updated fields."""
    if not extra and not field_updates:
        return supplement
    sensor_values = dict(supplement.sensor_values)
    sensor_values.update(extra)
    values = dict(supplement.values)
    values.update({name: item.value for name, item in extra.items()})
    return replace(supplement, values=values, sensor_values=sensor_values, **field_updates)


def _statistic_sensor_value(value: Any) -> IdmWebSensorValue:
    """Convert one API statistic value into a kWh sensor value."""
    text = str(getattr(value, "value", value))
    try:
        numeric = float(text)
    except ValueError:
        numeric = None
    if numeric is not None and not math.isfinite(numeric):
        numeric = None
    return IdmWebSensorValue(value=text, native_value=numeric, unit="kWh")


def _valid_web_counters(supplement: IdmWebSupplement) -> IdmWebSupplement:
    """Discard missing, non-finite and negative web counter readings before publication."""
    invalid = set()
    for key, entry in supplement.sensor_values.items():
        if not (
            key.endswith("_hours")
            or key.startswith(("switch_cycles_", "heat_quantity_", "stat_runtime_", "stat_genheat_", "stat_elcons_"))
            or key in {"hotwater_circulation_heat_quantity", "hotwater_tapping_heat_quantity"}
        ):
            continue
        number = entry.native_value
        if not isinstance(number, (int, float)) or not math.isfinite(number) or number < 0:
            invalid.add(key)
    if not invalid:
        return supplement
    return replace(
        supplement,
        sensor_values={k: v for k, v in supplement.sensor_values.items() if k not in invalid},
        values={k: v for k, v in supplement.values.items() if k not in invalid},
    )


def guard_heat_quantity_rollover(supplement: IdmWebSupplement, previous: IdmWebSupplement | None) -> IdmWebSupplement:
    """Check lifetime gains against today's heat around the Navigator's midnight (#751)."""
    if supplement.web_variant != "nav10":
        return supplement
    clock = navigator10_clock_utc(getattr(supplement.status, "timestamp_ms", None))
    local = dt_util.as_local(clock) if clock is not None else dt_util.now()
    if not (local.hour == 23 and local.minute >= 55 or local.hour == 0 and local.minute < 5):
        return supplement
    old = previous.sensor_values if previous is not None else {}
    readings = supplement.sensor_values
    held = {}
    missing = set()
    for prefix in _HEAT_QUANTITIES.values():
        total_key, today_key = f"{prefix}_total", f"{prefix}_today"
        if total_key not in readings:
            continue
        last = old.get(total_key)
        if last is None:
            # No trusted baseline, for example when HA restarts at midnight.
            missing.add(total_key)
            continue
        current, baseline = readings[total_key].native_value, last.native_value
        if not isinstance(current, (int, float)) or not isinstance(baseline, (int, float)) or current <= baseline:
            continue
        today = getattr(readings.get(today_key), "native_value", None)
        last_today = getattr(old.get(today_key), "native_value", None)
        if isinstance(today, (int, float)) and isinstance(last_today, (int, float)):
            gain = today - last_today if today >= last_today else today
            # Both counters are reported to two decimals in separate frames.
            if current - baseline <= gain + 0.05:
                continue
        held[total_key] = last
    if missing:
        supplement = replace(
            supplement,
            sensor_values={k: v for k, v in readings.items() if k not in missing},
            values={k: v for k, v in supplement.values.items() if k not in missing},
        )
    return _with_sensor_values(supplement, held)


async def _read_optional_statistics(
    client: _IdmWebClient,
    supplement: IdmWebSupplement,
) -> IdmWebSupplement:
    """Augment a Navigator 10 snapshot with the device-side heat quantities.

    Reads ``statistic/detail`` for the heat-quantity block (statisticType 6,
    verified against a live controller; the selector constants live in
    idm-heatpump-api) with both the lifetime total and the today aggregation.
    The controller's own heat totals are an independent cross-check for the
    self-integrated energy statistics. Strictly optional: any failure keeps
    the supplement unchanged.
    """
    if supplement.web_variant != "nav10":
        return supplement
    from idm_heatpump import (
        NAVIGATOR10_STATISTIC_HEAT_QUANTITIES,
        NAVIGATOR10_STATISTIC_PERIOD_TODAY,
        NAVIGATOR10_STATISTIC_PERIOD_TOTAL,
    )

    read_statistics = getattr(client, "read_statistics", None)
    if not callable(read_statistics):
        return supplement
    extra: dict[str, IdmWebSensorValue] = {}
    try:
        async with asyncio.timeout(WEB_READ_TIMEOUT):
            totals = await read_statistics(
                NAVIGATOR10_STATISTIC_HEAT_QUANTITIES,
                NAVIGATOR10_STATISTIC_PERIOD_TOTAL,
                "hq",
            )
            todays = await read_statistics(
                NAVIGATOR10_STATISTIC_HEAT_QUANTITIES,
                NAVIGATOR10_STATISTIC_PERIOD_TODAY,
                "hq",
            )
    except Exception:
        _LOGGER.debug("IDM web statistic/detail read failed", exc_info=True)
        return supplement
    for parsed, period in ((totals, "total"), (todays, "today")):
        values = getattr(parsed, "values", None) or {}
        for raw_key, target in _HEAT_QUANTITIES.items():
            if (value := values.get(f"hq_{period}_{raw_key}")) is not None:
                extra[f"{target}_{period}"] = _statistic_sensor_value(value)
    return _with_sensor_values(supplement, extra)


async def _read_optional_freshwater(
    client: _IdmWebClient,
    supplement: IdmWebSupplement,
) -> IdmWebSupplement:
    """Augment a Navigator 10 snapshot with the domestic-hot-water detail.

    ``system.freshwater/overview`` carries the circulation-pump state and the
    numeric status info — two values the Modbus map does not expose. The tank
    temperatures are deliberately not republished: the Modbus registers and
    the web setting pages already provide them. Strictly optional.
    """
    if supplement.web_variant != "nav10":
        return supplement
    read_freshwater = getattr(client, "read_freshwater_overview", None)
    if not callable(read_freshwater):
        return supplement
    try:
        async with asyncio.timeout(WEB_READ_TIMEOUT):
            freshwater = await read_freshwater()
    except Exception:
        _LOGGER.debug("IDM web system.freshwater/overview read failed", exc_info=True)
        return supplement
    extra: dict[str, IdmWebSensorValue] = {}
    circulation = getattr(freshwater, "circulation_active", None)
    if circulation is not None:
        extra["dhw_circulation_active"] = IdmWebSensorValue(
            value="on" if circulation else "off",
            native_value=1.0 if circulation else 0.0,
        )
    status = getattr(freshwater, "status", None)
    if status is not None and not isinstance(status, bool):
        try:
            status_num = float(status)
        except (TypeError, ValueError):
            status_num = None
        if status_num is not None and math.isfinite(status_num):
            extra["dhw_status_info"] = IdmWebSensorValue(value=str(status), native_value=status_num)
    return _with_sensor_values(supplement, extra, freshwater=freshwater)


async def _read_optional_home_overview(
    client: _IdmWebClient,
    supplement: IdmWebSupplement,
) -> IdmWebSupplement:
    """Augment a Navigator 10 snapshot with the home/overview mode tile.

    The frame carries the operating-mode widget — the current value and the
    controller's own selectable values, numbered like the Modbus
    ``system_mode`` register. It is the state source for the web-only
    operating-mode control. Strictly optional.
    """
    if supplement.web_variant != "nav10":
        return supplement
    read_home_overview = getattr(client, "read_home_overview", None)
    if not callable(read_home_overview):
        return supplement
    try:
        async with asyncio.timeout(WEB_READ_TIMEOUT):
            overview = await read_home_overview()
    except Exception:
        _LOGGER.debug("IDM web home/overview read failed", exc_info=True)
        return supplement
    return replace(supplement, home_overview=overview)


async def _read_optional_status(
    client: _IdmWebClient,
    supplement: IdmWebSupplement,
) -> IdmWebSupplement:
    """Augment a Navigator 10 snapshot with the status/overview frame.

    The frame carries connection-level facts (jsonVersion, active userlevel,
    controller clock, frost-protection flag). The dedicated controller-clock
    entity publishes them; nothing enters ``sensor_values`` here. Strictly
    optional.
    """
    if supplement.web_variant != "nav10":
        return supplement
    read_status = getattr(client, "read_status_overview", None)
    if not callable(read_status):
        return supplement
    try:
        async with asyncio.timeout(WEB_READ_TIMEOUT):
            status = await read_status()
    except Exception:
        _LOGGER.debug("IDM web status/overview read failed", exc_info=True)
        return supplement
    return replace(supplement, status=status)


# Web clients whose controller answered the hot-water setpoint read with
# anything but the definition. The answer describes the firmware and the
# plant, so the question is not asked again on the same connection; the set
# holds the client weakly, and a rebuilt client (reconnect, entry reload)
# asks once more (#804).
_dhw_setpoint_unavailable: weakref.WeakSet[object] = weakref.WeakSet()

#: Web values of the hot water station ("Warmwasserstation"): tapping flow
#: (sensor row B108), flow switch (digital input B1) and pump output (analogue
#: output M22). The controller lists these rows whether or not a station is
#: installed, so they become entities only where the settings tree shows one.
HOTWATER_STATION_VALUE_KEYS: tuple[str, ...] = (
    "hotwater_station_flowmeter",
    "hotwater_station_flow_switch",
    "hotwater_station_pump_percentage",
)

# Clients whose complete settings tree showed no hot water station; the fact
# is logged once per connection.
_hotwater_station_absent_logged: weakref.WeakSet[object] = weakref.WeakSet()


def _first_seen(seen: weakref.WeakSet[object], client: object) -> bool:
    """Return True when the client is new to the set, and add it.

    A client that cannot be referenced weakly is never remembered: the fact
    is then reported again on the next cycle instead of leaking.
    """
    if client in seen:
        return False
    try:
        seen.add(client)
    except TypeError:
        return True
    return True


def hotwater_station_absent(supplement: IdmWebSupplement | None) -> bool:
    """True only when the controller's settings were read completely and show no station.

    Everything else — no supplement yet, another Navigator variant, an
    incomplete or failed tree read — keeps the station entities as before.
    """
    return supplement is not None and supplement.hotwater_station is False


def _tree_shows_hotwater_station(tree: Any) -> bool:
    """Return whether a Navigator 10 settings tree lists a hot water station.

    Two traces, both named in the controller's own interface dictionary: the
    tapping setpoint item, defined "for hot water tapping in systems with an
    iDM hot water station", and a settings page of the station family
    (``N2_HWS_3`` is "Warmwasserstation 3.0"). The station's information
    entry ``N2_HWS_INFO`` is not counted: whether a plant without a station
    lists it is not known.
    """
    from idm_heatpump import (
        NAVIGATOR10_DHW_SETPOINT_SETTING_NAME,
        NAVIGATOR10_HOT_WATER_STATION_NAME_PREFIX,
        NAVIGATOR10_SETTING_PAGE_TYPES,
    )

    items = tree.items()
    if any(item.name == NAVIGATOR10_DHW_SETPOINT_SETTING_NAME for item in items):
        return True
    return any(
        item.name is not None
        and item.name.startswith(NAVIGATOR10_HOT_WATER_STATION_NAME_PREFIX)
        and item.type in NAVIGATOR10_SETTING_PAGE_TYPES
        for item in items
    )


async def _read_optional_hotwater_station(
    client: _IdmWebClient,
    supplement: IdmWebSupplement,
) -> IdmWebSupplement:
    """Record whether the controller's settings show a hot water station.

    The station's flow, flow switch and pump rows are listed whether or not a
    station is installed, and an idle station reads like a missing one: 0.0
    l/min, switch off, output off. The value entities for them are therefore
    created only where the settings tree shows a station (#809). On the
    confirmed firmware the hot-water setpoint read answers before any walk is
    needed; otherwise the tree comes from the walk the setpoint lookup already
    paid for, cached in the client. Strictly optional: any failure leaves the
    flag ``None`` and the entities as before.
    """
    if supplement.web_variant != "nav10":
        return supplement
    if supplement.dhw_setpoint is not None:
        return replace(supplement, hotwater_station=True)
    read_tree = getattr(client, "read_settings_tree", None)
    if not callable(read_tree):
        return supplement
    try:
        async with asyncio.timeout(WEB_READ_TIMEOUT):
            tree = await read_tree()
    except Exception:
        _LOGGER.debug("IDM web settings tree read failed", exc_info=True)
        return supplement
    if not getattr(tree, "complete", False):
        return supplement
    station = _tree_shows_hotwater_station(tree)
    if not station and _first_seen(_hotwater_station_absent_logged, client):
        _LOGGER.info(
            "IDM Navigator settings show no hot water station; the hot water station "
            "entities (flow, flow switch, pump) are left out on this plant"
        )
    return replace(supplement, hotwater_station=station)


def _remember_dhw_setpoint_unavailable(client: object) -> None:
    """Latch the unanswered hot-water setpoint read for this client."""
    try:
        _dhw_setpoint_unavailable.add(client)
    except TypeError:
        # Not weak-referenceable: the read is simply asked again next cycle.
        pass


def _controller_reason(error: Exception) -> str:
    """Return why the controller does not serve the hot-water setpoint, as far as it said.

    idm-heatpump-api 2.21.0 reports the controller's own note on
    ``IdmWebSettingUnavailableError`` as ``reason``: ``not_found`` when the
    firmware or plant has no such item, ``not_a_detail_item`` when the ID is a
    page, ``not_accessible`` when it is level-gated. The generic response
    error of an older API carries no reason.
    """
    reason = getattr(error, "reason", None)
    return reason if isinstance(reason, str) else "unexpected response"


async def _read_optional_dhw_setpoint(
    client: _IdmWebClient,
    supplement: IdmWebSupplement,
) -> IdmWebSupplement:
    """Augment a Navigator 10 snapshot with the hot-water setpoint.

    Reads the settings-tree parameter (``FW030``) with the device's own
    declared range and the current value — the state and bounds of the
    web-only setpoint control. idm-heatpump-api 2.21.0 locates the item in
    the controller's own settings tree by name, so a plant that keeps it under
    another numeric ID is served too. Once the controller has answered with
    anything but the definition, the read is not repeated on this client:
    the answer describes the firmware and the plant, and asking again on every
    cycle only repeated the request and the log line (#804). Strictly
    optional: any failure keeps the supplement unchanged.
    """
    if supplement.web_variant != "nav10":
        return supplement
    if client in _dhw_setpoint_unavailable:
        return supplement
    read_definition = getattr(client, "read_dhw_setpoint_setting", None)
    try:
        from idm_heatpump import NAVIGATOR10_DHW_SETPOINT_SETTING_ID, IdmWebResponseError

        async with asyncio.timeout(WEB_READ_TIMEOUT):
            if callable(read_definition):
                parameter = await read_definition()
            else:
                read_setting_parameter = getattr(client, "read_setting_parameter", None)
                if not callable(read_setting_parameter):
                    return supplement
                parameter = await read_setting_parameter(NAVIGATOR10_DHW_SETPOINT_SETTING_ID)
    except IdmWebResponseError as err:
        # The controller answered, but not with the definition: the item does
        # not exist on this firmware or plant, the ID is a page, the item is
        # level-gated, or the answer has an unknown shape. None of that
        # changes while the connection lives.
        _remember_dhw_setpoint_unavailable(client)
        _LOGGER.info(
            "IDM Navigator web hot-water setpoint is not served by this controller (%s); "
            "the integration stops asking for it on this connection. Modbus values are "
            "not affected; a web-only entry has no hot-water control",
            _controller_reason(err),
        )
        return supplement
    except Exception:
        _LOGGER.debug("IDM web hot-water setpoint read failed", exc_info=True)
        return supplement
    if getattr(parameter, "param", None) != "FW030":
        return supplement
    return replace(supplement, dhw_setpoint=parameter)


async def _read_optional_nav20_statistics(
    client: _IdmWebClient,
    supplement: IdmWebSupplement,
) -> IdmWebSupplement:
    """Augment a Navigator 2.0 snapshot with the statistics pages.

    The three statistics.php types (runtime, generated heat, electrical
    energy) arrive as JSON with the page's own unit scale; the API
    normalizes them to hours/kWh. Strictly optional: any failure keeps the
    supplement unchanged. Navigator 2.0 only - the Navigator 10 statistics
    arrive through the WebSocket in :func:`_read_optional_statistics`.
    """
    if supplement.web_variant != "nav20":
        return supplement
    read_statistics = getattr(client, "read_statistics", None)
    if not callable(read_statistics):
        return supplement
    try:
        async with asyncio.timeout(WEB_READ_TIMEOUT):
            statistics = await read_statistics()
    except Exception:
        _LOGGER.debug("IDM web statistics pages read failed", exc_info=True)
        return supplement
    extra = {
        name: _normalize_sensor_value(value) for name, value in (getattr(statistics, "values", None) or {}).items()
    }
    return _with_sensor_values(supplement, extra)


async def _read_optional_heatingcircuits(
    client: _IdmWebClient,
    supplement: IdmWebSupplement,
) -> IdmWebSupplement:
    """Augment a Navigator 10 snapshot with the heating-circuit states.

    One ``system.heatingcircuit/detail`` frame per circuit carries the
    operating mode (with the device's own chooselist), the normal and eco
    room setpoints with their declared ranges, the room temperature and the
    pump state — the state and bounds of the web-only heating controls. The
    first answer also lists every configured circuit, so the reader walks
    the plant's own circuit list. An explicit absence tries the next circuit.
    """
    if supplement.web_variant != "nav10":
        return supplement
    read_heatingcircuit = getattr(client, "read_heatingcircuit", None)
    if not callable(read_heatingcircuit):
        return supplement
    from idm_heatpump import IdmWebHeatingCircuitUnavailableError

    circuits: list[Any] = []
    unavailable: list[str] = []
    try:
        async with asyncio.timeout(WEB_READ_TIMEOUT):
            for candidate in ("A", *(name.upper() for name in HEATING_CIRCUITS_OPTIONAL)):
                try:
                    first = await read_heatingcircuit(candidate)
                except IdmWebHeatingCircuitUnavailableError as error:
                    unavailable.append(error.hc_id)
                    continue
                circuits.append(first)
                break
            else:
                return replace(supplement, unavailable_heating_circuits=tuple(unavailable))
            wanted = [
                ref.hc_id
                for ref in first.available_circuits
                if ref.hc_id != first.hc_id and ref.hc_id not in unavailable
            ]
            for hc_id in wanted:
                try:
                    circuits.append(await read_heatingcircuit(hc_id))
                except IdmWebHeatingCircuitUnavailableError as error:
                    unavailable.append(error.hc_id)
    except Exception:
        _LOGGER.debug("IDM web heating-circuit read failed", exc_info=True)
        return supplement
    return replace(supplement, heating_circuits=tuple(circuits), unavailable_heating_circuits=tuple(unavailable))


async def _read_optional_system_frames(
    client: _IdmWebClient,
    supplement: IdmWebSupplement,
) -> IdmWebSupplement:
    """Augment a Navigator 10 snapshot with the system-level read frames.

    Four controllers the shipped frontend uses for its performance page,
    weather tile, iON status and energy-flow widget: performance (live power
    figures), weather (the controller's own forecast), ion (cloud
    optimization status) and energyflow (grid/PV power). Each read is
    individually optional and failure-tolerant — a firmware without one
    controller keeps the rest of the snapshot intact.
    """
    if supplement.web_variant != "nav10":
        return supplement
    for attr, reader_name in (
        ("performance", "read_performance"),
        ("weather", "read_weather"),
        ("ion", "read_ion"),
        ("energyflow", "read_energyflow"),
    ):
        reader = getattr(client, reader_name, None)
        if not callable(reader) or getattr(supplement, attr, None) is not None:
            continue
        try:
            async with asyncio.timeout(WEB_READ_TIMEOUT):
                frame = await reader()
        except Exception:
            _LOGGER.debug("IDM web %s read failed", reader_name, exc_info=True)
            continue
        supplement = replace(supplement, **{attr: frame})
    return supplement


_SETTING_NAMES = {
    "FW027": "nav10_dhw_charge_on_temp",
    "FW028": "nav10_dhw_charge_off_temp",
    "HKC01": "nav10_hc_c_mode",
    "HKC04": "nav10_hc_c_room_setpoint_heat_normal",
    "HKC05": "nav10_hc_c_room_setpoint_heat_eco",
}


async def _read_observed_settings(client: _IdmWebClient, supplement: IdmWebSupplement) -> IdmWebSupplement:
    """Only import readings explicitly validated by the API at the current access level."""
    reader = getattr(client, "read_observed_settings", None)
    if supplement.web_variant != "nav10" or not callable(reader):
        return supplement
    try:
        async with asyncio.timeout(WEB_READ_TIMEOUT):
            values = await reader()
    except Exception:
        _LOGGER.debug("Optional Navigator settings unavailable", exc_info=True)
        return supplement
    if not isinstance(values, dict):
        return supplement
    extra = {
        name: IdmWebSensorValue(str(values[key]), values[key], None if key == "HKC01" else "°C")
        for key, name in _SETTING_NAMES.items()
        if key in values
    }
    codes = {
        k: values[k] for k in ("CF110", "CF003", "CF030", "SSYSSMZ") if k in values and type(values[k]) in (float, int)
    }
    return _with_sensor_values(supplement, extra, observed_settings=codes)


async def _augment_web_supplement(
    client: _IdmWebClient,
    supplement: IdmWebSupplement,
) -> IdmWebSupplement:
    """Run every optional Navigator 10 enrichment in one place.

    Each reader is individually optional and failure-tolerant, so a firmware
    without one controller keeps the rest of the snapshot intact.
    """
    supplement = await _read_optional_notifications(client, supplement)
    supplement = await _read_optional_demand_reason(client, supplement)
    supplement = await _read_optional_statistics(client, supplement)
    supplement = await _read_optional_nav20_statistics(client, supplement)
    supplement = await _read_optional_freshwater(client, supplement)
    supplement = await _read_optional_status(client, supplement)
    supplement = await _read_optional_home_overview(client, supplement)
    supplement = await _read_optional_dhw_setpoint(client, supplement)
    supplement = await _read_optional_hotwater_station(client, supplement)
    supplement = await _read_optional_heatingcircuits(client, supplement)
    supplement = await _read_optional_system_frames(client, supplement)
    supplement = await _read_optional_system_overview(client, supplement)
    supplement = await _read_observed_settings(client, supplement)
    return _valid_web_counters(supplement)


async def _read_optional_system_overview(
    client: _IdmWebClient,
    supplement: IdmWebSupplement,
) -> IdmWebSupplement:
    """Augment a Navigator 10 snapshot with the complete-plant frame.

    ``system/overview`` lists every configured heating circuit with its
    regulation type, so differential-temperature circuits are detected on a
    plain PIN session. Since idm-heatpump-api 2.18.0 it also carries the
    structured ``diffTempControl`` block: the B84 buffer sensor, the
    reference side of the regulated delta and the pump state (issue #750).
    Those values join ``sensor_values`` so the hydraulic-visualization
    entities need no extra request. Strictly optional: a firmware that does
    not answer leaves the supplement untouched.
    """
    if supplement.web_variant != "nav10":
        return supplement
    read_overview = getattr(client, "read_system_overview", None)
    if not callable(read_overview):
        return supplement
    try:
        async with asyncio.timeout(WEB_READ_TIMEOUT):
            overview = await read_overview()
    except Exception:
        _LOGGER.debug("IDM web system/overview read failed", exc_info=True)
        return supplement
    extra: dict[str, IdmWebSensorValue] = {}
    buffer_temperature = getattr(overview, "diff_temp_buffer_temperature", None)
    if isinstance(buffer_temperature, (int, float)) and not isinstance(buffer_temperature, bool):
        extra["diff_temp_buffer_temp"] = IdmWebSensorValue(
            value=str(buffer_temperature),
            native_value=float(buffer_temperature),
            unit="°C",
        )
    reference_temperature = getattr(overview, "diff_temp_reference_temperature", None)
    if isinstance(reference_temperature, (int, float)) and not isinstance(reference_temperature, bool):
        extra["diff_temp_reference_temp"] = IdmWebSensorValue(
            value=str(reference_temperature),
            native_value=float(reference_temperature),
            unit="°C",
        )
    pump_active = getattr(overview, "diff_temp_pump_active", None)
    if isinstance(pump_active, bool):
        extra["diff_temp_pump_active"] = IdmWebSensorValue(
            value="on" if pump_active else "off",
            native_value=1.0 if pump_active else 0.0,
        )
    return _with_sensor_values(supplement, extra, system_overview=overview)


def _is_authentication_error(err: Exception) -> bool:
    """Return whether an API exception indicates an invalid local web PIN."""
    auth_error_type: type[Exception] | None
    try:
        from idm_heatpump import IdmWebAuthenticationError
    except ImportError:
        auth_error_type = None
    else:
        auth_error_type = IdmWebAuthenticationError

    if auth_error_type is not None and isinstance(err, auth_error_type):
        return True
    return err.__class__.__name__ == "IdmWebAuthenticationError"


#: Web value name -> Modbus register name, for values the register map and
#: the web interface both deliver under different names (verified against the
#: Navigator 10 register map). The web-only mode bridges these into the
#: coordinator snapshot so register-keyed consumers (calculated sensors, the
#: KNX bridge) keep working without a Modbus connection.
WEB_TO_REGISTER_ALIASES: dict[str, str] = {
    "nav10_dhw_charge_on_temp": "dhw_charge_on_temp",
    "nav10_dhw_charge_off_temp": "dhw_charge_off_temp",
    "nav10_hc_c_room_setpoint_heat_normal": "hc_c_room_setpoint_heat_normal",
    "nav10_hc_c_room_setpoint_heat_eco": "hc_c_room_setpoint_heat_eco",
    **{f"flow_setpoint_HK_{letter}": f"hc_{letter.lower()}_setpoint_flow_temp" for letter in "ABCDEFG"},
    "nav20_dhw_charge_on_temp": "dhw_charge_on_temp",
    "nav20_dhw_charge_off_temp": "dhw_charge_off_temp",
    "nav20_heat_source_inlet_temp": "heat_source_inlet_temp",
    "nav20_heat_source_outlet_temp": "heat_source_outlet_temp",
    "nav20_solar_collector_temp": "solar_collector_temp",
    "nav20_solar_return_temp": "solar_return_temp",
    "nav20_solar_charging_temp": "solar_charging_temp",
    "nav20_solar_mode": "solar_mode",
    "nav20_dhw_setpoint": "dhw_setpoint",
    "nav20_hc_a_heat_normal_setpoint": "hc_a_room_setpoint_heat_normal",
    "nav20_hc_a_heat_eco_setpoint": "hc_a_room_setpoint_heat_eco",
    "flowmeter": "heat_sink_flow_rate",
    # Plain B33/B34 only. B33/B113 and B34/B114 are separate physical
    # sensors (#598, #887), not interchangeable Modbus fallbacks. The
    # coordinator has an explicit, source-labelled web-only proxy for them.
    "flow_temperature": "hp_flow_temp",
    "return_temperature": "hp_return_temp",
    "outside_air_temperature": "outdoor_temp",
    "water_temp_top": "dhw_temp_top",
    "water_temp_bottom": "dhw_temp_bottom",
    "compressor_1": "compressor_status_1",
}


def web_to_register_value(name: str) -> str | None:
    """Return the register name a web value can bridge to, if any."""
    direct = WEB_TO_REGISTER_ALIASES.get(name)
    if direct is not None:
        return direct
    if name.startswith("flow_temp_HK_") and len(name) == len("flow_temp_HK_X"):
        return f"hc_{name[-1].lower()}_flow_temp"
    if name.startswith("room_temperature_HK_") and len(name) == len("room_temperature_HK_X"):
        return f"hc_{name[-1].lower()}_room_temp"
    return None


def web_pin_configured(pin: str | None) -> bool:
    """Return whether optional local web access can be attempted."""
    if not pin:
        return False
    clean_pin = pin.strip()
    # Navigator controllers use an empty local-network code or 0 to disable
    # their local web interface. Treat both as "not configured" so setup does
    # not report a misleading rejected-PIN error for a disabled endpoint.
    if not clean_pin or clean_pin == "0":
        return False
    try:
        from idm_heatpump import web_pin_configured as api_web_pin_configured
    except ImportError:
        return True
    return bool(api_web_pin_configured(clean_pin))


def _is_ip_literal(host: str) -> bool:
    """Return whether *host* is an IPv4 or IPv6 address literal."""
    candidate = host.strip()
    if not candidate:
        return False
    if candidate.startswith("[") and "]" in candidate:
        candidate = candidate[1 : candidate.index("]")]
    elif ":" in candidate and candidate.count(":") == 1:
        candidate = candidate.rsplit(":", 1)[0]
    try:
        ipaddress.ip_address(candidate)
    except ValueError:
        return False
    return True


def _session_factory_supports_session(factory: Callable[..., Any]) -> bool:
    """Return whether an API web-client factory accepts a session argument."""
    try:
        signature = inspect.signature(factory)
    except (TypeError, ValueError):
        return False
    return any(
        parameter.kind is inspect.Parameter.VAR_KEYWORD or name == "session"
        for name, parameter in signature.parameters.items()
    )


def _create_ip_cookie_session(host: str) -> _ClosableSession | None:
    """Create an aiohttp session that accepts Navigator cookies from IP hosts.

    Only used where no Home Assistant instance is available (direct library
    use and unit tests). Everything running inside Home Assistant goes through
    :func:`_web_session`, which uses Home Assistant's own session helpers.
    """
    if not _is_ip_literal(host):
        return None
    try:
        import aiohttp
    except ImportError:
        return None
    return aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True))


def _unsafe_cookie_jar() -> Any | None:
    """Return a cookie jar that keeps cookies a bare IP address sets."""
    try:
        import aiohttp
    except ImportError:  # pragma: no cover - aiohttp ships with Home Assistant
        return None
    return aiohttp.CookieJar(unsafe=True)


def _detach_home_assistant_session(session: Any) -> _SessionRelease:
    """Return the release for a session Home Assistant created for us.

    Never ``close()``. Home Assistant wraps ``close()`` on every session its
    helpers hand out and logs the custom integration that calls it, because the
    connector underneath belongs to Home Assistant and is shared with everyone
    else. ``detach()`` is what Home Assistant's own shutdown handler calls, so
    it is what releases ours.
    """

    async def _release() -> None:
        session.detach()

    return _release


def _web_session(hass: HomeAssistant | None, host: str) -> tuple[Any, _SessionRelease | None]:
    """Return the aiohttp session for a web client and how to release it.

    Home Assistant owns the session (quality scale rule ``inject-websession``):
    a hostname uses the shared client session, which is never ours to release,
    while an IP address needs its own session because the Navigator sets cookies
    for a bare IP, which the shared (safe) cookie jar drops.

    That per-IP session is still created through Home Assistant, but with
    ``auto_cleanup=False``. The coordinator rebuilds the web client after every
    failed poll, and Home Assistant's automatic cleanup would pin each rebuilt
    session in an ``EVENT_HOMEASSISTANT_CLOSE`` listener until it stops, because
    a poll runs outside the config-entry setup context that would otherwise
    scope the cleanup to an unload. Releasing each session with its own client
    is both prompt and complete: the pool closes its client on invalidation and
    on ``async_shutdown``.
    """
    if hass is None:
        session = _create_ip_cookie_session(host)
        return session, (session.close if session is not None else None)
    cookie_jar = _unsafe_cookie_jar() if _is_ip_literal(host) else None
    if cookie_jar is None:
        return async_get_clientsession(hass), None
    session = async_create_clientsession(hass, cookie_jar=cookie_jar, auto_cleanup=False)
    return session, _detach_home_assistant_session(session)


class _SessionReleasingWebClient:
    """Release an integration-owned aiohttp session with its web client."""

    def __init__(self, client: _IdmWebClient, release: _SessionRelease | None) -> None:
        self._client = client
        self._release = release

    def __getattr__(self, name: str) -> Any:
        return getattr(self._client, name)

    async def read_data(self, *, include_raw: bool = False) -> Any:
        if include_raw:
            read: Callable[..., Coroutine[Any, Any, Any]] = self._client.read_data
            return await read(include_raw=True)
        return await self._client.read_data()

    async def close(self) -> None:
        try:
            await self._client.close()
        finally:
            release = self._release
            self._release = None
            if release is not None:
                await release()


#: Pending background session releases. Holding a reference keeps the task
#: alive until it finished; an unreferenced task can be garbage-collected
#: mid-flight and its exception is never retrieved, which Home Assistant
#: reports as a floating-task risk.
_pending_session_releases: set[asyncio.Task[None]] = set()


async def _release_and_warn(release: _SessionRelease) -> None:
    try:
        await release()
    except Exception:
        _LOGGER.warning("Could not release the IDM web client session", exc_info=True)


def _release_session_later(release: _SessionRelease) -> None:
    """Schedule a session release from synchronous client-factory error paths."""
    task = asyncio.create_task(_release_and_warn(release))
    _pending_session_releases.add(task)
    task.add_done_callback(_pending_session_releases.discard)


def _create_web_client_with_optional_ip_session(
    factory: Callable[..., _IdmWebClient | None],
    host: str,
    pin: str,
    hass: HomeAssistant | None = None,
) -> _IdmWebClient | None:
    """Create a web client with the Home Assistant session the API supports."""
    session, release = _web_session(hass, host) if _session_factory_supports_session(factory) else (None, None)
    try:
        client = factory(host, pin, session=session) if session is not None else factory(host, pin)
    except Exception:
        if release is not None:
            # Client construction failed before ownership was transferred.
            _release_session_later(release)
        raise
    if client is None:
        if release is not None:
            _release_session_later(release)
        return None
    if release is None:
        return client
    return _SessionReleasingWebClient(client, release)


def _register_dual_label_sensors() -> None:
    """Ensure dual-label sensors (e.g. B33/B113 on ALM with intermediate loop) are recognized.

    Plants with a separation heat exchanger report the intermediate-circuit
    flow and return under the dual labels B33/B113 and B34/B114 instead of the
    plain B33/B34. These are distinct physical sensors next to the heat pump's
    own Modbus flow/return registers, so they map to their own value keys:
    mapping them onto ``flow_temperature`` (as idm-heatpump-api 2.14.5b2 and
    this integration before 0.23.2-b4 did) makes ``sensor.py`` suppress them
    as Modbus duplicates whenever a Modbus connection is active (issue #598
    comment 6413172594). The assignment deliberately overrides the library's
    own mapping for these two labels; ``setdefault`` would keep it.
    """
    try:
        from idm_heatpump.web import SENSOR_NAME_MAP

        SENSOR_NAME_MAP["B33/B113"] = "intermediate_flow_temperature"
        SENSOR_NAME_MAP["B34/B114"] = "intermediate_return_temperature"
    except ImportError:
        pass


_register_dual_label_sensors()


def _create_nav10_client(host: str, pin: str, hass: HomeAssistant | None = None) -> _IdmWebClient | None:
    try:
        from idm_heatpump import create_optional_navigator10_web_client
    except ImportError:
        return None
    _register_dual_label_sensors()
    return _create_web_client_with_optional_ip_session(create_optional_navigator10_web_client, host, pin, hass)


def _create_nav20_client(host: str, pin: str, hass: HomeAssistant | None = None) -> _IdmWebClient | None:
    try:
        from idm_heatpump import create_optional_navigator20_web_client
    except ImportError:
        return None
    _register_dual_label_sensors()
    return _create_web_client_with_optional_ip_session(create_optional_navigator20_web_client, host, pin, hass)


# Type alias for a web client factory function.
_WebClientFactory = Callable[..., "_IdmWebClient | None"]

_NAV10_VARIANTS = {"nav10", "navigator_10", "navigator_pro"}
_NAV20_VARIANTS = {"nav20", "navigator_20"}


def _is_wrong_variant_error(err: Exception) -> bool:
    """Return whether an API exception likely means we picked the wrong variant.

    Navigator 10 speaks WebSocket on port 61220; Navigator 2.0 speaks plain
    HTTP with a CSRF token. Connecting the wrong client to a controller
    typically yields response-format errors (e.g. missing CSRF token, unknown
    authorization frame) or transport errors (wrong port, connection refused,
    timeout). Authentication errors are handled separately.
    """
    wrong_variant_types: tuple[type[Exception], ...]
    try:
        from idm_heatpump import IdmWebResponseError
    except ImportError:
        wrong_variant_types = ()
    else:
        wrong_variant_types = (IdmWebResponseError,)

    if wrong_variant_types and isinstance(err, wrong_variant_types):
        return True
    if isinstance(err, (OSError, TimeoutError)):
        return True
    return err.__class__.__name__ in {
        "IdmWebResponseError",
        "ClientError",
        "ClientConnectorError",
        "ServerDisconnectedError",
        "asyncio.exceptions.TimeoutError",
    }


def _nav10_authenticated(client: _IdmWebClient) -> bool:
    """Use API diagnostics to recognize a completed WebSocket authorization.

    The API records its first success when authorized:true arrives, before
    reading settings. This remains available after a failed read/reconnect.
    """
    diagnostics = getattr(client, "diagnostics", None)
    if not callable(diagnostics):
        return False
    snapshot = diagnostics()
    return (
        getattr(snapshot, "navigator_type", None) == "nav10"
        and getattr(snapshot, "last_success_monotonic", None) is not None
    )


def _preferred_web_variant(model_hint: str | None) -> str | None:
    """Return 'nav10' or 'nav20' when the hint identifies a definite Navigator family.

    Navigator 10 uses a local WebSocket login (port 61220, auth_code query
    parameter). Navigator 2.0 uses an HTTP POST login with a CSRF token.
    Trying the wrong variant wastes up to the full connect timeout on every
    poll, so we use the Modbus-detected model to pick the right one first.
    """
    if not isinstance(model_hint, str) or not model_hint.strip():
        return None
    normalized = model_hint.casefold()
    if normalized == MODEL.casefold():
        return None
    has_nav20 = "navigator 2" in normalized
    has_nav10 = "navigator 10" in normalized
    if has_nav20 and has_nav10:
        return None
    if has_nav10:
        return "nav10"
    if has_nav20:
        return "nav20"
    if "navigator pro" in normalized:
        return "nav10"
    return None


def _ordered_web_factories(
    model_hint: str | None,
    preferred_variant: str | None = None,
    *,
    allow_variant_fallback: bool = True,
) -> tuple[tuple[str, _WebClientFactory], ...]:
    """Return web client factories ordered so the most likely variant is first.

    Priority:
      1. ``preferred_variant`` — cached from a previous successful read.
      2. ``model_hint`` — Modbus-detected model name.
      3. Default: Navigator 10 WebSocket first (current generation).

    Each entry is a (variant_name, factory) tuple so callers can log which
    Navigator web client is being attempted.
    """
    nav10: tuple[str, _WebClientFactory] = ("nav10", _create_nav10_client)
    nav20: tuple[str, _WebClientFactory] = ("nav20", _create_nav20_client)

    variant = preferred_variant or _preferred_web_variant(model_hint)
    ordered = (nav20, nav10) if variant in _NAV20_VARIANTS else (nav10, nav20)
    if allow_variant_fallback:
        return ordered
    return ordered[:1]


async def _read_data_bounded(client: _IdmWebClient, timeout: float, *, legacy: bool = False) -> Any:
    """Read one snapshot under a hard time limit.

    The web client brings its own connect timeout, but nothing bounded the read
    itself, so a Navigator that accepted the connection and then went quiet
    could stall the poll loop — or, at setup, entity creation — indefinitely.
    A timeout is reported as a transport failure, which is what it is.
    """
    async with asyncio.timeout(timeout):
        read: Callable[..., Coroutine[Any, Any, Any]] = client.read_data
        if legacy and "include_raw" in inspect.signature(read).parameters:
            return await read(include_raw=True)
        return await client.read_data()


async def async_read_web_supplement(
    host: str,
    pin: str | None,
    model_hint: str | None = None,
    preferred_variant: str | None = None,
    client_pool: IdmWebClientPool | None = None,
    *,
    allow_variant_fallback: bool = True,
    hass: HomeAssistant | None = None,
    read_timeout: float = WEB_READ_TIMEOUT,
) -> IdmWebSupplement | None:
    """Read one optional local web supplement snapshot.

    Navigator 10 and Navigator 2.0 use fundamentally different login
    mechanisms (WebSocket auth_code vs. HTTP CSRF token). The
    ``model_hint`` (Modbus-detected model) and ``preferred_variant``
    (cached from a previous successful read) determine which client is
    tried first to avoid wasting the connect timeout on the wrong
    variant every poll cycle. Callers should treat every exception as
    non-fatal to Modbus operation.

    During setup, ``allow_variant_fallback`` keeps automatic detection enabled:
    if the first client fails, the other Navigator protocol is attempted. Once
    a variant has succeeded, runtime callers disable that fallback and reconnect
    only the known protocol on later transport, session or authentication
    failures.

    When *client_pool* is supplied, a previously successful web client is
    reused across polls instead of reconnecting (TCP+auth) every cycle.
    On any failure the cached client is closed and dropped so the next poll
    rebuilds it from scratch.
    """
    if not web_pin_configured(pin):
        return None

    clean_pin = pin.strip() if pin is not None else ""
    legacy = model_hint in {"Navigator 1.0", "Navigator 1.7"}
    last_error: Exception | None = None
    last_auth_error: Exception | None = None

    # Fast path: reuse the cached client from a previous successful poll.
    if client_pool is not None:
        cached = client_pool.get()
        if cached is not None:
            cached_client, cached_variant = cached
            # A previous successful snapshot already established the protocol.
            preferred_variant = cached_variant
            allow_variant_fallback = False
            try:
                supplement = _normalize_web_data(
                    await _read_data_bounded(cached_client, read_timeout, legacy=legacy and cached_variant == "nav20"),
                    cached_variant,
                )
                return await _augment_web_supplement(cached_client, supplement)
            except Exception as err:
                _LOGGER.debug(
                    "IDM web %s cached client failed at %s; rebuilding the same variant",
                    cached_variant,
                    host,
                    exc_info=True,
                )
                await client_pool.invalidate()
                if _is_authentication_error(err):
                    last_auth_error = err
                else:
                    last_error = err

    tried_variants: list[str] = []
    factories = _ordered_web_factories(
        model_hint,
        preferred_variant,
        allow_variant_fallback=allow_variant_fallback,
    )
    for variant_name, factory in factories:
        tried_variants.append(variant_name)
        client = factory(host, clean_pin, hass)
        if client is None:
            continue
        try:
            supplement = _normalize_web_data(
                await _read_data_bounded(client, read_timeout, legacy=legacy and variant_name == "nav20"), variant_name
            )
            _LOGGER.debug(
                "IDM web supplement succeeded with %s variant at %s",
                variant_name,
                host,
            )
            result = await _augment_web_supplement(client, supplement)
            # Cache the successful client for reuse on subsequent polls.
            if client_pool is not None:
                client_pool.set(client, variant_name)
            else:
                # No pool: keep the historical close-after-read behaviour.
                await _safe_close(client)
            return result
        except Exception as err:
            if variant_name == "nav10" and _nav10_authenticated(client):
                # Authentication identified the controller, even if an optional
                # setting or a later transport operation failed. A NAV2 probe
                # would only obscure the actual error (issue #325).
                await _safe_close(client)
                if _is_authentication_error(err):
                    raise IdmWebAuthenticationFailed("IDM Navigator web PIN was rejected") from err
                raise
            if _is_authentication_error(err):
                last_auth_error = err
                _LOGGER.debug(
                    "IDM web %s variant rejected PIN at %s",
                    variant_name,
                    host,
                )
                await _safe_close(client)
                continue
            if _is_wrong_variant_error(err):
                _LOGGER.debug(
                    "IDM web %s variant appears to be the wrong variant at %s: %s",
                    variant_name,
                    host,
                    err,
                )
            else:
                _LOGGER.debug(
                    "IDM web %s variant failed at %s",
                    variant_name,
                    host,
                    exc_info=True,
                )
            last_error = err
            await _safe_close(client)

    # If any attempted variant explicitly rejected the PIN, report it. During
    # initial detection the other protocol has already been tried; for a locked
    # runtime variant the same protocol has already been rebuilt once.
    if last_auth_error is not None:
        raise IdmWebAuthenticationFailed("IDM Navigator web PIN was rejected") from last_auth_error
    if last_error is not None:
        raise last_error
    _LOGGER.debug(
        "IDM web supplement unavailable at %s (tried %s); idm-heatpump-api has no web API",
        host,
        ", ".join(tried_variants),
    )
    return None


async def _safe_close(client: _IdmWebClient) -> None:
    """Close a web client, logging but never raising close failures."""
    try:
        await client.close()
    except Exception:
        _LOGGER.debug("Error closing IDM web supplement client", exc_info=True)


class IdmWebClientPool:
    """Holds a web client across polls so TCP+auth overhead is paid once.

    The optional web supplement polls every 30s. Rebuilding the client each
    time repeats the TCP handshake, WebSocket/HTTP upgrade and PIN login.
    This pool keeps the most recently successful client and variant so the
    coordinator can reuse it. On any failure the caller calls invalidate()
    and the next poll rebuilds from scratch.
    """

    __slots__ = ("_client", "_variant")

    def __init__(self) -> None:
        self._client: _IdmWebClient | None = None
        self._variant: str | None = None

    def get(self) -> tuple[_IdmWebClient, str] | None:
        """Return the cached (client, variant) or None when empty."""
        if self._client is None:
            return None
        return self._client, self._variant  # type: ignore[return-value]

    def set(self, client: _IdmWebClient, variant: str) -> None:
        """Store a successful client for reuse, closing any displaced client."""
        previous = self._client
        self._client = client
        self._variant = variant
        if previous is not None and previous is not client:
            task = asyncio.create_task(_safe_close(previous))
            _pending_session_releases.add(task)
            task.add_done_callback(_pending_session_releases.discard)

    async def invalidate(self) -> None:
        """Drop the cached client, closing it best-effort."""
        client = self._client
        self._client = None
        self._variant = None
        if client is not None:
            await _safe_close(client)

    async def close(self) -> None:
        """Close the pool, releasing any held client."""
        await self.invalidate()


def _firmware_indicates_nav10(software_version: str | None) -> bool:
    """Return True when the firmware string definitively indicates Navigator 10.

    Navigator 10 firmwares carry a ``NAV10_`` or ``T_NAV10_`` prefix (e.g.
    ``NAV10_20.24-880-g265e09c4a``). This signal is available from the local
    web supplement and is more reliable than a single Modbus probe that may be
    rejected by certain firmware builds.
    """
    if not isinstance(software_version, str):
        return False
    return re.match(r"^(?:T_)?NAV10(?:_|$)", software_version.strip(), re.IGNORECASE) is not None


def merge_model_info(
    modbus_model_name: str,
    modbus_firmware_version: str | None,
    web_supplement: IdmWebSupplement | None,
) -> tuple[str, str | None]:
    """Merge Modbus detection with optional web model/software data."""
    if web_supplement is None:
        return modbus_model_name, modbus_firmware_version

    model_name = web_supplement.model_name or modbus_model_name
    if model_name == MODEL:
        model_name = modbus_model_name
    firmware_version = web_supplement.software_version or modbus_firmware_version
    return model_name, firmware_version
