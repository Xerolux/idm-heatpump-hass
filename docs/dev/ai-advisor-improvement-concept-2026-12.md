# AI Advisor – Improvement, Optimization and Feature Concept

> **Status:** 2026-12-30
> **Base:** `idm_heatpump` (`custom_components/idm_heatpump/`), building on `docs/dev/ai-advisor-review-2026-11-04.md` and `docs/dev/predictive-advisor-roadmap.md`
> **Guiding principle:** the advisor stays **strictly read-only** (read, analyse, explain, recommend – no automatic write access to the heat pump).

---

## 1. Current state (short)

The advisor area of the integration consists of three clearly separated layers:

1. **Deterministic analysis core**
   `predictive_advisor.py`, `advisor_analytics.py`, `advisor_engine.py`, `advisor_evidence.py`, `advisor_simulation.py`, `advisor_operation_reason.py`, `advisor_inputs.py`, `advisor_titles.py`
   - All nine phases of the predictive advisor roadmap are implemented.
   - Shared data-quality checks, observation stages (`collecting` → `early_hints` → `recommending` → `established`), COP map, building model, PV/price windows, 24-hour plan, change analysis (`advisor_changes`) and the observed heating-curve review (`advisor_optimization_review`).
2. **LLM and report layer (`ai_advisor.py`, `ai_advisor_entities.py`, `ai_cloud.py`, `ai_learning.py`)**
   - Deterministic fact report (`fact_report`) as the safe basis.
   - Optional refinement through local Ollama (`async_local_report`), a Home Assistant AI Task (`async_ha_task_report`) or a cloud provider (`async_cloud_report`).
   - A strict numeric allowlist (`cloud_facts`) and a number guard (`guard_report`) prevent data leakage and invented figures.
3. **Interaction and output**
   - `sensor.ai_report` / metric sensors / report buttons (`ai_advisor_entities.py`),
   - deterministic Assist agent (`assist_agent.py`, DE/EN/FR),
   - generated dashboard views (`dashboard_generator.py`).

### Central weaknesses / potential in the current state

- **One-off reports instead of dialog and context:** reports are static text blocks without a comparison to the previous recommendation or any follow-up ("what changed since the last report?").
- **Little prioritization for daily use:** with several findings, a compact "top-1 action" with estimated effort/benefit and a clear separation from pure observations is missing.
- **LLM quality is not measurable:** prompts are tested by contract, but there is no standardized benchmark/eval set (for example fixed JSON fixtures against local models) to judge prompt changes objectively.
- **Static triggers:** reports are created manually by button or schedule – not event-driven on real anomalies (for example a strong COP drop, frequent cycling, unexpected immersion-heater use).
- **UX and explainability:** raw facts, evidence, uncertainty and next steps could be separated more clearly in compact, structured cards (Markdown plus a structured JSON attribute).

---

## 2. Optimizations (improve the existing code)

### 2.1 Structured report output (JSON section + Markdown)

- **Goal:** make reports cleanly usable for dashboards, notifications and Assist as well as readable by people.
- **Concept:**
  - Generate a fixed output schema in the core (`summary`, `top_finding`, `evidence`, `limitations`, `next_check`, `confidence_level`).
  - `fact_report` and LLM answers render two views from it: a **short form** (3–4 lines for push notifications / mobile dashboards) and a **detail report** (for the advisor view).
  - `guard_report` checks not only numbers but also required sections (for example that limitations/coverage are mentioned when coverage is below 90 %).

### 2.2 Sharper data and number quality in `ai_advisor.py`

- **Dynamic prompt reduction:** send only relevant blocks to the model (the PV block only with a PV sensor, the price block only with a dynamic tariff). Saves tokens, lowers latency on local Ollama and reduces hallucinations.
- **Unified fallback logic:** when the model invents too many numbers, breaks the format or runs into a timeout, fall back to `fact_report` automatically and transparently and record the reason in the sensor attribute `fallback_reason` instead of a generic error.
- **Better deviation assessment (`ai_learning.py`):** extend `deviation_significance` beyond the z-score with a **minimum effect size** (for example ±5 % of electricity use), so that statistically "significant" micro-fluctuations on very stable plants do not raise false warnings.

### 2.3 More transparent privacy and token control (`ai_cloud.py`)

- **Pre-flight preview:** a service or diagnostic command returns exactly the payload `cloud_facts()` would send to an external provider (dry run without network access).
- **Budget protection:** an optional monthly/daily limit for cloud calls directly in `AiAdvisor` (with a counter attribute), so that automated triggers cannot cause unexpected cost.

---

## 3. New features

### 3.1 Event-driven "smart digests" (anomaly and weekly briefing)

- **Idea:** instead of reporting only on request, the advisor optionally reacts to clear events from `plant_events.py` / `advisor_engine.py`:
  - **Anomaly digest:** once (with a cooldown, for example 24 h) when conspicuous cycling, an unexpected immersion-heater share or a marked COP drop is detected.
  - **Weekly look back:** a short comparison with the previous week (only with comparable weather/coverage conditions, analogous to `advisor_evidence.py`).
  - **Season check:** an automatic note at the start/end of the heating season (for example "heating-curve review available after the first 14 cool days").
- **Benefit:** users do not have to open the dashboard actively to notice problems.

### 3.2 Recommendation feedback and a closed learning loop (read-only)

- **Idea:** `PredictiveAdvisor` already knows `new → viewed → accepted/dismissed`. This can be connected with the AI advisor:
  - When a user **dismisses** a recommendation, store the optional reason (for example "comfort matters more", "waiting for the technician", "not applicable").
  - Suppress dismissed topics for a configurable period (for example 30 days) and do not propose them again in the report.
  - When a user changes the heating curve manually, the next report links the result from `advisor_optimization_review`.

### 3.3 "What if" explanations in the report (simulation + language)

- **Idea:** use the existing read-only simulation (`advisor_simulation.py`) as an explanation tool in the report:
  - Example: *"Lowering the flow temperature by 1 K would mathematically have … in the observed period – uncertainty: high, because only … comparable hours."*
  - Clear labelling as a **model estimate**, never as a guaranteed saving.

### 3.4 Deeper Assist integration ("ask your heat pump")

- **Idea:** extend the deterministic `assist_agent.py` with context-related advisor questions:
  - *"What is currently the most important recommendation?"*
  - *"Explain the last report in two sentences."*
  - *"Why is the advisor currently not recommending a heating-curve change?"* (shows the blocking condition directly, such as insufficient coverage or overlapping changes).
- **Benefit:** works completely locally, without cloud and without LLM latency.

### 3.5 Offline benchmark and prompt evaluation (`scripts/`)

- **Idea:** a lightweight evaluation script (`scripts/eval_ai_advisor.py`) with 5–10 anonymized, fixed scenario fixtures:
  normal winter week, strong cycling in the transition season, missing/frozen sensors (< 90 % coverage), immersion-heater dominance below freezing, positive versus blocked heating-curve review.
- Measures automatically: guard pass rate, number fidelity, length, response time and the presence of the limitations. Makes prompt and model comparisons (for example different Ollama models) objectively reproducible.

### 3.6 Actionable dashboard card and export

- **Idea:** extend the generated advisor view in `dashboard_generator.py` with
  - a **top-1 focus card** (finding, evidence, first check, confidence),
  - a **confidence/data-coverage display** (clearly separated from the efficiency score),
  - a **short installer export** (compact Markdown section without sensitive data, building on `service_report.py`).

---

## 4. Architectural and safety guardrails

Unchanged and binding for every new feature:

1. **Strictly read-only:** no write paths in advisor code. `accepted` stays a pure confirmation without a device action.
2. **Evidence first:** no LLM calculates numbers itself. Every figure comes from the deterministic core.
3. **Causal honesty:** no promised savings, no invented causes with incomplete data.
4. **Privacy by design:** cloud providers still receive only the explicit numeric allowlist from `cloud_facts()`.
5. **Resource and storage discipline:** no unbounded histories, no background polling without an enabled feature, clear cooldowns for event triggers.

---

## 5. Proposed roadmap

| Phase | Scope | Effort | Benefit |
|---|---|---|---|
| **Phase A – quick wins** | structured short/long form, `fallback_reason` attribute, dynamic prompt blocks, minimum effect size in `ai_learning.py` | low | high (better stability and readability) |
| **Phase B – trust and testability** | cloud payload dry run, budget limit, offline eval script (`scripts/eval_ai_advisor.py`) | medium | high (safe further development and transparency) |
| **Phase C – daily use and interaction** | event-driven smart digests (with cooldown), feedback reason on `dismissed`, extended Assist questions | medium | very high (proactive benefit) |
| **Phase D – analytical depth** | what-if texts from `advisor_simulation.py`, dashboard top-1 focus card and short installer export | medium–high | high (better understandability) |

---

## 6. Open decisions before implementation

1. **Default behaviour for smart digests:** do event reports stay **disabled** by default (opt-in) and are only provided as an HA event/sensor, so that users build their own notifications? (Recommended: yes.)
2. **Eval script target:** should the eval script primarily support local Ollama models or cloud APIs too?
3. **Feedback persistence:** should `dismissed` reasons be stored in the existing store of `predictive_advisor.py` (together with the 50-entry history)? (Recommended: yes, no new store needed.)

---

## 7. Performance optimizations (included)

- **Dynamic prompt reduction (#2):** `ai_cloud.compact_cloud_facts()` removes `None` values and empty groups from the privacy allowlist, to lower token use and LLM latency (especially on local Ollama).
- **Strict polling scope (#3):** optional analysis modules (advisor, health monitor, AI advisor) request registers through `polling_plan.py` only when the respective feature is enabled. The pure evaluations in `heatpump_insights.py` cause no additional Modbus reads.

---

## 8. What landed with this document

Implemented and wired end to end:

- **Phase A:** `build_short_summary` (one-line summary, DE/EN), `build_report_delta` (new/resolved health findings and COP difference against the previous report of the same type), the live `fallback_reason`, `short_summary`, `report_delta` and `insights` attributes of the AI report sensor, `season_profile` in the report facts, and the minimum effect size in `ai_learning.deviation_significance`, passed by `LearningHistory.comparison` (a difference below 5 % stays `normal`).
- **Phase B:** the dry-run previews `ai_cloud.preview_cloud_payload` and `telemetry.preview_telemetry_payload`, shown in the diagnostics download under `outbound_payload_previews` for the features that are set up (device identifiers redacted); `ai_cloud.compact_cloud_facts`, which now shapes the payload sent to a provider; and the offline evaluator `scripts/eval_ai_advisor.py` (three scenarios, guard pass rate and allowlist check, no network).
- **Six heat pump insights** (`heatpump_insights.py`): defrost monitor, immersion-heater tracker, hydraulic balance, bivalence and lockout check, DHW comfort and loss, passive preheat outlook. They are pure functions over values the report facts already hold and are stored with every generated report as `facts["insights"]`. Inputs the integration does not collect (bivalence point, overnight DHW drop, weather and PV forecast, room cooldown during a lockout) yield the status `unknown` rather than a guess. The defrost figures cover the current day; their observed total is not a completed-cycle mean. The hydraulic check requires a confirmed space-heating mode and running compressor. The observed charge timer is not an average, and a normal DHW setpoint alone does not establish standby efficiency.
- **Phase C, dismissal feedback:** a dismissed recommendation mutes its topic for 30 days (`PredictiveAdvisor.is_topic_muted`, applied in `submit`); the dismissal time is kept in the history entry's `refreshed_at`.
- **Phase C, Assist:** the question for the most important recommendation routes to `top_focus_recommendation` and is spoken through `build_top_focus_answer`.
- **Phase D, dashboard:** the generated advisor view ends with the `advisor_top_focus_card` markdown card and is also created when only the AI report sensor exists.
- **Health report:** `classify_health_finding` sorts every check into the `finding_classes` attribute.

Prepared without a caller: `health_monitor.summarize_health_trend` (no score history exists to feed it).

Not started: event-driven digests, dismissal reasons beyond the mute window, what-if texts, the installer short export, budget protection.
