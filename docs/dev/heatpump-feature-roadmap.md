# IDM Heatpump Feature Roadmap

Last reviewed: 2026-11-08

Current actions and issue status: [Open Work Audit](open-work-audit.md).
Current work packages (plant events, advisor additions, time programs, write
protection, grid-operator control): [Automation and Safety
Roadmap](automation-and-safety-roadmap.md).
The completed phases below are historical milestones; they are not a new backlog.

This document collects the next safe and worthwhile work packages for
`idm-heatpump-hass`. The focus is local functionality, comprehensible behavior,
protection of the installation, and an architecture that can absorb later Home
Assistant changes to the Modbus transport.

## Guiding principles

- **Local first:** no cloud dependencies and no external runtime APIs.
- **Safe before convenient:** every writing feature needs clear registers,
  limits, restoration and tests.
- **No estimated readings as facts:** derived values are clearly marked as
  analysis or calculated sensors.
- **Registers belong in the API:** device knowledge, data types and addresses
  stay in `idm-heatpump-api` or in central adapter/constant modules, not in
  platform files.
- **Protect existing installations:** unique IDs, entity registry decisions and
  user options stay migration-safe; the details are in the entity registry
  migration contract.
- **Keep the transport boundaries:** the direct socket runs through the
  implemented `modbus-connection`/tmodbus adapter. Device logic stays in
  `idm-heatpump-api`; central cross-entry sharing is only added once Home
  Assistant offers a stable contract.

## Phase plan

### Phase 1 – value without risk to the installation

These work packages come first because they mostly document, visualize or
surface analysis values that already exist.

- [x] Publish the operation analysis as sensors:
  - recorded heat pump cycles,
  - today's and short-term cycles,
  - current, last and average cycle runtime,
  - defrost counter,
  - operating shares.
- [x] Publish the short-cycle warning as a problem sensor.
- [x] Publish the Navigator web states as real binary sensors.
- [x] Offer the device hierarchy for large installations as an option.
- [x] Use entity-aware polling so that expert values which are not enabled are
  not read unnecessarily.
- [x] Add dashboard examples for overview, domestic hot water, energy and
  diagnostics as separate, conservative starting points.
- [x] Classify the entity catalog consistently into basic, advanced and
  diagnostic/expert; the API-wide extension stays documented as open.
- [x] Generate the entity metadata catalog automatically from HA metadata; the
  API-wide entity documentation stays open as the next step.

### Phase 2 – convenience features with protection mechanisms

Writing convenience features are only permitted when they are deterministic,
bounded and recoverable.

- [x] Safe domestic hot water boost:
  - start only when the registers exist and are writable,
  - target temperature and runtime limits,
  - persistence before the first write,
  - rollback on start failures,
  - restoration on cancel, timeout, target reached and restart.
- [x] Room temperature forwarding to building-management registers:
  - configured HA sensors only,
  - limit checks from register metadata,
  - tolerance against write noise,
  - cyclic and event-based updates.
- [x] Documented PV/building-management examples with an ownership note and
  write protection recommendations.
- [x] The optional PV-surplus DHW energy manager is implemented. Broader
  tariff/PV/battery control remains a separate proposal requiring:
  - unambiguous register ownership,
  - minimum runtimes,
  - hysteresis,
  - write interval limiting,
  - no competition with existing energy managers.
- [x] Heating curve UX:
  - `idm-heatpump-api` supplies min/max per register (`min_val`/`max_val`) and
    it is adopted unchanged; the integration does not duplicate device limits.
  - The heating curve step was corrected to 0.1. As a FLOAT register it got the
    default step of 0.5, even though its range is 0.1–3.5 — common values such
    as 0.3 fell between two steps.
  - `heating_curve`, `parallel_shift`, `setpoint_flow_constant` and
    `setpoint_flow_cooling` are created disabled for new installations. Existing
    entities stay unchanged.
  - Grouping through a dashboard example per heating circuit
    (`docs/examples/dashboard-idm-heating-circuit.yaml`); the device page in
    Home Assistant sorts alphabetically and has no sub-groups.

### Phase 3 – architecture and the future of Modbus in Home Assistant

The shared Home Assistant provider and private tmodbus fallback are implemented.
Remaining transport work concerns hardware validation, not a missing provider.

- [x] The current integration stays encapsulated behind `idm-heatpump-api` and
  the central coordinator.
- [x] Platform files do not introduce direct Modbus transports.
- [x] The manifest pins the tested API version reproducibly.
- [x] Implement a backend-neutral transport contract with FC03, FC04, FC16,
  endpoint validation and redacted capabilities.
- [x] Wire up `IdmModbusConnectionClient` as the production adapter and run raw
  I/O through `modbus-connection>=4.12.7` and `tmodbus[async-serial]>=1.1.0`. The
  path ships for the first time with `0.11.0-beta.1`.
- [x] Pin `idm-heatpump-api[web]==2.28.2` for device logic. The API owns its
  exception hierarchy and accepts the injected transport without importing or
  installing pymodbus.
- [x] Diagnose the private per-entry socket ownership and the missing central
  sharing as `owns_socket=True` / `supports_shared_connection=False`.
- [x] Validate ordinary read-only tmodbus polling, the web supplement and
  redacted diagnostics on the maintainer Navigator 10; no write tests were run.
- [ ] Validate an intentional connection loss/reconnect and repeat the transport
  smoke test on Navigator 2.0/Pro hardware.
- [x] Structure `idm-heatpump-api` transport-neutrally and provide a public I/O
  contract: since `1.0.1` the API exports the runtime-checkable protocol
  `IdmModbusTransport`, and `IdmModbusClient` accepts the transport through the
  public parameter `transport=`. The register model, encoding/decoding, batch
  planning and error classification stay in the API.
- [x] Remove the pymodbus compatibility pin with API `2.0.0`; caller-supplied
  transports use the API's own exception hierarchy.
- [x] Evaluate the component/planning module of `modbus-connection`
  (`modbus_connection.model`) as a replacement for batching and decoding in
  `idm-heatpump-api`. Result: do not implement — the register map fits
  completely (586/586 data points, 0 decoding deviations), but the read planning
  merges the three documented logical overlaps into one request, while the
  register invariants require them to be requested individually. Measurement and
  re-evaluation criterion: `docs/dev/component-model-evaluation.md`.
- [x] Implement the central Home Assistant connection provider once the
  interface is stably documented for custom integrations. Home Assistant
  2026.10 publishes it (`modbus.async_get_unit` /
  `async_get_temporary_unit`, shared and reference-counted per entry and
  unit); `modbus_shared_transport.py` claims it, negotiates the endpoint's
  timeout and pacing floors per unit and reports
  `owns_socket=False` / `supports_shared_connection=True`. The private
  per-entry socket stays the fallback (older releases, unloadable `modbus`
  component, conflicting claim) and the config-flow probe path. The API
  2.15.0 `connects_lazily` contract covers the wire opening with the first
  request.
- [ ] Validate the shared link on real hardware (read-only): live Navigator,
  deliberate connection loss/reconnect while another holder shares the
  connection, several entries on one controller.
- [ ] Plan the migration of existing users separately, should the central
  shared-connection model later become the only recommended path.
- [x] Adopt child devices for the device hierarchy. Home Assistant 2026.9
  introduces `ChildDeviceInfo` with `parent_device_id` and
  `async_get_or_create_child()`, and draws the line explicitly: `via_device_id`
  describes *connectivity* — one device reached through another — while a child
  device describes *composition*, the logical parts of a single product. Since
  `0.16.0-rc.2` the heating circuits, the optional modules and the rooms are
  child devices; the zone module stays an ordinary `via_device_id`-linked device
  because it is separate hardware wired to the controller, and because a child
  device can't be the parent of another child device — the rooms below it need a
  real device as their parent.
- [x] Historical milestone: keep 2026.8 working during the initial adoption. `device_hierarchy.child_devices_supported()`
  probes the API and falls back to the previous `via_device_id` links, so the
  minimum at that time stayed 2026.8.1. The current minimum is 2026.11.0. The fallback is not a dead end: Home Assistant
  converts a device whose identifiers already exist into a child device and
  keeps its device ID, so the switch costs no entity, area or automation. This
  was verified end to end against a real 2026.9 device registry, upgrading from
  a `via_device_id` hierarchy with every device ID preserved.

## Safety rules for all new write features

Every new write feature must meet these criteria:

1. The register is known, writable and centrally defined.
2. Values are validated against register metadata or conservative integration
   limits.
3. Rapidly changing input values are throttled or hysteresis-controlled.
4. For temporary operating changes, the previous state is persisted beforehand.
5. Errors lead to clear Home Assistant errors, not to silent aborts.
6. Tests cover success, invalid values, communication errors, restoration and
   restart recovery.
7. The documentation explains the benefit, the limits and the possible effects
   on the installation.

## Open data points before further readings

### Instantaneous COP

The instantaneous COP is implemented as soon as simultaneous electrical and
thermal power registers are available and not marked unused. The sensor stays
deliberately defensive: while the system is idle, when sources are missing, or
when the power is too low to be reliable, no value is published.

### Flow temperature deviation

At **heating circuit level** the deviation is implemented: `hc_{x}_flow_temp`
minus `hc_{x}_setpoint_flow_temp` compares two registers of the same heating
circuit, and the setpoint calculated by the heating curve is unambiguous for
that circuit. Sentinel values (`0.0` while idle, `-1.0` for a heating circuit
that is not configured) run through the central `is_register_unused` filter, and
the sensor then reports `unavailable`.

At **heat pump level**, `calculated_hp_flow_deviation` is implemented using
the highest active circuit setpoint, and only in pure heating mode. There is
no known dedicated heat-pump flow-setpoint register. Cascade and additional
controller-family field confirmation remain open.

### Binary register semantics

Binary registers still have to be verified against real Navigator 2.0,
Navigator 10 and Navigator Pro installations, in particular for active-low,
sentinel or firmware-dependent special values.

## Next concrete TODOs

See the prioritized [current action list](open-work-audit.md#current-next-actions).
The next software investigation is GLT entity recovery (#493), followed by
capture-backed Navigator 1.7/nav20 parser work (#577). Shared-link, binary,
COP and maximum-plant hardware validation remain separate evidence tasks.
