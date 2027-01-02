"""Local read-only forecast and rolling evidence for each heat pump."""

from __future__ import annotations

import asyncio
import logging
import math
import re
import time
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.helpers.http import KEY_HASS
from homeassistant.helpers.storage import Store

from . import advisor_simulation as sim
from .advisor_inputs import circuit_heats, heating_target_key
from .const import CONF_DYNAMIC_PRICE_ENTITY, CONF_ENERGY_PRICE, DOMAIN
from .energy_manager import _spawn_background_task

ALERTS = {
    "fault": ("Plant fault", "Anlagenstörung"),
    "limit": ("Limit or unclear clearance", "Begrenzung oder unklare Freigabe"),
    "red": ("SG Ready red", "SG Ready Rot"),
    "missing": ("Missing inputs", "Messwerte fehlen"),
    "unknown_grid": ("Grid status unknown", "Netzstatus unbekannt"),
    "unavailable": ("Data unavailable", "Keine aktuellen Daten"),
    "comfort": ("Below comfort range", "Raum unter Komfortgrenze"),
    "colder": ("Colder tomorrow", "Morgen kälter"),
    "water": ("Possible hot water window", "Mögliches Warmwasserfenster"),
    "cycling": ("At least four starts in an hour", "Mindestens vier Starts in einer Stunde"),
    "heater": ("Heater energy detected", "Heizstabverbrauch erkannt"),
    "high_power": ("Unusually high consumption", "Ungewöhnlich hoher Verbrauch"),
}
LOG = logging.getLogger(__name__)
AGE = 14 * 86400
PANEL = "idm-optimizer"
REGISTERS = {
    "smart_grid_status",
    "power_limit_hp",
    "evu_lock",
    "power_consumption_hp",
    "hp_sum_alarm",
    "hp_operating_mode",
    "outdoor_temp",
    "compressor_status_1",
}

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


async def read_inputs(hass: Any, sources: dict[str, str]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    weather = sources["weather"]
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
    return hours, measurements(hass, sources, now)


def measurements(hass: Any, sources: dict[str, str], now: datetime) -> dict[str, Any]:
    readings: dict[str, Any] = {}
    for key, source in sources.items():
        state = hass.states.get(source)
        if key in ("weather", "solar") or not state or not 0 <= (now - state.last_reported).total_seconds() <= 900:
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
                    key in ("export", "pv", "thor", "heater", "battery", "house", "ev", "load")
                    and unit in ("W", "kW")
                    and 0 <= value <= (1000 if unit == "kW" else 1000000)
                ):
                    readings[key] = round(value * (1000 if unit == "kW" else 1))
                elif key == "wind" and unit in ("m/s", "km/h") and 0 <= value <= 300:
                    readings[key] = round(value / (3.6 if unit == "km/h" else 1), 2)
                elif key == "sun" and unit in ("W/m²", "W/m2") and 0 <= value <= 1800:
                    readings[key] = value
        except (TypeError, ValueError, KeyError, OverflowError):
            continue
    return readings


def configure(options: dict[str, Any], values: dict[str, Any]) -> dict[str, str]:
    mode = values.get("mode")
    if mode not in sim.CHOICES:
        return {"base": "optimizer_mode_invalid"}
    if mode == "off":
        for key in ("optimizer_sources", "optimizer_mode", "optimizer_settings"):
            options.pop(key, None)
        return {}
    if (mode != sim.selected(options) or values.get("retire")) and values.get("ack") != "PROGNOSE":
        return {"base": "optimizer_ack"}
    sources = forecast_config({**values, "enable": True, "forecast_consent": True})
    if "weather" not in sources or any(values.get(k) and k not in sources for k in FORECAST_SOURCES):
        return {"base": "optimizer_source"}
    if pv := values.get("solar"):
        if not re.fullmatch(r"sensor\.[a-z0-9_]+", pv):
            return {"base": "optimizer_source"}
        sources["solar"] = pv
    for key in sim.EXTRAS:
        if values.get(key):
            if not isinstance(values[key], str) or not re.fullmatch(r"sensor\.[a-z0-9_]+", values[key]):
                return {"base": "optimizer_source"}
            sources[key] = values[key]
    settings: dict[str, Any] = {}
    for key, (low, high) in sim.BOUNDS.items():
        value = values.get(key, sim.DEFAULTS[key])
        if not finite(value) or not low <= value <= high:
            return {"base": "optimizer_range"}
        settings[key] = value
    settings["alerts"] = values.get("alerts") is True
    settings["feed_known"] = values.get("feed_known") is True
    options["optimizer_mode"] = mode
    options["optimizer_settings"] = settings
    options["optimizer_sources"] = sources
    if values.get("retire"):
        options.pop("bridge_forecast", None)
    return {}


def finite(v: Any) -> bool:
    return type(v) in (float, int) and -1e9 < v < 1e9 and math.isfinite(v)


def epoch(v: Any) -> int:
    dt = datetime.fromisoformat(v)
    if not dt.tzinfo:
        raise ValueError
    return int(dt.timestamp())


def solar_map(state: Any) -> dict[int, float]:
    result = {}
    if state:
        rows = state.attributes.get("watts")
        if isinstance(rows, dict):
            for key, value in list(rows.items())[:256]:
                if finite(value) and value >= 0:
                    with suppress(TypeError, ValueError, OverflowError, OSError):
                        result[epoch(key) // 3600] = value
    return result


def project_days(now: datetime, daily: list[Any], engine: Any) -> list[dict[str, Any]]:
    """Project complete local days, keeping partial PV and weather data out of totals."""
    ranges = {}
    for row in daily[:12]:
        if not isinstance(row, dict):
            continue
        low, high = row.get("templow"), row.get("temperature")
        if low is not None and high is not None and finite(low) and finite(high) and -80 <= low <= high <= 60:
            with suppress(ValueError, TypeError, OSError, OverflowError):
                ranges[datetime.fromtimestamp(epoch(row.get("datetime")), now.tzinfo).date()] = (low, high)
    loss, room, cop = engine.planning_parameters()
    weather = {int(t.timestamp()): v for t, v in engine.outlook_weather if finite(v) and -80 <= v <= 60}
    solar = {int(t.timestamp()): v for t, v in engine.outlook_pv if finite(v) and v >= 0}
    result = []
    for offset in range(1, 8):
        start = now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=offset)
        end = start + timedelta(days=1)
        slots = range(int(start.timestamp()), int(end.timestamp()), 3600)
        item: dict[str, Any] = {"date": start.date().isoformat()}
        if all(t in solar for t in slots):
            item["pv"] = round(sum(solar[t] for t in slots), 1)
        if all(t in weather for t in slots):
            temps = [weather[t] for t in slots]
            item.update(low=min(temps), high=max(temps), source="hourly")
        elif start.date() in ranges:
            low, high = ranges[start.date()]
            item.update(low=low, high=high, source="daily")
            temps = [(low + high) / 2] * len(slots)
        else:
            result.append(item)
            continue
        if loss is not None and finite(loss) and loss > 0 and finite(room):
            heat = loss / 1000 * sum(max(0, room - temp) for temp in temps)
            item.update(heat=round(heat, 1), indoor=round(room, 1))
            if cop is not None and finite(cop) and cop > 0:
                item.update(power=round(heat / cop, 1), cop=round(cop, 2))
        result.append(item)
    return result


def live_check(r: dict[str, Any], blocked: bool, settings: dict[str, Any] | None = None) -> dict[str, Any]:
    cfg = settings or sim.DEFAULTS
    missing = sorted((set(FORECAST_SOURCES) - {"weather", "dhw"} | {"dhw_gap"}) - r.keys())
    reason = (
        "limit"
        if blocked
        else "fault"
        if r.get("fault")
        else "missing"
        if missing
        else "heater"
        if r["heater"] or r["thor"]
        else "runtime"
        if r["runtime"] < cfg["min_run"]
        else "battery"
        if r["battery"] > 0 or r["soc"] < cfg["reserve"]
        else "surplus"
        if min(r["export"], r["pv"]) >= cfg["threshold"]
        else "window"
    )
    return {
        "readings": r,
        "missing": missing,
        "reason": reason,
        "dhw": reason == "surplus" and r["dhw_gap"] >= cfg["gap"],
    }


def advisor_snapshot(runtime: Any) -> dict[str, Any]:
    engine = getattr(runtime, "advisor_engine", None)
    if engine is None:
        return {}
    return {"plan": engine.plan or {}, "window": engine.dhw_window, "stage": runtime.predictive_advisor.stage}


def advisor_summary(runtime: Any) -> dict[str, Any]:
    snapshot = advisor_snapshot(runtime)
    if snapshot:
        snapshot["curve_observations"] = runtime.advisor_engine.curve_observations
        snapshot["tips"] = [
            {
                lang: {"title": summary["title_localized"], "why": summary["explanation"].get("observation")}
                for lang in ("de", "en")
                if (summary := rec.summary(lang))
            }
            for rec in runtime.predictive_advisor.active_recommendations
            if not rec.id.startswith("dhw_window_")
        ]
    return snapshot


def assess(
    hours: list[dict[str, Any]],
    r: dict[str, Any],
    history: list[dict[str, Any]],
    tz: ZoneInfo,
    prices: dict[int, float],
    solar: dict[int, float],
    blocked: bool,
) -> dict[str, Any]:
    """Rank comparable hours using the same evidence for every candidate."""
    past: dict[int, list[float]] = {}
    for item in history:
        values = item.get("readings", {})
        if not item.get("imported") and "export" in values and "battery" in values:
            past.setdefault(datetime.fromtimestamp(item["observed"], tz).hour, []).append(
                max(0, values["export"] - values["battery"])
            )
    keys = [epoch(row["time"]) // 3600 for row in hours]
    tariff = all(k in prices for k in keys)
    pv = all(k in solar for k in keys)

    def score(row: dict[str, Any]) -> float:
        stamp = epoch(row["time"])
        k = stamp // 3600
        seen = past.get(datetime.fromtimestamp(stamp, tz).hour, [])
        surplus = min(2, sum(seen) / len(seen) / 1000) if len(seen) >= 8 else 0
        sunlight = min(4, solar[k] / 1000) if pv else (100 - row["cloud"]) / 50
        return float(row["temp"] * 0.2 + sunlight + surplus - (prices[k] * 20 if tariff else 0))

    best = max(hours, key=score)
    key = epoch(best["time"]) // 3600
    return {
        "window": best["time"],
        "temperature": best["temp"],
        "cloud": best["cloud"],
        "samples": len(hours),
        "price": prices[key] if tariff else None,
        "solar": solar[key] if pv else None,
        **live_check(r, blocked),
        "learned": sum(len(v) >= 8 for v in past.values()),
    }


def legacy(records: Any, now: int) -> list[dict[str, Any]]:
    if not isinstance(records, list) or len(records) > 2000:
        raise web.HTTPBadRequest()
    result: list[dict[str, Any]] = []
    for row in records:
        if not isinstance(row, list) or len(row) != 3:
            continue
        t, kind, data = row
        if type(t) != int or not now - AGE < t <= now or kind not in ("forecast", "unavailable"):
            continue
        item: dict[str, Any] = {"observed": t, "imported": True, "reason": "unavailable"}
        if kind == "forecast" and isinstance(data, dict) and isinstance(data.get("readings"), dict):
            with suppress(ValueError, TypeError, OverflowError, OSError):
                item.update(
                    window=datetime.fromtimestamp(epoch(data["window"]), UTC).isoformat()
                ) if "window" in data else None
            item.update(
                {k: data[k] for k in ("temperature", "price", "cloud", "samples", "watts") if finite(data.get(k))}
            )
            item["readings"] = {
                k: v
                for k, v in data["readings"].items()
                if k in {*FORECAST_SOURCES, "dhw_gap"} and (finite(v) or type(v) is bool)
            }
            item["reason"] = "legacy"
            item["missing"] = [
                k for k in FORECAST_SOURCES if isinstance(data.get("missing"), list) and k in data["missing"]
            ]
        result.append(item)
    return result


def circuit_evidence(engine: Any, data: dict[str, Any], tolerance: float) -> dict[str, Any]:
    """Keep independent, mode-aware samples. A missing target never implies comfort."""
    result = {}
    for key in getattr(engine, "circuits", ()):
        room = engine._room_temp_for(key, data)
        target = data.get(heating_target_key(data, key)) if circuit_heats(data, key) else None
        curve = data.get(f"hc_{key}_heating_curve")
        sample = {"room": room, "curve": curve if finite(curve) else None}
        if target is not None and finite(target) and 5 <= target <= 35:
            sample.update(target=target, floor=round(target - tolerance, 3))
            if room is not None:
                sample["cold"] = room < target - tolerance
        result[key] = sample
    return result


def source_report(hass: Any, sources: dict[str, str], readings: dict[str, Any], now: datetime) -> dict[str, Any]:
    """Report source problems only to the local administrator. Never infer fresh power from silence."""
    report: dict[str, Any] = {}
    for key in (*FORECAST_SOURCES, *sim.EXTRAS, "solar"):
        entity = sources.get(key)
        state = hass.states.get(entity) if entity else None
        item = report[key] = {"entity": entity}
        if not entity:
            item["status"] = "unset"
        elif not state or getattr(state, "state", None) in ("unknown", "unavailable"):
            item["status"] = "offline"
        elif key == "weather":
            item["status"] = "configured"
        elif key == "solar":
            item["status"] = "ok" if any(h >= now.timestamp() // 3600 for h in solar_map(state)) else "forecast"
        else:
            age = int((now - state.last_reported).total_seconds())
            item["age"] = age
            if ("dhw_gap" if key == "dhw" else key) in readings:
                item["status"] = "ok"
            elif age > 900 and re.fullmatch(r"[+-]?0+(?:\.0+)?", state.state):
                item["status"] = "zero"
            elif age < 0 or age > 900:
                item["status"] = "old"
            else:
                item["status"] = "invalid"
    return report


class Optimizer:
    def __init__(self, hass: Any, entry: Any) -> None:
        self.hass = hass
        self.entry = entry
        self.store = Store[dict[str, Any]](hass, 1, f"{DOMAIN}.optimizer.{entry.entry_id}")
        self.rows: list[dict[str, Any]] = []
        self.lock = asyncio.Lock()
        self.task: asyncio.Task[None] | None = None
        self.release: Any = None
        self.grid_store = Store[dict[str, Any]](hass, 1, f"{DOMAIN}.grid_history.{entry.entry_id}")
        self.events: list[dict[str, Any]] = []
        self.since = int(time.time())
        self.sg: str | None = None
        self.days: list[dict[str, Any]] = []
        self.refresh_at = 0.0
        self.mode = sim.selected(entry.options)
        self.settings = {**sim.DEFAULTS, **entry.options.get("optimizer_settings", {})}
        self.tz = ZoneInfo(hass.config.time_zone) if isinstance(hass.config.time_zone, str) else ZoneInfo("UTC")
        self.analysis: dict[str, Any] = {}
        self.raw_days: list[dict[str, Any]] = []
        self.alert_times: dict[str, int] = {}
        self.unsubscribe: Any = None

    def grid_history(self) -> dict[str, Any]:
        cutoff = time.time() - AGE
        return {"events": [e for e in self.events if e["at"] >= cutoff], "since": max(self.since, int(cutoff))}

    def grid_status(self) -> dict[str, Any]:
        return {**self.grid_history(), "sg": self.sg, "control": bool(self.entry.options.get("bridge_control_hash"))}

    def grid_event(self, kind: str, previous: Any, current: Any) -> None:
        """Record a transition without delaying a controller operation."""
        now = int(time.time())
        self.events.append({"at": now, "kind": kind, "before": previous, "after": current})
        if len(self.events) > 4096:
            self.events = self.events[-4096:]
            self.since = self.events[0]["at"]
        self.grid_store.async_delay_save(self.grid_history, 1)

    def poll_grid(self) -> None:
        c = self.entry.runtime_data.coordinator
        reg = c.get_register("smart_grid_status")
        value = (c.data or {}).get("smart_grid_status") if c.last_update_success else None
        options = getattr(reg, "enum_options", None)
        state = options.get(value) if isinstance(options, dict) and finite(value) else None
        if state not in ("Red", "Yellow", "Green", "Supergreen"):
            state = None
        if state != self.sg:
            previous, self.sg = self.sg, state
            self.grid_event("sg" if previous and state else "baseline" if state else "gap", previous, state)

    async def start(self) -> None:
        if self.mode == "off":
            return
        saved = await self.store.async_load() or {}
        self.rows = [x for x in saved.get("rows", []) if time.time() - AGE < x["observed"] <= time.time()]
        self.alert_times = saved.get("alert_times", {})
        self.release = self.entry.runtime_data.coordinator.register_required_registers("optimizer", REGISTERS)
        history = await self.grid_store.async_load() or {}
        self.events = history.get("events", [])
        self.since = history.get("since", self.since)
        self.unsubscribe = self.entry.runtime_data.coordinator.async_add_listener(self.poll_grid)
        self.poll_grid()
        self.analyze()
        if "frontend" in self.hass.config.components:
            from homeassistant.components.panel_custom import async_register_panel

            if PANEL not in self.hass.data:
                self.hass.data[PANEL] = set()
                try:
                    await async_register_panel(
                        self.hass,
                        PANEL,
                        "idm-smart-optimizer",
                        sidebar_title="iDM Predictive Advisor",
                        sidebar_icon="mdi:heat-pump",
                        module_url="/api/idm_heatpump/optimizer.js?v=advisor2-fleet2",
                        require_admin=True,
                        embed_iframe=False,
                        trust_external=True,
                    )
                except Exception:
                    del self.hass.data[PANEL]
                    raise
            self.hass.data[PANEL].add(self.entry.entry_id)
        self.task = _spawn_background_task(self.hass, self.run(), name=f"idm_optimizer_{self.entry.entry_id}")

    async def stop(self) -> None:
        if self.task:
            self.task.cancel()
            with suppress(asyncio.CancelledError):
                await self.task
        if self.unsubscribe:
            self.unsubscribe()
            try:
                await self.grid_store.async_save(self.grid_history())
            except OSError:
                LOG.warning("Unable to persist grid history")
        if self.release:
            self.release()
        ids = self.hass.data.get(PANEL)
        if ids and self.entry.entry_id in ids:
            ids.remove(self.entry.entry_id)
            if not ids:
                from homeassistant.components.frontend import async_remove_panel

                async_remove_panel(self.hass, PANEL)
                del self.hass.data[PANEL]

    async def save(self, items: list[dict[str, Any]]) -> int:
        async with self.lock:
            now = int(time.time())
            rows = {v["observed"]: v for v in self.rows if now - AGE < v["observed"] <= now}
            n = len(rows)
            for item in items:
                rows.setdefault(item["observed"], item)
            ordered = [rows[k] for k in sorted(rows)[-1500:]]
            await self.store.async_save({"rows": ordered, "alert_times": self.alert_times})
            self.rows = ordered
            return len(rows) - n

    def analyze(self) -> None:
        now = int(time.time())
        scores = sim.scorecards(self.rows, now, self.tz)
        fit = sim.calibration(scores)
        self.days = sim.adjusted(self.raw_days, fit)
        self.analysis = {
            "scores": scores,
            "fit": fit,
            "model": sim.building(self.rows, now),
            "review": sim.review(self.rows, self.events),
            "day": sim.period(self.rows, self.events, now - 86400, now),
            "week": sim.period(self.rows, self.events, now - 604800, now),
        }

    def enrich(self, item: dict[str, Any], fresh: bool, now: datetime) -> None:
        runtime = self.entry.runtime_data
        options = self.entry.options
        engine = getattr(runtime, "advisor_engine", None)
        data = (runtime.coordinator.data or {}) if fresh else {}
        op = getattr(runtime, "operation_analysis", None)
        stats = getattr(runtime, "energy_statistics", None)
        meters: dict[str, Any] = {}
        if fresh:
            for key, attr in (
                ("power", "heating_electrical_kwh"),
                ("heat", "heating_thermal_kwh"),
                ("water", "dhw_electrical_kwh"),
                ("total", "total_electrical_kwh"),
            ):
                v = getattr(stats, attr, None)
                if sim.numeric(v):
                    meters[key] = v
            if op and op.supports_compressor is True:
                meters["starts"] = op.total_compressor_starts
                item["running"] = op.compressor_running
            if op and op.supports_operating_mode is True:
                meters["defrost"] = op.total_defrost_starts
            if engine and hasattr(engine, "comfort_reading"):
                item["circuits"] = circuit_evidence(engine, data, self.settings["comfort"])
                indoor, target = engine.comfort_reading()
                if sim.numeric(indoor) and sim.numeric(target):
                    item.update(indoor=indoor, target=target, cold=indoor < target - self.settings["comfort"])
        item["meters"] = meters
        item["thresholds"] = {k: self.settings[k] for k in ("reserve", "gap", "threshold", "min_run")}
        for key, attr in (("outdoor", "outdoor_temp"), ("mode", "hp_operating_mode")):
            if sim.numeric(data.get(attr)):
                item[key] = data[attr]
        if "running" not in item and data.get("compressor_status_1") in (0, 1):
            item["running"] = bool(data["compressor_status_1"])
        item["cooling"] = self.analysis.get("model", {}).get("cool", {}).get("rate")
        item["energy"] = sim.energy(item, self.settings, self.rows, self.tz, getattr(engine, "outlook_pv", []))
        if (
            self.days
            and "low" in self.days[0]
            and "outdoor" in item
            and self.days[0]["date"] == (now.astimezone(self.tz).date() + timedelta(days=1)).isoformat()
        ):
            item["future_cold"] = self.days[0]["low"] <= item["outdoor"] - 4
        if options.get(CONF_DYNAMIC_PRICE_ENTITY):
            state = self.hass.states.get(options[CONF_DYNAMIC_PRICE_ENTITY])
            if state and 0 <= (now - state.last_reported).total_seconds() <= 900:
                unit = state.attributes.get("unit_of_measurement")
                with suppress(ValueError, TypeError):
                    if unit in ("EUR/kWh", "€/kWh", "c/kWh", "ct/kWh"):
                        price = float(state.state) / (100 if unit in ("c/kWh", "ct/kWh") else 1)
                        if -5 <= price <= 10:
                            item["price"] = price
        elif sim.numeric(options.get(CONF_ENERGY_PRICE)):
            item["price"] = options[CONF_ENERGY_PRICE]
        window = (advisor_snapshot(runtime).get("plan") or {}).get("expensive_hours")
        if window:
            with suppress(ValueError, TypeError, KeyError):
                start = datetime.fromisoformat(window["start"])
                item["expensive"] = start <= now < start + timedelta(hours=window["hours"])
        r = item["readings"]
        if item["reason"] in ("window", "surplus", "battery"):
            reason = {2: "cooling", 4: "busy", 8: "defrost"}.get(item.get("mode", -1))
            if not reason and item.get("cold"):
                reason = "comfort"
            if not reason and r["soc"] < item["energy"]["reserve"]:
                reason = "battery"
            if not reason and item.get("expensive"):
                reason = "price"
            if not reason and (
                any(k in options["optimizer_sources"] and k not in r for k in ("ev", "house", "load"))
                or (options.get(CONF_DYNAMIC_PRICE_ENTITY) and "price" not in item)
            ):
                reason = "stale"
            if reason:
                item.update(reason=reason, dhw=False)
        if self.mode == "simulate" and sim.selected(options) == "simulate":
            item["trial"] = sim.simulate(item, self.settings, self.rows)

    async def notify(self, item: dict[str, Any]) -> None:
        if self.settings.get("alerts") is not True:
            return
        now = item["observed"]
        codes = [k for k in item["insights"] if now - self.alert_times.get(k, 0) >= 86400]
        if not codes:
            return
        de = self.hass.config.language == "de"
        message = " · ".join(ALERTS[k][int(de)] for k in codes)
        await self.hass.services.async_call(
            "persistent_notification",
            "create",
            {
                "notification_id": f"idm_advisor_{self.entry.entry_id}",
                "title": "iDM Predictive Advisor",
                "message": message + "\n\n[Predictive Advisor](/idm-optimizer)",
            },
            blocking=True,
        )
        self.alert_times.update(dict.fromkeys(codes, now))

    def current(self, r: dict[str, Any] | None = None) -> dict[str, Any]:
        """Evaluate the latest cached readings without polling the plant."""
        runtime = self.entry.runtime_data
        if r is None:
            r = measurements(self.hass, self.entry.options["optimizer_sources"], datetime.now(UTC))
        now = datetime.now(UTC)
        c = runtime.coordinator
        m = getattr(runtime, "bridge_limit", None)
        data = c.data or {}
        last = c.poll_statistics.last_success
        fresh = bool(c.last_update_success and last and 0 <= (now - last).total_seconds() <= 90)
        blocked = bool(
            not fresh
            or data.get("power_limit_hp") != -1
            or data.get("evu_lock") not in (1, "Not Locked")
            or (m and (m.expected is not None or m.releasing))
        )
        if data.get("hp_sum_alarm") in (1, True, "on"):
            r["fault"] = True
        item = live_check(r, blocked, self.settings)
        item["sg"] = self.sg
        if self.sg == "Red":
            item.update(reason="red", dhw=False)
        elif self.sg is None and item["reason"] in ("window", "battery", "surplus"):
            item.update(reason="unknown_grid", dhw=False)
        elif item["dhw"] and (advisor_snapshot(runtime).get("plan") or {}).get(
            "dhw_window_conflicts_with_expensive_hours"
        ):
            item.update(reason="conflict", dhw=False)
        item["limit_kw"] = data["power_limit_hp"] if fresh and finite(data.get("power_limit_hp")) else None
        item["utility_free"] = fresh and data.get("evu_lock") in (1, "Not Locked")
        if fresh and finite(data.get("power_consumption_hp")):
            item["watts"] = round(data["power_consumption_hp"] * 1000)
        item["observed"] = int(time.time())
        self.enrich(item, fresh, now)
        return item

    def panel(self) -> dict[str, Any]:
        """Resolve renamed entities at display time without storing IDs in observations."""
        from homeassistant.helpers import entity_registry as er

        from .entity import build_entity_unique_id

        live = self.current()
        sources = self.entry.options["optimizer_sources"]
        report = source_report(self.hass, sources, live["readings"], datetime.now(UTC))
        engine = getattr(self.entry.runtime_data, "advisor_engine", None)
        history: dict[str, str] = {}
        if engine is not None and getattr(engine, "circuits", None):
            registry = er.async_get(self.hass)
            keys = {"power": "energy_electrical_total", "heat": "energy_thermal_total", "outdoor": "outdoor_temp"}
            keys.update({c: f"hc_{c}_room_temp" for c in engine.circuits})
            for name, key in keys.items():
                entity = engine._room_temp_entities.get(name) or registry.async_get_entity_id(
                    "sensor", DOMAIN, build_entity_unique_id(self.entry.entry_id, key)
                )
                if entity:
                    history[name] = entity
        epochs = {
            key: value[1]
            for key, value in getattr(getattr(engine, "analytics", None), "_curve_epochs", {}).items()
            if key in history
        }
        telemetry = getattr(self.entry.runtime_data, "telemetry", None)
        return {
            "live": live,
            "sources": report,
            "history": history,
            "epochs": epochs,
            "fleet": telemetry.fleet_status() if telemetry else {"status": "off"},
        }

    async def sample(self) -> dict[str, Any]:
        from .advisor_engine import parse_price_hourly

        options = self.entry.options
        sources = options["optimizer_sources"]
        runtime = self.entry.runtime_data
        advisor = advisor_snapshot(runtime)
        if advisor:
            item = self.current()
            item["advisor"] = advisor
        else:
            try:
                hours, r = await read_inputs(self.hass, sources)
            except web.HTTPServiceUnavailable:
                return self.current()
            now = datetime.now(UTC)
            state = (
                self.hass.states.get(options[CONF_DYNAMIC_PRICE_ENTITY])
                if options.get(CONF_DYNAMIC_PRICE_ENTITY)
                else None
            )
            prices = (
                {int(t.timestamp()) // 3600: v for t, v in parse_price_hourly(state, now) if finite(v)}
                if state and state.attributes.get("unit_of_measurement") in ("EUR/kWh", "€/kWh", "c/kWh", "ct/kWh")
                else {}
            )
            solar = solar_map(self.hass.states.get(sources["solar"])) if "solar" in sources else {}
            item = assess(
                hours,
                r,
                [row for row in self.rows if row["observed"] > time.time() - AGE],
                self.tz,
                prices,
                solar,
                False,
            )
            item["forecast_price"] = item.pop("price", None)
            item.update(self.current(r))
        return item

    async def refresh_days(self) -> None:
        engine = getattr(self.entry.runtime_data, "advisor_engine", None)
        tomorrow = (datetime.now(self.tz).date() + timedelta(days=1)).isoformat()
        if engine is None or (time.monotonic() < self.refresh_at and self.days and self.days[0]["date"] == tomorrow):
            return
        weather = self.entry.options["optimizer_sources"]["weather"]
        state = self.hass.states.get(weather)
        rows = []
        if state and state.attributes.get("temperature_unit") == "°C":
            try:
                async with asyncio.timeout(12):
                    response = await self.hass.services.async_call(
                        "weather",
                        "get_forecasts",
                        {"entity_id": weather, "type": "daily"},
                        blocking=True,
                        return_response=True,
                    )
                rows = response[weather]["forecast"]
            except Exception:  # noqa: BLE001 - optional daily provider
                rows = []
        self.raw_days = project_days(datetime.now(self.tz), rows if isinstance(rows, list) else [], engine)
        self.days = sim.adjusted(self.raw_days, self.analysis.get("fit") or sim.calibration([]))
        self.refresh_at = time.monotonic() + (10800 if rows and engine.weather_hours else 900)

    async def run(self) -> None:
        while True:
            try:
                await self.refresh_days()
            except Exception:  # noqa: BLE001 - isolate optional provider or storage failures
                self.days, self.raw_days = [], []
            try:
                item = await self.sample()
            except Exception:  # noqa: BLE001 - isolate optional provider or storage failures
                item = {"reason": "unavailable", "observed": int(time.time())}
            try:
                if self.days:
                    item["tomorrow"] = self.days[0]
                item["insights"] = sim.insights(item, [*self.rows, item], self.days)
                with suppress(Exception):
                    await self.notify(item)
                await self.save([item])
                self.analyze()
            except Exception:  # noqa: BLE001 - isolate optional provider or storage failures
                LOG.warning("Could not save optimizer history")
            await asyncio.sleep(900)


class OptimizerView(HomeAssistantView):
    url = "/api/idm_heatpump/optimizer"
    name = "api:idm_heatpump:optimizer"
    requires_auth = True

    def active(self, request: web.Request) -> dict[str, Optimizer]:
        if not request["hass_user"].is_admin:
            raise web.HTTPForbidden()
        return {
            e.entry_id: opt
            for e in request.app[KEY_HASS].config_entries.async_entries(DOMAIN)
            if isinstance(opt := getattr(getattr(e, "runtime_data", None), "optimizer", None), Optimizer)
            and opt.task
            and sim.selected(e.options) != "off"
        }

    async def get(self, request: web.Request) -> web.Response:
        return web.json_response(
            [
                {
                    "entry_id": o.entry.entry_id,
                    "mode": o.mode,
                    "settings": o.settings,
                    "analysis": o.analysis,
                    "advisor": advisor_summary(o.entry.runtime_data),
                    "grid": o.grid_status(),
                    **o.panel(),
                    "days": o.days,
                    "title": o.entry.title,
                    "rows": [r for r in o.rows if time.time() - AGE < r["observed"]],
                }
                for o in self.active(request).values()
            ],
            headers={"Cache-Control": "no-store"},
        )

    async def post(self, request: web.Request) -> web.Response:
        active = self.active(request)
        try:
            data = await request.json()
        except (ValueError, RecursionError) as err:
            raise web.HTTPBadRequest() from err
        if (
            not isinstance(data, dict)
            or set(data) != {"entry_id", "records"}
            or not isinstance(data.get("entry_id"), str)
            or data["entry_id"] not in active
        ):
            raise web.HTTPBadRequest()
        return web.json_response(
            {"added": await active[data["entry_id"]].save(legacy(data.get("records"), int(time.time())))}
        )


class OptimizerScript(HomeAssistantView):
    url = "/api/idm_heatpump/optimizer.js"
    name = "api:idm_heatpump:optimizer_js"
    requires_auth = False

    async def get(self, request: web.Request) -> web.StreamResponse:
        return web.FileResponse(Path(__file__).with_name("optimizer.js"), headers={"Content-Type": "text/javascript"})
