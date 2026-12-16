# Surprise Package Roadmap

Last reviewed: 2026-12-16

A user-facing "gift" wave built entirely on existing, read-only data. Five work
packages, ordered by risk and wow-factor. Everything here is local, never writes
to the heat pump, and reuses the data the integration already collects.

## Status

- [x] **P1 — Automation blueprints** (`defrost_notification`, `cop_drop_alert`,
  `maintenance_reminder`) — shipped with docs.
- [x] **P2 — Plant health score** (`sensor` `health_score`, 0–100 from the
  eight snapshot checks) — shipped with tests and docs.
- [x] **P3 — Cockpit + plant report** — `idm_heatpump.generate_plant_report`
  service (energy/COP/cost/CO₂/operation + Markdown) and a Health view in
  `generate_dashboard`. Shipped with tests and docs.
- [x] **P4 — Entity-name infrastructure + translations** — the generator now
  writes the entity block into every published language via
  `entity_names_i18n.py`; German, French, Spanish, Italian, Dutch, Polish,
  Czech and Romanian are translated (English fallback for any untranslated
  key). Shipped with a parity test.
- [x] **P5 — Template-based Assist agent + translations** — `assist_agent.py`
  now routes answers through per-language `_MESSAGES`/`_TEMPERATURE_LABELS`
  templates and answers in all nine shipped languages; the deeper advisor
  content falls back to English until its tables are translated too.
- [ ] **Native review** — the seven non-DE/EN entity-name sets and the six
  non-DE/EN/FR Assist sets are first drafts and should each get a native
  review wave before being called final.

## Guiding principles

- **Local and read-only.** No new write paths, no cloud. The gift must be safe
  to install on every existing entry.
- **Reuse, do not re-measure.** The annual report, health score and cockpit read
  the persistent aggregates and analysis the integration already maintains.
- **Nothing invented as fact.** Derived numbers stay clearly marked as
  analysis/heuristic; a missing input disables the affected value instead of
  guessing.
- **English first, German mirror.** Every user-facing string lands in the
  translation pipeline; German is the second language of the entity-name table.

## Packages

### P1 — Automation blueprints (3 new)

Lowest risk, pure YAML + docs. Adds to the seven existing blueprints:

- `defrost_notification.yaml` — notify while a defrost cycle runs (or when it
  is unusually long).
- `cop_drop_alert.yaml` — notify when today's COP falls below a threshold
  relative to the learned baseline.
- `maintenance_reminder.yaml` — operating-hours based service reminder.

Wiki: update `Automation-Blueprints.md` + German mirror.

### P2 — Plant health score (0–100)

One approachable number plus its top issues. Aggregates the existing
`HealthCheck` results into a weighted score (`sensor.idm_health_score`) with
`top_issues` attributes. Clearly a heuristic: communication outage costs the
most, then recurring alarms, low COP, start frequency and defrost behaviour.
Part of the Smart profile; never writes.

### P3 — Cockpit dashboard + plant report

- `idm_heatpump.generate_plant_report` — aggregates electrical/thermal energy,
  COP and CO₂ from `EnergyStatistics`, cycle/defrost/runtime shares from
  `OperationAnalysis`, and the controller statistic history where available,
  into a structured response and a Markdown rendering. The report is a plant
  summary for the observation period (not a calendar year — the integration
  reports only what it recorded).
- Extend `generate_dashboard` with a Health view that composes the new
  `health_score`, the health report and the problem sensors into a gauge plus
  check rows.

### P4 — Entity names in every language

Localize the ~500 entity names into `cs/es/fr/it/nl/pl/ro` (today only DE/EN
are localized; `cs/fr/it/nl/pl` carry English names and `es/ro` have no entity
block). **Done for the infrastructure and the French pilot:** a new
`entity_names_i18n.py` holds per-language overrides, the generator publishes
the entity block into every shipped language (English fallback for untranslated
keys), and `test_translation_parity.py` pins French placeholders and a
translation sample. Remaining languages are native-reviewed waves.

### P5 — Multilingual Assist agent

Extend the deterministic local agent beyond DE/EN: `supported_languages`,
`_match_language`, per-language intent keywords and per-language answer
templates. **Done:** `assist_agent.py` is template-based (`_MESSAGES`,
`_TEMPERATURE_LABELS`, `_HELP_TEXT`) and answers in German, English and French.
The deeper advisor content (operation reason, analysis render, recommendation
titles) still speaks DE/EN and falls back to English for French via
`_content_language`.

## Order

1. P1 (blueprints) — quick, ships alongside P3 as the gift.
2. P2 (health score) — complements the cockpit front page.
3. P3 (cockpit + annual report) — the core gift.
4. P4 (entity names) — large, mechanical, waves.
5. P5 (Assist) — last, most language-sensitive.

## Completion criteria

- Each package: implementation, `services.yaml`/`strings.json`/translations
  where applicable, tests, and the English wiki page + German mirror updated
  in the same change.
- `pytest tests/` green, `mypy` green, `ruff check` green.
- Wiki coverage and fingerprint updated via
  `python scripts/check_wiki_coverage.py --update` after the doc review.
