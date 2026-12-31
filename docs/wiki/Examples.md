# Example Automations

Here you'll find practical examples for using the IDM Heatpump integration, especially how to write values via automations.

---

## Writing Values via Automation (Overview)

In Home Assistant, writable values of the heat pump are represented as **entities**. To change these values in automations, you don't use `idm_heatpump.write_register`, but the standard Home Assistant services:

- For temperatures, heating curves, or setpoints (type `number`): service `number.set_value`
- For operating modes (type `select`): service `select.select_option`
- For switches (type `switch`): service `switch.turn_on` or `switch.turn_off`

For `climate.set_temperature`, wait until a heating-circuit profile change
has completed before choosing a new target. If a sequence must explicitly
edit a stored Eco or Normal setting, use the corresponding number entity.

**Alternative (advanced):** If a register doesn't exist as an entity, you can use the `idm_heatpump.write_register` service (see [Services Reference](Services)).

Here are some concrete use cases:

---

## Auto-activate holiday mode

Switches the heat pump to holiday mode when you leave the house:

```yaml
automation:
  - alias: "Heat pump: Holiday mode when away"
    trigger:
      - platform: state
        entity_id: person.me
        to: "not_home"
        for:
          hours: 2
    action:
      - service: idm_heatpump.set_system_mode
        data:
          mode: "holiday"
```

---

## Normal operation on return

```yaml
automation:
  - alias: "Heat pump: Auto mode on return"
    trigger:
      - platform: state
        entity_id: person.me
        to: "home"
    action:
      - service: idm_heatpump.set_system_mode
        data:
          mode: "automatic"
```

---

## Plant events and device triggers

The integration fires `idm_heatpump_event` when a compressor starts or stops, a defrost starts or ends, the operating mode changes, the collective fault is raised or cleared, or the controller reports a new internal message. The first poll after a reload never fires an event. After failed polls, the next successful poll reports the changes since the last complete snapshot.

<figure><a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/plant-events-en.png"><img src="../images/plant-events-en.png" alt="Automation editor with the Compressor started device trigger in the When area" width="900" loading="lazy"></a><figcaption><strong>Compressor started as a device trigger</strong> The automation editor offers the plant's triggers for its device in the When area; the example values come from a demo plant.</figcaption></figure>

`compressor_started` fires when a compressor that was off is running now; on a cascade plant staging a compressor out is no start. `compressors_on` lists every compressor that is running now (empty after a stop). A compressor that was not initialized reads as absent and never counts. A compressor restart inside a defrost belongs to the defrost event and is no compressor start.

Operating-mode events exist only for the single documented values of register 1090 (`standby`, `heating`, `cooling`, `dhw`, `defrost`); undocumented values and combinations fire no mode event.

| `type` | Payload |
|---|---|
| `compressor_started` | `compressors_on` — the compressors that run now |
| `compressor_stopped` | `compressors_on` — empty |
| `defrost_started`, `defrost_ended` | none |
| `operating_mode_changed` | `previous_mode`, `mode` — `standby`, `heating`, `cooling`, `dhw`, `defrost` |
| `fault_raised`, `fault_cleared` | none |
| `internal_message_changed` | `message_code`, `message_text`, plus `warning` and the vendor texts where shipped |

The defrost bit in register 1090 also triggers events in combined modes. The transition 1 → 9 starts defrost and 9 → 1 ends it. A named mode change requires two recognized modes.

Every payload also carries the `device_id` of the entry's main device.

The same device offers the three **advisor** triggers (since v0.47.0): `advisor_anomaly`
(a finding was issued or changed), `advisor_health` and `advisor_efficiency` (the named
score fell below 60, or recovered to 70 or more with `active: false`). They subscribe to
their own events (`idm_advisor_anomaly`, `idm_advisor_health_warning`,
`idm_advisor_efficiency_warning`) and need the Predictive Advisor; see
[Predictive Advisor](Predictive-Advisor).

Event trigger:

```yaml
automation:
  - trigger:
      - platform: event
        event_type: idm_heatpump_event
        event_data:
          type: defrost_started
    action:
      - service: notify.notify
        data:
          message: "Defrost started"
```

Device trigger: an automation attached to it reads the event's values under
`trigger.event.data` — `trigger.event.data.type` and `trigger.event.data.device_id`
are always present, plus the payload of the event type
(`trigger.event.data.compressors_on`, `trigger.event.data.previous_mode` and
`trigger.event.data.mode`, `trigger.event.data.message_code` and
`trigger.event.data.message_text`):

```yaml
automation:
  - trigger:
      - platform: device
        domain: idm_heatpump
        device_id: REPLACE_WITH_YOUR_DEVICE_ID
        type: operating_mode_changed
    action:
      - service: notify.notify
        data:
          message: >-
            {{ trigger.event.data.previous_mode }} changed to {{ trigger.event.data.mode }}
```

---

## Fault notification

Sends a push notification when a fault occurs:

```yaml
automation:
  - alias: "Heat pump: Fault notification"
    trigger:
      - platform: state
        entity_id: binary_sensor.idm_heatpump_fault
        to: "on"
    action:
      - service: notify.mobile_app
        data:
          title: "⚠️ Heat Pump Fault"
          message: >
            IDM fault active. Error code: {{ states('sensor.idm_heatpump_error_code') }}
```

---

## Forward energy-management measurements through the GLT service

The `set_external_power` action forwards any available subset of PV, house and
battery measurements without depending on generated `number` entities. The
integration keeps datatype, register-availability and write-safety checks in
the write path. Replace the example sensor IDs with your actual IDs. Do not run
this automation if an inverter, E3DC, Smartfox or another controller already
writes the same registers.

```yaml
automation:
  - alias: "Heat pump: Forward external power measurements"
    mode: restart
    trigger:
      - platform: state
        entity_id: sensor.house_pv_surplus_kw
    action:
      - action: idm_heatpump.set_external_power
        data:
          pv_surplus: "{{ states('sensor.house_pv_surplus_kw') }}"
          pv_production: "{{ states('sensor.house_pv_production_kw') }}"
          house_consumption: "{{ states('sensor.house_consumption_kw') }}"
```

Invalid, unavailable, NaN or infinite inputs are rejected by the action. If a
source sensor can be unavailable independently, either omit that field in a
separate call or build the action data dynamically rather than replacing it
with zero. Multiple fields are validated before writing, but their individual
Modbus writes are not atomic; the next cyclic update should resend the complete
current set after a connection failure. See [Services Reference](Services#set-external-power).

Thresholds at which a heat pump starts, stops or modulates depend on the exact
model, firmware, temperatures and controller configuration. A fixed 2–3 kW
threshold is therefore not a universal default.

---

## Request DHW charging with explicit safety stops

For a temporary external request, prefer the generated switch for register
1712 over repeatedly changing an EEPROM-backed DHW setpoint. The thresholds
below are examples only and must be agreed with the installer for the actual
hydraulic system.

```yaml
automation:
  - alias: "Heat pump: Start DHW request from PV"
    trigger:
      - platform: numeric_state
        entity_id: sensor.house_pv_surplus_kw
        above: 3.0
        for:
          minutes: 10
    condition:
      - condition: numeric_state
        entity_id: sensor.idm_heatpump_dhw_temp_bottom
        below: 50
    action:
      - service: switch.turn_on
        target:
          entity_id: switch.idm_heatpump_demand_dhw_charging

  - alias: "Heat pump: Stop external DHW request"
    mode: restart
    trigger:
      - platform: numeric_state
        entity_id: sensor.idm_heatpump_dhw_temp_bottom
        above: 54
      - platform: numeric_state
        entity_id: sensor.house_pv_surplus_kw
        below: 0.5
        for:
          minutes: 10
      - platform: state
        entity_id: switch.idm_heatpump_demand_dhw_charging
        to: "on"
        for:
          minutes: 60
    action:
      - service: switch.turn_off
        target:
          entity_id: switch.idm_heatpump_demand_dhw_charging
```

External requests should always have temperature, low-surplus and maximum-time
stop paths. Verify the behavior with the Navigator GLT Monitor before leaving
the automation unattended.

---

## PV surplus operation as a state (forecast helper)

The derived diagnostic **PV-Überschussbetrieb**
(`binary_sensor.<device>_pv_uberschussbetrieb`; see *Entities → PV / Energy
Management → PV surplus operation*) is `on` while surplus is signalled to the
controller *and* the heat pump is drawing electrical power. It replaces
hand-written template logic that combines PV and grid sensors, e.g. for
energy-forecast helpers:

```yaml
template:
  - sensor:
      - name: "Heat pump PV surplus consumption"
        unit_of_measurement: "kW"
        state: >-
          {% if is_state('binary_sensor.idm_heatpump_pv_uberschussbetrieb', 'on') %}
            {{ states('sensor.idm_heatpump_power_consumption_hp') | float(0) }}
          {% else %}
            0
          {% endif %}
```

On installations where `pv_surplus` is measured behind the heat pump feeder and
collapses toward zero while charging, feed the SG-Ready *Supergreen* signal
into the heat pump (or rely on the `smart_grid_status` source the diagnostic
already evaluates) instead of the shrinking surplus value.

---

## EEPROM-backed DHW setpoint boost (use sparingly)

This alternative changes a persistent setpoint. It is suitable only for
occasional mode changes, not rapid tracking of fluctuating PV power:

```yaml
automation:
  - alias: "Heat pump: DHW boost on PV surplus"
    trigger:
      - platform: numeric_state
        entity_id: sensor.idm_heatpump_pv_surplus
        above: 2.0
        for:
          minutes: 15
    action:
      - service: number.set_value
        target:
          entity_id: number.idm_heatpump_dhw_setpoint
        data:
          value: 60
  - alias: "Heat pump: End DHW boost"
    trigger:
      - platform: numeric_state
        entity_id: sensor.idm_heatpump_pv_surplus
        below: 0.5
        for:
          minutes: 10
    action:
      - service: number.set_value
        target:
          entity_id: number.idm_heatpump_dhw_setpoint
        data:
          value: 48
```

---

## Heating circuit mode by schedule

Switches heating circuit A daily on a schedule:

```yaml
automation:
  - alias: "Heat pump: Circuit A – Schedule"
    trigger:
      - platform: time
        at: "22:00:00"
    action:
      - service: select.select_option
        target:
          entity_id: select.idm_heatpump_circuit_a_mode
        data:
          option: "Eco"
  - alias: "Heat pump: Circuit A – Normal operation"
    trigger:
      - platform: time
        at: "06:00:00"
    action:
      - service: select.select_option
        target:
          entity_id: select.idm_heatpump_circuit_a_mode
        data:
          option: "Normal"
```

---

## Energy Dashboard

Use native IDM energy sensors when your device exposes them with stable values. Where the device only exposes power, use Home Assistant helpers to integrate power over time instead of treating a power sensor as a native energy meter.

```yaml
# Daily heating energy (in configuration.yaml or helpers)
sensor:
  - platform: integration
    source: sensor.idm_heatpump_current_heating_power
    name: Calculated heating energy
    unit_prefix: k
    round: 2
```

### Heat tab and fixed costs (Home Assistant 2027.1)

Home Assistant 2027.1 gives the Energy dashboard a **Heat** tab, so the heat of
a heat pump no longer has to be entered as gas. Under **Settings → Dashboards
→ Energy → Heat**, add the integration's *Heat pump thermal energy total*
(`energy_thermal_total`, kWh) as a heat source and pick your heat price. The
tab shows the heat used and what it cost, next to electricity, gas and water.
**Fixed costs** (standing charges, network fees) can be added there for
electricity, gas, water and heat, per day, month or year. If you used the gas
workaround before, Home Assistant asks you once whether a gas source measured
in kWh is really heat and moves it, including its history.

For dashboard cards, prefer sensors with `kWh` and `total_increasing` semantics. If a model does not expose a reliable total energy register, create an HA integration helper and name it clearly as a calculated value.

---

## Smart Grid Control

Reacts to the heat pump's Smart Grid status:

```yaml
automation:
  - alias: "SmartGrid: Read heat pump status"
    trigger:
      - platform: state
        entity_id: sensor.idm_heatpump_smart_grid_status
    action:
      - service: notify.persistent_notification
        data:
          title: "Smart Grid Status"
          message: "Current Smart Grid status: {{ states('sensor.idm_heatpump_smart_grid_status') }}"
```

---

## Temporary Load Limitation

The heat pump's own power limit is not a Home Assistant number to set: the
integration reserves register 4108 (`power_limit_hp`) for its experimental
leased bridge path, and every manual write to it — a `number.set_value` call
included — is refused with a translated error. There is no
`binary_sensor.grid_limit_active` either; the utility lock is read through
`evu_lock` and the SG-Ready level through `smart_grid_status`.

What you can automate without writing anything is the observation: record how
often the utility lock engages while the plant is asked to run.

```yaml
automation:
  - alias: "Grid: record utility lock while heating"
    trigger:
      - platform: state
        entity_id: binary_sensor.idm_heatpump_web_ew_evu_lock_contact
        to: "on"
    action:
      - service: notify.persistent_notification
        data:
          title: "Utility lock engaged"
          message: "SG-Ready level: {{ states('sensor.idm_heatpump_smart_grid_status') }}"
```

Lowering the limit temporarily is the experimental leased bridge control —
opt-in, key-protected, read back after every write and released automatically
after five minutes without renewal. See
[Configuration → Control one power limit](Configuration#control-one-power-limit)
for the setup and the protocol, and
[Grid-operator control](Grid-Operator-Control) for the three mechanisms the
controller offers, their limits and how to guarantee that Home Assistant never
writes at all ([plant write protection](Configuration#plant-write-protection)).

---

## Acknowledge errors manually

Use the generated acknowledge button or, after checking the fault cause, run
the action against your actual IDM device:

```yaml
action: idm_heatpump.acknowledge_errors
target:
  device_id: YOUR_IDM_DEVICE_ID
```
