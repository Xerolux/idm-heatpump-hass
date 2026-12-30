"""Bounded statistical baselines; no model training or device actions."""

from __future__ import annotations

import math
from datetime import UTC, date, datetime, tzinfo
from typing import Any

from .const import LEARNING_MODE_NAMES, LEARNING_MODE_VALUES
from .cop_plausibility import cop_interval_is_plausible

MAX_BUCKETS = 4096
RETENTION_DAYS = 365
BASELINE_MIN_DAYS = 3
BASELINE_MIN_HOURS = 6.0
CURRENT_MIN_HOURS = 3600.0  # seconds of matched-bin observation on the current day


def finite(value: Any) -> bool:
    """Reject booleans, non-numbers and non-finite values."""
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def deviation_significance(
    deviation_z: Any,
    *,
    deviation_percent: Any = None,
    min_effect_percent: float = 5.0,
) -> str | None:
    """Classify a COP z-score into a coarse, deterministic significance band.

    When ``deviation_percent`` is supplied, changes smaller than
    ``min_effect_percent`` are kept in ``"normal"`` even if a very tight
    baseline variance yields a large z-score.
    """
    if not finite(deviation_z):
        return None
    if finite(deviation_percent) and abs(float(deviation_percent)) < float(min_effect_percent):
        return "normal"
    magnitude = abs(float(deviation_z))
    if magnitude >= 2.5:
        return "significant"
    if magnitude >= 1.5:
        return "notable"
    return "normal"


class LearningHistory:
    """Keep daily energy totals per mode and five-degree outdoor bin."""

    def __init__(self, timezone: tzinfo = UTC) -> None:
        self.timezone = timezone
        self.buckets: dict[str, list[float]] = {}
        self._version: int = 0
        self._summary_cache: tuple[int, int, dict[str, Any]] | None = None
        self._best_bucket_cache: tuple[int, int, dict[str, Any]] | None = None
        self._ready_bins_cache: tuple[int, int, list[dict[str, Any]]] | None = None

    def _day(self, timestamp: float) -> int:
        """Use local civil dates, keeping the persisted epoch-day key format."""
        return (datetime.fromtimestamp(timestamp, self.timezone).date() - date(1970, 1, 1)).days

    def load(self, value: Any, now: float) -> None:
        """Load only the bounded numerical schema, dropping expired entries."""
        if isinstance(value, dict):
            for key, row in list(value.items())[-MAX_BUCKETS:]:
                parts = str(key).split(":")
                if (
                    len(str(key)) <= 64
                    and len(parts) == 3
                    and all(p.lstrip("-").isdigit() for p in parts)
                    and int(parts[1]) in LEARNING_MODE_VALUES
                    and -12 <= int(parts[2]) <= 22
                    and isinstance(row, list)
                    and len(row) in (4, 6)
                    and all(finite(v) and 0 <= v <= 1e9 for v in row)
                ):
                    # Rows of length 4 predate the dispersion moments; pad them
                    # with zeros so a comparison can still read the mean.
                    self.buckets[str(key)] = ([float(v) for v in row] + [0.0, 0.0])[:6]
        self._version += 1
        self.prune(now)

    def prune(self, now: float) -> None:
        day = self._day(now)
        new_buckets = dict(
            sorted(
                ((k, v) for k, v in self.buckets.items() if day - RETENTION_DAYS < int(k.split(":")[0]) <= day),
                key=lambda item: int(item[0].split(":")[0]),
            )[-MAX_BUCKETS:]
        )
        if len(new_buckets) != len(self.buckets) or any(k not in new_buckets for k in self.buckets):
            self.buckets = new_buckets
            self._version += 1

    def observe(self, before: dict[str, Any], after: dict[str, Any]) -> None:
        """Reject gaps, mode changes, resets, standby and implausible intervals."""
        values = [
            r.get(k)
            for r in (before, after)
            for k in ("at", "outdoor_temp", "total_electrical_kwh", "total_thermal_kwh")
        ]
        mode = after.get("mode")
        if (
            not all(finite(v) for v in values)
            or not finite(mode)
            or mode not in LEARNING_MODE_VALUES
            or before.get("mode") != mode
        ):
            return
        gap = after["at"] - before["at"]
        electric = after["total_electrical_kwh"] - before["total_electrical_kwh"]
        thermal = after["total_thermal_kwh"] - before["total_thermal_kwh"]
        if (
            not before.get("connected")
            or not after.get("connected")
            or not 0 < gap <= 900
            or not cop_interval_is_plausible(thermal, electric, electric_kw=electric * 3600 / gap)
            or abs(after["outdoor_temp"] - before["outdoor_temp"]) > 5
        ):
            return
        key = f"{self._day(after['at'])}:{int(mode)}:{math.floor(after['outdoor_temp'] / 5)}"
        row = self.buckets.setdefault(key, [0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
        for i, value in enumerate((electric, thermal, gap, 1)):
            row[i] += value
        # Weighted COP moments for the per-bin dispersion, so a comparison can
        # tell a significant deviation from a harmless wobble.
        cop = thermal / electric
        row[4] += cop * gap
        row[5] += cop * cop * gap
        self._version += 1
        self.prune(after["at"])

    def best_bucket(self, now: float) -> dict[str, Any]:
        """Report the best-covered bucket, independent of the current mode.

        While the plant idles, ``comparison`` has no current operating point
        and reads as if nothing had been learned at all. This answers "is
        learning actually progressing anywhere" with the (mode, outdoor bin)
        combination that is closest to the baseline threshold. Buckets are
        keyed per day, so counting keys per combination counts days.
        """
        day = self._day(now)
        if self._best_bucket_cache is not None:
            v, cached_day, cached_result = self._best_bucket_cache
            if v == self._version and cached_day == day:
                return dict(cached_result)
        grouped: dict[tuple[int, int], dict[str, float]] = {}
        for key, row in self.buckets.items():
            parts = str(key).split(":")
            if len(parts) != 3 or int(parts[0]) >= day:
                continue
            entry = grouped.setdefault((int(parts[1]), int(parts[2])), {"days": 0.0, "hours": 0.0})
            entry["days"] += 1
            entry["hours"] += row[2]
        if not grouped:
            empty_result: dict[str, Any] = {"mode": None, "outdoor_bin_c": None, "days": 0, "hours": 0.0}
            self._best_bucket_cache = (self._version, day, dict(empty_result))
            return empty_result
        (mode, bin_index), entry = max(grouped.items(), key=lambda item: (item[1]["days"], item[1]["hours"]))
        result: dict[str, Any] = {
            "mode": LEARNING_MODE_NAMES.get(mode, mode),
            "outdoor_bin_c": bin_index * 5,
            "days": int(entry["days"]),
            "hours": round(entry["hours"] / 3600, 2),
        }
        self._best_bucket_cache = (self._version, day, dict(result))
        return result

    def comparison(self, sample: dict[str, Any]) -> dict[str, Any]:
        """Compare today's matched bin with prior days, never with itself."""
        result: dict[str, Any] = {
            "status": "collecting",
            "days": 0,
            "hours": 0.0,
            "baseline_cop": None,
            "current_cop": None,
            "deviation_percent": None,
            "status_reason": None,
            "best_bucket": self.best_bucket(float(sample.get("at") or 0.0)),
        }
        if sample.get("connected") is False:
            result["status_reason"] = "stale_input"
            return result
        if sample.get("mode") not in LEARNING_MODE_VALUES:
            result["status_reason"] = "idle"
            return result
        if not finite(sample.get("outdoor_temp")):
            result["status_reason"] = "missing_temperature"
            return result
        day = self._day(sample["at"])
        suffix = f":{int(sample['mode'])}:{math.floor(sample['outdoor_temp'] / 5)}"
        rows = [v for k, v in self.buckets.items() if k.endswith(suffix) and int(k.split(":")[0]) < day]
        hours = sum(r[2] for r in rows) / 3600
        result.update(
            days=len(rows),
            hours=round(hours, 2),
            mode=int(sample["mode"]),
            outdoor_bin_c=math.floor(sample["outdoor_temp"] / 5) * 5,
        )
        electric = sum(r[0] for r in rows)
        if len(rows) < BASELINE_MIN_DAYS or hours < BASELINE_MIN_HOURS or electric <= 0:
            result["status_reason"] = "sparse_data"
            return result
        baseline = sum(r[1] for r in rows) / electric
        baseline_std: float | None = None
        weight = sum(r[2] for r in rows)
        if weight > 0 and all(len(r) >= 6 and r[4] > 0 and r[5] > 0 for r in rows):
            cop_mean = sum(r[4] for r in rows) / weight
            variance = max(0.0, sum(r[5] for r in rows) / weight - cop_mean * cop_mean)
            baseline_std = variance**0.5
        result.update(status="ready", baseline_cop=round(baseline, 2))
        if baseline_std is not None:
            result["baseline_std"] = round(baseline_std, 3)
        current = self.buckets.get(f"{day}{suffix}")
        if current and current[2] >= CURRENT_MIN_HOURS and current[0] > 0 and baseline > 0:
            cop = current[1] / current[0]
            result.update(current_cop=round(cop, 2), deviation_percent=round(100 * (cop / baseline - 1), 1))
            if baseline_std is not None:
                scale = baseline_std if baseline_std > 0 else baseline * 0.02
                if scale > 0:
                    z_score = round((cop - baseline) / scale, 2)
                    result["deviation_z"] = z_score
                    result["deviation_significance"] = deviation_significance(
                        z_score, deviation_percent=result["deviation_percent"]
                    )
        return result

    def ready_bins(self, now: float) -> list[dict[str, Any]]:
        """List all (mode, outdoor bin) combinations that have reached baseline thresholds."""
        day = self._day(now)
        if self._ready_bins_cache is not None:
            v, cached_day, cached_bins = self._ready_bins_cache
            if v == self._version and cached_day == day:
                return [dict(item) for item in cached_bins]
        grouped: dict[tuple[int, int], list[list[float]]] = {}
        for key, row in self.buckets.items():
            parts = str(key).split(":")
            if len(parts) != 3 or int(parts[0]) >= day:
                continue
            grouped.setdefault((int(parts[1]), int(parts[2])), []).append(row)
        bins: list[dict[str, Any]] = []
        for (mode, bin_index), rows in sorted(grouped.items()):
            hours = sum(r[2] for r in rows) / 3600
            electric = sum(r[0] for r in rows)
            if len(rows) < BASELINE_MIN_DAYS or hours < BASELINE_MIN_HOURS or electric <= 0:
                continue
            bins.append(
                {
                    "mode": LEARNING_MODE_NAMES.get(mode, str(mode)),
                    "outdoor_bin_c": bin_index * 5,
                    "days": len(rows),
                    "hours": round(hours, 2),
                    "baseline_cop": round(sum(r[1] for r in rows) / electric, 2),
                }
            )
        self._ready_bins_cache = (self._version, day, [dict(item) for item in bins])
        return bins

    def summary(self, now: float) -> dict[str, Any]:
        """Learned coverage across every bin, independent of the current mode.

        ``comparison`` answers for the current operating point only; while the
        plant idles it has no answer at all. This totals what was learned.
        """
        day = self._day(now)
        if self._summary_cache is not None:
            v, cached_day, cached_result = self._summary_cache
            if v == self._version and cached_day == day:
                return dict(cached_result)
        older: list[tuple[int, int, list[float]]] = []
        for key, row in self.buckets.items():
            parts = str(key).split(":")
            if len(parts) == 3 and int(parts[0]) < day:
                older.append((int(parts[0]), int(parts[1]), row))
        oldest = min((bucket_day for bucket_day, _, _ in older), default=None)
        result = {
            "total_days": len({bucket_day for bucket_day, _, _ in older}),
            "buckets": len(older),
            "ready_bins": len(self.ready_bins(now)),
            "total_hours": round(sum(row[2] for _, _, row in older) / 3600, 2),
            "modes": sorted({LEARNING_MODE_NAMES.get(mode, str(mode)) for _, mode, _ in older}),
            "oldest_learning_day_utc": (
                datetime.fromtimestamp(oldest * 86400, UTC).date().isoformat() if oldest is not None else None
            ),
        }
        self._summary_cache = (self._version, day, dict(result))
        return result
