# Troubleshooting

The log filter masks the web PIN in the `auth_code` URL parameter even with mixed case, named placeholders and exception arguments. Check logs for other personal details before sharing.

## Smart features and beta upgrades

| Symptom | What to check |
|---------|---------------|
| The new feature pages are missing | Check the installed version in diagnostics. This guide describes 0.17.2-b6 beta. Downloading documentation or a ZIP does not update HA until the integration files are installed and HA is restarted. |
| Analytics, Health or Comfort entities are missing | Check Smart/Vanilla profile and each optional switch. With device hierarchy enabled, look in the corresponding feature group. Disabled optional features remove their registrations. |
| Energy or COP statistics stop | Both electrical and thermal power readings must be valid. Long gaps are excluded; counters do not estimate missing consumption. Beta 6 keeps needed power registers polled when raw entities are disabled. |
| PV charging does not start | Check Smart profile, the energy-manager switch, ownership confirmation, power units, surplus/SOC thresholds, an existing boost and the cooldown. A selected but unavailable surplus sensor blocks starting. |
| PV charging continues after surplus falls | Surplus gates starting, not continued operation. An active boost follows its target, timeout and restore rules. |
| Comfort runs at an unexpected time | Check HA's timezone, configured circuits and non-overlapping daily windows. Beta 6 uses HA's timezone; evaluation is approximately once a minute. |
| The previous room target was not restored | A manual change prevents restore when the current target differs from the last scheduled value. Check the current value and competing automations. |
| Health briefly reports low COP at startup | Inspect power, operating mode and subsequent samples. The current check is instantaneous and can flag the startup ramp. A transient flag alone is not a fault diagnosis. |
| Weather advice is unavailable | The selected weather entity must return usable hourly forecasts within the next six hours. The adviser cannot infer missing forecast data. |

For a support request, use **Download diagnostics** on the IDM integration.
It includes an installer report, runtime versions, polling failures and active
health checks with connection secrets redacted. See
[Smart Energy & Comfort](Smart-Energy-and-Comfort) for configuration examples.

## Seasonal health checks over the energy ledger

With the Smart profile's energy statistics active, the optional health monitor
adds four checks that read the day-by-day energy ledger. Each one stays
conservative: without a ledger, without enough recorded days or without enough
energy behind the comparison it stays `unknown` instead of guessing, and the
binary sensor's attributes show the numbers behind every verdict.

| Check | Turns on when | Evidence attributes |
|-------|---------------|---------------------|
| **Standby power risen** | The last week's mean standby power is at least 1.5× the previous month's median **and** at least 10 W above it — either alone is not enough. Each window needs at least five full standby days (a day with 4 h or more of standby counts). | `recent_power_w`, `reference_power_w`, `recent_days`, `reference_days`, window lengths |
| **Backup heater running on mild days** | On mild days (fully observed outdoor mean of at least 5 °C) of the last week the backup heater used 2 kWh or more in total. Below three mild days there is no verdict. Plants whose heater counter is not read stay silent. | `heater_kwh`, `mild_days`, thresholds |
| **Efficiency below the previous season** | This season's electricity, compared bin-by-bin against the previous season's kWh-per-kWh-of-heat at the same outdoor temperature, exceeds the expectation by 15 % or more. The verdict opens only with at least 14 compared days, 10 kWh of compared electricity and 10 kWh of previous-season heat; between 10 % and 15 % it stays undecided. | `drop_percent`, `compared_days`, `compared_electrical_kwh` |
| **Hot-water efficiency below last year** | The hot-water COP of the last 30 days is 15 % or more below the same calendar window one year earlier. Both windows need at least 10 kWh of hot-water electricity. | `current_cop`, `previous_cop`, `drop_percent`, `window_days` |

All four deduct their severity weight from the health score (15 points for the
season efficiency comparison, 10 points for the other three) and name
themselves in the score sensor's `top_issues`. They only observe — nothing is
written to the heat pump.

## Connection Problems

### Run the built-in connection test

Open **Settings → Devices & Services → IDM Heatpump → Reconfigure → Test
current connection**. This performs a read-only test using the saved settings:

1. Read a known IDM Modbus register with the configured slave ID.
2. If that fails, run a short DNS/TCP check to identify the network cause.
3. If a local web PIN exists, verify the Navigator web endpoint and PIN.

The test neither changes the config entry nor writes to the heat pump. Its
translated result identifies the failed stage, and submitting the result form
runs the test again. The same categorized reason is written to the log without
exposing the PIN.

### "Hostname could not be resolved"

- Check the spelling of the configured hostname
- Verify that Home Assistant can use the same local DNS/mDNS server as your browser
- Reconfigure with the fixed IP address of the heat pump to rule out DNS problems

### "Modbus TCP connection refused"

The target device actively rejected TCP. This is the strongest available
indication that **Modbus TCP is not enabled** or that the wrong port was used.

- On the Navigator/controller, open **Building management system
  (Gebäudeleittechnik) → Modbus TCP** and set it to **On / Ein**
- This menu sits at the controller's installer level: **ask your heating
  installer or iDM service to enable Modbus TCP** — the integration never
  unlocks it and provides no access code. Once your installer confirms the
  setting is on, continue below
- Use TCP port **502** unless the controller or proxy was configured differently
- Restart the Navigator/controller after enabling Modbus if the setting does not become active immediately
- If a proxy is used, confirm that it listens on the entered host and port

This setting must be enabled on the **heat pump/Navigator**, not on a PV
inverter. See [Enable Modbus TCP on the IDM heat pump](Installation-and-Setup#enable-modbus-tcp-on-the-idm-heat-pump)
for the complete checklist and official iDM references.

### "Modbus TCP connection timed out" or "endpoint is not reachable"

- Check the **IP address** of the IDM Navigator
- Verify that the controller is powered on
- Check whether a firewall, VLAN, subnet, or routing rule blocks port 502
- Ping the IP address: `ping <ip-of-navigator>`

Timeout means no answer arrived within five seconds. Unreachable means the
operating system reported a network/routing failure.

### Connection drops

- Check the network connection (LAN cable recommended)
- Increase the scan interval (e.g., to 30 seconds)
- Enable debug logging (see [Configuration](Configuration))
- The tmodbus-backed connection marks a dropped link as disconnected and
  reconnects on the next operation; the API retry/backoff policy remains in
  effect. If drops continue, check the stability of the local network or WiFi.

The integration uses Home Assistant's shared Modbus connection when its unit
API is available: `source: homeassistant.modbus`, `owns_socket: false`,
`supports_shared_connection: true`. If claiming it fails, diagnostics show
`source: modbus_connection.tmodbus`, `owns_socket: true` and
`supports_shared_connection: false` for the private fallback. Identify the
active path before investigating parallel clients. Other independent Modbus
clients can still add load to the controller.

When the connection recovers, registers that the device library stopped
reading after repeated error answers during the outage are read again. The log
says so once: `Reading 2 IDM register(s) again that the library had given up on
while the connection was down: ...`. Without that, their entities stayed
unavailable until the integration was reloaded.

### "Modbus gateway or proxy reported that the IDM controller did not respond"

The exception codes 0x0A (*Gateway Path Unavailable*) and 0x0B (*Gateway
Target Device Failed To Respond*) come from the gateway between Home Assistant
and the heat pump, never from the heat pump itself: the request reached no
device that could answer it. A proxy answers this way when it cannot reach its
target or when its own protective circuit breaker is open. ModBridge, for
example, opens the breaker after five consecutive failed requests and answers
every further request with 0x0B until its timeout has passed or the target
accepts connections again.

The integration treats such an answer as a connection outage, not as a
register problem:

- Short outages are retried quietly and the entities keep their last value;
  a longer one raises the usual connection repair issue and the entities
  become unavailable until the next successful poll.
- A write that meets this answer is reported as *not delivered* (*IDM register
  write connection failed*), not as a rejected register. Check the proxy, not
  the GLT access list.
- No register is skipped afterwards. Before 0.37.1 the library counted these
  answers against the registers of the first poll group and stopped reading
  them for the rest of the session, which made those entities flap between
  unavailable and a value with every scan.

Check the proxy's log for the cause. In ModBridge, `Forward error: failed
after ...` names what the target did (for example `connect: connection
refused`) and `Circuit breaker is OPEN` says when the proxy stopped forwarding.
Then check the route from the proxy to the Navigator.

### "No valid IDM register response"

- Check the **Slave ID** (default: 1)
- Confirm that Modbus access is enabled or released for external clients
- Check if other Modbus clients are accessing the same port simultaneously
- Restart the IDM Navigator after enabling Modbus

This message means the TCP endpoint was reached, but the setup probe did not
receive usable IDM register data. It is therefore different from a network or
firewall failure.

### Modbus is not available on the heat pump

Enter the local Navigator web PIN during setup. When authentication succeeds,
select `web_only` (or allow `auto` to fall back). Navigator 10/Pro exposes web
sensors and supported operating-mode, hot-water and heating-circuit controls,
including error acknowledgement and climate/water-heater cards. Navigator 2.0
HTTP remains read-only. Raw register writes and one-shot DHW boost require
Modbus; availability also depends on the controller's exposed web data. See
[Local Web Interface](Local-Web-Interface) for the model-specific limits.

### "Navigator web PIN rejected"

- In **Settings → Repairs**, the *Fix* button of the notice opens the PIN dialog
  directly: enter the current local network code there, or turn optional web
  data off
- Or open **Settings → Devices & Services → IDM Heatpump → Reconfigure → Change connection settings**
- At the Navigator display, verify **Settings → General settings → Network
  settings → Local network code** (German: **Einstellungen → Allgemeine
  Einstellungen → Netzwerkeinstellungen → Code lokales Netzwerk**)
- Enter that local network code in Home Assistant
- Do not use a cloud/app password or a two-factor authentication code
- An empty local network code or `0` disables the Navigator's local web access
- Clear the PIN if you intentionally want Modbus-only operation

The runtime repair notification and log identify authentication failures
separately from network failures. The repair action can verify a replacement
PIN or disable optional web data. The PIN itself is never logged.

After a protocol has worked once, normal runtime recovery intentionally retries
only that Navigator 2.0 or Navigator 10/Pro protocol. It closes a failed session
and rebuilds the same client instead of silently switching controller
generations. If the controller, firmware behavior or web endpoint has changed,
run **Reconfigure → Change connection settings** to perform fresh detection.

### "Navigator web interface could not be read"

- With direct Modbus access, the web host is normally the same heat pump IP
- With a Modbus proxy, enable the proxy option and enter the **original heat pump address** as web host
- Confirm that Home Assistant can reach the local Navigator web interface
- Clear the web PIN to continue with Modbus only

Web authentication and general web connection failures create separate repair
issues. Neither failure stops working Modbus polling.

### Only one Modbus client at a time

The Navigator's Modbus TCP server serves a single active connection. While
Home Assistant (or any other client) is connected, a second connection — a
probe script, a Modbus debugging tool, another integration — is not rejected
outright: it can read the base block, but optional blocks such as the
heat-sink sensors answer the not-present sentinel (`-1.0`) for it, and the
values it measures look "broken" while the primary client keeps receiving
live data. To test the API or probe registers directly on your own plant,
stop the integration first (disable the config entry or stop Home Assistant),
and reconnect it afterwards. Never run a second permanent client next to this
integration.

### Web-only mode exposes fewer entities than expected

This is intentional. Web-only mode loads only read-only sensors returned by the
local web interface. It has no Modbus polling, binary sensors, numbers, selects,
switches, register writes, system-mode action or error acknowledgement. Values
missing from the latest successful web snapshot remain unavailable.

## Entity Problems

### Missing entities

- Make sure the corresponding **heating circuits** and **zones** are enabled in the configuration
- An entity that Home Assistant shows as *restored* or "no longer provided" was created by an earlier integration version and is not provided anymore; its current counterpart, if it has one, lives under another entity ID. Delete the restored entity.
- Many unavailable entities are normal on a plant without optional modules: a simulated single-circuit Navigator 10 has 47 of 261
- Reconfigure the integration
- Restart Home Assistant

### Incorrect or absurd values (e.g., -3276.8°C)

- Record the entity/register name, displayed value, Navigator model and the time of the observation.
- Download diagnostics and include the installed integration/API versions and detected capabilities.
- If possible, state the value shown on the Navigator at the same time. A plausible but different value is as important as an obviously absurd number.
- Do not assume every `254`, `255` or `-1` is corrupt: these are valid unavailable sentinels only where the register metadata declares them.
- Report the case as a [bug](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md). Maintainers should compare the exact FC03/FC04 address/count and raw words in batch and individual reads before changing datatype or address metadata.

### "returned an invalid value during individual validation" in the log

The library logs this warning when a register answers a value its documentation does not describe: none of the listed states, or outside the documented range. It reads the register again on its own, leaves it out of that update and makes its entity unavailable; repeats are logged at debug level until the register reads a valid value again.

- Compare the value with the controller display and the [register map](Modbus-Register). An undocumented state is worth a [bug report](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md) with a diagnostics download.
- One case is settled: `smart_grid_status` (address 90) answering `255` while the utility lock program is enabled is the "no value" answer, not a fault. Since integration 0.44.5 with `idm-heatpump-api` 2.28.2 nothing is logged and the *Smart grid status* sensor is simply unavailable; see [Grid-operator control](Grid-Operator-Control#smart-grid-status-while-the-utility-lock-program-is-enabled).

### Compare values with the Navigator GLT Monitor

For difficult register or write problems, open the **GLT Monitor** on the
Navigator under the building-management/GLT area. Menu wording and access level
vary by controller and firmware; technician access may be required. The monitor
shows the values and communication seen by the controller and is therefore the
best on-device comparison point for Home Assistant diagnostics.

When reporting a discrepancy, capture at the same time:

- Navigator generation, firmware and heat-pump model
- Entity and library register name, address and datatype
- Home Assistant value and timestamp
- Navigator display value and GLT Monitor value
- Whether the value was read in a batch or individually
- Every system that can write the register, such as Home Assistant, an inverter,
  E3DC, Smartfox or another building-management controller

If a writable value alternates between two values, first disable every other
writer. A repeating change often means two automations or energy managers own
the same GLT register; it is not evidence that the datatype is wrong.

### PV not connected: message 20300 at zero production

A valid **0 W** reading and an **unavailable** source are different cases:

| Observation | Meaning and next step |
|---|---|
| Source reports valid 0 W; repeated writes succeed, but 20300 recurs | The controller may assess (near-)zero production as disconnected. Consider the default-off [PV zero-power workaround](Configuration#optional-workaround-for-pv-message-20300-at-zero-production). |
| Source is unavailable, unknown or invalid | Forwarding skips it. Restore the inverter/source connection; the workaround does not invent a measurement. Recheck sources after an HA restart, including sleeping inverters. |
| A number entity shows the requested value | This can be an optimistic HA update; it alone does not prove delivery or continuous controller retention. |
| Debug log records `Forwarded external power pv_production = 0.0` repeatedly | Each line follows a successfully completed coordinator write. Record timestamps; an unchanged source timestamp is not proof that refresh stopped. |
| Debug log reports an active write cooldown | An extra attempt was skipped. Check that subsequent writes succeed; this is not itself a controller rejection. |
| A proxy/cache or another writer is involved | Record the route, cache settings and all writers. A cached read or successful proxy exchange does not prove the controller's continuously processed display. |

For a bounded observation, use **Enable debug logging** on the integration,
wait across several forwarding cycles, then disable it again. Compare source,
write-result timestamps and controller messages at the same time. The nominal
refresh is three seconds, with a two-second per-register cooldown; bus load,
retries and source events can change observed spacing. These intervals do not
establish a universal controller watchdog/TTL.

On 2026-11-07, a Navigator 10 with firmware
`T_NAV10_20.24-1580-g02a20b66f` retained message 20300 despite repeated successful
zero writes. Sending **0.01 kW = 10 W** for one minute cleared the message after
about 20 seconds without acknowledgement. A single manual write was overwritten
by automatic zero forwarding within about three seconds, so it was not a
sustained test. The controlled test restored the true source afterward.
The normal forwarder rounds kW to two decimals; smaller watt values are not a
reliable nonzero workaround on this path.

**A controlled series on 2026-11-10 (same plant and firmware)** established
the actual mechanism — it is a **frozen-input detector, not a wattage
threshold**:

- **A static register latches the message after about ten minutes, whatever
  its level.** Static 0.01 kW latched at 15:18 after 10:28; static 0.02 kW
  latched at 20:15:03 after 10:27; static 0.05 kW latched at 20:02:51 after
  9:39; the pre-workaround static 0.00 kW latched every night all night. Ten
  W or 50 W makes no difference — only *change* does.
- **Any register change clears the message within seconds.** A rise
  0.01 → 0.05 kW cleared it 37 s later (19:52:35 → 19:53:12); a **drop**
  0.05 → 0.01 kW cleared it 38 s later (20:03:14 → 20:03:52); a drop
  0.02 → 0.01 kW cleared it 19 s later (20:15:15 → 20:15:34). Up or down,
  10 W or 50 W — the direction and the level are irrelevant. The observed
  lag is dominated by the 30-second web poll interval.
- This explains the 2026-11-07 observation: that "10 W cleared it after
  20 seconds" was the **change** from 0 to 0.01 kW clearing it, and the
  message returning later was the frozen constant re-latching. A constant
  substitute of any size cannot keep the message away.
- **The register cannot represent values below 5 W.** It quantizes to the
  10 W resolution, so a 1 W source is written as 0.00 kW exactly like 0 W
  or 2 W — verified live: 1 W and 2 W sources each left the forwarded
  register at exactly 0.00 kW, and a 1↔2 W alternation produces *no*
  register change the controller could see. During dusk the mapped source
  passed through 0.7–7.2 W; the values below 5 W were written as a real
  0 W although the workaround was active (it then only matched an exactly
  zero source). Since 0.27.0 every valid production that rounds to zero is
  substituted.
- **Static zero behaves differently from a frozen positive value.** In the
  controlled series a static 0.00 kW register stayed clear for twelve
  minutes, while every static positive value latched within about ten
  minutes — but nights without any workaround show that a permanent
  0.00 kW does latch 20300 eventually. The heartbeat avoids both regimes.
- **An alternating value keeps the message away.** Alternating 10 ↔ 20 W
  with a change at least every ~80–127 seconds kept the message clear for
  the whole verified 11½-minute window, well past the ~ten-minute latch
  timer. The longest verified frozen stretch *without* a latch is 127
  seconds, so the workaround's one-minute alternation has a comfortable
  margin.
- Separately, **20303: N2_SMARTMETER_NOTCONNECTED** appeared around sunrise on
  both days and cleared with real production; it is a controller-side meter
  detection, not addressed by the GLT register.
  The [Navigator 10 menu map](Local-Web-Interface#navigator-10-menu-map)
  shows where to compare the PV source, GLT Monitor and expanded message.

The workaround therefore transmits an **alternating 10 W / 20 W heartbeat**
for valid zero-resolution production instead of a constant. This finding does
not resolve the separate #493 battery/display-retention report, establish the
exact firmware algorithm, or prove behavior on other firmware or controller
generations. [Field evidence](https://github.com/Xerolux/idm-heatpump-hass/blob/main/docs/release-evidence/0.26.6.md).

The optional workaround changes only valid PV production that rounds to the
register's zero resolution (below 5 W, positive or negative) on transmission.
It does not replace missing readings, alter the source sensor, create PV
surplus, or change derived household consumption. Controller-side PV
statistics can still include the artificial heartbeat. Positive readings from
5 W up resume normal live forwarding.

### Controls or actuators appear to be missing

Writable functions are not all shown as traditional "actuators". Open the IDM
device and look for `number`, `select` and `switch` entities. In an automation,
choose **Add action** and select the entity action (`number.set_value`,
`select.select_option`, `switch.turn_on`/`switch.turn_off`) or an IDM-specific
action. Advanced raw register writing is intentionally available only through
the risk-acknowledged IDM action documented under [Services](Services).

### Why an entity is unavailable (Home Assistant 2027.1)

Since Home Assistant 2027.1 the more-info dialog of an unavailable entity says
what is going on and what to do: the entity is disabled, the integration cannot
connect, or it is no longer provided. Where known, it also shows since when and
the last known state. Open the dialog before collecting a diagnostics download.
Many diagnostic entities of this integration are normal on a plant without
optional modules; tiles you do not need can be hidden on the maintenance,
climate, lights and security pages with the pencil and the eye icon.

### Values not updating

- Check the **scan interval** in the options
- Check the Home Assistant logs for error messages
- Reconfigure the integration

### "IDM polling barely fits into the scan interval"

This repair issue appears when reading all registers has taken at least 80% of
the configured scan interval for several polls in a row. The controller then
gets almost no idle time between requests, which usually surfaces as timeouts —
especially when a second Modbus client shares the heat pump.

Since 0.27.0-b1 the issue carries a **Fix it** button: the integration derives
a concrete suggested interval from the recorded poll durations (the 95th
percentile divided by the warning ratio, rounded up to the next 5 s step), the
repair dialog pre-fills that value, and confirming it writes the option and
reloads the entry once. You can also pick your own value between 5 and 300 s in
the same dialog; nothing changes without your confirmation.

What helps, in order of effect:

1. **Increase the scan interval** in the integration options. Most values change
   far more slowly than a 10-second poll suggests.
2. **Disable entities you do not use.** Polling is entity-aware: a disabled
   entity's register is dropped from the poll plan, which directly shortens the
   cycle.
3. **Check for a second Modbus client** (energy manager, another Home Assistant
   instance, a KNX gateway) querying the heat pump at the same time.

The issue clears itself once polls have stayed comfortably inside the interval
again. To see the underlying numbers, enable **Communication diagnostics** in
the options — it exposes the poll duration and the number of actively polled
registers as sensors.

### Per-request metrics

Since 0.27.0-b1 the same option also provides **Modbus request duration
(window)**: the median duration of the last 100 physical Modbus requests
(FC03/FC04 reads, FC16 writes, FC01/FC05 coils) across all function codes. Its
attributes carry the full measurement window — request count, outcome classes
(timeout, illegal address, device, connection, transport), and per-function-code
duration statistics (min/median/average/p95/max). The values land in the
diagnostics download too, under `client_diagnostics → transport →
request_metrics`.

Use it to answer questions a whole-poll duration cannot: which request class
dominates the cycle, how many extra requests the resilient bisect path adds on a
plant with unsupported registers, and how request durations behave when a second
Modbus client shares the connection. The measurement is passive — it never sends
an additional request. Gateway exceptions count as `transport`, not `device`:
a proxy's 0x0A/0x0B says that no device answered.


Since 0.27.1, `network_error_reasons` adds reason counts to that same request window, both in the sensor attributes and the diagnostic export. Existing `outcomes` are unchanged. Reasons are derived only from typed exceptions and operating-system error codes through a bounded cause chain; raw exception text, endpoints and credentials are never included. An empty mapping means no classified reason in this window, not proof that no earlier failure occurred. Counters expire with the 100-request window and are not sent in telemetry.


For the upcoming release (#920), the diagnostic keys `modbus_connected` and
`transport.connected` describe an instantaneous socket snapshot, not controller
availability. A shared/lazy socket may be closed between successful requests.
`connection_suspect` is the API's retry/reconnect flag. The historical
`last_error` and `last_error_context` retain the last typed API exception and
its register address/count/type/attempt, not the exception message; an
`IllegalAddressError` means the request was rejected by the device, not that
the network was down. Compare the latest `request_metrics.last_request`,
`last_success_at` and `last_failure` timestamps with the poll statistics.
These facts survive the 100-request window but reset on integration reload;
they do not guarantee current reachability. No timestamp is guessed for an
API exception: the timed request outcome is a separate observation.

| Reason | What to check |
| --- | --- |
| `connection_refused` | Verify the configured endpoint/port and whether Modbus TCP is enabled with the installer. A refusal alone does not prove it is disabled. |
| `timeout` | Check reachability, controller load, shared clients and the configured timeout; the cause is not established by this label. |
| `name_resolution_failed` | Check the configured hostname and local DNS/VPN resolution. |
| `permission_denied` | Check local network permissions and firewall/policy restrictions. |
| `network_unreachable` | Check the route, subnet, VPN and firewall. |
| `connection_lost` | Check network stability, controller restarts and competing connections. |

These are observations about failed physical requests, not a setup-connection history or a diagnosis of faulty hardware. Unknown causes stay unknown. Download diagnostics near the event before it leaves the window; no additional request is sent for this feature.

## A register write is rejected

Symptom: changing a value (for example the target temperature of a heating
circuit in the climate card) fails immediately, Home Assistant shows a write
error, and the Navigator does not change. Reading the same register keeps
working.

The integration distinguishes three causes, and the message says which one
applies:

**1. The write was blocked before it was sent.** No Modbus request left Home
Assistant. Typical reasons and their messages:

| Message | Cause | What to do |
| --- | --- | --- |
| "The plant write protection is switched on; this integration does not write to the heat pump." | The [plant write protection](Configuration#plant-write-protection) option — every write is refused, by design | Switch the option off in the integration options if you want to write again |
| "was written too recently" | EEPROM write protection | Wait for the EEPROM write interval (60 s by default) |
| "the temperature profile is changing" | A mode change is pending or the intended profile no longer matches | Wait for the mode to settle, then choose the temperature again |
| "Heating circuit {circuit} is switched off. Choose the heat mode before choosing a preset." | A preset (*Normal*, *Eco*; zone rooms also *Comfort*) is a comfort level and is applied by writing the circuit or room mode; on a circuit that is off that write would start it | Switch the heating circuit or zone room to heat mode first, then choose the preset |
| "Heating circuit {circuit} follows its time program. Choose the heat mode before choosing a preset." | The circuit runs its time program; the preset write would take it off the program | Switch to a manual heat mode first, or change the time program on the controller |
| "Heating circuit {circuit} is currently in cooling mode; preset mode only applies while heating. Switch to heat mode first." | There is no cooling-side Eco preset; the preset write would switch the circuit from cooling to heating | Switch the thermostat to heat mode first |
| "Entity  is neither a valid entity ID nor a valid UUID" on an external-power source field when saving the energy area | A bug of 0.44.0 to 0.44.3 that offered an unset power source as an empty suggestion | Update to 0.44.4 or later. Until then an empty picker cannot simply be cleared — it shows no clear button. Select any entity in each empty power-source picker and clear it again straight away; the cleared field is left out of the submission and the area saves. Or save another area |
| "already has a write in progress" | EEPROM write protection: a second write to the same register while the previous one is still running (idm-heatpump-api 2.17.0) | Try again a moment later; the first write finishes on its own |
| "cannot be written yet" | The **Write cooldown** option | Wait the reported time or lower the cooldown |
| "outside the permitted range" | The value is outside the register's documented range | Choose a value inside the entity limits |
| "not supported by this heat pump model" | The register is not part of the detected model's map, or is defined with another data type or register type for it (the library refuses both before sending) | Check the detected Navigator model in diagnostics |

**2. The heat pump answered with an error.** The request reached the controller
and it refused it. The message names the Modbus exception code, and the same
detail is written to the log and to the diagnostics download as
`last_write_error`.

A read-only value that is nevertheless documented as writable almost always
comes down to the controller's own access rules, not the integration:

- **Check the GLT access setting on the Navigator.** Under the building
  management (GLT) area the controller keeps a register list with a per-register
  access column. A register that is not released for writing there is refused
  even when the address, datatype and value are all correct. This is the most
  common cause when some writes work (operating mode, external room
  temperature) while others on the same device do not.
- **Check that the function is enabled for that heating circuit or component.**
  A circuit that is not configured, or a feature the installer has not enabled,
  rejects writes to its registers.
- **Check for a second writer.** Another building management system, an energy
  manager or an inverter writing the same register can make a write look like it
  was refused or immediately reverted.
- **Compare with the GLT Monitor** as described above. It shows the value and
  the access rights the controller itself sees.

When reporting this, include the exact log line — it now contains the register
name, the address, the value and the technical reason, for example:

```text
The IDM controller refused the write of 24.0 to hc_c_room_setpoint_heat_normal
(address 1405): Modbus exception code 4 (Server Device Failure): IdmDeviceError: ...
```

**3. The write could not be delivered.** A Modbus connection failure, or a
gateway answer that says no device was reached (exception 0x0A/0x0B, see
[Connection Problems](#connection-problems)), produces *IDM register write
connection failed* and the log line `could not be delivered to the IDM
controller`. Nothing was refused: check the connection and the proxy instead
of the register's access setting.

## EEPROM Warnings

If you receive a warning about EEPROM when writing values:

- These registers have a limited number of write cycles
- Changes to these values should be made **sparingly**
- The integration automatically warns about EEPROM sensitivity

## Debug Logging

Enable extended logging:

```yaml
logger:
  default: info
  logs:
    custom_components.idm_heatpump: debug
```

Look for in the logs:
- `idm_heatpump` - integration-specific messages
- `Modbus read error` - Modbus read errors
- `Modbus write error` - Modbus write errors
- `Decode failed` - Register decoding errors

The web PIN is safe to debug with: the controller's WebSocket URL carries it
as `auth_code`, and the integration replaces that value with `**REDACTED**`
in every message and exception chain it logs — its own and its library's.
Host and port stay visible, so a wrong port or a rejected handshake can still
be told apart. A log file may therefore be shared without the PIN; the
address of the controller and the host name remain in it.

## Export Diagnostics Data

1. Go to **Settings → Devices & Services**
2. Click **IDM Heatpump**
3. Click **Download diagnostics**
4. Attach the file to your [bug report](https://github.com/Xerolux/idm-heatpump-hass/issues/new?template=bug_report.md)

Two things change with Home Assistant 2027.1, neither of them for this
integration's data:

- **Repair issue data is redacted** in diagnostics downloads. The repair issues
  of this integration store only the entry ID, a suggested scan interval and
  firmware identifiers; addresses, the web PIN and keys never enter an issue, so
  nothing a support case needs disappears.
- **Config entries with the same unique ID are removed automatically.** This
  integration refuses a second entry for the same endpoint (host, port and unit
  ID) during setup, so such a duplicate cannot be created; a second unit behind
  one gateway has its own port or unit ID and is a separate, legitimate entry.

The export includes the installed integration, Home Assistant Core, Python,
`idm-heatpump-api`, `modbus-connection` and `tmodbus` versions. They are
also visible on the **IDM Heatpump API version** diagnostic sensor. The client
diagnostic block additionally reports a redacted endpoint, transport source,
socket ownership, current connection state, and whether central sharing is
supported.

## Bug Report Checklist

Please include:

- Heat pump model and Navigator/controller model.
- Firmware version from the diagnostics export.
- Home Assistant version plus integration, `idm-heatpump-api`,
  `modbus-connection` and `tmodbus` versions.
- Active heating circuits, zone modules, PV, Solar, ISC and Cascade flags.
- The redacted diagnostics export.
- The reference number of an [IDM Web Capture](https://idmtools.xerolux.de/en/#download) upload. The tool reads the Navigator's local web interface and all known readable Modbus registers without changing anything, and shows the 32-character number after its consent-based upload; it is the fastest route from a report to the raw values.
- Relevant log lines around the first error.
- Whether the problem is read-only, a failed write, an unavailable register or an unexpected value.

Do not include private IP addresses, hostnames, serial numbers, installer/customer data or unredacted network details, and never a capture or its upload receipt — captures reach the maintainer through the upload.

## 👩‍💻 For Developers (Mock Tests)

Please **never** run write operations on Modbus (`write_register`) live against a real heat pump when testing code changes to base logic. Use the repository test suite and fake transports for decoding, encoding, retry, reconnect and write-safety tests. The tmodbus adapter is implemented and automatically tested, but read-only real-hardware validation of its setup, FC03, FC04 and reconnect paths remains pending. Hardware validation must remain read-only unless the owner explicitly authorizes a specific write.

## Common Errors and Solutions

| Problem | Solution |
|---------|----------|
| Hostname not found | Correct DNS/name or use the heat pump IP |
| Connection refused | Enable Modbus TCP and verify port 502 |
| Connection timeout | Check IP, power, firewall, VLAN and routing |
| No valid register response | Check slave ID, proxy target and Modbus permission |
| Web PIN rejected | Enter the current local PIN through *Fix* in Settings → Repairs or in Reconfigure, or clear it |
| Integration won't start | Read the categorized log message and download diagnostics |
| Incorrect temperatures | Check register mapping, report bug |
| Write failed | Register writable? Note EEPROM warning |
| All entities "unavailable" | Navigator reachable? Modbus TCP enabled? |

## Self-Healing After a Modbus Outage

A transient Modbus outage (proxy restart, controller reboot) heals itself —
no action needed:

- **Short outages stay completely quiet.** A connection failure that
  recovers within five minutes never reaches the repairs page or the error
  log at all: the coordinator keeps serving the last snapshot (web data
  keeps flowing on its own schedule), pending writes pause silently and
  resume on their own retry cycle, and the log gets one gray info line when
  the connection drops and one when it recovers. Only a connection failure
  that lasts longer than five minutes escalates to the visible repair
  notice and error line — errors the controller itself answers with (wrong
  slave ID, firmware mismatch) always escalate immediately, because a quiet
  window cannot heal them.
- **Once the quiet window has passed, the web interface keeps the calm tone
  while it keeps delivering** (a web PIN is configured and
  the web path answers), a failed Modbus poll raises the calm repair notice
  *IDM Modbus connection interrupted — web data active* instead of a
  connection error: it states that the data keeps flowing through the local
  web interface and disappears automatically on the first successful poll.
  The log stays quiet after the first error line per outage — one line
  informs, one per scan interval would only cause alarm.
- **When an entry is waiting out Home Assistant's setup-retry backoff**
  (up to ~30 minutes after a failed reload), a background watchdog probes
  the configured Modbus endpoint once a minute and reloads the entry
  automatically as soon as it answers again. The watchdog only runs while
  an entry is actually waiting and owns no task on a healthy installation.

The *Reload connection* diagnostic button on the integration's device page
remains the manual shortcut — same effect, immediately.

## PV message 20300 despite valid zero production

Some controllers reported "PV not connected" despite repeated successful zero
writes. First check the source, GLT activation and forwarding. A completed
write does not establish how firmware assesses the PV connection. The optional
[PV zero-power workaround](Configuration#optional-workaround-for-pv-message-20300-at-zero-production)
is off by default and can affect controller displays and statistics. It does
not repair a disconnected transport.

### GLT availability investigation (#493)

When a battery is used, IDM support requires that register 84
(`battery_discharge`) is written as well as battery SoC (register 86).
Configure both sources under external power forwarding; mapping SoC alone
can leave the controller without a required battery-power input and may
cause the battery display or GLT readback to flicker or become unknown.
See [external power setup](Installation-and-Setup#automatic-external-power-forwarding-from-home-assistant)
and [#493](https://github.com/Xerolux/idm-heatpump-hass/issues/493).

For a supported external-power input, distinguish four cases in diagnostics:
`unused_sentinel` means the controller reports an unset value; `not_polled`
means the poll plan excludes the register; `unsupported` means the controller
rejected its address; `no_data` means a planned read returned no usable value.
These are different causes and must not all be called a forwarding failure.

Enable the relevant read-only Sensor and, for manual control, its Number with
the `(setpoint)` suffix. The Number's `_set` unique ID explicitly keeps its
readback polled even with forwarding off. Record the integration/API versions,
forwarding setting, status and entity availability before/after an options
reload. A supported sensor starting at an unset sentinel now stays registered
and can recover when a later readback is valid. It remains unavailable during
unset samples; the Number remains writable with unknown state.

For controller display flicker, compare debug forwarding timestamps with actual
readbacks and the display at the same times. Successful writes and optimistic
HA states do not prove controller retention. Do not reset inputs to zero or
sentinels for diagnosis, and do not change the refresh cadence without evidence.

### Read-only field validation queue

Diagnostics already expose `last_poll_duration_seconds`, total polls/failures,
active/known registers and register outcomes. Capture these over a stated
observation window before proposing a shorter interval. They are poll metrics,
not physical Modbus request counts. For shared-link tests record actual
transport ownership and other holders; coordinate any deliberate disconnect
with the owner. For DHW/defrost COP record simultaneous electrical and thermal
sources, operating mode, coverage gaps and firmware. No cycle or plant setting
needs to be forced merely to collect normal-operation evidence.
