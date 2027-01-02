# AGENTS.md — IDM Heatpump for Home Assistant

This file provides guidance for AI assistants working on this codebase.

## Project Overview

**IDM Heatpump** is a Home Assistant custom integration for controlling and monitoring IDM Navigator 1.0 / 1.7 / 2.0 / 10 / Pro heat pumps via Modbus TCP and an optional local web supplement (the 1.x controllers are served over Modbus coils, the 2.0/10/Pro families over the register map plus the web interface). It is an unofficial community project providing 100% local control (no cloud dependency).

- **Domain**: `idm_heatpump`
- **Current Version**: `0.48.0-b4` (source-tree manifest; [latest stable release](https://github.com/Xerolux/idm-heatpump-hass/releases/latest))
- **Quality Scale**: Platinum (self-assessed against Home Assistant's integration quality scale: every rule done or legitimately exempt, pinned by `tests/test_quality_scale.py`)
- **License**: MIT
- **Min HA Version**: 2026.11.0 (the 2026.8.1–2026.10 line stays on integration 0.24.x)
- **Python**: 3.14+ (Home Assistant 2026.11 requires `>=3.14.2`)
- **Direct Modbus Runtime**: `modbus-connection>=4.12.7`, `tmodbus[async-serial]>=1.1.0`
- **Device Logic**: `idm-heatpump-api[web]==2.29.1` (owns its own exception hierarchy; pymodbus is no longer a dependency)
- **Completed audit**: `docs/dev/code-audit-2026-09.md` — the September 2026 full-read audit.
  Every work package shipped (D5 was attempted and closed as won't-fix); the document stays as
  the historical record of what was reviewed and why each change was made. The 0.20.0 web-first
  line is documented (and closed) in `docs/dev/ws-first-roadmap.md`.

---

## Repository Structure

```
/
├── custom_components/idm_heatpump/   # Main integration package
│   ├── __init__.py                   # Domain setup, platform loading, entry lifecycle
│   ├── manifest.json                 # Integration metadata & HA version requirements
│   ├── const.py                      # Constants, enums, option keys, defaults
│   ├── config_flow.py                # Discovery, onboarding, model selection, reconfiguration and web-only fallback
│   ├── config_flow_options.py        # Five configuration areas, sections and shared validation
│   ├── config_flow_probe.py          # Shared endpoint validation, connection probes and live detection
│   ├── config_flow_schemas.py        # Selectors built on demand for each form
│   ├── connection_entities.py         # Diagnostic entities: effective connection mode + web liveness
│   ├── assist_agent.py               # Deterministic local Assist agent (conversation entity, German/English/French)
│   ├── conversation.py               # Conversation platform wiring for the Assist agent
│   ├── dashboard_generator.py        # Plant dashboard YAML composed from live entity registry IDs
│   ├── manual_writes.py             # Entry-local pending control values, readback checks and bounded retries
│   ├── coordinator.py                # DataUpdateCoordinator (polling, web supplement, writes)
│   ├── entity.py                     # Base entity class (IdmEntity)
│   ├── device_hierarchy.py           # Opt-in sub-device scopes, placement and registry wiring for the entity hierarchy
│   ├── sensor.py                     # Sensor platform (Modbus + web-only sensors)
│   ├── binary_sensor.py              # Binary sensor platform
│   ├── number.py                     # Number platform (setpoints, GLT values)
│   ├── select.py                     # Select platform (mode registers)
│   ├── switch.py                     # Switch platform (boolean writable registers)
│   ├── climate.py                    # Climate platform (heating circuits, zone-module rooms)
│   ├── water_heater.py               # Water heater platform (DHW setpoint)
│   ├── bridge_entities.py            # Optional EEBUS diagnostics and local revocation
│   ├── button.py                     # Button platform (acknowledge errors)
│   ├── calendar.py                   # Calendar platform (read-only controller time programs, Navigator 10 web)
│   ├── services.py                   # Custom HA services (set_system_mode, acknowledge_errors, write_register, generate_dashboard)
│   ├── services.yaml                 # Service schema definitions
│   ├── diagnostics.py                # HA diagnostics export
│   ├── advisor_simulation.py       # Read-only scenarios, building observations and forecast scoring
│   ├── optimizer.py                # Local observation and admin history, no control path
│   ├── bridge_api.py               # Opt-in power and tariff reads and separate experimental 4108 control
│   ├── repairs.py                    # Repair flows (e.g. missing web PIN)
│   ├── registers.py                  # Collects entity descriptions from idm-heatpump-api
│   ├── library_adapter.py            # Adapter between idm-heatpump-api and HA EntityDescriptions
│   ├── model_resolution.py           # Pure rules deciding the Navigator model and register map from probe/stored/web/override
│   ├── modbus_client.py              # API client adapter routing raw I/O through the local transport
│   ├── modbus_transport.py           # Backend-neutral contract + modbus-connection/tmodbus implementation
│   ├── modbus_shared_transport.py    # Claims Home Assistant's shared Modbus connection, private-socket fallback
│   ├── request_metrics.py            # Passive request-level transport timing and counts (0.27/WP1)
│   ├── telemetry_entities.py        # Opt-in matching firmware sensor, removed on withdrawal
│   ├── firmware_notice.py           # Per-version persistent acknowledgement of unconfirmed community observations
│   ├── firmware_observations.py     # Independent opt-in firmware metadata queries without myIDM or operating data; last answer and check outcome persist in entry.data
│   ├── telemetry.py                 # Explicit plant-only consent, persisted aggregates and daily IDM Tools reports
│   ├── fleet.py                     # Separate idm-fleet-v1 consent and post-consent heating interval comparison
│   ├── cloud_scheduler.py           # One shared per-minute timer for telemetry and firmware observations

│   ├── network_scan.py               # Config-flow subnet scan for Modbus TCP endpoints (port probe + reverse DNS)
│   ├── versions.py                   # Runtime dependency versions for logs, sensors, and diagnostics
│   ├── ha_compat.py                  # Version-tolerant imports across the supported HA range (vol/probatio, moved enums)
│   ├── recovery_watchdog.py          # Self-healing reload for entries in setup retry once the endpoint answers again
│   ├── adapter_descriptions.py       # HA description helpers (icons, device classes)
│   ├── adapter_enums.py              # Enum slug maps and translation keys
│   ├── entity_names.py               # Entity translation keys, placeholders and canonical English names
│   ├── entity_names_i18n.py          # Per-language entity-name override tables beyond EN/DE (seven published languages); the generator publishes them
│   ├── adapter_names.py              # German entity names (source of truth for the de translations)
│   ├── adapter_registers.py          # Register-map filtering by model
│   ├── adapter_glt.py                # GLT measurement detection helpers
│   ├── web_data.py                   # Optional local Navigator web supplement client
│   ├── web_demand_reason.py          # Demand-reason extraction from the Nav 10 WebSocket home/detail frame
│   ├── web_demand_reason_entities.py # Entities publishing the controller demand reason / PV flag
│   ├── room_temp_forwarding.py       # Forward HA room temperatures (per circuit) and humidity (global) to GLT registers
│   ├── room_forwarding_entities.py  # Runtime switches for room temperature forwarding: master pause, per-source toggles
│   ├── external_power_forwarding.py  # Optional PV, consumption and battery forwarding to IDM GLT registers
│   ├── knx_catalog.py                # IDM KNX communication objects (from the ETS example project) + group address arithmetic
│   ├── temperature_plausibility.py   # Re-export of the API's uninitialized-temperature band (≤ -300 °C = sensor not present)
│   ├── knx_bridge.py                 # Optional KNX bridge: knx.send / knx.event_register through the HA KNX integration
│   ├── internal_messages.py          # Human-readable labels for internal message codes
│   ├── log_filter.py                 # Filters the library's retry-exhaustion warnings while a connection is down
│   ├── error_messages.py             # Classifies communication/write errors into repair issues and translation keys
│   ├── config_guard.py              # Saved setpoint reference; deviations feed a repair issue and the config_drift sensor
│   ├── config_guard_entities.py     # The config_drift sensor
│   ├── plant_models.py               # Heat-pump model catalogue (series → model) offered in the config flow
│   ├── polling_plan.py               # Entity-aware polling: narrows the poll to what enabled entities and declared consumers need
│   ├── calculated_sensors.py         # Derived sensors computed from one snapshot (COP, deltas, flow deviation)
│   ├── differential_circuits.py      # Opt-in differential circuit semantics and description filtering
│   ├── operation_analysis.py         # Restart-safe cycle, defrost and operating-share analysis
│   ├── operation_entities.py         # Sensors publishing that analysis
│   ├── plant_history.py              # Daily tank-temperature and fault-flag history behind two health checks
│   ├── maintenance.py               # Maintenance interval on the controller's run-hour counters (baseline, reminder)
│   ├── maintenance_entities.py      # The maintenance_hours_remaining sensor
│   ├── cycling_analysis.py            # Pure cycling figures behind the conspicuous-cycling marker
│   ├── plant_events.py               # Detects compressor/defrost/mode/fault/message edges between two snapshots and fires idm_heatpump_event
│   ├── device_trigger.py             # Device triggers offering the plant events on the entry's main device
│   ├── predictive_advisor.py         # Read-only predictive advisor framework (recommendations, confidence, capabilities, data quality)
│   ├── predictive_advisor_entities.py # Advisor status/recommendation sensors and optimization-available binary sensor
│   ├── advisor_analytics.py          # Persistent advisor models: rolling baselines, COP map, building regressions
│   ├── advisor_engine.py             # Producer orchestration: anomalies, heating curve, DHW window, 24 h plan
│   ├── advisor_inputs.py             # Shared unit-aware input normalization for advisor models and quality
│   ├── advisor_evidence.py           # Shared history, period changes and observed optimization review
│   ├── advisor_titles.py             # Localized recommendation titles (stable keys, DE/EN rendering)
│   ├── cop_plausibility.py           # Shared COP-sample plausibility guard for the advisor and AI learner (#610)
│   ├── advisor_operation_reason.py   # Composes the why-is-the-heat-pump-running explanation
│   ├── whats_new.py                  # One-time release notice in Home Assistant Repairs
│   ├── energy_manager.py              # Optional, fail-closed PV surplus DHW automation
│   ├── energy_statistics.py           # Persistent electrical/thermal energy and COP totals
│   ├── energy_statistics_entities.py  # Home Assistant entities for energy statistics
│   ├── energy_ledger.py               # Day-by-day energy ledger behind the period figures (yesterday, season, standby, heater share)
│   ├── energy_trends.py               # Pure trends and comparisons over the ledger's day records (standby trend, mild-day heater, season efficiency, DHW year compare)
│   ├── reference_heater.py            # Pure reference gas/oil heater estimate behind the season comparison
│   ├── health_monitor.py              # Optional read-only health checks, report and 0-100 score
│   ├── annual_report.py               # Read-only plant summary report (energy/COP/operation) for generate_plant_report
│   ├── service_report.py              # Redacted installer report in diagnostics
│   ├── ai_cloud.py                   # HA AI Task and opt-in cloud topic ranking with a privacy boundary
│   ├── ai_learning.py                # Bounded local statistical baselines
│   ├── heatpump_insights.py           # Six pure read-only diagnostic analyses stored with every AI report (`facts["insights"]`)
│   ├── ai_advisor.py                # Experimental read-only report generation and bounded history
│   ├── ai_advisor_entities.py       # AI report sensor and explicit report buttons
│   ├── comfort_advisory.py            # Optional read-only heating/weather recommendations
│   ├── comfort_scheduler.py           # Optional exclusive heating comfort schedule
│   ├── dhw_boost.py                  # Restart-safe domestic hot water boost state machine
│   ├── dhw_boost_services.py         # start_dhw_boost / cancel_dhw_boost handlers
│   ├── time_programs.py             # Pure parsing of the Navigator 10 controller time programs (ttw/tt1)
│   ├── web_time_programs.py         # Read-only observer for the controller time programs (tree hourly, values every 10 min)
│   ├── web_binary_sensors.py         # Binary sensors from the web supplement
│   ├── web_status_entities.py        # Controller-clock sensor from the web status/overview frame
│   ├── web_history.py             # Response shapes of the two read-only history services (logged history, statistic history)
│   ├── web_control_entities.py       # Web-only controls: mode select, DHW setpoint, acknowledge (Phase 4)
│   ├── web_climate_entities.py       # Web-only climate and water-heater cards + register-named write routing
│   ├── binary_semantics.py           # Maps register semantics onto binary sensor device classes
│   ├── adapter_metadata.py           # Explicit per-register HA metadata overlay (German names, steps, precision)
│   ├── controller_stats_reference.py # Reference values for controller statistics
│   ├── icons.json                    # Entity icon mappings
│   ├── strings.json                  # UI strings for config flow & services
│   ├── quality_scale.yaml            # Quality-scale readiness record (every rule of the current scale; pinned to the official rule set by tests/test_quality_scale.py)
│   └── translations/
│       ├── de.json                   # German translations
│       └── en.json                   # English translations
│
├── tests/                            # Pytest test suite
│   ├── conftest.py                   # Shared fixtures and HA/API/Modbus runtime stubs
│   ├── test_adapter_helpers.py
│   ├── test_assist_agent.py
│   ├── test_bridge_diagnostics.py    # Bridge range, reporting and revocation
│   ├── test_binary_semantics.py
│   ├── test_build_pages.py
│   ├── test_calculated_sensors.py
│   ├── test_cop_plausibility.py
│   ├── test_differential_circuits.py
│   ├── test_advisor_simulation.py  # Virtual actions, reports and exclusion tests
│   ├── test_optimizer.py           # Native observation, consent, blocking and journal imports
│   ├── test_bridge_api.py          # Bridge credentials, revocation, power, prices and limited control
│   ├── test_changelog_consolidation.py
│   ├── test_changelog_style.py        # Release-notes style: upgrade-notes block first, closed header set, 60-word bullets (sections after 0.23.0)
│   ├── test_config_flow.py
│   ├── test_config_flow_input_retention.py  # A config-flow form shown again keeps the submitted values
│   ├── test_connection_entities.py
│   ├── test_dashboard_generator.py
│   ├── test_const.py
│   ├── test_controller_stats_reference.py
│   ├── test_coordinator.py
│   ├── test_cross_repo_contract.py
│   ├── test_dependency_pins.py
│   ├── test_device_hierarchy.py
│   ├── test_device_hierarchy_cleanup.py
│   ├── test_device_hierarchy_optional_modules.py
│   ├── test_dhw_boost.py
│   ├── test_dhw_boost_services.py
│   ├── test_time_programs.py
│   ├── test_web_time_programs.py
│   ├── test_time_program_entities.py
│   ├── test_annual_report.py
│   ├── test_energy_manager.py
│   ├── test_energy_statistics.py
│   ├── test_energy_ledger.py
│   ├── test_energy_trends.py        # Pure ledger trends: window boundaries, thresholds and gates
│   ├── test_reference_heater.py     # Reference heater estimate: gas/oil math and config guards
│   ├── test_health_monitor.py
│   ├── test_plant_history.py         # Day records, the two evaluations and the snapshot folding
│   ├── test_maintenance.py         # Counter choice, baseline, reminder, sensor, service and fix flow
│   ├── test_service_report.py
│   ├── test_ai_advisor_extended.py
│   ├── test_ai_cloud.py
│   ├── test_ai_report_integrity.py
│   ├── test_ai_analysis_quality.py
│   ├── test_advisor_evidence.py
│   ├── test_ai_advisor.py
│   ├── test_ai_advisor_concept_features.py  # Short summary, report delta, dry-run previews, helper blocks
│   ├── test_heatpump_insights.py     # The six pure read-only insights and their wiring into the report facts
│   ├── test_comfort_advisory.py
│   ├── test_comfort_scheduler.py
│   ├── test_external_power_forwarding.py
│   ├── test_solaredge_glt_templates.py
│   ├── test_diagnostics.py
│   ├── test_diagnostics_privacy.py
│   ├── test_documentation_language.py
│   ├── test_documentation_versions.py
│   ├── test_entity.py
│   ├── test_entity_metadata_catalog.py
│   ├── test_entity_naming.py
│   ├── test_entity_profiles.py
│   ├── test_entity_translations.py
│   ├── test_error_messages.py
│   ├── test_config_guard.py         # Saved setpoints, deviations, issue, service, fix flow and export
│   ├── test_humidity_forwarding.py
│   ├── test_guided_config_flow.py
│   ├── test_init.py
   ├── test_internal_messages.py
│   ├── test_knx_bridge.py
│   ├── test_knx_catalog.py
│   ├── test_knx_evidence.py
│   ├── test_knx_generator_parity.py
│   ├── test_knx_group_address_export.py
│   ├── test_library_client.py
│   ├── test_log_filter.py
│   ├── test_manifest_categories.py  # Manifest categories: pinned values and the shape hassfest/HACS accept
│   ├── test_manual_writes.py        # Deferred control changes: the controller's echo, external changes, protection
│   ├── test_modbus_client.py
│   ├── test_modbus_shared_transport.py
│   ├── test_modbus_transport.py
│   ├── test_network_scan.py
│   ├── test_model_resolution.py
│   ├── test_operation_analysis.py
│   ├── test_operation_entities.py
│   ├── test_cycling_analysis.py     # Pure cycling figures: boundaries, windows and the assessment
│   ├── test_advisor_analytics.py
   ├── test_advisor_titles.py
│   ├── test_advisor_engine.py
│   ├── test_advisor_operation_reason.py
│   ├── test_predictive_advisor.py
│   ├── test_pages_seo.py
│   ├── test_platforms.py
│   ├── test_plant_models.py
│   ├── test_plant_events.py          # Edge detection between snapshots and the bus tracker
│   ├── test_platforms_climate.py
│   ├── test_platforms_navigator17.py
│   ├── test_device_trigger.py        # Plant-event device trigger listing and attachment
│   ├── test_polling_manager.py
│   ├── test_polling_plan.py
│   ├── test_quality_scale.py         # Pins quality_scale.yaml to the official HA rule set and the manifest tier
│   ├── test_register_reference_parity.py
│   ├── test_registers.py
│   ├── test_recovery_watchdog.py
   ├── test_request_metrics.py
│   ├── test_release_contract.py
│   ├── test_auto_patch_release.py      # Explicit stable patch release authorization and fail-closed tag reservation
│   ├── test_release_support_callout.py # Sponsorship and star links in automatic and curated notes
│   ├── test_release_discussion.py
│   ├── test_repairs.py
│   ├── test_room_temp_forwarding.py
│   ├── test_scale_load.py
│   ├── test_setpoint_mode_consistency.py  # Room target, presets and advisor follow the circuit mode (#890)
│   ├── test_sensitive_data.py
│   ├── test_services.py
│   ├── test_technician_reference.py     # Bilingual technician fields match the inspection API
│   ├── test_temperature_plausibility.py
│   ├── test_translation_parity.py
│   ├── test_firmware_notice.py
│   ├── test_firmware_observations.py
│   ├── test_telemetry_entities.py
│   ├── test_cloud_load_spreading.py
│   ├── test_telemetry.py
│   ├── test_versions.py
│   ├── test_web_binary_sensors.py
│   ├── test_web_capture_script.py      # Contract of the user-facing web capture tool
│   ├── test_whats_new.py
│   ├── test_web_data.py
│   ├── test_web_demand_reason.py
│   ├── test_web_status_entities.py
│   ├── test_web_history.py
│   ├── test_web_system_entities.py
│   ├── test_web_control_entities.py
│   ├── test_web_climate_entities.py
│   ├── test_wiki_coverage.py         # Source-review fingerprints, bilingual publication and action coverage
│   ├── test_wiki_changelog.py
│   └── test_wiki_stability_page.py
│
├── tests_ha/                         # Real-Home-Assistant smoke tests (audit E1)
│   ├── conftest.py                   # Boots a genuine HA in a temp config dir, fake Modbus client
│   └── test_smoke_entry_lifecycle.py # Setup, reload, unload, task-leak and entity-registration checks
│
├── scripts/                          # Maintenance & generation scripts (python scripts/<name>.py)
│   ├── check_dependency_pins.py      # Reports/rewrites runtime pins across every PIN_DOCUMENTS file
│   ├── check_documentation_language.py # Reports German prose outside the exempt German locations
│   ├── check_sensitive_data.py       # Credential/personal-data scan (run by sensitive-data-guard.yml)
│   ├── consolidate_changelog.py      # Folds prerelease changelog sections into the stable section
│   ├── generate_entity_translations.py # Writes the entity blocks in strings.json + translations
│   ├── generate_solaredge_glt_templates.py # Explicit-source SolarEdge GLT YAML and mapping generator
│   ├── idm_web_capture.py            # User-facing read-only web evidence capture (ZIP for issue reports)
│   ├── eval_ai_advisor.py            # Offline AI advisor evaluator: fixed scenarios through report, guard and payload preview (no network)
│   ├── generate_heat_pump_model_page.py # Writes the bilingual wiki page listing every catalogue model (--check in tests)
│   └── (further generators)          # Register reference, KNX group addresses/export parity, guided-flow
│                                      # translations, metadata catalog, social card, pages build, release
│                                      # discussion publishing — see the scripts/ directory
│
├── docs/                             # Documentation & wiki
│   ├── wiki/                         # Complete wiki (installation, config, entities...)
│   │   └── de/                       # German wiki mirror (one file per English page)
│   ├── CONTRIBUTING.md
│   ├── CHANGELOG.md
│   ├── SECURITY.md
│   └── CODE_OF_CONDUCT.md
│
├── .github/
│   ├── workflows/                    # CI/CD workflows
│   └── ISSUE_TEMPLATE/
│
├── hacs.json                         # HACS configuration
├── mypy.ini                          # Strict mypy config
├── pytest.ini                        # Pytest config
└── README.md                         # Main README (German + English)
```

---

## Architecture

```
Home Assistant
    │
    ├── IdmCoordinator (DataUpdateCoordinator) [coordinator.py]
    │       │
    │       ├── IdmModbusConnectionClient (modbus_client.py)
    │       │       ├── idm-heatpump-api 2.29.1 (device logic)
    │       │       ├── SharedModbusUnitTransport (HA shared connection)
    │       │       └── ModbusConnectionTransport (modbus-connection + tmodbus socket, fallback/probe)
    │       │
    │       ├── Entity Descriptions from registers.py / library_adapter.py
    │       │
    │       └── Optional IdmWebSupplement (web_data.py)
    │
    ├── Platforms: sensor, binary_sensor, number, select, switch,
    │              climate, water_heater, button, conversation, calendar
    │              (calendar is an optional platform, gated on the time-program and
    │              time-program-calendar options)
    │       ├── sensor/binary_sensor/number/select/switch extend IdmEntity [entity.py]
    │       │   → CoordinatorEntity (register-backed, unused-register filtering)
    │       └── climate/water_heater/button extend CoordinatorEntity (+ shared device_info)
    │           (multi-register or action entities)
    │
    ├── Services [services.py]
    │       ├── set_system_mode
    │       ├── set_controller_clock
    │       ├── acknowledge_errors
    │       ├── write_register
    │       ├── set_external_climate
    │       ├── set_external_power
    │       ├── get_logged_history / get_statistic_history
    │       ├── start_dhw_boost / cancel_dhw_boost
    │       ├── export_knx_group_addresses
    │       ├── generate_ai_report
    │       ├── export_ai_dashboard
    │       └── generate_dashboard
    │
    ├── Repairs [repairs.py]
    │       └── web_pin_missing
    │
    └── Diagnostics [diagnostics.py]
```

### Key Design Patterns

1. **Entity Inheritance**: All Modbus-backed entities extend `IdmEntity` (from `entity.py`), which extends `CoordinatorEntity`. Web-only sensors extend `CoordinatorEntity` directly.

2. **Library-first Register Definitions**: Register metadata (address, data type, read/write, etc.) is sourced from `idm-heatpump-api`. The integration enriches it with German names, icons, device classes, and translation keys via `library_adapter.py`.

3. **Batch Reading**: The library groups consecutive register addresses into batches for efficient Modbus TCP reads.

4. **Resilient Polling**: `IdmCoordinator._async_read_registers_resilient()` bisects register ranges on Modbus exception code 2 (`Illegal Data Address`) so unsupported optional registers are isolated without breaking the whole poll.

5. **Transport Adapter**: `IdmModbusConnectionClient` subclasses the pinned API client and replaces its raw-I/O hooks. Register metadata, batching, decoding, model detection and write safety remain in `idm-heatpump-api`; FC03/FC04/FC16 socket I/O uses `ModbusConnectionTransport` and tmodbus.

6. **Async I/O**: All Modbus and web communication is async. The adapter keeps the API request lock, and `modbus-connection` serializes physical requests and reconnects on demand.

7. **Socket Ownership**: Each config entry claims a unit on Home Assistant's shared Modbus connection (`modbus.async_get_unit`, reference-counted per entry, requests of all holders serialized behind one link lock) via `modbus_shared_transport.py`, reporting `owns_socket=False` / `supports_shared_connection=True`. Whenever the shared claim fails (unloadable `modbus` component, conflicting link settings), the entry owns a private tmodbus-backed socket (`supports_shared_connection=False`). The config-flow probe always uses the private short-lived socket.

8. **Optimistic Updates**: Write operations update the coordinator data immediately before the device confirms the change.

9. **Connection Modes**: The `connection_mode` option picks `auto` (default), `modbus_web`, `web_only` or `modbus_only`. `web_only` is the fallback when Modbus is unavailable but a web PIN is configured — since 0.20.0 it is controllable, not just readable (mode select, DHW setpoint, acknowledge, heating-circuit setpoints, climate/water-heater cards). The Navigator 10 supplement speaks a WebSocket on port 61220 while Navigator 2.0 uses plain HTTP, and web values are bridged into the register snapshot so calculated sensors and KNX serving also work from web data.

10. **Answers for the whole endpoint**: Modbus exception codes 10/11 (0x0A/0x0B) come from a proxy that reached no device, not from the controller. The transports raise them as `IdmTransportError` — the API then fails the read as a connection problem without its per-register fallback, which would retire the registers of a poll group after three polls (Xerolux/modbridge#278). `classify_write_error` reports them as `write_connection_failed`, and when a connection outage ends the coordinator calls the library's `reset_failed_registers()` for registers it is not already skipping as unsupported. Acknowledge and Server Device Busy (5/6) stay `IdmDeviceError` so the API retries them in place; since idm-heatpump-api 2.26.0 the API raises them after those retries without the per-register fallback, and a model-detection probe answered either way fails detection instead of reporting a register as not implemented.

---

## Modbus Register System

Registers are sourced from `idm-heatpump-api` and support the data types defined there (typically `FLOAT`, `UCHAR`, `INT16`, `UINT16`, `BOOL`, `BITFLAG`).

- **Read input registers**: function code 04 (API chooses the register type; tmodbus performs raw I/O)
- **Read holding registers**: function code 03 (API chooses the register type; tmodbus performs raw I/O)
- **Write holding registers**: function code 16 (encoded and safety-checked by the API, transmitted by tmodbus)
- **Batch size**: configured by the library
- **Local filtering**: `adapter_registers.py` removes registers known to be unsupported on a specific Navigator family (e.g. Navigator 2.0).

Never hardcode Modbus register addresses in platform files. Service-specific registers that do not exist in the library map should be defined as constants in `const.py` and referenced from there.

---

## Development Commands

### Running Tests
```bash
pytest tests/
```
The `pytest.ini` disables `homeassistant` and `socket` plugins. Tests use stubs from `conftest.py` for `modbus-connection`, tmodbus and the entire Home Assistant package tree; `idm-heatpump-api` is installed for real.

Coverage is a gate, not a report: CI runs the suite with `--cov-fail-under=100` (quality-scale rule
`test-coverage`) — every statement of the integration is reached by a test, and a line that truly cannot
be reached carries a justified `# pragma: no cover - ...` (there are only a handful). A second run with
`--cov-fail-under=100` covers the config flow (`config-flow-test-coverage`) and names all four modules it
lives in: `config_flow`, `config_flow_options`, `config_flow_schemas` and `config_flow_probe`. A gate on
`config_flow.py` alone let the setup-dialog bugs of 0.44.1 and 0.44.3 through. Run them locally the same
way before pushing:

```bash
pytest tests/ --cov=custom_components/idm_heatpump --cov-fail-under=100
pytest tests/ --cov=custom_components.idm_heatpump.config_flow --cov=custom_components.idm_heatpump.config_flow_options --cov=custom_components.idm_heatpump.config_flow_schemas --cov=custom_components.idm_heatpump.config_flow_probe --cov-fail-under=100
```

The config-flow stubs in `conftest.py` return the form's `data_schema` and `description_placeholders`,
but `add_suggested_values_to_schema` is a passthrough: a re-show test that needs the values the user
sees captures the schema (see `rendered_defaults` in `tests/test_config_flow_input_retention.py`).

### Type Checking
```bash
mypy custom_components/idm_heatpump/
```
The project uses **strict mypy**: `mypy.ini` is plain `strict = true`, with no
disabled error code and no relaxed flag (quality-scale rule `strict-typing`).

Run it with the real runtime installed — Home Assistant plus the pinned
dependencies, as `python-quality.yml` does. Without them every `homeassistant`
import resolves to `Any` and mypy reports success without having checked the
integration against Home Assistant at all.

The real runtime lives in the git-ignored `test_ha/` venv (Python 3.14, Home
Assistant at the minimum supported version, the manifest requirements and
mypy). Recreate it and check through it with:

```bash
py -3.14 -m venv test_ha
test_ha/Scripts/python -m pip install homeassistant==2026.11.0 \
    "modbus-connection>=4.12.7" "tmodbus[async-serial]>=1.1.0" \
    "idm-heatpump-api[web]==2.29.1" mypy
test_ha/Scripts/python -m mypy custom_components/idm_heatpump/
```

Move the versions along with the manifest pins and the minimum HA version when
they change.

### Real-Home-Assistant Smoke Tests
```bash
test_ha/Scripts/python -m pytest tests_ha/
```
The smoke leg (audit package E1) runs against a genuine Home Assistant —
the unit suite in `tests/` stubs the whole `homeassistant` package, so
lifecycle bugs (unload leaks, registry or store misuse) are invisible to it.
`tests_ha/conftest.py` boots a real HA instance in a temporary config
directory whose `custom_components` is this repository, replaces the Modbus
client factory with a fake answering like a Navigator 10, and walks the
config entry through setup, reload and unload — including a no-leaked-tasks
assertion. CI runs it as the `smoke` job on every push and pull request.
It needs the same runtime as the mypy check above (Home Assistant plus the
manifest requirements installed in `test_ha/`).

Fill every form the smoke tests submit through the `frontend` fixture in
`tests_ha/conftest.py` (`frontend_submission`, `frontend.CLEARED`), never with bare `{}`
sections or hand-typed `""` values: the fixture applies the frontend's rules above, so a
submission that passes there is what a browser sends. Submitting `{}` sections hid the
empty-suggestion defect until the fixture existed.

### Linting
```bash
ruff check custom_components tests
```

### CI/CD (GitHub Actions)
- **ci.yml**: Runs the python-quality matrix (pytest, mypy, ruff; manifest-pinned + api-main) plus HACS validation and hassfest; its smoke leg adds the next Home Assistant beta as an advisory `experimental` matrix entry (`continue-on-error`) — move that version into the stable list once it is released
- **python-quality.yml**: Reusable workflow (workflow_call) with the actual lint/type/test steps
- **dependency-update.yml**: Reusable pipeline (workflow_call) that re-pins every runtime requirement (the exact API pin and the HA-owned transport minimum floors), regenerates the documents derived from those libraries, runs the quality gate (ruff, mypy, the suite with ci.yml's coverage gates at the minimum Home Assistant, real-HA lifecycle smoke tests, hassfest) and merges the pull request into main. It all happens in one job on the tree it produced — a pull request opened by automation starts no CI of its own, and a job checking out the pushed branch by name would be an untrusted checkout. A major bump is validated but held for review
- **dependency-freshness.yml**: Runs that pipeline daily at 04:00 UTC against PyPI
- **api-dependency-update.yml**: Runs the same pipeline when the API repository announces a stable release, before PyPI shows it
- **dependabot-auto-merge.yml**: Merges Dependabot's GitHub Actions pull requests once their checks are green
- **release.yml**: Validates tag/manifest/CHANGELOG, creates ZIP release artifacts, announces in Discussions
- **security.yml**: CodeQL (actions, python) + pip-audit
- **sensitive-data-guard.yml**: Runs `scripts/check_sensitive_data.py` on every push to keep credentials and personal data out of the repository
- **stale.yml**: Marks inactive issues/PRs as stale
- **pages.yml**: Deploys `docs/wiki/` + images to GitHub Pages

---

## Code Conventions

### Language
- **Write in English.** The changelog, release notes, release evidence, the
  wiki, developer notes, issue and pull request templates, commit messages, pull
  request descriptions, code comments and docstrings are English — including
  when the conversation that produced them was in German.
- German belongs only where it is a product feature: `README_de.md`, the Home
  Assistant `de` translations, the "Description (DE)" column of the generated
  register reference, and the German wiki mirror `docs/wiki/de/` — one German
  file per English wiki page, same filename, published at `/docs/de/<slug>/` on
  the website. English stays the source of truth: change the English page
  first, then carry the change into the German mirror in the same pull request.
  `scripts/check_documentation_language.py` exempts `docs/wiki/de/`. The
  GitHub wiki is deprecated — every page there is only a redirect note
  pointing to the website — and those redirect pages stay English-only.
- The changelog is kept version-to-version. When a stable version is cut,
  fold its prerelease sections into the single stable section with
  `python scripts/consolidate_changelog.py --version <x.y.z>`, then rework the
  draft: individual betas need not be named, but nothing that changed may be
  dropped by the fold. `tests/test_changelog_consolidation.py` fails the build
  while prerelease headings remain after their stable cut. This applies from
  `0.17.0` on; older history keeps the shape it was published with, and the
  per-beta record stays available in git and the GitHub prerelease tags.
  A prerelease line that is never promoted stable is folded into the next line's
  prerelease section instead (0.21.3-b1..b6 folded into 0.22.0-b1): same
  nothing-dropped rule, and the fold is editorial because the script only folds
  within one version.
- Release notes follow the *Release Notes Style* in `docs/CONTRIBUTING.md`
  for every section written after the `0.23.0` stable cut: an
  `### ⚠️ Upgrade notes` block leads the section (one-time resets, counters
  that start fresh, new options or entities worth enabling, rollback safety —
  at most five bullets, a lone rollback bullet is enough), then only the
  emoji headers that style defines, and bullets of about 60 words with a bold
  lead. `tests/test_changelog_style.py` fails the build otherwise; released
  sections keep the shape they were published with. "Nothing may be dropped
  by the fold" therefore means one such short bullet per change survives —
  not the full write-up of every beta.
- Released changelog sections stay as published; they are history. The rule
  applies to the unreleased entries and to the section of the version in the
  manifest.
- `python scripts/check_documentation_language.py` reports German prose;
  `tests/test_documentation_language.py` fails the build on it. New documents
  are covered automatically — declare an exception in `EXEMPT_FILES` only for
  documentation that is German on purpose.
- **Text that tooling emits is text this rule covers.** Prose baked into a
  workflow, a script or a template — release notes, issue bodies, generated
  reports — is English too, even though the language checker only reads Markdown
  and cannot see it.

### Python Style
- `from __future__ import annotations` at the top of every file
- Full type annotations everywhere (strict mypy)
- Async functions named `async_<action>()` (e.g. `async_update`, `async_setup_entry`)
- Private methods/attributes prefixed with `_`
- Constants in `UPPER_CASE`
- Enums inherit from `enum.IntEnum` or `enum.IntFlag`
- Use `math.isnan(x)` instead of `x != x` for NaN checks

### Adding New Entities

1. **Ensure the register exists in `idm-heatpump-api`** or is generated by `library_adapter.py`.
2. **Add rich metadata** (icon, device class, ranges) in `library_adapter.py` / `adapter_descriptions.py` if needed.
3. **Name it through the translations**, never through `name=` on the entity description:
   - add the English name to `ENGLISH_NAMES` in `entity_names.py` (register-backed entities)
     or to `DERIVED_NAMES` (calculated, operating-analysis and web entities);
   - add the German name to `adapter_names.py` for a register-backed entity — that table is the
     German source of truth — or as the second half of the `DERIVED_NAMES` pair;
   - run `python scripts/generate_entity_translations.py` to write the `entity` blocks in
     `strings.json`, `translations/en.json` and `translations/de.json`.
4. **Add icon** to `icons.json` if not using a default.
5. **Write tests** in `tests/test_platforms.py` or the relevant test file.

`tests/test_entity_translations.py` fails when an entity of the largest possible plant has no
translated name, when a name template uses a placeholder the entity does not supply, or when the
generated blocks are out of date. Heating circuits and zone rooms deliberately share one key each:
`hc_flow_temp` with `{circuit}`, `zone_room_temp` with `{zone}`/`{room}`.

### Adding New Services

1. Define the schema in `services.yaml`.
2. Implement handler in `services.py`.
3. Add translations to `strings.json`, `translations/en.json`, `translations/de.json`.
4. Write tests in `tests/test_services.py`.

### Error Handling
- Connection failures → `ir.async_create_issue()` with `IssueSeverity.WARNING`
- Write failures → raise `HomeAssistantError` with a translation key
- Invalid parameters → raise `ServiceValidationError`
- Never swallow exceptions silently
- Catch `Exception`, not `BaseException`, unless there is a very specific reason

### Versioning

- Run `python scripts/check_documentation_versions.py --update` after changing
  the integration version or dependency pins. CI, releases and Pages reject
  current documentation that disagrees with the manifest. The dependency
  workflow synchronizes those claims automatically; historical release notes
  and evidence keep their original versions. An installed release uses its
  tagged manifest, not the current development documentation.
- Version is defined **only** in `custom_components/idm_heatpump/manifest.json`
- Bump version there before creating a release and update `CHANGELOG.md`
- Pin the `idm-heatpump-api` requirement for every released integration version to the exact PyPI version that is current at release time or has been explicitly tested for that release. Do not publish a release with an open-ended API lower bound such as `idm-heatpump-api>=x.y.z`; the integration release and API version must remain a reproducible pair.
- When updating to a newer `idm-heatpump-api`, verify compatibility before widening or changing the pin, then document the tested API version in the changelog/release notes.
- Never bump a runtime pin by hand without checking PyPI first: `python scripts/check_dependency_pins.py` reports every pin that is behind, `--update` rewrites every updatable pin (`modbus-connection`, `tmodbus`, `idm-heatpump-api`) and every document that states them, and `--set name==version` pins a version the caller names. The daily `dependency-freshness.yml` workflow does exactly this, validates the result and merges it; the release workflow always refuses to publish stale runtime pins (no override). Automation never selects a pre-release for a stable pin — that is how the `4.0.0a3` alpha stayed pinned for two weeks — and it never merges a major bump on its own. `--set` therefore accepts stable versions only. A beta may pin an API release candidate that was explicitly tested: move the pin with the script's own rewrite logic (`_apply`) so every pin document changes together, as 0.28.4-b1 did for `2.17.0rc1`, and say so in the upgrade notes.
- A sentence that dates a change (`pymodbus is gone as of idm-heatpump-api 2.0.0`) is history and keeps its version. Those sentences are listed in `HISTORY_STATEMENTS` in `scripts/check_dependency_pins.py`; everything else naming a pin is rewritten. Do not write a document that states the current pin in a spelling the updater does not cover — `tests/test_dependency_pins.py` fails when one appears.
- A document that states the current pins belongs in `PIN_DOCUMENTS` in `scripts/check_dependency_pins.py`; `tests/test_dependency_pins.py` fails when a new one is missing there.
- `modbus-connection` and `tmodbus` are Home-Assistant-owned packages (HA's built-in modbus integration adopted them in 2026.10), so hassfest rejects exact pins for them: the manifest states minimum requirements whose floor is the validated transport pair — raise both floors together after a validating run, and never pick up a newer major automatically. **Home Assistant's core modbus integration exact-pins these packages itself** (see the core modbus manifest at the minimum supported and latest stable tags), so a floor above HA's own pin cannot be installed next to HA and hassfest rejects it; `check_dependency_pins.py` therefore uses the lower of those two pins as the ceiling — an upstream release HA has not adopted yet is reported as *held*, never as stale (2026-10-09: `modbus-connection` 4.12.4 on PyPI vs HA's then-`==4.12.3` pin blocked every release until this rule existed; two days later HA 2026.10.1 adopted 4.12.4 and the floor followed). A `>=` floor names the `modbus-connection` library version, not the integration version. The `tmodbus[async-serial]` extra is required even though this integration is TCP-only: since `modbus-connection` 4.7.0 the `modbus_connection.tmodbus` backend module imports `serialx` at module level, so importing the backend fails without it. Do not drop the extra to save the dependency.
- pymodbus is gone as of `idm-heatpump-api` 2.0.0 / integration 0.16.0. Do not reintroduce it: the API owns `IdmModbusError` and its subclasses, and this integration's transport maps `modbus-connection` errors straight onto them.

#### Prerelease naming

- **The integration uses SemVer tags:** `v0.16.0-beta.1`, `v0.16.0-rc.1`. The
  `manifest.json` version matches the tag without the `v`. This is what
  HACS/Marketplace and Home Assistant read, so it does not change.
- **Since 0.17.2 the short prerelease form is the convention:** iteration betas
  are tagged `-bN` (`v0.17.2-b6` … `v0.17.2-b14`, `v0.19.0-b1`). Both spellings
  are valid SemVer prereleases and the release workflow accepts either; prefer
  `-bN` for a numbered beta line and keep the tag, the manifest version and the
  `## [version]` changelog heading byte-identical.
- **`idm-heatpump-api` uses PEP 440:** `2.0.0b1`, `2.0.0a1`, `2.0.0rc1` — no
  hyphen, no dot before the number. PyPI normalises `2.0.0-beta.1` to `2.0.0b1`
  anyway, so writing the normalised form is the only way the tag, the
  `pyproject.toml` version, the PyPI filename and the manifest pin all read the
  same. Tag the API repository with the PEP 440 version (`v2.0.0b1`).
- **The manifest pins the exact published API version** in PEP 440 form,
  because that is what pip resolves. The manifest currently pins
  `idm-heatpump-api[web]==2.29.1`.

#### Release notes

- **Every release carries the support links.** The `Support` section is appended
  by `.github/workflows/release.yml` to both the generated and the curated
  release notes, so passing `release_notes` never drops it. The changelog keeps
  its own support header at the top of `docs/CHANGELOG.md`. Do not remove either
  when reworking release tooling, and keep the five links (GitHub Sponsors,
  Ko-Fi, Buy Me A Coffee, PayPal, Tesla referral) in step with
  `.github/FUNDING.yml`.

---

## Configuration Flow

The config flow (defined in `config_flow.py`) has these steps:

1. **user**: Menu choosing between `manual` entry and a network `scan`
2. **manual**: Integration name, host, port, slave ID, optional web PIN, Modbus proxy / web host. On a successful connection test the flow also reads the plant topology read-only (`detect_model`) and shows it on the review step; the detected heating circuits, zone count and cascade presence prefill the setup review
3. **scan / scan_results**: Optional subnet scan (`network_scan.py`): TCP probe of port 502 on every host (no Modbus bytes), reverse-DNS names in the result list; the picked IP prefills the manual step
4. **setup_review**: Confirm detection and optional write protection. Ask for a model only when needed.
5. **modbus_failed**: Offer web-only operation when a web PIN is available.
6. **reconfigure**: Edit the connection or model, run diagnostics or open the shared configuration areas.
7. **options_flow**: Plant and safety, energy and tariffs, sensors and forwarding, advice and AI, external interfaces. Explicit revocation manages bridge keys.

### Form rules the frontend imposes

The Home Assistant frontend starts every field from the schema's `suggested_value` and only then from its
`default`. On submit it drops an empty string **only at the top level**; a section goes out as one
object, so an empty value inside a section is sent and validated. A cleared entity picker fires
`undefined`, which is left out of the submission. Four rules follow from that, each pinned by tests:

- **Entity pickers prefill through `_entity_field_prefill`** (`config_flow_schemas.py`): a stored value
  becomes the suggestion and an unset one gets no marker at all — never a `default` (the user could not
  clear it) and never an empty suggestion (the frontend starts the field with `""`, sends it back inside
  the section and the entity selector rejects the whole area; an unset power source made the energy area
  unsavable in 0.44.0 to 0.44.3). `test_no_built_form_offers_an_empty_suggestion` in
  `tests/test_config_flow.py` walks every built form.
- **A form shown again keeps what was submitted.** Build a re-shown form from the submitted or stored
  data with `add_suggested_values_to_schema` — the recovery form, the manual step on a retry, the scan
  subnet, the telemetry consent, the bridge client address, the free-text plant model.
  `tests/test_config_flow_input_retention.py` renders each form through `rendered_defaults` and asserts
  the values.
- **The web-only fallback keeps the entry's choices.** A typed model override is stored, paused
  forwardings keep their sources (`_keep_inactive_sources`), and an explicit Modbus connection mode
  returns to `auto` so that the chosen web-only operation takes effect.
- **A form without a field keeps the stored value.** `_reconfigure_model_override` treats an absent model
  field as unchanged instead of resetting the override.

---

## Special Features

| Feature | File | Notes |
|---------|------|-------|
| Cascade support | `adapter_registers.py`, `coordinator.py` | Optional registers for multi-heatpump setups |
| Zone management | `config_flow.py`, `library_adapter.py` | Up to 10 zones × 8 rooms |
| Web supplement | `web_data.py`, `coordinator.py` | Optional local Navigator web data (Nav 2.0 / Nav 10 / Pro) |
| Web-only fallback | `__init__.py`, `config_flow.py` | Runs without Modbus when only web access is available |
| Connection entities | `connection_entities.py` | Diagnostic sensor for the effective connection mode plus web liveness; the *Verbindung neu laden* diagnostic button (`connection_reload`) reloads the config entry immediately instead of waiting out HA's setup-retry backoff |
| Write protection | `coordinator.py`, `connection_entities.py` | Opt-in (`write_protection`, off by default). With it on, `async_write_register`/`async_write_locked` and the four web write methods refuse every plant write with the translated `write_protection_active` error before any transport call; only `restoring=True` calls (ending a DHW boost, releasing a leased bridge limit) pass. Setup starts no background writer (forwarders, comfort schedulers, energy manager, KNX receive path, bridge control listener); read-only parts keep working. Diagnostic binary sensor `write_protection_active` reports the state |
| Self-healing Modbus outages | `recovery_watchdog.py`, `coordinator.py` | Calm auto-clearing repair notice while web data flows; background watchdog reloads entries stuck in HA's setup-retry backoff once the endpoint answers again (only runs while an entry waits) |
| tmodbus transport | `modbus_client.py`, `modbus_transport.py`, `modbus_shared_transport.py` | Shared central connection (`modbus.async_get_unit`, timeout/pacing negotiated per unit); private per-entry socket as fallback and for the config-flow probe |
| KNX bridge | `knx_bridge.py`, `knx_catalog.py` | Optional. Serves the 654 IDM KNX communication objects through the **Home Assistant `knx` integration** (`knx.send`, `knx.event_register`, `knx_event`) so the Weinzierl BAOS gateway module is not needed. Never implement a KNX stack here — tunnelling, routing and KNX Secure belong to the `knx` integration. Group addresses are `base + object number`, with per-register overrides |
| Room temp forwarding | `room_temp_forwarding.py` | Forwards HA room sensor temps (per heating circuit) to GLT registers. Several sensors per circuit are averaged; an optional per-circuit offset biases the value, a season window gates forwarding by date (one border alone is an open-ended season: to 31 December, or from 1 January), and circuits whose sources are all dead receive the documented "no value" sentinel, written with the API's `allow_sentinel` opt-in because that sentinel lies outside the register's range (#819); a sentinel that the library or the controller refuses is reported once per circuit instead of on every interval (#804) |
| Humidity forwarding | `room_temp_forwarding.py` | Forwards one HA humidity sensor (global `ext_humidity`) to the GLT humidity register |
| Forwarding runtime controls | `room_forwarding_entities.py` | Master switch (pause/resume without an entry reload, restart-safe via storage) plus one switch per configured source sensor; both act on the running `RoomTempForwarder` (`entry.runtime_data.room_temp_forwarder`). The forwarder object is created in `async_setup_entry` **before** the platforms are forwarded, because the switch platform reads it during its own setup; creating it afterwards (0.28.3) left the switches out of every real setup. A real-HA test in `tests_ha/` pins the order |
| Climate entities | `climate.py` | Heating-circuit + zone-module room climates; routes writes through `coordinator.async_write_register` |
| Water heater entity | `water_heater.py` | DHW target setpoint; only set up when both `dhw_temp_top` and `dhw_setpoint` exist |
| Action buttons | `button.py` | One-shot buttons writing momentary command coils exactly once: acknowledge errors (c3000) and the Navigator 1.x Vorrangladung request (`dhw_priority_charge`, c3003 via FC05). No switch is offered by design — writing 0 to a momentary command bit is forbidden |
| Bitflag decoding | `adapter_enums.py`, `sensor.py` | Renders human-readable strings like "Heating\|Water\|Defrosting" |
| Plant events | `plant_events.py`, `device_trigger.py` | Fires `idm_heatpump_event` on the compressor, defrost, operating-mode, collective-fault and internal-message edges between two coordinator snapshots; the first poll after a reload reconciles only, a defrost-restart of the compressor is no compressor start, and the eight event types are offered as device triggers of the entry's main device (translated names; optional sub-devices offer none), together with the three advisor signals `advisor_anomaly`, `advisor_health` and `advisor_efficiency` |
| Diagnostics export | `diagnostics.py` | Redacts host/port/slave for privacy |
| Unused register filtering | `entity.py`, `coordinator.py` | Entities become unavailable when their register indicates "unused" |
| Repair issues | `repairs.py`, `coordinator.py` | User-fixable issues (e.g. missing web PIN) |
| Device hierarchy | `device_hierarchy.py` | Opt-in sub-devices. Heating circuits, optional modules and rooms are *child devices* (`ChildDeviceInfo` with `parent_device_id`); zone modules stay ordinary `via_device_id` devices, because a child device can't parent another child |
| API register-failure log filter | `log_filter.py` | Suppresses the library's retry-exhaustion warnings that repeat with every poll of a down connection; the warning that a register was marked permanently failed passes |
| PV surplus operation | `calculated_sensors.py`, `web_demand_reason.py`, `web_demand_reason_entities.py` | Derived diagnostic binary sensor (issue #353): `on` when surplus is signalled (`pv_surplus` ≥ 0.05 kW or SG-Ready *Supergreen*) **and** the heat pump draws power (`power_consumption_hp` ≥ 0.05 kW, fallback `hp_operating_mode` ≠ Off). Base profile; only created when both source halves exist. OR-shaped source registers must stay listed in `polling_plan.py`. Navigator 10 web supplement additionally exposes the controller's own demand reason (`web_demand_reason`, `web_demand_reason_pv`) from the WebSocket `home/detail` frame |
| Controller time programs | `time_programs.py`, `web_time_programs.py`, `calendar.py` | Opt-in, off by default, strictly read-only (`docs/wiki/Time-Programs.md`). One ENUM level sensor per Navigator 10 program (heating circuits, hot water, circulation, utility lock), parsed from the settings tree's `ttw`/`tt1` half-hour strings; the calendars are their own off-by-default option (`web_time_program_calendars`) so they never appear uninvited in the Home Assistant calendar panel. Observer reads the tree hourly and the values every ten minutes via the coordinator's read-only accessors, latches refused setting IDs, marks stale after two hours and never sends a write frame |
| Smart Energy & Comfort | `energy_statistics.py`, `energy_ledger.py`, `energy_trends.py`, `reference_heater.py`, `health_monitor.py`, `comfort_advisory.py`, `comfort_scheduler.py`, `energy_manager.py`, `external_power_forwarding.py` | Opt-in Smart-profile package: persistent energy/COP/CO₂ totals, day-by-day ledger behind yesterday/season/standby/backup-heater figures plus seasonal trends and the reference-heater estimate, read-only health checks (ledger trends included), comfort advice and scheduling, fail-closed PV-surplus DHW boost (needs exclusive-controller confirmation), optional forwarding of HA PV/house/battery sensors to GLT registers |
| Predictive advisor | `predictive_advisor.py`, `predictive_advisor_entities.py`, `advisor_analytics.py`, `advisor_engine.py`, `advisor_operation_reason.py` | Strictly read-only recommendation layer (`docs/dev/predictive-advisor-roadmap.md`): lifecycle/history/confidence/capabilities/data-quality, anomaly detection vs. own baselines, health and efficiency scores, COP map, building model, heating-curve recommendations, PV/price hot-water windows and the 24 h plan, `idm_advisor_recommendation` events plus the finding and score events `idm_advisor_anomaly`, `idm_advisor_health_warning`, `idm_advisor_efficiency_warning`, and the computed condensation-risk finding for cooling circuits (dew point from room temperature and humidity; inferred, unconfirmed on a cooling plant). Smart profile; PV forecast sensor optionable (`advisor_pv_forecast_entity`). The advisor never writes to the heat pump. Open follow-up packages: `docs/dev/advisory-roadmap.md` |
| AI plant adviser | `ai_advisor.py`, `ai_advisor_entities.py`, `ai_learning.py`, `ai_cloud.py` | Experimental, read-only, off by default. Deterministic measured-data reports; optional ranking of fixed report topics via local Ollama, an HA AI Task entity or explicitly consented cloud requests with fixed endpoints, masked keys, a fact allowlist and persisted daily reservations. No model prose is displayed or stored. The numeric `forecast` group (weather, price and PV figures) is part of the cloud allowlist; the consent key `ai_cloud_consent_incl_forecast` carries that scope, and a consent stored under the previous key `ai_cloud_consent` fails closed. Every generated report carries `short_summary`, `report_delta`, `fallback_reason` and six `insights` (defrost, immersion heater, hydraulic balance, bivalence/lockout, DHW comfort/loss, preheat outlook; `unknown` where an input is not collected) |
| Plant telemetry | `telemetry.py`, `telemetry_entities.py`, `cloud_scheduler.py` | Opt-in, off by default. One plant-only report per day to the fixed IDM Tools endpoint with the unchanged myIDM ID. The server accepts exactly the seventeen known fields (`idm-telemetry-v3`): a new field needs a new notice revision, renewed consent and a server release first. `send_telemetry` returns the real outcome; a consent that no longer holds deletes the stored aggregate at the next start |
| Firmware observations | `firmware_observations.py`, `firmware_notice.py`, `telemetry_entities.py` | Opt-in, independent of telemetry. Four-field query every six hours and again within a minute of a changed firmware (at most every 15 minutes); local **Firmware check status** sensor; persistent acknowledgement of a newer observation in Repairs. Never installs firmware |

---

## Testing Infrastructure

- **No real HA installation required**: `conftest.py` stubs the entire `homeassistant` package tree, `modbus-connection` and tmodbus.
- **Async tests**: `pytest-asyncio` with `asyncio_mode = auto`.
- **Cross-platform**: Event loop policy supports both Windows and Linux.
- Tests correspond 1:1 (or close to it) with integration modules.

---

## Important Constraints

- **Do not push to `master` or `main`** — all development happens on feature branches.
- **Plant control stays local.** Authorized outbound exceptions are the experimental AI provider and explicitly consented IDM plant telemetry. Telemetry is off by default, uses the fixed IDM Tools HTTPS endpoint, sends the unchanged controller-provided or explicitly entered myIDM ID plus its documented plant-only schema, and never reads unrelated HA data. A refusal means no telemetry collection, queue or network contact. Changes to the telemetry scope require a new notice revision and renewed consent. Never add remote plant controls or model tools.
- **Do not skip type hints** — mypy strict mode will fail CI.
- **Do not hardcode register addresses** in platform files — reference `const.py` or `registers.py`.
- **Do not bypass the transports** (`ModbusConnectionTransport` / `SharedModbusUnitTransport`) with a second direct socket path. The shared provider is the only cross-entry path and only it may report `supports_shared_connection=True`; the private tmodbus socket remains the fallback and the probe path.
- **Do not write to EEPROM-sensitive registers** without proper guards. The Navigator 1.x coil block sits under the controller's EEPROM note (max. ~300 000 write cycles per register): the Vorrangladung button is manual-use only and must never be driven by a schedule or timed automation.
- **Keep real-hardware transport validation read-only** unless the owner explicitly authorizes a specific write.
- **Keep entity names consistent** with `strings.json` and `translations/`.
- **Test new functionality** — untested code will not pass CI on the main branch.
- **Do not write German prose into repository documents** — English is the contract for everything except `README_de.md` and the `de` translations.

---

## File Relationships Quick Reference

| If you change... | Also update... |
|-----------------|----------------|
| `registers.py` / `library_adapter.py` | Platform files, tests, `icons.json` |
| `entity_names.py` (names) | Run `scripts/generate_entity_translations.py`; `test_entity_translations.py` must stay green |
| `calculated_sensors.py` / `operation_entities.py` (new derived entity) | `polling_plan.py` dependencies, `test_calculated_sensors.py` / `test_operation_entities.py`, wiki *Entities* |
| `config_flow.py` | `strings.json`, translations, `test_config_flow.py` |
| `services.py` | `services.yaml`, `strings.json`, translations, `test_services.py` |
| `web_data.py` | `test_web_data.py`, `repairs.py` |
| `coordinator.py` | `test_coordinator.py` |
| Any entity | `icons.json`, translations, `test_platforms.py` |
| `manifest.json` (version) | `CHANGELOG.md`, release notes |
| `AGENTS.md` (this file) | Keep it in sync with the actual codebase |
| Any wiki page (`docs/wiki/<Page>.md`) | Update the German mirror `docs/wiki/de/<Page>.md` in the same pull request; `tests/test_pages_seo.py` fails when a German page is missing |
| Any Markdown document | Keep it English (`scripts/check_documentation_language.py`; `docs/wiki/de/` is exempt German) |


## Wiki coverage and field findings

- Every behavior change and confirmed field discovery must update its English
  wiki feature page and the German mirror in the same pull request. Record
  evidence, scope, limitations and open questions in
  `docs/wiki/Findings-and-Documentation.md` and its mirror.
- `docs/wiki-coverage.json` maps every integration source module to published
  bilingual documentation and the source fingerprint last reviewed. New or
  changed modules require a documentation review; do not refresh fingerprints
  without reading the relevant prose against the changed behavior.
- After that review, run `python scripts/check_wiki_coverage.py --update` and
  inspect its diff. Run `python scripts/check_wiki_coverage.py` before pushing.
  CI, dependency validation, release and Pages enforce this check. New actions
  must appear in both Services pages; new pages must be in both Pages metadata
  and the client-side navigation. The Pages tests check links and anchors.
- Home is a current feature overview. Release announcements belong in the
  changelog; do not accumulate old "New in" or obsolete beta invitations there.
- Fingerprints and coverage are review gates, not proof of semantic accuracy or
  complete physical validation. Keep implementation, tests, field observations
  and inferred behavior distinguishable.
