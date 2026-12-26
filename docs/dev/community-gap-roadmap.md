# Community Gap Roadmap — closing what the December 2026 competitor review found

Last reviewed: 2026-12-26

This roadmap turns the findings of the 2026-12-26 comparison against the most
popular Home Assistant heat-pump integrations into concrete work packages.
It complements the [feature roadmap](heatpump-feature-roadmap.md) (principles
and safety rules, which apply here unchanged), the
[WS-first roadmap](ws-first-roadmap.md) (the web data path this roadmap
builds on) and the [open work audit](open-work-audit.md).

## Decisions taken with the maintainer on 2026-12-26

Recorded here so that a later session does not ask again:

- The stages below are worked in order. Every in-repository change lands as
  its own pull request with the full quality gate green.
- Third-party contributions (a preset for `heatpump-hydraulic-card`, feedback
  and a template for Wärmewacht) are published in the maintainer's name
  directly, but only after a live verification on the maintainer's own
  installation.
- Live tests on the maintainer's production Home Assistant, including
  third-party extensions, are authorized. The heat pump itself stays
  read-only: no automation, test or verification in this roadmap writes a
  register unless the maintainer authorizes that exact write in advance.
- Controller time programs may be read over the Navigator 10 WebSocket with
  the web PIN. A release of the device library is approved once its gates are
  green.
- A closed-loop advisor (the advisor writing setpoints itself) is rejected.
  The advisor stays read-only; the proposal is not part of this roadmap.

## 1. Where the review found us

Snapshot of 2026-12-26, GitHub stars as reported by the API that day:

| Project | Scope | Stars |
|---|---|---|
| EMS-ESP | Bosch/Buderus family, own gateway hardware | 1107 |
| ebusd | Bus daemon, many brands | 868 |
| Daikin Onecta | Cloud | 638 |
| HeishaMon | Panasonic Aquarea, own gateway | 469 |
| mypyllant-component | Vaillant, cloud | 362 |
| ESPHome Ecodan | Mitsubishi | 246 |
| Luxtronik | Alpha Innotec / Novelan | 187 |
| Stiebel ISG Modbus | Stiebel / Tecalor | 112 |
| kodebach iDM | iDM Navigator 2.0, read-only | 48 |
| This integration | iDM, local Modbus TCP and local web | 32 |

In breadth of the Home Assistant side this integration is ahead of the
Modbus-only field: five controller families, nine UI languages, per-mode COP,
restart-safe energy totals, a read-only advisor, KNX, Repairs and a real
Home Assistant smoke test. Four gaps were confirmed against the field and
against what users ask for most:

1. No preset for iDM in `heatpump-hydraulic-card`, the de-facto community
   dashboard (24 presets).
2. Wärmewacht lists the iDM template as a beta derived from source, never
   confirmed on a real installation, and it targets Navigator 2.0 only.
3. No integration-specific triggers or events: defrost, operating-mode
   changes and fault changes cannot start an automation with a payload.
4. The controller's own weekly time programs are not visible in Home
   Assistant, although the scheduler feature is the most repeated wish across
   the compared projects.

Two smaller items were added after the code review: a global write-protection
switch (offered by Weishaupt Modbus) and a guide for grid-operator control,
where a stale wiki example still shows a write the integration now refuses.

## 2. Stages

| Stage | Outcome | Status |
|---|---|---|
| 0 | This roadmap on `main` | in progress |
| 1a | iDM preset for `heatpump-hydraulic-card`, verified live, pull request upstream | pending |
| 1b | Wärmewacht mapping verified on a Navigator 10; Navigator 10 candidates and DHW temperature offered upstream | pending |
| 2 | Plant events and device triggers | pending |
| 3 | Controller time programs, read-only | pending |
| 4a | Write-protection option | pending |
| 4b | Grid-operator control guide, stale example fixed | pending |

## 3. Stage 1 — Ecosystem hooks

### 3a. `heatpump-hydraulic-card` preset

The card fills its entity mapping, mode maps and error sensors from a named
preset and otherwise needs a manual mapping. iDM is absent from the preset
list (verified in the card's `CONFIGURATION.md` on 2026-12-26).

Design:

- The card resolves a preset through the entity registry by platform and
  translation key, not by entity ID, and walks heating circuits through the
  `unique_id` suffix. That matches this integration's naming contract, so the
  preset works in every UI language and with or without the optional device
  hierarchy.
- Draft the `idm` preset from this integration's translation keys and the
  entity IDs of a real German-language installation. Every mapping is marked
  for verification; values iDM does not provide (refrigerant pressures over
  Modbus, superheat, subcooling, fan speed, heating-side flow, system
  pressure) stay unmapped rather than being approximated.
- Verify the mapping on the maintainer's installation with the released card
  and an inline mapping in a temporary dashboard, before the preset exists.
  The card's diagnostic report is the evidence. Mappings that need a certain
  plant state (a hot-water charge, a grid lock, strong PV surplus) are either
  observed during the test window or stay marked as unverified in the
  preset documentation.
- Open the pull request upstream with the preset, the `upstream/idm.json`
  watch file, the `docs/presets/idm.md` page and a changelog fragment, as the
  card's contributing guide requires, with `npm run check` green.

Alternatives considered: documenting a manual mapping in our wiki only
(rejected: every user would repeat the work), and shipping the preset
without a live check (rejected by the maintainer).

### 3b. Wärmewacht

Wärmewacht's iDM template is correct for what it maps, but it needs the
per-mode electricity counters that only the Navigator 2.0 web statistics
provide, so a Navigator 10 never matches it. Two omissions were found: the
DHW temperature (`dhw_temp_top` exists on every family) is unmapped, and no
path exists for Navigator 10 plants, whose compressor electricity is only
available as the integration's calculated all-mode meter.

Design:

- Install Wärmewacht on the maintainer's Navigator 10 installation, map the
  signals manually from the live entities and confirm that Wärmewacht
  creates its sensors from them.
- Offer the author a pull request: add the DHW temperature, add Navigator 10
  candidates (Modbus heat totals, the calculated electrical total, the
  compressor, activity and start counters that exist on every family) and
  refresh the template's provenance note. The heat-source flow rate and the
  refrigerant pressures stay unmapped on purpose.
- Send the report Wärmewacht produces for bug reports with the feedback.

Out of scope: confirming the existing Navigator 2.0 template, which needs a
Navigator 2.0 plant with a web PIN.

## 4. Stage 2 — Plant events and device triggers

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

## 5. Stage 3 — Controller time programs, read-only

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

## 6. Stage 4 — Write protection and grid-operator control

### 4a. Write-protection option

Every Modbus write converges in one coordinator method; web writes use four
coordinator methods plus the clock service. Unload-time restorations exist:
ending a domestic-hot-water boost and releasing a leased power limit write
back a state the integration itself changed.

Design:

- An option, off by default, in the guided configuration. Changing it reloads
  the entry, like every option.
- With the option on, the coordinator refuses every write with a translated
  error, including the web paths and the clock service. Restorations of the
  integration's own earlier changes stay allowed so that a persisted boost
  or lease can always be ended.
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

### 4b. Grid-operator control guide

The controller offers three mechanisms: the utility-lock time program
(`N2_EVU_PROGRAM`, readable as in stage 3), the utility-lock input shown by
the `evu_lock` sensor, and the power limit at register 4108, which this
integration reserves for its leased bridge path. A low limit stops the
compressor (field test in the findings register); the wiki states that
suitability for contractual load control is unverified.

Design: a bilingual guide page that explains the three mechanisms, what the
integration offers for each, how to monitor `smart_grid_status` and
`evu_lock`, and the limits. The stale wiki example that sets the power-limit
number directly is replaced by the sanctioned path. No new write feature.

## 7. Sequence, releases and live verification

1. Stage 1 starts first because its upstream steps wait for third parties;
   its pull requests are open after the live verification. Stages 2, 3 and 4
   then follow one after another, each as one pull request.
2. Releases group finished stages; each release is installed on the
   maintainer's Home Assistant and verified live before the next stage
   merges, following the established delivery cycle.
3. Live checks, all read-only on the plant: stage 2 fires the documented
   events and the automation editor lists the triggers; stage 3 entities
   match the program shown on the controller display; stage 4a refuses a
   service write with the translated error while the option is on.
4. After each merge the head branch is deleted. The maintainer rotates the
   Home Assistant token after the test round.

## 8. Risks and open questions

- The time-program setting IDs are discovered from the settings tree, not
  hardcoded; the level meaning for heating-circuit type 3 and the value 3
  seen in the web app code are unconfirmed and are rendered as numbers
  until a plant shows them.
- Device triggers for optional sub-devices need their own device-to-entry
  mapping; the first version targets the main device.
- The write-protection option must be tested against a persisted boost and
  an active lease so that neither is left running.
- Wärmewacht's per-mode figures can only be confirmed on a Navigator 2.0
  plant, which the maintainer does not have.
- A new issue comment with a debug log arrived on 2026-12-25 on a closed
  support issue; it is unrelated to this roadmap and needs a separate look.
