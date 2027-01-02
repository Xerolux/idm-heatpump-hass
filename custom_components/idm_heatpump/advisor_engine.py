"""Producer orchestration: turns analytics and forecasts into recommendations.

Phases 3 and 6–9 of the predictive advisor roadmap. The engine is fed by a
coordinator listener (``observe``) and a slow forecast loop
(``async_refresh_forecasts``). It only ever calls ``PredictiveAdvisor.submit``
and ``retract`` — it has no write path to the heat pump, like every advisor
module.
"""

from __future__ import annotations

import asyncio
import logging
import math
import re
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from typing import Any, Final

from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import TemperatureConverter

from .advisor_analytics import (
    CAPACITY_WINDOW_DAYS,
    OUTDOOR_MIN_DAY_HOURS,
    OUTDOOR_OFFSET_WINDOW_DAYS,
    OUTDOOR_TEMP_RANGE,
    AdvisorAnalytics,
    DailyBaseline,
)
from .advisor_inputs import circuit_cools, circuit_heats, heating_target_key, room_temperature_celsius
from .const import THERMAL_POWER_REGISTERS, HeatPumpStatus, select_thermal_power
from .predictive_advisor import (
    _ROOM_TEMP_RANGE,
    EVENT_IDM_ADVISOR_EFFICIENCY_WARNING,
    EVENT_IDM_ADVISOR_HEALTH_WARNING,
    PredictiveAdvisor,
    Recommendation,
    RecommendationCategory,
    RecommendationSeverity,
    clamp_confidence,
    fire_advisor_event,
)

_LOGGER = logging.getLogger(__name__)

_PRODUCER_INTERVAL: Final = timedelta(hours=6)
_COOLDOWN_MIN_HOURS: Final = 3.0
_COMPRESSOR_ON_KW: Final = 0.3
_WINDOW_HOURS: Final = 3
# Score warnings fire below this score and end only once the score has
# recovered above the re-arm threshold, so a score hovering around the
# warning threshold fires once instead of on every producer run.
_SCORE_WARNING_THRESHOLD: Final = 60.0
_SCORE_REARM_THRESHOLD: Final = 70.0
#: Magnus formula coefficients for water over a flat surface (Alduchov and
#: Eskridge, 1996): the dew point in °C from air temperature and humidity.
_DEW_POINT_A: Final = 17.625
_DEW_POINT_B: Final = 243.04
#: Advisory safety buffer; neither a measured surface nor a safety control.
_DEW_POINT_MARGIN_K: Final = 1.0
_COOLING_WATER_RANGE: Final = (-20.0, 40.0)
_CONDENSATION_REASON: Final = "cooling_surface_below_dew_point"
#: Room humidity and temperature belonging to the very same zone-module room.
_ZONE_ROOM_HUMIDITY_KEY: Final = re.compile(r"^(zm\d+_room\d+)_humidity$")
_PV_WINDOW_MIN_KWH: Final = 1.0
_CURVE_MIN_DAYS: Final = 7
_CURVE_DEVIATION_K: Final = 0.5
_CURVE_STEP: Final = 0.02
_CURVE_MIN: Final = 0.1
_CURVE_MAX: Final = 2.5
_FLOW_EXCESS_K: Final = 3.0

# Outdoor sensor plausibility: the plant's own outdoor temperature against
# an independent Home Assistant weather entity. The median of the daily mean
# deltas decides, so one hot afternoon cannot fabricate an offset. The
# weather source is not a reference sensor — its own siting bias is unknown —
# hence the capped confidence.
_OUTDOOR_OFFSET_REASON: Final = "outdoor_sensor_offset_vs_weather"
_OUTDOOR_OFFSET_MIN_DAYS: Final = 14
_OUTDOOR_OFFSET_THRESHOLD_K: Final = 3.0
_OUTDOOR_OFFSET_MAX_CONFIDENCE: Final = 0.5
#: Older weather state reports do not establish current conditions.
_WEATHER_MAX_AGE: Final = timedelta(hours=2)

# Plant capacity limit: on cold days a circuit that mostly sits below its
# room setpoint may have hit the plant's limit. These controllers expose no
# max-flow or capacity register, so the finding is a room-comfort
# observation, never a diagnosis.
_CAPACITY_REASON: Final = "room_setpoint_unmet_on_cold_days"
_CAPACITY_COLD_DAY_MAX_C: Final = 0.0
_CAPACITY_SHORTFALL_K: Final = 1.0
_CAPACITY_UNDERSUPPLY_SHARE: Final = 0.6
_CAPACITY_MIN_COLD_DAYS: Final = 3
_CAPACITY_MAX_CONFIDENCE: Final = 0.7
#: A day needs this many qualifying heating samples before its undersupply
#: share means anything; a handful of polls cannot represent the day.
_SUPPLY_MIN_DAY_SAMPLES: Final = 24
#: Reasons whose findings are produced and retracted by their own producers
#: (like the condensation risk), not by the baseline anomaly producer.
_PRODUCER_MANAGED_REASONS: Final = frozenset({_OUTDOOR_OFFSET_REASON, _CAPACITY_REASON})

# Documented anomaly thresholds (spec section 10): today vs. own baseline.
# Decisions use a robust z-score (deviation in units of the baseline's mean
# absolute deviation) instead of fixed percentages/kelvin, so each plant is
# self-calibrating. 2.5 MAD is a conservative "hint" floor; 5.0 MAD (2x) is
# the warning tier.
_FLOW_LOW_Z: Final = -2.5
_FLOW_MODE_LABELS: Final[dict[str, str]] = {"heating": "heating", "dhw": "hot-water"}
_SPREAD_HIGH_Z: Final = 2.5
_STARTS_HIGH_Z: Final = 2.5
_DHW_HIGH_Z: Final = 2.5
# A day's mean is meaningless until a handful of samples have arrived; a
# single early-morning poll must not fire an anomaly.
_ANOMALY_MIN_TODAY_SAMPLES: Final = 3

_FORECAST_HORIZON: Final = timedelta(hours=24)


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    numeric = float(value)
    return numeric if math.isfinite(numeric) else None


def _room_temp(value: Any) -> float | None:
    """Room temperature within the advisor's plausibility range, else None.

    A circuit without a wired room sensor reports uninitialized memory
    (observed as -327.33 on a Navigator 2.0, #504): finite, so it passes
    ``_number()``, but it must not feed models, metrics or plans. The
    advisor's quality tracker already classifies it as implausible; the
    engine must not disagree with its own data quality.
    """
    numeric = _number(value)
    if numeric is None:
        return None
    low, high = _ROOM_TEMP_RANGE
    return numeric if low <= numeric <= high else None


def _day_stamp(now: datetime) -> str:
    return now.astimezone(UTC).date().strftime("%Y%m%d")


def _threshold_overshoot(z_score: float, threshold: float) -> float:
    """How far past its threshold a deviation sits, 0.0 to 1.0.

    0.0 at the hint threshold and 1.0 at the warning tier (double the
    threshold); the anomaly confidence scales with this so a borderline
    finding reads as less certain than a far outlier.
    """
    span = abs(threshold)
    if span <= 0:
        return 1.0
    return min(1.0, max(0.0, (abs(z_score) - span) / span))


def evaluate_score_warnings(
    state: dict[str, bool],
    *,
    health: Mapping[str, Any],
    efficiency: Mapping[str, Any],
) -> list[tuple[str, dict[str, Any]]]:
    """Return the score warning events of one producer run and update ``state``.

    ``state`` holds, per score (``advisor_health``/``advisor_efficiency``),
    whether its warning is active. A score below the warning threshold starts
    a warning; it ends only once the score recovers above the re-arm
    threshold, so a score hovering at the threshold fires once. A missing
    score neither fires nor ends anything.
    """
    readings: tuple[tuple[str, str, Any, dict[str, Any]], ...] = (
        (
            "advisor_health",
            EVENT_IDM_ADVISOR_HEALTH_WARNING,
            health.get("score"),
            {"components": dict(health.get("components") or {})},
        ),
        (
            "advisor_efficiency",
            EVENT_IDM_ADVISOR_EFFICIENCY_WARNING,
            efficiency.get("score"),
            {
                "expected_cop": efficiency.get("expected_cop"),
                "observed_cop": efficiency.get("observed_cop"),
                "deviation_percent": efficiency.get("deviation_percent"),
            },
        ),
    )
    events: list[tuple[str, dict[str, Any]]] = []
    for key, event_type, reading, details in readings:
        score = _number(reading)
        if score is None:
            continue
        active = state.get(key, False)
        if not active and score < _SCORE_WARNING_THRESHOLD:
            state[key] = True
        elif active and score >= _SCORE_REARM_THRESHOLD:
            state[key] = False
        else:
            continue
        events.append(
            (
                event_type,
                {
                    "type": key,
                    "active": state[key],
                    "score": float(score),
                    "threshold": _SCORE_WARNING_THRESHOLD,
                    "rearm_at": _SCORE_REARM_THRESHOLD,
                    **details,
                    "write_actions": False,
                },
            )
        )
    return events


def dew_point_c(air_temp_c: Any, humidity_pct: Any) -> float | None:
    """Room air dew point in °C, or None without plausible paired inputs."""
    temperature = _room_temp(air_temp_c)
    humidity = _number(humidity_pct)
    # 0 % humidity has no defined Magnus logarithm.
    if temperature is None or humidity is None or not 0.0 < humidity <= 100.0:
        return None
    gamma = math.log(humidity / 100.0) + (_DEW_POINT_A * temperature) / (_DEW_POINT_B + temperature)
    return round((_DEW_POINT_B * gamma) / (_DEW_POINT_A - gamma), 2)


def condensation_risk(
    water_temp_c: Any,
    room_temp_c: Any,
    humidity_pct: Any,
    humidity_source: str,
) -> dict[str, Any] | None:
    """Potential risk comparing cooling water (not a surface) with room air."""
    water = _number(water_temp_c)
    if water is None or not _COOLING_WATER_RANGE[0] <= water <= _COOLING_WATER_RANGE[1]:
        return None
    humidity = _number(humidity_pct)
    dew_point = dew_point_c(room_temp_c, humidity)
    if humidity is None or dew_point is None:
        return None
    delta = round(water - dew_point, 3)
    if delta >= _DEW_POINT_MARGIN_K:
        return None
    return {
        "water_temp_c": water,
        "dew_point_c": dew_point,
        "delta_k": delta,
        "margin_k": _DEW_POINT_MARGIN_K,
        "humidity_pct": humidity,
        "humidity_source": humidity_source,
    }


def outdoor_sensor_offset(days: Sequence[tuple[float, float, int, int]]) -> dict[str, Any] | None:
    """Median daily plant-vs-weather outdoor offset, or None below the rule.

    ``days`` holds one prior local day per tuple: plant mean, weather mean
    and matching hourly counts. Days with fewer than
    ``OUTDOOR_MIN_DAY_HOURS`` paired hours cannot represent the day and drop
    out. The offset is the median of the daily deltas (plant − weather) over
    the last 30 days; the finding needs at least 14 qualified days and a
    median of at least 3.0 K in magnitude. Positive means the plant sensor
    reads warmer than the weather source.
    """
    window = [
        (plant_mean, weather_mean)
        for plant_mean, weather_mean, plant_samples, weather_samples in days[-OUTDOOR_OFFSET_WINDOW_DAYS:]
        if plant_samples >= OUTDOOR_MIN_DAY_HOURS and weather_samples >= OUTDOOR_MIN_DAY_HOURS
    ]
    if len(window) < _OUTDOOR_OFFSET_MIN_DAYS:
        return None
    deltas = sorted(plant_mean - weather_mean for plant_mean, weather_mean in window)
    mid = len(deltas) // 2
    median = deltas[mid] if len(deltas) % 2 else (deltas[mid - 1] + deltas[mid]) / 2.0
    if abs(median) < _OUTDOOR_OFFSET_THRESHOLD_K:
        return None
    return {"offset_k": round(median, 2), "days": len(window)}


def capacity_limit_finding(
    day_records: Sequence[tuple[float | None, int, int, float]],
) -> dict[str, Any] | None:
    """Whether a circuit's cold-day undersupply reaches the documented rule.

    ``day_records`` holds one prior local day per tuple: the day's outdoor
    mean (or None), heating samples, samples at least 1 K below the setpoint
    and the accumulated shortfall of those samples. A cold day's mean sits at
    or below 0.0 °C; a day with fewer than ``_SUPPLY_MIN_DAY_SAMPLES`` samples
    cannot qualify. A cold day is undersupplied when at least 60 % of its
    samples sat below the setpoint. The finding needs at least three cold
    days in the 14-day window and at least ``min(2, half the cold days)``
    undersupplied ones — "half" rounds up, so the formula evaluates to two
    undersupplied days for every supported cold-day count; it stays in the
    code so the documented rule and the implementation cannot drift apart.
    """
    window = day_records[-CAPACITY_WINDOW_DAYS:]
    cold_days = 0
    cold_means: list[float] = []
    undersupplied_days = 0
    undersupplied_samples = 0
    undersupplied_shortfall = 0.0
    for outdoor_mean, samples, below, shortfall_sum in window:
        if samples < _SUPPLY_MIN_DAY_SAMPLES or outdoor_mean is None or outdoor_mean > _CAPACITY_COLD_DAY_MAX_C:
            continue
        cold_days += 1
        cold_means.append(outdoor_mean)
        if below / samples >= _CAPACITY_UNDERSUPPLY_SHARE:
            undersupplied_days += 1
            undersupplied_samples += below
            undersupplied_shortfall += shortfall_sum
    if cold_days < _CAPACITY_MIN_COLD_DAYS:
        return None
    required_days = min(2, math.ceil(cold_days / 2))
    if undersupplied_days < required_days or undersupplied_samples <= 0:
        return None
    return {
        "cold_days": cold_days,
        "undersupplied_days": undersupplied_days,
        "required_days": required_days,
        "mean_shortfall_k": round(undersupplied_shortfall / undersupplied_samples, 2),
        "coldest_mean_c": round(min(cold_means), 2),
    }


def forecast_summary(
    *,
    now: datetime,
    weather_hours: list[tuple[datetime, float]],
    price_hours: list[tuple[datetime, float]],
    pv_hours: list[tuple[datetime, float]],
) -> dict[str, Any]:
    """Numeric summary of the cached forecasts for the AI report facts.

    Weather and price figures cover the next 24 hours, the eight-day minimum
    the whole cached outlook, PV the sum of the next 24 hours. A source
    without hours yields ``None`` for each of its figures.
    """
    horizon = now + _FORECAST_HORIZON

    def _stats(values: list[float]) -> tuple[float | None, float | None, float | None]:
        if not values:
            return None, None, None
        return round(min(values), 2), round(max(values), 2), round(sum(values) / len(values), 2)

    def _in_horizon(series: list[tuple[datetime, float]]) -> list[tuple[datetime, float]]:
        return [(at, value) for at, value in series if now <= at <= horizon]

    weather = [value for _at, value in _in_horizon(weather_hours)]
    weather_min, weather_max, weather_mean = _stats(weather)
    price = _in_horizon(price_hours)
    price_min, price_max, price_mean = _stats([value for _at, value in price])
    cheapest = min(price, key=lambda item: item[1], default=None)
    pv = [value for _at, value in _in_horizon(pv_hours)]
    return {
        "weather_24h_min_c": weather_min,
        "weather_24h_max_c": weather_max,
        "weather_24h_mean_c": weather_mean,
        "weather_8d_min_c": round(min(value for _at, value in weather_hours), 2) if weather_hours else None,
        "price_24h_min_eur_per_kwh": price_min,
        "price_24h_max_eur_per_kwh": price_max,
        "price_24h_mean_eur_per_kwh": price_mean,
        "price_cheapest_hour_utc": cheapest[0].astimezone(UTC).hour if cheapest is not None else None,
        "pv_24h_kwh": round(sum(pv), 2) if pv else None,
    }


def _cop_domain(mode_value: Any) -> str:
    """Attribute an operating interval to ``heating``/``dhw`` or all-mode total.

    Only unambiguous modes count per domain: defrost, mixed heating+DHW,
    cooling and unknown modes feed the totals alone, where they cannot bias
    a per-mode COP.
    """
    numeric = _number(mode_value)
    if numeric is None:
        return "total"
    if numeric == HeatPumpStatus.HEATING:
        return "heating"
    if numeric == HeatPumpStatus.WATER:
        return "dhw"
    return "total"


def _parse_hour(value: Any, now: datetime) -> datetime | None:
    """Parse one forecast timestamp: ISO string or hour-of-day int.

    Naive ISO strings are rejected, not silently read as UTC: real feeds
    exist that stamp forecasts in naive local time, and assuming UTC would
    silently shift every series by the UTC offset (same decision as
    ``comfort_advisory.py``).
    """
    if isinstance(value, int) and not isinstance(value, bool):
        hour = now.replace(minute=0, second=0, microsecond=0) + timedelta(hours=value)
        return hour
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(UTC)


def _bucket_hourly_mean(series: list[tuple[datetime, float]]) -> list[tuple[datetime, float]]:
    """Fold sub-hourly samples onto calendar hours by their mean."""
    buckets: dict[datetime, tuple[float, int]] = {}
    for at, value in series:
        hour = at.replace(minute=0, second=0, microsecond=0)
        total, count = buckets.get(hour, (0.0, 0))
        buckets[hour] = (total + value, count + 1)
    return [(hour, total / count) for hour, (total, count) in sorted(buckets.items()) if count]


def _bucket_hourly_kwh(series: list[tuple[datetime, float]]) -> list[tuple[datetime, float]]:
    """Fold sub-hourly period values onto calendar hours as kWh per hour.

    ``series`` holds period-average power in kW (kW over one period equals
    the kWh of that period). Each sample is credited with the shorter of its
    gap to the next sample and one hour, so a 15-minute grid contributes a
    quarter of each kW value instead of a full hour.
    """
    ordered = sorted(dict(series).items())
    if not ordered:
        return []
    hours: dict[datetime, float] = {}
    for index, (at, kw) in enumerate(ordered):
        if index + 1 < len(ordered):
            gap = (ordered[index + 1][0] - at).total_seconds() / 3600.0
        else:
            gap = (at - ordered[index - 1][0]).total_seconds() / 3600.0 if index else 1.0
        remaining = max(0.0, min(gap, 1.0))
        cursor = at
        while remaining > 0:
            hour = cursor.replace(minute=0, second=0, microsecond=0)
            next_hour = hour + timedelta(hours=1)
            duration = min(remaining, (next_hour - cursor).total_seconds() / 3600.0)
            hours[hour] = hours.get(hour, 0.0) + kw * duration
            remaining = max(0.0, remaining - duration)
            cursor = next_hour
    return sorted(hours.items())


def _weather_unit(state: Any) -> str | None:
    """The selected weather entity's disclosed unit, not HA's global default."""
    if state is None or getattr(state, "state", None) in (None, "unknown", "unavailable"):
        return None
    attrs = getattr(state, "attributes", None)
    unit = attrs.get("temperature_unit") if isinstance(attrs, Mapping) else None
    return str(unit) if unit in (UnitOfTemperature.CELSIUS, UnitOfTemperature.FAHRENHEIT) else None


def _forecast_temperature_samples(forecast: Any, now: datetime, unit: str) -> list[tuple[datetime, float]]:
    """Normalize each service forecast temperature once to Celsius."""
    if not isinstance(forecast, list) or unit not in (UnitOfTemperature.CELSIUS, UnitOfTemperature.FAHRENHEIT):
        return []
    temperatures: list[tuple[datetime, float]] = []
    for entry in forecast:
        if not isinstance(entry, Mapping):
            continue
        at = _parse_hour(entry.get("datetime"), now)
        value = _number(entry.get("temperature"))
        if at is not None and value is not None:
            temperatures.append((at, float(TemperatureConverter.convert(value, unit, UnitOfTemperature.CELSIUS))))
    return temperatures


def _weather_horizon(
    temperatures: Sequence[tuple[datetime, float]], now: datetime, horizon: timedelta
) -> list[tuple[datetime, float]]:
    return _bucket_hourly_mean(
        [(at, value) for at, value in temperatures if now - timedelta(hours=1) <= at <= now + horizon]
    )


def parse_hourly_temperatures(
    forecast: Any,
    now: datetime,
    horizon: timedelta = _FORECAST_HORIZON,
    *,
    unit: str = UnitOfTemperature.CELSIUS,
) -> list[tuple[datetime, float]]:
    """Extract hourly Celsius temperatures; fold sub-hourly values by their mean."""
    return _weather_horizon(_forecast_temperature_samples(forecast, now, unit), now, horizon)


def parse_pv_hourly_kwh(
    state: Any, now: datetime, *, horizon: timedelta = _FORECAST_HORIZON, include_zero: bool = False
) -> list[tuple[datetime, float]]:
    """Extract expected hourly PV energy from a forecast sensor.

    Supported shapes: ``detailed_forecast`` (mapping of ISO hour or
    hour-offset to kWh — PVForecast style) and ``forecast``/``forecasts``
    (list with ``pv_estimate*`` in kW per period — Solcast style). Sub-hourly
    grids are folded onto calendar hours with their true period length.
    """
    attributes = getattr(state, "attributes", None)
    if not isinstance(attributes, Mapping):
        return []

    detailed = attributes.get("detailed_forecast")
    if isinstance(detailed, Mapping):
        parsed: dict[datetime, float] = {}
        for key, value in detailed.items():
            at = _parse_hour(key, now)
            kwh = _number(value)
            if (
                at is not None
                and kwh is not None
                and (kwh > 0 or include_zero and kwh == 0)
                and now <= at <= now + horizon
            ):
                hour = at.replace(minute=0, second=0, microsecond=0)
                parsed[hour] = parsed.get(hour, 0.0) + kwh
        return sorted(parsed.items())

    for list_key in ("forecast", "forecasts"):
        entries = attributes.get(list_key)
        if not isinstance(entries, list):
            continue
        parsed_kw: list[tuple[datetime, float]] = []
        for entry in entries:
            if not isinstance(entry, Mapping):
                continue
            at = None
            for time_key in ("datetime", "period_start", "start", "time"):
                at = _parse_hour(entry.get(time_key), now)
                if at is not None:
                    break
            kw = None
            for power_key in ("pv_estimate_kW", "pv_estimate", "power", "power_kw"):
                kw = _number(entry.get(power_key))
                if kw is not None:
                    break
            if (
                at is not None
                and kw is not None
                and (kw > 0 or include_zero and kw == 0)
                and now - timedelta(hours=1) <= at <= now + horizon
            ):
                parsed_kw.append((at, kw))
        return _bucket_hourly_kwh(parsed_kw)
    return []


def _complete_price_hours(
    intervals: list[tuple[datetime, datetime, float]], last_hour: datetime
) -> list[tuple[datetime, float]]:
    """Duration-weighted prices only for hours covered once, without gaps."""
    hour_length = timedelta(hours=1)
    pieces: dict[datetime, list[tuple[datetime, datetime, float]]] = {}
    for start, end, price in intervals:
        # Even a multi-hour explicit tariff cannot expand the forecast horizon.
        end = min(end, last_hour + hour_length)
        while start < end:
            hour = start.replace(minute=0, second=0, microsecond=0)
            stop = min(end, hour + hour_length)
            pieces.setdefault(hour, []).append((start, stop, price))
            start = stop

    complete = []
    for hour, segments in sorted(pieces.items()):
        cursor = hour
        mean = 0.0
        for start, end, price in sorted(segments):
            if start != cursor:
                break  # missing coverage or overlapping tariff intervals
            mean += price * ((end - start) / hour_length)
            cursor = end
        else:
            if cursor == hour + hour_length and math.isfinite(mean):
                complete.append((hour, mean))
    return complete


def parse_price_hourly(state: Any, now: datetime) -> list[tuple[datetime, float]]:
    """Extract fully priced calendar hours in EUR/kWh from a tariff sensor.

    Explicit end/period_end timestamps delimit each price. Legacy start-only
    feeds retain their hourly or inferred minute grid; never extend a slot
    to the next start across a gap. A start-only feed consisting solely of
    on-hour timestamps is necessarily treated as hourly. Use explicit ends
    for mixed/irregular grids. Duplicate starts retain the first price, with
    a valid explicit end from a duplicate preferred to an inferred duration.
    """
    attributes = getattr(state, "attributes", None)
    if not isinstance(attributes, Mapping):
        return []
    now = now.astimezone(UTC)
    unit = attributes.get("unit_of_measurement")
    scale = 0.01 if unit in {"ct/kWh", "c/kWh"} else 1.0
    by_timestamp: dict[datetime, tuple[float, datetime | None]] = {}
    start_only_minutes = 60
    for list_key in ("today", "tomorrow", "data", "prices", "raw_today", "raw_tomorrow"):
        entries = attributes.get(list_key)
        if not isinstance(entries, list):
            continue
        for entry in entries:
            if not isinstance(entry, Mapping):
                continue
            at = None
            for time_key in ("start", "datetime", "period_start", "time"):
                at = _parse_hour(entry.get(time_key), now)
                if at is not None:
                    break
            if at is None:
                continue
            end = None
            if "end" in entry or "period_end" in entry:
                end = _parse_hour(entry.get("end", entry.get("period_end")), now)
                if end is None or end <= at:
                    continue
            else:
                if at.second or at.microsecond:
                    continue  # start-only minute grids need aligned timestamps
                # Infer the grid from all its timestamps, even missing prices
                # and slots outside the requested horizon.
                start_only_minutes = math.gcd(start_only_minutes, at.minute)
            price = None
            for price_key in ("price", "value", "price_eur"):
                price = _number(entry.get(price_key))
                if price is not None:
                    break
            if price is None or not now - timedelta(hours=1) <= at <= now + _FORECAST_HORIZON:
                continue
            first_price, first_end = by_timestamp.setdefault(at, (price * scale, end))
            if first_end is None and end is not None:
                by_timestamp[at] = (first_price, end)
    duration = timedelta(minutes=start_only_minutes)
    last_hour = (now + _FORECAST_HORIZON).replace(minute=0, second=0, microsecond=0)
    return _complete_price_hours(
        [(at, end if end is not None else at + duration, price) for at, (price, end) in by_timestamp.items()],
        last_hour,
    )


def best_window(
    series: list[tuple[datetime, float]],
    *,
    hours: int = _WINDOW_HOURS,
    highest: bool,
    not_before: datetime | None = None,
) -> tuple[datetime, float, float] | None:
    """Best consecutive full-hour window on or after the optional lower bound."""
    ordered = sorted((at, value) for at, value in series if not_before is None or at >= not_before)
    best: tuple[datetime, float, float] | None = None
    for index in range(len(ordered) - hours + 1):
        window = ordered[index : index + hours]
        gaps = [(window[position + 1][0] - window[position][0]).total_seconds() for position in range(hours - 1)]
        if any(gap != 3600.0 for gap in gaps):
            continue  # not consecutive hours
        values = [value for _at, value in window]
        total = sum(values)
        mean = total / hours
        if best is None or (mean > best[1] if highest else mean < best[1]):
            best = (window[0][0], mean, total)
    return best


class AdvisorEngine:
    """Runs the advisor producers; owns anomaly, curve and forecast state."""

    def __init__(
        self,
        hass: HomeAssistant,
        coordinator: Any,
        advisor: PredictiveAdvisor,
        analytics: AdvisorAnalytics,
        *,
        circuits: tuple[str, ...] = ("a",),
        weather_entity: str | None = None,
        pv_forecast_entity: str | None = None,
        price_entity: str | None = None,
        room_temp_entities: Mapping[str, str] | None = None,
    ) -> None:
        self._hass = hass
        self._coordinator = coordinator
        self._advisor = advisor
        self._analytics = analytics
        self._circuits = circuits
        self._room_temp_entities = {
            str(circuit).lower(): str(entity_id)
            for circuit, entity_id in (room_temp_entities or {}).items()
            if str(entity_id).strip()
        }
        self._weather_entity = weather_entity
        self._analytics.bind_outdoor_weather_source(weather_entity)
        self._pv_forecast_entity = pv_forecast_entity
        self._price_entity = price_entity

        self._last_sample_at: datetime | None = None
        self._compressor_on: bool | None = None
        self._cooldown_recorded = True
        self._off_since: datetime | None = None
        self._off_room_temp: float | None = None
        self._off_outdoor_temp: float | None = None
        self._last_producer_run: datetime | None = None

        self.outlook_weather: list[tuple[datetime, float]] = []
        self.outlook_pv: list[tuple[datetime, float]] = []
        self._weather_hours: list[tuple[datetime, float]] = []
        self._pv_hours: list[tuple[datetime, float]] = []
        self._price_hours: list[tuple[datetime, float]] = []
        self._dhw_window: dict[str, Any] | None = None
        self._plan: dict[str, Any] | None = None
        self.curve_observations: dict[str, dict[str, Any]] = {}
        self._curve_recommendations: dict[str, dict[str, Any]] = {}
        self._score_warnings: dict[str, bool] = {}

    # ------------------------------------------------------------------
    # Snapshot feeding (coordinator listener)
    # ------------------------------------------------------------------

    def observe(self, now: datetime | None = None) -> None:
        """Feed analytics from one snapshot and run due sync producers."""
        data = getattr(self._coordinator, "data", None)
        if getattr(self._coordinator, "last_update_success", True) is False:
            # Break the interval and cooling episode across an outage. Reusing
            # cached power here would teach the models from repeated old data.
            self._last_sample_at = None
            self._compressor_on = None
            self._off_since = None
            self._cooldown_recorded = True
            return
        if not isinstance(data, Mapping) or not data:
            return
        current = now if now is not None else _utcnow()
        outdoor = _number(data.get("outdoor_temp"))
        # Outdoor sensor plausibility and the cold-day record: both stores
        # consider connected polls and aggregate distinct hourly observations.
        self._analytics.observe_outdoor_pair(outdoor, self._weather_temperature(current), current)
        self._analytics.observe_supply_outdoor(outdoor, current)
        power = _number(data.get("power_consumption_hp"))
        thermal = select_thermal_power(_number(data.get(key)) for key in THERMAL_POWER_REGISTERS)
        flow = _number(data.get("hp_flow_temp"))
        return_temp = _number(data.get("hp_return_temp"))
        room, _circuit = self._primary_room_temp(data)
        compressor_on = power is not None and power >= _COMPRESSOR_ON_KW

        if compressor_on:
            self._observe_running(current, data, outdoor, power, thermal, flow, return_temp)
            self._cooldown_recorded = False
            self._off_since = None
        else:
            self._observe_idle(current, room, outdoor)

        for value_circuit in self._circuits:
            curve = _number(data.get(f"hc_{value_circuit}_heating_curve"))
            if curve is not None and _CURVE_MIN <= curve <= _CURVE_MAX:
                self._observe_curve(value_circuit, curve, current)
            elif self._analytics.has_curve_history(value_circuit):
                self._curve_recommendations.pop(value_circuit, None)
                self._advisor.retract(f"heating_curve_{value_circuit}_{_day_stamp(current)}")
                continue
            room_temp = self._room_temp_for(value_circuit, data)
            room_setpoint = _number(data.get(heating_target_key(data, value_circuit)))
            if (
                room_temp is not None
                and room_setpoint is not None
                and room_setpoint > 5.0
                and circuit_heats(data, value_circuit)
            ):
                self._analytics.observe_metric(f"room_deviation_{value_circuit}", room_temp - room_setpoint, current)
                self._analytics.observe_supply_sample(value_circuit, room_setpoint - room_temp, current)

        analysis = getattr(self._coordinator, "operation_analysis", None)
        starts = _number(analysis.compressor_starts_today()) if analysis is not None else None
        if starts is not None:
            self._analytics.observe_metric("compressor_starts", starts, current, mode="max", outdoor=outdoor)
        if analysis is not None:
            dhw_today_fn = getattr(analysis, "dhw_minutes_today", None)
            if callable(dhw_today_fn):
                dhw_mins = _number(dhw_today_fn(current))
            else:
                share = _number(analysis.operating_share("dhw"))
                dhw_mins = (share / 100.0 * 1440.0) if share is not None else None
            if dhw_mins is not None and dhw_mins > 0:
                self._analytics.observe_metric("dhw_charge_minutes", dhw_mins, current, mode="max", outdoor=outdoor)

        self._compressor_on = compressor_on
        self._last_sample_at = current
        self._maybe_run_sync_producers(current)

    def _weather_temperature(self, current: datetime) -> float | None:
        """Fresh current conditions expressed in Celsius, not the HA display unit."""
        if not self._weather_entity:
            return None
        state = self._hass.states.get(self._weather_entity)
        unit = _weather_unit(state)
        if unit is None or state is None:
            return None
        reported = getattr(state, "last_reported", None)
        if (
            not isinstance(reported, datetime)
            or reported.tzinfo is None
            or not timedelta(0) <= current - reported <= _WEATHER_MAX_AGE
        ):
            return None
        numeric = _number(state.attributes.get("temperature"))
        if numeric is None:
            return None
        numeric = float(TemperatureConverter.convert(numeric, unit, UnitOfTemperature.CELSIUS))
        low, high = OUTDOOR_TEMP_RANGE
        return numeric if low <= numeric <= high else None

    def _room_temp_for(self, circuit: str, data: Mapping[str, Any]) -> float | None:
        """Room temperature for one circuit: a mapped HA source wins read-only.

        Circuits without a wired room sensor report uninitialized memory on
        the register (#504); an explicitly selected Home Assistant sensor is
        the trustworthy source for the advisor's models. The same
        plausibility range applies to both sources.
        """
        entity_id = self._room_temp_entities.get(circuit)
        if entity_id:
            state = self._hass.states.get(entity_id)
            return _room_temp(room_temperature_celsius(state))
        return _room_temp(data.get(f"hc_{circuit}_room_temp"))

    def _primary_room_temp(self, data: Mapping[str, Any]) -> tuple[float | None, str | None]:
        for circuit in self._circuits:
            room = self._room_temp_for(circuit, data)
            if room is not None:
                return room, circuit
        return None, None

    def _observe_running(
        self,
        current: datetime,
        data: Mapping[str, Any],
        outdoor: float | None,
        power: float | None,
        thermal: float | None,
        flow: float | None,
        return_temp: float | None,
    ) -> None:
        flow_rate = _number(data.get("heat_sink_flow_rate"))
        domain = _cop_domain(data.get("hp_operating_mode"))
        if flow_rate is not None and flow_rate > 0.05:
            self._analytics.observe_metric("heat_sink_flow_rate", flow_rate, current)
            # Like-for-like baselines (#607): DHW charging runs at a fraction
            # of heating flow (6-7 vs 22-32 L/min in the field), so a
            # DHW-heavy day must not drag the day's mean below the multi-day
            # heating median and fire a false anomaly.
            if domain != "total":
                self._analytics.observe_metric(f"heat_sink_flow_rate:{domain}", flow_rate, current)
        if flow is not None and return_temp is not None:
            spread = flow - return_temp
            self._analytics.observe_metric("hp_temperature_spread", spread, current)
            if domain != "total":
                self._analytics.observe_metric(f"hp_temperature_spread:{domain}", spread, current)
        if outdoor is not None and flow is not None and thermal and power:
            hours = 0.0
            if self._last_sample_at is not None and self._compressor_on:
                hours = (current - self._last_sample_at).total_seconds() / 3600.0
            self._analytics.observe_cop_sample(
                outdoor,
                flow,
                thermal,
                power,
                hours,
                domain=_cop_domain(data.get("hp_operating_mode")),
            )
        # DHW, cooling, defrost and mixed modes do not deliver the measured
        # thermal power exclusively to the building (#546).
        if _number(data.get("hp_operating_mode")) != HeatPumpStatus.HEATING:
            return
        heating_circuits = tuple(c for c in self._circuits if self._circuit_is_heating(c, data))
        room = next((t for c in heating_circuits if (t := self._room_temp_for(c, data)) is not None), None)
        if room is not None and outdoor is not None and thermal is not None and thermal > 0.5:
            self._analytics.observe_heating(room - outdoor, thermal, current)
        for circuit in heating_circuits:
            room_temp = self._room_temp_for(circuit, data)
            room_setpoint = _number(data.get(heating_target_key(data, circuit)))
            circuit_flow = _number(data.get(f"hc_{circuit}_flow_temp"))
            if (
                outdoor is not None
                and room_temp is not None
                and room_setpoint is not None
                and abs(room_temp - room_setpoint) <= 0.6
                and circuit_flow is not None
            ):
                self._analytics.observe_flow_pair(outdoor, circuit_flow, current)

    @staticmethod
    def _circuit_is_heating(circuit: str, data: Mapping[str, Any]) -> bool:
        """Require positive circuit evidence; an explicit inactive mode wins."""
        active = data.get(f"hc_{circuit}_active_mode")
        if active is not None:
            return _number(active) == 1
        setpoint = _number(data.get(f"hc_{circuit}_setpoint_flow_temp"))
        return setpoint is not None and setpoint > 0.0

    def _observe_idle(self, current: datetime, room: float | None, outdoor: float | None) -> None:
        """Track compressor-off episodes to estimate thermal inertia."""
        if self._compressor_on is True:
            self._off_since = current
            self._off_room_temp = room
            self._off_outdoor_temp = outdoor
            self._cooldown_recorded = False
            return
        if self._cooldown_recorded or self._off_since is None or self._off_room_temp is None:
            return
        hours = (current - self._off_since).total_seconds() / 3600.0
        if hours < _COOLDOWN_MIN_HOURS or room is None:
            return
        drop = self._off_room_temp - room
        if drop < 0.2:
            self._cooldown_recorded = True
            return
        outdoor_mean = outdoor if outdoor is not None else self._off_outdoor_temp
        delta_t = ((self._off_room_temp + room) / 2.0 - outdoor_mean) if outdoor_mean is not None else None
        if delta_t is None or delta_t < 1.0:
            return
        rate_per_h = drop / hours / delta_t
        heat_loss_kw = (
            self._analytics.heat_loss_w_per_k / 1000.0 if self._analytics.heat_loss_w_per_k is not None else None
        )
        capacity = heat_loss_kw / rate_per_h if heat_loss_kw is not None else None
        self._analytics.observe_cooldown_episode(round(rate_per_h, 4), capacity)
        self._cooldown_recorded = True

    def _maybe_run_sync_producers(self, current: datetime) -> None:
        if self._last_producer_run is not None and current - self._last_producer_run < _PRODUCER_INTERVAL:
            return
        self._last_producer_run = current
        stage = self._advisor.stage
        if stage in ("early_hints", "recommending", "established"):
            self._produce_anomalies(current)
            self._produce_condensation(self._coordinator.data or {}, current)
            self._produce_outdoor_offset(current)
            self._produce_capacity_limits(current)
            self._produce_score_warnings()
        if stage in ("recommending", "established"):
            self._produce_heating_curve(current)

    # ------------------------------------------------------------------
    # Score warnings (health / efficiency events)
    # ------------------------------------------------------------------

    def _produce_score_warnings(self) -> None:
        """Fire the score warning events the current scores call for."""
        for event_type, payload in evaluate_score_warnings(
            self._score_warnings, health=self.health, efficiency=self.efficiency
        ):
            fire_advisor_event(self._hass, event_type, {"device_id": self._advisor.main_device_id(), **payload})

    # ------------------------------------------------------------------
    # Condensation risk producer (cooling)
    # ------------------------------------------------------------------

    @staticmethod
    def _highest_room_dew_point(data: Mapping[str, Any]) -> tuple[str, float, float] | None:
        """Highest observed dew point from same-room pairs; never average humidity.

        No verified room-to-heating-circuit relationship is available. The
        global GLT humidity input is not a paired indoor measurement.
        """
        candidates: list[tuple[float, str, float, float]] = []
        for key, raw in data.items():
            match = _ZONE_ROOM_HUMIDITY_KEY.fullmatch(key) if isinstance(key, str) else None
            if match is None:
                continue
            room = match.group(1)
            temperature = _room_temp(data.get(f"{room}_temp"))
            humidity = _number(raw)
            dew_point = dew_point_c(temperature, humidity)
            if dew_point is not None and temperature is not None and humidity is not None:
                candidates.append((dew_point, room, temperature, humidity))
        if not candidates:
            return None
        _dew_point, room, temperature, humidity = max(candidates)
        return room, temperature, humidity

    def _produce_condensation(self, data: Mapping[str, Any], current: datetime) -> None:
        """Warn of potential plant-wide risk; no surface measurement or control.

        Prefer actual cooling water observations. A colder setpoint alone
        is prospective, not evidence that the water reached that temperature.
        """
        found: dict[str, dict[str, Any]] = {}
        paired_room = self._highest_room_dew_point(data)
        snoozed = self._advisor.is_snoozed(_CONDENSATION_REASON, current)
        if not snoozed and paired_room is not None:
            room, temperature, humidity = paired_room
            for circuit in self._circuits:
                if not circuit_cools(data, circuit):
                    continue
                measured = condensation_risk(data.get(f"hc_{circuit}_flow_temp"), temperature, humidity, "zone_room")
                requested = condensation_risk(
                    data.get(f"hc_{circuit}_setpoint_flow_cooling"), temperature, humidity, "zone_room"
                )
                risk = measured if measured is not None else requested
                if risk is not None:
                    found[circuit] = {**risk, "room": room, "measured": measured is not None}
        stamp = _day_stamp(current)
        quality = self._advisor.usable_fraction
        for circuit, risk in found.items():
            water = risk["water_temp_c"]
            dew_point = risk["dew_point_c"]
            margin = risk["margin_k"]
            measured = risk["measured"]
            source = "Measured cooling flow" if measured else "Requested cooling flow (prospective)"
            delta = risk["delta_k"]
            if delta < 0:
                relation = "below"
            elif delta == 0:
                relation = "at"
            else:
                relation = "less than 1 K above"
            self._advisor.submit(
                Recommendation(
                    id=f"anomaly_condensation_risk_{circuit}_{stamp}",
                    category=RecommendationCategory.ANOMALY,
                    severity=RecommendationSeverity.WARNING,
                    title=f"Potential dew-point risk: {source.lower()} HC {circuit.upper()}",
                    description=(
                        f"{source} {water:.1f} °C is {relation} the highest observed room dew point "
                        f"{dew_point:.1f} °C ({risk['room']}, {risk['humidity_pct']:.0f} % RH). "
                        f"Plant-wide estimate, room-to-circuit assignment unknown. The {margin:.1f} K buffer "
                        "is advisory: water temperature is not a measured surface temperature or condensation detection."
                    ),
                    title_key="anomaly_condensation_risk" if measured else "anomaly_condensation_setpoint_risk",
                    title_values={
                        "circuit": circuit.upper(),
                        "water": f"{water:.1f}",
                        "dew_point": f"{dew_point:.1f}",
                    },
                    current_value=dew_point,
                    recommended_value=round(dew_point + margin, 2),
                    unit="°C",
                    reasons=(_CONDENSATION_REASON,),
                    confidence=clamp_confidence(0.6 * (quality if quality is not None else 1.0)),
                )
            )
        # Retract stale warnings even across UTC day boundaries, without
        # touching unrelated anomalies or implying that unobserved rooms are safe.
        current_ids = {f"anomaly_condensation_risk_{circuit}_{stamp}" for circuit in found}
        for recommendation in self._advisor.active_recommendations:
            if _CONDENSATION_REASON in recommendation.reasons and recommendation.id not in current_ids:
                self._advisor.retract(recommendation.id)

    # ------------------------------------------------------------------
    # Outdoor sensor plausibility producer
    # ------------------------------------------------------------------

    def _produce_outdoor_offset(self, current: datetime) -> None:
        """Flag a plant outdoor sensor that reads off an independent source.

        The comparison is the median of the daily mean deltas between the
        controller's ``outdoor_temp`` register and the configured weather
        entity's current conditions over completed local days. A sun-exposed,
        obstructed or drifting sensor shows up as a persistent offset; a
        single warm afternoon cannot, because the median decides. The weather
        entity is not a reference sensor — its own location and reporting
        bias are unknown — so the finding stays a hint with capped
        confidence and says so in its description. Without a configured
        weather entity the finding is never produced.
        """
        stamp = _day_stamp(current)
        rec_id = f"anomaly_outdoor_sensor_offset_{stamp}"
        finding = None
        if self._weather_entity:
            finding = outdoor_sensor_offset(self._analytics.outdoor_pair_days(current))
        if finding is None or self._advisor.is_snoozed(_OUTDOOR_OFFSET_REASON, current):
            self._advisor.retract(rec_id)
            return
        offset = float(finding["offset_k"])
        days = int(finding["days"])
        quality = self._advisor.usable_fraction
        self._advisor.submit(
            Recommendation(
                id=rec_id,
                category=RecommendationCategory.ANOMALY,
                severity=RecommendationSeverity.HINT,
                title=(f"Outdoor sensor reads {offset:+.2f} K off the weather source over {days} compared days"),
                description=(
                    f"The median daily difference between the controller outdoor sensor and the weather "
                    f"entity {self._weather_entity} is {offset:+.2f} K over {days} compared days "
                    f"(documented threshold {_OUTDOOR_OFFSET_THRESHOLD_K:.1f} K, positive means the plant "
                    "sensor reads warmer). The weather source is not a reference sensor: its own location "
                    "and reporting bias are unknown, so this flags a suspicious reading (sun exposure, "
                    "obstruction, drift) rather than proving a defect. An observation, no control path."
                ),
                title_key="anomaly_outdoor_sensor_offset",
                title_values={"offset": f"{offset:+.2f}", "days": str(days)},
                current_value=round(offset, 2),
                unit="K",
                reasons=(_OUTDOOR_OFFSET_REASON,),
                confidence=clamp_confidence(_OUTDOOR_OFFSET_MAX_CONFIDENCE * (quality if quality is not None else 1.0)),
            )
        )

    # ------------------------------------------------------------------
    # Capacity-limit producer
    # ------------------------------------------------------------------

    def _produce_capacity_limits(self, current: datetime) -> None:
        """Flag circuits that could not hold their room setpoint on cold days.

        A cold day's mean outdoor temperature sits at or below 0.0 °C; a
        circuit is undersupplied on such a day when at least 60 % of its
        heating samples sat at least 1 K below the setpoint it was heating
        to. These controllers expose no max-flow or capacity register the
        advisor could read, so the comparison stays a room-comfort
        observation: hydraulics, insulation, weather, an elevated setpoint or
        a genuine capacity limit can all explain it, and the finding says so.
        """
        stamp = _day_stamp(current)
        quality = self._advisor.usable_fraction
        for circuit in self._circuits:
            rec_id = f"anomaly_capacity_limit_{circuit}_{stamp}"
            finding = None
            if not self._advisor.is_snoozed(_CAPACITY_REASON, current):
                finding = capacity_limit_finding(self._analytics.supply_day_records(circuit, current))
            if finding is None:
                self._advisor.retract(rec_id)
                continue
            cold_days = int(finding["cold_days"])
            undersupplied_days = int(finding["undersupplied_days"])
            shortfall = float(finding["mean_shortfall_k"])
            coldest = float(finding["coldest_mean_c"])
            label = circuit.upper()
            self._advisor.submit(
                Recommendation(
                    id=rec_id,
                    category=RecommendationCategory.ANOMALY,
                    severity=RecommendationSeverity.WARNING,
                    title=(f"HC {label} fell below its room setpoint on {undersupplied_days} of {cold_days} cold days"),
                    description=(
                        f"On {undersupplied_days} of {cold_days} cold days (daily mean outdoor ≤ "
                        f"0.0 °C, last {CAPACITY_WINDOW_DAYS} days) HC {label} sat at least "
                        f"{_CAPACITY_SHORTFALL_K:.0f} K below its heating setpoint for at least "
                        f"{_CAPACITY_UNDERSUPPLY_SHARE:.0%} of the samples; mean shortfall "
                        f"{shortfall:.1f} K, coldest day mean {coldest:.1f} °C. These controllers expose "
                        "no max-flow or capacity register to read; the cause may equally be hydraulics, "
                        "insulation, weather or an elevated setpoint. An observation, not a diagnosis."
                    ),
                    title_key="anomaly_capacity_limit",
                    title_values={
                        "circuit": label,
                        "undersupplied": str(undersupplied_days),
                        "cold_days": str(cold_days),
                    },
                    current_value=round(shortfall, 2),
                    unit="K",
                    reasons=(_CAPACITY_REASON,),
                    confidence=clamp_confidence(
                        min(_CAPACITY_MAX_CONFIDENCE, 0.5 + 0.05 * min(cold_days, 4))
                        * (quality if quality is not None else 1.0)
                    ),
                )
            )

    # ------------------------------------------------------------------
    # Anomaly producer (phase 3)
    # ------------------------------------------------------------------

    def _mode_aware_baseline(self, metric: str, current: datetime) -> DailyBaseline | None:
        """Like-for-like baseline for the day's dominant demand reason.

        The combined metric mixes heating and DHW charging, and the two
        profiles sit far apart, so a DHW-heavy day fired the anomaly without
        a fault (#607). The day's demand-reason mix decides which per-mode
        baseline applies; a mode without an established baseline (or with too
        few of today's samples to be meaningful) stays silent instead of
        comparing against the wrong profile.
        """
        samples = {
            key: self._analytics.metric_today_samples(key, current) for key in (f"{metric}:heating", f"{metric}:dhw")
        }
        dominant = max(samples, key=lambda key: samples[key])
        if samples[dominant] == 0:
            return self._analytics.metric_baseline(metric, current)
        if samples[dominant] < _ANOMALY_MIN_TODAY_SAMPLES:
            return None
        return self._analytics.metric_baseline(dominant, current)

    def _produce_anomalies(self, current: datetime) -> None:
        # key -> (strong, message, reason, baseline_days, threshold_overshoot,
        #         title_key, title_values) — the trailing pair names the
        # localized rendering (advisor_titles); the message stays English.
        found: dict[str, tuple[bool, str, str, int, float, str, dict[str, str]]] = {}
        flow = self._mode_aware_baseline("heat_sink_flow_rate", current)
        if (
            flow is not None
            and flow.z_score is not None
            and flow.z_score <= _FLOW_LOW_Z
            and not flow.is_seasonal_normal
        ):
            mode = flow.key.rsplit(":", 1)[-1]
            mode_label = _FLOW_MODE_LABELS.get(mode, "")
            suffix = f" {mode_label}" if mode_label else ""
            title_key = "anomaly_flow_rate_low" if not mode_label else f"anomaly_flow_rate_low_{mode}"
            percent = flow.deviation_percent if flow.deviation_percent is not None else 0.0
            found["anomaly_flow_rate_low"] = (
                flow.z_score <= 2 * _FLOW_LOW_Z,
                f"Heat-circle flow is {abs(percent):.0f}% below its {flow.days}-day{suffix} baseline",
                "heat_circle_flow_below_baseline",
                flow.days,
                _threshold_overshoot(flow.z_score, _FLOW_LOW_Z),
                title_key,
                {"percent": f"{abs(percent):.0f}", "days": str(flow.days)},
            )
        spread = self._mode_aware_baseline("hp_temperature_spread", current)
        if (
            spread is not None
            and spread.z_score is not None
            and spread.z_score >= _SPREAD_HIGH_Z
            and not spread.is_seasonal_normal
        ):
            delta = spread.today - spread.median if spread.today is not None and spread.median is not None else None
            found["anomaly_spread_high"] = (
                spread.z_score >= 2 * _SPREAD_HIGH_Z,
                f"Flow/return spread is {delta:.1f} K above its baseline"
                if delta is not None
                else "Flow/return spread is above its baseline",
                "spread_above_baseline",
                spread.days,
                _threshold_overshoot(spread.z_score, _SPREAD_HIGH_Z),
                "anomaly_spread_high_k" if delta is not None else "anomaly_spread_high",
                ({"delta": f"{delta:.1f}"} if delta is not None else {}),
            )
        starts = self._analytics.metric_baseline("compressor_starts", current, condition_outdoor=True)
        if (
            starts is not None
            and starts.z_score is not None
            and starts.z_score >= _STARTS_HIGH_Z
            and starts.median >= 4.0
            and not starts.is_seasonal_normal
        ):
            percent = starts.deviation_percent if starts.deviation_percent is not None else 0.0
            found["anomaly_compressor_starts"] = (
                starts.z_score >= 2 * _STARTS_HIGH_Z,
                f"Compressor starts are {percent:.0f}% above the {starts.days}-day baseline",
                "compressor_starts_above_baseline",
                starts.days,
                _threshold_overshoot(starts.z_score, _STARTS_HIGH_Z),
                "anomaly_compressor_starts",
                {"percent": f"{percent:.0f}", "days": str(starts.days)},
            )
        dhw = self._analytics.metric_baseline("dhw_charge_minutes", current, condition_outdoor=True)
        if (
            dhw is not None
            and dhw.z_score is not None
            and dhw.z_score >= _DHW_HIGH_Z
            and dhw.median >= 30.0
            and not dhw.is_seasonal_normal
        ):
            percent = dhw.deviation_percent if dhw.deviation_percent is not None else 0.0
            found["anomaly_dhw_charge_long"] = (
                dhw.z_score >= 2 * _DHW_HIGH_Z,
                f"Hot-water charging takes {percent:.0f}% longer than usual",
                "dhw_charge_time_above_baseline",
                dhw.days,
                _threshold_overshoot(dhw.z_score, _DHW_HIGH_Z),
                "anomaly_dhw_charge_long",
                {"percent": f"{percent:.0f}"},
            )

        # Snoozed reasons (#612) are suppressed: they are neither re-submitted
        # nor allowed to linger, so the retraction below also clears any
        # active recommendation that was snoozed mid-flight.
        found = {key: value for key, value in found.items() if not self._advisor.is_snoozed(value[2], current)}

        stamp = _day_stamp(current)
        quality = self._advisor.usable_fraction
        for key, (strong, message, reason, baseline_days, overshoot, title_key, title_values) in found.items():
            self._advisor.submit(
                Recommendation(
                    id=f"{key}_{stamp}",
                    category=RecommendationCategory.ANOMALY,
                    severity=RecommendationSeverity.WARNING if strong else RecommendationSeverity.HINT,
                    title=message,
                    title_key=title_key,
                    title_values=title_values,
                    reasons=(reason,),
                    # The confidence scales with how far past its threshold the
                    # deviation sits: a borderline finding carries the base
                    # score, a far outlier approaches the cap.
                    confidence=clamp_confidence(
                        (0.5 + 0.05 * min(baseline_days, 8) + 0.15 * overshoot)
                        * (quality if quality is not None else 1.0)
                    ),
                )
            )
        # Withdraw the anomaly recommendations that no longer hold. Findings
        # whose reasons belong to dedicated producers (outdoor sensor offset,
        # capacity limit) manage their own lifecycle in those producers and
        # are not touched here; the condensation ids are covered by ``found``.
        for rec in list(self._advisor.active_recommendations):
            if (
                rec.category is RecommendationCategory.ANOMALY
                and rec.id.rsplit("_", 1)[0] not in found
                and not _PRODUCER_MANAGED_REASONS.intersection(rec.reasons)
            ):
                self._advisor.retract(rec.id)

    # ------------------------------------------------------------------
    # Heating-curve producer (phase 6)
    # ------------------------------------------------------------------

    def _observe_curve(self, circuit: str, curve: float, current: datetime) -> None:
        """Withdraw stale advice on the first readback, even between producer runs."""
        started, days = self._analytics.observe_curve(circuit, curve, current)
        earliest = started + timedelta(days=_CURVE_MIN_DAYS).total_seconds()
        if current.timestamp() >= earliest and days >= _CURVE_MIN_DAYS:
            if self.curve_observations.pop(circuit, None) is not None:
                self._last_producer_run = None
            return
        self.curve_observations[circuit] = {
            "curve": round(curve, 2),
            "started": started,
            "earliest": earliest,
            "days": min(days, _CURVE_MIN_DAYS),
            "required": _CURVE_MIN_DAYS,
        }
        self._curve_recommendations.pop(circuit, None)
        self._advisor.retract(f"heating_curve_{circuit}_{_day_stamp(current)}")

    def _produce_heating_curve(self, current: datetime) -> None:
        data = self._coordinator.data if isinstance(self._coordinator.data, Mapping) else {}
        outdoor = _number(data.get("outdoor_temp"))
        quality = self._advisor.usable_fraction
        recommended_circuits: dict[str, dict[str, Any]] = {}
        for circuit in self._circuits:
            key = f"heating_curve_{circuit}_{_day_stamp(current)}"
            baseline = self._analytics.metric_baseline(f"room_deviation_{circuit}", current)
            curve = _number(data.get(f"hc_{circuit}_heating_curve"))
            active = False
            if (
                circuit not in self.curve_observations
                and baseline is not None
                and baseline.days >= _CURVE_MIN_DAYS
                and curve is not None
                and _CURVE_MIN <= curve <= _CURVE_MAX
            ):
                deviation: float | None = baseline.median
                if deviation is not None and abs(deviation) > _ROOM_TEMP_RANGE[1] - _ROOM_TEMP_RANGE[0]:
                    # Storage from before the plausibility filter (#504) can
                    # hold deviations of hundreds of kelvin; a room and its
                    # setpoint cannot differ by more than the plausibility
                    # span. Skip instead of advising on garbage.
                    deviation = None
                reasons: list[str] = []
                recommended: float | None = None
                if deviation is not None and deviation >= _CURVE_DEVIATION_K:
                    recommended = round(max(_CURVE_MIN, curve - _CURVE_STEP), 2)
                    reasons = ["room_temperature_above_target", f"mean_deviation_{deviation:+.1f}K"]
                elif deviation is not None and deviation <= -_CURVE_DEVIATION_K:
                    recommended = round(min(_CURVE_MAX, curve + _CURVE_STEP), 2)
                    reasons = ["room_temperature_below_target", f"mean_deviation_{deviation:+.1f}K"]
                if recommended is not None and deviation is not None and recommended != curve:
                    optimal = self._analytics.optimal_flow_temp(outdoor) if outdoor is not None else None
                    flow = _number(data.get(f"hc_{circuit}_flow_temp"))
                    if optimal is not None and flow is not None and flow - optimal >= _FLOW_EXCESS_K:
                        reasons.append("flow_temperature_above_estimated_requirement")
                    self._advisor.submit(
                        Recommendation(
                            id=key,
                            category=RecommendationCategory.HEATING_CURVE,
                            severity=RecommendationSeverity.HINT,
                            title=f"Review heating curve HC {circuit.upper()}: {curve:.2f} -> {recommended:.2f}",
                            title_key="advisor_heating_curve_review",
                            title_values={
                                "circuit": circuit.upper(),
                                "curve": f"{curve:.2f}",
                                "recommended": f"{recommended:.2f}",
                            },
                            current_value=curve,
                            recommended_value=recommended,
                            confidence=clamp_confidence(
                                (0.35 + 0.04 * min(baseline.days, 14) + 0.1 * min(abs(deviation), 2.0))
                                * (quality if quality is not None else 1.0)
                            ),
                            reasons=tuple(reasons),
                        )
                    )
                    active = True
                    recommended_circuits[circuit] = {
                        "current": curve,
                        "recommended": recommended,
                        "mean_room_deviation_k": round(deviation, 2),
                        "baseline_days": baseline.days,
                    }
            if not active:
                self._advisor.retract(key)
        self._curve_recommendations = recommended_circuits

    # ------------------------------------------------------------------
    # Forecast refresh (phases 7-9): PV, price, weather
    # ------------------------------------------------------------------

    async def async_refresh_forecasts(self, now: datetime | None = None) -> None:
        """Fetch external forecasts and derive DHW window plus 24 h plan."""
        current = now if now is not None else _utcnow()
        self.outlook_weather = []
        self.outlook_pv = []
        self._weather_hours = await self._fetch_weather_forecast(current)
        self._pv_hours = await self._fetch_pv_forecast(current)
        self._price_hours = self._fetch_price_forecast(current)
        self._compute_dhw_window(current)
        self._compute_plan(current)

    async def _fetch_weather_forecast(self, current: datetime) -> list[tuple[datetime, float]]:
        if not self._weather_entity:
            return []
        unit = _weather_unit(self._hass.states.get(self._weather_entity))
        if unit is None:
            return []
        try:
            async with asyncio.timeout(30):
                result = await self._hass.services.async_call(
                    "weather",
                    "get_forecasts",
                    {"entity_id": self._weather_entity, "type": "hourly"},
                    blocking=True,
                    return_response=True,
                )
        except Exception:
            _LOGGER.debug("IDM advisor weather forecast unavailable", exc_info=True)
            return []
        # A display-unit change while the service was awaited makes the
        # response ambiguous; the next normal refresh can relearn the unit.
        if _weather_unit(self._hass.states.get(self._weather_entity)) != unit:
            return []
        item = result.get(self._weather_entity) if isinstance(result, Mapping) else None
        forecast = item.get("forecast") if isinstance(item, Mapping) else None
        normalized = _forecast_temperature_samples(forecast, current, unit)
        self.outlook_weather = _weather_horizon(normalized, current, timedelta(days=8))
        return _weather_horizon(normalized, current, _FORECAST_HORIZON)

    async def _fetch_pv_forecast(self, current: datetime) -> list[tuple[datetime, float]]:
        if not self._pv_forecast_entity:
            return []
        hourly = await self._fetch_forecast_solar_hourly_kwh(current)
        if hourly is not None:
            return hourly
        state = self._hass.states.get(self._pv_forecast_entity)
        self.outlook_pv = parse_pv_hourly_kwh(state, current, horizon=timedelta(days=8), include_zero=True)
        return parse_pv_hourly_kwh(state, current)

    async def _fetch_forecast_solar_hourly_kwh(self, current: datetime) -> list[tuple[datetime, float]] | None:
        """Hourly PV energy from the core Forecast.Solar integration, if wired.

        The integration's sensors carry no hourly attributes; its
        ``get_forecast`` service (``resolution=hourly``) returns
        ``wh_period`` — watt-hours per hour with aware ISO timestamps. The
        configured entity identifies the config entry through the entity
        registry. None (service missing, entity from another integration,
        any error) falls back to the entity-attribute parsers.
        """
        try:
            from homeassistant.helpers import entity_registry as entity_registry_module

            entity_id = self._pv_forecast_entity
            if not entity_id:
                return None
            registry = entity_registry_module.async_get(self._hass)
            entry = registry.async_get(entity_id) if registry else None
            # ``platform`` carries the integration (verified live on
            # 2026.10: the registry entry of a Forecast.Solar sensor reads
            # platform="forecast_solar" while domain is the entity domain
            # "sensor"). ``domain`` stays as a fallback for stubs.
            platform = getattr(entry, "platform", None) or getattr(entry, "domain", None)
            if entry is None or platform != "forecast_solar" or not entry.config_entry_id:
                return None
            async with asyncio.timeout(30):
                result = await self._hass.services.async_call(
                    "forecast_solar",
                    "get_forecast",
                    {"config_entry": entry.config_entry_id, "resolution": "hourly"},
                    blocking=True,
                    return_response=True,
                )
        except Exception:
            _LOGGER.debug("IDM advisor Forecast.Solar lookup unavailable", exc_info=True)
            return None
        wh_period = result.get("wh_period") if isinstance(result, Mapping) else None
        if not isinstance(wh_period, Mapping):
            return None
        hours: list[tuple[datetime, float]] = []
        outlook: dict[datetime, float] = {}
        for stamp, wh in wh_period.items():
            if not isinstance(wh, (int, float)) or isinstance(wh, bool) or wh < 0:
                continue
            at = _parse_hour(stamp, current) if isinstance(stamp, str) else None
            if at is None:
                continue
            if current <= at <= current + timedelta(days=8):
                hour = at.replace(minute=0, second=0, microsecond=0)
                outlook[hour] = outlook.get(hour, 0) + wh / 1000
            if wh > 0 and current - timedelta(hours=1) <= at <= current + _FORECAST_HORIZON:
                hours.append((at, float(wh) / 1000.0))
        self.outlook_pv = sorted(outlook.items())
        # wh_period holds energies per hour: sum sub-hourly duplicates
        # instead of averaging them.
        buckets: dict[datetime, float] = {}
        for at, kwh in hours:
            hour = at.replace(minute=0, second=0, microsecond=0)
            buckets[hour] = buckets.get(hour, 0.0) + kwh
        return sorted(buckets.items())

    def _fetch_price_forecast(self, current: datetime) -> list[tuple[datetime, float]]:
        if not self._price_entity:
            return []
        return parse_price_hourly(self._hass.states.get(self._price_entity), current)

    def _expected_cop_for_hour(self, at: datetime) -> float | None:
        """Expected COP for a future hour: weather temp + typical flow."""
        temperature = None
        for forecast_at, value in self._weather_hours:
            if forecast_at == at:
                temperature = value
                break
        if temperature is None:
            return None
        expected = self._analytics.expected_cop(temperature, 35.0)
        return expected.cop if expected is not None else None

    def _compute_dhw_window(self, current: datetime) -> None:
        self._dhw_window = None
        if self._advisor.stage not in ("recommending", "established"):
            self._advisor.retract(f"dhw_window_{_day_stamp(current)}")
            return
        quality = self._advisor.usable_fraction
        window: dict[str, Any] | None = None
        if self._pv_hours:
            best = best_window(self._pv_hours, highest=True, not_before=current)
            if best is not None and best[2] >= _PV_WINDOW_MIN_KWH:
                window = {
                    "source": "pv_surplus_forecast",
                    "start": best[0].isoformat(),
                    "hours": _WINDOW_HOURS,
                    "expected_pv_kwh": round(best[2], 2),
                    "forecast_scope": "pv_generation",
                    "surplus_confirmed": False,
                }
        if window is None and self._price_hours:
            # Hot-water charging has its own (lower) COP; prefer the observed
            # DHW COP over the heating-oriented map expectation.
            observed_dhw_cop = self._analytics.observed_cop(domain="dhw")
            valid_dhw_cop = observed_dhw_cop if observed_dhw_cop is not None and observed_dhw_cop > 0 else None
            scored: list[tuple[datetime, float]] = []
            for at, price in self._price_hours:
                expected_cop = self._expected_cop_for_hour(at)
                cop = (
                    valid_dhw_cop
                    if valid_dhw_cop is not None
                    else (expected_cop if expected_cop is not None and expected_cop > 0 else 3.5)
                )
                scored.append((at, price / cop))
            best = best_window(scored, highest=False, not_before=current)
            if best is not None:
                window = {
                    "source": "electricity_price_forecast",
                    "start": best[0].isoformat(),
                    "hours": _WINDOW_HOURS,
                    "heat_cost_eur_per_kwh": round(best[1], 4),
                }
                if observed_dhw_cop is not None:
                    window["assumed_cop"] = observed_dhw_cop
        self._dhw_window = window
        key = f"dhw_window_{_day_stamp(current)}"
        if window is None:
            self._advisor.retract(key)
            return
        start = datetime.fromisoformat(window["start"])
        # The timestamps are UTC; users charge hot water by their wall clock.
        start_local = dt_util.as_local(start)
        end_local = dt_util.as_local(start + timedelta(hours=_WINDOW_HOURS))
        window_text = f"{start_local.strftime('%H:%M')}-{end_local.strftime('%H:%M')}"
        if window["source"] == "pv_surplus_forecast":
            title = f"Consider hot water {window_text}: forecast PV generation {window['expected_pv_kwh']} kWh; surplus unconfirmed"
            title_key = "advisor_dhw_window_pv"
            title_values = {"window": window_text, "pv_kwh": str(window["expected_pv_kwh"])}
            reasons = ("pv_forecast_surplus_window",)
        else:
            title = f"Consider hot water {window_text}: lowest estimated heat cost {window['heat_cost_eur_per_kwh']:.3f} €/kWh"
            title_key = "advisor_dhw_window_price"
            title_values = {
                "window": window_text,
                "heat_cost": f"{window['heat_cost_eur_per_kwh']:.3f}",
            }
            reasons = ("electricity_price_and_expected_cop",)
        self._advisor.submit(
            Recommendation(
                id=key,
                category=RecommendationCategory.DHW,
                severity=RecommendationSeverity.INFO,
                title=title,
                title_key=title_key,
                title_values=title_values,
                recommended_value=window_text,
                confidence=clamp_confidence(0.55 * (quality if quality is not None else 1.0) + 0.25),
                reasons=reasons,
            )
        )

    def _compute_plan(self, current: datetime) -> None:
        plan: dict[str, Any] = {}
        hour = current.replace(minute=0, second=0, microsecond=0)
        heat_loss = self._analytics.heat_loss_w_per_k
        data = self._coordinator.data if isinstance(self._coordinator.data, Mapping) else {}
        room, _circuit = self._primary_room_temp(data)
        if heat_loss is not None and self._weather_hours:
            indoor = room if room is not None else 21.0
            # A few hours or duplicate timestamps are not a 24-hour forecast.
            # Require a contiguous grid near now; warm hours cannot cancel
            # the positive heating demand of colder hours.
            weather = sorted(
                {
                    at: temperature
                    for at, temperature in self._weather_hours
                    if hour <= at < hour + timedelta(hours=25)
                }.items()
            )[:24]
            if (
                len(weather) == 24
                and weather[0][0] <= hour + timedelta(hours=1)
                and all(after[0] - before[0] == timedelta(hours=1) for before, after in pairwise(weather))
            ):
                plan["predicted_heat_demand_kwh"] = round(
                    heat_loss / 1000.0 * sum(max(0.0, indoor - temperature) for _at, temperature in weather), 1
                )
        if self._pv_hours:
            plan["expected_pv_kwh"] = round(
                sum(value for at, value in self._pv_hours if hour <= at < hour + timedelta(hours=24)), 2
            )
        if self._price_hours:
            expensive = best_window(self._price_hours, highest=True, not_before=current)
            if expensive is not None:
                plan["expensive_hours"] = {
                    "start": expensive[0].isoformat(),
                    "hours": _WINDOW_HOURS,
                    "mean_price_eur_per_kwh": round(expensive[1], 4),
                }
        if self._dhw_window is not None and "expensive_hours" in plan:
            dhw_start = datetime.fromisoformat(self._dhw_window["start"])
            dhw_hours = int(self._dhw_window.get("hours", _WINDOW_HOURS))
            dhw_end = dhw_start + timedelta(hours=dhw_hours)
            avoid_start = datetime.fromisoformat(plan["expensive_hours"]["start"])
            avoid_end = avoid_start + timedelta(hours=plan["expensive_hours"]["hours"])
            if max(avoid_start, dhw_start) < min(avoid_end, dhw_end):
                plan["dhw_window_conflicts_with_expensive_hours"] = True
                plan_quality = self._advisor.usable_fraction
                self._advisor.submit(
                    Recommendation(
                        id=f"plan_{_day_stamp(current)}",
                        category=RecommendationCategory.ELECTRICITY_PRICE,
                        severity=RecommendationSeverity.WARNING,
                        title="Recommended hot-water window overlaps the most expensive hours",
                        title_key="advisor_dhw_window_conflict",
                        reasons=("dhw_window_inside_expensive_hours",),
                        confidence=clamp_confidence(0.6 * (plan_quality if plan_quality is not None else 1.0) + 0.2),
                    )
                )
            else:
                self._advisor.retract(f"plan_{_day_stamp(current)}")
        else:
            self._advisor.retract(f"plan_{_day_stamp(current)}")
        self._plan = plan or None

    # ------------------------------------------------------------------
    # Derived scores for entities
    # ------------------------------------------------------------------

    @property
    def circuits(self) -> tuple[str, ...]:
        return self._circuits

    @property
    def analytics(self) -> AdvisorAnalytics:
        return self._analytics

    @property
    def demand_reason_label(self) -> str | None:
        """Human-readable web demand reason when the web supplement has one."""
        supplement = getattr(self._coordinator, "web_supplement", None)
        detail = getattr(supplement, "demand_reason", None)
        if detail is None:
            return None
        from .web_demand_reason import demand_reason_label

        return demand_reason_label(detail)

    @property
    def anomaly_findings(self) -> list[dict[str, Any]]:
        """Active anomaly recommendations as compact findings."""
        return [
            {
                "id": rec.id,
                "severity": str(rec.severity),
                "title": rec.title,
                "confidence": rec.confidence,
            }
            for rec in self._advisor.active_recommendations
            if rec.category is RecommendationCategory.ANOMALY
        ]

    @property
    def anomaly_active(self) -> bool:
        return bool(self.anomaly_findings)

    @property
    def health(self) -> dict[str, Any]:
        """Health components with a documented composition (spec section 11).

        Each domain scores 100 minus 30 per warning or 12 per hint finding;
        the overall score is the mean of the available domains and is only
        published when at least two domains have data. Findings are matched
        by their stable machine reason codes, never by title wording.
        """
        by_reason = {
            reason: (30.0 if rec.severity is RecommendationSeverity.WARNING else 12.0)
            for rec in self._advisor.active_recommendations
            if rec.category is RecommendationCategory.ANOMALY
            for reason in rec.reasons
        }
        components: dict[str, Any] = {}
        if self._analytics.metric_baseline("heat_sink_flow_rate") is not None:
            penalty = by_reason.get("heat_circle_flow_below_baseline", 0.0) + by_reason.get(
                "spread_above_baseline", 0.0
            )
            components["hydraulics"] = round(max(0.0, 100.0 - penalty), 0)
        if self._analytics.metric_baseline("compressor_starts") is not None:
            penalty = by_reason.get("compressor_starts_above_baseline", 0.0)
            components["compressor"] = round(max(0.0, 100.0 - penalty), 0)
        if self._analytics.metric_baseline("dhw_charge_minutes") is not None:
            penalty = by_reason.get("dhw_charge_time_above_baseline", 0.0)
            components["dhw"] = round(max(0.0, 100.0 - penalty), 0)
        efficiency = self.efficiency
        if (
            efficiency["expected_cop"] is not None
            and efficiency["expected_cop"] > 0
            and efficiency["observed_cop"] is not None
        ):
            ratio = efficiency["observed_cop"] / efficiency["expected_cop"]
            components["efficiency"] = round(max(0.0, min(100.0, 100.0 - max(0.0, (1.0 - ratio)) * 200.0)), 0)
        score = round(sum(components.values()) / len(components)) if len(components) >= 2 else None
        return {"score": score, "components": components, "write_actions": False}

    @property
    def efficiency(self) -> dict[str, Any]:
        """Current operating point vs. the learned COP map (phase 4).

        The observed side evaluates only pure heating intervals when the
        per-domain statistics exist (an all-mode COP contains the lower DHW
        cycles and would show a persistent negative deviation proportional
        to the hot-water share, independent of machine health). The 7-day
        COPs of both domains are published alongside for diagnostics.
        """
        data = self._coordinator.data if isinstance(self._coordinator.data, Mapping) else {}
        outdoor = _number(data.get("outdoor_temp"))
        flow = _number(data.get("hp_flow_temp"))
        expected = self._analytics.expected_cop(outdoor, flow) if outdoor is not None and flow is not None else None
        observed_heating = self._analytics.observed_cop(domain="heating")
        observed_dhw = self._analytics.observed_cop(domain="dhw")
        observed = observed_heating if observed_heating is not None else self._analytics.observed_cop()
        deviation = (
            round((observed - expected.cop) / expected.cop * 100.0, 1)
            if expected is not None and observed is not None and expected.cop > 0
            else None
        )
        score = None
        if expected is not None and observed is not None and expected.cop > 0:
            ratio = observed / expected.cop
            # round() without digits yields an int: the efficiency sensor
            # publishes only int scores, and a float here kept the sensor
            # unavailable on real plants even with a computed score (found
            # live on the reference plant, b10).
            score = round(max(0.0, min(100.0, 100.0 - max(0.0, 1.0 - ratio) * 200.0)))
        return {
            "expected_cop": expected.cop if expected is not None else None,
            "expected_cop_hours": expected.hours if expected is not None else None,
            "observed_cop": observed,
            "observed_cop_heating_7d": observed_heating,
            "observed_cop_dhw_7d": observed_dhw,
            "deviation_percent": deviation,
            "score": score,
            "write_actions": False,
        }

    @property
    def dhw_window(self) -> dict[str, Any] | None:
        return self._dhw_window

    @property
    def plan(self) -> dict[str, Any] | None:
        return self._plan

    @property
    def curve_recommendations(self) -> dict[str, dict[str, Any]]:
        return getattr(self, "_curve_recommendations", {})

    def comfort_reading(self) -> tuple[float | None, float | None]:
        """Actual room sensor and normal heating reference, with no synthetic fallback."""
        data = self._coordinator.data or {}
        room, circuit = self._primary_room_temp(data)
        if not circuit or not circuit_heats(data, circuit):
            return room, None
        target = _number(data.get(heating_target_key(data, circuit)))
        return room, target if target is not None and 5 <= target <= 35 else None

    def planning_parameters(self) -> tuple[float | None, float, float | None]:
        """Share the 24-hour plan's indoor assumption and heating-only COP."""
        room, _ = self._primary_room_temp(self._coordinator.data or {})
        return (
            self._analytics.heat_loss_w_per_k,
            room if room is not None else 21.0,
            self._analytics.observed_cop(domain="heating"),
        )

    @property
    def weather_hours(self) -> list[tuple[datetime, float]]:
        return self._weather_hours

    @property
    def pv_hours(self) -> list[tuple[datetime, float]]:
        return self._pv_hours

    @property
    def price_hours(self) -> list[tuple[datetime, float]]:
        return self._price_hours

    def forecast_summary(self, now: datetime | None = None) -> dict[str, Any]:
        """Numeric summary of the cached forecasts (see :func:`forecast_summary`)."""
        return forecast_summary(
            now=now if now is not None else _utcnow(),
            weather_hours=self.outlook_weather or self._weather_hours,
            price_hours=self._price_hours,
            pv_hours=self._pv_hours,
        )


async def advisor_forecast_loop(engine: AdvisorEngine, interval_seconds: float) -> None:
    """Refresh external forecasts periodically; one loop per config entry."""
    while True:
        try:
            await engine.async_refresh_forecasts()
        except Exception:  # pragma: no cover - defensive: the loop must survive
            _LOGGER.debug("IDM advisor forecast refresh failed", exc_info=True)
        await asyncio.sleep(interval_seconds)
