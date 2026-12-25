"""Local read-only decision support. This module has no HA or device dependencies."""

from __future__ import annotations

import itertools
import math
from collections.abc import Mapping
from datetime import datetime, timedelta
from enum import StrEnum
from statistics import median
from typing import Any
from zoneinfo import ZoneInfo

type Row = dict[str, Any]


class Mode(StrEnum):
    OFF = "off"
    OBSERVE = "observe"
    SIMULATE = "simulate"
    AUTOMATIC = "automatic"  # Reserved only. No selectable option, implementation or executor.


CHOICES = (Mode.OFF.value, Mode.OBSERVE.value, Mode.SIMULATE.value)
EXTRAS = ("house", "ev", "load", "wind", "sun")
DEFAULTS = {
    "reserve": 30.0,
    "threshold": 1000.0,
    "min_run": 10.0,
    "gap": 2.0,
    "comfort": 0.5,
    "feed": 0.0,
    "capacity": 0.0,
    "draw": 0.0,
}
BOUNDS = {
    "reserve": (0, 100),
    "threshold": (100, 30000),
    "min_run": (0, 180),
    "gap": (0.5, 20),
    "comfort": (0.1, 3),
    "feed": (0, 5),
    "capacity": (0, 1000),
    "draw": (0, 30000),
}
COUNTERS = ("heat", "power", "total", "water", "starts", "defrost")


def selected(options: Mapping[str, Any]) -> str:
    if not options.get("optimizer_sources"):
        return "off"
    value = options.get("optimizer_mode", "observe")
    return value if isinstance(value, str) and value in CHOICES else "off"


def numeric(value: Any) -> bool:
    return type(value) in (float, int) and -1e12 < value < 1e12 and math.isfinite(value)


def mean(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 3) if values else None


def day_start(ts: int, tz: ZoneInfo) -> datetime:
    return datetime.fromtimestamp(ts, tz).replace(hour=0, minute=0, second=0, microsecond=0)


def pairs(rows: list[Row], start: int, end: int) -> list[tuple[Row, Row, float]]:
    """Clip adjacent observations to the requested time range without filling outages."""
    out = []
    for a, b in itertools.pairwise(rows):
        delta = b["observed"] - a["observed"]
        seconds = min(end, b["observed"]) - max(start, a["observed"])
        if 0 < delta <= 1200 and seconds > 0 and not (a.get("imported") or b.get("imported")):
            out.append((a, b, seconds / 3600))
    return out


def period(rows: list[Row], events: list[Row], start: int, end: int) -> Row:
    totals: Row = {}
    coverage: Row = {}
    for a, b, hours in pairs(rows, start, end):
        for key in COUNTERS:
            x = a.get("meters", {}).get(key)
            y = b.get("meters", {}).get(key)
            if numeric(x) and numeric(y) and y >= x:
                fraction = hours * 3600 / (b["observed"] - a["observed"])
                delta = (y - x) * (fraction if key not in ("starts", "defrost") else int(b["observed"] <= end))
                totals[key] = totals.get(key, 0) + delta
                coverage[key] = coverage.get(key, 0) + hours
        for key in ("heater", "thor", "ev", "pv", "export", "house", "load"):
            va = a.get("readings", {}).get(key)
            vb = b.get("readings", {}).get(key)
            if numeric(va) and numeric(vb):
                totals[key] = totals.get(key, 0) + (va + vb) * hours / 2000
                coverage[key] = coverage.get(key, 0) + hours
        for key in ("running", "cold"):
            if type(a.get(key)) is bool and type(b.get(key)) is bool:
                totals[key] = totals.get(key, 0) + hours * int(a[key])
                coverage[key] = coverage.get(key, 0) + hours
    for key in totals:
        totals[key] = round(totals[key], 2)
    if totals.get("power", 0) > 0 and totals.get("heat", 0) > 0:
        totals["cop"] = round(totals["heat"] / totals["power"], 2)
    samples = [r for r in rows if start <= r["observed"] < end and not r.get("imported")]
    counts = {
        kind: sum(e["kind"] == kind and start <= e["at"] < end for e in events)
        for kind in ("sg", "limit", "release", "external")
    }
    trials = [r["trial"] for r in samples if r.get("trial", {}).get("kwh", 0) > 0]
    totals.update(
        start=start,
        end=end,
        coverage={k: round(v * 3600 / (end - start) * 100, 1) for k, v in coverage.items()},
        samples=len(samples),
        events=counts,
        opportunities=sum(bool(r.get("dhw")) for r in samples),
        simulations=len(trials),
        potential=round(sum(t["eur"] for t in trials if "eur" in t), 2) if any("eur" in t for t in trials) else None,
    )
    return totals


def scorecards(rows: list[Row], now: int, tz: ZoneInfo) -> list[Row]:
    """Compare the last forecast issued the day before with full-day counter deltas."""
    forecasts: dict[str, Row] = {}
    for r in rows:
        day = r.get("tomorrow")
        if (
            day
            and not r.get("imported")
            and (day_start(r["observed"], tz) + timedelta(days=1)).date().isoformat() == day["date"]
        ):
            forecasts[day["date"]] = day
    out = []
    today = day_start(now, tz)
    for date, forecast in sorted(forecasts.items()):
        start = datetime.fromisoformat(date).replace(tzinfo=tz)
        stop = start + timedelta(days=1)
        if stop > today:
            continue
        actual = period(rows, [], int(start.timestamp()), int(stop.timestamp()))
        result: Row = {"date": date}
        for key in ("heat", "power", "cop", "pv"):
            predicted = forecast.get(key)
            valid = min(actual["coverage"].get(k, 0) for k in (("heat", "power") if key == "cop" else (key,)))
            if valid < 90 or key not in actual or predicted is None or not numeric(predicted) or predicted <= 0:
                continue
            value = actual[key]
            result[key] = {
                "forecast": predicted,
                "raw": forecast.get("raw_" + key, predicted),
                "actual": value,
                "error": round(value - predicted, 2),
                "coverage": valid,
            }
        out.append(result)
    return out


def calibration(scores: list[Row]) -> Row:
    """Shrink median bias toward one. Zero-production days never fit a heating model."""
    result: Row = {}
    for key in ("heat", "power"):
        valid = [x[key] for x in scores if key in x and x[key]["actual"] >= 1 and x[key]["raw"] >= 1]
        factor = 1.0
        if len(valid) >= 3:
            bias = median(x["actual"] / x["raw"] for x in valid)
            factor = min(1.2, max(0.8, 1 + (bias - 1) * len(valid) / (len(valid) + 4)))
        result[key] = {"factor": round(factor, 3), "days": len(valid), "mae": mean([abs(x["error"]) for x in valid])}
    return result


def adjusted(days: list[Row], fit: Row) -> list[Row]:
    output = []
    for original in days:
        d = original.copy()
        for key in ("heat", "power"):
            if key in d:
                d["raw_" + key] = d[key]
                d[key] = round(d[key] * fit[key]["factor"], 1)
        if d.get("power") and d.get("heat"):
            d["cop"] = round(d["heat"] / d["power"], 2)
        output.append(d)
    return output


def building(rows: list[Row], now: int) -> Row:
    """Observe cooldown and residual heating in similar outdoor conditions."""
    rates: dict[str, list[float]] = {k: [] for k in ("cool", "lag", "wind", "calm", "sun", "shade")}
    last_heat = 0
    for a, b, hours in pairs(rows, now - 14 * 86400, now):
        if a.get("mode") == 1:
            last_heat = a["observed"]
        if hours < 0.15 or a.get("mode") != 0 or b.get("mode") != 0:
            continue
        if not all(numeric(v) for v in (a.get("indoor"), b.get("indoor"), a.get("outdoor"))):
            continue
        diff = b["indoor"] - a["indoor"]
        if abs(diff) > 1:
            continue
        rate = diff / hours
        if last_heat and 0 < a["observed"] - last_heat <= 5400:
            rates["lag"].append(rate)
            continue
        gap = a["indoor"] - a["outdoor"]
        if gap < 5:
            continue
        rates["cool"].append(rate)
        for k, pos, neg, threshold in (("wind", "wind", "calm", 5), ("sun", "sun", "shade", 200)):
            value = a.get("readings", {}).get(k)
            if numeric(value):
                rates[pos if value >= threshold else neg].append(rate * 10 / gap)
    return {k: {"n": len(v), "rate": mean(v) if len(v) >= 8 else None} for k, v in rates.items()}


def load_profile(rows: list[Row], tz: ZoneInfo, now: int) -> dict[int, float]:
    buckets: dict[int, list[float]] = {}
    for row in rows:
        if row.get("imported") or now - row["observed"] > 14 * 86400:
            continue
        house = row.get("readings", {}).get("house")
        if numeric(house):
            buckets.setdefault(datetime.fromtimestamp(row["observed"], tz).hour, []).append(house)
    return {k: round(median(v)) for k, v in buckets.items() if len(v) >= 4}


def energy(item: Row, settings: Row, rows: list[Row], tz: ZoneInfo, solar: list[tuple[datetime, float]]) -> Row:
    """Net export already contains the current loads. Count each load only once."""
    r = item.get("readings", {})
    ts = item["observed"]
    local = datetime.fromtimestamp(ts, tz)
    night = [
        s["readings"]["house"]
        for s in rows
        if not s.get("imported")
        and numeric(s.get("readings", {}).get("house"))
        and datetime.fromtimestamp(s["observed"], tz).hour < 6
    ]
    reserve = settings["reserve"]
    result: Row = {"reserve": reserve}
    if len(night) >= 8:
        result["night"] = round(median(night) * 6 / 1000, 2)
        if settings["capacity"] > 0:
            reserve = min(100, max(reserve, round(100 * result["night"] / settings["capacity"], 1)))
            result["reserve"] = reserve
    if numeric(r.get("soc")) and settings["capacity"] > 0:
        result["store"] = round(max(0, reserve - r["soc"]) * settings["capacity"] / 100, 2)
    if numeric(r.get("export")) and numeric(r.get("battery")):
        result["surplus"] = max(0, r["export"] - r["battery"])
    profile = load_profile(rows, tz, ts)
    if profile:
        future = [
            (at.astimezone(tz), kwh)
            for at, kwh in solar
            if 0 < at.timestamp() - ts <= 86400 and numeric(kwh) and kwh >= 0
        ]
        if (
            len(future) == 24
            and len({int(at.timestamp()) // 3600 for at, _ in future}) == 24
            and all(at.hour in profile for at, _ in future)
        ):
            gross = sum(max(0, kwh - profile[at.hour] / 1000) for at, kwh in future)
            result["future"] = round(max(0, gross - result.get("store", 0)), 2)
    if (
        numeric(item.get("indoor"))
        and numeric(item.get("target"))
        and numeric(item.get("cooling"))
        and item["cooling"] < 0
    ):
        result["margin"] = round(
            min(12, max(0, (item["indoor"] - item["target"] + settings["comfort"]) / -item["cooling"])), 1
        )
    result["hour"] = local.hour
    return result


def simulate(item: Row, settings: Row, rows: list[Row]) -> Row:
    """One bounded what-if interval. Never assume that the virtual action took place."""
    r = item.get("readings", {})
    net = item.get("energy", {})
    reserve = net.get("reserve", settings["reserve"])
    result: Row = {"action": "wait", "reason": item.get("reason", "unavailable"), "minutes": 15}
    if (
        item.get("reason")
        in (
            "comfort",
            "fault",
            "red",
            "limit",
            "missing",
            "conflict",
            "unknown_grid",
            "unavailable",
            "heater",
            "runtime",
            "defrost",
            "cooling",
            "stale",
            "blocked",
            "busy",
        )
        or item.get("sg") not in ("Yellow", "Green", "Supergreen")
        or item.get("limit_kw") != -1
        or item.get("utility_free") is not True
    ):
        return result
    if item.get("mode") != 1 or item.get("running") is not True:
        return {**result, "reason": "busy"}
    if (
        not all(numeric(r.get(k)) for k in ("soc", "runtime", "battery", "pv", "export", "heater", "thor", "dhw_gap"))
        or r.get("fault") is not False
        or r["heater"]
        or r["thor"]
        or r["runtime"] < settings["min_run"]
    ):
        return {**result, "reason": "missing"}
    if item.get("cold"):
        return {**result, "reason": "comfort"}
    if r["soc"] < reserve or r["battery"] > 0:
        return {**result, "action": "store", "reason": "reserve"}
    if item.get("expensive"):
        return {**result, "action": "defer" if net.get("margin", 0) >= 0.5 else "wait", "reason": "price"}
    cost = item.get("price")
    if numeric(cost) and settings.get("feed_known") and cost <= settings["feed"]:
        return {**result, "action": "export", "reason": "tariff"}
    draw = settings["draw"] or max(item.get("watts") or 0, settings["threshold"])
    if min(net.get("surplus", 0), r["pv"]) < max(draw, settings["threshold"]):
        return {**result, "reason": "power"}
    action = "water" if item.get("dhw") and r["dhw_gap"] >= settings["gap"] else "heat"
    if action == "heat" and (
        not numeric(item.get("target"))
        or not numeric(item.get("indoor"))
        or item["indoor"] >= item["target"]
        or not item.get("future_cold")
    ):
        return {**result, "reason": "comfort"}
    if any(0 <= item["observed"] - old["observed"] < 3600 and old.get("trial", {}).get("kwh") for old in rows[-10:]):
        return {**result, "reason": "pause"}
    result.update(
        action=action, reason="surplus", watts=draw, grid_w=max(0, draw - net["surplus"]), kwh=round(draw / 4000, 3)
    )
    if numeric(cost) and settings.get("feed_known"):
        result["eur"] = round(draw / 4000 * (cost - settings["feed"]), 4)
    return result


def review(rows: list[Row], events: list[Row]) -> Row:
    checks = []
    for a, b in itertools.pairwise(rows):
        trial = a.get("trial", {})
        if not trial.get("kwh"):
            continue
        elapsed = b["observed"] - a["observed"]
        if (
            not 780 <= elapsed <= 1200
            or b.get("reason") in ("missing", "unavailable")
            or not numeric(b.get("energy", {}).get("surplus"))
        ):
            continue
        interrupted = any(
            a["observed"] < e["at"] <= b["observed"] and e["kind"] in ("sg", "gap", "limit", "external") for e in events
        )
        ok = (
            not interrupted
            and b["energy"]["surplus"] >= trial["watts"]
            and b.get("sg") in ("Green", "Yellow", "Supergreen")
            and b.get("limit_kw") == -1
            and b.get("utility_free") is True
            and b.get("readings", {}).get("fault") is False
            and b.get("reason") not in ("stale", "limit", "red", "fault", "unknown_grid")
        )
        checks.append({"at": a["observed"], "available": ok})
    return {"checked": len(checks), "available": sum(c["available"] for c in checks), "recent": checks[-20:]}


def insights(item: Row, rows: list[Row], days: list[Row]) -> list[str]:
    codes = []
    reason = item.get("reason")
    if reason in ("fault", "limit", "red", "missing", "unknown_grid", "unavailable"):
        codes.append(reason)
    if item.get("cold"):
        codes.append("comfort")
    if item.get("future_cold"):
        codes.append("colder")
    if item.get("dhw"):
        codes.append("water")
    now = item["observed"]
    recent = period(rows, [], now - 3600, now)
    if recent.get("starts", 0) >= 4:
        codes.append("cycling")
    if recent.get("heater", 0) > 0:
        codes.append("heater")
    if rows:
        yesterday = period(rows, [], now - 86400, now)
        if yesterday["coverage"].get("power", 0) >= 90:
            past = [period(rows, [], now - (i + 1) * 86400, now - i * 86400) for i in range(1, 8)]
            similar = [
                p["power"]
                for p in past
                if p["coverage"].get("power", 0) >= 90
                and p.get("heat", 0) > 1
                and abs(p["heat"] - yesterday.get("heat", 0)) < p["heat"] * 0.15
            ]
            if len(similar) >= 3 and yesterday["power"] > median(similar) * 1.25:
                codes.append("high_power")
    return codes
