# Configuration

**[Setup video and illustrated guide](Configuration-Walkthrough)** · Watch the 1:48 tour or browse 44 screenshots, including every expandable section.

## Connection Parameters

| Parameter | Description | Default |
|-----------|-------------|---------|
| **Host (IP)** | IP address of the IDM Navigator | - (required) |
| **Port** | Modbus TCP port | 502 |
| **Slave ID** | Modbus slave ID | 1 |
| **Name** | Integration name (to distinguish multiple instances) | IDM Navigator |
| **Local web PIN** | Optional PIN for local Navigator web supplement data | empty |

Leave the web PIN empty if you want Modbus-only operation. Modbus remains the
baseline path and works without a PIN. Providing a PIN also enables the setup
flow to offer a limited web-only fallback when Modbus is unavailable.

The local Modbus transport uses `modbus-connection` with the tmodbus backend.
Entries use Home Assistant's shared connection when its unit API is available;
a failed shared claim falls back to a private socket. See
[connection diagnostics](#integration-and-api-release-pairing).

## Options

Open **Configure** or **Reconfigure → Features**. The menu shows write protection, web access and AI status. Choose one area and save its form. Expand individual sections for details.

- **Plant & safety** controls write protection, heating circuits, polling and web time programs. Keep circuit A selected. The calendar has a separate switch.
- **Energy, PV & tariffs** groups price and forecast sources, season start, reference fuel, price and efficiency. Expand the PV and power sections for automatic hot water and forwarding.
- **Sensors & forwarding** contains room sources, offsets, season dates, humidity, storage sensors and KNX.
- **Advice & AI** groups predictive advice, room sources, AI, health monitoring and Smart Energy Optimizer observation. Expand provider settings for consent and limits. Leave a key blank to retain it or enter `-` to delete it, even with AI disabled.
- **External interfaces** manages EEBUS read and control keys separately. Use **Revoke access** and select the keys to remove.

Use **Reconfigure → Connection** for the endpoint and PIN. Connection diagnostics leave the settings unchanged.
their function was not selected in the wizard.

When newly enabling beta features, an additional acknowledgement page appears
before saving. It is separate from the ownership confirmation required by the
automatic DHW manager and comfort schedule.

### Differential-temperature controlled circuits

Available in the current stable integration; hardware-specific limits below still apply.

For a circuit whose heating system is already set to **Differential temperature
control** in the Navigator, Home Assistant can display storage and reference
temperatures, their signed difference and the circuit status. This is useful
for installations such as a wood-stove circuit connected to a storage tank.

1. Open **Configure → Plant & safety**.
2. Keep the circuit selected under **Heating circuits**, then also select it
   under **Differential-temperature controlled circuits**. The advanced options
   form offers the same selection beside the installed heating circuits.
3. Save and let the integration reload. Check the storage/reference measurements
   against your controller. The difference is **reference minus storage**, in K.

The selection is empty by default and works in both feature profiles. With a
configured web PIN on a Navigator 10, differential circuits are **detected
automatically**: every web poll evaluates the controller's `system/overview`
frame, which lists each heating circuit with its regulation type on the plain
end-user level. The manual selection stays authoritative — it covers
installations without the web supplement and overrides the detection. The
selection changes the Home Assistant representation, not the controller's
heating system, and is separate from the Navigator's internal
differential-control module.

Normal heating controls and climate entities are removed for selected circuits;
review dashboards and automations using those controls before saving. The two
temperature sensors keep their existing entity IDs. Switching back restores
normal controls, but customizations of removed controls are not preserved.
Hysteresis, thresholds and maximum-temperature settings are not exposed because
their registers are unverified. A follow-up review for 0.21.1 found no confirmed
parameter mapping in the API catalog or the available Modbus table. In
particular, `hc_d_setpoint_flow_constant` is documented as the constant-flow
setpoint; an equal observed value does not prove it is the differential threshold. The mapping follows the Navigator 10 report in
issue #429 and still needs confirmation on differential-control hardware.
See [entities, status meanings and migration details](Entities#differential-temperature-controlled-heating-circuits).

iDM's operating manual `ba_de_812650` Rev 0 (a preliminary revision, pp. 41
and 69) names the controller-side settings that a confirmed mapping would have
to reproduce: for a circuit set to *Differenztemperaturgeregelt* a threshold, a
maximum and a hysteresis — *DeltaT Regelung Schwellwert*, *Maximalwert*,
*Hysterese* for the internal regulation that drives the pump through a PWM or
0–10 V signal, and the same three kinds for a circuit whose pump is switched
with 230 V. The manual lists the heating system types as *Ungeregelt*,
*Geregelt*, *Konstant* and *Differenztemperaturgeregelt* — the order the
automatic detection assumes — but no register addresses, so nothing is exposed
yet.

### Feature profile

The **Feature profile** controls optional IDM-specific entities:

| Profile | Enabled functionality |
|---------|-----------------------|
| `iDM Smart Energy & Comfort` | Calculated COP and deviation sensors, compressor cycle analysis, persistent energy/COP/cost statistics, short-cycle detection and DHW boost controls; optional health and comfort features |
| `Vanilla` | Core IDM register entities, climate controls, water heater, diagnostics and configured web data |

New installations default to **Standard** (Vanilla) after detection.
Both profiles support local readings and controls. Enable plant write protection
for read-only access. **Advanced** (Smart) adds the local Predictive Advisor
and analyses after confirmation of the beta notice. AI reports, telemetry
and fleet comparison stay off at installation. Existing installations retain
their profile. Switching profiles reloads the entry and may remove or recreate
optional entities. Core entity IDs remain unchanged.

The profile does not automatically write energy values or modify the heating
curve. External PV, battery, room-temperature, humidity and storage forwarding
remain separate opt-in functions and are documented in their own sections.

Smart also exposes persistent energy, COP, cost, CO₂ and optional PV
self-consumption statistics when the required power registers are available.
The electricity price and CO₂ factor are configured locally in the options;
they are not fetched from an external service. Two further options shape the
period figures: **Season start month** (`season_start_month`, 1–12, default
October) sets the month the twelve-month heating season begins with, and
**Minimum energy per period** (`energy_min_period_kwh`, 0–10 kWh, default
0.5) hides today, month, yesterday and season COPs until the period has
integrated at least that much electricity. See
[Smart Energy & Comfort](Smart-Energy-and-Comfort#period-figures-standby-and-backup-heater)
for what the figures cover.

Three more options configure the **reference heater estimate** — what a gas or
oil heater would have cost over the same season. **Reference heater fuel**
(`reference_heater_fuel`, off / gas / oil; *Off* keeps the comparison off),
**Fuel price** (`reference_heater_price`, 0–5, EUR per kWh for gas or per
litre for oil, default 0) and **Boiler efficiency**
(`reference_heater_efficiency`, 50–110 %, default 90). The result is an
estimate from the season's heat, the price and the efficiency — never a
measurement; see
[Smart Energy & Comfort](Smart-Energy-and-Comfort#reference-heater-estimate).

Two advanced advisor options feed the read-only read-outs of the
[predictive advisor](Predictive-Advisor#heating-limit-design-heat-load-oversize-factor-and-the-cop-curve):
**Design outdoor temperature** (`advisor_design_outdoor_temp`, −30..10 °C,
default −12 °C, the design point of the local heating-load standard) and
**Rated heating capacity** (`advisor_rated_power_kw`, 0–50 kW, default 0 =
the oversize factor stays off).

When **Device hierarchy** is enabled, optional entities are kept in their own
logical groups: **iDM Analytics**, **iDM Health Monitor**, and **iDM Comfort**.
Existing controller, heating-circuit, warm-water and web entities remain in
their existing groups and retain their entity IDs.

### External power source mapping and forwarding

When using ModBridge or another Modbus proxy, the Modbus host/port must name its
listener, while the web host must name the actual Navigator. For example, a
proxy listener on `192.0.2.10:5020` can forward to a Navigator on
`192.0.2.20:502`, with the web supplement using `192.0.2.20`. A port such as
5020 is not inherently incorrect; use the configured proxy route. Connection
failures require checking that route and its availability, not register access
permissions. The write warning clears after a successful write to its own
register. Success on a different register does not dismiss it.

The external-power selectors support clearing an existing source. Remove a
selection and save to stop that register's automatic forwarding; remaining
selected sources stay configured. Removing battery SOC also removes the optional
HA energy-manager SOC condition. No fallback register value is written.
Fractional SOC percentages are accepted and rounded for the integer GLT input.

The other entity pickers in the options now behave the same way
([#489](https://github.com/Xerolux/idm-heatpump-hass/issues/489)): a stored
selection is offered as a suggestion, and clearing the picker and saving
removes the source instead of restoring it. This covers the room temperature
sources per heating circuit, the humidity source, the storage temperature
sources, the advisor room sources, the weather entity, the energy price
sensor, the PV forecast sensor, the AI task entity and the forecast sources
of the bridge and the optimizer. An unset power source offers nothing in its
picker. In 0.44.0 to 0.44.3 it offered an empty suggestion instead, and
saving the energy area then failed with an entity validation error whenever
a power source was left unset.

The **External power forwarding** category maps existing Home Assistant sensors
to PV surplus, PV production, house consumption, battery charge/discharge,
battery SOC and electric-heater power. The forwarding switch is off by default.
When enabled, valid values are written to the corresponding IDM GLT registers
on source changes and with a nominal three-second cyclic refresh, including
unchanged values. This refresh takes precedence over the configurable
30–3600-second interval (default: 60 seconds); actual completion times depend
on connection load and write cooldowns.

Power sensors must report W, kW or MW; forwarding converts to kW. Battery SOC
must be a finite percentage from 0 to 100; fractional values are rounded for GLT. The battery sign can be kept or
inverted to match the source convention. Invalid or out-of-range values are
skipped; an unavailable source does not write a fallback zero. Blank fields
leave their registers untouched. Do not have another energy manager write the
same register at the same time.

When a battery is used, also map battery charge/discharge so register 84 is
written together with battery SoC (register 86). IDM support confirmed this
requirement; writing SoC alone is not sufficient
([#493](https://github.com/Xerolux/idm-heatpump-hass/issues/493)).

The saved mapping also supplies the optional PV estimate and automatic DHW
manager. Both can read the mapping with forwarding off. Edit it under **Energy, PV & tariffs → External power forwarding**.
See [external power setup](Installation-and-Setup#automatic-external-power-forwarding-from-home-assistant)
for controller preparation and field mappings.
For a battery-connected SolarEdge inverter with additional inverters, see the
[GLT recipe and template generator](Smart-Energy-and-Comfort#solaredge-battery-and-multiple-inverters-over-glt).

### Optional workaround for PV message 20300 at zero production

Some Navigator controllers report **20300: PV not connected** at night or in
low light even while valid zero-production values are repeatedly written
successfully over GLT. A controlled series on 2026-11-10 on a Navigator 10
with firmware `T_NAV10_20.24-1580-g02a20b66f` established the mechanism: the
controller flags a **frozen** pv_production value — after roughly ten minutes
without a register *change*, message 20300 latches regardless of the level
(10 W, 20 W and 50 W static all latched), while **any value change — up or
down, 10 W or 50 W — clears it within seconds**. There is no wattage
threshold; a constant substitute of any size therefore cannot keep the
message away.

For an affected plant, enable **PV zero-power workaround** under **Energy, PV & tariffs → External power forwarding**. It is off by default.

With the workaround on, a valid PV-production source that rounds to the
register's 10 W resolution — anything below 5 W, positive like a dusk value
of 3 W or negative like a small inverter standby reading — is transmitted as
an **alternating 10 W / 20 W heartbeat**: the substitute changes every
minute, so the register never freezes long enough to latch the message (the
longest verified frozen stretch without a latch is 127 seconds). As soon as
the source reports 5 W or more, forwarding uses its live value again with the
usual GLT rounding. Unavailable, invalid or unmapped sources are not
replaced. PV surplus, battery values, household balance calculations and the
original HA source sensor are unchanged; the heartbeat does not create a fake
surplus signal. The controller and its PV-derived displays/statistics see an
artificial nightly production averaging 15 W. Do not use this to hide a real
communication failure. Disable the checkbox to restore ordinary zero
forwarding; no controller firmware modification is made.

### Optional PV energy manager

The **automatic PV surplus DHW charging** option is off by default. It only
starts the existing safe DHW boost when the selected PV surplus is available.
It requires the external power source mapping and the explicit confirmation
that Home Assistant is the only DHW controller. This is an ownership
declaration, not automatic detection of Smartfox, openWB or another controller.
Disable competing DHW control before confirming it.

Missing, unavailable or invalid source values fail closed. The manager does not
write GLT energy registers and does not alter normal heating, the heating curve
or the electric heater. Tariff, weather and heating preheat controls are not
enabled by this option. A selected tariff sensor changes cost accounting only;
automatic price-based heating control is not implemented. See
[Smart Energy & Comfort](Smart-Energy-and-Comfort#optional-pv-surplus-dhw-automation)
for source precedence, defaults and the behavior of an already running boost.

### Optional comfort schedule and advisers

The comfort schedule is disabled by default and requires the explicit
single-controller confirmation. It writes only the selected circuit's room
temperature target inside the configured daily window and restores the prior
target afterwards if the current value still matches the scheduled target.
A manual change made while the schedule is active is left untouched. Advanced
mode offers up to 16 daily windows across configured circuits, including
overnight windows, in Home Assistant's configured timezone. See
[schedule examples](Smart-Energy-and-Comfort#comfort-schedule-and-read-only-advisers).

The heating-curve assistant and weather-preheat adviser are read-only. They
publish recommendations without changing any IDM register. The weather adviser
requires a selected Home Assistant `weather` entity. All comfort entities are
shown under **iDM Comfort** when device hierarchy is enabled.

### Optional iDM Health Monitor

The **iDM Health Monitor** is disabled by default and adds read-only diagnostic
entities. It checks communication failures, compressor start frequency, low
current COP, DHW temperature deviation and implausible temperature values. The
`iDM health report` sensor exposes `ok` or `problem` and lists active checks in
its attributes. It does not change any heat-pump setting.

### Cycling figures and conspicuous cycling

As soon as the Smart profile is active, the cycle analysis records completed
compressor runs (35 days, up to 2,000), one start count per local month
(25 months) and the defrost seconds of every local day (35 days). Next to the
known short-cycle threshold (`short_cycle_minutes`, default 15, range 5–60
minutes), three limits decide when the **Conspicuous cycling** problem binary
sensor turns on:

| Option | Description | Default |
|--------|-------------|---------|
| `cycling_starts_per_hour` | More compressor starts within any rolling hour than this mark conspicuous cycling | 3 (1–12) |
| `cycling_critical_run_minutes` | A compressor run shorter than this counts as critical; one critical run in 24 hours marks conspicuous cycling | 6 (1–30) |
| `cycling_starts_per_day` | More compressor starts within 24 hours than this mark conspicuous cycling; 0 switches this limit off | 0 (off; 0–100 in steps of 5) |
| `legionella_temperature` | Tank-top probe threshold for a local observation, not a drinking-water hygiene test (from 0.48.0-b1) | 60 (45–75 °C) |
| `legionella_hold_minutes` | Summed minutes per day at or above the tank-top threshold, not a continuous hold (from 0.48.0-b1) | 10 (1–120) |
| `maintenance_interval_hours` | Operating hours after a confirmed reference; start tracking with `reset_maintenance`; 0 keeps it off (from 0.48.0-b1) | 0 (off; 0–50,000 in steps of 100) |

Set cycling limits under **Advice & AI → Health & cycling**. See
[Smart Energy & Comfort](Smart-Energy-and-Comfort#cycling-figures-and-conspicuous-cycling).

### Predictive Advisor

The **Predictive Advisor** is a strictly read-only analysis and
recommendation layer, on by default with the Smart profile. It explains why
the heat pump is running, detects anomalies against the plant's own
baselines, scores health and efficiency, learns a COP map and building
model, and recommends heating-curve steps, hot-water windows and a 24-hour
plan. Details: [Predictive Advisor](Predictive-Advisor).

| Option | Description | Default |
|--------|-------------|---------|
| Enable predictive advisor | Read-only analysis and recommendations; disabling removes all of its entities | on (with Smart profile) |
| Predictive advisor PV forecast sensor | Optional sensor with an hourly PV forecast (PVForecast or Solcast attributes); basis for PV-based hot-water windows | off |
| Dynamic electricity price sensor | Existing option; also supplies future hourly prices for the heat-cost optimization | off |

The advisor works fully local and deterministic — no AI, cloud or LLM. The
price sensor and the weather entity are additionally used by the energy
statistics and the weather advice.

### Scan Interval

The scan interval determines how often registers are polled.

| Value | Recommendation |
|-------|---------------|
| 10 seconds | For active monitoring (default) |
| 30 seconds | Balanced |
| 60 seconds | For quieter systems |

### Plant write protection

**Plant write protection** (option *Plant write protection*, off by default)
turns this integration into an observer. When it is switched on, the
integration refuses every write to the heat pump:

- Control entities (numbers, selects, switches, climate and water-heater
  targets, action buttons) refuse with the translated error
  *The plant write protection is switched on; this integration does not write
  to the heat pump.*
- The actions `write_register`, `set_system_mode`, `set_external_climate`,
  `set_external_power`, `start_dhw_boost`, `set_controller_clock` and
  `acknowledge_errors` refuse the same way before any transport call.
- The automatic forwarders (room temperature, humidity, storage temperature,
  external power), the comfort schedules, the PV energy manager and the
  KNX receive path are not started. Read-only parts keep working: the KNX
  bridge still serves register values to the bus, and the forwarding runtime
  switches render their restored state.
- Web-only controls (mode select, hot-water setpoint, acknowledge,
  heating-circuit setpoints) refuse like the Modbus paths.
- The experimental bridge control cannot lease a new power limit while the
  protection is on; a limit the integration leased earlier is still released.

Restorations stay allowed: a domestic-hot-water boost that was started before
the option was switched on can still be cancelled and restores its saved
previous state, a leased bridge limit is still released by the recovery, and a
room setpoint that a comfort window raised before the option was switched on is
given back at the next setup (a restoration that fails is retried on the next
reload; a setpoint you changed meanwhile is left alone). No new comfort window
is started under the protection. Readings, calculated sensors, the advisers and
the diagnostics are unaffected.

The forwarding runtime switches behave accordingly: turning one on is refused
with the protection's message and the switch stays off, turning one off still
works.

Select **Configure → Plant & safety → Write protection**. Saving reloads the entry, so the
refusal and the writer shutdown apply at once. The diagnostic binary sensor
[`write_protection_active`](Entities#connection-state) reports the state.
See also [grid-operator control](Grid-Operator-Control#guaranteeing-that-home-assistant-never-writes)
for why this option matters.

### Web Supplement Data

The integration can optionally read additional local Navigator web data through
`idm-heatpump-api`. This is read-only and additive. It is used for values such
as Navigator generation, software version, selected Web UI
diagnostics, and Navigator 10 infosystem notifications. (The heat pump model
is an attribute of the *Navigator version (Web)* sensor where the firmware
reports it — see [Entities](Entities).)

| Option | Description | Default |
|--------|-------------|---------|
| Web supplement data | Enables the optional local web poll; it becomes active only with a valid PIN | on |
| Controller time programs | Reads the controller's weekly time programs (heating circuits, hot water, circulation, utility lock) and shows the current level and the next change as level sensors; Navigator 10 with web access only | off |
| Time-program calendars | Shows the controller's weekly programs additionally as read-only calendars in the Home Assistant calendar panel; needs Controller time programs switched on | off |
| Web supplement interval | Separate polling interval for web data | 30 seconds |
| Web host | Optional separate host for the Navigator web interface, useful when Modbus goes through a proxy | Modbus host |

Important behavior:

- If no PIN is configured, no web client is created and the integration stays in
  Modbus-only mode.
- During setup, reconfiguration and repair, the Modbus model is used only to
  choose which local web protocol to try first. If that attempt fails, the
  other supported protocol is also tested. The protocol that actually succeeds
  is stored with the config entry.
- During normal polling, the successful authenticated client is reused. If its
  session expires or the connection fails, the client is closed and the same
  known protocol is rebuilt immediately. The other Navigator generation is not
  probed during routine runtime recovery.
- After replacing the Navigator, changing the web endpoint or making a firmware
  change that alters the local interface, run **Reconfigure → Change connection
  settings** so protocol detection can run again.
- If the PIN is wrong during setup or reconfiguration, the form shows the PIN
  error immediately. After a Modbus failure, the PIN can be corrected directly
  in the recovery form without restarting setup.
- If the web interface is unreachable later, Modbus polling continues.
- Web polling runs separately and starts slightly after Modbus polling so both
  protocols do not hit the controller at the exact same moment.
- Modbus register values always have priority. Web sensors are only created for
  extra values or values without an existing Modbus entity. Web model/firmware
  metadata may complete an unknown Modbus result, but a definite family
  conflict is ignored.
- If a Modbus proxy is used, enter the proxy IP as **Host** and the original
  heat pump IP as **Web host** so the local Navigator web interface can still
  be reached.

Navigator 2.0 uses HTTP, Navigator 10 uses WebSocket. Pro zoning can occur with either protocol. See [Local Navigator Web
Interface](Local-Web-Interface) for the complete detection and recovery state
machine.

On a Navigator 10 with a valid PIN, **Controller time programs** additionally
reads the controller's weekly programs and shows the current level and the
next change as level sensors; **Time-program calendars** decides whether they
also appear as calendars in the Home Assistant calendar panel — see
[Controller Time Programs](Time-Programs).

### Room Temperature Forwarding

Room temperature forwarding is optional and disabled by default. When enabled,
the integration can forward selected Home Assistant temperature sensors to the
IDM external room temperature registers of the active heating circuits, for
example `hc_a_ext_room_temp`.

| Option | Description | Default |
|--------|-------------|---------|
| Room temperature forwarding | Enables forwarding for selected circuits | off |
| Forwarding interval | Periodic refresh interval for selected room temperatures | 300 seconds |
| Forwarding tolerance | Minimum change before a repeated value is written again | 0.2 °C |
| Sensors per heating circuit | One or more Home Assistant temperature entities; their average is forwarded | empty |
| Offset per heating circuit | Offset in K added to the averaged value before the write | 0 K |
| Season start (month/day) | First day of the forwarding season; leave empty for year-round forwarding | empty |
| Season end (month/day) | Last day of the forwarding season; a window crossing the year end (October to April) is supported | empty |

Important behavior:

- Values are written on sensor state changes and also refreshed periodically.
- Several sensors per circuit are averaged (rounded to 0.1 K); unavailable or
  invalid sensors are skipped, so a single dead sensor never stalls a circuit.
- When every source of a circuit is unavailable or switched off, the register's
  documented "no value" sentinel is written so the controller falls back to its
  own regulation instead of trusting a stale room temperature. That sentinel
  lies outside the register's valid range (a room temperature is valid from
  15 °C, its sentinel is -1), so the write carries the device library's
  explicit opt-in for a declared sentinel. Up to 0.35.0 the range check refused
  the write, the last value stayed and a warning appeared on every interval
  ([#819](https://github.com/Xerolux/idm-heatpump-hass/issues/819)). A sentinel
  that the library or the controller refuses is reported once per circuit and
  asked again only after a source was valid
  ([#804](https://github.com/Xerolux/idm-heatpump-hass/issues/804)).
- The optional per-circuit offset is added after averaging and bounded to
  ±5 K; a result outside the register bounds is never written.
- Invalid, unavailable, non-numeric or out-of-range values are skipped.
- Leaving a circuit without a selected sensor keeps that circuit untouched.
- Leave all four season fields empty for year-round forwarding. One border
  alone is an open-ended season: a start without an end runs to 31 December,
  an end without a start runs from 1 January. Up to 0.28.3 a half-configured
  pair silently dropped the whole window and forwarded all year.
- This feature writes Modbus values. Use sensors that represent the actual room
  temperature you want the heat pump to see.

Controller-side setting (Navigator 10, documented by iDM): the heating
circuit has a room-temperature source that decides where its room temperature
comes from. iDM's operating manual `ba_de_812650` Rev 0 (a preliminary
revision, p. 42) lists *Nein*, *Ja*, *Thermostat*, *GLT Raumsensor*,
*Summensignal Zonenventile* and *Navigator 2.0* as the options of
**Raumtemperaturfassung**; *GLT Raumsensor* stands for a room temperature
supplied over Modbus TCP, BACnet IP or KNX. Whether a room temperature
changes the flow temperature at all depends on the circuit's room influence
factor (*Raumeinflussfaktor*, 0.0–4.0): at 0.0 it causes no correction of the
flow setpoint (p. 40). **Raumtemperaturfassung** is an installer-level setting;
the integration changes neither of them, and there is no field report of
forwarding with another source selected — if a forwarded value is written but
not used, ask your installer to check them.

#### Runtime controls

Two kinds of switch entities exist while forwarding is configured. They act on
the running forwarder directly — no options round trip, no entry reload — and
their state survives Home Assistant restarts through a local storage
collection:

- **Room temperature forwarding** (`switch.<entry>_room_temp_forwarding_active`,
  configuration category): the master switch. Off pauses every room temperature
  write of the entry immediately; on resumes with one immediate pass. The
  attributes show the configured season window (`season_start` / `season_end`
  as MM-DD), whether today lies inside it (`in_season`) and whether forwarding
  is currently effective (`forwarding_active`).
- **Room temperature source** (`switch.<entry>_room_temp_source_<circuit>_<sensor>`,
  one per configured source): include or exclude that sensor from its circuit's
  average. Switching the last source of a circuit off writes the "no value"
  sentinel right away.

While the master switch is off or today lies outside the season window,
nothing is written and no sentinel is sent: paused means hands off, so a
controller-side value or a manually written register survives the pause.

### External Humidity Forwarding

External humidity forwarding is optional and disabled by default. When
enabled, the integration forwards one selected Home Assistant humidity sensor
to the global IDM GLT humidity register (`ext_humidity`). Unlike room
temperature, humidity has no per-heating-circuit register, so only a single
sensor can be selected.

| Option | Description | Default |
|--------|-------------|---------|
| Humidity forwarding | Enables forwarding of the selected sensor | off |
| Forwarding interval | Periodic refresh interval | 300 seconds |
| Forwarding tolerance | Minimum change before a repeated value is written again | 2.0 % |
| Humidity sensor | Home Assistant humidity entity to forward | empty |

The same behavior notes as room temperature forwarding apply: values are
written on state changes and refreshed periodically, invalid or out-of-range
values are skipped, and leaving the sensor field empty disables forwarding.

Controller-side release and use (Navigator 10, documented by iDM): the
controller uses a humidity value from the building management system only
when **GLT Feuchtewert** is set to **Yes** in the **Gebäudeleittechnik** menu
(see [external power setup](Installation-and-Setup#idm-navigator-preparation)).
The same manual describes a dew-point guard that raises the cooling flow
setpoint when the dew point calculated from the room humidity approaches it
(operating manual `ba_de_812650` Rev 0, a preliminary revision, pp. 40, 68).
Whether the GLT humidity value feeds that calculation has not been tested.

### External Storage Temperature Forwarding

External storage temperature forwarding is optional and disabled by default.
When enabled, the integration forwards up to four selected Home Assistant
temperature sensors to the fixed IDM GLT storage registers: heat storage
(`glt_heat_storage_temp`), cold storage (`glt_cold_storage_temp`), and DHW
storage bottom/top (`glt_dhw_temp_bottom` / `glt_dhw_temp_top`).

| Option | Description | Default |
|--------|-------------|---------|
| Storage temperature forwarding | Enables forwarding for selected registers | off |
| Forwarding interval | Periodic refresh interval | 300 seconds |
| Forwarding tolerance | Minimum change before a repeated value is written again | 0.5 °C |
| Sensor per storage register | Home Assistant temperature entity to forward | empty |

The same behavior notes as room temperature forwarding apply: values are
written on state changes and refreshed periodically, invalid or out-of-range
values are skipped, and leaving a register's field empty keeps it untouched.

Controller-side release (Navigator 10, documented by iDM): the controller
uses a heat or cold storage temperature from the building management system
only when **GLT Wärmespeichertemperatur** or **GLT Kältespeichertemperatur**
is set to **Yes** in the **Gebäudeleittechnik** menu (operating manual
`ba_de_812650` Rev 0, a preliminary revision, p. 68; see
[external power setup](Installation-and-Setup#idm-navigator-preparation)).
The manual lists no building-management source for the DHW storage
temperatures.

### External Power Forwarding

External power forwarding is optional and disabled by default. When enabled, the
integration forwards selected Home Assistant power and battery sensors — or a
bidirectional grid meter together with PV production — to the IDM GLT power
registers (`pv_surplus`, `pv_production`, `house_consumption`,
`battery_discharge`, `battery_fill_level`).

| Option | Description | Default |
|--------|-------------|---------|
| External power forwarding | Enables forwarding for selected power/battery sources | off |
| Grid meter sensor | Optional bidirectional grid meter (import/export) used to derive `pv_surplus` and `house_consumption` automatically | empty |
| Grid meter convention | Sign convention of the bidirectional grid meter (`positive_import` or `positive_export`) | `positive_import` |

Important behavior:

- External power forwarding has no interval or tolerance option. Sensor
  updates are forwarded immediately, and a periodic pass refreshes every valid
  mapped input every three seconds, unchanged values included: some Navigator
  firmwares drop GLT RAM inputs about ten seconds after the last write
  ([#493](https://github.com/Xerolux/idm-heatpump-hass/issues/493)). The
  *forwarding interval* offered up to 0.28.3 was stored but never read, so it
  was removed; a stored value is dropped the next time the options are saved.
  See [Smart Energy & Comfort](Smart-Energy-and-Comfort#optional-pv-surplus-dhw-automation).
- When a bidirectional **Grid meter sensor** and **PV production sensor** are
  configured, the integration automatically derives `pv_surplus` and
  `house_consumption` when their direct sensor fields are left empty (#519).
- When a battery is used, map battery charge/discharge as well as battery SoC
  so register 84 is written together with register 86. IDM support requires
  that write; see
  [external power setup](Installation-and-Setup#automatic-external-power-forwarding-from-home-assistant)
  and [#493](https://github.com/Xerolux/idm-heatpump-hass/issues/493).
- iDM documents two controller-side PV settings for the Navigator 10: the
  heat pump uses PV power only above a minimum battery state of charge
  (*Mindest-Batterieladestand*, present only when battery values are
  transmitted), and the controller averages the PV power over an
  installer-level time constant. See
  [external power setup](Installation-and-Setup#idm-navigator-preparation).
- Forwarded values are written to the controller's GLT input registers (for
  example register 74 `pv_surplus` and register 82 `house_consumption`). In Home
  Assistant, the writable GLT input registers appear as `number` entities with
  the *(setpoint)* / *(Vorgabe)* suffix (disabled by default in the entity
  registry), whereas the read-only `sensor` entities without that suffix display
  what the controller reports back. Enable the corresponding `number` entity in
  Home Assistant if you want to inspect the exact GLT value written by
  forwarding. For measurement inputs — PV surplus, house consumption, electric
  heater power — *setpoint* names the value handed to the controller as a
  building-management input. It is not a command the controller passes on to
  another device; see
  [Smart Energy & Comfort](Smart-Energy-and-Comfort#electric-heater-power-register-76).

External-power GLT sensors are created even when their first supported readback
is an unset sentinel. They report unavailable until a valid readback arrives,
then recover without a reload. The writable Number remains available with an
unknown value while unset. With debug logging on, that Number writes one
`unset sentinel` line when it is first seen unset and one more each time a
forwarded value is erased again, not on every update
([#805](https://github.com/Xerolux/idm-heatpump-hass/issues/805)). This does not depend on automatic forwarding being
enabled. Absent or unsupported registers remain filtered. Disabling forwarding
stops writes; it does not reset the controller input or guarantee its retention.

### KNX Bridge

The KNX bridge is optional and disabled by default. When enabled, the
integration publishes the IDM KNX communication objects on a KNX bus and
accepts commands from it — replacing the Weinzierl KNX IP BAOS gateway
module IDM sells for the Navigator. It drives the Home Assistant
[KNX integration](https://www.home-assistant.io/integrations/knx/), which
must be set up: gateway, tunnelling and KNX Secure come from there.

| Option | Description | Default |
|--------|-------------|---------|
| Enable KNX bridge | Turns the bridge on and shows the group address step | off |
| Send values to KNX | Publish a telegram whenever a value changes | on |
| Accept commands from KNX | Write incoming values on writable objects into the heat pump | on |
| Answer read requests | Reply to a KNX read request with the current value | on |
| Full resend interval | Resend every value periodically; 0 sends only on change | 0 seconds |
| Change tolerance | Minimum change before a numeric value is sent again | 0.1 |
| Base group address | Object numbers are added to this address | `8/0/0` |
| Object groups | Which parts of the catalogue take part | all |
| Group address overrides | `register = address` per line for objects addressed differently | empty |

Group addresses are derived as `base address + IDM object number`, so with
the default base object 1 (outdoor temperature) lands on `8/0/1` and object
222 (heating circuit A mode) on `8/0/222`. The whole catalogue fits inside
one main group. Use `idm_heatpump.export_knx_group_addresses` to get the
full table for your controller.

Full details, including the object groups and datapoint types, are in
[KNX Bridge](KNX-Bridge).

### Heating Circuits

Select the active heating circuits (A through G). Only enabled circuits create entities in Home Assistant.

### Zones

Specify the number of zone modules (0–10) and the active rooms per module. The integration supports up to 8 rooms per zone; 6 is the API default for current Navigator 10 hardware. Configure only physically present rooms to avoid unnecessary individual room-mode validation traffic.

### Room Names

For each room in each zone, you can assign a custom name. These names are used as entity names in Home Assistant.

## Reconfiguration

**Where these buttons live:** current Home Assistant versions show no labeled
*Configure* button anymore — the options dialog opens with the **gear icon (⚙)**
at the right end of your entry's row under **Settings → Devices & Services →
IDM Heatpump**. The labeled **Reconfigure** item sits in the three-dot menu (⋮)
of that row and opens the connection wizard, whose **Configure features**
action leads to the same options. While the entry shows an error state the gear
icon is hidden — use the Reconfigure menu in that case.

1. Go to **Settings → Devices & Services**
2. Click **IDM Heatpump**
3. Open the three-dot menu (⋮) of your entry's row and click **Reconfigure**
4. Choose the action you need:
   - **Features** opens the same five configuration areas.
   - **Change connection settings** updates host, port, slave ID, local web PIN,
     and proxy settings after validating them.
   - **Heat pump model** picks the series and then the model from the IDM
     catalogue (168 models, 14 series), or takes a typed model for plants that
     are not listed. The choice feeds the optional firmware comparison and the
     plant telemetry; it never reaches the heat pump. A connection form that
     does not include the model field keeps the stored override instead of
     resetting the entry to automatic detection.
   - **Test current connection** runs a read-only check against the saved
     settings. It does not save anything and never writes Modbus registers.

```mermaid
flowchart TD
    reconf["IDM Heatpump → Reconfigure<br/>(Connection and diagnostics)"] --> choice{"Choose an action"}
    choice -- "Change connection settings" --> conn["Host, port, slave ID, web PIN,<br/>proxy — validated on submit"]
    conn --> ctest{"Validation"}
    ctest -- "Modbus fails,<br/>web PIN valid" --> wofallback{"Web-only fallback offered"}
    wofallback -- "accept" --> webonly["Web-only mode; existing circuits, zones<br/>and advanced options stay preserved"]
    wofallback -- "retry Modbus" --> conn
    ctest -- "ok" --> applied["Entry reloaded with the new settings"]
    webonly --> applied
    choice -- "Features" --> areas["Choose an area and save"] --> applied
    choice -- "Test current connection" --> diag["Read-only diagnostics: DNS/TCP,<br/>a known IDM register, optional web endpoint.<br/>Nothing is saved or written"]
    diag --> result{"Result"}
    result -- "ok" --> okmsg["Success confirmed"]
    result -- "error" --> errmsg["Named cause + recommended checks;<br/>resubmit the form to repeat the test"]
    result -.-> diag
```

The test reads a known IDM Modbus register. If that fails, a short DNS/TCP
check identifies the network failure more precisely. If a local web PIN is
configured, it also verifies the Navigator web endpoint and authentication.
The result distinguishes hostname, refused connection,
timeout, unreachable endpoint, missing Modbus response, invalid PIN, and web
interface errors. Submit the result form again to repeat the test.

A wrong web PIN is rejected directly when changing the connection. Leaving it
empty keeps the entry in Modbus-only mode.

A form shown again after an error keeps what you submitted. This covers the
recovery form after a failed Modbus check (the chosen action and the web PIN
stay filled), the manual form on a retry (the web-access switch stays on
while a PIN is entered and turns off when the PIN was cleared), the subnet
scan (the typed subnet), the telemetry consent (the toggle and the myIDM ID),
the bridge control form (the client IP address) and the free-text plant
model.

If Modbus fails while a valid web PIN is present, the flow offers web-only mode
and clearly lists its limitations. Choosing **Retry Modbus connection** returns
to the correct reconfiguration form; switching back from web-only mode clears
the fallback flag after a successful Modbus check. Existing heating-circuit,
zone and advanced Modbus options are preserved while web-only mode is active,
so they are available again after Modbus is restored — including the sources
of currently paused forwardings. A typed model override is stored on this
path too, where it used to be discarded silently. Because the chosen
web-only operation has to take effect, an explicit connection mode
**Modbus + web supplement** or **Modbus only** returns to **Automatic** here.
A later successful connection test ends web-only operation as before. After
any reconfiguration the confirmation reads *Settings updated. The
integration will restart.*; the AI report-type dropdown and the
comfort-circuit dropdown show translated labels.

Use **Configure** (the gear icon on the entry row) or **Reconfigure →
Configure features** to edit the complete options form, including scan
interval, circuits, zones, Smart Energy & Comfort, health monitoring,
forwarding, and automatic controls. Saving reloads the integration so optional
entities follow the selected settings. Newly enabled beta features require an
explicit acknowledgement before saving.

### Advanced Modbus options

The collapsed **Advanced Modbus settings** section also provides power-user
controls in addition to timeout and retry settings:

- **Pause between requests (0–0.5 seconds)** is the minimum gap the connection
  keeps between two Modbus requests, measured from the end of one request to
  the start of the next. `0 s` (the default) sends requests back-to-back, as
  every release before this option did. Raise it when the controller or a
  Modbus gateway answers "device busy", drops requests, or times out under a
  dense request stream. The pause applies to every request, so a full polling
  cycle takes correspondingly longer: with roughly 40 batches, `0.1 s` adds
  about 4 seconds per cycle. Start at `0.05 s`.
- **Pause after connect (0–5 seconds)** is awaited once after the link is
  established, before the first request is sent — on the first connect and on
  every reconnect, not per request. `0 s` (the default) sends immediately.
  Raise it for gateways that accept a connection before they are ready to
  answer.
- **Polling jitter (0–20%)** adds a random delay of up to the selected
  percentage of the scan interval to every poll. This spreads network and
  controller load when several heat pumps start polling at the same time.
  `0%` disables jitter.
- **Extended communication diagnostics** creates diagnostic entities for the
  last successful poll, poll duration, consecutive failures, and the active
  register count. Total polls and failures are included as attributes and in
  downloaded diagnostics. The existing **Modbus request duration (window)** sensor
  also exposes safe network reason counts in `network_error_reasons` from 0.27.1.
  See [per-request troubleshooting](Troubleshooting#per-request-metrics).
- **Write cooldown (0–600 seconds)** applies per register address and defaults
  to 5 seconds. At 0 the separate EEPROM guard remains active (default 60 seconds).

For readable Modbus EEPROM settings and zone room targets and modes, controls
display the latest selection provisionally during the wait. This also applies
to `set_system_mode` with a known EEPROM register. Only the last selection per
address is kept. The plant write protection diagnostic sensor shows the count
in `pending_write_count` and the register, value and next attempt time
(`retry_at`, UTC) in `pending_writes`.

Before retrying, the integration reads the register directly. A changed value,
loss of connectivity, plant write protection or unloading cancels the request.
An echo of the integration's own write does not: after a write the controller
may answer with the previous value for one or two polls, and while a selection
waits both the value the integration wrote and the value before it count as
unchanged. Any other reading still counts as a change made elsewhere and
cancels the selection. Consecutive guards allow at most two further attempts.
A device failure triggers a refresh. Raw writes, push buttons and external
measurements are never queued.

Before the delayed selection is finally written, the register is read back. If
the controller still reports the value from before the last write, the
selection is cancelled with a warning in the log instead of being written; any
value other than the expected one cancels it too.

Preset choices in a heating-circuit thermostat are available only in heating
modes. No per-circuit cooling capability is inferred from a stored setpoint.

For a heating-circuit thermostat, the selected and delivered temperature
profiles must agree before the target can be written. A deferred target is
cancelled if its profile no longer matches. The existing per-register
intervals, explicit number controls and plant write protection are unchanged.

### Connection mode

The first field of the advanced section selects which data paths the entry may
use:

- **Automatic (recommended)** keeps the historical behaviour: Modbus for
  registers and all writes, the local web supplement for additional values when
  a web PIN is configured, and the web-only setup fallback when Modbus is
  unreachable while a valid PIN exists.
- **Modbus + web supplement** pins both paths on and disables the web-only
  setup fallback: a failing Modbus connection retries instead of degrading to
  web-only.
- **Web only** uses a local PIN and skips the Modbus connection. With Navigator 10 WebSocket, available controls can include system mode, error acknowledgement, DHW temperature and heating circuit mode and setpoint. Navigator 2.0 HTTP can report targets but cannot change them. Both clients support a separate clock action. GLT forwarding and one-shot DHW boost require Modbus.
- **Modbus only** never contacts the web interface, even with a PIN configured;
  the web entities are not created for this entry.

The selection survives reload. An explicit mode overrides the legacy web-only
flag that the setup fallback once wrote, so choosing **Modbus + web
supplement** restores full Modbus operation on such an entry. The diagnostics
export reports the active mode in its `connection` block together with the
detected controller family, the firmware version and whether a web PIN is
configured (presence only).

## Runtime and API versions

IDM Heatpump is a Home Assistant custom integration rather than an add-on.
The integration creates a diagnostic sensor named **IDM Heatpump API version**
(German: **IDM-Heatpump-API-Version**). Its state is the actually installed
`idm-heatpump-api` distribution version. The sensor attributes also show:

- `integration_version`: installed custom integration version
- `modbus_connection_version`: installed connection-library version
- `tmodbus_version`: installed direct socket-backend version
- `home_assistant_version`: installed Home Assistant Core version
- `python_version`: Python runtime version

The same version set is included in downloaded diagnostics. The integration and
its direct dependency versions are also logged when the entry starts. This is the authoritative way
to check the runtime; the version pinned in
`custom_components/idm_heatpump/manifest.json` describes what
should be installed, while the sensor shows what is actually loaded.

### Integration and API release pairing

This project has two independently versioned packages:

| Package | Current tested version | When it needs a new version |
|---------|------------------------|-----------------------------|
| Home Assistant custom integration | See the current source-tree version on [Home](Home) | Integration code, config flow, diagnostics, entities or bundled user documentation changes |
| Connection library | `modbus-connection>=4.12.7` | Transport contract, connection lifecycle or error semantics change |
| Direct socket backend | `tmodbus[async-serial]>=1.1.0` | Wire/backend implementation changes |
| Python register/web library | `idm-heatpump-api[web]==2.29.1` | Register schema, encoding/decoding, batching, model detection, write safety or reusable web-client implementation changes |

The manifest lists the tested runtime in this order:
`modbus-connection>=4.12.7`, `tmodbus[async-serial]>=1.1.0`,
and `idm-heatpump-api[web]==2.29.1`. The first two packages own the direct
socket. `idm-heatpump-api` remains responsible for IDM-specific device logic
and owns its exception hierarchy; the integration no longer installs
pymodbus. `4.12.7` is the version of `modbus-connection`, not an IDM integration
version. The transport was first shipped by IDM integration beta
`0.11.0-beta.1`.

The adapter is implemented, covered by automated tests and live-verified on a
Navigator 10. Its redacted diagnostics report the active transport source. On
Home Assistant 2026.10 and newer every config entry claims Home Assistant's
central shared Modbus connection: diagnostics then report
`source: homeassistant.modbus`, `owns_socket: false` and
`supports_shared_connection: true`, several entries on one controller share a
single socket, and the configured Modbus timeout is negotiated onto the shared
link. On older releases — and whenever the shared claim cannot be established —
diagnostics report `source: modbus_connection.tmodbus`, `owns_socket: true` and
`supports_shared_connection: false`, meaning one private socket per config
entry. Navigator 2.0/Pro coverage and an
intentional connection-loss/reconnect test remain open; real-hardware writes
stay out of scope unless explicitly authorized. IDM Heatpump is a custom
integration, not a Home Assistant add-on.

## Assist (text and voice)

For “Any hot water faults?” Assist checks fault indications first. The answer covers the whole plant. A fault code alone does not establish the cause. Assist skips uninitialized outdoor values such as −327 °C and still reports actual frost.

The integration ships a local Assist agent (entity *Assistant* under the heat
pump device). Select it under **Settings → Devices & Services → Assist** as
the preferred agent — or address it explicitly — and ask in one of these languages on main: English, German, French, Spanish, Italian, Dutch, Polish, Czech and Romanian.

- "Why is the heat pump running?" — answered by the operation-reason
  composer: operating mode, power draw, temperatures and the controller's own
  demand reason when the web supplement supplies it.
- "Any recommendation?" — the top read-only predictive-advisor
  recommendations.
- "What is the most important recommendation?" (v0.46.0) — one short answer
  with the most severe active recommendation, its confidence and first check.
- "How is the hot water?", "What are the temperatures?", "What is the
  consumption?", "What is the status?".

Every answer is composed locally from the current coordinator snapshot by
deterministic keyword routing. No utterance leaves the instance and no
language model is involved.

### Shared evidence in Assist

The local agent also answers questions such as "What changed?", "Did consumption
increase?", "How did cycling develop?", "Which evidence is missing?" and "Did the
change help?" using the bounded history shared by reports and Predictive Advisor.
It identifies missing or incomparable data. Observed associations do not prove
causality or savings. See [shared evidence and optimization review](Predictive-Advisor#shared-evidence-and-optimization-review).

## Debug Logging

Enable extended logging for troubleshooting:

```yaml
logger:
  default: info
  logs:
    custom_components.idm_heatpump: debug
```

## EEPROM Notice

Certain registers are **EEPROM-sensitive** (88 total). These registers are stored in EEPROM when written and have a limited number of write cycles. The integration warns about excessive writing of these registers.

## BMS Cyclic Writing

Registers 1696 and 1698 (BMS temperature requests) must be written cyclically every 10 minutes to remain active. The switch entities for BMS requests handle this automatically.

## Experimental AI adviser

The optional, read-only adviser creates daily and weekly reports, plant checks
and efficiency reviews. Local measured-data reports without model calls are the
default. AI-selected highlights through Ollama, an HA AI Task entity or a
separately consented cloud provider can be enabled additionally. Reports never
control the plant. See [setup, actions, data coverage and limits](Experimental-AI-Adviser).

## Experimental local bridge API

Both permissions are **off by default** and independent. Available from 0.39.0. The EEBUS simulator and shadow observer do not send control requests.

### Read power and prices

Under **External interfaces** select **Experimental · EEBUS read access**. Use HTTPS even for setup. Copy the entry ID and new read key into the trusted client's private configuration. Saving keeps the current key unless you explicitly select replacement. Use **Revoke access** to remove the read key. Home Assistant stores only the key hash.

Send the read key in `X-IDM-Bridge-Key` over verified HTTPS. Plain HTTP is allowed only on loopback. Paths start with `/api/idm_heatpump/bridge/v1/{entry_id}`.

- `GET /power` returns `electrical_power_w` and `observed_at`. Missing power or a failed poll or one older than 60 seconds returns 503.
- `GET /prices` returns the configured dynamic tariff and available hourly forecasts in EUR/kWh, including negative prices. Check the sensor timestamp for freshness. Missing or unsupported tariffs return 503.

### Control one power limit

**Anyone with the control key on the permitted host can stop the compressor by limiting power.** The [field observation](Findings-and-Documentation) shows why restart can be delayed. Verify independent metering and manual recovery before a supervised trial. Coverage of auxiliary heating remains unverified. This experimental interface offers no guarantee of grid compliance or physical enforcement.

1. Use a trusted private network, a dedicated bridge host with a fixed address and direct Home Assistant HTTPS with a trusted certificate. Keep the port private. Restrict it by firewall. Do not configure access over plain HTTP, through a reverse proxy or from an untrusted browser. Protect the separate Modbus network too. TLS ends at Home Assistant.
2. Select **Experimental · EEBUS power limit (4108)** under **External interfaces**. Enter the private client IP and the default permitted ceiling in whole watts (1000–20000, input bounds only). Record the new control key privately. Enable explicitly and save. Select replacement explicitly to rotate this key. Use **Revoke access** to remove the control key. An automatic lease keeps its remaining term. The read key is independent.
3. Use a separate key file with owner-only permissions or the [interactive client](https://github.com/Xerolux/idm-heatpump-hass/blob/main/scripts/idm_bridge_limit.py). Never put keys in URLs, shell arguments, logs, screenshots or support files. Never substitute a network PIN, service code or HA token. Disable header logging. A compromised client can renew indefinitely. Revoke its key and verify the actual register locally.
4. To check the connection without a write, run `python scripts/idm_bridge_limit.py https://ha.example.org:8123 ENTRY_ID status` with your own origin and entry ID. Enter the control key at the hidden prompt. Status shows the allowed ceiling, not the current meter reading. Replace `status` with the exact watt value to request it or `release` to relinquish it.

### Control protocol and recovery

- Send `X-IDM-Control-Key` on both requests. `GET /limit` issues a single-use `nonce` valid for 15 seconds, `limit_w` and `lease_seconds`. Each new challenge replaces the previous one.
- Send an empty `POST /limit` with `X-IDM-Nonce` and `X-IDM-Limit-W` containing the configured integer or `release`. No cookies, browser origins, forwarding headers, query parameters or request body are needed. Never retry a write automatically after an uncertain result.
- Only a supported writable Modbus register 4108 in kW is used. The initial value must be −1 kW. The integration checks the controller after writing. A repeat renews the five-minute timer without rewriting. Release restores −1 kW only for a matching bridge-owned limit. An external change cancels ownership. Ordinary HA writes to either word of 4108 are blocked, including raw writes. Only the original automatic lease can release early. Identical writes outside the integration cannot be distinguished. Avoid concurrent controllers.
- Missing or invalid keys, wrong peers, expired challenges and conflicting limits are rejected. A 503 or lost response leaves the hardware state uncertain. Check 4108 locally. A successful readback confirms the register value only.
- Home Assistant attempts release after five minutes without renewal. Automatic leases created since 0.41.1 retain the remaining timeout across reloads and restarts. An outage, write cooldown, entry removal or loss of storage can delay or prevent release. **The device has no guaranteed timeout through this API.** Check the controller manually if Home Assistant or Modbus fails. Keep the integration installed until recovery is verified.
- Status includes the bridge-owned limit (`owned_limit_w`) and whether release is pending (`release_pending`). Pending release blocks renewal. Repeated requests cannot postpone the next recovery attempt.

### Automatic LPC in the lab

Use [Bridge 0.0.2](https://github.com/Xerolux/eebus-heatpump-bridge/blob/v0.0.2/docs/lpc.md) in `lpc_control` mode with explicit additional consent. Keep both keys separate. The HA ceiling must match `failsafe_w` and the requested watts. Other active commands are rejected. Startup and pairing alone never write. On heartbeat loss an existing limit may remain in place through the failsafe period.

The challenge advertises `lease_protocol: 1`. Automatic POST requests include both `X-IDM-Lease` (32 random lowercase hexadecimal characters) and `X-IDM-Operation` (`acquire`, `renew`, `release`). Only the originating lease can renew or release. To intervene, stop the bridge, revoke its control key and verify release on the controller.

### Extensions in 0.40.0

Enable diagnostics in the read menu. Saving replaces or revokes the read key. **EEBUS & Netzsteuerung** shows bridge reports, LPC heartbeat age, watts and remaining HA lease time. X-IDM-Status is an advisory report from the read client, stale after 35 seconds. Enter the verified minimum off time in minutes to estimate the remaining interval after a recorded cycle ends. Zero disables the estimate. Unknown or elapsed time does not establish restart permission. The button revokes access. It cannot cancel an automatic lease early. Verify the register locally after any failure.

With Bridge 0.0.3 a minimum also allows smaller values up to the maximum. Zero retains fixed mode. Release before changing values. Five incorrect keys in one minute pause that permission for a minute.

For mutual TLS select a unique port above 1023 per entry. First place the server chain `server.pem`, private key `server.key` and only this bridge's dedicated client CA `client-ca.pem` under `/config/bridge_tls/ENTRY_ID/`. The listener binds all IPv4 interfaces. Restrict the firewall to the bridge. Only that port serves both keys, with no fallback on failure. Reload after certificate changes.

With the API installed, run `python scripts/idm_technician_report.py --host LAN_IP new` once from source. Enter codes only at local prompts. Even after failure delete 20005 in Infosystem immediately and verify SERVICE is off. Compare offline with `python scripts/idm_technician_report.py --snapshot new/snapshot.json --compare old/snapshot.json comparison`. Open report.html locally and print to PDF. Δ marks changes and a dash represents missing data. Check warnings on the controller. Keep reports private.

### Automatic key rotation from 0.40.1

Enable explicitly in the read menu. App 0.0.4 rotates keys after 30 days. Only the read key may rotate over direct 127.0.0.1 on the same host. Other connections and all control keys require the dedicated mutual TLS port. Rotation pauses during an active lease. POST /rotate takes the existing scoped credential and X-IDM-Next-Digest containing the new SHA-256 hex digest. Replacement immediately invalidates the old key. Use one client per grant. Revoke and reconfigure if recovery fails. This does not rotate personal Home Assistant tokens.

### Early experimental live forecast

For older bridge versions through 0.0.5. Since 0.0.6 observation runs in the integration without sharing weather data with the bridge.

<a id="idm-smart-energy-optimizer"></a>

## iDM Predictive Advisor

[View eight dashboard screenshots with example readings](Predictive-Advisor#screenshots)

An **early, read-only experiment** since 0.41.0. Off by default. Upgrades keep your previous choice. Predictions can be wrong. No automatic transition to control, setpoint changes, writes to 4108 or overrides of existing schedules. Independent automations continue to run.

In **Settings → Devices & services → IDM Heatpump → Configure → Advice & AI → Smart Energy Optimizer**, choose Observe or Simulate and type `PROGNOSE`. Enter entity IDs. Hourly weather in °C with cloud coverage is required. Optional inputs are grid export, PV generation, battery discharge, AC THOR and the separate bivalent heater (positive W or kW), battery charge (%), compressor runtime (min), a fault binary sensor and a water heater with current and target temperatures in °C. Power readings older than 15 minutes count as missing. Select the integration's dynamic tariff in EUR/kWh or ct/kWh. A PV forecast sensor can supply a `watts` mapping from ISO timestamps with offsets to watts.

When the Predictive Advisor is active, the panel uses its existing 24-hour plan, hot water window and recommendations. After a heating curve change the plan shows [observation progress](Predictive-Advisor) and the earliest review time per circuit. It checks live readings every 15 minutes. Consent to observation is independent and never toggles the advisor. Only when the advisor is off, the fallback ranking combines temperature, sunshine or predicted PV, and price when all hours have comparable data. It learns average export less battery discharge for each local hour after eight observations. The best hour is a candidate for heating, never a command. Missing inputs, an unknown or active power limit, utility lock, faults, heater use, short runtime or battery discharge can prevent a recommendation. By default, a warm water opportunity needs at least 1 kW of current PV and export, 30% charge and a 2 °C gap. No savings are inferred.

Administrators can open **iDM Predictive Advisor** in the sidebar to inspect 14 days of local history and reasons. Disabling observation stops collection and hides the panel for that system. Stored data stays on disk while disabled. Older rows expire on the next active save.

The first card explains the latest recommendation. Below it are heat pump power, PV output, grid export and battery charge at the observation time. Without an active advisor the weather window identifies the best ranked hour without scheduling a start. The chart shows electrical input in watts. Open a day to review earlier reasons. Older readings remain visible. Only new observations with export and discharge contribute to the hourly profile.

Normal operation needs no import. No EEBUS app or API key is required. For migration, export the legacy journal first. Select the option to revoke old forecast sharing. An authenticated administrator can POST JSON with `entry_id` and `records` (up to 2,000 legacy journal triples) to `/api/idm_heatpump/optimizer`. Only recent forecast and unavailable samples are eligible. Imported data is labeled and excluded from learning. GET returns active histories. Existing bridge keys remain separate.

### Modes and reports from 0.42.0

**Off** is the default. **Observe** preserves existing consent. **Simulate** adds a hypothetical decision every 15 minutes. **Automatic** is reserved with no selector or command. Only the two read-only modes can be enabled with `PROGNOSE`. The advisor never issues device commands. Independent automations continue.

Select house load including EV charging and other loads but excluding the heat pump and battery. Separate loads explain consumption and are already reflected in measured exports. After eight overnight samples the median from midnight to 06:00 estimates six hours of demand. Known usable capacity can increase the minimum reserve. The 24-hour surplus outlook requires four samples per local hour and complete hourly PV forecasts. It deducts the house profile and battery shortfall.

During heating, scenarios check grid clearance, faults, heaters, runtime, battery, tariff, comfort and surplus. Unknown grid status or a limit prevents a virtual load window. With additional load set to 0 W, the estimate uses the higher of current heat pump power and minimum surplus. At most one virtual 15-minute load window per hour is counted. For example, 1,200 W at 30 cents import and confirmed 10 cents export gives 0.3 kWh and a theoretical six cents assuming displaced future imports. The next sample after 13 to 20 minutes checks surplus again. Intermediate power and real savings remain unknown.

Reports cover rolling 24-hour and seven-day periods. Runtime, comfort and heaters are sampled. Gaps over 20 minutes are excluded. Forecast checks require 90% coverage of local calendar days. Three eligible days enable separate corrections of at most 20% for heating demand and electricity. COP follows their ratio. The building model compares the first available circuit room reading with the normal heating target. Eight intervals per group enable cooling, residual heat and weather comparisons. The comfort estimate is capped at twelve hours and carries no guarantee.

Optional local HA notices default to off. Each topic appears at most once per 24 hours, for example four starts per hour, colder weather, high consumption or grid limits. No external delivery.

### Grid signals and outlook

The open panel checks cached readings every minute and records a snapshot every 15 minutes. SG Red pauses advice. Unknown SG status suppresses a positive hot water suggestion. The 24-hour plan has no control permission.

Live observation retains up to 4,096 events for up to 14 days. SG Ready tracks controller colour transitions after the first valid reading. Baselines, gaps and repeats do not count. Short signals between polls can be missed. Status alone cannot prove an external command or its effect. The bridge API records confirmed register 4108 changes in watts. Renewals do not count again. Release and externally observed changes are separate events. The API cannot prove the identity of the upstream sender. See the app journal for simulations and rejected requests.

With the advisor active, select 1, 3 or 7 calendar days starting tomorrow. Estimates use hourly outdoor temperatures or the average of daily highs and lows. Heat demand combines positive temperature differences relative to indoor temperature (21 °C fallback), learned heat loss and day length. Heating electricity divides demand by the observed heating COP and excludes hot water and auxiliary heaters. PV requires complete daily coverage. Missing data is never extrapolated. The view is experimental and read-only.

## Configuration guard (from 0.48.0-b1)

Call the service `idm_heatpump.save_setpoint_snapshot` once, when the plant is
set up the way you want it. From then on the enum sensor *Setpoint deviation
from snapshot* (`config_drift`) reads `ok` while every guarded setpoint still
matches that snapshot, and `drift` as soon as one differs — an installer, the
controller menu, a firmware update or another integration changed it. A
repair issue names the changed registers; its fix flow accepts the current
confirmed values as the new reference. Missing still-guarded values are
unknown, not a match; the existing repair is kept, and a partial or stale
snapshot cannot replace the reference. No extra registers are polled for this
feature; previously saved but no longer observed values remain unknown.
Restoring a value is your decision.

Guarded are the writable settings the plant exposes: heating curves, room and
flow setpoints, modes, limits, switches. Not guarded are the registers the
integration fills from Home Assistant sensors (room temperature, humidity,
storage temperature, power), active DHW-boost targets (also used by the
energy manager) and the configured exclusive comfort-schedule circuits.
When a new snapshot is saved during this ownership, previously saved values
for those still-mapped registers are carried forward unchanged, not replaced
by temporary targets. A setting without an earlier reference remains
unrecorded until it can be observed outside ownership. Deferred UI selections are not controller readings. Two float
values closer than 0.05 are the same setpoint. *Download diagnostics* lists
every setpoint with value, unit and range under `setpoints`, next to the saved
reference — the local export of the plant's settings. The local reference
survives reloads and is removed only when this integration entry is deleted.
