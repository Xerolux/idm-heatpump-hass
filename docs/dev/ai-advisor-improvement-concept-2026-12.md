# AI Advisor – Verbesserungs-, Optimierungs- und Feature-Konzept

> **Stand:** 2026-12-30  
> **Basis:** `idm_heatpump` (`custom_components/idm_heatpump/`) – aufbauend auf `docs/dev/ai-advisor-review-2026-11-04.md` und `docs/dev/predictive-advisor-roadmap.md`  
> **Leitprinzip:** Der Advisor bleibt **strikt read-only** (lesen, analysieren, erklären, empfehlen – keine automatischen Schreibzugriffe auf die Wärmepumpe).

---

## 1. Ist-Zustand (Kurzfassung)

Der Advisor-Bereich der Integration besteht aktuell aus drei klar getrennten Schichten:

1. **Deterministischer Analyse-Kern**  
   `predictive_advisor.py`, `advisor_analytics.py`, `advisor_engine.py`, `advisor_evidence.py`, `advisor_simulation.py`, `advisor_operation_reason.py`, `advisor_inputs.py`, `advisor_titles.py`  
   - Alle 9 Phasen der Predictive-Advisor-Roadmap sind implementiert.
   - Einheitliche Datenqualitätsprüfung, Beobachtungsstufen (`collecting` → `early_hints` → `recommending` → `established`), COP-Kennfeld, Gebäudemodell, PV-/Preis-Fenster, 24h-Plan, Änderungsanalyse (`advisor_changes`) und beobachtetes Heizkurven-Review (`advisor_optimization_review`).
2. **LLM- & Berichtsschicht (`ai_advisor.py`, `ai_advisor_entities.py`, `ai_cloud.py`, `ai_learning.py`)**  
   - Deterministischer Faktenbericht (`fact_report`) als sichere Basis.
   - Optionale Veredelung über lokales Ollama (`async_local_report`), Home Assistant AI Task (`async_ha_task_report`) oder Cloud-Provider (`async_cloud_report`).
   - Strikte numerische Allowlist (`cloud_facts`) und Zahlen-Guard (`guard_report`) verhindern Datenabfluss und erfundene Zahlenwerte.
3. **Interaktion & Ausgabe**  
   - `sensor.ai_report` / Metric-Sensoren / Report-Buttons (`ai_advisor_entities.py`),
   - deterministischer Assist-Agent (`assist_agent.py`, DE/EN/FR),
   - generierte Dashboard-Views (`dashboard_generator.py`).

### Zentrale Schwachstellen / Potenziale im Ist-Zustand
- **Reine Einmal-Berichte statt Dialog & Kontext:** Berichte sind statische Textblöcke ohne Vergleich zur vorherigen Empfehlung oder Nachverfolgung („Was hat sich seit dem letzten Bericht geändert?“).
- **Wenig Priorisierung für den Alltag:** Bei mehreren Hinweisen fehlt eine kompakte „Top-1-Handlungsempfehlung“ mit geschätztem Aufwand/Nutzen und klarer Abgrenzung zu reinen Beobachtungen.
- **LLM-Qualität nicht messbar:** Prompts werden per Kontrakt getestet, aber es gibt keinen standardisierten Benchmark/Eval-Satz (z. B. feste JSON-Fixtures gegen lokale Modelle), um Prompt-Änderungen objektiv zu bewerten.
- **Statische Trigger:** Berichte entstehen manuell per Button oder Zeitplan – nicht ereignisgesteuert bei echten Anomalien (z. B. starker COP-Einbruch, häufiges Takten, unerwarteter Heizstab-Einsatz).
- **UX & Erklärbarkeit:** Roh-Fakten, Evidenz, Unsicherheit und Handlungsschritte könnten in kompakten, strukturierten Karten (Markdown + strukturiertes JSON-Attribut) klarer getrennt werden.

---

## 2. Optimierungen (Bestand verbessern)

### 2.1 Strukturierte Berichtsausgabe (JSON-Sektion + Markdown)
- **Ziel:** Berichte sowohl menschenlesbar als auch für Dashboards, Benachrichtigungen und Assist sauber nutzbar machen.
- **Konzept:**
  - Einheitliches, festes Ausgabe-Schema im Kern erzeugen (z. B. `summary`, `top_finding`, `evidence`, `limitations`, `next_check`, `confidence_level`).
  - `fact_report` und LLM-Antworten rendern daraus zwei Sichten:
    - **Kurzfassung** (max. 3–4 Zeilen für Push-Benachrichtigungen / Mobile-Dashboard),
    - **Detailbericht** (für die Advisor-Ansicht).
  - Der `guard_report` prüft nicht nur Zahlen, sondern auch Pflichtsektionen (z. B. ob Einschränkungen/Coverage erwähnt werden, wenn die Datenabdeckung < 90 % ist).

### 2.2 Schärfere Daten- und Zahlen-Qualität in `ai_advisor.py`
- **Dynamische Prompt-Reduktion:** Nur relevante Blöcke an das Modell senden (z. B. PV-Block nur wenn PV-Sensor vorhanden, Preis-Block nur wenn dynamischer Tarif aktiv). Spart Tokens, senkt Latenz bei lokalem Ollama und reduziert Halluzinationen.
- **Einheitliche Fallback-Logik:** Wenn das LLM-Modell zu viele Zahlen erfindet, das Format bricht oder in einen Timeout läuft, automatisch und transparent auf `fact_report` zurückfallen und den Grund im Sensor-Attribut `fallback_reason` vermerken (statt nur eines generischen Fehlers).
- **Verbesserte Abweichungsbewertung (`ai_learning.py`):** `deviation_significance` neben dem z-Score um eine **Mindest-Effektgröße** ergänzen (z. B. ±5 % bei Stromverbrauch), damit statistisch „signifikante“ Mikro-Schwankungen bei sehr stabilen Anlagen keine falschen Warnungen auslösen.

### 2.3 Transparentere Privacy- & Token-Kontrolle (`ai_cloud.py`)
- **Pre-Flight-Vorschau:** Ein neuer Service oder Diagnose-Befehl gibt exakt das Payload zurück, das `cloud_facts()` an einen externen Provider senden würde (Dry-Run ohne Netzwerkzugriff).
- **Budget-Schutz:** Optionales Monats-/Tageslimit für Cloud-Aufrufe direkt im `AiAdvisor` (inkl. Counter-Attribut), damit automatisierte Trigger keine unerwarteten Kosten verursachen.

---

## 3. Neue Features

### 3.1 Ereignisgesteuerte „Smart Digests“ (Anomalie- & Wochen-Briefing)
- **Idee:** Statt nur auf Knopfdruck zu berichten, reagiert der Advisor optional auf klare Ereignisse aus `plant_events.py` / `advisor_engine.py`:
  - **Anomalie-Digest:** Einmalig (mit Cooldown, z. B. 24 h), wenn z. B. auffälliges Takten, unerwarteter Heizstab-Anteil oder ein deutlicher COP-Einbruch erkannt wird.
  - **Wochen-Rückblick:** Kurzer Vergleich zur Vorwoche (nur bei vergleichbaren Wetter-/Coverage-Bedingungen, analog `advisor_evidence.py`).
  - **Saison-Check:** Automatischer Hinweis zu Beginn/Ende der Heizsaison (z. B. „Heizkurven-Review nach den ersten 14 kühlen Tagen verfügbar“).
- **Mehrwert:** Nutzer müssen nicht aktiv ins Dashboard schauen, um Probleme zu bemerken.

### 3.2 Empfehlungs-Feedback & geschlossener Lernzyklus (Read-only)
- **Idee:** `PredictiveAdvisor` kennt bereits `new → viewed → accepted/dismissed`. Das lässt sich gezielt mit dem AI Advisor verbinden:
  - Wenn ein Nutzer eine Empfehlung **ablehnt (`dismissed`)**, den optionalen Grund speichern (z. B. „Komfort wichtiger“, „Warte auf Handwerker“, „Nicht zutreffend“).
  - Abgelehnte Themen für einen konfigurierbaren Zeitraum (z. B. 30 Tage) unterdrücken und im Bericht nicht erneut vorschlagen.
  - Wenn ein Nutzer eine Heizkurven-Änderung manuell vornimmt, verknüpft der nächste Bericht automatisch das Ergebnis aus `advisor_optimization_review`.

### 3.3 „Was-wäre-wenn“-Erklärungen im Bericht (Simulation + Sprache)
- **Idee:** Die vorhandene read-only Simulation (`advisor_simulation.py`) gezielt als Erklär-Werkzeug im Bericht nutzen:
  - Beispiel: *„Eine Absenkung der Vorlauftemperatur um 1 K hätte im beobachteten Zeitraum rechnerisch … – Unsicherheit: hoch, da nur … vergleichbare Stunden.“*
  - Klare Kennzeichnung als **Modellschätzung**, niemals als garantierte Einsparung.

### 3.4 Assist-Integration vertiefen („Frag deine Wärmepumpe“)
- **Idee:** Den bestehenden deterministischen `assist_agent.py` um kontextbezogene Advisor-Fragen erweitern:
  - *„Was ist aktuell die wichtigste Empfehlung?“*
  - *„Erkläre mir den letzten Bericht in zwei Sätzen.“*
  - *„Warum rät der Advisor aktuell nicht zur Heizkurven-Änderung?“* (zeigt direkt die blockierende Bedingung wie zu geringe Coverage oder überlappende Änderungen).
- **Vorteil:** Funktioniert komplett lokal, ohne Cloud und ohne LLM-Latenz.

### 3.5 Offline-Benchmark & Prompt-Evaluation (`scripts/`)
- **Idee:** Ein leichtgewichtiges Evaluierungsskript (z. B. `scripts/eval_ai_advisor.py`) mit 5–10 anonymisierten, festen Szenario-Fixtures:
  - Normale Winterwoche,
  - starkes Takten in der Übergangszeit,
  - fehlende/eingefrorene Sensoren (< 90 % Coverage),
  - Heizstab-Dominanz bei Minusgraden,
  - positives vs. blockiertes Heizkurven-Review.
- Misst automatisch: Guard-Pass-Rate, Zahlen-Treue, Länge, Antwortzeit und Vorhandensein der Einschränkungen. Macht Prompt- und Modellvergleiche (z. B. verschiedene Ollama-Modelle) objektiv reproduzierbar.

### 3.6 Actionable Dashboard-Karte & Export
- **Idee:** Die generierte Advisor-View in `dashboard_generator.py` um:
  - eine **Top-1-Fokus-Karte** (Befund, Evidenz, erster Prüfschritt, Vertrauen),
  - eine **Vertrauens-/Datenabdeckungs-Anzeige** (klar getrennt vom Effizienz-Score),
  - einen **Installateur-Kurzexport** (kompakter Markdown-Abschnitt ohne sensible Daten, aufbauend auf `service_report.py`)
  erweitern.

---

## 4. Architektur- & Sicherheits-Leitplanken

Unverändert verbindlich für alle neuen Features:

1. **Strikt read-only:** Keine Schreibpfade im Advisor-Code. `accepted` bleibt eine reine Bestätigung ohne Geräte-Aktion.
2. **Evidence-first:** Kein LLM berechnet Zahlen selbst. Alle Kennzahlen stammen aus dem deterministischen Kern.
3. **Kausalitäts-Ehrlichkeit:** Keine versprochenen Einsparungen, keine erfundenen Ursachen bei unvollständigen Daten.
4. **Privacy-by-Design:** Cloud-Provider erhalten weiterhin nur die explizite numerische Allowlist aus `cloud_facts()`.
5. **Ressourcen- & Speicherdisziplin:** Keine unbegrenzten Historien, kein Background-Polling ohne aktivierte Funktion, klare Cooldowns bei Ereignis-Triggern.

---

## 5. Vorgeschlagene Roadmap

| Phase | Umfang | Aufwand | Nutzen |
|---|---|---|---|
| **Phase A – Quick Wins** | Strukturierte Kurz-/Langfassung, `fallback_reason`-Attribut, dynamische Prompt-Blöcke, Mindest-Effektgröße in `ai_learning.py` | Gering | Hoch (bessere Stabilität & Lesbarkeit) |
| **Phase B – Vertrauen & Testbarkeit** | Cloud-Payload-Dry-Run, Budget-Limit, Offline-Eval-Skript (`scripts/eval_ai_advisor.py`) | Mittel | Hoch (sichere Weiterentwicklung & Transparenz) |
| **Phase C – Alltag & Interaktion** | Ereignisgesteuerte Smart Digests (mit Cooldown), Feedback-Grund bei `dismissed`, erweiterte Assist-Fragen | Mittel | Sehr hoch (proaktiver Mehrwert) |
| **Phase D – Analyse-Tiefe** | Was-wäre-wenn-Texte aus `advisor_simulation.py`, Dashboard Top-1-Fokus-Karte & Installateur-Kurzexport | Mittel–Hoch | Hoch (bessere Verständlichkeit) |

---

## 6. Offene Entscheidungen vor Umsetzung

1. **Standard-Verhalten für Smart Digests:** Sollen Ereignis-Berichte standardmäßig *deaktiviert* (Opt-in) bleiben und nur per HA-Event/Sensor bereitgestellt werden, damit Nutzer selbst ihre Benachrichtigungen bauen? (Empfohlen: ja.)
2. **Eval-Skript-Ziel:** Sollen primär lokale Ollama-Modelle oder auch Cloud-APIs im Eval-Skript unterstützt werden?
3. **Feedback-Persistenz:** Sollen `dismissed`-Gründe im bestehenden Store von `predictive_advisor.py` (zusammen mit der 50er-Historie) mitgespeichert werden? (Empfohlen: ja, kein neuer Store nötig.)

---

## 7. Performance-Optimierungen (aufgenommen)

- **Dynamische Prompt-Reduktion (#2):** `ai_cloud.compact_cloud_facts()` entfernt `None`-Werte und leere Gruppen aus der Privacy-Allowlist, um Token-Verbrauch und LLM-Latenz (insbesondere bei lokalem Ollama) zu senken.
- **Strikte Polling-Eingrenzung (#3):** Optionale Analyse-Module (Advisor, Health Monitor, AI Advisor) fordern Register über `polling_plan.py` nur dann an, wenn die jeweilige Funktion aktiviert ist. Keine zusätzlichen Modbus-Reads für die reinen Auswertungen in `heatpump_insights.py`.
