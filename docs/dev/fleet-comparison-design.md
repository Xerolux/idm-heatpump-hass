# Fleet Comparison Design (Telemetry v4)

Last reviewed: 2026-12-31

Status: **design, not built.** Ordered by the owner on 2026-12-31
([advisory roadmap](advisory-roadmap.md), package 4). Nothing on this page is
implemented; every figure and field below is a proposal until the server side
exists. Nothing here writes to a plant.

## Goal

Answer one question honestly: *"Is my heat pump operating normally compared
with plants like mine?"* The answer is an **analysis** on the installation — "your
heating COP in the 0…5 °C band lies at the 62nd percentile of 23 plants of the
same Navigator family" — never a diagnosis, never a control action, and never a
public ranking.

## What already exists

- The integration sends one **plant-only report per day** to
  `https://idmtools.xerolux.de/api/telemetry` when the owner consented
  (`telemetry.py`, policy `idm-telemetry-v3`, schema 1). The server accepts
  exactly seventeen top-level keys and answers 201; it is idempotent on
  `report_id`.
- The server is `idm-capture-upload.service` on saturn
  (`/opt/idm-capture-upload/`, modules `telemetry.py`,
  `telemetry_quality.py`, `plant_identity.py`, `publish_stats.py`). Its source
  is not under version control anywhere (as of 2026-11-27).
- The report's `error_transitions` and energy counters are already there for
  the quality flags; the heat pump model is often missing because a Navigator
  10 reports none (`missing_heatpump_model`).

## Principle: bands, never raw series

A fleet comparison needs a cohort and something to compare. Both are built from
**aggregated bands over the report day**, so a report cannot be read as a
household's schedule:

| Field | Shape | Source in the integration |
|-------|-------|---------------------------|
| `cop_bands` | up to 6 entries: `outdoor_band` (`lt_-10`, `-10_0`, `0_5`, `5_10`, `10_15`, `gte_15`), `heating_cop`, `dhw_cop`, `heating_hours`, `dhw_hours` | Observed energy-ledger intervals, aggregated locally into temperature bands before day totals (requires a new bounded accumulator; existing day records contain daily outdoor-temperature integrals and per-domain energy, not joint hourly samples) |
| `health_score_band` | `lt_50`, `50_70`, `70_85`, `gte_85`, or `unknown` | `health_monitor` score of the report day |
| `compressor_starts_per_heating_hour` | one number | `operation_analysis` |
| `defrost_share_percent` | one number | defrost minutes / heating minutes of the day |

Rules: a band is only sent with at least **3 hours** of observed compressor
runtime in it; COP figures are rounded to one decimal; a day without a valid
paired interval accumulator contributes no `cop_bands` entry at all. Never infer historical band COP from independent daily energy and outdoor totals; accumulate only aligned valid intervals with domain and compressor runtime evidence. No timestamps, no
setpoints, no room temperatures, no identifiers beyond the existing `myidm_id`.

## Cohort and k-anonymity

- **Cohort key:** `(navigator_family, heatpump_model)` when the model is known,
  else `(navigator_family, "unknown")`. The model comes from the report as
  today; nothing new is read from the plant.
- **k-anonymity:** the server answers a comparison only for a cohort with at
  least **5 distinct plants** reporting in the last 30 days, and each individual returned metric/band must independently have at least five distinct valid contributing plants. A large cohort does not make a sparse band publishable; suppress that band entirely and do not return its count. Below the cohort floor the answer is
  `{"available": false, "reason": "cohort_too_small"}` and the installation
  shows *unknown* — never a comparison against two neighbours.
- **Percentiles, not averages of neighbours:** the server returns the plant's
  percentile per band and the cohort's median; it never returns other plants'
  values or any identifier. Return only eligible band counts, and use fixed coarse aggregation windows and rate limits; verify differencing/repeated-query resistance before deployment. Thresholding alone is not a proof of anonymity.

## Server changes (first)

1. **Put the source under version control before touching it.** A mirror of
   `/opt/idm-capture-upload/*.py` into the owner's Gitea (private repository),
   so the service that also runs the capture inbox has a history and a
   rollback.
2. **Accept schema 2 beside schema 1.** Policy `idm-telemetry-v4`; the four
   fields above are optional but validated when present (keys, ranges, band
   names). Schema 1 / v3 reports keep working unchanged — no client is forced
   to update.
3. **Store the bands per `report_id`** in the existing store, keyed by the
   hashed plant identity the server already derives.
4. **Compute the comparison on request** of the report's response: cohort
   lookup over the last 30 days, percentile of the plant per band, k-anonymity
   gate. The 201 body gains a `comparison` object (see below); the body size
   stays under the existing nginx buffer.
5. **Deletion:** the existing `/api/telemetry/deletion-request` removes the
   stored bands with everything else.
6. **Rate limits stay** (8 reports per hour per address). No new route.

Response body (proposal):

```json
{
  "comparison": {
    "available": true,
    "cohort": {"navigator_family": "nav10", "heatpump_model": "unknown", "plants": 23},
    "cop_bands": [
      {"outdoor_band": "0_5", "heating_cop": 3.4, "cohort_median": 3.1, "percentile": 62, "plants": 19}
    ],
    "health_score_band": {"band": "70_85", "percentile": 48, "plants": 23},
    "window_days": 30
  }
}
```

## Client changes (after the server release)

- **New notice revision.** The stored consent is bound to the policy; a v4
  report is only sent after the owner agreed to the v4 notice. A refusal means
  no collection of the bands, no queue, no network contact — the existing
  fail-closed rule. The consent text names the four fields and the k-anonymity
  floor in plain words.
- **Report builder:** `telemetry.py` fills the four fields from the new local band accumulator fed by existing valid intervals, the
  health monitor and the operation analysis; none requires additional plant reads. No historical band reconstruction from day totals.
- **One analysis sensor** `telemetry_fleet_comparison` (opt-in with telemetry,
  Smart profile): state = `available` / `unknown` / `cohort_too_small` /
  `disabled`; attributes mirror the server's `comparison` object. Labelled as
  analysis in the entity description. No entity per band — the attributes are
  the deliverable.
- **Diagnostics:** the existing `outbound_payload_previews.telemetry` preview
  shows the four new fields before anything is sent.
- **Wiki EN/DE:** a new page *Fleet Comparison* linked from the telemetry
  page, with the privacy paragraph first.

## Failure prediction — why it waits

Predicting a fault needs labelled histories: many plants, many months, the
fault codes with timestamps. Nothing in this design collects more than the
bands above on purpose. Revisit after **one full heating season** of v4
reports; the decision whether to extend the notice again is the owner's then.

## Rollout order

1. Owner: SSH access to saturn; source mirrored to Gitea; server change
   deployed and syntax-checked; a v3 report verified unchanged.
2. Integration: notice v4 + consent flow + report builder + sensor, behind the
   existing telemetry switch, on a feature branch; gate; PR to `main`.
3. Live check on the owner's plant: consent given, one manual report, the
   sensor's first answer. Below five plants it must read `cohort_too_small`.
4. Release: only when the owner orders one.

## Open points for the server reading

These can only be settled with the server source in front of us:

- How the server derives and stores the plant identity (the hashing, whether
  `myidm_id` is the only key) — decides where the bands hang.
- Where the daily aggregate is persisted and how `deletion-request` reaches it.
- Whether `publish_stats.py` already aggregates per cohort (then the
  comparison is a read, not a new computation).
