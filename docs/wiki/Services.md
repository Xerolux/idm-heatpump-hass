# Services Reference

There are several ways to write values to the heat pump in this integration:
1. **Via regular entities (recommended):**
   Many values (such as temperatures, setpoints, or modes) are represented as `number`, `select`, or `switch` entities in Home Assistant. You can change them directly in dashboards or use them in automations with standard services (e.g., `number.set_value` or `select.select_option`). A list of all adjustable entities can be found at [Entities](Entities).
2. **Via specific services:**
   For special actions like acknowledging errors, setting the system mode,
   starting a DHW boost, or forwarding external climate data, there are
   dedicated services (e.g., `idm_heatpump.set_system_mode`).
3. **Direct Modbus access (advanced / alternative):**
   If an entity for a specific register is missing or you want to target registers directly, you can use the `idm_heatpump.write_register` service to write values directly to any Modbus register. An overview of registers can be found at [Modbus Registers](Modbus-Register). **Warning: Use at your own risk.**

### Plant write protection

With the [plant write protection](Configuration#plant-write-protection)
switched on, all three ways are refused with the message *The plant write
protection is switched on; this integration does not write to the heat pump.*
The control entities, `write_register`, `set_system_mode`,
`set_external_climate`, `set_external_power`, `set_controller_clock`,
`acknowledge_errors` and `start_dhw_boost` refuse before anything reaches the
heat pump, on Modbus and web-only entries alike. Home Assistant shows the
failed action; an automation that calls one of them stops with this error.
`cancel_dhw_boost` keeps working, so a boost started earlier still restores
its saved state. The read-only services, the reports and the exports are not
affected.

<figure><a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/write-protection-en.png"><img src="../images/write-protection-en.png" alt="Options dialog with the Plant write protection switch switched on" width="900" loading="lazy"></a><figcaption><strong>Plant write protection in the options</strong> The switch sits under Configure → Plant & safety; with it on, every write from this integration is refused before it reaches the heat pump.</figcaption></figure>

### Where to find writable controls in Home Assistant

On the IDM device page, writable values appear as `number`, `select` and
`switch` entities rather than a separate actuator list. In an automation open
**Add action**, search for the entity or IDM, and choose the corresponding
entity action. IDM-specific actions such as error acknowledgement are listed in
the same action picker. Prefer these generated entities because they retain the
library datatype, value range, model availability and EEPROM/cyclic-write
metadata.

### Which values can be written?
With this integration you can essentially change the following values (see [Entities](Entities)):
- **Temperatures & setpoints** via `number` entities (e.g., DHW setpoint, circuit setpoint, heating limit).
- **Operating modes** via `select` entities (e.g., system operating mode, circuit mode, room mode).
- **BMS temperature requests** via `switch` entities (cyclic writing of BMS registers is handled automatically by the integration).

---

## set_system_mode

Sets the operating mode of the heat pump.

**Service:** `idm_heatpump.set_system_mode`

**Target:** Entity of the integration

| Field | Type | Description |
|-------|------|-------------|
| `mode` | select | System operating mode |

**Available modes:**
- `Standby`
- `Auto`
- `Away`
- `Holiday`
- `DHW Only`
- `Heating/Cooling Only`

**Example:**
```yaml
service: idm_heatpump.set_system_mode
target:
  entity_id: sensor.idm_navigator_system_mode
data:
  mode: "Holiday"
```

## set_controller_clock

Sets the Navigator controller clock to a given time (default: the current
Home Assistant time) through the local web interface. There is no Modbus
register for the clock, so this works on both web variants — the Navigator 10
WebSocket and the Navigator 2.0 web interface. A use case is keeping the
controller clock in sync so time programs stay correct.

**Service:** `idm_heatpump.set_controller_clock`

| Field | Required | Description |
|---|---|---|
| `datetime` | no | The time to set (ISO format), in Home Assistant's local time zone. Omit for the current Home Assistant time. |
| `entity_id` / `entry_id` | no | Targeting, like every other service. |

```yaml
service: idm_heatpump.set_controller_clock
data:
  datetime: "2026-09-29 12:30:00"
```

A value without a zone is read as Home Assistant local time, and a value with
an offset is converted to local time before it is sent; in both cases the
controller receives the local wall time. Up to 0.28.3 the value went out
exactly as written, so an offset-bearing timestamp could set the clock to
another zone's wall time.

The service requires an active web supplement; without one it declines with
a validation error instead of touching anything.

## acknowledge_errors

Acknowledges/clears active error messages on the heat pump.

**Service:** `idm_heatpump.acknowledge_errors`

**Target:** Device of the integration

**Example:**
```yaml
service: idm_heatpump.acknowledge_errors
target:
  device_id: abc123def456
```

## set_external_climate

For both `set_external_climate` and `set_external_power`, the integration checks
all values and local write intervals before the first write. A local block
prevents the whole batch. Supply fresh measurements on the next call.
A connection failure during transmission can still leave some registers updated.

Writes an external room temperature and optionally relative humidity to the IDM GLT/BMS registers without requiring raw Modbus addresses. The service uses the known register definitions from `idm-heatpump-api`, so model availability, datatype and write-safety checks stay active.

**Service:** `idm_heatpump.set_external_climate`

**Target:** Entity of the integration, or provide `entry_id` when multiple IDM entries are loaded

| Field | Type | Description |
|-------|------|-------------|
| `heating_circuit` | select | Heating circuit `A`–`G` for the external room temperature |
| `room_temperature` | number | External room temperature in °C (`-20`…`60`) |
| `humidity` | number | Optional external relative humidity in % (`0`…`100`) |

**Example:**
```yaml
action: idm_heatpump.set_external_climate
data:
  heating_circuit: A
  room_temperature: 23.1
  humidity: 58.4
```

**Cyclic automation example:**
```yaml
alias: Forward living room climate to IDM
trigger:
  - platform: time_pattern
    minutes: "/5"
  - platform: state
    entity_id:
      - sensor.living_room_temperature
      - sensor.living_room_humidity
action:
  - action: idm_heatpump.set_external_climate
    target:
      entity_id: sensor.idm_navigator_system_mode
    data:
      heating_circuit: A
      room_temperature: "{{ states('sensor.living_room_temperature') | float }}"
      humidity: "{{ states('sensor.living_room_humidity') | float }}"
```

## set_external_power

Writes external PV, consumption, battery and electric-heater measurements to
the known IDM GLT/BMS input registers. The action addresses the library
registers directly, so it does not depend on the corresponding `number`
entities being enabled or currently having a state.

**Service:** `idm_heatpump.set_external_power`

**Target:** Entity of the integration, or provide `entry_id` when multiple IDM entries are loaded

| Field | Type | Description |
|-------|------|-------------|
| `pv_surplus` | number | Optional current PV surplus in kW |
| `pv_production` | number | Optional current PV production in kW |
| `house_consumption` | number | Optional current house consumption in kW |
| `battery_discharge` | number | Optional current battery discharge power in kW |
| `battery_soc` | integer | Optional battery state of charge (`0`…`100` %) |
| `electric_heater_power` | number | Optional electric-heater power in kW |

Every measurement field is optional, but each call must contain at least one
measurement. For example, an energy manager that only knows three values can
send just those values:

```yaml
action: idm_heatpump.set_external_power
data:
  pv_surplus: 1.537
  pv_production: 1.686
  house_consumption: 0.386
```

### Validation and API range metadata

The integration's API 0.9.1 contract fixture currently records the following
range metadata:

| Register | API `min_val` | API `max_val` | Integration validation |
|----------|---------------|---------------|------------------------|
| `pv_surplus` | not set | not set | finite number |
| `pv_production` | not set | not set | finite number |
| `house_consumption` | not set | not set | finite number |
| `battery_discharge` | not set | not set | finite number |
| `battery_soc` | not set | not set | whole number `0`…`100` |
| `electric_heater_power` | not set | not set | finite number |

The valid physical range of the five power measurements can depend on the
connected energy manager and on whether the installation uses a signed value
to describe the direction of energy flow. The integration therefore does not
invent universal limits for those fields; it rejects non-numeric, NaN and
infinite values and applies library limits automatically if a future tested API
release supplies them.

The table was rechecked against the published
`idm-heatpump-api[web]==2.29.1` artifact. Those GLT power registers still do not
declare universal minimum or maximum values; the integration therefore keeps
the finite-number validation described above.

`battery_soc` is a signed INT16 register whose documented valid input is a
whole percentage from `0` to `100`; `-1` is its unavailable sentinel. The
action enforces `0`…`100` explicitly rather than accepting the sentinel as an
external input. See [Modbus Registers](Modbus-Register#pv-energy-management-datatype-reference)
for the register datatypes.

### Multiple values and partial failures

The action validates **all** supplied values and verifies that all requested
registers are available and writable before the first Modbus write. A
validation or unsupported-register error therefore writes nothing.

The subsequent device writes are separate Modbus operations and are not an
atomic transaction. If the connection fails after one or more successful
writes, earlier values may already have reached the heat pump while later
values have not. Home Assistant reports the write failure; the caller should
retry the complete current measurement set on its next update. This action is
intended for cyclic live measurements, not one-time transactional changes.

## write_register

Writes a value directly to a Modbus register (advanced).

**Service:** `idm_heatpump.write_register`

**Target:** Device of the integration

| Field | Type | Description |
|-------|------|-------------|
| `address` | number | Modbus register address (0–10000) |
| `value` | text | Value to write |
| `datatype` | select | `uint16` (default), `int16`, `float`, `uchar` or `bool` |
| `acknowledge_risk` | constant | Must be set to `true` |

> **WARNING:** Direct register writing can damage your heat pump. Only use this service if you know exactly what you are doing. The integration validates numeric conversion and encoding, but a custom address has no known range, enum, EEPROM or semantic metadata.

**Example:**
```yaml
service: idm_heatpump.write_register
target:
  device_id: abc123def456
data:
  address: 1005
  value: "1"
  datatype: uchar
  acknowledge_risk: true
```

## start_dhw_boost

Starts a time-limited DHW quick charge. The integration raises the DHW
setpoint to the requested target and triggers the charge; when the boost ends
(target reached, timeout or cancel) the exact previous setpoint — and mode,
where it was changed — is restored.

For one charge at the configured temperatures, call `switch.turn_on` once on **One-time hot water demand** (register 1713, where available). This leaves the DHW setpoint, charge thresholds and system mode untouched. The controller decides when to charge. The switch shows the current request input.

**Service:** `idm_heatpump.start_dhw_boost`

When multiple heat pumps are configured, select one with `data.entry_id`.

| Field | Type | Description |
|-------|------|-------------|
| `target_temperature` | number | Temporary DHW target in °C (35–65). Default 60. |
| `timeout_minutes` | number | Maximum runtime in minutes (5–240) before automatic restoration. Default 60. |
| `entry_id` | string | Required only when multiple IDM heat pumps are loaded. |

**Example:**
```yaml
service: idm_heatpump.start_dhw_boost
data:
  target_temperature: 60
  timeout_minutes: 90
```

How the charge is triggered depends on the controller:

- **Navigator 2.0 / 10 / Pro:** the boost requests a charge through GLT register
  1713 (`demand_onetime_dhw`, KNX object 383) unless the request is already on
  and never touches the system mode — a controller in Automatic stays in Automatic. The controller may pause
  the heating circuit pump during the charge. This mirrors the native iDM app (issue #719: the
  previous hot-water-only mode switch stopped heating without starting a
  charge on a Navigator 10). On the reference Navigator 10 the command was
  read back as active in two five-minute tests, but no charge started. The
  original setpoint was restored and Automatic stayed selected. Verify that
  your controller actually starts a charge before relying on this action.
- **Navigator 1.x:** Use the separate priority-charge button (coil 3003). The current 1.x map does not support the timed boost. If a Navigator 10 reports its one-time input as unavailable, the integration declines the start.
- **Automatic PV boost:** raises the setpoint and issues the one-time demand where register 1713 is available. It preserves the system mode.

The boost is restart-safe: if Home Assistant restarts during a boost, the
snapshot (previous setpoint and mode) is restored from persistent storage.

## cancel_dhw_boost

Cancels an active DHW boost and restores the previous DHW setpoint — and the
previous system mode where the boost had changed it.

Press Cancel once. If the write interval is still active, the boost stays pending and the integration retries on coordinator updates. The first update that can write the previous setpoint restores it. With debug logging enabled, the integration records the wait and the successful write of the previous setpoint. Check the setpoint on the Navigator for independent confirmation. On manual cancellation the integration also withdraws the one-time request if it observed the input off before the boost, asserted it, and still reads it as on. A request that was already on or has since cleared is left to the controller. Scheduled hot water and the end of an accepted charge remain under Navigator control.

**Service:** `idm_heatpump.cancel_dhw_boost`

When multiple heat pumps are configured, select one with `data.entry_id`.

**Example:**
```yaml
service: idm_heatpump.cancel_dhw_boost
```

## generate_dashboard

Returns a ready-to-use Lovelace dashboard for **your** plant, composed from
the live entity registry (your entity IDs, your active heating circuits, user
renames included): an overview view, per-circuit thermostat cards, a hot-water
view with the boost buttons, the persistent energy totals and a diagnostics
view. Read-only: Home Assistant has no API through which an integration could
create or edit dashboards, so nothing is changed for you — you register or
copy the result yourself.

Since Home Assistant 2027.1 the overview view starts with a markdown card
**Energy flow**: a Mermaid diagram (outdoor → heat pump → hot water and each
heating circuit with a flow sensor) whose nodes show the live temperatures,
power and COP through templates. On an older Home Assistant the card shows the
diagram source as text; remove it there. Nodes appear only for entities that
exist.

**Service:** `idm_heatpump.generate_dashboard`

**Fields:**

| Field | Required | Description |
|-------|----------|-------------|
| `entry_id` | yes | The IDM integration entry to compose the dashboard for. |
| `include_flow_card` | no | Include a pre-mapped `custom:heatpump-flow-card` section in the overview view. Requires the companion Heatpump Flow Card installed via HACS; without it the card would render as an unknown custom card. |

The optional Flow Card uses the companion card's `heatpump` and `dhw`
sections with the selected entry's exact registered entity IDs. It starts as
a simple read-only schematic without guessed heating circuits, buffer or PV
production. Use the card editor to select the actual hydraulic layout and
circuit types. A PV-surplus sensor is not PV generation. If an older export
contains a flat `entities:` mapping on this custom card, regenerate the
dashboard and replace only that card (preserve your own edits). Existing
dashboards are never modified automatically.

**Example (Developer Tools → Actions):**

Run the action and copy the `dashboard_yaml` from the response. To use it as
its own dashboard, save it as `lovelace/idm-heatpump.yaml` in your config
directory and add the snippet the response begins with to
`configuration.yaml`:

```yaml
lovelace:
  mode: yaml
  dashboards:
    idm-lovelace:
      mode: yaml
      title: IDM Heatpump
      file: lovelace/idm-heatpump.yaml
```

Cards and views that reference entities your plant does not have are omitted
automatically; if the entry has no entities yet (first poll pending), the
service says so instead of returning an empty dashboard.

## reset_maintenance

Starts the **maintenance interval** (from 0.48.0-b1) again from the controller's
current run-hour reading. Set `maintenance_interval_hours` under
*Advice & AI → Health & cycling* (0 keeps the reminder off); the sensor
*Maintenance hours remaining* (`maintenance_hours_remaining`) counts down
once you record a reference with this service. Start tracking from a fresh
reading; after maintenance, call this service or the issue's fix flow.
The preferred counter at reset is stage-1 compressor runtime (Web), or the
heat-source pump's operating hours (Modbus) if Web is unavailable. These
are different quantities: the reference stays bound to its chosen counter
in Home Assistant. Missing/stale readings, a different source or a counter
below the baseline yield unknown, not a new interval. A missing reading
cannot clear a due reminder or replace the reference. For a changed or
reset counter, explicitly start a new interval from a current reading.
The local reference is removed on explicit integration-entry deletion.

**Service:** `idm_heatpump.reset_maintenance`

| Field | Required | Description |
|---|---|---|
| `entry_id` | yes | The IDM integration entry whose interval starts again. |

```yaml
action: idm_heatpump.reset_maintenance
data:
  entry_id: YOUR_ENTRY_ID
response_variable: reset
```

The response carries `counter`, `baseline_hours`, `interval_hours` and
`last_reset`; `write_actions` is always `False`.

## export_heatpump_monitor

**Action:** `idm_heatpump.export_heatpump_monitor`

Returns a standardized JSON snapshot compatible with
[OpenEnergyMonitor](https://docs.openenergymonitor.org) /
[HeatpumpMonitor.org](https://heatpumpmonitor.org): flow, return, outside,
heat-source and hot-water temperatures, electrical and thermal power, COP,
Carnot efficiency and the cumulative energy totals, timestamped. Read-only:
the action only answers with a response, nothing is written to the heat pump
and no entity is created.

| Field | Required | Description |
|-------|----------|-------------|
| `entry_id` | yes | The IDM heat pump entry to export. |

```yaml
action: idm_heatpump.export_heatpump_monitor
data:
  entry_id: YOUR_ENTRY_ID
```

## generate_plant_report

Returns a read-only summary of the locally observed energy, COP, cost, CO₂ and
operating analysis as structured data plus Markdown. It aggregates the
persistent `EnergyStatistics` and the restart-safe `OperationAnalysis`, so it
covers the observation period since those trackers were enabled — it is **not**
a calendar year and never writes to the heat pump.

**Service:** `idm_heatpump.generate_plant_report`

| Field | Required | Description |
|---|---|---|
| `entry_id` | yes | The IDM integration entry to summarize. |

```yaml
action: idm_heatpump.generate_plant_report
data:
  entry_id: YOUR_ENTRY_ID
response_variable: summary
```

The response carries `energy` (electrical/thermal kWh totals, per-domain COP,
estimated cost and CO₂), `operation` (compressor/defrost/alarm starts, average
cycle, operating shares) and a `report_markdown` rendering. `observation_scope`
is `since_trackers_enabled`; `write_actions` is always `False`.

## save_setpoint_snapshot

Stores the currently confirmed writable setpoints as the reference of the
**configuration guard** (from 0.48.0-b1): heating curves, room and flow
setpoints, modes, limits and switches. From then on the enum sensor
*Setpoint deviation from snapshot* (`config_drift`) reads `ok` or `drift`, and
a repair issue names the registers that differ from the snapshot — an
installer, the controller menu, a firmware update or another integration
changed them. The fix flow *Accept current settings as reference* stores the
confirmed values again; restoring them yourself is your decision. A partial
or stale snapshot cannot replace the saved reference. Nothing is written to
the heat pump, and the snapshot stays in Home Assistant.

Not guarded: registers the integration fills itself (forwarded room,
humidity, storage and power values), the active DHW boost (also used by the
energy manager), and the configured exclusive comfort-schedule circuits.
Previously saved references for those still-mapped registers are carried
forward during a resave; their temporary targets are not accepted as a
reference. Pending control selections are not confirmed values. *Download
diagnostics* lists every setpoint with value, unit and range under
`setpoints`, together with the saved reference.

**Service:** `idm_heatpump.save_setpoint_snapshot`

| Field | Required | Description |
|---|---|---|
| `entry_id` | yes | The IDM integration entry whose setpoints become the reference. |

```yaml
action: idm_heatpump.save_setpoint_snapshot
data:
  entry_id: YOUR_ENTRY_ID
response_variable: snapshot
```

The response carries `saved` (total number of setpoints in the reference),
`retained` (previously saved, temporarily owned setpoints carried forward),
and `saved_at` (UTC).

## export_heatpump_monitor

Returns a standardized JSON snapshot of temperatures, thermal/electrical power,
COP, Carnot efficiency and cumulative energy totals compatible with
OpenEnergyMonitor / HeatpumpMonitor.org. Read-only; returns a response.

**Service:** `idm_heatpump.export_heatpump_monitor`

| Field | Required | Description |
|---|---|---|
| `entry_id` | yes | The IDM integration entry to export. |

## resend_knx_values

Republishes the KNX bridge's current values on the bus immediately, without
changing the heat pump. See [KNX Bridge](KNX-Bridge).

**Service:** `idm_heatpump.resend_knx_values`

**Target:** Entity or device of the integration

## export_knx_group_addresses

Returns the IDM KNX object table for this controller so it can be recreated
in ETS. Read-only: it calculates addresses and never sends anything on the
bus. See [KNX Bridge](KNX-Bridge) for the bridge itself.

**Service:** `idm_heatpump.export_knx_group_addresses`

**Target:** Entity or device of the integration

**Fields:**

| Field | Required | Description |
|-------|----------|-------------|
| `knx_base_address` | no | Base address the object numbers are added to. Defaults to the configured bridge address. |
| `knx_groups` | no | Limit the export to these catalogue groups. Defaults to the configured selection. |

**Example:**
```yaml
action: idm_heatpump.export_knx_group_addresses
target:
  entity_id: sensor.idm_heatpump_outdoor_temperature
data:
  knx_base_address: "8/0/0"
response_variable: knx_objects
```

**Response:**
```yaml
base_address: "8/0/0"
count: 187
objects:
  - object: 1
    group_address: "8/0/1"
    register: outdoor_temp
    dpt: "9.001"
    group: system
    writable: false
    unit: "°C"
```

## resend_knx_values

**Action:** `idm_heatpump.resend_knx_values`

Requires an enabled KNX bridge (experimental option). Queues every currently
known KNX object value for republishing onto the bus — useful after a KNX bus
reset or a gateway restart, when push buttons and visualisations ask for
values the bridge has not sent since startup. The bridge resends the values
it already holds; nothing is polled from the heat pump and nothing is written
to it. Diagnostic counterpart to the **Resend KNX values** button under the
device; see [KNX Bridge](KNX-Bridge).

**Target:** Entity or device of the integration

```yaml
action: idm_heatpump.resend_knx_values
target:
  entity_id: sensor.idm_heatpump_outdoor_temperature
```

## get_logged_history

Returns the controller's own logged history as a graph excerpt, read over
the local web interface of a Navigator 10. No SD card is needed. Read-only:
the service sends the `graph/detail` frame the vendor web interface uses for
its graph page and nothing else.

The window ends at the controller's *now*; `window` is its length. The
controller serves at most 1,000,000 seconds (about 11.6 days) however long a
window is asked for, and it decimates the window to roughly 100–120 points
per channel. The answer is therefore an excerpt of the 16-second raw log,
not the log itself. The point times follow the controller clock, which is
corrected in jumps after restarts. The controller clock shows plant local
time, so every time in the response is that wall time stamped with the
Home Assistant time zone (a point logged at 21:55 reads `21:55:00+01:00` in
winter), not UTC. Values are rounded to three decimals. The full
resolution is only on the SD card — see
[Raw log format](Navigator-Protocol-Analysis#raw-log-format-mal).

The answer contains the channels of the chosen graph template. The response
lists the other saved templates under `graphs`; `graph_id` picks one.
`channels` limits the answer to the listed channel numbers. The channel
numbers, names and units are the controller's graph catalog: the
`graph/traverse` frame is described in
[Logged history without the SD card](Navigator-Protocol-Analysis#logged-history-and-statistics-without-the-sd-card-live-verified-december-2026).

**Service:** `idm_heatpump.get_logged_history`

**Target:** Entity or device of the integration

**Fields:**

| Field | Required | Description |
|-------|----------|-------------|
| `window` | no | `40 min`, `2 h` (default), `30 h`, `4 d`, `8 d` or `max` — the longest window the controller serves. |
| `graph_id` | no | Id of a graph template saved on the controller, default `1`. |
| `channels` | no | Channel numbers to keep. Empty for every channel of the graph. |

The service answers only with a response: a script has to set
`response_variable`.

**Example:**
```yaml
action: idm_heatpump.get_logged_history
target:
  entity_id: sensor.idm_heatpump_outdoor_temperature
data:
  window: "8 d"
  channels: [1, 2]
response_variable: history
```

**Response:**
```yaml
graph:
  id: 1
  name: "System"
graphs:
  - id: 1
    name: "System"
  - id: 100
    name: "Leistung"
window: "8 d"
window_seconds: 691200
window_start: "2026-11-26T15:20:00+01:00"
window_end: "2026-12-04T16:40:00+01:00"
channels:
  - id: 1
    name: "T25x_AIN_TAUS"
    label: "Außentemperatur"
    type: "line"
    unit: "N2_GRAD"
    code: "B32"
    points:
      - time: "2026-11-26T15:23:55+01:00"
        value: 0.75
      - time: "2026-11-26T22:58:29+01:00"
        value: 0.89
```

A channel that the chosen graph does not plot is missing from the answer.
The times are plant local time (the controller clock) with the Home
Assistant time zone.
`window_start` and `window_end` are `null` when the controller sends no
navigation block.

## get_statistic_history

Returns the controller's statistic history as dated rows, read over the
local web interface of a Navigator 10. Read-only: the service sends the
`statistic/detail` frame and nothing else.

`period` `daily` answers 31 daily rows, `weekly` the weekly rows back to the
first week the controller recorded, oldest first in both cases. Hours and kWh
are rounded to two decimals.

**Service:** `idm_heatpump.get_statistic_history`

**Target:** Entity or device of the integration

**Fields:**

| Field | Required | Description |
|-------|----------|-------------|
| `block` | no | `runtime_heat_pump` (default), `runtime_bivalence`, `energy_management_heat_pump`, `energy_management_heating_element` or `heat_quantities`. |
| `period` | no | `daily` (default) or `weekly`. |

**Example:**
```yaml
action: idm_heatpump.get_statistic_history
target:
  entity_id: sensor.idm_heatpump_outdoor_temperature
data:
  block: heat_quantities
  period: weekly
response_variable: statistic
```

**Response:**
```yaml
block: "heat_quantities"
period: "weekly"
name: "N2_HEATQUANTITIES"
labels:
  heating: "N2_HEATING"
  priority: "N2_HOTWATER"
rows:
  - date: "2025-02-09"
    heating: 833.88
    priority: 8.57
  - date: "2026-12-04"
    heating: 134.84
    priority: 4.43
```

The energy-flow block is not offered because it nests its values by origin
and usage group instead of listing them. A block the firmware does not serve
answers with an error carrying the controller's note.

## generate_ai_report

**Action:** `idm_heatpump.generate_ai_report`

Requires an explicitly enabled AI adviser on the loaded entry. The integration
always generates a local measured-data report. If AI-selected highlights are on,
the chosen provider ranks report topics within its consent, timeout and request
budget. It never writes plant settings. The response contains the report,
timestamp and input facts. Concurrent requests and requests within the
sixty-second cooldown are rejected. See [AI adviser](Experimental-AI-Adviser).

| Field | Required | Description |
|-------|----------|-------------|
| `entry_id` | yes | Loaded IDM entry with the AI adviser enabled |
| `report_type` | no | `daily` (default), `weekly`, `health` or `efficiency` |

```yaml
action: idm_heatpump.generate_ai_report
data:
  entry_id: YOUR_ENTRY_ID
  report_type: daily
response_variable: plant_report
```

## export_ai_dashboard

**Action:** `idm_heatpump.export_ai_dashboard`

Requires `entry_id`, an enabled AI adviser and its registered report sensor.
Returns structured Lovelace data under `dashboard`, using current registry IDs
including renamed entities. Copy the returned configuration into your own
dashboard. Existing dashboards are never changed.

## snooze_anomaly

**Action:** `idm_heatpump.snooze_anomaly`

Requires an active Predictive Advisor. Temporarily excludes one anomaly reason
from recommendations and the health score; it does not repair a fault, silence
controller alarms or change plant settings. See [Predictive Advisor](Predictive-Advisor).

| Field | Required | Description |
|-------|----------|-------------|
| `entry_id` | yes | Loaded IDM entry with Predictive Advisor |
| `reason` | yes | One of the reason codes below |
| `days` | no | 1–365 days, default 7 |

Supported reasons: `heat_circle_flow_below_baseline`, `spread_above_baseline`,
`compressor_starts_above_baseline`, `dhw_charge_time_above_baseline`,
`cooling_surface_below_dew_point` (since v0.47.0).

```yaml
action: idm_heatpump.snooze_anomaly
data:
  entry_id: YOUR_ENTRY_ID
  reason: compressor_starts_above_baseline
  days: 7
```

## unsnooze_anomaly

**Action:** `idm_heatpump.unsnooze_anomaly`

Requires `entry_id` and `reason` from the list above. Cancels that reason's
snooze early so it can be evaluated again. Requires an active Predictive Advisor.

## send_telemetry

**Action:** `idm_heatpump.send_telemetry`

Requires `entry_id` and existing plant-telemetry consent. Refusal returns
`accepted: false`, `status: consent_required` without sending. An enabled
collector retains persisted report-ID deduplication and a one-minute cooldown;
sending again within that cooldown raises a validation error stating the
remaining wait instead of silently returning `not_sent`. A manual report
reserves the next randomized daily slot. The response reports
`accepted` and the real `status` of that submission: `accepted`, `rejected`,
`unavailable`, or `not_sent` when nothing was sent. The local
**Telemetry report status** diagnostic sensor shows delivery outcomes
continuously. See [data scope and withdrawal](Telemetry).

```yaml
action: idm_heatpump.send_telemetry
data:
  entry_id: YOUR_ENTRY_ID
response_variable: submission
```

## check_firmware

**Action:** `idm_heatpump.check_firmware`

Requires `entry_id` and separate firmware-query consent. It works without
telemetry or a myIDM ID. Without consent, returns `status: consent_required`
without a catalog request. With consent, refreshes the observation result and
returns its `status` together with `check`: `completed` when this call produced
a validated answer, `unavailable` when the catalog could not be reached or its
answer was not usable, and `in_progress` while another check is still running;
in the last two cases the previous observation stays. A match is an unconfirmed
community observation, never
an official update offer; this action does not install firmware.
See [firmware orientation](Telemetry#firmware-orientation).

## Automation Examples (Writing Values)

The following examples show how to write values through automations.

### Change a regular entity (recommended method)
If you want to adjust a target temperature, for example, use the standard service `number.set_value`:
```yaml
action:
  - service: number.set_value
    target:
      entity_id: number.idm_navigator_dhw_setpoint
    data:
      value: "50"
```

Or to adjust a mode (`select.select_option`):
```yaml
action:
  - service: select.select_option
    target:
      entity_id: select.idm_navigator_circuit_a_mode
    data:
      option: "Eco"
```

### Direct Modbus write access (write_register)
To write to any register (here register 1005 for the operating mode) via an automation, use the `idm_heatpump.write_register` service:
```yaml
action:
  - service: idm_heatpump.write_register
    target:
      device_id: abc123def456
    data:
      address: 1005
      value: "1"
      datatype: uchar
      acknowledge_risk: true
```
*The datatype is mandatory whenever the register is not an unsigned 16-bit integer. Non-numeric values and values that cannot be represented by the selected datatype are rejected before network I/O.*

### Heat pump standby when away

```yaml
automation:
  - alias: "Heat pump standby when away"
    trigger:
      - platform: state
        entity_id: input_boolean.home
        to: "off"
    action:
      - service: idm_heatpump.set_system_mode
        target:
          entity_id: sensor.idm_navigator_system_mode
        data:
          mode: "Away"
```

### Heat pump holiday mode

```yaml
automation:
  - alias: "Heat pump holiday mode"
    trigger:
      - platform: state
        entity_id: input_boolean.holiday
        to: "on"
    action:
      - service: idm_heatpump.set_system_mode
        target:
          entity_id: sensor.idm_navigator_system_mode
        data:
          mode: "Holiday"
```

### Auto-acknowledge errors (use with caution!)

```yaml
automation:
  - alias: "Acknowledge errors"
    trigger:
      - platform: state
        entity_id: binary_sensor.idm_navigator_error_active
        to: "on"
        for:
          minutes: 5
    action:
      - service: idm_heatpump.acknowledge_errors
        target:
          device_id: abc123def456
```

## Experimental AI adviser

The optional, read-only adviser creates daily and weekly reports, plant checks
and efficiency reviews. Local measured-data reports without model calls are the
default. AI-selected report topics and next checks through Ollama, an HA AI Task entity or a
separately consented cloud provider can be enabled additionally. Reports never
control the plant. See [setup, actions, data coverage and limits](Experimental-AI-Adviser).
