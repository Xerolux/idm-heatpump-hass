"""Optional fleet feedback from post-consent local optimizer intervals only."""

from __future__ import annotations

import math
from collections.abc import Mapping
from datetime import datetime
from typing import Any

from .advisor_simulation import numeric, pairs

POLICY = "idm-fleet-v1"
URL = "https://idmtools.xerolux.de/api/telemetry/fleet"
TOGGLE = "fleet_comparison"
STAMP = "fleet_consent_at"
NOTICE = "fleet_policy"
METRICS = ("cop", "starts", "defrost")


def consent(options: Mapping[str, Any]) -> str:
    """No inheritance from v3 or an earlier fleet notice."""
    stamp = options.get(STAMP)
    if options.get(TOGGLE) is not True or options.get(NOTICE) != POLICY or not isinstance(stamp, str):
        return ""
    try:
        date = datetime.fromisoformat(stamp)
    except ValueError:
        return ""
    return stamp if date.tzinfo and date.year >= 2026 else ""


def contribution(rows: list[dict[str, Any]], stamp: str, now: int) -> dict[str, Any] | None:
    """One well-observed 5 K band. Never derive room, household or location data."""
    start = max(now - 86400, math.ceil(datetime.fromisoformat(stamp).timestamp()))
    groups: dict[int, list[tuple[dict[str, Any], dict[str, Any], float]]] = {}
    for a, b, hours in pairs(rows, start, now):
        if a["observed"] < start or b["observed"] > now:
            continue
        x, y = a.get("outdoor"), b.get("outdoor")
        if (
            x is None
            or y is None
            or not numeric(x)
            or not numeric(y)
            or not (-30 <= x < 35 and -30 <= y < 35)
            or x // 5 != y // 5
        ):
            continue
        groups.setdefault(int(x // 5) * 5, []).append((a.get("meters", {}), b.get("meters", {}), hours))
    best: dict[str, Any] | None = None
    for band, samples in groups.items():
        hours = sum(s[2] for s in samples)
        if hours < 4:
            continue
        totals: dict[str, float] = {}
        for key in ("power", "heat", "starts", "defrost"):
            if all(numeric(a.get(key)) and numeric(b.get(key)) and 0 <= a[key] <= b[key] for a, b, _ in samples):
                totals[key] = sum(b[key] - a[key] for a, b, _ in samples)
        power = totals.get("power", 0)
        if power < 1 or not 0.5 <= totals.get("heat", 0) / power <= 10:
            continue
        if best and best["minutes"] >= int(hours * 60):
            continue
        best = {"band": band, "minutes": int(hours * 60), "cop": round(100 * totals["heat"] / power)}
        for key in ("starts", "defrost"):
            rate = round(240 * totals[key] / hours) if key in totals else None
            best[key] = rate if rate is not None and rate <= 1000 else None
    return best


def receipt(body: Any, own: dict[str, Any]) -> dict[str, Any]:
    """Never pass server strings, unrecognized metrics or implausible values to HA."""
    if not isinstance(body, dict) or body.get("policy") != POLICY:
        raise ValueError
    medians = body.get("medians")
    if not isinstance(medians, dict) or any(
        k not in METRICS or own.get(k) is None or type(v) is not int or not (50 if k == "cop" else 0) <= v <= 1000
        for k, v in medians.items()
    ):
        raise ValueError
    status = "ready" if "cop" in medians else "collecting"
    if body.get("status") != status or (status == "collecting" and medians):
        raise ValueError
    return {"status": status, "medians": medians, "own": own}
