"""Deterministic local Assist agent answering natural-language plant questions.

The integration ships a ``conversation`` entity so users can ask Home
Assistant's Assist (text or voice) about their heat pump: ``Warum läuft die
Wärmepumpe gerade?``, ``Welche Empfehlung gibt es?``, ``Wie ist der
Warmwasserzustand?``.  Everything is answered locally and deterministically —
keyword routing onto the coordinator snapshot, the operation-reason composer
and the read-only predictive advisor.  No utterance leaves the instance and
no language model is involved.

The answer language follows the conversation language (German or English);
unknown questions get a capability list instead of a guess.
"""

from __future__ import annotations

import logging
import math
import re
import time
from collections.abc import Mapping
from typing import Any, Final

from homeassistant.components.conversation import (
    ConversationEntity,
    ConversationInput,
    ConversationResult,
)
from homeassistant.helpers import intent

from .advisor_evidence import AnalysisHistory, render_analysis
from .advisor_operation_reason import compose_operation_reason
from .calculated_sensors import _cop
from .const import CONF_HEATING_CIRCUITS
from .entity import IdmCoordinatorEntityBase, build_entity_unique_id
from .predictive_advisor import PredictiveAdvisor, Recommendation

_LOGGER = logging.getLogger(__name__)

#: Keyword routing table: first matching group wins, so the most specific
#: questions (why → recommendation) are checked before the generic status.
_INTENT_KEYWORDS: tuple[tuple[tuple[str, ...], str], ...] = (
    (
        (
            "was hat sich",
            "verändert",
            "verändert sich",
            "mehr strom",
            "höher",
            "higher",
            "changed",
            "changes",
            "more energy",
        ),
        "changes",
    ),
    (("taktung", "taktet", "verdichterstarts", "cycling", "compressor starts"), "cycling"),
    (("daten fehlen", "daten fehlen noch", "missing data", "missing evidence", "datenqualität"), "data_quality"),
    (
        (
            "hat geholfen",
            "geholfen",
            "wirkung",
            "verbessert",
            "bewertung",
            "did it help",
            "improvement",
            "review change",
        ),
        "optimization",
    ),
    (("lernstatus", "gelernt", "baseline", "vergleichs cop", "learning", "learned"), "learning"),
    (("pv", "solar", "überschuss", "surplus", "photovoltaik"), "pv"),
    (("empfehlung", "empfiehl", "optimier", "recommend", "advice", "optimi"), "recommendation"),
    (("warum", "why", "läuft die", "running"), "why_running"),
    (("warmwasser", "speicher", "hot water", "dhw", "storage tank"), "hot_water"),
    (
        ("temperatur", "vorlauf", "rücklauf", "außen", "temperature", "flow", "return", "outdoor"),
        "temperature",
    ),
    (("verbrauch", "energie", "cop", "strom", "energy", "consumption", "power"), "energy"),
    (("status", "störung", "fehler", "state", "error", "fault", "alarm"), "status"),
    (("hilfe", "help", "was kannst du", "what can you"), "help"),
)

_FAULT_KEYWORDS: Final[tuple[str, ...]] = ("störung", "fehler", "error", "fault", "alarm")
_EXACT_KEYWORDS: Final[frozenset[str]] = frozenset({"cop", "state", "flow", "pv"})

_TEMPERATURE_KEYS: tuple[tuple[str, str, str], ...] = (
    ("outdoor_temp", "Außentemperatur", "outdoor temperature"),
    ("hp_flow_temp", "Vorlauftemperatur", "flow temperature"),
    ("hp_return_temp", "Rücklauftemperatur", "return temperature"),
    ("dhw_temp_top", "Warmwassertemperatur", "hot-water temperature"),
)

_HELP_TEXT = {
    "de": (
        "Ich beantworte Fragen zu deiner IDM Wärmepumpe: „Warum läuft die "
        "Wärmepumpe gerade?“, „Welche Empfehlung gibt es?“, „Wie ist der "
        "Warmwasserzustand?“, „Wie sind die Temperaturen?“, „Wie ist der "
        "Verbrauch?“ und „Wie ist der Status?“."
        " Außerdem: „Was hat sich verändert?“, „Wie entwickelt sich die Taktung?“, "
        "„Hat die Änderung geholfen?“ und „Welche Daten fehlen noch?“."
    ),
    "en": (
        'I answer questions about your IDM heat pump: "Why is the heat pump '
        'running?", "Any recommendation?", "How is the hot water?", '
        '"What are the temperatures?", "What is the consumption?" and '
        '"What is the status?".'
        ' Also: "What changed?", "How is cycling developing?", "Did it help?" and "What data is missing?".'
    ),
}


def _match_language(language: str | None) -> str:
    """Return the answer language for a conversation language tag."""
    tagged = (language or "").lower()
    return "de" if tagged.startswith("de") else "en"


def _route_intent(utterance: str) -> str:
    """Return the intent id for an utterance (lowercased, punctuation split)."""
    text = " ".join(re.sub(r"[^\w\s]", " ", utterance.lower()).split())
    for keywords, intent_id in _INTENT_KEYWORDS:
        for keyword in keywords:
            if " " in keyword:
                if keyword in text:
                    return intent_id
            elif keyword in _EXACT_KEYWORDS:
                if re.search(rf"\b{re.escape(keyword)}s?\b", text):
                    return intent_id
            else:
                if re.search(rf"\b{re.escape(keyword)}", text):
                    return intent_id
    return "help"


def _number(
    value: Any,
    key: str | None = None,
    unused_registers: set[str] | frozenset[str] = frozenset(),
) -> float | None:
    """Return a plain float for numeric snapshot values."""
    if key is not None and key in unused_registers:
        return None
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        numeric = float(value)
        if not math.isfinite(numeric):
            return None
        if (
            numeric <= -1.0
            and key is not None
            and key != "outdoor_temp"
            and ("temp" in key or key.endswith("_setpoint"))
        ):
            return None
        return round(numeric, 1)
    return None


def _format(value: float, language: str = "en") -> str:
    """Render a snapshot number without trailing zeros."""
    text = f"{value:.1f}".rstrip("0").rstrip(".")
    return text.replace(".", ",") if language == "de" else text


class IdmHeatpumpConversationEntity(IdmCoordinatorEntityBase, ConversationEntity):
    """Assist agent answering plant questions from the local snapshot."""

    _attr_translation_key = "assist_agent"
    _attr_entity_category = None

    @property
    def supported_languages(self) -> list[str]:
        """Return the languages this agent answers in (abstract in HA)."""
        return ["de", "en"]

    def __init__(
        self,
        coordinator: Any,
        advisor: PredictiveAdvisor | None,
    ) -> None:
        """Store the coordinator and the optional read-only advisor."""
        super().__init__(coordinator)
        self._advisor = advisor
        entry_id = (
            coordinator.config_entry.entry_id
            if getattr(coordinator, "config_entry", None) is not None
            else "unknown_entry"
        )
        self._attr_unique_id = build_entity_unique_id(entry_id, "assist_agent")

    @property
    def circuits(self) -> tuple[str, ...]:
        """Return the configured heating circuits for the reason composer."""
        entry = getattr(self.coordinator, "config_entry", None)
        circuits = getattr(entry, "options", {}).get(CONF_HEATING_CIRCUITS)
        if isinstance(circuits, (list, tuple)) and circuits:
            return tuple(str(circuit) for circuit in circuits)
        return ("a",)

    def _answer(self, intent_id: str, language: str, *, utterance: str = "") -> str:
        """Compose the deterministic answer for one routed intent."""
        data: Mapping[str, Any] = self.coordinator.data or {}
        if intent_id != "help" and getattr(self.coordinator, "last_update_success", True) is False:
            return (
                "Die letzte Aktualisierung ist fehlgeschlagen. Ich kann den aktuellen Anlagenzustand nicht zuverlässig beurteilen."
                if language == "de"
                else "The last update failed. I cannot reliably assess the current plant state."
            )
        if intent_id in ("changes", "cycling", "data_quality", "optimization"):
            history = getattr(self.coordinator, "analysis_history", None)
            if not isinstance(history, AnalysisHistory):
                return (
                    "Die gemeinsame Auswertung hat noch keine Historie. Aktiviere den Predictive Advisor oder KI-Berater, um Daten zu sammeln."
                    if language == "de"
                    else "Shared analysis has no history yet. Enable the predictive or AI advisor to collect evidence."
                )
            return render_analysis(history.analysis(), language, topic=intent_id)
        unused: frozenset[str] = getattr(self.coordinator, "unused_registers", frozenset())
        if intent_id == "why_running":
            reason = compose_operation_reason(
                data,
                demand_reason=(
                    str(data["web_demand_reason"]) if isinstance(data.get("web_demand_reason"), str) else None
                ),
                circuits=self.circuits,
                unused_registers=unused,
                language=language,
            )
            if reason is not None:
                return reason.explanation
            return (
                "Ich kann den Betriebszustand gerade nicht lesen."
                if language == "de"
                else "I cannot read the operating state right now."
            )
        if intent_id == "learning":
            return self._learning_answer(language)
        if intent_id == "pv":
            return self._pv_answer(data, language)
        if intent_id == "recommendation":
            return self._recommendation_answer(data, language)
        if intent_id == "hot_water":
            return self._temperature_answer(data, language, ("dhw_temp_top",))
        if intent_id == "temperature":
            return self._temperature_answer(data, language, tuple(key for key, _, _ in _TEMPERATURE_KEYS))
        if intent_id == "energy":
            return self._energy_answer(data, language)
        if intent_id == "status":
            is_fault_query = any(k in utterance.lower() for k in _FAULT_KEYWORDS)
            return self._status_answer(data, language, is_fault_query=is_fault_query)
        return _HELP_TEXT[language]

    def _recommendation_answer(self, data: Mapping[str, Any], language: str) -> str:
        advisor = self._advisor
        recommendations = list(getattr(advisor, "active_recommendations", None) or [])
        if not recommendations:
            return (
                "Der predictive Advisor hat im Moment keine aktive Empfehlung."
                if language == "de"
                else "The predictive advisor has no active recommendation right now."
            )
        parts: list[str] = []
        for record in recommendations[:3]:
            summary = (
                record.summary(language)
                if isinstance(record, Recommendation)
                else record.summary()
                if callable(getattr(record, "summary", None))
                else {}
            )
            title = str(summary.get("title_localized") or summary.get("title") or getattr(record, "title", ""))
            if title:
                explanation = summary.get("explanation", {})
                if isinstance(explanation, dict) and explanation:
                    observed = str(explanation["observation"])
                    confidence = explanation.get("confidence_percent", 0)
                    check = str(explanation["first_check"])
                    values = ""
                    if record.current_value is not None:
                        values += (" Aktuell: " if language == "de" else " Current: ") + str(record.current_value) + "."
                    if record.recommended_value is not None:
                        values += (
                            (" Vorschlag: " if language == "de" else " Suggested: ")
                            + str(record.recommended_value)
                            + "."
                        )
                    parts.append(
                        observed
                        + values
                        + (f" Konfidenz: {confidence} %. " if language == "de" else f" Confidence: {confidence}%. ")
                        + check
                    )
                else:
                    parts.append(title)
        if not parts:
            return (
                "Der predictive Advisor hat Empfehlungen, aber keinen lesbaren Titel."
                if language == "de"
                else "The predictive advisor has recommendations, but no readable title."
            )
        intro = "Aktuelle Empfehlungen:" if language == "de" else "Current recommendations:"
        return f"{intro} " + "; ".join(parts)

    def _temperature_answer(self, data: Mapping[str, Any], language: str, keys: tuple[str, ...]) -> str:
        parts: list[str] = []
        unused: frozenset[str] = getattr(self.coordinator, "unused_registers", frozenset())
        index = {key: (label_de, label_en) for key, label_de, label_en in _TEMPERATURE_KEYS}
        for key in keys:
            value = _number(data.get(key), key, unused)
            if value is None or key not in index:
                continue
            label_de, label_en = index[key]
            parts.append(f"{label_de if language == 'de' else label_en}: {_format(value, language)} °C")
        if not parts:
            return (
                "Ich habe gerade keine plausiblen Temperaturen."
                if language == "de"
                else "I have no plausible temperatures right now."
            )
        return "; ".join(parts) + "."

    def _energy_answer(self, data: Mapping[str, Any], language: str) -> str:
        unused: frozenset[str] = getattr(self.coordinator, "unused_registers", frozenset())
        power = _number(data.get("power_consumption_hp"), "power_consumption_hp", unused)
        thermal = _number(data.get("thermal_power_flow_sensor"), "thermal_power_flow_sensor", unused)
        if thermal is None or thermal <= 0:
            thermal = _number(data.get("current_power"), "current_power", unused)
        cop = _number(data.get("calculated_cop"), "calculated_cop", unused)
        if cop is None:
            cop = _cop({key: value for key, value in data.items() if key not in unused})
        parts: list[str] = []
        if power is not None:
            label = "Elektrische Leistung" if language == "de" else "electrical power"
            parts.append(f"{label}: {_format(power, language)} kW")
        if thermal is not None:
            label = "Thermische Leistung" if language == "de" else "thermal power"
            parts.append(f"{label}: {_format(thermal, language)} kW")
        if cop is not None and cop > 0:
            label = "Momentaner COP" if language == "de" else "Instantaneous COP"
            parts.append(f"{label}: {_format(cop, language)}")
        if not parts:
            return (
                "Ich habe gerade keine Verbrauchswerte."
                if language == "de"
                else "I have no consumption values right now."
            )
        return "; ".join(parts) + "."

    def _learning_answer(self, language: str) -> str:
        entry = getattr(self.coordinator, "config_entry", None)
        runtime_data = getattr(entry, "runtime_data", None)
        ai_advisor = getattr(runtime_data, "ai_advisor", None)
        if ai_advisor is None or not getattr(ai_advisor, "learning_enabled", False):
            return (
                "Das lokale statistische Lernen ist nicht aktiviert."
                if language == "de"
                else "Local statistical learning is not enabled."
            )
        totals = ai_advisor.learning.summary(time.time())
        days = int(totals.get("total_days") or 0)
        hours = float(totals.get("total_hours") or 0.0)
        ready = int(totals.get("ready_bins") or 0)
        if language == "de":
            return (
                f"Lokales Lernen: {days} Tage und {_format(hours, language)} Stunden gesammelt; "
                f"{ready} Betriebsbereiche haben eine belastbare Vergleichs-COP-Basis."
            )
        return (
            f"Local learning: {days} days and {_format(hours, language)} hours collected; "
            f"{ready} operating bins have a ready baseline COP."
        )

    def _pv_answer(self, data: Mapping[str, Any], language: str) -> str:
        unused: frozenset[str] = getattr(self.coordinator, "unused_registers", frozenset())
        surplus = _number(data.get("pv_surplus"), "pv_surplus", unused)
        production = _number(data.get("pv_production"), "pv_production", unused)
        parts: list[str] = []
        if surplus is not None:
            label = "PV-Überschuss" if language == "de" else "PV surplus"
            parts.append(f"{label}: {_format(surplus, language)} kW")
        if production is not None:
            label = "PV-Erzeugung" if language == "de" else "PV production"
            parts.append(f"{label}: {_format(production, language)} kW")
        if not parts:
            return (
                "Ich habe gerade keine PV-Daten von der Wärmepumpe."
                if language == "de"
                else "I have no PV values from the heat pump right now."
            )
        return "; ".join(parts) + "."

    def _status_answer(self, data: Mapping[str, Any], language: str, *, is_fault_query: bool = False) -> str:
        unused: frozenset[str] = getattr(self.coordinator, "unused_registers", frozenset())
        alarm = data.get("hp_sum_alarm")
        error_no = data.get("error_number")
        has_alarm = bool(alarm == 1 or alarm is True) and "hp_sum_alarm" not in unused
        has_error = (
            isinstance(error_no, int)
            and not isinstance(error_no, bool)
            and error_no > 0
            and error_no != 65535
            and "error_number" not in unused
        )
        if has_alarm or has_error:
            if language == "de":
                if has_error:
                    return f"Es liegt eine Störung vor (Fehlercode {error_no})."
                return "Es liegt eine Sammelstörung vor."
            if has_error:
                return f"There is an active fault (error code {error_no})."
            return "There is an active plant alarm."

        if is_fault_query:
            alarm_known = "hp_sum_alarm" not in unused and isinstance(alarm, (bool, int)) and alarm in (0, 1)
            error_known = (
                "error_number" not in unused
                and isinstance(error_no, int)
                and not isinstance(error_no, bool)
                and error_no == 0
            )
            if not alarm_known and not error_known:
                return (
                    "Die Störungsmeldungen sind gerade nicht lesbar; ich kann eine Störung weder bestätigen noch ausschließen."
                    if language == "de"
                    else "Fault indications are unavailable; I cannot confirm or rule out a fault."
                )
            return (
                "Die verfügbaren Meldungen zeigen aktuell keine Störung an."
                if language == "de"
                else "The available indications show no active faults right now."
            )

        mode = data.get("hp_operating_mode")
        mode = (
            mode if isinstance(mode, int) and not isinstance(mode, bool) and "hp_operating_mode" not in unused else None
        )
        if mode is None:
            return (
                "Ich kann den Betriebsmodus gerade nicht lesen."
                if language == "de"
                else "I cannot read the operating mode right now."
            )
        reason = compose_operation_reason(
            data,
            demand_reason=(str(data["web_demand_reason"]) if isinstance(data.get("web_demand_reason"), str) else None),
            circuits=self.circuits,
            unused_registers=unused,
            language=language,
        )
        if reason is not None:
            return reason.explanation
        label = "Betriebsmodus" if language == "de" else "operating mode"
        return f"{label}: {mode}."

    async def async_process(self, user_input: ConversationInput) -> ConversationResult:
        """Answer one utterance locally from the coordinator snapshot."""
        language = _match_language(getattr(user_input, "language", None))
        utterance = str(getattr(user_input, "text", "") or "")
        intent_id = _route_intent(utterance)
        answer = self._answer(intent_id, language, utterance=utterance)
        _LOGGER.debug("Assist question routed to %s: %s", intent_id, utterance)
        response = intent.IntentResponse(language=language)
        response.async_set_speech(answer)
        return ConversationResult(
            conversation_id=getattr(user_input, "conversation_id", None),
            response=response,
        )


__all__ = ["IdmHeatpumpConversationEntity"]
