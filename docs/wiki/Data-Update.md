# Data Update

## How is data retrieved?

The integration uses Modbus TCP to read register data directly from the IDM heat pump. Plant communication and control are **local**. Separately enabled AI providers, telemetry and firmware queries have their own consent and privacy boundaries; see [AI adviser](Experimental-AI-Adviser) and [Telemetry](Telemetry).

The transport also keeps a passive last-100-request timing window. Since 0.27.1, typed network failures add safe `network_error_reasons` counts alongside the existing outcomes, without changing retry behavior or adding requests. View them in local diagnostics or enable extended communication diagnostics for the request-duration sensor. See [per-request metrics](Troubleshooting#per-request-metrics).

## Polling Mechanism

The integration uses Home Assistant's **DataUpdateCoordinator**:

- Modbus-backed entities share **one coordinated refresh** composed of multiple
  grouped Modbus requests
- Modbus registers are grouped only when their ranges are **exactly adjacent and non-overlapping**, up to 40 Modbus words per request
- Values outside declared enum or numeric metadata are re-read individually; confirmed problem registers stay in the individual-read path for the current client session
- Known `sentinel_values` such as `-1`, `254` or `255` mean unavailable/unused where declared by register metadata and are not treated as corrupt values
- The coordinator updates all entities simultaneously after each successful query
- Optional web supplement data uses a separate poll loop and starts slightly
  after Modbus polling, so both protocols do not hit the controller at exactly
  the same time.

## Entity-aware polling and Smart consumers

On controllers with the one-time hot water request input, polling retains register 1713 even if its switch is disabled. The boost uses its state to decide whether it can withdraw a request on manual cancellation.

The polling plan keeps registers needed by enabled entities and declared
background consumers. Smart energy statistics retain both power
inputs even when their raw sensors are disabled. An active comfort schedule
also retains its circuit setpoint and releases that demand when stopped.
Disabling a raw entity therefore does not disable an active automation or the
energy accumulator; turn off the corresponding feature instead.

## Plant events and device triggers

After each successful poll — and after each web-only snapshot in web-only mode —
the coordinator compares the new complete snapshot with the previous one and
fires an `idm_heatpump_event` event on the Home Assistant event bus for every
detected edge: compressor started/stopped, defrost started/ended, operating mode
changed, fault raised/cleared and controller message changed. The event payload
carries the registry id of the entry's main device plus the event type and its
details (for example the compressors that switched on, the previous and new
operating mode, or the internal message code with its decoded text).

The comparison needs a previous snapshot: the first poll after a reload
reconciles only and reports nothing. After failed polls, the next successful
poll reports the changes since the last complete snapshot. Because the controller
stops and restarts the compressor for every defrost, that restart belongs to the
defrost events and is not reported as a separate compressor start. The feature
only observes registers; it never writes to the heat pump.

In a web-only entry only the compressor events exist, because the controller's
web interface bridges only the compressor state into the snapshot; the defrost,
operating-mode, fault and message events need the Modbus register map.

Every event type is offered as a device trigger on the entry's main device in
the automation editor (with translated names). Optional sub-devices of the entry
intentionally offer no triggers, because the events always carry the main
device's id. Automations that prefer raw triggers can listen for the
`idm_heatpump_event` event type directly and filter on `event_data`.

## Configured Interval

The polling interval is **freely configurable** (5–300 seconds, default: 10 seconds):

- **Settings → IDM Heatpump → Configure → Polling interval**
- Shorter intervals provide faster updates but generate more network traffic
- Recommendation: 10–30 seconds for normal operation

Optional web supplement data has its own interval (default: 30 seconds). It is
only used when web supplement data is enabled and a local Navigator web PIN is
configured.

The successful Navigator 2.0 or Navigator 10/Pro web client is reused between
web polls. A failed or expired session is discarded and rebuilt with the same
known protocol. Both protocols are tested only while the variant is unknown or
when setup/reconfiguration/repair performs a fresh connection validation.

Room temperature forwarding, when enabled, is handled outside the normal read
poll. Selected Home Assistant temperature sensors are written to the matching
external room temperature registers on state changes and refreshed periodically
(default: 300 seconds).

## Entity Availability

An entity is marked as **unavailable** when:
- The connection to the heat pump is interrupted
- The Modbus register returns one of its declared unavailable sentinels (for example `-1.0`, `254` or `255` depending on that register)
- The "Hide unused sensors" option omits an already known unused entity during
  setup; an entity that later returns a declared sentinel becomes unavailable
- A web supplement sensor has no value in the latest successful web snapshot

## Write Operations (writable entities)

Number, Select, and Switch entities can write values to the heat pump:
1. The new value is displayed **optimistically** in the UI immediately
2. A full refresh is triggered afterwards to confirm the actual device state
3. **EEPROM-protected registers** may only be written once per minute to avoid hardware wear

Heating-circuit thermostat targets also require the selected profile to match
the delivered mode. This is checked inside the manual-write queue and again
before a retry, without weakening any write interval.

## Error Handling

- On connection errors, a **repair issue** is automatically created in Home Assistant
- Once the connection is restored, the repair issue disappears automatically
- The DataUpdateCoordinator logs connection errors once (not on every failed cycle)
- When the web supplement fills registers that Modbus reports as not present, the filled set is named in one debug line when it changes — not on every poll ([#516](https://github.com/Xerolux/idm-heatpump-hass/discussions/516), [#804](https://github.com/Xerolux/idm-heatpump-hass/issues/804))
- The plain B33/B34 readings alone may fill missing HP flow/return registers in mixed mode; separate intermediate-loop readings are never substituted. The web-only bridge has explicit pair precedence and source metadata (#887). See [Local Web Interface](Local-Web-Interface).
- Exhausted timeout/no-response failures abort the poll and trigger the normal repair flow; they never count as permanent failures of individual registers
- Gateway exceptions (0x0A/0x0B) — a proxy that cannot reach the controller, or whose circuit breaker is open — abort the poll the same way and never count against individual registers. Registers the library gave up on during an outage are read again once the connection recovers ([modbridge#278](https://github.com/Xerolux/modbridge/issues/278))
- Acknowledge and Server Device Busy (0x05/0x06) are retried on the same connection and then fail the poll the same way. Since idm-heatpump-api 2.26.0 they no longer make the library read every register of the group on its own and retire the registers after three polls
- Unsupported optional addresses are isolated and skipped on later polls instead of failing all supported data
- Web supplement errors are logged separately and never abort the Modbus update
  path. A wrong PIN is reported directly during setup/reconfiguration.

## Room Temperature Forwarding

The optional room temperature forwarder writes Home Assistant sensor values to
the IDM external room temperature registers per active heating circuit. It uses
a default tolerance of 0.2 °C to avoid unnecessary repeated writes and skips
invalid, unavailable, non-numeric or out-of-range values.

Forwarding is disabled by default and only starts after at least one heating
circuit has a selected Home Assistant temperature entity in the integration
options.

Each circuit accepts several source entities; the forwarder averages them
(rounded to 0.1 K), adds the circuit's configured offset and writes the result.
When every source of a circuit is unavailable or switched off, the register's
documented "no value" sentinel is written instead, so the controller falls back
to its own regulation rather than trusting a stale room temperature. The
sentinel lies below the register's valid range, so the write carries the device
library's explicit opt-in; up to 0.35.0 the range check refused it
([#819](https://github.com/Xerolux/idm-heatpump-hass/issues/819)). A sentinel
that the library or the controller refuses is reported once per circuit and not
retried on every interval
([#804](https://github.com/Xerolux/idm-heatpump-hass/issues/804)). A runtime
master switch and one switch per source pause or reshape the forwarding
without reloading the entry; a configured season window additionally gates the
writes by date. See [Configuration](Configuration#room-temperature-forwarding)
for the options and the runtime controls.
