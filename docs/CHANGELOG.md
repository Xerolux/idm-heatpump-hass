# Changelog

> **Dieses Projekt macht dir das Leben mit deiner IDM Wärmepumpe leichter – und das komplett kostenlos!**
> Falls es dir gefällt und du die Entwicklung unterstützen möchtest, freue ich mich riesig über eine kleine Aufmerksamkeit. Kein Muss – aber mega motivierend! 😊☕

[![Sponsor on GitHub](https://img.shields.io/badge/Sponsor%20on%20GitHub-ea4aaa?logo=githubsponsors&logoColor=white&style=for-the-badge)](https://github.com/sponsors/xerolux)
[![Join on Patreon](https://img.shields.io/badge/Join%20on-Patreon-141518?logo=patreon&logoColor=white&style=for-the-badge)](https://www.patreon.com/c/Xerolux)
[![Tip on Ko-fi](https://img.shields.io/badge/Tip%20on-Ko--fi-ff5e5b?logo=ko-fi&logoColor=white&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-ffdd00?logo=buy-me-a-coffee&logoColor=black&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-0070ba?logo=paypal&logoColor=white&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-cc0000?logo=tesla&logoColor=white&style=for-the-badge)](https://ts.la/sebastian564489)

⭐ **[Leave a star on GitHub](https://github.com/Xerolux/idm-heatpump-hass/stargazers)**

---

All notable changes to this project will be documented in this file.

## [Unreleased]

### ⚠️ Upgrade notes

- Saved fleet comparisons are historical snapshots, not live feedback. Existing reports retain their measurements; older fleet paragraphs are labelled without inventing a missing timestamp.

### 🐛 Bugfixes

- Mark Advisor fleet comparisons as archived with the submission time in UTC. Clarify that the 48-hour and consent gates apply to live comparison and new reports, not previously saved local reports.

## [0.48.0-b5] - 2027-01-02

### ⚠️ Upgrade notes

- **Tariff and learning inputs.** Incomplete tariffs and uncertain learning windows are now omitted rather than guessed. Existing configuration and history remain unchanged.

### 🐛 Bugfixes

- Require fully priced forecast hours for tariff advice, native optimizer and bridge. Honor explicit interval ends, weight prices by duration, and exclude gaps or overlaps; start-only feeds retain their inferred minute grid.
- Learn room-temperature drift only with known non-cooling operating feedback and a known curve. Compare comfort around one observed curve change only, with stable curves on both sides.

## [0.48.0-b4] - 2027-01-02

### ⚠️ Upgrade notes

- **New installations** default to Standard with local readings and controls. Choose Advanced for the Predictive Advisor. Existing installations retain their profile. Fleet comparison requires separate consent in Reconfigure → Telemetry.
- **Generated Flow Card.** Regenerate the optional custom card if an earlier export used a flat `entities:` mapping. Replace that card only; existing dashboards and manual settings remain untouched.

### ✨ New

- Check each circuit’s comfort, next steps and learning progress. The local one-hour prediction must beat unchanged temperature on held-out observations. Compare measured time below the comfort floor before and after a curve change.
- Optional fleet comparison uses eligible heating intervals after consent. Results need ten other plant IDs for the same model, controller family and outdoor temperature band. [Privacy and deletion](https://idmtools.xerolux.de/telemetry.html#fleet).

### 🐛 Bugfixes

- Bind the optional generated Heat Pump Flow Card to its supported sections using registered IDs. Start without inferred circuits or PV production; keep plant topology configurable.

## [0.48.0-b3] - 2027-01-01

### ⚠️ Upgrade notes

- **Outdoor comparison history.** Beta 2 paired history lacks an entity identifier and relearns once; selecting another weather entity restarts only that comparison. Cold-day, energy and model history are unaffected.

### ✨ New

- **Predictive Advisor 2.0.** Get next steps for each heating circuit, even while the compressor is idle. See the active target, comfort floor and observation progress. The extra hot water decision has its own status. The panel remains read-only.
- **Comfort and efficiency trends.** Compare 1, 7, 30 or 365 completed days from local Home Assistant statistics. Review room and outdoor temperatures around a heating curve change. Per-circuit comfort hours start with this update. Missing days stay visible.
- **Source diagnostics.** Check missing inputs, reporting age and suggested sensor matches before confirming assignments in the integration options. An unconfirmed zero cannot authorize a boost. The panel shows how many samples the household profile still needs.

### 🐛 Bugfixes

- **Weather forecast units.** Use the weather entity's declared Celsius or Fahrenheit unit before calculating heat demand, expected COP or the eight-day outlook. Unknown or changing units omit weather predictions rather than treating raw values as Celsius.

## [0.48.0-b2] - 2027-01-01

### ⚠️ Upgrade notes

- **Weather history relearns.** Earlier beta outdoor sums lack paired hourly coverage; only these two outdoor aggregates restart. Other local advisor history and controller settings stay unchanged.

### 🐛 Bugfixes

- **Weather advisor units and coverage.** Normalize current weather temperatures to Celsius. Skip stale, unavailable and unmatched readings. Count at most one pair per hour, requiring twelve paired hours per compared day and a true 30-calendar-day window.
- **Cold-day observation.** Require twelve hourly outdoor readings before treating a day as cold, and use the last 14 completed local days. Earlier beta's unmatched outdoor aggregates relearn; other local advisor history and all read-only limits remain unchanged.

## [0.48.0-b1] - 2027-01-01

### ⚠️ Upgrade notes

- **One new read-only sensor.** *Electricity change vs. previous week* appears with the Smart profile's energy statistics and needs two weeks of day records before it becomes available. Nothing is written to the plant; rollback is the previous version.
- **Maintenance reminder is off by default.** `maintenance_interval_hours` stays 0 until set. Start tracking with `reset_maintenance` on a current reading; no lifetime hours are treated as time since maintenance.
- **Two observations collect first.** With the Health Monitor on, tank-top temperature and fault-flag history starts locally and gives first results after five and ten days. The tank-top thresholds are observational, not recommended settings or a drinking-water hygiene assessment.

### ✨ New

- **Outdoor sensor plausibility.** With a weather entity configured, the advisor compares the controller's outdoor sensor with the entity's current conditions. The median daily difference over the last 30 qualified days flags a persistent offset of 3 K or more after 14 days; confidence is capped at 0.5 because the weather source may itself be off. Observational and snoozable.
- **Cold-day capacity observation.** While a circuit heats toward its setpoint, the advisor counts samples at least 1 K below it. At least three cold days (mean ≤ 0 °C) within 14 days, two or more undersupplied (60 % below), raise a per-circuit finding; confidence capped at 0.7. No max-flow register exists on these controllers: observational, not a diagnosis.
- **Week-over-week electricity, split by cause.** `energy_bridge_week` compares the last seven days with the seven before: weather (degree days at last week's efficiency), hot water, efficiency and a labelled remainder. Incomplete weeks keep unproven causal shares in the remainder. An analysis of local day records.
- **Tank-top temperature observation.** The daily local history shows summed minutes at or above the configured probe threshold. Separated periods count; this is neither a continuous hold nor a drinking-water hygiene assessment. It does not contribute to the health score, winter readiness or AI health reports.
- **Recurring fault flags, by outdoor band.** Each single fault flag's starts and active minutes are counted over thirty days and sorted into the outdoor bands below 0 °C, 0–10 °C and from 10 °C, so a flag that only appears in frost is told apart from a constant one. The collective alarm keeps its own check.
- **Maintenance interval.** The local countdown uses a confirmed reference bound to compressor stage-1 hours (Web), or heat-source pump hours (Modbus). Missing or changed counters stay unknown; a zero countdown raises a repair issue. `idm_heatpump.reset_maintenance` explicitly starts a new interval from a current reading.
- **Winter readiness.** `health_winter_readiness` summarises the checks that should pass before the heating season — communication, plausible sensors, DHW target, backup heater on mild days, repeated alarms and recurring fault flags — as `ok`, `problem` or `unknown`.
- **Configuration guard.** `idm_heatpump.save_setpoint_snapshot` stores confirmed writable setpoints as your reference. The sensor `config_drift` and a repair issue show known deviations. Missing readings do not clear a repair or replace the reference. Temporary automation ownership preserves earlier reference values. Restoring settings stays your decision. Nothing is written.
- **Setpoint export in diagnostics.** *Download diagnostics* lists every writable setpoint with value, unit and range under `setpoints`, next to the saved reference: a local export of the plant's settings before maintenance or a firmware update.

### 🐛 Bugfixes

- **Energy and health history evidence.** The weekly weather estimate uses one consistent baseline and stays unknown with incomplete coverage. Fault checks require actual flag observations before returning a clear result. Plant history is saved during frequent polling and reloads, and removed with its integration entry.

## [0.47.0] - 2026-12-31

### ⚠️ Upgrade notes

- **No entity migration.** The local advisor additions are read-only and use the Smart profile. Cloud consent is renewed as noted below. The two degree-day sensors gain attributes; their standard figures stay as they are. Rollback is the previous version — nothing is stored differently.
- **Cloud reports ask for consent again.** The numeric forecast figures joined the cloud payload, so the earlier cloud consent no longer applies: HA AI Task, OpenAI and Z.ai reports fail closed until you tick *Allow sending …* under *Configure → AI adviser* once more. Local reports (facts mode, Ollama) are unaffected.

### ✨ New

- **Advisor events for findings and score drops.** Besides `idm_advisor_recommendation`, the advisor fires `idm_advisor_anomaly` when an anomaly recommendation is issued or changes, and `idm_advisor_health_warning` / `idm_advisor_efficiency_warning` when the named score falls below 60 and again (`active: false`) once it recovers to 70 or more. With hysteresis, and also offered as device triggers of the entry's main device. No plant write.
- **Condensation risk during cooling (#918).** Pair air temperature and humidity per room; compare measured and requested cooling water separately against the highest valid dew point. The 1 K buffer warns of potential plant-wide risk, including prospective target-only risk. No floor-temperature measurement or automatic protection. No field validation.
- **Degree days around your building's heating limit.** Once the advisor has learned the building's heating limit, *Heating degree days* and *Heat per heating degree day* add `plant_degree_days`, `plant_heat_per_degree_day`, `heating_limit_c` and `heating_limit_source` — the same VDI 3807 shape around your own limit, so mild days your plant really heated count. The standard figures are unchanged.
- **Forecast figures in AI reports.** Every report lists numeric minima, maxima and means of the configured weather, price and PV sources for the next 24 hours, the eight-day minimum and the cheapest hour (UTC). They are an explicit group of the cloud payload too, which is why the cloud consent is asked again.


### 🐛 Bugfixes

- **Renewed cloud consent (#919).** Existing localized consent forms explicitly disclose the numeric forecast figures; old consent remains invalid.
- **Modbus communication diagnostics (#920).** Separate the historical typed exception and register context from the instantaneous socket state; report the latest observed request and last successful/failed request times independently of the rolling window. Unsupported addresses are not labelled as network errors. No extra reads, configuration changes or API pin changes.

### 💼 Maintenance

- **Fleet comparison design (#922).** Server-first telemetry v4 proposal only; per-band eligibility threshold and aligned interval requirements clarified. No new telemetry, server change, sensor or upload.

## [0.46.0] - 2026-12-31

### ⚠️ Upgrade notes

- **No migration required.** The AI plant adviser stays opt-in and read-only. Its report sensor gains four attributes with the next generated report; reports saved earlier keep their facts until regenerated. Entity IDs, the API pin 2.29.1 and every write path are unchanged.
- **Dashboard card needs Home Assistant 2027.1.** From 2027.1 on, the generated dashboard's overview starts with an **Energy flow** diagram. On an older version that card shows its source as text, so remove it there; everything else works unchanged from 2026.11.

### ✨ New

- **Energy flow diagram.** `idm_heatpump.generate_dashboard` adds a Mermaid card to the overview (Home Assistant 2027.1+): outdoor → heat pump → hot water and each heating circuit with a flow sensor, every node showing its live temperature, power and COP through templates. Nodes exist only for entities your plant has.
- **Home Assistant 2027.1 guide.** The wiki explains the Energy dashboard's new **Heat** tab with the *Heat pump thermal energy total* sensor and fixed costs, the single restart notice with its trigger and condition, the explanation for unavailable entities, hiding unneeded tiles, and what it means that Home Assistant's AI assistant can read diagnostics.
- **AI report summary, changes and insights.** Each generated report adds `short_summary`, `report_delta` (new and resolved health findings, COP difference to the previous report) and `fallback_reason` to the **AI report (experimental)** sensor, plus six deterministic `insights`: defrost, immersion-heater share, hydraulic balance, bivalence/lockout, DHW comfort and preheat outlook. No extra read, no write; a missing input yields `unknown`.
- **Advisor focus everywhere.** Ask Assist for the most important recommendation and get one spoken answer; the generated dashboard's advisor view ends with a focus card; dismissing a recommendation mutes its topic for 30 days; the health report sorts its checks into `finding_classes`; a COP deviation below 5 % stays `normal`.
- **Payload transparency.** Diagnostics carry a dry run of the cloud and telemetry payloads (`outbound_payload_previews`, identifiers redacted, no network call). The cloud payload itself drops empty values from the unchanged allowlist.

### 🐛 Bugfixes

- **Advisor measurement provenance.** Observed daily defrost minutes and current DHW charge duration are not completed-cycle averages. Heating hydraulics are evaluated only with confirmed heating and running compressor; reversed spread and missing DHW evidence remain unknown rather than giving misleading warnings or reassurance. No extra reads or writes.

### 💼 Maintenance

- **Development helpers.** Dry-run previews of the cloud and telemetry payloads and the offline evaluator `scripts/eval_ai_advisor.py` need no network. The concept and the shipped scope are in `docs/dev/ai-advisor-improvement-concept-2026-12.md`.
- **Beta preview in CI.** The real-Home-Assistant smoke leg additionally runs against the next Home Assistant beta (currently 2027.1.0b0) as an advisory job: a red beta never blocks a release, a green one shows the next release already boots the integration.
- **Home Assistant 2027.1 housekeeping.** Its automatic removal of duplicate config entries cannot hit this integration, because a second entry for the same endpoint is refused. Its redaction of repair issue data removes nothing a support case needs: issues store only the entry ID, a scan interval and firmware identifiers, and a source guard keeps it that way.

## [0.45.2] - 2026-12-30

### ⚠️ Upgrade notes

- **No migration required.** Install API 2.29.1 through the manifest. Energy statistics request heating and defrost counters where available. Existing energy entities, calculations and write paths stay unchanged.

### 🐛 Bugfixes

- **Heat comparison (#900).** Diagnostics distinguish lifetime offsets from paired gains for Navigator 10 Web, Modbus and local Analytics. Check the observation times, defrost energy and heating-only COP before drawing conclusions. A single snapshot cannot explain an interval discrepancy.

## [0.45.1] - 2026-12-30

### ⚠️ Upgrade notes

- **No migration required.** API 2.29.0, existing IDs and write safeguards are unchanged. Where the Navigator 2.0 reports B2 only over Web, use the *Flow meter (Web)* entity, in L/min, after reloading the integration.

### 🐛 Bugfixes

- **Web measurement deduplication (#909).** Keep the Web sensor when the corresponding Modbus register is missing from the configured map, even with other Modbus registers active. All 23 duplicate candidates now check their specific counterpart, including the full map when polling is narrowed. Existing Modbus counterparts retain priority; no new aliases, reads or writes are introduced.

## [0.45.0] - 2026-12-30

### ⚠️ Upgrade notes

- **No migration required.** This release installs idm-heatpump-api 2.29.0. Roll back to 0.44.7 with its bundled dependency pin if necessary. No new writes or service credentials are required.

### ✨ New

- **Navigator 10 readings.** Where exposed by the local Web session, see DHW start and stop temperatures, circuit C normal and eco targets and the circuit mode code. Active Modbus entities keep priority.
- **Power comparison (#900).** Diagnostics show both thermal power readings and their signed difference when available. COP and energy calculations remain unchanged. Equipment options are reported as numeric codes.

## [0.44.7] - 2026-12-29

### ⚠️ Upgrade notes

- **No migration required.** Entity IDs, stored setpoints, API 2.28.2, minimum Home Assistant version and EEPROM protection stay unchanged. A matching Navigator 10 Web choice list can exclude manual cooling from the mixed-mode thermostat and circuit mode select.

### 🐛 Bugfixes

- **Manual cooling choices (#890).** Respect the controller's offered modes for each heating circuit, even when Modbus supplies the entity. Refuse unavailable cooling requests before sending or retrying them. Without a usable Web list, keep the existing Modbus choices; do not infer availability from a stored setpoint.

## [0.44.6] - 2026-12-28

### ⚠️ Upgrade notes

- **No migration required.** The Home Assistant minimum, API pin, existing entity IDs, device control and write protection are unchanged. The heating-circuit thermostat exposes heating presets only when the mode allows them.

### 🐛 Bugfixes

- **Thermostat presets (#890).** Hide the unsupported preset capability and choices during manual cooling, Off and the time program. Restore them when the circuit returns to a heating mode. This does not infer a cooling Eco operating mode from the existence of a cooling setpoint register.

## [0.44.5] - 2026-12-28

### ⚠️ Upgrade notes

- **No migration required.** Entity IDs, option keys and write paths stay unchanged, as do the Home Assistant 2026.11.0 minimum. The integration now pins `idm-heatpump-api` 2.28.2; Home Assistant installs it with the update. The *Smart grid status* sensor is unavailable, without a logged warning, while the utility lock program is enabled on the controller.

### 🐛 Bugfixes

- **Smart grid status under the utility lock program.** A Navigator 10 with the controller's utility lock program enabled answers 255 on register 90. The library rejected that value on every poll and logged a warning, and the sensor stayed unavailable. 255 is the "no value" sentinel, not a fifth state; it is now declared as such (#894).

### 💼 Maintenance

- **Library pin and tests.** `idm-heatpump-api` 2.28.2 declares the sentinel and the register reference lists it. Tests pin that the integration's own client passes the value without a warning, that every other undocumented value stays rejected and that the derived consumers ignore it. No integration code changed.

## [0.44.4] - 2026-12-28

### ⚠️ Upgrade notes

- **No migration required.** Entity IDs, option keys, register maps, write protection and EEPROM intervals stay unchanged, as do the Home Assistant 2026.11.0 minimum and API 2.28.1. During an unresolved heating-circuit profile change, wait for the mode to settle before editing the thermostat target; dedicated setpoint number entities remain independent. Clearing an entity picker in the options removes that source.
- **Energy area saves without all power sources.** An unset external power source no longer blocks saving the energy area with an entity validation error. Existing settings are kept.

### 🐛 Bugfixes

- **Thermostat profile transitions.** Reject a setpoint edit that would address a provisional or superseded profile. Recheck the intended target inside the manual-write queue and before delayed delivery. If a mode change fails, the dormant profile is not accidentally edited by the thermostat.
- **Energy area saves again.** The external power pickers offered an empty source as a suggestion; inside the power section the frontend sends that back as an empty string, which the entity selector rejects. Saving the area failed for every plant with an unset power source. An unset source now offers nothing.
- **Setpoints follow the circuit mode.** A heating circuit or zone room that is off or on its time program refuses preset changes with a hint instead of writing an unusable target. Web-only cards offer the Eco target in Eco mode and no room target while cooling. The advisor evaluates room temperatures only for circuits that currently heat.
- **Deferred selections survive the controller's echo.** After an accepted write the controller can answer with the previous value for a poll or two. Such a selection is no longer cancelled as changed on the controller; it is delivered and confirmed by a strict readback.
- **Dialogs keep what you typed.** A retry after a failed Modbus check keeps the web-access toggle with the PIN. The recovery form, the subnet scan, the telemetry consent, the bridge client address and the free-text plant model keep submitted values after an error. Two dropdowns show translated labels, and the reconfigure message fits every path.
- **Web-only fallback.** A model override typed in the connection form is stored on the web-only path and offered again on retry; a form without the field keeps the stored override. Paused forwardings keep their sources. An explicit Modbus connection mode returns to automatic so that the chosen web-only operation takes effect.
- **Entity pickers can be cleared.** Room, humidity, storage, advisor, weather, price, PV forecast, AI task and forecast source pickers show a stored selection as a suggestion. Clearing the field removes the source instead of restoring it, completing #489 for the remaining pickers.
- **Stored figures after a restart.** An integer too large for a float in persisted history no longer breaks the operating analysis and the energy ledger.
- **Entity names in further languages.** The solar mode select, the hot-water circulation and the differential-temperature pump sensors carry their names in all seven further languages, and Spanish and Romanian gained seven missing keys. The generator check runs again.

### 💼 Maintenance

- **Coverage gate at 100 %.** CI requires full line coverage of the integration and measures the whole configuration flow, four modules instead of one file. The platforms, coordinator, transports, advisor, services, bridges and dialogs gained tests for their remaining branches; nine defensive guards carry a documented exclusion.
- **Beta-feature notice.** An unreachable comparison branch left over from the five configuration areas was removed, and tests pin the state invariant it relied on.

## [0.44.3] - 2026-12-28

### ⚠️ Upgrade notes

- **Control changes can wait.** Readable EEPROM settings and zone room controls now retain the latest selection during a local write interval. The plant write protection sensor lists pending values and retry times. Unloading clears them. Raw writes, push buttons and measurements are excluded.
- **No migration required.** Entity IDs, the Home Assistant 2026.11.0 minimum and API 2.28.1 stay unchanged. This direct stable patch has a documented maintainer exception for the seven-day soak and physical controller verification. Field confirmation remains open for #887 and #890.

### 🐛 Bugfixes

- **Heating circuits (#890).** Thermostats display and edit the Eco target in explicit Eco mode and the cooling target in manual cooling. Web-only cards distinguish cooling from heating. The advisor uses the Eco target for new observations and explanations.
- **Delayed writes.** All cards for the same register share the latest selection. A fresh read before retry protects changes made on the controller. An unreadable or changed value cancels the request. The EEPROM interval and plant write protection remain in force.
- **Hot water.** A locally blocked first boost write leaves no restoration pending and does not consume an automatic charging cooldown. Deferred rollback checks which values the boost still owns.
- **External measurements.** Power and climate actions check local guards for the whole batch before transmission. Network failures may still interrupt a batch in progress.
- **Heat-pump flow (#887).** When native and plain web flow are unavailable, the mixed-mode deviation diagnostic can use a labelled intermediate-loop reading. It identifies the source and keeps the separate register readings intact.
- **Advisor settings.** Entering a dash now removes a provider key even when the AI advisor is disabled. A blank field preserves the existing key.

## [0.44.2] - 2026-12-27

### ⚠️ Upgrade notes

- The eleven calculated temperature differences retain their entity IDs and native Celsius values. Home Assistant now uses the temperature-delta device class; Celsius and Kelvin differences are numerically identical, and Fahrenheit is converted without the absolute-temperature offset. Previously recorded erroneous statistics are not rewritten.
- On plants with a separation heat exchanger, dual-label web temperatures remain separate entities. A missing native HP temperature is no longer filled with a different physical circuit in mixed mode. Web-only installations retain the explicit intermediate-loop proxy when no usable plain flow/return values are available.

### 🐛 Bugfixes

- **Temperature differences (#886).** Flow deviations, heat-pump and source spreads and DHW setpoint deviation use the correct device class.
- **Heat-pump flow deviation (#887).** Preserve native Modbus precedence; use only matching plain web measurements in mixed mode. Web-only readings no longer mix circuits. Diagnostic attributes identify the source, actual temperature and highest circuit setpoint, not a dedicated controller target. The reported plant's register 1050 still needs field confirmation.

## [0.44.1] - 2026-12-27

### ⚠️ Upgrade notes

- **No reconfiguration required.** This patch improves setup dialogs and local Assist answers. Existing write protection and access settings stay as configured.

### 🐛 Bugfixes

- **Local Assist.** Questions such as “Any hot water faults?” now report plant fault indications before measurements. Uninitialized outdoor readings are excluded without hiding real frost.
- **Duplicate addresses.** An existing connection now shows a translated field error.
- **Exact model selection.** The setup dialog shows the selected series and a translated field label instead of `plant_model`.
- **KNX setup.** The base address help links to the group address generator without a formatting error in the expanded sensor settings.
- **Web-only fallback.** The dialog explains that some controls can remain available without Modbus and points to write protection for monitoring only.

## [0.44.0] - 2026-12-27

### ⚠️ Upgrade notes

- **Restore calendars if you use them.** Open **Configure → Plant & safety** and enable both **Controller time programs** and **Time-program calendars**. The new calendar switch defaults to off. Existing calendars return with their previous entity IDs. Level sensors continue to work independently of the calendar switch.
- **Bridge keys now have a separate revocation action.** Under **External interfaces → Revoke access**, choose the read key, the control key or both. Editing settings retains existing keys unless you request replacement.

### ✨ New

- **Shorter setup.** Review the detected controller, circuits, zones and cascade, then optionally enable write protection. Choose a custom model when needed. Local web access is optional.
- **Five configuration areas.** Edit plant settings, energy and tariffs, sensors, advice or external interfaces directly. Expand sections for room offsets, seasonal forwarding, KNX and optimizer settings. The menu shows write protection, web access and AI status.

### 🐛 Bugfixes

- **Safer edits.** Circuit A is required. Editing one area preserves unrelated mappings. Setup and repairs accept custom model names. Time-program reads are cancelled on unload.
- **Write protection and reports.** Protection covers writes spanning registers 4107 and 4108. Adviser reports handle missing or invalid readings more consistently.

### 💼 Maintenance

- **Updated and tested with idm-heatpump-api 2.28.1.** Includes Navigator 10 WebSocket cancellation fixes and stricter handling of invalid register values. Home Assistant 2026.11.0 remains the minimum.

## [0.43.0] - 2026-12-27

Automations can now react to what the heat pump does, with the values of the change. The energy statistics learn periods — yesterday, the season with degree days and a reference heater, standby and the backup heater — and the cycle analysis reports how the compressor runs and pauses, with a marker for conspicuous cycling, while the adviser's learned models become readable figures. The controller's weekly time programs are shown in Home Assistant, strictly read-only — and one option can hold the whole integration to read-only.

### ⚠️ Upgrade notes

- **Rollback is safe.** Existing energy totals and cost history are kept as they are. The new period figures start empty and fill as the plant polls, and two new options (season start month, minimum period energy) take their defaults until configured. Rolling back removes the events, the device triggers and the period figures again.

- **Period COPs wait for real energy.** The six existing period COP sensors (`energy_cop_today`, `energy_cop_month` and the heating/hot-water today and month figures) show no value until their period has integrated the configured minimum electricity (0.5 kWh by default). The lifetime total COPs keep their values from the first kilowatt hour; 0 disables the check.

- **Eight new options, eighteen new entities, four new health checks.** The Smart profile records cycling figures and seasonal figures; recording begins empty and the options take their defaults until configured. The reference-heater sensors need a configured fuel, the oversize factor a rated heating capacity, the seasonal health checks weeks of ledger history. Rollback is safe: nothing is written.

- **Off by default and rollback safe.** The time-program option needs a Navigator 10 family controller with web access and the stored local web PIN. Disabling it removes the time-program calendars and level sensors again; nothing else changes and nothing is ever written to the controller.

- **New option worth knowing: plant write protection.** It ships off by default, so nothing changes on upgrade. Switched on, it refuses every write to the heat pump and stops the automatic writers until it is switched off again; the entry reloads once when you change it. Rolling back while it is on re-enables every writer.

### ✨ New

- **Plant events and device triggers.** `idm_heatpump_event` fires when a compressor starts or stops, a defrost starts or ends, the operating mode changes, the collective fault is raised or cleared, or the controller reports a new internal message. The automation editor lists them as device triggers of the main device.
- **Plant write protection.** One option turns the integration into an observer: control entities, the write services, the controller clock and every automatic forwarder refuse with a translated error, while readings, advisers and the KNX bus serving continue. A boost, a leased limit or a scheduled setpoint started earlier can still be given back; a diagnostic sensor shows the state.

### 💼 Maintenance

- **Grid-operator control guide.** A bilingual wiki page explains the controller's three utility mechanisms (utility-lock time program, lock input, register 4108), how to monitor them without writing, what the integration deliberately does not offer, and the unverified contractual side — the stale example that set the power-limit number by hand is replaced with the sanctioned paths.

- **Period figures.** A day-by-day ledger (740 days, about two heating seasons) behind the statistics reports COP for yesterday and the heating season, with recorded energies, days, season start and the previous season's figure as attributes. A twelve-month season begins with the configurable season start month (default October), and a minimum-energy option keeps short periods from showing noise.

- **Standby and backup heater.** Intervals with the operating mode Off at both ends feed a lifetime standby counter plus rolling week figures for standby energy, hours and mean power. Plants whose data carries the heater counter get backup-heater share sensors for the month and the season; they are available from the first usable counter difference.

- **Tariff units and heat cost.** Tariff sensors priced per MWh (EUR/MWh or €/MWh) are now accepted alongside €/kWh, EUR/kWh and ct/kWh. With a tariff configured, new sensors show the electricity cost of the season and the heat cost per produced kilowatt hour for the month and the season, withheld while costs are unreliable.

- **Conspicuous cycling marker.** A problem binary sensor turns on while more compressor starts than `cycling_starts_per_hour` (default 3) fall within any rolling hour, a run stays shorter than `cycling_critical_run_minutes` (default 6), or more than `cycling_starts_per_day` (default 0, off) starts occur within 24 hours. Attributes name the triggered limits and counts, so automations can react without any write.

- **Cycling figures.** The cycle analysis keeps completed run records (35 days), monthly start counts and daily defrost seconds. New sensors show the shortest pause today — the real off time between a stop and the next start — plus short and critical runs, minutes per start, defrost minutes, defrosts yesterday and the cycles of yesterday and the season.

- **Controller time programs.** One calendar and one level sensor per program (heating circuits, hot water, circulation, utility lock), read over the local Navigator 10 WebSocket from the settings tree. Levels follow the controller dictionary; level 3 stays "other". Tree hourly, programs every ten minutes, stale marked after two hours.

- **Read-only observer.** The feature sends only the two read frames of the local web interface and never a `setting/save` or any other write frame; programs the controller refuses are latched and not asked again, and failed reads keep the previous programs.

- **Seasonal figures.** The season now reports a heat-weighted Carnot efficiency factor, heating degree days after VDI 3807 (20 °C indoor, 15 °C limit, 18 hours of outdoor coverage per counted day) and the heat per heating degree day — the building's specific heat demand — each with the completed previous season as its attribute comparison.

- **Advisor read-outs.** The learned models become readable: the heating limit where fitted demand reaches zero, the design heat load at the configured design outdoor temperature (default −12 °C), an oversize factor against an optionally entered rated heating capacity, and the learned COP curve as an attribute of the expected COP sensor.

- **Four seasonal health checks.** The optional health monitor now flags a risen standby power, backup-heater work on mild days, season electricity clearly above the previous season's at the same outdoor temperatures, and a hot-water COP clearly below last year — each conservative, with the numbers behind every verdict as attributes.

- **Reference heater estimate.** With gas or oil configured (fuel, price, boiler efficiency), two sensors estimate what that heater would have cost over the season's heat and the saving plus CO₂ against the real electricity. Marked as an estimate everywhere; factors are approximate, never a measurement.

### 🐛 Bugfixes

- **Web PIN no longer reaches the log.** The controller's WebSocket URL carries the PIN as `auth_code`, and aiohttp prints that URL when it rejects the handshake. With debug logging on, that text could end up in the log. A filter now replaces the code with `**REDACTED**` in every logged message and exception chain; host and port stay visible.

- **Absent registers no longer invent activity.** With unused-register filtering off, a 255 from an absent compressor, aggregate alarm or hot-water-demand register was decoded as on: false start edges, invented alarm starts and phantom hot-water charges. Sentinel readings now count as no valid state; only an answering register drives the cycle, alarm and charge tracking.

- **HeatpumpMonitor export.** The `export_heatpump_monitor` service reads the heating and hot-water performance factors from the energy statistics totals again. On a Smart-profile entry it stopped with an attribute error instead of returning the snapshot.

- **Time-program level sensors appear after the first read.** The sensor platform ran at setup before anything could be read and had no way to add entities later, so the level sensors never existed in a real installation. They now join through the observer after its first successful read, within about a minute.

## [0.42.1] - 2026-12-26

Give each heating curve time to take effect before suggesting another adjustment.

### ⚠️ Upgrade notes

- **Observation starts fresh once.** Older room deviations cannot reliably be linked to a heating curve. The first reading starts a new observation period for each circuit. Other learned data and controller settings stay intact.

### 🐛 Bugfixes

- **Heating curve advice.** A detected change withdraws the previous suggestion immediately. The advisor waits at least 168 hours and needs seven past days with room temperature and setpoint readings under the new setting. Restarts preserve progress.
- **24-hour plan.** Each circuit shows its setting, observation start, days with readings and earliest review time. If readings are missing after a week, the panel explains why the advisor is still waiting.

## [0.42.0] - 2026-12-25

Review virtual heating decisions and compare forecasts with measurements.

### ⚠️ Upgrade notes

- **No new permissions.** Existing observations remain in Observe. New installations default to Off. Simulate requires explicit confirmation. Automatic operation is unavailable. Neither active mode changes schedules, grid signals or settings.

### ✨ New

- **Local scenarios.** Compare solar export, household loads, overnight battery needs, tariffs and comfort. Inspect 15-minute virtual decisions and check export again at the next sample. Optional local alerts highlight risks and opportunities.
- **Reports.** Review the past day and week, heating energy, compressor cycles and grid events. Compare previous forecasts with measured values and learn bounded corrections from sufficiently complete days. Price differences show potential only.

## [0.41.1] - 2026-12-25

Explain observations on mobile and share the Predictive Advisor plan.

### ⚠️ Upgrade notes

- **Grid priority.** Manual writes to 4108 are blocked. Only the originating automatic session can release early. Automatic leases created on this version retain their remaining timeout on restart. External controllers remain outside these protections.

- **No new permissions.** Existing observations and history stay in place. Refresh your browser to load the updated panel.

### ✨ New

- Reuse the existing Predictive Advisor plan and recommendations when available. Skip duplicate forecast requests and ranking.

- Distinguish observed SG status changes from confirmed bridge limits and releases. Add a 1, 3 or 7 day outlook with explicit gaps.

- Show the reason behind each recommendation, measured power history, learning progress and the distinction between a forecast and an actual command. Remove the migration upload from the dashboard.

## [0.41.0] - 2026-12-25

Local forecast observation with no bridge dependency.

### ⚠️ Upgrade notes

- **Observation stays off.** Forecasts are experimental and may be wrong. Enable only after reviewing the data sources. Export any legacy journal before switching. Revoke legacy forecast sharing separately. No heating control is enabled.

### ✨ New

- Review 14 days of local heating and hot water opportunities in the administrator sidebar. Combine hourly weather, PV, tariff and plant observations. Distinguish imported history from learned patterns.

## [0.40.1] - 2026-12-25

Scoped bridge key renewal for local observation and mutual TLS.

### ⚠️ Upgrade notes

- **Rotation is opt-in.** Enable it only with a dedicated bridge client. Saving the read form replaces the read key. Existing control permissions stay separate. Local plain HTTP remains limited to loopback reads. Before rollback stop the app, check register 4108 locally and replace keys manually.

### ✨ New

- Allow Bridge 0.0.4 to replace one authorized key digest at a time. Require mutual TLS for control rotation and defer replacement during active leases. The endpoint cannot create permissions or change limits.

- Live forecasts are an early experiment and may be incorrect. They are off by default. Both the integration and app require explicit consent. Selected readings and weather support local logging only. The forecast cannot send control commands.

## [0.40.0] - 2026-12-25

Optional EEBUS diagnostics, client certificates and local service reports.

### ⚠️ Upgrade notes

- **Experimental control remains disabled by default.** Existing single limits stay fixed. A lower minimum grants additional commands that may stop the compressor. Revoke control and verify 4108 locally before rollback. No independent hardware qualification or seven-day soak.
- The optional mutual TLS listener needs per-entry certificates and a private firewall rule. Keep the port at zero to retain the previous transport.

### ✨ New

- Inspect heartbeat, watts and lease state, revoke control locally, and receive Repairs for failed recovery or repeated authentication failures. A new lease can select a value in an explicitly authorized range.
- Compare local read-only technician snapshots with the bilingual field reference and print the report to PDF.

## [0.39.0] - 2026-12-25

The integration now offers separate permissions for reading local bridge data and controlling one power limit. Automatic LPC control remains experimental. The maintainer waived the seven-day soak for this release.

### ⚠️ Upgrade notes

- **Both permissions default to off.** Upgrading preserves existing grants. An authorized control client can stop the compressor. Use only in supervised trials with direct HTTPS and independent metering. Before rollback, stop the client, verify release of register 4108 locally and revoke both keys. A network outage can prevent automatic release.
- Home Assistant installs idm-heatpump-api 2.28.0. No technician code is needed for bridge access.

### ✨ New

- Read electrical power and configured tariffs with a dedicated key. Authorize a separate client for one preselected watt limit. Use a single-use challenge, verified register readback and five-minute leases. The interactive client supports status and manual release.
- Pair with [EEBUS Heat Pump Bridge 0.0.2](https://github.com/Xerolux/eebus-heatpump-bridge/releases/tag/v0.0.2) for experimental automatic control. Bind renewal and release to the originating lease. Prioritize manual changes and retry pending recovery after restart.
- Document all 233 reviewed Navigator 10 technician fields, sign-out and power-limit observations in English and German.

## [0.38.0] - 2026-12-24

Navigator 1.0 and 1.7 controllers report their heat output under a register of their own, which COP, energy statistics, the advisor and the Assist agent did not know. They now accept it, and the electrical input is read on units without the PV block as well.

### ⚠️ Upgrade notes

- **Update normally.** Home Assistant installs idm-heatpump-api 2.27.0. Nothing resets and no controller write changes, and Navigator 2.0, 10 and Pro keep their register map. Rolling back is safe; the COP and energy entities of a Navigator 1.x then become unavailable again, and 0.37.2 restores the 2.26.0 pin.

### ✨ New

- **COP and energy statistics on Navigator 1.0/1.7.** `thermal_power_total` (1072) counts as a thermal source when the shared family's registers are absent, also for the advisor and the Assist agent ([#838](https://github.com/Xerolux/idm-heatpump-hass/issues/838)). The electrical value (4122) is now found on units without the PV block too, as a holding register where the input register is rejected.
- **Pins `idm-heatpump-api` 2.27.0.** The library detects 4122 on a Navigator 1.x independently of the PV block; a busy or gateway answer during that probe fails the detection instead of returning a plant without the measurement.
- **Known limits on Navigator 1.x.** The form without the PV block rests on reads from one unit, and a manual model override builds the register map from the chosen name, so it carries no power measurement. Whether a unit with a flow sensor reports its heat output on 1068 is open ([#838](https://github.com/Xerolux/idm-heatpump-hass/issues/838)).

### 💼 Maintenance

- **SolarEdge template mapping corrected.** The reference for typing the integration's options into the SolarEdge wizard no longer names the forwarding interval that left in 0.28.4.
- **Navigator 10 findings in the wiki.** What the controller does with the electric heater power input, that function codes 03 and 04 answer alike, and that a read must start at a register's first word ([#839](https://github.com/Xerolux/idm-heatpump-hass/issues/839)).

### ❤️ Thanks

- **@bertrijken contributed the Navigator 1.x heat output and power meter.** Their Navigator 1.7 read the heat output on 1072 while 1068 and 1070 stayed at zero, and 4122 as a holding register without the PV block. Both changes arrived as pull requests: the integration's thermal source order and the library's detection ([#843](https://github.com/Xerolux/idm-heatpump-hass/pull/843), [idm-heatpump-api#203](https://github.com/Xerolux/idm-heatpump-api/pull/203)).

## [0.37.2] - 2026-12-23

0.37.2 pins idm-heatpump-api 2.26.0, which stops a busy controller from retiring registers: an answer for the whole heat pump is retried and then fails the poll, exactly like the gateway answer of a proxy since 0.37.1.

### ⚠️ Upgrade notes

- **Update normally.** Home Assistant installs idm-heatpump-api 2.26.0. No register, option or controller write changes, and nothing resets. Rolling back to 0.37.1 restores the 2.25.0 pin.

### 🐛 Bugfixes

- **Acknowledge and Server Device Busy no longer retire registers.** The library used to read every register of an affected group on its own and retire it after three polls. Such answers are now retried and then fail the poll like a lost connection; model detection reports a failed probe instead of a plant with fewer circuits ([modbridge#278](https://github.com/Xerolux/modbridge/issues/278)).
- **Pins `idm-heatpump-api` 2.26.0.** No register map, decode or write change; the library's only change is the one above.

## [0.37.1] - 2026-12-22

0.37.1 keeps a proxy outage from leaving entities behind. A gateway's "no
answer from the controller" is treated as the lost connection it is, no
register stays unread once the connection is back, and a write that never
reached the heat pump is no longer reported as one the heat pump refused.

### ⚠️ Upgrade notes

- **Update normally.** No register, option or controller write changes, and nothing resets. An installation whose entities are already affected recovers with the reload that installs this version. Rolling back to 0.37.0 is safe.

### 🐛 Bugfixes

- **Entities no longer flap unavailable after a proxy outage.** A proxy with an open circuit breaker answers every request with exception 0x0B; the library counted that against the first poll group's registers and stopped reading them, so their entities went unavailable each scan. Gateway exceptions are now connection failures and no register stays skipped ([modbridge#278](https://github.com/Xerolux/modbridge/issues/278)).
- **A gateway answer is no longer a rejected write.** When a proxy reports that the controller did not respond, the write is reported as not delivered (*IDM register write connection failed*) instead of *write rejected* with its GLT-permission advice. Log line and write error lead with the exception code and its meaning.
- **A register the library stopped reading is visible again.** Its one warning per register is no longer filtered from the log; that filter hid why entities stayed unavailable after an outage.

### ❤️ Thanks

- **@7weazel7 separated the proxy outage from the register behaviour.** Passive captures, entity history at poll timestamps and a precise description of both patterns made the cause traceable in the code ([modbridge#278](https://github.com/Xerolux/modbridge/issues/278)).

## [0.37.0] - 2026-12-21

Navigator 2.0 gains 17 optional local web readings.

### ⚠️ Upgrade notes

- **Update normally.** Home Assistant installs idm-heatpump-api 2.25.0. Enable the local web connection and reload with the controller online. Rolling back to 0.36.1 removes the new readings. No settings are migrated.

### ✨ New

- **Check source temperatures and pump outputs.** Labelled B43 and B36 distinguish inlet from outlet. Digital M15 and M16 show the controller outputs independently of fault inputs with the same identifiers.
- **Inspect solar and hot water settings.** Read collector, return, charging and R2 temperatures, solar limits, mode, sensor type, recooling settings and DHW charging thresholds where available. Active Modbus registers retain precedence. No new controls or writes.

## [0.36.1] - 2026-12-20

0.36.1 quiets the debug log and names the integration's categories in its manifest. No register, option or controller write changes.

### ⚠️ Upgrade notes

- **Rolling back is safe.** Neither change below alters a register, option or controller write; nothing resets.

### 🐛 Bugfixes

- **The web fallback is no longer logged on every poll.** A register that Modbus reports as not present and the web supplement fills is named in one debug line when the set of filled registers changes. On a plant without a plate heat exchanger the same line was 781 of 1,249 log lines in under four hours ([#804](https://github.com/Xerolux/idm-heatpump-hass/issues/804)).

### 💼 Maintenance

- **The manifest names its categories.** HACS reported the integration manifest as having none. It now declares heat pumps and air conditioning as its category and water heaters as its second one — the values Home Assistant passes to the Marketplace catalog. No behavior changes.

## [0.36.0] - 2026-12-20

0.36.0 completes the room temperature forwarding and widens the read-only side of the integration: a plant summary report, a plant health score, three more automation blueprints, and interface, entity names and Assist agent in more languages.

### ⚠️ Upgrade notes

- **Worth switching on.** The plant report service needs the Smart profile's statistics, the health score and the dashboard's Health view the health monitor; both are integration options. The three new blueprints appear in Home Assistant's blueprint chooser. An entry that keeps both off changes only by the fixes below.
- **Rolling back is safe.** This release pins `idm-heatpump-api` 2.24.0, whose one new write option is used only for the sentinel below. Rolling back to 0.35.0 removes the new reports and returns the room temperature forwarding to its blocked sentinel write. No register addresses change.
- **One new write reaches the heat pump.** With every source of a heating circuit unavailable, the register's "no value" sentinel is now written; it had been blocked before it was ever sent. A Navigator 10 accepted it in one guarded test. A controller that refuses it is reported once per heating circuit and keeps the last value.

### ✨ New

- **Read the plant's record as a report.** The `generate_plant_report` service returns a read-only summary of the energy, COP, cost, CO₂ and operating analysis observed since the trackers were enabled, as structured data and Markdown. It is no calendar year and writes nothing to the heat pump.
- **See one number for the plant's health.** The *Plant health score* sensor distils the health checks into a value from 0 to 100; a check that does not apply to the plant costs nothing. The generated dashboard gains a Health view with the score, the report and the problem sensors.
- **Start with three more automation blueprints.** *Defrost Started Notification*, *Low COP Alert* and *Maintenance Reminder* join the existing blueprints and are importable from the blueprint chooser.
- **Use the integration in more languages.** Entity names arrive in French, Spanish, Italian, Dutch, Polish, Czech and Romanian, the interface in Spanish and Romanian, and the Assist agent answers in nine languages.

### 🐛 Bugfixes

- **The "no value" sentinel of the room temperature forwarding is written.** With every source of a circuit unavailable or switched off, the documented sentinel is sent so the controller falls back to its own regulation instead of trusting a stale room temperature. The library's range check had blocked that write since 0.28.3 ([#819](https://github.com/Xerolux/idm-heatpump-hass/issues/819)).
- **A refused sentinel is reported once per heating circuit.** A library or controller that refuses the sentinel produces a single warning and is asked again only after a source was valid. The log no longer fills with the same line on every interval ([#804](https://github.com/Xerolux/idm-heatpump-hass/issues/804)).
- **No coroutine leaks from the AI adviser's schedule loop.** The climate entities import `ClimateEntityFeature` from where current Home Assistant keeps it, and the repository's sensitive-data scan is faster ([#814](https://github.com/Xerolux/idm-heatpump-hass/pull/814)).

### ❤️ Thanks

- **Two and a half hours of log from @Holzkuder located the cause.** It showed the blocked write on every interval and confirmed the 0.34.x corrections on a storage-tank plant that runs the same firmware as the reference plant.

## [0.35.0] - 2026-12-19

Navigator 2.0 now reads additional temperature targets from the local web interface. Diagnostics distinguish Navigator Pro rooms from the controller protocol.

### ⚠️ Upgrade notes

- **No configuration change is needed.** This release pins `idm-heatpump-api` 2.23.0. Rolling back to 0.34.1 removes the new web readings and diagnostic flag. No register addresses or write permissions change.

### ✨ New

- **Compare target and actual flow temperatures.** The HTTP client matches targets by circuit letter, so a system with A and C keeps those readings separate even when B is missing. Web-only consumers can use the existing register names.
- **See three additional read-only targets.** Home Assistant shows the domestic hot water setpoint and circuit A normal and eco heating setpoints when supplied by the controller. Existing Modbus entities take precedence.
- **Check Pro zoning in diagnostics.** The web supplement reports `navigator_pro_zones_observed` when structured HTTP room entries confirm zoning. A missing observation leaves the installation type open.

### 🐛 Bugfixes

- **Pro zoning alone no longer triggers a protocol conflict.** The controller can expose its rooms over HTTP. The integration keeps the connected protocol separate from the presence of room controls.

### ❤️ Thanks

- **Three voluntary contributions helped verify these changes.** Synthetic tests cover sparse circuits and Navigator 10 installations with different access to the hot water station. A hidden station setting does not rule out tank charging.

## [0.34.1] - 2026-12-19

Plants without a hot water station no longer receive entities for one. The integration now asks the controller's own settings before it creates the three station entities, and the pinned device library reads those settings in one walk.

### ⚠️ Upgrade notes

- **No settings change, and rolling back to 0.34.0 is safe.** On a plant without a hot water station three entities disappear after the update; a rollback brings them back. This version pins `idm-heatpump-api` 2.22.0.

### ✨ New

- **The pinned device library is `idm-heatpump-api` 2.22.0.** It reads the Navigator 10 settings tree in one cached walk, so the integration can tell a hot water station from a storage-tank plant.

### 🐛 Bugfixes

- **No hot water station entities on a plant without a station.** The controller lists the station's flow, flow switch and pump rows whether or not one is installed, and an idle station reads like a missing one. The three entities now exist only where the controller's settings show a station; registered leftovers are removed ([#809](https://github.com/Xerolux/idm-heatpump-hass/issues/809)).

### 💼 Maintenance

- **Field confirmation is pending.** The reporting storage-tank installation has not yet confirmed that its settings show no station. If the three entities remain there, its diagnostics will show why.

### ❤️ Thanks

- **@Holzkuder reported the station entities on a plant without a station.** His storage-tank installation without a fresh-water station showed flow, flow switch and pump entities for hardware that is not built in (#809).

## [0.34.0] - 2026-12-18

The 0.34 line adds four buttons that read the AI adviser's saved reports from its device page, and it makes the Navigator 10 web supplement quieter and more robust. The web hot-water setpoint is now located by name in the controller's own settings tree, and an unset GLT readback is logged once instead of on every update.

### ⚠️ Upgrade notes

- **No settings change, and rolling back to 0.33.2 is safe.** This version pins `idm-heatpump-api` 2.21.0, tested read-only on a Navigator 10. 0.33.2 pins 2.20.0.
- **Existing reports are ready to read.** With the experimental AI adviser enabled, look for the four new buttons under Diagnostic. Previously saved reports are available immediately.

### ✨ New

- **Read AI reports from the adviser's device page.** Daily, weekly, health and efficiency each have a Read button. It puts the last successful report of that type and its original timestamp in Home Assistant's shared notifications panel. It does not generate a report or contact a model.
- **The pinned device library is `idm-heatpump-api` 2.21.0.** It lists the Navigator 10 settings tree and names the controller's own answers to an unknown setting: not found, not a parameter, or not accessible.

### 🐛 Bugfixes

- **DHCP discovery recognizes manually configured heat pumps again.** After the 0.33.1 update Home Assistant offered a second entry for an already configured heat pump. An existing entry with the same IP address, port and unit ID now suppresses the extra discovery card ([#801](https://github.com/Xerolux/idm-heatpump-hass/issues/801)).
- **The web hot-water setpoint is located by name on every Navigator 10.** The integration finds the `FW030` parameter in the controller's own settings tree when a plant does not serve the confirmed numeric ID. A controller without the parameter is asked once per connection instead of every 30 seconds, with one log line instead of a traceback ([#804](https://github.com/Xerolux/idm-heatpump-hass/issues/804)).
- **An unset GLT readback is logged once, not on every update.** A writable control writes its sentinel debug line when it is first seen unset and again each time a forwarded value is erased. The nine lines per update on plants that never forward those registers are gone; the erases stay countable ([#805](https://github.com/Xerolux/idm-heatpump-hass/issues/805)).

### ❤️ Thanks

- **@Holzkuder reported the duplicate discovery card and passed on a Navigator 10 log report.** The first became the discovery fix (#801). The second showed the web hot-water setpoint read failing on every poll and the repeated sentinel lines behind #804 and #805.

## [0.33.2] - 2026-12-18

### ⚠️ Upgrade notes

- **Keep your existing entry.** Update and restart Home Assistant. No migration is required. Rolling back to 0.33.1 can bring back the duplicate discovery card.

### 🐛 Bugfixes

- **DHCP discovery recognizes manually configured heat pumps again.** The duplicate check now reads Home Assistant’s read-only configuration data. An existing entry with the same IP address, port and unit ID suppresses the extra discovery card. Manual setup and reconfiguration still allow distinct units behind a shared gateway ([#801](https://github.com/Xerolux/idm-heatpump-hass/issues/801)).

## [0.33.1] - 2026-12-16

### ⚠️ Upgrade notes

- **No migration step, and 0.33.0 never shipped.** The `v0.33.0` tag was pushed but its release artifact was never published — the validation gate refused it, so no installation can have picked it up. Updating from 0.32.0 is the ordinary 0.33-line update, and rolling back to 0.32.0 stays safe.

### ✨ New

- **Ships the complete 0.33.0 feature line for the first time.** Carnot efficiency and heating-curve previews, an external electric power meter, the HeatpumpMonitor export service, DHCP auto-discovery, seven automation blueprints, five more UI languages, KNX runtime diagnostics with a resend button, expanded AI adviser highlights and learning, Assist PV and learning answers, firmware failure tracking, and the `idm-heatpump-api` 2.20.0 pin.

### 🐛 Bugfixes

- **Repairs the release gates the 0.33.0 merge left open.** Ruff formatting and a mypy typing violation in the HeatpumpMonitor service, the missing `resend_knx_values` and `export_heatpump_monitor` service texts and the KNX resend button translation source, tests pinning the new services and discovery paths, and hassfest compliance for the DHCP discovery flow (unique ID) and the brand logo size.

## [0.33.0] - 2026-12-15

### ⚠️ Upgrade notes

- **No reconfiguration required; rolling back to 0.32.0 is safe.** Existing entries keep their settings, stored learning baselines, and consent timestamps.

### ✨ New

- **Added Carnot efficiency sensor, heating-curve preview sensor, external electric power source, and `idm_heatpump.export_heatpump_monitor`.** Installations now expose live Carnot quality grade (`%`), per-circuit heating-curve previews (`-15 °C` to `+20 °C`) anchored at the live setpoint, optional external electrical power meters for `EnergyStatistics`, and a standardized OpenEnergyMonitor/HeatpumpMonitor JSON export service.
- **Expanded AI Plant Adviser highlights, statistical learning, and visual report layout.** Reports now support 8 fact-validated highlight topics (`coverage`, `energy`, `efficiency`, `health`, `learning`, `comparison`, `operation`, `optimization`), unwrap fenced JSON from local models, classify COP deviations by z-score, list ready learning bins, and render compact Markdown sections with coverage bars and status badges.
- **Added DHCP auto-discovery, 7 automation blueprints, and 5 additional UI languages.** Home Assistant can now auto-discover `idm*`/`navigator*` hosts, import 7 ready-to-use automation blueprints under `blueprints/automation/idm_heatpump/`, and render UI translations in Italian, French, Dutch, Polish, and Czech.
- **Added KNX runtime diagnostics, `idm_heatpump.resend_knx_values`, and a KNX resend button.** The KNX bridge now tracks telegram/write counters in HA diagnostics and supports immediate full-bus republishing via service or diagnostic button.
- **Extended local Assist agent and firmware diagnostics.** Assist now answers local `pv` and `learning` queries (DE/EN), and firmware observations track consecutive failures and privacy-safe error reasons locally.
- **Updated pinned device library to final `idm-heatpump-api` 2.20.0.**

### 🐛 Bugfixes

- **Improved reconfigure flow routing, firmware consent preservation, and model hint detection.** The reconfigure menu now dispatches all options consistently, preserves unchanged firmware consent timestamps, and passes freshly probed model hints to web supplement detection.

## [0.32.0] - 2026-12-15

### ⚠️ Upgrade notes

- **Navigator 2.0 web access is required for the new sensors.** Existing controls do not need to be reconfigured. Rolling back to 0.31.1 is safe; that release pins `idm-heatpump-api` 2.19.1.

### ✨ New

- **Navigator 2.0 shows three additional read-only temperatures.** The web connection can report the hot water boost target and the normal/eco cooling setpoints for heating circuit A. Existing Modbus cooling controls take precedence when present.
- **The pinned device library is `idm-heatpump-api` 2.20.0rc2.**

### 🐛 Bugfixes

- **Hardened runtime lifecycle, web client cleanup, and polling re-plans.** Debounced polling re-plans no longer orphan tasks on unload, web notification reads enforce a timeout, aiohttp sessions release safely on cancellation, and entry teardown handles failed background tasks cleanly.
- **Fixed firmware persistence, advisor math guards, and platform validation.** Restored firmware observations keep their source and observation count across restarts, advisor COP calculations guard against zero division, `select` enforces `exclude_from_write`, and config/repair flows attach validation errors cleanly.

## [0.31.1] - 2026-12-05

The device library now strips the binary remainder of the controller's 32-bit floats where the values originate.

### ⚠️ Upgrade notes

- **A pure dependency patch.** No entity, option, register access or response field changes; rolling back to 0.31.0 is safe, that release pins its own `idm-heatpump-api` 2.19.0.

### ✨ New

- **The pinned device library is `idm-heatpump-api` 2.19.1.** Its history reads return every value as the shortest decimal that is the same 32-bit float the controller sent: `95.96000000000001` kWh becomes `95.96` before this integration rounds it for the response.

## [0.31.0] - 2026-12-04

Two services read the controller's own logged history and statistic history over the local web interface of a Navigator 10 — without an SD card. The first live run on a Navigator 10 was made with 0.31.0-b1; this release adds the two corrections it turned up.

### ⚠️ Upgrade notes

- **The two new services need the web PIN and a Navigator 10.** They answer only with a response and create no entity; nothing changes for installations without the local web interface. Rolling back to 0.30.6 is safe: that release pins its own `idm-heatpump-api` 2.18.0.
- **Scripts written against 0.31.0-b1 must read local time.** `get_logged_history` now answers plant local time with the Home Assistant time zone instead of UTC, and rounds its values. 0.31.0-b1 was a one-day prerelease; a script that converted the old times itself should drop that conversion.

### ✨ New

- **`idm_heatpump.get_logged_history` reads the controller's logged history without an SD card.** It returns one graph template's channels as a response: a window of `40 min` to `8 d` or `max`, ending at the controller's now, capped at 1,000,000 seconds and about 100–120 points per channel — an excerpt of the 16-second log, not the log itself. Read-only.
- **`idm_heatpump.get_statistic_history` reads the controller's statistic history.** It returns 31 daily rows or the weekly rows back to the first recorded week of one block, oldest first. Both services reuse the session of the last successful web poll; measured on a live controller and on a live Home Assistant, each answer took as long as an ordinary poll frame.
- **The pinned device library is `idm-heatpump-api` 2.19.0.** It wraps the two read frames and adds a decoder for the Navigator 10 SD-card raw logs, which this integration does not use; the format and the three decoders are documented in the wiki.

### 🐛 Bugfixes

- **History times carry the right zone.** The controller clock shows plant local time; 0.31.0-b1 labelled its points as UTC, one hour off next to the other entities in winter. Points and window edges now keep the controller's wall time, stamped with the Home Assistant time zone.
- **History values are rounded.** The controller answers 32-bit floats whose binary remainder reached the response (`95.96000000000001` kWh). Graph values now have three decimals, statistic values two.
- **No deprecation warning on Home Assistant 2026.12.** The device info is built in one step instead of assigning `sw_version` and `serial_number` afterwards.

### 💼 Maintenance

- **One test no longer depends on timestamp rounding.** The adviser learning-interval test could fail in about 45 % of runs because a float timestamp, converted to a datetime and back, landed a microsecond in the sample's future.

## [0.30.6] - 2026-12-03

### ⚠️ Upgrade notes

- **AI-selected highlights replace free-form explanations.** The existing opt-in and provider settings are retained. The integration rebuilds saved free-form reports from their original facts and timestamps when loaded; old model text is not retained by that conversion. Existing numerical observations and learned baselines are not recalculated.

### 🐛 Bugfixes

- **The integration writes the report.** A model can rank supported topics but cannot supply measurements, diagnoses or prose. Invalid topic selections fall back to a measured-data report. This closes a gap where correct numbers in model text could be assigned to the wrong measurement.
- **Communication outages and learning gaps stay visible.** The health report flags a confirmed communication outage without reusing stale measurements for other checks. A failed poll, even between scheduled samples, or a restart breaks the next COP learning interval.
- **Each measurement has its own coverage.** Observed compressor starts, hot-water time share and room deviation remain available without energy counters when their inputs suffice. Counter gaps no longer round up to 100% in weekly reports.
- **Only unstarted forecast hours are recommended.** Hot-water windows based on PV or tariffs, and expensive tariff windows in the plan, use consecutive full forecast hours that have not already begun at evaluation.

## [0.30.5] - 2026-11-30

The release notice *Choose the heat pump model from the list* no longer returns after every update. It showed the same 0.30.0 notice on each of 0.30.1 to 0.30.4, even after the model was chosen or the notice dismissed.

### ⚠️ Upgrade notes

- **The notice is gone for good once it is handled.** After this update it disappears on its own for every entry that already chose a model or completed the notice dialog. An entry with no model yet sees it one last time. Rolling back to 0.30.4 is safe.

### 🐛 Bugfixes

- **The release notice repeated on every update.** Its id stays `whats_new_0_30_0` across patch releases, and Home Assistant deletes an issue — with its dismissal — once a *Fix* flow completes, so each version change re-created it. The entry now records that it saw the notice; a stored model counts as handled, and an update removes a leftover.

## [0.30.4] - 2026-11-30

The active mode of a heating circuit now says what the circuit is doing. While it heats, the sensor reports *Heating* instead of the selected mode *Time Program* — the value set the Navigator manuals define for the read-only status registers 1498–1504.

### ⚠️ Upgrade notes

- **The states of *Heating circuit X active mode* change.** The sensor now reads `heating` and `cooling` where it showed `timed_program` and `normal`; `off` and `not_configured` keep their meaning. Automations, dashboards or statistics comparing against the old slugs need adjusting; the entity ID does not change. Rolling back to 0.30.3 is safe.

### 🐛 Bugfixes

- **Active mode reports the running mode, not the selected one.** The status registers 1498–1504 carry their own value set (0 Off, 1 Heating, 2 Cooling), but the sensor translated them through the selected-mode table of 1393–1399, so a heating circuit showed *Time Program* and a cooling one *Normal* (#772). Climate and advisor read the raw values and never changed.

### ❤️ Thanks

- **@sheffman reported the mismatch with field evidence.** Nine days of recorder history comparing the sensor with the heat pump operating mode showed `timed_program` coinciding with heating, and the manual references pinned the intended value set (#772).

## [0.30.3] - 2026-11-28

The *Fix* dialogs in Settings → Repairs show their texts again. The series field of the release notice printed a `format.js` placeholder error instead of its help text, the notice about a rejected web PIN opened a dialog without any texts of its own, and one dialog ended in a raw abort reason.

### ⚠️ Upgrade notes

- **Rolling back to 0.30.2 is safe.** Only dialog texts change: no entity, option or stored data is touched, and nothing is written to the heat pump. The release notice keeps its dismissal state.
- **The rejected-PIN notice explains itself in its dialog.** Home Assistant allows a fixable notice either a text on its card or a *Fix* dialog, not both. The card now shows the title only; the text about the rejected PIN and the unaffected Modbus polling opens with the dialog.

### 🐛 Bugfixes

- **The series field of the release notice has its help text back.** Under *Heat pump series* the form showed `Translation [format.js Error: MISSING_VALUE]`, because the text asked for a series name that this first step cannot know. It now says that the next step asks for the exact model.
- **The rejected-PIN notice gets its *Fix* dialog.** *IDM Navigator web PIN rejected* always offered *Fix*, but the dialog had no texts of its own, so its field labels and error messages appeared as raw lookup paths. Its explanation now opens in that dialog, followed by the same steps as *IDM web PIN not configured*, in every shipped language.
- **The scan-interval notice ends with a sentence, not a code.** When its config entry had been removed while the notice was still listed, the dialog ended with the raw reason `entry_not_found`. It now says that the config entry was not found, in English and German.

### 💼 Maintenance

- **The wiki changelog and the stability page have a heading for every release again.** The 0.29.0, 0.30.0 and 0.30.1 entries had lost theirs when the next release replaced the heading instead of standing above it. Tests now fail on a lost heading and render every repair dialog against its texts.

## [0.30.2] - 2026-11-28

The *Firmware check status* sensor no longer starts over after a restart. The outcome of the last catalog check and its time are now stored with the entry, next to the answer that was already kept.

### ⚠️ Upgrade notes

- **The status starts over one last time.** Checks made before this version did not store their outcome, so the sensor reads `not_checked` until the next check after the update. Rolling back to 0.30.1 is safe; the stored outcome is simply ignored.

### 🐛 Bugfixes

- **Firmware check status survives a restart.** `completed` or `unavailable` and the time of the last check are restored at startup, so the sensor keeps its value and the *last attempt* attribute keeps the real time instead of resetting to `not_checked`. Withdrawing the consent deletes the stored outcome together with the stored answer.

## [0.30.1] - 2026-11-28

The release notice of 0.30.0 reached Repairs without its *Fix* button, so the model selection it announces could only be reached through Reconfigure.

### ⚠️ Upgrade notes

- **Rolling back to 0.30.0 is safe.** No entity, option or stored data changes; only the notice in Repairs gains its button.

### 🐛 Bugfixes

- **The notice about the model list has its *Fix* button.** The issue is now created as fixable, so Settings → Repairs offers the button that opens the series and model selection directly. An existing notice is updated in place on the next start and keeps its dismissal state.


## [0.30.0] - 2026-11-28

Choosing your heat pump is now a list instead of a text field. The setup review and a new **Reconfigure → Heat pump model** entry offer every IDM heat pump of the price list 2026 and of the earlier series from 2011 on, and the firmware comparison and the plant telemetry take the choice over.

### ⚠️ Upgrade notes

- **Nothing is sent anew.** The model list fills the field both reports already carry, and the notice revisions `idm-telemetry-v3` and `idm-firmware-v1` stay, so no renewed confirmation is needed. A model typed in 0.29.0 stays and is offered again as *Another model*. Rolling back to 0.29.0 is safe.
- **The consent forms no longer ask for the model.** They show the model on file and point to **Reconfigure → Heat pump model** for changes. Setting a model is optional and changes nothing until one of the two consents is enabled.

### ✨ New

- **Pick your heat pump from the catalogue.** 168 models in 14 series: AERO ALM, SLM and ILM, TERRA AL, CL, D, IL, ML, MAX SW, SW, SW Twin, SW Max and SWM, iPUMP and Booster. The setup review asks for the series, then the exact model; a reported model is preselected and an unlisted plant takes a typed name.
- **One notice, one tap.** After the update, Settings → Repairs shows a dismissible notice about the model list. Its *Fix* button opens the selection right there, and its link leads to the full model list in the wiki, so the model is entered where the user reads about it.
- **One spelling per plant.** A controller label that names a catalogue model is reported under the catalogue spelling, so `AERO ALM6-15` and `AERO ALM 6-15` land in one comparison group. An unlisted label is sent exactly as the controller spells it.

## [0.29.0] - 2026-11-27

Telemetry and the firmware comparison now report what really happened: services name the true outcome, consented data never outlives its consent, a changed firmware is compared within a minute, and you can tell the integration which heat-pump model you own.

### ⚠️ Upgrade notes

- **Nothing changes for existing consents.** No data field is added and the notice revisions `idm-telemetry-v3` and `idm-firmware-v1` stay, so no renewed confirmation is needed. Rolling back to 0.28.10 is safe.
- **Heat pump model is optional.** Both consent forms gain a **Heat pump model** field. It is sent only with the matching consent and only when the controller reports no model; leave it empty to keep today's behaviour. Use the nameplate spelling, for example `AERO ALM 6-15`.

### ✨ New

- **Firmware check status shows what the catalog check achieved.** The new diagnostic sensor reports `not_checked`, `completed` or `unavailable` with the last attempt, the last valid answer, the next check and the firmware last asked about. It appears only with firmware consent and is removed with it.
- **A changed firmware is compared within a minute.** After a controller update the comparison no longer waits up to six hours. It runs at the next per-minute check and at most every 15 minutes; the startup spread and the six-hour schedule stay as they are.
- **Tell the integration your heat-pump model.** Navigator 10 controllers report no model, which left the model empty in every telemetry report so far. The optional field fills it for plant reports and firmware queries, which puts the plant into the model-specific comparison group.

### 🐛 Bugfixes

- **`send_telemetry` reports the real outcome.** A report that the server rejected with HTTP 4xx used to be answered as `accepted`. The action now returns `rejected` or `unavailable`, and `not_sent` when nothing was sent.
- **`check_firmware` says whether it actually checked.** The response gains a `check` field: `completed`, `unavailable` or `in_progress`. Until now a failed request silently returned the previous result as if it were fresh.
- **Consented data does not outlive its consent.** When telemetry or firmware consent no longer holds at startup — a changed notice, a missing consent time or an unusable myIDM ID — the stored aggregate, the stored answer and its Repairs notice are deleted instead of staying on disk.
- **Failed firmware checks leave a trace.** A non-OK catalog answer or a network error writes one debug line with the HTTP status or the exception type only. An unconfirmed NAVIGATOR Pro answer keeps its status across a restart.
- **Adding a model keeps the report schedule.** Saving the telemetry form again with the switch and the notice unchanged no longer re-dates the consent, so the window collected since the last report and its slot survive. An unusable model text never blocks switching consent off; it is simply dropped.

### 💼 Maintenance

- **Documentation caught up with the code.** The firmware startup delay of 15 minutes, the Telemetry device group of the firmware entities and the menu label of the consent step are stated correctly in English and German, and AGENTS.md lists both cloud features.

## [0.28.10] - 2026-11-27

Defrost runs no longer show up as short compressor cycles. On Navigator 10 controllers a defrost briefly stops the compressor and runs it for about five minutes in reverse; the operating analysis counted that run as its own cycle and raised *Last compressor cycle too short* after nearly every defrost.

### ⚠️ Upgrade notes

- **Cycle durations start over once.** Durations recorded before this version include defrost runs and cannot be told apart from real cycles, so *Average cycle runtime*, *Last cycle runtime* and the short-cycle sensor show unavailable until the first cycle completes after the update. Start counters keep their recorded values. Rolling back to 0.28.9 is safe.

### 🐛 Bugfixes

- **A defrost run is no longer a compressor cycle.** A compressor run that begins while the operating mode is defrost belongs to the defrost event: it is neither a compressor start nor a cycle duration. The cycle before the defrost ends when the compressor stops, and the restart after it begins a new cycle. [#757](https://github.com/Xerolux/idm-heatpump-hass/issues/757)

### ❤️ Thanks

- **Thanks to @Holzkuder** for the report and the sensor history that pointed at the defrost. [#757](https://github.com/Xerolux/idm-heatpump-hass/issues/757)

## [0.28.9] - 2026-11-27

### ⚠️ Upgrade notes

- **Existing installations can update directly from 0.28.8.** The fixes apply to new web readings. Previously recorded spikes remain in Home Assistant history. If Home Assistant restarts between 23:55 and 00:05, the Navigator 10 lifetime heat totals can stay unavailable until the first poll after the guard window. Rollback to 0.28.8 requires no migration.

### 🐛 Bugfixes

- **A midnight rollover can no longer publish the reported extra day's heat.** Around midnight the Navigator 10 heating and hot-water totals hold their last value when the daily reading cannot account for an increase. Daily counters still reset normally. Each counter reads only its own statistics period. [#751](https://github.com/Xerolux/idm-heatpump-hass/issues/751)
- **Invalid web counter readings become unavailable.** A heating runtime of −1 h is discarded and the next valid reading restores the sensor. Operating hours, starts and energy counters accept zero and reject negative or non-finite readings. [#752](https://github.com/Xerolux/idm-heatpump-hass/issues/752)

## [0.28.8] - 2026-11-27

Navigator 10 plants gain six read-only web entities for hydraulic visualization: the differential-temperature control sensor (B84), its reference temperature, the control pump with its analogue signal, the HGL mixer control signal (M71) and the heating/cooling valve (M61).

### ⚠️ Upgrade notes

- **The pin moves to idm-heatpump-api 2.18.0.** The new entities read frames the web supplement already polls, so no extra controller traffic is added. Rollback to 0.28.7 is safe; it keeps its 2.17.0 pin.

### ✨ New

- **Differential-temperature control becomes visible.** The structured `system.diffTempControl` block arrives with the `system/overview` frame already polled: the B84 buffer sensor (verified 20.1 °C against the controller's own setting page), the reference side of the regulated delta, the pump state and the M88 analogue pump signal (`-1 %` reports as off). [#750](https://github.com/Xerolux/idm-heatpump-hass/issues/750)
- **HGL mixer and heating/cooling valve join the web values.** M71 (V) and M61 (the controller's own wording, like the existing M63 valve) ride the `setting/detail` requests every web poll already makes.

## [0.28.7] - 2026-11-24

Cancelling a hot water boost now also withdraws its outstanding one-time demand on supported Navigators. The controller still decides when an accepted charge ends.

### ⚠️ Upgrade notes

- **No configuration changes are needed.** Finish an active boost before upgrading or rolling back. A boost started on 0.28.6 has no record of who set the one-time demand, so 0.28.7 leaves that input alone.

### 🐛 Bugfixes

- **Cancel clears the request the boost made.** If the input was off at startup and is still on, the integration can withdraw it while the previous setpoint waits for write protection to expire. Once the input clears, a later request is preserved, including after a restart. [#719](https://github.com/Xerolux/idm-heatpump-hass/issues/719)
- **Boost startup waits for current readings and saved state.** A failed read or initial save prevents a start. Removing the start button allows an active boost to finish, and its timer lets Home Assistant finish startup normally.
- **PV boost respects its configured cooldown.** A declined start or a tank already at temperature keeps the cooldown in effect.

### 💼 Maintenance

- **The transport version check now respects the oldest supported Home Assistant.** Home Assistant 2026.11.0 through 2026.11.2 can keep their Modbus library at 4.12.7. Home Assistant 2026.11.3 can use 4.12.8. The integration still uses iDM API 2.17.0.

### ❤️ Thanks

- **Thanks to @x29a** for confirming that 0.28.6 restored the setpoint and reporting that charging resumed after switching from standby back to automatic.

## [0.28.6] - 2026-11-23

Press Cancel once to end a hot water boost. If the controller’s write interval is still active, Home Assistant can now restore your previous setpoint on a later update.

### ⚠️ Upgrade notes

- **Rollback to 0.28.5 is safe.** Both versions use the same settings and saved boost state.

### 🐛 Bugfixes

- **Cancelling a boost retries the pending write.** Previously, a completed check could block all later attempts and leave the boost setpoint in place until you pressed Cancel again. The integration now retries after the write interval expires. The Navigator controls when a charge it has already accepted ends. [#719](https://github.com/Xerolux/idm-heatpump-hass/issues/719)

### ❤️ Thanks

- **Thanks to @x29a** for testing the quick cancellation on a Navigator 10 and sharing the debug log.

## [0.28.5] - 2026-11-23

If you cancel a hot water boost soon after starting it, the debug log now shows when Home Assistant waits and when it writes the previous setpoint.

### ⚠️ Upgrade notes

- **Rollback to 0.28.4 is safe.** Both versions use the same settings and saved boost state.

### ✨ New

- **Trace a delayed setpoint restoration.** Enable debug logging for the integration before cancelling the boost. Look for the register whose write interval is still active, followed by the previous setpoint when Home Assistant successfully writes it. You can check the displayed temperature setting on the Navigator for independent confirmation.

### ❤️ Thanks

- **Thanks to @x29a** for testing both hot water controls on a Navigator 10 and sharing the log that identified the EEPROM write interval during cancellation. [#719](https://github.com/Xerolux/idm-heatpump-hass/issues/719)

## [0.28.4] - 2026-11-23

### ⚠️ Upgrade notes

- **The room temperature forwarding switches now appear.** A master switch and one switch per configured source are created as soon as forwarding is configured; on 0.28.3 they were announced but never registered. Existing forwarding keeps running unchanged, and rolling back removes the switches again.
- **The external power forwarding interval option is gone.** It never changed the write cadence, which stays at three seconds. A stored value is dropped the next time the options are saved; rolling back restores the field without changing any behavior.
- **This release pins stable API 2.17.0.** Rolling back to 0.28.3 restores API 2.16.2.
- **Removed forwarding sources are cleaned up.** Saving the integration options removes the switches for sources that are no longer configured. Check any automation that referenced a removed source switch.

### ✨ New

- **One season border is enough.** A start without an end forwards until 31 December, an end without a start from 1 January. Before, a half-configured window silently forwarded all year. The master switch attributes show the effective borders.

### 🐛 Bugfixes

- **The room temperature forwarding switches exist after a real setup.** The forwarder was built after the switch platform had already run, so the master switch and the per-source switches never appeared outside the test suite. A real-Home-Assistant test now walks setup, reload and unload with forwarding enabled.
- **An unwired hot water sensor no longer triggers a boost.** Readings in the uninitialized band (at or below -300 °C) count as "no sensor" for the manual boost and the PV surplus automation, as they already did for the health check and the water heater card. See [#668](https://github.com/Xerolux/idm-heatpump-hass/issues/668).
- **The controller clock receives local time for every input format.** `set_controller_clock` reads a value without a zone as Home Assistant local time and converts a value that carries an offset. Before, the value went out exactly as written.
- **The guided wizard labels the season and offset fields.** The room temperature forwarding fields added in 0.28.3 had no labels in the guided configuration and were shown as raw keys.
- **Room forwarding options reopen with their saved values.** Season dates and circuit offsets load correctly, and forwarding shuts down during integration reload and unload.
- **Early DHW boost cancellation waits for write protection.** Pending restoration resumes on subsequent polls. On controllers that need both settings restored, a completed setpoint write is recorded before the mode write. See [#719](https://github.com/Xerolux/idm-heatpump-hass/issues/719).
- **Runtime edge cases are handled more consistently.** This includes device registry cleanup, model detection, Web climate and snapshot handling, KNX event processing, hot water boost, calculated sensors, energy statistics, polling and Advisor calculations. See [#738](https://github.com/Xerolux/idm-heatpump-hass/pull/738).

### 💼 Maintenance

- **idm-heatpump-api is pinned to 2.17.0.** Model detection now fails after a single unanswered probe instead of returning a partial result; the integration keeps its generic-model fallback. Writes must match the detected model's data type and register type, which no register of the four model maps violates.
- **The tmodbus floor rises to 1.1.0.** That is the version Home Assistant 2026.11 pins itself, and this release was validated with it. `modbus-connection` stays at 4.12.7: Home Assistant pins that exact version up to 2026.11.2, so a higher floor could not be installed next to it.
- **Two library refusals are reported as what they are.** The new library refuses a second concurrent write to an EEPROM register and writes with another data type than the detected model defines. Both now read as write protection and unsupported register instead of "rejected the value".
- **The agent snapshot is version-checked.** `CLAUDE.md` had drifted four releases behind the manifest; the documentation version check now covers it.

## [0.28.3] - 2026-11-20

### ⚠️ Upgrade notes

- **The manual DHW boost keeps the system mode on Navigator 2.0/10/Pro.** It submits a one-time demand. The reference Navigator 10 accepted the command but did not start a charge in two five-minute tests. Verify the actual charge before relying on the boost. Rollback to 0.28.2 keeps working.
- **New runtime switches appear when room temperature forwarding is configured.** A master switch and one switch per configured source are added under the configuration category; existing forwarding keeps running unchanged, and rollback simply removes the switches again.
- **Circuits whose sources are all unavailable now receive the "no value" sentinel.** The controller falls back to its own regulation instead of trusting a stale room temperature. Rolling back restores the previous keep-last-value behavior.

### ✨ New

- **Room temperature forwarding accepts several sensors per heating circuit.** Their readings are averaged to 0.1 K, unavailable sensors are skipped, and every source has its own switch to drop it from the average. Stored configurations with a single entity keep working and normalize to a one-source list.
- **An optional per-circuit offset biases the forwarded room temperature (±5 K).** The offset is added after averaging, bounded to the register range, and configured per circuit in the options.
- **A season window and a master switch pause forwarding without reloading.** The window (month/day, year-end wrap supported) gates writes by date; the restart-safe master switch pauses or resumes immediately, with attributes showing the window and the effective state.

### 🐛 Bugfixes

- **The manual DHW boost preserves the selected operating mode on Navigator 2.0/10/Pro.** Where register 1713 is available, the integration writes it once and restores the original setpoint when the boost ends. Controllers without the register retain their previous mode-switch behavior. See [#719](https://github.com/Xerolux/idm-heatpump-hass/issues/719).

## [0.28.2] - 2026-11-18

### ⚠️ Upgrade notes

- **Existing entity IDs and recorder statistics are preserved.**

### 🐛 Bugfixes

- **Navigator 10 clock readings respect the plant time zone.** The clock sensor and diagnostics interpret the Navigator's wall time using Home Assistant's configured time zone, including seasonal offsets.
- **Web heating circuit discovery continues when circuit A is absent.** An explicit unavailable response advances discovery through the remaining circuit letters.
- **Warm-water pump output reports unavailable at −1%.** Valid zero and positive values remain visible. The German name of the controller online-time counter now identifies it as a duration.

## [0.28.1] - 2026-11-18

### ⚠️ Upgrade notes

- **Existing operating history is preserved.** Rollback to 0.28.0 uses the same storage format.

### 🐛 Bugfixes

- **Operating history saves during continuous polling.** Fast scans can no longer defer every checkpoint until polling pauses or Home Assistant shuts down.
- **Interrupted hot-water charges have an unknown outcome.** A polling gap can hide the temperature peak or a complete charge. Such a cycle no longer changes the failure streak. An ongoing charge resumes with a fresh duration measurement.
- **Daily hot-water runtime follows the local calendar.** An observed interval across midnight contributes its elapsed seconds to both days.

### 💼 Maintenance

- **Capture failure tests simulate refused connections.** The ZIP and CLI failure paths run consistently without waiting on a routed test address.

## [0.28.0] - 2026-11-17

The quality-scale record is complete: all 54 rules of Home Assistant's current integration quality scale are done or legitimately exempt, the self-assessment rises from Gold to Platinum, and a new drift test pins the record to the official rule set.

### ⚠️ Upgrade notes

- **Firmware sharing stays opt-in.** Existing consent settings still apply. The [firmware guide](wiki/Telemetry.md#independent-firmware-observations) explains which legacy versions can be compared. Rollback to 0.27.2 keeps working.

### 🐛 Bugfixes

- **Legacy firmware sightings use their own catalog families.** Navigator 1.0, 1.7 and 10 are separate. A complete legacy string such as `n1.7z72` identifies its family and comparison channel. A shared 1.x Modbus response alone leaves the exact revision open.

### 💼 Maintenance

- **The self-assessed quality scale rises from Gold to Platinum**: every rule of the current scale — 20 Bronze, 10 Silver, 21 Gold, 3 Platinum — is `done` or legitimately `exempt` in `quality_scale.yaml`, so the manifest now says `platinum`. Five exemptions stay: no conditions, triggers, reauthentication or discovery protocol apply to a local Modbus TCP integration.
- **A drift guard pins the quality-scale record**: `tests/test_quality_scale.py` checks that the file lists every official rule exactly once under its tier banner, with a valid status and a written reason, rejects any `todo`, and derives the manifest tier from the rules actually fulfilled — a renamed or new upstream rule fails the build instead of slipping past.
- **The record itself was trued up**: the header states the self-assessment basis, the `runtime-data` comment admits the recovery watchdog's `hass.data` bookkeeping, the `strict-typing` comment names the shipped minimum instead of the 2026.11 beta, and the core-submission notes point at `docs/CORE_STRATEGY.md`.
- **The sensitive-data guard scopes itself to committable files**: `scripts/check_sensitive_data.py` now skips files Git ignores — the Docker test bench's bind-mounted Home Assistant volume is ignored by design, and its runtime logs and device backups kept tripping the local guard without ever being committable. Tracked and untracked-but-committable files stay fully scanned, locally and in CI.

## [0.27.2] - 2026-11-16

A hot-water field report from a Navigator 10 ([#713](https://github.com/Xerolux/idm-heatpump-hass/issues/713)): the normal charge cycles between the two charge temperatures and never sees the setpoint — so the health monitor's setpoint comparison flagged every normal cool-down, and the charge entities carried made-up abbreviations instead of the Navigator's own wording.

### ⚠️ Upgrade notes

- **Two German entity names switch to the Navigator interface wording**: *WW Einchargetemperatur* becomes *Warmwasserladung Einschalttemperatur*, *WW Ausschalttemperatur* becomes *Warmwasserladung Ausschalttemperatur*. Entity IDs keep working; only the display names change. Rollback restores the old names.
- **The hot-water health check no longer flags a resting tank**: *DHW does not reach target* used to fire whenever the tank sat below `dhw_setpoint` minus 5 K — on charge-hysteresis plants that meant every pause between charges, flapping around the switch-off temperature. Existing false alarms clear by themselves; rollback restores the old comparison.

### 🐛 Bugfixes

- **The two charge-hysteresis entities carry the Navigator's own German names** ([#713](https://github.com/Xerolux/idm-heatpump-hass/issues/713)): the reporter matched register 1033 to the controller menu's *Warmwasserladung Einschalttemperatur* (46 °C) and register 1034 to *Warmwasserladung Ausschalttemperatur* (50 °C). Translations and the register reference follow in both languages; the English names stay.
- **The hot-water health check evaluates the charge cycle, not the resting tank** ([#713](https://github.com/Xerolux/idm-heatpump-hass/issues/713)): the reporting plant charges 46 °C to 50 °C while `dhw_setpoint` reads 55 °C, so the `setpoint − 5 K` rule tripped on every cool-down. It now flags only a charge stuck 90 minutes below its start temperature, or two consecutive charges missing the stop temperature.
- **The charge-cycle inputs stay polled**: `dhw_demand` and both charge temperatures join the always-required register set, so the check keeps working when their entities are disabled. All three sit in batches next to already-polled registers and add no physical Modbus request.

### 💼 Maintenance

- **The finding is recorded in the wiki**: the Findings register documents the observed 46/50/55 °C band from the reporter's diagnostics and what stays unconfirmed — whether `dhw_setpoint` drives any charge on these controllers. Both wiki languages describe the new check semantics with their grace period and tolerance.

## [0.27.1] - 2026-11-16

Connection failures are easier to investigate: the local request window now preserves safe network reason counts alongside the existing outcome classes. This closes an evidence gap identified while reviewing donated telemetry, without guessing why earlier failures happened.

### ⚠️ Upgrade notes

- **Enable Communication diagnostics to see the extra detail** in the existing *Modbus request duration (window)* attributes, or download diagnostics. No new entity, extra poll or telemetry field is introduced. Existing counters, options, acknowledgements and consent remain valid; rollback to 0.27.0 is safe.

### ✨ New

- **Failed Modbus requests retain a safe network reason** when the original exception chain supplies one: connection refused, timeout, name-resolution failure, permission denied, unreachable network or lost connection. Counts share the existing last-100-request window; the established outcome classes remain unchanged. Missing evidence stays unknown, and a refusal does not prove Modbus is disabled.

### 💼 Maintenance

- **Donation findings become practical troubleshooting guidance** in both wiki languages. Reason labels come only from exception types and operating-system codes, never raw messages, addresses or credentials. Bounded/cyclic error chains and unchanged exception propagation are covered by regressions. The reviewed HTTP/statistics payloads already parse with API 2.16.2; no speculative register mapping is added.

## [0.27.0] - 2026-11-16

The 0.27 line is about measurability: the transport boundary now times every
physical Modbus request itself, so field evidence no longer depends on
whole-poll aggregates. Two field findings are built in — IDM's register-84
requirement when a battery is used, and the frozen-register mechanism behind
PV message 20300.

### ⚠️ Upgrade notes

- **One new opt-in diagnostic sensor appears with *Communication diagnostics* enabled**: *Modbus request duration (window)* publishes the median duration of the last 100 physical requests; its attributes carry outcome classes and per-function-code statistics. The option stays off by default, nothing else changes, and rollback is safe — without the option no new entity exists.
- **The PV zero-power workaround alternates 10 W and 20 W every minute instead of a constant**, and production below the 5 W register resolution is also replaced. The Navigator latches message 20300 after ten minutes of an *unchanged* register whatever its level; any change clears it. Statistics see an average 15 W; the option stays off and rollback is safe.
- **The first firmware check after a restart now happens within 15 minutes** instead of up to 30. The restored value covers the window, so nothing goes blank while waiting.
- **Rollback is safe**: the battery-mapping help is documentation only; on 0.26.x the firmware sensor blanks until the next check and an open notice may reappear. A notice dismissed (not acknowledged) before this update can surface one last time — older versions erase the dismissal at every restart; dismissing it again sticks.

### ✨ New

- **Request-level Modbus timing and count metrics** ([#694](https://github.com/Xerolux/idm-heatpump-hass/issues/694)): every transport request — FC03/FC04 reads, FC16 writes, FC01/FC05 coils, including the resilient bisect re-reads — is timed passively at the transport boundary (private socket or shared Home Assistant claim) and kept in a bounded 100-request window per entry. The measurement sends no additional request.
- **The metrics surface where reporters need them**: with *Communication diagnostics* enabled, the new *Modbus request duration (window)* sensor publishes the median request duration with outcome classes and per-function-code duration statistics as attributes; the diagnostics export carries the same snapshot under `client_diagnostics → transport → request_metrics` — the measuring stick for shared links under several holders and maximum-plant response times.
- **The scan-interval repair becomes fixable with a concrete suggestion** ([#695](https://github.com/Xerolux/idm-heatpump-hass/issues/695)): the coordinator derives a suggested interval from a bounded history of poll durations — p95 divided by the warning ratio, rounded to the next 5 s step, within the 5–300 s bounds. The *Fix it* dialog pre-fills it, validates like the options flow and reloads once; nothing changes unconfirmed.
- **Advisor recommendation titles are localized** ([#696](https://github.com/Xerolux/idm-heatpump-hass/issues/696)): every producer names a stable title key with pre-formatted values, rendered German or English in the recommendation sensor attributes and local Assist — with German decimal commas. The English `title` stays the documented data field for events, storage and diagnostics; stored recommendations gain `title_localized` additively and legacy records render their stored title unchanged.

### 🐛 Bugfixes

- **The firmware sensor keeps its value across restarts**: the last validated catalog answer is stored locally in the config entry and restored at startup, so *Latest reported firmware* and *Newer firmware observed* no longer show nothing while the delayed startup check waits. A failed check keeps the previous value until the next one succeeds.
- **The "newer firmware observed" repairs notice no longer returns after every restart**: the persistent notice is now linked to its config entry and survives an unload. Home Assistant preserves a dismissal across restarts; removing the integration entry removes the notice with it, and withdrawing the firmware consent clears the notice and the stored answer.
- **Dusk production no longer slips through the PV zero-power workaround**: sources below 5 W were quantized to the register resolution and written as a real 0 W, and message 20300 latched exactly in that window. Every production that rounds to zero is now substituted; readings of 5 W and above pass through unchanged.
- **The workaround substitute no longer freezes**: a constant value — 10 W like the old substitute or any other level — re-latches the message after roughly ten minutes; the new heartbeat changes the register every minute and kept the message clear through the whole verified window.

### 💼 Maintenance

- **A time-dependent advisor diagnostics regression is pinned to a relative date**: the stage assertion drifted past its 30-day observation boundary on 2026-11-10 (same class as #622); the fixture now pins "ten days ago" instead of a fixed calendar date.
- **Battery mapping help names the register-84 requirement (#493)**: IDM support confirmed that when a battery is used, register 84 (battery charge/discharge) must be written together with the battery SoC — mapping SoC alone can make the controller's battery display flicker. Both battery fields' setup, options and reconfigure help state this where the sources are chosen, German and English.
- **The register reference and Findings register carry the evidence with its scope**: register 84 is marked as required with battery, and the Findings page records that IDM did *not* confirm that every other external-power register must be written in every cycle — only register 84 is established.
- **The hot water station flow finding is documented** ([#706](https://github.com/Xerolux/idm-heatpump-hass/pull/706)): recorder history from a Navigator 10 shows the web flow row follows the potable tapping side — shower draws clustered at 5.5–6.1 L/min, idle reads 0.0 — while heating-side flow stays the separate B2 entity. Both wiki languages carry the evidence, marked as inferred from behaviour.

### ❤️ Thanks

- **Field reports shaped this release**: @x29a's #493 report — a battery display flickering when only SoC was mapped — led to IDM confirming the register-84 requirement and to the help texts naming it.

## [0.26.13] - 2026-11-09

The firmware repairs notice stops being a riddle: the repairs card itself now names the installed version and the community-observed version side by side.

### ⚠️ Upgrade notes

- Rollback is safe: open firmware notices keep their acknowledgement, and the richer repairs card is presentation only — no new entities, options or stored data.

### 🐛 Bugfixes

- **The firmware repairs notice now names both versions on the card**: it shows the installed version and the newest matching community observation directly under Repairs, points to *Latest reported firmware* on the Telemetry device and repeats that only iDM or an installer performs an update. Previously only the title carried the version.

### 💼 Maintenance

- **Stop the pin updater from rewriting dated release history**: the unchanged-from 0.26.1/0.26.0/0.25.0 comparisons on the Stability page are restored to their published versions and registered as history statements, and the parity-test rejection fixture now follows the pin automatically.

## [0.26.12] - 2026-11-09

### ⚠️ Upgrade notes

- **Existing firmware and telemetry consents remain valid.** No setting is reset or enabled automatically. Firmware sharing now contributes stored technical sightings without a plant identifier; the updated notice explains daily aggregation and twelve-month expiry. Diagnostic-derived sightings retain their original 90-day boundary. Local control, entity IDs and history remain unchanged; rollback is safe.

### ✨ New

- **Every authorized firmware sighting can improve the comparison.** Independent [firmware sharing](https://xerolux.github.io/idm-heatpump-hass/docs/telemetry/#firmware-orientation), telemetry and explicit diagnostic metadata contribute with separate source counts. A single matching version already appears as the latest reported firmware; an equal installed version produces no update notice. This remains community orientation, never manufacturer availability or an installation function.

### 🐛 Bugfixes

- **Keep ambiguous Pro metadata out of heat-pump update notices.** NAVIGATOR Pro room control stays separate from Navigator 10 heat-pump control. Generic Pro labels show their latest reported version with an unconfirmed component scope and suppress newer-version repairs. Stable and test prefixes remain separate, and the capture tool shows explicit Navigator metadata before lengthy frontend discovery.

### 💼 Maintenance

- **Keep older diagnostic donations useful.** The capture server accepts older tool versions while recommending current captures; automatic signed client updates remain. English/German instructions, consent text, privacy notices and source-aware firmware documentation are synchronized. The API stays exactly pinned to 2.16.2; no register definitions, controller writes or heat-pump firmware are changed.

## [0.26.11] - 2026-11-09

### ⚠️ Upgrade notes

- **Successful web heating circuits remain available when another circuit is explicitly absent.** No new controls are created for absent circuits. Existing entity IDs, controller settings, consent and history are preserved. Unknown protocol errors and transport failures retain their previous handling; rollback is safe.

### 🐛 Bugfixes

- **Separate an unavailable circuit from a broken web response.** API 2.16.2 recognizes the confirmed Navigator 10 note-only reply. The optional reader skips that circuit while keeping other successful reads and exposes only its letter in diagnostics. A note naming another requested circuit remains an error. Modbus mappings and write behavior are unchanged.

### 💼 Maintenance

- **Carry the donation review into the findings register.** Document confirmed numeric parameter handling, absent-circuit replies and firmware channel separation. Keep Pro web authentication, additional raw register attribution, missing physical model metadata and the remaining #577 questions explicitly open; readability alone does not establish register semantics or a verified model.

## [0.26.10] - 2026-11-08

The optional cloud-consent entities get their own home: with the device hierarchy enabled, a dedicated **Telemetry** subdevice beneath the plant groups everything gated behind the telemetry and firmware consents, instead of scattering it through Diagnostics.

### ⚠️ Upgrade notes

- **The three cloud entities move to a new *Telemetry* subdevice**: *Telemetry report status*, *Latest reported firmware* and *Newer firmware observed (unconfirmed)* now form their own group under the plant when the optional device hierarchy is enabled. Entity IDs, history and consent are preserved; the installed software version stays in *Diagnostics*. Without the hierarchy nothing changes; rollback is safe.

### 💼 Maintenance

- **Seed the Telemetry device from the consent options**: the subdevice is created exactly when the telemetry or firmware consent is complete, so hierarchy cleanup keeps it in step with the entities that justify it. Placement, seeding and the installed/observed split are regression-tested.

## [0.26.9] - 2026-11-08

Optional telemetry becomes verifiable: a local diagnostic sensor shows whether consented plant reports actually arrive, permanent server rejections stop retrying forever, and a full week of failed deliveries raises a repair notice.

### ⚠️ Upgrade notes

- **A new local *Telemetry report status* sensor appears with active telemetry consent**: it reports `not_sent`/`accepted`/`rejected`/`unavailable` with attempt times and a failure streak, never transmits anything itself, and disappears when consent is withdrawn. Existing entity IDs, consent, schedules and frozen reports stay untouched; rollback is safe.
- **A manual report inside the one-minute cooldown now raises a validation error** stating the remaining seconds instead of silently answering `not_sent`. The daily slot, report-ID deduplication and every other `send_telemetry` behavior are unchanged.

### ✨ New

- **Show telemetry delivery health locally**: the *Telemetry report status* diagnostic sensor — on the Diagnostics subdevice when the device hierarchy is enabled — exposes the last outcome, last and next attempt times, the failed-attempt streak and a pending-report flag. After seven consecutive undelivered daily reports a repair notice appears that clears itself once a report is accepted.
- **Distinguish permanent rejections from transient faults**: HTTP 4xx responses except 429 now discard the frozen report, so the next daily slot composes a fresh one, while throttling, server faults and network errors keep the frozen report for its persisted retry slot as before.

### 🐛 Bugfixes

- **Keep the report ID stable across schema changes**: an upgrade that altered the payload schema used to discard a frozen report and generate a new ID, so a report the server had already stored could be counted twice. The ID is now persisted and reused for the recomposed report.
- **Tolerate partially written options**: composing the daily payload no longer assumes the consent timestamp key exists, so a hand-edited or partial options dictionary can no longer break the delayed persistence callback.

### 💼 Maintenance

- **Share one per-minute timer**: telemetry and firmware observations now fan out from a single scheduler, halving per-minute wake-ups when both consents are active, with per-observer exception isolation. Wiki pages, translations and the module map were updated alongside.

## [0.26.8] - 2026-11-08

### ⚠️ Upgrade notes

- **GLT readback entities recover without reloading**: supported external-power inputs now keep their read-only sensor when the first reading is unset. The sensor stays unavailable until a valid controller reading arrives. Existing entity IDs and manual Number controls are preserved. This does not confirm a fix for controller-side battery display flicker reported in #493; rollback is safe.

### 🐛 Bugfixes

- **Keep external-power readback sensors across unset startup values** (#493): disabling forwarding can leave a supported GLT input unset on the next setup. Previously the sensor was omitted for that entire entry lifetime, so later valid readings could not recover it. Sensors now remain registered while availability follows the live readback; absent and unsupported registers remain filtered.

### 💼 Maintenance

- **Refresh open work and diagnostic guidance**: completed roadmap items are separated from field validation, and German/English troubleshooting distinguishes unset inputs, excluded polling, unsupported registers and missing reads. Two private issue-referenced captures were replayed against API 2.16.1 without establishing a new #577 parser defect or controller attribution. Existing automatic 90-day upload retention remains unchanged.

## [0.26.7] - 2026-11-08

Temperature inputs whose sensor is not wired no longer trigger the implausible-value health check: the controller's uninitialized-memory readings (about -327 °C) now count as *sensor not present* everywhere they surface.

### ⚠️ Upgrade notes

- **The health flag clears and the room sensor reports unavailable**: the permanently-on *Implausible sensor value* check clears by itself, and a heating-circuit room-temperature entity without a wired sensor becomes unavailable instead of showing -327 °C. Dashboards listing that entity display unavailable; wiring a sensor restores it automatically. Nothing else changes — rollback is safe.

### 🐛 Bugfixes

- **Treat unwired room sensors as absent instead of implausible** (#668): a circuit without an iDM room sensor answers register 1364 with uninitialized memory (-327.22 °C) the health check flagged on every poll. Readings at or below -300 °C now mean *sensor not present* for the health check, sensor availability and the climate/water-heater cards. Out-of-range values still trip the check.

### 💼 Maintenance

- **Pin idm-heatpump-api 2.16.1**: the API publishes the uninitialized-temperature band as library knowledge (`is_uninitialized_temperature`), and the integration imports that single rule instead of keeping a local copy. Decoding and register data are unchanged; the tested pair for this release is integration 0.26.7 with API 2.16.1.

### ❤️ Thanks

- @dnamat88 traced the permanently-on health flag to the missing-sensor memory value on register 1364 and reported it with the exact sentinel evidence, matching the advisor's earlier #504 observation.

## [0.26.6] - 2026-11-07

An optional 10 W workaround keeps affected Navigator controllers from reporting a disconnected PV system at valid zero production. Normal forwarding remains unchanged unless you enable it.

### ⚠️ Upgrade notes

- **PV zero-power workaround is opt-in**: existing forwarding stays unchanged. Affected users can enable the 10 W workaround on the external power sensor mapping page during setup, configuration or reconfiguration. Disable it to restore ordinary zero forwarding. Controller PV displays and statistics may include artificial production while it is enabled.

### 🐛 Bugfixes

- **Offer a workaround for PV message 20300 at zero production**: optionally send valid zero PV production as 0.01 kW. Positive live readings resume normally; invalid sources remain skipped. PV surplus, source sensors and derived household balances retain measured values. A Navigator 10 live test cleared the warning without acknowledgement; the controller's exact firmware logic remains unconfirmed.

## [0.26.5] - 2026-11-07

### ⚠️ Upgrade notes

- **Firmware comparisons move into the logical Diagnostics device** when the optional device hierarchy is enabled, next to the installed software version. Their unique IDs and entity history are preserved. Without the hierarchy they remain diagnostic entities on the main device. Existing firmware consent, acknowledgement history and report schedules remain unchanged.

### 🐛 Bugfixes

- **Recognize both Navigator 10 firmware prefixes**: the controller-family signal now accepts `NAV10_` and `T_NAV10_` while rejecting lookalike prefixes such as `NAV100_`. An HTTP-compatible web endpoint alone is not a Navigator 2.0 identification. Explicit model overrides retain their existing precedence; no Modbus addresses or controller settings are changed.

- **Keep installed and observed firmware together**: the latest reported version and the unconfirmed newer-version indicator now resolve to the Diagnostics subdevice instead of being split between that device and the main plant. [Activation and explanation](https://xerolux.github.io/idm-heatpump-hass/docs/telemetry/#firmware-orientation) remain linked; community observations still do not establish plant-specific availability or authorize an installation.

## [0.26.4] - 2026-11-07

### ⚠️ Upgrade notes

- **One transitional telemetry window omits operating durations**: upgrading an older local checkpoint preserves communication and energy counters, consent, schedule and frozen retries. Operating durations resume after that window is acknowledged, because old checkpoints may combine mismatched time boundaries. Existing Home Assistant operating-history and energy stores are preserved. The update requires Home Assistant 2026.11.0 or newer.

### 🐛 Bugfixes

- **Keep telemetry counters aligned with observation time after reloads**: independent analysis stores can be newer than the telemetry checkpoint. Restoring their extra increments previously added operating time without its observation duration. Resume the saved counter/time pair at current source baselines instead. Regression coverage exercises mismatched checkpoints, subsequent increments, migration and unchanged frozen retries.

### ✨ New

- **Newer firmware spotted? Get a clear, unconfirmed orientation**: enable the independent [firmware query](https://xerolux.github.io/idm-heatpump-hass/docs/telemetry/#firmware-orientation) to see installed and community-observed versions under Diagnostics. A newer matching observation also raises a Repairs notice; acknowledge it once per device/version, including across restarts. Community sharing improves matching. Availability is not guaranteed: only iDM or an authorized installer can verify and perform updates.


- **Automatic private telemetry quality screening**: the IDM Tools backend flags short windows, operating durations exceeding observed time, missing sources/model metadata and inconsistent denominators. Overall and version/controller/firmware cohorts show field coverage and matched communication, energy and operating-time denominators. Short windows and invalid operating durations stay visible but do not produce misleading daily operating shares; original reports remain unchanged.

## [0.26.3] - 2026-11-07

### ⚠️ Upgrade notes

- **Telemetry remains off unless explicitly enabled**: one consent covers only the connected IDM plant. Enabling requires the myIDM ID of the IDM plant, which is transmitted unchanged. Refusing collects and sends nothing. Existing integration operation stays local and independent of telemetry availability.

### ✨ New

- **Explicit transmission tests**: the Send plant report now and Check firmware now actions use the existing independent consent settings. Refusal sends nothing. Manual reports retain persisted outbox deduplication and a one-minute cooldown, then reserve the next randomized daily slot; firmware checks never install software or send operating counters.

- **Spread cloud requests across installations**: first telemetry reports are randomized across 24–48 hours, subsequent attempts across 24–25 hours, and overdue reconnects across up to one hour. Slots survive reloads and are reserved before I/O. Firmware startup checks wait up to 30 minutes, with jitter on subsequent six-hour intervals. No immediate retries or bulk backlog upload is introduced.

- **Readable consent before activation**: short mobile-friendly summaries explain benefits, shared data, storage and withdrawal in plain language. Both dialogs identify the project as Xerolux and link directly to the full privacy notice with the operator's legal name and contact. Explicit opt-in stays off by default; existing consent, data scope and reporting schedules remain unchanged.

- **Independent firmware consent**: firmware comparison now has its own optional switch, off by default, and works without telemetry or a myIDM ID. Queries contain only controller/model/software metadata. Telemetry consent never enables them automatically. Turning firmware queries off cancels requests and removes the sensor. Sharing operating reports is no longer a prerequisite for viewing matching community firmware observations.

- **Optional plant telemetry**: daily reports describe controller compatibility, connection failures, observed alarm transitions and available operating aggregates. Personal reports use private encrypted storage with twelve-month expiry. The IDM Tools website accepts erasure requests for verification by the operator. No unrelated Home Assistant data, remote commands or automatic diagnostic captures are included.

### 🐛 Bugfixes

- **Remove retired technician entities once**: the first setup of each integration entry removes only its obsolete technician-code registry IDs. Other sensors, renamed entities and other integrations stay untouched. A persisted marker prevents repeated migration; if removal is interrupted, the next setup retries. Installer access remains the responsibility of the heating installer.

## [0.26.2] - 2026-11-06

The integration speaks five more languages: setup, options, services, repairs and error texts now arrive in Spanish, Italian, Romanian, Czech and Polish whenever Home Assistant runs in one of them.

### ⚠️ Upgrade notes

- **New UI languages appear automatically**: with Home Assistant set to Español, Italiano, Română, Čeština or Polski, the integration's flows, services, repairs and errors display in that language; entity names keep falling back to English and Deutsch/English remain unchanged. No setting changes — rollback is safe.

### ✨ New

- **Setup, options, services, repairs and errors in five more languages**: 419 texts each — every flow step, menu, error, repair flow, service field and selector option — translated for Spanish, Italian, Romanian, Czech and Polish installations, with a parity test guarding keys and placeholders so no translation can break a screen.
- **Installer checklist with printable translations**: the new wiki page hands the heating installer a printable page covering Modbus TCP, fixed IP, GLT/PV signal source, web PIN and plant data, with PDF-ready versions in all five new languages.
- **German-speaking visitors land on the German documentation**: the English documentation home forwards German browsers once per session; the header language switch stays available, and short README summaries now exist for all five new languages.

## [0.26.1] - 2026-11-06

The technician access-code sensors are gone: the integration no longer calculates or displays the time-based *Fachmann Ebene* codes, and the option that created them is removed from the options flow.

### ⚠️ Upgrade notes

- **Technician-code sensors and their option are removed**: `sensor.…_fachmann_ebene_1` and `…_fachmann_ebene_2` disappear together with the *Technician Level* option. Access to the installer level is a matter for your heating installer, and no configuration migration is needed — remaining settings, entities and dashboards are untouched, and rollback to 0.26.0 restores the previous behaviour.

### 💼 Maintenance

- **Technician-code sensors removed for safety reasons**: computing the controller's installer-level codes and offering them as sensors cut short an access level iDM reserves for trained installers. The calculation module, its sensors, the option, tests and documentation are removed; the controller-clock sensor keeps making clock drift visible.

## [0.26.0] - 2026-11-06

The setup assistant can now find the heat pump by itself: setup starts with a choice between manual entry and a network scan, so the Modbus address no longer has to be looked up in the router first.

### ⚠️ Upgrade notes

- **Rollback is safe**: the scan only adds a path through the setup assistant. Stored entries, entities and settings are untouched, existing installations notice nothing of the change, and the previous release reads the same configuration without migration in either direction.

### ✨ New

- **Setup starts with manual entry or a network scan**: the first setup step is now a menu; *Scan the network for the heat pump* probes every host of a chosen IPv4 subnet once on Modbus TCP port 502 — no Modbus data is sent — and lists the responding hosts. The subnet field comes pre-filled from Home Assistant's network adapter.
- **Found devices show address and name**: every scan result carries the IP address plus the reverse-DNS hostname when one resolves, so a heat pump named by the router is recognizable at a glance. Picking an entry takes the address into the connection form, where the connection test, web access and Modbus-proxy settings are completed as before.

### 🐛 Bugfixes

- **High-pressure fault (Web) no longer reads permanently on**: the Navigator reports the B10 high-pressure switch like its other safety inputs — contact closed means everything is fine — but the entity mapped it the other way round, so a healthy plant showed a latched fault (#649). B10 now inverts like B5/B15; an open contact reads as the fault it is.

## [0.25.0] - 2026-11-05

This release completes the step onto the Home Assistant 2026.11 platform — the 2026.11.0 minimum is now declared in the manifest and enforced at install time — and makes the advisor explain itself: reports, Predictive Advisor sensors and local Assist share one evidence base for what changed, what is missing and what an observed heating-curve adjustment actually did.

### ⚠️ Upgrade notes

- **Home Assistant 2026.11 or newer is required**: the manifest and HACS declare the 2026.11.0 minimum, and setup refuses older builds with a clear message instead of crashing mid-platform (#632). Installations on Home Assistant 2026.8–2026.10 stay on integration 0.24.0-b2. No configuration migration: settings, entities and dashboards survive the update untouched.
- **Three one-time entity retargets**: the heating-circuit changeover valve becomes an enum sensor and the heat-source circuit fault becomes a binary sensor, both with new entity IDs, and legacy differential-circuit IDs from 0.20.1-b1…b4 shorten to the `heizkreis_x_` form (#429). Automations or dashboards targeting the old entities need one retarget; all other installations are untouched.
- **Sub-devices convert once on the first setup**: heating circuits, rooms and modules that were linked with `via_device` become child devices in place, keeping their device IDs, so device-targeted automations, areas and dashboards continue to work without changes. Zone modules stay ordinary linked devices as before.
- **New read-only advisor evidence starts collecting after update**: the changes and optimization-review sensors appear with the Predictive Advisor. Shared history retains up to 28 days within a separate 4 MiB cap; existing AI report history is preserved. Optimization review needs three days before and after a readback change, plus six settling hours. No settings are changed automatically.
- **Rollback is safe**: settings, entities and dashboards survive in both directions. The previous line, 0.24.0-b2, requires Home Assistant 2026.8–2026.10 and rebuilds the previous device links automatically; on Home Assistant 2026.11 the betas remain the nearest stop.

### ✨ New

- **One evidence base for reports, Predictive Advisor and Assist**: shared numerical history publishes observed changes in energy, COP, compressor starts, hot-water time share and room-temperature deviation. Comparable periods retain weather and coverage context. Missing evidence and an unchanged period are distinguished explicitly.
- **Observed optimization review**: heating-curve readback changes are recorded across restarts. Before/after heating intervals are matched in two-degree outdoor bins, with coverage, operating mode, room targets, comfort and cycling guards. Results distinguish improvement, deterioration, mixed outcomes and insufficient evidence; an observed association never establishes causality or savings.
- **Explainable recommendations**: recommendations include localized observations, supporting reasons, current/suggested values, confidence meaning, missing evidence and a first check. German and English Assist answers use the same structured explanations as the recommendation sensor.
- **Additional local Assist questions**: ask what changed, whether consumption increased, how cycling developed, which evidence is missing or whether a change helped. Answers use shared evidence and explain unavailable history instead of guessing.
- **Advisor dashboard view**: generated plant dashboards include the available advisor status, confidence, recommendations, changes and optimization review. Explanation cards use actual registry IDs and remain absent when the corresponding entities do not exist.
- **Sentinel readbacks on writable controls are countable in the debug log**: when the controller erases a GLT RAM input between two forwarding writes, the affected Number reports unknown for that sample, and the log names the register once per affected cycle (#493). Counting these lines against the `Forwarded external power …` cadence distinguishes late writes from controller-side erases.

### 🐛 Bugfixes

- **Unsupported Home Assistant builds fail loudly at setup instead of half-loading**: a 2026.10 installation could install the integration and die mid-platform with `AttributeError`s in climate and water-heater (#632). The manifest, HACS minimum and a setup gate now cover every path, including manual ZIP installs, and the error names the running version.
- **Valve sensor no longer vanishes with a validation warning**: plants without the heating/cooling function answer `65535` although the official table documents only 0 and 1, so the new enum rejected it as `not_in_enum` and omitted it from every poll ([API #159](https://github.com/Xerolux/idm-heatpump-api/pull/159)). The register now declares the sentinel; genuine out-of-table states stay rejected.
- **Web-only plants keep their heating-circuit controls**: the select platform registers the web heating-circuit selects again for `modbus_web` and `web_only` entries, climate cards expose correct min/max target-temperature ranges, and a partially failing setup tears down what it already added instead of leaving half a platform behind.
- **Service calls resolve devices and speak translated errors**: `device_id` targets resolve through the device registry, `set_controller_clock`, `start_dhw_boost` and `cancel_dhw_boost` offer a real config-entry selector instead of a text field, and `write_register` accepts addresses up to 65535 and parses boolean strings such as "ein" or "off".
- **Navigator 1.7 accepts system-mode service calls again**: `set_system_mode` falls back to the Navigator 1.7 system-mode register when the 2.0 register is absent, so mode changes no longer fail on 1.x plants.
- **Comfort scheduler and DHW boost respect stale data and register steps**: scheduling skips rounds with failed coordinator updates or unused registers, targets are rounded to the register's step so writes don't bounce off validation, and the DHW boost checks sentinel values and its lifecycle guards before writing.
- **Advisor learning and baselines use consistent, guarded inputs**: mapped Fahrenheit/Kelvin room sensors convert to Celsius, failed updates break training intervals, day boundaries align to local midnight, and non-finite or implausible samples never reach the COP map or building model. Ambiguous modes stay out of dedicated domains; missing COP values remain unknown.
- **Sensors without a device class keep their state class**: an overlay entry that deliberately sets `device_class: None` no longer loses its measurement annotation — the library's own register annotation or the unit map (L/min, %) restores it, while enum-option sensors stay state-class-free as Home Assistant requires. Fixes the statistics regression reported on a Navigator 10 plant.
- **Per-mode energy and COP statistics reject ambiguous status values**: only pure heating or pure hot-water operation contributes to its dedicated counters. Combined cooling flags, unknown bits and negative status values remain in the overall energy totals without contaminating the heating or hot-water COP.
- **AI reports explain their evidence**: daily, weekly, health and efficiency reports have distinct introductions, observed and missing hours, explicit unknown checks and guarded period comparisons. Equal-duration windows need at least 90% coverage each and similar coverage before percentage changes are shown. Prompts distinguish observed changes from savings, and negative reported changes pass the numeric guard correctly.
- **Advisor learning uses consistent inputs**: mapped Fahrenheit/Kelvin room sensors are converted to Celsius; unavailable or mismatched sources do not fall back to registers. Failed updates break training intervals, ambiguous modes do not feed dedicated COP domains, and legacy learning records without dispersion moments no longer imply perfect statistical certainty. Missing COP values remain unknown.
- **Forecasts and running explanations avoid unsupported conclusions**: short or gapped weather forecasts cannot become 24-hour demand estimates, warm hours cannot cancel cold-hour demand, and PV energy is split across hour boundaries without duplicate counting. PV generation is not called confirmed surplus. Controller demand and operating modes take priority over temperature guesses; DHW explanations handle targets already reached.
- **Local Assist answers stay grounded and match keywords on word boundaries**: intent routing no longer triggers inside unrelated words, negative outdoor temperatures stay readable, instantaneous COP is labelled with its thermal-power source, missing alarm data cannot establish a fault-free plant, and failed updates or plant-side errors produce an explanation instead of disappearing. German answers use decimal commas.
- **Reports keep their history and respect Recorder limits**: shared advisor evidence imports existing local AI measurements on load instead of replacing a mature history, existing shared records take precedence, and repeated reloads do not duplicate observations or invent missing evidence. Full recommendation details stay visible while their large payloads are excluded from Recorder.

### 💼 Maintenance

- **Home Assistant 2026.11 entity models**: climate and water-heater cards implement the renamed `native_` temperature properties (`native_current_temperature`, `native_target_temperature`, `native_target_temperature_high`), removing the deprecation warnings the 2026.11 release logs for the old property names. `min_temp`, `max_temp` and the step are unchanged.
- **Config-entry lifecycle matches core**: `async_setup_entry`, `async_unload_entry` and `async_migrate_entry` return `None`, and unloading goes through `async_unload_platforms_or_raise`, so a platform that refuses to unload fails the entry loudly instead of reporting a bare `False`. Component-level `async_setup` still returns a boolean as before.
- **Sub-devices register as `ChildDeviceInfo`**: the hierarchy builds typed child-device info instead of a `parent_device_id` key inside a plain mapping, which the 2026.11 dataclass conversion no longer accepts; the `via_device_id` value moves into the `DeviceInfo` constructor, and the `child_devices_supported()` feature probe is gone with the 2026.8 fallback.
- **Repair issues belong to their config entry**: every issue the integration raises — web PIN, connectivity, scan interval, write rejections, KNX availability, the solar suggestion — is created with `config_entry_id`, so Home Assistant deletes them when the entry is removed and hides them while it is disabled.
- **The API pin moves to `idm-heatpump-api[web]==2.16.0`** ([API #157](https://github.com/Xerolux/idm-heatpump-api/pull/157), [API #159](https://github.com/Xerolux/idm-heatpump-api/pull/159)): documented Heating/Cooling valve semantics, the inverted heat-source fault polarity, the 65535 sentinel at register 1110, rejected non-finite parameters, released sessions on cancelled setup, reused Navigator 2.0 statistics authentication, and no replay of uncertain Navigator 10 web saves.
- **Entity translations follow the platform move**: the fault entity's name block moves from sensor to binary sensor, and the changeover valve carries English/German state translations (Heating/Cooling, Heizen/Kühlen), so both render localized in Home Assistant from day one of the new pin.
- **Entity icons and translations line up with the audit**: stale icon keys point at their current entities again, EntityCategory imports follow the enums moved by Home Assistant 2026.11, and the CI dependency-pin tracker, test coverage and documentation were brought back in sync as part of the October code audit.
- **Tooling tracks the validated runtime**: `modbus-connection>=4.12.7` matches Home Assistant 2026.11's own Modbus dependency, the hassfest validation action is current, the API-main CI leg skips only the committed catalog-freshness assertion, and the transport-floor updater treats dated pin examples as history.

### ❤️ Thanks

- **Field reports shaped this release**: @x29a's #632 report produced the loud setup gate for unsupported Home Assistant builds and #493 the countable GLT sentinel readbacks; @ernstjerome's #429 drove the one-time differential-circuit rename.

## [0.24.0-b2] - 2026-10-28

> **Help improve IDM Heatpump: share a diagnostic capture.** More captures from
> different Navigator models, firmware versions and normal operating states help
> us validate values, find missing mappings and improve device support. Working
> installations are welcome too! Use **[IDM Tools](https://idmtools.xerolux.de/)**
> to record read-only data, review it locally and upload it privately without
> preparing an email attachment.
>
> Recognized PINs, serial numbers, myIDM and network identifiers are removed
> before sharing. Participation is voluntary; submitted data is used only to
> improve this integration, and uploads are automatically deleted from the private
> inbox after 90 days. Technical operating data may still allow inferences about an
> installation, so complete anonymity is not guaranteed.
> [Privacy and withdrawal information](https://datenschutz.xerolux.de/idm-web-capture.html).

### ⚠️ Upgrade notes

- **Home Assistant 2026.10+ shares one Modbus socket across integrations**: each entry now claims the central connection through `modbus.async_get_unit`, so several IDM entries on one controller — and other Modbus integrations on the same device — share a socket instead of opening competing TCP connections. The entry keeps its own private socket on older releases and whenever the shared claim fails.
- **The API pin moves to `idm-heatpump-api[web]==2.15.1`** for the shared-connection transport contract (`connects_lazily`) and the Navigator 2.0 structured-JSON temperature schema; device behaviour is unchanged, and rollback simply keeps the private socket path of the release you return to.
- **Transport diagnostics name the active source**: `owns_socket` becomes `false` with source `homeassistant.modbus` on the shared path — the capability flags already published in diagnostics change accordingly, so dashboards reading them should expect both shapes.
- **Rollback is safe**: no configuration migration, no stored-setting change and no new unique IDs; a reload after downgrading rebuilds the private socket exactly as before.

### ✨ New

- **Live plant detection during onboarding**: the connection test runs the library's read-only `detect_model` probe while connected, the review step shows the real plant ("Navigator 10, heating circuits A, C, D, 2 zone modules, cascade present") and every setup profile opens with the detected circuits, zone count and cascade instead of safe defaults. A failed detection keeps the defaults.

- **Deterministic local Assist agent** (`assist_agent.py`): a conversation entity answers questions about your own plant in Assist, in German and English — why the heat pump is running (operation-reason composer), advisor recommendations, temperatures, hot water, consumption/COP and status. Keyword routing onto the local snapshot only; no utterance leaves the instance, no language model.

- **Plant dashboard on demand** (`generate_dashboard` service): composes a ready-to-use Lovelace dashboard for your own plant from the live entity registry — overview, per-circuit thermostat cards, hot water with boost buttons, energy totals, diagnostics — returned as structured data and as YAML with the registration snippet. Existing dashboards are never touched.

- **Shared Modbus connection provider** (`modbus_shared_transport.py`): on Home Assistant 2026.10+ the entry's client claims the central shared connection — reference-counted per entry and unit, all holders' requests serialized behind one link lock, closing when the last holder unloads. Timeout and pacing options are negotiated per unit, so the endpoint settings keep their meaning.

- **Graceful, diagnosable fallback**: releases without the contract, an unloadable `modbus` component and conflicting link settings each log one warning and fall back to the private per-entry socket — setup never fails because sharing is unavailable, and the diagnostics flags state which path serves the entry.

### 🐛 Bugfixes

- **GLT controls remain usable without automatic forwarding** (#493): external-power and zone-room input Numbers retain readback polling when their companion Sensors are disabled or absent. Documented unset values, such as battery SoC −1, leave the Number writable with an unknown state; invalid measurements remain unavailable. This does not establish a fix for controller-side SoC flicker.

- **Navigator 2.0 structured JSON temperatures** (API 2.15.1): the web supplement reads the controller's structured JSON temperature schema alongside the legacy HTML tables, preserving existing sensor names while ignoring ambiguous circuit IDs or missing readings, so Nav 2.0 web values keep flowing when the controller ships the newer page format.

### 💼 Maintenance

- **Deterministic anomaly retraction regression** (#622): fixed observation times now cover both same-day healing and healing across UTC midnight, using enough normal samples for the self-calibrating daily baseline.

- **API 2.15.0 transport contract**: `connects_lazily` declares a transport that acquires a claim in `connect()` and lets the first request open the wire; the client's connected-gate honours it, and the protocol documents that a shared-hold `close()` must not tear down a link other consumers still use. Backed by new API client tests for the lazy, eager and reconnect paths.

## [0.23.2] - 2026-10-27

This release makes the predictive advisor trustworthy on real plants: its anomaly detection calibrates against each plant's own repeatability, the weather and the season, stops firing on heating-versus-hot-water artefacts, scales its confidence with the deviation, and lets you silence a finding you have already understood. A new read-only capture tool, dual-label Navigator 10 sensors and the Holiday-mode fix round it out.

> **Help improve IDM Heatpump: share a diagnostic capture.** More captures from
> different Navigator models, firmware versions and normal operating states help
> us validate values, find missing mappings and improve device support. Working
> installations are welcome too! Use **[IDM Tools](https://idmtools.xerolux.de/)**
> to record read-only data, review it locally and upload it privately without
> preparing an email attachment.
>
> Recognized PINs, serial numbers, myIDM and network identifiers are removed
> before sharing. Participation is voluntary; submitted data is used only to
> improve this integration, and uploads are deleted from the private inbox after
> 30 days. Technical operating data may still allow inferences about an
> installation, so complete anonymity is not guaranteed.
> [Privacy and withdrawal information](https://datenschutz.xerolux.de/idm-web-capture.html).

### ⚠️ Upgrade notes

- **Rollback is safe**: no configuration migration and no stored-setting change; a snooze or learned baseline set here simply disappears when rolling back. The API pin moves from a prerelease to stable `2.14.5` with identical device behaviour.
- **Renamed dual-label web entities**: on plants with a separation heat exchanger the two sensors arrive as *Intermediate circuit flow/return temperature (Web)* (`Vorlauftemperatur/Rücklauftemperatur Zwischenkreis (Web)`); a pair created by an earlier beta in web-only mode may linger unavailable and can be deleted.
- **Anomaly thresholds re-baseline once**: the fixed percentage and kelvin thresholds become a self-calibrating deviation score, so a finding may appear or disappear once after the update as each plant re-baselines against its own variation.
- **Two new snooze services** worth wiring into a notification automation: `idm_heatpump.snooze_anomaly` and `idm_heatpump.unsnooze_anomaly` suppress a recurring, understood anomaly reason for 1–365 days.
- **Seasonal guard needs a year of history**: the false-positive guard against seasonal drift only activates once ~12 months of same-month history exist, so it stays silent on freshly installed plants.

### ✨ New

- **Raw evidence capture for issue reports** (`scripts/idm_web_capture.py`, Windows executable with a guided German wizard): logs into the Navigator web interface with the user-level PIN and packs every read-only page and WebSocket frame plus a hole-bisected Modbus raw-word sweep into a ZIP. The PIN never enters the archive; no write commands exist.

- **Dual-label sensors on Navigator 10 (#598)**: `B33/B113` and `B34/B114` on plants with an intermediate loop now appear as *Vorlauftemperatur/Rücklauftemperatur Zwischenkreis (Web)* and survive an active Modbus connection, which had suppressed them as duplicates of the plain flow/return keys.

- **Anomaly snooze** (#612): two services suppress a stable anomaly reason for 1–365 days and cancel early, so a recurring, understood finding stops re-firing and drops out of the health score until the window elapses.

- **Season-aware baselines** (#611): a same-calendar-month prior-year reference guards the rolling window, so a heating/cooling hand-over no longer reads as drift once a year of history has accumulated.

- **Scaled anomaly confidence**: findings now rate their certainty by how far past the threshold the deviation sits instead of a flat warning bonus, so a borderline anomaly reads as less certain than a far outlier.

### 🐛 Bugfixes

- **Holiday mode remains available** (#596): the allowed system-mode table now includes value 3, matching the controller, web interface and existing selector. Validated Modbus polls keep the value instead of omitting it; unknown values remain rejected, EEPROM protection is unchanged and Navigator 1.7 keeps its separate meanings.

- **Demand-reason split for flow and spread** (#607): heating and hot-water charging run at very different flow and spread levels, so the advisor now compares each day against the same operating mode instead of firing on a DHW-heavy day.

- **Self-calibrating and weather-aware anomalies** (#609): robust deviation scoring replaces the fixed thresholds, mean-mode baselines wait for enough same-day samples, and compressor-start/hot-water findings only compare against days of similar outdoor temperature.

- **Clearer PV-forecast option** (#606): the optional advisor PV forecast field says so explicitly in its label and description, ending the setup dead-end for users without a forecast sensor.

- **Intermediate-circuit pump signal becomes available** (API #151): the Navigator 10 sends the pump control signal as `M125`, which the API now maps (keeping `M124` as an alias), so *Wärmesenke Zwischenkreispumpe Signal (Web)* shows its percent value instead of staying unavailable.

### 💼 Maintenance

- **Pin `idm-heatpump-api[web]==2.14.5`** (stable): promotes the tested prerelease line — Holiday system mode, heating-circuit detection probes batched from 14 to 4 round trips with per-slot fallback, honest `dry_run` write-plan labeling, shared timeout/error helpers, the M125 mapping — with no register-map changes; the full suite passed against this tree before publication.

- **One rule set for both learners** (#610): the advisor and the AI learner now share a single operating-mode taxonomy and one COP plausibility guard, so a spurious counter spike cannot bias one map while the other rejects it.

- **Forwarding stop/restart behavior is verified and documented** (#493): tests confirm that stopping sends no reset values and restarting uses current sources; the English/German guide now describes the three-second refresh and explicitly leaves controller retention and the reported SoC-display recurrence unresolved.

- **The capture executable carries a version resource and an icon**: the PyInstaller build embeds product metadata and trims unused standard-library modules, which lowers machine-learning false positives on the unsigned binary. The Python script itself is unchanged.

- **Tooling housekeeping**: dependency updates preserve dated release evidence in the audit documents, quality-scale pins align, Python 3.14 event-loop test noise is suppressed (#599), and the deliberate naive datetimes behind the technician codes ignore the newly activated ruff DTZ rules.

### ❤️ Thanks

- @drconrad815 reported the dual-label sensor identifiers, traced the vanished sensors to the duplicate filter, tested the recovery on his AERO ALM 6–15 with Navigator 10, supplied live measurements — and found the M125 pump mapping in the API (API #151).
- @ng845 supplied per-mode flow measurements from a Navigator 10 AERO ALM 2-8 that drove the demand-reason split and the seasonal guard.
- @schugth reported the PV-forecast setup confusion that led to the clearer field text.

## [0.23.1] - 2026-10-22

### ⚠️ Upgrade notes

- **Hybrid Navigator 1.7 plants re-detect as 1.7 after the update**: a 1.7
  controller with a 2.0-generation web module resolves correctly in auto mode
  again, so the entity set changes once — shared-family entities that never
  validated disappear while the 1.x entities return. Rolling back is safe;
  the detection keys are rewritten by whichever version runs next.

### 🐛 Bugfixes

- **A connected nav20 web client no longer overrides a Navigator 1.7 Modbus
  detection (#577)**: the web variant proves the web interface's generation,
  not the controller's, so auto mode stops flipping the register map to
  Navigator 2.0 on hybrid plants — which dropped twenty Modbus entities to
  register-validation failures. Within the shared 2.0/10/Pro family it still
  corrects misprobes (#504 follow-up).
- **Lifetime heat-quantity counters no longer step back by a cent (#578)**:
  the controller integrates its kWh totals itself and wobbles in the second
  decimal between polls, which the recorder flagged as non-increasing
  `total_increasing` states. Steps back within rounding noise hold the
  previous value; real resets pass through, `energy_total` joins the guarded
  counters, and web heat totals get the same guard.

### ❤️ Thanks

- Reported by @pcemerikic-bot in #577 — the diagnostics offer pinpointed both
  regressions.
- Reported by @7weazel7 in #578.

## [0.23.0] - 2026-10-21

0.23.0 is the stable cut of the line that ran through fourteen prereleases
(b1–b14, 2026-10-17 through 2026-10-20) — everything since 0.22.0 ships
here. The predictive advisor grew up on field feedback: per-mode COP
statistics for heating and hot water, hot-water windows rendered in the
Home Assistant time zone from correctly folded quarter-hour price and PV
feeds (including the core Forecast.Solar integration), recommendations
that stay one stable entry per topic instead of accumulating, and a
building model that learns only from space heating through weighted,
decaying samples. The register map itself was corrected: the heat-sink
flow rate (1072) is a word-swapped FLOAT32, not the UCHAR of the official
IDM doc (device logic moves to `idm-heatpump-api[web]==2.14.4`).
Unconfigured plant features no longer log validation warnings and a web
placeholder no longer crashes the sensor state (#532), GLT forwarding
passes no longer open coordinator-wide unavailability windows (#537), and
a new heat-pump-level flow deviation sensor rounds the line off. No
configuration migration is needed; rolling back to 0.22.0 keeps working
(advisor state carries only additive fields, and the per-mode COP counters
simply stop). And a note for installations: with Home Assistant 2026.11
the built-in Marketplace — HACS's successor on the same catalog — installs
and updates this integration directly; existing HACS installations keep
working.

### Added

- **Registers that report "not present" are filled from the web supplement
  (discussion #516)**: in auto mode the Modbus poll owns register values,
  so a register that reports its not-present pattern kept its entity
  unavailable even when the controller's web interface served a live value
  for the same quantity — the reporter read a permanent 0 L/min heat-sink
  flow while the web flowmeter showed the real 33.9 L/min. Not-present
  readings (documented sentinels, plus the no-TWT flow signature from
  #539) are now replaced by the web supplement's value for aliased
  quantities (starting with `flowmeter` → `heat_sink_flow_rate`); a real
  Modbus value always wins over the slower web supplement, and web-only
  mode bridges these values wholesale already.
- **Per-mode COP statistics (heating / hot water)**: six new Smart-profile
  sensors `energy_cop_heating_total/today/month` and
  `energy_cop_dhw_total/today/month`. Only unambiguous intervals count —
  pure space heating (operating mode *Heizen*) and pure hot-water charging
  (*Warmwasser*); mixed heating+DHW, defrost, cooling and unreadable modes
  stay in the all-mode totals and never bias the per-mode values. The
  period's per-mode electrical/thermal energies are attributes of each
  sensor. Per-mode counting starts with this version; earlier totals are
  not reconstructed.
- **Advisor per-mode observed COP**: the efficiency sensor now publishes
  the observed 7-day heating COP and hot-water COP as attributes, and the
  efficiency comparison runs against the heating-domain value (an all-mode
  COP contains the lower DHW cycles and showed a persistent negative
  deviation proportional to the hot-water share).
- **DHW price window uses the observed hot-water COP** when one exists
  (documented as `assumed_cop` in the window), falling back to the learned
  map expectation and then to 3.5 as before.
- **Advisor quality data in diagnostics**: the config-entry diagnostics now
  include the advisor stage, confidence, usable fraction and the full
  per-key quality table (which previously lived in the status sensor's
  attributes), plus the per-mode energy split.
- **PV forecasts from the core Forecast.Solar integration**: the advisor's
  PV forecast entity can now be a Forecast.Solar sensor. The integration's
  sensors carry no hourly attributes, so the advisor reads its
  `get_forecast` service (`resolution=hourly`, `wh_period` in Wh per hour)
  through the entity's config entry and folds it onto calendar hours.
  Solcast-style attribute entities keep working; any error or foreign
  entity falls back to the attribute parsers.
- **Heat pump flow deviation sensor** (`calculated_hp_flow_deviation`): the
  heat pump's own flow temperature versus the highest circuit setpoint
  currently requesting flow, published only while the heat pump reports pure
  heating mode. No heat-pump-level setpoint register exists (verified against
  the full Navigator 10 register map), so the requested level derives from
  the active `hc_*_setpoint_flow_temp` values; idle (`0.0`) and unconfigured
  (`-1.0`) circuits are excluded. During DHW charges, cooling, defrost,
  standby and combined states the sensor reports no value instead of a
  misleading deviation — during a DHW charge the heat-pump flow rises to
  charging temperature (measured 60–62 °C) while the circuit setpoints stay
  at their curve values. Design based on the 2026-10-20 read-only probe on
  the reference plant (24 h across heating, standby and two DHW charges);
  the delineation is documented in `docs/dev/open-work-audit.md`.

### Changed

- **Building-model regressions weight and decay**: samples are weighted by
  the hours they represent (capped at half an hour) and the accumulated
  statistics decay with a 30-day half-life, so an applied heating-curve
  change or renovation no longer biases the model forever, and one long
  steady evening no longer dominates the heat-loss slope. Fits now also
  require 12 effective observed hours. The building-model storage version
  was bumped: the heat-loss and flow-curve models relearn once after the
  update (the same one-time reset as the #546 fix below).
- **Far fewer store writes**: advisor state and analytics saves are
  throttled to one write per ~10 minutes for per-poll counter changes
  (previously roughly one JSON write per 30-second poll, ~2,800/day);
  recommendation changes still save immediately.
- **Advisor status sensor attributes slimmed**: per-sample quality counters
  and the float confidence left the attributes (they changed every poll
  and persisted a recorder row per scan interval); the full quality table
  moved to diagnostics, the confidence *level* stays as an attribute and
  the confidence sensor keeps the precise value. Observation days are
  published as whole days.
- **The operation-reason composition is cached per snapshot** instead of
  being recomputed three times per coordinator refresh.

### Fixed

- **No more coordinator-wide unavailability windows after GLT forwarding
  passes (#537)**: every write used to cancel the pending 0.5 s
  write-confirmation task of the previous write — and when that
  cancellation landed inside the confirmation's refresh, Home Assistant's
  `DataUpdateCoordinator` recorded it as a *silently* failed update:
  `last_update_success` dropped without any log line, and every
  coordinator-backed entity (Modbus sensors, advisor entities, the web
  demand reason) reported *unavailable* for one poll cycle — on the
  reference plant a ~12-second window after every 300-second forwarding
  pass, invisible in logs and repairs. The write path now cancels a
  confirmation only while it is still sleeping; an in-flight confirmation
  completes. A real-Home-Assistant regression test pins the underlying
  coordinator behaviour and guards the fix.
- **Heat-sink flow rate (1072) read as word-swapped FLOAT32** (discussion
  #516, via `idm-heatpump-api` 2.14.4): the official IDM register doc lists
  the register as UCHAR, but two independent field reads proved a 32-bit
  word-swapped float — a direct HA modbus `float32` read with word swap
  returns plausible L/min on a plant with a live flow signal, and plants
  without a plate heat exchanger answer the -1.0 float pattern. The UCHAR
  decode read one byte of the float's low word, which produced jumping,
  far-too-high values while the charging pump ran (aivatco's report) and a
  spurious 0.0 L/min on no-TWT plants. Real flow values now display
  correctly; not-present plants report unavailable and the web flowmeter
  fallback keeps filling them. The reporter also traced why the map ever
  said UCHAR: the official IDM doc corrected 1072 to FLOAT in newer
  revisions (Navigator 2.0 rev 12 → 13, Navigator 10 rev 0 → 1). The
  known-limitations pages and the generated register reference reflect the
  corrected type.
- **"Not present" fills are classified as sentinels instead of invalid
  values (#532)**: plants without bivalence, solar, cooling circuits or an
  external demand source read documented-out-of-range fills from those
  registers and warned on every Home Assistant restart — `bivalence_state`
  (1124) and `solar_mode` (1856) read 255 while `compressor_status_*`
  already stayed silent on the identical raw `0xFFFF`, the per-circuit
  cooling setpoints (1457+/1471+) read 0.0 below 15, and
  `ext_demand_temp_heating`/`_cooling` (1694/1695) read 0 below their
  minimums. `idm-heatpump-api` 2.14.3 declared those fills as per-register
  sentinels, so the affected entities report *unavailable* without the
  warn-once log; values outside the documented ranges that are not
  declared sentinels stay rejected (the reporter's KNX-fed `ext_humidity`
  of 100.96 % keeps being refused). The sentinels are deliberately
  per-register, not validator-wide: the corrupt-batch re-read recovery of
  issue #69 keeps flagging unexpected 255s on every other enum register,
  and the Navigator 1.7 map is untouched.
- **Web "no value" placeholders report unavailable instead of crashing the
  sensor state (#532)**: the Navigator web pages fill slots without a
  current value with the placeholder text `---` (for example the projected
  hot-water power while no DHW demand runs). The integration passed that
  text through as the entity state, so Home Assistant rejected the
  non-numeric state of a kW power sensor on every coordinator update —
  the reporter's log counted 273 `Unexpected error updating listener`
  entries plus a `logging too frequently` notice. Placeholder values now
  carry no native value and the entities report *unavailable*; the value
  keys stay present so web liveness, the device hierarchy and the
  numeric-only register bridging are unaffected.
- **Thermal power fallback to `current_power` (register 1790) when
  `thermal_power_flow_sensor` (register 4126) is `0.0 kW` or absent**:
  Navigator 10 plants without a Vortex flow-sensor thermal power reading
  keep register 4126 at `0.0 kW` while reporting actual thermal output on
  register 1790 (`current_power`). `calculated_cop`, `EnergyStatistics`
  (thermal kWh and daily/monthly/total COP), `PredictiveAdvisor`
  capability/quality tracking and `AdvisorEngine` COP-bucket and
  building-model learning now fall back to `current_power` whenever
  `thermal_power_flow_sensor` is `0.0` or absent, and entity-aware polling
  keeps both candidate thermal registers in the poll plan.
- **The advisor operation reason reflects what the plant is actually
  doing**: stale or idle web demand labels
  (`"Keine Anforderung"`, `"Aus"`, `"System aus"`) no longer mask active
  operation when the faster Modbus poll disagrees with the 60-second web
  supplement; active defrosting (`hp_operating_mode == 8`) and cooling
  (mode 2) now take priority both over the heating-circuit
  flow-temperature loop and over the hot-water temperature-delta
  heuristic, so reverse-cycle defrosting is never reported as `Heating
  circuit A` and a cool DHW tank never disguises defrost or cooling as
  `Hot water`; and `hp_operating_mode == 4` while `dhw_temp_top >=
  dhw_setpoint` (e.g. during a legionella or boost cycle) no longer
  formats a negative shortfall such as `"below setpoint 48.0 °C by -2.0
  K"`.
- **The advisor operation reason no longer mixes English and German labels
  (#538)**: the controller's web supplement reports demand reasons in its
  German UI wording ("Heizkreis A", "PV", "Zeitprogramm"), which the
  composer passed through verbatim next to its own English labels — the
  sensor state alternated between "Heating circuit A" and "Heizkreis A"
  for the same physical cause. Known web labels now map onto the
  composer's English vocabulary (the raw controller wording stays in the
  entity details) and unknown wordings remain verbatim.
- **Building-model learning excludes DHW and inactive circuits** (#546):
  heat-loss and flow-curve regressions now require exclusive space heating
  and positive evidence of an actively heating circuit. Circuit active modes
  remain polled for the advisor even when their entities are disabled. Existing
  heat-loss/flow regressions and derived thermal capacity restart once because
  old aggregates cannot separate DHW samples; other analytics are preserved.
- **Grid-meter household consumption requires valid mapped battery power**
  (#519): an unavailable or invalid battery source now pauses the derived
  household-consumption write instead of silently omitting battery flow.
  Independent PV and surplus forwarding continue and derivation resumes when
  the battery source recovers.
- **Daily re-issued advisor recommendations stay one stable entry per
  topic — and no longer expire weekly**: producers re-issue
  recommendations with a day-stamped id, and every re-issue used to add a
  parallel "new" entry (four days had accumulated eight active
  recommendations for two heating-curve topics) until the first topic
  dedup retired the predecessor; the dedup was then hardened so an
  unchanged re-issue rolls the active id over in place (preserving
  `created_at` and `user_status`) without appending an `OBSOLETE`
  duplicate to the 50-entry history ring or firing a redundant `updated`
  event, and `retract()`/`mark()` fall back to topic matching so an entry
  that resolves on a later calendar day retracts its predecessor. Finally,
  the 7-day TTL ran against the inherited first-issue `created_at`, so a
  topic re-issued daily expired seven days after its first issue and
  returned as a fresh "new" entry with a reset user status — the exact
  accumulation pattern from discussion #540. A persisted `refreshed_at`
  anchor now refreshes on every re-issue (additive storage change, no
  migration).
- **Recommendation expiry is no longer silent**: expiry fires the same
  `idm_advisor_recommendation` status event as dismiss/acknowledge, so
  automations hear that a recommendation ended. And when a store from
  before the topic dedup holds several active entries of one topic, every
  superseded duplicate now leaves an audit-trail history entry instead of
  being erased.
- **DHW window times were shown in UTC**: the recommendation title and the
  `advisor_dhw_recommendation` sensor rendered the UTC wall clock instead
  of the configured Home Assistant time zone — a 2-hour error for Central
  European users in the one number the recommendation exists to
  communicate. Stored timestamps stay UTC (machine-readable); only the
  display is converted.
- **15-minute price and PV feeds were misread as full hours**: most EU
  day-ahead markets moved to quarter-hour granularity, and three
  15-minute slots were treated as a 3-hour window with 4× overstated PV
  kWh. All forecast and price series are now folded onto calendar hours
  (prices averaged, PV credited with the true period length) before the
  window search.
- **Duplicate price timestamps silently killed the price window**: a tariff
  sensor exposing the same hours under two attribute names (e.g. `today`
  and `raw_today`) produced doubled entries whose zero gaps rejected every
  candidate window, without any error. Timestamps are now deduplicated
  (first source wins).
- **Naive forecast timestamps are rejected instead of silently read as
  UTC** (same decision as the comfort advisory): a feed stamping naive
  local time previously shifted every series by the UTC offset.
- **The advisor efficiency-score sensor never published its score**: the
  engine rounded the score to a float while the sensor accepts only ints,
  so `advisor_efficiency_score` stayed `unavailable` on real plants even
  with a computed score (visible in the health components, which showed
  the efficiency value all along). Found live on the reference plant
  during field verification; earlier field passes had read the missing
  sensor as expected lifecycle gating. The engine now publishes the score
  as an int.
- **The Forecast.Solar PV source never matched on real installations**: the
  registry lookup compared the integration against the entity-registry
  entry's ``domain``, which holds the *entity* domain ("sensor") in a real
  Home Assistant — the integration lives in ``platform``. Every entity
  therefore fell back to the attribute parsers and the PV forecast stayed
  empty. The lookup now checks ``platform`` first (found live on the
  reference plant during field verification).
- **Plausibility range for `heat_sink_flow_rate` matches its `L/min` unit,
  and no-TWT plants with a web flowmeter stay usable in idle**:
  `predictive_advisor.py` previously bounded `heat_sink_flow_rate` to
  `(0.0, 15.0)`, which rejected normal heat-pump flow rates such as
  `33.9 L/min` (filled by the #516 web fallback) as `implausible` and
  degraded advisor confidence. The upper plausibility bound is now
  `250.0 L/min`. In addition, when the web supplement provides a
  `flowmeter` value on a plant without a plate heat exchanger
  (`heat_sink_flow_temp == -1.0`), a legitimate idle `0.0 L/min` reading
  is no longer misclassified as the no-TWT not-present signature and keeps
  `has_flow_sensor: true`.
- **The no-TWT fake flow rate no longer passes the advisor's data-quality
  gate (#539)**: on plants without a plate heat exchanger the flow
  register decodes a spurious constant 0.0 L/min from the FLOAT -1.0
  not-present pattern (Known Limitations), yet the advisor counted it as
  100 % usable samples with `flow_sensor: true`. The signature — zero
  flow together with no real sibling flow temperature — now classifies as
  *unavailable*, the capability stays false, and a real sensor's
  legitimate idle zero keeps counting as usable.
- **Entity-aware polling preserves `heat_sink_flow_temp` and all
  heating-circuit registers required by the advisor engine**:
  `heat_sink_flow_rate` now declares `heat_sink_flow_temp` as a companion
  dependency in `polling_plan.py` so the no-TWT sentinel check and #516
  web fallback keep working when the flow-temp entity is disabled.
  `PredictiveAdvisor.required_registers` also registers
  `heat_sink_flow_temp` and per-circuit `hc_{c}_heating_curve`,
  `hc_{c}_room_setpoint_heat_normal`, `hc_{c}_flow_temp`, and
  `hc_{c}_setpoint_flow_temp` so heating-curve and operation-reason
  analysis keep receiving data regardless of which UI entities are
  enabled.
- **Web not-present fallback refreshes immediately on web poll and reports
  `web_fallback` in diagnostics**: `async_refresh_web_supplement` now
  applies `_apply_web_not_present_fallback` and refreshes
  `_unused_registers` as soon as a web supplement arrives (so startup
  sentinels clear immediately without waiting for the next Modbus poll),
  and `diagnostics.py` marks fallback-filled registers with
  `status: "web_fallback"` and `web_value` instead of reporting a clean
  Modbus read alongside a `-1.0` sentinel outcome.
- **Per-task write confirmation tracking in `IdmCoordinator`**: tracking
  in-flight confirmation refreshes per task
  (`_refreshing_confirmation_tasks`) ensures that when a third write
  arrives while the first confirmation is still refreshing and the second
  confirmation is sleeping, the sleeping second task is properly cancelled
  instead of triggering a duplicate refresh.
- **Room-temperature and humidity forwarding deduplication and quiet
  cooldown handling**: `RoomTempForwarder.async_forward_all` deduplicates
  shared sensor entity IDs across circuits so each circuit is written only
  once per periodic pass, and `write_cooldown_active` rejections (when a
  periodic pass coincides with a recent write) are logged at `DEBUG`
  instead of `WARNING`.
- **Config entry unload cancels `advisor_forecast_task`**:
  `_async_cancel_entry_tasks` in `__init__.py` now includes
  `advisor_forecast_task` so unloading or reloading an entry never leaves
  the hourly forecast loop running in the background.
- **Background task registration for `KnxBridge` and
  `recovery_watchdog`**: worker loops now use
  `hass.async_create_background_task` when available so Home Assistant
  startup stage completion is never blocked by long-running workers, and
  `ensure_recovery_watchdog` closes its coroutine cleanly when a test
  mock intercepts `async_create_task`.
- **Model-change entity cleanup runs on the normal Modbus setup path**:
  `cleanup_stale_model_entities` was previously called only in
  `_async_setup_web_only_entry` (where the empty register map made it a
  no-op) and omitted from `async_setup_entry`. Running it during normal
  Modbus setup removes orphaned register-backed entities (such as cascade
  entities left behind when cascade is not enabled), and running entity
  cleanups before `cleanup_stale_hierarchy_devices` detaches any
  sub-device emptied in the same setup pass.
- **Orphaned `web_heatpump_model` and Navigator 2.0 `stat_*` web sensors
  cleaned up on Navigator 10**: `cleanup_stale_web_sensor_entities` now
  removes retired `_WEB_ATTRIBUTE_VALUE_NAMES` (`web_heatpump_model`,
  which rides as an attribute on `navigator_version`) on all controllers,
  and `_web_sensor_definitions` plus `cleanup_stale_web_sensor_entities`
  skip and remove the 12 Navigator 2.0-only `stat_*` statistics sensors
  (`(Web 2.0)`) when the controller is confirmed as a Navigator 10.
- **Web energy-flow sensors report *unavailable* when the controller omits
  `grid_power` or `pv_power`**: on Navigator 10 installations without a
  bidirectional grid meter wired to the controller, the `energyflow`
  WebSocket frame carries `grid_power: None`.
  `IdmWebEnergyflowGridSensor` and `IdmWebEnergyflowPvSensor` now require
  their respective value to be non-`None` in `available`, preventing a
  permanently `unknown` sensor state.
- **Energy-manager option fields translated in both UIs**: the labels and
  descriptions existed in `strings.json` only, but Home Assistant loads
  custom-integration translations from `translations/*.json` — the plain
  options step (setup and options flow) rendered raw field keys such as
  `energy_manager_min_surplus_kw` in English *and* German. The German
  wording is taken verbatim from the guided sections, so the terminology
  matches everywhere.
- **`strings.json` synced to the runtime wording** for the external-power
  forwarding step: two strings had drifted behind the refined texts that
  `en.json` and `de.json` already agreed on.
- **`usable_fraction or 1.0` inverted zero data quality** into "full
  quality" in two confidence formulas; an explicit None check now applies.
- **Health-score components match machine reason codes** instead of
  English title substrings, so rewording a title can no longer silently
  decouple the score from its findings.

### Documentation

- **External Power Forwarding (#519)**: clarified in the English and German
  configuration wiki how bidirectional grid-meter derivation works and how
  the writable GLT `number` entities (`*(setpoint)*` / `*(Vorgabe)*`,
  disabled by default) relate to the read-only `sensor` entities.
- **Single-Modbus-client rule documented** (Troubleshooting EN/DE): the
  Navigator serves one active Modbus connection — a second client (probe
  scripts, debug tools) receives the `-1.0` not-present sentinel on
  optional blocks while the primary keeps live data. Direct API or
  register tests on a running plant are only meaningful with the
  integration stopped. Found live while verifying the flow-register fix on
  the reference plant, whose flow entity reads real L/min values now.

### Maintenance

- **Translation parity guard** (`tests/test_translation_parity.py`): every
  `strings.json` key must exist in `en.json` with an identical value, every
  `en.json` key must be non-empty in `de.json`, and German carries no
  orphan keys — a strings edit without its translations now fails the
  build.
- **German register reference + parity guard**: the German mirror row for
  register 1072 carries the corrected FLOAT typing (1072–1073), two
  untranslated cells are harmonized, and a parity test keeps both
  generated register tables row-for-row identical.
- **Deterministic diagnostics privacy tests**: the web-status fixture now
  models an absent status frame explicitly, preventing random mock memory
  addresses from triggering the PIN-redaction assertion.

### Notes

- **One-time building-model relearning**: existing heat-loss and flow-curve
  regressions and derived thermal capacity are reset on upgrade. COP data,
  daily baselines and other statistics remain available.
- **Controller-side battery SOC resets** (#493) were confirmed
  controller-internal on the reporter's firmware; this release retains the
  cyclic GLT refresh and claims no integration-side resolution of that
  firmware-specific observation.
- **Home Assistant 2026.11 installs this integration through the built-in
  Marketplace** (Settings → Marketplace) — HACS's successor on the same
  catalog. Existing HACS installations keep updating as before and migrate
  automatically; nothing changes for the integration itself.

### ❤️ Thanks

- Thanks to @aivatco for the heat-sink flow investigation that proved the
  FLOAT32 typing and traced the official register-doc revisions
  (discussion #516), @dnamat88 for the detailed building-model
  investigation (#546), @7weazel7 for validating the grid-meter mapping
  and its follow-ups (#519), and the #532 reporter whose diagnostics drove
  the validation-warning cleanup.

## [0.22.0] - 2026-10-15

0.22.0 is the stable cut of the line that ran through seven prereleases
(b1–b7, 2026-10-13 through 2026-10-15) and absorbs the never-promoted 0.21.3
beta line — everything since 0.21.2 ships here. Two field investigations
dominate: GLT RAM inputs that some controllers clear seconds after the last
write (#493), and implausible room temperatures feeding the advisor's models
(#504). Around them the line gained quieter outage behavior, a bidirectional
grid meter input, restart-safe forwarding and write-path hardening. No
configuration migration is needed; rolling back to 0.21.2 keeps working.

### Added

- The predictive advisor accepts one read-only Home Assistant temperature sensor per heating circuit as its room-temperature source (options step "Advisor room temperature sources", English and German). For circuits without a wired room sensor — which report uninitialized memory on the `hc_x_room_temp` register (#504) — the mapped sensor feeds the advisor's models, data quality and capability detection under the same 0-50 °C plausibility range; an unavailable source counts as an unavailable sample and never falls back to the register garbage. Nothing is written to the heat pump.
- External power forwarding accepts a bidirectional grid meter directly (#519). The new *Bidirectional grid power sensor* field takes a single signed grid-connection power sensor with a selectable sign convention (positive = grid import, the default, or positive = export). The forwarder normalizes the sign and derives `pv_surplus` (registers 74–75) in the IDM convention (positive = export/surplus, negative = grid import); when a PV production sensor is also mapped it derives `house_consumption` (registers 82–83) from the site balance, including mapped battery flow (charging counts negative). Explicitly mapped surplus and house-consumption sensors keep precedence, the grid meter alone is never written as household consumption, invalid sources are skipped as before, and a derived negative household consumption is clamped to zero. The mapping dialog rejects a grid sensor that has nothing left to derive. This removes the two template helpers (sign inversion and consumption calculation) previously needed on plants with a bidirectional meter.
- Document a SolarEdge GLT setup for a battery-connected hybrid inverter and additional inverters, including explicit source signs, partial aggregates, dropout/recovery, battery-export exclusion and the limits of HA-side failure handling. Add a standalone generator for reviewable HA template YAML and an IDM source-mapping reference; it performs no HA or hardware writes. Unit-labelled inputs and explicit sign choices are required. English and German setup guides are published together.
- External power forwarding logs every successful GLT register write at debug level, so a debug log covering a flicker period shows exactly when each write reached the controller while investigating device-side clearing of RAM inputs (#493).

### Fixed

- Short Modbus outages stay quiet. A connection failure that recovers within five minutes no longer raises a repair issue, an error line or unavailable entities: the coordinator keeps serving the last snapshot (the web supplement keeps refreshing on its own schedule), pending writes pause at debug level without a write repair, and the log gets one gray info line when the connection drops and one when it recovers; a delivered write closes the outage early. Only a connection failure that outlasts the five-minute window escalates to the previous visible behavior — the calm `modbus_degraded_web_active` notice and one error line per outage. Failures the controller itself answers with (wrong slave ID, firmware, no data) still escalate immediately, because a quiet window cannot heal them. The room-temperature, humidity and external-power forwarders log their once-per-outage line at info instead of warning. Motivation: a flapping proxy host produced 69 write warnings and 8 error pairs in a single morning, and users reading the log history afterwards filed reports for outages that had long self-healed.
- External power forwarding keeps GLT RAM inputs continuously alive at a fixed firmware-safe cadence (#493). Live diagnosis on Navigator 10 (NAV10_20.23-903) showed that some firmwares clear unrefreshed GLT inputs: the reporter's log first proved the clear itself (a battery SoC written once per minute was visible for ten seconds and cleared for the remaining fifty), and further measurement pinned the watchdog at roughly 5 seconds, so an early 5-second refresh interval still let it expire within every cycle and caused visible UI flicker. Final behavior:
  - The periodic refresh runs every 3.0 seconds (half the controller watchdog), independent of the configured fallback interval; sensor-driven forwarding is unchanged and the per-register write cooldown still throttles actual writes. The SolarEdge GLT setup advice (EN/DE) states that the fallback interval no longer governs presence.
  - The write cooldown is capped at 2.0 seconds for external power measurement registers (`battery_soc`, `battery_discharge`, `pv_surplus`, `pv_production`), so cyclic RAM streaming is never choked by a user-configured general cooldown.
  - Periodic external power writes bypass the post-write confirmation poll, preventing coordinator bus congestion.
  - Battery SoC is rounded and forwarded as an integer, preventing continuous `int`-vs-`float` state oscillation in Home Assistant; a hint is logged when `battery_soc` is mapped without `battery_discharge`, because Navigator 10 shows the battery UI card only when both are present.
- Room temperature, storage temperature and humidity forwarding rewrite their GLT registers once per configured interval even when the source value has not moved. The tolerance guard used to suppress every rewrite of an unchanged value, so after a controller or Modbus-service restart — which wipes the volatile GLT RAM inputs — the external room temperature stayed at its -1 sentinel indefinitely and the affected heating circuit silently lost room-temperature influence until the source value drifted beyond tolerance (observed live on a Navigator 10 during the #493 investigation). Event-driven writes keep the tolerance skip; only the periodic interval pass refreshes unconditionally.
- The predictive advisor treats implausible room temperatures as missing (#504). A circuit without a wired room sensor reports uninitialized memory (observed as -327.33 on a Navigator 2.0); the value is finite, so the engine's numeric guard accepted it and silently fed the heat-loss regression, the heat-demand plan and the room-deviation metric with deltas around -339 K, while the advisor's own quality tracker correctly reported 0 percent usable. Every engine room-temperature read now applies the advisor's plausibility range (0-50 °C), room-deviation baselines beyond the plausible span are skipped so storage polluted before this fix cannot produce curve recommendations, and capabilities.room_temperature is only reported for range-valid readings.
- A connected nav20 web client corrects a Navigator model misdetected as Navigator 10, mirroring the long-standing nav10 correction: the web variant that actually connected is definitive in both directions (observed on a Navigator 2.0 reporting m_20.23 firmware, #504 follow-up). Previously such plants kept the wrong model and a recurring web-variant-conflict warning.
- Sensor bursts no longer cancel an in-flight Modbus write in any GLT forwarder: external power, room temperature and humidity forwarding coalesce bursts into follow-up passes that read the latest state, periodic and event-driven passes are serialized behind a lock, and unload awaits cancelled tasks (#493 investigation; the external-power race was independently reproduced, the other forwarders were fixed proactively).
- The comfort schedule and the energy manager finish an evaluation that is already writing — including its state save or boost start — before their stop path cancels the loop, so unloading or reloading the entry cannot abort a Modbus transaction mid-flight. Their evaluation loops run as Home Assistant background tasks; the never-finishing foreground tasks previously made the bootstrap log "Setup timed out for bootstrap waiting on EnergyManager._run" (#493 reporter log).
- The external power, room temperature and humidity forwarders report a Modbus connection outage once per outage instead of on every refresh pass, and return to normal logging after the next successful write (warning spam observed at the GLT refresh cadence during a proxy outage).
- Modbus delivery/connection failures are reported separately from controller register-access rejections, including proxy endpoint failures. A persisted write repair is cleared only after that same register is successfully written; success on another register does not conceal its failure. The existing scoped repair identity is kept so recovery also clears warnings created by earlier versions.
- A deferred web-client session release keeps its task referenced until it finished (an unreferenced task can be garbage-collected mid-flight) and a failing release is reported as a warning instead of surfacing as an unretrieved task exception.
- External power forwarding writes quantized values (#519). Derived sums such as household consumption (PV production + grid import + battery flow) carried float64 arithmetic noise — e.g. `0.3569999999999999` instead of `0.357` — into the optimistic entity state, which the next poll then replaced with the register's two-decimal readback, so the entity visibly alternated between both spellings. Forwarder writes are now rounded to the register resolution (10 W) before reaching the coordinator: the optimistic state and the readback are identical, `-0.0` is normalized away, and the written payload only changes when a value actually moves by ≥ 10 W. The cyclic refresh cadence (3 s) is unchanged — GLT RAM inputs must be refreshed because some firmwares clear them seconds after the last write (#493) — and the affected registers are RAM inputs, not EEPROM, so the refresh causes no write-cycle wear.
- Guided configuration reaches the advisor room temperature sources step again (#527). The guided options walk never offered the *Advisor room temperature sources* step when the predictive advisor was selected: after the advisor's detail step the flow jumped straight to the review, so the advisor's room temperature source entities (added with #504) could not be selected from the UI — only the classic options flow reached the step. The feature-to-step mapping in `_async_complete_guided_feature()` now routes `predictive_advisor` to the room-sources step, which returns to the guided review after submitting, exactly like the other guided follow-up steps. A regression test walks the whole guided sequence and pins the step.

### Documentation

- The Configuration wiki page (English and German) explains the Home Assistant 2026.8+ entry points (#526): integration options live behind the icon-only gear on the config-entry row, while *Reconfigure* is the labeled ⋮ menu item that only re-runs connection setup. Added after users repeatedly landed in the reconfigure wizard while looking for the options.
## [0.21.2] - 2026-10-12

### Fixed

- External power sources can be removed again (#489). Existing selections are form suggestions rather than validation defaults, so clearing a field no longer silently restores its previous sensor. Empty, omitted or null selections remove the corresponding mapping without discarding other selected sources. Removing the battery SOC mapping also removes the optional battery condition from the HA energy manager after reload. Clearing a mapping stops forwarding; it does not write a fallback value to the controller.
- Accept fractional battery SOC readings from aggregated HA sensors in automatic power forwarding (#489): validate the finite 0–100 percent range first, then round to the integer percentage required by the GLT register (for example 97.5 percent becomes 98). Invalid readings and the unavailable sentinel remain skipped. The HA energy manager continues evaluating its battery threshold against the original fractional value.

## [0.21.1] - 2026-10-12

### Added

- Support the Navigator 1.7 technician code (#486) using the resolved controller family and Home Assistant local time. Expose only its supported level-1 sensor, preserve its unique ID and remove the obsolete level-2 registry entry during reload. Navigator 2.0/10/Pro calculations and the opt-in setting remain unchanged.

### Fixed

- Reduce automatic PV DHW cycling (#487): use a setpoint-only boost without interrupting room heating or restoring an unrelated system-mode change. Require a successful controller snapshot, Automatic/Hot-water-only mode and a DHW temperature at least 5 °C below the target. Start the full cooldown after observed completion, persist the anti-cycle reservation before device writes and retain it across reloads/restarts and failed starts. Keep required registers in entity-aware polling. Manual DHW priority retains its existing mode and recovery behavior. Clarify that external power forwarding can independently activate the Navigator's own PV heating-buffer charging, outside the HA DHW cooldown.

## [0.21.0] - 2026-10-12
0.21.0 is the **Predictive Advisor** release: a strictly read-only analysis layer
that observes the plant, learns its own baselines and explains, recommends and
plans — with **no write path to the heat pump at all** and **no AI, cloud or LLM
involved or required**. The release also hardens the field-tested paths of the
last days: the `dhw_charge_off_temp` register validates across the window the
controller itself offers (46–67 °C), a persistently invalid register no longer
floods the log, the guided configuration of external power forwarding works on
every level, every flow field is labeled in every language, and the transport
floor follows Home Assistant 2026.10.1. The advisor is on by default with the
Smart profile and has its own toggle; a one-time What's-new notice explains the
features and the guarantees. Rollback to 0.20.x needs no configuration changes;
advisor state and statistics are kept but unused there.

### Added

- **Predictive advisor framework (phase 1, strictly read-only).** A new analysis layer observes the plant, tracks data quality per watched register (unavailable / implausible / frozen / usable), detects plant capabilities and walks documented observation stages (`collecting` -> `early_hints` -> `recommending` -> `established`). New entities `sensor.advisor_status`, `sensor.advisor_recommendations` and `binary_sensor.advisor_optimization_available` (Smart profile) expose the state; every new, changed or acknowledged recommendation fires an `idm_advisor_recommendation` event with its full explanation (reasons, values, confidence level). The recommendation lifecycle (new -> viewed -> accepted/dismissed, bounded history) is restart-safe, and the advisor has no write path to the heat pump at all - accepting records only your acknowledgment. Concrete producers follow in the same release: **operation reason** (`advisor_operation_reason`, spec section 12), **anomaly detection** against the plant's own 30-day baselines (flow, spread, compressor starts, DHW charge time) with a **health score** of documented components, an **efficiency layer** (learned outdoor/flow COP map, expected COP, observed 7-day COP, efficiency score), a **building model** (heat loss W/K, thermal inertia from cooldown episodes, optimal flow temperature), **heating-curve recommendations** per circuit (one documented 0.02 step at a time, only after 7 baseline days), **hot-water window recommendations** from an optional PV forecast sensor (`advisor_pv_forecast_entity`) or a dynamic price sensor (heat cost per kWh = price / expected COP), and the **24-hour plan** joining weather, PV, price and the building model (predicted heat demand, expected PV, expensive hours, conflict warning). New producer entities cover all of these; see the wiki page *Predictive Advisor*. The advisor still never writes to the heat pump. It is **on by default with the Smart profile and has its own toggle** (*Configure → Enable predictive advisor*, also a guided-setup page with the PV forecast sensor); turning it off removes all of its entities after a reload. It works **fully local and deterministic — no AI, cloud or LLM involved or required** (the experimental AI adviser stays a separate feature). Upgrade users get a **notice in Settings → Repairs** ("What's new since 0.20.1: many new features") that summarizes the new features, states the read-only/no-AI guarantees, points to the Learn-more overview of everything that is now possible and says where to disable the advisor. It fires **exactly once per installed update** — tracked via a fingerprint-exempt `last_run_version` stamp in the entry, so never on fresh installs and never again on restarts or reloads — and once dismissed it stays away. The guided-flow label generator now preserves hand-written guided keys instead of silently dropping them.

### Changed

- Validate the minimum supported Home Assistant and stable 2026.10.0 in CI; verify the installed HA version after all runtime dependencies are installed.
- Run genuine Home Assistant lifecycle smoke tests before dependency-update pull requests can be merged automatically, and lint their test sources.

### Fixed

- **A register with a permanently invalid value no longer floods the log** (#460): when a controller answers a register but stores a value outside its documented range — as an AEOR ALM 4-12 does at `dhw_charge_off_temp` (address 1034, documented 46–53 °C) — the library warned once per poll, in the report every 12 seconds and more than 6600 log entries per day. The device-logic dependency moves to `idm-heatpump-api[web]==2.14.1`, which logs that WARNING once per register and episode: repeat occurrences go to the debug log, and a clean read re-arms the warning. The register keeps being polled — unlike an unimplemented address the value can come back into range, for example after a controller menu change — and stays visible in the diagnostics export with its raw value. The first-occurrence message now also names the offending value, the rejection reason and the documented range, so a log excerpt alone is enough for a precise register report. If you see this warning for a register, please attach the redacted diagnostics export to a register report: it contains the value and raw words the controller actually returned, which is what a range correction needs.
- **`dhw_charge_off_temp` now reports real values: validation range widened to 46–67 °C** (#460): the reporter's diagnostics showed the controller storing **63 °C** at address 1034, and the controller's own web interface (`system/detail/freshwater`) offers **50–67 °C** for this setting — the previously documented 46–53 °C rejected such values on every read. The device logic moves to `idm-heatpump-api[web]==2.14.2`, which keeps the documented lower bound (46) and raises the upper bound to what the controller itself accepts (67): reads of previously rejected values now pass, the *Hot water charge stop temperature* entity reports instead of staying unavailable, and writes may use the full window the web interface offers. The same range fix ships in the 0.20.x stable line from 0.20.3 on. Also satisfies ruff 0.17 (dead DTZ `noqa` directives removed; `set_controller_clock` parses a trailing `Z` natively) and carries the regenerated register reference (Modbus-Register, Entities — both languages).
- Protect Pages source directories and repository ancestors from deletion when a build receives an unsafe output path.
- Keep the KNX website/CLI parity check UTF-8 on Windows, preserving German object names.
- Exclude `Unreleased` from wiki release-summary and stable-decision checks.
- Correct README and English/German wiki descriptions of Navigator 10/Pro web-only controls and their prerequisites.
- **Guided configuration of external power forwarding on the advanced level no longer fails** (#471): the guided flow offered the external-power interval as an advanced detail, but the options page never defined that field, so opening the feature's page on the *advanced* level crashed with an unknown error (the *standard* level worked, which made it look like an expert-mode quirk). The interval is now a real option (*External power forwarding interval*, 30–3600 s slider, default 60 s) with labels in all three translation files, and a regression test walks every guided feature at every level so a missing options field can never ship again. The same report's log showed the forwarder warning `register … rejected the value` on every cycle: sensor-driven forwards fire on every source update, and the coordinator's per-register write cooldown quietly drops those inside the throttle window — that error is now classified as what it is and logged at debug level instead of masquerading as a controller rejection. The Smart Energy wiki page documents the interval and the event-driven behaviour in both languages.
- - Every field every flow can show now carries a label: the 17 AI options fields (adviser switch, provider, local model, cloud keys, limits, notifications, storage) existed in the schema and were labeled on the guided pages, but rendered as raw keys on the plain options page. Labels and descriptions are taken from the guided texts (EN + DE) and mirrored to the initial-config options step, and a regression test now walks every options-page, optional-step and config-form key against all three translation files so a missing label can never ship again.

## [0.20.4] - 2026-10-11

### Fixed

- **Guided configuration of external power forwarding on the advanced level no longer fails** (#471): the guided flow offered the external-power interval as an advanced detail, but the options page never defined that field, so opening the feature's page on the *advanced* level crashed with an unknown error (the *standard* level worked, which made it look like an expert-mode quirk). The interval is now a real option (*External power forwarding interval*, 30–3600 s slider, default 60 s) with labels in all three translation files, and a regression test walks every guided feature at every level so a missing options field can never ship again. The same report's log showed the forwarder warning `register … rejected the value` on every cycle: sensor-driven forwards fire on every source update, and the coordinator's per-register write cooldown quietly drops those inside the throttle window — that error is now classified as what it is and logged at debug level instead of masquerading as a controller rejection. The Smart Energy wiki page documents the interval and the event-driven behaviour in both languages.
- The transport floor follows Home Assistant 2026.10.1: `modbus-connection>=4.12.4` (Home Assistant's own core modbus pin moved to 4.12.4, so the validated pair rises with it; `tmodbus` stays at 0.6.2). No configuration change is needed.


## [0.20.3] - 2026-10-09

### Fixed

- **`dhw_charge_off_temp` now reports real values: validation range widened to 46–67 °C** (#460): the reporter's diagnostics showed the controller storing **63 °C** at address 1034, and the controller's own web interface (`system/detail/freshwater`) offers **50–67 °C** for this setting — the previously documented 46–53 °C rejected such values on every read, leaving the *Hot water charge stop temperature* entity unavailable and writes above 53 impossible. The device logic moves to `idm-heatpump-api[web]==2.14.2`, which keeps the documented lower bound (46) and raises the upper bound to what the controller itself accepts (67). This is a pin-and-documentation-only maintenance release on top of 0.20.2; the same range fix ships in the 0.21.0 beta line from 0.21.0-b3 on. The tree also carries two maintenance fixes needed to build and release against today's tooling: the ruff 0.17 lint findings (dead DTZ `noqa` directives, native `Z` parsing in `set_controller_clock`) and the Home-Assistant-pin ceiling for the transport floors (`modbus-connection` stays at 4.12.3 — the version Home Assistant itself pins — instead of chasing 4.12.4, which cannot be installed next to HA).

## [0.20.2] - 2026-10-09

### Fixed

- **A register with a permanently invalid value no longer floods the Home Assistant log** (#460): when a controller answers a register but stores a value outside its documented range — as an AEOR ALM 4-12 does at `dhw_charge_off_temp` (address 1034, documented 46–53 °C) — the device-logic library warned once per poll, in the report every 12 seconds and more than 6600 log entries per day. The dependency moves to `idm-heatpump-api[web]==2.14.1`, which logs that WARNING once per register and episode: repeat occurrences go to the debug log, and a clean read re-arms the warning. The register keeps being polled — unlike an unimplemented address the value can come back into range, for example after a controller menu change — and stays visible in the diagnostics export with its raw value. The first-occurrence message now also names the offending value, the rejection reason and the documented range, so a log excerpt alone is enough for a precise register report. This is a pin-and-documentation-only maintenance release on top of 0.20.1; the same fix ships in the 0.21.0 beta line from 0.21.0-b2 on. No configuration change is needed.

## [0.20.1] - 2026-10-06

This release makes **Modbus interruptions self-healing** and completes the
**differential-temperature circuit support** from the beta line (#429).
While the local web interface keeps delivering, a failed Modbus poll stops
alarming: a calm repair notice states that the data keeps flowing, and a
background watchdog reloads entries stuck in Home Assistant's setup-retry
backoff once the endpoint answers again. Differential circuits (for example
a wood stove connected through HC D) are detected automatically through the
local web interface, and their devices return to short entity IDs — a
one-time migration shortens the long IDs the prereleases registered. The
integration is validated against **Home Assistant 2026.10** (minimum stays
2026.8.1); the transport packages became Home-Assistant-owned and are
stated as minimum versions, and the device-logic dependency moves to
`idm-heatpump-api[web]==2.14.0`. Everything stays 100 % local, and no
configuration migration is needed beyond the automatic entity-ID
shortening.

### Added

- Opt-in differential-temperature controlled heating circuits (#429), for
  example a wood stove connected through HC D on Navigator 10. The plant
  options expose storage and reference temperatures with their existing entity
  IDs, a reference-minus-storage difference in K, and contextual status
  (`255` = standby). Normal heating controls, climate entities, flow deviation
  and web mixer/flow entities are removed for selected circuits; the web pump
  remains available. Switching the option off restores normal circuit entities.
- **Differential circuits are detected automatically through the local web
  interface** (#429): the Navigator 10 `system/overview` frame lists every
  configured heating circuit with its regulation type and answers on a plain
  PIN session (live-verified on firmware T_NAV10_20.24-1580 — the level-2
  Heizsystem setting page is display-gated, this frame is not), so a
  differential circuit no longer has to be selected by hand where a web PIN
  is configured. The manual selection stays authoritative and covers
  installations without the web supplement. The type numbering follows the
  Heizsystem chooselist order with `2` = *Geregelt* live-confirmed; the
  differential value rests on that order — please report an unexpectedly
  shaped circuit as an issue.
- **Diagnostics expose the web-reported circuit types**
  (`heating_circuit_types`): circuit letters with the raw regulation-type
  numbers, nothing personal — the field-confirmation basis for the detection
  mapping.
- **Modbus outages heal themselves and stop alarming users.** While the
  local web interface keeps delivering (web PIN configured, web path
  answering), a failed Modbus poll now raises the calm repair notice
  *IDM Modbus connection interrupted — web data active* — it states that the
  data keeps flowing through the web interface and disappears automatically
  on the first successful poll. The log stays quiet after the first error
  line per outage (previously one ERROR per scan interval).
- **A recovery watchdog reloads entries stuck in Home Assistant's
  setup-retry backoff**: when a reload fails (transient proxy/controller
  outage), a background probe checks the configured Modbus endpoint once a
  minute and reloads the entry automatically as soon as it answers again —
  bounded by consecutive-success requirements and a per-entry cooldown. The
  watchdog only runs while an entry is actually waiting, so a healthy
  installation owns no task, and the *Verbindung neu laden* button remains
  the manual shortcut.

### Changed

- **Home Assistant 2026.10 compatibility** (validated against the 2026.10.0
  beta line). HA replaced voluptuous with probatio, made the flow-result
  types generic and moved component enums into per-component `const` modules
  (implicit re-exports only). Runtime was never affected — HA aliases
  `import voluptuous` to probatio — but strict mypy against 2026.10 rejected
  our schema objects and imports. The new `ha_compat` module resolves the
  right implementation per HA generation and types the re-exports as `Any`,
  the only static type both the 2026.8 and the 2026.10 annotations accept;
  config flow, services, repairs and the moved enums import through it. The
  CI matrix's forward leg moves from 2026.9.0 to the 2026.10.0 beta so the
  deprecations surface before users hit them. Validated with strict mypy and
  the real-Home-Assistant lifecycle suite against both 2026.8.1 and
  2026.10.0b0.
- **Differential-circuit devices return to short entity IDs** (#429): the
  sub-device of a differential circuit is now plain `Heizkreis D` with the
  type on its model (*Differential temperature control*). Home Assistant
  prefixes every new entity ID of a device with the device-name slug, so the
  former `(Differenztemperaturgeregelt)` name suffix doubled the IDs —
  `sensor.heizkreis_d_differenztemperaturgeregelt_temperaturdifferenz_hk_d`.
  A one-time registry migration shortens the long IDs registered during the
  0.20.1 prereleases on the next start, in whatever language the entity
  name was rendered; dashboards and automations written against those long
  prerelease IDs need the short spelling
  (`sensor.heizkreis_d_temperaturdifferenz_hk_d`). Entity IDs the user
  renamed themselves, and short IDs already owned by another entity, are
  left untouched.
- **The transport packages became Home-Assistant-owned** — HA's built-in
  modbus integration adopted `modbus-connection`/`tmodbus` (2026.10), and
  hassfest therefore now rejects exact pins for them. The requirements state
  minimum versions instead (`modbus-connection>=4.12.3`,
  `tmodbus[async-serial]>=0.6.2`); the floor is the validated transport pair,
  the daily freshness pipeline keeps raising it after validating runs, and a
  newer major is never picked up automatically.
- The device-logic dependency moves to `idm-heatpump-api[web]==2.14.0`, which
  adds the read-only complete-plant `system/overview` frame the automatic
  circuit-type detection above consumes.

### Fixed

- **The wiki contradicted itself about differential-circuit detection.** The
  configuration and entity pages still stated the selection was manual
  without automatic detection, although the beta line had introduced
  automatic detection through the local web interface (its paragraph had
  also landed at the end of the configuration page, next to room names).
  Both pages now describe the detection where the option is explained, in
  English and in the German mirror.
- **The Navigator 1.x priority-charge button documentation now covers the
  non-terminating charge** reported in
  [#319](https://github.com/Xerolux/idm-heatpump-hass/issues/319): on at
  least one 1.x firmware a coil-triggered DHW priority charge keeps running
  until error 020 (heat-pump flow maximum temperature), while the system
  mode *Warmwasser einmalig* ends the charge normally. The entity
  documentation (English and German) now describes the behavior, points to
  the working alternative, and asks for firmware reports. The button itself
  is unchanged: the coil falls back to 0 on verified firmware, so it keeps
  writing ON exactly once and never OFF.

### Notes

- Hysteresis, threshold and maximum temperature of a differential circuit
  remain unavailable until their register meanings are verified. The
  differential-circuit support introduces no additional device writes.

## [0.20.0] - 2026-09-30

This release makes the **local Navigator web interface a first-class data
path** and completes the **Navigator 1.0/1.7 integration** (issue #319).
`web_only` grows from an emergency read-only fallback into a real operating
mode: the Navigator 10 WebSocket delivers statistics, freshwater status, the
controller clock, performance, weather and iON data — and carries
capture-confirmed, range-validated writes for the operating mode, error
acknowledgement, the hot-water setpoint and per-circuit setpoints and modes,
with climate and water-heater cards on top. An explicit connection-mode
option, two connection-state entities and a one-tap reload button make the
data paths transparent. The Navigator 1.0/1.7 family gains the official
FC01/FC05 coil block (c3000–c3003, ma_de_812049 Rev.1): the acknowledge
button speaks coil c3000, and the Vorrangladung request becomes its own
button on c3003. Controller error codes become readable German text through
the packaged vendor database, and a sensitive-data guard joins CI. Everything
stays 100 % local; writes outside `web_only` keep going through Modbus
exactly as before. No configuration migration is needed; the only entity
removed relative to 0.19.0 is the web model sensor, which current firmware
can no longer populate (its value becomes an attribute). The device-logic
dependency moves to `idm-heatpump-api[web]==2.13.0`.

### Added

- **An explicit connection mode** (WebSocket-first roadmap, Phase 1). The new
  expert option *Connection mode* in the advanced Modbus section selects which
  data paths the entry may use: `auto` (default, recommended — the historical
  behaviour: Modbus as the base, web supplement when a PIN is configured,
  web-only fallback when setup chose it), `modbus_web` (both paths pinned on,
  no web-only fallback), `web_only` (first-class web operation — setup does
  not attempt a Modbus connection; see the web-write features below for what
  is controllable there) and `modbus_only` (the local web interface is never
  contacted, even with a PIN configured). The choice survives reload; an
  explicit mode overrides the legacy web-only flag. The diagnostics export
  gains a `connection` block reporting the active mode, which paths are in
  use, whether a web PIN is configured (presence only), the controller family
  and the firmware version.
- **Connection-state entities**: two diagnostic sensors make the effective
  connection visible on the dashboard in every connection mode, so a fallback
  is recognizable at a glance:
  - **Verbindungsmodus** (`connection_mode`): which transports are actually
    live right now — *Modbus + Web*, *Modbus only* or *Web only* — with the
    configured mode (the `connection_mode` option, default *auto*) and the
    detected web variant (`nav10`/`nav20`) as attributes.
  - **Letzte Web-Aktualisierung (Web)** (`web_last_success`): when the local
    web interface last answered successfully — the web counterpart of the
    Modbus last-success diagnostic; created when a web PIN is configured.

  The coordinator stamps every successful web-supplement refresh, so the
  entities track live web liveness: a web path that stops answering flips
  the mode state to *Modbus only* and back on recovery.
- **Verbindung neu laden** (`connection_reload`, diagnostic button): one
  tap reloads the integration's config entry from the dashboard. After the
  heat pump was switched off and is back, the tap immediately re-runs
  detection, polling and the web supplement - instead of waiting for Home
  Assistant's setup-retry backoff (up to ~30 minutes) that keeps the
  "not reachable" repair card on screen. Same effect as *Repairs → Try
  again*, just without leaving the dashboard.
- **Navigator 10 WebSocket read expansion** (WebSocket-first roadmap,
  Phase 2). Three further read-only controllers are evaluated on every web
  poll, live-verified frame by frame on a Navigator 10 (jsonVersion 11,
  September 2026):
  - `statistic/detail` heat quantities: **heat quantity heating/hot water
    total and today (Web)** sensors in kWh — the controller's own counters as
    an independent cross-check for the integration's energy statistics,
    working without any Modbus access.
  - `system.freshwater/overview`: **hot water circulation (Web)** binary
    sensor (a state the Modbus map does not expose) and the diagnostic
    **hot water status info (Web)** sensor.
  - `status/overview`: the **controller clock (Web)** timestamp sensor with
    `jsonVersion`, active userlevel, language, notification count,
    frost-protection and network flags as attributes — the controller clock
    can drift, and the time-dependent technician codes are computed from the
    display time, so the drift becomes visible.

  Each controller is individually optional: firmware that does not answer one
  leaves its entities unavailable without affecting the rest of the web
  snapshot. Device knowledge (parsing, selector constants
  `NAVIGATOR10_STATISTIC_*`) lives in the API library.
- **Navigator 10 system-controller entities**. Four further read-only
  WebSocket controllers the shipped frontend uses for its performance page,
  weather tile, iON status and energy-flow widget are now part of the web
  supplement:
  - **Wärmepumpen-Verbrauchsleistung (Web)** — live electrical consumption
    power with performance/system mode, battery flag and the production flow
    temperature as attributes.
  - **Wärmepumpen-Umgebungsleistung (Web)** — source-side power with the
    environment source and inlet temperature as attributes.
  - **Heizstab (Web)** — binary sensor for the heating-rod state.
  - **Netzleistung (Web)** / **PV-Leistung (Web)** — the energy-flow widget's
    grid and PV power (on the PV subdevice when the device hierarchy is
    enabled; the `house` channel that firmware `T_NAV10_20.24-1580` removed
    is exposed as an attribute when an older firmware still delivers it).
  - **Wettervorhersage (Web)** — the controller's own forecast (myiDM
    service): today's temperature as the state, today plus six forecast days
    with min/max temperature, cloud cover, rain probability, sunshine
    seconds, weather symbol and wind as attributes.
  - **iON-Optimierung aktiv (Web)** — diagnostic binary sensor for IDM's
    cloud energy optimization, with the enable setting and subscription
    status as attributes.

  All entities report unavailable until their frame has landed instead of
  being absent until the next reload. Strictly read-only; the `ion/save`
  write side is deliberately not wrapped.
- **`web_only` becomes controllable through the local web interface**
  (WebSocket-first roadmap, Phase 4). Every write is validated against the
  device's own declarations before anything is sent, mirroring the register
  write safety; rejected writes raise instead of silently failing. Writes
  reuse the authorized web session of the poll loop and read the state back
  after every write, like the official web UI. Payload and response frames
  were capture-confirmed (2026-09-28), and each slice was live-validated on
  the maintainer's plant with a reversible round trip:
  - **Betriebsart (Web)** select: reads the current mode and the
    controller's own selectable values from the `home/overview` tile and
    writes through `home/save` — same numbering as the Modbus `system_mode`
    register (validated round trip: automatic → hot-water-only →
    automatic).
  - **Störungen quittieren**: the acknowledge button and the
    `acknowledge_errors` service route through `notification/save`; the
    `set_system_mode` service transparently uses the web path for
    `web_only` entries.
  - **Warmwasser-Solltemperatur (Web)** number: bounds, step and the current
    value come from the device's own declared parameter definition (setting
    13256 / FW030 — 30–60 °C in 0.5 steps on the confirmed firmware; round
    trip 48 → 49 → 48 °C).
  - **Heizkreis X Raumsolltemperatur (Web)** number and **Heizkreis X
    Betriebsart (Web)** select for every heating circuit the plant itself
    lists: the normal room setpoint (parameter `HK<x>04`) and the circuit
    mode (parameter `HK<x>01`, the device's own chooselist mapped through
    the same mode slugs as the Modbus entity); one
    `system.heatingcircuit/detail` frame per circuit feeds the state (mode,
    setpoint, room temperature, pump). Round trip on circuit A:
    21.5 → 21.6 → 21.5 °C; the `heatingcircuitSave` response envelope was
    confirmed frame by frame.

  Every other connection mode keeps writing through Modbus exactly as before.
- **Web-first operation for Navigator 10** (WebSocket-first roadmap). The
  `web_only` mode grows from an emergency view into a real operating mode —
  as much of the plant as the web interface can deliver runs without any
  Modbus connection (no proxy sharing; writes use the validated web path
  above):
  - **Web poll interval down to 10 seconds** (was 30): adjustable in the
    initial setup, the web-only step and *Configure* — the controller's own
    web UI polls at a comparable rate.
  - **Web register bridge**: the web snapshot is bridged into the
    register-named coordinator data (verified alias table: flow/return/
    outdoor/DHW temperatures, compressor status, per-circuit flow and room
    temperatures, per-circuit flow setpoints from the heating-circuit
    detail, the hot-water setpoint). Register-keyed consumers keep working:
    **calculated sensors** (heat-pump spread, hot-water deviation,
    per-circuit flow deviation) evaluate from web values alone.
  - **KNX bridge in web-only mode**: serves register-named values from the
    bridged snapshot onto the bus (publishing and read-responses).

  The register map is loaded metadata-only for name resolution — no register
  entities exist and nothing polls Modbus.
- **Climate and water-heater cards for `web_only`** and **KNX bus commands
  through the web path**:
  - **Heizkreis X (Web)** climate entity per circuit: current room
    temperature, target temperature and mode from the circuit detail frame;
    writes are the same range-validated web writes as the number/select
    entities (`HVACAction` from the pump state).
  - **Warmwasser (Web)** water-heater entity: tank top temperature and the
    hot-water setpoint (FW030), validated against the device's own range.
  - **KNX commands in `web_only`**: the coordinator routes register-named
    writes to the web path when no Modbus connection exists — system mode,
    hot-water setpoint, acknowledge, per-circuit mode and normal room
    setpoint (the everyday controls the bus actually sends). Registers
    without a web mapping are rejected as before. `async_write_register`
    gains this routing, so services benefit identically.
- **Navigator 1.0/1.7: the "Acknowledge errors" button now uses the official
  mechanism — coil c3000 (Störung quittieren) — instead of writing the
  undocumented holding register 1999.** The button resolves the acknowledge
  by name from the detected model's register map, so on a Navigator 2.0/10 it
  keeps writing h1999 (FC16) exactly as before, while a 1.0/1.7 sends an FC05
  single-coil write to c3000. Nothing changes for existing 2.0/10 setups.
- The transport (`modbus-connection`/tmodbus) speaks the two additional
  Modbus function codes FC01 (read coils) and FC05 (write single coil)
  through the optional `IdmCoilTransportExtension` of idm-heatpump-api. Coil
  reads run through the same batching, retry and unsupported-register
  quarantine machinery as word reads, and the register reference (wiki
  *Modbus Register*) lists the coil block.
- **Navigator 1.0/1.7: the Vorrangladung anfordern button**
  (`dhw_priority_charge`, coil c3003 via FC05, exactly like the acknowledge
  button on c3000): the 1.x hot-water priority-charge request. It writes ON
  exactly once - no switch is offered by design, because a switch would also
  write 0, which a momentary command bit must never receive. Manual use only:
  the official table puts the coil block under the EEPROM note (max. 300 000
  write cycles per register), so it must not be driven by a schedule or a
  timed automation. The operating state of the three functions remains
  visible through the Wärmepumpen Betriebsart sensor (input register 1501).
- **Error codes become readable German text.** The `internal_message` sensor
  now decodes codes that are not in the hand-collected table through the
  packaged vendor database: 343 of the 366 codes in the register's 020–999
  range carry texts, up from 89. The established wording of the hand-collected
  codes is unchanged; a database exact text replaces the generic range labels
  (code 150 now reads "Verdampferaustritt 1 Kurzschluss" instead of the
  generic "Fuehlerstoerung").
- **Both error sensors expose the vendor's remediation texts as attributes** —
  `warning`, and where shipped `user_description` and `service_description`:
  the same texts the installer sees in the service tool.
- **Navigator 1.0/1.7: the `error_number` (*Störungsnummer*) register is
  decoded the same way** — state "NNN - text" (for example "022 - Niederdruck
  K1"), attributes `error_code`/`error_text` plus the remediation texts;
  codes outside the database (including 0 = no error) keep the plain numeric
  value. The numbering is assumed to match the shared controller database:
  the 2.0/10/Pro message range was validated one-to-one against it, the 1.x
  family was not — please report a mismatching text as an issue.
- **KNX bridge setup now points at the ETS import.** The KNX step of the
  initial setup and of *Configure* closes with the instruction that ETS
  only knows the group addresses after an import: generate the import file
  for the configured base address with the KNX group address generator on
  the documentation website and import it in ETS under
  *Group Addresses → Import Group Addresses*. The base-address field links
  the generator as well, in German and English, and the bridge's start log
  mentions its URL.

### Changed

- **The connection entities track live web liveness** and every transport
  transition is logged at INFO level: the connection-mode sensor follows the
  last web refresh, and one log line per change
  (`IDM connection state changed: …`) answers "since when does the web path
  not answer" without log spam.

### Deprecated

- **The GitHub wiki is deprecated.** The documentation lives on the project
  website at <https://xerolux.github.io/idm-heatpump-hass/docs/>. Every wiki
  page has been replaced by a redirect note pointing to its new address, and
  the `wiki-sync` workflow that mirrored `docs/wiki/` into the wiki has been
  removed — the website is the single documentation surface.

### Removed

- **The three Navigator 1.0/1.7 demand-coil binary sensors are gone; c3003
  becomes the Vorrangladung button.** Real 1.7 hardware (issue #319) showed
  that the Anforderung coils are momentary command bits, not status signals:
  the controller executes a request the moment the bit is set and the bit
  immediately falls back to 0, so the sensors added noise and one pointless
  coil poll per update without ever being able to turn on. The exclusion is
  name-based inside the integration, so it also covers older
  idm-heatpump-api releases that still model the coils read-only.
- **Wärmepumpenmodell (Web) is no longer an entity of its own.** Navigator 10
  firmware 20.24-1580 (installed from 2026-09-29) removed the model row from
  the controller's sensor page, and no other accessible web frame reports the
  model - live-verified against the controller: the entity could never gain a
  value on current firmware and only sat as unavailable noise in the
  diagnostics card. Where a firmware still delivers the row (Navigator 2.0
  web, older Navigator 10 firmware), the value now appears as the
  `heatpump_model` attribute of the *Navigator version (Web)* sensor. The
  register-analysis wiki documents the firmware change on the sensor page.

### Fixed

- **Störungen quittieren failed on healthy installations** with
  `error_acknowledge_unavailable`: the coordinator's register name index is
  built from entity descriptions, and the write-only acknowledge register
  carries no entity - so the strict map check (issue #319, 0.19.0-b8)
  rejected it although the model's own map contains it. `get_register` now
  falls back to the API's model-gated register map when the family is
  known (the Navigator 1.0/1.7 map still shadows the name with its coil
  c3000); without a known model the lookup stays strict. Live-verified on
  a Navigator 10 where every acknowledge call failed after each reload.
- **Navigator 1.0/1.7 acknowledge no longer targets an undocumented
  register.** Previously the generic acknowledge button fell back to holding
  register 1999 when the (then read-only) 1.x map had no acknowledge —
  1999 is the Navigator 2.0/10 mechanism and is not documented for the 1.x
  family. With the coil block mapped, the fallback path is no longer reached
  on a detected 1.0/1.7. idm-heatpump-api 2.5.0 also fixed `get_register()`
  resolving `error_acknowledge` through the legacy CORE short-circuit even
  for a detected Navigator 1.7.
- **Single-poll zero readings on lifetime energy counters are suppressed.**
  A same-generation Navigator controller was observed answering one poll
  with `0.0` on a monotonic kWh counter and the correct lifetime value again
  on the next poll (kodebach/hacs-idm-heatpump#322). Home Assistant reads a
  `total_increasing` drop to zero as a meter reset, so `utility_meter` and
  long-term statistics book the entire lifetime counter as fresh
  consumption. The coordinator now holds the affected register unavailable
  for exactly one poll when a lifetime counter (`energy_heating`,
  `energy_dhw`, `energy_defrost`, `energy_cooling`, `energy_electric_heater`,
  `total_heat_energy`, and the web heat-quantity totals) drops from a
  positive value to zero between two consecutive polls. A genuine
  device-side reset therefore appears one poll cycle later; today's
  counters, which legitimately return to zero at day boundaries, are never
  suppressed. The diagnostics export counts the suppressed readings under
  `communication.transient_zero_suppressed`.
- **The vendor error-code database no longer loads on the event loop.**
  The first state write of an error-code entity read `error_codes.json`
  inside `extra_state_attributes`, which Home Assistant reports as a
  blocking I/O call in the loop (two warnings per restart: `read_text`
  and `open`). The database is now warmed once in an executor during
  setup, on both the Modbus and the web-only path, before any entity
  writes its first state; every later lookup hits the API's in-memory
  cache.
- **The recurring web model-conflict warning is logged once instead of on
  every web poll cycle** (#381). Plants whose Modbus probe reports a
  different Navigator family than the web supplement — for example a
  Navigator 2.0 Pro whose probe resolves to Navigator 10 — saw
  `Ignoring conflicting IDM web Navigator model …` in the Home Assistant log
  every scan interval. The warning is now emitted once per conflicting
  (web, Modbus) model pair; a changed pair is a new situation and warns
  again. The conflict itself remains visible in the diagnostics export
  (`model_conflict_summary`) and in the one-time web-variant-conflict
  warning.
- **Verbindungsmodus entity failed to add on Home Assistant 2026.8+**: the
  sensor declared enum options without the ENUM device class, which Home
  Assistant rejects (`Sensor ... is providing enum options, but is missing
  the enum device class`) - the entity failed to register and every
  coordinator update raised the same error. The options metadata is dropped;
  the states stay the plain, language-independent strings.

### Security

- **Sensitive-data guard**: every push (all branches) and every pull
  request is scanned for data that must never be committed — real IP
  addresses, PINs, myIDM ids, tokens, session ids, unknown e-mail addresses
  and non-public vendor hosts. `scripts/check_sensitive_data.py` uses
  generic rules with a reviewed allowlist for intentional fakes
  (`.github/sensitive-data-allowlist.txt`), runs as a required status check
  on `main` and is backed by unit tests. Real plant values that had slipped
  into fixtures over time were replaced with documentation values in the
  same sweep — the plant web PIN should be rotated once on the device.

### Notes

- Device-logic dependency: `idm-heatpump-api[web]==2.13.0`. The 2.13 line
  grew with this release: 2.5.0 maps the Navigator 1.0/1.7 coil block and
  the FC01/FC05 transport extension, 2.6.0 packages the vendor error-code
  database decoded from the Windows service tool ("IDM Smart Navigator"
  2.3.118, NAV10 protocol session of 2026-09-27 — see the wiki page
  *Navigator Protocol Analysis* for provenance and validation), 2.7.0
  parses the statistic/freshwater/status WebSocket controllers, 2.8.0
  through 2.10.0 carry the capture-confirmed WebSocket write envelopes,
  2.10.1 the web register bridge, 2.12.1 the system-controller frames, and
  2.13.0 models the coil block writable. Transport pins unchanged:
  `modbus-connection==4.12.3`, `tmodbus[async-serial]==0.6.2`.
- The DHW one-shot **boost stays off the web path**: the level-0 web
  interface of the confirmed firmware exposes the boost only as a weekly
  timetable type (`ttboost`), not as a one-shot action — writing a whole
  timetable string is deliberately out of scope for a write-safety first
  slice. The Modbus DHW boost continues to work on every Modbus mode.
- The error-database texts are German only; the vendor translation table
  ships no English for these enums.
- The documentation website carries an **interactive KNX group address
  generator** (`/docs/knx-generator/`, German mirror at `/docs/de/`): base
  address with live validation, compact/full/custom object-group selection,
  a preview, and the ETS-importable `.xml` plus `.csv` download — generated
  in the browser from the catalogue emitted at site-build time. A Node
  parity harness in the test suite keeps the website generator
  byte-identical with the command-line generator, and the KNX bridge and
  its catalogue are covered by tests at 100 % (defensive branches
  included).

## [0.19.0] - 2026-09-26

This release makes the **Navigator 1.0/1.7 a first-class citizen** and gives
**photovoltaics a face** — plus an honest AI adviser and a fully bilingual
documentation site. The 1.x family gains the complete official writable
holding table, a firmware-honest range guard, the per-register diagnostics
report, a working freshwater setpoint (a capture-verified float pair the
official table types wrong) and its own warm-water card. PV visibility
(issue #353) arrives as a derived surplus diagnostic, the Navigator 10's own
demand reason from its web interface and a dedicated *Photovoltaik* device
group. Everything stays 100 % local; no entity IDs change. The device-logic
dependency moves to `idm-heatpump-api[web]==2.4.3`.

### Added

- **PV surplus operation diagnostic (issue #353):** new derived binary sensor
  `calculated_pv_surplus_operation` (**PV-Überschussbetrieb**) that is `on`
  while the heat pump is running on signalled PV surplus. The Navigator
  controllers expose no internal PV-mode state register (the documented PV
  block 74–88 is GLT measurement inputs only), so the entity truthfully
  combines the two halves of the state: surplus is currently signalled to the
  controller (`pv_surplus` ≥ 0.05 kW **or** SG-Ready `smart_grid_status` =
  *Supergreen*) **and** the heat pump is drawing electrical power
  (`power_consumption_hp` ≥ 0.05 kW, falling back to `hp_operating_mode` ≠
  *Off* on installations without the Nav 10 power measurement). The entity is
  only created when at least one source per half exists on the detected
  installation, exposes thresholds and active sources as attributes, and joins
  the Analytics subdevice when device hierarchy is enabled. All candidate
  source registers stay polled while the entity is enabled, even when their
  own entities are disabled. Installations where the surplus is measured
  behind the heat pump feeder see `pv_surplus` collapse toward zero while
  charging; there the SG-Ready source keeps the diagnostic meaningful.
- **Device-reported demand reason from the Navigator 10 web interface
  (issue #353):** with the web supplement active on a Navigator 10, every web
  poll now also evaluates the WebSocket `home/detail` frame that feeds the
  controller's "Anforderungsgrund" display. Two new read-only entities:
  **Anforderungsgrund (Web)** (`web_demand_reason`) — the human-readable demand
  reason (*PV*, *Heizkreis A–G*, *Zeitprogramm*, *Frostschutz*, *Externer
  Eingang/Bus*, *ISC*, *ION*, *Mehrere Anforderungen*, *Keine Information*,
  *Aus*, …) with the raw `operationMode`/`info` widget values as attributes —
  and **PV-Anforderungsgrund (Web)** (`web_demand_reason_pv`) — a binary sensor
  that is `on` while the controller itself reports PV as its demand reason
  (bit 32 of the info bitmask, present in the heating and the domestic-hot-water
  reason table). The decode reproduces the web UI's priority order bit for bit.
  The read is strictly optional: any failure keeps the previous state and never
  breaks the web supplement. Navigator 2.0 (PHP-based web interface) keeps the
  derived Modbus entity as its only PV indicator.
- **PV subdevice group (issue #353):** with the device hierarchy enabled, the
  new *Photovoltaik* child device groups the PV GLT registers (`pv_surplus`,
  `pv_production`, `pv_target_value`), the SG-Ready signal `smart_grid_status`,
  the derived `calculated_pv_surplus_operation` diagnostic and the Navigator 10
  web entities `web_demand_reason` / `web_demand_reason_pv`. Without the
  hierarchy everything stays on the main device as before.
- **Solar thermal opt-out.** Plants without collectors no longer have to keep
  a dead *Solaranlage* device group: the new option *Read a solar thermal
  system* / *Solaranlage auslesen* (default on, in the expert options form and
  the guided flow) is the user's statement about the plant and outranks every
  detection source. Switched off, the solar registers leave the descriptions,
  the register map and the poll; the subdevice is no longer expected and is
  detached, and the stale-entity cleanup removes leftover solar entities on
  the next reload. Re-enabling restores the entities under their unchanged
  unique IDs.
- **Unused solar module suggestion.** When every solar register reports "not
  configured" for a full day, a fixable repair suggestion offers two ways
  forward: switch the solar thermal module off (those register polls stop and
  the empty *Solaranlage* group disappears after a reload) or keep it, which
  dismisses that round of the suggestion until a solar value actually
  reports. A live solar value resets the window and withdraws the suggestion.
- **Navigator 1.0/1.7: the complete official RW holding block.** The
  integration requires `idm-heatpump-api==2.4.0`, which maps the full
  FC03/FC06 parameter table 2000-2152 of the official iDM Modbus TCP
  document for Navigator 1.0/1.7 (ma_de_812049 Rev.1, 2016-06-13 — found
  during the research for issue #319 and confirmed value for value by a
  working FHEM configuration against a real 1.7). Navigator 1.0/1.7 plants
  gain:
  - the **system mode** select (Standby / Automatic / Hot Water / Hot
    Water Once),
  - **heating-circuit operating mode** selects for circuits A-G (Off /
    Time Program / Normal / ECO / Heating Only),
  - the **solar operating mode** select (Automatic / Domestic Water /
    Heat Storage / Domestic Water + Heat Storage / Heat Source / Pool),
  - **number entities** with the officially documented ranges for room
    setpoints (heating normal 15-30 / ECO 10-25, cooling 15-30), heating
    curves (0.1-3.5), heating limits (0-50), constant-flow and cooling
    flow setpoints, cooling limits (0-36), both bivalence points
    (-20..20), the external demand temperatures and the freshwater DHW
    setpoint (35-60).
  Every holding write is EEPROM-limited (300 000 cycles per register); the
  entities behave like the shared family's equivalents. The officially
  documented coils (3000-3003: acknowledge fault, heating/cooling/DHW
  demand) still need FC01/FC05 transport support and arrive later. Full
  register list in the wiki's *Modbus Register* reference.
- **Water heater entity on Navigator 1.0/1.7.** The setup falls back from
  `dhw_temp_top` to the 1.x map's tank temperature `dhw_temp`
  (Trinkwassererwärmertemperatur, address 1012), pairing it with the FW030
  float setpoint (2152–2153). Owners of the 1.x family now see the same
  warm-water card as the Navigator 2.0/10/Pro family — current temperature,
  target and the documented 35–60 °C range — instead of only the bare
  number entity. The entity-aware poll plan requests `dhw_temp` alongside
  the setpoint while the card is enabled; the DHW boost machinery stays
  gated on the shared family's sensors and remains fail-closed on 1.x.
- **The per-register read report** *(#364)* — the diagnostics export now
  carries a `register_read_report`: one row per register of your plant with
  address, type, documented range and a clear verdict — `ok`,
  `range_rejected`, `unsupported`, `device_error`, `not_polled`, and more.
  And with `idm-heatpump-api==2.4.2` underneath, every row keeps the
  evidence: **the last value even when it was rejected**, the raw 16-bit
  wire words, and *why* it was rejected (`below_min`, `above_max`,
  `not_in_enum`, …) plus a `batch_unsafe` flag. A register your firmware
  answers with garbage no longer just disappears — the export shows exactly
  *how* it is broken. A case like #364, where register 2152 reads a constant
  `0` while its neighbour 2153 quietly holds what looks like the other half
  of a 46.0 °C float, now explains itself. Privacy unchanged: the rows carry
  numbers and fixed status words, nothing else.
- **German wiki mirror (all 21 pages)** *(website)* — `docs/wiki/de/` holds one
  German file per English wiki page: same filename, same anchors rules,
  register tables keep IDM's German register names. The pages build publishes
  `/docs/de/…`, the client fetches the German markdown, and the German landing
  page links straight into the German docs. English pages carry `hreflang`
  alternates to their German counterparts and back.
- **Language lives in the URL** *(website)* — the EN/DE button navigates
  between `/docs/<slug>/` and `/docs/de/<slug>/` instead of toggling the
  interface language in place. A missing German page falls back to English
  content and shows the "Inhalt: Englisch" chip.

### Changed

- `calculated_pv_surplus_operation` sits on the new *Photovoltaik* group
  instead of the *iDM Analytics* subdevice. The entity was introduced and
  moved within this release's prereleases, so no stable installation ever saw
  the old placement. Entity unique IDs are unchanged.
- **Web demand reason now uses the public API method.** The WebSocket frame
  request, the demand-reason decode tables and the frame parsing moved into
  `idm-heatpump-api` 2.3.0 (`IdmNavigator10WebClient.read_home_detail()`,
  `IdmWebHomeDetail`, `decode_navigator10_demand_reason()`,
  `parse_navigator_home_response()`), documented in the API README, its wiki
  and the compatibility matrix. The integration keeps only the German
  presentation labels and the entities; the previous private frame seam is
  gone.
- **The web demand reason uses the display's wording.** The idle state of
  `web_demand_reason` reads *Keine Anforderung* — exactly what the
  controller's display and local web interface render for the idle widget —
  instead of the literal translation *Keine Information* of the API's
  `no_info` slug. All other reason labels were already derived from the web
  UI's own tables and stay unchanged.
- **The Navigator 10 web demand-reason entities appear immediately.**
  `web_demand_reason` and `web_demand_reason_pv` are created as soon as the
  nav10 web variant is known and report unavailable until the first
  `home/detail` frame lands, instead of being absent from the device until
  the next reload.
- **Development: real-Home-Assistant smoke tests close the last audit item
  (E1).** `tests_ha/` boots a genuine Home Assistant and walks one config
  entry through setup, reload and unload — including a no-leaked-tasks
  assertion — and CI runs it as the `smoke` job on every push and pull
  request. The 2026-09 code audit is now fully worked off. The integration
  also polices its own device groups: expected subdevices are reconciled on
  every reload.

### Fixed

- **Stale entities after a model switch are cleaned up (issue #319).** A
  Navigator 1.0/1.7 that was set up before its detection existed — or an
  entry whose model override moves it between register-map families — kept
  the entities of registers the resolved model does not carry: the water
  heater, the hot-water tank sensors, the DHW boost buttons and climates of
  vanished circuits or rooms stayed in the entity registry forever,
  unavailable on the device page and offered as "entity not found" by
  dashboard suggestions. After setup and after every reload the integration
  now removes register-backed entities whose registers no longer exist in
  the resolved model's map. The scope is deliberately narrow: derived, web,
  technician and diagnostic entities are never touched, entities whose
  registers exist in the current map always stay, and web-only entries
  (empty register map) are skipped because their entities may legitimately
  return with the next successful Modbus setup. Switching the model back
  recreates removed entities under their unchanged unique IDs.
- **Readings beyond the documented register range mark their entity
  unavailable (issue #364).** Rev.0-era Navigator 1.0/1.7 firmware is
  documented only up to status address 1501 and answers the newer status
  words — and possibly the youngest holding registers — with uninitialized
  memory instead of rejecting the address (observed on firmware N1.MLj:
  register 1502 returned random words every poll). With
  `idm-heatpump-api==2.4.1`, which declares the official MIN/MAX columns
  on every 1.x status word, such readings now take the entity offline
  instead of surfacing as values — including writable controls, whose
  readback is equally untrustworthy then (unlike the "unset" sentinel
  case, which keeps controls available, #172). The raw opt-in (*hide
  unused registers* off) shows the values unchanged, and registers
  without a documented range (like the fault number) keep reporting
  whatever the controller sends.
- **Freshwater DHW setpoint (FW030) works on Navigator 1.x (issue #364).**
  A raw capture on firmware N1.MLj proved that the Frischwasser-
  Solltemperatur is stored as an IEEE-754 float spanning 2152–2153, low
  word first — the pair (0, 0x4238) decodes to exactly 46.0 °C and follows
  the setpoint in both directions, changed on the controller or written
  over Modbus — while the official Rev.1 table types it as a single-byte
  value. `idm-heatpump-api` 2.4.3 maps the register as `FLOAT` with the
  documented 35–60 range unchanged. The „Warmwasser Sollwert" number stops
  being range-rejected at 0 and shows and sets the real setpoint again
  (verified by the reporter's diagnostics on the released version). The
  address after the pair (2154) times out on this firmware and stays
  unused.
- **Heating curve steps by 0.05, not 0.1 (issue #364).** The up/down arrows
  of „Heizkurve HK A" moved 0.1 per click, but the controller grid is 0.05
  — the reporting plant runs a curve of 0.35, off the old grid entirely.
  The step now travels the way device knowledge should: the library's
  `RegisterDef.step` hint (0.05 for all heating curves of both protocol
  families since API 2.4.3) feeds the number entity directly, and the
  integration's duplicate step table is gone. A step is a presentation
  hint — it never rounded writes — so every previously reachable value
  stays reachable.
- **Forwarding forms accept left-blank entity fields.** Optional entity
  fields no longer carry `default=""`: voluptuous validates a field's
  default even when the client omits the field, and Home Assistant's
  `EntitySelector` rejects `""` as an entity ID — so a GLT forwarding form
  with one blank field (room temperature for a circuit without a sensor,
  humidity before a sensor was chosen, storage or external-power keys
  without a source) could not be submitted at all on a real instance. An
  unset field is now simply absent from the validated input, and the step
  handlers keep treating a missing key as empty, so "left blank" keeps its
  documented meaning of "this circuit or key forwards nothing". A
  configured value still prefills its field as before. This unblocks
  configuring room-temperature forwarding for a subset of the heating
  circuits (for example only HK D) through the UI and the REST options
  flow.
- **The facts-only report explains itself** *(AI adviser)* — when the
  free-AI-text option is off, reports silently degraded to the plain
  measured-data fallback with no hint why. They now end with
  a line naming the exact option to enable, and the report metadata
  carries `fallback_reason: ai_text_disabled` instead of nothing.
- **Learning status no longer looks stuck** *(AI adviser)* — whenever the
  heat pump idled, the learning sensor showed `days: 0` / `mode: null`
  although data had been collected for days. It now distinguishes `idle`
  from `sparse_data` (`status_reason`), reports the **most advanced
  operating bin** (`best_bucket_*` attributes, e.g. "2 of 3 days in DHW
  from 10 °C") in the sensor, the facts and the report text — so sparse
  September weather across bins reads as progress, not as a defect.
- **German docs mode is now complete** *(website)* — every interface
  element switches cleanly: footer links, skip link, search placeholder
  and all screen-reader labels translate, and the browser-tab title
  reads "… | IDM Heatpump Dokumentation". The language button shows the
  language a click switches *to* (DE on the English page, EN in German
  mode), and switching to German explains itself with a short toast and a
  clearer content chip ("Inhalt: Englisch") stating that the interface is
  German while the technical wiki content stays English.

### Notes

- Device-logic dependency: `idm-heatpump-api[web]==2.4.3`. The 2.4.x line
  grew with this release: 2.4.0 maps the Navigator 1.0/1.7 holding block,
  2.4.1 declares the documented status-word ranges, 2.4.2 keeps per-register
  read outcomes (value, raw words, rejection reason) for diagnostics, and
  2.4.3 types FW030 as the captured float pair and hints the heating-curve
  step. The web `home/detail` decode arrived in 2.3.0.
- `modbus-connection==4.12.2` — upstream patch release; the release gate
  insists on current transport pins.
- `AGENTS.md` now codifies the mirror contract: English pages stay the source
  of truth, German mirrors travel in the same pull request. The language
  checker exempts `docs/wiki/de/`; the GitHub wiki stays English.
- Thanks, [@device111](https://github.com/device111): your register map and
  raw captures taught us more about Rev.0-era Navigator 1.7 firmware than
  any datasheet did (#364).

## [0.18.0] - 2026-09-20

This release ships two flagship feature sets on top of 0.17.1: the optional **Smart Energy & Comfort** package and the experimental **AI plant adviser** — plus a guided setup that replaces the long options form, and a long list of robustness fixes. Everything stays 100% local by default: no cloud, no tracking, and every automatic control remains off until you explicitly enable it. Entity IDs and the Home Assistant baseline are unchanged; the device-logic dependency moves to `idm-heatpump-api[web]==2.2.0`.

### Added

- **Experimental AI plant adviser (read-only, off by default).** Four report types — daily, weekly, health and efficiency — with a dedicated `iDM KI-Anlagenberater` device, report sensor, four request buttons, a response-capable `generate_ai_report` action for setups where the button platform is not loaded, and a one-click dashboard export with coverage, COP and storage cards. The default is a deterministic **measured-data report**: period energy and coverage, current temperatures, individual health-check states, previous-window comparison and learned COP baselines, with explicit labels wherever evidence is missing. No model request, no credentials and no cloud access are needed in this mode.
- **Optional free-form model explanations** behind a separate explicit opt-in, with strict privacy boundaries: local Ollama on your own LAN (literal private addresses only, up to five minutes of inference for larger models on integrated GPUs), an existing Home Assistant AI Task entity (reusing centrally managed models and credentials, fresh sessions, no HA control API), or explicitly consented OpenAI / Z.ai requests to fixed HTTPS endpoints with masked keys, a numerical fact allowlist, bounded output and persistent daily request reservations that survive restarts. Models receive no plant control tools, provider and budget usage stay visible in the report attributes, and every explanation passes a numeric-integrity guard that discards prose with numbers the facts cannot support.
- **Local statistical learning** (opt-in): daily energy aggregates separated by operating mode and five-degree outdoor temperature bins, kept for up to a year inside a configurable 5–200 MiB storage budget. No model training, no downloads.
- **Adviser transparency attributes**: the report sensor exposes the schedule as `next_run` and a readable `next_run_utc`, and `cloud_budget_available_today` shows when a rolled reservation day is available again; the learning-status sensor and the reports show live progress — matching-bin days and hours against the required thresholds, and mode-independent totals so progress stays visible while the plant idles. The persisted next-run deadline restores on numeric interval equality.
- **Scheduled reports** with a restart-safe next-run deadline (1–168 hours, first run one interval after activation, missed runs skipped without catch-up storms), persistent results for all four report types across restarts, and optional localized health notifications naming the flagged checks in readable words.
- **Smart Energy & Comfort package (opt-in Smart profile).** Persistent electrical and thermal energy totals with daily/monthly statistics, COP, estimated cost and CO₂, and PV self-consumption — invalid readings and long polling gaps are excluded. A read-only Health Monitor watches communication, compressor cycling, current COP, domestic-hot-water target and temperature plausibility, and adds conservative hints for repeated alarm transitions and shortening compressor cycles.
- **Read-only comfort advice**: heating-curve and six-hour weather-preheat recommendations from actual hourly Home Assistant weather forecasts, plus accumulated cost estimates from a dynamic electricity price entity.
- **Comfort scheduling and PV-surplus domestic-hot-water boost** (both writing features): up to 16 non-overlapping daily comfort windows per heating circuit with restart recovery and manual-override protection, and a fail-closed PV-surplus boost with cooldown — each requires explicit exclusive-controller confirmation and stays disabled by default.
- **External power forwarding** from Home Assistant PV, household, battery and surplus sensors to the heat pump's existing GLT registers, off until configured.
- **Bounded installer report** in the downloaded diagnostics: runtime versions including Home Assistant Core and Python, communication counters, operating history, selected readings and current health checks — never credentials and never write actions.

### Changed

- **Guided setup**: the long options form is replaced by a guided Standard, Advanced or Expert flow. Every depth offers all functions and then asks only the relevant follow-up questions; Reconfigure can switch depth or adjust one function without revisiting unrelated settings, and hidden expert values and disabled sensor mappings are retained.
- Both READMEs, the wiki and the GitHub Pages site present the new features with overview graphics, an example measured-data report and a dedicated landing-page card for the AI adviser.
- Optional Health, Comfort and Analytics entities sit on their own logical feature devices when device grouping is enabled, with runtime-version and communication sensors on the existing Diagnostics device; feature devices are precreated so a reload moves already registered entities into the right groups, and disabled features are cleaned from the registry on reconfigure — re-enabling recreates the same entity IDs.
- The entity-aware polling plan keeps the registers that energy statistics and active comfort schedules need even when their raw entities are disabled, and withdraws that demand on shutdown.
- The adviser runs its collection and scheduling on the config entry: disabling or removing the report sensor entity no longer stops history collection, learning or the schedule, and storage serialization cost was halved for large budgets.

### Fixed

- Run the weather preheat advisory's forecast poll as a background task: the foreground loop never finishes, so Home Assistant's startup wrap-up waited on it and logged a bootstrap timeout plus a "something is blocking startup" warning on every restart. The forecast fetch is bounded to 30 seconds so a hanging weather provider cannot stall the advisory, and the poll loop survives unexpected failures instead of dying silently.
- Numerically inconsistent model prose is replaced by a clearly labelled measured-data report instead of being shown beside a warning; percentages are checked against percentage facts only, and unreviewed reports saved by older versions are migrated to measurement-only reports while preserving their facts and timestamps.
- The cloud budget fails closed on malformed storage, and a backward clock adjustment can no longer reset the daily request count.
- The scheduled-report loop survives unexpected failures instead of dying silently, and entry teardown no longer re-raises a dead task's exception during unload.
- PV-surplus boost cooldown now begins after an actual boost, so the first eligible evaluation can start after a Home Assistant restart; the battery-SOC read sentinel `-1` is rejected before any GLT write and never forwarded.
- Comfort schedules evaluate in Home Assistant's configured timezone, reject timezone offsets in local windows, and ignore non-finite, boolean and unused setpoints before recording a restore value or writing.
- The energy manager fails closed when an explicitly selected PV surplus sensor is unavailable, rejects negative production and house-consumption inputs, and keeps its loop alive after a transient evaluation failure; today's estimated PV self-consumption resets at the local day boundary while lifetime and monthly totals are preserved correctly.
- Rapid external-power source updates remain coalesced and cancellable when an older debounce task finishes.
- Daily and monthly electrical, thermal and PV self-consumption totals use `total_increasing`, fixing the Home Assistant `energy` device-class warning.
- The Health Monitor can be enabled without selecting an unrelated dynamic price sensor, weather entity or comfort window, and these optional inputs can be cleared on reconfigure.

### Notes

- Automatic heat-pump writes (comfort scheduler, PV-surplus boost) remain opt-in; they have not been validated with physical writes on every installation — leave them disabled unless their ownership and behavior are verified for your plant. Read-only live validation on a Navigator 10 (21 polls, zero failures) is documented in the audit report.
- The AI adviser is experimental: it explains measurements and uncertainty, it does not diagnose faults, guarantee savings or execute actions. Energy totals start accumulating at installation; earlier consumption is not reconstructed.
- Runtime dependency: `idm-heatpump-api[web]==2.2.0` adds optional register step metadata (heating curves in 0.1, zone room setpoints in 0.5 °C steps); `modbus-connection==4.12.1` and `tmodbus[async-serial]==0.6.2` remain the current releases. The Home Assistant baseline and entity IDs are unchanged. Update through HACS and restart Home Assistant.

## [0.17.1] - 2026-09-14

### Fixed

- Update the tested runtime dependencies to `idm-heatpump-api[web]==2.1.2`,
  `modbus-connection==4.12.1` and `tmodbus[async-serial]==0.6.2`.
- Repair dependency updates blocked by historical version mentions. Release
  validation now always rejects stale runtime pins; the bypass input is removed.
- Stop Navigator variant fallback after a successful Navigator 10 WebSocket
  authorization, even when the first setting read fails. Preserve the original
  response/transport error instead of probing Navigator 2.0 and reporting an
  unrelated rejected PIN (#325). Cached clients also retain their known protocol
  when rebuilt.
- Update the API to include skipping explicitly inaccessible optional settings
  while retaining the other sections, and stricter NAV2 login-form detection.
  This restores web reads on Navigator 10 firmware lacking setting ID 13259.

Update through HACS and restart Home Assistant. If local web access was disabled
as a workaround, enable it again with the existing local-network PIN.

## [0.17.0] - 2026-09-13

The headline: heat pumps with a **Navigator 1.0/1.7** controller are supported
now — a fourth protocol family, detected automatically and served its own
register map from the official 1.x documentation. The rest of the release is
the September code audit (`docs/dev/code-audit-2026-09.md`): eight bugs that
were silently wrong behaviour on real installations, hardening around setup,
polling and the local web client, and the automation that now keeps this
integration's dependency pins current on its own. The runtime pair moved with
it: `idm-heatpump-api` 2.0.0 → **2.1.1** — it owns the 1.7 register map, the
detection signature and the write rules — and `modbus-connection`
4.10.0 → 4.11.1; `tmodbus` stays at 0.6.2.

No configuration migration is required. Navigator 2.0 / 10 / Pro installations
keep their register map and entities; the 1.7 code paths only activate when a
1.7 controller is detected or explicitly selected. For rollback, reinstall
`v0.16.2` through HACS and restart Home Assistant.

### Added

- **Navigator 1.0/1.7 support.** A 1.x controller is recognized by its response
  shape — the low input block answers while the shared-family addresses are
  rejected with Modbus Illegal Data Address — and gets its own map from the
  official 1.x register table: 44 sensor values (outdoor, flow, DHW, solar and
  ISC temperatures, humidity, thermal power, cumulative energy meters) and 25
  status words (fault number, operating mode, heating-circuit and compressor
  statuses, pump statuses, cascade / solar / smart-grid / ISC modes). Updated
  1.x firmware additionally carries the PV supplement: `PV surplus`,
  `Electric heater power`, `PV production` and `House consumption` accept the
  same writes as on Navigator 2.0 / 10, plus a read-only heat-pump power
  consumption sensor. Older 1.x firmware keeps the pure read-only map. Every
  1.7 register has an English and a German entity name; the wiki register
  reference documents the separate 1.x table.
- **A `Navigator 1.7` model override**, for controllers whose firmware answers
  shared-family addresses with sentinels instead of rejecting them — the one
  shape the automatic signature cannot catch.

### Fixed

The audit's eight bugs, in the order a user would have met them:

- **A poll no longer outlives its config entry.** The shutdown flag stayed
  unset, the refresh timer stayed armed, and a poll scheduled before unload ran
  against a disconnected client — raising connectivity repair issues for an
  entry that no longer existed, next to the coordinator a reload had just
  created.
- **A failed setup no longer leaves live entities behind.** When anything
  after the platform forward raised, the entry was marked failed while its
  eight platforms kept polling a closed client. Setup now unwinds what it had
  brought up — platforms, background tasks, the KNX bridge, the coordinator —
  before re-raising, and retries are scheduled again.
- **A second heat pump behind one Modbus gateway can be added again.** The
  duplicate check compared the host alone, so a second Navigator differing
  only in port or unit ID was rejected as already configured. A heat pump is
  now identified the way the transport identifies it: host, port and unit ID.
- **Forwarded temperatures are converted to degrees Celsius.** A room sensor
  in °F reported 68 — and 68 °C is a plausible register value, so nothing
  caught it and the controller stopped heating that circuit, finding the room
  more than 40 K too warm. Fahrenheit and Kelvin are converted now; a source
  reporting some other quantity is refused with one warning instead of being
  written every cycle. Humidity forwarding rejects non-percentage sources the
  same way.
- **Sentinel readings no longer reach a temperature state.** A heating circuit
  without a physical room sensor published the register's unused sentinel as a
  room temperature, and a NaN reading rendered as `nan` on the thermostat
  card. Climate and water heater now report no value while the circuit stays
  available and usable.
- **A heating circuit reports its own state, not the plant's.** With one
  circuit heating, every other circuit's thermostat card also showed
  "heating" — and during a hot water charge all of them did. Each circuit now
  uses its own active-mode register, falling back to the plant status only
  where a controller does not answer it.
- **An undocumented enum value no longer invents a state.** A value outside
  the documented options became the literal string `Unbekannt (<value>)`,
  which an `enum` device class rejects on every update. Such a sensor now
  reports no value, keeps the raw number in a `raw_value` attribute for bug
  reports, and logs the value once.
- **An unsupported register is reported again — as information, not as an
  alarm.** Since 0.16.0 the API answers `Illegal Data Address` inside its
  batch reader, so the integration's discovery path was unreachable and an
  entity that went permanently unavailable left nothing in a default
  installation's log to explain it. The register is now named in one log line
  — address included, "no action needed" stated — and the full list stays in
  the diagnostics download. Deliberately *not* a repair card: a controller
  without `firmware_version` at 4120 is a configuration, not a defect.

Two model-detection consistency bugs that beta testing surfaced:

- **The persisted Navigator model matches what setup actually used.** With the
  Modbus probe, the stored detection and a confirmed web detection all
  disagreeing, setup could run Navigator 10 while saving Navigator 2.0 for the
  next reload. Stored and confirmed-web evidence now agree with the map that
  was served.
- **Cached client model info from another family is ignored** after an
  inconclusive probe, so a model selected from stored or web detection
  receives the matching register map instead of the stale one.

And the hardening items:

- **The domestic hot water boost stops fighting the write pacing.** The
  controller echoes the previous value for a poll or two after a write, and
  both write guards correctly refuse to rewrite in that window — so the boost
  flipped to `enforcement_failed` and logged a warning every ten seconds.
  Write pacing now counts as "not yet": no status change, no store write, one
  debug line. A real refusal is still reported exactly as before.
- **The web supplement backs off, and stops retrying a refused PIN.** A
  Navigator that was switched off was probed every 30 seconds forever, each
  probe paying both protocol variants' connect timeouts. Repeated failures
  now back off up to ten times the interval; a rejected PIN stops the loop
  entirely, because retrying is how the integration would cause the login
  lockout it then reports. Every web read is bounded (15 s polling, 8 s
  setup), so a controller that accepts the connection and then goes quiet can
  no longer hold up entity creation.
- **The KNX bridge no longer loses objects to entity-aware polling.** Polling
  is narrowed to what enabled entities need, and the bridge owns none — so
  every object whose entity the user had disabled silently stopped being
  served, on the configuration the wiki recommends. Consumers can now declare
  the registers they need; the bridge declares its own on start and withdraws
  them on stop, and the poll plan honours it. Exports use the same rule and no
  longer shrink with the entity selection.
- **Service calls are validated again.** Services were registered without
  schemas, so anything a caller sent reached the handler while `services.yaml`
  promised fields nothing enforced. Each service now carries a schema; a test
  compares it against the documentation so a new documented field cannot be
  rejected. The DHW boost actions are registered with the domain and survive
  the last entry unloading.
- **Write confirmations are no longer delayed by polling jitter.** Jitter sat
  at the top of every update, so the confirmation refresh issued half a
  second after a write could wait up to 6.5 s before showing the confirmed
  value. Jitter now applies only to scheduled polls, which is what it exists
  for.
- **The polling plan ignores other integrations' entity removals.** A `remove`
  event had no registry entry left to match, so any integration deleting any
  entity triggered a full re-plan of this entry's registry. Removals are now
  matched against the entity IDs the last plan saw.
- **The DHW boost reports its errors in English**, as the language contract
  requires; the translation keys Home Assistant displays are unchanged.

### Changed

- **Runtime pins.** `idm-heatpump-api[web]` 2.0.0 → 2.1.1: the 1.7 register
  map, the detection signature, the 1.7 write rules, and compressor-status
  naming aligned with the shared family. `modbus-connection` 4.10.0 → 4.11.1;
  `tmodbus[async-serial]` stays at 0.6.2.
- **Model detection is a pure function.** The roughly 250 lines of
  `async_setup_entry` that reconciled the Modbus probe, the stored detection,
  the web supplement and the manual override — while also doing I/O — moved
  to `model_resolution.py`. The decision that picks every register an
  installation polls is now a table-driven function at 100 % test coverage.
  Behaviour is unchanged, including a documented ordering quirk.
- **The coordinator has a public surface.** Seven modules reached into its
  private attributes; the polling plan even set its counters by hand. The
  coordinator now exposes `active_registers`, `poll_statistics`, `alias_map`,
  `device_info()` and friends, and keeps its own invariants when they change.
- **One translated-write contract for all platforms.** `number`, `select`,
  `switch`, both climate entities and the water heater each carried their own
  copy of the same try/except; they now share one helper that cannot drift.
- **Dependency updates reach `main` on their own.** One pipeline re-pins every
  exact runtime requirement — `idm-heatpump-api` included — regenerates the
  documents derived from those libraries, runs the full quality gate at the
  minimum supported Home Assistant, and merges itself. A major bump is
  validated and held for review instead. Dependabot's Actions updates arrive
  grouped weekly and merge once green.
- **The test suite runs in a third of the time** (roughly 33 s to 10 s), the
  compatibility branches for API versions the manifest cannot resolve are
  gone, and comments and docstrings are English throughout the integration —
  German stays where it is the product: display names and `de` translations.

### Notes

- A test-collection bug left over from the beta cycle is fixed with it:
  `tests/conftest.py` imported `voluptuous` unconditionally, which broke
  collection in environments without Home Assistant installed (the API
  repository's contract CI).
- From this release on the changelog is kept version-to-version: prerelease
  sections are folded into the stable section at the cut, individual betas
  are not listed separately, and nothing is dropped in the fold. The full
  per-beta history remains in git and in the GitHub releases of
  `v0.17.0-beta.1` through `beta.4`.

## [0.16.2] - 2026-08-28

Patch release for one defect in the KNX bridge, found during a live review
of a `0.16.1` installation. No register or entity change.

### Fixed

- **KNX group address collisions between overrides and derived addresses.**
  `validate_overrides` only rejected an address assigned to two overrides; an
  override claiming the derived address (`base + object number`) of another
  served object slipped through, and the bridge silently routed that group
  address to just one of the two registers. `resolve_group_addresses` now
  refuses any address claimed twice, the KNX options step rejects such a
  configuration before it is saved, and a bridge that still cannot resolve its
  addresses logs the underlying reason instead of blaming the base address.

### Dependencies

- `tmodbus[async-serial]` re-pinned from `0.6.1` to `0.6.2` (newest stable on
  PyPI at release time; `modbus-connection==4.10.0` and
  `idm-heatpump-api[web]==2.0.0` are unchanged). The release workflow refuses
  stale pins, and `0.6.2` appeared between the `0.16.1` release and this one.

## [0.16.1] - 2026-08-28

Patch release for one regression in `0.16.0`, reported from a live Home
Assistant log. No register, entity, KNX or dependency change.

### Fixed

- **The integration closed a Home Assistant aiohttp session.** With the local
  web supplement enabled against an **IP address**, every web client was built
  on a session from `async_create_clientsession()` and then closed that session
  when the client went away, which Home Assistant logs as
  *"Detected that custom integration 'idm_heatpump' closes the Home Assistant
  aiohttp session at custom_components/idm_heatpump/web_data.py, line 337"*.
  Home Assistant wraps `close()` on every session its helpers hand out,
  because the connector underneath belongs to Home Assistant and is shared with
  every other integration. The session is now released with `detach()` — the
  same call Home Assistant's own shutdown handler makes — so nothing reaches
  into the shared connector.

  The regression came in with `0.16.0-rc.4`, which moved the web clients onto
  Home Assistant's session helpers for quality-scale rule `inject-websession`
  but kept the close from the integration-owned session it replaced. A
  hostname was never affected: it borrows the shared session and the
  integration never released it. Only an IP host reached the closing path,
  which is why it took a live installation to surface.

- **A rebuilt web client no longer leaves its session behind.** The per-IP
  session is now created with `auto_cleanup=False`. Home Assistant's automatic
  cleanup pins each session in an `EVENT_HOMEASSISTANT_CLOSE` listener until it
  stops whenever the session is created outside config-entry setup — which is
  exactly what a poll does, and the coordinator rebuilds the web client after
  every failed poll. The integration releases each session with its client
  instead, on pool invalidation and on `async_shutdown`.

### Notes

- Only Home Assistant's log noise and that slow session accumulation are
  affected. Polling, entity state, writes, the KNX bridge and the Modbus path
  behave exactly as in `0.16.0`, and the runtime pins are unchanged:
  `idm-heatpump-api[web]==2.0.0`, `modbus-connection==4.10.0`,
  `tmodbus[async-serial]==0.6.1`.
- Two other warnings in the same report come from `solaredge_modbus_multi`
  (deprecated `via_device`) and `spook` (`device_registry.devices` as a
  mapping), and a third from Home Assistant's own `google_assistant`
  (`WaterHeaterStateAttribute.TEMPERATURE`). None of them is this integration;
  `0.16.0` already migrated to `via_device_id` and child devices.

## [0.16.0] - 2026-08-28

First stable release of the `0.16.0` line, closing the candidates
`0.16.0-beta.1` through `0.16.0-rc.6`. Nothing changed in the code since
`0.16.0-rc.6`: this tag promotes that exact runtime to stable and collects
everything the line brought into one set of notes.

> ### 🚌 Headline: KNX without the IDM gateway module *(experimental)*
>
> The integration can now serve the **IDM KNX communication objects** itself —
> the same object numbers, datapoint types and read/write directions as IDM's
> own ETS example project — from the Modbus values it already reads. The
> **Weinzierl `KNX IP BAOS 774` module IDM sells for the Navigator is no longer
> needed** to get the heat pump onto a KNX bus.
>
> **654 objects**, one base group address. System, heat pump, hot water,
> heating circuits A–G, zone modules 1–10 with up to eight rooms, building
> management inputs, heat quantities, solar, ISC, cascade, booster, PV and
> battery. With the default `8/0/0` the whole catalogue fits inside one main
> group (`8/0/1` … `8/3/231`); a project whose addresses are already taken
> lists the exceptions as `register = address` lines.
>
> **The bridge brings no KNX stack of its own.** It drives the Home Assistant
> `knx` integration, so IP tunnelling, IP routing and **KNX Secure** are
> configured there, exactly as for every other KNX device. Without the `knx`
> integration the bridge stays idle and raises a repair issue.
>
> **It is opt-in and off by default.** Turn it on under **Settings → Devices &
> Services → IDM Heatpump → Configure → KNX bridge**. An installation that does
> not enable it behaves exactly as it did before.
>
> **It is still marked experimental, and the label is meant literally.** The
> catalogue, address derivation, direction handling, echo suppression, read
> answers and the command queue are covered by unit tests, and the bridge has
> been exercised on a live Home Assistant with an active KNX tunnelling
> interface in receive-only mode. What remains unverified is the physical bus:
> no telegram from this bridge has been decoded by a real KNX device, the
> datapoint types come from IDM's example project rather than from measurement,
> and the bus load of a first full export has not been observed on a physical
> line. Try it and report what you see.
>
> Full guide: **[KNX Bridge](https://xerolux.github.io/idm-heatpump-hass/docs/#/knx-bridge)**

> ## ⚠️ BREAKING CHANGE — read before updating to `0.16.x`
>
> **`0.16.0` removes pymodbus from the integration and requires
> `idm-heatpump-api` `2.0.0`.** `0.15.1` is the last release line that carries
> pymodbus; it stays pinned to `idm-heatpump-api` `1.0.3` and keeps working.
>
> - **There is no backwards compatibility layer.** `0.16.0` will not run
>   against API `1.x`, and `0.15.x` will not run against API `2.x`.
> - **Nothing on the wire changes.** Register addresses, datatypes, unique IDs,
>   entity IDs and the write path are identical. Entities, history, automations
>   and dashboards survive the update untouched — no reconfiguration, no
>   re-adding the integration.
> - **Home Assistant installs the new requirements on first start after the
>   update.** Give it a restart and one poll cycle before judging the result.
> - **Rolling back is a downgrade to `0.15.1`** through HACS, which restores the
>   API `1.0.3` pin. Do that if another component in the same environment still
>   requires the old dependency pair.

### Added

- **The experimental KNX bridge** described above, recreating IDM's ETS object
  list from the Modbus values the integration already reads. Objects whose
  register the connected controller does not expose are skipped, and read-only
  objects never accept a write from the bus.
- **The bridge answers read requests.** A KNX device that asks for a value —
  a push-button refreshing its display after a restart, a visualisation coming
  back up — sends a `GroupValueRead`, and the bridge replies with the value the
  heat pump currently reads. New option **Answer read requests**, on by default.
  The reply bypasses the paced send queue, because a read request is answered
  now or not usefully at all. Write-only objects and values the controller
  reports as unused are not answered, and a `GroupValueResponse` from another
  device is never written into the heat pump.
- **New action `idm_heatpump.export_knx_group_addresses`** answers with the
  object table for the connected controller — object number, group address,
  datapoint type, direction and unit. It calculates only and never sends on the
  bus.
- **ETS group address files.** `scripts/generate_knx_group_addresses.py` writes
  an ETS 6 group address import (native `GroupAddress-Export` XML) plus a CSV
  reference carrying object number, register and direction, so several hundred
  addresses do not have to be typed by hand. It takes a base address, a profile,
  or an explicit group or register selection. Two generated examples ship in
  `docs/examples/knx/`: a curated 43-address subset of what a display
  realistically shows plus the values KNX can feed back into the heat pump, and
  the full 654. Names come from the integration's own name table, so an address
  reads in ETS the way the matching entity reads in Home Assistant.
- **Loop and bus-load guards.** Outgoing telegrams are paced at roughly 20 per
  second so a first full export does not saturate a line other devices share, a
  numeric value is only sent again once it moved past the configured tolerance,
  and a telegram that merely echoes what the bridge just published is not
  written back into the controller.
- **`entity_names.py`** with the translation-key rules and the canonical English
  names, plus `scripts/generate_entity_translations.py`, which generates the
  `entity` blocks of `strings.json` and the `en`/`de` translations from it.
- **Coverage gates in continuous integration**: the suite must stay above 95 %
  (quality-scale rule `test-coverage`) and `config_flow.py` at 100 %
  (`config-flow-test-coverage`). Both are met, including the config flow's
  web-only fallback and every connection failure mode.
- **A Home Assistant `2026.9` leg in continuous integration**, so its
  device-registry deprecations and API removals surface here before users meet
  them.
- **`tests/test_entity_translations.py`**: an entity of the largest possible
  plant (7 heating circuits, 10 zone modules with 8 rooms, cascade, web
  supplement) without a translated name — or with a name template whose
  placeholders the entity does not supply — now fails the build.

### Changed

- **`idm-heatpump-api[web]` is pinned to `2.0.0` and pymodbus is gone from the
  manifest.** The integration has spoken Modbus TCP through
  `modbus-connection`/tmodbus since `0.15.0`, but it still had to ship pymodbus
  because `idm-heatpump-api` rooted its public exception hierarchy in it. API
  `2.0.0` owns its errors, so the dependency goes. The transport now maps
  `modbus-connection` errors straight onto the library's own types
  (`IdmConnectionError`, `IdmTransportError`, `IdmDeviceError`,
  `IllegalAddressError`), and `coordinator.py` and `error_messages.py` catch
  those. See
  [idm-heatpump-api#85](https://github.com/Xerolux/idm-heatpump-api/issues/85).
- **The exact runtime is `idm-heatpump-api[web]==2.0.0`,
  `modbus-connection==4.10.0` and `tmodbus[async-serial]==0.6.1`**, all three
  the newest stable release on the Python Package Index at release time.
- **The Modbus exception code is read from the error, not parsed out of it.**
  `IdmDeviceError.exception_code` carries the code the controller answered with;
  the `exception_code=<N>` text match remains only as a fallback.
- **Entity names now come from the translation files.** Every entity — the ~190
  Modbus registers, the calculated and operating-analysis sensors, the
  technician codes and the local web supplement values — is named through a Home
  Assistant translation key instead of a hardcoded German name. An English Home
  Assistant now shows English entity names; a German one shows exactly the names
  it showed before. Heating circuits and zone rooms share one key each and
  receive the circuit letter or the zone/room index as a placeholder
  (`Heating circuit {circuit} flow temperature`). Existing entities keep their
  entity IDs and unique IDs: only the displayed name changes. An entity created
  *after* the switch derives its entity ID from the name in the configured
  language, as with every Home Assistant integration.
- **The enum option keys moved to the entity translation key of their
  register**: `circuit_mode` became `hc_mode` (select) and `hc_active_mode`
  (sensor), and `room_mode` became `zone_room_mode`. Option labels are
  unchanged.
- **Heating circuits, optional modules and rooms are child devices on Home
  Assistant `2026.9` and newer.** `via_device_id` describes *connectivity*, one
  device reached through another, while a child device describes *composition*,
  the logical parts of a single product. A heating circuit, a solar or cascade
  module and a room regulation are parts of the controller they belong to, so
  they register through `async_get_or_create_child`. A zone module keeps its
  `via_device_id` link: it is separate hardware wired to the controller, and a
  child device cannot be the parent of another child device. Nothing is renamed,
  moved or re-created in the process — Home Assistant converts a device whose
  identifiers already exist and preserves its device ID, verified end to end
  against a real `2026.9` device registry. A child device shows no manufacturer
  or model of its own, because Home Assistant does not allow a logical part to
  carry hardware metadata; the main device and the zone modules keep theirs.
- **Rapid KNX commands for the same register are coalesced** for a one-second
  quiet period, so a setpoint sequence such as `22.0 → 22.5 → 23.0` consumes one
  controller write and applies only `23.0`. When the general write cooldown or
  the API's EEPROM guard is still active, the newest value stays queued and is
  retried after the reported wait; a later telegram replaces the pending value
  instead of being rejected and lost. Invalid values, unsupported registers and
  communication failures are reported and are not retried indefinitely.
  Incoming values that already match the coordinator state are ignored, and
  unloading the integration cancels every pending delayed KNX write.
- **The optional Navigator web clients use Home Assistant's own aiohttp session
  helpers** (`async_get_clientsession` for a hostname,
  `async_create_clientsession` with an unsafe cookie jar for an IP address)
  instead of an integration-owned session (quality-scale rule
  `inject-websession`).
- **Strict typing is strict now.** `mypy.ini` was `strict = true` with seven
  disabled error codes and three relaxed flags; it is plain `strict = true` with
  nothing disabled. The 27 type errors that surfaced were fixed rather than
  silenced, and 13 stale `# type: ignore` comments are gone.

### Removed

- **pymodbus**, from the manifest and from the code paths around it.
- **The pymodbus log filter.** `log_filter.py` existed partly to silence
  `pymodbus.logging` connection-drop noise from a library that performed no I/O
  for this integration. With the dependency gone there is no such logger; the
  filter for repeated `idm-heatpump-api` register-failure warnings stays, and
  `install_pymodbus_log_filter()` is now `install_library_log_filter()`.
- **The `pymodbus` runtime-version field.** The diagnostic *IDM Heatpump API
  version* sensor, the diagnostics download and the startup log line no longer
  report a pymodbus version, because there is none. The integration,
  `idm-heatpump-api`, `modbus-connection` and tmodbus versions are unchanged.

### Fixed

- **KNX event registration survives the Home Assistant startup order.** Home
  Assistant can expose the `knx.send` and `knx.event_register` services before
  the KNX runtime has finished loading. The bridge now retries event
  registration every five seconds until KNX is ready, instead of leaving
  incoming group addresses inactive until a manual IDM integration reload. It
  subscribes to the internal `knx_event` immediately, even while external
  registration is still waiting; if one DPT batch succeeds and another is
  temporarily unavailable, only the missing batch is retried, and unload cancels
  the retry and deregisters every successful batch.
- **The continuous integration Home Assistant version matrix was decorative.**
  `pytest-homeassistant-custom-component` pins `homeassistant` to one exact
  version, so installing it replaced whatever version the matrix leg had asked
  for — every leg silently tested that pinned version. The package is no longer
  installed (its plugin is disabled through `-p no:homeassistant` in
  `pytest.ini` and no test imports it), and a new step fails the job when the
  installed Home Assistant version is not the requested one.
- **A curated release no longer drops the support links.**
  `.github/workflows/release.yml` appended the `Support` section only to the
  notes it generated from the changelog; a release published with the
  `release_notes` input — which is how every stable release is cut — went out
  without it.
- `quality_scale.yaml` matched the current Home Assistant rule set: the Bronze
  rules `docs-triggers` and `docs-conditions` were missing, and two rule ids
  that do not exist (`entity-state-class`,
  `entity-suggested-display-precision`) were listed.
- Removed four unreachable branches in the config flow: a proxy setup without a
  web host is already rejected by the validation in front of them.

### Safety

- **The write guards are unchanged from `0.15.1`.** The official
  EEPROM-sensitive register classification, the coordinator write cooldown and
  the API's write validation all behave as they did; the KNX command queue rides
  on top of them rather than around them.
- **The conservative EEPROM default remains 60 seconds** and is configurable in
  the integration options. The latest-value queue removes the reason to shorten
  it merely to avoid losing a second setpoint.
- **The KNX bridge defaults to a safe profile**: off entirely until enabled, and
  its outgoing values, read answers and periodic resend are each separately
  controllable.

### Compatibility

- **Minimum Home Assistant `2026.8.1`**, minimum Python `3.14`. Home Assistant
  has required Python `>=3.14.2` since `2026.8`.
- **Home Assistant `2026.9` needs no other integration change.** The full suite,
  strict mypy and Ruff were run against both `2026.8.1` and `2026.9.0b0` on
  Python `3.14.2` with the pinned runtime, all green.
  `child_devices_supported()` probes for the child-device API and falls back to
  the previous `via_device_id` links, so `2026.8` keeps working and both paths
  are covered by tests.

### Known limitations

- **The KNX bridge has no physical-bus verification.** Live telegram
  interoperability with a real KNX device, datapoint encoding on the wire and
  the bus load of a first full export are open. This is why the feature is
  labelled experimental in the options flow, the documentation and the startup
  log.
- **External pump demand objects 384 (*brine / intermediate pump*) and 385
  (*groundwater pump*) are deliberately not in the KNX catalogue**: IDM's labels
  do not map unambiguously onto the two corresponding registers, and a wrong
  guess would command the wrong pump. `write_register` covers them until the
  mapping is confirmed on hardware.
- **Navigator 2.0 and Pro hardware coverage remains community-reported.** The
  maintainer reference system is a Navigator 10.
- **The seven-day soak of `0.16.0-rc.6` was cut short** by the maintainer, who
  released on the strength of the candidate line's live evidence instead. See
  `docs/release-evidence/0.16.0.md`.

## [0.16.0-rc.6] - 2026-08-27

Release candidate 6 fixes a KNX startup race found by installing RC5 on the
live Home Assistant reference system.

### Fixed

- Home Assistant can expose the `knx.send` and `knx.event_register` services
  before the KNX runtime itself has finished loading. If that happens, the
  bridge now retries event registration every five seconds until KNX is ready
  instead of leaving incoming group addresses inactive until a manual IDM
  integration reload.
- The bridge subscribes to Home Assistant's internal `knx_event` immediately,
  even while the external group-address registration is waiting. If one DPT
  batch succeeds and another is temporarily unavailable, only the missing
  batch is retried; unload cancels the retry and deregisters every successful
  batch.

### Safety

- RC5's latest-value KNX command queue, official EEPROM-sensitive register
  classification and all coordinator/API write guards are unchanged.
- The conservative EEPROM default remains 60 seconds and configurable. This
  startup fix does not send a KNX telegram and does not write a heat-pump
  register by itself.

## [0.16.0-rc.5] - 2026-08-27

Release candidate 5 improves incoming commands for the experimental KNX
bridge without weakening the heat pump's write protection.

### Changed

- Rapid KNX commands for the same register are now coalesced for a one-second
  quiet period, so a setpoint sequence such as `22.0 -> 22.5 -> 23.0` consumes
  one controller write and applies only `23.0`.
- When the integration's general write cooldown or the API's EEPROM guard is
  still active, the newest KNX value remains queued and is retried after the
  reported wait. A later telegram replaces the pending value instead of being
  rejected and lost. Invalid values, unsupported registers and communication
  failures are still reported and are not retried indefinitely.
- Incoming values that already match the coordinator state are ignored, and
  unloading the integration cancels every pending delayed KNX write.
- The KNX option text and documentation now record the live evidence precisely:
  setup and reload passed with an active Home Assistant KNX interface in safe
  receive-only mode. Physical group-address telegram interoperability and bus
  load remain unverified because no IDM group addresses were imported into ETS.

### Safety

- The official EEPROM-sensitive register classification is unchanged.
- The conservative default EEPROM interval remains 60 seconds and is still
  configurable in the integration options. The improved queue removes the
  need to shorten the default merely to avoid losing a second setpoint.
- The exact runtime pins remain `idm-heatpump-api[web]==2.0.0`,
  `modbus-connection==4.10.0` and `tmodbus[async-serial]==0.6.1`.

## [0.16.0-rc.4] - 2026-08-27

Release candidate 4 is a quality-scale candidate: it makes the Home Assistant
quality-scale claims in `quality_scale.yaml` true instead of aspirational. The
visible change for users is that **entity names are translated** — an English
Home Assistant now shows English entity names, a German one shows exactly the
names it showed before. Entity IDs, unique IDs, register addresses, write paths,
the device hierarchy and the dependency pins are unchanged from `0.16.0-rc.3`,
so dashboards, automations and long-term statistics keep working.

> ### 🏷️ Headline: every entity is named from the translation files
>
> Until now only 38 control entities were translated; the ~190 Modbus register
> entities, the calculated and operating-analysis sensors, the technician codes
> and the local web supplement values carried hardcoded German names — in every
> language. They now all resolve through a Home Assistant translation key, with
> the heating circuit letter and the zone/room number as placeholders
> (*Heating circuit A flow temperature*, *Zone 1 room 2 temperature*).
>
> Only the displayed name changes. An entity created *after* the switch derives
> its entity ID from the name in the configured language, as with every Home
> Assistant integration.

### Changed

- **Entity names now come from the translation files.** Every entity — the
  ~190 Modbus registers, the calculated and operating-analysis sensors, the
  technician codes and the local web supplement values — is named through a
  Home Assistant translation key instead of a hardcoded German name. An English
  Home Assistant now shows English entity names; a German one shows exactly the
  names it showed before. Heating circuits and zone rooms share one key each and
  receive the circuit letter or the zone/room index as a placeholder
  (`Heating circuit {circuit} flow temperature`).
  Existing entities keep their entity IDs and unique IDs: only the displayed
  name changes, and the friendly name follows the Home Assistant language.
  Newly created entities derive their entity ID from the translated name.
- The enum option keys moved to the entity translation key of their register:
  `circuit_mode` became `hc_mode` (select) and `hc_active_mode` (sensor), and
  `room_mode` became `zone_room_mode`. Option labels are unchanged.
- The optional Navigator web clients now use Home Assistant's own aiohttp
  session helpers (`async_get_clientsession` for a hostname,
  `async_create_clientsession` with an unsafe cookie jar for an IP address)
  instead of an integration-owned session (quality-scale rule
  `inject-websession`).
- **Strict typing is strict now.** `mypy.ini` was `strict = true` with seven
  disabled error codes and three relaxed flags; it is plain `strict = true`
  with nothing disabled. The 27 type errors that surfaced were fixed rather
  than silenced: a `ClassVar` used at module level, a dead `ConfigFlowResult`
  import fallback, the shared option steps now build on Home Assistant's
  `ConfigEntryBaseFlow` instead of an untyped mixin, the dynamically resolved
  child-device API is narrowed before use, a decoded register value is narrowed
  before it becomes sensor state, and the `_attr_*` lists of the climate and
  water-heater entities no longer override Home Assistant instance variables
  with class variables. 13 stale `# type: ignore` comments are gone.

### Added

- `entity_names.py` with the translation-key rules and the canonical English
  names, and `scripts/generate_entity_translations.py`, which generates the
  `entity` blocks of `strings.json` and the `en`/`de` translations from it.
- `tests/test_entity_translations.py`: an entity of the largest possible plant
  (7 heating circuits, 10 zone modules with 8 rooms, cascade, web supplement)
  without a translated name — or with a name template whose placeholders the
  entity does not supply — now fails the build.
- Coverage gates in CI: the suite must stay above 95 % (quality-scale rule
  `test-coverage`) and `config_flow.py` at 100 % (`config-flow-test-coverage`).
  Both are now met; the config flow is fully covered including its web-only
  fallback and every connection failure mode.
- **ETS group address files for the KNX bridge.** The bridge sends on group
  addresses, but ETS needs them to exist in the project before a
  push-button, a visualisation or a logic module can be linked to one — several
  hundred addresses to type by hand.
  `scripts/generate_knx_group_addresses.py` writes them instead, as an ETS 6
  group address import (native `GroupAddress-Export` XML) plus a CSV
  reference carrying object number, register and direction. It takes a base
  address, a profile, or an explicit group or register selection, so a
  project where `8/0/0` is already taken generates its own file.
- Two generated examples ship in `docs/examples/knx/`: a curated 43-address
  subset of what a display realistically shows plus the values KNX can feed
  back into the heat pump, and the full 654.
- Names come from the integration's own German name table, so an address
  reads in ETS the way the matching entity reads in Home Assistant. The
  twenty-one registers that table does not cover get curated names in the
  generator, and a test fails if the catalogue grows an object neither
  source names.
- **The KNX bridge answers read requests.** A KNX device that asks for a
  value — a push-button refreshing its display after a restart, a
  visualisation coming back up — sends a `GroupValueRead`. `0.16.0-rc.3`
  ignored those, so such a device stayed blank until the next change
  happened to be sent; the BAOS gateway the bridge replaces answers them.
  The bridge now replies with the value the heat pump currently reads, as a
  `GroupValueResponse`. New option **Answer read requests**, on by default.
- The reply goes out immediately rather than through the paced send queue: a
  read request is answered now or not usefully at all, and the number of them
  is bounded by the devices asking. Write-only objects and values the
  controller reports as unused are not answered. A `GroupValueResponse` from
  another device is still never written into the heat pump — it answers
  somebody else's question rather than instructing us.

### Fixed

- `quality_scale.yaml` matched the current Home Assistant rule set: the Bronze
  rules `docs-triggers` and `docs-conditions` were missing, and two rule ids
  that do not exist (`entity-state-class`,
  `entity-suggested-display-precision`) were listed.
- Removed four unreachable branches in the config flow: a proxy setup without a
  web host is already rejected by the validation in front of them.


## [0.16.0-rc.3] - 2026-08-27

Release candidate 3 adds the KNX bridge. Everything `0.16.0-rc.2` shipped is
unchanged: entity IDs, unique IDs, register addresses, write paths, the device
hierarchy and the dependency pins all stay as they were, and the declared
minimum remains Home Assistant `2026.8.1`. The bridge is opt-in and off by
default, so an existing installation that does not enable it behaves exactly
like `0.16.0-rc.2`.

> ### 🚌 Headline feature: KNX without the IDM gateway module *(experimental)*
>
> This release adds an optional, **experimental** **KNX bridge**. It serves the IDM KNX
> communication objects — the same object numbers, datapoint types and
> read/write directions as IDM's ETS example project — from the Modbus values
> the integration already reads, so the **Weinzierl `KNX IP BAOS 774` module
> IDM sells for the Navigator is no longer needed**.
>
> The bridge brings no KNX stack of its own: it drives the Home Assistant
> `knx` integration, so IP tunnelling, IP routing and **KNX Secure** are
> configured there as usual. Turn it on under **Settings → Devices & Services
> → IDM Heatpump → Configure → KNX bridge**, pick one base group address, and
> the whole object catalogue lands on the bus.
>
> **It has never been exercised against a real KNX bus.** Everything below is
> covered by unit tests, but no telegram has been decoded by a physical device,
> the datapoint types come from IDM's example project rather than from
> measurement, and the bus load of a first full export has not been observed on
> a physical line. Try it and report what you see.
>
> Full guide: **[KNX Bridge](https://xerolux.github.io/idm-heatpump-hass/docs/#/knx-bridge)**

### Added

- **KNX bridge (experimental) — the IDM KNX gateway module is no longer needed.** IDM sells
  KNX connectivity for the Navigator as a Weinzierl `KNX IP BAOS 774` module,
  configured in ETS with IDM's own example project. That project defines a
  fixed object list: object 1 is the outdoor temperature, object 4 the system
  mode, object 222 the operating mode of heating circuit A, each with a
  datapoint type and a direction. The new optional bridge recreates that object
  list from the Modbus values the integration already reads, so a KNX
  installation sees the same object numbers, datapoint types and read/write
  directions as it would with the hardware module.
- **It is not a KNX stack.** Everything on the bus side goes through the Home
  Assistant `knx` integration: values are published with `knx.send`, incoming
  commands are registered with `knx.event_register` and arrive as `knx_event`.
  IP tunnelling, IP routing, the gateway connection and KNX Secure are
  configured there and are not reimplemented here. Without the `knx`
  integration the bridge stays idle and raises a repair issue.
- **654 communication objects**, transcribed from the ETS example project and
  cross-checked against the `idm-heatpump-api` register map: system, heat pump,
  hot water, heating circuits A–G, zone modules 1–10 with up to 8 rooms,
  building management inputs, heat quantities, solar, ISC, cascade, booster, PV
  and battery. Objects whose register the connected controller does not expose
  are skipped, and read-only objects never accept a write from the bus.
- **One base address configures all of them.** IDM's example project ships with
  an empty group address table, so the bridge derives each address as
  `base address + object number` — the layout the objects already have in the
  BAOS gateway. With the default `8/0/0` the whole catalogue fits inside one
  main group (`8/0/1` … `8/3/231`). Installations whose ETS project already
  uses different addresses list the exceptions as `register = address` lines.
- **New action `idm_heatpump.export_knx_group_addresses`** answers with the
  object table for the connected controller — object number, group address,
  datapoint type, direction and unit — so a fresh ETS project can be built from
  it. It calculates only and never sends on the bus.
- **Loop and bus-load guards.** Outgoing telegrams are paced at roughly 20 per
  second so a first full export does not saturate a line other devices share,
  a numeric value is only sent again once it moved past the configured
  tolerance, and a telegram that merely echoes what the bridge just published
  is not written back into the controller.
- **Documentation**: new [KNX Bridge](../docs/wiki/KNX-Bridge.md) wiki page,
  covered in the README (EN and DE), the configuration and services references
  and the project website.

### Known gaps

- **No live KNX verification.** The bridge is marked experimental in the
  options flow, the documentation and the startup log for exactly this reason:
  catalogue integrity, address derivation, direction handling and echo
  suppression are unit-tested, but live bus behaviour, datapoint encoding on the
  wire and bus load under a first full export are unverified. See
  `docs/release-evidence/0.16.0-rc.3.md`.
- External pump demand objects 384 (*brine / intermediate pump*) and 385
  (*groundwater pump*) are deliberately not in the catalogue: IDM's labels do
  not map unambiguously onto the two corresponding registers, and a wrong guess
  would command the wrong pump. `write_register` covers them until the mapping
  is confirmed on hardware.

## [0.16.0-rc.2] - 2026-08-27

Release candidate 2 brings the device hierarchy onto the child devices that
Home Assistant `2026.9` introduces, confirms the `0.16.0` runtime against that
release, and fixes the continuous integration gap that hid which Home Assistant
version was actually being tested. Entity IDs, unique IDs, register addresses,
write paths and the dependency pins are unchanged from `0.16.0-rc.1`, and the
declared minimum stays Home Assistant `2026.8.1`.

### Changed

- **Heating circuits, optional modules and rooms are child devices on Home
  Assistant `2026.9` and newer.** Home Assistant draws the line explicitly:
  `via_device_id` describes *connectivity*, one device reached through another,
  while a child device describes *composition*, the logical parts of a single
  product. A heating circuit, a solar or cascade module and a room regulation
  are parts of the controller they belong to, not devices behind it, so they now
  register through `async_get_or_create_child`. A zone module keeps its
  `via_device_id` link: it is separate hardware wired to the controller, and a
  child device cannot be the parent of another child device, so the rooms below
  it need it to stay an ordinary device.
- **Nothing is renamed, moved or re-created in the process.** Home Assistant
  converts a device whose identifiers already exist into a child device and
  preserves its device ID, so entities, areas, dashboards and automations that
  point at a heating circuit or a room survive the upgrade untouched. This was
  verified end to end against a real `2026.9` device registry by upgrading from
  a `0.16.0-rc.1` `via_device_id` hierarchy: every device ID was preserved.
- **A child device shows no manufacturer or model of its own**, because Home
  Assistant does not allow a logical part to carry hardware metadata. The main
  device and the zone modules keep theirs.

### Verified

- **Home Assistant `2026.8` keeps working.** `child_devices_supported()` probes
  for the API and falls back to the previous `via_device_id` links, so the
  declared minimum stays `2026.8.1` instead of jumping to a Home Assistant
  release that is not out yet. Both paths are covered by tests.
- **Home Assistant `2026.9` needs no other integration change.** The full suite
  (1,239 tests), strict mypy and Ruff were run against both `2026.8.1` and
  `2026.9.0b0` on Python `3.14.2` with the pinned runtime, all green. None of
  the backward-incompatible changes in `2026.9` touch this integration: it has
  no `vacuum` platform, no `update` entity, no persistent notifications and no
  LLM tools.
- **The device registry deprecations that land in `2026.9` were already
  handled.** The `via_device` to `via_device_id` migration shipped for
  `2026.8`; in `2026.9` `via_device` is gone from the `DeviceInfo` typed
  dictionary altogether and only `via_device_id`, which `device_hierarchy.py`
  uses, remains. Also checked and unused: `default_manufacturer`,
  `default_model`, `default_name`, `merge_connections`, `merge_identifiers`,
  `created_at`, `modified_at`, `suggested_area`, `async_get_device`,
  `deleted_devices`, dictionary access to `registry.devices`,
  `async_is_composite_device_id` and `add_config_entry_id`. The new validations
  do not bite either: `precreate_main_device` cannot produce a self-referencing
  via device, and every entity sets `_attr_unique_id`.

### Fixed

- **The continuous integration Home Assistant version matrix was decorative.**
  `pytest-homeassistant-custom-component` pins `homeassistant` to one exact
  version, so installing it replaced whatever version the matrix leg had asked
  for — every leg silently tested that pinned version instead. The package is
  no longer installed (its plugin is disabled through `-p no:homeassistant` in
  `pytest.ini` and no test imports it), and a new step fails the job when the
  installed Home Assistant version is not the requested one.

### Added

- **A Home Assistant `2026.9` leg in continuous integration**, so its
  device-registry deprecations and API removals surface in this repository
  before users meet them. It pins the beta artifact until the stable release is
  on the Python Package Index.

### Documentation

- **Correct the stated Python requirement from `3.13+` to `3.14+`.** Home
  Assistant has required `>=3.14.2` since `2026.8`, and continuous integration
  has been running `3.14` all along, but `README.md`, `README_de.md`,
  `AGENTS.md`, `CLAUDE.md` and both Wiki pages still promised `3.13`.
- **Record the remaining `via_device_id` fallback as roadmap work.** It can be
  dropped once the declared minimum reaches `2026.9`; custom integrations keep
  `via_device_id` until Core `2027.8`, so nothing forces that date.

## [0.16.0-rc.1] - 2026-08-26

> ## ⚠️ BREAKING CHANGE — read before updating to `0.16.x`
>
> **`0.16.0` removes pymodbus from the integration and requires
> `idm-heatpump-api` `2.0.0`.** The last pymodbus-based release line is `0.15.1`.
> Entity IDs, register addresses, history, automations and dashboards are not
> migrated or renamed. Roll back through HACS to `0.15.1` if another component
> in the same environment still requires the old dependency pair.

This release candidate promotes the runtime exercised by `0.16.0-beta.1` to
the final, reproducible API artifact. API `2.0.0` contains no register-map,
encoding, write-safety or wire-protocol changes from `2.0.0b1`; the integration
code path is unchanged apart from the exact dependency and release version.

### Changed

- **Pin `idm-heatpump-api[web]==2.0.0`.** The stable API artifact was published,
  installed in a clean environment and verified without pymodbus before this RC
  was prepared. The direct socket remains the exact
  `modbus-connection==4.10.0` / `tmodbus[async-serial]==0.6.1` pair.

### Documentation

- **Use the API `2.0` exception hierarchy consistently.** Transport comments,
  troubleshooting examples and retry guidance now name `IdmConnectionError`,
  `IdmTransportError`, `IdmDeviceError` and `IllegalAddressError`, rather than
  the removed pymodbus exception contract.
- **Remove stale current-runtime references.** The Wiki, release smoke test,
  quality-scale notes, planning records and example dashboards now agree that
  pymodbus is absent and that the API version sensor exposes only the integration,
  `modbus-connection` and tmodbus runtime attributes.

### Validation

- `0.16.0-beta.1` ran read-only on the maintainer Navigator 10 with 8,836
  successful polls, zero failures, no model conflict and a connected web
  supplement. Home Assistant exposed 8 devices and 218 entities and logged no
  IDM integration errors.
- The published API `2.0.0` wheel installs with the `[web]` extra without
  pymodbus and exports the expected independent exception hierarchy.
- Navigator 2.0/Pro hardware coverage and the stable-release soak remain open
  gates; this tag is deliberately a release candidate, not the stable cut.

## [0.16.0-beta.1] - 2026-08-25

> ## ⚠️ BREAKING CHANGE — read before updating to `0.16.x`
>
> **`0.16.0` moves to `modbus-connection`/tmodbus only and requires
> `idm-heatpump-api` `2.0.0`. `pymodbus` is removed from the manifest.**
>
> - **`0.15.1` is the last release line that carries `pymodbus`.** It stays
>   pinned to `idm-heatpump-api` `1.0.3` and keeps working. If you need
>   pymodbus in your setup for any other reason, stay on `0.15.1`.
> - **There is no backwards compatibility layer.** `idm-heatpump-api` `2.0.0`
>   is a breaking release of the library: it owns its exception hierarchy
>   (`IdmConnectionError`, `IdmTransportError`, `IdmDeviceError`,
>   `IllegalAddressError`) instead of rooting it in `pymodbus`. `0.16.0` will
>   not run against API `1.x`, and `0.15.x` will not run against API `2.x`.
> - **Home Assistant installs the new requirements on first start after the
>   update.** Give it a restart and one poll cycle before judging the result.
> - **Nothing on the wire changes.** Register addresses, datatypes, unique IDs,
>   entity IDs and the write path are identical. Your entities, history,
>   automations and dashboards survive the update untouched — no reconfiguration,
>   no re-adding the integration.
> - **Rolling back is a downgrade to `0.15.1`**, which restores the API `1.0.3`
>   pin. Do it through HACS like any other version change.

**pymodbus is gone.** The integration speaks Modbus TCP through
`modbus-connection`/tmodbus and has done so since `0.15.0`, but it still had to
ship `pymodbus` because `idm-heatpump-api` rooted its public exception
hierarchy in it. `idm-heatpump-api` `2.0.0` owns its errors, so the dependency
goes.

The `0.15.1` line is the last one with pymodbus, pinned to
`idm-heatpump-api` `1.0.3`. Nothing on the wire changes here: register
addresses, datatypes, unique IDs, entity IDs and the write path are identical.

### Changed

- **`idm-heatpump-api[web]` pinned to `2.0.0b1`, `pymodbus` removed from the
  manifest.** `beta.1` pins the API prerelease; the `0.16.0` stable release will
  pin `2.0.0`. The transport now maps `modbus-connection` errors straight onto
  the library's own types (`IdmConnectionError`, `IdmTransportError`,
  `IdmDeviceError`, `IllegalAddressError`) instead of translating them into
  pymodbus exceptions first. `coordinator.py` and `error_messages.py` catch the
  library types. See
  [idm-heatpump-api#85](https://github.com/Xerolux/idm-heatpump-api/issues/85).

- **The Modbus exception code is read from the error, not parsed out of it.**
  `IdmDeviceError.exception_code` carries the code the controller answered
  with; the `exception_code=<N>` text match added in `0.15.1-beta.1` remains
  only as a fallback. The user-facing write messages introduced for
  [#237](https://github.com/Xerolux/idm-heatpump-hass/issues/237) are unchanged.

- **`AGENTS.md` states three rules it relied on but never wrote down:** prose
  baked into workflows and scripts is English too, prereleases are SemVer
  (`v0.16.0-beta.1`) for the integration and PEP 440 (`2.0.0b1`) for
  `idm-heatpump-api`, and every release carries the support links.

### Removed

- **The pymodbus log filter.** `log_filter.py` existed partly to silence
  `pymodbus.logging` connection-drop noise from a library that performed no I/O
  for this integration. With the dependency gone there is no such logger; the
  filter for repeated `idm-heatpump-api` register-failure warnings stays and
  `install_pymodbus_log_filter()` is now `install_library_log_filter()`.

- **The `pymodbus` runtime-version field.** The diagnostic *IDM Heatpump API
  version* sensor, the diagnostics download and the startup log line no longer
  report a pymodbus version, because there is none. The integration,
  `idm-heatpump-api`, `modbus-connection` and `tmodbus` versions are unchanged.

### Fixed

- **A curated release no longer drops the support links.**
  `.github/workflows/release.yml` appended the `Support` section only to the
  notes it generated from the changelog; a release published with the
  `release_notes` input — which is how every stable release is cut — went out
  without it. The section is now appended to both paths, and it is English like
  the rest of the release text.

## [0.15.1] - 2026-08-25

Stable release closing the `0.15.1-beta.1` through `0.15.1-beta.5` cycle.

It started from one bug report — a heating-circuit room setpoint that could not
be written ([#237](https://github.com/Xerolux/idm-heatpump-hass/issues/237)) —
and the write turned out to be working already: `0.15.0` had replaced the
`modbus-connection==4.0.0a3` alpha the reporter was still running under
`0.14.1`. What the reporter actually hit was our own write cooldown, described
by the wrong message. Chasing that produced four real fixes, three of which
were only visible because the first one made failures legible.

No breaking changes. Unique IDs, entity IDs, register addresses and write paths
are unchanged; an existing config entry keeps polling exactly as before.

### Fixed

- Room temperature forwarding no longer schedules work from a worker thread
  (`beta.1`).
- A rejected register write now reports why, in the log, in the Home Assistant
  message, in the `write_rejected` repair issue and in diagnostics as
  `last_write_error`, with Modbus exception codes decoded by name (`beta.1`).
- Local write guards are no longer reported as a rejection by the heat pump,
  and the EEPROM write protection has its own message (`beta.1`).
- The writable platforms no longer replace an already-actionable error — such
  as the write cooldown naming the remaining wait — with the generic "could
  not be written" message (`beta.2`).
- Three web power sensors are named for what they report: the controller's
  current *or projected* power for a mode, not a live measurement (`beta.3`).
- The model-conflict summary weighs the web variant, so a controller answering
  the nav20 web client under a "Navigator 10" detection is no longer summarized
  as `conflict: false` (`beta.4`, works towards
  [#192](https://github.com/Xerolux/idm-heatpump-hass/issues/192)).

### Changed

- Transport pins moved to `modbus-connection==4.10.0` and
  `tmodbus[async-serial]==0.6.1` (`beta.5`). `idm-heatpump-api[web]==1.0.3` is
  unchanged, and this is the last release line that carries `pymodbus`.

## [0.15.1-beta.5] - 2026-08-25

### Changed

- **Transport pins moved to the current releases:** `modbus-connection`
  `4.8.1` -> `4.10.0` and `tmodbus[async-serial]` `0.5.1` -> `0.6.1`, rewritten
  by `scripts/check_dependency_pins.py --update` so the manifest and every
  document stating the pins stay in step. `idm-heatpump-api[web]==1.0.3` is
  already current and the `pymodbus>=3.12.1,<4.0` compatibility range is
  unchanged: the pinned API still imports pymodbus, so the range stays until it
  does not.

  Verified against the installed libraries before the bump, not only through
  the stubs: `modbus_transport`, `modbus_client` and `error_messages` import
  cleanly, the `ModbusUnit.read_holding_registers` / `read_input_registers` /
  `write_registers` signatures the transport depends on are unchanged, and the
  error-translation contract still maps every device exception code the
  coordinator relies on (illegal data address to `write_not_supported`, codes
  3/5/6/10/11 to `write_rejected_by_device`).

  The `0.15.1-beta.1` through `beta.4` prereleases were published with
  `allow_stale_pins` on purpose, so that the write-diagnostics work under
  investigation in [#237](https://github.com/Xerolux/idm-heatpump-hass/issues/237)
  could not be confounded by a transport change. This release closes that gap
  before the stable `0.15.1`.

## [0.15.1-beta.4] - 2026-08-25

### Fixed

- **The model-conflict summary ignored the one source that settles the
  question.** `model_conflict_summary` compared only the Modbus-detected family
  against the stored one, even though it reported the web variant in the same
  dict. The nav10 web client speaks a WebSocket on port 61220 and the nav20
  client local HTTP with CSRF handling, so the client the controller actually
  answered identifies its generation — yet a plant answering the nav20 client
  while Modbus detection said "Navigator 10" was summarized as
  `conflict: false`. Every bug report filed with that diagnostic looked clean.
  The summary now weighs the web variant, reports `expected_web_variant` and
  `web_variant_conflict` so a report names which source disagrees, and the
  coordinator logs the mismatch once per setup with a pointer to the manual
  model override. Navigator Pro answering the nav10 client stays agreement, and
  families that already disagree are not counted twice. Works towards
  [#192](https://github.com/Xerolux/idm-heatpump-hass/issues/192).

## [0.15.1-beta.3] - 2026-08-25

### Fixed

- **Three web power sensors were named as live measurements although they are
  not.** The Navigator reports `mom./prog. Leistung Heizen`, `... Kühlen` and
  `... Vorrang` — the current *or projected* thermal power for that mode. The
  integration mapped them to "Momentane Leistung Heizen/Kühlen/Warmwasser",
  which promises an instantaneous measurement, so a non-zero reading while
  heating or cooling was switched off looked like a decoding fault. They are now
  named "Momentane/prognostizierte Leistung ...", matching what the controller
  actually reports, and the wiki explains why an idle mode still shows a value
  and which entity to use for real electrical draw. Existing entity IDs are
  unchanged; only the display name changes. Reported in
  [#237](https://github.com/Xerolux/idm-heatpump-hass/issues/237).

## [0.15.1-beta.2] - 2026-08-25

Follow-up beta for [#237](https://github.com/Xerolux/idm-heatpump-hass/issues/237).
The diagnostics added in `0.15.1-beta.1` showed that the write itself reaches
the controller and succeeds; what the reporter still saw was the write cooldown,
reported under the wrong message.

### Fixed

- **The writable platforms replaced an already-actionable error with the generic
  "could not be written" message.** `number`, `select`, `switch`, `climate`,
  `water_heater` and `button` caught every exception from
  `IdmCoordinator.async_write_register`, ran it back through
  `classify_write_error` and re-raised it under the `write_failed` key. That
  path also swallowed the translated `HomeAssistantError` the coordinator
  raises for the write cooldown, so a user who changed a setpoint twice within
  the cooldown was told to "check the value" instead of being told how long to
  wait. All six platforms now re-raise a `HomeAssistantError` unchanged, the way
  `services.py` already did. Reported in
  [#237](https://github.com/Xerolux/idm-heatpump-hass/issues/237).

## [0.15.1-beta.1] - 2026-08-25

Diagnostic beta for [#237](https://github.com/Xerolux/idm-heatpump-hass/issues/237).
A rejected register write now says why it was rejected, and the room
temperature forwarder no longer schedules work from a worker thread. Register
addresses, datatypes, unique IDs and write paths are unchanged, so an existing
config entry keeps polling exactly as before.

### Fixed

- **Room temperature forwarding called `hass.async_create_task` from a worker
  thread.** The state-change listeners in `room_temp_forwarding.py` were plain
  functions, so Home Assistant classified them as executor jobs and ran them off
  the event loop; scheduling the debounced forward from there is a thread-safety
  violation that Home Assistant reports and that can corrupt loop state. Both
  listeners (room temperature and humidity) are now marked with `@callback` and
  run on the event loop. Reported in
  [#237](https://github.com/Xerolux/idm-heatpump-hass/issues/237).
- **A rejected register write said nothing about why it was rejected.** The
  technical reason existed only behind `logger: debug`, which is exactly what a
  bug report filed against a default installation does not contain. Write
  failures are now logged at warning level with the register, address, value and
  reason, the reason is included in the Home Assistant message and in the
  `write_rejected` repair issue, and the last failure is kept in the diagnostics
  download as `last_write_error`. Modbus exception codes are decoded by name, so
  a refusal reads "Modbus exception code 4 (Server Device Failure)" instead of
  "could not be written". Reported in
  [#237](https://github.com/Xerolux/idm-heatpump-hass/issues/237).
- **A locally blocked write was reported as a rejection by the heat pump.** A
  value the write-safety layer refuses never reaches the controller, but it still
  raised the "the heat pump rejected a write" repair issue and pointed the user
  at the device. Local guards and device answers are now separated: only a real
  controller answer creates that issue, and the EEPROM write protection has its
  own message (`write_eeprom_blocked`) that explains the wait instead of
  suggesting a device fault.
- **A stable release published by a tag push was never marked as the latest
  release.** `make_latest` in `.github/workflows/release.yml` was guarded on
  `inputs.make_latest != false`; on a tag push that input is null, GitHub
  coerces null to false, and the guard therefore evaluated to false for every
  tag-pushed stable release. `v0.15.0` was published this way and had to be
  promoted to latest by hand. The guard now falls back to true for pushes and
  still honours an explicit `false` from a manual dispatch.

### Changed

- **The `write_rejected` repair issue now names the likely cause.** Its checklist
  starts with the Navigator's per-register GLT access setting, which refuses a
  write even when address, datatype and value are all correct, and it carries the
  technical detail of the refusal. A new troubleshooting section documents the
  same checklist.

## [0.15.0] - 2026-08-22

Stable release closing the `0.15.0-beta.1` through `0.15.0-beta.3` cycle. It
moves the direct Modbus socket off an alpha-level transport pin onto
`modbus-connection==4.8.1`, adds optional connection pacing, corrects normally
closed digital inputs in the local web supplement, cleans up entity-registry
leftovers from the earlier web sensor migration, and maps room temperature
sensors for all heating circuits A-G through `idm-heatpump-api`.

No breaking changes. Unique IDs, entity IDs, register addresses and write paths
are unchanged; an existing config entry keeps polling exactly as before without
any action. Users upgrading from `0.14.1` get the fixes and the new sensors on
the next restart; the new pacing options stay inactive unless enabled.

**Release gate note.** This stable tag was cut without the seven-day soak
required by `docs/RELEASE_PROCESS.md` - `0.15.0-beta.3` was published the same
day - and without a completed, signed clean-Home-Assistant smoke test for the
stable candidate. This is a deliberate maintainer decision, recorded in
`docs/release-evidence/0.15.0.md` and in
`docs/wiki/Stability-and-Release-Readiness.md` rather than left implicit.

### Changed

- **Transport pin raised to `modbus-connection==4.8.1` and
  `tmodbus[async-serial]==0.5.1`** (previously `4.0.0a3` / `0.5.0`, an alpha
  level). The newer library provides a typed error hierarchy, connection-wide
  pacing, and - since 4.8.0 - `ModbusDesyncError`: when a peer answers a
  different request than the one that was sent, typical for a gateway serving
  several Modbus clients at once, the backend drops the connection instead of
  decoding the foreign reply. The `async-serial` extra is not optional despite
  this integration being TCP-only, because the backend module imports `serialx`
  at module level.
- **Error translation in the transport uses the typed exceptions** via
  `isinstance` instead of comparing `exception_code` numbers. The contract
  towards the API and the coordinator is unchanged, including the
  `exception_code=<N>` markers the coordinator's batch bisect logic relies on.

### Added

- **Web room temperature sensors for all heating circuits A-G**
  (`room_temperature_HK_A`..`G`, registers `B61`..`B67`) in the optional local
  Navigator web supplement. Verified live on a Navigator 10 ALM 6-15 with
  heating circuits A and D (`B64 = 21.8 °C`).
- **Two options under "Advanced Modbus settings"**, both `0` by default so an
  existing installation keeps its current polling speed:
  - **Pause between requests (0-0.5 s)** - the minimum gap from the end of one
    request to the start of the next, for controllers or gateways that report
    "device busy" on back-to-back requests, discard requests, or time out. The
    pause applies per request, so a full poll cycle takes correspondingly
    longer.
  - **Pause after connect (0-5 s)** - a one-off wait after every (re)connect
    before the first request, for gateways that accept a connection before they
    are ready to answer.

  The guided setup profiles set them too: "unreliable network" uses a 0.05 s
  request pause, "several clients" uses 0.1 s. Both values appear in the
  transport diagnostics export.
- **English documentation contract**, enforced by
  `scripts/check_documentation_language.py` and
  `tests/test_documentation_language.py`.
- **Automated dependency pin freshness checking.**
  `scripts/check_dependency_pins.py` and
  `.github/workflows/dependency-freshness.yml` verify daily that exactly pinned
  runtime dependencies are still the newest release on PyPI, and the release
  workflow refuses a stale pin unless `allow_stale_pins` is set explicitly.

### Fixed

- **False alarms on normally closed (NC) digital inputs in the web supplement.**
  The EVU utility lock contact (`ew_evu_lock_contact`), dew point humidity
  monitor (`dewpoint_humidity_alarm`) and electric heating element safety
  limiter (`failure_eheating`) use NC circuits, where raw state `1` means normal
  closed operation and `0` means open, tripped or locked. These three binary
  sensors are now inverted, so `off` represents the normal state and `on` an
  active alarm, lock or fault.
- **Orphaned deprecated sensor entities in the entity registry.** When web
  binary sensors moved from the `sensor` domain to `binary_sensor`, the old
  `sensor.*_web` entities stayed behind as permanently unavailable registry
  entries. `cleanup_stale_web_sensor_entities` now removes them during
  integration setup.
- **Windows path separator handling in the dependency pin updater.** Path output
  in `scripts/check_dependency_pins.py` is normalized to POSIX style so pin
  assertions and automation behave the same across platforms.

### Dependencies

- `modbus-connection==4.8.1` (from `4.0.0a3`)
- `tmodbus[async-serial]==0.5.1` (from `0.5.0`)
- `idm-heatpump-api[web]==1.0.3` (from `1.0.1`). `1.0.2` added the
  heating-circuit room temperature mapping; `1.0.3` is a maintenance release of
  that library with CI and security-toolchain updates only and behavior
  identical to `1.0.2`. The generated register catalog is unchanged at 687
  definitions.
- `pymodbus>=3.12.1,<4.0` unchanged, still required because the pinned API
  imports it

### Documentation

- **The `modbus-connection` component model was evaluated and rejected.** The
  register map fits completely (586 of 586 data points, 0 decoding deviations),
  but the library's read planning merges the three documented logical overlaps
  of the official IDM map into one request each, while they have to be requested
  individually. Measurement, reasoning and re-evaluation criterion are in
  `docs/dev/component-model-evaluation.md`, reproducible with
  `scripts/evaluate_component_model.py`.


## [0.15.0-beta.3] - 2026-08-22

Beta candidate 3: adds room temperature sensors for all heating circuits (A–G)
in the optional Navigator web supplement, bumps `idm-heatpump-api` to 1.0.2.

### Added

- **Web room temperature sensors for all heating circuits A–G (`room_temperature_HK_A`..`G`).**
  The local Navigator web supplement now maps room temperature sensors across all
  heating circuits (`B61`..`B67`). Verified live on a Navigator 10 ALM 6-15 heat
  pump with heating circuits A and D (`B64 = 21.8 °C`).

### Dependencies

- **`idm-heatpump-api[web]` bumped to `1.0.2`.**

## [0.15.0-beta.2] - 2026-08-22

Beta candidate 2: fixes inverted state on normally closed (NC) digital inputs in
the Navigator web supplement, automatically cleans up orphaned legacy sensor
entities in Home Assistant's entity registry, and adds automated dependency
pin freshness checking.

### Fixed

- **False alarms on normally closed (NC) digital inputs in Web supplement.**
  The digital inputs for EVU utility lock contact (`ew_evu_lock_contact`),
  dew point humidity monitor (`dewpoint_humidity_alarm`), and electric heating
  element safety limiter (`failure_eheating`) use Normally Closed (NC) physical
  circuits where raw state `1` indicates normal closed/released operation and `0`
  indicates open/tripped/locked. These three web binary sensors are now inverted
  so that `is_on=False` represents normal/clear state and `is_on=True` represents
  active alarm/lock/fault.
- **Orphaned deprecated sensor entities in Home Assistant registry.**
  When web binary sensors were migrated from the `sensor` domain to
  `binary_sensor`, the old `sensor.*_web` entities with matching unique IDs
  remained orphaned as unavailable in Home Assistant's entity registry. An
  automated startup cleanup (`cleanup_stale_web_sensor_entities`) now
  identifies and removes these stale registry entries automatically during
  integration setup.
- **Windows path separator handling in dependency pin updater.**
  Normalized path output in `scripts/check_dependency_pins.py` to POSIX style so
  pin assertions and automation work consistently across OS platforms.

### Added

- **English documentation contract.** The repository documentation, changelog,
  developer notes, and workflows are now strictly enforced in English by
  `scripts/check_documentation_language.py` and `tests/test_documentation_language.py`.
- **Automated dependency pin freshness checking.** `scripts/check_dependency_pins.py`
  and `.github/workflows/dependency-freshness.yml` verify daily that pinned
  runtime dependencies on PyPI stay current.

## [0.15.0-beta.1] - 2026-08-19

Beta candidate: the transport pin moves from the alpha level
`modbus-connection==4.0.0a3` onto `4.8.1`, plus two new pacing options that are
inactive by default. Because this changes the runtime dependency of the direct
Modbus socket, it ships through the pre-release channel per
`docs/RELEASE_PROCESS.md`: the soak clock for a stable tag restarts with this
candidate. No breaking changes; unique IDs, entity IDs, register addresses and
write paths are unchanged, and existing config entries poll exactly as before
without any action.

### Changed

- **Transport pin raised to `modbus-connection==4.8.1` and
  `tmodbus[async-serial]==0.5.1`** (previously `4.0.0a3` / `0.5.0`, an alpha
  level). Since then the library provides a typed error hierarchy
  (`IllegalDataAddressError`, `ServerDeviceBusyError`, `GatewayTargetError` …),
  connection pacing (see below) and, since 4.8.0, `ModbusDesyncError`: when a
  peer answers a different request than the one that was sent — typical for a
  gateway serving several Modbus clients at once — the backend drops the
  connection instead of decoding the foreign reply. The `tmodbus` extra
  `async-serial` is not optional here: since `modbus-connection` 4.7.0 the
  backend module imports `serialx` at module level, and the import fails
  without it. Register addresses, unique IDs, entity IDs and write paths stay
  unchanged.
- **Error translation in the transport uses the typed exceptions.** Instead of
  comparing `exception_code` numbers, `modbus_transport.py` now classifies with
  `isinstance`. The contract towards the API and the coordinator stays exactly
  the same: code 2 still becomes `IllegalAddressError`, codes 5/6/10/11 stay on
  the retry-in-place path, and the `exception_code=<N>` markers the coordinator
  bases its batch bisect logic on are still rendered as a number (the code is an
  `IntEnum` by now). A response that carries only the numeric code without a
  matching subclass is classified in exactly the same way as before.

### Added

- **Two new options under "Advanced Modbus settings".** Both control the pacing
  of the connection itself and are `0` by default, so an existing installation
  keeps polling exactly as fast as before:
  - **Pause between requests (0–0.5 s)** — the minimum gap from the end of one
    request to the start of the next. For controllers or gateways that report
    "device busy" on requests arriving back to back, discard requests, or run
    into timeouts. The pause applies per request, so a complete poll cycle takes
    correspondingly longer.
  - **Pause after connect (0–5 s)** — a one-off wait after every (re)connect,
    before the first request goes out. For gateways that accept a connection
    before they are ready to answer.

  The guided setup profiles set them too: "unreliable network" uses a 0.05 s
  request pause, "several clients" uses 0.1 s. Both values also appear in the
  transport's diagnostics export.

### Documentation

- **The `modbus-connection` component model was evaluated and rejected.** The
  register map fits completely (586 of 586 data points, 0 decoding deviations),
  but the library's read planning merges the three documented logical overlaps
  of the official IDM map into one request each, while they have to be requested
  individually. The measurement, the reasoning and the re-evaluation criterion
  are in `docs/dev/component-model-evaluation.md`, reproducible with
  `scripts/evaluate_component_model.py`.

## [0.14.1] - 2026-08-18

Patch-Release: drei Fehler rund um den Lebenszyklus optionaler Heizkreise. Keine
Breaking Changes, keine Änderung an Unique IDs, Registeradressen oder
Schreibpfaden. Die getestete API-Paarung ist gegenüber 0.14.0 unverändert.

### Fixed

- **Sensoren eines später aktivierten Heizkreises fehlten dauerhaft.**
  Entitäten entstehen nur beim Laden der Config Entry. Wer einen Heizkreis in
  den Optionen aktiviert, löst zwar einen Reload aus — meldet der Regler in
  genau diesem Poll aber noch den Sentinel `-1.0`, verwarf der Filter
  „Unbenutzte Sensoren ausblenden" dessen nur-lesende Register. Ergebnis: der
  Heizkreis bekam seine Bedienelemente (die sind seit #172 vom Filter
  ausgenommen), aber weder Vorlauf- noch Raum- noch Solltemperatur, und zwar
  bis zu einem späteren Reload zu einem zufällig günstigeren Zeitpunkt. Für
  einen konfigurierten Heizkreis gilt diese Ausnahme jetzt ebenfalls: die
  Entität entsteht, sobald das Register vorhanden und unterstützt ist. Die
  Verfügbarkeit folgt weiterhin dem Live-Wert, ein Heizkreis ohne Fühler meldet
  also `unavailable` statt eines erfundenen Werts.
- **Vorlauf-Abweichung zeigte im Stillstand die Vorlauftemperatur.** Ein
  Heizkreis ohne Anforderung meldet den Sollwert `0.0`. Das ist ein normaler
  Betriebszustand und kein deklarierter Sentinel, der zentrale Filter ließ ihn
  also durch — der Sensor rechnete `Vorlauf − 0` und veröffentlichte die
  gemessene Vorlauftemperatur als Abweichung von 26 K. Der Wert wird jetzt
  unterdrückt (Zustand `unknown`), solange der Heizkreis nichts anfordert,
  analog zum COP-Sensor im Stillstand. Kommentar und der Changelog-Eintrag zu
  0.12.0 hatten dieses Verhalten fälschlich als bereits abgefangen beschrieben.
  Auf einer Navigator-10-Anlage mit zwei Heizkreisen im Leerlauf (18.08.2026)
  meldeten beide Kreise `Sollvorlauftemperatur 0,0 °C`, `Vorlauftemperatur
  26,1 °C` und daraus `Vorlauf-Abweichung 26,1 °C` — die Vorlauftemperatur
  selbst, als Abweichung ausgegeben.
- **„Unbenanntes Gerät" in der Geräteliste.** Sub-Geräte werden vor den
  Plattformen angelegt, damit die `via_device`-Verknüpfung unabhängig von der
  Reihenfolge auflöst; ihren Namen bekommen sie erst mit der ersten Entität.
  Ein Sub-Gerät, das nie eine Entität erhält — weil seine Register
  herausgefiltert sind oder seine Funktion abgeschaltet wurde — blieb dadurch
  dauerhaft als namenloser, leerer Eintrag stehen. Solche Geräte werden beim
  Laden der Config Entry jetzt mit gelöst. Ein Sub-Gerät, dessen Entitäten der
  Nutzer lediglich deaktiviert hat, bleibt erhalten.
- **Verwaiste Entitäten abgewählter Heizkreise.** Wer einen Heizkreis in den
  Optionen wieder abwählt, behielt dessen Entitäten dauerhaft als „nicht
  verfügbar" in der Registry — sichtbar auf Anlagen, die früher mit mehr
  Heizkreisen konfiguriert waren. Sie werden beim Laden der Config Entry jetzt
  entfernt, eng begrenzt auf registergestützte Entitäten dieser Entry, deren
  Register auf einen nicht konfigurierten Heizkreis zeigt. Beim Wiederaktivieren
  entstehen sie unter unveränderter Unique ID neu. Die Sub-Geräte wurden schon
  vorher gelöst, ihre Entitäten blieben bisher liegen.

## [0.14.0] - 2026-08-18

Minor-Release: ein Bedienfehler an der Heizkurve behoben, die
Auslegungsparameter der Heizkreise werden zu Expertenwerten, dazu ein
Dashboard-Beispiel je Heizkreis und ein Vertragstest, der die Ursache des
Heizkreis-Fehlers aus 0.13.0 künftig in der CI abfängt. Bestehende Config
Entries, Entity-IDs, Unique IDs, Registeradressen und Schreibpfade bleiben
unverändert. Die getestete API-Paarung (`idm-heatpump-api[web]==1.0.1`,
`modbus-connection==4.0.0a3`, `tmodbus==0.5.0`) ist gegenüber 0.13.0
unverändert.

### Fixed

- **Schrittweite der Heizkurve.** `hc_{a..g}_heating_curve` ist ein
  FLOAT-Register und bekam damit die Standardschrittweite 0,5, obwohl der
  Wertebereich 0,1–3,5 beträgt. Übliche Einstellungen wie 0,3 oder 0,4 lagen
  zwischen zwei Schritten und ließen sich im Eingabefeld nicht setzen. Die
  Schrittweite ist jetzt 0,1; der Wertebereich kommt unverändert aus
  `idm-heatpump-api`.

### Changed

- **Heizkurven-Parameter sind Expertenwerte.** `hc_{x}_heating_curve`,
  `hc_{x}_parallel_shift`, `hc_{x}_setpoint_flow_constant` und
  `hc_{x}_setpoint_flow_cooling` entstehen für **neue** Installationen
  deaktiviert, wie schon `power_limit_hp`. Sie bestimmen die Auslegung der
  gesamten Heizung und schreiben in EEPROM-Register. Bestehende Installationen
  sind nicht betroffen: `entity_registry_enabled_default` wirkt nur beim
  erstmaligen Anlegen einer Entität und ändert keine Nutzerentscheidung.

### Added

- **Dashboard-Beispiel je Heizkreis**
  (`docs/examples/dashboard-idm-heating-circuit.yaml`). Home Assistant sortiert
  die Geräteseite alphabetisch und mischt dabei Komfort-Sollwerte mit den
  Auslegungsparametern der Heizkurve. Das Beispiel trennt beides in eigene
  Abschnitte, mit Verlaufsgrafik aus Vorlauf-Ist, Vorlauf-Soll, Raum- und
  Außentemperatur.
- **Vertragstest für die Web-Wertschlüssel** (`tests/test_cross_repo_contract.py`).
  Er vergleicht die Wertnamen, die `idm-heatpump-api` liefern kann, mit den
  Schlüsseln, die die Integration als Entität ausgibt, und schlägt fehl, sobald
  die API einen Wert liefert, den die Integration stillschweigend verwirft —
  die Ursache des Heizkreis-B–G-Fehlers in 0.13.0.

## [0.13.0] - 2026-08-18

Minor-Release: ein Fix, der auf Anlagen mit mehr als einem Heizkreis neue
Entitäten sichtbar macht, und deutsche Namen für die optionalen Heizkreise.
Vollständig abwärtskompatibel — bestehende Config Entries, Entity-IDs, Unique
IDs, Registeradressen und Schreibpfade bleiben unverändert. Die getestete
API-Paarung (`idm-heatpump-api[web]==1.0.1`, `modbus-connection==4.0.0a3`,
`tmodbus==0.5.0`) ist gegenüber 0.12.0 unverändert.

### Fixed

- **Web-Entitäten für alle Heizkreise, nicht nur Heizkreis A.** Die Navigator-
  Web-Werte für Heizkreispumpe (`M31`–`M37`), Mischer (`M41`–`M47`) und
  Vorlauftemperatur (`B51`–`B57`) liefert `idm-heatpump-api` für die Heizkreise
  A–G, die Integration hat aber nur die Heizkreis-A-Schlüssel aus einer festen
  Liste übernommen. Ein später über die Optionen aktivierter Heizkreis bekam
  dadurch dauerhaft keine `(Web)`-Entitäten — die Werte kamen an und wurden
  verworfen. Die Web-Entitäten entstehen jetzt je konfiguriertem Heizkreis, also
  auch nach nachträglicher Aktivierung beim folgenden Reload der Config Entry.
- **Deutsche Namen für die Heizkreise B–G.** Die Namenstabelle enthielt nur
  `hc_a_*`-Einträge, alle optionalen Heizkreise fielen auf den englischen
  Fallback zurück (`Hc D Cooling Limit` statt `Kühlgrenze HK D`). Die Namen für
  B–G werden jetzt aus der Heizkreis-A-Tabelle abgeleitet. Entity-IDs und
  Unique IDs bleiben unverändert, nur der angezeigte Name ändert sich.

## [0.12.0] - 2026-08-17

Minor-Release: zwei neue Funktionen, ein Fix am entitätsbewussten Polling und
Aufräumarbeiten an der CI. Vollständig abwärtskompatibel — bestehende Config
Entries, Entity-IDs, Unique IDs, Registeradressen und Schreibpfade bleiben
unverändert. Die getestete API-Paarung (`idm-heatpump-api[web]==1.0.1`,
`modbus-connection==4.0.0a3`, `tmodbus==0.5.0`) ist gegenüber 0.11.1
unverändert.

### Added

- **Vorlauf-Abweichung je Heizkreis.** Neue berechnete Sensoren
  `calculated_hc_{a..g}_flow_deviation` zeigen die Differenz zwischen der
  gemessenen Vorlauftemperatur eines Heizkreises (`hc_{x}_flow_temp`) und dem
  Vorlauf-Sollwert, den die Regelung für genau diesen Heizkreis anfordert
  (`hc_{x}_setpoint_flow_temp`, Adresse 1378 ff., live auf Navigator-10-Hardware
  verifiziert). Positiv bedeutet Überschwingen, negativ bedeutet, dass der
  Heizkreis seinen Sollwert nicht erreicht — die zentrale Größe beim Einstellen
  der Heizkurve. Es wird nichts geschätzt: beide Operanden sind dekodierte
  Registerwerte desselben Heizkreises. Im Stillstand (`0.0`) und bei nicht
  konfigurierten Heizkreisen (`-1.0`) greift der zentrale Sentinel-Filter, der
  Sensor meldet dann `unavailable` statt einer Scheinabweichung. Die Entität
  entsteht bereits bei vorhandenen Registern, damit ein Neustart im Standby sie
  nicht verschwinden lässt. Bei aktiver Gerätehierarchie liegt der Sensor am
  jeweiligen Heizkreis-Gerät, direkt neben Vorlauf- und Solltemperatur;
  bestehende berechnete Sensoren behalten ihre Zuordnung zum Hauptgerät
  unverändert. Die noch offene Abweichung auf **Wärmepumpenebene**
  bleibt bewusst unberührt: dafür fehlt weiterhin ein eindeutiges Register für
  den von der Wärmepumpe selbst angeforderten Vorlauf-Sollwert.
- **Selbstdiagnose für ein zu kurzes Abfrageintervall.** Braucht ein Poll über
  mehrere Zyklen hinweg mindestens 80 % seines eigenen Abfrageintervalls, legt
  die Integration ein Reparatur-Hinweis (`scan_interval_too_low`) an, das
  Intervall, gemessene Dauer und die drei wirksamen Gegenmaßnahmen nennt. Genau
  diese Sättigung führt zu Timeouts, weil der Regelung keine Pause zwischen den
  Anfragen bleibt — besonders wenn ein zweiter Modbus-Client dieselbe Anlage
  abfragt. Warnung erst nach zehn aufeinanderfolgenden langsamen Abfragen und
  Auflösung erst nach zehn schnellen, damit ein einzelner Ausreißer nichts
  auslöst und der Hinweis an der Schwelle nicht flattert. Die zugrunde liegenden
  Messwerte gab es bereits im Diagnose-Export; neu ist, dass die Integration von
  sich aus darauf hinweist.

### Fixed

- **Berechnete Sensoren konnten ihre Quellregister verlieren.** Die
  Abhängigkeiten für das entitätsbewusste Polling waren als separate Liste
  gepflegt, in der `calculated_cop` fehlte. Deaktivierte ein Nutzer die beiden
  Leistungssensoren, fielen deren Register aus dem Abfrageplan und der
  COP-Sensor wurde dauerhaft `unavailable`. Die Abhängigkeiten werden jetzt
  direkt aus den Sensordefinitionen abgeleitet, sodass ein neuer berechneter
  Sensor diese Lücke nicht wieder aufreißen kann.

### Changed

- **Alias-Map nur noch für tatsächlich geteilte Adressen.** Die Adress-zu-Namen-
  Zuordnung enthielt jeden Eintrag, auch Adressen mit nur einem Namen sowie
  Doppeleinträge desselben Namens (ein schreibbarer GLT-Wert erscheint als
  Sensor *und* als Number). In einer Maximalkonfiguration waren das ~690
  Einträge, von denen keiner ein echtes Alias war: Der Alias-Durchlauf kopierte
  bei jedem Poll Werte auf Namen, die sie bereits trugen. Die Map enthält jetzt
  ausschließlich Adressen mit mehreren *verschiedenen* Namen; der Mechanismus
  bleibt für echte Aliase vollständig erhalten.

### Tests

- **Lasttest für die maximal ausgebaute Anlage** (7 Heizkreise, 10 Zonen à 8
  Räume, Kaskade aktiv) — bislang ein offener Roadmap-Punkt. Geprüft werden
  Registeranzahl, Eindeutigkeit von Namen und Adressen, Unique-ID-Kollisionen je
  Plattform, vollständige Coordinator-Indizes sowie die Laufzeit von Aufbau und
  Snapshot-Auswertung. Der Test ersetzt keine Messung an realer Hardware; er
  sichert die Skalierungseigenschaften ab, die lokal beweisbar sind.
- **Datenschutz- und Vollständigkeitstest für den Diagnose-Export.** Der Export
  wird aus einem Coordinator gebaut, dessen private Felder jeweils eine
  eindeutige Markierung tragen (Host, Web-Host, PIN, myIDM-ID, Seriennummer,
  dazu Fehlertexte mit eingebetteter Verbindungsangabe). Keine dieser
  Markierungen darf im serialisierten Ergebnis auftauchen, während die für den
  Support nötigen Abschnitte vorhanden bleiben müssen. Damit ist die bisher
  manuelle, wiederkehrende Prüfung ein automatischer Regressionsschutz.

### CI

Ohne Auswirkung auf die ausgelieferte Integration; hier dokumentiert, weil
beides den Zustand der Absicherung betrifft.

- **CodeQL wieder lauffähig bei Action-Updates.** `codeql-action/init` und
  `analyze` müssen dieselbe Version haben, Dependabot schlägt sie aber als zwei
  getrennte PRs vor. Jeder für sich erzeugt eine Versionsdifferenz, und CodeQL
  bricht mit `Loaded a configuration file for version X, but running version Y`
  ab — einzeln gemergt hätte jeder der beiden PRs die CodeQL-Analyse auf `main`
  lahmgelegt. Beide Referenzen zeigen jetzt gemeinsam auf v4.37.7, und ein
  Kommentar im Workflow hält die Kopplung fest.
- **Fehlalarm der Secret-Erkennung auf gepinnte Action-SHAs abgestellt.**
  guardrails meldete einen 40-stelligen Commit-Hash in `uses: owner/action@…`
  als „Hard-Coded Secret". Da der Scanner nur neu geänderte Zeilen meldet, traf
  das bei jedem Action-Bump erneut zu. Die 21 SHA-Pins tragen jetzt einen
  zeilenweisen `# guardrails-disable-line`-Marker — bewusst statt einer
  `.guardrails/ignore`-Regel für `.github/workflows/`, die die kompletten
  Dateien vom Scan genommen und damit auch echte Funde verdeckt hätte.

## [0.11.1] - 2026-08-15

Patch-Release: ein gezielter Fix für das Nav-2.0/Nav-10-Erkennungsproblem
aus #192, das nach dem 0.11.0-Stable-Cut weiter untersucht wurde.

### Fixed

- **Modellkorrektur zur Laufzeit erreichte nicht die Home-Assistant-
  Geräteansicht ([#192](https://github.com/Xerolux/idm-heatpump-hass/issues/192)).**
  Home Assistant übernimmt `device_info` (u. a. `model`) nur einmal in die
  Geräteregistrierung, beim Einrichten der Plattformen. Eine spätere
  rückwirkende Modellkorrektur durch das Web-Supplement (z. B. Navigator 2.0
  → Navigator 10 anhand eines NAV10-Firmware-Präfix) aktualisierte bisher
  nur den In-Memory-Zustand des Coordinators — `CONF_DETECTED_NAVIGATOR_VERSION`
  ist bewusst vom Reload-Fingerprint ausgenommen, damit das Persistieren
  keine aktiven Modbus-/Web-Verbindungen abbricht, löst dadurch aber auch
  keinen Reload aus, der die Geräteregistrierung erneuern würde. Die
  Geräteansicht zeigte dadurch dauerhaft das ursprüngliche (ggf. falsche)
  Modell, während der Diagnose-Export korrekt den live berechneten Wert
  zeigte. Beide lasen bereits denselben `coordinator.model_name` — das
  Problem war keine unterschiedliche Quelle, sondern eine Registry-Kopie,
  die nach der ersten Erstellung nie aktualisiert wurde. Der Coordinator
  schreibt eine geänderte Modell-/Firmware-/Seriennummer jetzt zusätzlich
  direkt in die Geräteregistrierung (`device_registry.async_update_device`),
  sobald sich einer der drei Werte tatsächlich ändert.

### Known limitation

- Der Fix wurde per Codeanalyse der Registrierungs-/Korrekturpfade gefunden
  und mit gezielten Regressionstests abgesichert; mangels verfügbarer
  Navigator-2.0-Testhardware konnte er nicht an einer echten Anlage
  nachgestellt werden (dieselbe Einschränkung wie im Ursprungs-Issue
  vermerkt). Rückmeldung von betroffenen Nutzern ist weiterhin hilfreich.

## [0.11.0] - 2026-08-15

Erste stabile Version der 0.11.x-Linie nach acht Betas
(`0.11.0-beta.1` – `0.11.0-beta.8`, 04.–14.08.2026). Größte Änderung ist der
Wechsel des direkten Modbus-TCP-Sockets von reinem Pymodbus auf
`modbus-connection`/`tmodbus`, begleitet vom Umstieg auf die stabile
`idm-heatpump-api` 1.x-Linie. Vollständig abwärtskompatibel: bestehende
Config-Entries, Entity-IDs, Registeradressen und Schreibpfade funktionieren
unverändert weiter.

### Added

- **Direkter tmodbus-Laufzeitpfad.** Der Modbus-TCP-Socket läuft jetzt über
  `modbus-connection==4.0.0a3` mit dem separat gepinnten Backend
  `tmodbus==0.5.0`, statt direkt über Pymodbus. `idm-heatpump-api` besitzt
  über den API-1.0-`transport=`-Konstruktorparameter den vollständigen
  Lifecycle, Retry-Loop, Batching, Modellerkennung und Schreibschutz;
  `ModbusConnectionTransport` übersetzt Backend-Fehler in die
  API-Ausnahme-Hierarchie (`IllegalAddressError` für Code 2, `ModbusException`
  für die transienten Codes 5/6/10/11 im Retry-in-Place-Pfad,
  `ConnectionException`/`TimeoutError` für Transportfehler). Der Ende-zu-Ende-
  Pfad wurde gegen einen echten tmodbus-TCP-Server geprüft (Connect,
  FC03/FC04-Reads, FC16-Write, Illegal-Address-Mapping, Reconnect nach
  `close()`); eine read-only Verifikation an realer Navigator-Hardware sowie
  der Stable-Soak dieses konkreten Kandidaten stehen noch aus (siehe
  [Stability & Release
  Readiness](https://github.com/Xerolux/idm-heatpump-hass/wiki/Stability-and-Release-Readiness)).
- **Transportdiagnose:** Diagnoseexport, Startlog und der API-Versionssensor
  zeigen zusätzlich die installierten Versionen von `modbus-connection` und
  `tmodbus`. Der redigierte Client-Diagnoseblock meldet außerdem
  Transportquelle, Socket-Besitz, Verbindungsstatus und
  `supports_shared_connection: false` (jede Config-Entry besitzt weiterhin
  ihre eigene Verbindung; zentrales Entry-übergreifendes Sharing ist mangels
  eines stabilen Home-Assistant-Vertrags dafür weiterhin nicht verfügbar).
- **Externe Feuchte-Weiterleitung (GLT):** Ein einzelner
  Home-Assistant-Feuchtesensor kann optional an das globale IDM-GLT-Register
  `ext_humidity` geschrieben werden (kein Feuchte-Register pro Heizkreis in
  `idm-heatpump-api`, daher genau ein Auswahlfeld). Aktivierbar per Checkbox
  in den Integrations-Optionen, mit durchsuchbarem HA-Entity-Selector,
  Debounce bei Zustandsänderung, periodischem Sicherheitslauf,
  Änderungstoleranz und Register-Grenzwertprüfung vor jedem Schreibvorgang.
- **Externe Speichertemperatur-Weiterleitung (GLT):** Bis zu vier
  Home-Assistant-Temperatursensoren können an die festen GLT-Speicherregister
  `glt_heat_storage_temp`, `glt_cold_storage_temp`, `glt_dhw_temp_bottom` und
  `glt_dhw_temp_top` weitergegeben werden — analog zur bestehenden
  Raumtemperatur-Weiterleitung pro Heizkreis und über denselben
  verallgemeinerten `RoomTempForwarder` (injizierbarer Register-Resolver
  statt duplizierter Forwarder-Logik). Bewusst außerhalb des Umfangs bleiben
  die Bedarfsanforderungs-Register (`demand_heating`/`demand_cooling`/
  `demand_dhw_charging`/`demand_onetime_dhw`) sowie die EEPROM-sensitiven
  bzw. zyklisch zu schreibenden GLT-Bedarfstemperatur-Register — diese
  benötigen eigene Schreibschutz-Überlegungen.

### Changed

- **`idm-heatpump-api[web]` `0.9.1` → `1.0.1`:** Die Integration pinnt jetzt
  die stabile API-1.x-Linie. API 1.0.0 führte die öffentliche
  `IdmModbusTransport`-Protocol-Injektion ein (Grundlage für den neuen
  tmodbus-Pfad) und fixierte die Exception-Code-Taxonomie (Code 2 permanent
  `IllegalAddressError`; Codes 5/6/10/11 transient, Retry-in-Place ohne
  Reconnect/Quarantäne; Verbindungs-/Timeout-/Protokollfehler mit Reconnect).
  API 1.0.1 ist ein reiner Patch-Release ohne Verhaltensänderung für diese
  Integration (`ConnectionException` statt rohem `AttributeError` bei einem
  `client._client = None`-Testmuster; Schreibfehler mit Exception-Code 2
  klassifizieren jetzt wie Lesefehler konsistent als permanenten
  `IllegalAddressError`). `pymodbus>=3.12.1,<4.0` bleibt vorübergehend als
  Kompatibilitätsabhängigkeit bestehen, weil die API diesen Import weiterhin
  benötigt; der direkte Socket wird davon nicht mehr betrieben.
- **Minimale Home-Assistant-Version auf `2026.8.1` angehoben;
  `via_device` → `via_device_id` migriert.** HA Core 2026.8 deprecatet
  `DeviceInfo["via_device"]` zugunsten von `via_device_id`, weil
  Geräte-Identifier ab 2026.8 nicht mehr global, sondern nur noch pro Config
  Entry eindeutig sind. `device_hierarchy.py` erzeugt beim Setup jetzt das
  Hauptgerät **und** alle erwarteten Sub-Geräte (Heizkreise, Zonenmodule,
  Zonenräume, optionale Module) im Voraus und verlinkt sie über
  `via_device_id` statt per Identifier-Tupel. `via_device` selbst entfernt
  Home Assistant erst in `2027.8`; diese Migration ist vorausschauend, nicht
  akut erzwungen.
- **Config-Flow: tabellengesteuertes Verketten der optionalen
  Folgeschritte** (Raumtemperatur-/Feuchte-/Speichertemperatur-Weiterleitung)
  statt einer hartkodierten if/elif-Kette, über eine geordnete Tabelle
  (`_OPTIONAL_FLOW_STEPS`) plus generischen Dispatcher. Rein intern; Step-IDs,
  Formulare und das Verhalten nach außen bleiben unverändert.

### Fixed

Aus dem vollständigen Codeaudit der gesamten Integration (nicht nur des
tmodbus-Diffs) behobene, real bestätigte Fehler:

- **`climate.py`:** Der Voreinstellungsmodus konnte einen kühlenden Heizkreis
  stillschweigend auf Heizen umschalten, weil `async_set_preset_mode` bei
  jeder Preset-Auswahl unbedingt `CircuitMode.ECO`/`NORMAL` schrieb (beide
  dekodieren zu `HVACMode.HEAT`, es gibt keinen Kühl-Eco-Registerwert).
  Preset-Wechsel im Kühlmodus (`MANUAL_COOL`) werden jetzt mit einer
  übersetzten `HomeAssistantError` abgelehnt statt den Modus umzuschreiben.
- **`services.py`:** `write_register` konnte mit unbehandeltem `KeyError`
  abstürzen, wenn `address` oder `value` fehlte, weil die Dienstregistrierung
  kein serverseitiges `schema=` erzwingt. Fehlende Felder und eine
  nicht-numerische `address` liefern jetzt übersetzte
  `ServiceValidationError`s.
- **`diagnostics.py`:** Host/Port des Modbus-Clients konnten über
  `last_error` ungeschwärzt exportiert werden, weil `async_redact_data` nur
  nach Dict-Schlüssel schwärzt, nicht nach Inhalt. `last_error` wird jetzt
  wie der Web-Fehlerpfad auf eine sichere Kategorie-Bezeichnung reduziert.
- **`adapter_registers.py`:** Ein `id()`-basierter Cache-Schlüssel konnte
  nach einem Reload oder einer Web-Modellkorrektur Registerkarten zwischen
  Config Entries vertauschen, weil CPython eine freigegebene Objektadresse
  für ein neues Objekt eines *anderen* Entry wiederverwenden kann. Der Cache
  vergleicht `model_info` jetzt per Wert (Dataclass-`__eq__`) statt per
  Objektadresse.
- **`select.py`:** `exclude_from_write` wurde für nicht slug-gemappte
  Enum-Register ignoriert; die Filterung gilt jetzt unabhängig von einer
  Übersetzungs-Slug-Map.
- **`config_flow.py`:** Der Reconfigure-„Connection"-Schritt verwarf gerade
  eingegebene Werte bei den meisten Validierungsfehlern (falscher Web-PIN,
  doppelter Host o. ä.), weil das erneute Rendern des Formulars die
  vorausgefüllten Werte aus `self._data or entry.data` statt aus dem gerade
  abgeschickten `user_input` baute. Folgt jetzt demselben Muster wie
  `async_step_user`.
- **`entity.py`:** `build_device_info()` cachte `DeviceInfo` dauerhaft auch
  nach einer Config-Entry-Umbenennung, weil ein berechneter `cache_key` nie
  mit dem gespeicherten Eintrag verglichen wurde. Der Cache vergleicht den
  `cache_key` jetzt tatsächlich, bevor er den zwischengespeicherten Wert
  zurückgibt.
- **`coordinator.py` (mehrere Fixe):**
  - `_room_mode_validation_counter` wurde bei `setup_registers()` nicht
    zurückgesetzt, sodass ein nach einer Rekonfiguration neu hinzugefügtes
    Zonenraum-Mode-Register bis zu 5 Polling-Zyklen auf seine erste
    Einzelvalidierung warten musste. Der Zähler wird jetzt bei jedem
    `setup_registers()`-Aufruf zurückgesetzt.
  - Die transienten Exception-Codes 5/6/10/11 wurden zwischenzeitlich als
    `ModbusIOException` klassifiziert, was im API-Retry-Loop fälschlich den
    harten Reconnect-Pfad statt Retry-in-Place auslöste; korrigiert auf
    `ModbusException`, passend zum dokumentierten API-1.0-Vertrag.
  - **Repair-Issue-IDs sind jetzt pro Config-Entry skopiert.** Home
    Assistants Issue-Registry schlüsselt ausschließlich über
    `(domain, issue_id)`, ohne implizite Bindung an einen Config-Entry. Bei
    zwei Wärmepumpen mit z. B. gleichzeitig fehlendem Web-PIN,
    Verbindungsfehler oder abgelehntem Schreibzugriff überschrieb der zweite
    Entry das Issue des ersten. Alle betroffenen Stellen (`__init__.py`,
    `coordinator.py`, `repairs.py`, `services.py`) hängen die `entry_id`
    jetzt über einen gemeinsamen `scoped_issue_id()`-Helfer an die Issue-ID
    an.
  - `_async_update_data` fing echte Programmfehler fälschlich als
    „cannot_connect" ab, weil ein breites `except Exception` beim Poll-Zyklus
    jede unerwartete Ausnahme automatisch als Verbindungsfehler klassifizierte.
    Jetzt werden ausschließlich `ModbusException` und `OSError` (inkl.
    `TimeoutError`) abgefangen; jede andere Ausnahme propagiert unverändert
    nach oben.
- **Übersetzungslücke im Options-Flow:** Die Übersetzung für den
  `humidity_forwarding`-Schritt fehlte im Options-Flow-Teil von
  `strings.json`/`en.json` (nur im Config-Flow-Teil vorhanden), wodurch der
  Schritt beim nachträglichen Aktivieren über die Optionen ohne
  Titel/Beschreibung erschien. Ergänzt für Feuchte- und
  Speichertemperatur-Weiterleitung in beiden Flow-Teilen.
- Veraltete Versions-Referenzen in Kommentaren, Wiki und internen
  Versions-Snapshots (`idm-heatpump-api` 0.9.1 statt 1.0.0/1.0.1,
  `CLAUDE.md`/`AGENTS.md` mehrere Releases hinterher) korrigiert; tote
  Code-Reste (`_NON_RETRYABLE_DEVICE_EXCEPTION_CODES`) entfernt. Funktional
  ohne Auswirkung.

### Documentation

- Raumtemperatur-, Feuchte- und Speichertemperatur-Weiterleitung sind jetzt
  vollständig im Wiki (`docs/wiki/Configuration.md`) beschrieben; zuvor war
  nur die Raumtemperatur-Weiterleitung teilweise dokumentiert.

### Known limitation

- Ein Modellerkennungs-Nachfolgeproblem bei bestimmten Navigator-2.0/
  Terra-SWM-Systemen (Geräteansicht zeigt ein anderes Modell als der
  Diagnose-Export) ist als
  [#192](https://github.com/Xerolux/idm-heatpump-hass/issues/192) offen und
  wird nach diesem Release weiter untersucht.

### Compatibility

- Vollständig abwärtskompatibel: bestehende Config-Entries, Entity-IDs,
  Registeradressen, Fehlerklassifizierung und Schreibpfade sind unverändert.
  Die öffentliche Client-Oberfläche (`read_batch`, `write_register`,
  `detect_model`, `connect`, `disconnect`, `is_connected`,
  `transport_diagnostics`) ist identisch zur letzten stabilen Version.

## [0.10.1] - 2026-07-31

Dokumentations- und Wartungs-Release. Keine Änderung am
Integrationsverhalten; API-Pin bleibt `idm-heatpump-api[web]==0.9.1`,
Entity-IDs, Registeradressen und Schreibpfade unverändert.

> **Compatibility:** API-Pin unverändert auf `idm-heatpump-api[web]==0.9.1`.
> Keine funktionalen Änderungen gegenüber 0.10.0.

### Changed

- **COP-Quellregister feldbestätigt:** Die Quellregister des momentanen COP
  (`power_consumption_hp` @4122, `thermal_power_flow_sensor` @4126) und die
  Standby-/Abtau-Guards des `calculated_cop`-Sensors wurden an einer
  15-tägigen 30-s-Aufzeichnung einer Live-Anlage (Navigator 10, Firmware
  NAV10_20.24, −7…+7 °C Außentemperatur) verifiziert. Heiz-COP-Median ~3,0,
  Warmwasser-COP-Median ~2,6, integrierter SCOP ~2,6. Reale thermische
  Leistung liegt zu ~97 % im Nennbereich 0–16 kW (elektrisch 0–10 kW);
  außerhalb liegende Samples während Abtau-/Übergangsphasen sind
  Messartefakte der Durchfluss/ΔT-Rechnung und werden vom `thermal <= 0`-Guard
  korrekt verworfen. E-Heizstab über den gesamten Zeitraum 0,0 kW (inaktiv).
  Auch `temp_flow_target_circuit_a` wurde als angeforderter Vorlauf-Sollwert
  bestätigt. Keine Verhaltensänderung, nur Kommentar/Dokumentation.

### Added

- GitHub Issue-Templates (Bug, Feature, Hardware-Kompatibilität, Register,
  Konfiguration) unter `.github/ISSUE_TEMPLATE/`.

## [0.10.0] - 2026-07-27

Erste 0.10.x-Stable. Bringt den neuen `set_external_power`-Service, einen
pro-Register-Schreib-Cooldown mit Polling-Jitter, ein überarbeitetes
Config-Flow-Profil mit ausdrücklicher Web-Zugangsentscheidung, sowie einen
Diagnose-Querverweis zwischen Modbus-Register, internen Controller-Stats-IDs
und KNX-Kommunikationsobjekten. API-Pin bleibt bei `idm-heatpump-api[web]==0.9.1`
(keine API-Änderung in diesem Release).

> **Compatibility:** API-Pin unverändert auf `idm-heatpump-api[web]==0.9.1`.
> Entity-Unique-IDs, Entity-IDs, Registeradressen und Schreibpfade unverändert.

### Added

- **External-Power-GLT-Service (#182):** Neue Domain-Service
  `idm_heatpump.set_external_power` schreibt beliebige Teilmengen von
  PV-Überschuss, PV-Produktion, Hausverbrauch, Batterieentladung,
  Batterie-SOC und E-Heizstabs-Leistung in die API-definierten GLT-
  Messwert-Register (74, 76, 78, 82, 84, 86), ohne von den generierten
  `number`-Entities abzuhängen. Strikte NaN/Inf-Rejektion, library-seitige
  `min_val`/`max_val`-Prüfung, `battery_soc` auf ganze Zahlen 0–100
  eingeschränkt. Schreibpfad läuft über `coordinator.async_write_register`
  und erbt damit automatisch den pro-Register-Schreib-Cooldown und die
  EEPROM-Sicherheitsprüfung.

- **Pro-Register-Schreib-Cooldown (#184):** Neue erweiterte Option
  `write_cooldown` (Standard 5s, einstellbar 0–600s; 0 deaktiviert den
  Schutz vollständig). Wiederholte Schreibversuche auf dieselbe
  Registeradresse innerhalb des Intervalls werden vor der Übertragung
  abgelehnt, HA zeigt die verbleibende Wartezeit. Andere Register bleiben
  beschreibbar. Der separate EEPROM-Schutz bleibt unberührt.

- **Polling-Jitter & Kommunikations-Diagnose (#184):** Konfigurierbarer
  Jitter reduziert lastspitzen bei mehreren Integrationen; neue
  Kommunikations-Diagnose-Felder (`last_poll_success`, `last_poll_duration`,
  `consecutive_failures`, `total_polls`, `total_failures`,
  `active_registers`, `total_registers_in_plan`, `polling_jitter_percent`,
  `write_cooldown_seconds`) im Diagnose-Export.

- **Controller-Stats-Querverweis (#186):** Neuer Diagnose-Block
  `controller_stats_cross_reference` im Diagnose-Export. Emitiert für
  jeden bekannten Energie-Register die Kreuzreferenz zwischen
  Modbus-Adresse, internem Controller-Stats-ID (SD-Karten-Statistik-Engine)
  und KNX-Kommunikationsobjekt-Nummer, sodass Anwender ihre HA-Sensoren
  ohne SD-Karten-Ausbau gegen die controller-eigenen `syscount.ini`-Zähler
  abgleichen können. Label-only, keine Sensorwerte. Konstanten-Modul
  `controller_stats_reference.py` hält die verified Cross-Reference-Tabelle.

- **Drei-ID-Räume-Dokumentation (#186):** Neue Wiki-Sektion
  „IDM-Controller-ID-Räume" in `Navigator-Protocol-Analysis.md`.
  Dokumentiert die drei unabhängigen Nummernräume (Modbus / interne
  Stats-ID / KNX-Objekt) und warnt vor der Verwechslung, die das
  KNX-Analysepaket angemerkt hat. SD-Karten-Struktur und
  Syscount-Schlüssel-Querverweis mit aufgenommen.

- **KNX-Evidence-Regressions-Tests (#186):** Neues Testmodul
  `test_knx_evidence.py` friert die Verträge aus dem KNX-Handoff ein:
  `battery_soc` INT16-Rohwert 65535 → −1 → Sentinel (fängt Regression
  auf UINT16/`65535 %`), KNX-BAOS-Metadaten (`ApplicationVersion=16`,
  `VersionNumber=256`, Projektname `KNX Navigator 2.0`) werden niemals
  als IDM-Modell oder Firmware übernommen.

### Changed

- **Config-Flow-Overhaul (#183, #185):** Optionen-Beschreibungen klarer
  und einheitlicher; ausdrückliche Entscheidung über den Web-Zugang
  während des Setup (aktivieren / deaktivieren / Modbus-only), separates
  Setup-Review und Profiling für wiederkehrende Nutzer, i18n für alle
  neuen Optionen in DE und EN.

### Internal

- **Docker-Read-Only-Test-Bench (#187):** Bench auf
  `idm-heatpump-api-0.9.1` aktualisiert (vorher 0.9.0/0.8.5-Mix), HA-Healthcheck
  von kaputter `/api/`-urlopen-Variante auf TCP-Port-8123-Reichweitentest
  umgestellt. Kein Laufzeitcode berührt.

### Verified live (read-only)

Live-Verifikation auf einer bestätigten Navigator-10-Anlage (Firmware
`NAV10_20.24-880-g265e09c4a`) via Docker-Read-Only-Bench:

- 11/11 api-tester Probes grün (`modbus_connect`, `detect_model=Navigator 10`,
  `batch_read_all=151 Register in 2.45 s`, `single_vs_batch=0 Mismatches`,
  `illegal_data_address`-Behandlung, `web_nav10_ws_read`,
  `web_modbus_model_consistency=agree`, `proxy_write_block_verification=
  value_unchanged`).
- 11.679 Modbus-Transaktionen, 0 nicht autorisierte Schreibvorgänge
  (die einzigen 2 BLOCKED_WRITE-Einträge sind die synthetischen
  Kontrolltests aus `run_api_tests.py`).
- Neuer `controller_stats_cross_reference`-Block in der Live-Diagnose
  sichtbar (10 von 13 Referenzreihen für die aktiv in `coordinator.data`
  befindlichen Register).
- pytest 1047 passed / 2 skipped, ruff format+check clean, mypy strict
  clean (42 Dateien), Hassfest pass, Sourcery pass, pip-audit pass.

## [0.9.1] - 2026-07-26

### Added

- **Konfigurierbares EEPROM-Schreib-Cooldown** (erweiterte Option
  `eeprom_write_interval`, Standard 60s, einstellbar 5–600s) im Abschnitt
  **Erweiterte Modbus-Einstellungen** des Optionen-Flows. Schreibvorgänge auf
  dasselbe EEPROM-Register (z. B. Heiz-/Kühlgrenze) innerhalb des Intervalls
  werden geblockt, um die begrenzten EEPROM-Schreibzyklen zu schonen. Ein Senken
  des Wertes ist **ausdrücklich auf eigenes Risiko** (beschleunigter
  EEPROM-Verschleiß) – entsprechend in der UI und in der Hilfe ausgewiesen.
  Einstellung: *Einstellungen → Geräte & Dienste → IDM Heatpump → Konfigurieren
  → Erweiterte Modbus-Einstellungen*. (#158)

> **Compatibility:** API pin auf `idm-heatpump-api[web]==0.9.1`.

## [0.9.0] - 2026-07-26

Erste 0.9.x-Stable. Bündelt die 0.8.6-beta- und 0.8.7-Arbeiten (Sentinel-
Authority, Navigator-10-Erkennung, Service-Lifecycle, schreibbare GLT-Ziele)
sowie BL-003/BL-005 und erklärt sie für stabil.

> **Compatibility:** API pin auf `idm-heatpump-api[web]==0.9.0`.
> Entity-Unique-IDs, Entity-IDs, Registeradressen und Schreibpfade unverändert.

### Fixed (seit 0.8.5 stable)

- **#170 Modellkonflikt:** ein echter Navigator 10 ohne Booster im Standby wird
  nicht mehr als Navigator 2.0 fehlklassifiziert (API-0.9.0-Tertiärindikator
  4122+4126). Modbus und Web stimmen überein; die fehlenden PV-/Hausverbrauchs-
  Vorgabewerte sind wieder vorhanden.
- **#171 Dienste nach Reload:** alle 6 Domain-Services (`set_external_climate`,
  `set_system_mode`, `acknowledge_errors`, `write_register`, `start_dhw_boost`,
  `cancel_dhw_boost`) überdauern Reload/Unload ohne Core-Neustart.
- **#172 Schreibbare GLT-Ziele bei Sentinel:** Number/Select/Switch mit
  `hide_unused_registers: true` bleiben bei `-1`/`255`/`65535` erstellt und
  verfügbar (Zustand `unknown`), statt zu verschwinden.
- **BL-003:** berechnete Sensoren (COP, Spreizung) melden `unknown` statt
  `unavailable`, wenn die Quellen vorhanden aber der Wert unterdrückt ist.
- **BL-005:** Sub-Geräte-`via_device`-Referenzen lösen immer auf (Hauptgerät
  wird vorab angelegt) – keine HA-2025.12-Warnung mehr.

### Changed

- **Sentinel-Authorität in der API:** `is_register_unused` nutzt ausschließlich
  `RegisterDef.effective_sentinel_values`; die Integrationssseitige
  `-1/255/65535`-Heuristik und `NEGATIVE_ONE_VALID_REGISTERS` entfallen.
- **Setup/Erkennung:** realer Config-Flow (Verbindungstest + Web-Supplement-
  Erkennung) verifiziert; Nav10 wird sicher erkannt.

### Verified live (read-only)

Setup über echten Config-Flow, 182 Entities, 6/6 Dienste nach Reload,
#172-Ziele verfügbar, 60-min-Stabilität ohne Schreibzugriff; ruff/mypy clean,
HASS pytest 963, API pytest 306.

## [0.8.7] - 2026-07-26

Sentinel authority: the "unused / not configured" classification is now
data-driven from `idm-heatpump-api` instead of the integration's numeric
heuristic.

> **Compatibility:** API pin updated to `idm-heatpump-api[web]==0.8.7`.
> Entity unique IDs, entity IDs, register addresses, and write paths are unchanged.

### Changed

- **API is the single authority for sentinel values (SENT-01/SENT-02).**
  `IdmCoordinator.is_register_unused` now uses the API's
  `RegisterDef.effective_sentinel_values` (explicit per-register declaration or
  the datatype default: FLOAT `-1.0`, UCHAR `255`, UINT16 `65535`, INT16
  `-1`/`-32768`) as the only unused classification. The previous integration-side
  `-1`/`255`/`65535`/`-32768` heuristic and the `NEGATIVE_ONE_VALID_REGISTERS`
  exception list are no longer evaluated (the API now encodes both, including the
  pump-status opt-out where `-1` means "off"). A documented enum state still
  takes precedence over a sentinel (an enum value listed in `enum_options` is
  shown, not hidden). Behavior for the live device is unchanged; the filter is
  now device-specific and centralized.

### Fixed

- **Pump-status `-1` ("off") handling moved to the API.** The 10 pump-status
  registers now declare their sentinel explicitly in `idm-heatpump-api` 0.8.7, so
  the integration no longer needs its hard-coded exception list.
- **Calculated sensors report `unknown` instead of `unavailable` when their
  sources are present but the value is suppressed (BL-003 / #135).** COP and the
  temperature-delta sensors stay available while the heat pump is idle or a value
  is out of range; only genuinely missing/NaN sources make them unavailable.
- **Sub-device `via_device` references always resolve (BL-005).** The main device
  is pre-created from its stable identifier before platforms are forwarded, so
  heating-circuit/DHW/module sub-devices no longer trigger the HA
  `non-existing via_device` warning (HA 2025.12 will reject it).

## [0.8.6-beta.2] - 2026-07-26

Beta 2 of the 0.8.6 line. Verified end-to-end against a live Navigator 10
controller (firmware `NAV10_20.24-880-g265e09c4a`) in a strict read-only Docker
test bench (read-only Modbus, HTTP and Navigator-10 WebSocket proxies). No
write ever reached the heat pump during the test.

> **Compatibility:** API pin updated to `idm-heatpump-api[web]==0.8.6`.
> Entity unique IDs, entity IDs, register addresses, and write paths are unchanged.

### Fixed

- **Navigator 10 in standby without a booster is no longer misclassified as
  Navigator 2.0 (#170, live regression found during this test).** A genuine
  Navigator 10 whose `power_limit_hp` (4108) is inactive in standby and which
  has no booster configured (`booster_fault` 4001 = 255) was misdetected as
  Navigator 2.0 after the 0.8.5 booster-sentinel tightening, so the wrong
  register map and the wrong (HTTP) web client were selected. `idm-heatpump-api`
  0.8.6 adds a strict tertiary indicator: the Navigator-10-only power-measurement
  registers `power_consumption_hp` (4122) and `thermal_power_flow_sensor` (4126)
  must BOTH respond. Navigator 2.0 controllers (incl. IDM Terra SWM) reject
  these with Modbus Exception 2, so the discriminator stays safe. On the test
  device Modbus now reports `Navigator 10` and agrees with the web interface
  (no model conflict). The PV-surplus, PV-production and household-consumption
  setpoints from #170 are present and addressable.

### Verified live (read-only)

- **#170 model conflict:** Modbus and the Navigator 10 web interface now agree
  on `Navigator 10` (previously Modbus misreported `Navigator 2.0`). The
  structured `model_conflict` diagnostics block reports `conflict: false`.
- **#171 service lifecycle:** all six domain services
  (`set_external_climate`, `set_system_mode`, `acknowledge_errors`,
  `write_register`, `start_dhw_boost`, `cancel_dhw_boost`) remained registered
  across three consecutive config-entry reloads (REST
  `/api/config/config_entries/entry/{id}/reload`).
- **#172 writable sentinel targets:** with `hide_unused_registers: true` the
  writable GLT/PV entities `hc_a_ext_room_temp`, `ext_humidity` and
  `ext_outdoor_temp` (which read the `-1.0` sentinel) stay created and
  available, reporting `unknown` state instead of going `unavailable`.
- **Read-only enforcement:** all Modbus and Navigator 10 WebSocket traffic was
  routed through read-only proxies. The only blocked write attempts recorded
  were the deliberate synthetic proxy-block verifications (Modbus FC06 to the
  outdoor-temperature register; Nav10 `setting/save`); zero write attempts from
  Home Assistant or the real test workflow reached the heat pump.

### Changed

- **API pin bump to `idm-heatpump-api[web]==0.8.6`** for the upstream
  Navigator 10 standby-detection fix (#170).

## [0.8.6-beta.1] - 2026-07-25

Beta 1 of the 0.8.6 line: fixes the three issues reported on 2026-07-25
(#170, #171, #172) and pulls the upstream model-detection fix for #170.

> **Compatibility:** API pin updated to `idm-heatpump-api[web]==0.8.5`.
> Entity unique IDs, entity IDs, register addresses, and write paths are unchanged.

### Fixed

- **Domain services survive entry reload (#171).** `set_external_climate`,
  `set_system_mode`, `acknowledge_errors`, and `write_register` are no longer
  removed when a single config entry is unloaded or reloaded; they remain
  registered and callable without a Home Assistant core restart. DHW-Boost
  services keep their separate entry-scoped lifecycle. Workaround previously
  required: restart Home Assistant after an options change. Verified by
  lifecycle-invariant regression tests.
- **Writable GLT/PV targets stay addressable under a sentinel (#172, setpoint
  part of #170).** When `hide_unused_registers` is enabled, writable Number,
  Select, and Switch entities whose current value is an unset sentinel
  (`-1.0`, `255`, `65535`, `-32768`) remain created and available as write
  targets, reporting unknown state instead of a fabricated value. Read-only
  sensors, dual-exposed sensor views, and genuinely absent or Illegal-Data-Address
  registers keep the existing filter. The workaround
  (`hide_unused_registers: false`) is no longer needed for this defect. Verified
  by setup, runtime, reload and optimistic-write regression tests.
- **Model detection no longer misclassifies Navigator 2.0 as Navigator 10 (#170
  model part).** `idm-heatpump-api` 0.8.5 validates the `booster_fault` register
  (4001): a `0xFFFF`/255 "not configured" sentinel is no longer treated as a
  Navigator 10 signal, so a Navigator 2.0 that answers 4001 with a sentinel is
  correctly classified. Diagnostics also emit a structured, redacted
  `model_conflict` block (selected/stored Navigator family, web variant,
  firmware evidence, manual override, conflict flag) and redact the
  myIDM/serial identifier. The missing PV-surplus, PV-production and
  household-consumption setpoints from #170 are restored via the #172 fix.

### Changed

- **API pin bump to `idm-heatpump-api[web]==0.8.5`** for the upstream Navigator
  2.0 model-detection fix (#170). A genuine Navigator 10 **without** a
  configured booster (4001 = 255) now relies on the primary 4108 power-limit
  indicator or the web-firmware reconciliation instead of the sentinel-only
  4001 fallback; the manual model override remains available as a final
  escape hatch.

## [0.8.5] - 2026-07-23

First stable release of the 0.8.5 line. It consolidates the eight beta
candidates (`0.8.5-beta.1` through `0.8.5-beta.8`) plus the final i18n and
stability fixes that closed the 0.8.5 stable code review. Entity unique IDs,
entity IDs, register addresses, write paths and the active Modbus transport
remain unchanged from 0.8.4.

> **Compatibility:** API pin updated to `idm-heatpump-api[web]==0.8.4`.
> Entity unique IDs, entity IDs, register addresses, and write paths are unchanged.

### Added

- **Manual Navigator model override.** A new option lets the user pin the
  detected Navigator model (Auto / Navigator 10 / Navigator 2.0 / Navigator Pro)
  when auto-detection is ambiguous. The override feeds the API-side model-gated
  register and write checks.
- **Native Climate, Water Heater and Button platforms** (carried over from
  0.8.4) continue to cover heating circuits A–G, zone-module rooms, the DHW
  target with current-temperature readback, error acknowledgement and the
  restart-safe DHW boost.
- **Restart-safe DHW boost** with `idm_heatpump.start_dhw_boost` and
  `idm_heatpump.cancel_dhw_boost` services plus start/cancel button entities.
  The boost state is persisted across Home Assistant restarts and restored
  automatically; only the DHW setpoint and system-mode registers are owned
  during a boost.
- **Optional device hierarchy.** Heat pump, DHW controller and zone modules are
  exposed as separate sub-devices when the corresponding registers are present,
  keeping the single-device layout available as a fallback.
- **Entity-aware Modbus polling** that skips disabled entities, plus a polling
  plan diagnostic.
- **Momentary COP sensor** and **operation-cycle analysis** (compressor and
  defrost restart-safe counters).
- **Navigator web binary sensors** for online/regler-online state.

### Changed

- **API pin bumped to `idm-heatpump-api[web]==0.8.4`.** Brings sentinel-aware
  heating-circuit mode probes, a robust Navigator 10 vs 2.0 differentiator for
  Terra SWM firmwares, automatic cascade capability detection, and Navigator 10
  heating-circuit web data for circuits B–G.
- **Home Assistant model decision mirrored back into the API client.** Manual
  overrides and unambiguous later web corrections now also apply to the API's
  model-dependent register and write checks, not just to the integration's
  entity generation.
- **Climate and water-heater controls publish their supported target step.**
  Heating-circuit and zone-room climates expose `0.5 °C`; the integer-backed
  domestic-hot-water target exposes `1 °C`.
- **Modbus-Register wiki page regenerated** against the pinned API `0.8.4`
  (was previously frozen at `0.7.6`).
- **Repository cleanup.** Removed the abandoned `.planning/` GSD artifacts, the
  stale root `ROADMAP.md`, orphaned `test_read_only.py`, and several transient
  cross-repo AI handoff documents. The public website roadmap link now points
  at the live `docs/dev/heatpump-feature-roadmap.md`.
- **README and `docs/ha-core-integration-page.md`** now list all eight
  platforms (sensor, binary_sensor, number, select, switch, climate,
  water_heater, button) and the complete service set, including the DHW boost
  actions.

### Fixed

- **Integer Modbus numbers no longer offer invalid fractional values.** Number
  entities now derive a `1` step from integer register datatypes instead of
  applying the generic `0.5` default. Fixes heating/cooling limit inputs and
  every writable UCHAR/INT8/INT16/UINT16/BITFLAG register ([#158](https://github.com/Xerolux/idm-heatpump-hass/issues/158)).
- **Terra SWM / Navigator 2.0 was misdetected as Navigator 10.** The register
  `power_limit_hp` (address 4108) was treated as a Navigator-10 indicator even
  when answered with a sentinel (`-1.0`/`0.0`). Detection now requires a
  plausible, configured power-limit value (>0 kW) before switching to the
  Navigator 10 register block. **Fix in `idm-heatpump-api` 0.8.3**. Behebt Issue #44.
- **Water heater entity ignored the unused-register sentinel.** When the DHW
  registers reported `-1.0`, the entity displayed `-1 °C` as a live temperature
  instead of becoming unavailable. The entity now hides whenever its current or
  target register is flagged unused, matching the climate platform behaviour.
- **DHW boost exposed hardcoded German strings to English users.** All
  `DhwBoostError` messages and the boost button names are now routed through
  Home Assistant translation keys (`dhw_boost_*` in `strings.json`/`en.json`/
  `de.json`); the multi-device service error reuses the existing
  `multiple_entries_select_entry` key.
- **DHW boost let `DhwBoostError` escape from timeout/target-reached restore.**
  Both restore paths in `_async_evaluate` now swallow the error after recording
  the recovery state, matching the recovery-retry pattern, so a failing restore
  no longer surfaces as an unhandled task exception.
- **Prepared Modbus transport contract distinguishes FC04 and FC03.** The
  dormant contract (still not wired into the runtime) supports separate Input
  and Holding Register read operations and accepts only slave IDs 1–247.

### Known limitation

- **Home Assistants experimental `modbus_connection` is not yet used.** The
  prepared transport contract is intentionally inert; the existing
  `IdmModbusClient` remains the active and tested runtime path until the
  Home Assistant shared-connection interface is finalized.

## [0.8.5-beta.8] - 2026-07-23

Eighth beta preview of the upcoming 0.8.5 stable release. This is a release
metadata and documentation refresh for the latest beta candidate; runtime code,
entity unique IDs, entity IDs, register addresses, write paths, and the tested
API pin remain unchanged.

> **Compatibility:** API pin unchanged at `idm-heatpump-api[web]==0.8.4`.
> This release only advances the integration beta version and synchronizes the
> release, wiki, and documentation references for the new candidate.

### Changed

- **Bump integration beta version to `0.8.5-beta.8`.** The manifest, release
  evidence, changelog, and wiki pages now reference the latest beta candidate
  consistently.

## [0.8.5-beta.7] - 2026-07-22

Seventh beta preview of the upcoming 0.8.5 stable release. Keeps API-side
model-gated validation aligned with Home Assistant's final model decision and
corrects the dormant transport contract prepared for a future shared Modbus
connection.

> **Compatibility:** API pin unchanged at `idm-heatpump-api[web]==0.8.4`.
> Entity unique IDs, entity IDs, register addresses, and the active Modbus
> transport are unchanged.

### Fixed

- **Die endgültige Home-Assistant-Modellerkennung wird in den API-Client
  zurückgespiegelt.** Modellabhängige Register- und Schreibprüfungen verwenden
  damit auch nach einem manuellen Override oder einer eindeutigen Web-Korrektur
  das von der Integration bestätigte Navigator-Modell.
- **Der vorbereitete Modbus-Transportvertrag unterscheidet FC04 und FC03.** Der
  weiterhin nicht produktiv eingebundene Vertrag unterstützt getrennte Input-
  und Holding-Register-Leseoperationen und akzeptiert nur Slave-IDs von 1 bis
  247.

### Known limitation

- **Home Assistants experimentelle `modbus_connection` wird noch nicht
  verwendet.** Der vorhandene `IdmModbusClient` bleibt der aktive und getestete
  Laufzeitpfad; die Transportumstellung folgt erst nach Freigabe der
  Home-Assistant-Schnittstelle.

## [0.8.5-beta.6] - 2026-07-22

Sixth beta preview of the upcoming 0.8.5 stable release. Corrects invalid
fractional controls for integer-backed Modbus registers and aligns all Home
Assistant temperature controls with the device-supported input increments.

> **Compatibility:** API pin unchanged at `idm-heatpump-api[web]==0.8.4`.
> Entity unique IDs, entity IDs, register addresses, and write paths are unchanged.

### Fixed

- **Integer Modbus numbers no longer offer invalid fractional values.** Number
  entities now derive a `1` step from integer register datatypes instead of
  applying the generic `0.5` default. This fixes heating limits (`0..50 °C`)
  and cooling limits (`0..36 °C`) for heating circuits A–G and prevents the
  same invalid UI input for every writable `UCHAR`, `INT8`, `INT16`, `UINT16`,
  and `BITFLAG` register ([#158](https://github.com/Xerolux/idm-heatpump-hass/issues/158)).
- **Climate and water-heater controls now publish their supported target step.**
  Heating-circuit and zone-room climates expose `0.5 °C`; the integer-backed
  domestic-hot-water target exposes `1 °C`. This closes the remaining UI paths
  that could otherwise submit unsupported fractional values.

## [0.8.5-beta.5] - 2026-07-22

Fifth beta preview of the upcoming 0.8.5 stable release. Upgrades the PyPI API
dependency requirement to `idm-heatpump-api[web]==0.8.4` and updates model detection
probing handling across the integration adapter.

> **Compatibility:** Pinned API updated to `idm-heatpump-api[web]==0.8.4`.
> Entity unique IDs, entity IDs, registers and write paths are unchanged.

### Changed

- **Bump `idm-heatpump-api[web]` pin to `0.8.4`.** Brings in library improvements for
  Modbus model detection (sentinel-aware heating circuit mode register probes, robust
  Navigator 10 vs 2.0 differentiator checks for Terra SWM firmwares, and automatic
  cascade capability detection).
- **Model Info Feature Set Alignment.** Updated `_model_info_from_detected_name` and
  `model_info_from_flags` to explicitly populate feature sets on fallback `IdmModelInfo`
  instances matching library feature flags (`FEATURE_CASCADE`, `FEATURE_HEATING_CIRCUITS`,
  `FEATURE_ZONE_MODULES`, etc.).

## [0.8.5-beta.4] - 2026-07-22

Fourth beta preview of the upcoming 0.8.5 stable release. This release
focuses on **HA Core submission preparation**, entity-aware polling,
EEPROM write safety, and documentation completeness.

> **Compatibility:** API pin unchanged at `idm-heatpump-api[web]==0.8.3`.
> Entity unique IDs, entity IDs, registers and write paths are unchanged.

### Added

- **Entity-aware polling now wired as main path.** The `EntityAwarePollingManager`
  is now activated from `__init__.py` after all platforms have registered their
  entities, reducing Modbus traffic to only registers needed by enabled entities.
  The `_ALWAYS_REQUIRED` set ensures internal registers (alarms, compressor
  status, operating mode) remain polled regardless of UI entity state.
- **Write cooldown protection.** The coordinator now tracks last-write timestamps
  per register address and warns when the same address is written within a 5-second
  window. This helps detect runaway automation loops before they cause hardware
  EEPROM wear.
- **`suggested_display_precision` inference.** All Modbus-backed sensor entities
  now declare a display precision based on their unit (°C → 1, kW → 2, kWh → 1,
  L/min → 1, % → 0). Improves dashboard rendering consistency.
- **DHW boost services** (`start_dhw_boost`, `cancel_dhw_boost`) documented in wiki.

### Fixed

- **`heat_sink_flow_rate` missing `state_class=MEASUREMENT`.** Root cause was a
  unit-string case mismatch (`"l/min"` vs `"L/min"`) in `SENSOR_METADATA`.
- **`controller_online_hours` web sensor** now correctly receives
  `state_class=TOTAL_INCREASING` by adding its unit (`"h"`) to `_WEB_VALUE_UNITS`.
- **Technician code timezone.** Code calculation now uses `dt_util.now()` (HA
  configured timezone) instead of `datetime.now()` (host local time), fixing
  incorrect codes on Docker containers running in UTC.
- **EEPROM documentation corrected.** Removed false claim of automatic 1/minute
  write enforcement for 88 EEPROM registers. Replaced with honest description of
  the new write cooldown warning.

### Changed

- **Wiki:** Climate, Water Heater, and Button platforms now fully documented in
  Entities.md, Home.md platforms table, and sidebar navigation.
- **`quality_scale.yaml`:** Added `entity-state-class` and
  `entity-suggested-display-precision` rules (both `done`).
- **`Known-Limitations.md`:** Removed obsolete "Climate entity not exposed" note;
  updated EEPROM section with accurate write cooldown description.

## [0.8.5-beta.3] - 2026-07-22

Third beta preview of the upcoming 0.8.5 stable release. It contains the
manual Navigator model override (from beta.3-rc) and, more importantly,
**fixes the automatic model detection for IDM Terra SWM / Navigator 2.0
controllers** that were misclassified as Navigator 10 and failed setup.

> **Compatibility:** API pin updated to `idm-heatpump-api[web]==0.8.3`.
> Entity unique IDs, entity IDs, registers and write paths are unchanged.
> Existing Navigator 10 and Navigator Pro installations behave exactly as
> before.

### Fixed

- **Modellerkennung: Terra SWM / Navigator 2.0 wurde fälschlich als Navigator 10 erkannt.** Bisher wurde das Register `power_limit_hp` (Adresse 4108) als Navigator-10-Indikator genutzt, wobei bereits das bloße Antworten als Indikator gewertet wurde. Einige Navigator-2.0-Regelungen – namentlich die IDM Terra SWM – beantworten diese Adresse mit einem Sentinel-Wert (`-1.0` oder `0.0`) anstatt sie abzulehnen. Dadurch wurde die Anlage als Navigator 10 klassifiziert und das Setup brach beim Poll des Navigator-10-only-Registerblocks (ab Adresse 4001) mit Modbus-Ausnahmecode 2 ab. Die Erkennung wertet jetzt nur noch plausible, konfigurierte Power-Limit-Werte (>0 kW) als Navigator-10-Indikator. **Fix in `idm-heatpump-api` 0.8.3** (PR Xerolux/idm-heatpump-api#65). Behebt Issue #44.

### Added

- **Optionale manuelle Navigator-Modell-Auswahl.** Im Einrichtungs- und
  Reconfigure-Dialog gibt es ein neues, unter „Erweitert" verstecktes Feld
  „Navigator-Modell" mit den Optionen *Automatisch (empfohlen)*,
  *Navigator 10*, *Navigator 2.0* und *Navigator Pro*. Standard ist
  *Automatisch* – das Verhalten ändert sich für bestehende Installationen
  nicht. Die Option ist nur als Notnagel gedacht, falls die automatische
  Erkennung für eine Anlage einmal nicht korrekt arbeitet; eine falsche
  manuelle Auswahl kann die Registerauswahl verschlechtern. Ein gesetzter
  Override gewinnt verlässlich über die Modbus- und Web-Erkennung, verändert
  aber keine Unique IDs, Entity-IDs, Register oder Schreibpfade.

### Changed

- **API-Pin aktualisiert:** `idm-heatpump-api[web]==0.8.1` → `==0.8.3`. Die
  neue API-Version enthält den Erkennungs-Fix sowie die binären
  Register-Metadaten aus 0.8.2.

## [0.8.5-beta.2] - 2026-07-21

Second beta preview of the upcoming 0.8.5 stable release. It bundles the
follow-up cleanup work on top of 0.8.5-beta.1 (#152): hardens the
expert-default entity profile, closes a metadata-bypass gap and fixes the
lint regression introduced with that audit.

> **Compatibility:** Existing entity-registry entries are not retroactively
> changed by Home Assistant. The profile only affects the default state of
> newly created entities. Entity unique IDs, entity IDs, registers, write
> paths and the API pin (`idm-heatpump-api[web]==0.8.1`) are unchanged.

### Changed

- **Expert-Default-Profil für generierte Sensoren.** Seltene technische
  Register, die nicht explizit in `SENSOR_METADATA` gepflegt sind
  (z. B. `booster_*`, `cascade_*`, `*_relay`, `*_pump_*`, `*_valve`,
  `*_stage`, `service*`, `raw_*`), werden bei der Neuanlage standardmäßig
  deaktiviert (`entity_registry_enabled_default=false`). Core-Messwerte und
  alle explizit gemappten Sensoren sind hiervon nicht betroffen – explizite
  `enabled_by_default`-Werte in den Metadaten haben weiterhin Vorrang.
  Bereits vorhandene Entity-Registry-Einträge werden durch HA nicht
  nachträglich geändert; Nutzer können die Sensoren wie gewohnt manuell
  aktivieren. Dies korrigiert gleichzeitig eine Lücke, bei der
  unvollständige Metadaten-Dicts das Profil ungewollt umgangen haben.

### Fixed

- **Ruff-Lint-Fehler (E302)** in `adapter_metadata.py` durch fehlende
  Leerzeile zwischen Importblock und `EntityProfile`-Klassendefinition.
- **Profil-Lücke in `make_sensor_description`.** Bisher wurde
  `entity_enabled_by_default` bei belegtem Metadaten-Dict komplett umgangen,
  sodass das Profil für den produktiven Pfad nie griff. Jetzt gilt:
  expliziter `enabled_by_default`-Schlüssel gewinnt, ansonsten greift das
  Profil. Durch neue Tests für den produktiven Pfad abgesichert.

## [0.8.5-beta.1] - 2026-07-20

This is the first beta preview of the upcoming 0.8.5 stable release. It bundles
seven feature PRs merged since 0.8.4 (#134, #136, #137, #138, #139, #140, #147)
and is intended for soak testing on real installations before a stable tag.

> **Compatibility:** Existing installations keep their previous one-device view
> and behaviour after the config-entry migration. Device hierarchy, polling
> optimization, web binary sensors, operation analysis and DHW boost are only
> exposed when their registers are actually detected. Entity unique IDs,
> entity IDs, registers, write paths and the API pin
> (`idm-heatpump-api[web]==0.8.1`) are unchanged.

### Added

- **Calculated sensors.** Wärmepumpen-Spreizung (Vorlauf minus Rücklauf),
  Wärmequellen-Spreizung (Eintritt minus Austritt) und Warmwasser-Abweichung
  (Ist minus Soll) werden nur dann angelegt, wenn alle Quellregister vorhanden
  sind; fehlende, nicht endliche oder unplausible Quellen führen zu
  `unavailable` statt zu einem irreführenden Nullwert.
- **Momentary COP (Coefficient of Performance).** Dimensionsloser Sensor, der
  das Verhältnis aus thermischer Abgabeleistung (`thermal_power_flow_sensor`)
  und elektrischer Aufnahmeleistung (`power_consumption_hp`) bildet. Der
  Sensor folgt der Roadmap-Regel aus Issue #135 (**keine Schätzwerte als
  Messwerte**): `unavailable`, solange eine Quelle fehlt, nicht endlich, `0`
  oder unterhalb der 50-W-Schwelle für sinnvollen Betrieb ist. Die
  COP-Quellregister wurden gegen eine reale Navigator 10 verifiziert.
  `CalculatedSensorDefinition` wurde um optionale Einheit und Geräteklassse
  erweitert, sodass auch dimensionslose Verhältnisse abgebildet werden können.
- **Navigator web states as binary sensors.** Verdichter-, Pumpen-,
  Anforderungs-, Sperr- und Störzustände aus dem optionalen Navigator-Webzugriff
  werden als echte Binary-Sensoren ausgegeben, mit passenden Home-Assistant-
  Geräteklassen und deutschen sowie englischen Übersetzungen. Unbekannte oder
  mehrdeutige Werte bleiben `unavailable`, anstatt einen Betriebszustand zu
  erfinden.
- **Optional device hierarchy.** Heizkreise, Zonenmodule und einzelne Räume
  können als getrennte Home-Assistant-Geräte organisiert werden; Heizkreisgeräte
  werden über `via_device` mit dem IDM-Navigator verbunden, Räume hängen unter
  ihrem Zonenmodul. Erkannte Solar-, ISC-, Kaskaden- sowie
  Bivalenz-/Booster-/E-Heizungs-/Zweitwärmeerzeuger-Register landen in eigenen
  Untegeräten. Nicht mehr benötigte Hierarchiegeräte werden kontrolliert vom
  Config Entry gelöst, wenn die Option deaktiviert oder die Anlagenkonfiguration
  geändert wird.
- **Restart-safe cycling, defrost and operation analysis.** Beobachtete
  Wärmepumpentakte mit Gesamtwert seit Aktivierung, Tageswert und rollierenden
  2-/4-Stunden-Fenstern; aktuelle, letzte und durchschnittliche
  Verdichter-Taktlaufzeit; Abtauvorgänge, Tageswert, letzter Abtaustart und Zeit
  seit der letzten Abtauung; Betriebsanteile für Heizen, Warmwasser, Kühlen und
  Abtauen auf Basis von `hp_operating_mode`; konfigurierbare Kurz-Takt-Schwelle
  und Binary-Sensor für den letzten vollständig beobachteten Verdichtertakt.
  Persistenz läuft über Home Assistants `Store`-Helper. Der erste Snapshot nach
  Einrichtung oder Neustart stellt nur den Zustand fest und erzeugt keinen
  künstlichen Verdichterstart oder Abtauvorgang; als Gesamtwerte werden
  ausdrücklich nur seit Aktivierung beobachtete Ereignisse ausgegeben.
- **Entity-aware Modbus polling.** Nach dem Plattform-Setup wird aus den
  aktivierten Home-Assistant-Entitäten ein deduplizierter Polling-Plan
  aufgebaut; berechnete Sensoren, Klima-Entitäten und der Warmwasserbereiter
  deklarieren ihre zusätzlichen Quellregister. Entity-Registry-Änderungen
  werden entprellt übernommen. Kommunikations-, Alarm-, Betriebsanalyse- und
  Warmwasser-Wiederherstellungsregister bleiben immer aktiv.
- **Safe DHW boost.** Start- und Abbruchbutton für einen temporären
  Warmwasser-Boost; Aktion `idm_heatpump.start_dhw_boost` (Zieltemperatur
  35–65 °C, max. Laufzeit 5–240 Minuten) und `idm_heatpump.cancel_dhw_boost`.
  Status, Ziel, Isttemperatur, Startzeit, Deadline und Abschlussgrund stehen
  als Attribute bereit. Systemmodus und bisheriger Warmwasser-Sollwert werden
  vor dem ersten Schreibzugriff persistent gespeichert und bei Zielerreichung,
  Timeout, manuellem Abbruch, Schreibfehler, Reload oder Integration-Unload
  exakt wiederhergestellt; nach einem unerwarteten HA-Neustart wird ein
  gespeicherter aktiver Boost zuerst sicher zurückgesetzt.
- Technical roadmap under `docs/IMPLEMENTATION_TODO.md`.

### Changed

- Wichtige Temperaturen und Wärmemengenzähler werden als primäre Gerätewerte
  statt pauschal als Diagnose-Entitäten dargestellt.
- Binary-Sensoren erhalten passendere Geräteklassen für Störung, Verbindung,
  Sperre, Heizen, Kühlen und laufende Aggregate.
- Boolesche Webwerte werden nicht mehr zusätzlich als normale Sensoren angelegt.

### Fixed

- Negative IDM-Statuswerte wie `-1` werden nicht mehr durch `bool(-1)` fälschlich
  als aktiv angezeigt.
- Binary-Sensor-Auswertung berücksichtigt Sentinel-Werte und ist auf explizite
  On-/Off-Werte, Bitmasken und Active-Low-Metadaten vorbereitet.

## [0.8.4] - 2026-07-19

### Fixed

- **Climate: `hvac_action` never reported heating/cooling.** `IdmHeatingCircuitClimate` read `coordinator.data["heatpump_status"]`, but the register is published under its real name `hp_operating_mode`, so the action always fell back to `IDLE`. The entity now reads the correct key.
- **Climate/Water heater ignored register min/max bounds.** Both platforms checked for a non-existent `min_value`/`max_value` attribute on `RegisterDef` (which exposes `min_val`/`max_val`), so `min_temp`/`max_temp` always fell back to the hard-coded defaults instead of the register's configured range.

### Changed

- **Unified write path for climate & water_heater.** `climate.py` and `water_heater.py` previously wrote to the heat pump via `coordinator.client.write_register` directly and replicated optimistic-update/revert logic by hand. They now route through `IdmCoordinator.async_write_register` — the same centralized path already used by `button.py`, `number.py`, `select.py` and `switch.py` — so they inherit alias-aware optimistic updates, the `write_rejected` repair issue on failure, and the scheduled background refresh. This removes the duplicated logic and the inconsistent error handling between platforms.
- **Zone-module room relay is now a `binary_sensor`.** The per-room relay status (`zm{z}_room{r}_relay`) was previously exposed as a numeric sensor showing `0`/`1`. It is now routed to the `binary_sensor` platform and renders as `on`/`off`, with device class `Running` and a toggle-switch icon. Requires the bundled `idm-heatpump-api[web]==0.8.1`, where the relay register is flagged `binary=True` (matching the existing library convention for UCHAR status bits like compressor and demand signals). The integration keeps a name-based fallback so older API releases that still report the relay as non-binary are routed correctly as well. Closes #128.
- Pin `idm-heatpump-api[web]` to `0.8.1`.

### Added

- **Unit tests for `button`, `climate` and `water_heater`.** These three platforms were registered in `PLATFORMS` but had no tests at all (0 % coverage). Added `tests/test_platforms_climate.py` (43 tests) plus the `button`/`climate`/`water_heater` HA base-class stubs in `conftest.py` needed to exercise them. Coverage for the three modules is now 100 % / 91 % / 98 % respectively.

## [0.8.3] - 2026-07-16

### Changed

- Pin `idm-heatpump-api[web]` to `0.8.0`. The release picks up two library-side improvements that take effect automatically, with no integration code change:
  - **Non-contiguous heating-circuit detection:** `detect_model()` now recognises setups where individual circuits are unconfigured (e.g. only HK A and HK D installed), probing the active operating-mode registers 1498–1504 as a second presence signal instead of early-breaking after two sentinel slots.
  - **Navigator 10 web client – heating circuits B–G:** flow temperature, pump and mixer for circuits B–G are now mapped (previously only HK A and HK C were exposed).
  - Also consumes the Navigator 2.0 IPv4/IPv6 IP-literal cookie handling fix from API 0.7.7.

## [0.8.2] - 2026-07-12

### ⚠️ WICHTIGE HINWEISE ZUM UPDATE (BREAKING CHANGES)

Das direkte Update von v0.8.1 auf v0.8.2 enthält **keine zusätzlichen Breaking Changes**. Wenn ihr von v0.7.4 oder älter auf eine v0.8-Version aktualisiert, gelten weiterhin diese wichtigen Änderungen:

1. **Web-Login per Netzwerk & PIN aktivieren:**
   Die Integration bietet jetzt den Web-Fallback an. Damit dieser (oder spätere Web-Features) funktioniert, müsst ihr an eurer IDM den lokalen Webzugriff im Netzwerk aktivieren und **einmalig eine PIN in der Wärmepumpe vergeben**. Diese PIN muss dann auch in der Integration unter „Konfigurieren“ eingetragen werden.
2. **Fest gepinnte API-Version (`idm-heatpump-api[web]==0.7.6`):**
   Das Update verwendet die getestete API-Version 0.7.6. Sie behebt unter anderem den kritischen Bug #109 (Kühlgrenze / Batch-Read-Kollision), der falsche Werte wie `200` liefern konnte.
3. **Neue `climate`- und `water_heater`-Plattformen:**
   Native Home-Assistant-Klima- und Warmwasser-Entitäten ergänzen beziehungsweise ersetzen bisherige einzelne Sensoren, Numbers oder Skripte für Betriebsarten und Solltemperaturen.
4. **Entfernte Entität `ext_demand_brine_pump_m16`:**
   Diese Entität wurde entfernt, da das zugehörige Register in der offiziellen IDM-Dokumentation nicht mehr existiert.
5. **Fehlertolerantes Polling:**
   Nicht unterstützte optionale Register werden isoliert. Dadurch können sich Verfügbarkeit und Verhalten bisher flackernder oder unpassender Entitäten ändern.
6. **Geänderte Unique IDs:**
   Die Integration verwendet nicht mehr die IP-Adresse als Basis der Unique ID. In seltenen Fällen kann Home Assistant Entitäten beim Update neu zuordnen.

> 🛑 **WICHTIGER HAFTUNGSAUSSCHLUSS / DISCLAIMER** 🛑
>
> Dieses Projekt ist eine **inoffizielle Community-Integration** und steht in keinerlei Verbindung zu IDM Energiesysteme GmbH. Die Nutzung erfolgt **ausschließlich und komplett auf eigene Gefahr!** Wir übernehmen keine Haftung für Schäden, insbesondere durch das Schreiben von Modbus-Registern.

### 🛠️ Korrekturen

- Zeigt die nativen Klimaregler mit eindeutigen Namen wie **Heizkreis A** oder **Zone 1 Raum 1** an, statt beide auf den Namen der Wärmepumpe zurückfallen zu lassen.
- Benennt die Warmwasser-Entität verständlich als **Warmwasser**.
- Ersetzt den irreführenden, pauschalen Warmwasserstatus **Hochleistung** durch den passenden Home-Assistant-Modus **Wärmepumpe**.
- Vervollständigt die kanonischen englischen Entity-Texte für Klima, Warmwasser und „Störungen quittieren“, damit alle Übersetzungen zuverlässig aufgelöst werden.

### ✅ Validierung

- 691 Tests bestanden.
- Ruff-Linting und Formatprüfung bestanden.
- Strikte mypy-Typprüfung bestanden.
- Die getestete Abhängigkeit `idm-heatpump-api[web]==0.7.6` bleibt unverändert gepinnt.

## [0.8.1] - 2026-07-12

Diese Version ist das größte Update seit langem und bündelt die Ergebnisse aus über 30 Beta-Releases seit v0.7.4. Sie bringt massive Verbesserungen bei der Stabilität, komplett neue Plattformen und einen optionalen Web-Fallback!

> 🛑 **WICHTIGER HAFTUNGSAUSSCHLUSS / DISCLAIMER** 🛑
> 
> Dieses Projekt ist eine **inoffizielle Community-Integration** und steht in keinerlei Verbindung zu IDM Energiesysteme GmbH. Die Nutzung erfolgt **ausschließlich und komplett auf eigene Gefahr!** 
> 
> Wir übernehmen **keine Haftung** für Schäden an der Wärmepumpe, der Steuerung (Navigator) oder anderen Systemen, die durch die Nutzung dieser Software (insbesondere durch das Schreiben von Modbus-Registern) entstehen könnten. IDM Energiesysteme GmbH hat dieses Projekt weder autorisiert noch geprüft. **Jeder Nutzer ist selbst dafür verantwortlich, was an seine Heizung gesendet wird.**

### ⚠️ WICHTIGE HINWEISE ZUM UPDATE (BREAKING CHANGES)
Wenn ihr von v0.7.4 auf v0.8.1 aktualisiert, beachtet bitte Folgendes:

1. **Web-Login per Netzwerk & PIN aktivieren:**
   Die Integration bietet jetzt den Web-Fallback an. Damit dieser (oder spätere Web-Features) funktioniert, müsst ihr an eurer IDM zwingend den lokalen Webzugriff im Netzwerk aktivieren und **einmalig eine PIN in der Wärmepumpe vergeben**. Diese PIN muss dann auch in der Integration (unter Konfigurieren) eingetragen werden!
2. **Update auf die neueste API-Version (`idm-heatpump-api==0.7.6`):**
   Das Update pinnt die Integration fest auf die neue API-Version. Dies **behebt den kritischen Bug #109** (Kühlgrenze / Batch-Read-Kollision), der falsche Werte wie `200` geliefert hat. 
3. **Neue `climate` und `water_heater` Plattformen:**
   Wir haben jetzt native Home Assistant Klimakomponenten und Warmwasser-Komponenten. Alte, einzelne Sensoren oder Skripte für Modus/Solltemperaturen können schrittweise durch diese sauberen Plattformen ersetzt werden.
4. **Entfernte Entität `ext_demand_brine_pump_m16`:**
   Dieser Sensor wurde komplett entfernt, da er in der offiziellen IDM-Dokumentation nicht mehr existiert.
5. **Fehlertoleranz (Resilient Polling):**
   Manche Entitäten, die früher geflackert haben, weil ein fehlendes Register den ganzen Block lahmgelegt hat, sind jetzt stabil. Entitäten für Hardware, die ihr gar nicht habt, bleiben nun dauerhaft korrekt deaktiviert.
6. **Unique IDs der Integration geändert:**
   Wir nutzen nicht mehr die IP-Adresse als Unique-ID. In ganz seltenen Edge-Cases kann das dazu führen, dass Home Assistant die Wärmepumpe beim Update neu zuordnet.

### 🚀 Neue Features & Plattformen
- **Native Climate-Plattform:** Volle Unterstützung für alle Heizkreise (A-G) und Zonenräume (inklusive Modus-Steuerung und Temperatur-Vorgaben).
- **Native Water-Heater-Plattform:** Steuerung und Überwachung der Trinkwassererwärmung (DHW).
- **Fachmann-Ebene Codes (Technician Codes):** Neuer Sensor, der euch passend zur Uhrzeit den aktuellen PIN-Code für die Fachmann-Ebene am Navigator berechnet und direkt in Home Assistant anzeigt.
- **Klartext-Fehler:** Interne Wärmepumpen-Statusmeldungen werden jetzt als menschenlesbarer Text (statt nur als Zahlen-Code) angezeigt.
- **Acknowledge Errors Button:** Neue Entität, um Störungen an der Wärmepumpe direkt aus Home Assistant heraus zu quittieren.
- **Local Web-Client Fallback (`idm-heatpump-api[web]`):** Ist Modbus mal offline oder am Navigator deaktiviert, kann die Integration optional Sensordaten über die lokale Weboberfläche (PIN erforderlich) abrufen.
- **Raumtemperatur-Forwarding:** Übermittlung von Home-Assistant-Raumtemperaturen direkt an die Gebäudeleittechnik der IDM.

### 🛠️ Bugfixes & Stabilität
- **Kühlgrenzen-Bugfix (Issue #109):** Update auf die neueste `idm-heatpump-api==0.7.6` repariert überlappende Register (wie z.B. Kühlgrenze HK A, Feuchte).
- **Resilient Polling:** Gezieltes Herausfiltern nicht unterstützter Register statt Verwerfen des ganzen Blocks.
- **Verbesserte Fehlerdiagnose:** Klare "Repairs" (Reparatur-Hinweise) in Home Assistant bei DNS-Fehlern, Timeout oder schreibgeschützten Werten anstatt kryptischer Pymodbus-Fehler im Log.
- Diverse Async-Optimierungen und Verhinderung von unnötigem ERROR-Log-Spam bei kurzzeitigen Verbindungsabbrüchen.

## [0.8.1-beta.32] - 2026-07-12

### Added

- Add native `climate` platform supporting Heating Circuits (A-G) and Zone Rooms.
- Add native `water_heater` platform for Domestic Hot Water (DHW / Trinkwassererwärmer).
- Add native `button` platform with "Acknowledge Errors" (Störungen quittieren) button.

### Fixed

- Skip Git Bash dependent release contract tests when running tests locally on Windows.

## [0.8.1-beta.31] - 2026-07-11

### Fixed

- Replace duplicated low-level pymodbus connection errors with concise,
  actionable Home Assistant messages while retaining technical details in
  debug logs.
- Classify DNS failures, refused connections, timeouts, interrupted network
  paths, invalid Modbus responses, wrong slave IDs and unsupported firmware
  into targeted repair guidance.
- Distinguish Navigator web host, refused connection, timeout, authentication
  and invalid-response failures without interrupting normal Modbus polling.
- Explain register write failures caused by connection loss, write protection,
  invalid ranges, unsupported registers or invalid values.
- Create a dedicated repair issue when a Modbus connection succeeds but no
  usable register values are returned.
- Improve room-temperature forwarding errors with concrete source, range and
  connection checks.

### Localization

- Add complete German and English messages for the new communication, web and
  register-write error categories.

### Validation

- Pass all 672 tests, Ruff lint and format checks, strict mypy validation,
  Hassfest, CodeQL and dependency security checks.

### Dependencies

- Keep the tested `idm-heatpump-api[web]==0.7.6` pin; this release changes only
  integration-side error classification, diagnostics and translations.

## [0.8.1-beta.30] - 2026-07-11

### Fixed

- Keep web-only entries available by disabling empty Modbus coordinator polls;
  the independent local web polling loop remains responsible for refreshes.
- Propagate optimistic register writes to every entity alias sharing the same
  Modbus address so related controls do not remain stale until the next poll.
- Convert system-mode and error-acknowledgement write failures into translated
  Home Assistant errors instead of exposing raw Modbus exceptions.
- Publish web supplement data as atomic coordinator snapshots and preserve its
  metadata when a concurrent Modbus refresh replaces the main data snapshot.

### Validation

- Pass all 650 tests, Ruff lint and format checks, and strict mypy validation.

### Dependencies

- Keep the tested `idm-heatpump-api[web]==0.7.6` pin; these fixes are contained
  entirely in the Home Assistant integration.

## [0.8.1-beta.29] - 2026-07-11

### Fixed

- Detect both supported local Navigator web protocols during setup,
  reconfiguration or repair, persist the protocol that actually succeeds and
  keep normal runtime reconnects on that known protocol.
- Rebuild an expired or failed cached web session with the same Navigator
  client before reporting an authentication or transport failure.
- Treat local network code `0` as disabled web access instead of a rejected
  PIN.
- Redact the optional web host and PIN from diagnostics and expose only a safe
  web-error category without connection URLs or authorization query data.
- Select prerelease tags when generating the previous-release comparison so
  beta release notes cover only changes since the preceding beta.

### Documentation

- Explain that the optional web PIN is the Navigator's local network code, not
  a cloud password or two-factor code, including the controller menu path and
  protocol-detection lifecycle.
- Document GLT Monitor diagnosis, writable-control discovery, PV/energy-manager
  ownership, the signed INT16 battery-SOC exception and guarded external DHW
  request automation.
- Consolidate verified technical constraints, release gates and remaining
  hardware-evidence requirements in the project knowledge base and Wiki.

### Dependencies

- Keep the tested `idm-heatpump-api[web]==0.7.6` pin. No library change is
  required for this integration-side protocol-selection and documentation
  release.

## [0.8.1-beta.28] - 2026-07-11

### Fixed

- Route individually validated zone-room mode failures through the normal poll
  repair flow, isolate unsupported room addresses and omit invalid recovery
  values without discarding unrelated data.
- Quarantine room-mode registers when a plausible grouped value differs from
  the individual read, allowing the API to use one safe individual read on
  later polls instead of repeating both reads forever.
- Make the explicitly acknowledged `write_register` service compatible with
  the API's detected-model safety gate while retaining datatype and numeric
  validation; reject non-numeric service values before Modbus I/O.
- Pin the integration to the published and hardware-verified
  `idm-heatpump-api[web]==0.7.6` release.

### Documentation

- Correct batch size, Modbus function-code, room-count, sentinel and raw-write
  documentation and add explicit stable-release readiness criteria.

## [0.8.1-beta.27] - 2026-07-10

### Fixed

- Pin `idm-heatpump-api[web]` to hardware-verified release `0.7.5`, which
  recognizes unavailable optional-register sentinels instead of repeatedly
  quarantining, individually re-reading and warning about them.
- Use each API register's `sentinel_values` metadata in the integration's
  unused-register filter. This includes the observed `254` sentinel returned
  by unavailable external groundwater-pump demand registers.

### Validation

- Compared 170 Navigator 10 register definitions across 45 API batch groups
  with individual FC04 reads. No corrupt raw batch value was observed in 309
  comparisons; the unavailable values were identical in both read modes.

## [0.8.1-beta.26] - 2026-07-10

## IDM Heatpump v0.8.1-beta.26\n\n- Aktualisiert auf idm-heatpump-api 0.7.4.\n- Korrigiert die dokumentierten Navigator-Register und die Feuchtewert-Dekodierung.\n- Verbessert die Wiederherstellung nach Modbus-Verbindungsabbrüchen.\n\nHinweis: Beta-Release; bitte Rückmeldung zu Navigator 2.0 geben.

---

[Full changelog: v0.7.4...v0.8.1-beta.26](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.7.4...v0.8.1-beta.26)

---


## [0.8.1-beta.25] - 2026-07-10

### Fixed

- Pin the runtime API to `idm-heatpump-api[web]==0.7.3`, which ignores
  unavailable `-1.0` heating-circuit flow values during model detection.

### Documentation

- Document the validated local Navigator transports, the read-only/cloud
  boundary and the remaining reverse-engineering gaps.

### Bitte testen

- Bitte prüfe besonders die Erkennung der konfigurierten Heizkreise und die
  lokalen Navigator-Webdaten.

## [0.8.1-beta.24] - 2026-07-10

Diese Beta übernimmt die fehlenden Kern-Fixes aus PR #89 sauber auf den aktuellen Stand: Paket- und Versionsabfragen blockieren den Home-Assistant-Event-Loop nicht mehr, und der pymodbus-Logfilter ist bereits vor den Verbindungsprüfungen im Einrichtungsdialog aktiv.

Bitte testet besonders Einrichtung, Neukonfiguration und Diagnose sowie die Modbus-Protokollausgaben. Die Batch-Read-Korrekturen aus API 0.7.2 bleiben enthalten – Rückmeldungen zu falschen oder vertauschten Werten bitte weiterhin in Issue #90 posten.

---

[Full changelog: v0.7.4...v0.8.1-beta.24](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.7.4...v0.8.1-beta.24)

---


## [0.8.1-beta.23] - 2026-07-10

### Behoben

- Modbus-Batches lesen nur noch lückenlos zusammenhängende Register. Dadurch
  können ausgelassene Adressen keine benachbarten Werte mehr verschieben.
- Unplausible Batch-Werte werden einzeln nachgelesen und erneut geprüft.
  Auffällige Register bleiben anschließend für die laufende Verbindung im
  sicheren Einzelabruf.
- Der Feuchtesensor ist auf den physikalischen Bereich von 0 bis 100 Prozent
  begrenzt. Dokumentierte Sonderwerte wie `-1` und `65535` bleiben gültig.

### Geändert

- Aktualisiert die fest getestete Laufzeitabhängigkeit auf
  `idm-heatpump-api[web]==0.7.2`.

### Bitte testen

- Bitte beobachte nach dem Update besonders Feuchte-, Betriebsart- und
  Pumpenwerte. Rückmeldungen mit Navigator-Modell und einem Screenshot helfen
  uns sehr – auch dann, wenn jetzt alles korrekt aussieht.
## [0.8.1-beta.22] - 2026-07-10

Fix Home Assistant event-loop blocking during runtime version discovery and suppress raw Modbus frame dumps during failed setup probes.

---

[Full changelog: v0.7.4...v0.8.1-beta.22](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.7.4...v0.8.1-beta.22)

---


## [0.8.1-beta.21] - 2026-07-10

### Added

- Add a read-only connection test under **Reconfigure** for the saved Modbus
  endpoint and optional local Navigator web access.
- Add an always-available diagnostic sensor exposing the installed
  `idm-heatpump-api`, integration and `pymodbus` versions; include the same
  versions in startup logs and downloaded diagnostics.
- Add fixable repair handling for rejected local Navigator web PINs.

### Changed

- Pin the tested runtime dependency to `idm-heatpump-api[web]==0.7.1` and keep
  the coordinator synchronized with the API's public unsupported-register set.
- Improve setup, reconfiguration, runtime logs and repair messages for unknown
  hosts, refused connections, timeouts, unreachable endpoints, missing Modbus
  replies, invalid web PINs and unavailable web interfaces.
- Explain directly in the flow, README and wiki that Navigator
  **Gebäudeleittechnik → Modbus TCP → Ein** is required for full operation.
- Group optional features, room-temperature forwarding and advanced Modbus
  settings into translated, collapsible configuration sections.
- Preserve Modbus options during web-only fallback and validate changed web
  settings before saving.
- Avoid an extra TCP preflight on successful connection checks; use it only to
  classify failed Modbus attempts.

### Fixed

- Correct reconfiguration retries and reliably clear web-only mode after a
  successful Modbus recovery.
- Keep setup and repair failures actionable without logging secret PIN values.

## [0.8.1-beta.20] - 2026-07-09

### Changed

- Pin `idm-heatpump-api[web]` to `0.7.0` and use its documented
  `get_unsupported_registers()` API to avoid repeat reads of Modbus-code-2
  registers in coordinator-only paths.

## [0.8.1-beta.19] - 2026-07-09

### Fixed

- Pin `idm-heatpump-api[web]` to the tested current release `0.6.4`.
- Keep the automated dependency-update workflow, documentation, and release
  contract aligned with the exact runtime dependency pin.

## [0.8.0-beta.18] - 2026-07-08

## v0.8.0-beta.18 - IDM Heatpump

**BETA RELEASE - Testing phase, may contain bugs**

### What changed

This release combines a maintenance and performance pass with a clearer,
safer setup and troubleshooting experience.

#### Configuration and diagnostics

- **Actionable connection errors**: setup, reconfiguration, runtime logs and
  repair issues now distinguish unknown hostnames, refused connections
  (commonly disabled Modbus TCP or a wrong port), timeouts, unreachable
  networks, missing register responses, invalid local web PINs and unavailable
  Navigator web interfaces.
- **Verified Modbus activation guidance**: setup, repair messages, README and
  wiki now point users to Navigator **Gebäudeleittechnik → Modbus TCP → Ein**,
  explain port 502 / slave ID 1, and identify when installer or iDM service
  access is required.
- **Read-only test menu**: **Reconfigure → Test current connection** verifies
  the saved Modbus endpoint and optional local Navigator web access without
  changing settings or writing heat-pump registers. DNS/TCP probing is only
  performed when needed to classify a failed Modbus attempt.
- **Safer web setup and repair**: supplied PINs are validated before saving,
  web authentication failures create a fixable repair issue, and PIN values
  are never logged.
- **More intuitive options**: optional features, room-temperature forwarding
  and advanced Modbus settings are grouped into translated, collapsible
  sections. Web-only fallback preserves the existing Modbus options.
- **Visible runtime versions**: a diagnostic sensor, downloaded diagnostics
  and the startup log expose the loaded integration, `idm-heatpump-api` and
  `pymodbus` versions.

#### Performance

- **Persistent Navigator web client**: the optional web supplement no longer
  rebuilds its TCP+auth connection every 30s poll. The successful client is
  held in a pool and reused; on failure it is closed and rebuilt on the next
  poll. Connection setup and login overhead now happens once per session
  instead of once per poll.
- **Per-entity lookup caching**: `IdmSensor` caches its enum slug map and
  bitflag labels in `__init__` (mirroring `IdmSelect`) instead of re-running
  regex matches on every state update. `IdmEntity.available` now consumes the
  coordinator's precomputed `unused_registers` set (O(1)) instead of
  recomputing the unused check per entity per poll.
- **Setup-time caches**: the coordinator precomputes the room-mode register
  subset once at setup instead of re-scanning all registers on every poll. A
  new `get_register()` method provides O(1) lookups, used by room-temperature
  forwarding.
- **Memoized register map**: the library register map is built once per setup
  signature instead of once per platform (sensors/numbers/selects).

#### Code quality

- **Removed ~120 lines of dead code** from `library_adapter.py` (empty
  placeholder generators, unused routing/helper functions, stale alias shims).
- **Extracted duplicated logic**: shared sensor-description and
  select-description builders; a centralized `_async_write_register` helper for
  number/select/switch (single `write_failed` translation contract); an
  `IdmCoordinatorEntityBase` mixin for `device_info`; and a shared
  `_IdmOptionsStepsMixin` for the config/options flow step handlers
  (~90 lines of near-verbatim duplication removed).
- **Split `library_adapter.py`** (888 → 523 lines) into `adapter_names.py`
  (German display names) and `adapter_metadata.py` (HA metadata overlays),
  matching the existing `adapter_*.py` module family.
- Added debug logging to the previously silent `except→[]` swallows in the
  zone/circuit register generators so failures leave a diagnostic trace.

#### Tests

- Added 11 new tests securing the value of recent performance commits and
  closing the largest coverage gap: the web-only setup fallback path.
- Verified `build_device_info` memoization, room-mode parallel reads, the
  room-mode register subset cache, and alias-primary-map reuse across polls.
- Replaced flaky timing-dependent tests (`asyncio.sleep(0.6)` for a 0.5s delay)
  with deterministic task-await assertions.

## [0.8.0-beta.17] - 2026-07-07

## v0.8.0-beta.17 - IDM Heatpump

**BETA RELEASE - Testing phase, may contain bugs**

### What changed

- Pin the bundled runtime requirement to `idm-heatpump-api[web]==0.6.3`, pairing
  this integration release with the stability and performance fixes from API
  0.6.3 (retryable `TimeoutError`, faster `read_batch` grouping, defensive
  websocket close — no breaking changes).
- Improve polling performance: the coordinator now caches register-by-name and
  alias lookups so unused-register detection and alias resolution run in O(1)
  per value instead of O(n).
- Cache `DeviceInfo` on the coordinator and invalidate it when web metadata
  changes, avoiding repeated rebuilds on every entity state update.
- Cap zone room-mode read concurrency with a semaphore so setups with many
  zones/rooms no longer flood the controller with parallel TCP requests.
- Clean up the coordinator on unload (`async_shutdown`) to cancel pending
  delayed-refresh tasks and prevent dangling background work.
- Make the room-temperature forwarding and web supplement poll loops resilient:
  a single failing cycle is logged and retried instead of killing the loop.

## [0.8.0-beta.16] - 2026-07-07

## v0.8.0-beta.16 - IDM Heatpump

**BETA RELEASE - Testing phase, may contain bugs**

### What changed

- fix: use published idm heatpump api release (7c46208)
- fix: normalize web detection test expectations (#78) (af2ee31)
- fix: update API dependency range for release CI (#77) (df6a5b9)
- Fix web-only reconfigure fallback (#76) (7abb8a9)
- Fix zone room mode batch reads (#75) (b648fed)
- Fix zone room count handling (#73) (ba7c845)
- fix: config flow model_hint forwarding, reconfigure web-only fallback and web optimisation (aaf7887)
- fix: web variant switching, Nav2 fallback hardening and release docs (1460e7c)
- fix: resolve edge cases and optimize integration code (#66) (2b94231)
- fix: resolve edge cases and optimize integration code (4a5a524)
- fix: clearer logging and error messages for web-only fallback (fb23ba2)
- fix: fire-and-forget task, int-cast hardening, web-only fallback mode (462742d)
- fix: satisfy ci for nav2 nav10 follow-up (c85e7b7)
- fix: robust Nav2/Nav10 model detection and register filtering (#60) (79bb1e6)
- fix: force technician codes to sort first (46cfc40)
- fix: pin api 0.4.1 and enrich web diagnostics (c21df07)
- fix: default web polling to 30 seconds (7464de7)
- fix: group entities by functional blocks (790cdfa)
- fix: pin technician code entities at top (642e63c)
- fix: satisfy hassfest repair flow schema (4ee7730)
- fix: move repair translations under issues (5111d53)
- fix: order entities by functional groups (b94ed6b)
- fix: improve model fallback without web (c687aad)
- fix: clarify modbus proxy web host flow (6ae8fc2)
- fix: support separate web host (a116c79)
- fix: surface web supplement failures (3e2b386)
- fix: expose web metadata sensors (ff3a2a6)
- fix: enable web supplement by default (f6ecff7)
- fix: relax pymodbus runtime requirement (a536a9b)
- Merge remote-tracking branch 'origin/fix-navigator-wording-7490862864351299452' into Codex/branch-cleanup-merge (0372801)
- fix(hass): harden enum and sentinel handling (49a1a06)

- Release v0.8.0-beta.14 - Update changelog and version files (11546e7)
- fix: update API dependency range for release CI (#77) (df6a5b9)
- Release v0.8.0-beta.1 - Update changelog and version files (1b79366)
- Release v0.8.0-beta.2 - Update changelog and version files (14ab30b)
- fix: resolve edge cases and optimize integration code (#66) (2b94231)
- fix: resolve edge cases and optimize integration code (4a5a524)
- Release v0.8.0-beta.10 - Update changelog and version files (efe621c)
- Release v0.8.0-beta.7 - Update changelog and version files (ff00a37)
- Release v0.8.0-beta.6 - Update changelog and version files (dc92887)
- Release v0.8.0-beta.5 - Update changelog and version files (b2d443d)
- Release v0.8.0-beta.4 - Update changelog and version files (d738aae)
- Release v0.8.0-beta.3 - Update changelog and version files (c86e1df)
- Release v0.8.0-beta.2 - Update changelog and version files (5e71fc1)
- docs: update feature documentation (0323076)
- fix: improve model fallback without web (c687aad)
- ci(hass): automate api dependency update prs (8259520)
- refactor(hass): split adapter description helpers (548ba28)
- refactor(hass): split adapter register selection (ef27276)
- refactor(hass): split adapter enum and glt helpers (9d23699)
- chore(release): improve HA release notes (9ed09a1)
- chore(release): simplify HA update notes (5ac805a)
- Release v0.7.3 - Update changelog and version files (51e86ec)
- docs: Update to reflect Navigator 2.0 / 10 support (65c8cf6)

- feat: model-aware web client selection and retroactive detection persistence (#61) (d3e080d)
- feat: expose compact myidm id in device info (644fe9c)
- docs: update feature documentation (0323076)
- feat: add optional room temperature forwarding (9c44e1b)
- feat: show internal messages as readable text (8e848f9)
- feat: add top technician code block sensor (a4ec522)
- docs: add home assistant install badge (dd6e572)
- feat: add web pin repair flow (52a08b4)
- feat: add optional navigator web supplement (1a6cfc9)
- docs(hass): add compatibility matrix (dff318a)
- feat(hass): split repair issues by cause (e442030)
- feat(hass): enrich redacted diagnostics (a5585ba)
- test(hass): add api register contract coverage (6bd7f8b)
- docs: add joint HASS and API roadmap (b034613)

### Why it matters

- Keeps update notes short and readable directly inside Home Assistant / HACS.
- Highlights the most important fixes and improvements without forcing users into the full changelog.
- Preserves a clean path to the full compare view when deeper details are needed.

### Support

Diese Integration wird in meiner Freizeit entwickelt. Wenn sie dir hilft, freue ich mich über Unterstützung:

- [GitHub Sponsors](https://github.com/sponsors/xerolux)
- [Ko-Fi](https://ko-fi.com/xerolux)
- [Buy Me A Coffee](https://www.buymeacoffee.com/xerolux)
- [PayPal](https://paypal.me/xerolux)

---

[Full changelog: v0.7.4...v0.8.0-beta.16](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.7.4...v0.8.0-beta.16)

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-07-07 07:06:48 UTC_

---

## [0.8.0-beta.15] - 2026-07-06

## v0.8.0-beta.15 - IDM Heatpump

**BETA RELEASE - Testing phase, may contain bugs**

### What changed

- Pin the bundled runtime requirement to `idm-heatpump-api[web]==0.6.2` for a reproducible integration/API pair.
- Fix configured per-zone room counts loaded from Home Assistant options by
  normalizing JSON string keys back to integer zone indexes.
- Generate zone room selects per configured zone module, so mixed setups such as
  5 rooms on zone module 1 and 8 rooms on zone module 2 expose the correct
  entities.
- Add an integration-side compatibility fallback for 8-room zone modules when
  an older installed API still rejects `room_count > 6`.
- Keep the API-side room-mode batch-read recovery from `0.6.1`, which re-reads
  out-of-range enum values individually to avoid `unknown`/`unavailable`
  room-mode selects.

### Support

[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-Spendier%20mir%20einen%20Kaffee!-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-Danke%20f%C3%BCr%20deine%20Unterst%C3%BCtzung!-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)

---

[Full changelog: v0.8.0-beta.13...v0.8.0-beta.15](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.8.0-beta.13...v0.8.0-beta.15)

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

---

## [0.8.0-beta.14] - 2026-07-06

## v0.8.0-beta.14 - IDM Heatpump

**BETA RELEASE - Testing phase, may contain bugs**

### What changed

- fix: normalize web detection test expectations (#78) (af2ee31)
- fix: update API dependency range for release CI (#77) (df6a5b9)
- Fix web-only reconfigure fallback (#76) (7abb8a9)
- Fix zone room mode batch reads (#75) (b648fed)
- Fix zone room count handling (#73) (ba7c845)

### Support

[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-Spendier%20mir%20einen%20Kaffee!-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-Danke%20f%C3%BCr%20deine%20Unterst%C3%BCtzung!-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)

---

[Full changelog: v0.8.0-beta.13...v0.8.0-beta.14](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.8.0-beta.13...v0.8.0-beta.14)

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

---

## [0.8.0-beta.13] - 2026-07-05

## v0.8.0-beta.13 - IDM Heatpump

**BETA RELEASE - Testing phase, may contain bugs**

### What changed

- Bump `idm-heatpump-api` to `>=0.6.1,<0.7`. The library now disables
  pymodbus-internal retries (0.6.0), handles all retries via its own
  exponential-backoff loop, adds post-batch validation to re-read registers
  individually when a batch response contains out-of-range values, and supports
  older 8-room zone modules.
  Also picks up heating-circuit register address fixes, web-client session-leak
  fixes, async-lock guards for concurrent Navigator web access, and improved
  Navigator 2.0 web-login robustness.
- **No integration-level API changes** — all 0.6.0 improvements are
  transparent behind the library boundary.

### Support

[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-Spendier%20mir%20einen%20Kaffee!-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-Danke%20f%C3%BCr%20deine%20Unterst%C3%BCtzung!-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)

---

[Full changelog: v0.8.0-beta.12...v0.8.0-beta.13](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.8.0-beta.12...v0.8.0-beta.13)

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

---

## [0.8.0-beta.12] - 2026-07-05

## v0.8.0-beta.12 - IDM Heatpump

**BETA RELEASE - Testing phase, may contain bugs**

### What changed

- Harden local web supplement discovery: if the Navigator 10 web client fails
  with a wrong-variant / unrecognised response, the integration now explicitly
  falls back to the Navigator 2.0 web client (and vice-versa). Both variants are
  closed cleanly after the attempt. This symmetric discovery reduces misleading
  "web PIN rejected" errors when the wrong generation was probed first.
- Config flow now forwards the Modbus-detected Navigator model as a `model_hint`
  to the local web supplement detection. This avoids probing the wrong web
  variant first during setup and reconfiguration, saving a full connect timeout.
- Reconfigure flow now offers a web-only fallback when the Modbus connection
  test fails but a valid web PIN is configured (matching the behaviour already
  present in the first-time setup flow).
- Web-only setup now reuses the stored Navigator version as a `model_hint` so
  subsequent reloads skip the wrong-variant timeout.

### Why it matters

- Issue #44 follow-up: the web supplement hardening ensures both Navigator
  generations are probed before a PIN-rejected error is shown. Combined with the
  `model_hint` forwarding, misdirected auth errors are virtually eliminated.
- Reconfigure without a working Modbus connection (e.g. after an IP change) no
  longer dead-ends; users with a configured web PIN can switch to web-only mode.

### Support

Diese Integration wird in meiner Freizeit entwickelt. Wenn sie dir hilft, freue ich mich über Unterstützung:

- [GitHub Sponsors](https://github.com/sponsors/xerolux)
- [Ko-Fi](https://ko-fi.com/xerolux)
- [Buy Me A Coffee](https://www.buymeacoffee.com/xerolux)
- [PayPal](https://paypal.me/xerolux)

---

[Full changelog: v0.8.0-beta.11...v0.8.0-beta.12](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.8.0-beta.11...v0.8.0-beta.12)

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

---

## [0.8.0-beta.11] - 2026-07-05

## v0.8.0-beta.11 - IDM Heatpump

**BETA RELEASE - Testing phase, may contain bugs**

### What changed

- Pin `idm-heatpump-api` to `>=0.5.1,<0.6` to pick up the fixed Modbus model
  detection (see API changelog).
- When Modbus model detection is inconclusive or the generic fallback name
  "Navigator 2.0 / 10" is used, default to Navigator 2.0 for register selection.
  This prevents Navigator-10-only registers such as `4108` (`power_limit_hp`)
  and `4001` (`booster_fault`) from being polled on Navigator 2.0 controllers,
  which previously caused first-setup failures with `exception_code=2`.

### Why it matters

- Issue #44 reported that IDM Terra SWM / Navigator 2.0 setups failed on the
  first refresh and only worked after manually disabling and re-enabling the
  integration. The root cause was a false Navigator-10 detection signal
  (address 1072) that scheduled unsupported Navigator-10-only registers.
- With this beta, fresh installations and upgrades on Navigator 2.0 should
  complete on the first attempt without the disable/enable workaround.

### Support

Diese Integration wird in meiner Freizeit entwickelt. Wenn sie dir hilft, freue ich mich über Unterstützung:

- [GitHub Sponsors](https://github.com/sponsors/xerolux)
- [Ko-Fi](https://ko-fi.com/xerolux)
- [Buy Me A Coffee](https://www.buymeacoffee.com/xerolux)
- [PayPal](https://paypal.me/xerolux)

---

[Full changelog: v0.8.0-beta.10...v0.8.0-beta.11](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.8.0-beta.10...v0.8.0-beta.11)

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

---

## [0.8.0-beta.10] - 2026-07-04

## v0.8.0-beta.10 - IDM Heatpump

**BETA RELEASE - Testing phase, may contain bugs**

### What changed

- Fix beta release compatibility checks (13f1d3d)
- fix: clearer logging and error messages for web-only fallback (fb23ba2)
- fix: fire-and-forget task, int-cast hardening, web-only fallback mode (462742d)
- fix: satisfy ci for nav2 nav10 follow-up (c85e7b7)
- fix: robust Nav2/Nav10 model detection and register filtering (#60) (79bb1e6)
- fix: force technician codes to sort first (46cfc40)
- fix: pin api 0.4.1 and enrich web diagnostics (c21df07)
- fix: default web polling to 30 seconds (7464de7)
- fix: group entities by functional blocks (790cdfa)
- fix: pin technician code entities at top (642e63c)
- fix: satisfy hassfest repair flow schema (4ee7730)
- fix: move repair translations under issues (5111d53)
- fix: order entities by functional groups (b94ed6b)
- fix: improve model fallback without web (c687aad)
- fix: clarify modbus proxy web host flow (6ae8fc2)
- fix: support separate web host (a116c79)
- fix: surface web supplement failures (3e2b386)
- fix: expose web metadata sensors (ff3a2a6)
- fix: enable web supplement by default (f6ecff7)
- fix: relax pymodbus runtime requirement (a536a9b)
- Merge remote-tracking branch 'origin/fix-navigator-wording-7490862864351299452' into Codex/branch-cleanup-merge (0372801)
- fix(hass): harden enum and sentinel handling (49a1a06)

- Release v0.8.0-beta.7 - Update changelog and version files (ff00a37)
- Release v0.8.0-beta.6 - Update changelog and version files (dc92887)
- Release v0.8.0-beta.5 - Update changelog and version files (b2d443d)
- Release v0.8.0-beta.4 - Update changelog and version files (d738aae)
- Release v0.8.0-beta.3 - Update changelog and version files (c86e1df)
- Release v0.8.0-beta.2 - Update changelog and version files (5e71fc1)
- docs: update feature documentation (0323076)
- fix: improve model fallback without web (c687aad)
- ci(hass): automate api dependency update prs (8259520)
- refactor(hass): split adapter description helpers (548ba28)
- refactor(hass): split adapter register selection (ef27276)
- refactor(hass): split adapter enum and glt helpers (9d23699)
- chore(release): improve HA release notes (9ed09a1)
- chore(release): simplify HA update notes (5ac805a)
- Release v0.7.3 - Update changelog and version files (51e86ec)
- docs: Update to reflect Navigator 2.0 / 10 support (65c8cf6)

- feat: model-aware web client selection and retroactive detection persistence (#61) (d3e080d)
- feat: expose compact myidm id in device info (644fe9c)
- docs: update feature documentation (0323076)
- feat: add optional room temperature forwarding (9c44e1b)
- feat: show internal messages as readable text (8e848f9)
- feat: add top technician code block sensor (a4ec522)
- docs: add home assistant install badge (dd6e572)
- feat: add web pin repair flow (52a08b4)
- feat: add optional navigator web supplement (1a6cfc9)
- docs(hass): add compatibility matrix (dff318a)
- feat(hass): split repair issues by cause (e442030)
- feat(hass): enrich redacted diagnostics (a5585ba)
- test(hass): add api register contract coverage (6bd7f8b)
- docs: add joint HASS and API roadmap (b034613)

### Why it matters

- Keeps update notes short and readable directly inside Home Assistant / HACS.
- Highlights the most important fixes and improvements without forcing users into the full changelog.
- Preserves a clean path to the full compare view when deeper details are needed.

### Support

Diese Integration wird in meiner Freizeit entwickelt. Wenn sie dir hilft, freue ich mich über Unterstützung:

- [GitHub Sponsors](https://github.com/sponsors/xerolux)
- [Ko-Fi](https://ko-fi.com/xerolux)
- [Buy Me A Coffee](https://www.buymeacoffee.com/xerolux)
- [PayPal](https://paypal.me/xerolux)

---

[Full changelog: v0.7.3...v0.8.0-beta.10](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.7.3...v0.8.0-beta.10)

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-07-04 19:48:50 UTC_

---

## [0.8.0-beta.7] - 2026-07-04

## v0.8.0-beta.7 - IDM Heatpump

**BETA RELEASE - Testing phase, may contain bugs**

### What changed

- fix: avoid accessing private IdmModbusClient attrs in connection test (049cfb6)
- fix: clearer logging and error messages for web-only fallback (fb23ba2)
- fix: fire-and-forget task, int-cast hardening, web-only fallback mode (462742d)
- fix: satisfy ci for nav2 nav10 follow-up (c85e7b7)
- fix: robust Nav2/Nav10 model detection and register filtering (#60) (79bb1e6)
- fix: force technician codes to sort first (46cfc40)
- fix: pin api 0.4.1 and enrich web diagnostics (c21df07)
- fix: default web polling to 30 seconds (7464de7)
- fix: group entities by functional blocks (790cdfa)
- fix: pin technician code entities at top (642e63c)
- fix: satisfy hassfest repair flow schema (4ee7730)
- fix: move repair translations under issues (5111d53)
- fix: order entities by functional groups (b94ed6b)
- fix: improve model fallback without web (c687aad)
- fix: clarify modbus proxy web host flow (6ae8fc2)
- fix: support separate web host (a116c79)
- fix: surface web supplement failures (3e2b386)
- fix: expose web metadata sensors (ff3a2a6)
- fix: enable web supplement by default (f6ecff7)
- fix: relax pymodbus runtime requirement (a536a9b)
- Merge remote-tracking branch 'origin/fix-navigator-wording-7490862864351299452' into Codex/branch-cleanup-merge (0372801)
- fix(hass): harden enum and sentinel handling (49a1a06)

- Release v0.8.0-beta.5 - Update changelog and version files (b2d443d)
- Release v0.8.0-beta.4 - Update changelog and version files (d738aae)
- Release v0.8.0-beta.3 - Update changelog and version files (c86e1df)
- Release v0.8.0-beta.2 - Update changelog and version files (5e71fc1)
- docs: update feature documentation (0323076)
- fix: improve model fallback without web (c687aad)
- ci(hass): automate api dependency update prs (8259520)
- refactor(hass): split adapter description helpers (548ba28)
- refactor(hass): split adapter register selection (ef27276)
- refactor(hass): split adapter enum and glt helpers (9d23699)
- chore(release): improve HA release notes (9ed09a1)
- chore(release): simplify HA update notes (5ac805a)
- Release v0.7.3 - Update changelog and version files (51e86ec)
- docs: Update to reflect Navigator 2.0 / 10 support (65c8cf6)

- feat: model-aware web client selection and retroactive detection persistence (#61) (d3e080d)
- feat: expose compact myidm id in device info (644fe9c)
- docs: update feature documentation (0323076)
- feat: add optional room temperature forwarding (9c44e1b)
- feat: show internal messages as readable text (8e848f9)
- feat: add top technician code block sensor (a4ec522)
- docs: add home assistant install badge (dd6e572)
- feat: add web pin repair flow (52a08b4)
- feat: add optional navigator web supplement (1a6cfc9)
- docs(hass): add compatibility matrix (dff318a)
- feat(hass): split repair issues by cause (e442030)
- feat(hass): enrich redacted diagnostics (a5585ba)
- test(hass): add api register contract coverage (6bd7f8b)
- docs: add joint HASS and API roadmap (b034613)

### Why it matters

- Keeps update notes short and readable directly inside Home Assistant / HACS.
- Highlights the most important fixes and improvements without forcing users into the full changelog.
- Preserves a clean path to the full compare view when deeper details are needed.

### Support

Diese Integration wird in meiner Freizeit entwickelt. Wenn sie dir hilft, freue ich mich über Unterstützung:

- [GitHub Sponsors](https://github.com/sponsors/xerolux)
- [Ko-Fi](https://ko-fi.com/xerolux)
- [Buy Me A Coffee](https://www.buymeacoffee.com/xerolux)
- [PayPal](https://paypal.me/xerolux)

---

[Full changelog: v0.7.3...v0.8.0-beta.7](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.7.3...v0.8.0-beta.7)

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-07-04 19:16:50 UTC_

---

## [0.8.0-beta.6] - 2026-07-04

## v0.8.0-beta.6 - IDM Heatpump

**BETA RELEASE - Testing phase, may contain bugs**

### What changed

- Harden Navigator 2.0 / Navigator 10 detection so ambiguous generic metadata no longer poisons the selected register map.
- Keep Modbus-detected Navigator generation authoritative when stored or web-detected metadata conflicts with it.
- Prefer the Navigator 2.0 HTTP/CSRF local web client for NAV2 and the Navigator 10 WebSocket client for NAV10 / Navigator Pro.
- Cache the successful local web variant so optional web supplement polling does not repeatedly try the wrong access method.
- Persist retroactively detected web model and software metadata only when it does not conflict with Modbus detection.
- Keep unsupported Modbus registers isolated so Navigator 2.0 devices do not get polluted by Navigator-10-only registers.
- Fix the follow-up CI issues from #61: Ruff formatting and Home Assistant typed mypy handling for config entry persistence.

### Why it matters

- Navigator 2.0 users should get clean NAV2 register filtering and NAV2 web access instead of repeated Navigator 10 WebSocket attempts.
- Stale stored Navigator 10 metadata on a Navigator 2.0 installation should be corrected instead of being trusted forever.
- Modbus remains the source of truth for model generation when web metadata disagrees.

### Validation

- GitHub PR #62: CI validate matrix passed, Hassfest passed, CodeQL passed, pip-audit passed.
- Local: `ruff check custom_components/idm_heatpump/ --line-length=120`
- Local: `ruff format custom_components/idm_heatpump/ tests --check`
- Local: `mypy custom_components/idm_heatpump/ --strict --ignore-missing-imports --allow-untyped-globals --allow-subclassing-any`
- Local: `pytest -s tests/` (`525 passed`)

### Tester note

This beta specifically needs real Navigator 2.0 confirmation for the optional local web supplement path. The code now selects the NAV2 HTTP path from NAV2 model hints and caches that successful variant.

---

[Full changelog: v0.7.3...v0.8.0-beta.6](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.7.3...v0.8.0-beta.6)

---

## [0.8.0-beta.5] - 2026-07-04

## v0.8.0-beta.5 - IDM Heatpump

**BETA RELEASE - Testing phase, may contain bugs**

### What changed

- Fix Navigator 2.0 systems that still had a stale stored `Navigator 10` value:
  fresh Modbus model detection now wins over conflicting stored or web metadata
  and corrects the config entry back to the Modbus-detected generation.
- Improve local web fallback: when the Navigator 10 web client rejects the PIN
  during probing, the Navigator 2.0 web client is still tried with the same PIN
  before reporting `invalid_web_pin`.
- Prevent Navigator-10-only registers such as `4108` (`power_limit_hp`) from
  being scheduled on Navigator 2.0 after updates or reconfiguration.
- Keep setup/polling resilient when optional registers are rejected with Modbus
  `exception_code=2` by isolating and skipping unsupported addresses.
- Block duplicate IDM integrations for the same Modbus host/IP, even when a
  different port or slave ID is entered.
- Make `Hide unused sensors` stricter: when enabled, unused or unsupported
  entities are not created after the first poll instead of merely being shown
  as unavailable.
- Preserve selected heating circuits, zone modules, room counts, and cascade
  options through setup/reconfigure so only selected hardware is exposed and
  polled.

### Why it matters

- Navigator 2.0 users affected by issue #44 should not need to delete and
  recreate the integration after updating. If Modbus detects Navigator 2.0, the
  stale Navigator 10 metadata is corrected automatically.
- The entity list should now follow the user's selected heating circuits and
  zones more closely, with unused hardware kept out of Home Assistant when the
  hide-unused option is enabled.
- Duplicate integration entries for one heat pump are blocked before they can
  create competing Modbus connections.

### Validation

- Full local test suite: `491 passed`

### Support

Diese Integration wird in meiner Freizeit entwickelt. Wenn sie dir hilft, freue ich mich über Unterstützung:

- [GitHub Sponsors](https://github.com/sponsors/xerolux)
- [Ko-Fi](https://ko-fi.com/xerolux)
- [Buy Me A Coffee](https://www.buymeacoffee.com/xerolux)
- [PayPal](https://paypal.me/xerolux)

---

[Full changelog: v0.7.3...v0.8.0-beta.5](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.7.3...v0.8.0-beta.5)

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-07-04 05:30:39 UTC_

---

## [0.8.0-beta.4] - 2026-07-03

## v0.8.0-beta.4 - IDM Heatpump

**BETA RELEASE - Testing phase, may contain bugs**

### What changed

- fix: force technician codes to sort first (46cfc40)
- fix: pin api 0.4.1 and enrich web diagnostics (c21df07)
- fix: default web polling to 30 seconds (7464de7)
- fix: group entities by functional blocks (790cdfa)
- fix: pin technician code entities at top (642e63c)
- fix: satisfy hassfest repair flow schema (4ee7730)
- fix: move repair translations under issues (5111d53)
- fix: order entities by functional groups (b94ed6b)
- fix: improve model fallback without web (c687aad)
- fix: clarify modbus proxy web host flow (6ae8fc2)
- fix: support separate web host (a116c79)
- fix: surface web supplement failures (3e2b386)
- fix: expose web metadata sensors (ff3a2a6)
- fix: enable web supplement by default (f6ecff7)
- fix: relax pymodbus runtime requirement (a536a9b)
- Merge remote-tracking branch 'origin/fix-navigator-wording-7490862864351299452' into Codex/branch-cleanup-merge (0372801)
- fix(hass): harden enum and sentinel handling (49a1a06)

- Release v0.8.0-beta.3 - Update changelog and version files (c86e1df)
- Release v0.8.0-beta.2 - Update changelog and version files (5e71fc1)
- docs: update feature documentation (0323076)
- fix: improve model fallback without web (c687aad)
- ci(hass): automate api dependency update prs (8259520)
- refactor(hass): split adapter description helpers (548ba28)
- refactor(hass): split adapter register selection (ef27276)
- refactor(hass): split adapter enum and glt helpers (9d23699)
- chore(release): improve HA release notes (9ed09a1)
- chore(release): simplify HA update notes (5ac805a)
- Release v0.7.3 - Update changelog and version files (51e86ec)
- docs: Update to reflect Navigator 2.0 / 10 support (65c8cf6)

- feat: expose compact myidm id in device info (644fe9c)
- docs: update feature documentation (0323076)
- feat: add optional room temperature forwarding (9c44e1b)
- feat: show internal messages as readable text (8e848f9)
- feat: add top technician code block sensor (a4ec522)
- docs: add home assistant install badge (dd6e572)
- feat: add web pin repair flow (52a08b4)
- feat: add optional navigator web supplement (1a6cfc9)
- docs(hass): add compatibility matrix (dff318a)
- feat(hass): split repair issues by cause (e442030)
- feat(hass): enrich redacted diagnostics (a5585ba)
- test(hass): add api register contract coverage (6bd7f8b)
- docs: add joint HASS and API roadmap (b034613)

### Why it matters

- Keeps update notes short and readable directly inside Home Assistant / HACS.
- Highlights the most important fixes and improvements without forcing users into the full changelog.
- Preserves a clean path to the full compare view when deeper details are needed.

### Support

Diese Integration wird in meiner Freizeit entwickelt. Wenn sie dir hilft, freue ich mich über Unterstützung:

- [GitHub Sponsors](https://github.com/sponsors/xerolux)
- [Ko-Fi](https://ko-fi.com/xerolux)
- [Buy Me A Coffee](https://www.buymeacoffee.com/xerolux)
- [PayPal](https://paypal.me/xerolux)

---

[Full changelog: v0.7.3...v0.8.0-beta.4](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.7.3...v0.8.0-beta.4)

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-07-03 20:34:42 UTC_

---

## [0.8.0-beta.3] - 2026-07-03

## v0.8.0-beta.3 - IDM Heatpump

**BETA RELEASE - Testing phase, may contain bugs**

### What changed

- fix: pin api 0.4.1 and enrich web diagnostics (c21df07)
- fix: default web polling to 30 seconds (7464de7)
- fix: group entities by functional blocks (790cdfa)
- fix: pin technician code entities at top (642e63c)
- fix: satisfy hassfest repair flow schema (4ee7730)
- fix: move repair translations under issues (5111d53)
- fix: order entities by functional groups (b94ed6b)
- fix: improve model fallback without web (c687aad)
- fix: clarify modbus proxy web host flow (6ae8fc2)
- fix: support separate web host (a116c79)
- fix: surface web supplement failures (3e2b386)
- fix: expose web metadata sensors (ff3a2a6)
- fix: enable web supplement by default (f6ecff7)
- fix: relax pymodbus runtime requirement (a536a9b)
- Merge remote-tracking branch 'origin/fix-navigator-wording-7490862864351299452' into Codex/branch-cleanup-merge (0372801)
- fix(hass): harden enum and sentinel handling (49a1a06)

- Release v0.8.0-beta.2 - Update changelog and version files (5e71fc1)
- docs: update feature documentation (0323076)
- fix: improve model fallback without web (c687aad)
- ci(hass): automate api dependency update prs (8259520)
- refactor(hass): split adapter description helpers (548ba28)
- refactor(hass): split adapter register selection (ef27276)
- refactor(hass): split adapter enum and glt helpers (9d23699)
- chore(release): improve HA release notes (9ed09a1)
- chore(release): simplify HA update notes (5ac805a)
- Release v0.7.3 - Update changelog and version files (51e86ec)
- docs: Update to reflect Navigator 2.0 / 10 support (65c8cf6)

- feat: expose compact myidm id in device info (644fe9c)
- docs: update feature documentation (0323076)
- feat: add optional room temperature forwarding (9c44e1b)
- feat: show internal messages as readable text (8e848f9)
- feat: add top technician code block sensor (a4ec522)
- docs: add home assistant install badge (dd6e572)
- feat: add web pin repair flow (52a08b4)
- feat: add optional navigator web supplement (1a6cfc9)
- docs(hass): add compatibility matrix (dff318a)
- feat(hass): split repair issues by cause (e442030)
- feat(hass): enrich redacted diagnostics (a5585ba)
- test(hass): add api register contract coverage (6bd7f8b)
- docs: add joint HASS and API roadmap (b034613)

### Why it matters

- Keeps update notes short and readable directly inside Home Assistant / HACS.
- Highlights the most important fixes and improvements without forcing users into the full changelog.
- Preserves a clean path to the full compare view when deeper details are needed.

### Support

Diese Integration wird in meiner Freizeit entwickelt. Wenn sie dir hilft, freue ich mich über Unterstützung:

- [GitHub Sponsors](https://github.com/sponsors/xerolux)
- [Ko-Fi](https://ko-fi.com/xerolux)
- [Buy Me A Coffee](https://www.buymeacoffee.com/xerolux)
- [PayPal](https://paypal.me/xerolux)

---

[Full changelog: v0.7.3...v0.8.0-beta.3](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.7.3...v0.8.0-beta.3)

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-07-03 20:27:27 UTC_

---


## [Unreleased]

- Pin `idm-heatpump-api[web]==0.4.1` for faster Modbus model probes over proxies,
  improved transient socket reconnect handling, and lower Navigator 10 web poll latency.
- Add web supplement diagnostics for reachable web interfaces with missing core values,
  including available web keys, missing metadata keys, and the last web error.

## [0.8.0-beta.2] - 2026-07-03

## v0.8.0-beta.2 - IDM Heatpump

**BETA RELEASE - Testing phase, may contain bugs**

### What changed

- fix: default web polling to 30 seconds (7464de7)
- fix: group entities by functional blocks (790cdfa)
- fix: pin technician code entities at top (642e63c)
- fix: satisfy hassfest repair flow schema (4ee7730)
- fix: move repair translations under issues (5111d53)
- fix: order entities by functional groups (b94ed6b)
- fix: improve model fallback without web (c687aad)
- fix: clarify modbus proxy web host flow (6ae8fc2)
- fix: support separate web host (a116c79)
- fix: surface web supplement failures (3e2b386)
- fix: expose web metadata sensors (ff3a2a6)
- fix: enable web supplement by default (f6ecff7)
- fix: relax pymodbus runtime requirement (a536a9b)
- Merge remote-tracking branch 'origin/fix-navigator-wording-7490862864351299452' into Codex/branch-cleanup-merge (0372801)
- fix(hass): harden enum and sentinel handling (49a1a06)

- docs: update feature documentation (0323076)
- fix: improve model fallback without web (c687aad)
- ci(hass): automate api dependency update prs (8259520)
- refactor(hass): split adapter description helpers (548ba28)
- refactor(hass): split adapter register selection (ef27276)
- refactor(hass): split adapter enum and glt helpers (9d23699)
- chore(release): improve HA release notes (9ed09a1)
- chore(release): simplify HA update notes (5ac805a)
- Release v0.7.3 - Update changelog and version files (51e86ec)
- docs: Update to reflect Navigator 2.0 / 10 support (65c8cf6)

- feat: expose compact myidm id in device info (644fe9c)
- docs: update feature documentation (0323076)
- feat: add optional room temperature forwarding (9c44e1b)
- feat: show internal messages as readable text (8e848f9)
- feat: add top technician code block sensor (a4ec522)
- docs: add home assistant install badge (dd6e572)
- feat: add web pin repair flow (52a08b4)
- feat: add optional navigator web supplement (1a6cfc9)
- docs(hass): add compatibility matrix (dff318a)
- feat(hass): split repair issues by cause (e442030)
- feat(hass): enrich redacted diagnostics (a5585ba)
- test(hass): add api register contract coverage (6bd7f8b)
- docs: add joint HASS and API roadmap (b034613)

### Why it matters

- Keeps update notes short and readable directly inside Home Assistant / HACS.
- Highlights the most important fixes and improvements without forcing users into the full changelog.
- Preserves a clean path to the full compare view when deeper details are needed.

### Support

Diese Integration wird in meiner Freizeit entwickelt. Wenn sie dir hilft, freue ich mich über Unterstützung:

- [GitHub Sponsors](https://github.com/sponsors/xerolux)
- [Ko-Fi](https://ko-fi.com/xerolux)
- [Buy Me A Coffee](https://www.buymeacoffee.com/xerolux)
- [PayPal](https://paypal.me/xerolux)

---

[Full changelog: v0.7.3...v0.8.0-beta.2](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.7.3...v0.8.0-beta.2)

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-07-03 20:11:01 UTC_

---


## [0.8.0-beta.1] - 2026-07-03

**BETA RELEASE**

This beta validates the optional local Navigator WebUI supplement before a
stable 0.8.x release. Modbus remains the authoritative control and polling
path.

### Added

- Integrated the optional local web supplement from `idm-heatpump-api[web]==0.4.0`.
- Added optional local web PIN handling in setup and reconfiguration.
- Added web supplement options for enabling the web poll and configuring a
  separate web interval.
- Added read-only web sensors for Navigator generation, software version, heat
  pump model, web-only diagnostic values, and Navigator 10 infosystem
  notification count/summary.

### Changed

- Web polling runs separately from Modbus and starts slightly delayed.
- Modbus remains the authoritative data path; duplicate web values are skipped.
- Missing PIN, unavailable web API, and runtime web failures no longer affect
  Modbus polling.
- Runtime library updated to `idm-heatpump-api[web]==0.4.0`, which keeps the
  Modbus `firmware_version` register disabled by default for safer Navigator 10
  polling.

### Fixed

- Wrong local web PINs are rejected immediately in setup/reconfiguration and
  logged without disabling Modbus-only operation.

### Validation focus

- Confirm Navigator 10 and Navigator 2.0 detection with optional WebUI access.
- Confirm software version appears in the Home Assistant device information
  when the controller exposes it.
- Confirm Modbus-only installations still set up and poll normally without a
  WebUI PIN.

---

## [0.7.3] - 2026-07-02

## v0.7.3 - IDM Heatpump

**STABLE RELEASE**

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

### New Features

- Enhanced IDM Heatpump functionality

### Improvements

- chore(ci): update actions to Node 24 releases (e76ca60)
- Release v0.7.1 - Update changelog and version files (b43f6eb)
- Release v0.7.1 - Update changelog and version files (fd98c24)
- Release v0.7.1 - Update changelog and version files (1b2f579)
- Release v0.7.1 - Update changelog and version files (56effaf)

### Bug Fixes

- fix(registers): scope library map by detected model (8fd7896)
- fix(compat): resolve F-07 HA 2026.5 baseline (67c09f0)
- fix(ids): resolve F-05/F-06 stable IDs and reloads (51a27bd)
- fix(setup): resolve F-04 client cleanup leak (76386ff)
- fix(diagnostics): resolve F-03 pytest collection (74a8dd1)
- fix(tests): resolve F-02 offline library stub (2da2d54)
- fix: resolve ruff E402 lint failure in registers.py (f83a7bc)
- fix: disable zone-room temp/humidity Vorgabe numbers by default (05af637)

---

### Installation

**HACS (Recommended):**
1. Add custom repository: `Xerolux/idm-heatpump-hass`
2. Search for "IDM Heatpump"
3. Click Install

**Manual:**
1. Download `idm_heatpump.zip`
2. Extract to `custom_components/idm_heatpump`
3. Restart Home Assistant

---

[Full changelog: v0.7.1...v0.7.3](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.7.1...v0.7.3)

---

### Support

Diese Integration wird in meiner Freizeit entwickelt – deine Unterstützung erhöht die Motivation für weitere Features und Updates! 🚀

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

_Jede Unterstützung ist eine große Motivation! Vielen Dank!_

---

### Feedback & Contributions

- [Report a bug](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md)
- [Request a feature](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=feature_request.md)
- [Contribute](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/CONTRIBUTING.md)

---

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-07-02 16:53:17 UTC_

---


## [0.7.3] - 2026-07-02

### Fixed

- Keep setup and polling operational when a firmware rejects an optional
  register with Modbus exception code 2 (illegal data address).
- Isolate the unsupported register with recursive batch splitting, skip it on
  later polls, and leave all supported entities available ([#44](https://github.com/Xerolux/idm-heatpump-hass/issues/44)).
- Build entity and polling register lists from the detected model, preventing
  Navigator 10-only addresses such as 4108 from being scheduled on Navigator 2.0.
- Continue treating connection failures and other Modbus errors as fatal update
  failures instead of silently hiding them.

## [0.7.2] - 2026-07-02

### Fixed

- Migrated entity unique IDs from mutable connection settings to stable config-entry IDs.
- Removed IP addresses as config-entry unique IDs while retaining duplicate-connection checks.
- Prevented duplicate reloads during reconfiguration on Home Assistant 2026.6+.
- Closed Modbus clients when setup, model detection, or the first refresh fails.
- Repaired the offline `idm-heatpump-api` test stub and the read-only diagnostic script.
- Aligned CI, dependencies, and documentation with the Home Assistant 2026.5 baseline.

## [0.7.1] - 2026-06-23

## v0.7.1 - IDM Heatpump

**STABLE RELEASE**

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

### New Features

- feat: wire up enable_cascade and add error logging (0179e4b)

### Improvements

- Release v0.7.0 - Update changelog and version files (518a8f1)
- Release v0.7.0 - Update changelog and version files (0d265e2)

### Bug Fixes

- fix: deduplicate zone registers in number entities (bcb85e9)

---

### Installation

**HACS (Recommended):**
1. Add custom repository: `Xerolux/idm-heatpump-hass`
2. Search for "IDM Heatpump"
3. Click Install

**Manual:**
1. Download `idm_heatpump.zip`
2. Extract to `custom_components/idm_heatpump`
3. Restart Home Assistant

---

[Full changelog: v0.7.0...v0.7.1](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.7.0...v0.7.1)

---

### Support

Diese Integration wird in meiner Freizeit entwickelt – deine Unterstützung erhöht die Motivation für weitere Features und Updates! 🚀

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

_Jede Unterstützung ist eine große Motivation! Vielen Dank!_

---

### Feedback & Contributions

- [Report a bug](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md)
- [Request a feature](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=feature_request.md)
- [Contribute](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/CONTRIBUTING.md)

---

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-06-23 04:18:39 UTC_

---

## [0.7.1] - 2026-06-23

## v0.7.1 - IDM Heatpump

**BETA RELEASE - Testing phase, may contain bugs**

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

### New Features

- feat: wire up enable_cascade and add error logging (0179e4b)

### Improvements

- Release v0.7.1 - Update changelog and version files (de07a7e)
- Release v0.7.1 - Update changelog and version files (76f64f9)
- Release v0.7.0 - Update changelog and version files (518a8f1)
- Release v0.7.0 - Update changelog and version files (0d265e2)

### Bug Fixes

- fix: resolve ruff E402 lint failure in registers.py (c58cbc9)
- fix: disable zone-room temp/humidity Vorgabe numbers by default (d9f0d56)
- fix: deduplicate zone registers in number entities (bcb85e9)

---

### Installation

**HACS (Recommended):**
1. Add custom repository: `Xerolux/idm-heatpump-hass`
2. Search for "IDM Heatpump"
3. Click Install

**Manual:**
1. Download `idm_heatpump.zip`
2. Extract to `custom_components/idm_heatpump`
3. Restart Home Assistant

---

[Full changelog: v0.7.0...v0.7.1](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.7.0...v0.7.1)

---

### Support

Diese Integration wird in meiner Freizeit entwickelt – deine Unterstützung erhöht die Motivation für weitere Features und Updates! 🚀

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

_Jede Unterstützung ist eine große Motivation! Vielen Dank!_

---

### Feedback & Contributions

- [Report a bug](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md)
- [Request a feature](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=feature_request.md)
- [Contribute](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/CONTRIBUTING.md)

---

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-06-23 03:09:46 UTC_

---

## [0.7.1] - 2026-06-23

## v0.7.1 - IDM Heatpump

**BETA RELEASE - Testing phase, may contain bugs**

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

### New Features

- feat: wire up enable_cascade and add error logging (0179e4b)

### Improvements

- Release v0.7.1 - Update changelog and version files (76f64f9)
- Release v0.7.0 - Update changelog and version files (518a8f1)
- Release v0.7.0 - Update changelog and version files (0d265e2)

### Bug Fixes

- fix: resolve ruff E402 lint failure in registers.py (c58cbc9)
- fix: disable zone-room temp/humidity Vorgabe numbers by default (d9f0d56)
- fix: deduplicate zone registers in number entities (bcb85e9)

---

### Installation

**HACS (Recommended):**
1. Add custom repository: `Xerolux/idm-heatpump-hass`
2. Search for "IDM Heatpump"
3. Click Install

**Manual:**
1. Download `idm_heatpump.zip`
2. Extract to `custom_components/idm_heatpump`
3. Restart Home Assistant

---

[Full changelog: v0.7.0...v0.7.1](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.7.0...v0.7.1)

---

### Support

Diese Integration wird in meiner Freizeit entwickelt – deine Unterstützung erhöht die Motivation für weitere Features und Updates! 🚀

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

_Jede Unterstützung ist eine große Motivation! Vielen Dank!_

---

### Feedback & Contributions

- [Report a bug](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md)
- [Request a feature](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=feature_request.md)
- [Contribute](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/CONTRIBUTING.md)

---

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-06-23 03:07:46 UTC_

---

## [0.7.1] - 2026-06-22

## v0.7.1 - IDM Heatpump

**BETA RELEASE - Testing phase, may contain bugs**

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

### New Features

- feat: wire up enable_cascade and add error logging (0179e4b)

### Improvements

- Release v0.7.0 - Update changelog and version files (518a8f1)
- Release v0.7.0 - Update changelog and version files (0d265e2)

### Bug Fixes

- fix: deduplicate zone registers in number entities (bcb85e9)

---

### Installation

**HACS (Recommended):**
1. Add custom repository: `Xerolux/idm-heatpump-hass`
2. Search for "IDM Heatpump"
3. Click Install

**Manual:**
1. Download `idm_heatpump.zip`
2. Extract to `custom_components/idm_heatpump`
3. Restart Home Assistant

---

[Full changelog: v0.7.0...v0.7.1](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.7.0...v0.7.1)

---

### Support

Diese Integration wird in meiner Freizeit entwickelt – deine Unterstützung erhöht die Motivation für weitere Features und Updates! 🚀

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

_Jede Unterstützung ist eine große Motivation! Vielen Dank!_

---

### Feedback & Contributions

- [Report a bug](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md)
- [Request a feature](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=feature_request.md)
- [Contribute](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/CONTRIBUTING.md)

---

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-06-22 19:13:05 UTC_

---

## [0.7.1] - 2026-06-22

### Bug Fixes
- Fix duplicate zone registers in number entities via description key deduplication
- Replace silent `except:pass` with `_LOGGER.warning(exc_info=True)` in all register description loaders

### Improvements
- Wire up `enable_cascade` config option to library `IdmModelInfo` — previously ignored, now properly excludes 18 writable cascade configuration registers when disabled

---

## [0.7.0] - 2026-06-18

## v0.7.0 - IDM Heatpump

**STABLE RELEASE**

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

### New Features

- Enhanced IDM Heatpump functionality

### Improvements

- P1-P3: Optimistic-update fix, CI consistency, test coverage (982cf37)
- Update manifest.json (d082969)
- Release v0.6.7 - Update changelog and version files (60649bb)

### Bug Fixes

- Fix duplicate zone room description keys (12eefea)
- Fix: CI HA version to 2026.2.3 (2026.5.0 not available on PyPI yet) (9239d79)
- P1-P3: Optimistic-update fix, CI consistency, test coverage (982cf37)
- Fix duplicate zone room description keys in number platform (7908176)
- fix: expose zone room numbers and repair test stubs (96c0763)

---

### Installation

**HACS (Recommended):**
1. Add custom repository: `Xerolux/idm-heatpump-hass`
2. Search for "IDM Heatpump"
3. Click Install

**Manual:**
1. Download `idm_heatpump.zip`
2. Extract to `custom_components/idm_heatpump`
3. Restart Home Assistant

---

[Full changelog: v0.6.7...v0.7.0](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.6.7...v0.7.0)

---

### Support

Diese Integration wird in meiner Freizeit entwickelt – deine Unterstützung erhöht die Motivation für weitere Features und Updates! 🚀

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

_Jede Unterstützung ist eine große Motivation! Vielen Dank!_

---

### Feedback & Contributions

- [Report a bug](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md)
- [Request a feature](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=feature_request.md)
- [Contribute](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/CONTRIBUTING.md)

---

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-06-18 11:55:32 UTC_

---

## [0.7.0] - 2026-06-18

## v0.7.0 - IDM Heatpump

**BETA RELEASE - Testing phase, may contain bugs**

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

### New Features

- Enhanced IDM Heatpump functionality

### Improvements

- P1-P3: Optimistic-update fix, CI consistency, test coverage (982cf37)
- Update manifest.json (d082969)
- Release v0.6.7 - Update changelog and version files (60649bb)

### Bug Fixes

- Fix duplicate zone room description keys (12eefea)
- Fix: CI HA version to 2026.2.3 (2026.5.0 not available on PyPI yet) (9239d79)
- P1-P3: Optimistic-update fix, CI consistency, test coverage (982cf37)
- Fix duplicate zone room description keys in number platform (7908176)
- fix: expose zone room numbers and repair test stubs (96c0763)

---

### Installation

**HACS (Recommended):**
1. Add custom repository: `Xerolux/idm-heatpump-hass`
2. Search for "IDM Heatpump"
3. Click Install

**Manual:**
1. Download `idm_heatpump.zip`
2. Extract to `custom_components/idm_heatpump`
3. Restart Home Assistant

---

[Full changelog: v0.6.7...v0.7.0](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.6.7...v0.7.0)

---

### Support

Diese Integration wird in meiner Freizeit entwickelt – deine Unterstützung erhöht die Motivation für weitere Features und Updates! 🚀

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

_Jede Unterstützung ist eine große Motivation! Vielen Dank!_

---

### Feedback & Contributions

- [Report a bug](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md)
- [Request a feature](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=feature_request.md)
- [Contribute](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/CONTRIBUTING.md)

---

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-06-18 11:52:04 UTC_

---

## [0.6.7] - 2026-06-13

## v0.6.7 - IDM Heatpump

**STABLE RELEASE**

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

### New Features

- feat: update to idm-heatpump-api 0.3.2 with dual-exposed GLT measurement registers (04a9b41)

### Improvements

- feat: update to idm-heatpump-api 0.3.2 with dual-exposed GLT measurement registers (04a9b41)
- Release v0.6.4 - Update changelog and version files (b5bc60b)

### Bug Fixes

- Merge pull request #38 from Xerolux/hotfix/duplicate-partial-import (c67ac20)
- fix: remove duplicate functools.partial import in services.py (8ccb568)
- Merge pull request #33 from ascha191/fix-service-handler-signatures (8c456e8)
- fix: bind hass via partial so service handlers receive ServiceCall correctly (517becc)
- fix: remove unused DataType import in library_adapter, bump version to 0.6.6 (56a536b)
- fix(#31): use slug keys for enum entity states with HA translation support (303f2c7)
- fix: simplify pump sentinel check and quote pip version specs in CI (5c2f482)
- fix: service handlers never received the ServiceCall (wrong registration signature) (6a4453f)
- Fix (a499027)
- fix: guard against missing coordinator data and connection leak in config flow (75ba7e1)
- chore: fix all ruff lint errors and remove committed log files (d6825cb)

---

### Installation

**HACS (Recommended):**
1. Add custom repository: `Xerolux/idm-heatpump-hass`
2. Search for "IDM Heatpump"
3. Click Install

**Manual:**
1. Download `idm_heatpump.zip`
2. Extract to `custom_components/idm_heatpump`
3. Restart Home Assistant

---

[Full changelog: v0.6.4...v0.6.7](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.6.4...v0.6.7)

---

### Support

Diese Integration wird in meiner Freizeit entwickelt – deine Unterstützung erhöht die Motivation für weitere Features und Updates! 🚀

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

_Jede Unterstützung ist eine große Motivation! Vielen Dank!_

---

### Feedback & Contributions

- [Report a bug](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md)
- [Request a feature](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=feature_request.md)
- [Contribute](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/CONTRIBUTING.md)

---

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-06-13 23:06:16 UTC_

---

## [0.6.7] - 2026-06-13

### Fixed

- Service-Handler (`set_system_mode`, `acknowledge_errors`, `write_register`) funktionierten nie: Handler waren mit `(hass, call)` signiert, wurden aber ohne `hass` aufgerufen. Fix via `functools.partial` beim Registrieren. (Gemeldet & Patch von @ascha191, #33)

### Changed

- Abhängigkeit auf `idm-heatpump-api >= 0.3.2` (PV-Überschuss-Register 74/76/78/82/84/86 jetzt korrekt als beschreibbar markiert, passend zur iDM-Doku 812170 Rev. 10 Kap. 4.3.9)

## [0.6.5] - 2026-06-12

### Changed

- Update auf `idm-heatpump-api >= 0.3.2` (Registerstand laut aktueller iDM Navigator Doku)
- GLT-Messwert-Register (PV-Überschuss, PV-Produktion, Hausverbrauch, Batterie-Entladung, Batterie-SOC, E-Heizstab-Leistung sowie Zonenraum-Temperatur und -Feuchte) sind jetzt beschreibbar und werden doppelt angelegt: als Sensor (Anzeige/Historie, bestehende Entity-IDs bleiben erhalten) und als Number „… (Vorgabe)" für die externe GLT-Eingabe
- Neue Register: `pv_target_value` (PV Zielwert, 88), `variable_input` (Variabler Eingang, 1006), `ext_demand_groundwater_pump_m15_sw_max` (1715)
- Entfernt: `ext_demand_brine_pump_m16` (in aktueller Doku nicht mehr vorhanden)

### Fixed

- Pumpen-Statusregister (M73, M15, Sole-/Zwischenkreis, ISC, Booster): −1 bedeutet laut Doku „Aus" und wird nicht mehr fälschlich als „unbenutzt" (Entity unavailable) interpretiert
- `battery_soc` −1 („nicht verfügbar") wird weiterhin korrekt als unbenutzt erkannt

## [0.6.4] - 2026-06-02

## v0.6.4 - IDM Heatpump

**STABLE RELEASE**

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

### New Features

- Enhanced IDM Heatpump functionality

### Improvements

- Release v0.6.3 - Update changelog and version files (502b555)

### Bug Fixes

- fix: unify unused sensor detection with additional sentinel values (-32768, NaN, inf) (299021e)

---

### Installation

**HACS (Recommended):**
1. Add custom repository: `Xerolux/idm-heatpump-hass`
2. Search for "IDM Heatpump"
3. Click Install

**Manual:**
1. Download `idm_heatpump.zip`
2. Extract to `custom_components/idm_heatpump`
3. Restart Home Assistant

---

[Full changelog: v0.6.3...v0.6.4](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.6.3...v0.6.4)

---

### Support

Diese Integration wird in meiner Freizeit entwickelt – deine Unterstützung erhöht die Motivation für weitere Features und Updates! 🚀

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

_Jede Unterstützung ist eine große Motivation! Vielen Dank!_

---

### Feedback & Contributions

- [Report a bug](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md)
- [Request a feature](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=feature_request.md)
- [Contribute](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/CONTRIBUTING.md)

---

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-06-02 10:26:05 UTC_

---

## [0.6.3] - 2026-06-02

## v0.6.3 - IDM Heatpump

**STABLE RELEASE**

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

### New Features

- style: apply ruff formatting, add ruff.toml with line-length=120 (fa88ccc)
- fix: add VOLUME_FLOW_RATE mapping for L/min (heat_sink_flow_rate) (855de22)

### Improvements

- chore: bump version to 0.6.3, update idm-heatpump-api to 0.3.1 (49e5f8c)
- Release v0.6.2 - Update changelog and version files (2598d20)

### Bug Fixes

- fix: remove UnitOfVolumeFlowRate import not available in HA 2026.2.0 (4077fea)
- fix: remove dead %rF fallback in get_icon_for_register (1ba4786)
- fix: add VOLUME_FLOW_RATE mapping for L/min (heat_sink_flow_rate) (855de22)
- fix: comprehensive state_class/device_class fix for all entity generators (a581bce)
- fix: restore state_class and device_class for energy and power sensors (30d2e99)

---

### Installation

**HACS (Recommended):**
1. Add custom repository: `Xerolux/idm-heatpump-hass`
2. Search for "IDM Heatpump"
3. Click Install

**Manual:**
1. Download `idm_heatpump.zip`
2. Extract to `custom_components/idm_heatpump`
3. Restart Home Assistant

---

[Full changelog: v0.6.2...v0.6.3](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.6.2...v0.6.3)

---

### Support

Diese Integration wird in meiner Freizeit entwickelt – deine Unterstützung erhöht die Motivation für weitere Features und Updates! 🚀

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

_Jede Unterstützung ist eine große Motivation! Vielen Dank!_

---

### Feedback & Contributions

- [Report a bug](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md)
- [Request a feature](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=feature_request.md)
- [Contribute](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/CONTRIBUTING.md)

---

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-06-02 10:03:07 UTC_

---

## [0.6.2] - 2026-06-01

## v0.6.2 - IDM Heatpump

**STABLE RELEASE**

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

### New Features

- feat: revert domain from heatpump_idm back to idm_heatpump (v0.6.2) (cda3815)

### Improvements

- Release v0.6.1 - Update changelog and version files (df2a697)

### Bug Fixes

- fix: restore type: ignore comments for HA 2026.2.0 strict types, disable unused-ignore (2450d07)
- fix: resolve mypy attr-defined errors, remove unused type: ignore comments (4f66dee)
- brands-loading-check & fix error (2d06719)
- fix: use absolute URLs for images in README to fix HACS display (fccad00)
- fix: resize brand images to correct dimensions for hassfest validation (0be2283)

---

### Installation

**HACS (Recommended):**
1. Add custom repository: `Xerolux/idm-heatpump-hass`
2. Search for "IDM Heatpump"
3. Click Install

**Manual:**
1. Download `idm_heatpump.zip`
2. Extract to `custom_components/idm_heatpump`
3. Restart Home Assistant

---

[Full changelog: v0.6.1...v0.6.2](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.6.1...v0.6.2)

---

### Support

Diese Integration wird in meiner Freizeit entwickelt – deine Unterstützung erhöht die Motivation für weitere Features und Updates! 🚀

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

_Jede Unterstützung ist eine große Motivation! Vielen Dank!_

---

### Feedback & Contributions

- [Report a bug](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md)
- [Request a feature](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=feature_request.md)
- [Contribute](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/CONTRIBUTING.md)

---

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-06-01 09:47:54 UTC_

---


## [0.6.2] - 2026-06-01

## v0.6.2 - Domain Revert: idm_heatpump

**STABLE RELEASE**

> ### ℹ️ Wichtige Änderung für v0.6.x-Nutzer
>
> **Die Integration-Domain wurde von `heatpump_idm` zurück auf `idm_heatpump` geändert.**
>
> Der Domain-Rename in v0.6.0 war unnötig — Python trennt `custom_components.idm_heatpump` (HA-Integration) und `idm_heatpump` (PyPI-Library) sauber voneinander. Es gab keinen echten Namenskonflikt.
>
> **Wenn du von v0.5.x aktualisierst:** Normales Update, keine manuelle Aktion erforderlich.
>
> **Wenn du bereits v0.6.x nutzt:** Integration einmal entfernen und neu hinzufügen (Einstellungen → Geräte & Dienste).

### Changes

- **Domain-Revert:** `heatpump_idm` → `idm_heatpump` (kein echter Namenskonflikt mit PyPI-Library vorhanden)
- **Brand-Images korrigiert:** `icon.png` 256×256, `logo.png` 512×512 (hassfest-Anforderung)

---

### Installation

**HACS (Recommended):**
1. Add custom repository: `Xerolux/idm-heatpump-hass`
2. Search for "IDM Heatpump"
3. Click Install

**Manual:**
1. Download `idm_heatpump.zip`
2. Extract to `custom_components/idm_heatpump`
3. Restart Home Assistant

---

[Full changelog: v0.6.1...v0.6.2](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.6.1...v0.6.2)

---

## [0.6.1] - 2026-05-31

## v0.6.1 - IDM Heatpump

**STABLE RELEASE**

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

### New Features

- Enhanced IDM Heatpump functionality

### Improvements

- v0.6.1: CI fixes, mypy type safety, changelog update (240609f)
- Release v0.6.0 - Update changelog and version files (f116949)

### Bug Fixes

- fix: remove unused misc from type: ignore (80efca8)
- fix: mypy type: ignore comment for ConfigFlowResult fallback (8583c17)
- fix: resolve mypy strict type errors for CI (3bed518)
- style: fix Ruff formatting in library_adapter.py (0d90015)

---

### Installation

**HACS (Recommended):**
1. Add custom repository: `Xerolux/idm-heatpump-hass`
2. Search for "IDM Heatpump"
3. Click Install

**Manual:**
1. Download `idm_heatpump.zip`
2. Extract to `custom_components/idm_heatpump`
3. Restart Home Assistant

---

[Full changelog: v0.6.0...v0.6.1](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.6.0...v0.6.1)

---

### Support

Diese Integration wird in meiner Freizeit entwickelt – deine Unterstützung erhöht die Motivation für weitere Features und Updates! 🚀

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

_Jede Unterstützung ist eine große Motivation! Vielen Dank!_

---

### Feedback & Contributions

- [Report a bug](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md)
- [Request a feature](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=feature_request.md)
- [Contribute](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/CONTRIBUTING.md)

---

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-05-31 22:06:08 UTC_

---


---

## v0.6.1 - CI Fixes & Type Safety

### Bug Fixes

- Fix CI: install `idm-heatpump-api` in GitHub Actions for tests and mypy
- Fix mypy strict type errors across 6 files (library_adapter, config_flow, registers, services, entity, sensor)
- Fix Ruff formatting in library_adapter.py
- Add proper type annotations to all library_adapter.py functions
- Use `ConfigFlowResult` in config_flow.py (with backward-compatible fallback)

---

## [0.6.0] - 2026-05-31

## v0.6.0 - IDM Heatpump

**STABLE RELEASE**

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

### New Features

- Enhanced IDM Heatpump functionality

### Improvements

- Release v0.5.0 - Update changelog and version files (f3bf45c)

### Bug Fixes

- Minor bug fixes and stability improvements

---

### Installation

**HACS (Recommended):**
1. Add custom repository: `Xerolux/idm-heatpump-hass`
2. Search for "IDM Heatpump"
3. Click Install

**Manual:**
1. Download `idm_heatpump.zip`
2. Extract to `custom_components/idm_heatpump`
3. Restart Home Assistant

---

[Full changelog: v0.5.0...v0.6.0](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.5.0...v0.6.0)

---

### Support

Diese Integration wird in meiner Freizeit entwickelt – deine Unterstützung erhöht die Motivation für weitere Features und Updates! 🚀

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

_Jede Unterstützung ist eine große Motivation! Vielen Dank!_

---

### Feedback & Contributions

- [Report a bug](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md)
- [Request a feature](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=feature_request.md)
- [Contribute](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/CONTRIBUTING.md)

---

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-05-31 21:04:55 UTC_

---


---

## v0.6.0 - Domain Rename & Library Integration

---

> ~~### ⚠️ BREAKING CHANGE~~
>
> ~~**Die Integration-Domain wurde von `idm_heatpump` auf `heatpump_idm` geändert.**~~
>
> **Hinweis:** Dieser Domain-Rename wurde in v0.6.2 rückgängig gemacht. Die Domain lautet wieder `idm_heatpump`.
>
> ---

### Changes

- ~~**Domain-Rename:** `idm_heatpump` → `heatpump_idm`~~ (in v0.6.2 wieder rückgängig gemacht)
- **modbus_client.py entfernt:** Direkte Imports aus der PyPI-Library `idm-heatpump-api` statt lokalem Wrapper
- **PyPI-Library als Requirement:** `idm-heatpump-api>=0.3.0` wird automatisch von HA installiert
- **Duplikat `power_limit_hp` behoben:** War fälschlicherweise als Sensor UND Number registriert
- **Test-Datei umbenannt:** `test_modbus_client.py` → `test_library_client.py`
- **Dokumentation aktualisiert:** Alle Logger-Pfade auf `custom_components.idm_heatpump`
- **328 Tests bestanden**, Docker Live-Test gegen echte Wärmepumpe erfolgreich (168 Entities, 106 Register gelesen)

---

## [0.5.0] - 2026-05-31

## v0.5.0 - IDM Heatpump

**STABLE RELEASE**

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

### New Features

- Add 18 missing German names (cascade detail, solar, booster) (d81eeee)
- Add 53 German entity names, fix sensor name fallback to use German names, create API_ISSUES.md with library gaps (d253029)

### Improvements

- Update translations, README, wiki, GitHub Pages; remove duplicate workflow; sync entity counts to 169+ (ce19311)
- Release v0.4.4 - Update changelog and version files (7f72d6d)

### Bug Fixes

- Add 53 German entity names, fix sensor name fallback to use German names, create API_ISSUES.md with library gaps (d253029)
- v0.4.5: Fix error_acknowledge polling, implement selects/switches/numbers, resolve merge conflicts (c5c9a6d)

---

### Installation

**HACS (Recommended):**
1. Add custom repository: `Xerolux/idm-heatpump-hass`
2. Search for "IDM Heatpump"
3. Click Install

**Manual:**
1. Download `idm_heatpump.zip`
2. Extract to `custom_components/idm_heatpump`
3. Restart Home Assistant

---

[Full changelog: v0.4.4...v0.5.0](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.4.4...v0.5.0)

---

### Support

Diese Integration wird in meiner Freizeit entwickelt – deine Unterstützung erhöht die Motivation für weitere Features und Updates! 🚀

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

_Jede Unterstützung ist eine große Motivation! Vielen Dank!_

---

### Feedback & Contributions

- [Report a bug](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md)
- [Request a feature](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=feature_request.md)
- [Contribute](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/CONTRIBUTING.md)

---

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-05-31 19:32:55 UTC_

---


## [0.4.5] - 2026-05-31

### Improvements
- Implemented `get_library_selects()`, `get_library_switches()`, `get_library_numbers()` from library registers
- Numbers now auto-generate from all writable library registers (was only 2 hardcoded before)
- Selects auto-generate from library registers with enum_options (system_mode, hc_X_mode)
- Switches auto-generate from library BOOL writable registers (demand_heating/cooling/dhw/onetime_dhw)
- Rewrote test_registers.py to use correct library naming (hc_ prefix, zm prefix for zones)
- Extended `is_register_unused()` to treat 65535 and 255 as unused sentinel values

### Bug Fixes
- Exclude write-only command registers (error_acknowledge) from polling - fixes "permanently failed" error
- Zone index fix: pass 1-based index to library's `get_zone_module_registers()`

## [0.4.4] - 2026-05-31

## v0.4.4 - IDM Heatpump

**STABLE RELEASE**

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

### Improvements

- Major cleanup of legacy register code (removal of ~900 lines of old local definitions)
- Full migration to `idm_heatpump` library as core (100% Option B)
- Significantly expanded German register names and improved icon handling in the adapter
- All public entity description functions now delegate to the library adapter
- Ruff formatting fixes and lint cleanup

## [0.4.3] - 2026-05-31

## v0.4.3 - IDM Heatpump

**BETA RELEASE - Testing phase, may contain bugs**

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

### New Features

- Enhanced IDM Heatpump functionality

### Improvements

- Release v0.4.2 - Update changelog and version files (a5d92ba)

### Bug Fixes

- Implement selects, switches, numbers from library; fix 65535/255 unused detection; rewrite register tests (2f4e571)

---

### Installation

**HACS (Recommended):**
1. Add custom repository: `Xerolux/idm-heatpump-hass`
2. Search for "IDM Heatpump"
3. Click Install

**Manual:**
1. Download `idm_heatpump.zip`
2. Extract to `custom_components/idm_heatpump`
3. Restart Home Assistant

---

[Full changelog: v0.4.2...v0.4.3](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.4.2...v0.4.3)

---

### Support

Diese Integration wird in meiner Freizeit entwickelt – deine Unterstützung erhöht die Motivation für weitere Features und Updates! 🚀

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

_Jede Unterstützung ist eine große Motivation! Vielen Dank!_

---

### Feedback & Contributions

- [Report a bug](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md)
- [Request a feature](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=feature_request.md)
- [Contribute](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/CONTRIBUTING.md)

---

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-05-31 16:17:12 UTC_

---

## [0.4.2] - 2026-05-31

## v0.4.2 - IDM Heatpump

**BETA RELEASE - Testing phase, may contain bugs**

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

### New Features

- Enhanced IDM Heatpump functionality

### Improvements

- Release v0.4.1 - Update changelog and version files (d7423e0)

### Bug Fixes

- fix: lower pymodbus requirement to >=3.7.0 to match HA bundled version (cd8e211)

---

### Installation

**HACS (Recommended):**
1. Add custom repository: `Xerolux/idm-heatpump-hass`
2. Search for "IDM Heatpump"
3. Click Install

**Manual:**
1. Download `idm_heatpump.zip`
2. Extract to `custom_components/idm_heatpump`
3. Restart Home Assistant

---

[Full changelog: v0.4.1...v0.4.2](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.4.1...v0.4.2)

---

### Support

Diese Integration wird in meiner Freizeit entwickelt – deine Unterstützung erhöht die Motivation für weitere Features und Updates! 🚀

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

_Jede Unterstützung ist eine große Motivation! Vielen Dank!_

---

### Feedback & Contributions

- [Report a bug](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md)
- [Request a feature](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=feature_request.md)
- [Contribute](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/CONTRIBUTING.md)

---

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-05-31 15:11:25 UTC_

---

## [0.4.1] - 2026-05-31

## v0.4.2 - IDM Heatpump

### Bug Fixes
- Lowered `pymodbus` requirement to `>=3.7.0` to fix setup failure with HA's bundled pymodbus version

## v0.4.1 - IDM Heatpump

**BETA RELEASE - Testing phase, may contain bugs**

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

### New Features

- fix: Add 255 handling to German mode options in const.py for consistency during testing (50fb2de)
- fix: Add safe read-only test_connection() method to the HA client wrapper (9877e5d)
- feat: Navigator 10 support + start of migration to idm_heatpump library (9e92c8f)
- feat: HA 2026.5 compatibility, fix all lint/type errors, upgrade deps (bfb3006)
- feat: translate all docs to English, ensure HA 2026.5 compatibility (5943a9f)
- docs: update wiki and add wiki link to config flow (9b586c2)

### Improvements

- release: v0.4.1 - fix register alias mapping, update CI HA version (0ba2564)
- Refactor: optimize code, fix modbus datatypes and update service target definitions (75e1218)
- Release v0.2.9 - Update changelog and version files (4194b26)
- Release v0.2.9 - Update changelog and version files (3047597)
- update-wiki-writing-values (717ba28)
- docs: update wiki and add wiki link to config flow (9b586c2)
- Release v0.2.9 - Update changelog and version files (ad3b675)

### Bug Fixes

- release: v0.4.1 - fix register alias mapping, update CI HA version (0ba2564)
- fix: Add 255 handling to German mode options in const.py for consistency during testing (50fb2de)
- fix: Add safe read-only test_connection() method to the HA client wrapper (9877e5d)
- feat: HA 2026.5 compatibility, fix all lint/type errors, upgrade deps (bfb3006)
- Refactor: optimize code, fix modbus datatypes and update service target definitions (75e1218)
- fix modbus batching and harden service targeting (d808ca6)
- fix-pymodbus-slave-param-issue (660f02e)
- Fix ModbusClientMixin slave/device_id parameter issue (a682ccc)
- fix-pymodbus-version-requirement (e7df2dc)
- Fix: Lower pymodbus requirement to 3.11.2 and support both device_id and slave (12b5177)

---

### Installation

**HACS (Recommended):**
1. Add custom repository: `Xerolux/idm-heatpump-hass`
2. Search for "IDM Heatpump"
3. Click Install

**Manual:**
1. Download `idm_heatpump.zip`
2. Extract to `custom_components/idm_heatpump`
3. Restart Home Assistant

---

[Full changelog: v0.2.9...v0.4.1](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.2.9...v0.4.1)

---

### Support

Diese Integration wird in meiner Freizeit entwickelt – deine Unterstützung erhöht die Motivation für weitere Features und Updates! 🚀

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

_Jede Unterstützung ist eine große Motivation! Vielen Dank!_

---

### Feedback & Contributions

- [Report a bug](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md)
- [Request a feature](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=feature_request.md)
- [Contribute](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/CONTRIBUTING.md)

---

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-05-31 15:04:29 UTC_

---


## [0.4.1] - 2026-05-31

### Bug Fixes
- Fixed register alias mapping: sensor and number entities sharing the same Modbus address now both receive data (was causing number entities for HK A to show unavailable)
- Updated library dependency to `idm-heatpump>=0.2.1` (adds 255 "Not configured" handling for mode options, firmware_version fix)

### Improvements
- Added `collect_alias_map()` for proper multi-name register resolution in coordinator
- Docker test setup added (`docker/`, `run_docker_test.ps1`, `run_docker_test.sh`)
- Live-tested on Navigator 10 with 7 heating circuits, solar, ISC, PV, cascade

## [0.4.0] - 2026-05-31

### Major Features
- **Major architectural change (Option B)**: The integration now uses the official `idm-heatpump` Python library (published on PyPI) as its core for Modbus communication and register definitions. The addon is a thin HA-specific layer on top (via `library_adapter.py`).
- Full support for the official iDM "MODBUS TCP NAVIGATOR 10" register set (June 2025 documentation)
- Added heat sink / plate heat exchanger sensors (addresses 1068–1074), including **Durchfluss Wärmesenke (B2) at 1072** — excellent for strainer/filter monitoring on ALM units
- Added power limitation registers (4108 / 4112) as writable numbers — ideal for demand response and peak shaving
- Added Booster A/B monitoring (4001–4052)
- `modbus_client.py` is now a minimal compatibility wrapper around the library's `IdmModbusClient` (massive code deduplication)
- Added additional fault registers and groundwater temperatures
- Zone modules now correctly default to 6 rooms per module (Navigator 10 / current hardware). Legacy 8-room configurations remain supported via manual setting.
- Improved model detection to recognize Navigator 10 controllers
- All new descriptions and documentation updated to English + German

This work was driven by user feedback (especially from owners of ALM 2-8 with Navigator 10).

## [0.2.9] - 2026-03-23

## v0.2.9 - IDM Heatpump

**STABLE RELEASE**

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

### New Features

- docs: update wiki and add wiki link to config flow (9b586c2)
- Merge pull request #19 from Xerolux/claude/add-code-headers-pzKZI (1fb6526)
- Add Xerolux 2026 copyright header to all Python source files (fa2e121)
- Merge pull request #17 from Xerolux/claude/add-claude-documentation-G9lZu (aa69106)
- docs: add CLAUDE.md with comprehensive codebase guide for AI assistants (6e9eeff)
- Add Tesla referral badge to README (cb6aff5)
- add-ai-heatpump-image (a347d6a)
- feat: add option to toggle cascade registers in config flow (d5176aa)
- docs: add AI-generated heatpump image to README and Wiki Home (57eb301)

### Improvements

- Release v0.2.9 - Update changelog and version files (3047597)
- update-wiki-writing-values (717ba28)
- docs: update wiki and add wiki link to config flow (9b586c2)
- Release v0.2.9 - Update changelog and version files (ad3b675)
- fix-bugs-improve-quality (7312982)
- update-dependencies-2026 (232cffb)
- chore: update dependencies and bump HA min version to 2026.3 (a0ad9a7)
- Update image caption in README.md (f10ef98)
- Release v0.2.8 - Update changelog and version files (7ddf02a)

### Bug Fixes

- fix-pymodbus-slave-param-issue (660f02e)
- Fix ModbusClientMixin slave/device_id parameter issue (a682ccc)
- fix-pymodbus-version-requirement (e7df2dc)
- Fix: Lower pymodbus requirement to 3.11.2 and support both device_id and slave (12b5177)
- fix-bugs-improve-quality (7312982)
- fix: 8 bugs and quality improvements (89fe6d0)
- fix-wiki-links (bce1871)
- fix-wiki-links (29a89e2)
- fix: remove .md extension from wiki internal link in Services.md (297eabd)
- fix: Wiki-Links von raw/blob GitHub-URLs auf korrekte Wiki-Links korrigiert (17e2253)
- fix(config_flow): use description_placeholders for URLs in translations to satisfy hassfest (886d18b)

---

### Installation

**HACS (Recommended):**
1. Add custom repository: `Xerolux/idm-heatpump-hass`
2. Search for "IDM Heatpump"
3. Click Install

**Manual:**
1. Download `idm_heatpump.zip`
2. Extract to `custom_components/idm_heatpump`
3. Restart Home Assistant

---

[Full changelog: v0.2.8...v0.2.9](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.2.8...v0.2.9)

---

### Support

Diese Integration wird in meiner Freizeit entwickelt – deine Unterstützung erhöht die Motivation für weitere Features und Updates! 🚀

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

_Jede Unterstützung ist eine große Motivation! Vielen Dank!_

---

### Feedback & Contributions

- [Report a bug](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md)
- [Request a feature](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=feature_request.md)
- [Contribute](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/CONTRIBUTING.md)

---

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-03-23 18:12:22 UTC_

---

## [0.2.9] - 2026-03-23

## v0.2.9 - IDM Heatpump

**STABLE RELEASE**

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

### New Features

- docs: update wiki and add wiki link to config flow (9b586c2)
- Merge pull request #19 from Xerolux/claude/add-code-headers-pzKZI (1fb6526)
- Add Xerolux 2026 copyright header to all Python source files (fa2e121)
- Merge pull request #17 from Xerolux/claude/add-claude-documentation-G9lZu (aa69106)
- docs: add CLAUDE.md with comprehensive codebase guide for AI assistants (6e9eeff)
- Add Tesla referral badge to README (cb6aff5)
- add-ai-heatpump-image (a347d6a)
- feat: add option to toggle cascade registers in config flow (d5176aa)
- docs: add AI-generated heatpump image to README and Wiki Home (57eb301)

### Improvements

- update-wiki-writing-values (717ba28)
- docs: update wiki and add wiki link to config flow (9b586c2)
- Release v0.2.9 - Update changelog and version files (ad3b675)
- fix-bugs-improve-quality (7312982)
- update-dependencies-2026 (232cffb)
- chore: update dependencies and bump HA min version to 2026.3 (a0ad9a7)
- Update image caption in README.md (f10ef98)
- Release v0.2.8 - Update changelog and version files (7ddf02a)

### Bug Fixes

- fix-pymodbus-version-requirement (e7df2dc)
- Fix: Lower pymodbus requirement to 3.11.2 and support both device_id and slave (12b5177)
- fix-bugs-improve-quality (7312982)
- fix: 8 bugs and quality improvements (89fe6d0)
- fix-wiki-links (bce1871)
- fix-wiki-links (29a89e2)
- fix: remove .md extension from wiki internal link in Services.md (297eabd)
- fix: Wiki-Links von raw/blob GitHub-URLs auf korrekte Wiki-Links korrigiert (17e2253)
- fix(config_flow): use description_placeholders for URLs in translations to satisfy hassfest (886d18b)

---

### Installation

**HACS (Recommended):**
1. Add custom repository: `Xerolux/idm-heatpump-hass`
2. Search for "IDM Heatpump"
3. Click Install

**Manual:**
1. Download `idm_heatpump.zip`
2. Extract to `custom_components/idm_heatpump`
3. Restart Home Assistant

---

[Full changelog: v0.2.8...v0.2.9](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.2.8...v0.2.9)

---

### Support

Diese Integration wird in meiner Freizeit entwickelt – deine Unterstützung erhöht die Motivation für weitere Features und Updates! 🚀

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

_Jede Unterstützung ist eine große Motivation! Vielen Dank!_

---

### Feedback & Contributions

- [Report a bug](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md)
- [Request a feature](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=feature_request.md)
- [Contribute](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/CONTRIBUTING.md)

---

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-03-23 16:45:49 UTC_

---

## [0.2.9] - 2026-03-23

## v0.2.9 - IDM Heatpump

**STABLE RELEASE**

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

### New Features

- Merge pull request #19 from Xerolux/claude/add-code-headers-pzKZI (1fb6526)
- Add Xerolux 2026 copyright header to all Python source files (fa2e121)
- Merge pull request #17 from Xerolux/claude/add-claude-documentation-G9lZu (aa69106)
- docs: add CLAUDE.md with comprehensive codebase guide for AI assistants (6e9eeff)
- Add Tesla referral badge to README (cb6aff5)
- add-ai-heatpump-image (a347d6a)
- feat: add option to toggle cascade registers in config flow (d5176aa)
- docs: add AI-generated heatpump image to README and Wiki Home (57eb301)

### Improvements

- fix-bugs-improve-quality (7312982)
- update-dependencies-2026 (232cffb)
- chore: update dependencies and bump HA min version to 2026.3 (a0ad9a7)
- Update image caption in README.md (f10ef98)
- Release v0.2.8 - Update changelog and version files (7ddf02a)

### Bug Fixes

- fix-bugs-improve-quality (7312982)
- fix: 8 bugs and quality improvements (89fe6d0)
- fix-wiki-links (bce1871)
- fix-wiki-links (29a89e2)
- fix: remove .md extension from wiki internal link in Services.md (297eabd)
- fix: Wiki-Links von raw/blob GitHub-URLs auf korrekte Wiki-Links korrigiert (17e2253)
- fix(config_flow): use description_placeholders for URLs in translations to satisfy hassfest (886d18b)

---

### Installation

**HACS (Recommended):**
1. Add custom repository: `Xerolux/idm-heatpump-hass`
2. Search for "IDM Heatpump"
3. Click Install

**Manual:**
1. Download `idm_heatpump.zip`
2. Extract to `custom_components/idm_heatpump`
3. Restart Home Assistant

---

[Full changelog: v0.2.8...v0.2.9](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.2.8...v0.2.9)

---

### Support

Diese Integration wird in meiner Freizeit entwickelt – deine Unterstützung erhöht die Motivation für weitere Features und Updates! 🚀

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

_Jede Unterstützung ist eine große Motivation! Vielen Dank!_

---

### Feedback & Contributions

- [Report a bug](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md)
- [Request a feature](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=feature_request.md)
- [Contribute](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/CONTRIBUTING.md)

---

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-03-23 16:05:39 UTC_

---

## [0.2.8] - 2026-03-22

## v0.2.8 - IDM Heatpump

**STABLE RELEASE**

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

### New Features

- feat: add BITFLAG datatype for human-readable WP status, fix zone mode to RO sensor (43c21f3)
- fix: remove invalid addresses, add missing cascade/zone sensors per IDM YAML (d97347b)

### Improvements

- Release v0.2.7 - Update changelog and version files (8864a8e)

### Bug Fixes

- fix-modbus-read-errors- (50524af)
- feat: add BITFLAG datatype for human-readable WP status, fix zone mode to RO sensor (43c21f3)
- fix-modbus-read-errors (9d76d58)
- fix: remove invalid addresses, add missing cascade/zone sensors per IDM YAML (d97347b)
- fix: comprehensive register address corrections based on official IDM Modbus YAML (5ae8ea4)

---

### Installation

**HACS (Recommended):**
1. Add custom repository: `Xerolux/idm-heatpump-hass`
2. Search for "IDM Heatpump"
3. Click Install

**Manual:**
1. Download `idm_heatpump.zip`
2. Extract to `custom_components/idm_heatpump`
3. Restart Home Assistant

---

[Full changelog: v0.2.7...v0.2.8](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.2.7...v0.2.8)

---

### Support

Diese Integration wird in meiner Freizeit entwickelt – deine Unterstützung erhöht die Motivation für weitere Features und Updates! 🚀

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

_Jede Unterstützung ist eine große Motivation! Vielen Dank!_

---

### Feedback & Contributions

- [Report a bug](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md)
- [Request a feature](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=feature_request.md)
- [Contribute](https://xerolux.github.io/idm-heatpump-hass/docs/#/contributing)

---

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-03-22 16:59:16 UTC_

---

## [0.2.7] - 2026-03-22

## v0.2.7 - IDM Heatpump

**STABLE RELEASE**

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

### New Features

- Enhanced IDM Heatpump functionality

### Improvements

- Release v0.2.6 - Update changelog and version files (45d37fb)

### Bug Fixes

- fix-modbus-read-errors (ce477e3)
- fix: correct unit conversions, datatypes, and enum labels for sensor registers (2f3e537)
- fix: multiple correctness and robustness improvements (5424c28)
- fix: show Fachmanncode sensors by default and suppress repeated Modbus errors (6702799)

---

### Installation

**HACS (Recommended):**
1. Add custom repository: `Xerolux/idm-heatpump-hass`
2. Search for "IDM Heatpump"
3. Click Install

**Manual:**
1. Download `idm_heatpump.zip`
2. Extract to `custom_components/idm_heatpump`
3. Restart Home Assistant

---

[Full changelog: v0.2.6...v0.2.7](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.2.6...v0.2.7)

---

### Support

Diese Integration wird in meiner Freizeit entwickelt – deine Unterstützung erhöht die Motivation für weitere Features und Updates! 🚀

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

_Jede Unterstützung ist eine große Motivation! Vielen Dank!_

---

### Feedback & Contributions

- [Report a bug](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md)
- [Request a feature](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=feature_request.md)
- [Contribute](https://xerolux.github.io/idm-heatpump-hass/docs/#/contributing)

---

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-03-22 14:11:50 UTC_

---

## [0.2.6] - 2026-03-22

## v0.2.6 - IDM Heatpump

**STABLE RELEASE**

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

### New Features

- chore: Add test_ha and .claude to .gitignore (e532685)

### Improvements

- Release v0.2.5 - Update changelog and version files (6256846)
- Release v0.2.5 - Update changelog and version files (c969fcb)

### Bug Fixes

- Minor bug fixes and stability improvements

---

### Installation

**HACS (Recommended):**
1. Add custom repository: `Xerolux/idm-heatpump-hass`
2. Search for "IDM Heatpump"
3. Click Install

**Manual:**
1. Download `idm_heatpump.zip`
2. Extract to `custom_components/idm_heatpump`
3. Restart Home Assistant

---

[Full changelog: v0.2.5...v0.2.6](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.2.5...v0.2.6)

---

### Support

Diese Integration wird in meiner Freizeit entwickelt – deine Unterstützung erhöht die Motivation für weitere Features und Updates! 🚀

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

_Jede Unterstützung ist eine große Motivation! Vielen Dank!_

---

### Feedback & Contributions

- [Report a bug](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md)
- [Request a feature](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=feature_request.md)
- [Contribute](https://xerolux.github.io/idm-heatpump-hass/docs/#/contributing)

---

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-03-22 12:04:21 UTC_

---

## [0.2.5] - 2026-03-22

## v0.2.5 - IDM Heatpump

**STABLE RELEASE**

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

### New Features

- chore: Add test_ha and .claude to .gitignore (e532685)
- fix: Add CONFIG_SCHEMA to resolve Home Assistant validation error (6a558c8)
- feat: Add badges to top of release notes (5fc5e53)

### Improvements

- Release v0.2.5 - Update changelog and version files (c969fcb)
- Release v0.2.5 - Update version and changelog (2643176)
- Release v0.2.4 - Update changelog and version files (2cb52a7)
- Release v0.2.4 - Update changelog and version files (8f6c3cd)
- Release v0.2.4 - Update changelog and version files (9b1714b)

### Bug Fixes

- fix: Add CONFIG_SCHEMA to resolve Home Assistant validation error (6a558c8)

---

### Installation

**HACS (Recommended):**
1. Add custom repository: `Xerolux/idm-heatpump-hass`
2. Search for "IDM Heatpump"
3. Click Install

**Manual:**
1. Download `idm_heatpump.zip`
2. Extract to `custom_components/idm_heatpump`
3. Restart Home Assistant

---

[Full changelog: v0.2.4...v0.2.5](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.2.4...v0.2.5)

---

### Support

Diese Integration wird in meiner Freizeit entwickelt – deine Unterstützung erhöht die Motivation für weitere Features und Updates! 🚀

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

_Jede Unterstützung ist eine große Motivation! Vielen Dank!_

---

### Feedback & Contributions

- [Report a bug](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md)
- [Request a feature](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=feature_request.md)
- [Contribute](https://xerolux.github.io/idm-heatpump-hass/docs/#/contributing)

---

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-03-22 12:01:52 UTC_

---

## [0.2.5] - 2026-03-22

## v0.2.5 - IDM Heatpump

**STABLE RELEASE**

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

### New Features

- fix: Add CONFIG_SCHEMA to resolve Home Assistant validation error (6a558c8)
- feat: Add badges to top of release notes (5fc5e53)

### Improvements

- Release v0.2.5 - Update version and changelog (2643176)
- Release v0.2.4 - Update changelog and version files (2cb52a7)
- Release v0.2.4 - Update changelog and version files (8f6c3cd)
- Release v0.2.4 - Update changelog and version files (9b1714b)

### Bug Fixes

- fix: Add CONFIG_SCHEMA to resolve Home Assistant validation error (6a558c8)

---

### Installation

**HACS (Recommended):**
1. Add custom repository: `Xerolux/idm-heatpump-hass`
2. Search for "IDM Heatpump"
3. Click Install

**Manual:**
1. Download `idm_heatpump.zip`
2. Extract to `custom_components/idm_heatpump`
3. Restart Home Assistant

---

[Full changelog: v0.2.4...v0.2.5](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.2.4...v0.2.5)

---

### Support

Diese Integration wird in meiner Freizeit entwickelt – deine Unterstützung erhöht die Motivation für weitere Features und Updates! 🚀

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

_Jede Unterstützung ist eine große Motivation! Vielen Dank!_

---

### Feedback & Contributions

- [Report a bug](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md)
- [Request a feature](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=feature_request.md)
- [Contribute](https://xerolux.github.io/idm-heatpump-hass/docs/#/contributing)

---

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-03-22 11:57:43 UTC_

---

## [0.2.5] - 2026-03-22

## v0.2.5 - IDM Heatpump

**STABLE RELEASE**

### Bug Fixes

- fix: Add CONFIG_SCHEMA to resolve Home Assistant validation error (6a558c8)

---

### Installation

**HACS (Recommended):**
1. Add custom repository: `Xerolux/idm-heatpump-hass`
2. Search for "IDM Heatpump"
3. Click Install

**Manual:**
1. Download `idm_heatpump.zip`
2. Extract to `custom_components/idm_heatpump`
3. Restart Home Assistant

---

[Full changelog: v0.2.4...v0.2.5](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.2.4...v0.2.5)

---

### Support

Diese Integration wird in meiner Freizeit entwickelt – deine Unterstützung erhöht die Motivation für weitere Features und Updates! 🚀

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

_Jede Unterstützung ist eine große Motivation! Vielen Dank!_

---

### Feedback & Contributions

- [Report a bug](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md)
- [Request a feature](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=feature_request.md)
- [Contribute](https://xerolux.github.io/idm-heatpump-hass/docs/#/contributing)

---

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

---

## [0.2.4] - 2026-03-22

## v0.2.4 - IDM Heatpump

**STABLE RELEASE**

### New Features

- feat: Add badges and motivation text to release notes (0ab0a04)
- Add files via upload (2710ed2)

### Improvements

- Release v0.2.4 - Update version in manifest (057da6c)
- Release v0.2.3 - Update changelog and version files (98c2d67)

### Bug Fixes

- fix brand Icon (a32c390)

---

### Installation

**HACS (Recommended):**
1. Add custom repository: `Xerolux/idm-heatpump-hass`
2. Search for "IDM Heatpump"
3. Click Install

**Manual:**
1. Download `idm_heatpump.zip`
2. Extract to `custom_components/idm_heatpump`
3. Restart Home Assistant

---

[Full changelog: v0.2.3...v0.2.4](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.2.3...v0.2.4)

---

### Support

Diese Integration wird in meiner Freizeit entwickelt – deine Unterstützung erhöht die Motivation für weitere Features und Updates! 🚀

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

_Jede Unterstützung ist eine große Motivation! Vielen Dank!_

---

### Feedback & Contributions

- [Report a bug](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md)
- [Request a feature](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=feature_request.md)
- [Contribute](https://xerolux.github.io/idm-heatpump-hass/docs/#/contributing)

---

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-03-22 11:51:16 UTC_

---

## [0.2.4] - 2026-03-22

## v0.2.4 - IDM Heatpump

**STABLE RELEASE**

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

### New Features

- feat: Add badges to top of release notes (5fc5e53)
- feat: Add badges and motivation text to release notes (0ab0a04)
- Add files via upload (2710ed2)

### Improvements

- Release v0.2.4 - Update changelog and version files (9b1714b)
- Release v0.2.4 - Update version in manifest (057da6c)
- Release v0.2.3 - Update changelog and version files (98c2d67)

### Bug Fixes

- fix brand Icon (a32c390)

---

### Installation

**HACS (Recommended):**
1. Add custom repository: `Xerolux/idm-heatpump-hass`
2. Search for "IDM Heatpump"
3. Click Install

**Manual:**
1. Download `idm_heatpump.zip`
2. Extract to `custom_components/idm_heatpump`
3. Restart Home Assistant

---

[Full changelog: v0.2.3...v0.2.4](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.2.3...v0.2.4)

---

### Support

Diese Integration wird in meiner Freizeit entwickelt – deine Unterstützung erhöht die Motivation für weitere Features und Updates! 🚀

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

_Jede Unterstützung ist eine große Motivation! Vielen Dank!_

---

### Feedback & Contributions

- [Report a bug](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md)
- [Request a feature](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=feature_request.md)
- [Contribute](https://xerolux.github.io/idm-heatpump-hass/docs/#/contributing)

---

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-03-22 11:49:36 UTC_

---

## [0.2.4] - 2026-03-22

## v0.2.4 - IDM Heatpump

**STABLE RELEASE**

### New Features

- feat: Add badges and motivation text to release notes (0ab0a04)
- Add files via upload (2710ed2)

### Improvements

- Release v0.2.4 - Update version in manifest (057da6c)
- Release v0.2.3 - Update changelog and version files (98c2d67)

### Bug Fixes

- fix brand Icon (a32c390)

---

### Installation

**HACS (Recommended):**
1. Add custom repository: `Xerolux/idm-heatpump-hass`
2. Search for "IDM Heatpump"
3. Click Install

**Manual:**
1. Download `idm_heatpump.zip`
2. Extract to `custom_components/idm_heatpump`
3. Restart Home Assistant

---

[Full changelog: v0.2.3...v0.2.4](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.2.3...v0.2.4)

---

### Support

Diese Integration wird in meiner Freizeit entwickelt – deine Unterstützung erhöht die Motivation für weitere Features und Updates! 🚀

[![GitHub Sponsor](https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue)](https://github.com/sponsors/xerolux)
[![Ko-Fi](https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-blue?logo=paypal&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-red?logo=tesla&style=for-the-badge)](https://ts.la/sebastian564489)

_Jede Unterstützung ist eine große Motivation! Vielen Dank!_

---

### Feedback & Contributions

- [Report a bug](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md)
- [Request a feature](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=feature_request.md)
- [Contribute](https://xerolux.github.io/idm-heatpump-hass/docs/#/contributing)

---

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-03-22 11:47:48 UTC_

---

## [0.2.3] - 2026-03-22

## v0.2.3 - IDM Heatpump

**STABLE RELEASE**

### New Features

- docs: add HA Core integration documentation page (4746602)
- feat: add strict typing and mark all quality scale rules as done (0753c67)
- chore: add coverage and pytest artifacts to .gitignore (f265e03)
- test: add comprehensive test suite with 97% coverage (247 tests) (eaf9422)
- feat: HA quality scale prep – Bronze/Silver/Gold compliance (d2c5463)
- add-donation-badges (072962b)
- docs: add donation badges (Buy Me a Coffee, PayPal, Tesla) to top of changelog (513ae11)

### Improvements

- docs: update version references to HA 2026.3, Python 3.14.2, pymodbus 3.11.2 (9526226)
- fix(quality_scale): update domain-rename status to done (767dc27)
- Release v0.2.2 - Update changelog and version files (824a486)

### Bug Fixes

- fix(quality_scale): mark config-flow and test-coverage as done (429ffae)
- fix(quality_scale): update domain-rename status to done (767dc27)

---

### Installation

**HACS (Recommended):**
1. Add custom repository: `Xerolux/idm-heatpump-hass`
2. Search for "IDM Heatpump"
3. Click Install

**Manual:**
1. Download `idm_heatpump.zip`
2. Extract to `custom_components/idm_heatpump`
3. Restart Home Assistant

---

[Full changelog: v0.2.2...v0.2.3](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.2.2...v0.2.3)

---

### Support

- [Buy Me a Coffee](https://buymeacoffee.com/xerolux)
- [Ko-Fi](https://ko-fi.com/xerolux)
- [GitHub Sponsors](https://github.com/sponsors/xerolux)
- Star this repository

Every contribution is a huge motivation! Thank you!

---

### Feedback & Contributions

- [Report a bug](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md)
- [Request a feature](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=feature_request.md)
- [Contribute](https://xerolux.github.io/idm-heatpump-hass/docs/#/contributing)

---

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-03-22 08:03:14 UTC_

---

## [0.2.3] - 2026-03-21

## v0.2.3 - IDM Heatpump

**STABLE RELEASE**

### Breaking Changes

- **Domain umbenannt:** `idm_heatpump_v2` → `idm_heatpump`
  Bestehende Installationen müssen nach dem Update neu eingerichtet werden (Entities bekommen neue IDs).

### Improvements

- rename: Integration-Domain von `idm_heatpump_v2` auf `idm_heatpump` umbenannt (HA Core Anforderung)
- docs: HA Core Integration Dokumentationsseite hinzugefügt (`docs/ha-core-integration-page.md`)
- fix(quality_scale): Domain-Rename, Config-Flow-Coverage und Test-Coverage als done markiert

---

[Full changelog: v0.2.2...v0.2.3](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.2.2...v0.2.3)

---

## [0.2.2] - 2026-03-21

## v0.2.2 - IDM Heatpump

**STABLE RELEASE**

### New Features

- docs: add Tesla referral and fix PayPal link (7df7ef6)
- feat: add Fachmann Ebene sensors via config flow option (9fe226b)
- docs: add disclaimer - no affiliation with IDM Energiesysteme GmbH (a3da3b2)

### Improvements

- docs: update GitHub Pages and README for v0.2.2 (a684381)
- Update custom funding links in FUNDING.yml (a76e93f)
- Release v0.2.1 - Update changelog and version files (887a67b)

### Bug Fixes

- docs: add Tesla referral and fix PayPal link (7df7ef6)

---

### Installation

**HACS (Recommended):**
1. Add custom repository: `Xerolux/idm-heatpump-hass`
2. Search for "IDM Heatpump"
3. Click Install

**Manual:**
1. Download `idm_heatpump.zip`
2. Extract to `custom_components/idm_heatpump`
3. Restart Home Assistant

---

[Full changelog: v0.2.1...v0.2.2](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.2.1...v0.2.2)

---

### Support

- [Buy Me a Coffee](https://buymeacoffee.com/xerolux)
- [Ko-Fi](https://ko-fi.com/xerolux)
- [GitHub Sponsors](https://github.com/sponsors/xerolux)
- Star this repository

Every contribution is a huge motivation! Thank you!

---

### Feedback & Contributions

- [Report a bug](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md)
- [Request a feature](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=feature_request.md)
- [Contribute](https://xerolux.github.io/idm-heatpump-hass/docs/#/contributing)

---

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-03-21 19:01:43 UTC_

---


## [0.2.2] - 2026-03-21

### New Features

- feat: Fachmann-Ebene Codes as HA sensor entities (optional, enabled via config flow)
  - Two sensors: Ebene 1 (`TTMM`) and Ebene 2 (time-based 5-digit code)
  - Auto-refresh every 60 seconds via `async_track_time_interval`
  - Activate under **Settings → Devices & Services → IDM Heatpump → Options → Fachmann-Ebene Codes anzeigen**

---

[Full changelog: v0.2.1...v0.2.2](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.2.1...v0.2.2)

---

## [0.2.1] - 2026-03-21

## v0.2.1 - IDM Heatpump

**STABLE RELEASE**

### New Features

- test: move tests to root, add full mock test suite (116 tests) (fb7088f)
- fix: HACS validation compliance - remove ignored checks, add daily schedule (acb9a02)
- rename-integration-add-brand-logo (a7e24ea)
- feat: Rename integration to "IDM Heatpump" and add brand logo (118b574)

### Improvements

- Update Home Assistant version to 2025.12.0 (7260658)
- Release v0.2.0 - Update changelog and version files (9e12fd2)

### Bug Fixes

- fix: resolve all CodeQL alerts (eb2be3b)
- fix: HACS validation compliance - remove ignored checks, add daily schedule (acb9a02)

---

### Installation

**HACS (Recommended):**
1. Add custom repository: `Xerolux/idm-heatpump-hass`
2. Search for "IDM Heatpump"
3. Click Install

**Manual:**
1. Download `idm_heatpump.zip`
2. Extract to `custom_components/idm_heatpump`
3. Restart Home Assistant

---

[Full changelog: v0.2.0...v0.2.1](https://github.com/Xerolux/idm-heatpump-hass/compare/v0.2.0...v0.2.1)

---

### Support

- [Buy Me a Coffee](https://buymeacoffee.com/xerolux)
- [Ko-Fi](https://ko-fi.com/xerolux)
- [GitHub Sponsors](https://github.com/sponsors/xerolux)
- Star this repository

Every contribution is a huge motivation! Thank you!

---

### Feedback & Contributions

- [Report a bug](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md)
- [Request a feature](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=feature_request.md)
- [Contribute](https://xerolux.github.io/idm-heatpump-hass/docs/#/contributing)

---

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-03-21 18:27:56 UTC_

---

## [0.2.1] - 2026-03-21

### Fixes

- fix: HACS validation compliance - remove ignored checks, add daily schedule

## [0.2.0] - 2026-03-21

## v0.2.0 - IDM Heatpump

**STABLE RELEASE**

### New Features

- fix: correct device_class, add state_class, service improvements (771b62b)
- feat: improve config flow UI and translations (284f2e6)
- add-missing-registers (2fc9fd9)
- Add missing registers from hacs-idm-heatpump (fa9468e)
- fix-modbus-client-and-add-tests (e7c5ada)
- Fix Hassfest target validation and add brand assets for HACS (6810943)
- Fix encode_value endianness bug, optimize connect(), and add mock tests (8850754)
- feat: add hide_unused option, fix pymodbus compat, dynamic HK sensors (481a4c2)
- feat: add IDM Heatpump integration with full CI/CD, docs, and wiki (450815e)

### Improvements

- optimize-ha-2026-3 (3ad8101)
- optimize-ha-2026-3 (86c0151)
- feat: improve config flow UI and translations (284f2e6)
- refactor: HA 2026.3 compatibility + bug fixes (df3c2e9)
- Enhance config flow with reconfigure support and UI descriptions (5fbf633)
- Update Wiki documentation for Modbus changes and troubleshooting (52a3086)
- Fix encode_value endianness bug, optimize connect(), and add mock tests (8850754)

### Bug Fixes

- fix: lowercase heating circuit identifiers to satisfy HA HACS validator (fab872c)
- fix: write operations now trigger coordinator refresh + use coordinator API (7416ede)
- fix: correct device_class, add state_class, service improvements (771b62b)
- refactor: HA 2026.3 compatibility + bug fixes (df3c2e9)
- Fix hacs-validation `ignore` format (3a0d72f)
- Fix CI by adding `ignore` to hacs-validation.yml (7cf9eac)
- fix-hacs-validation (ea89c76)
- fix-modbus-client-and-add-tests (e7c5ada)
- Fix Modbus datatypes, sizes, and integer multipliers (6f1364e)
- Fix HACS validation ignore parameter string formatting (8f49a43)
- Fix Hassfest target validation and add brand assets for HACS (6810943)
- Fix encode_value endianness bug, optimize connect(), and add mock tests (8850754)
- feat: add hide_unused option, fix pymodbus compat, dynamic HK sensors (481a4c2)
- fix: pymodbus API, FLOAT endianness, scan interval default 10s (768ff40)

---

### Installation

**HACS (Recommended):**
1. Add custom repository: `Xerolux/idm-heatpump-hass`
2. Search for "IDM Heatpump"
3. Click Install

**Manual:**
1. Download `idm_heatpump.zip`
2. Extract to `custom_components/idm_heatpump`
3. Restart Home Assistant

---

Full changelog: Initial release

---

### Support

- [Buy Me a Coffee](https://buymeacoffee.com/xerolux)
- [Ko-Fi](https://ko-fi.com/xerolux)
- [GitHub Sponsors](https://github.com/sponsors/xerolux)
- Star this repository

Every contribution is a huge motivation! Thank you!

---

### Feedback & Contributions

- [Report a bug](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md)
- [Request a feature](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=feature_request.md)
- [Contribute](https://xerolux.github.io/idm-heatpump-hass/docs/#/contributing)

---

**Developed by:** [Xerolux](https://github.com/Xerolux)
**Integration for:** IDM Navigator 2.0 / 10 by IDM EnergieSysteme GmbH
**License:** MIT

_Generated automatically by GitHub Actions on 2026-03-21 12:18:05 UTC_

---

## Related IDM Tools

- [IDM Heatpump Desktop Client](https://xerolux.github.io/idm-heatpump-client/#downloads) — download the desktop app.
- [IDM Tools](https://idmtools.xerolux.de/) — browse the available tools.
