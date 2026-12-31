"""Pure, read-only heat pump diagnostics and efficiency insights.

Provides six lightweight analyses built strictly from already-observed plant
snapshots (no extra Modbus reads, no background tasks, no write paths):

1. Defrost & icing monitor
2. Immersion heater cost & cause tracker
3. Hydraulic balance detector
4. Bivalence point & grid-lockout (§14a / EVU) check
5. Domestic hot water (DHW) comfort & standby-loss check
6. Weather & PV passive preheat outlook
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class InsightResult:
    """Uniform read-only diagnostic result."""

    key: str
    group: str
    status: str  # "ok", "hint", "warning", "unknown"
    summary: str
    metrics: dict[str, Any]
    first_check: str | None = None


def analyze_defrost_cycles(
    *,
    outdoor_temp_c: float | None,
    defrost_count: int | None,
    avg_defrost_minutes: float | None = None,
    observed_defrost_minutes: float | None = None,
    window: str = "24h",
) -> InsightResult:
    """Evaluate whether defrost frequency or duration looks elevated.

    ``window`` names the period ``defrost_count`` covers ("today" or "24h").
    ``observed_defrost_minutes`` is a total, not a completed-cycle average;
    it must never participate in the per-cycle duration threshold.
    """
    metrics = {
        "outdoor_temp_c": outdoor_temp_c,
        "defrost_count": defrost_count,
        "defrost_window": window,
        "avg_defrost_minutes": avg_defrost_minutes,
        "observed_defrost_minutes": observed_defrost_minutes,
    }
    if outdoor_temp_c is None or defrost_count is None:
        return InsightResult("defrost_monitor", "operation", "unknown", "Insufficient defrost data.", metrics)
    if outdoor_temp_c <= 5.0 and (
        defrost_count >= 12 or (avg_defrost_minutes is not None and avg_defrost_minutes >= 12.0)
    ):
        return InsightResult(
            "defrost_monitor",
            "operation",
            "warning",
            "Frequent or long defrost cycles detected.",
            metrics,
            first_check="Check evaporator airflow, leaves/snow blockage, and minimum flow rate.",
        )
    if outdoor_temp_c <= 5.0 and defrost_count >= 7:
        return InsightResult(
            "defrost_monitor",
            "operation",
            "hint",
            "Slightly elevated defrost activity in humid-cold conditions.",
            metrics,
        )
    summary = (
        "No defrost-frequency warning in the observed conditions; completed-cycle duration is unavailable."
        if avg_defrost_minutes is None
        else "Defrost activity is within normal bounds."
    )
    return InsightResult("defrost_monitor", "operation", "ok", summary, metrics)


def analyze_immersion_heater(
    *,
    heater_kwh: float | None,
    total_elec_kwh: float | None,
    electricity_price_eur_kwh: float | None = None,
    assumed_hp_cop: float = 3.0,
    cause: str = "unknown",
) -> InsightResult:
    """Estimate immersion heater share and extra cost vs. compressor operation."""
    if heater_kwh is None or total_elec_kwh is None or total_elec_kwh <= 0:
        return InsightResult(
            "immersion_heater_tracker",
            "energy",
            "unknown",
            "Insufficient heater or total energy data.",
            {"heater_kwh": heater_kwh, "total_elec_kwh": total_elec_kwh, "cause": cause},
        )
    share_percent = round(max(0.0, heater_kwh) / total_elec_kwh * 100.0, 1)
    extra_cost_eur: float | None = None
    if electricity_price_eur_kwh is not None and assumed_hp_cop > 1.0:
        # Compare direct electric heating (COP=1) against compressor heating.
        saved_kwh_if_hp = heater_kwh * (1.0 - 1.0 / assumed_hp_cop)
        extra_cost_eur = round(saved_kwh_if_hp * electricity_price_eur_kwh, 2)
    metrics = {
        "heater_kwh": round(heater_kwh, 2),
        "total_elec_kwh": round(total_elec_kwh, 2),
        "share_percent": share_percent,
        "extra_cost_eur": extra_cost_eur,
        "cause": cause,
    }
    if share_percent >= 10.0:
        return InsightResult(
            "immersion_heater_tracker",
            "energy",
            "warning",
            "High immersion heater share detected.",
            metrics,
            first_check="Verify bivalence temperature, legionella schedule, and fault history.",
        )
    if share_percent >= 3.0:
        return InsightResult(
            "immersion_heater_tracker",
            "energy",
            "hint",
            "Moderate immersion heater usage observed.",
            metrics,
        )
    return InsightResult("immersion_heater_tracker", "energy", "ok", "Immersion heater share is low.", metrics)


def analyze_hydraulic_balance(
    *,
    flow_temp_c: float | None,
    return_temp_c: float | None,
    compressor_running: bool | None = None,
    lagging_rooms: list[str] | None = None,
) -> InsightResult:
    """Detect flow/return spread anomalies indicative of hydraulic issues."""
    if flow_temp_c is None or return_temp_c is None or compressor_running is not True:
        return InsightResult(
            "hydraulic_balance",
            "heating",
            "unknown",
            "Need active heating with flow and return temperatures.",
            {"flow_temp_c": flow_temp_c, "return_temp_c": return_temp_c},
        )
    spread_k = round(flow_temp_c - return_temp_c, 2)
    rooms = list(lagging_rooms or [])
    metrics = {"flow_temp_c": flow_temp_c, "return_temp_c": return_temp_c, "spread_k": spread_k, "lagging_rooms": rooms}
    if spread_k < 0.0:
        return InsightResult(
            "hydraulic_balance",
            "heating",
            "unknown",
            "Reversed temperature spread is not a steady heating observation.",
            metrics,
        )
    if spread_k < 2.0:
        return InsightResult(
            "hydraulic_balance",
            "heating",
            "warning",
            "Very small flow/return spread indicates possible short-circuit or high pump speed.",
            metrics,
            first_check="Check bypass valve, circulation pump setting, and room valve balance.",
        )
    if spread_k > 8.0 or rooms:
        return InsightResult(
            "hydraulic_balance",
            "heating",
            "hint",
            "Large spread or lagging rooms suggest hydraulic balancing potential.",
            metrics,
            first_check="Check flow rate, filters, and balancing valves of lagging rooms.",
        )
    return InsightResult("hydraulic_balance", "heating", "ok", "Flow/return spread looks balanced.", metrics)


def analyze_bivalence_and_lockout(
    *,
    outdoor_temp_c: float | None,
    bivalence_temp_c: float | None,
    room_drop_during_lockout_k: float | None = None,
) -> InsightResult:
    """Assess proximity to the bivalence point and room cooldown during grid lockouts."""
    metrics = {
        "outdoor_temp_c": outdoor_temp_c,
        "bivalence_temp_c": bivalence_temp_c,
        "room_drop_during_lockout_k": room_drop_during_lockout_k,
    }
    if outdoor_temp_c is None and room_drop_during_lockout_k is None:
        return InsightResult("bivalence_lockout", "operation", "unknown", "No bivalence or lockout data.", metrics)
    if room_drop_during_lockout_k is not None and room_drop_during_lockout_k >= 1.5:
        return InsightResult(
            "bivalence_lockout",
            "operation",
            "warning",
            "Noticeable indoor temperature drop during grid lockout.",
            metrics,
            first_check="Consider slight preheating before scheduled lockout windows.",
        )
    if outdoor_temp_c is None or bivalence_temp_c is None:
        return InsightResult(
            "bivalence_lockout",
            "operation",
            "unknown",
            "Bivalence point and outdoor temperature are both needed for the comparison.",
            metrics,
        )
    if outdoor_temp_c <= bivalence_temp_c:
        return InsightResult(
            "bivalence_lockout",
            "operation",
            "hint",
            "Outdoor temperature is at or below the configured bivalence point.",
            metrics,
        )
    return InsightResult(
        "bivalence_lockout", "operation", "ok", "Outdoor temperature is above the configured bivalence point.", metrics
    )


def analyze_dhw_hygiene_and_loss(
    *,
    dhw_setpoint_c: float | None,
    overnight_drop_k: float | None = None,
    avg_charge_minutes: float | None = None,
    current_charge_minutes: float | None = None,
) -> InsightResult:
    """Evaluate DHW setpoint efficiency, standby losses, and charging duration."""
    metrics = {
        "dhw_setpoint_c": dhw_setpoint_c,
        "overnight_drop_k": overnight_drop_k,
        "avg_charge_minutes": avg_charge_minutes,
        "current_charge_minutes": current_charge_minutes,
    }
    if dhw_setpoint_c is None and overnight_drop_k is None:
        return InsightResult("dhw_comfort_loss", "dhw", "unknown", "Insufficient DHW telemetry.", metrics)
    if overnight_drop_k is not None and overnight_drop_k >= 6.0:
        return InsightResult(
            "dhw_comfort_loss",
            "dhw",
            "warning",
            "High overnight DHW temperature loss suggests circulation or insulation losses.",
            metrics,
            first_check="Check DHW circulation schedule and pipe insulation.",
        )
    if dhw_setpoint_c is not None and dhw_setpoint_c >= 55.0:
        return InsightResult(
            "dhw_comfort_loss",
            "dhw",
            "hint",
            "DHW setpoint is relatively high and may reduce seasonal COP.",
            metrics,
        )
    if dhw_setpoint_c is None or overnight_drop_k is None:
        return InsightResult(
            "dhw_comfort_loss",
            "dhw",
            "unknown",
            "A setpoint and overnight temperature drop are needed to assess both DHW checks.",
            metrics,
        )
    return InsightResult("dhw_comfort_loss", "dhw", "ok", "DHW setpoint and standby losses look efficient.", metrics)


def analyze_passive_preheat_outlook(
    *,
    current_outdoor_c: float | None,
    forecast_min_outdoor_c: float | None,
    pv_forecast_kwh: float | None = None,
) -> InsightResult:
    """Recommend passive preheating when a cold snap follows a mild or sunny window."""
    metrics = {
        "current_outdoor_c": current_outdoor_c,
        "forecast_min_outdoor_c": forecast_min_outdoor_c,
        "pv_forecast_kwh": pv_forecast_kwh,
    }
    if current_outdoor_c is None or forecast_min_outdoor_c is None:
        return InsightResult("preheat_outlook", "advisor", "unknown", "Weather forecast data unavailable.", metrics)
    temp_drop_k = round(current_outdoor_c - forecast_min_outdoor_c, 1)
    metrics["temp_drop_k"] = temp_drop_k
    has_pv = pv_forecast_kwh is not None and pv_forecast_kwh >= 3.0
    if temp_drop_k >= 5.0 and has_pv:
        return InsightResult(
            "preheat_outlook",
            "advisor",
            "hint",
            "Cold drop expected after sunny window; shifting DHW/heating forward may improve efficiency.",
            metrics,
        )
    if temp_drop_k >= 8.0:
        return InsightResult(
            "preheat_outlook",
            "advisor",
            "hint",
            "Sharp temperature drop expected; mild preheating could reduce night-time peak load.",
            metrics,
        )
    return InsightResult("preheat_outlook", "advisor", "ok", "No special preheating window detected.", metrics)


def build_insights(source: dict[str, Any]) -> list[InsightResult]:
    """Run all six analyses over already-collected values; a missing value yields "unknown".

    ``source`` carries the measured inputs by the keyword names of the analyses. Nothing is
    read from the plant here: the caller passes what its snapshot, operation analysis and
    energy ledger already hold.
    """

    def number(key: str) -> float | None:
        item = source.get(key)
        if isinstance(item, bool) or not isinstance(item, (int, float)):
            return None
        return float(item) if math.isfinite(item) else None

    def count(key: str) -> int | None:
        item = number(key)
        return int(item) if item is not None else None

    running = source.get("compressor_running")
    return [
        analyze_defrost_cycles(
            outdoor_temp_c=number("outdoor_temp_c"),
            defrost_count=count("defrost_count"),
            avg_defrost_minutes=number("avg_defrost_minutes"),
            observed_defrost_minutes=number("observed_defrost_minutes"),
            window="today",
        ),
        analyze_immersion_heater(
            heater_kwh=number("heater_kwh"),
            total_elec_kwh=number("total_elec_kwh"),
            cause=str(source.get("heater_cause") or "unknown"),
        ),
        analyze_hydraulic_balance(
            flow_temp_c=number("flow_temp_c"),
            return_temp_c=number("return_temp_c"),
            compressor_running=running is True and source.get("heating_mode") is True,
        ),
        analyze_bivalence_and_lockout(
            outdoor_temp_c=number("outdoor_temp_c"),
            bivalence_temp_c=number("bivalence_temp_c"),
            room_drop_during_lockout_k=number("room_drop_during_lockout_k"),
        ),
        analyze_dhw_hygiene_and_loss(
            dhw_setpoint_c=number("dhw_setpoint_c"),
            overnight_drop_k=number("overnight_drop_k"),
            avg_charge_minutes=number("avg_charge_minutes"),
            current_charge_minutes=number("current_charge_minutes"),
        ),
        analyze_passive_preheat_outlook(
            current_outdoor_c=number("outdoor_temp_c"),
            forecast_min_outdoor_c=number("forecast_min_outdoor_c"),
            pv_forecast_kwh=number("pv_forecast_kwh"),
        ),
    ]


def insight_payload(results: list[InsightResult]) -> list[dict[str, Any]]:
    """Convert results into the JSON-safe shape stored with a report."""
    return [asdict(result) for result in results]


__all__ = [
    "InsightResult",
    "analyze_bivalence_and_lockout",
    "analyze_defrost_cycles",
    "analyze_dhw_hygiene_and_loss",
    "analyze_hydraulic_balance",
    "analyze_immersion_heater",
    "analyze_passive_preheat_outlook",
    "build_insights",
    "insight_payload",
]
