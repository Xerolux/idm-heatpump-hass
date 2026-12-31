# Advisory and Diagnostics Roadmap

Last reviewed: 2026-12-31

This roadmap lists the advisory and diagnostics work that the integration does
**not** carry yet, in the order it is meant to be built. It continues the
completed [predictive advisor roadmap](predictive-advisor-roadmap.md) (all
nine phases are implemented) and the
[automation and safety roadmap](automation-and-safety-roadmap.md). It is a
backlog, not a promise: every package below is read-only towards the plant,
and nothing here writes a register.

The inventory behind it was taken against 0.46.0. The modules of the advisor,
health monitor, AI adviser and telemetry carry no open `TODO`, so each item
below names the gap it closes and the data it needs.

## Guiding rules

- **Read-only towards the plant.** Every item analyses values the integration
  already reads or the user already provides (weather, price, PV forecast).
  No item adds a register write; applying a recommendation stays the subject
  of a separately reviewed phase.
- **No new option without a reason.** Items ride the Smart feature profile
  they belong to; a package adds an option only where a user must choose a
  source or a threshold.
- **Privacy boundary stays as consented.** Telemetry and the cloud AI reports
  send only what their notice names. A new field or a new group is a new
  notice revision, renewed consent and a server release — never a silent
  extension.
- **Estimates are labelled.** Derived figures name their source and are
  marked as analysis, not as measured values.

## Package 1 — advisor signals, plant degree days, dew point, forecast facts

Status: implemented (unreleased on `main` after 0.46.0). Follow-up of the same day,
on the owner's decisions below: the three events are device triggers of the main
device, and the forecast group is part of the cloud payload under a renewed
consent (the option key was renamed to `ai_cloud_consent_incl_forecast`; a consent
stored under the previous key fails closed).

Four small, purely local additions that share one release:

| Item | What it adds | Where |
|------|--------------|-------|
| Advisor events | `idm_advisor_anomaly` on a new anomaly recommendation; `idm_advisor_efficiency_warning` and `idm_advisor_health_warning` when the named score falls below its threshold (with hysteresis, so a score hovering at the threshold fires once); all three also device triggers of the main device | `predictive_advisor.py`, `advisor_engine.py`, `device_trigger.py` |
| Plant degree days | The VDI 3807 figure stays the standard measure; the building model's own heating limit adds `plant_degree_days`, `plant_heat_per_degree_day` and `heating_limit_source` as attributes of the two existing degree-day sensors | `energy_ledger.py`, `energy_statistics.py`, `energy_statistics_entities.py` |
| Dew point | Recommendation `anomaly_condensation_risk` when cooling is active and the coldest cooled surface (cooling flow setpoint, or the measured flow temperature) lies below the room dew point plus a 1 K margin; humidity from the zone-room registers, falling back to the external humidity | `advisor_engine.py`, `advisor_titles.py` |
| Forecast facts | A `forecast` group in the local AI report facts (24 h outdoor minimum/maximum/mean, eight-day minimum, price minimum/maximum/mean and cheapest hour, 24 h PV yield) through a public `forecast_summary()` on the advisor engine; the same nine figures are a cloud allowlist group | `advisor_engine.py`, `ai_advisor.py`, `ai_cloud.py` |


## Package 2 — refrigerant circuit and defrost energy

The larger diagnostic value; needs the Navigator web supplement for the
refrigerant temperatures.

| Item | What it adds | Data it needs |
|------|--------------|---------------|
| Refrigerant diagnosis | Superheating, subcooling, evaporation and condensation spread and the deviation of the live COP from the Carnot limit while the compressor runs | `web_hotgas_temperature`, `web_liquid_line_temperature`, `web_evaporation_temperature`, `web_condenser_temperature`, `web_verdamper_pressure`, `web_condenser_pressure` (web only) |
| Defrost energy share | Defrost electricity as a share of the heating electricity, compared by outdoor temperature band; the existing insight evaluates duration and frequency only | `energy_defrost`, outdoor temperature |
| Cooling analysis | Energy efficiency ratio instead of COP, a cooling map and the cooling share in the annual report; the COP map and the ledger know heating and domestic hot water only | `energy_cooling`, `energy_passive_cooling`, cooling mode |

Before building: confirm on a real plant which of the web temperatures are
populated outside a fault, and record the finding in the
[findings register](../wiki/Findings-and-Documentation.md).

## Package 3 — price-aware preheating advice

The building model already yields the thermal inertia in kWh/K and the heat
loss in W/K; the price source yields the hourly prices. Combining both gives
"the stored heat lasts until hour X, the expensive window starts at hour Y —
raising the flow temperature now costs less than heating during the window".
This is advice only; nothing raises a setpoint.

0.46.0's passive preheat outlook covers the weather-driven case (a cold snap
after a mild window). The price-driven case is open.

Before building: check that the inertia fit is stable on enough plants (the
`advisor_building_thermal_inertia` sensor reports a value) and define a
confidence floor below which the advisor stays silent.

## Package 4 — fleet comparison through telemetry

The most valuable and the largest item, and the only one that leaves the
local system. Ordered by the owner on 2026-12-31; the server side comes first.
The proposal — fields, k-anonymity, server and client steps, rollout order —
is the [fleet comparison design](fleet-comparison-design.md).

- A new notice revision (`idm-telemetry-v4`) with aggregated bands instead of
  new raw fields: COP by outdoor temperature band, health score band, plant
  type. Field-for-field as consented, renewed consent on every installation.
- A server release on the IDM Tools side first (see the telemetry consent
  review), then the client.
- The return channel: an anonymised "your plant against plants of the same
  model" figure, shown as an analysis sensor with its sample size.

Failure prediction depends on labelled fault histories across many plants;
it becomes possible only once this package has run for at least a season.

## Not buildable — no data source

These come up regularly and have **no register** on any supported Navigator:

- Water pressure, water quality, conductivity and glycol ratio (only fault
  flags exist; their frequency can be evaluated, a pressure reading cannot).
- Compressor speed in rpm, EVI/injection state (only stage statuses).
- Sound level or a quiet mode.
- A tariff provider register (the controller exposes one read-only price
  register; everything else comes from a Home Assistant price entity).

## Decisions of the owner (2026-12-31)

1. **Cloud reports may carry the forecast group** (outdoor and price minima,
   maxima and means, cheapest hour, PV yield — no location, no plant data).
   Shipped with a renewed consent; the consent text names the figures.
2. **Package 4 is wanted.** The notice revision, the server release and the
   consent flow are designed before any client code ships.
3. **The advisor events are device triggers**, like the eight plant events.
   Shipped.

Everything of this roadmap lands on `main` only until the owner orders a release.
