# iDM Smart Energy & Comfort

The integration can run as a slim **Vanilla** integration or with the optional
**iDM Smart Energy & Comfort** feature profile.

<p align="center">
  <img src="../images/smart-energy-comfort-overview.svg" alt="Smart Energy and Comfort overview: energy and costs, health monitor and advice, comfort schedules and PV boost, external power forwarding" width="860">
</p>

Heating counter comparisons are available in diagnostics from **0.45.2**.

| Feature | Default | Effect on the heat pump |
|---------|---------|-------------------------|
| Smart profile | On | Adds analysis and boost controls; analysis alone does not write |
| Health Monitor | Off | Read-only checks and report |
| Heating-curve / weather advice | Off | Read-only recommendations |
| External power forwarding | Off | Writes selected HA values to IDM GLT inputs |
| Automatic PV surplus DHW charging | Off | Starts the DHW boost when enabled and eligible |
| Comfort schedule | Off | Writes and conditionally restores circuit room targets |

Forwarding, automatic DHW charging and scheduling are separate options. Turning
on Smart leaves these write features off.

## Heat comparison

Enable energy statistics and local Navigator 10 Web alongside Modbus. Download the integration diagnostics in Home Assistant after several successful Web refreshes. Find `heat_comparison` under `energy_statistics`. An empty section means no paired measurements are available.

- `counters` compares absolute heating kWh. An offset alone cannot explain a difference in consumption.
- `interval` reports gains between `start` and `end` in UTC. Each fresh Web response is paired with the next Modbus sample. `web_age_s` gives the last response age in seconds. Controller counters can refresh at different times.
- Percentages use Modbus heating as reference and are omitted at zero. `defrost_kwh` is separate. `analytics` includes all modes, while `heating` covers unambiguous heating intervals. Each COP uses electricity from the same category and is omitted for zero consumption.
- Restarts, sampling gaps and counter decreases start a new window. Compare longer intervals. Diagnostics never adjust measurements.


## Vanilla

Vanilla exposes the core IDM Modbus and web entities. It keeps the integration
compact and does not create additional calculated analysis entities.

## iDM Smart Energy & Comfort

This profile adds local calculated sensors, compressor runtime and cycle
analysis, short-cycle diagnostics, persistent electrical and thermal energy
statistics, COP statistics, and safe domestic-hot-water boost controls. The
analysis is read-only. It does not stop the compressor or change the heating
curve.

## Activation

Choose the feature profile under **Configure → Plant & safety → Equipment, zones & circuits**.

- **iDM Smart Energy & Comfort** for the optional features
- **Vanilla** for the core IDM entities only

Open the relevant area under **Configure** to adjust its settings.

Saving reloads the integration. Core entity IDs remain unchanged. Disabling
Smart, Health or an adviser removes its optional entity registrations;
re-enabling it recreates its entities with the same IDs. Device hierarchy is
optional: Analytics, Health Monitor, Comfort and Diagnostics have distinct
groups when it is enabled.

The [plant write protection](Configuration#plant-write-protection) stops every
part of this profile that writes: while it is switched on, the forwarding of
room temperatures, humidity and external power, the comfort schedules and the
PV surplus automation are not started. The energy statistics, the cycling
figures, the advisers and the health monitor keep running, because they only
read. A room setpoint that a comfort window raised before the protection was
switched on is given back at the next setup; no new comfort window starts.

## Persistent energy statistics

When the required IDM power registers are available, Smart adds total, daily
and monthly electrical and thermal energy sensors, plus total, daily and
monthly COP sensors. Values are integrated only from finite, non-negative power
readings and are stored across Home Assistant restarts. Long polling gaps and
invalid readings are excluded instead of being estimated.

Both electrical and thermal power registers must provide valid samples.
Counters resume with new valid intervals after a gap; they do not reconstruct
energy consumed while Home Assistant was offline. A persisted day record whose
timestamp or counter is too large for a floating-point number counts as
unusable after a restart; it no longer breaks the ledger or the cycle,
defrost and operating-share figures. Daily and monthly periods
follow the Home Assistant timezone and reset on the next observed snapshot.
In beta 6, the daily PV estimate resets with the other daily values, and the
power registers remain in the polling plan even if their raw entities are
disabled. Lifetime totals are retained across period changes.

The same statistics provide optional estimated electricity costs, CO₂
emissions and PV self-consumption by the heat pump. The electricity price and
emission factor are local Config Flow values. An optional Home Assistant sensor
with a price in EUR/kWh, €/kWh or ct/kWh can supply a changing tariff. Each
observed interval is priced at the current value; intervals with an invalid or
unavailable price remain unpriced while their energy is still counted. The
old fixed-price estimate is preserved when an existing installation switches
to the sensor. PV self-consumption is calculated only when a PV-production source
is selected in the external power mapping. It is an estimate capped by the
heat pump's electrical energy and the selected PV production, not a measured
allocation of solar energy: household loads and battery flows are not deducted.
Cost defaults to EUR 0.30/kWh and the emission factor to 350 g CO₂/kWh;
configure values appropriate to your installation. Negative tariffs and
prices above EUR 5/kWh are treated as invalid by the current implementation.

Analytics entities are placed in a separate **iDM Analytics** device group when
device hierarchy is enabled. This keeps the main heat-pump device focused on
controller values and does not change entity IDs.

### Period figures, standby and backup heater

Behind the totals, the statistics keep a day-by-day energy ledger of every
integrated polling interval (up to 740 days — two heating seasons, stored
locally). From it, further read-only figures are derived:

- **Season figures.** A heating season covers twelve months from a configured
  start month (`season_start_month`, default October, because that is the
  usual start of the heating period). The COP season sensors report the
  all-mode, heating and hot-water performance factor from the season's start
  to today, with the recorded energies, the number of recorded days, the
  season's first day and the matching previous-season figure as attributes.
  Yesterday has its own three COP sensors.
- **Minimum energy per period.** A performance factor of a short period is
  noise: the `energy_min_period_kwh` option (default 0.5 kWh) hides every
  today, month, yesterday and season COP until the period has integrated at
  least that much electricity. The lifetime totals keep showing their COP
  from the first kilowatt hour. 0 disables the check.
- **Standby electricity.** Intervals whose raw operating mode is Off at both
  ends feed a lifetime standby counter and the rolling week figures: standby
  energy, standby hours and the mean standby power of the last seven complete
  days (shown once a full standby day was observed).
- **Backup-heater share.** Plants whose data carries the
  `energy_electric_heater` counter get two sensors showing the heater's share
  of the period's total electricity — for the calendar month and for the
  season. Counter jumps and resets are ignored; the sensors are created as
  soon as the register is in the plant's snapshot and become available with
  the first usable counter difference.
- **Heat cost per kWh.** When a tariff is configured, the season's and the
  month's electricity cost divided by the delivered heat shows what one
  kilowatt hour of heat cost. The figure is withheld while more than a tenth
  of the period's electricity was unpriced, and the season cost sensor stays
  unavailable on the same condition. Tariff sensors priced per **MWh**
  (EUR/MWh or €/MWh) are accepted alongside €/kWh, EUR/kWh and ct/kWh.
- **Electricity change vs. previous week (from 0.48.0-b1).** `energy_bridge_week`
  puts the electricity of the last seven complete days against the seven
  before and splits the difference into four parts: `weather_kwh` (the recent
  week's heating degree days at the previous week's average heating
  electricity per degree day), `hot_water_kwh` (the recent week's hot-water heat at the
  previous week's hot-water COP), `efficiency_kwh` (what the plant used
  beyond or below those two expectations) and `other_kwh` (the remainder:
  standby, defrost, cooling, gaps). The four always add up to the state. A
  part reads `unknown` without its basis — the weather part in a week without
  heating degree days or heating heat, or incomplete outdoor or observation
  coverage in either week; the hot-water share also needs seven adequately
  observed days in both weeks — and the electricity it would have
  explained then stays in the remainder. The sensor needs six complete days
  (twenty observed hours each) in both weeks and is labelled as an analysis
  of the ledger's own day records, not as a meter reading of a single
  consumer.

Everything on this page stays local: the ledger is stored in Home Assistant's
own storage, and no value is written to the heat pump.

### Seasonal figures

Two further season figures are derived from the ledger, and they compare the
season against the completed one before it:

- **Carnot efficiency factor (season).** Every integrated, non-standby
  interval carries an ideal Carnot COP computed from its flow and source
  temperature. The season factor puts the season's real electricity against
  that ideal demand — a heat-weighted measured COP over the ideal Carnot COP,
  operating intervals only. It is shown in percent once the season holds the
  configured minimum electricity, with the previous season's factor, the
  season energies and its first day as attributes. A factor above 100 % is
  physically impossible and stays unpublished.
- **Heating degree days (season).** Degree days follow VDI 3807 with an
  indoor reference of 20 °C and a heating limit of 15 °C: below 13 °C mean the
  full 20 °C minus the daily mean counts, from 13 °C up to below 15 °C half of
  it, and warmer days none. A day only counts when the outdoor temperature was
  observed for at least 18 hours; a day with energy but too little coverage is
  reported as excluded. **Heat per heating degree day** divides the heating
  heat of exactly those counted days with real demand (at least 1 kWh each) by
  their degree-day sum — the building's specific heat demand, comparable
  across seasons and renovations.
- **Degree days around your own heating limit (since 0.47.0).** The standard
  figures above stay as they are. Once the Predictive Advisor has learned the
  building's heating limit (see *Heating limit* on the
  [Predictive Advisor](Predictive-Advisor) page), both degree-day sensors add
  attributes computed with that limit in the same VDI shape: `plant_degree_days`
  and `plant_heat_per_degree_day`, with `heating_limit_c` and
  `heating_limit_source` (`building_model` or `standard_vdi_3807`). A mild
  day that the 15 °C standard ignores still counts there when your building
  actually heated — so heat per degree day follows the plant, not the
  standard. Without a learned limit the attributes read `unknown`.

<figure><a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/season-figures-en.png"><img src="../images/season-figures-en.png" alt="Season figures dashboard with the season COP values, Carnot factor, degree days, heat per degree day, costs and backup heater share" width="900" loading="lazy"></a><figcaption><strong>Season figures on one dashboard</strong> The example view shows the season COP values, the Carnot efficiency factor, heating degree days, heat per degree day, the season costs and the backup heater share — example values from a demo plant.</figcaption></figure>

### Reference heater estimate

Choose **Advanced** and open **Energy** to set fuel, price and efficiency together. Non-finite heat readings or prices suppress the estimate.

With a reference heater configured (`reference_heater_fuel`: gas or oil, plus
`reference_heater_price` and `reference_heater_efficiency`), the season's
delivered heat is converted into what that heater would have needed: fuel
input = heat ÷ efficiency, cost = input × price (gas priced per kWh, oil per
litre at 10.6 kWh/l) and CO₂ from published **approximate** German factors
(0.202 kg/kWh for natural gas, 0.266 kg/kWh for heating oil). Two sensors
show the estimated cost and the estimated saving against the season's real
electricity cost — the saving only appears once the season cost is reliable —
with the configuration, the fuel input and the reference CO₂ as attributes,
all marked `estimate: True`. This comparison is an **estimate** built from
the configured price and efficiency, never a measurement, and the CO₂ saving
sets it against the electricity-mix factor of the energy settings.

## Cycling figures and conspicuous cycling

The cycle analysis counts a compressor start whenever the aggregate compressor
state is observed switching from off to on **outside** a defrost run; a run
born inside a defrost belongs to the defrost event (#757). Besides the
existing today, 2-hour and 4-hour figures, the recorder now keeps completed
run records (end time and duration, up to 2,000 runs over 35 days), one start
count per local month (25 months) and the defrost seconds of every local day
(35 days). Recording starts when the Smart profile activates the analysis and
resumes from Home Assistant storage after a restart; a restart itself never
invents a start.

From these records further read-only figures are derived (all on the
**iDM Analytics** device):

- **Shortest compressor pause today** — the shortest observed compressor
  off-time today, from a stop to the next start, in minutes. The stop of a
  run born inside a defrost counts too, so a defrost does not hide the real
  pause. Disabled by default.
- **Short compressor runs today** — runs that ended today below the
  `short_cycle_minutes` threshold. Disabled by default.
- **Critical compressor runs 24 h** — runs of the last 24 hours shorter than
  `cycling_critical_run_minutes`.
- **Compressor minutes per start, week and month** — the mean run duration of
  the runs ended in the last seven days or in the current local month;
  withheld below three runs. The month figure is disabled by default.
- **Defrost minutes today** and **Defrosts yesterday** (the previous day's
  defrost minutes ride along as an attribute). Disabled by default.
- **Heat pump cycles yesterday** and **Heat pump cycles season** — starts of
  the previous local day and since the season start; the season sensor names
  its first day and the configured start month in its attributes.

The **Conspicuous cycling** problem binary sensor turns on while any of three
configurable limits is exceeded:

| Limit | Option | Default | Trigger |
|-------|--------|---------|---------|
| Starts per hour | `cycling_starts_per_hour` | 3 | more starts within any rolling hour of the last 24 hours |
| Critical run minutes | `cycling_critical_run_minutes` | 6 | at least one run of the last 24 hours shorter than this |
| Starts per day | `cycling_starts_per_day` | 0 (off) | more starts within 24 hours than this |

Its attributes show which limits triggered (`triggers`), the starts of the
last hour, the busiest rolling hour and the 24-hour count, the critical-run
count and the configured limits. The sensor stays unavailable until the
compressor state was observed at least once. It exists for automations;
nothing is ever written to the heat pump.

## Carnot efficiency, curve previews and an external power source

Since 0.33.0 Smart adds three read-only analysis extensions:

- **Carnot efficiency** (`%`, quality grade): the current COP as a share of the
  ideal Carnot COP computed from the live flow temperature and the best
  available heat-source temperature (brine inlet when present, otherwise the
  outdoor temperature). The attributes show the Carnot COP, the actual COP,
  both temperatures and the source register used. Unusable samples (delta too
  small, efficiency outside 0–100 %) yield no value instead of a wrong one.
- **Heating-curve previews** per heating circuit: the controller's live flow
  setpoint and curve slope describe a line; the preview reports what that line
  would demand at −15 °C to +20 °C outdoor temperature in 5 K steps, anchored
  at the current outdoor average. The entity name highlights the −10 °C design
  point; all eight points are in the attributes.
- **External electric power source**: the entry option
  `energy_electric_power_source` takes a Home Assistant power-sensor entity ID
  whose live value (W or kW) replaces the controller's electric power register
  as the source of the electrical totals. Useful when a wall box or a metering
  device measures the heat pump's draw more precisely than the IDM register.

## Optional PV surplus DHW automation

If a local write interval blocks the first boost command, there is nothing to
restore. The energy manager checks current surplus again on its next cycle
without starting the normal post-boost cooldown. After a partial start, a
delayed restoration checks that the register still holds the boost value.

The **automatic PV surplus DHW charging** option is disabled by default. It
uses the selected external power sensors and only starts the existing
transactional DHW boost with a temporary DHW setpoint only. The automatic
boost leaves the system mode unchanged, so room heating remains available.
On Navigator 2.0/10/Pro both the manual and the automatic boost trigger the
charge through the one-time DHW demand register (1713) and keep the system
mode untouched. Navigator 1.x has a separate one-shot priority-charge button. Neither path changes the
heating curve or the electric heater settings.

Requirements:

- Smart profile is active.
- The external power source mapping contains either a PV-surplus sensor or PV
  production and house-consumption sensors.
- A battery SOC sensor can optionally enforce a minimum battery level.
- The confirmation that Home Assistant is the only DHW controller is enabled.

Without the ownership confirmation the automation never starts. Do not enable
it while Smartfox, openWB or another system controls domestic hot water.
Invalid or unavailable source values fail closed. Minimum surplus, minimum SOC,
DHW target, maximum duration and cooldown are configurable.

The manager also fails closed on an unusable current DHW temperature. The
documented -1 sentinel and the uninitialized-temperature band of an unwired
sensor (at or below -300 °C, see
[Findings](Findings-and-Documentation#findings-register)) both count as "no
sensor", for the manual `start_dhw_boost` action as well. Up to 0.28.3 only the
sentinel did, so such a reading passed as "colder than the target" and the
manager could start an automatic charge on it.

| Setting | Default | Section |
|---------|---------|-------------|
| Minimum surplus | 1.0 kW | PV surplus hot water |
| Minimum battery SOC, when a sensor is selected | 20% | PV surplus hot water |
| DHW target | 55 °C | PV surplus hot water |
| Maximum boost duration | 90 minutes | PV surplus hot water |
| Cooldown after automatic boost completion | 60 minutes | PV surplus hot water |

Select the sensors in the external power mapping; the mapping is shared, but
writing those values into GLT registers is separately enabled. Power sources
must declare W, kW or MW. The SOC source accepts a percentage from 0 to 100.
An explicitly selected surplus sensor takes precedence. If it becomes invalid,
the manager does not substitute gross PV production minus house consumption.
Without a surplus source it can derive that difference from two valid,
non-negative power readings.

Power-source fields can be cleared when reconfiguring. Existing values are
suggestions, so removing the battery SOC selection removes that mapping and
its optional HA boost-start condition after reload. Other selected sources
remain mapped. Clearing stops forwarding; it does not overwrite the controller's
last value with a fallback. The controller may retain that value until its own
timeout or another source updates it. Fractional SOC sources are accepted
and rounded to the integer GLT percentage (97.5% becomes 98%); the HA boost
condition uses the original fractional value.

Forwards are event-driven: a sensor update is written within about a second.
Further updates are coalesced without cancelling an active batch. Updates
during an active batch request another pass with the latest source states.
Periodic and event-driven batches cannot interleave.
While forwarding is enabled, a periodic pass refreshes valid mapped GLT inputs
every three seconds, including unchanged sources. This RAM refresh is a fixed
cadence, not an option: intervals of 30 seconds and above cannot keep an input
present on firmwares that clear it after about ten seconds. The *external power
forwarding interval* offered up to 0.28.3 was never read and has been removed.
The integration caps the per-register cooldown for these inputs at
two seconds; faster sensor events can be skipped quietly.

Disabling forwarding or unloading the integration stops these writes without
sending zero, an unavailable sentinel, or a restore command. Re-enabling starts
with the current valid source states, not a saved copy of the previous values.
There is no universal controller timeout guarantee: a retained value and a
temporarily unavailable controller display both need firmware-specific evidence.
When a battery is used, IDM support requires that register 84
(`battery_discharge`) is written together with battery SoC; mapping SoC
alone can make the battery display flicker
([#493](https://github.com/Xerolux/idm-heatpump-hass/issues/493)). A successful
write or an optimistic HA state still does not prove a continuously valid
Navigator display. A blanket reset on shutdown could overwrite another GLT writer.

The current wizard opens the source-mapping page through enabled external
power forwarding. Existing mappings remain usable with forwarding off; a
standalone read-only source picker is not currently offered. See
[Configuration](Configuration#external-power-source-mapping-and-forwarding)
before changing a setup that already has an external energy controller.

The manager evaluates about every 30 seconds. Its surplus and SOC checks gate
the **start** of a boost. A later drop in surplus or SOC does not automatically
cancel a boost that is already running; the boost's target, timeout and restore
rules still apply. An automatic boost starts only in Automatic or Hot-water-only
mode, with a successful controller update and a finite DHW temperature at least
5 °C below its target. This fixed reheat hysteresis avoids topping up every
small temperature drop. The full configured cooldown starts when the manager
observes boost completion, cancellation or timeout, even if there is no sun.
Its reservation is persisted before device writes. Reloads and restarts keep
the guard; after recovering an interrupted boost, a full cooldown starts at
the first evaluation. Failed or no-op starts also retain this conservative
guard. The required DHW and mode registers stay polled even with disabled raw
entities.
The exclusive-control checkbox declares ownership; it cannot discover or stop
another controller for you. A transient evaluation error is logged and the
next evaluation is retried.

### Controller PV charging and heating-buffer cycles

External power forwarding is independent of the DHW automation. It mirrors
selected measurements, including signed `pv_surplus`, to the Navigator. These
inputs can activate the **controller's own PV charging of DHW and the heating
buffer**, according to its PV thresholds, storage limits and hysteresis. The
DHW automation cooldown does not inhibit that controller logic. Forwarding
never writes system mode, heating-buffer targets, heating curves or SG-Ready.

Use a net-surplus source with **positive values for export/surplus** and negative
values for grid import; check the inverter sensor's sign convention. Forwarding
preserves the sign of a directly selected surplus source and does not convert
grid import into surplus — a bidirectional grid meter instead uses the
dedicated grid sensor field described below. Prefer one
owner for PV charging: the Navigator using forwarded measurements, or the HA
DHW automation using the source mapping with forwarding disabled. Selecting
both is not a shared anti-cycle controller. Review the Navigator's PV heating
buffer settings if the buffer repeatedly charges near its upper limit. The
integration cannot guarantee that DHW and buffer charging use one compressor
cycle; the Navigator owns their sequencing and normal heating demand.

The Navigator accepts five forwarded measurements on this path, each of them
writable and readable back over Modbus: PV surplus (register 74), PV
production (78), house consumption (82), battery discharge (84) and battery
state of charge (86 — a whole-number percentage, so the forwarder rounds it),
plus the optional electric-heating-rod power (76). Only the surplus is
essential. The controller compares it against its own current power draw,
which it exposes read-only as register 4122 — a useful reference when tuning
the PV thresholds, because charging starts once the surplus exceeds what the
heat pump itself consumes.

The firmware's own help texts say how it works without a meter: it calculates
the surplus at the grid connection point from the PV yield and the house
consumption it receives, adding the heat pump's power itself; without a smart
meter it uses a static house consumption (`SYSPV030`, kept permanently or only
as a fallback after five hours without meter data — `SYSPV031`). Whether the
forwarded register 82 takes the place of the meter's live values is implied by
its place in the PV block and untested. The interface dictionary also names a
power draw "plus PV offset" next to the plain total; registers 4122 and 4124
returned the same value in every sample on a Navigator 10 (2026-12-23), where
that offset is presumably zero.

The controller has PV hot-water logic of its own. For the Navigator 10, iDM's
operating manual `ba_de_812650` Rev 0 (a preliminary revision, pp. 50–51)
describes, under Photovoltaik, a switch (*Trinkwarmwasserbereitung*) that
enables PV-driven raising of the fresh-water station's temperature: with
sufficient PV power the controller then works up to *Trinkwarmwassererwärmer
Maximaltemperatur* (25–67 °C, default 50 °C) and ignores the charging
switch-off temperature. iDM recommends 52 °C for that maximum, because values
near the maximum can cause maximum-temperature or high-pressure faults. With
that logic enabled, the controller and this automation both influence the
hot-water temperature; how they interact has not been tested.

### EEBUS and power limits in the lab

The [EEBUS Heat Pump Bridge 0.0.1](https://github.com/Xerolux/eebus-heatpump-bridge/releases/tag/v0.0.1) is a standalone Linux preview. The [guide](https://xerolux.github.io/eebus-heatpump-bridge/) starts with a simulated 1500 W reading. For real observations the bridge can read a Home Assistant power sensor in W or kW via REST. No technician code is required.

- ITPCM negotiates load plans with a test HEMS. LPC exercises trial ceilings and heartbeat loss. Pair only in an isolated test network.
- In the [HA lab](https://github.com/Xerolux/eebus-heatpump-bridge/tree/v0.0.1/lab), the test peer requests 3200 W. At 4090 W the bridge reports an excess of 890 W. Only the fixture writes to a simulated Modbus server. It uses an experimental iDM endpoint from a separate development branch.
- The [direct register 4108 field test](Findings-and-Documentation) stopped the compressor at 1 kW. The bridge did not issue this command. Auxiliary load coverage, independent peers and suitability for production §14a control remain unverified.

### Electric heater power (register 76)

iDM lists register 76 as *Leistung E-Heizstab* (electric heating element power,
kW) in the Photovoltaik block of its Modbus TCP documentation for the Navigator
2.0 (`812170` Rev. 10, p. 31) and the Navigator 10, without describing a
function. Every iDM document that explains the PV control names register 74 as
the value the heat pump evaluates, against its own current or forecast power
draw (`812170` Rev. 10, section 4.3.9; `812184` Rev. 7, sections 2.2.5 and
2.5). On the Navigator 2.0 the *PV Leistung* page shows two values with the
*Gebäudeleittechnik/Smartfox* signal type — current PV surplus and the heat
pump's power draw — and a longer list with *Solar-Log* (PV production, house
consumption, surplus and the heat pump's power values); no list contains the
heating element. The statistics menu of that controller holds running times,
graphs and heat quantities, and *Wärmemenge Elektroheizeinsatz* (register
1762) is its counter for the electric heating element. No document says
whether power arriving through register 76 is added to that counter.

A heating element that another energy manager controls — an AC THOR driven by
evcc, a Fronius Ohmpilot — is therefore not expected to appear in a Navigator
or myiDM energy view because register 76 is supplied. The controller accepts
the value and returns it; its *GLT Monitor* shows the last written value. What
the firmware does with it beyond that is not documented. iDM's only statement
about an external heating-rod controller concerns the native Fronius path,
where *Priorität bei Überschuss* lets the heat pump count the PV power the
Ohmpilot uses as surplus when the heat pump has priority (`812184`, parameter
`PVPRIO`). Reported in
[#839](https://github.com/Xerolux/idm-heatpump-hass/issues/839).

Forwarding register 76 is optional. What the controller's PV decision needs is
a register 74 that holds the surplus left over after such a heating element has
taken its share, so that the heat pump and the heating element do not claim the
same kilowatt. evcc's own `idm` template writes that allocated power to
register 74 and does not use register 76. Keep one writer per register.

**Read on a plant (2026-12-23, read-only).** On a Navigator 10 (AERO ALM 6-15)
registers 74, 76, 78, 82, 84, 86 and 88 exist and answer on both function
codes. Register 76 held 0.000 kW in twelve samples over about a minute while
78 and 82 carried forwarded values; nothing was written to 76 in that step,
and `energy_electric_heater` (1762) reads −1.0 on that plant. The register is
implemented; the read says nothing about what the controller does with a value.

**What the firmware itself says.** The controller serves the dictionary of its
web interface without a PIN (`assets/translations`). It has the entry
`N2_POWER_EH` "Leistung E-Heizstab" in one family with *Leistung heizen*,
*Leistung kühlen* and *Leistung vorrang*, and it names the built-in heating
element as stages of 1, 2 and 3 kW (`N2_EHEATER1KW`, `2KW`, `3KW`). Its help
texts describe:

- `PV025` *Trinkwarmwasser mit E-Heizstab*: with sufficient PV surplus the
  heating element can raise the hot-water heater to 70 °C, in stages of 1–6 kW
  or directly with 6 kW depending on the heat pump; above the switchover
  temperature `PV026` only while the surplus exceeds the heat pump's current or
  forecast power draw and the hot-water sensor is at least 4 K below `PV005`.
- `PV026`: the temperature at sensor B41 up to which the heat pump runs and
  above which the heating element takes over up to `PV005`.
- `SYSPV030`: the average house consumption without the heat pump — "the heat
  pump's power is added automatically" — used to calculate the surplus at the
  grid connection point when no smart meter is installed; `SYSPV031` decides
  whether that static value is used permanently or only after five hours
  without meter data.

The controller therefore computes the surplus at the grid connection point
from the values it is given, and a heating element's power is one term of that
balance. The native Fronius path above is the one case iDM documents in which
that term is counted, and it names the condition: the heat pump starts PV
operation once the counted value exceeds its computed power draw (`812184`
Rev. 7, section 2.2.6.1; `PVPRIO` appears with the PV signal type *Fronius*).
That makes register 76 most likely the input for a heating element the
controller does not switch itself — an inference from the register's place,
these texts and that section, not an observation. The live energy-flow widget
of the web interface has no heating-element channel; the energy-management
statistics have a heating-element series, fed by the controller's own counter.

**Written on a plant (2026-12-23, authorised by the plant's owner).** The same
Navigator 10 received 0.10 kW and then 0.20 kW in register 76 over FC16, at
night in heating mode without PV surplus, twice: first for 105 s, then again
for 84 s with every word of every register captured in six snapshots (two
before, two during, two after).

- The controller accepted both writes without an exception and returned the
  exact values.
- Nobody else wrote the register: the value stayed for 105 s without a
  refresh, so the integration on that plant forwards no heating-element
  source, and the controller did not clear the input within that time.
- Nothing in the Modbus map reacted. Of 256 words, 216 were identical in all
  six snapshots. The 16 that changed only during the hold were register 76
  itself, the PV substitute and the house consumption that Home Assistant keeps
  forwarding (78 and 82), and temperatures and the power draw moving as they
  did before and after — 1.84 to 1.87 kW throughout, so no heating-element
  stage ran. `pv_surplus` (74) stayed 0.0, `pv_target_value` (88) 0.0,
  `smart_grid_status` 1, `internal_message` 0, `hp_operating_mode` 1 and
  `energy_electric_heater` (1762) −1.0 in every snapshot; the energy counters
  advanced as usual.
- Register 76 was set back to 0.000 kW and read back as its original words
  `0000 0000`; it read the same in the two later snapshots and again two and a
  half minutes later, on both function codes.

That answers the first of the open questions for one condition only: without
surplus, and with values far below the smallest heating-element stage, this
firmware takes the value and does nothing observable with it over Modbus.
Three things remain unobserved: what the controller's *PV Leistung* page shows
for it, what happens under real surplus — where the Ohmpilot logic above would
count a large value as surplus — and whether a threshold below which the input
is ignored lies between 0.2 kW and the 1 kW stage. A larger value was
deliberately not written: it could start a PV charge. See
[Findings and Documentation](Findings-and-Documentation).

### Bidirectional grid meter as the surplus source

A single bidirectional grid meter at the grid connection point can feed the
mapping directly instead of template helpers (#519). Select it as
**Bidirectional grid power sensor** and choose its sign convention:

- **Positive = grid import** (negative = export) — the common meter default.
- **Positive = export** (negative = grid import).

The integration normalizes the sign and derives `pv_surplus` (registers
74–75) in the IDM convention: positive = export/surplus, negative = grid
import. When a PV production sensor is also selected, `house_consumption`
(registers 82–83) is derived from the site balance — PV production plus grid
import, plus the mapped battery flow (charging counts negative). A PV surplus
or house-consumption sensor that is selected explicitly takes precedence over
its derivation; the grid meter alone is never written as household
consumption, because grid import is not total consumption while PV generates.
House consumption is not derived while the PV production source is unmapped or
invalid, a derived negative value is clamped to zero, and W or kW units are
converted automatically. The configuration dialog rejects a grid meter that
has nothing left to derive (an explicit surplus sensor together with an
explicit house sensor, or a missing PV production source).

If a mapped battery-power source becomes invalid or unavailable, derived
household consumption is skipped until it recovers. It is never calculated
from an incomplete site balance; independent surplus and PV inputs continue.

The manager does not control the heating curve or the electric heater. The
optional tariff sensor affects cost accounting only; tariff-controlled heat
pump writes are not enabled.

## SolarEdge battery and multiple inverters over GLT

If the Navigator reports **20300: PV not connected** at valid zero production,
see the optional [PV zero-power workaround](Configuration#optional-workaround-for-pv-message-20300-at-zero-production).
It is disabled by default and does not replace unavailable sources.

Use this recipe when HA reads several SolarEdge inverters and the battery, while
the Navigator should receive the site's energy measurements through GLT.
The [SolarEdge instructions currently linked by IDM](https://www.idm-energie.at/wp-content/uploads/2021/04/SolarEdge-DE.pdf)
exclude batteries and multiple inverters from the native connection. Those
instructions are older; check support for the exact controller firmware before
choosing native communication instead.

### Ownership and source selection

1. In the Navigator, the **Building management system / Smartfox** PV signal
   is selected at the controller's installer level by your heating installer —
   once set, this integration takes over the values. Stop native SolarEdge
   polling and other writers to the same GLT inputs.
2. Select every inverter that belongs to the same site and grid meter. Do not
   aggregate unrelated installations or both a total sensor and its components.
3. Identify the inverter connected to the battery. Check battery status and the
   direction of SOC movement to confirm the power sign; do not infer it from a name.
4. Confirm the grid-meter sign using an observed import/export period. The
   generator requires an explicit sign choice for both battery and grid.
5. Use instantaneous power sources in **W**, not energy counters in kWh. Convert
   kW sources into separate W helpers first. Use a battery SOC source in percent.

### Generate the HA templates

Download or run [generate_solaredge_glt_templates.py](https://github.com/Xerolux/idm-heatpump-hass/blob/main/scripts/generate_solaredge_glt_templates.py).
It uses Python's standard library and generates files without accessing HA or
writing to hardware. Replace the example IDs with your own sources:

```bash
python scripts/generate_solaredge_glt_templates.py --inverter sensor.pv_hybrid_power --inverter sensor.pv_second_power --inverter sensor.pv_third_power --inverter sensor.pv_fourth_power --hybrid-inverter sensor.pv_hybrid_power --battery-power sensor.battery_power --battery-soc sensor.battery_soc --grid-power sensor.grid_power --battery-positive charging --grid-positive export --output solaredge-glt.yaml --mapping-output solaredge-glt-mapping.json
```

The example assumes positive battery power means charging and positive grid
power means export. Change the two sign arguments to match verified readings.
The inverter list can contain any number of inverters, with one battery-connected
hybrid inverter. Duplicate or overlapping input IDs are rejected. Multiple
batteries or hybrid inverters require a separately validated aggregate; this
generator does not infer their topology.

Review the YAML and merge its sensor block into your existing `template:`
configuration; do not create duplicate top-level keys. Check the HA configuration,
reload template entities or restart HA, and inspect the generated sensors.
Existing names can cause HA to assign a different entity ID: verify the actual
IDs before applying the mapping. The JSON is a configuration reference for the
IDM options wizard, **not** a file to paste into HA's `.storage` directory.
Output files are not overwritten. They contain your selected entity IDs; review
them before sharing.

### Calculations and failure behavior

| Generated measurement | Calculation / behavior |
|---|---|
| Inverter power | Sum of currently valid W-valued AC inverter sources |
| PV production | Sum of valid non-hybrid generation plus the hybrid AC power minus normalized battery discharge, clamped at zero per contribution |
| House consumption | Available inverter AC sum minus normalized grid export, clamped at zero |
| PV surplus | Grid export minus any battery discharge, clamped at zero; missing grid/battery data or all inverters offline produces zero |
| Battery discharge | Positive for discharge, negative for charging |
| Inverters available | Count of valid W-valued inverter sources |

An unavailable inverter is omitted and rejoins automatically when its source
becomes valid. If the hybrid inverter or its battery power is unavailable, its
PV contribution is omitted while the other inverters keep contributing.
No valid inverter makes the inverter/PV/house readings unavailable. A missing
grid reading also makes house consumption unavailable. Invalid or incorrectly
unit-labelled battery power makes the battery reading unavailable. The explicit
zero-surplus helper inhibits new PV charging while HA remains operational;
it does not change the integration's general skip-invalid-source policy.

Partial sums are incomplete estimates, not a full-site measurement. Combining
AC inverter power with DC battery power also introduces conversion-loss and
sampling-time error. Prefer independently measured PV and consumption totals
where available and validated. This recipe does not provide a controller-side
watchdog if HA or the network stops: the Navigator may retain the last values.
Its timeout behavior must be verified separately; do not claim a fully fail-safe
installation from these templates alone.

### Configure and validate forwarding

In IDM options, enable **External power forwarding**, choose a 30-second fallback
interval, and use the generated mapping as the source-selection reference.
Select **as is** for battery sign because the generated battery helper already
normalizes it. SOC uses the original percentage sensor and is rounded by the
integration. Leave electric-heater power unmapped unless it is independently
measured. Forwarding feeds the Navigator's PV controller; keep the separate
HA automatic DHW manager disabled for this recipe. The mapping reference records
that ownership choice explicitly.

Compare all five forwarded measurements with the Navigator, including battery
SOC and discharge. Read-back from the device is stronger evidence than an
optimistic HA entity state immediately after a write. Verify charging and
discharging, an inverter dropout and recovery, and missing grid/battery data.
Watch the availability count to identify a partial sum. A short successful test
does not establish long-term reliability. The battery-display issue in #493
was a missing register-84 write when a battery is used, distinct from the
fixed forwarding cancellation race. Map battery charge/discharge together
with SoC.

## Comfort schedule and read-only advisers

The optional comfort schedule can write selected room-temperature targets on
configured heating circuits during up to 16 non-overlapping daily time windows.
The multiline option accepts `circuit,HH:MM,HH:MM,target` per line, for example
`a,06:00,09:00,21.0`; leaving it empty retains the original single window.

For example, with circuits A and D enabled:

```text
a,06:00,09:00,21.0
a,17:00,22:00,22.0
d,22:00,05:00,20.0
```

These are daily windows in **Home Assistant's configured timezone**, not the
server's operating-system timezone. Each end time is exclusive; overnight
windows are supported. Use plain `HH:MM` without a timezone suffix and a
finite target from 15 to 30 °C. Windows must not overlap on the same circuit;
different circuits may run concurrently. Weekday and holiday rules are not
part of this scheduler. The default single window is circuit A, 06:00–22:00,
21 °C; it takes effect only after you enable and confirm the schedule.

It is disabled by
default and requires the explicit confirmation that Home Assistant is the only
controller for that circuit. It restores the previous target after the window
and does not overwrite a manual change made while the schedule was active.
The previous target is persisted before the first write, so it can be restored
after a Home Assistant restart if the scheduled value is still present.

Evaluation runs about once per minute, so a boundary is not an exact-second
trigger. In beta 6, invalid current setpoints cannot arm a new schedule, and
an active scheduler keeps its setpoint in the polling plan even if the raw
setpoint entity is disabled. Manual overrides are respected by comparing the
observed target with the last scheduled value; they are not an ownership lock
against another automation.

The heating-curve assistant and weather-preheat adviser are read-only. They
create recommendations only; they never write a setpoint. The heating-curve
adviser compares the current flow temperature with the circuit setpoint. The
weather adviser requests the selected Home Assistant weather entity's hourly
forecast and reports when a valid forecast within six hours falls below the
configured threshold. Without a usable forecast it is unavailable.

These entities are grouped separately under **iDM Comfort** when device
hierarchy is enabled.

## Optional iDM Health Monitor

The **iDM Health Monitor** is disabled by default and adds read-only diagnostic
entities. It checks communication failures, unusual compressor start
frequency, unusually low current COP, a clearly missed DHW target,
implausible temperature values, and a defrost cycle longer than 45 minutes.
The health-report sensor exposes `ok` or
`problem` and lists active checks in its attributes; `finding_classes` sorts
every check into `plant_issue`, `sensor_issue`, `communication_issue`, `ok` or
`sensor_or_data_unknown` (v0.46.0). The **Plant health
score** (`health_score`) collapses them into a single 0–100 number (100 minus
the summed severity weight of every active check) with `top_issues` as
attributes. Both are heuristics for a quick glance — they do not change any
heat-pump setting and do not replace a technician diagnosis.

The thirteen checks are communication failures, frequent compressor starts,
low instantaneous COP, DHW below target, implausible temperatures, long
defrost, shortening compressor cycles, repeated alarm transitions, four
seasonal comparisons over the energy ledger (standby power, backup heater on
mild days, efficiency against the previous season, hot-water efficiency
against last year) and the recurring fault-flag check below. The separate
tank-top observation is informational. A low-COP flag
can appear briefly during compressor startup. These checks do not by
themselves prove a fault. The report lists which checks are active;
unavailable input data must also be considered when interpreting the result.

**Two observations over daily history (from 0.48.0-b1).** With the monitor switched
on, the integration keeps a five-week local history of how many minutes the
tank top spent in each one-kelvin band and of how often and how long each
single fault flag was active (the collective alarm keeps its own check):

- *Tank top: temperature threshold not reached* (`health_legionella_hold`):
  reports whether any of the last seven days had the configured total minutes
  (`legionella_hold_minutes`, default 10, 1–120) at or above the observed
  tank-top threshold (`legionella_temperature`, default 60 °C, 45–75).
  Five days with twenty hours of tank readings each are needed. Separate
  intervals on one day are summed, not a continuous hold. The probe may
  measure heating water rather than drinking water (e.g. Hygienik with a
  fresh-water station). This local observation does not assess drinking-water
  hygiene, recommend temperature settings, or affect health score, readiness
  or AI health reports.
- *Fault flag recurring repeatedly* (`health_recurrent_fault_flags`): a
  single flag (heat-source circuit or pressure switch, charging-pump
  interlock, booster, the web high-pressure, flow-switch, electric-heater and
  dew-point flags) that started three times or more within thirty days; ten
  days with twelve hours of snapshots are needed. A negative verdict also
  needs ten days with at least twelve hours of defined samples per observed
  flag; no flags or incomplete flag coverage mean `unknown`, not a clean
  bill of health. The attributes include `flag_observed_days`, starts,
  active minutes and the starts per outdoor band
  (below 0 °C, 0–10 °C, from 10 °C), so a flag that only appears in frost is
  told apart from an constant one.

Both start collecting when the monitor is switched on; the first verdicts
follow after five days and ten days respectively if the required observations
exist. Local history is saved periodically even at short poll intervals,
flushed on reload, and removed when this integration entry is deleted. **Winter readiness**
(`health_winter_readiness`, unreleased) summarises the checks that should
pass before the heating season — communication, implausible sensors, DHW
target, backup heater on mild days, repeated alarms, recurring fault flags
— as `ok`, `problem` or `unknown`, with every
verdict in its `checks` attribute.

The hot-water check follows the controller's own charge cycle
([#713](https://github.com/Xerolux/idm-heatpump-hass/issues/713)): Navigator
10/2.0/Pro charge on a hysteresis — charging starts at the *Hot water charge
start temperature* (`dhw_charge_on_temp`) and a completed charge must reach
the *Hot water charge stop temperature* (`dhw_charge_off_temp`), not the hot
water setpoint. A resting tank cooling between charges is normal and never
flags. The check turns on only when a running charge has been stuck for over
90 minutes without the tank lifting above its start temperature, or when the
last two completed charges both missed the stop temperature by more than
1 K and the tank is still below the start temperature. Without the demand
register the check reports unknown instead of guessing, and plants without
the charge-hysteresis registers keep the older setpoint comparison. A charge
interrupted by a long polling gap contributes no outcome to the failure streak.
If demand is still active, the running duration starts again with the first
valid reading after the gap.

The operating analysis checkpoints its history during continuous polling.
Observed hot-water runtime crossing local midnight is split between the two
calendar days.

Temperature inputs whose sensor is not wired answer with uninitialized
controller memory (about -327 °C on a Navigator 2.0 room-temperature register,
see [Findings](Findings-and-Documentation)). Those readings count as
*sensor not present*: the implausible-value check ignores them, the sensor
entity reports unavailable and the climate card shows no room temperature
instead of a garbage value. Implausible values that are not memory garbage —
for example a genuine sensor fault — still trigger the check.

Health entities are placed under their own **iDM Health Monitor** device group
when device hierarchy is enabled. This is a diagnostic grouping only and does
not imply that the integration can replace an installer inspection.

The report summary can be copied from the entity attributes or supplemented by
Home Assistant's standard **Download diagnostics** action. That export includes
a structured `installer_report` with operation counts and durations, selected
temperatures, fault register readings, energy totals, health checks and loaded
versions. It intentionally
contains no host, PIN, serial number or other connection secret. It is a
structured snapshot for an installer, not a replacement for a service report.
It does not predict future failures. A conservative trend check compares the
last five completed compressor cycles with fifteen earlier cycles on the same
installation; it reports unusually short recent cycles only after twenty
observed cycles. Defrost runs are not cycles
([#757](https://github.com/Xerolux/idm-heatpump-hass/issues/757)), see
[Operating analysis](Entities#operating-analysis-smart-profile). Durations
recorded before 0.28.10 are discarded once on load, so after that update the
check reports unknown until twenty new cycles exist and the installer report
shows no cycle values until the first cycle completes. This is a local
anomaly hint, not a failure probability.
The downloaded diagnostics include the installed integration,
`idm-heatpump-api`, `modbus-connection`, `tmodbus`, Home Assistant and Python
versions. See [Troubleshooting](Troubleshooting#smart-features-and-beta-upgrades)
if entities or source readings are missing.

## Experimental AI adviser

The optional, read-only adviser creates daily and weekly reports, plant checks
and efficiency reviews. Local measured-data reports without model calls are the
default. AI-selected report topics and next checks through Ollama, an HA AI Task entity or a
separately consented cloud provider can be enabled additionally. Reports never
control the plant. See [setup, actions, data coverage and limits](Experimental-AI-Adviser).
