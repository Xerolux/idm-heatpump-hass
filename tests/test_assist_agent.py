"""Tests for the deterministic local Assist agent."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from homeassistant.components.conversation import ConversationInput

from custom_components.idm_heatpump import assist_agent
from custom_components.idm_heatpump.assist_agent import (
    IdmHeatpumpConversationEntity,
    _match_language,
    _route_intent,
)
from custom_components.idm_heatpump.conversation import async_setup_entry


def _coordinator(data: dict[str, Any], circuits: list[str] | None = None) -> SimpleNamespace:
    options: dict[str, Any] = {}
    if circuits is not None:
        options["heating_circuits"] = circuits
    return SimpleNamespace(
        data=data,
        config_entry=SimpleNamespace(entry_id="test_entry", options=options),
    )


def _input(text: str, language: str = "de") -> ConversationInput:
    return ConversationInput(text=text, conversation_id="conv1", language=language)


async def _answer(entity: IdmHeatpumpConversationEntity, text: str, language: str = "de") -> str:
    result = await entity.async_process(_input(text, language))
    return str(result.response.speech["plain"])


def test_intent_routing_maps_utterances() -> None:
    assert _route_intent("Warum läuft die Wärmepumpe gerade?") == "why_running"
    assert _route_intent("why is the heat pump running?") == "why_running"
    assert _route_intent("Welche Empfehlung gibt es?") == "recommendation"
    assert _route_intent("any recommendation?") == "recommendation"
    assert _route_intent("Wie ist der Warmwasserzustand?") == "hot_water"
    assert _route_intent("Wie ist die Vorlauftemperatur?") == "temperature"
    assert _route_intent("Wie ist der Stromverbrauch?") == "energy"
    assert _route_intent("Gibt es eine Störung?") == "status"
    assert _route_intent("Hilfe") == "help"
    assert _route_intent("Erzähl mir was über das Wetter in Tokyo") == "help"


def test_language_matching() -> None:
    assert _match_language("de") == "de"
    assert _match_language("de-DE") == "de"
    assert _match_language("en-US") == "en"
    assert _match_language("fr") == "fr"
    assert _match_language("fr-FR") == "fr"
    assert _match_language(None) == "en"


async def test_why_running_answers_from_operation_reason() -> None:
    data = {
        "hp_operating_mode": 1,
        "power_consumption_hp": 1.8,
        "outdoor_temp": 2.4,
        "hp_flow_temp": 41.0,
    }
    entity = IdmHeatpumpConversationEntity(_coordinator(data), None)
    answer = await _answer(entity, "Warum läuft die Wärmepumpe gerade?")
    assert isinstance(answer, str) and answer


async def test_why_running_without_data_stays_honest() -> None:
    entity = IdmHeatpumpConversationEntity(_coordinator({}), None)
    answer = await _answer(entity, "Warum läuft die Wärmepumpe?")
    assert "nicht lesen" in answer


async def test_recommendation_lists_advisor_titles() -> None:
    record = SimpleNamespace(
        summary=lambda: {"title": "Heizkurve HK A um 0.02 senken"},
    )
    advisor = SimpleNamespace(active_recommendations=[record])
    entity = IdmHeatpumpConversationEntity(_coordinator({}), advisor)
    answer = await _answer(entity, "Welche Empfehlung gibt es?")
    assert "Heizkurve HK A" in answer


async def test_recommendation_without_advisor() -> None:
    entity = IdmHeatpumpConversationEntity(_coordinator({}), None)
    answer = await _answer(entity, "Empfehlung?")
    assert "keine aktive Empfehlung" in answer


async def test_temperature_answer_contains_values() -> None:
    data = {"outdoor_temp": 3.5, "hp_flow_temp": 40.2, "hp_return_temp": 35.1}
    entity = IdmHeatpumpConversationEntity(_coordinator(data), None)
    answer = await _answer(entity, "Wie ist die Vorlauftemperatur?")
    assert "Außentemperatur: 3,5" in answer or "Außentemperatur: 3.5" in answer
    assert "Vorlauftemperatur: 40,2" in answer or "Vorlauftemperatur: 40.2" in answer
    assert "°C" in answer


async def test_hot_water_answer_is_scoped_to_dhw() -> None:
    data = {"outdoor_temp": 3.5, "dhw_temp_top": 47.0}
    entity = IdmHeatpumpConversationEntity(_coordinator(data), None)
    answer = await _answer(entity, "Wie ist der Warmwasserzustand?")
    assert "47" in answer
    assert "Außentemperatur" not in answer


async def test_energy_answer_contains_power_and_cop() -> None:
    data = {"power_consumption_hp": 2.1, "calculated_cop": 3.8}
    entity = IdmHeatpumpConversationEntity(_coordinator(data), None)
    answer = await _answer(entity, "Wie ist der Verbrauch?")
    assert "kW" in answer
    assert "COP" in answer


async def test_energy_answer_uses_the_navigator_17_thermal_power() -> None:
    """Issue #838: 1072 is the only thermal source a Navigator 1.x offers."""
    data = {"power_consumption_hp": 1.67, "thermal_power_total": 8.56}
    entity = IdmHeatpumpConversationEntity(_coordinator(data), None)
    answer = await _answer(entity, "Wie ist der Verbrauch?")
    assert "8,6" in answer or "8.6" in answer or "8,56" in answer or "8.56" in answer
    assert "COP" in answer


async def test_status_answer_explains_operation() -> None:
    data = {"hp_operating_mode": 1, "power_consumption_hp": 1.5}
    entity = IdmHeatpumpConversationEntity(_coordinator(data), None)
    answer = await _answer(entity, "Wie ist der Status?")
    assert isinstance(answer, str) and answer


async def test_unknown_question_returns_help_de_and_en() -> None:
    entity = IdmHeatpumpConversationEntity(_coordinator({}), None)
    german = await _answer(entity, "Erzähl mir einen Witz", "de")
    english = await _answer(entity, "tell me a joke", "en")
    assert "Wärmepumpe" in german
    assert "heat pump" in english


async def test_entity_identity_and_circuits() -> None:
    entity = IdmHeatpumpConversationEntity(_coordinator({}, circuits=["a", "d"]), None)
    assert entity._attr_unique_id == "test_entry_assist_agent"
    assert entity.circuits == ("a", "d")
    assert entity.supported_languages == ["de", "en", "fr", "es", "it", "nl", "pl", "cs", "ro"]
    fallback = IdmHeatpumpConversationEntity(_coordinator({}), None)
    assert fallback.circuits == ("a",)


async def test_platform_setup_adds_agent() -> None:
    added: list[Any] = []
    coordinator = _coordinator({})
    advisor = SimpleNamespace(active_recommendations=[])
    entry = SimpleNamespace(
        entry_id="test_entry",
        runtime_data=SimpleNamespace(coordinator=coordinator, predictive_advisor=advisor),
    )

    def add_entities(entities: list[Any]) -> None:
        added.extend(entities)

    await async_setup_entry(None, entry, add_entities)
    assert len(added) == 1
    assert isinstance(added[0], IdmHeatpumpConversationEntity)


async def test_fault_query_answers_alarm_and_clean_state() -> None:
    coord_clean = _coordinator({"hp_sum_alarm": 0, "error_number": 0})
    entity_clean = IdmHeatpumpConversationEntity(coord_clean, None)
    ans_clean_de = await _answer(entity_clean, "Gibt es eine Störung?", "de")
    ans_clean_en = await _answer(entity_clean, "Any errors?", "en")
    assert "keine Störung" in ans_clean_de
    assert "no active faults" in ans_clean_en

    coord_alarm = _coordinator({"hp_sum_alarm": 1})
    entity_alarm = IdmHeatpumpConversationEntity(coord_alarm, None)
    ans_alarm_de = await _answer(entity_alarm, "Gibt es eine Störung?", "de")
    ans_alarm_en = await _answer(entity_alarm, "Any faults?", "en")
    assert "Sammelstörung" in ans_alarm_de
    assert "active plant alarm" in ans_alarm_en

    coord_err = _coordinator({"error_number": 42})
    entity_err = IdmHeatpumpConversationEntity(coord_err, None)
    ans_err_de = await _answer(entity_err, "Gibt es einen Fehler?", "de")
    assert "Fehlercode 42" in ans_err_de


async def test_sentinels_and_unused_registers_ignored() -> None:
    data = {
        "outdoor_temp": -1.0,
        "hp_flow_temp": float("nan"),
        "hp_return_temp": 35.0,
    }
    coord = _coordinator(data)
    coord.unused_registers = frozenset({"outdoor_temp"})
    entity = IdmHeatpumpConversationEntity(coord, None)
    ans = await _answer(entity, "Wie sind die Temperaturen?", "de")
    assert "Außentemperatur" not in ans
    assert "Vorlauftemperatur" not in ans
    assert "Rücklauftemperatur: 35 °C" in ans


async def test_why_running_german_translation() -> None:
    data = {
        "hp_operating_mode": 1,
        "power_consumption_hp": 1.5,
    }
    entity = IdmHeatpumpConversationEntity(_coordinator(data), None)
    ans = await _answer(entity, "Warum läuft die Wärmepumpe gerade?", "de")
    assert "Heizen" in ans or "Wärmepumpe" in ans
    assert "The heat pump" not in ans


def test_short_keywords_do_not_falsely_match_substrings() -> None:
    assert _route_intent("is the telescope working?") == "help"
    assert _route_intent("check the statement") == "help"


def test_assist_routes_and_answers_pv_and_learning() -> None:
    from unittest.mock import MagicMock

    assert _route_intent("Wie ist der PV-Überschuss?") == "pv"
    assert _route_intent("What is the learning status?") == "learning"
    coordinator = MagicMock()
    coordinator.data = {"pv_surplus": 2.4, "pv_production": 4.8}
    coordinator.unused_registers = frozenset()
    coordinator.last_update_success = True
    coordinator.config_entry = MagicMock(entry_id="e1", options={}, runtime_data=MagicMock(ai_advisor=None))
    entity = IdmHeatpumpConversationEntity(coordinator, None)
    assert "2,4 kW" in entity._answer("pv", "de")
    assert "4.8 kW" in entity._answer("pv", "en")
    assert "nicht aktiviert" in entity._answer("learning", "de")
    assert "not enabled" in entity._answer("learning", "en")


async def test_recommendation_reports_values_and_confidence() -> None:
    """A recommendation with an explanation also speaks its current and suggested value."""
    record = SimpleNamespace(
        summary=lambda: {
            "title": "Heizkurve senken",
            "explanation": {
                "observation": "Die Vorlauftemperatur liegt über dem Sollwert.",
                "confidence_percent": 80,
                "first_check": "Der Sollwert wurde mit dem Regelverlauf verglichen.",
            },
        },
        current_value=56.5,
        recommended_value=54.0,
    )
    advisor = SimpleNamespace(active_recommendations=[record])
    entity = IdmHeatpumpConversationEntity(_coordinator({}), advisor)
    answer = await _answer(entity, "Welche Empfehlung gibt es?", "de")
    assert "Aktuelle Empfehlungen" in answer
    assert "Die Vorlauftemperatur liegt über dem Sollwert." in answer
    assert "Aktuell: 56.5." in answer
    assert "Vorschlag: 54.0." in answer
    assert "Konfidenz: 80%" in answer
    assert "Der Sollwert wurde mit dem Regelverlauf verglichen." in answer


async def test_recommendation_without_a_readable_title_is_honest() -> None:
    """Recommendations without a readable title are named as such, not dropped silently."""
    advisor = SimpleNamespace(active_recommendations=[SimpleNamespace(summary=dict)])
    entity = IdmHeatpumpConversationEntity(_coordinator({}), advisor)
    answer = await _answer(entity, "Welche Empfehlung gibt es?", "de")
    assert "keinen lesbaren Titel" in answer


async def test_energy_answer_without_values_stays_honest() -> None:
    entity = IdmHeatpumpConversationEntity(_coordinator({}), None)
    answer = await _answer(entity, "Wie ist der Verbrauch?", "de")
    assert "keine Verbrauchswerte" in answer


async def test_learning_answer_reports_the_local_summary() -> None:
    """With learning enabled the agent sums up days, hours and ready bins."""
    from unittest.mock import MagicMock

    learning = SimpleNamespace(summary=lambda now: {"total_days": 2, "total_hours": 5.5, "ready_bins": 4})
    coordinator = MagicMock()
    coordinator.data = {}
    coordinator.unused_registers = frozenset()
    coordinator.last_update_success = True
    coordinator.config_entry = MagicMock(
        entry_id="e1",
        options={},
        runtime_data=SimpleNamespace(ai_advisor=SimpleNamespace(learning_enabled=True, learning=learning)),
    )
    entity = IdmHeatpumpConversationEntity(coordinator, None)
    answer = await _answer(entity, "Lernstatus?", "de")
    assert "Lokales Lernen" in answer
    assert "2 Tage" in answer
    assert "5,5 Stunden" in answer
    assert "4 Betriebsbereiche" in answer


async def test_pv_answer_without_values_stays_honest() -> None:
    entity = IdmHeatpumpConversationEntity(_coordinator({}), None)
    answer = await _answer(entity, "Wie ist der PV-Überschuss?", "de")
    assert "keine PV-Daten" in answer


async def test_status_answer_reports_an_unreadable_mode() -> None:
    """A status question without fault words and without a readable mode says so."""
    entity = IdmHeatpumpConversationEntity(_coordinator({}), None)
    answer = await _answer(entity, "Wie ist der Status?", "de")
    assert "Betriebsmodus gerade nicht lesen" in answer


async def test_status_answer_falls_back_to_the_bare_mode_without_an_explanation(monkeypatch) -> None:
    """If the reason composer cannot explain a readable mode, the answer still names the mode."""
    entity = IdmHeatpumpConversationEntity(_coordinator({"hp_operating_mode": 1}), None)
    monkeypatch.setattr(assist_agent, "compose_operation_reason", lambda *_args, **_kwargs: None)

    answer = await _answer(entity, "Wie ist der Status?", "de")

    assert "Betriebsmodus" in answer


async def test_a_negative_non_outdoor_temperature_is_not_spoken() -> None:
    """A small negative tank or flow reading is a plausibility gap, not a value."""
    entity = IdmHeatpumpConversationEntity(_coordinator({"dhw_temp_top": -5.0}), None)
    answer = await _answer(entity, "Wie ist der Warmwasserzustand?", "de")
    assert "plausiblen Temperaturen" in answer
    assert "-5" not in answer


async def test_a_non_numeric_reading_is_not_spoken() -> None:
    entity = IdmHeatpumpConversationEntity(_coordinator({"dhw_temp_top": "47"}), None)
    answer = await _answer(entity, "Wie ist der Warmwasserzustand?", "de")
    assert "plausiblen Temperaturen" in answer
    assert "47" not in answer


def test_french_routing_maps_utterances() -> None:
    assert _route_intent("Pourquoi la pompe à chaleur tourne ?") == "why_running"
    assert _route_intent("Quelle est la température de départ ?") == "temperature"
    assert _route_intent("Comment va l'eau chaude ?") == "hot_water"
    assert _route_intent("Quelle est la consommation ?") == "energy"
    assert _route_intent("Y a-t-il une panne ?") == "status"
    assert _route_intent("Une recommandation ?") == "recommendation"
    assert _route_intent("Aide") == "help"


async def test_french_help_and_temperature_answers() -> None:
    entity = IdmHeatpumpConversationEntity(_coordinator({}), None)
    help_fr = await _answer(entity, "Aide", "fr")
    assert "pompe à chaleur" in help_fr

    data = {"outdoor_temp": 3.5, "hp_flow_temp": 40.2}
    entity_temp = IdmHeatpumpConversationEntity(_coordinator(data), None)
    answer = await _answer(entity_temp, "Quelle est la température ?", "fr")
    assert "température extérieure: 3,5" in answer or "température extérieure: 3.5" in answer
    assert "°C" in answer


async def test_french_energy_and_fault_answers() -> None:
    data = {"power_consumption_hp": 2.1, "calculated_cop": 3.8}
    entity = IdmHeatpumpConversationEntity(_coordinator(data), None)
    answer = await _answer(entity, "Quelle est la consommation ?", "fr")
    assert "kW" in answer
    assert "COP" in answer

    fault = IdmHeatpumpConversationEntity(_coordinator({"hp_sum_alarm": 1}), None)
    ans = await _answer(fault, "Y a-t-il une panne ?", "fr")
    assert "alarme" in ans


async def test_fault_question_takes_priority_over_measurement_topics() -> None:
    entity = IdmHeatpumpConversationEntity(_coordinator({"error_number": 42, "dhw_temp_top": 47.0}), None)
    for question in ("Störung beim Warmwasser?", "Sammelstörung?", "Fehler beim PV-Überschuss?", "Stoerung?"):
        assert "Fehlercode 42" in await _answer(entity, question)
    assert "42" in await _answer(entity, "Any hot water faults?", "en")
    assert "42" in await _answer(entity, "Erreur de température ?", "fr")
    assert _route_intent("default temperature") == "temperature"


async def test_outdoor_temperature_filters_uninitialized_but_preserves_frost() -> None:
    entity = IdmHeatpumpConversationEntity(_coordinator({"outdoor_temp": -327.33}), None)
    assert "327" not in await _answer(entity, "Außentemperatur?")
    entity = IdmHeatpumpConversationEntity(_coordinator({"outdoor_temp": -12.5}), None)
    assert "-12,5" in await _answer(entity, "Außentemperatur?")
