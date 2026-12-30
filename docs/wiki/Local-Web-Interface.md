# Local Navigator Web Interface

## Additional readings and settings

Where available, Navigator 10 reports DHW start and stop temperatures, circuit C normal and eco targets and its mode code. Active Modbus entities retain priority. Diagnostics show equipment codes and current thermal power minus the meter reading in kW. COP and energy remain unchanged.

The query uses existing permissions. Missing values stay absent. A difference alone does not establish a measurement fault.

## Navigator 2.0 from 0.37.0

Navigator 2.0 exposes up to 17 additional read-only source, pump, solar and hot water values through the local web connection. The integration pins API 2.25.0. Existing Modbus entities take precedence.

The B2 flow meter can be supplied by the Navigator 2.0 Web interface even when the Modbus map has no matching register. In mixed mode the *Flow meter (Web)* sensor remains available in L/min if the controller provides it. A corresponding B2 Modbus entity takes precedence if it exists. This does not substitute a different hydraulic measurement or change energy calculations (#909).

For missing readings, reload the integration with the controller online.

- B43 / B36 show source inlet and outlet. Only labelled inputs are used because srcout and srcin appeared in reverse order on the observed system.
- M15 / M16 show groundwater and source pump digital outputs. They cannot establish physical operation.
- FW027 / FW028 show DHW charging start and stop temperatures independently of the tapping target.
- B73 / B75 / B74 intern show collector, return and solar charging temperatures. B127 / B128 give solar R2 DHW and buffer temperatures.
- SC006 / SC007 show solar DHW and buffer limits. SC002 describes mode (0 automatic, 1 DHW, 2 heating, 3 both), SC020 the collector sensor (0 PT1000, 1 KTY). SC133 / SC134 provide recooling or defrost time in minutes and enable code (0 no, 1 yes).

Replies at 4122 and 4126 alone cannot prove Navigator 10. A connected Navigator 2.0 web client can correct this Modbus detection. Without web access the family may remain ambiguous.

## Purpose and boundaries

The optional local web connection supplies Navigator metadata and diagnostics
without the myIDM cloud. Select `auto`, `modbus_web`, `modbus_only` or `web_only`
in the connection settings; `auto` can fall back to the web connection when
Modbus is unavailable and a working web PIN is configured.

| Operating mode | Modbus | Local web | Available functions |
|----------------|--------|-----------|---------------------|
| Modbus only | yes | no | Full supported Modbus entities, controls and actions |
| Modbus + web supplement | yes | yes | Modbus functions plus additional web data |
| Web only, Navigator 10/Pro | no | yes | Web data, system mode, DHW setpoint, error acknowledgement, circuit mode/setpoint and climate/water-heater cards when exposed by the controller |
| Web only, Navigator 2.0 | no | yes | HTTP readings and separate clock action, no setpoint control |

Navigator 2.0 HTTP can report flow targets, the DHW target and circuit A normal and eco heating targets when the controller supplies them. The integration reads these values without changing them. The separate `set_controller_clock` action can set the clock. Pro zoning can occur with HTTP (`nav20`) or WebSocket (`nav10`). Check the detected protocol in diagnostics.

Navigator 2.0 can report the domestic hot water boost target and heating circuit A
normal/eco cooling setpoints as read-only sensors. They are available when the
controller returns the corresponding values. Existing Modbus cooling controls
take precedence when present.

Navigator 10/Pro web controls validate writes against the controller's declared
ranges. On the heating-circuit cards the edited target follows the circuit
mode ([#890](https://github.com/Xerolux/idm-heatpump-hass/issues/890)): Eco
edits the Eco room target and leaves the normal one, every other heating mode
edits the normal target. The web detail exposes heating parameters only, so a
circuit that cools manually — or whose mode the integration does not know —
has no room target to show: the setpoint card is unavailable then, and the
climate card shares this decision so the two cannot disagree. The circuit
mode dropdown does not offer the controller's *not configured* value.
Differential-temperature circuits omit room controls. Raw Modbus
register writes and the one-shot DHW boost are unavailable in `web_only`.
The web interface exposes boost as a weekly timetable; rewriting that timetable
is outside this integration's supported controls.

The read-only Navigator 10 heating-circuit detail's offered operating-mode list supplies manual cooling availability for the matching thermostat and mode select in mixed Modbus/Web operation. An empty or mismatched list is unknown; no extra Web request or cooling-setpoint inference is introduced. See [Entities](Entities#climate).

### Flow and return on separated hydraulic circuits

In mixed Modbus/web operation, valid native HP flow/return registers take
precedence. Only plain web B33/B34 values may fill a corresponding
not-present Modbus register. The separately exposed B33/B113 and B34/B114
intermediate-circuit web values never replace these registers (#887).
Only the [flow deviation](Entities) can use B33/B113 separately as a labelled proxy. The flow/return difference is unaffected.

In web-only operation there is no native register reading. The explicit
bridge prefers the plain flow/return pair; only when neither plain reading
is usable does it use the dual-label intermediate pair as a proxy (#598).
A partial plain pair is not completed with a value from the other loop.
The source is identified in the [flow diagnostic](Entities).
The fallback does not establish a physical equivalence to register 1050 or
a heat-sink measurement.

## Navigator 10 menu map

This map was observed in the Navigator 10 interface opened through myIDM on
an AERO ALM. The controller exposed the entries below in its Service view.
Menus vary with firmware, access level and installed equipment. Names in
parentheses are the labels shown in the German interface. The map describes
the controller UI. See [Entities](Entities) for the data and controls exposed
by the Home Assistant integration.

```text
Navigator
├── Home
│   ├── Heat quantity (Wärmemenge) and coefficient of performance (Leistungszahl)
│   ├── Demand reason (Anforderungsgrund)
│   └── System mode (Betriebsart System) and current heat pump operation
├── System overview (second sidebar icon)
├── Statistics (chart icon)
├── Settings (gear icon)
│   ├── General settings (Allgemeine Einstellungen)
│   ├── Information (Informationen)
│   ├── Configuration (Konfiguration)
│   ├── Heat pump (Wärmepumpe)
│   ├── Heating circuit (Heizkreis)
│   ├── Storage management (Speichermanagement)
│   ├── Domestic hot water (Trinkwarmwasserbereitung)
│   ├── Photovoltaics (Photovoltaik)
│   ├── Smart Grid
│   ├── Energy monitoring (Energiemonitoring)
│   ├── Building management (Gebäudeleittechnik)
│   ├── Bivalence (Bivalenz)
│   ├── Relay test (Relaistest)
│   ├── Sensor calibration (Fühlerabgleich)
│   ├── Reset data (Resetdaten)
│   └── Technician code entry (Fachmann Codeeingabe)
└── Info system (Infosystem, warning triangle)
    ├── Current messages (Meldungen)
    └── Message history (Meldungsverlauf)
```

### Local technician access and sign-out

On 2026-12-25 one Navigator 10 (AERO ALM 6–15) offered **Settings → Technician code entry** locally. The same installation's myiDM Smart Navigator view omitted that entry. Visibility can vary with firmware and permissions.

1. Authorized technicians enter the current code in the local Navigator. Regular integration access uses only the local network PIN. Keep technician codes out of Home Assistant, automations and support files.
2. Sign-in exposed SERVICE, additional menus and active message **20005**. Heat pump → General settings lists minimum run and standstill times. Modulation lists output limits. Bivalence → Second heat generator has separate timers and a utility lock option.
3. To sign out, open **Info system** (warning triangle). Select the trash icon beside active message **20005** only, check the number in the dialog and confirm **Acknowledge**. Avoid **Acknowledge all**. Verify that SERVICE, the active message and extra menus disappear. History may remain. Reloading alone did not end this session.

**Console test on the same controller.** The network PIN opened level 0 with nine root items. Direct level 4 authentication was rejected. The local menu's technician sign-in also worked over WebSocket and opened level 2 with 16 items. Another connection saw the expanded access too. A single API acknowledgement removed the message but left level 2 active. A fresh connection confirmed level 0 and nine items after renewed code entry and sign-out in the Navigator as described above. Avoid automatic login attempts or bulk acknowledgements. The integration does not elevate access. See the [field results](Findings-and-Documentation).

A separate one-time local API inventory covered 41 pages. Of 238 selected entries, 219 returned numbers or option indices, seven returned switches, six returned schedules and one returned the language. Clock, history, licence and two circuit labels had no exported scalar value. Credentials, identifiers and actions were excluded. Read access does not establish write permission.

The separate [Python API for a one-time inspection](https://github.com/Xerolux/idm-heatpump-api/wiki/API-Contract#one-shot-local-inspection) is outside the HA action set. It prompts privately for the network PIN and current technician code. Other clients can gain access during the session. Supervise the controller, sign out locally even after interruption and verify the original access level. Do not schedule the command.

**[Navigator 10 technician settings](Navigator-Technician-Reference)** explains all 282 fields with their ranges and API keys.

In the API test with `python -m idm_heatpump.inspect_session <IPv4> --technician`, `read_technician_snapshot` returned 233 allowlisted readings in 27 groups. The only save request signs in. It changes no plant settings and acknowledges no messages. Manual sign-out in the local Navigator remains essential.

### Where to find PV, meter and GLT information

| Navigator path | What you can see |
| --- | --- |
| Settings → Photovoltaics → **PV Leistung** | PV surplus, production, house consumption, actual heat pump electrical input, present/projected thermal outputs by mode, battery discharge and state of charge. |
| Settings → Photovoltaics or Configuration → **PV Signal** | Selected PV input source. **Gebäudeleittechnik / Smartfox** identifies the GLT source used by the Home Assistant forwarding setup. |
| Settings → Photovoltaics | PV-assisted DHW and storage options, maximum temperatures, hysteresis, minimum battery state of charge and consumption offset. |
| Settings → Building management → **GLT Monitor** | Register number, access, controller value and received GLT value. Relevant rows include 74 (surplus), 78 (PV production), 82 (house consumption), 84 (battery discharge) and 86 (state of charge). |
| Settings → Building management | Modbus TCP, KNX, BACnet IP, configured GLT sensor inputs and GLT logging. |
| Settings → Energy monitoring → **S0-Zähler** | Configuration of the S0 pulse meter. |
| Home → **Energiefluss** | The live flow widget. Its channels are PV, grid take and feed, battery take, feed and state of charge, house, heat pump and charging point — no heating element. |
| Statistics → **Energiemanagement** | Energy origin (PV, grid, battery discharge) and use (house consumption, heat pump, grid feed-in, battery charging) per period (iDM manual `ba_de_812650`, p. 26). The interface also defines a heating-element series for these charts and the statistic *Elektrische Energie E-Heizstab* (`N2_EMEH`). |
| Settings → Configuration → **Stromzähler** | The help text describes this as the switch for displaying the heat pump's electrical consumption in Statistics. |
| Info system → Messages → expand a message | Timestamp and controller description. **20303** refers to the PV system's Smart Meter. A visible GLT value confirms that the controller received that value. The message does not identify the specific condition that triggered 20303. |

Register 76 (*Leistung E-Heizstab*) belongs to iDM's PV block, but none of
the documented or observed value lists above contains it, and no live page is
known to show it; what is known about the register is in
[Smart Energy & Comfort](Smart-Energy-and-Comfort#electric-heater-power-register-76).

Relay test, calibration and reset are service functions. For connecting
Home Assistant and interpreting GLT readings, see [Installation and Setup](Installation-and-Setup)
and [Troubleshooting](Troubleshooting).

## Supported local login variants

Navigator generations use different local protocols. The internal variant
names describe the protocol client and are not user-selectable settings.

| Navigator family | Internal variant | Local transport | Authentication |
|------------------|------------------|-----------------|----------------|
| Navigator 2.0 | `nav20` | HTTP, normally port 80 | Login form with CSRF token and local network code |
| Navigator 10 | `nav10` | WebSocket, port 61220 | Authorization frame using the local network code as `auth_code` |
| Navigator Pro zoning | `nav20` or `nav10` | Depends on the controller | Use the protocol of the connected interface |

The diagnostic flag `navigator_pro_zones_observed` records structured Pro room entries on the HTTP interface. A false flag means no evidence was seen. Neither the page title nor zoning identifies the controller firmware. When reported, the HTTP flow target is matched by circuit letter, independently of the actual flow temperature. Missing circuits are skipped. The HTTP readback also supplies the DHW target (FW030) and circuit A normal and eco heating targets (HKA04 and HKA05) when present. This adds no write access.

These transports are local controller interfaces. No cloud password, myIDM
account login or two-factor code is accepted.

## Local network code

The value entered in Home Assistant is the Navigator's **local network code**.
On a German Navigator 2.0 display it is normally located under:

**Einstellungen → Allgemeine Einstellungen → Netzwerkeinstellungen → Code
lokales Netzwerk**

Menu names can differ by generation and firmware. Leading and trailing spaces
are removed. An empty value or exactly `0` means that local web access is
disabled, so the integration stays in Modbus-only mode.

The code is entered through a masked Home Assistant password selector. It is
never logged and is redacted from diagnostics together with the Modbus host,
web host, port and slave ID. Web error diagnostics expose only an error
category, not a URL, query string or authorization value.

## Detection and runtime lifecycle

The integration separates initial protocol discovery from normal runtime
recovery:

1. **Setup, reconfiguration or repair:** The Modbus-detected model is used as a
   hint so the most likely web protocol is tried first. If it fails, the other
   supported protocol is also tried before the PIN or connection is rejected.
2. **First successful login:** The actual `nav20` or `nav10` result is stored in
   the config entry. The result comes from the successful client, not merely
   from the model hint.
3. **Normal polling:** The successful client and authenticated session are
   reused across web polling cycles.
4. **Expired session or transport failure:** The failed session is closed and
   the same known protocol is rebuilt immediately. Normal runtime recovery does
   not probe the other Navigator generation.
5. **New discovery:** Reconfiguration or repair validates the connection again
   and can test both protocols. This is appropriate after replacing the
   Navigator, changing the web host or making a controller/firmware change that
   affects the local interface.

This prevents repeated timeouts on the wrong port and avoids a temporary
failure silently changing a previously working Navigator generation.

## Model and value precedence

Modbus remains authoritative for register-backed operating values. Web data is
additive: it supplies metadata and extra diagnostics that have no equivalent
Modbus entity. A duplicate register-backed value is not exposed a second time.

Web model and firmware metadata may complete an unknown Modbus result. If a
web-reported Navigator family conflicts with a definite Modbus detection, the
conflicting web model and firmware are ignored. Optional Navigator 10
infosystem notifications are read separately; failure of that optional read
does not discard the rest of a valid web snapshot.

On a Navigator 10 the web supplement also carries a small set of
hydraulic-visualization values the Modbus map lacks — the differential
temperature control (B84 sensor, reference, pump state and M88 signal), the
HGL mixer control signal (M71) and the heating/cooling valve (M61). They ride
the requests every web poll already makes; see
[Entities](Entities#hydraulic-visualization-values-navigator-10-only).

## Polling and recovery behavior

- Web polling has its own interval, 30 seconds by default.
- It starts slightly after Modbus polling to avoid simultaneous requests.
- A web authentication or connection problem creates a separate Home Assistant
  repair issue and does not stop Modbus updates.
- Missing values from a successful web snapshot remain unavailable; old values
  are not invented.
- Web counters for operating hours, starts and energy require a finite,
  nonnegative reading. A heating runtime of `-1 h` makes that sensor unavailable
  until a valid reading arrives. Zero is valid. Temperatures may be negative.
  The Navigator 10 [heat quantity sensors](Entities) also check the daily
  rollover using the controller clock, or Home Assistant local time if the
  clock is missing.
- The cached client is closed when the config entry unloads or when its session
  must be rebuilt.
- A setting the controller states it does not serve — the hot-water setpoint on
  a plant without it, for example — is asked for once per connection and then
  left out until the client is rebuilt. The log states it once
  ([#804](https://github.com/Xerolux/idm-heatpump-hass/issues/804)).
- The three hot water station entities are created only where the controller's
  settings tree shows a station ([#809](https://github.com/Xerolux/idm-heatpump-hass/issues/809)). The setpoint read settles it on
  plants that serve the setpoint; everywhere else the tree walk that already
  ran answers it, once per connection and without an extra poll.

## Troubleshooting checklist

1. Confirm that the code is the local network code, not cloud credentials.
2. Confirm that the code is neither empty nor `0`.
3. With direct Modbus access, use the Navigator address as the web host. With a
   Modbus proxy, configure the original Navigator address separately.
4. Run **Settings → Devices & Services → IDM Heatpump → Reconfigure → Test
   current connection**.
5. If the Navigator or its local web protocol changed, use **Change connection
   settings** so protocol discovery runs again.
6. Download redacted diagnostics and include the integration,
   `modbus-connection`, `tmodbus` and API versions,
   plus Navigator model and firmware, when reporting a problem.

See [Troubleshooting](Troubleshooting) for categorized errors and
[Configuration](Configuration) for all web options.

## Logged history and statistic history

A Navigator 10 also serves its own logged history and its statistic history
over the same WebSocket — no SD card is needed. Two read-only services
return them as a response on demand; the integration does not poll them and
creates no entity for them, because the controller answers with an excerpt:
a window of at most 1,000,000 seconds (about 11.6 days) decimated to roughly
100–120 points per channel.

- **`get_logged_history`** reads one graph template's channels for a window
  ending at the controller's now: `40 min`, `2 h`, `30 h`, `4 d`, `8 d` or
  `max`.
- **`get_statistic_history`** reads 31 daily rows or the weekly rows back to
  the first recorded week of one statistic block.

Both reuse the session of the last successful web poll, so they need the
web PIN and a running web connection, and they answer only for a Navigator
10. The point times follow the controller clock — plant local time, stamped
with the Home Assistant time zone. Fields, responses and examples are in [Services](Services#get-logged-history); the frames are in
[Navigator Protocol Analysis](Navigator-Protocol-Analysis#logged-history-and-statistics-without-the-sd-card-live-verified-december-2026).
The full 16-second resolution is only on the SD card.

## Version pairing

The sticky protocol selection was introduced in integration version
`0.8.1-beta.29`. The current source tree uses the tested
`idm-heatpump-api[web]==2.29.0` web clients, which additionally expose
Navigator 10 heating-circuit data for circuits B–G.

For the independent Modbus path, the tested manifest order is
`modbus-connection>=4.12.7`, `tmodbus[async-serial]>=1.1.0`,
and `idm-heatpump-api[web]==2.29.0`. The first two own the direct Modbus socket;
since API 2.0.0 pymodbus is no longer installed at all. This does not change
the web protocol or make
version `4.12.7` an IDM integration release.

## Capture-tool updates and failed web login

Use the current [IDM Web Capture package](https://idmtools.xerolux.de/) when collecting evidence. From tool 1.19.4, a newer signed application release installs and restarts automatically before capture or upload on Windows and Linux/source clients. Linux requires the distribution's `openssl` command; its system Python is not replaced. Source clients through 1.19.3 require one manual upgrade. A known update or invalid signature blocks collection; when the update service is unreachable, local collection remains available and `manifest.json` records `update_check`.

Current captures are preferred, but the server accepts older tool versions too; version age alone does not reject a submission. Existing saved ZIPs remain uploadable after an app update, subject to the same format, size, sanitization and checksum checks. The original capture version stays recorded. Existing donations and issued upload tickets remain valid. A confirmed startup retains the active version and one verified fallback without deleting diagnostic ZIPs.

When supplied web credentials produce no usable HTTP or WebSocket data, the tool pauses. Correct the input, explicitly continue without web data, or cancel. Sanitized `web_diagnostics.json` and bounded login-response files record failure categories, known login paths, status codes and timings without PIN/form values. Unknown authorization replies remain unknown rather than proof of a wrong PIN. Continuing without web preserves that evidence and proceeds with the selected Modbus path. New login paths and NAVIGATOR Pro authentication remain open until verified; never post a PIN or raw login response publicly.
