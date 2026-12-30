"""Offline benchmark and contract evaluator for the IDM AI Advisor.

Runs deterministic scenario fixtures through ``fact_report``, ``guard_report``,
and ``preview_cloud_payload`` without making any network or device calls.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from custom_components.idm_heatpump.ai_advisor import fact_report, guard_report  # noqa: E402
from custom_components.idm_heatpump.ai_cloud import preview_cloud_payload  # noqa: E402

SCENARIOS: dict[str, dict[str, Any]] = {
    "normal_winter_week": {
        "purpose": "weekly",
        "current": {
            "connected": True,
            "outdoor_temp": -1.5,
            "hp_flow_temp": 34.0,
            "hp_return_temp": 29.5,
            "dhw_temp_top": 50.0,
            "dhw_setpoint": 50.0,
            "mode": 1,
        },
        "period": {
            "samples": 168,
            "observed_energy_hours": 165.0,
            "unobserved_energy_hours": 3.0,
            "energy_counter_coverage_percent": 98.2,
            "electrical_kwh_observed": 140.0,
            "thermal_kwh_observed": 504.0,
            "cop_observed": 3.6,
            "outdoor_c_min": -6.0,
            "outdoor_c_max": 3.0,
            "outdoor_c_mean": -1.2,
            "compressor_starts_observed": 18,
            "starts_coverage_percent": 98.0,
            "dhw_share_observed_percent": 14.0,
        },
        "health_checks_current": {},
    },
    "low_coverage_gap": {
        "purpose": "daily",
        "current": {
            "connected": True,
            "outdoor_temp": 4.0,
            "hp_flow_temp": 31.0,
            "hp_return_temp": 27.0,
        },
        "period": {
            "samples": 10,
            "observed_energy_hours": 8.0,
            "unobserved_energy_hours": 16.0,
            "energy_counter_coverage_percent": 33.3,
            "electrical_kwh_observed": 12.0,
            "thermal_kwh_observed": 42.0,
            "cop_observed": 3.5,
        },
        "health_checks_current": {},
    },
    "frequent_cycling": {
        "purpose": "health",
        "current": {
            "connected": True,
            "outdoor_temp": 9.5,
            "hp_flow_temp": 29.0,
            "hp_return_temp": 26.5,
        },
        "period": {
            "samples": 24,
            "observed_energy_hours": 24.0,
            "unobserved_energy_hours": 0.0,
            "energy_counter_coverage_percent": 100.0,
            "electrical_kwh_observed": 9.5,
            "thermal_kwh_observed": 28.5,
            "cop_observed": 3.0,
            "compressor_starts_observed": 42,
            "starts_coverage_percent": 100.0,
        },
        "health_checks_current": {"frequent_starts": True},
    },
}


def evaluate(language: str = "de") -> dict[str, Any]:
    """Evaluate all offline scenarios and return summary metrics."""
    results: dict[str, Any] = {}
    for name, facts in SCENARIOS.items():
        report = fact_report(facts, language)
        guarded = guard_report(report, facts, language)
        preview = preview_cloud_payload(facts)
        results[name] = {
            "report_length": len(report),
            "guard_passed": guarded == report,
            "allowlist_only": preview["allowlist_only"],
            "network_call": preview["network_call"],
            "payload_groups": len(preview["groups"]),
        }
    return {
        "language": language,
        "scenarios": len(results),
        "all_guards_passed": all(item["guard_passed"] for item in results.values()),
        "results": results,
    }


def main() -> int:
    summary = evaluate("de")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0 if summary["all_guards_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
