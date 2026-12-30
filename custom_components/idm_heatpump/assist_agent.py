"""Deterministic local Assist agent answering natural-language plant questions.

The integration ships a ``conversation`` entity so users can ask Home
Assistant's Assist (text or voice) about their heat pump: ``Warum läuft die
Wärmepumpe gerade?``, ``Welche Empfehlung gibt es?``, ``Was ist die wichtigste
Empfehlung?``, ``Comment va l'eau chaude ?``.  Everything is answered locally and deterministically — keyword
routing onto the coordinator snapshot, the operation-reason composer and the
read-only predictive advisor.  No utterance leaves the instance and no language
model is involved.

The agent's own answer fragments are localized in ``_MESSAGES`` and
``_TEMPERATURE_LABELS``.  The deeper advisor content (operation reason,
analysis render, recommendation titles) currently speaks German and English
only, so for any other language those parts fall back to English via
``_content_language`` until the advisor tables are translated too.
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
from .const import CONF_HEATING_CIRCUITS, THERMAL_POWER_REGISTERS, select_thermal_power
from .entity import IdmCoordinatorEntityBase, build_entity_unique_id
from .predictive_advisor import PredictiveAdvisor, Recommendation, top_focus_recommendation
from .temperature_plausibility import is_uninitialized_temperature

_LOGGER = logging.getLogger(__name__)

#: Answer languages the agent ships. ``en`` is the fallback for any fragment a
#: language omits; add a language by adding its ``_MESSAGES``/``_HELP_TEXT``/
#: ``_TEMPERATURE_LABELS`` entries and extending this tuple.
_SUPPORTED_LANGUAGES: Final[tuple[str, ...]] = ("de", "en", "fr", "es", "it", "nl", "pl", "cs", "ro")

#: Keyword routing table: first matching group wins, so the most specific
#: questions (why → recommendation) are checked before the generic status.
_INTENT_KEYWORDS: tuple[tuple[tuple[str, ...], str], ...] = (
    # Checked first: the Top-1 question must not fall through to the list answer.
    (
        (
            "wichtigste empfehlung",
            "wichtigste möglichkeit",
            "top empfehlung",
            "top recommendation",
            "most important recommendation",
            "top priority",
            "plus importante recommandation",
            "recomendación más importante",
            "belangrijkste aanbeveling",
            "najważniejsze zalecenie",
            "nejdůležitější doporučení",
            "cea mai importantă recomandare",
        ),
        "top_focus",
    ),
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
            "qu'est-ce qui a changé",
            "a changé",
            "changement",
            "plus d'énergie",
            "cambió",
            "cambiado",
            "más energía",
            "cambiato",
            "più energia",
            "veranderd",
            "meer energie",
            "zmieniło",
            "więcej energii",
            "změnilo",
            "více energie",
            "schimbat",
            "mai multă energie",
        ),
        "changes",
    ),
    (
        (
            "taktung",
            "taktet",
            "verdichterstarts",
            "cycling",
            "compressor starts",
            "cyclage",
            "cycle court",
            "démarrages",
            "ciclos",
            "arranques",
            "cicli",
            "avvii",
            "cycli",
            "starts",
            "cykle",
            "starty",
            "cicluri",
            "porniri",
        ),
        "cycling",
    ),
    (
        (
            "daten fehlen",
            "daten fehlen noch",
            "missing data",
            "missing evidence",
            "datenqualität",
            "données manquantes",
            "qualité des données",
            "faltan datos",
            "calidad de datos",
            "dati mancanti",
            "qualità dei dati",
            "ontbrekende data",
            "datakwaliteit",
            "brakujące dane",
            "jakość danych",
            "chybějící data",
            "kvalita dat",
            "date lipsă",
            "calitatea datelor",
        ),
        "data_quality",
    ),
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
            "a aidé",
            "amélioré",
            "évaluation",
            "ayudó",
            "mejorado",
            "evaluación",
            "aiutato",
            "migliorato",
            "geholpen",
            "verbeterd",
            "pomogło",
            "poprawiło",
            "pomohlo",
            "zlepšilo",
            "ajutat",
            "îmbunătățit",
        ),
        "optimization",
    ),
    (
        (
            "lernstatus",
            "gelernt",
            "baseline",
            "vergleichs cop",
            "learning",
            "learned",
            "apprentissage",
            "appris",
            "aprendizaje",
            "aprendido",
            "apprendimento",
            "appreso",
            "leren",
            "geleerd",
            "uczenie",
            "nauczone",
            "učení",
            "naučené",
            "învățare",
            "învățat",
        ),
        "learning",
    ),
    (
        (
            "pv",
            "solar",
            "solaire",
            "überschuss",
            "surplus",
            "photovoltaik",
            "photovoltaïque",
            "excedente",
            "fotovoltaica",
            "fotovoltaico",
            "zonne",
            "overschot",
            "fotovoltaïsch",
            "słoneczna",
            "nadwyżka",
            "fotowoltaika",
            "solární",
            "přebytek",
            "fotovoltaika",
            "solar",
            "fotovoltaic",
        ),
        "pv",
    ),
    (
        (
            "empfehlung",
            "empfiehl",
            "optimier",
            "recommend",
            "advice",
            "optimi",
            "recommandation",
            "conseil",
            "recommande",
            "recomendación",
            "consejo",
            "optimizar",
            "raccomandazione",
            "consiglio",
            "ottimizzare",
            "aanbeveling",
            "advies",
            "optimaliseren",
            "rekomendacja",
            "zalecenie",
            "optymalizować",
            "doporučení",
            "rada",
            "optimalizovat",
            "recomandare",
            "sfat",
            "optimizare",
        ),
        "recommendation",
    ),
    (
        (
            "warum",
            "why",
            "läuft die",
            "running",
            "pourquoi",
            "tourne",
            "fonctionne",
            "por qué",
            "funciona",
            "corre",
            "perché",
            "funziona",
            "gira",
            "waarom",
            "draait",
            "werkt",
            "dlaczego",
            "pracuje",
            "działa",
            "proč",
            "běží",
            "funguje",
            "de ce",
            "funcționează",
            "merge",
        ),
        "why_running",
    ),
    (
        (
            "warmwasser",
            "speicher",
            "hot water",
            "dhw",
            "storage tank",
            "eau chaude",
            "ballon",
            "sanitaire",
            "agua caliente",
            "sanitaria",
            "acqua calda",
            "warm water",
            "tapwater",
            "ciepła woda",
            "teplá voda",
            "apă caldă",
            "menajeră",
        ),
        "hot_water",
    ),
    (
        (
            "temperatur",
            "vorlauf",
            "rücklauf",
            "außen",
            "temperature",
            "flow",
            "return",
            "outdoor",
            "température",
            "départ",
            "retour",
            "extérieur",
            "temperatura",
            "impulsión",
            "retorno",
            "exterior",
            "mandata",
            "ritorno",
            "esterna",
            "temperatuur",
            "aanvoer",
            "retour",
            "buiten",
            "zasilanie",
            "powrót",
            "zewnętrzna",
            "teplota",
            "výstup",
            "vstup",
            "venkovní",
            "temperatură",
            "tur",
            "retur",
            "exterioară",
        ),
        "temperature",
    ),
    (
        (
            "verbrauch",
            "energie",
            "cop",
            "strom",
            "energy",
            "consumption",
            "power",
            "consommation",
            "énergie",
            "courant",
            "puissance",
            "consumo",
            "energía",
            "potencia",
            "energia",
            "potenza",
            "verbruik",
            "vermogen",
            "zużycie",
            "moc",
            "spotřeba",
            "výkon",
            "consum",
            "putere",
        ),
        "energy",
    ),
    (
        (
            "status",
            "störung",
            "fehler",
            "state",
            "error",
            "fault",
            "alarm",
            "statut",
            "erreur",
            "défaut",
            "panne",
            "alarme",
            "estado",
            "fallo",
            "avería",
            "alarma",
            "stato",
            "guasto",
            "allarme",
            "storing",
            "fout",
            "błąd",
            "awaria",
            "stav",
            "chyba",
            "porucha",
            "stare",
            "eroare",
            "defecțiune",
            "alarmă",
        ),
        "status",
    ),
    (
        (
            "hilfe",
            "help",
            "was kannst du",
            "what can you",
            "aide",
            "que peux-tu",
            "que sais-tu",
            "ayuda",
            "qué puedes",
            "aiuto",
            "cosa puoi",
            "wat kun je",
            "pomoc",
            "co możesz",
            "co umíš",
            "ajutor",
            "ce poți",
        ),
        "help",
    ),
)

_FAULT_KEYWORDS: Final[tuple[str, ...]] = (
    "störung",
    "stoerung",
    "sammelstörung",
    "sammelstoerung",
    "fehler",
    "error",
    "fault",
    "alarm",
    "erreur",
    "défaut",
    "panne",
    "alarme",
    "fallo",
    "avería",
    "alarma",
    "guasto",
    "allarme",
    "storing",
    "fout",
    "błąd",
    "awaria",
    "chyba",
    "porucha",
    "eroare",
    "defecțiune",
    "alarmă",
)
_EXACT_KEYWORDS: Final[frozenset[str]] = frozenset({"cop", "state", "flow", "pv"})

#: Register keys the temperature answer iterates, in display order.
_TEMPERATURE_KEYS: Final[tuple[str, ...]] = (
    "outdoor_temp",
    "hp_flow_temp",
    "hp_return_temp",
    "dhw_temp_top",
)

_TEMPERATURE_LABELS: Final[dict[str, dict[str, str]]] = {
    "en": {
        "outdoor_temp": "outdoor temperature",
        "hp_flow_temp": "flow temperature",
        "hp_return_temp": "return temperature",
        "dhw_temp_top": "hot-water temperature",
    },
    "de": {
        "outdoor_temp": "Außentemperatur",
        "hp_flow_temp": "Vorlauftemperatur",
        "hp_return_temp": "Rücklauftemperatur",
        "dhw_temp_top": "Warmwassertemperatur",
    },
    "fr": {
        "outdoor_temp": "température extérieure",
        "hp_flow_temp": "température de départ",
        "hp_return_temp": "température de retour",
        "dhw_temp_top": "température d'eau chaude",
    },
    "es": {
        "outdoor_temp": "temperatura exterior",
        "hp_flow_temp": "temperatura de impulsión",
        "hp_return_temp": "temperatura de retorno",
        "dhw_temp_top": "temperatura del agua caliente",
    },
    "it": {
        "outdoor_temp": "temperatura esterna",
        "hp_flow_temp": "temperatura di mandata",
        "hp_return_temp": "temperatura di ritorno",
        "dhw_temp_top": "temperatura dell'acqua calda",
    },
    "nl": {
        "outdoor_temp": "buitentemperatuur",
        "hp_flow_temp": "aanvoertemperatuur",
        "hp_return_temp": "retourtemperatuur",
        "dhw_temp_top": "warmwatertemperatuur",
    },
    "pl": {
        "outdoor_temp": "temperatura zewnętrzna",
        "hp_flow_temp": "temperatura zasilania",
        "hp_return_temp": "temperatura powrotu",
        "dhw_temp_top": "temperatura ciepłej wody",
    },
    "cs": {
        "outdoor_temp": "venkovní teplota",
        "hp_flow_temp": "výstupní teplota",
        "hp_return_temp": "vstupní teplota",
        "dhw_temp_top": "teplota teplé vody",
    },
    "ro": {
        "outdoor_temp": "temperatura exterioară",
        "hp_flow_temp": "temperatura de tur",
        "hp_return_temp": "temperatura de retur",
        "dhw_temp_top": "temperatura apei calde",
    },
}

_HELP_TEXT: Final[dict[str, str]] = {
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
    "fr": (
        "Je réponds aux questions sur votre pompe à chaleur IDM : « Pourquoi la "
        "pompe à chaleur tourne-t-elle ? », « Une recommandation ? », « Comment "
        "va l'eau chaude ? », « Quelles sont les températures ? », « Quelle est "
        "la consommation ? » et « Quel est l'état ? »."
        " Également : « Qu'est-ce qui a changé ? », « Comment évolue le cyclage ? », "
        "« Cela a-t-il aidé ? » et « Quelles données manquent ? »."
    ),
    "es": (
        "Respondo preguntas sobre su bomba de calor IDM: « ¿Por qué funciona la "
        "bomba de calor? », « ¿Alguna recomendación? », « ¿Cómo está el agua "
        "caliente? », « ¿Cuáles son las temperaturas? », « ¿Cuál es el consumo? » "
        "y « ¿Cuál es el estado? ». También: « ¿Qué ha cambiado? », « ¿Cómo "
        "evoluciona el ciclado? », « ¿Ha ayudado? » y « ¿Qué datos faltan? »."
    ),
    "it": (
        "Rispondo a domande sulla tua pompa di calore IDM: « Perché la pompa di "
        "calore è in funzione? », « Qualche raccomandazione? », « Come va l'acqua "
        "calda? », « Quali sono le temperature? », « Qual è il consumo? » e « Qual è "
        "lo stato? ». Inoltre: « Cosa è cambiato? », « Come evolve il ciclaggio? », "
        "« Ha aiutato? » e « Quali dati mancano? »."
    ),
    "nl": (
        'Ik beantwoord vragen over uw IDM-warmtepomp: "Waarom draait de warmtepomp?", '
        '"Een aanbeveling?", "Hoe is het warme water?", "Wat zijn de temperaturen?", '
        '"Wat is het verbruik?" en "Wat is de status?". Ook: "Wat is er veranderd?", '
        '"Hoe ontwikkelt het cyclen zich?", "Heeft het geholpen?" en "Welke gegevens ontbreken?".'
    ),
    "pl": (
        "Odpowiadam na pytania o pompę ciepła IDM: „Dlaczego pompa ciepła pracuje?”, "
        "„Jakieś zalecenie?”, „Jaka jest ciepła woda?”, „Jakie są temperatury?”, "
        "„Jakie jest zużycie?” i „Jaki jest status?”. Ponadto: „Co się zmieniło?”, "
        "„Jak rozwija się taktowanie?”, „Czy pomogło?” i „Jakich danych brakuje?”."
    ),
    "cs": (
        "Odpovídám na dotazy o vašem tepelném čerpadle IDM: „Proč tepelné čerpadlo "
        "běží?“, „Nějaké doporučení?“, „Jaká je teplá voda?“, „Jaké jsou teploty?“, "
        "„Jaká je spotřeba?“ a „Jaký je stav?“. Dále: „Co se změnilo?“, „Jak se "
        "vyvíjí taktování?“, „Pomohlo to?“ a „Jaká data chybí?“."
    ),
    "ro": (
        "Răspund la întrebări despre pompa de căldură IDM: „De ce funcționează pompa "
        "de căldură?”, „Vreo recomandare?”, „Cum este apa caldă?”, „Care sunt "
        "temperaturile?”, „Care este consumul?” și „Care este starea?”. De asemenea: "
        "„Ce s-a schimbat?”, „Cum evoluează ciclarea?”, „A ajutat?” și „Ce date lipsesc?”."
    ),
}

#: Localized answer fragments. The key is the fragment name; ``en`` is the
#: source of truth and the fallback for any language that omits a fragment.
_MESSAGES: Final[dict[str, dict[str, str]]] = {
    "en": {
        "update_failed": "The last update failed. I cannot reliably assess the current plant state.",
        "no_history": "Shared analysis has no history yet. Enable the predictive or AI advisor to collect evidence.",
        "no_operating_state": "I cannot read the operating state right now.",
        "no_recommendation": "The predictive advisor has no active recommendation right now.",
        "no_recommendation_title": "The predictive advisor has recommendations, but no readable title.",
        "current": "Current",
        "suggested": "Suggested",
        "confidence": "Confidence",
        "current_recommendations": "Current recommendations",
        "no_temperatures": "I have no plausible temperatures right now.",
        "electrical_power": "electrical power",
        "thermal_power": "thermal power",
        "instantaneous_cop": "Instantaneous COP",
        "no_consumption": "I have no consumption values right now.",
        "learning_disabled": "Local statistical learning is not enabled.",
        "learning_summary": "Local learning: {days} days and {hours} hours collected; {ready} operating bins have a ready baseline COP.",
        "pv_surplus": "PV surplus",
        "pv_production": "PV production",
        "no_pv": "I have no PV values from the heat pump right now.",
        "fault_code": "There is an active fault (error code {error_no}).",
        "plant_alarm": "There is an active plant alarm.",
        "fault_unavailable": "Fault indications are unavailable; I cannot confirm or rule out a fault.",
        "no_active_fault": "The available indications show no active faults right now.",
        "no_mode": "I cannot read the operating mode right now.",
        "operating_mode": "operating mode",
    },
    "de": {
        "update_failed": "Die letzte Aktualisierung ist fehlgeschlagen. Ich kann den aktuellen Anlagenzustand nicht zuverlässig beurteilen.",
        "no_history": "Die gemeinsame Auswertung hat noch keine Historie. Aktiviere den Predictive Advisor oder KI-Berater, um Daten zu sammeln.",
        "no_operating_state": "Ich kann den Betriebszustand gerade nicht lesen.",
        "no_recommendation": "Der predictive Advisor hat im Moment keine aktive Empfehlung.",
        "no_recommendation_title": "Der predictive Advisor hat Empfehlungen, aber keinen lesbaren Titel.",
        "current": "Aktuell",
        "suggested": "Vorschlag",
        "confidence": "Konfidenz",
        "current_recommendations": "Aktuelle Empfehlungen",
        "no_temperatures": "Ich habe gerade keine plausiblen Temperaturen.",
        "electrical_power": "Elektrische Leistung",
        "thermal_power": "Thermische Leistung",
        "instantaneous_cop": "Momentaner COP",
        "no_consumption": "Ich habe gerade keine Verbrauchswerte.",
        "learning_disabled": "Das lokale statistische Lernen ist nicht aktiviert.",
        "learning_summary": "Lokales Lernen: {days} Tage und {hours} Stunden gesammelt; {ready} Betriebsbereiche haben eine belastbare Vergleichs-COP-Basis.",
        "pv_surplus": "PV-Überschuss",
        "pv_production": "PV-Erzeugung",
        "no_pv": "Ich habe gerade keine PV-Daten von der Wärmepumpe.",
        "fault_code": "Es liegt eine Störung vor (Fehlercode {error_no}).",
        "plant_alarm": "Es liegt eine Sammelstörung vor.",
        "fault_unavailable": "Die Störungsmeldungen sind gerade nicht lesbar; ich kann eine Störung weder bestätigen noch ausschließen.",
        "no_active_fault": "Die verfügbaren Meldungen zeigen aktuell keine Störung an.",
        "no_mode": "Ich kann den Betriebsmodus gerade nicht lesen.",
        "operating_mode": "Betriebsmodus",
    },
    "fr": {
        "update_failed": "La dernière mise à jour a échoué. Je ne peux pas évaluer l'état actuel de l'installation de façon fiable.",
        "no_history": "L'analyse partagée n'a pas encore d'historique. Activez le predictive advisor ou le conseiller IA pour collecter des données.",
        "no_operating_state": "Je ne peux pas lire l'état de fonctionnement pour le moment.",
        "no_recommendation": "Le predictive advisor n'a aucune recommandation active pour le moment.",
        "no_recommendation_title": "Le predictive advisor a des recommandations, mais aucun titre lisible.",
        "current": "Actuel",
        "suggested": "Suggéré",
        "confidence": "Confiance",
        "current_recommendations": "Recommandations actuelles",
        "no_temperatures": "Je n'ai aucune température plausible pour le moment.",
        "electrical_power": "puissance électrique",
        "thermal_power": "puissance thermique",
        "instantaneous_cop": "COP instantané",
        "no_consumption": "Je n'ai aucune valeur de consommation pour le moment.",
        "learning_disabled": "L'apprentissage statistique local n'est pas activé.",
        "learning_summary": "Apprentissage local : {days} jours et {hours} heures collectés ; {ready} plages de fonctionnement ont une base COP de référence fiable.",
        "pv_surplus": "Surplus PV",
        "pv_production": "Production PV",
        "no_pv": "Je n'ai aucune donnée PV de la pompe à chaleur pour le moment.",
        "fault_code": "Il y a un défaut actif (code d'erreur {error_no}).",
        "plant_alarm": "Il y a une alarme active sur l'installation.",
        "fault_unavailable": "Les indications de défaut sont indisponibles ; je ne peux ni confirmer ni exclure un défaut.",
        "no_active_fault": "Les indications disponibles ne montrent aucun défaut actif pour le moment.",
        "no_mode": "Je ne peux pas lire le mode de fonctionnement pour le moment.",
        "operating_mode": "mode de fonctionnement",
    },
    "es": {
        "update_failed": "La última actualización falló. No puedo evaluar el estado actual de la instalación de forma fiable.",
        "no_history": "El análisis compartido aún no tiene historial. Active el predictive advisor o el asesor de IA para recopilar datos.",
        "no_operating_state": "No puedo leer el estado de funcionamiento ahora mismo.",
        "no_recommendation": "El predictive advisor no tiene ninguna recomendación activa ahora mismo.",
        "no_recommendation_title": "El predictive advisor tiene recomendaciones, pero sin título legible.",
        "current": "Actual",
        "suggested": "Sugerido",
        "confidence": "Confianza",
        "current_recommendations": "Recomendaciones actuales",
        "no_temperatures": "No tengo temperaturas plausibles ahora mismo.",
        "electrical_power": "potencia eléctrica",
        "thermal_power": "potencia térmica",
        "instantaneous_cop": "COP instantáneo",
        "no_consumption": "No tengo valores de consumo ahora mismo.",
        "learning_disabled": "El aprendizaje estadístico local no está activado.",
        "learning_summary": "Aprendizaje local: {days} días y {hours} horas recopilados; {ready} rangos de funcionamiento tienen una base COP de referencia fiable.",
        "pv_surplus": "Excedente PV",
        "pv_production": "Producción PV",
        "no_pv": "No tengo datos PV de la bomba de calor ahora mismo.",
        "fault_code": "Hay un fallo activo (código de error {error_no}).",
        "plant_alarm": "Hay una alarma activa en la instalación.",
        "fault_unavailable": "Las indicaciones de fallo no están disponibles; no puedo confirmar ni descartar un fallo.",
        "no_active_fault": "Las indicaciones disponibles no muestran fallos activos ahora mismo.",
        "no_mode": "No puedo leer el modo de funcionamiento ahora mismo.",
        "operating_mode": "modo de funcionamiento",
    },
    "it": {
        "update_failed": "L'ultimo aggiornamento non è riuscito. Non posso valutare in modo affidabile lo stato attuale dell'impianto.",
        "no_history": "L'analisi condivisa non ha ancora uno storico. Attiva il predictive advisor o il consulente IA per raccogliere dati.",
        "no_operating_state": "Non riesco a leggere lo stato di funzionamento in questo momento.",
        "no_recommendation": "Il predictive advisor non ha raccomandazioni attive in questo momento.",
        "no_recommendation_title": "Il predictive advisor ha raccomandazioni, ma nessun titolo leggibile.",
        "current": "Attuale",
        "suggested": "Suggerito",
        "confidence": "Confidenza",
        "current_recommendations": "Raccomandazioni attuali",
        "no_temperatures": "Non ho temperature plausibili in questo momento.",
        "electrical_power": "potenza elettrica",
        "thermal_power": "potenza termica",
        "instantaneous_cop": "COP istantaneo",
        "no_consumption": "Non ho valori di consumo in questo momento.",
        "learning_disabled": "L'apprendimento statistico locale non è abilitato.",
        "learning_summary": "Apprendimento locale: {days} giorni e {hours} ore raccolti; {ready} intervalli operativi hanno una base COP di riferimento affidabile.",
        "pv_surplus": "Surplus PV",
        "pv_production": "Produzione PV",
        "no_pv": "Non ho dati PV dalla pompa di calore in questo momento.",
        "fault_code": "C'è un guasto attivo (codice di errore {error_no}).",
        "plant_alarm": "C'è un allarme attivo sull'impianto.",
        "fault_unavailable": "Le indicazioni di guasto non sono disponibili; non posso confermare né escludere un guasto.",
        "no_active_fault": "Le indicazioni disponibili non mostrano guasti attivi in questo momento.",
        "no_mode": "Non riesco a leggere la modalità di funzionamento in questo momento.",
        "operating_mode": "modalità di funzionamento",
    },
    "nl": {
        "update_failed": "De laatste update is mislukt. Ik kan de huidige installatiestatus niet betrouwbaar beoordelen.",
        "no_history": "De gedeelde analyse heeft nog geen historie. Schakel de predictive advisor of AI-adviseur in om gegevens te verzamelen.",
        "no_operating_state": "Ik kan de bedrijfstoestand nu niet lezen.",
        "no_recommendation": "De predictive advisor heeft nu geen actieve aanbeveling.",
        "no_recommendation_title": "De predictive advisor heeft aanbevelingen, maar geen leesbare titel.",
        "current": "Huidig",
        "suggested": "Voorgesteld",
        "confidence": "Betrouwbaarheid",
        "current_recommendations": "Huidige aanbevelingen",
        "no_temperatures": "Ik heb nu geen plausibele temperaturen.",
        "electrical_power": "elektrisch vermogen",
        "thermal_power": "thermisch vermogen",
        "instantaneous_cop": "Momentane COP",
        "no_consumption": "Ik heb nu geen verbruikswaarden.",
        "learning_disabled": "Lokaal statistisch leren is niet ingeschakeld.",
        "learning_summary": "Lokaal leren: {days} dagen en {hours} uur verzameld; {ready} bedrijfsbereiken hebben een betrouwbare basis-COP.",
        "pv_surplus": "PV-overschot",
        "pv_production": "PV-productie",
        "no_pv": "Ik heb nu geen PV-gegevens van de warmtepomp.",
        "fault_code": "Er is een actieve storing (foutcode {error_no}).",
        "plant_alarm": "Er is een actief installatiealarm.",
        "fault_unavailable": "Storingsindicaties zijn niet beschikbaar; ik kan een storing niet bevestigen of uitsluiten.",
        "no_active_fault": "De beschikbare indicaties tonen nu geen actieve storingen.",
        "no_mode": "Ik kan de bedrijfsmodus nu niet lezen.",
        "operating_mode": "bedrijfsmodus",
    },
    "pl": {
        "update_failed": "Ostatnia aktualizacja nie powiodła się. Nie mogę wiarygodnie ocenić bieżącego stanu instalacji.",
        "no_history": "Wspólna analiza nie ma jeszcze historii. Włącz predictive advisor lub doradcę AI, aby zbierać dane.",
        "no_operating_state": "Nie mogę teraz odczytać stanu pracy.",
        "no_recommendation": "Predictive advisor nie ma teraz żadnego aktywnego zalecenia.",
        "no_recommendation_title": "Predictive advisor ma zalecenia, ale bez czytelnego tytułu.",
        "current": "Bieżące",
        "suggested": "Sugerowane",
        "confidence": "Pewność",
        "current_recommendations": "Bieżące zalecenia",
        "no_temperatures": "Nie mam teraz wiarygodnych temperatur.",
        "electrical_power": "moc elektryczna",
        "thermal_power": "moc cieplna",
        "instantaneous_cop": "Bieżący COP",
        "no_consumption": "Nie mam teraz wartości zużycia.",
        "learning_disabled": "Lokalne uczenie statystyczne nie jest włączone.",
        "learning_summary": "Uczenie lokalne: zebrano {days} dni i {hours} godzin; {ready} zakresów pracy ma wiarygodną bazę COP porównawczego.",
        "pv_surplus": "Nadwyżka PV",
        "pv_production": "Produkcja PV",
        "no_pv": "Nie mam teraz danych PV z pompy ciepła.",
        "fault_code": "Występuje aktywna awaria (kod błędu {error_no}).",
        "plant_alarm": "Występuje aktywny alarm instalacji.",
        "fault_unavailable": "Wskazania awarii są niedostępne; nie mogę potwierdzić ani wykluczyć awarii.",
        "no_active_fault": "Dostępne wskazania nie pokazują teraz żadnych aktywnych awarii.",
        "no_mode": "Nie mogę teraz odczytać trybu pracy.",
        "operating_mode": "tryb pracy",
    },
    "cs": {
        "update_failed": "Poslední aktualizace selhala. Nemohu spolehlivě posoudit aktuální stav instalace.",
        "no_history": "Sdílená analýza zatím nemá historii. Aktivujte predictive advisor nebo AI poradce pro sběr dat.",
        "no_operating_state": "Nyní nemohu přečíst provozní stav.",
        "no_recommendation": "Predictive advisor nemá nyní žádné aktivní doporučení.",
        "no_recommendation_title": "Predictive advisor má doporučení, ale bez čitelného názvu.",
        "current": "Aktuální",
        "suggested": "Navrženo",
        "confidence": "Spolehlivost",
        "current_recommendations": "Aktuální doporučení",
        "no_temperatures": "Nyní nemám žádné věrohodné teploty.",
        "electrical_power": "elektrický výkon",
        "thermal_power": "tepelný výkon",
        "instantaneous_cop": "Okamžitý COP",
        "no_consumption": "Nyní nemám žádné hodnoty spotřeby.",
        "learning_disabled": "Lokální statistické učení není povoleno.",
        "learning_summary": "Lokální učení: nasbíráno {days} dní a {hours} hodin; {ready} provozních rozsahů má spolehlivou srovnávací bázi COP.",
        "pv_surplus": "Přebytek PV",
        "pv_production": "Výroba PV",
        "no_pv": "Nyní nemám data PV z tepelného čerpadla.",
        "fault_code": "Je aktivní porucha (kód chyby {error_no}).",
        "plant_alarm": "Je aktivní alarm instalace.",
        "fault_unavailable": "Indikace poruch nejsou dostupné; nemohu poruchu potvrdit ani vyloučit.",
        "no_active_fault": "Dostupné indikace nyní neukazují žádné aktivní poruchy.",
        "no_mode": "Nyní nemohu přečíst provozní režim.",
        "operating_mode": "provozní režim",
    },
    "ro": {
        "update_failed": "Ultima actualizare a eșuat. Nu pot evalua în mod fiabil starea actuală a instalației.",
        "no_history": "Analiza partajată nu are încă istoric. Activează predictive advisor sau consilierul IA pentru a colecta date.",
        "no_operating_state": "Nu pot citi starea de funcționare acum.",
        "no_recommendation": "Predictive advisor nu are nicio recomandare activă acum.",
        "no_recommendation_title": "Predictive advisor are recomandări, dar fără un titlu lizibil.",
        "current": "Actual",
        "suggested": "Sugerat",
        "confidence": "Încredere",
        "current_recommendations": "Recomandări actuale",
        "no_temperatures": "Nu am temperaturi plauzibile acum.",
        "electrical_power": "putere electrică",
        "thermal_power": "putere termică",
        "instantaneous_cop": "COP instantaneu",
        "no_consumption": "Nu am valori de consum acum.",
        "learning_disabled": "Învățarea statistică locală nu este activată.",
        "learning_summary": "Învățare locală: {days} zile și {hours} ore colectate; {ready} intervale de funcționare au o bază COP de referință fiabilă.",
        "pv_surplus": "Surplus PV",
        "pv_production": "Producție PV",
        "no_pv": "Nu am date PV de la pompa de căldură acum.",
        "fault_code": "Există o defecțiune activă (cod de eroare {error_no}).",
        "plant_alarm": "Există o alarmă activă a instalației.",
        "fault_unavailable": "Indicațiile de defecțiune nu sunt disponibile; nu pot confirma sau exclude o defecțiune.",
        "no_active_fault": "Indicațiile disponibile nu arată defecțiuni active acum.",
        "no_mode": "Nu pot citi modul de funcționare acum.",
        "operating_mode": "mod de funcționare",
    },
}

#: Languages that render numbers with a comma decimal separator.
_COMMA_DECIMAL_LANGUAGES: Final[frozenset[str]] = frozenset({"de", "fr", "es", "it", "nl", "pl", "cs", "ro"})


def _t(language: str, key: str, **kwargs: Any) -> str:
    """Return a localized fragment, falling back to English for missing keys."""
    template = _MESSAGES.get(language, {}).get(key) or _MESSAGES["en"][key]
    return template.format(**kwargs) if kwargs else template


def _content_language(language: str) -> str:
    """Map an answer language to the language the advisor content supports."""
    return "de" if language == "de" else "en"


def _match_language(language: str | None) -> str:
    """Return the answer language for a conversation language tag."""
    tagged = (language or "").lower()
    for code in _SUPPORTED_LANGUAGES:
        if tagged.startswith(code):
            return code
    return "en"


def _asks_about_faults(utterance: str) -> bool:
    """Match fault words before topics such as hot water, PV or energy."""
    return any(word.startswith(_FAULT_KEYWORDS) for word in re.findall(r"\w+", utterance.lower()))


def _route_intent(utterance: str) -> str:
    """Return the intent id for an utterance (lowercased, punctuation split)."""
    text = " ".join(re.sub(r"[^\w\s]", " ", utterance.lower()).split())
    if _asks_about_faults(text):
        return "status"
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
    return text.replace(".", ",") if language in _COMMA_DECIMAL_LANGUAGES else text


class IdmHeatpumpConversationEntity(IdmCoordinatorEntityBase, ConversationEntity):
    """Assist agent answering plant questions from the local snapshot."""

    _attr_translation_key = "assist_agent"
    _attr_entity_category = None

    @property
    def supported_languages(self) -> list[str]:
        """Return the languages this agent answers in (abstract in HA)."""
        return list(_SUPPORTED_LANGUAGES)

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
        content_language = _content_language(language)
        if intent_id != "help" and getattr(self.coordinator, "last_update_success", True) is False:
            return _t(language, "update_failed")
        if intent_id in ("changes", "cycling", "data_quality", "optimization"):
            history = getattr(self.coordinator, "analysis_history", None)
            if not isinstance(history, AnalysisHistory):
                return _t(language, "no_history")
            return render_analysis(history.analysis(), content_language, topic=intent_id)
        unused: frozenset[str] = getattr(self.coordinator, "unused_registers", frozenset())
        if intent_id == "why_running":
            reason = compose_operation_reason(
                data,
                demand_reason=(
                    str(data["web_demand_reason"]) if isinstance(data.get("web_demand_reason"), str) else None
                ),
                circuits=self.circuits,
                unused_registers=unused,
                language=content_language,
            )
            if reason is not None:
                return reason.explanation
            return _t(language, "no_operating_state")
        if intent_id == "learning":
            return self._learning_answer(language)
        if intent_id == "pv":
            return self._pv_answer(data, language)
        if intent_id == "recommendation":
            return self._recommendation_answer(data, language)
        if intent_id == "top_focus":
            return self._recommendation_answer(data, language, top_only=True)
        if intent_id == "hot_water":
            return self._temperature_answer(data, language, ("dhw_temp_top",))
        if intent_id == "temperature":
            return self._temperature_answer(data, language, _TEMPERATURE_KEYS)
        if intent_id == "energy":
            return self._energy_answer(data, language)
        if intent_id == "status":
            is_fault_query = _asks_about_faults(utterance)
            return self._status_answer(data, language, is_fault_query=is_fault_query)
        return _HELP_TEXT.get(language, _HELP_TEXT["en"])

    def _recommendation_answer(self, data: Mapping[str, Any], language: str, *, top_only: bool = False) -> str:
        advisor = self._advisor
        content_language = _content_language(language)
        recommendations = list(getattr(advisor, "active_recommendations", None) or [])
        if top_only:
            # One spoken answer: the most severe active recommendation, confidence first as a tie-break.
            focus = top_focus_recommendation(
                [record for record in recommendations if isinstance(record, Recommendation)]
            )
            if focus is None:
                return _t(language, "no_recommendation")
            recommendations = [focus]
        if not recommendations:
            return _t(language, "no_recommendation")
        parts: list[str] = []
        for record in recommendations[:3]:
            summary = (
                record.summary(content_language)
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
                        values += f" {_t(language, 'current')}: " + str(record.current_value) + "."
                    if record.recommended_value is not None:
                        values += f" {_t(language, 'suggested')}: " + str(record.recommended_value) + "."
                    if top_only:
                        return build_top_focus_answer(title, confidence / 100.0, check, content_language)
                    parts.append(observed + values + f" {_t(language, 'confidence')}: {confidence}%. " + check)
                else:
                    parts.append(title)
        if not parts:
            return _t(language, "no_recommendation_title")
        intro = _t(language, "current_recommendations")
        return f"{intro} " + "; ".join(parts)

    def _temperature_answer(self, data: Mapping[str, Any], language: str, keys: tuple[str, ...]) -> str:
        parts: list[str] = []
        unused: frozenset[str] = getattr(self.coordinator, "unused_registers", frozenset())
        labels = _TEMPERATURE_LABELS.get(language, _TEMPERATURE_LABELS["en"])
        for key in keys:
            value = _number(data.get(key), key, unused)
            if value is None or is_uninitialized_temperature(value) or key not in labels:
                continue
            parts.append(f"{labels[key]}: {_format(value, language)} °C")
        if not parts:
            return _t(language, "no_temperatures")
        return "; ".join(parts) + "."

    def _energy_answer(self, data: Mapping[str, Any], language: str) -> str:
        unused: frozenset[str] = getattr(self.coordinator, "unused_registers", frozenset())
        power = _number(data.get("power_consumption_hp"), "power_consumption_hp", unused)
        thermal = select_thermal_power(_number(data.get(key), key, unused) for key in THERMAL_POWER_REGISTERS)
        cop = _number(data.get("calculated_cop"), "calculated_cop", unused)
        if cop is None:
            cop = _cop({key: value for key, value in data.items() if key not in unused})
        parts: list[str] = []
        if power is not None:
            parts.append(f"{_t(language, 'electrical_power')}: {_format(power, language)} kW")
        if thermal is not None:
            parts.append(f"{_t(language, 'thermal_power')}: {_format(thermal, language)} kW")
        if cop is not None and cop > 0:
            parts.append(f"{_t(language, 'instantaneous_cop')}: {_format(cop, language)}")
        if not parts:
            return _t(language, "no_consumption")
        return "; ".join(parts) + "."

    def _learning_answer(self, language: str) -> str:
        entry = getattr(self.coordinator, "config_entry", None)
        runtime_data = getattr(entry, "runtime_data", None)
        ai_advisor = getattr(runtime_data, "ai_advisor", None)
        if ai_advisor is None or not getattr(ai_advisor, "learning_enabled", False):
            return _t(language, "learning_disabled")
        totals = ai_advisor.learning.summary(time.time())
        days = int(totals.get("total_days") or 0)
        hours = float(totals.get("total_hours") or 0.0)
        ready = int(totals.get("ready_bins") or 0)
        return _t(language, "learning_summary", days=days, hours=_format(hours, language), ready=ready)

    def _pv_answer(self, data: Mapping[str, Any], language: str) -> str:
        unused: frozenset[str] = getattr(self.coordinator, "unused_registers", frozenset())
        surplus = _number(data.get("pv_surplus"), "pv_surplus", unused)
        production = _number(data.get("pv_production"), "pv_production", unused)
        parts: list[str] = []
        if surplus is not None:
            parts.append(f"{_t(language, 'pv_surplus')}: {_format(surplus, language)} kW")
        if production is not None:
            parts.append(f"{_t(language, 'pv_production')}: {_format(production, language)} kW")
        if not parts:
            return _t(language, "no_pv")
        return "; ".join(parts) + "."

    def _status_answer(self, data: Mapping[str, Any], language: str, *, is_fault_query: bool = False) -> str:
        unused: frozenset[str] = getattr(self.coordinator, "unused_registers", frozenset())
        content_language = _content_language(language)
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
            if has_error:
                return _t(language, "fault_code", error_no=error_no)
            return _t(language, "plant_alarm")

        if is_fault_query:
            alarm_known = "hp_sum_alarm" not in unused and isinstance(alarm, (bool, int)) and alarm in (0, 1)
            error_known = (
                "error_number" not in unused
                and isinstance(error_no, int)
                and not isinstance(error_no, bool)
                and error_no == 0
            )
            if not alarm_known and not error_known:
                return _t(language, "fault_unavailable")
            return _t(language, "no_active_fault")

        mode = data.get("hp_operating_mode")
        mode = (
            mode if isinstance(mode, int) and not isinstance(mode, bool) and "hp_operating_mode" not in unused else None
        )
        if mode is None:
            return _t(language, "no_mode")
        reason = compose_operation_reason(
            data,
            demand_reason=(str(data["web_demand_reason"]) if isinstance(data.get("web_demand_reason"), str) else None),
            circuits=self.circuits,
            unused_registers=unused,
            language=content_language,
        )
        if reason is not None:
            return reason.explanation
        label = _t(language, "operating_mode")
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


def build_top_focus_answer(
    title: str | None,
    confidence: float | None,
    first_check: str | None,
    language: str = "de",
) -> str:
    """Format a concise spoken answer for the highest-priority advisor recommendation."""
    is_en = language.startswith("en")
    if not title:
        return (
            "There is currently no active advisor recommendation."
            if is_en
            else "Aktuell liegt keine aktive Empfehlung des Anlagenberaters vor."
        )
    parts = [f"Top recommendation: {title}." if is_en else f"Wichtigste Empfehlung: {title}."]
    if confidence is not None:
        pct = round(confidence * 100) if confidence <= 1.0 else round(confidence)
        parts.append(f"Confidence: {pct}%." if is_en else f"Vertrauen: {pct} %.")
    if first_check:
        parts.append(f"First check: {first_check}." if is_en else f"Erster Prüfschritt: {first_check}.")
    return " ".join(parts)


__all__ = ["IdmHeatpumpConversationEntity", "build_top_focus_answer"]
