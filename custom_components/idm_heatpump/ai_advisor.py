"""Experimental reports with no model tools or device write path."""

from __future__ import annotations

import asyncio
import ipaddress
import json
import logging
import math
import re
import time
from collections.abc import Callable
from datetime import UTC, date, datetime
from typing import Any
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import aiohttp
from homeassistant.helpers.storage import Store

from .advisor_evidence import AnalysisHistory, render_analysis
from .advisor_evidence import compare_periods as compare_periods  # noqa: PLC0414 - preserve public helpers
from .advisor_evidence import summarize_period as summarize_period  # noqa: PLC0414 - preserve public helpers
from .advisor_titles import render_title
from .ai_cloud import (
    CLOUD_DEFAULTS,
    CONF_AI_CLOUD_LIMIT,
    CONF_AI_CLOUD_MODEL,
    CONF_AI_PROVIDER,
    CONF_AI_TASK_ENTITY,
    REPORT_HIGHLIGHTS,
    async_cloud_report,
    async_ha_task_report,
    report_input,
    validate_cloud,
)
from .ai_cloud import (
    AdvisorError as AdvisorError,  # noqa: PLC0414 - preserve the existing public error import
)
from .ai_learning import LearningHistory, deviation_significance
from .const import CONF_AI_ADVISOR, DOMAIN, LEARNING_MODE_VALUES, HeatPumpStatus
from .health_monitor import HEALTH_CHECKS
from .heatpump_insights import build_insights, insight_payload
from .predictive_advisor import season_profile

_LOGGER = logging.getLogger(__name__)
CONF_AI_URL = "ai_url"
CONF_AI_MODEL = "ai_model"
CONF_AI_LANGUAGE = "ai_language"
CONF_AI_LEARNING = "ai_learning"
CONF_AI_STORAGE = "ai_storage_mib"
CONF_AI_INTERVAL = "ai_interval_hours"
CONF_AI_NOTIFICATIONS = "ai_notifications"
CONF_AI_SCHEDULE_REPORT = "ai_schedule_report"
CONF_AI_UNVERIFIED_TEXT = "ai_unverified_text"
AI_EXTRA_DEFAULTS = {
    CONF_AI_UNVERIFIED_TEXT: False,
    **CLOUD_DEFAULTS,
    CONF_AI_LEARNING: False,
    CONF_AI_STORAGE: 20,
    CONF_AI_INTERVAL: 0,
    CONF_AI_NOTIFICATIONS: False,
    CONF_AI_SCHEDULE_REPORT: "daily",
}
DEFAULT_AI_MODEL = "gemma3:4b"
REPORT_TYPES = ("daily", "weekly", "health", "efficiency")
_MAX_RECORDS = 4034  # Fourteen days at five-minute intervals, plus boundaries.
_TEMPERATURES = ("outdoor_temp", "hp_flow_temp", "hp_return_temp", "dhw_temp_top", "dhw_setpoint")
_COUNTERS = ("total_electrical_kwh", "total_thermal_kwh")
_COUNTERS_OBSERVED = ("electrical_kwh_observed", "thermal_kwh_observed")
_MAX_RESPONSE = 65536
_REPORT_TIMEOUT = 300  # Bound CPU/shared-memory GPU inference, including model loading.
_REPORT_GUARD_VERSION = 4


def validate_settings(url: str, model: str, language: str) -> str:
    """Accept literal LAN/loopback addresses only; never resolve arbitrary DNS."""
    try:
        parsed = urlsplit(url)
        address = ipaddress.ip_address(parsed.hostname or "")
        allowed = address.is_loopback or any(
            address in ipaddress.ip_network(network)
            for network in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7")
        )
        if (
            not allowed
            or parsed.scheme not in ("http", "https")
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path not in ("", "/")
            or parsed.query
            or parsed.fragment
            or parsed.port == 0
        ):
            raise ValueError
    except ValueError as err:
        raise AdvisorError("invalid_ai_endpoint") from err
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_./:-]{0,127}", model) or "cloud" in model.lower():
        raise AdvisorError("invalid_ai_model")
    if language not in ("de", "en"):
        raise AdvisorError("invalid_ai_language")
    return url.rstrip("/")


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value) if math.isfinite(value) else None


def capture_sample(coordinator: Any, timestamp: float) -> dict[str, Any]:
    """Copy a numeric allowlist, never names, identifiers, options or web text."""
    last_success = coordinator.poll_statistics.last_success
    fresh = (
        isinstance(last_success, datetime)
        and last_success.tzinfo is not None
        and 0 <= timestamp - last_success.timestamp() <= 900
    )
    healthy = coordinator.last_update_success is True and fresh
    data = coordinator.data if healthy and isinstance(coordinator.data, dict) else {}
    statistics = getattr(coordinator, "energy_statistics", None)
    mode = _number(data.get("hp_operating_mode"))
    result: dict[str, Any] = {
        "at": timestamp,
        "connected": healthy,
        "mode": mode if mode in LEARNING_MODE_VALUES else None,
    }
    for key in _TEMPERATURES:
        value = _number(data.get(key))
        unused = getattr(coordinator, "unused_registers", ())
        result[key] = value if value is not None and -60 <= value <= 110 and key not in unused else None
    for key in _COUNTERS:
        value = _number(getattr(statistics, key, None)) if healthy else None
        result[key] = value if value is not None and value >= 0 else None
    return result


async def _post(
    session: aiohttp.ClientSession, url: str, payload: dict[str, Any], *, max_bytes: int = _MAX_RESPONSE
) -> dict[str, Any]:
    async with session.post(url, json=payload, allow_redirects=False) as response:
        if response.status != 200:
            raise AdvisorError("ai_server_error")
        chunks = bytearray()
        async for chunk in response.content.iter_chunked(8192):
            chunks.extend(chunk)
            if len(chunks) > max_bytes:
                raise AdvisorError("ai_invalid_response")
        try:
            result = json.loads(chunks)
        except (ValueError, UnicodeError) as err:
            raise AdvisorError("ai_invalid_response") from err
        if not isinstance(result, dict) or result.get("error"):
            raise AdvisorError("ai_invalid_response")
        return result


async def async_local_report(url: str, model: str, language: str, facts: dict[str, Any]) -> str:
    """Use a fresh proxy-free client with fixed paths and no auth or tools."""
    url = validate_settings(url, model, language)
    try:
        async with (
            asyncio.timeout(_REPORT_TIMEOUT),
            aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=_REPORT_TIMEOUT, connect=10), trust_env=False
            ) as session,
        ):
            # Cloud/remote aliases must be rejected before any plant facts leave HA.
            # Model metadata includes licenses/templates and is larger than a report.
            metadata = await _post(session, url + "/api/show", {"model": model}, max_bytes=1048576)
            details = metadata.get("details")
            capabilities = metadata.get("capabilities")
            if (
                metadata.get("remote_model")
                or metadata.get("remote_host")
                or not metadata.get("model_info")
                or not isinstance(details, dict)
                or details.get("format") != "gguf"
                or not isinstance(capabilities, list)
                or "completion" not in capabilities
            ):
                raise AdvisorError("ai_local_model_required")
            prompt, content = report_input(language, facts)
            response = await _post(
                session,
                url + "/api/chat",
                {
                    "model": model,
                    "stream": False,
                    "keep_alive": "2m",
                    "options": {"temperature": 0, "num_ctx": 4096, "num_predict": 700},
                    "messages": [
                        {"role": "system", "content": prompt},
                        {"role": "user", "content": content},
                    ],
                },
            )
            message = response.get("message")
            if not isinstance(message, dict):
                raise AdvisorError("ai_invalid_response")
            text = message.get("content")
            if (
                response.get("done") is not True
                or response.get("done_reason") == "length"
                or message.get("tool_calls")
                or not isinstance(text, str)
                or not text.strip()
                or len(text) > 6000
            ):
                raise AdvisorError("ai_invalid_response")
            return text.strip()
    except (aiohttp.ClientError, TimeoutError) as err:
        raise AdvisorError("ai_unavailable") from err


def _coverage_bar(percent: float) -> str:
    """Render a compact 10-slot Unicode bar for counter coverage."""
    filled = max(0, min(10, round(percent / 10)))
    return "`" + ("█" * filled) + ("░" * (10 - filled)) + "`"


def _forecast_lines(forecast: Any, german: bool) -> list[str]:
    """Render the numeric forecast summary; a figure without data gets no line."""
    if not isinstance(forecast, dict):
        return []

    def number(key: str) -> str | None:
        value = _number(forecast.get(key))
        if value is None:
            return None
        return f"{value:.2f}".replace(".", ",") if german else f"{value:.2f}"

    def spread(keys: tuple[str, str, str]) -> tuple[str | None, str | None, str | None]:
        return number(keys[0]), number(keys[1]), number(keys[2])

    def range_line(label_de: str, label_en: str, keys: tuple[str, str, str], unit: str) -> str | None:
        low, high, mean = spread(keys)
        if low is None or high is None or mean is None:
            return None
        middle = " / max " + high + (" / mittel " if german else " / mean ") + mean
        return (label_de if german else label_en) + low + middle + unit

    lines = [
        range_line(
            "Außentemperatur 24 h: min ",
            "Outdoor temperature 24 h: min ",
            ("weather_24h_min_c", "weather_24h_max_c", "weather_24h_mean_c"),
            " °C",
        ),
        range_line(
            "Strompreis 24 h: min ",
            "Electricity price 24 h: min ",
            ("price_24h_min_eur_per_kwh", "price_24h_max_eur_per_kwh", "price_24h_mean_eur_per_kwh"),
            " €/kWh",
        ),
    ]
    if (outlook := number("weather_8d_min_c")) is not None:
        lines.append(("Minimum der 8-Tage-Aussicht: " if german else "Eight-day outlook minimum: ") + outlook + " °C")
    if (pv := number("pv_24h_kwh")) is not None:
        lines.append(("PV-Prognose 24 h: " if german else "PV forecast 24 h: ") + pv + " kWh")
    hour = forecast.get("price_cheapest_hour_utc")
    if isinstance(hour, int) and not isinstance(hour, bool):
        lines.append(("Billigste Stunde (UTC): " if german else "Cheapest hour (UTC): ") + f"{hour:02d}:00")
    body = [line for line in lines if line is not None]
    if not body:
        return []
    header = (
        "#### Prognosequellen (numerische Zusammenfassung)" if german else "#### Forecast sources (numeric summary)"
    )
    return [header, *body]


def fact_report(facts: dict[str, Any], language: str, *, highlights: tuple[str, ...] = ()) -> str:
    """Render authoritative values without reusing rejected model prose."""
    german = language == "de"
    period = facts["period"]
    current = facts["current"]

    def label(de: str, en: str) -> str:
        return de if german else en

    def decimal(value: float) -> str:
        text = f"{value:.2f}"
        return text.replace(".", ",") if german else text

    def number(key: str, unit: str = "") -> str:
        value = _number(period.get(key))
        if value is None:
            return label("nicht verfügbar", "unavailable")
        text = f"{value:.3f}".rstrip("0").rstrip(".")
        return (text.replace(".", ",") if german else text) + unit

    def day_word(count: int) -> str:
        if german:
            return f"{count} Tag" if count == 1 else f"{count} Tage"
        return f"{count} day" if count == 1 else f"{count} days"

    coverage = _number(period.get("energy_counter_coverage_percent")) or 0.0
    coverage_line = (
        label("Beobachtete Zählerabdeckung: ", "Observed counter coverage: ")
        + number("energy_counter_coverage_percent", " %")
        + " "
        + _coverage_bar(coverage)
    )
    title_line = (
        label("### Messwertbericht – mit KI-Schwerpunkten", "### Measured-data report – with AI-selected highlights")
        if highlights
        else label("### Messwertbericht – ohne KI-Deutung", "### Measured-data report – without AI interpretation")
    )
    purpose = facts.get("purpose", "daily")
    focus = {
        "daily": (
            "Tagesüberblick: Energie, Betriebszustand und Datenqualität.",
            "Daily overview: energy, operating state and data quality.",
        ),
        "weekly": (
            "Wochenüberblick: beobachtete Energiemengen und Vergleich zur Vorwoche.",
            "Weekly overview: observed energy and comparison with the previous week.",
        ),
        "health": (
            "Anlagencheck: aktuelle Auffälligkeiten und Grenzen der Messprüfungen.",
            "Plant check: current findings and limits of measurement checks.",
        ),
        "efficiency": (
            "Effizienzanalyse: Energieverhältnis und Vergleich mit ähnlichen Betriebsbedingungen.",
            "Efficiency analysis: energy ratio and comparison with similar operating conditions.",
        ),
    }
    intro_blocks: list[str] = [title_line, label(*focus.get(purpose, focus["daily"]))]
    if coverage < 90:
        intro_blocks.append(
            label(
                "Die Zählerdaten sind lückenhaft. Die Energiewerte gelten nur für erfasste Abschnitte; ein belastbarer Energievergleich fehlt.",
                "Counter coverage is incomplete. Energy values describe observed intervals only; a reliable energy comparison is unavailable.",
            )
        )
    elif coverage < 100:
        intro_blocks.append(
            label(
                "Das Fenster ist weitgehend erfasst, enthält aber Messlücken. Die Energiemengen sind keine vollständigen Zeitraumwerte.",
                "Most of the window is covered, but gaps remain. Energy totals do not cover the complete period.",
            )
        )
    intro_blocks.append(
        label(
            "Dieser Bericht verwendet ausschließlich berechnete Messwerte.",
            "This report uses calculated measurements only.",
        )
    )

    data_lines = [
        label("#### Datengrundlage", "#### Data basis"),
        "- "
        + label("Angefragtes Auswertungsfenster (UTC): ", "Requested analysis window (UTC): ")
        + str(period.get("start_utc", "?"))
        + " – "
        + str(period.get("end_utc", "?")),
        "- "
        + label(
            "Dieses Fenster ist keine Aussage über eine vollständige Messhistorie.",
            "This window does not imply a complete measurement history.",
        ),
        "- " + coverage_line,
        "- "
        + label("Beobachtete elektrische Energie: ", "Observed electrical energy: ")
        + number("electrical_kwh_observed", " kWh"),
        "- "
        + label("Beobachtete thermische Energie: ", "Observed thermal energy: ")
        + number("thermal_kwh_observed", " kWh"),
        "- "
        + label("COP aus beobachteten Energiemengen: ", "COP from observed energy totals: ")
        + number("cop_observed"),
    ]
    if _number(period.get("observed_energy_hours")) is not None:
        data_lines.append(
            "- "
            + label("Erfasste Zählerintervalle: ", "Observed counter intervals: ")
            + number("observed_energy_hours", " h")
        )
        data_lines.append(
            "- " + label("Nicht erfasste Zeit: ", "Unobserved time: ") + number("unobserved_energy_hours", " h")
        )
    if period.get("first_observation_utc"):
        data_lines.append(
            "- "
            + label("Erste Beobachtung im Fenster (UTC): ", "First observation in window (UTC): ")
            + str(period["first_observation_utc"])
        )
    for metric, coverage_key, unit, de, en in (
        (
            "compressor_starts_observed",
            "starts_coverage_percent",
            "",
            "Beobachtete Verdichterstarts",
            "Observed compressor starts",
        ),
        (
            "dhw_share_observed_percent",
            "mode_coverage_percent",
            " %",
            "Beobachteter Warmwasser-Zeitanteil",
            "Observed hot-water time share",
        ),
        (
            "room_deviation_abs_k",
            "room_coverage_percent",
            " K",
            "Beobachtete absolute Raumabweichung",
            "Observed absolute room deviation",
        ),
    ):
        if _number(period.get(metric)) is not None:
            data_lines.append(
                f"- {label(de, en)}: {number(metric, unit)} "
                f"({label('Zeitabdeckung', 'time coverage')}: {number(coverage_key, ' %')})"
            )
    if not current.get("connected"):
        data_lines.append(
            "- " + label("Aktuelle Messwerte fehlen oder sind veraltet.", "Current measurements are missing or stale.")
        )
    data_block = "\n".join(data_lines)
    checks = facts.get("health_checks_current", {})
    if not isinstance(checks, dict):
        checks = {}
    checks = {check.key: checks.get(check.key) for check in HEALTH_CHECKS}
    active = sum(value is True for value in checks.values())
    unknown = sum(value is None for value in checks.values())
    model_selected = bool(highlights)
    if not highlights:
        priority = []
        if active or unknown:
            priority.append("health")
        if coverage < 100:
            priority.append("coverage")
        if _number(period.get("cop_observed")) is not None:
            priority.append("efficiency")
        if any(_number(period.get(key)) is not None for key in _COUNTERS_OBSERVED):
            priority.append("energy")
        highlights = tuple(priority[:3])
    if highlights:
        learning_data = facts.get("learning")
        learning_data = learning_data if isinstance(learning_data, dict) else {}
        comparison_data = facts.get("comparison")
        comparison_data = comparison_data if isinstance(comparison_data, dict) else {}

        def _learning_highlight() -> str:
            base = _number(learning_data.get("baseline_cop"))
            cur = _number(learning_data.get("current_cop"))
            dev = _number(learning_data.get("deviation_percent"))
            base_text = label("nicht verfügbar", "unavailable") if base is None else decimal(base)
            if cur is None or dev is None:
                return label("Gelernter Vergleichs-COP: ", "Learned baseline COP: ") + base_text
            dev_text = f"{dev:+.1f}".replace(".", ",") if german else f"{dev:+.1f}"
            return (
                label("Lernvergleich: aktueller COP ", "Baseline comparison: current COP ")
                + f"{decimal(cur)} "
                + label("vs. Basis ", "vs. baseline ")
                + f"{base_text} ({dev_text} %)"
            )

        def _comparison_highlight() -> str:
            parts: list[str] = []
            for key, de, en in (
                ("electrical_kwh_observed_change_percent", "Strom", "Electricity"),
                ("thermal_kwh_observed_change_percent", "Wärme", "Heat"),
                ("cop_observed_change_percent", "COP", "COP"),
            ):
                change = _number(comparison_data.get(key))
                if change is not None:
                    text = f"{change:+.1f}".replace(".", ",") if german else f"{change:+.1f}"
                    parts.append(f"{label(de, en)} {text} %")
            summary = ", ".join(parts) if parts else label("nicht verfügbar", "unavailable")
            return label("Vergleich zum vorherigen Fenster: ", "Comparison with previous window: ") + summary

        def _operation_highlight() -> str:
            parts: list[str] = []
            for metric, unit, de, en in (
                ("compressor_starts_observed", "", "Verdichterstarts", "Compressor starts"),
                ("dhw_share_observed_percent", " %", "Warmwasseranteil", "DHW share"),
                ("room_deviation_abs_k", " K", "Raumabweichung", "Room deviation"),
            ):
                if _number(period.get(metric)) is not None:
                    parts.append(f"{label(de, en)} {number(metric, unit)}")
            summary = ", ".join(parts) if parts else label("nicht verfügbar", "unavailable")
            return label("Betriebskennzahlen: ", "Operating metrics: ") + summary

        def _optimization_highlight() -> str:
            review = facts.get("optimization_review")
            review = review if isinstance(review, dict) else {}
            parts: list[str] = []
            cop_change = _number(review.get("cop_change_percent"))
            if cop_change is not None:
                text = f"{cop_change:+.1f}".replace(".", ",") if german else f"{cop_change:+.1f}"
                parts.append(f"COP {text} %")
            comfort = _number(review.get("comfort_change_k"))
            if comfort is not None:
                text = f"{comfort:+.2f}".replace(".", ",") if german else f"{comfort:+.2f}"
                parts.append(f"{label('Komfort', 'Comfort')} {text} K")
            hours = _number(review.get("matched_heating_hours"))
            if hours is not None:
                text = f"{hours:.1f}".replace(".", ",") if german else f"{hours:.1f}"
                parts.append(f"{text} h")
            summary = (
                ", ".join(parts)
                if parts
                else label("Noch keine vergleichbaren Messwerte", "No comparable measurements yet")
            )
            return label("Optimierungsrückblick: ", "Optimization review: ") + summary

        topics = {
            "coverage": coverage_line,
            "energy": label("Beobachtete elektrische / thermische Energie: ", "Observed electrical / thermal energy: ")
            + f"{number('electrical_kwh_observed', ' kWh')} / {number('thermal_kwh_observed', ' kWh')}",
            "efficiency": label("COP aus beobachteten Energiemengen: ", "COP from observed energy totals: ")
            + number("cop_observed"),
            "health": label(
                f"Messprüfungen: {active} auffällig, {unknown} nicht beurteilbar.",
                f"Measurement checks: {active} flagged, {unknown} unknown.",
            ),
            "learning": _learning_highlight(),
            "comparison": _comparison_highlight(),
            "operation": _operation_highlight(),
            "optimization": _optimization_highlight(),
        }
        highlights_block = "\n".join(
            [label("#### Schwerpunkte", "#### Highlights"), *(f"- {topics[key]}" for key in highlights)]
        )
    else:
        highlights_block = None

    health_lines = [
        label("#### Messprüfungen", "#### Measurement checks"),
        "- " + label("Auffällige Messprüfungen: ", "Flagged measurement checks: ") + str(active),
        "- " + label("Prüfungen ohne ausreichende Daten: ", "Checks without sufficient data: ") + str(unknown),
    ]
    if active:
        health_lines.append(
            label(
                "Die markierten Prüfungen zeigen Messauffälligkeiten, keine bestätigten Defekte. Betriebsphase und Verlauf müssen bei der Einordnung berücksichtigt werden.",
                "Flagged checks indicate measurement findings, not confirmed faults. Operating phase and history are needed to interpret them.",
            )
        )
    check_names = HEALTH_CHECK_NAMES
    # Show flagged checks first in health reports so issues stand out immediately.
    ordered_checks = (
        sorted(
            check_names.items(),
            key=lambda item: 0 if checks.get(item[0]) is True else 1 if checks.get(item[0]) is None else 2,
        )
        if purpose == "health"
        else list(check_names.items())
    )
    for key, names in ordered_checks:
        value = checks.get(key)
        badge = "🔴" if value is True else "🟢" if value is False else "⚪"
        status = (
            label("auffällig", "flagged")
            if value is True
            else label("kein Hinweis", "not flagged")
            if value is False
            else label("nicht beurteilbar", "unknown")
        )
        health_lines.append(f"- {badge} {label(*names)}: {status}")
    health_block = "\n".join(health_lines)

    temp_lines = [label("#### 🌡️ Aktuelle Temperaturen", "#### 🌡️ Current temperatures")]
    for key, names in {
        "outdoor_temp": ("Außentemperatur", "Outdoor temperature"),
        "hp_flow_temp": ("Wärmepumpenvorlauf", "Heat-pump flow temperature"),
        "hp_return_temp": ("Wärmepumpenrücklauf", "Heat-pump return temperature"),
        "dhw_temp_top": ("Warmwasserspeicher oben", "DHW storage top temperature"),
        "dhw_setpoint": ("Warmwasser-Sollwert", "DHW target temperature"),
    }.items():
        reading = _number(current.get(key)) if current.get("connected") else None
        text = label("nicht verfügbar", "unavailable") if reading is None else f"{decimal(reading)} °C"
        temp_lines.append(f"- {label(*names)}: {text}")
    temp_block = "\n".join(temp_lines)

    lines: list[str] = list(intro_blocks)
    if highlights_block is not None:
        lines.append(highlights_block)
    if forecast_lines := _forecast_lines(facts.get("forecast"), german):
        lines.append("\n".join(forecast_lines))
    if suggestions := facts.get("local_recommendations"):
        lines.append(
            label("#### Lokale Empfehlungen", "#### Local recommendations")
            + "\n"
            + "\n".join(f"- {title}" for title in suggestions)
        )
    if model_selected:
        actions = {
            "coverage": ("Prüfe die Zeiträume ohne Zählerdaten.", "Check the intervals without meter readings."),
            "health": (
                "Prüfe die auffälligen oder fehlenden Messwerte im Anlagencheck.",
                "Review flagged or missing readings in the health checks.",
            ),
            "energy": (
                "Vergleiche Strom und Wärme über gleich lange Zeiträume.",
                "Compare electricity and heat over equal periods.",
            ),
            "efficiency": (
                "Vergleiche den COP bei ähnlicher Außentemperatur.",
                "Compare COP at similar outdoor temperatures.",
            ),
            "operation": ("Vergleiche Verdichterstarts und Laufzeit.", "Compare compressor starts and runtime."),
            "learning": (
                "Prüfe die Beobachtungsdauer im passenden Temperaturbereich.",
                "Check observation time in the matching temperature range.",
            ),
            "comparison": ("Prüfe die Zählerabdeckung beider Zeiträume.", "Check meter coverage in both periods."),
            "optimization": (
                "Prüfe, ob die Bedingungen vor und nach der Änderung vergleichbar sind.",
                "Check whether conditions before and after the change are comparable.",
            ),
        }
        lines.append(
            label("**KI-Auswahl · Nächster Prüfschritt** ", "**AI selection · Next check** ")
            + label(*actions[highlights[0]])
        )
    if purpose == "health":
        lines.extend([health_block, data_block, temp_block])
    else:
        lines.extend([data_block, health_block, temp_block])
    previous = facts.get("previous_period", {})
    learning = facts.get("learning", {})
    comparison = facts.get("comparison", {})
    shared = facts.get("analysis")
    if isinstance(shared, dict):
        lines.append(render_analysis(shared, language))
        lines.append(render_analysis(shared, language, topic="optimization"))
    elif isinstance(comparison, dict) and comparison.get("status") == "observed_comparison":
        lines.append(label("Vergleich mit dem vorherigen Fenster", "Comparison with the previous window"))
        for key, de, en in (
            ("electrical_kwh_observed_change_percent", "Elektrische Energie", "Electrical energy"),
            ("thermal_kwh_observed_change_percent", "Thermische Energie", "Thermal energy"),
            ("cop_observed_change_percent", "Beobachteter COP", "Observed COP"),
        ):
            change = _number(comparison.get(key))
            if change is not None:
                text = f"{change:+.1f}".replace(".", ",") if german else f"{change:+.1f}"
                lines.append(label(de, en) + ": " + text + " %")
        lines.append(
            label(
                "Das sind beobachtete Änderungen, kein Einsparnachweis. Wetter, Warmwasseranteil und Nutzung können sich unterscheiden.",
                "These are observed changes, not evidence of savings. Weather, hot-water share and usage may differ.",
            )
        )
    elif comparison:
        lines.append(
            label(
                "Kein Prozentvergleich: Beide Fenster müssen gleich lang, zu mindestens 90 % und mit höchstens 2 Prozentpunkten Unterschied erfasst sein.",
                "No percentage comparison: windows must have equal lengths, at least 90% coverage each and no more than 2 percentage points difference in coverage.",
            )
        )
    for section, entries in (
        (
            previous,
            (
                (
                    "energy_counter_coverage_percent",
                    "Vorheriges Fenster: Zählerabdeckung",
                    "Previous window: counter coverage",
                    " %",
                ),
                (
                    "electrical_kwh_observed",
                    "Vorheriges Fenster: elektrische Energie",
                    "Previous window: electrical energy",
                    " kWh",
                ),
                (
                    "thermal_kwh_observed",
                    "Vorheriges Fenster: thermische Energie",
                    "Previous window: thermal energy",
                    " kWh",
                ),
                ("cop_observed", "Vorheriges Fenster: COP", "Previous window: COP", ""),
            ),
        ),
        (
            learning,
            (
                ("baseline_cop", "Gelernter Vergleichs-COP", "Learned baseline COP", ""),
                (
                    "current_cop",
                    "COP im passenden Betriebsbereich heute",
                    "COP in the matching operating bin today",
                    "",
                ),
                ("deviation_percent", "Abweichung zum Vergleichs-COP", "Deviation from baseline COP", " %"),
            ),
        ),
    ):
        for key, de, en, unit in entries:
            value = _number(section.get(key)) if isinstance(section, dict) else None
            text = label("nicht verfügbar", "unavailable") if value is None else decimal(value) + unit
            lines.append(label(de, en) + ": " + text)
    if isinstance(learning, dict):
        significance = learning.get("deviation_significance") or deviation_significance(learning.get("deviation_z"))
        if significance in ("normal", "notable", "significant"):
            sig_labels = {
                "normal": ("im üblichen Streubereich", "within normal spread"),
                "notable": ("auffällige Abweichung", "notable deviation"),
                "significant": ("deutliche statistische Abweichung", "significant statistical deviation"),
            }
            lines.append(
                label("Statistische Einordnung der COP-Abweichung: ", "Statistical COP deviation assessment: ")
                + label(*sig_labels[significance])
            )
    totals = facts.get("learning_totals")
    if isinstance(totals, dict) and _number(totals.get("total_days")) is not None:
        total_days = int(totals["total_days"])
        total_hours = _number(totals.get("total_hours")) or 0.0
        hours_text = f"{total_hours:.1f}".replace(".", ",") if german else f"{total_hours:.1f}"
        oldest = str(totals.get("oldest_learning_day_utc") or "-")
        lines.append(
            label(
                f"Gelernte Grundlagen gesamt: {day_word(total_days)} und {hours_text} Stunden "
                f"über alle Betriebsbereiche; ältester Lerntag: {oldest}",
                f"Learned totals: {day_word(total_days)} and {hours_text} hours "
                f"across all operating bins; oldest learning day: {oldest}",
            )
        )
    if learning.get("status") == "collecting" and learning.get("mode") is not None:
        days = int(_number(learning.get("days")) or 0)
        hours = _number(learning.get("hours")) or 0.0
        hours_text = f"{hours:.1f}".replace(".", ",") if german else f"{hours:.1f}"
        lines.append(
            label(
                f"Lernfortschritt im passenden Bereich: {day_word(days)} und {hours_text} Stunden gesammelt "
                "- mindestens 3 Tage und 6 Stunden sind für einen Vergleichs-COP nötig",
                f"Learning progress in the matching bin: {day_word(days)} and {hours_text} hours collected "
                "- at least 3 days and 6 hours are required for a baseline COP",
            )
        )
    best = learning.get("best_bucket")
    if isinstance(best, dict) and int(_number(best.get("days")) or 0) > 0:
        best_days = int(best["days"])
        best_hours = _number(best.get("hours")) or 0.0
        best_hours_text = f"{best_hours:.1f}".replace(".", ",") if german else f"{best_hours:.1f}"
        best_bin = _number(best.get("outdoor_bin_c"))
        best_bin_text = "-" if best_bin is None else f"{best_bin:.0f}"
        lines.append(
            label(
                f"Fortgeschrittenster Betriebsbereich: {day_word(best_days)} und {best_hours_text} Stunden "
                f"bei Modus {best.get('mode') or '-'} ab {best_bin_text} °C Außentemperatur "
                "- mindestens 3 Tage und 6 Stunden sind für einen Vergleichs-COP nötig",
                f"Most advanced operating bin: {day_word(best_days)} and {best_hours_text} hours "
                f"in mode {best.get('mode') or '-'} from {best_bin_text} °C outdoor "
                "- at least 3 days and 6 hours are required for a baseline COP",
            )
        )
    if learning.get("status_reason") == "idle":
        lines.append(
            label(
                "Die Anlage läuft gerade in keinem bewerteten Betriebsmodus – "
                "Lernwerte entstehen nur im laufenden Betrieb.",
                "The plant is not running in an evaluated mode right now – "
                "learning data is only collected while it runs.",
            )
        )
    elif learning.get("status_reason") in ("stale_input", "missing_temperature"):
        lines.append(
            label(
                "Der aktuelle Betriebspunkt ist nicht beurteilbar: Frische Betriebsdaten oder eine gültige Außentemperatur fehlen. Gespeicherte Lernwerte bleiben erhalten.",
                "The current operating point cannot be assessed: fresh operating data or a valid outdoor temperature is missing. Stored learning data is retained.",
            )
        )
    lines.append(
        label(
            "Messlücken werden nicht hochgerechnet. Keine Diagnose und keine Anlagensteuerung.",
            "Measurement gaps are not extrapolated. No diagnosis or plant control.",
        )
    )
    return "\n\n".join(lines)


_OPERATION_METRICS = ("compressor_starts_observed", "dhw_share_observed_percent", "room_deviation_abs_k")
_JSON_FENCE_RE = re.compile(r"^\s*```(?:json)?\s*\n(.*?)\n\s*```\s*$", re.DOTALL | re.IGNORECASE)


def _strip_json_code_fence(report: str) -> str:
    """Unwrap a single pure JSON code fence without accepting surrounding prose."""
    match = _JSON_FENCE_RE.match(report)
    return match.group(1) if match else report


def guard_report(
    report: str, facts: dict[str, Any], language: str, *, legacy: bool = False
) -> tuple[str, dict[str, Any]]:
    """Render only validated topic IDs from the model, never its text."""
    highlights: tuple[str, ...] = ()
    if not legacy:
        try:
            selected = json.loads(_strip_json_code_fence(report))
        except (ValueError, RecursionError):
            selected = None
        if isinstance(selected, dict):
            summary, action = selected.get("summary"), selected.get("top_action")
            if (
                set(selected) == {"summary", "top_action"}
                and isinstance(summary, list)
                and isinstance(action, str)
                and action in summary
            ):
                # The first verified topic drives the local next-check template.
                summary.insert(0, summary.pop(summary.index(action)))
                selected = summary
            else:
                selected = None
        learning = facts.get("learning")
        comparison = facts.get("comparison")
        review = facts.get("optimization_review")
        has_learning = isinstance(learning, dict) and _number(learning.get("baseline_cop")) is not None
        has_comparison = isinstance(comparison, dict) and comparison.get("status") == "observed_comparison"
        has_operation = any(_number(facts["period"].get(key)) is not None for key in _OPERATION_METRICS)
        has_optimization = isinstance(review, dict) and review.get("status") not in (
            None,
            "insufficient_data",
            "no_change_recorded",
        )
        if (
            isinstance(selected, list)
            and 1 <= len(selected) <= 3
            and all(isinstance(item, str) and item in REPORT_HIGHLIGHTS for item in selected)
            and len(set(selected)) == len(selected)
            and (
                "energy" not in selected
                or any(_number(facts["period"].get(key)) is not None for key in _COUNTERS_OBSERVED)
            )
            and ("efficiency" not in selected or _number(facts["period"].get("cop_observed")) is not None)
            and ("learning" not in selected or has_learning)
            and ("comparison" not in selected or has_comparison)
            and ("operation" not in selected or has_operation)
            and ("optimization" not in selected or has_optimization)
        ):
            highlights = tuple(selected)
    quality = {
        "guard_version": _REPORT_GUARD_VERSION,
        "output_source": "facts",
        "fallback_reason": "legacy_unverified" if legacy else None if highlights else "invalid_highlights",
        "model_text_verified": False,
        "model_used": not legacy,
        "model_highlights": list(highlights),
        "partial_coverage": facts["period"]["energy_counter_coverage_percent"] < 100,
        "stale_input": not facts["current"].get("connected"),
        "unsupported_numbers": [],
        "unsupported_percentages": [],
    }
    return fact_report(facts, language, highlights=highlights), quality


HEALTH_CHECK_NAMES: dict[str, tuple[str, str]] = {
    "health_communication": ("Kommunikation", "Communication"),
    "health_many_compressor_starts": ("Häufige Verdichterstarts", "Frequent compressor starts"),
    "health_low_cop": ("Niedriger COP", "Low COP"),
    "health_dhw_not_reaching_target": ("Warmwasserziel nicht erreicht", "DHW target not reached"),
    "health_implausible_sensor": ("Unplausible Sensorwerte", "Implausible sensor values"),
    "health_long_defrost": ("Lange Abtauung", "Long defrost"),
    "health_shortening_cycles": ("Kürzere Verdichterzyklen", "Shortening compressor cycles"),
    "health_recurrent_alarms": ("Wiederkehrende Alarme", "Recurring alarms"),
    "health_standby_power_rise": ("Standby-Leistung gestiegen", "Standby power risen"),
    "health_heater_on_mild_days": ("Heizstab an milden Tagen", "Backup heater on mild days"),
    "health_efficiency_drop": ("Effizienz unter der Vorsaison", "Efficiency below the previous season"),
    "health_dhw_efficiency_drop": ("Warmwasser-Effizienz unter dem Vorjahr", "DHW efficiency below last year"),
}


def _fact_section(facts: object, key: str) -> dict[str, Any]:
    """Return ``key`` of a fact mapping when it is a mapping itself, else an empty one."""
    if not isinstance(facts, dict):
        return {}
    section = facts.get(key)
    return section if isinstance(section, dict) else {}


def build_short_summary(facts: dict[str, Any], language: str = "de") -> str:
    """Render a compact 1-line summary suitable for mobile notifications."""
    period = _fact_section(facts, "period")
    cop = _number(period.get("cop_observed"))
    cov = _number(period.get("energy_counter_coverage_percent"))
    elec = _number(period.get("electrical_kwh_observed"))
    is_en = language.startswith("en")
    parts: list[str] = []
    if cop is not None:
        parts.append(f"COP {cop:.2f}" if is_en else f"COP {cop:.2f}".replace(".", ","))
    if elec is not None:
        parts.append(f"{elec:.1f} kWh" if is_en else f"{elec:.1f} kWh".replace(".", ","))
    if cov is not None:
        label = "coverage" if is_en else "Abdeckung"
        parts.append(f"{label} {cov:.0f} %")
    if not parts:
        return "No observed energy summary yet." if is_en else "Noch keine beobachteten Energiedaten."
    return " · ".join(parts)


def build_report_delta(
    previous_facts: dict[str, Any] | None,
    current_facts: dict[str, Any] | None,
) -> dict[str, Any]:
    """Compare two report fact snapshots to highlight what changed since last report."""
    prev_period = _fact_section(previous_facts, "period")
    curr_period = _fact_section(current_facts, "period")
    prev_checks = _fact_section(previous_facts, "health_checks_current")
    curr_checks = _fact_section(current_facts, "health_checks_current")
    new_issues = sorted(k for k, v in curr_checks.items() if v is True and prev_checks.get(k) is not True)
    resolved_issues = sorted(k for k, v in prev_checks.items() if v is True and curr_checks.get(k) is False)
    prev_cop = _number(prev_period.get("cop_observed"))
    curr_cop = _number(curr_period.get("cop_observed"))
    cop_diff = round(curr_cop - prev_cop, 2) if prev_cop is not None and curr_cop is not None else None
    return {
        "new_issues": new_issues,
        "resolved_issues": resolved_issues,
        "cop_diff": cop_diff,
        "has_changes": bool(new_issues or resolved_issues or (cop_diff is not None and abs(cop_diff) >= 0.1)),
    }


def _insight_source(snapshot: dict[str, Any], operation: Any, statistics: Any) -> dict[str, Any]:
    """Gather what the snapshot, operation analysis and energy ledger already hold for the insights."""
    source: dict[str, Any] = {
        "outdoor_temp_c": snapshot.get("outdoor_temp"),
        "flow_temp_c": snapshot.get("hp_flow_temp"),
        "return_temp_c": snapshot.get("hp_return_temp"),
        "dhw_setpoint_c": snapshot.get("dhw_setpoint"),
    }
    if snapshot["connected"]:
        if operation is not None:
            source["compressor_running"] = operation.compressor_running
            source["heating_mode"] = snapshot.get("mode") == int(HeatPumpStatus.HEATING)
            if operation.supports_operating_mode:
                source["defrost_count"] = operation.defrost_starts_today()
                # Daily observed seconds are not paired completed-cycle durations:
                # a cycle can cross midnight, start before observation, or still run.
                source["observed_defrost_minutes"] = operation.defrost_seconds_today() / 60.0
            # This is the current charge's elapsed time, not an average of completed charges.
            source["current_charge_minutes"] = operation.dhw_charge_minutes()
        yesterday = getattr(statistics, "yesterday_totals", None)
        if getattr(statistics, "heater_energy_supported", False) and yesterday is not None and yesterday.days:
            source["heater_kwh"] = yesterday.heater_kwh
            source["total_elec_kwh"] = yesterday.electrical_kwh
    return source


def _label_archived_fleet_report(report: str) -> str:
    """Relabel the exact old trailing fleet paragraph without changing other facts."""
    head, separator, paragraph = report.rpartition("\n\n")
    if separator:
        for old, archived in (
            (
                "Flottenvergleich · letzte Meldung bei ",
                "Flottenvergleich (Archiv, kein Live-Vergleich) · Zeitpunkt nicht gespeichert; Meldung bei ",
            ),
            (
                "Fleet comparison · latest submission at ",
                "Fleet comparison (archive, not live) · submission time not recorded; submission at ",
            ),
        ):
            if paragraph.startswith(old):
                labelled = head + separator + archived + paragraph[len(old) :]
                # Preserve the measured report rather than lose it on a later
                # reload if the additional label exceeds the storage limit.
                return labelled if len(labelled) <= 6000 else head
    return report


class AiAdvisor:
    """Collect bounded history only after opt-in; generate on explicit requests."""

    def __init__(self, hass: Any, entry: Any, coordinator: Any) -> None:
        self._hass = hass
        self._entry_id = entry.entry_id
        zone = getattr(getattr(hass, "config", None), "time_zone", None)
        try:
            self.learning = LearningHistory(ZoneInfo(zone)) if isinstance(zone, str) else LearningHistory()
        except (ValueError, ZoneInfoNotFoundError):
            self.learning = LearningHistory()
        self.reports: dict[str, dict[str, Any]] = {}
        self.next_run: float | None = None
        self._scheduler: asyncio.Task[None] | None = None
        self._notification_signature = ""
        self._notification_at = 0.0
        self._coordinator = coordinator
        self._options = dict(entry.options)
        self._store: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.ai_advisor.{entry.entry_id}")
        self._storage_bytes = 65536
        self.cloud_day = ""
        self.cloud_requests = 0
        self._cloud_budget_loaded = False
        self.observed_period: dict[str, Any] = {}
        self.records: list[dict[str, Any]] = []
        self._learning_interrupted = True  # Never train across a restart.
        self.status = "idle"
        self.report: str | None = None
        self.generated_at: str | None = None
        self.report_type: str | None = None
        self.facts: dict[str, Any] = {}
        self.error: str | None = None
        self.fallback_reason: str | None = None
        self.short_summary: str | None = None
        self.report_delta: dict[str, Any] | None = None
        self._last_request = -math.inf
        self._task: asyncio.Task[Any] | None = None
        self._stopped = False
        self.on_update: Callable[[], None] = lambda: None

    async def async_load(self) -> None:
        try:
            stored = await self._store.async_load()
        except Exception:  # noqa: BLE001 - optional history must not block HA; never log stored data
            _LOGGER.warning("Could not load experimental AI history")
            return
        self._cloud_budget_loaded = (
            stored is None or isinstance(stored, dict) and stored.get("cloud_budget_valid", True) is True
        )
        if isinstance(stored, dict) and isinstance(stored.get("records"), list):
            now = time.time()
            for row in stored["records"][-_MAX_RECORDS:]:
                if not isinstance(row, dict) or _number(row.get("at")) is None:
                    continue
                if not now - 14 * 86400 <= row["at"] <= now:
                    continue
                clean = {key: _number(row.get(key)) for key in (*_TEMPERATURES, *_COUNTERS, "at", "mode")}
                clean["connected"] = row.get("connected") is True
                self.records.append(clean)
            self.records.sort(key=lambda row: row["at"])
            history = getattr(self._coordinator, "analysis_history", None)
            if isinstance(history, AnalysisHistory) and self.records:
                history.import_legacy_records(self.records, now)
                await history.async_save()
                self.records = self.records[-1:]
        if isinstance(stored, dict):
            day, count = stored.get("cloud_day", ""), stored.get("cloud_requests", 0)
            valid_day = day == "" and count == 0
            if isinstance(day, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
                try:
                    date.fromisoformat(day)
                    valid_day = True
                except ValueError:
                    valid_day = False
            if (
                valid_day
                and isinstance(day, str)
                and isinstance(count, int)
                and not isinstance(count, bool)
                and count >= 0
            ):
                self.cloud_day, self.cloud_requests = day, count
            else:
                self._cloud_budget_loaded = False
            self.learning.load(stored.get("learning"), time.time())
            reports = stored.get("reports", {})
            if isinstance(reports, dict):
                for kind in REPORT_TYPES:
                    row = reports.get(kind)
                    if (
                        isinstance(row, dict)
                        and isinstance(row.get("report"), str)
                        and len(row["report"]) <= 6000
                        and isinstance(row.get("generated_at"), str)
                        and isinstance(row.get("facts"), dict)
                        and len(json.dumps(row)) < 100000
                    ):
                        try:
                            datetime.fromisoformat(row["generated_at"])
                        except ValueError:
                            continue
                        facts = row["facts"]
                        if not isinstance(facts.get("period"), dict) or not isinstance(facts.get("current"), dict):
                            continue
                        if _number(facts["period"].get("energy_counter_coverage_percent")) is None:
                            continue
                        quality = row.get("quality", {})
                        if (
                            not isinstance(quality, dict)
                            or quality.get("guard_version") != _REPORT_GUARD_VERSION
                            or (
                                self._options.get(CONF_AI_UNVERIFIED_TEXT) is not True
                                and quality.get("model_highlights")
                            )
                        ):
                            report, quality = guard_report(
                                row["report"], facts, str(self._options.get(CONF_AI_LANGUAGE, "de")), legacy=True
                            )
                            row = {
                                **row,
                                "report": report,
                                "quality": quality,
                                "provider": "facts",
                                "model": None,
                                "ai_task_entity": None,
                            }
                        row = {**row, "report": _label_archived_fleet_report(row["report"])}
                        self.reports[kind] = row
            if self.reports:
                self.report_type = max(self.reports, key=lambda k: self.reports[k]["generated_at"])
                latest = self.reports[self.report_type]
                self.report, self.facts, self.generated_at = latest["report"], latest["facts"], latest["generated_at"]
                self.status = "ready"
            if _number(stored.get("interval_hours")) == _number(self._options.get(CONF_AI_INTERVAL, 0)):
                self.next_run = _number(stored.get("next_run"))
            self._notification_at = _number(stored.get("notification_at")) or 0.0
            signature = stored.get("notification_signature", "")
            self._notification_signature = signature[:1000] if isinstance(signature, str) else ""

    @property
    def history_samples(self) -> int:
        """Count samples in the history actually used to generate the report."""
        history = getattr(self._coordinator, "analysis_history", None)
        return len(history.records) if isinstance(history, AnalysisHistory) else len(self.records)

    @property
    def storage_limit(self) -> int:
        value = _number(self._options.get(CONF_AI_STORAGE, 20)) or 20
        return int(min(200, max(5, value))) * 1024 * 1024

    def storage_payload(self) -> dict[str, Any]:
        """Budget UTF-8 JSON with conservative overhead for the HA Store wrapper."""
        result = {
            "cloud_budget_valid": self._cloud_budget_loaded,
            "cloud_day": self.cloud_day,
            "cloud_requests": self.cloud_requests,
            "records": []
            if isinstance(getattr(self._coordinator, "analysis_history", None), AnalysisHistory)
            else self.records,
            "learning": self.learning.buckets,
            "reports": self.reports,
            "next_run": self.next_run,
            "interval_hours": self._options.get(CONF_AI_INTERVAL, 0),
            "notification_at": self._notification_at,
            "notification_signature": self._notification_signature,
        }
        # In normal operation no detailed rows are duplicated. Reserve 512 bytes
        # per bounded learning bucket (key plus six numbers and indentation)
        # without repeatedly pretty-printing a year of learning on the event loop.
        if not result["records"] and isinstance(getattr(self._coordinator, "analysis_history", None), AnalysisHistory):
            estimate = (
                65536
                + 512 * len(self.learning.buckets)
                + len(json.dumps({**result, "learning": {}}, ensure_ascii=True, indent=4))
            )
            if estimate <= self.storage_limit:
                self._storage_bytes = estimate
                return result
        encoded = json.dumps(result, ensure_ascii=True, indent=4).encode()
        while len(encoded) + 65536 > self.storage_limit:
            if result["records"]:
                del self.records[: max(1, len(self.records) // 10)]
            elif self.learning.buckets:
                del self.learning.buckets[next(iter(self.learning.buckets))]
            else:
                break
            encoded = json.dumps(result, ensure_ascii=True, indent=4).encode()
        self._storage_bytes = len(encoded) + 65536
        return result

    @property
    def storage_bytes(self) -> int:
        return self._storage_bytes

    @property
    def learning_enabled(self) -> bool:
        return self._options.get(CONF_AI_LEARNING) is True

    @property
    def cloud_budget_available_today(self) -> bool:
        """Count durable reservations, failing closed if the clock moved back."""
        today = datetime.now(UTC).date().isoformat()
        limit = self._options.get(CONF_AI_CLOUD_LIMIT, 2)
        return (
            self._cloud_budget_loaded
            and self.cloud_day <= today
            and (0 if self.cloud_day < today else self.cloud_requests) < int(limit)
        )

    def start(self) -> None:
        """Schedule only when an explicit non-zero interval is configured."""
        hours = _number(self._options.get(CONF_AI_INTERVAL)) or 0
        if not 1 <= hours <= 168 or self._scheduler is not None or self._stopped:
            return
        if self.next_run is None or self.next_run < time.time():
            self.next_run = time.time() + hours * 3600
        self._store.async_delay_save(self.storage_payload, 5)
        create_bg = getattr(self._hass, "async_create_background_task", None)
        if callable(create_bg):
            coro = self._schedule_loop(hours * 3600)
            task = create_bg(coro, name=f"idm_heatpump_ai_advisor_{self._entry_id}")
            if isinstance(task, asyncio.Task):
                self._scheduler = task
                return
            coro.close()
        self._scheduler = asyncio.create_task(self._schedule_loop(hours * 3600))

    async def _schedule_loop(self, interval: float) -> None:
        while not self._stopped:
            await asyncio.sleep(30)
            if self.next_run is None or time.time() < self.next_run:
                continue
            self.next_run = time.time() + interval
            try:
                await self._store.async_save(self.storage_payload())
                await self.async_generate(str(self._options.get(CONF_AI_SCHEDULE_REPORT, "daily")))
            except (AdvisorError, OSError):
                _LOGGER.warning("Scheduled experimental AI report failed; next interval retained")
            except Exception:  # the loop must survive unexpected failures
                _LOGGER.warning("Scheduled experimental AI report crashed; next interval retained", exc_info=True)

    async def _notify(self, facts: dict[str, Any]) -> None:
        if self._options.get(CONF_AI_NOTIFICATIONS) is not True:
            return
        flags = sorted(k for k, v in facts["health_checks_current"].items() if v is True)
        signature = ",".join(flags)
        if not signature:
            self._notification_signature = ""
            return
        if signature == self._notification_signature or time.time() - self._notification_at < 43200:
            return
        german = str(self._options.get(CONF_AI_LANGUAGE, "de")) == "de"
        names = ", ".join(HEALTH_CHECK_NAMES.get(k, (k, k))[0 if german else 1] for k in flags)
        if german:
            title = "iDM: experimenteller Anlagenbericht"
            message = (
                "Neue gemessene Gesundheitshinweise: "
                + names
                + ". Prüfe den KI-Bericht und die Messwerte; dies ist keine Diagnose."
            )
        else:
            title = "iDM: experimental adviser"
            message = (
                "New measured health flags: "
                + names
                + ". Review the AI report and measured values; this is not a diagnosis."
            )
        try:
            await self._hass.services.async_call(
                "persistent_notification",
                "create",
                {
                    "title": title,
                    "message": message,
                    "notification_id": f"idm_ai_{self._entry_id}",
                },
                blocking=True,
            )
        except Exception:  # noqa: BLE001 - notification failure must not lose a completed report
            _LOGGER.warning("Could not display experimental AI notification")
            return
        self._notification_signature, self._notification_at = signature, time.time()

    def observe(self, now: float | None = None) -> None:
        if self._stopped:
            return
        now = time.time() if now is None else now
        sample = capture_sample(self._coordinator, now)
        if not sample["connected"]:
            self._learning_interrupted = True
        if self.records and now - self.records[-1]["at"] < 300:
            return
        if self.learning_enabled and self.records and not self._learning_interrupted:
            self.learning.observe(self.records[-1], sample)
        self._learning_interrupted = not sample["connected"]
        self.learning.prune(now)
        self.records.append(sample)
        history = getattr(self._coordinator, "analysis_history", None)
        if isinstance(history, AnalysisHistory):
            self.records = [sample]  # Only the previous learning interval needs a local copy.
            self.observed_period = history.analysis(now)["period"]
        else:
            self.records = [row for row in self.records[-_MAX_RECORDS:] if row["at"] >= now - 14 * 86400]
            self.observed_period = summarize_period(self.records, now - 86400, now)
        self._store.async_delay_save(self.storage_payload, 30)

    def build_facts(self, report_type: str, now: float) -> dict[str, Any]:
        duration = 7 * 86400 if report_type == "weekly" else 86400
        snapshot = capture_sample(self._coordinator, now)
        analysis = getattr(self._coordinator, "operation_analysis", None)
        checks = {}
        for check in HEALTH_CHECKS:
            value = None
            if snapshot["connected"]:
                value = check.evaluate(self._coordinator, analysis)
            elif check.key == "health_communication" and self._coordinator.last_update_success is False:
                # The poll failure count is evidence even when register values are stale.
                value = True if check.evaluate(self._coordinator, analysis) is True else None
            checks[check.key] = value if isinstance(value, bool) else None
        operation = analysis
        starts = None
        if analysis is not None and snapshot["connected"]:
            starts = _number(analysis.compressor_starts_last_hours(24))
        history = getattr(self._coordinator, "analysis_history", None)
        analysis = (
            history.analysis(now, days=7 if report_type == "weekly" else 1)
            if isinstance(history, AnalysisHistory)
            else None
        )
        if analysis is not None:
            period, previous_period = analysis["period"], analysis["previous_period"]
        else:
            records = [*self.records, snapshot]
            period = summarize_period(records, now - duration, now)
            previous_period = summarize_period(records, now - 2 * duration, now - duration)
        entry = getattr(self._coordinator, "config_entry", None)
        runtime_data = getattr(entry, "runtime_data", None)
        advisor = getattr(runtime_data, "predictive_advisor", None)
        suggestions = []
        if snapshot["connected"]:
            for rec in getattr(advisor, "active_recommendations", ())[:3]:
                try:
                    title = render_title(
                        rec.title_key, rec.title_values, str(self._options.get(CONF_AI_LANGUAGE, "de"))
                    )
                except (KeyError, ValueError):
                    continue
                if title:
                    suggestions.append(title[:240])
        # Numeric minima, maxima and means of the forecast sources the advisor
        # already caches. Local reports only: the cloud allowlist does not
        # project this group.
        summarize_forecast = getattr(getattr(runtime_data, "advisor_engine", None), "forecast_summary", None)
        forecast = summarize_forecast() if callable(summarize_forecast) else {}
        return {
            "experimental": True,
            "purpose": report_type,
            "local_recommendations": suggestions,
            "forecast": forecast or None,
            "learning": self.learning.comparison(snapshot)
            if self._options.get(CONF_AI_LEARNING) is True
            else {"status": "disabled"},
            "learning_totals": self.learning.summary(now)
            if self._options.get(CONF_AI_LEARNING) is True
            else {"status": "disabled"},
            "current": snapshot,
            "health_checks_current": checks,
            "compressor_starts_last_24_hours": starts,
            "season_profile": season_profile(snapshot.get("outdoor_temp")),
            "insights": insight_payload(
                build_insights(
                    _insight_source(snapshot, operation, getattr(self._coordinator, "energy_statistics", None))
                )
            ),
            "period": period,
            "previous_period": previous_period,
            "comparison": compare_periods(period, previous_period),
            "analysis": analysis,
            "optimization_review": analysis["optimization_review"] if analysis is not None else {},
            "limitations": [
                "History begins only when the feature is enabled; no Recorder backfill.",
                "Energy counters require Smart statistics and exclude invalid polling gaps.",
                (
                    "No separation of heating and DHW energy. Forecast figures summarize the configured "
                    "weather, price and PV sources; the adviser makes no prediction of its own."
                ),
                "No fault diagnosis or guaranteed savings; no actions can be executed.",
            ],
        }

    async def async_generate(self, report_type: str = "daily") -> dict[str, Any]:
        if self._stopped or self._options.get(CONF_AI_ADVISOR) is not True:
            raise AdvisorError("ai_disabled")
        if report_type not in REPORT_TYPES:
            raise AdvisorError("ai_invalid_report_type")
        if self._task is not None:
            raise AdvisorError("ai_busy")
        if time.monotonic() - self._last_request < 60:
            raise AdvisorError("ai_cooldown")
        self._last_request = time.monotonic()
        self._task = asyncio.current_task()
        self.status, self.error = "generating", None
        self.on_update()
        try:
            facts = self.build_facts(report_type, time.time())
            provider = self._options.get(CONF_AI_PROVIDER, "ollama")
            if self._options.get(CONF_AI_UNVERIFIED_TEXT) is not True:
                provider = "facts"
                language = str(self._options.get(CONF_AI_LANGUAGE, "de"))
                report = fact_report(facts, language)
                # Explain the optional model call without implying it writes prose.
                report += "\n\n" + (
                    "KI-Schwerpunkte sind deaktiviert. Sie können sie in den Integrationsoptionen aktivieren."
                    if language == "de"
                    else "AI-selected highlights are disabled. You can enable them in the integration options."
                )
            elif provider == "ollama":
                report = await async_local_report(
                    str(self._options.get(CONF_AI_URL, "")),
                    str(self._options.get(CONF_AI_MODEL, DEFAULT_AI_MODEL)),
                    str(self._options.get(CONF_AI_LANGUAGE, "de")),
                    facts,
                )
            else:
                validate_cloud(self._options)
                if not self._cloud_budget_loaded:
                    raise AdvisorError("ai_cloud_budget_unavailable")
                day = datetime.now(UTC).date().isoformat()
                if self.cloud_day < day:
                    self.cloud_day, self.cloud_requests = day, 0
                if not self.cloud_budget_available_today:
                    raise AdvisorError("ai_cloud_daily_limit_reached")
                self.cloud_requests += 1
                try:
                    await self._store.async_save(self.storage_payload())
                except Exception:  # noqa: BLE001 - never spend without a durable reservation
                    raise AdvisorError("ai_cloud_budget_unavailable") from None
                if provider == "ha_task":
                    report = await async_ha_task_report(
                        self._hass, self._options, str(self._options.get(CONF_AI_LANGUAGE, "de")), facts
                    )
                else:
                    report = await async_cloud_report(
                        self._options, str(self._options.get(CONF_AI_LANGUAGE, "de")), facts
                    )
            if provider == "facts":
                quality = {
                    "guard_version": _REPORT_GUARD_VERSION,
                    "output_source": "facts",
                    "fallback_reason": (
                        "ai_text_disabled" if self._options.get(CONF_AI_UNVERIFIED_TEXT) is not True else None
                    ),
                    "model_text_verified": False,
                    "model_used": False,
                    "model_highlights": [],
                    "partial_coverage": facts["period"]["energy_counter_coverage_percent"] < 100,
                    "stale_input": not facts["current"].get("connected"),
                    "unsupported_numbers": [],
                    "unsupported_percentages": [],
                }
            else:
                report, quality = guard_report(report, facts, str(self._options.get(CONF_AI_LANGUAGE, "de")))
            language = str(self._options.get(CONF_AI_LANGUAGE, "de"))
            # Render locally after inference. Peer figures never enter a model prompt.
            runtime = getattr(getattr(self._coordinator, "config_entry", None), "runtime_data", None)
            collector = getattr(runtime, "telemetry", None)
            comparison = collector.fleet_status() if collector else {}
            if comparison.get("status") == "ready":
                own = comparison["own"]
                median = comparison["medians"]["cop"] / 100
                measured = own["cop"] / 100
                band = own["band"]
                # The ready collector reports the submission time in UTC seconds.
                # Reports are historical snapshots, not the live fleet view.
                submitted = datetime.fromtimestamp(comparison["at"], UTC).strftime("%Y-%m-%d %H:%M UTC")
                if language == "de":
                    fleet_paragraph = (
                        f"\n\nFlottenvergleich (Archiv, kein Live-Vergleich) · Meldung {submitted} "
                        f"bei {band} bis unter {band + 5} °C. "
                        f"Heiz-Arbeitszahl {measured:.2f} gegenüber {median:.2f} im Median "
                        "von mindestens zehn anderen gemeldeten Anlagen desselben Modells. "
                        "Gebäude und Nutzung können abweichen."
                    )
                    if measured < median * 0.9:
                        fleet_paragraph += (
                            " Prüfe Vorlauf und Abtauungen über mehrere Tage, bevor du Einstellungen änderst."
                        )
                else:
                    fleet_paragraph = (
                        f"\n\nFleet comparison (archive, not live) · submission {submitted} "
                        f"at {band} to below {band + 5} °C. "
                        f"Heating performance factor {measured:.2f} versus a median of {median:.2f} "
                        "from at least ten other reported plants of the same model. Buildings and usage vary."
                    )
                    if measured < median * 0.9:
                        fleet_paragraph += (
                            " Check flow temperatures and defrosts over several days before changing settings."
                        )
                if len(report) + len(fleet_paragraph) <= 6000:
                    report += fleet_paragraph
            previous_entry = self.reports.get(report_type)
            previous_facts = previous_entry.get("facts") if isinstance(previous_entry, dict) else self.facts
            self.fallback_reason = quality.get("fallback_reason")
            self.short_summary = build_short_summary(facts, language)
            self.report_delta = build_report_delta(previous_facts, facts)
            self.report, self.facts, self.report_type = report, facts, report_type
            self.generated_at = datetime.now(UTC).isoformat()
            self.status = "ready"
            self.reports[report_type] = {
                "provider": provider,
                "ai_task_entity": self._options.get(CONF_AI_TASK_ENTITY) if provider == "ha_task" else None,
                "model": self._options.get(CONF_AI_MODEL, DEFAULT_AI_MODEL)
                if provider == "ollama"
                else self._options.get(CONF_AI_CLOUD_MODEL)
                if provider not in ("ha_task", "facts")
                else None,
                "report": report,
                "generated_at": self.generated_at,
                "facts": facts,
                "quality": quality,
                "fallback_reason": self.fallback_reason,
                "short_summary": self.short_summary,
                "report_delta": self.report_delta,
            }
            await self._notify(facts)
            self._store.async_delay_save(self.storage_payload, 5)
            return {
                "report": report,
                "generated_at": self.generated_at,
                "facts": facts,
                "quality": quality,
                "fallback_reason": self.fallback_reason,
                "short_summary": self.short_summary,
                "report_delta": self.report_delta,
                "experimental": True,
            }
        except AdvisorError as err:
            self.status, self.error = "error", str(err)
            raise
        except asyncio.CancelledError:
            self.status = "idle"
            raise
        finally:
            self._task = None
            self.on_update()

    async def async_stop(self) -> None:
        if self._stopped:
            return
        self._stopped = True
        self.on_update = lambda: None
        for attribute in ("_scheduler", "_task"):
            task = getattr(self, attribute)
            if task is None:
                continue
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            except Exception:  # noqa: BLE001 - a dead task must not break teardown
                _LOGGER.warning("Experimental AI %s ended with an error", attribute)
            setattr(self, attribute, None)
        try:
            await self._store.async_save(self.storage_payload())
        except Exception:  # noqa: BLE001 - optional history must not block HA; never log stored data
            _LOGGER.warning("Could not save experimental AI history")

    async_save = async_stop
