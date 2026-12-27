# Controller time programs

The Navigator 10 controller runs its own weekly time programs — per heating
circuit, for domestic hot water charging, for the circulation pump and for the
utility lock (EVU). They are invisible to Modbus: the controller serves them
only through its local settings tree. With the **Controller time programs**
option the integration reads them over the local WebSocket and shows each
program twice, read-only:

- one **calendar** entity with the program's half-hour blocks as events, and
- one **level sensor** showing the program level active right now.

Nothing is ever written to the controller. The feature sends only the two
read-only frames of the local Navigator 10 web interface (`setting/overview`
for the tree and `setting/detail` for the values); there is no write path.

Unloading discards pending read results. A late reply cannot update calendars or sensors of the old entry.

## Requirements

- A **Navigator 10 family** controller (Navigator 10 / Pro). The Navigator 2.0
  family has no settings tree and is not covered.
- **Web access enabled** with a valid local **web PIN** stored in the
  connection settings (see [Configuration](Configuration#web-supplement-data)).

## Switching it on

Enable **Controller time programs** in the integration options (options flow,
feature section "Web"; or the guided flow's web feature), together with **web
access** and a stored web PIN. The option is off by default. The first read
runs on the first per-minute tick after setup — within about a minute — and
the level sensor of every program it finds is created from that one read.
Until then the entities do not exist; disabling the option removes them
again (after the next reload).

**The calendars are their own switch.** *Time-program calendars* — directly
below the time-program option — decides whether the programs also appear as
calendars in the Home Assistant calendar panel. It is off by default, so the
panel stays untouched unless the calendars are asked for: with only
*Controller time programs* on you get the level sensors without any calendar.
Switching the calendar option off removes the calendars again after the next
reload; the level sensors keep working either way. Nothing is written to the
controller in any of these combinations.

## Entities

| Program | Calendar entity | Level sensor | Level options |
|---------|-----------------|--------------|---------------|
| Heating circuit A–G | Heating circuit {circuit} time program (Web) | Heating circuit {circuit} time program level (Web) | reduced, normal, comfort, other |
| Domestic hot water | Hot-water time program (Web) | Hot-water time program level (Web) | off, charging, boost, other |
| Circulation pump | Circulation time program (Web) | Circulation time program level (Web) | off, on, other |
| Utility lock (EVU) | Utility lock time program (Web) | Utility lock time program level (Web) | off, on, other |

Level meanings follow the controller's own dictionary:

- **Heating circuit**: 0 = reduced, 1 = normal, 2 = comfort. A level 3 is not
  confirmed on any firmware and is shown as *other*.
- **Hot water**: 0 = off, 1 = charging, 2 = boost.
- **Circulation and utility lock**: 0 = off, 1 = on.

Each program value is one character per half hour, so a day has 48 slots and a
week has 336. The calendar renders every run of equal half-hour slots as one
event; the sensor shows the level of the slot that contains *now* and exposes
`level`, `next_level`, `next_change`, `program`, `param`, `weekly`,
`slot_minutes`, `stale`, `source` (`controller`) and `write_actions`
(`False`) as attributes.

## Refresh behaviour

- The settings tree is re-read at most once per hour (the client caches a
  complete walk).
- The program values are re-read every ten minutes through the shared web
  session.
- If no successful read has happened for two hours, the sensors mark
  themselves `stale` but keep showing the last known levels. A failed read
  never deletes the previous programs; the failure is recorded — the class
  name, or the translated key when the controller names the reason (no web
  session yet, not a Navigator 10) — and retried on the next per-minute tick.
  Nothing from a web error other than class names is ever logged: the
  controller's WebSocket URL carries the PIN, so the integration does not log
  exception chains or messages on this path (see
  [Troubleshooting](Troubleshooting#debug-logging)).
- A program the controller refuses to serve is latched for the observer's
  lifetime and is not asked again.

## Limits

- **Strictly read-only.** To change a program, use the Navigator display or
  its web interface; the integration never sends a write frame.
- The **Navigator 2.0** family is not covered (no settings tree).
- Programs are discovered by their controller names
  (`N2_HC_A_PROGRAM`, `N2_HOTWATER_PROGRAM`, `N2_CIRCULATION_PROGRAM`,
  `N2_EVU_PROGRAM`). IDs belong to one firmware, so nothing is matched by ID;
  after a firmware change a name can differ, and the entity of that program
  then reports *unavailable* until the controller serves the name again.
- Programs are rendered in Home Assistant's time zone, wall-clock by half-hour
  slots; that assumes the controller's clock agrees with it.
- The programs shown are exactly what the controller reports — the integration
  does not validate them against its own schedule ideas, and level 3 stays
  *other* until a firmware documents it.
