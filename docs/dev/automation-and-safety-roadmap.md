# Automation and Safety Roadmap — plant events, time programs, write protection

Last reviewed: 2026-12-27

This roadmap lists the work packages that make the plant easier to automate
and safer to operate from Home Assistant: automation triggers with a payload,
additions to the read-only advisor and health checks, the controller's own
weekly time programs as entities, a global write-protection option and a guide
for grid-operator control. It complements the
[feature roadmap](heatpump-feature-roadmap.md) (principles and safety rules,
which apply here unchanged), the
[WS-first roadmap](ws-first-roadmap.md) (the web data path this roadmap
builds on) and the [open work audit](open-work-audit.md).

## Decisions taken with the maintainer on 2026-12-26

Recorded here so that a later session does not ask again:

- The work packages below are worked in order. Every change lands as its own
  pull request with the full quality gate green.
- Live tests on the maintainer's production Home Assistant are authorized. The
  heat pump itself stays read-only: no automation, test or verification in
  this roadmap writes a register unless the maintainer authorizes that exact
  write in advance.
- Controller time programs may be read over the Navigator 10 WebSocket with
  the web PIN. A release of the device library is approved once its gates are
  green.
- A closed-loop advisor (the advisor writing setpoints itself) is rejected.
  The advisor stays read-only; the proposal is not part of this roadmap.

## 1. Work packages

| # | Work package | Outcome | Status |
|---|---|---|---|
| 1 | Plant events and device triggers | Automations start on compressor, defrost, operating-mode, fault and message changes, with a payload | done |
| 2 | Advisor and health-check additions | Seasonal and per-mode figures, further checks in the health report | in progress (period, standby, backup-heater and cycling figures merged; seasonal figures follow) |
| 3 | Controller time programs, read-only | Calendar and active-level entities for the controller's weekly programs | done |
| 4 | Write-protection option | One option that refuses every write to the plant | done |
| 5 | Grid-operator control guide | Bilingual guide page; stale wiki example replaced | done |

## 2. Plant events and device triggers

Home Assistant already offers generic device triggers for this integration's
entities (compressor running, problem detected). What does not exist is an
integration-specific trigger with a payload for defrost, operating-mode and
fault changes, in vanilla and web-only entries alike.

Design:

- A pure edge detector compares the previous and the new register snapshot
  and reports compressor started/stopped, defrost started/ended, operating
  mode changed, fault raised/cleared and an internal-message change. The
  first observation after a reload is never an edge; registers that are
  unused on the plant are ignored.
- Each edge is fired as `idm_heatpump_event` with the device ID, the event
  type and the affected values, following the pattern of
  `idm_advisor_recommendation`.
- A `device_trigger.py` module exposes the same events as device triggers
  (the event-trigger delegation used by Hue and Shelly), so the automation
  editor lists them for the device.
- The hook runs where the coordinator still holds the previous complete
  snapshot; the web merge path is covered as well so that web-only entries
  get mode and fault events.
- `quality_scale.yaml` moves `docs-triggers` from exempt to done; the
  trigger names are translated in `strings.json`, `en.json` and `de.json`.
- Documentation: an automation section in English and German with one
  example per event.

Alternatives considered: relying on template automations only (rejected: the
payload and the UI trigger are the point), and extending the Smart-profile
operation analysis with callbacks (rejected: it does not exist in vanilla or
web-only entries).

## 3. Advisor and health-check additions

The predictive advisor, the annual report and the health monitor already
compare the plant with its own baselines. The next additions are figures and
checks for questions the current reports leave open. The design pass fixes
the final list and the order; the candidates are:

- Standby electricity and mean standby power: the electricity the heat pump
  draws while the compressor is off, separated from the operating
  electricity, with a health check when the standby power rises.
- Performance-factor windows: yesterday and the season next to today, month
  and total, and no figure for a period with too little energy to be
  meaningful.
- The backup heater's share of the heat, and a health check when the heater
  runs on mild days (plants that report heater energy).
- The learned COP-over-outdoor-temperature map as readable attributes next
  to the single expected-COP figure.
- A seasonal Carnot efficiency factor (measured COP over the ideal Carnot
  COP) with the published field reference range.
- A conspicuous-cycling marker with configurable limits, and the cycling
  figures behind it: shortest pause, short and critical runs, minutes per
  start per week and month, defrost minutes per day.
- Degree days and heat per degree day: weather-corrected demand with a
  year-over-year comparison.
- Heating-limit temperature and the heat load at a design temperature from
  the building model, with the oversize factor against a rated power.
- A reference-heater comparison in the annual report (cost and CO₂ against a
  reference gas heater), labelled as an estimate.
- Tariff sensors priced per MWh, and the heat cost per kWh.

Design rules for every addition: it is computed from data the integration
already records or can derive; it never writes; an estimate is labelled as
one; each figure is a sensor or a report line with a translated name in every
UI language; and each is covered by unit tests with a synthetic history.
Where a figure needs a source the user must name (a tariff, a reference
heater), the option goes into the guided configuration, and a figure that
cannot be computed yet is not shown at all.

Alternatives considered: a new report next to the existing ones (rejected:
the annual report and the health report are where users already look).

## 4. Controller time programs, read-only

Verified read-only on a Navigator 10 on 2026-12-26: the time programs are
setting parameters at user level 0. A settings-tree walk (21 pages, about
two seconds) lists the heating-circuit programs, the hot-water program, the
circulation program and the utility-lock program; each program is one
parameter read (about 35 ms). The library already offers both reads, so no
library change is expected.

Data format: a weekly program (`ttw`) is seven comma-separated strings for
Monday to Sunday, 48 characters each, one character per half hour; a daily
program (`tt1`) is a single 48-character string. Levels per the controller's
dictionary and web app: heating circuit 0 reduced or off depending on the
circuit type, 1 normal, 2 comfort; hot water 0 off, 1 charging, 2 boost;
circulation and utility lock 0/1.

Design:

- An optional guided feature, off by default, reads the programs over the
  web supplement: the settings tree once per hour, the parameters every ten
  minutes and on connect.
- Per program one read-only `calendar` entity (consecutive equal slots
  coalesced into blocks, the level in the summary) and one sensor with the
  level that is active now.
- A pure parser module owns the format, the level names and the active-slot
  calculation; the entity module only renders.
- Navigator 2.0 is not covered: whether its HTTP interface carries the
  programs is unknown. Editing programs is not covered either; it needs the
  write validation described in the WS-first roadmap.

Alternatives considered: a `schedule` entity (not available — Home Assistant
2026.11 has no schedule platform for integrations), response-only services
(rejected: the programs are new data, not a duplicate, and users want to see
them), and plain text sensors only (rejected: the calendar is the natural
view of a weekly program).

## 5. Write-protection option

Every Modbus write converges in one coordinator method; web writes use four
coordinator methods plus the clock service. Unload-time restorations exist:
ending a domestic-hot-water boost, releasing a leased power limit and giving
back a room setpoint a comfort window raised write back a state the
integration itself changed.

Design:

- An option, off by default, in the guided configuration. Changing it reloads
  the entry, like every option.
- With the option on, the coordinator refuses every write with a translated
  error, including the web paths and the clock service. Restorations of the
  integration's own earlier changes stay allowed so that a persisted boost,
  lease or scheduled setpoint can always be ended. The comfort schedules do
  not run under the protection; setup works off one pending setpoint
  restoration and keeps its record until the write succeeded.
- Background writers (forwarders, comfort scheduler, energy manager, KNX
  write worker, bridge control) are not started.
- A diagnostic entity shows the state; a Repairs notice is not raised
  because the state is intended.
- The untranslated error for reserved registers gets a translation key in
  the same change.

Alternatives considered: a runtime switch entity without reload (rejected:
each writer would need its own quiet refusal handling) and hiding write
entities instead of refusing (rejected: a clear error explains more than a
vanished control).

## 6. Grid-operator control guide

The controller offers three mechanisms: the utility-lock time program
(`N2_EVU_PROGRAM`, readable as in the time-program package), the
utility-lock input shown by the `evu_lock` sensor, and the power limit at
register 4108, which this integration reserves for its leased bridge path. A
low limit stops the compressor (field test in the findings register); the
wiki states that suitability for contractual load control is unverified.

Design: a bilingual guide page that explains the three mechanisms, what the
integration offers for each, how to monitor `smart_grid_status` and
`evu_lock`, and the limits. The stale wiki example that sets the power-limit
number directly is replaced by the sanctioned path. No new write feature.

## 7. Sequence, releases and live verification

1. The work packages follow one after another, each as one pull request.
2. Releases group finished work packages; each release is installed on the
   maintainer's Home Assistant and verified live before the next package
   merges, following the established delivery cycle.
3. Live checks, all read-only on the plant: the events fire as documented
   and the automation editor lists the triggers; the time-program entities
   match the program shown on the controller display; with the
   write-protection option on, a service write is refused with the
   translated error.
4. After each merge the head branch is deleted. The maintainer rotates the
   Home Assistant token after the test round.

## 8. Risks and open questions

- The time-program setting IDs are discovered from the settings tree, not
  hardcoded; the level meaning for heating-circuit type 3 and the value 3
  seen in the web app code are unconfirmed and are rendered as numbers
  until a plant shows them.
- Device triggers for optional sub-devices need their own device-to-entry
  mapping; the first version targets the main device.
- The write-protection option is pinned by unit tests for a persisted boost, an
  active lease and a scheduled setpoint: each is still given back while every
  other write is refused. The read-only live check (a refused service write)
  belongs to the release round.
- The advisor additions depend on history: the year-over-year comparison
  needs two seasons, and the cooling figure stays absent on plants without
  cooling energy.
