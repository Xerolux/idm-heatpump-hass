# Grid-operator control

Grid operators can reduce or interrupt the power draw of a heat pump. The IDM
Navigator controller offers three mechanisms for that, and all of them live on
the controller — not in Home Assistant. This page explains what the controller
offers, how to monitor it from Home Assistant without writing anything, what
this integration deliberately does not offer, and how to guarantee that Home
Assistant never writes to the plant.

Nothing on this page has been verified against § 14a EnWG or any other
contractual load-control obligation. Whether the controller's mechanisms are
suitable for such a duty is unverified; ask the grid operator and the installing
contractor. This documentation describes local facts only.

---

## The controller's three mechanisms

| Mechanism | Controller side | Integration side |
|-----------|-----------------|------------------|
| Utility-lock time program | Weekly schedule `N2_EVU_PROGRAM`: periods when scheduled utility blocking applies | No entity for the program itself |
| Utility-lock input | External lock contact evaluated by the controller | Read-only `evu_lock` register (1098) and the Navigator 10 `web_ew_evu_lock_contact` contact |
| Power limit | Register 4108 (`power_limit_hp`, kW), Navigator 10 | Reserved for the experimental leased bridge path; manual writes are refused |

### Utility-lock time program

The technician level of the Navigator lists **Program Utility Lock**
(`N2_EVU_PROGRAM`) under Smart Grid as a schedule field: the periods in which
the controller's scheduled utility blocking applies — the block is active
while the program is on. See the
[technician reference](Navigator-Technician-Reference#smart-grid).
This integration currently creates no entity for the program itself; whether
the block is in force has to be read on the controller display or through the
monitoring entities below.

### Utility-lock input

A grid operator or installer can wire an external lock contact to the
controller. The controller evaluates the contact itself; Home Assistant only
reads the result:

- `evu_lock` — Navigator register 1098, read-only: `0` = locked, `1` = not
  locked. See the [register map](Modbus-Register).
- `web_ew_evu_lock_contact` — the utility-lock contact as the Navigator 10
  web supplement reports it, as the **Utility lock contact (Web)** binary sensor.

### Power limit at register 4108

The Navigator 10 register map defines `power_limit_hp` (4108–4109, FLOAT, kW):
an electrical power limit for the heat pump. This integration reserves the
register for its own experimental, leased bridge path:

- Manual writes to 4108 and its neighbouring word are refused with a translated
  error (`Grid signals and the 4108 limit are reserved.`), including the
  `write_register` service. A `power_limit_hp` number entity cannot be set by
  hand.
- The only sanctioned way to lower the limit temporarily is the
  [experimental leased bridge control](#the-experimental-leased-bridge-control)
  below.
- When the plant write protection is on, the bridge path cannot lease a new
  limit either; it can only release a limit it leased earlier.

---

## Monitoring without writing

Every signal the controller publishes about grid operation is readable:

| Entity | What it shows |
|--------|---------------|
| `smart_grid_status` | The SG-Ready level: `0` = Red, `1` = Yellow, `2` = Green, `4` = Supergreen |
| `evu_lock` | The utility-lock input: locked / not locked |
| `web_ew_evu_lock_contact` | The same contact through the Navigator 10 web supplement |
| `web_demand_reason` | Why the controller is running, in its own words (Navigator 10 web) |
| `web_demand_reason_pv` | Whether the demand reason is a PV request (Navigator 10 web) |
| `calculated_pv_surplus_operation` | Derived: surplus signalled and the heat pump drawing power |

All of these are read-only. An automation can record when the utility lock
engages or how often the controller reports a grid-driven demand reason — no
write reaches the plant.

### Smart Grid status while the utility lock program is enabled

A Navigator 10 (firmware `T_NAV10_20.24-2612-g4a01f6db0`) answers **255** on
register 90 for as long as the utility lock program (the controller's
`EVU002` program) is enabled, with and without lock windows
([field report #894](https://github.com/Xerolux/idm-heatpump-hass/issues/894),
recorded in the [findings register](Findings-and-Documentation)). 255 is the
controller's "no value" answer for a one-byte register, not a fifth level:
the official table documents only the four traffic-light states, and the
technical guide (iDM 812184, section 3.1) derives the traffic light from two
digital inputs, an active utility lock included, so a lock in force reads
*Red* (`0`).

While the register answers 255:

- The **Smart grid status** sensor is unavailable — or shows the raw value
  when **Hide unused sensors** is off. Nothing is logged about it since
  integration 0.44.5 with `idm-heatpump-api` 2.28.2; before that the library
  rejected the value on every poll and logged a
  [warning](Troubleshooting), with the same unavailable sensor.
- Whether the lock is in force is read from `evu_lock` (*Utility lock*) and
  `web_ew_evu_lock_contact`, not from `smart_grid_status`.
- The derived consumers treat the value as no sample: *PV surplus operation*
  then relies on `pv_surplus` alone, the Smart Energy Optimizer and the
  Predictive Advisor record no grid state, and the KNX bridge sends nothing for
  the object. With **Hide unused sensors** off, the bridge sends the raw value
  like for every other register.
- Every other unavailable entity has a different cause; this register affects
  the Smart Grid status sensor alone. Many unavailable entities are normal:
  a simulated single-circuit Navigator 10 has 47 of 261, for the optional
  modules it does not have.

Whether other controllers or firmware versions answer 255 under the lock
program is an open question; report it with a diagnostics download.

---

## What the integration offers — and what it deliberately does not

- **No service switches the grid signals.** The
  [action list](Services) contains no way to write `smart_grid_status`,
  `evu_lock` or the utility-lock program; the coordinator refuses writes to
  those registers as reserved.
- **`power_limit_hp` cannot be set by hand.** The number entity's writes are
  refused like every other manual path to 4108.
- **The sanctioned temporary path is the experimental leased bridge control.**
  It is opt-in, off by default, key-protected and leased: a client may request
  an exact watt value between the configured minimum and ceiling for five
  minutes, renews while it stays alive, and release restores −1 kW. Setup,
  protocol, recovery and limits are documented in
  [Configuration → Experimental local bridge API](Configuration#control-one-power-limit);
  the interactive client is `scripts/idm_bridge_limit.py` in the repository
  (`status`, an exact watt value, or `release`).
- **Write protection does not take the release away.** With the plant write
  protection on, the bridge control listener is not started and no new limit
  can be leased; a limit the integration leased earlier is still released by
  its recovery, because ending the integration's own change is a restoration.

---

## The experimental leased bridge control

The bridge control is the only write path this integration offers toward a
grid mechanism, and it is deliberately narrow:

1. Enable **Experimental · EEBUS power limit (4108)** in the integration
   options and record the control key. See the
   [bridge setup](Configuration#control-one-power-limit).
2. A trusted client requests a single-use challenge (`GET /limit`) and applies
   an exact watt value or releases (`POST /limit`) with the control key. The
   register is read back after every write; an external change cancels
   ownership.
3. After five minutes without renewal Home Assistant releases the limit
   automatically. **The device has no guaranteed timeout through this API** —
   if Home Assistant or Modbus fails, check register 4108 on the controller
   manually.

This interface offers no guarantee of grid compliance or physical enforcement.
Anyone with the control key on the permitted host can stop the compressor by
limiting power — protect it accordingly.

---

## Limits and open questions

- **Contractual suitability is unverified.** Whether the utility-lock input,
  the utility-lock time program or register 4108 satisfy a contractual
  load-control obligation (for example § 14a EnWG) is unverified for every
  Navigator family. The [entities page](Entities#power-limits) says the same
  for the power-limit registers: do not use them for legal or contractual
  load control until the behaviour is verified for the exact hardware and
  firmware.
- **A low limit stops the compressor.** The [field test of register 4108 and
  technician access](Findings-and-Documentation) (Navigator 10, owner-authorized,
  2026-12-25) wrote a 1.0 kW limit during heating: the compressor stopped
  within seconds despite heat demand, a separate meter fell from 1366 W to
  71 W, and after the original −1 kW was restored the compressor restarted
  automatically after about eleven minutes. Minimum run and standstill times
  were both 10 minutes in that test. A delayed restart after a low limit is
  controller behaviour, not a fault.
- **Coverage is narrow.** The field test could not establish an electrical
  minimum for the compressor; the second heat generator was off with its
  utility-lock option disabled, and continuous operation at 1 kW as well as
  end-to-end EEBUS LPC control remain unverified. An independently controlled
  external heating element operates outside the limit entirely.
- **None of this replaces specifications.** The grid operator's technical
  connection conditions and the installing contractor's configuration decide
  what the plant must do; this integration documents what the controller and
  the integration can observe and (experimentally) write.

---

## Guaranteeing that Home Assistant never writes

The **plant write protection** option makes the observation-only mode explicit:
when it is switched on, this integration refuses every write to the heat pump —
control entities, services, the controller clock and all automatic forwarders.
Readings, calculated sensors, the advisor and the KNX bus serving are
unaffected. Changes the integration started earlier (a running hot-water boost,
a leased power limit, a room setpoint a comfort window raised) can still be
ended, because ending them restores the previous state. The diagnostic binary
sensor [`write_protection_active`](Entities#connection-state) shows the state.

See [Configuration → Plant write protection](Configuration#plant-write-protection)
for the exact behaviour and for the reload that applies the option.
