# Stability & Release Readiness

This page records what has been verified, what remains uncertain and what had
to be true before the beta label was removed. It is deliberately stricter than
a normal changelog.

## 0.48.0-b5 beta decision

Owner-approved bugfix-only beta for #944. Complete tariff coverage, actual operating-mode feedback for the local model, and a single stable curve transition. 5,321 unit tests at 100 % line coverage, seven panel tests and three simulated Home Assistant runtimes passed on the merged correction. No new controller reads/writes, cloud behavior or API pin. No physical or live-tariff-provider validation; this does not promote 0.48.0 to stable. [Release evidence](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/release-evidence/0.48.0-b5.md).

## 0.48.0-b3 beta decision

Predictive Advisor 2.0 adds per-circuit guidance, source diagnostics and local comparisons over up to 365 days. Forecasts respect provider units. The outdoor comparison relearns its source once. Nighttime checks leave daytime surplus validation open. [Release evidence](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/release-evidence/0.48.0-b3.md).

## 0.48.0-b2 beta decision

Owner-approved second beta containing #938; weather temperatures are unit-normalized, compared only with current paired hourly readings, and evaluated over completed local calendar days. Cold-day observations require adequate outdoor coverage. Earlier beta outdoor aggregates relearn, other history is retained. No new controller reads/writes or API pin change. #938 passed 5,300 unit tests at 100 % line coverage, all three simulated Home Assistant runtimes and HACS/Hassfest. No physical-plant validation or extended field soak; this does not promote 0.48.0 to stable. [Release evidence](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/release-evidence/0.48.0-b2.md).

## 0.47.0 release decision

Owner-approved combined release #918, #919, #920 and #922. Room-paired dew-point estimates, target-vs-measurement distinction, plant-wide uncertainty, renewed cloud consent across localized forms, structured historical Modbus diagnostics. Fleet comparison is design-only, no new telemetry upload. No controller writes or API dependency changes. Synthetic and simulated HA regression tests; actual cooling-plant validation remains outstanding. [Release evidence](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/release-evidence/0.47.0.md).

## 0.46.0 release decision

Advisor additions for #912 and the Home Assistant 2027.1 package. The original release candidate passed the 100 % line gate (23,120 statements, 5,092 tests) and the real-Home-Assistant lifecycle suite on 2026.11.0 and 2027.1.0b0. The final correction distinguishes observed total and current charge durations from cycle means, limits hydraulic insights to confirmed heating with a running compressor, and keeps missing evidence unknown. The six insights and the report attributes are computed from values the report already holds; inputs the integration does not collect report `unknown`. Not verified on a running plant: the spoken Assist answer, the focus card and the energy flow diagram in a browser, and the 30-day mute across a restart. No controller write, no API pin change (2.29.1).

The corrected candidate passed 5,103 local unit tests (23,127 statements, 100 % line coverage), strict typing and 43 lifecycle tests on real Home Assistant 2026.11.0 with a simulated controller.

## 0.45.2 release decision

Heat diagnostics with API 2.29.1 for #900. Compare Web, Modbus and Analytics separately. [Instructions](Smart-Energy-and-Comfort#heat-comparison). Synthetic intervals and archived snapshots. A long observation on the affected installation remains pending.

## 0.45.1 release decision

The narrow presentation fix for #909 uses the full configured register map to deduplicate the 23 Web measurement candidates only when the corresponding Modbus register exists. The reported Navigator 2.0 diagnostic lists the Web flow meter and no B2 Modbus counterpart; other reported duplicate candidates have corresponding registers. Simulated tests exercise mixed and Web-only paths, zero and missing readings, and the unchanged Modbus priority. No new reads, writes or API dependency; no physical validation or seven-day soak claimed.

## 0.45.0 release decision

Read-only extension with API 2.29.0. No extended soak or live write test.

## 0.44.7 release decision

This narrow follow-up uses an existing read-only per-circuit Navigator 10 Web choice list to restrict manual cooling selection and rechecks the restriction in the existing manual-write queue. It introduces no new write path, register, API dependency or Web request. The reporter's screenshots establish only the two reported circuit menus; the implementation is tested on simulated controller data, with field validation of the new version and a seven-day soak still outstanding. Modbus-only or missing Web details remain unknown.

## 0.44.6 release decision

This narrow presentation fix follows the maintainer's standing authorization
for tested bugfix releases. It makes the advertised preset capability agree
with the existing heating-circuit service guard. Unit tests cover the mode
matrix; the HA service regression uses a simulated Navigator 10 and checks
published attributes across mode changes. The register map, protection and
write paths are untouched. No physical test or seven-day soak is claimed;
a controller-specific cooling availability signal is still unverified.

## 0.44.5 release decision

The maintainer ordered this direct stable patch for field report #894. A
Navigator 10 with the controller's utility lock program enabled answers 255 on
register 90; with `idm-heatpump-api` 2.28.1 the library rejected that value on
every poll and logged a warning. API 2.28.2 declares 255 as the register's
"no value" sentinel — the documented traffic-light states stay 0, 1, 2 and 4,
and an active lock reads *Red* (iDM 812184, section 3.1). A regression test
drives the integration's own client over the real register map: with 2.28.1 it
reproduces the reported warning line, with 2.28.2 the validated poll returns
the value and nothing is logged. Further tests pin that 3, 5 and 254 stay
rejected on all three controller families of address 90, that the PV surplus
diagnostic and the optimizer treat the value as no sample, and that the
register reference lists the sentinel.

On genuine Home Assistant 2026.11.0 over a simulated Navigator 10 with
register 90 forced to 255, the log of 0.44.4 with API 2.28.1 carries the
warning and this release with API 2.28.2 does not; in both runs the *Smart
grid status* sensor is unavailable and the set of unavailable entities is the
same, 48 of 261 against 47 on the baseline without the forced value. The
local gate on the release commit measured 22,703 statements with no missed
line, 4,987 unit tests (two POSIX-only script tests run in CI instead), the
configuration-flow gate at 100 %, 40 real-Home-Assistant tests, mypy strict
over 112 files and ruff clean. No integration code, entity ID, option or
write path changed; the release is the new library pin with its tests and
documentation. No physical controller with the utility lock program was
available to the maintainer; confirmation on the reporting plant remains
open, as do #887 and #890.

## 0.44.4 release decision

The maintainer requested this direct stable patch for the reproduced
profile-transition edge case. On genuine Home Assistant 2026.11.0 with a
simulated Navigator 10, both the successful and failed deferred mode
transitions pass; the thermostat refuses an intervening target edit,
explicit number edits remain independent, and the settled profile accepts
its own temperature range. Unit tests cover the queue lock and deferred
target cancellation. The API pin and all write protection remain unchanged.
No physical controller sign-off or seven-day soak is claimed. Field
confirmation of the previous #887 and #890 fixes remains open.

On the same day the maintainer ordered a function audit of all modules after
four patch releases in two days. Its result is merged into this patch by pull
request, so the pull request's CI matrix covers the whole release. The audit
found that the 0.44.0 split of the configuration flow into four modules was
measured by a gate that covered only one of them; the gate now requires full
line coverage of the whole integration and of all four flow modules. The
local gate on the release commit measured 22,703 statements with none missed,
4,982 unit tests (two POSIX-only script tests run in CI instead) and 40
real-Home-Assistant tests, with mypy strict and ruff clean; nine defensive
guards carry a documented exclusion. The defect with the widest reach — the
energy area could not be saved with an unset power source in 0.44.0 to
0.44.3 — was reproduced and its fix confirmed with the genuine Home Assistant
2026.11.0 frontend over a simulated Navigator 10, and read-only on a v0.44.3
installation. Two points are documented rather than fixed: a time-program
circuit that is currently cooling still shows its heating target, and KNX
commands with deferred UI selections for one register are serialized with the
later write winning. No physical controller was written.

## 0.44.3 release decision

On 28 December 2026 the maintainer authorized a direct stable patch with a
version-specific exception for the seven-day soak and hardware sign-off.
Real Home Assistant tests use a simulated Navigator. The suite covers Eco
and normal targets, competing controls, write guards, recovery and option
persistence. Confirmation from the installations in #887 and #890 remains
open. This decision applies only to 0.44.3.

## 0.44.2 release decision

Maintainer requested a direct patch release for #886 and #887. Scope is
calculated sensor metadata and read-only input selection/provenance; no
controller writes, API pin or configuration options change. Simulated
register tests reproduce the web alias collision and verify native priority,
both input orders, missing readings and the web-only dual-label proxy. A
real Home Assistant 2026.11.0 regression exercises offset-free conversion,
absolute temperatures and persisted Fahrenheit selections. The reported
plant's native register semantics, historical statistic correction and
physical behavior remain unverified; the seven-day soak and live-hardware
candidate smoke are not claimed.

## 0.44.1 release decision

The model picker names the series and labels the exact model field. The KNX address generator link works in the expanded section. The web fallback explains which controls may remain available and how to enable write protection. These changes affect presentation only. Permissions, stored settings and controller communication are unchanged.

For “Any hot water faults?” Assist checks fault indications first. The answer covers the whole plant. A fault code alone does not establish the cause. Assist skips uninitialized outdoor values such as −327 °C and still reports actual frost.

## 0.44.0 release decision

The shorter setup, all configuration areas, write protection and key retention were tested with Home Assistant 2026.11.0, API 2.28.1 and a simulated heat pump. All 30 lifecycle and integration smoke tests passed. The separate calendar switch defaults to off. Users who rely on calendars should enable it alongside controller time programs after updating. Physical controller behavior and the appearance of the new menu on individual phones remain unverified.

## 0.43.0 release decision

Automations react to plant events, the energy statistics report periods and seasons, the controller's weekly time programs are shown read-only, and one option holds the whole integration to read-only. Tests cover the event edges between snapshots, the ledger periods and the season figures, the cycling analysis, the calendar rendering and every refused write path, including the restorations that stay possible; the lifecycle smoke leg proves setup, reload and unload on a real Home Assistant. The screenshots use synthetic example data. The seasonal health checks need weeks of ledger history and start conservative. No controller write was added: apart from the restorations, the new option refuses them all.

## 0.42.1 release decision

This patch limits heating curve advice to observations under the current setting. Tests cover a change during the day, independent circuits, restarts and missing readings. A mobile preview verified the observation period in both languages with simulated data. The physical response of a building remains unverified. No controller writes were added.

## 0.42.0 release decision

Existing observations stay in Observe. Simulate adds virtual decisions. Both modes provide daily and weekly reports and forecast comparisons. Automatic operation is unavailable.

## 0.41.1 release decision

The mobile view explains suggestions using measured values. Observation remains read-only.

## 0.41.0 release decision

An **early, read-only experiment** since 0.41.0. Off by default, including on upgrade. Predictions can be wrong. No automatic transition to control, setpoint changes, writes to 4108 or overrides of existing schedules. Independent automations continue to run.

## 0.40.1 release decision

Rotation is optional. No additional hardware approval.

## 0.40.0 release decision

Experimental and disabled by default. No seven-day soak or confirmation with an independent controller or bivalent heater.

## 0.39.0 release decision

The maintainer waived the seven-day soak for this release. The integration uses the same runtime code as the beta. Read and control permissions default to off. Upgrading preserves previously granted access.

The isolated test exercised SHIP, SPINE, HTTPS and Home Assistant with a simulated Modbus controller. Register 4108 returned to −1 kW after explicit release and after a timed request expired. The earlier direct hardware test did not cover the automated path. [Automatic LPC control](Configuration#automatic-lpc-in-the-lab) remains experimental. Auxiliary heater coverage and interoperability with an independent controller remain unverified.

## 0.38.0 release decision

Cut as a stable minor release on the maintainer's instruction, without the seven-day soak the policy below asks for. What ships: the heat output of a Navigator 1.0/1.7 (`thermal_power_total`, 1072) counts as a thermal source for the COP, the energy statistics, the advisor and the Assist agent when the shared family's registers are absent, and the `idm-heatpump-api` pin moves to 2.27.0, which detects the power measurement at 4122 on a Navigator 1.x independently of the PV block — as an input register (FC04) or, where that is rejected, as a holding register (FC03). A busy or gateway answer during that probe fails the detection as it does for every other probe since 2.26.0. No register map, decode or write change for Navigator 2.0, 10 or Pro, and no option or controller write change anywhere. The pin itself needed [#845](https://github.com/Xerolux/idm-heatpump-hass/pull/845) first: a sentence in `AGENTS.md` that dates the busy-answer change to 2.26.0 was not registered as history, so the automated pin update stopped on it.

The decision rests on the reporter's reads from one Navigator 1.7 (firmware N1.7Z72, without the PV block) and on tests: the library's decision matrix covers every combination of answers on the two function codes, and the integration's cross-repository test pins against the real register maps that 1072 is a thermal source on Navigator 1.x only and is the heat-sink flow rate on the other families. Verified before the release: the local gates on the release commit — the unit suite (4,041 tests, 98 % integration coverage, 100 % config flow) with the published 2.27.0 package at the minimum Home Assistant, strict mypy, ruff, the documentation gates and the real-Home-Assistant smoke suite (21 tests) against Home Assistant 2026.11.0. The library's own suite (934 tests, 90 % coverage) and the integration's whole unit suite against the exact build that was published (4,038 passed) ran before the API went to PyPI, and the build's package files were compared byte for byte with the published wheel. Not verified before the release: the detection of 4122 on a real unit of the form without the PV block — it rests on the reporter's reads, not on a run of this code on such a unit; a unit with a flow sensor, where 1068 may carry a value; and a Navigator 1.x configured with a manual model override, which builds the register map from the chosen name and therefore carries no power measurement.

## 0.37.2 release decision

Cut as a stable patch on the maintainer's instruction, without the seven-day soak the policy below asks for. What ships: the `idm-heatpump-api` pin moves to 2.26.0, whose only change stops Acknowledge and Server Device Busy answers (codes 5/6) from retiring registers. Such an answer to a group read is retried in place and then raised, as a transport failure is; before, the library read every register of the group individually and retired the registers after three polls — the path a proxy's 0x0B took before 0.37.1 ([modbridge#278](https://github.com/Xerolux/modbridge/issues/278)). The same answer during an individual fallback read or a model-detection probe aborts that step. No register map, decode or write change.

The decision rests on the code path shared with 0.37.1 and on the reporter's trace that a proxy's circuit breaker put the four registers of the first poll group on the library's retired list; a controller answering Busy takes the same path. Verified before the release: the local gates on the release commit — the unit suite (4,026 tests, 98 % integration coverage, 100 % config flow) with the published 2.26.0 package at the minimum Home Assistant, strict mypy, ruff, the documentation gates and the real-Home-Assistant smoke suite (21 tests) against Home Assistant 2026.11.0; against the real library, five polls answered with Server Device Busy leave the failure counters empty and ask the group once per poll, a test that fails against 2.25.0. The API's own suite (918 tests) and the integration contract tests against that API passed in continuous integration. Not verified before the release: a controller that answers Busy or Acknowledge on a running plant.

## 0.37.1 release decision

Cut as a stable patch on the maintainer's instruction, without the seven-day soak the policy below asks for. What ships: Modbus gateway exceptions (0x0A/0x0B) — a proxy that cannot reach the controller, or whose circuit breaker is open — are translated as transport errors instead of device errors ([modbridge#278](https://github.com/Xerolux/modbridge/issues/278)). As device errors the library read every register of a failed group individually and retired the registers after three polls, so the entities of the first poll group flapped between unavailable and a value with every scan for the rest of the session. A write that meets such an answer is now reported as not delivered (the *IDM register write connection failed* repair) instead of as a rejected register; registers the library gave up on during an outage are read again when the connection recovers; and the library's one warning per retired register is no longer filtered from the log. No register, option, service or controller write changes; the API pin stays at 2.25.0.

The decision rests on the reporter's description of 2026-12-22: ten unavailable transitions per entity in two minutes at a 12-second cadence for exactly the four external-power registers and the PV-surplus binary sensor, other entities updating at the same poll timestamps, and a proxy log with `Circuit breaker is OPEN` for two minutes after a two-second refusal. Verified before the release: the local gates on the release commit — the unit suite (4,025 tests, 98 % integration coverage, 100 % config flow) with the pinned API at the minimum Home Assistant, strict mypy, ruff, the documentation gates and the real-Home-Assistant smoke suite (21 tests) against Home Assistant 2026.11.0; against the real library, five polls answered with a transport error leave the failure counters empty and the same registers are read again once the proxy answers, and a gateway exception on the write path yields the connection-failed classification. Continuous integration runs the same gates on the pull request and again in the release workflow. Not verified before the release: the affected installation running the new version behind the proxy, and why the controller refused the connections in the first place — that question stays in the proxy's issue.

## 0.37.0 release decision

Navigator 2.0 exposes up to 17 additional read-only source, pump, solar and hot water values through the local web connection. The integration pins API 2.25.0. Existing Modbus entities take precedence. Verified by capture replay and synthetic tests. No long soak or live write test.

## 0.36.1 release decision

Cut as a stable patch hours after 0.36.0, without the seven-day soak the policy below asks for. What ships: the debug line that names the registers the web supplement fills because Modbus reports them as not present is written once per changed set instead of on every poll and every web refresh ([#804](https://github.com/Xerolux/idm-heatpump-hass/issues/804)) — the fill itself is unchanged, and a real Modbus reading still wins as soon as the controller serves one. The manifest declares its categories, `climate.heat_pumps_air_conditioning` and `climate.water_heaters`, which HACS validation had reported as missing. No register, option, service or controller write changes; the API pin stays at 2.24.0.

The decision rests on the reporter's log of 2026-12-20, taken with the old line: 781 identical lines of 1,249 in under four hours on a plant without a plate heat exchanger, with all 329 polls successful. Verified before the release: the local gates on the release commit — the unit suite (4,012 tests, 98 % integration coverage, 100 % config flow) without an importable pymodbus, strict mypy, ruff, the documentation gates and the real-Home-Assistant smoke suite (21 tests) against Home Assistant 2026.11.0; continuous integration runs the same gates on the pull requests and again in the release workflow. The categories were checked against the list HACS generates from Home Assistant core and against hassfest's rules, including its key order, which rejected the first attempt on the pull request. Not verified before the release: the new line on a running plant — the change is covered by the unit suite only — and the Marketplace catalog's use of the categories.

## 0.36.0 release decision

Cut as a stable release on the maintainer's instruction, without the seven-day soak the policy below asks for. What ships: the read-only plant summary report (`generate_plant_report`), the plant health score with a Health view in the generated dashboard, three more automation blueprints (defrost started, low COP alert, maintenance reminder), entity names in seven more languages, a Spanish and Romanian interface, an Assist agent in nine languages, and the room temperature forwarding fix ([#819](https://github.com/Xerolux/idm-heatpump-hass/issues/819), [#804](https://github.com/Xerolux/idm-heatpump-hass/issues/804)): with every source of a heating circuit unavailable, the register's declared "no value" sentinel is written — the library's range check had blocked that write since 0.28.3 — and a sentinel that the library or the controller refuses is reported once per heating circuit. The `idm-heatpump-api` pin moves to 2.24.0, which adds the `allow_sentinel` write option; no other controller write changes.

Verified before the release: the local gates on the release commit — the unit suite (4,006 tests, 98 % integration coverage, 100 % config flow) without an importable pymodbus, strict mypy, ruff, the documentation gates and the real-Home-Assistant smoke suite (21 tests) against Home Assistant 2026.11.0 with the published 2.24.0 artifact; continuous integration runs the same gates on the pull request and again in the release workflow before the artifact is published. Live on one Navigator 10 (firmware `T_NAV10_20.24-2614-g9d3f130d0`, heating circuits A and D): three read-only Modbus polls of 114 registers succeeded, and one guarded write of the sentinel −1.0 to the external room temperature of heating circuit A was accepted — no Modbus exception after 53 ms, readback −1.0, the circuit's room temperature and flow setpoint within their normal noise (19.77 → 19.78 °C and 47.86 → 47.85 °C), heating circuit D untouched. The register already held −1.0, so this confirms that the controller accepts the frame, not the change from a forwarded temperature to the sentinel. Not verified before the release: the affected installation of #819 running the new version, a controller that refuses the sentinel (covered by automated tests only), the report, the health score and the three blueprints on a running Home Assistant, the signed clean-Home-Assistant smoke checklist against the published ZIP, and a multi-day soak.

## 0.35.0 release decision

This stable release with API 2.23.0 adds HTTP readback. Five targets across circuits A and C and domestic hot water matched Modbus in one capture. Two Navigator 10 captures show different access to the station setpoint. There is no evidence that HGL caused the difference. Automated tests cover both cases and startup in Home Assistant. A multi-day field trial remains outstanding.

## 0.34.1 release decision

Cut as a stable patch on the maintainer's instruction, again without the seven-day soak the policy below asks for. What ships: the three hot water station entities (flow, flow switch, pump) are created only where the controller's end-user settings tree shows a station — its page entry or its tapping setpoint — or the hot-water setpoint read succeeded; a complete tree without them removes entities registered by an older version, at setup or once the web supplement arrives ([#809](https://github.com/Xerolux/idm-heatpump-hass/issues/809)). No register, option, service or controller write changes; the API pin moves to the 2.22.0 package, which only adds the tree read.

The decision rests on the controller's own interface dictionary — `N2_HWS_3` "Warmwasserstation 3.0", the tapping setpoint "in systems with an iDM hot water station", `N2_HOT_WATER_STATION` installer-level and "No" without a station — and on one plant with a station. Verified before the release: the local gates on the release commit (unit suite, strict mypy, ruff, documentation gates, real-Home-Assistant smoke suite) with the published 2.22.0 artifact, and CI at Home Assistant 2026.11.0 and 2026.12.2. Live and read-only on the station plant through the integration's own web poll: the setpoint read marks the station, the tree is never read and the poll keeps its 21 frames; with the station page and the setpoint hidden from the library on the same live frames, one tree walk ends in no station, one log line, and the second poll reads no frame for it. Not verified before the release: the settings tree of a plant without a station — the fix relies on it listing neither trace —, a station-2.0 plant, the signed clean-Home-Assistant smoke checklist against the published ZIP, and a multi-day soak.

## 0.34.0 release decision

Cut as a stable release on the maintainer's instruction, without the seven-day soak the policy below asks for: 0.34.0-b1 was published on 2026-12-16, and this release changes candidate code and the runtime dependency (the `idm-heatpump-api` pin moves to 2.21.0), which would restart that clock. What ships: the AI adviser's four Read buttons from b1, the 0.33.2 DHCP discovery fix ([#801](https://github.com/Xerolux/idm-heatpump-hass/issues/801)), the hot-water setpoint located by name in the controller's settings tree with one request and one log line per connection when a controller does not serve it ([#804](https://github.com/Xerolux/idm-heatpump-hass/issues/804)), and the unset-sentinel readback line written once per control and again on each erase ([#805](https://github.com/Xerolux/idm-heatpump-hass/issues/805)). No new controller write path: the web setpoint write sends the same `system.freshwater/save` frame as before, validated against the device-declared range, and sends nothing without a definition.

Verified before the release: the local gates on the release commit — the unit suite (3,956 tests, 98 % integration coverage, 100 % config flow), strict mypy, ruff, the documentation gates and the real-Home-Assistant smoke suite (21 tests) against Home Assistant 2026.12.2 with the published 2.21.0 artifact; continuous integration runs the same gates on the pull request and again in the release workflow before the artifact is published. Live and read-only on one Navigator 10 (jsonVersion 11): the settings tree has 21 pages at userlevel 0; the setpoint definition arrives through the integration's own web poll with the same 21 frames per poll as before; with the item hidden from the library on the same live frames, the first poll walks the tree and logs `not_found` once, and the second poll asks no more. The listing of the network settings page shows the local network code, so the API keeps display values out of parsed listings. Not verified before the release: the affected installation of #804 (its tree still needs a capture), a web setpoint write on a plant that keeps the item under another ID, the signed clean-Home-Assistant smoke checklist against the published ZIP, and a multi-day soak.

## 0.33.2 release decision

This patch for #801 builds on 0.33.1. Home Assistant 2026.11.0 dismissed a DHCP discovery for an existing manual entry and opened the form for another IP address. The test used a simulated Navigator. Field confirmation is pending.

## 0.33.1 release decision

Publishes the 0.33.0 feature line as 0.33.1 because the validation gate refused the `v0.33.0` tag and no release artifact was created: Carnot efficiency and heating-curve previews, an external electric power meter, the HeatpumpMonitor export service, DHCP auto-discovery with a unique-ID-protected flow, seven automation blueprints, five additional UI languages, KNX runtime diagnostics and resend, expanded AI adviser highlights and statistical learning, Assist PV and learning answers, firmware failure tracking, and the `idm-heatpump-api` 2.20.0 pin. The full quality gate — unit suite at 98 % coverage, config-flow at 100 %, mypy strict, ruff, the real-Home-Assistant smoke suite, hassfest and the sensitive-data guard — ran green on the release commit. Not verified before the release: the new sensors and services against physical hardware and a multi-day soak.

## 0.33.0 release decision

Cuts the 0.33.0 feature line: Carnot efficiency and heating-curve preview sensors, an external electric power meter for the energy statistics, the `idm_heatpump.export_heatpump_monitor` service, DHCP auto-discovery, seven automation blueprints, five additional UI languages, KNX runtime diagnostics with `idm_heatpump.resend_knx_values` and a resend button, expanded AI adviser highlights and statistical learning, local Assist answers for PV and learning queries, firmware failure tracking, and the final `idm-heatpump-api` 2.20.0 pin. The tag was pushed, but the release workflow's validation gate refused to publish it: `ruff format --check` failed on `ai_advisor.py`, `services.py` carried a mypy violation the gate had never reached, the entity translation tables lacked the KNX resend button, and the documentation versions still read 0.32.0. No release artifact was created, so no installation can have picked 0.33.0 up; 0.33.1 ships the same feature set with those gates repaired. Not verified before the release: the new sensors and services against physical hardware and a multi-day soak.

## 0.32.0 release decision

Adds three read-only Navigator 2.0 web sensors (hot water boost target and heating circuit A normal/eco cooling setpoints), moves the `idm-heatpump-api` pin to 2.20.0rc2, and hardens lifecycle teardown, web notification timeouts, firmware observation persistence, advisor COP division guards, and platform/config-flow validation. No new writes are introduced. Not verified before the release: multi-day soak on physical hardware.

## 0.31.1 release decision

The `idm-heatpump-api` pin moves to 2.19.1, whose history parsers strip the binary remainder of the controller's 32-bit floats at the source; no frame, entity or option changes and nothing is written to the heat pump. 0.31.0 ran live on the owner's Home Assistant the day before; 2.19.1's unit tests use the remainders that run produced. Not verified before the release: 2.19.1 on a running installation and a multi-day soak. [Release evidence](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/release-evidence/0.31.1.md)

## 0.31.0 release decision

Two services read a Navigator 10's own logged history and statistic history over its local web interface; both answer only with a response and write nothing. The owner's Home Assistant ran 0.31.0-b1 against a Navigator 10: both services answered with the plant's own data in 24–52 ms, and that run exposed two flaws — times labelled UTC although the controller clock shows plant local time, and unrounded 32-bit floats. The stable carries both corrections and the device-info change that Home Assistant 2026.12 asks for. Not verified before the release: the corrections on a running installation and a multi-day soak. [Release evidence](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/release-evidence/0.31.0.md)

## 0.30.6 release decision

The adviser patch renders measured facts locally, fixes communication and learning gaps, computes coverage per measurement, and drops started forecast hours. No controller writes or runtime dependency changes are introduced. The maintainer approved a stable patch without a prerelease soak or fresh installation on physical hardware. Local regression and Home Assistant lifecycle tests used simulated plant data; neither live model behavior nor a field soak was verified. [Release evidence](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/release-evidence/0.30.6.md)

## 0.30.5 release decision

The release notice *Choose the heat pump model from the list* returned after every update on the owner's installation (0.30.4, German interface, model already chosen in the notice). The cause is in the integration, not in Home Assistant: the notice id `whats_new_0_30_0` stays the same across patch releases, every version change re-created the issue, and Home Assistant deletes an issue — and with it its dismissal — the moment a repair flow completes, so the *Fix* path was never covered by "persistent keeps the dismissal". The entry now stores which notice it has seen; a stored heat-pump model counts as handled too, and an update removes a leftover notice. Nothing else changes: no entity, option, register access or report field, and nothing is written to the heat pump. The real-Home-Assistant suite walks the fix flow through the genuine repairs flow manager and two further updates; it failed before the fix. Not verified before the release: the owner's installation after the update — the live check is recorded below. [Release evidence](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/release-evidence/0.30.5.md)


## 0.30.4 release decision

The active-mode slug table was a wrong mapping, not a controller change: the reporter's nine-day history (issue #772, Navigator 2.0) showed the sensor tracking the selected mode while the manuals and `idm-heatpump-api` define their own value set for the read-only registers 1498–1504. The sensor now translates that set; the entity, its register and the raw values stay. Tests pin the separate table, its equality with the shipped state translations in both languages and the sensor's 0/1/2/255 output against the real API register; the climate card and advisors, which read raw values, are untouched. Value 2 (cooling) has no field observation yet. [Release evidence](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/release-evidence/0.30.4.md)


## 0.30.3 release decision

The *Fix* dialogs of three Repairs notices could not be read: the release notice printed a `format.js` placeholder error under its series field (owner's screenshot, German interface), the rejected-PIN notice never had dialog texts, so it showed raw lookup paths as labels (its explanation now opens in that dialog, as Home Assistant requires of a fixable notice), and the scan-interval notice ended in its raw abort reason once its config entry was gone. All three are translation-only changes; no Python module, entity, option, register access or stored data changes, and nothing is written to the heat pump. The unit suite renders every repair flow against its texts in three files, a static check ties every fixable issue to dialog texts, and the real-Home-Assistant suite renders the two textless dialogs against the loaded translations; each failed before the fix. [Release evidence](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/release-evidence/0.30.3.md)


## 0.30.2 release decision

The firmware answer already survived a restart; only the check outcome and its time lived in memory, which the owner noticed as `not_checked` after every restart. Both are now stored in the config entry next to the answer. Tests cover the restore for `completed` and `unavailable`, the rejection of unknown, naive or future timestamps, that the startup firmware is not read as a change, the removal on consent withdrawal and that storing never reloads the entry. No report field changes and nothing is transmitted. [Release evidence](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/release-evidence/0.30.2.md)

## 0.30.1 release decision

The 0.30.0 notice reached Repairs as not fixable, so it offered neither the *Fix* button into the model selection nor a link: found in the live check on a Navigator 10. The notice is now created as fixable. The real-Home-Assistant test asserts the flag, the absent link (hassfest rule) and that the fix flow opens the series form; unit tests cover the series, model and typed-name steps. No entity, option or register access changed. [Release evidence](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/release-evidence/0.30.1.md)

## 0.30.0 release decision

The heat-pump model catalogue is documentation evidence, not a controller fact: the names follow the iDM model list for 2011–2026 and the price list 2026, and no name was verified against a nameplate. Tests pin the count, the coverage of every supplied row, the two-stage selection in setup and reconfiguration, the free-text fallback and the one-spelling rule. Nothing is written to the heat pump and no report field changes. [Release evidence](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/release-evidence/0.30.0.md)

## 0.29.0 release decision

The telemetry client was reviewed against the live IDM Tools API: the server accepts exactly the known fields, so this release adds none and leaves both notice revisions unchanged. Regression tests cover the real service outcomes, the deletion after a refused start, the throttled firmware re-check and the new status sensor. Confirmation on a plant with firmware consent and a model-specific cohort is pending. [Release evidence](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/release-evidence/0.29.0.md)

## 0.28.10 release decision

One week of Navigator 10 history with 47 defrosts is the field evidence: every defrost run was counted as a short cycle. A regression test replays the recorded sequence, and replaying that week through the new rule leaves one real cycle under 15 minutes. Cycle durations recorded before this version are discarded once. Confirmation on the reporting installation is pending. [Release evidence](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/release-evidence/0.28.10.md)

## 0.28.9 release decision

Regression tests cover the reported 139.83 kWh midnight spike and the −1 h runtime reading. Lifecycle tests passed on Home Assistant 2026.11.0 and 2026.12.0b2. Confirmation on the reporting Navigator 10 is pending. [Release evidence](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/release-evidence/0.28.9.md)

## 0.28.8 release decision

The six new Navigator 10 hydraulic-visualization entities are read-only, appear only where the controller delivers the row, and add no controller request: the differential-temperature values ride the `system/overview` frame and M71/M88/M61 ride setting requests already issued. Verified against the reporter's sanitized capture; field confirmation on that plant and the seven-day soak remain open. [Release evidence](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/release-evidence/0.28.8.md)

## 0.28.7 release decision

Home Assistant's start and cancel services restored the saved setpoint and withdrew the boost's own demand on a simulated Navigator. On the reporting Navigator 10, confirmation that charging stays off when the controller returns from standby to automatic is pending. [Release evidence](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/release-evidence/0.28.7.md)

## 0.28.6 release decision

The regression test reproduced a setpoint stuck at 60 °C after an early cancellation. The fixed integration restored 52 °C after one cancellation with either task scheduling mode. Confirmation on the reporting Navigator 10 is pending. [Release evidence](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/release-evidence/0.28.6.md)

## 0.28.5 release decision

This patch adds diagnostics to the existing boost recovery path. The regression test models two EEPROM refusals followed by a successful restoration to 52 °C after a single cancellation. Confirmation of the displayed setpoint on the reporting Navigator 10 is still pending. [Release evidence](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/release-evidence/0.28.5.md)

## 0.28.4 release decision

The integration pins stable API 2.17.0. Regression tests cover cancellation during a write cooldown and recovery after a partial restoration. Fifteen lifecycle tests passed on Home Assistant 2026.11.0. After a Core restart, an upgraded Home Assistant 2026.11.2 loaded integration 0.28.4 and API 2.17.0. Modbus and local web polling both succeeded. The displayed flow/return difference and instantaneous COP agreed with the source readings. Hardware verification was read-only. [Release evidence](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/release-evidence/0.28.4.md)

## 0.28.3 release decision

The maintainer authorized publication with an exception to the seven-day
soak and fresh-hardware installation checklist. The integration behavior
matches the published 0.28.3-b2 candidate. Its ZIP and checksum were verified.
On a Navigator 10, the manual DHW boost submitted the one-time demand and
restored the setpoint while keeping Automatic selected. Neither five-minute
test produced a DHW charge. Verify the physical charge on your own controller
before relying on this action. See [candidate evidence](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/release-evidence/0.28.3-b2.md).

## 0.28.2 release decision

The patch publishes the read-side corrections already merged in PR #722. The regression suite covers summer and winter time, circuit discovery without A, and the observed negative pump output. This patch uses a same-day stable cut. No new controller write path or dependency change ships.

## 0.28.1 release decision

The operating analysis now saves checkpoints during continuous polling,
skips outcomes for interrupted hot-water charges, and splits observed
hot-water runtime at local midnight. Regression tests cover all three
cases; the real Home Assistant store confirms checkpoints are written
during uninterrupted polling. Existing storage, polling inputs and
controller write paths are unchanged. The maintainer approved publishing
the patch without the seven-day observation period once CI and the Home
Assistant smoke tests pass.
[Detailed evidence](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/release-evidence/0.28.1.md)

## 0.28.0 release decision

Documentation-only: no runtime module changed. The manifest's `quality_scale`
metadata rises from `gold` to `platinum` on the strength of the completed
self-assessment record; `quality_scale.yaml` states its basis in the header,
and `tests/test_quality_scale.py` pins all 54 rules of the current official
scale — rule IDs, tier banners, statuses, written reasons, and the manifest
tier derived from the fulfilled rules. The five exemptions are properties of a
local Modbus TCP integration (no conditions, triggers, reauthentication or
discovery protocol). The local suite passed 3,652 tests with 98.45 %
integration coverage; strict typing passed for 90 modules; 14 real-HA
lifecycle tests passed against Home Assistant 2026.11.0; runtime pins stay
unchanged (API 2.16.2). The sensitive-data guard now scopes itself to
committable files instead of the test bench's git-ignored runtime volume.
No plant interaction exists to validate — the release touches no runtime
code path.

## 0.27.2 release decision

A same-day patch for the hot-water report
[#713](https://github.com/Xerolux/idm-heatpump-hass/issues/713): the
reporter's diagnostics showed the normal charge cycling between 46 °C and
50 °C while `dhw_setpoint` reads 55 °C, so the health monitor's
`setpoint − 5 K` comparison flagged every normal cool-down. The corrected
check is read-only and charge-cycle based: it adds `dhw_demand` edge tracking
to the operation analysis and keeps its three inputs in the always-polled
register set — adjacent batches, no additional physical Modbus request. Two
German entity display names follow the Navigator interface wording; entity
IDs are unchanged. The local suite passed with 98.45 % integration and
100 % config-flow coverage; strict typing passed for 90 modules; 14 real-HA
lifecycle tests passed against Home Assistant 2026.11.0; the API pin stays
2.16.2. The charge-cycle judgment is validated against the reporter's
diagnostic snapshot and synthetic cycle series, not a live plant replay.
[Detailed evidence](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/release-evidence/0.27.2.md)

## 0.27.1 release decision

This patch adds only local, bounded network reason counters to existing request diagnostics. High-level outcomes, request execution/retries, entity IDs, consent and transmitted telemetry remain unchanged. Synthetic tests cover wrapped Linux/Windows error codes, unknown/suppressed/cyclic/deep chains, redaction safety, window expiry and unchanged exception propagation. The real-Home-Assistant lifecycle smoke suite passes; the release requires the complete coverage, typing, lint and documentation gates before tagging. No live plant was deliberately disconnected or reconfigured, and historical failures remain unexplained. [Troubleshooting](Troubleshooting#per-request-metrics).

## 0.27.0 release decision

The stable ships the 0.27.0-b4 line unchanged: after the b4 tag (2026-11-10)
only wiki documentation landed (PR #706), so the code carries six days of
field soak across the four published betas with no blocking report filed
against them. The transport metrics are passive — no additional request — and
the rebuilt PV zero-power workaround stays off by default and only writes when
explicitly enabled, so no new plant write path ships enabled. The local full
suite passed 3,619 tests with 98.52 % integration coverage and 100 %
config-flow coverage; strict typing passed for 90 modules; 14 real-HA
lifecycle tests passed against Home Assistant 2026.11.0; runtime pins are
current (API 2.16.2 unchanged since 0.26.12; the tmodbus 1.1.0 major is held
for review deliberately). Firmware-orientation restart persistence is covered
synthetically; the PV heartbeat mechanism is validated by a Navigator 10 live
series, and no live plant was re-checked for the stable cut itself.
[Detailed evidence](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/release-evidence/0.27.0.md)

## 0.26.13 release decision

The richer notice title is presentation only: the title is a translation
string enforced by a placeholder and EN/DE parity contract test, and no
integration module changed, so existing acknowledgements, entity IDs and
the consent model are untouched. API 2.16.2 remains pinned from 0.26.12; the
release hardens release plumbing only — the pin updater now covers the
parity-test rejection fixture, and the dated pin comparisons on this page
(unchanged-from 0.26.1/0.26.0/0.25.0) are restored to their published versions
and protected as history statements. Real-HA lifecycle smoke tests pass against
Home Assistant 2026.11.0; no live plant was re-checked for this release.
[Detailed evidence](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/release-evidence/0.26.13.md)

## 0.26.12 release decision

Firmware sharing preserves existing consent revision `idm-firmware-v1`, does not enable disabled options and retains telemetry settings. Synthetic regression gates cover existing consent, single-version equality, explicit component scope and suppression of ambiguous Pro update hints. Firmware source indexing is encrypted, bounded and linked to source retention; server tests cover expiry, old-client HTTP compatibility, restart persistence and changed ciphertext. Full integration/config-flow coverage, strict typing and real-HA lifecycle checks must pass before publication. No new plant write, physical Pro identification or firmware installation is claimed. API 2.16.2 remains pinned. [Evidence](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/release-evidence/0.26.12.md)

## 0.26.11 release decision

The capture-confirmed missing-circuit reply has a precise API error classification.
Synthetic regressions cover request binding, malformed/unknown notes and retaining
other successful circuits. The local full suite passed 3,523 tests (two skips), with 98.58% integration
coverage and 100% config-flow coverage. Strict typing passed for 88 modules;
14 real-HA lifecycle tests passed. CI and the release workflow repeat the gates.
No new physical controller run, forced fault, Pro browser authentication or
undocumented register mapping was validated for this patch. Existing histories,
consents and writes remain unchanged. The source pins API 2.16.2; open evidence
and limitations are tracked in [Findings](Findings-and-Documentation).

## 0.26.10 release decision

The Telemetry subdevice is a placement-only change: scope resolution, consent
gated seeding and stale-device cleanup are unit-tested, entity IDs and history
are preserved by construction (only the device assignment changes), and the
real-HA smoke tests pass against Home Assistant 2026.11.0. No live plant with
the hierarchy enabled was re-checked after the move. The tested dependency
pair stays at API 2.16.1 and the existing transport floors. [Detailed evidence](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/release-evidence/0.26.10.md)

## 0.26.9 release decision

Telemetry delivery transparency is unit- and contract-tested, not field-proven:
the status sensor, repair threshold, 4xx/429 split, report-ID stability, cooldown
error and shared scheduler are covered by the local suite against stubbed
endpoints, and no real submission to IDM Tools was performed during development.
The transmitted schema, consent policy `idm-telemetry-v3`, schedules and the
erasure process are unchanged. The tested dependency pair stays at API 2.16.1
and the existing transport floors; real-HA lifecycle smoke tests pass against
Home Assistant 2026.11.0. [Detailed evidence](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/release-evidence/0.26.9.md)

## 0.26.8 release decision

The GLT readback sensor startup omission is reproduced and corrected; live
sentinels still control availability. The real-HA regression preserves entity
IDs, Number readback polling and recovery through forwarding off/on/off reloads.
Controller display flicker remains open. The tested dependency pair stays at
API 2.16.1 and the existing transport floors. Two verified private captures
were replayed for #577 without proving a new parser defect or attribution. [Detailed evidence](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/release-evidence/0.26.8.md)

## 0.26.7 release decision

The maintainer requested a stable 0.26 fast-follow for a community field report (#668): a Navigator 2.0 heating circuit without a wired room sensor answers register 1364 with about -327.22 °C of uninitialized memory, permanently tripping the implausible-value health check — the same sentinel the advisor has treated as missing since #504. The fix classifies readings at or below -300 °C as *sensor not present* across the health check, sensor availability and climate/water-heater publication; decoding is unchanged and genuinely out-of-range values still trip the check. The band rule is published by the pinned API 2.16.1 (`is_uninitialized_temperature`) and imported as the single rule. Regression tests cover the health check, entity availability with and without raw-value mode, the temperature-register scope, climate and water-heater publication; the full local suite passed (3492 tests, 98.64% coverage), config flow reached 100%, strict typing passed and 13 genuine HA lifecycle tests passed against Home Assistant 2026.11.0. No wired-sensor plant was retested in the field and a fresh hardware installation from the published ZIP has not been completed. [Detailed evidence](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/release-evidence/0.26.7.md).

## 0.26.6 release decision

The maintainer requested a stable 0.26 patch with a default-off workaround after an authorized Navigator 10 live test: repeated successful zero writes coexisted with message 20300, and a 60-second 0.01 kW production test cleared it without acknowledgement after about 20 seconds. This is evidence for one firmware/plant, not a universal watchdog or firmware diagnosis. Runtime pins and the HA baseline are unchanged. Regression tests cover exact zero, invalid sources, positive production and unmodified household/surplus calculations across setup, options and reconfiguration. The full local suite passed (3463 tests, 98.64% coverage), config flow reached 100%, strict typing passed and 13 genuine HA lifecycle tests passed before the metadata-only release preparation. The patch is a deliberate stable fast-follow; a seven-day unchanged-candidate soak and fresh hardware installation from the published ZIP have not been completed. [Detailed field evidence](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/release-evidence/0.26.6.md).

## 0.26.5 release decision

Regressions cover both firmware prefixes, lookalike rejection and shared firmware-entity placement under Diagnostics. Existing IDs and consent are retained. Transport success alone does not establish a controller model; missing or conflicting evidence must remain unknown.

## 0.26.4 release decision

The mismatched-checkpoint regression reproduces an independent analysis store advancing without matching telemetry elapsed time. The fix resumes a coherent saved counter/time pair, preserves immutable retries and omits legacy duration windows once. Strict typing, the client regressions and genuine Home Assistant lifecycle tests pass; CI covers the full release gate. Server quality rules use synthetic fixtures, retain originals and distinguish per-metric source coverage. This does not establish fleet-wide performance or prove the exact history of an older aggregate.

## 0.26.3 release decision

0.26.3 adds optional, default-off plant reports and an independently consented firmware query. Local operation remains independent. Persisted reports, randomized schedules and narrowly scoped historical technician-ID cleanup are covered by tests. Strict typing, targeted unit tests and genuine Home Assistant lifecycle tests pass. The server uses an independent erasure journal inside unprivileged LXC 117. These technical checks do not establish multi-day reliability or replace legal review of the operator notice.

## 0.26.2 release decision

**0.26.2** is a stable feature patch adding five UI languages. Home Assistant
merges `translations/<lang>.json` over `translations/en.json`, so the five new
files ship exactly the visible UI surface — config and options flow steps,
errors, aborts, services, issues/repairs, selectors and exceptions, 419
strings each — while entity names keep the English fallback. A new parametrized
parity test guards every file: no orphan keys, no empty values, and every
`{placeholder}` of the English source must survive the translation, so a bad
translation cannot break a screen. The five translations were produced in one
pass and are not yet native-reviewed; corrections from the field are welcome
and can ship as patch releases. The installer checklist page (EN+DE in the
wiki, five printable translations under `docs/examples/`) documents the
installer-level enablement path, and the documentation home forwards German
browsers once per session only (explicit switch stays available). Full quality
gate on the cut: two-leg CI matrix with coverage gates, strict mypy, ruff,
hassfest, real-Home-Assistant lifecycle smoke, CodeQL/pip-audit, credential
scan. Runtime pins unchanged from 0.26.1 (`idm-heatpump-api[web]==2.16.1`).

## 0.26.1 release decision

**0.26.1** is a fast-follow stable patch on the 0.26.0 line with exactly one
change: **the technician access-code feature is removed for safety reasons**
(the calculation module, both sensor entities, the *Technician Level* option,
tests and documentation). Computing the controller's installer-level codes and
serving them as sensors cut short an access level iDM reserves for trained
installers — in tension with the project's own write-safety rules and the
community norm of never unlocking installer functions. Every wiki step that
previously told users to sign in at that level now states that the heating
installer enables Modbus TCP / the GLT-PV function, and the instructions
continue from there. The full quality gate ran on the cut itself (two-leg CI
matrix with coverage gates, strict mypy, ruff, hassfest, real-Home-Assistant
lifecycle smoke, CodeQL/pip-audit, credential scan); the register catalogue
and all runtime pins stay identical to 0.26.0 (`idm-heatpump-api[web]==2.16.1`
— no runtime dependency moved). Removing the two entities needs no migration;
settings, dashboards and all other entities are untouched, and rollback to
0.26.0 restores the previous behaviour. A repository-wide scan verified that
no original or converted iDM document is committed anywhere, and a short
data-provenance note now opens the register pages.

## 0.26.0 release decision

**0.26.0** is a deliberate fast-follow stable cut without a public beta line:
the network-scan setup flow (developed and merged as 0.26.0-b1, #648) plus the
B10 high-pressure web-sensor correction (#649). The reasoning: the B10 fix is a
one-line metadata change (`inverted=True`, no write path, no polling change —
display semantics of one web binary sensor only) whose field evidence was
unambiguous, and holding it back through a beta cycle would leave a
permanently-latched false fault on affected plants. The scan flow is
setup-only, sends no Modbus bytes (single TCP connect on port 502) and reads
nothing. The full quality gate ran on the cut itself: the two-leg CI matrix
(Python 3.14 × HA 2026.11.0 × manifest-pinned/api-main) with coverage gates,
strict mypy, ruff, hassfest, the real-Home-Assistant lifecycle smoke leg,
CodeQL/pip-audit and the credential scan. The API pin stays at the validated
`idm-heatpump-api[web]==2.16.1` — identical to 0.25.0, no runtime pin moved.
No beta soak: accepted consciously for the two scoped changes above; anything
larger returns to the beta line. Rollback is safe (no stored-data change, no
entity-ID change).

## 0.25.0 release decision

**0.25.0** is the stable cut of the b1–b9 line (2026-10-29 through
2026-11-04; the unpublished b8 candidate is fully contained in b9) and the
Home Assistant 2026.11 platform release. Every beta of the line passed the
full quality gate before its merge — the two-leg CI matrix (Python 3.14 ×
HA 2026.11.0 × manifest-pinned/api-main) with the coverage gates, strict
mypy against the real Home Assistant runtime, ruff, hassfest, the
real-Home-Assistant lifecycle smoke leg and the credential scan — and the
cut re-ran the whole suite against the promoted stable API pin (3,350+
tests, 98.8 % coverage at the minimum Home Assistant 2026.11.0). The
advisor additions are strictly read-only (shared evidence storage, no
write path, no EEPROM-sensitive register); the GLT sentinel logging is
diagnostics-only and silent without debug logging. The 2026.11 minimum is
declared in the manifest `homeassistant` key and HACS and gated at setup
(#632, field-reported by @x29a); installations on 2026.8–2026.10 stay on
0.24.0-b2. `idm-heatpump-api` `2.16.0` — identical code to the line's
`2.16.0b3` pin, promotion-only — is the validated pair with this cut and
was published on PyPI before the integration tag.

## 0.23.2 release decision

**0.23.2** is the stable cut of the five-beta line (b1–b5, 2026-10-24
through 2026-10-27). Every beta of the line passed the full quality gate
before its merge — the two-leg CI matrix (Python 3.14 × HA
2026.11.0 × manifest-pinned/api-main) with the coverage gates,
strict mypy against the real Home Assistant runtime, ruff, hassfest, the
real-Home-Assistant lifecycle smoke leg and the credential scan — and the
cut itself re-ran the whole suite against the promoted stable API pin
(3,175+ tests, 99.7 % coverage). The advisor changes are strictly
read-only (additive storage fields, no write path, no EEPROM-sensitive
register); the anomaly machinery re-baselines once per plant after the
update, which the upgrade notes call out. The dual-label fix (#598) was
confirmed live by the reporter on his AERO ALM 6–15 for b4; the M125 pump
mapping (API #151) carries the reporter's live WebSocket evidence for the
setting table. `idm-heatpump-api` `2.14.5` is the validated pair with
this cut; the line's prerelease pin was promotion-only. #598 and API #151
are closed; #577, #493 and #596 wait on
reporter field data and are not claimed fixed here.

## 0.23.2-b4 validation scope

This beta fixes the Navigator 10 dual-label sensors (#598) with
integration-side code only; the API pin stays `2.14.5b2`. `B33/B113` and
`B34/B114` map to their own intermediate-circuit value keys — deliberately
overriding the library's mapping onto the plain flow/return keys, which
`setdefault` could not replace — so the entities exist next to a Modbus
connection. Plants without a separation heat exchanger keep the duplicate
suppression for plain B33/B34. The full integration suite (3,149 tests,
99.82 % coverage), strict mypy, ruff and the real-Home-Assistant smoke tests
passed on the released pin.

Issue #598 stays open until the reporter confirms the renamed entities on his
plant. Issue #577 remains open for the Navigator 1.7 web responses and exact
raw status-register requests. Issue #493 was reopened after the reported
recurrence; its cause and controller-side retention are not proven. Neither
#577 nor #493 is claimed fixed by this beta.

## 0.23.2-b3 validation scope

This beta pins the API maintenance prerelease `2.14.5b2`. Model detection now
batches its heating-circuit probes behind individual gate probes with a
per-slot fallback; detected models, circuits and entities are unchanged, and
no register-map or write-path behavior moved. The full integration suite
(3,149 tests, 99.82 % coverage) and the dependency-freshness and
documentation-version guards passed against the published PyPI artifact.

Issue #577 remains open for the Navigator 1.7 web responses and exact raw
status-register requests. Issue #493 was reopened after the reported recurrence;
its cause and controller-side retention are not proven. Earlier release
decisions below record the evidence and decisions made at their respective
dates, not the current issue status. Neither issue is claimed fixed by this beta.

## 0.23.2-b2 validation scope

This beta adds recognition for Navigator 10 dual-label sensor identifiers
(`B33/B113` and `B34/B114`) used on installations with an intermediate loop
(Trennwärmetauscher / frost-protected outdoor loop, #598) and cleans Python 3.14
event loop warnings and quality-scale pins (#599).

Issue #577 remains open for the Navigator 1.7 web responses and exact raw
status-register requests. Issue #493 was reopened after the reported recurrence;
its cause and controller-side retention are not proven. Earlier release
decisions below record the evidence and decisions made at their respective
dates, not the current issue status. Neither issue is claimed fixed by this beta.

## 0.23.1 release decision

**0.23.1** is a stable fix release straight off main, no prerelease line:
both fixes are small, locally bounded and carried by focused tests. The
full quality gate passed on both pull requests before the merge
(#579, #580): the two-leg CI matrix (Python 3.14 × HA
2026.11.0 × manifest-pinned/api-main) with the coverage gates,
strict mypy against the real Home Assistant runtime, ruff, hassfest, the
real-Home-Assistant lifecycle smoke leg and the credential scan. The
register-map correction was reproduced locally against the pure resolver
before any code changed, and the counter guard was verified with the
reporter's exact readings (10036.0 → 10035.99). Field confirmation is
expected from both reporters on the release; #577 stays open until the
reporter confirms auto mode on his hybrid plant.

## 0.23.0 release decision

**0.23.0** is the stable cut of the line that ran through fourteen
prereleases (b1–b14, 2026-10-17 through 2026-10-20). For the cut, the
full quality gate passed on the release tree: the two-leg CI matrix
(Python 3.14 × HA 2026.11.0 × manifest-pinned/api-main) with the
coverage gates, strict mypy against the real Home Assistant runtime,
ruff, hassfest, HACS, the real-Home-Assistant lifecycle smoke leg and the
release workflow's package-to-tag verification. The line was exercised in
the field continuously: every beta ran live on the maintainer's Navigator
10 plant as it shipped (the b10–b14 advisor work was verified there hour
by hour, ending in an observed hot-water charge inside the recommended PV
window on 2026-10-20), the FLOAT32 flow-register correction was confirmed
live on two plants (discussion #516), and the reporters behind #532,
#537–#539 and #546 validated their fixes directly. The unchanged b14
candidate soaked for about a day before this cut — short of the seven-day
gate, and the line's code changed almost daily. The maintainer decided to
cut anyway: the only write-path changes in the line confine themselves to
write-confirmation scheduling (#537 and its per-task tracking follow-up,
running live on the reference plant since 2026-10-17/18), the register-map
change is a read-typing correction, the advisor and storage changes are
local (additive storage fields, one-time building-model relearn, per-mode
counters starting at zero), and no EEPROM-sensitive register is touched by
any new path. Issue #493 is closed (controller-internal on the reporter's
firmware; the cyclic GLT refresh stays); `idm-heatpump-api` `2.14.4` is
the validated pair with this cut.

## 0.23.0-b10 release decision

**0.23.0-b10** bundles the advisor review pass (forecast time path,
recommendation lifecycle, model quality, write throttling) with the new
per-mode COP statistics. The riskiest items and how they are contained:
the building-model storage version bump forces a one-time relearn of the
heat-loss and flow-curve models (same mechanism as b7/#546, documented in
the changelog); the `refreshed_at` TTL anchor is an additive storage field
parsed defensively from older stores; and the per-mode energy counters
start at zero on adoption, never touching the existing all-mode totals.
The forecast fixes (local-time window rendering, quarter-hour grid
folding, price dedup) are read-path only. Live verification on the
reference plant follows this release: new `energy_cop_heating_*` /
`energy_cop_dhw_*` sensors, local window times on the DHW
recommendation, and the one-time model relearn; the evidence file
`docs/release-evidence/0.23.0-b10.md` records the outcome.

## 0.23.0-b5 release decision

**0.23.0-b5** carries the advisor presentation polish and the web-value
fallback from the same field pass: the recommendation topic superseding
(one active entry per topic, user status inherited across daily
re-issues) and the #516 fallback (web values fill registers whose Modbus
reading is the not-present pattern; real Modbus values always win). Both
are read-path changes with focused tests (topic superseding, fallback
selection matrix). The three b4 fixes were verified live on the reference
plant after the HACS update and restart: the periodic coordinator-wide
unavailability windows are gone (#537, verified across two forwarding
intervals), the operation reason reports English labels only (#538) and
the advisor shows `flow_sensor: false` with flow samples counting as
unavailable on the no-TWT plant (#539) — which this beta's fallback can
now lift again wherever the web supplement serves a real flowmeter
value. Issues #537/#538/#539 closed as completed.

## 0.23.0-b4 release decision

**0.23.0-b4** ships the three findings from the advisor field-feedback
pass (reference plant, 0.23.0-b3, evidence in issues #537/#538/#539). The
availability flap (#537) is the significant one: its root cause is a
silently-swallowed `CancelledError` in Home Assistant's coordinator
pinned by a real-HA probe, fixed by a scheduling guard — verified by
three new real-Home-Assistant regression tests alongside the lifecycle
smoke leg. #538 and #539 are read-path classifications (label vocabulary
mapping, no-TWT flow gating). All three stay open until confirmed on the
reference plant after the HACS update. The advisor's core question was
answered by the same pass: the heating-curve recommendations match the
controller's own display and the room temperatures, with rising daily
confidence — the advisor itself needed no change.

## 0.23.0-b1 release decision

**0.23.0-b1** opens the 0.23 line with two fixes carved from issue #532's
evidence (Navigator 2.0 reporter, diagnostics and log attached): the
register-side "not present" sentinels ship in the freshly released
device-logic patch (exactly pinned in the manifest; compatibility matrix
updated), and
the integration-side `---` web placeholder handling. Both are read-path
classification changes — no write path, no register map addresses, no
configuration surface moved. The prerelease was cut to give the reporter
and the field a testable build quickly; the issue stays open until the
reporter confirms the warnings and the listener-error flood are gone on
his plant. Deliberate non-changes: `ext_humidity` above 100 % stays
rejected (upstream KNX data), the corrupt-batch re-read recovery of
issue #69 is untouched (sentinels are per-register, not validator-wide),
and the Navigator 1.7 map is not modified (separate protocol family, no
hardware capture).

## 0.22.0 release decision

**0.22.0** is the stable cut of the resilience line that ran through seven
prereleases (b1–b7, 2026-10-13 through 2026-10-15) and absorbed the
never-promoted 0.21.3 line. For the cut, the full quality gate passed on the
tagged tree: the two-leg matrix (Python 3.14 × HA 2026.11.0 ×
manifest-pinned/api-main) with coverage 95 % and `config_flow` 100 %, strict
mypy against the real Home Assistant runtime, ruff, hassfest, HACS, the
real-Home-Assistant lifecycle smoke including the no-leaked-tasks assertion,
packaging, checksum and package-to-tag verification. The line was exercised
in the field continuously: the outage dampening and the five-minute quiet
window ran on the maintainer's own plant through recurring Modbus proxy
outages (verified clean from b1 on — dampening works, repairs self-clear),
and external reporters validated the bidirectional grid meter (#519,
confirmed on b5 with its rounding follow-up on b6) and drove the #493 and
#504 investigations whose fixes shipped through the absorbed 0.21.3 line and
the 0.22 betas. The unchanged b7 candidate soaked for under a day — short
of the seven-day gate 6, and the line's code changed almost daily; the
maintainer decided to cut anyway because the write-surface changes are
confined to GLT RAM inputs (no EEPROM-sensitive register is touched by any
new path, and the RAM refresh cadence is mandatory on the affected
firmwares) while the register map, the model-detection core and the web
supplement are unchanged from the 0.21.x stable. Issue #493 remains open
for a reporter's firmware-specific battery display flicker: the
integration-side handling (cyclic RAM refresh) is validated on the
reference plant, the residual flicker is controller-internal and under
investigation with IDM support, and it affects neither control nor data
integrity. No configuration migration is needed; rolling back to 0.21.2
keeps working.

## 0.21.2 release decision

This maintenance candidate addresses the newly reported #489: optional external
power selections are suggested instead of enforced as defaults, and fractional
SOC readings are validated and rounded to the integer GLT input. Tests exercise
clearing all six roles, preserving remaining mappings, null/blank handling and
fractional conversion, including a genuine HA selector-validation smoke test.
The full coverage, runtime typing, lint, lifecycle and GitHub gates are required
before publication. Dependency pins and transport remain unchanged. Clearing
stops forwarding and the optional HA battery condition; it does not reset a
controller register or prove that the Navigator has forgotten its last sample.

## 0.21.1 release decision

This maintenance candidate addresses confirmed integration defects in automatic
PV DHW boost pacing and system-mode ownership (#487), and adds the controller-
family-specific Navigator 1.7 technician code (#486). Runtime dependencies,
transport and register maps are unchanged. Publication requires both full-suite
coverage gates, strict runtime typing, lint, the real-HA lifecycle suite and the
GitHub quality/security gates to pass on the candidate.

The tests cover mode-preserving start, enforcement, rollback and recovery,
restart-safe cooldown, invalid readings and family-specific code selection.
No physical controller writes or extended field soak were performed. Automated
validation does not prove the sole cause of the reporter's buffer cycles or
on-device acceptance of the Navigator 1.7 code. Navigator PV buffer control is
independent of the HA DHW cooldown. The optional parameters from #429 remain
unavailable because their register mapping is unverified; no mapping is guessed.

## Current Status

See the [published stable release](https://github.com/Xerolux/idm-heatpump-hass/releases/latest)
for the installed stable channel. Current source-tree versions are documented
below and checked automatically; an older release keeps the pins in its own
tagged manifest. The release decisions below describe their original candidates.

## 0.21.0 release decision

**0.21.0** is the stable cut of the Predictive Advisor line that ran through
four prereleases (b1–b4, 2026-10-07 through 2026-10-11). The advisor is
strictly read-only by construction — its module owns no write path, and the
accepting of a recommendation records only an acknowledgment — and it is fully
local and deterministic. For the cut, the full quality gate passed on the
tagged tree: the two-leg matrix (Python 3.14 × HA 2026.11.0 ×
manifest-pinned/api-main) with coverage 95 % and `config_flow` 100 %, strict
mypy against the real Home Assistant runtime, ruff 0.17, hassfest, HACS, the
real-Home-Assistant lifecycle smoke including the no-leaked-tasks assertion,
packaging, checksum and package-to-tag verification. The line was exercised in
the field by external reporters within days (issues #460 and #471 were filed,
diagnosed and fixed inside the line, and their fixes shipped through b2–b4 and
the parallel 0.20.x cuts). The unchanged b4 candidate soaked from 2026-10-11
to the cut — one day, short of the seven-day gate 6; the maintainer decided to
cut anyway because the advisor carries no write risk and the same tree's
transport and polling core is byte-identical to the 0.20.x line that has been
the stable channel since 2026-10-09. The advisor's learning phases (7-day
baselines before heating-curve recommendations, staged observation) mean its
full behavior unfolds over the first days of operation rather than in a soak.
No configuration migration is needed; rolling back to 0.20.x keeps working.

## 0.20.4 release decision

**0.20.4** is a maintenance cut on top of 0.20.3, branched from the `v0.20.3`
tag: it cherry-picks the issue
[#471](https://github.com/Xerolux/idm-heatpump-hass/issues/471) fix (the
external power forwarding interval becomes a real options field — the guided
advanced page crashed on the missing key — plus quiet write-cooldown skips
and a regression test over every guided feature and level) and raises the
`modbus-connection` floor to `>=4.12.4`, following Home Assistant 2026.10.1's
own core modbus pin; the HA-pin ceiling rule built for 0.20.3 now permits the
rise. The release run validated the tagged tree with the full quality matrix
including the real-Home-Assistant lifecycle suite; packaging, checksum and
package-to-tag verification passed. The dependency moves formally restart the
soak clock (gate 6); the maintainer shipped for the same reasons as 0.20.2
and 0.20.3 — the functional delta is a configuration-flow fix with
regression tests, and the transport bump tracks the exact pair Home Assistant
itself installs at its newest stable release. The 0.21.0 line has carried the
guided fix since 0.21.0-b4.

## 0.20.3 release decision

**0.20.3** is a pin-and-documentation-only maintenance cut on top of 0.20.2,
branched from the `v0.20.2` tag: the device logic moves to
`idm-heatpump-api[web]==2.14.4`, whose only change widens the
`dhw_charge_off_temp` validation range from the documented 46..53 °C to
46..67 °C — the reporter's plant in issue
[#460](https://github.com/Xerolux/idm-heatpump-hass/issues/460) measures
63 °C there and the controller's own web interface offers 50..67 °C. The
tree additionally cherry-picks two maintenance fixes needed to build and
release against that day's tooling: the ruff 0.17 lint findings and the
Home-Assistant-pin ceiling that keeps the `modbus-connection` floor at the
4.12.3 Home Assistant itself pins (upstream 4.12.4 is uninstallable next to
HA; without the ceiling rule every release — including this one — was
blocked). The release run validated the tagged tree with the full quality
matrix; packaging, checksum and package-to-tag verification passed. The
dependency move formally restarts the soak clock (gate 6); the maintainer
decided to ship for the same reasons as 0.20.2 — the delta is a register-
data patch in the library plus tree-identical transport pins — and the
0.21.0 line has carried the same pin since 0.21.0-b3.

## 0.20.2 release decision

**0.20.2** is a pin-and-documentation-only maintenance cut on top of 0.20.1,
branched from the `v0.20.1` tag: the device logic moves to
`idm-heatpump-api[web]==2.14.4`, whose only change calms the per-poll WARNING
for a persistently invalid register value (issue
[#460](https://github.com/Xerolux/idm-heatpump-hass/issues/460)) — one
warning per register and episode instead of one per poll. No integration code
changed against 0.20.1. The release run validated the tagged tree with the
full quality matrix; packaging, checksum and package-to-tag verification
passed. The dependency move formally restarts the soak clock (gate 6); the
maintainer decided to ship anyway because the delta is a logging-only library
patch already exercised by the full gate, and the 0.21.0 beta line has
carried the identical pin since 0.21.0-b2. The 0.21.0 line continues
independently of this cut.

## 0.20.1 release decision

**0.20.1** is the stable cut of the self-healing line that ran through five
prereleases (b1–b5, 2026-09-30 through 2026-10-02); the stable tag changed
no code against b5. For the cut, automated CI — including the
real-Home-Assistant lifecycle suite on both the minimum 2026.11.0 and the
2026.10.0 beta — plus HACS, Hassfest, security checks, release packaging,
published checksum verification and package-to-tag comparison passed. The
line ran on the maintainer's Navigator 10 plant from 2026-09-30; the
unchanged b5 candidate soaked from 2026-10-02 to the cut — four days, short
of the seven-day gate 6, with no confirmed data corruption, reconnect loop,
unsafe write or setup regression reported in the tracker. Issues
[#429](https://github.com/Xerolux/idm-heatpump-hass/issues/429)
(differential-temperature circuits, live-validated on the reporter's
hardware) and
[#319](https://github.com/Xerolux/idm-heatpump-hass/issues/319) (Navigator
1.x priority charge) closed completed inside the line. The transport pins
became Home-Assistant-owned minimum versions — hassfest rejects exact pins
for them — and the device logic is pinned to `idm-heatpump-api[web]==2.14.4`.
The gate-6 shortfall is recorded here so it stays visible.

## Earlier release decisions

**`0.20.0`** was the web-first stable cut: every write slice of the
controllable web-only mode — operating mode, error acknowledgement, the
hot-water setpoint, per-circuit setpoints and modes — was capture-confirmed
(2026-09-28) and live-validated on the maintainer's plant with reversible
round trips, and the Navigator 1.0/1.7 family was completed on the official
coil block (c3000–c3003) with tester-confirmed behaviour
([#319](https://github.com/Xerolux/idm-heatpump-hass/issues/319)). The
automated gates passed. No separate evidence file exists for this cut — its
validation is recorded in the 0.20.1 line evidence — and the release was
superseded by 0.20.1 after six days, when the self-healing line was ready.

**`0.19.0`** is the stable cut of the line that ran through sixteen betas.
It makes the Navigator 1.0/1.7 family a full citizen — the complete official
holding block, a firmware-honest range guard, the capture-verified FW030
float setpoint and a water heater card — and adds PV visibility (issue
#353), the solar thermal opt-out, the per-register diagnostics report, a
more honest AI adviser and the German wiki mirror. Automated CI (including
the real-Home-Assistant smoke leg), HACS, Hassfest, security checks, release
packaging, published checksum verification and package-to-tag comparison
passed; `0.19.0-b15` ran on the maintainer's production plant with a clean
log, and the Navigator 1.0/1.7 register corrections were confirmed by a
tester's post-update diagnostics on the released version (issue #364). The
`0.17.x`/`0.16.x` decisions below remain as published.

**`0.17.2-b6`/`0.18.0`:** automated CI, HACS, Hassfest, security checks,
release packaging, published checksum verification and package-to-tag
comparison passed for the candidate. The read-only running-plant
observation in the
[September 18 audit](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/dev/post-release-audit-2026-09-18.md)
used beta 5; it was not hardware validation or a seven-day soak of beta 6.
The [candidate record](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/release-evidence/0.17.2-b6.md)
captured the pre-publication state.

**`0.17.0`** is the stable cut of the line that opened with `0.17.0-beta.1`
on 2026-09-09. It carries the full code-audit result, the model-reconciliation
corrections of `beta.3` and the Navigator 1.0/1.7 protocol family of
`beta.4`, on `idm-heatpump-api` `2.1.1` and `modbus-connection` `4.11.1`.

**Maintainer decision on `0.17.0`:** the stable tag was cut on 2026-09-13,
the day `0.17.0-beta.4` was published, so gate 6 (seven consecutive 24-hour
periods of soak on an unchanged candidate) was not satisfied for `beta.4` —
although `beta.1` through `beta.3` had been in the field since 2026-09-09 with
no regression report. Gate 3's live hardware follow-up remains open twice
over: no Navigator 1.0/1.7 device is maintainer-owned (the call for testers is
[#319](https://github.com/Xerolux/idm-heatpump-hass/issues/319)), and the KNX
bridge's physical-bus verification is unchanged from `0.16.0`. Automated
preflight, dependency-pin freshness and the full CI matrix did pass, and a
read-only model-detection probe against the maintainer's Navigator 10 on
2026-09-13 confirmed the new detection does not misclassify a shared-family
controller. This is a conscious maintainer call taken at release time, not an
oversight — recorded here and in `docs/release-evidence/0.17.0.md` so it stays
visible.

Source-tree integration `0.48.0-b5` and `idm-heatpump-api` `2.29.1` form the current
exactly pinned integration/API pair. The API version is written in PEP 440 form
because that is what pip resolves; the integration keeps SemVer tags for HACS.
Up to and including `0.14.1` the direct socket was pinned to
`modbus-connection==4.0.0a3` with `tmodbus==0.5.0`.

**`0.16.0`** drops pymodbus entirely — a breaking change, and the reason the
line opened with a beta. `idm-heatpump-api` `2.0.0` owns its own
exception hierarchy (`IdmModbusError` and subclasses) instead of inheriting
from pymodbus, and moves its built-in Modbus TCP transport behind an optional
extra. This integration injects a tmodbus-backed transport, so it now installs
no Modbus stack it does not speak. The transport pins are
`modbus-connection>=4.12.7` and `tmodbus[async-serial]>=1.1.0`.

**`0.17.0-beta.2`** removes one thing `0.17.0-beta.1` introduced: the repair
issue for a register the heat pump does not implement. A controller that answers
`Illegal Data Address` for, say, `firmware_version` is behaving normally — that
model, firmware or hardware option simply lacks the function — but a warning
card in **Settings → Repairs** reads like a defect, and it asked for an action
that does not exist. The explanation stays, as a log line and in the diagnostics
download. Everything else is identical to `0.17.0-beta.1`; the soak clock
restarts because the code changed.

**`0.17.0-beta.1`** is the first candidate of the `0.17.0` line and carries the
result of the code audit in `docs/dev/code-audit-2026-09.md`. Eight bugs are
fixed, among them a poll that outlived its config entry, a failed setup that
left live entities behind, a second heat pump behind one Modbus gateway that
could no longer be added, forwarded temperatures that were not converted to
degrees Celsius, and sentinel readings that reached a temperature state. Six
robustness items and three performance items came with them, plus the
extractions that made the affected code testable: `model_resolution.py` for the
model reconciliation and a public coordinator surface for the seven modules that
used to reach into its private attributes. Both runtime pins moved forward
(`modbus-connection` `4.11.1`, `idm-heatpump-api` `2.0.1`); no register map or
entity identifier changed. It is a beta because the audit touched model
detection, setup and teardown, write-enabled entities and services, and because
the dependency change restarts the soak clock.

**`0.16.2`** is a patch on `0.16.1`: `validate_overrides` accepted a KNX
group-address override that claimed the derived address (`base + object
number`) of another served object, and the bridge then routed that address to
only one of the two registers. Address resolution and the KNX options step now
refuse any address claimed twice. `tmodbus[async-serial]` moved from `0.6.1` to
`0.6.2`; no register or entity changed.

**`0.16.1`** is a patch on `0.16.0`: with the local web supplement pointed
at an IP address, the integration closed a Home Assistant aiohttp session
instead of detaching it, which Home Assistant reports in the log and which
reaches into a connector shared with every other integration. The per-IP
session is now released with `detach()` and created with `auto_cleanup=False`
so a rebuilt web client does not leave the old one pinned until Home Assistant
stops. Nothing else changed — registers, entities, the KNX bridge, the write
guards and the runtime pins are identical to `0.16.0`.

**`0.16.0`** is the stable cut of that line, identical in code to
`0.16.0-rc.6`. Its headline feature is the **experimental KNX bridge**: the
integration serves the 654 IDM KNX communication objects itself, through the
Home Assistant `knx` integration, so the Weinzierl `KNX IP BAOS 774` gateway
module is no longer needed. The bridge is opt-in and off by default, and its
physical-bus behaviour remains unverified — see the open gates below.

**Maintainer decision on `0.16.0`:** the stable tag was cut on 2026-08-28,
one day after `0.16.0-rc.6` was published, so gate 6 (seven consecutive
24-hour periods of soak on an unchanged candidate) was not satisfied — its
earliest eligible completion was 2026-09-03. Gate 3's live KNX follow-up
(physical group-address telegram interoperability and first-export bus load)
and Navigator 2.0/Pro hardware coverage also remain open. Automated preflight,
dependency-pin freshness and the RC5/RC6 live smoke evidence on the maintainer
Navigator 10 did pass. This is a conscious maintainer call taken at release
time, not an oversight — recorded here and in
`docs/release-evidence/0.16.0.md` so it stays visible.

**`0.16.0-rc.6`** retains RC5's latest-value KNX queue and adds startup
recovery for the event filter. Home Assistant can expose the KNX services
before its KNX runtime is ready; the bridge now retries only the missing
group-address batches instead of requiring a manual IDM reload. The write
guards and configurable 60-second EEPROM default are unchanged. Physical
group-address telegram interoperability and bus load remain open.

**`0.15.1`** was the last line with pymodbus: it pinned `idm-heatpump-api`
`1.0.3`, moved the transport pair to `modbus-connection>=4.12.7` /
`tmodbus[async-serial]>=1.1.0`, and carried the write-diagnostics work from
[#237](https://github.com/Xerolux/idm-heatpump-hass/issues/237).

**`0.15.0`** moved that pair to `modbus-connection==4.8.1` and
`tmodbus[async-serial]==0.5.1`, adds room temperature sensors for all heating
circuits (A–G) via `idm-heatpump-api`, connection-pacing options, NC
contact inversion and orphaned sensor cleanup. It closes the `0.15.0-beta.1`
through `0.15.0-beta.3` cycle. Hardware smoke evidence for the cycle is recorded
in `docs/release-evidence/0.15.0-beta.2.md`; the stable cut is recorded in
`docs/release-evidence/0.15.0.md`.

**Maintainer decision on `0.15.0`:** the stable tag was cut on the same day
`0.15.0-beta.3` was published, so gate 6 (seven consecutive 24-hour periods of
soak on an unchanged candidate) was not satisfied, and no signed
clean-Home-Assistant smoke test exists for the stable candidate itself
(gate 2). Automated preflight, dependency-pin freshness and the beta-cycle
hardware verification did pass. This is a conscious maintainer call taken at
release time, not an oversight — recorded here and in
`docs/release-evidence/0.15.0.md` so it stays visible.

`idm-heatpump-api` `1.0.2` expanded the optional local web client to map heating-circuit
room temperatures `B61`–`B67` (`room_temperature_HK_A` through `G`), verified live on a
Navigator 10 ALM 6-15 (`B64 = 21.8 °C`). `1.0.3`, the version `0.15.0` pins, is a
maintenance release of that library: it carries CI and security-toolchain updates only
and its public behavior is identical to `1.0.2`.

**Maintainer decision on the stable-release gates below:** `0.11.0` was
published as stable without waiting out gate 6 (the seven-day soak, reset by
the `0.11.0-beta.7`/`beta.8` candidate changes shipped the same day) and
without closing gate 3's live follow-up,
[#192](https://github.com/Xerolux/idm-heatpump-hass/issues/192) (a
Navigator 2.0/Terra SWM model-detection display mismatch; the original
[#44](https://github.com/Xerolux/idm-heatpump-hass/issues/44) is closed, but
the underlying detection topic has an open recurrence). This is a conscious
maintainer call, not an oversight — recorded here so it stays visible.
Gates 1, 4, 5 and 7 are satisfied; gate 2 (clean-install smoke test) was not
independently re-run as part of this cut.

The previous beta cycle (`0.11.0-beta.1` through `0.11.0-beta.8`,
04.–14.08.2026) is preserved in `docs/CHANGELOG.md`, and the `0.8.5-beta.1`
through `0.8.5-beta.8` cycle before it remains preserved in its historical
evidence files.

The July 2026 stability audit verified:

- full lint, formatting, strict type checking and test suites in both repositories;
- grouped reads only across exactly adjacent, non-overlapping register ranges;
- transport/no-response errors cannot permanently disable otherwise valid registers;
- register-specific unavailable sentinels are treated as unused rather than corrupt;
- zone-room modes are individually checked and moved to the API's safe individual-read path after a mismatch;
- unsupported optional addresses are isolated without losing unrelated values;
- advanced raw writes require explicit risk acknowledgement and retain datatype/numeric validation.
- local web protocol discovery tests both supported Navigator families only
  while detection is needed, then persists and reconnects the successful
  protocol without runtime generation switching;
- diagnostics redact Modbus/web connection settings and the local web PIN, and
  reduce detailed web failures to a safe error category.

## Read-only Hardware Evidence

On the maintainer Navigator 10 system, repeated batch-versus-individual checks
covered 170 register definitions in 45 groups and 309 comparisons without a
raw mismatch. The initially reported values `254`, `255` and `-1.0` were
identical in both read modes and were therefore recorded as register-specific
unavailable sentinels.

The cascade capability probe at address 1147 returned raw `FFFF` (decoded
UCHAR `255`). Treating that as unavailable reduced the detected register map
from 170 to 153 definitions. Three complete read-only polls averaged about
2.38 seconds; 151 values were returned, no register was batch-quarantined and
only the firmware register unsupported by that firmware was isolated. These
numbers describe one system and are not universal performance guarantees.

On 2026-08-26 the maintainer Home Assistant instance ran integration
`0.16.0-beta.1` with API `2.0.0b1` through the production tmodbus adapter. The
redacted diagnostics reported 8,836 successful polls, zero failures, a 12.4 ms
last poll, no consecutive failures or model conflict, and a connected Navigator
10 web supplement. Home Assistant exposed 8 devices and 218 entities, showed no
IDM integration log errors, and the run performed no Modbus writes. The RC only
changes the exact API pin from the validated beta to the stable API artifact and
updates release documentation; the API stable release has no runtime changes
from its beta.

## Stable-release Gates

The following gates were satisfied for the `0.8.5` stable release and remain
the requirements any future stable cut must meet again:

1. Publish the audited API version, pin the integration to that exact version and rerun both complete suites against the published artifact.
2. Run the repository release smoke test on a clean Home Assistant installation, including setup, restart, reconfigure, diagnostics, unload/reload and safe entity writes.
3. Resolve or explicitly classify [the Navigator 2.0/Terra SWM model-detection report](https://github.com/Xerolux/idm-heatpump-hass/issues/44) with an exact read-only probe capture. Address 4108 presence alone must not be changed from assumptions.
4. Obtain community confirmation for [the Navigator 2.0 room-mode batch fix](https://github.com/Xerolux/idm-heatpump-hass/issues/69) and [eight-room zone configuration](https://github.com/Xerolux/idm-heatpump-hass/issues/68).
5. Obtain actionable diagnostics for [the unresolved generic server-error report](https://github.com/Xerolux/idm-heatpump-hass/issues/84) instead of guessing at a code change.
6. Complete a beta soak period without new confirmed data-corruption, reconnect-loop, unsafe-write or setup-regression reports.
7. Verify release notes, README, Wiki, dependency pin, manifest version and generated package contents agree.

## Beta Soak Policy

The soak gate means at least **seven consecutive 24-hour periods** on one
unchanged candidate. For `0.8.1-beta.31`, the clock started at publication on
`2026-07-11T18:59:52Z`; the earliest possible completion is
`2026-07-18T18:59:52Z`.

Record observations at publication, around the midpoint, and after the full
seven days. At each observation, review new and updated issues and hardware
feedback. A confirmed data-corruption problem, reconnect loop, unsafe write,
or setup regression fails the soak.

A change to candidate code, runtime dependencies, packaging, config-flow
behavior, polling, or write behavior starts a new candidate and restarts the
clock at its publication time. Documentation-only or evidence-only corrections
do not restart it. Elapsed time alone is insufficient: the candidate evidence
must also contain a passing clean-HA smoke test and a maintainer sign-off.

## Reporting Evidence

For a value or compatibility problem, include the redacted diagnostics export,
Navigator and heat-pump model, firmware, integration/API versions, active
circuits/zones/features, timestamp, register/entity name and the value shown by
the Navigator at the same time. Never publish private IP addresses, PINs,
serial numbers or customer/installer data.

For protocol investigation, maintainers should capture the exact function
code, start address, count and raw words for both the normal batch and an
individual read. Hardware investigation is read-only unless the owner has
explicitly authorized a specific write.

## Candidate Improvements

- Add an opt-in redacted protocol capture service for selected registers so users can gather batch/individual evidence without custom scripts.
- Persist anonymized compatibility reports by Navigator model and firmware, including capability sentinels.
- Extend existing poll-duration/counter diagnostics with request-level counts if field evidence needs them; those counts are not currently exposed.
- Consider adaptive scan guidance when a configured poll cannot reliably finish within its interval.
- Extend field validation of the existing climate entities across circuit, room and cooling semantics; the platform itself is implemented.
