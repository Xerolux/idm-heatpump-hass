"""Scoped local API for one external IDM bridge."""

from __future__ import annotations

import asyncio
import json
import logging
import math
import re
import secrets
import ssl
import time
from datetime import UTC, datetime
from hashlib import sha256
from hmac import compare_digest
from ipaddress import ip_address
from pathlib import Path
from typing import Any

from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.http import KEY_HASS
from homeassistant.helpers.storage import Store

from .const import CONF_DYNAMIC_PRICE_ENTITY, DOMAIN

TLS_ENTRY = web.AppKey("idm_tls_entry", str)


def tls_context(path: Path) -> ssl.SSLContext:
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(path / "server.pem", path / "server.key")
    context.load_verify_locations(cafile=str(path / "client-ca.pem"))
    context.verify_mode = ssl.CERT_REQUIRED
    return context


CONF_BRIDGE_KEY_HASH = "bridge_key_hash"
BRIDGE_KEY_HEADER = "X-IDM-Bridge-Key"


def bridge_key_hash(key: str) -> str:
    return sha256(key.encode()).hexdigest()


def bridge_target(entry: ConfigEntry) -> str:
    """Bind control to the Modbus endpoint approved by the administrator."""
    return bridge_key_hash(repr(tuple(entry.data.get(k) for k in ("host", "port", "slave_id"))))


class _IdmBridgeView(HomeAssistantView):
    """Authenticate an installation-scoped key before exposing data."""

    requires_auth = False
    key_option = CONF_BRIDGE_KEY_HASH
    key_header = BRIDGE_KEY_HEADER

    def _authorized_entry(self, request: web.Request, entry_id: str) -> ConfigEntry:
        hass = request.app[KEY_HASS]
        entry = hass.config_entries.async_get_entry(entry_id)
        if entry is None or entry.domain != DOMAIN:
            raise web.HTTPNotFound()
        bound = request.app.get(TLS_ENTRY)
        if (bound and bound != entry_id) or (entry.options.get("bridge_tls_port") and not bound):
            raise web.HTTPForbidden()
        digest = entry.options.get(self.key_option)
        if not digest:
            raise web.HTTPNotFound()
        manager = getattr(getattr(entry, "runtime_data", None), "bridge_limit", None)
        guard = manager if isinstance(manager, BridgeLimit) else None
        if self.key_option == "bridge_control_hash":
            transport = request.transport
            if (
                not request.secure
                or transport is None
                or not transport.get_extra_info("ssl_object")
                or request.query_string
                or request.can_read_body
                or any(
                    k.lower().startswith(("forwarded", "x-forwarded-", "x-real-ip", "origin")) for k in request.headers
                )
            ):
                raise web.HTTPForbidden()
            peer = transport.get_extra_info("peername")
            if not peer or peer[0] != entry.options.get("bridge_control_ip"):
                if guard:
                    guard.issue("bridge_access")
                raise web.HTTPForbidden()
        elif not request.secure:
            try:
                transport = getattr(request, "transport", None)
                remote = transport.get_extra_info("peername") if transport else None
                loopback = bool(
                    remote and ip_address(remote[0]).is_loopback and ip_address(request.remote or "").is_loopback
                )
            except ValueError:
                loopback = False
            if not loopback:
                raise web.HTTPForbidden()
        if guard and guard.blocked.get(self.key_option, 0) > time.monotonic():
            raise web.HTTPTooManyRequests()
        key = request.headers.get(self.key_header, "")
        if hasattr(request.headers, "getall") and len(request.headers.getall(self.key_header, [])) != 1:
            raise web.HTTPUnauthorized()
        if (
            not isinstance(digest, str)
            or not digest.isascii()
            or len(key) != 43
            or not key.isascii()
            or not compare_digest(digest, bridge_key_hash(key))
        ):
            if guard:
                guard.failed(self.key_option)
            raise web.HTTPUnauthorized()
        if entry.state is not ConfigEntryState.LOADED:
            raise web.HTTPServiceUnavailable()
        return entry


class IdmBridgeRotateView(_IdmBridgeView):
    """Replace one scoped digest. Never create a grant or return key material."""

    url = "/api/idm_heatpump/bridge/v1/{entry_id}/rotate"
    name = "api:idm_heatpump:bridge:rotate"

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        headers = request.headers
        control = "X-IDM-Control-Key" in headers
        peer = request.transport.get_extra_info("peername") if request.transport else None
        mutual = request.app.get(TLS_ENTRY) == entry_id
        if (
            request.query_string
            or request.can_read_body
            or any(k.lower().startswith(("forwarded", "x-forwarded-", "x-real-ip", "origin")) for k in headers)
            or (not mutual and (control or not peer or peer[0] != "127.0.0.1" or request.remote != "127.0.0.1"))
            or control == (BRIDGE_KEY_HEADER in headers)
        ):
            raise web.HTTPForbidden()
        auth = IdmBridgeLimitView() if control else self
        entry = auth._authorized_entry(request, entry_id)
        if entry.options.get("bridge_rotation") is not True:
            raise web.HTTPForbidden()
        manager = entry.runtime_data.bridge_limit
        if (
            not manager
            or manager.closed
            or manager.expected is not None
            or manager.releasing
            or manager.coordinator.power_limit_lock.locked()
        ):
            raise web.HTTPConflict()
        if control:
            manager.check_grant()
        new = headers.get("X-IDM-Next-Digest", "")
        if (
            len(headers.getall("X-IDM-Next-Digest", [])) != 1
            or not re.fullmatch("[0-9a-f]{64}", new)
            or new in (entry.options.get(CONF_BRIDGE_KEY_HASH), entry.options.get("bridge_control_hash"))
        ):
            raise web.HTTPBadRequest()
        # No await between the ownership check and replacing the digest.
        opts = dict(entry.options)
        opts[auth.key_option] = new
        manager.hass.config_entries.async_update_entry(entry, options=opts)
        if control:
            manager.nonce = ""
            manager.digest = new
        return web.json_response({"rotated": True}, headers={"Cache-Control": "no-store"})


FORECAST_SOURCES = {
    "weather": "weather",
    "export": "sensor",
    "pv": "sensor",
    "soc": "sensor",
    "thor": "sensor",
    "heater": "sensor",
    "dhw": "water_heater",
    "fault": "binary_sensor",
    "runtime": "sensor",
    "battery": "sensor",
}


def forecast_config(values: dict[str, Any]) -> dict[str, str]:
    if not values.get("enable") or values.get("forecast_consent") is not True:
        return {}
    return {
        k: values[k]
        for k, domain in FORECAST_SOURCES.items()
        if isinstance(values.get(k), str) and re.fullmatch(domain + r"\.[a-z0-9_]+", values[k])
    }


class IdmBridgeForecastView(_IdmBridgeView):
    """Provide only the selected readings and bounded hourly weather data."""

    url = "/api/idm_heatpump/bridge/v1/{entry_id}/forecast"
    name = "api:idm_heatpump:bridge:forecast"

    async def get(self, request: web.Request, entry_id: str) -> web.Response:
        entry = self._authorized_entry(request, entry_id)
        sources = entry.options.get("bridge_forecast", {})
        weather = sources.get("weather")
        if not weather:
            raise web.HTTPNotFound()
        hass = request.app[KEY_HASS]
        manager = entry.runtime_data.bridge_limit
        if not manager:
            raise web.HTTPServiceUnavailable()
        if manager.forecast_next > time.monotonic():
            raise web.HTTPTooManyRequests()
        manager.forecast_next = time.monotonic() + 60
        try:
            async with asyncio.timeout(10):
                answer: Any = await hass.services.async_call(
                    "weather",
                    "get_forecasts",
                    {"entity_id": weather, "type": "hourly"},
                    blocking=True,
                    return_response=True,
                )
            rows = answer[weather]["forecast"]
        except Exception:  # noqa: BLE001 - suppress provider details at the API boundary
            raise web.HTTPServiceUnavailable() from None
        if self._authorized_entry(request, entry_id).options.get("bridge_forecast") != sources:
            raise web.HTTPForbidden()
        now = datetime.now(UTC)
        provider = hass.states.get(weather)
        if not provider or provider.attributes.get("temperature_unit") != "°C" or not isinstance(rows, list):
            raise web.HTTPServiceUnavailable()
        hours = []
        for row in rows[:48]:
            try:
                at = datetime.fromisoformat(row["datetime"])
                temp = float(row["temperature"])
                clouds = float(row["cloud_coverage"])
                if at.tzinfo and 0 <= (at - now).total_seconds() <= 86400 and -80 <= temp <= 60 and 0 <= clouds <= 100:
                    hours.append({"time": at.isoformat(), "temp": temp, "cloud": clouds})
            except (TypeError, KeyError, ValueError, OverflowError):
                continue
        if len(hours) < 3:
            raise web.HTTPServiceUnavailable()
        readings: dict[str, Any] = {}
        for key, source in sources.items():
            state = hass.states.get(source)
            if key == "weather" or not state or not 0 <= (now - state.last_reported).total_seconds() <= 900:
                continue
            unit = state.attributes.get("unit_of_measurement")
            try:
                if key == "fault" and state.state in ("on", "off"):
                    readings[key] = state.state == "on"
                elif key == "dhw" and state.attributes.get("temperature_unit") == "°C":
                    actual = float(state.attributes["current_temperature"])
                    target = float(state.attributes["temperature"])
                    if 0 < actual < 100 and 0 < target < 100:
                        readings["dhw_gap"] = round(target - actual, 2)
                else:
                    value = float(state.state)
                    if (
                        key == "soc"
                        and unit == "%"
                        and 0 <= value <= 100
                        or key == "runtime"
                        and unit == "min"
                        and 0 <= value < 100000
                    ):
                        readings[key] = value
                    elif (
                        key in ("export", "pv", "thor", "heater", "battery")
                        and unit in ("W", "kW")
                        and 0 <= value <= 1000000
                    ):
                        readings[key] = round(value * (1000 if unit == "kW" else 1))
            except (TypeError, ValueError, KeyError, OverflowError):
                continue
        return web.json_response(
            {"hours": hours, "readings": readings, "lease": manager.expected, "pending": manager.releasing},
            headers={"Cache-Control": "no-store"},
        )


class IdmBridgePowerView(_IdmBridgeView):
    """Return the latest electrical power from the successful IDM poll."""

    url = "/api/idm_heatpump/bridge/v1/{entry_id}/power"
    name = "api:idm_heatpump:bridge:power"

    async def get(self, request: web.Request, entry_id: str) -> web.Response:
        entry = self._authorized_entry(request, entry_id)
        if entry.options.get("bridge_diagnostics") and (raw := request.headers.get("X-IDM-Status")):
            entry.runtime_data.bridge_limit.receive(raw)
        coordinator = entry.runtime_data.coordinator
        last_success = coordinator.poll_statistics.last_success
        if (
            not coordinator.last_update_success
            or last_success is None
            or not 0 <= (datetime.now(UTC) - last_success).total_seconds() <= 60
        ):
            raise web.HTTPServiceUnavailable()
        value = (coordinator.data or {}).get("power_consumption_hp")
        if (
            not isinstance(value, (int, float))
            or isinstance(value, bool)
            or not math.isfinite(value)
            or not 0 <= value < 2**53 / 1000
        ):
            raise web.HTTPServiceUnavailable()
        return web.json_response(
            {"electrical_power_w": round(value * 1000), "observed_at": last_success.isoformat()},
            headers={"Cache-Control": "no-store"},
        )


class IdmBridgePricesView(_IdmBridgeView):
    """Expose the configured dynamic tariff without exposing other HA states."""

    url = "/api/idm_heatpump/bridge/v1/{entry_id}/prices"
    name = "api:idm_heatpump:bridge:prices"

    async def get(self, request: web.Request, entry_id: str) -> web.Response:
        from .advisor_engine import parse_price_hourly

        entry = self._authorized_entry(request, entry_id)
        entity_id = entry.options.get(CONF_DYNAMIC_PRICE_ENTITY)
        state = request.app[KEY_HASS].states.get(entity_id) if entity_id else None
        if state is None:
            raise web.HTTPServiceUnavailable()
        unit = state.attributes.get("unit_of_measurement")
        scale = (
            {"EUR/kWh": 1.0, "€/kWh": 1.0, "ct/kWh": 0.01, "c/kWh": 0.01}.get(unit) if isinstance(unit, str) else None
        )
        if scale is None:
            raise web.HTTPServiceUnavailable()
        try:
            current = float(state.state) * scale
        except (TypeError, ValueError):
            raise web.HTTPServiceUnavailable() from None
        if not math.isfinite(current):
            raise web.HTTPServiceUnavailable()

        now = datetime.now(UTC)
        return web.json_response(
            {
                "currency": "EUR",
                "unit": "EUR/kWh",
                "current_price": current,
                "observed_at": state.last_updated.astimezone(UTC).isoformat(),
                "hourly_prices": [
                    {"start": start.astimezone(UTC).isoformat(), "price": price}
                    for start, price in parse_price_hourly(state, now)
                    if math.isfinite(price)
                ],
            },
            headers={"Cache-Control": "no-store"},
        )


_LOGGER = logging.getLogger(__name__)
LEASE_SECONDS = 300


class BridgeLimit:
    """One local ceiling, never adopt a pre-existing limit or overwrite a changed value."""

    def __init__(self, hass: Any, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.coordinator = entry.runtime_data.coordinator
        self.store = Store[dict[str, Any]](hass, 1, f"{DOMAIN}.bridge_limit.{entry.entry_id}")
        self.timer: asyncio.TimerHandle | None = None
        self.expected: int | None = None
        self.owner: str | None = None
        self.closed = False
        self.releasing = False
        self.nonce = ""
        self.until = 0.0
        self.digest = entry.options.get("bridge_control_hash")
        self.target = bridge_target(entry)
        self.sample: dict[str, Any] = {}
        self.command = "idle"
        self.forecast_next = 0.0
        self.failures: dict[str, list[float]] = {}
        self.blocked: dict[str, float] = {}
        self.runner: web.AppRunner | None = None

    def issue(self, kind: str) -> None:
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            f"{kind}_{self.entry.entry_id}",
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=kind,
        )

    def failed(self, key: str) -> None:
        now = time.monotonic()
        hits = [x for x in self.failures.get(key, []) if x > now - 60]
        self.failures[key] = [*hits, now]
        if len(hits) >= 4:
            self.blocked[key] = now + 60
            self.issue("bridge_access")

    def receive(self, raw: str) -> None:
        if len(raw) > 512:
            return
        try:
            row = json.loads(raw)
        except (ValueError, RecursionError):
            return
        if not isinstance(row, dict) or row.get("state") not in (
            "init",
            "limited",
            "failsafe",
            "unlimited/controlled",
            "unlimited/autonomous",
        ):
            return
        if row.get("comparison") not in (
            None,
            "within",
            "exceeded",
            "unavailable",
            "unrestricted",
            "above",
            "unknown",
            "stale",
            "within_cap",
            "above_cap",
            "awaiting_sample",
        ):
            return
        if (
            any(type(row.get(k)) is not int or not 0 <= row[k] <= 10**10 for k in ("at", "beat"))
            or not 0 <= time.time() - row["at"] <= 35
            or row["beat"] > row["at"]
        ):
            return
        if row.get("watts") is not None and (type(row["watts"]) is not int or not 0 <= row["watts"] <= 10**9):
            return
        self.sample = {k: row.get(k) for k in ("at", "beat", "watts", "state", "comparison")}

    async def listen(self, port: int) -> None:
        app = web.Application()
        app[KEY_HASS] = self.hass
        app[TLS_ENTRY] = self.entry.entry_id
        for view in (IdmBridgeLimitView(), IdmBridgePowerView(), IdmBridgePricesView(), IdmBridgeForecastView()):
            app.router.add_get(view.url, self.route, allow_head=False)
        app.router.add_post(IdmBridgeLimitView.url, self.route)
        app.router.add_post(IdmBridgeRotateView.url, self.route)
        runner = web.AppRunner(app, access_log=None, shutdown_timeout=5)
        try:
            path = Path(self.hass.config.path("bridge_tls", self.entry.entry_id))
            ctx = await self.hass.async_add_executor_job(tls_context, path)
            await runner.setup()
            await web.TCPSite(runner, "0.0.0.0", port, ssl_context=ctx).start()
            self.runner = runner
        except (ValueError, OSError):
            await runner.cleanup()
            self.closed = True
            self.issue("bridge_tls")

    async def route(self, request: web.Request) -> web.Response:
        entry_id = request.match_info["entry_id"]
        if request.path.endswith("/rotate"):
            return await IdmBridgeRotateView().post(request, entry_id)
        if request.method == "POST":
            return await IdmBridgeLimitView().post(request, entry_id)
        if request.path.endswith("/forecast"):
            return await IdmBridgeForecastView().get(request, entry_id)
        if request.path.endswith("/power"):
            return await IdmBridgePowerView().get(request, entry_id)
        if request.path.endswith("/prices"):
            return await IdmBridgePricesView().get(request, entry_id)
        return await IdmBridgeLimitView().get(request, entry_id)

    async def start(self) -> None:
        if port := self.entry.options.get("bridge_tls_port"):
            await self.listen(port)
        saved = await self.store.async_load()
        if saved:
            watts = saved.get("watts")
            if saved.get("target") != self.target or type(watts) is not int or not 1000 <= watts <= 20000:
                self.closed = True
                self.issue("bridge_release")
                _LOGGER.error("Bridge recovery record does not match installation. Check register 4108 manually")
                return
            self.expected = watts
            self.releasing = True
            await self.expire()

    def schedule(self, seconds: int) -> None:
        if self.timer:
            self.timer.cancel()
        self.timer = asyncio.get_running_loop().call_later(seconds, self._fire)

    def _fire(self) -> None:
        self.timer = None
        self.releasing = True
        self.hass.async_create_task(self.expire())

    async def expire(self) -> None:
        async with self.coordinator.power_limit_lock:
            if self.expected is None or self.timer is not None:
                return
            try:
                await self.apply(None)
            except Exception:  # noqa: BLE001 - retry recovery even after unexpected adapter failures
                self.issue("bridge_release")
                _LOGGER.error("Cannot verify release of bridge limit on 4108. Retrying in 15 seconds")
                self.schedule(15)

    async def stop(self) -> bool:
        self.closed = True
        if self.runner:
            await self.runner.cleanup()
            self.runner = None
        async with self.coordinator.power_limit_lock:
            if self.timer:
                self.timer.cancel()
                self.timer = None
            if self.expected is not None:
                try:
                    await self.apply(None)
                except Exception:  # noqa: BLE001 - preserve the recovery record and retry
                    self.issue("bridge_release")
                    self.schedule(15)
                    return False
            return True

    async def forget(self) -> None:
        await self.store.async_save({})
        ir.async_delete_issue(self.hass, DOMAIN, f"bridge_release_{self.entry.entry_id}")
        self.command = "release" if self.releasing else "external"
        self.expected = None
        self.owner = None
        self.releasing = False
        if self.timer:
            self.timer.cancel()
            self.timer = None

    def check_grant(self) -> None:
        """Check again after asynchronous reads or persistence and before any renewal."""
        if (
            self.closed
            or not self.digest
            or self.digest != self.entry.options.get("bridge_control_hash")
            or self.target != self.entry.options.get("bridge_control_target")
            or self.target != bridge_target(self.entry)
            or self.entry.state is not ConfigEntryState.LOADED
        ):
            raise web.HTTPForbidden()
        if self.releasing or (self.timer and self.timer.when() <= asyncio.get_running_loop().time()):
            raise web.HTTPConflict()

    async def apply(self, watts: int | None) -> None:
        """Caller holds the coordinator lock. Always read actual Modbus data."""
        c = self.coordinator
        reg = c.get_register("power_limit_hp")
        if not reg or reg.address != 4108 or not reg.writable or reg.unit != "kW" or c.update_interval is None:
            raise web.HTTPServiceUnavailable()
        if watts is None and self.expected is None:
            return
        if watts is None:
            self.releasing = True
        else:
            self.check_grant()
        current = await c.client.read_register(reg)
        if watts is not None:
            self.check_grant()
        if type(current) not in (float, int) or not math.isfinite(current) or (current < 0 and current != -1):
            raise web.HTTPServiceUnavailable()
        if self.expected is not None:
            if not math.isclose(current, self.expected / 1000, abs_tol=0.00001):
                await self.forget()
                self.command = "external"
                _LOGGER.warning("Register 4108 changed externally. Leaving it unchanged")
                if watts is not None:
                    raise web.HTTPConflict()
                return
            if watts is not None:
                if watts != self.expected:
                    raise web.HTTPConflict()
                self.schedule(LEASE_SECONDS)
                return
        elif current != -1:
            raise web.HTTPConflict()
        if watts is not None:
            await self.store.async_save({"watts": watts, "target": self.target})
            try:
                self.check_grant()
                # Persistence may take time. Do not overwrite an intervening local limit.
                confirmed = await c.client.read_register(reg)
                self.check_grant()
                if type(confirmed) not in (int, float) or confirmed != -1:
                    raise web.HTTPConflict()
            except (Exception, asyncio.CancelledError):
                await self.forget()
                raise
            self.expected = watts
            self.releasing = True
            self.schedule(15)
        value = -1.0 if watts is None else watts / 1000
        await c.async_write_locked(reg, value, confirm=False)
        actual = await c.client.read_register(reg)
        if type(actual) not in (float, int) or not math.isclose(actual, value, abs_tol=0.00001):
            raise web.HTTPServiceUnavailable()
        if watts is None:
            await self.forget()
        else:
            if self.timer is None or self.timer.when() <= asyncio.get_running_loop().time():
                raise web.HTTPServiceUnavailable()
            self.releasing = False
            self.schedule(LEASE_SECONDS)
            try:
                self.check_grant()
            except web.HTTPForbidden:
                self.releasing = True
                self.schedule(0)
                raise


class IdmBridgeLimitView(_IdmBridgeView):
    """Issue a one-use challenge and apply only the locally selected ceiling."""

    url = "/api/idm_heatpump/bridge/v1/{entry_id}/limit"
    name = "api:idm_heatpump:bridge:limit"
    key_option = "bridge_control_hash"
    key_header = "X-IDM-Control-Key"

    def _manager(self, request: web.Request, entry_id: str) -> BridgeLimit:
        entry = self._authorized_entry(request, entry_id)
        manager: BridgeLimit | None = entry.runtime_data.bridge_limit
        if (
            not manager
            or manager.closed
            or manager.digest != entry.options.get(self.key_option)
            or manager.target != entry.options.get("bridge_control_target")
            or manager.target != bridge_target(entry)
        ):
            raise web.HTTPServiceUnavailable()
        return manager

    async def get(self, request: web.Request, entry_id: str) -> web.Response:
        manager = self._manager(request, entry_id)
        manager.nonce = secrets.token_urlsafe(32)
        manager.until = time.monotonic() + 15
        return web.json_response(
            {
                "nonce": manager.nonce,
                "limit_w": manager.entry.options["bridge_limit_w"],
                "min_limit_w": manager.entry.options.get("bridge_min_w", manager.entry.options["bridge_limit_w"]),
                "lease_seconds": LEASE_SECONDS,
                "release_pending": manager.releasing,
                "owned_limit_w": manager.expected,
                "lease_protocol": 1,
            },
            headers={"Cache-Control": "no-store"},
        )

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        manager = self._manager(request, entry_id)
        headers = request.headers
        if any(len(headers.getall(k, [])) != 1 for k in ("X-IDM-Nonce", "X-IDM-Limit-W")):
            raise web.HTTPBadRequest()
        nonce = headers["X-IDM-Nonce"]
        if (
            not manager.nonce
            or not nonce.isascii()
            or not compare_digest(nonce, manager.nonce)
            or time.monotonic() >= manager.until
        ):
            raise web.HTTPConflict()
        manager.nonce = ""
        raw = headers["X-IDM-Limit-W"]
        watts = manager.entry.options.get("bridge_limit_w")
        if raw == "release":
            watts = None
        else:
            minimum = manager.entry.options.get("bridge_min_w", watts)
            if (
                type(watts) is not int
                or type(minimum) is not int
                or not re.fullmatch("[1-9][0-9]{3,4}", raw or "")
                or not 1000 <= minimum <= int(raw) <= watts <= 20000
            ):
                raise web.HTTPBadRequest()
            watts = int(raw)
        lease = headers.get("X-IDM-Lease")
        operation = headers.get("X-IDM-Operation")
        if lease is not None or operation is not None:
            if (
                len(headers.getall("X-IDM-Lease", [])) != 1
                or len(headers.getall("X-IDM-Operation", [])) != 1
                or not re.fullmatch(r"[a-f0-9]{32}", lease or "")
                or operation not in ("acquire", "renew", "release")
                or (operation == "release") != (watts is None)
            ):
                raise web.HTTPBadRequest()
            if operation == "acquire":
                if manager.expected is not None:
                    raise web.HTTPConflict()
            elif manager.owner != lease or manager.expected is None:
                raise web.HTTPConflict()
        elif manager.owner is not None and watts is not None:
            # Manual release remains available, but a client cannot extend another session.
            raise web.HTTPConflict()
        lock = manager.coordinator.power_limit_lock
        if lock.locked():
            raise web.HTTPConflict()
        async with lock:
            if watts is None and manager.expected is not None and not manager.releasing:
                # A failed immediate release must retry even if the original lease was renewed recently.
                manager.schedule(15)
            try:
                await manager.apply(watts)
                if watts is not None:
                    manager.command = operation or "manual"
                if operation == "acquire":
                    manager.owner = lease
            except web.HTTPException:
                raise
            except Exception:  # noqa: BLE001 - never disclose controller failures over HTTP
                raise web.HTTPServiceUnavailable() from None
        return web.json_response(
            {"limit_w": watts, "lease_seconds": LEASE_SECONDS if watts else 0, "operation": operation},
            headers={"Cache-Control": "no-store"},
        )
