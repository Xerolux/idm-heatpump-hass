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

## Requirements

- A **Navigator 10 family** controller (Navigator 10 / Pro). The Navigator 2.0
  family has no settings tree and is not covered.
- **Web access enabled** with a valid local **web PIN** stored in the
  connection settings (see [Configuration](Configuration#web-supplement-data)).

## Switching it on

Enable **Controller time programs** in the integration options (options flow,
feature section "Web"; or the guided flow's web feature). The option is off by
default. After a reload the integration reads the settings tree once and
creates the entities for every program it finds; disabling the option removes
the entities again (after the next reload).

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
  never deletes the previous programs; the failure is recorded (class name
  only) and retried on the next per-minute tick.
- A program the controller refuses to serve is latched for the observer's
  lifetime and is not asked again.

## Limits

- **Strictly read-only.** To change a program, use the Navigator display or
  its web interface; the integration never sends a write frame.
- The **Navigator 2.0** family is not covered (no settings tree).
- Programs are discovered by their controller names
  (`N2_HC_A_PROGRAM`, `N2_HOTWATER_PROGRAM`, `N2_CIRCULATION_PROGRAM`,
  `N2_EVU_PROGRAM`). IDs belong to one firmware, so nothing is matched by ID;
  after a firmware change the names can differ and the entities may disappear
  until a firmware where these names exist again.
- The programs shown are exactly what the controller reports — the integration
  does not validate them against its own schedule ideas, and level 3 stays
  *other* until a firmware documents it.
