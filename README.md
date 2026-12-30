<p align="center"><strong>English</strong> · <a href="README_de.md">Deutsch</a> · <a href="README_es.md">Español</a> · <a href="README_it.md">Italiano</a> · <a href="README_ro.md">Română</a> · <a href="README_cs.md">Čeština</a> · <a href="README_pl.md">Polski</a></p>

<div align="center">
  <a href="https://xerolux.github.io/idm-heatpump-hass/">
    <img src="https://raw.githubusercontent.com/Xerolux/idm-heatpump-hass/main/docs/images/idm-home-assistant-hero.png" alt="IDM Heatpump integration: local Modbus TCP, local Navigator data and optional KNX" width="700">
  </a>
  <h1>IDM Heatpump for Home Assistant</h1>
  <p><strong>Monitor and control your IDM Navigator heat pump locally through Modbus TCP — without a cloud dependency.</strong></p>
  <p>
    <a href="https://xerolux.github.io/idm-heatpump-hass/"><strong>Website</strong></a> ·
    <a href="https://xerolux.github.io/idm-heatpump-hass/docs/"><strong>Documentation</strong></a> ·
    <a href="https://github.com/Xerolux/idm-heatpump-hass/releases/latest"><strong>Download</strong></a> ·
    <a href="https://github.com/Xerolux/idm-heatpump-hass/discussions"><strong>Community</strong></a>
  </p>
</div>

<p align="center">
  <a href="https://github.com/Xerolux/idm-heatpump-hass/releases"><img src="https://img.shields.io/github/release/Xerolux/idm-heatpump-hass.svg?style=for-the-badge" alt="Latest release"></a>
  <a href="https://github.com/Xerolux/idm-heatpump-hass/releases"><img src="https://img.shields.io/github/downloads/Xerolux/idm-heatpump-hass/latest/total.svg?style=for-the-badge" alt="Downloads"></a>
  <a href="https://my.home-assistant.io/redirect/config_flow_start/?domain=idm_heatpump"><img src="https://img.shields.io/badge/Home%20Assistant-Install-41BDF5.svg?style=for-the-badge&logo=home-assistant&logoColor=white" alt="Add to Home Assistant"></a>
  <a href="https://hacs.xyz"><img src="https://img.shields.io/badge/HACS-Default-blue.svg?style=for-the-badge" alt="HACS integration"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/Xerolux/idm-heatpump-hass.svg?style=for-the-badge" alt="MIT License"></a>
</p>

<p align="center">
  <a href="https://github.com/Xerolux/idm-heatpump-hass/stargazers"><img src="https://img.shields.io/github/stars/Xerolux/idm-heatpump-hass?style=for-the-badge&logo=github&logoColor=white&label=Leave%20a%20star&color=f7b52c" alt="Leave a star"></a>
  <a href="https://github.com/sponsors/xerolux"><img src="https://img.shields.io/badge/Sponsor%20on%20GitHub-ea4aaa?logo=githubsponsors&logoColor=white&style=for-the-badge" alt="Sponsor on GitHub"></a>
  <a href="https://www.patreon.com/c/Xerolux"><img src="https://img.shields.io/badge/Join%20on-Patreon-141518?logo=patreon&logoColor=white&style=for-the-badge" alt="Join on Patreon"></a>
  <a href="https://ko-fi.com/xerolux"><img src="https://img.shields.io/badge/Tip%20on-Ko--fi-ff5e5b?logo=ko-fi&logoColor=white&style=for-the-badge" alt="Tip on Ko-fi"></a>
  <a href="https://www.buymeacoffee.com/xerolux"><img src="https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-ffdd00?logo=buy-me-a-coffee&logoColor=black&style=for-the-badge" alt="Buy Me A Coffee"></a>
  <a href="https://paypal.me/xerolux"><img src="https://img.shields.io/badge/PayPal-xerolux-0070ba?logo=paypal&logoColor=white&style=for-the-badge" alt="PayPal"></a>
  <a href="https://ts.la/sebastian564489"><img src="https://img.shields.io/badge/Tesla-Referral-cc0000?logo=tesla&logoColor=white&style=for-the-badge" alt="Tesla referral"></a>
</p>

> [!IMPORTANT]
> **Requires Home Assistant 2026.11 or newer.** Since v0.25.0 the integration builds on the 2026.11 platform APIs, and the minimum is enforced at install time. Still on Home Assistant 2026.8–2026.10? The last compatible prerelease is the [`v0.24.0-b2` release](https://github.com/Xerolux/idm-heatpump-hass/releases/tag/v0.24.0-b2), which supports the 2026.8–2026.10 line.

> [!TIP]
> ⭐️ If this integration helps you, **[leave a star on GitHub](https://github.com/Xerolux/idm-heatpump-hass/stargazers)** — costs nothing, means a lot.
>
> New here? Start with the **[Installation & Setup guide][wiki-install]** or explore the **[searchable documentation][wiki]**.

> **Optional personal plant telemetry:** off by default, one explicit consent, unchanged myIDM ID, plant-only scope and twelve-month server retention. Refusing telemetry collects and sends no telemetry. Firmware queries have separate consent, work without telemetry, preserve unchanged consent timestamps on reconfigure, and expose local failure reasons and consecutive failure counts in the diagnostic status sensor. [Scope, local persistence and erasure](docs/wiki/Telemetry.md).

## Choose a connection

| Controller | What to use |
| --- | --- |
| Navigator 1.0 / 1.7 | Modbus TCP with its own register map and momentary command coils. Available settings depend on firmware. |
| Navigator 2.0 | Modbus TCP for control. With the local PIN, HTTP can also read flow targets, the DHW target and circuit A normal and eco targets where exposed. |
| Navigator 10 | Modbus TCP for full functionality. The local WebSocket adds history and diagnostics. In web-only mode, supported controls include system mode, DHW temperature and heating circuit settings. |
| Pro zoning | Check the detected web protocol in diagnostics. Zone modules alone do not identify the controller generation. |

Select `modbus_only`, `modbus_web`, `web_only` or `auto`. With a working local PIN, `auto` can fall back to web access. Web-only operation excludes raw register writes and one-shot DHW boost.

**Release availability.** [0.44.1](https://github.com/Xerolux/idm-heatpump-hass/releases/tag/v0.44.1) fixes the model label, KNX link and web-only guidance. To restore existing calendars, enable both controller time programs and time-program calendars under **Configure → Plant & safety**. The level sensors work with calendars switched off.

**[Setup video and illustrated guide](https://xerolux.github.io/idm-heatpump-hass/docs/configuration-walkthrough/)** · 1:48 narrated tour and 44 screenshots of setup, options and diagnostics.

**[iDM Predictive Advisor · Observe and Simulate](docs/wiki/Configuration.md#idm-predictive-advisor)** · An **early, read-only experiment** since 0.41.0. Off by default. Upgrades keep your previous choice. Predictions can be wrong. No automatic transition to control, setpoint changes, writes to 4108 or overrides of existing schedules. Independent automations continue to run. Existing observations stay in Observe. Simulate adds virtual decisions. Both modes provide daily and weekly reports and forecast comparisons. Automatic operation is unavailable.

The desktop preview uses **example data**. The advisor estimates how much surplus solar power could heat water. It sends no commands to the heat pump.

[![iDM Predictive Advisor · Simulate on desktop](docs/images/advisor-en-overview.png)](https://xerolux.github.io/idm-heatpump-hass/docs/predictive-advisor/#screenshots)

[All eight screenshots](https://xerolux.github.io/idm-heatpump-hass/docs/predictive-advisor/#screenshots) · [Observe on mobile](docs/images/advisor-en-mobile.png) · [Outlook for one, three or seven days](docs/images/advisor-en-forecast.png) · [SG Ready and EEBUS events](docs/images/advisor-en-grid.png)

**0.41.1 · Bridge 0.0.6** – [Experimental EEBUS interface](docs/wiki/Configuration.md#experimental-local-bridge-api) · Reading and power limit 4108 are separate and off by default. The control key can stop the compressor.

[Local technician access and sign-out](docs/wiki/Local-Web-Interface.md) · [Navigator 10 technician settings](docs/wiki/Navigator-Technician-Reference.md) · [Hardware test of power limit 4108](docs/wiki/Findings-and-Documentation.md). A low limit can stop the compressor. The integration does not require a technician code.

[EEBUS 0.0.1 in the lab](docs/wiki/Smart-Energy-and-Comfort.md) · Standalone Linux preview for ITPCM and simulated LPC limits. The bridge reads measurements without controlling a real heat pump.

## ⚡ Quick Start

**1. Install — Marketplace or HACS (requires Home Assistant 2026.11+)**

The integration is listed in the default HACS catalog. Search for **IDM Heatpump** directly.

<a href="https://my.home-assistant.io/redirect/marketplace_repository/?owner=Xerolux&repository=idm-heatpump-hass&category=Integration" target="_blank" rel="noopener noreferrer"><img src="https://my.home-assistant.io/badges/marketplace_repository.svg" alt="Open your Home Assistant instance and open this repository in the Marketplace (HA 2026.11+)." /></a>
<a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=Xerolux&repository=idm-heatpump-hass&category=Integration" target="_blank" rel="noopener noreferrer"><img src="https://my.home-assistant.io/badges/hacs_repository.svg" alt="Open your Home Assistant instance and open a repository inside the Home Assistant Community Store (HACS alternative)." /></a>

```
Marketplace:  Settings → Marketplace → search "IDM Heatpump" → Download
HACS:         HACS → Integrations → search "IDM Heatpump" → Download
→ Restart HA
```

**2. Enable Modbus TCP on the IDM heat pump — required for full operation**

On the IDM Navigator/controller open:

```text
Building management system (BMS / Gebäudeleittechnik)
→ Modbus TCP
→ On / Enabled
```

Then connect the Navigator to the local network, note its IP address and keep
the usual values **port 502** and **slave/unit ID 1**. Depending on the
Navigator generation, software version and access level, the menu name can
differ or be available only at installer/technician level. If the option is
missing or locked, ask your heating installer or iDM service to enable it.

This is the Modbus TCP setting of the **heat pump/Navigator**, not a similarly
named setting on a PV inverter. See the
[detailed activation guide][wiki-install-modbus] and the
[official iDM technical document][idm-modbus-source].

**3. Set Up Integration**
```
Settings → Devices & Services → Add Integration → "IDM Heatpump"
Enter heat pump IP, port 502 and slave ID 1 → Configure heating circuits & zones → Done!
```

If setup fails, the flow explains whether the hostname is invalid, the TCP
connection was refused (often Modbus TCP is disabled), the request timed out,
or the controller did not answer for the selected slave ID. A local PIN enables web fallback. The detected protocol determines which controls are available.

Later, use **Settings → Devices & Services → IDM Heatpump → Reconfigure →
Test current connection** for a safe repeatable Modbus and optional web test.

Writable controls are exposed as `number`, `select` and `switch` entities and
can also be selected under **Automations → Add action**. For register-level
diagnosis, the Navigator's **GLT Monitor** can be compared with the integration
diagnostics without writing test values.

**4. Verify the readings.** Compare outdoor temperature and operating mode with the Navigator display before enabling automations.

> Detailed guide → **[Installation & Setup][wiki-install]**

---

## AI plant adviser (opt-in, read-only)

Optional and separately enabled — your local plant analyst. By default, daily, weekly, health and efficiency reports are generated directly from measured facts: **no model call, API key or inference cost**. Every generated report also carries a one-line summary, the changes against the previous report and six deterministic plant insights on the report sensor. Reports distinguish missing data, observed period energy, coverage, individual health-check states, previous-window comparison and local statistical baselines, and the learning status shows its own progress. The dedicated `iDM KI-Anlagenberater` device, optional schedule (restart-safe), four saved reports, dashboard export and 5–200 MiB storage limit (default 20 MiB) remain available. Model files, Recorder and backups are separate.

<p align="center">
  <img src="docs/images/ai-adviser-overview.svg" alt="AI plant adviser overview: local history, learning, measured-data reports by default, optional model explanations behind explicit consent" width="860">
</p>

AI-selected highlights require an additional explicit switch. The model ranks fixed topics (`coverage`, `energy`, `efficiency`, `health`, `learning`, `comparison`, `operation`, `optimization`) — including fenced JSON output from local models — and the integration renders the report deterministically from measured facts, including statistical COP deviation classification (`deviation_z`) and ready learning bins (`ready_bins`). An existing **Home Assistant AI Task entity** can reuse provider-managed credentials and models. Local Ollama and direct OpenAI/Z.ai adapters are also available. Cloud/task data transfer requires separate consent and uses a persistent daily limit (default 2, range 1–24); local learning stays local. No mode has plant-control tools or enables voice exposure.

<p align="center">
  <img src="docs/images/ai-adviser-report-example.svg" alt="Example of the German measured-data report: window, coverage, observed energy, COP, health checks, learning progress" width="560">
</p>

[Setup, report modes, privacy, dashboard and limitations](docs/wiki/Experimental-AI-Adviser.md).

## Setup resources

This project connects **IDM Navigator 1.0/1.7, Navigator 2.0, Navigator 10 and Navigator Pro heat pumps** to **Home Assistant** through the local **Modbus TCP interface**. It supports local monitoring, heating circuits, domestic hot water, PV surplus, energy data, diagnostics and optional KNX integration without requiring an IDM cloud service.

For the quickest start, open the [IDM heat pump installation guide][wiki-install]. For Python-based Modbus access and register definitions, see the companion [IDM Heatpump API](https://github.com/Xerolux/idm-heatpump-api).

**Common questions:** [How to enable IDM Modbus TCP][wiki-install-modbus] · [Supported Navigator models][wiki-config] · [Troubleshooting connection problems][wiki-trouble]

### Optional feature profile

The configuration flow offers **iDM Smart Energy & Comfort** and **Vanilla**.
Smart adds local COP, cycle and short-cycle analysis plus the safe domestic
hot-water boost controls. Vanilla keeps only the core IDM entities. External
PV, battery and room-sensor forwarding remains separately configurable. See
the [Smart Energy & Comfort guide][wiki-smart].


---

## 🚌 Experimental KNX without the IDM gateway module

IDM sells KNX connectivity for the Navigator as a **Weinzierl KNX IP BAOS 774**
module. The optional **[KNX bridge][wiki-knx]** makes that module unnecessary:
it publishes the heat pump on the bus using the **same communication objects,
object numbers and datapoint types** as IDM's own ETS example project, and
writes commands from the bus back into the controller.

It is not a KNX stack of its own — it drives the **[Home Assistant KNX
integration](https://www.home-assistant.io/integrations/knx/)** you already
have, so tunnelling, routing and **KNX Secure** all come from there.

| | |
|---|---|
| **Objects** | 654 IDM communication objects, mapped to the Navigator's Modbus registers |
| **Directions** | Read-only objects are published; the ones IDM marks writable also accept commands |
| **Group addresses** | One base address, `base + object number` per object — the whole catalogue fits in one main group |
| **ETS** | `idm_heatpump.export_knx_group_addresses` returns the full table for your controller |
| **Diagnostics & Resync** | Built-in runtime telegram/write counters (`diagnostics()`) and explicit full-bus republish (`idm_heatpump.resend_knx_values` / `resend_all()`) |
| **Requirement** | The Home Assistant KNX integration, set up and connected |

> [!WARNING]
> **Experimental.** Automated behavior is covered by tests, and setup/reload was
> verified with a live Home Assistant KNX interface in receive-only mode. Physical
> group-address telegram interoperability and bus load still need an ETS-equipped
> installation before this becomes a supported feature.

Enable it under **Settings → Devices & Services → IDM Heatpump → Configure →
KNX bridge**. Full details: **[KNX Bridge documentation][wiki-knx]**.

---

## 🌟 Features

| Category | What's Included |
|----------|----------------|
| **🌡️ System Monitoring** | Flow, return, hot water, outdoor temperature, pressure, flow rate |
| **🔧 Heating Circuits A–G** | Up to 7 heating circuits with individual setpoint and mode control |
| **🌡️ Differential circuits** | Manual per-circuit storage/reference mapping, signed temperature difference and operating status; ordinary heating controls are hidden. [Setup and limits](docs/wiki/Configuration.md#differential-temperature-controlled-circuits) |
| **🏠 Zone Modules** | Up to 10 zones with up to 8 configurable rooms each (room thermostat function); 6 rooms is the current Navigator 10 default. |
| **🌡️ Room Temperature Forwarding** | Optional forwarding of Home Assistant temperature sensors to IDM external room temperature registers per heating circuit |
| **💧 Hot Water** | DHW setpoint and priority control |
| **☀️ Solar & PV** | Solar hot water heating, PV surplus utilization |
| **⚡ Energy Monitoring** | Heat quantity, runtime, energy meters |
| **📊 Smart Energy & Comfort** *(opt-in)* | Persistent electrical/thermal totals, daily &amp; monthly stats, COP, estimated cost, CO₂, PV self-consumption; read-only Health Monitor with 8 diagnostic checks; heating-curve and weather-preheat advice; optional comfort schedules (16 windows) and fail-closed PV-surplus DHW boost — both writing features require explicit confirmation. [Details][wiki-smart] |
| **🧭 Predictive Advisor** *(read-only, on with Smart)* | Explains why the heat pump is running, detects anomalies against your plant's own baselines, scores health and efficiency, learns a COP map and building model, recommends heating-curve steps and hot-water windows from PV/price forecasts, and joins everything into a 24-hour plan. Works fully local and deterministic — no AI, cloud or LLM needed. Never changes a setting. [Details][wiki-advisor] |
| **🤖 AI Plant Adviser** *(opt-in, read-only)* | Daily/weekly/health/efficiency reports from measured facts by default with visual coverage bars and status badges; dedicated AI device, four report buttons, dashboard export, restart-safe schedule; optional model-ranked highlights across 8 fact-validated topics via local Ollama, HA AI Task, OpenAI or Z.ai with strict privacy boundaries; local statistical learning with COP z-score classification and ready-bin overview. [Details][wiki-ai] |
| **❄️ Cascade & Bivalence** | Multi-heat pump control, heating element integration |
| **📡 BMS Remote Maintenance** | BMS temperature requests (cyclic writing) |
| **🛡️ Error Management** | Error detection, readable internal messages, error acknowledgment, diagnostics export |
| **🧭 Guided Setup Diagnostics** | Distinguishes unknown hosts, refused/disabled Modbus TCP, timeouts, unreachable networks, wrong slave IDs, invalid web PINs and unavailable web interfaces |
| **🌱 Live Plant Detection** | After the connection test the setup wizard reads the plant configuration read-only from the controller (model, active heating circuits, zone modules, cascade) and prefills every setup profile with it |
| **🔍 Network Scan & DHCP Discovery** | Automatic DHCP discovery (`idm*`, `navigator*`) plus manual LAN subnet scan (port 502, no Modbus data sent) — detected hosts prefill the connection form |
| **Automation blueprints** | [Browse blueprints](blueprints/automation/idm_heatpump/). Ten templates, including COP alerts, defrost notifications and maintenance reminders. |
| **Languages** | English, German, French, Dutch, Italian, Polish, Czech, Spanish and Romanian. |
| **Assist and dashboards** | Ask local questions in nine languages. Use `generate_dashboard` to build a dashboard. See also [Heatpump Flow Card](https://github.com/Xerolux/heatpump-flow-card). |
| **Plant report** | `idm_heatpump.generate_plant_report` summarizes recorded energy and operation. The health score (0–100) lists the main issues in its attributes. |
| **Modbus TCP** | Uses Home Assistant’s shared connection when available, with a private connection as fallback. |
| **🧪 Reconfigure & Read-only Connection Test** | Full reconfigure menu (connection, features, plant model, diagnostics, telemetry, firmware) with read-only Modbus/web testing, fresh model-hint detection on host changes and preserved consent timestamps |
| **📦 Runtime Versions** | Diagnostic sensor and export show the installed integration, `idm-heatpump-api`, `modbus-connection` and `tmodbus` versions |
| **🚌 KNX Bridge** *(experimental)* | Optional: serves the IDM KNX communication objects through the Home Assistant KNX integration (incl. KNX Secure) with runtime telegram/write diagnostics and full-bus resend — replaces the Weinzierl BAOS gateway module. [Details][wiki-knx] |
| **🔒 Security** | Local plant control; opt-in cloud AI, Modbus TCP, EEPROM protection, EEPROM-sensitive registers |

---

## 📖 Documentation

The complete, searchable documentation is available on the **[project website][wiki]**:

| Section | Pages |
|---------|-------|
| 🚀 **Getting Started** | [Installation & Setup][wiki-install] · [Configuration][wiki-config] |
| 📊 **Entities** | [All Entities][wiki-entities] · [Sensors][wiki-sensors] · [Switches][wiki-switches] · [Selects][wiki-selects] · [Numbers][wiki-numbers] |
| ⚙️ **Automation** | [Services Reference][wiki-services] |
| 🔧 **Operation** | [Troubleshooting][wiki-trouble] · [Modbus Registers][wiki-registers] · [Stability & Release Readiness][wiki-stability] |
| 👩‍💻 **Development** | [Contributing][wiki-contributing] · [Changelog][wiki-changelog] |

Maintainers should run the **[release smoke test](docs/RELEASE_SMOKE_TEST.md)**
before publishing a stable release.

---

## 🔑 Requirements

- Home Assistant **2026.11.0+** (the built-in Marketplace ships with it; [HACS](https://hacs.xyz/docs/setup/download) works as an alternative)
- A supported Navigator on the local network. Enable Modbus TCP (default port 502) for the full feature set.
- A local network PIN for web data, web fallback and supported WebSocket controls
- Python 3.14+ (provided by Home Assistant)
- `modbus-connection>=4.12.7` · `tmodbus[async-serial]>=1.1.0` (direct Modbus socket runtime)
- `idm-heatpump-api[web]==2.29.1` (device logic: register metadata, batching, decoding, model detection, write safety)

---

## 📋 Supported Platforms

| Platform | Entities | Description |
|----------|----------|-------------|
| **Sensor** | model-dependent | Temperatures, pressures, flow rates, energy, PV, solar, cascade, booster, runtime versions and diagnostics |
| **Binary Sensor** | model-dependent | Fault alarms, compressor status, heating/cooling/DHW demand, web states |
| **Number** | model-dependent | Setpoints, temperatures, limits, GLT parameters, power limits (writable) |
| **Select** | model-dependent | System mode, heating circuit modes, solar mode, ISC mode |
| **Switch** | model-dependent | External heating/cooling/DHW demand, one-time DHW charge |
| **Climate** | per circuit + zone room | Heating/cooling mode + target temperature for heating circuits A–G and zone-module rooms |
| **Water Heater** | 1 | DHW target temperature with current-temperature readback (when DHW registers are available) |
| **Button** | feature-dependent | Error acknowledgement, DHW boost, KNX resend and AI report actions |
| **Conversation** | local | Assist agent for plant questions |

<details>
<summary><strong>🏗️ Architecture & technical details</strong></summary>

### Architecture

```
Home Assistant
    │
    ├── IdmCoordinator (DataUpdateCoordinator, configurable polling)
    │       │
    │       ├── IdmModbusConnectionClient (device logic from idm-heatpump-api)
    │       │       │
    │       │       └── modbus-connection + tmodbus
    │       │               │
    │       │               └── IDM Navigator 1.0 / 1.7 / 2.0 / 10 / Pro (Modbus TCP, port 502, slave ID 1)
    │       │                       FC 04: Read Input Registers
    │       │                       FC 03: Read Holding Registers
    │       │                       FC 16: Write Multiple Registers
    │       │                       FC 01 / 05: Navigator 1.x coils
    │       │
    │       ├── Local web data and supported web-only controls (PIN)
    │       │
    │       ├── Optional RoomTempForwarder (HA sensors -> external room temperature registers)
    │       │
    │       ├── Optional KnxBridge (IDM communication objects via the Home Assistant KNX integration)
    │       │
    │       └── Entities (sensor, binary_sensor, number, select, switch, climate, water_heater, button, conversation)
    │
    ├── Services (set_system_mode, acknowledge_errors, write_register, set_external_climate,
    │             set_external_power, start_dhw_boost, cancel_dhw_boost,
    │             export_knx_group_addresses)
    │
    └── Diagnostics (JSON export via the HA UI)
```

### Technical Details

- **Dynamic entities** generated from the detected model, enabled circuits, zones and optional capabilities
- **Batch reading**: only exactly adjacent, non-overlapping register ranges are grouped, up to 40 Modbus words per request
- **Value safety**: declared unavailable sentinels are treated as unused; implausible batch values are verified individually and quarantined for the client session
- **Data types**: FLOAT (IEEE 754, two registers), UCHAR, INT8, INT16, UINT16, BOOL, BITFLAG
- **EEPROM protection** limits repeated writes to sensitive settings.
- **Direct local transport**: raw FC03/FC04 reads and FC16 writes use the Home Assistant-compatible `modbus-connection>=4.12.7` and `tmodbus[async-serial]>=1.1.0` runtime; version 4.12.7 is the transport library version, not the IDM integration version
- **API boundary**: `idm-heatpump-api[web]==2.29.1` supplies register metadata, batching, encoding/decoding, model detection and write safety.
- **Auto-recovery**: API retry/backoff policy plus reconnect-on-demand in the tmodbus-backed connection
- **Library-powered**: All register definitions sourced from [`idm-heatpump-api`](https://github.com/Xerolux/idm-heatpump-api) for consistency across tools
- **Navigator 10 support**: Heat sink (Trennwärmetauscher) sensors, flow rate monitoring (Sieb detection), groundwater temperatures, booster A/B diagnostics
- **Optional KNX bridge**: publishes the 654 IDM communication objects through the Home Assistant KNX integration, so tunnelling, routing and KNX Secure come from there; experimental and disabled by default
- **Web protocol** is detected locally. HTTP and WebSocket capabilities differ. Modbus takes precedence when available.
- **Room temperature forwarding**: disabled by default; can forward selected Home Assistant temperature sensors to the IDM external room temperature registers per heating circuit with a 300 second default interval, immediate updates on state change, 0.2 °C default tolerance and range validation
- **Readable diagnostics**: the `internal_message` sensor shows clear message text and exposes `message_code` / `message_text` attributes instead of a bare numeric code
- **Actionable connection diagnostics**: setup, reconfigure, logs and repairs distinguish DNS/hostname errors, refused TCP connections, timeouts, unreachable endpoints, missing Modbus replies, wrong web PINs and web-interface failures
- **Built-in test menu**: Reconfigure offers a non-destructive connection test for a known IDM Modbus register, targeted DNS/TCP failure classification and, when configured, local Navigator web authentication
- **Visible runtime stack**: the diagnostic `IDM Heatpump API version` sensor exposes the installed API version and includes the integration, `modbus-connection` and `tmodbus` versions as attributes; the same versions are included in diagnostics exports and startup logs
- **Connection diagnostics** show whether the transport supports connection sharing (`supports_shared_connection`).
- **Testing** covers automated Home Assistant startup and API compatibility. Equipment and firmware determine which entities are available.
- **PV/GLT correctness**: float inputs use IDM word order, battery SOC is a single signed 16-bit percentage value, and documentation warns against multiple energy managers writing the same register
- **Hardware-assisted diagnosis**: troubleshooting explains how to compare Home Assistant values and timestamps with the Navigator GLT Monitor
- **Private diagnostics**: Modbus/web hosts, port, slave ID and local web PIN are redacted; detailed web connection strings are reduced to a safe error category

</details>

---

## 💝 Support

Heat-pump control runs locally. Optional cloud reports, plant telemetry and firmware queries require their own configuration or consent. If it keeps your home warm, consider keeping its developer caffeinated:

[![Sponsor on GitHub](https://img.shields.io/badge/Sponsor%20on%20GitHub-ea4aaa?logo=githubsponsors&logoColor=white&style=for-the-badge)](https://github.com/sponsors/xerolux)
[![Join on Patreon](https://img.shields.io/badge/Join%20on-Patreon-141518?logo=patreon&logoColor=white&style=for-the-badge)](https://www.patreon.com/c/Xerolux)
[![Tip on Ko-fi](https://img.shields.io/badge/Tip%20on-Ko--fi-ff5e5b?logo=ko-fi&logoColor=white&style=for-the-badge)](https://ko-fi.com/xerolux)
[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-ffdd00?logo=buy-me-a-coffee&logoColor=black&style=for-the-badge)](https://www.buymeacoffee.com/xerolux)
[![PayPal](https://img.shields.io/badge/PayPal-xerolux-0070ba?logo=paypal&logoColor=white&style=for-the-badge)](https://paypal.me/xerolux)
[![Tesla Referral](https://img.shields.io/badge/Tesla-Referral-cc0000?logo=tesla&logoColor=white&style=for-the-badge)](https://ts.la/sebastian564489)

*Keeping heat pumps local — one register at a time.*

<a href="https://github.com/Xerolux"><img src="https://raw.githubusercontent.com/Xerolux/idm-heatpump-hass/main/docs/images/signature-xerolux.svg" alt=".../Xerolux" height="40"></a>

- ⭐ Star this repository on GitHub
- 🐛 [Report bugs][issues]
- 📢 Share with other heat pump owners
- 💬 Ask questions and help others in [GitHub Discussions][discussions]

---

## 🔥 About IDM Navigator

The **IDM Navigator 1.0 / 1.7 / 2.0 / 10 / Pro** by [IDM EnergieSysteme GmbH](https://www.idm-energiesysteme.de/) is a modular heat pump control system with a Modbus TCP interface for seamless Home Assistant integration.

- **Official Shop:** [idm-energiesysteme.de](https://www.idm-energiesysteme.de/)
- **Modbus Documentation:** Navigator 2.0 / 10 Modbus TCP register description

---

## ⚠️ Disclaimer

This project is an **unofficial community project** and is **not affiliated with, endorsed by, or connected to** IDM Energiesysteme GmbH.

- All trademarks, logos, and product names (e.g., "IDM", "Navigator") are property of their respective owners.
- The logos and images used are solely for identifying the compatible device and are not used commercially.
- This project is provided without any warranty. Use at your own risk — especially when writing Modbus registers.
- IDM Energiesysteme GmbH has neither authorized nor endorsed this project.

---

<div align="center">

**Made with ❤️ for the Home Assistant & Heat Pump Community**

[![GitHub][github-shield]][github]

</div>

---

<!-- Documentation Links -->
[paypal]: https://paypal.me/xerolux
[wiki]: https://xerolux.github.io/idm-heatpump-hass/docs/
[wiki-install]: https://xerolux.github.io/idm-heatpump-hass/docs/installation-and-setup/
[wiki-smart]: https://xerolux.github.io/idm-heatpump-hass/docs/smart-energy-and-comfort/
[wiki-advisor]: https://xerolux.github.io/idm-heatpump-hass/docs/predictive-advisor/
[wiki-ai]: https://xerolux.github.io/idm-heatpump-hass/docs/experimental-ai-adviser/
[wiki-install-modbus]: https://xerolux.github.io/idm-heatpump-hass/docs/installation-and-setup/#enable-modbus-tcp-on-the-idm-heat-pump
[wiki-config]: https://xerolux.github.io/idm-heatpump-hass/docs/configuration/
[wiki-entities]: https://xerolux.github.io/idm-heatpump-hass/docs/entities/
[wiki-sensors]: https://xerolux.github.io/idm-heatpump-hass/docs/entities/#sensors
[wiki-switches]: https://xerolux.github.io/idm-heatpump-hass/docs/entities/#switches
[wiki-selects]: https://xerolux.github.io/idm-heatpump-hass/docs/entities/#selects
[wiki-numbers]: https://xerolux.github.io/idm-heatpump-hass/docs/entities/#numbers-writable
[wiki-services]: https://xerolux.github.io/idm-heatpump-hass/docs/services/
[wiki-knx]: https://xerolux.github.io/idm-heatpump-hass/docs/knx-bridge/
[wiki-trouble]: https://xerolux.github.io/idm-heatpump-hass/docs/troubleshooting/
[wiki-stability]: https://xerolux.github.io/idm-heatpump-hass/docs/stability-and-release-readiness/
[idm-modbus-source]: https://www.idm-energie.at/wp-content/uploads/2021/04/PV_Nutzung_GLT-Smartfox.pdf
[wiki-registers]: https://xerolux.github.io/idm-heatpump-hass/docs/modbus-register/
[wiki-contributing]: https://xerolux.github.io/idm-heatpump-hass/docs/contributing/
[wiki-changelog]: https://xerolux.github.io/idm-heatpump-hass/docs/changelog/
[violet]: https://github.com/Xerolux/violet-hass

<!-- Badge Links -->
[releases-shield]: https://img.shields.io/github/release/Xerolux/idm-heatpump-hass.svg?style=for-the-badge
[releases]: https://github.com/Xerolux/idm-heatpump-hass/releases
[downloads-shield]: https://img.shields.io/github/downloads/Xerolux/idm-heatpump-hass/latest/total.svg?style=for-the-badge
[commits-shield]: https://img.shields.io/github/commit-activity/y/Xerolux/idm-heatpump-hass.svg?style=for-the-badge
[commits]: https://github.com/Xerolux/idm-heatpump-hass/commits/main
[license-shield]: https://img.shields.io/github/license/Xerolux/idm-heatpump-hass.svg?style=for-the-badge
[hainstall]: https://my.home-assistant.io/redirect/config_flow_start/?domain=idm_heatpump
[hainstallbadge]: https://img.shields.io/badge/dynamic/json?style=for-the-badge&logo=home-assistant&logoColor=ccc&label=usage&suffix=%20installs&cacheSeconds=15600&url=https://analytics.home-assistant.io/custom_integrations.json&query=$.idm_heatpump.total
[hacs]: https://hacs.xyz
[hacs-badge]: https://img.shields.io/badge/HACS-Default-blue.svg?style=for-the-badge
[github-sponsors]: https://github.com/sponsors/xerolux
[sponsor-badge]: https://img.shields.io/github/sponsors/xerolux?logo=github&style=for-the-badge&color=blue
[kofi]: https://ko-fi.com/xerolux
[kofi-badge]: https://img.shields.io/badge/Ko--fi-xerolux-blue?logo=ko-fi&style=for-the-badge
[bmac]: https://www.buymeacoffee.com/xerolux
[bmac-badge]: https://img.shields.io/badge/Buy%20Me%20A%20Coffee-xerolux-yellow?logo=buy-me-a-coffee&style=for-the-badge
[discussions]: https://github.com/Xerolux/idm-heatpump-hass/discussions
[github]: https://github.com/Xerolux/idm-heatpump-hass
[github-shield]: https://img.shields.io/badge/GitHub-Xerolux/idm--heatpump--hass-blue?style=for-the-badge&logo=github
[issues]: https://github.com/Xerolux/idm-heatpump-hass/issues
