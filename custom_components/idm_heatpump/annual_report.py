"""Read-only plant summary report for the ``generate_plant_report`` service.

The report aggregates what the integration has *observed locally*: the
persistent energy/COP statistics and the restart-safe operation analysis.
Both trackers start counting when their feature is enabled, so the report is
a plant summary for that observation period — it is not a calendar year and
never invents a year boundary the integration did not record.
"""

from __future__ import annotations

import math
from datetime import UTC, datetime
from typing import Any

_OPERATING_SHARE_NAMES: tuple[str, ...] = ("heating", "dhw", "cooling", "defrost")


def _rounded(value: Any, digits: int = 2) -> float | None:
    """Return a finite float rounded, or None for missing values."""
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(number) or number in (float("inf"), float("-inf")):
        return None
    return round(number, digits)


def _degree_days_value(degree_days: Any) -> float | None:
    """The degree-day figure of a ledger DegreeDays result."""
    value = getattr(degree_days, "degree_days", None)
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _heat_per_degree_day_value(degree_days: Any) -> float | None:
    """The specific heat of a ledger DegreeDays result."""
    value = getattr(degree_days, "heat_per_degree_day", None)
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _render_markdown(energy: dict[str, Any], operation: dict[str, Any]) -> str:
    """Render a short, human-readable Markdown summary."""
    lines = ["# IDM heat pump summary", ""]
    lines.append("Observed locally since the energy and operation trackers were enabled.")
    lines.append("This is not a calendar year: the integration reports only what it recorded.")
    lines.append("")

    lines.append("## Energy")
    if energy:
        if (value := energy.get("electrical_kwh_total")) is not None:
            lines.append(f"- Electrical: {value} kWh")
        if (value := energy.get("thermal_kwh_total")) is not None:
            lines.append(f"- Thermal: {value} kWh")
        if (value := energy.get("cop_total")) is not None:
            lines.append(f"- Overall COP: {value}")
        if (value := energy.get("cop_heating_total")) is not None:
            lines.append(f"- Heating COP: {value}")
        if (value := energy.get("cop_dhw_total")) is not None:
            lines.append(f"- Hot-water COP: {value}")
        if (value := energy.get("carnot_factor_season")) is not None:
            lines.append(f"- Carnot efficiency factor (season): {value} %")
        if (value := energy.get("degree_days_season")) is not None:
            lines.append(f"- Heating degree days (season): {value}")
        if (value := energy.get("heat_per_degree_day_season")) is not None:
            lines.append(f"- Heat per heating degree day (season): {value} kWh/K")
        if (reference := energy.get("reference_heater")) is not None:
            lines.append(f"- Estimated gas or oil heater cost (season): {reference['cost_eur']} EUR")
            if reference.get("savings_eur") is not None:
                lines.append(f"- Estimated saving against that heater (season): {reference['savings_eur']} EUR")
            if reference.get("co2_savings_kg") is not None:
                lines.append(f"- Estimated CO₂ saved against that heater (season): {reference['co2_savings_kg']} kg")
        if (value := energy.get("cost_eur_total")) is not None:
            lines.append(f"- Estimated cost: {value} EUR")
        if (value := energy.get("co2_kg_total")) is not None:
            lines.append(f"- Estimated CO₂: {value} kg")
    else:
        lines.append("No energy statistics recorded yet.")
    lines.append("")

    lines.append("## Operation")
    if operation:
        if (value := operation.get("compressor_starts_recorded")) is not None:
            lines.append(f"- Compressor starts recorded: {value}")
        if (value := operation.get("defrost_starts_recorded")) is not None:
            lines.append(f"- Defrost cycles recorded: {value}")
        if (value := operation.get("average_cycle_minutes")) is not None:
            lines.append(f"- Average cycle: {value} min")
        shares = operation.get("operating_share_percent") or {}
        if shares:
            rendered = ", ".join(
                f"{name} {shares[name]} %" for name in _OPERATING_SHARE_NAMES if shares.get(name) is not None
            )
            if rendered:
                lines.append(f"- Operating share: {rendered}")
    else:
        lines.append("No operating analysis recorded yet.")
    lines.append("")

    lines.append("Read-only report; the heat pump was never written to.")
    return "\n".join(lines)


def build_plant_report(coordinator: Any) -> dict[str, Any]:
    """Compose the plant summary from the coordinator's persistent trackers."""
    statistics = getattr(coordinator, "energy_statistics", None)
    analysis = getattr(coordinator, "operation_analysis", None)

    energy: dict[str, Any] = {}
    if statistics is not None:
        energy = {
            "electrical_kwh_total": _rounded(statistics.total_electrical_kwh),
            "thermal_kwh_total": _rounded(statistics.total_thermal_kwh),
            "electrical_kwh_month": _rounded(statistics.month_electrical_kwh),
            "thermal_kwh_month": _rounded(statistics.month_thermal_kwh),
            "electrical_kwh_today": _rounded(statistics.today_electrical_kwh),
            "thermal_kwh_today": _rounded(statistics.today_thermal_kwh),
            "heating_electrical_kwh_total": _rounded(statistics.heating_electrical_kwh),
            "heating_thermal_kwh_total": _rounded(statistics.heating_thermal_kwh),
            "dhw_electrical_kwh_total": _rounded(statistics.dhw_electrical_kwh),
            "dhw_thermal_kwh_total": _rounded(statistics.dhw_thermal_kwh),
            "cop_total": statistics.total_cop,
            "cop_heating_total": statistics.heating_cop_total,
            "cop_dhw_total": statistics.dhw_cop_total,
            "carnot_factor_season": statistics.carnot_factor_season,
            "degree_days_season": _rounded(_degree_days_value(statistics.degree_days_season)),
            "heat_per_degree_day_season": _rounded(_heat_per_degree_day_value(statistics.degree_days_season)),
            "cost_eur_total": statistics.total_cost,
            "co2_kg_total": statistics.total_co2_kg,
            "pv_self_consumed_kwh_total": _rounded(statistics.total_pv_self_consumed_kwh),
        }
        # The reference heater joins only when its estimate exists, i.e. a
        # valid heater is configured and the season produced heat.
        if statistics.reference_heater_cost_season is not None:
            energy["reference_heater"] = {
                "cost_eur": statistics.reference_heater_cost_season,
                "savings_eur": statistics.reference_heater_savings_season,
                "co2_savings_kg": statistics.reference_heater_co2_savings_kg,
                "estimate": True,
            }

    operation: dict[str, Any] = {}
    if analysis is not None:
        operation = {
            "compressor_starts_recorded": analysis.total_compressor_starts,
            "defrost_starts_recorded": analysis.total_defrost_starts,
            "alarm_starts_recorded": analysis.total_alarm_starts,
            "average_cycle_minutes": analysis.average_cycle_minutes(),
            "operating_share_percent": {name: analysis.operating_share(name) for name in _OPERATING_SHARE_NAMES},
        }

    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "observation_scope": "since_trackers_enabled",
        "prediction": False,
        "write_actions": False,
        "energy": energy,
        "operation": operation,
        "report_markdown": _render_markdown(energy, operation),
    }


__all__ = ["build_plant_report"]
