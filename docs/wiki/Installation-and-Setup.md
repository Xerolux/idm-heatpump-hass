# Installation & Setup

## Requirements

- **Home Assistant** 2026.11.0 or newer
- **Marketplace** (built into Home Assistant) or
  [HACS](https://hacs.xyz/docs/setup/download) as an alternative
- **Navigator 1.0 / 1.7 / 2.0 / 10 / Pro** on the local network.
- Enable Modbus TCP for full operation (default port 502, unit ID 1). Navigator 1.x uses its own register map. With a supported web interface and local PIN you can also choose [web-only mode](Local-Web-Interface).

## Installation via Marketplace or HACS

Search for **IDM Heatpump** in the default HACS catalog. No custom repository is required.

**Home Assistant Marketplace (recommended):**

1. Go to **Settings → Marketplace**
2. Search for **"IDM Heatpump"**
3. Open the entry and click **Download**
4. **Restart Home Assistant**

**Alternatively via HACS:**

1. Open **HACS** in Home Assistant
2. Go to **Integrations** and search for **"IDM Heatpump"**
3. Click **Download**
4. **Restart Home Assistant**

Direct links — they open the repository page in your own Home Assistant:

- [Open IDM Heatpump in the Marketplace](https://my.home-assistant.io/redirect/marketplace_repository/?owner=Xerolux&repository=idm-heatpump-hass&category=Integration) (recommended)
- [Open IDM Heatpump in HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=Xerolux&repository=idm-heatpump-hass&category=Integration) (alternative)

When Home Assistant is upgraded from 2026.10 or older to 2026.11 or newer,
HACS migrates to the Marketplace automatically: installed downloads and update
entities carry over. Nothing has to be reinstalled or reconfigured.

## Choosing stable or beta

The [latest stable release](https://github.com/Xerolux/idm-heatpump-hass/releases/latest)
is the normal installation channel. The new guided setup and Smart Energy &
Comfort features described in this wiki are available in
[0.17.2-b6 beta](https://github.com/Xerolux/idm-heatpump-hass/releases/tag/v0.17.2-b6).

To try the beta, open the IDM Heatpump entry in the Marketplace (or in HACS),
use its version
selection/download action, enable prerelease versions if needed and select
`0.17.2-b6`. Back up Home Assistant before upgrading and restart Home Assistant
after downloading. A newer documentation page does not update the installed
integration automatically. Confirm the installed version in the integration's
diagnostics before looking for the new options.

Beta fixes have automated regression coverage. They are not a claim of
completed long-term or all-model hardware validation. See
[Stability & Release Readiness](Stability-and-Release-Readiness).

## Manual Installation

1. Download the latest [release](https://github.com/Xerolux/idm-heatpump-hass/releases) (`idm_heatpump.zip`)
2. Create the `idm_heatpump` directory under `custom_components/` if needed
3. Extract the ZIP contents directly into that directory; `manifest.json` must
   be immediately inside it, without another nested `idm_heatpump` directory:
   ```
   <ha-config>/custom_components/idm_heatpump/
   ```
4. Restart Home Assistant

## Enable Modbus TCP on the IDM heat pump

> **Required:** Full integration operation is only possible when Modbus TCP is
> enabled on the IDM Navigator/controller. Installing the Home Assistant
> integration cannot enable this controller setting remotely.

The official iDM documentation describes the relevant Navigator setting as
**Building management system / Gebäudeleittechnik → Modbus TCP → On / Ein**.
That menu sits at the controller's installer level: **have your heating
installer or iDM service enable Modbus TCP** — the integration never unlocks
it, and no access code is provided. Once your installer confirms the setting
is active, the practical sequence on the controller is:

1. Open the local IDM Navigator/controller display.
2. Open **Building management system** (German: **Gebäudeleittechnik**) —
   your installer handles the level access if the menu requires it.
3. Set **Modbus TCP** to **On / Enabled** (German: **Ein / Aktiv**).
4. Save the setting. Restart the Navigator/controller if the interface does
   not become available immediately.
5. Connect the Navigator to the local Ethernet network and note its IP address.
6. Use **TCP port 502** and normally **slave/unit ID 1** in this integration.

Menu names and permissions can differ between Navigator 2.0, Navigator 10,
Navigator Pro and firmware versions. If **Gebäudeleittechnik** or **Modbus TCP**
is missing, read-only, or locked, ask your heating installer or iDM service to
enable the interface. Do not change unrelated heating or safety parameters.

On a Navigator 10 the **Gebäudeleittechnik** menu (installer level) lists
**Modbus TCP**, **KNX** and **BACnet IP** as separate switches. Below them the
same menu releases, one by one, the values the controller may take from the
building management system; see
[IDM Navigator preparation](#idm-navigator-preparation). iDM operating manual
`ba_de_812650` Rev 0, a preliminary revision, p. 68.

The required setting belongs to the **IDM heat pump/Navigator**. A Modbus TCP
option on a PV inverter is a separate interface and does not enable Home
Assistant access to the heat pump.

Network checklist:

- Home Assistant and the Navigator must be able to reach each other locally.
- Prefer wired Ethernet; do not expose port 502 to the internet.
- Reserve the Navigator IP in the router or configure it consistently so it
  does not unexpectedly change.
- Test the address from Home Assistant's network, not only from a phone on a
  different Wi-Fi/VLAN.

Source: [official iDM technical documentation (PDF)](https://www.idm-energie.at/wp-content/uploads/2021/04/PV_Nutzung_GLT-Smartfox.pdf),
which specifies that **Modbus TCP** must be **On** in the Navigator's
**Gebäudeleittechnik** menu; iDM also documents TCP port 502 for Navigator
Modbus communication in its [technical PV/GLT documentation](https://www.idm-energie.at/wp-content/uploads/2021/04/tu_de_812184_myiDMenergy_PV_Variable-Stromtarife_Navigator-2.0-1.pdf).

## Setup

1. Go to **Settings → Devices & Services**
2. Click **Add Integration**
3. Search for **"IDM Heatpump"**
4. Follow the configuration wizard:
   - **Prerequisite shown in the flow**: Confirm that Navigator **Building management system → Modbus TCP** is enabled
   - **Start**: choose **Enter connection details manually** or **Scan the network for the heat pump**. The scan probes every host of a subnet once on the Modbus TCP port 502 — no Modbus data is sent or read — and lists the responding devices with IP address and, when resolvable, reverse-DNS hostname; the picked address pre-fills the connection form. The subnet field is pre-filled from Home Assistant's network adapter
   - **Automatic discovery**: since 0.33.0 Home Assistant can also offer the integration by itself — when a host with an `idm*` or `navigator*` hostname appears on the network via DHCP, a **Discovered** card for IDM Heatpump shows up under *Settings → Devices & Services* and opens the connection form with the address pre-filled. Discovery skips an existing entry with the same IP address, port 502 and unit ID 1, even if you set it up manually. You can still add other units on the same gateway manually using a different port or unit ID.
   - **Connection**: Enter a name, the heat pump IP/hostname, port 502, and slave ID 1
   - **Automatic plant detection**: after a successful connection test the wizard reads the plant configuration read-only from the controller (model, active heating circuits, zone modules, cascade) and shows it on the review step; the following steps open with these values instead of safe defaults. A failed detection silently keeps the defaults.
   - **Optional web access**: Enter the local Navigator web PIN; when using a Modbus proxy, also enable the proxy option and enter the original heat pump address as web host
   - **Heat pump series**: pick the series of your IDM heat pump on the review step. A series the controller did not report asks for the exact model next; **Another model** takes a typed name. The model is used by the optional firmware comparison and telemetry only
   - **Quick setup** can finish with defaults, longer timeouts for slow networks or staggered polling for shared gateways. You can also open the full options form.
   - **Setup depth**: Choose Standard, Advanced or Expert; these control detail, not which features are available
   - **Features**: Select the categories you want to configure, such as plant, Smart/Vanilla profile, energy, Health Monitor or comfort
   - **Feature pages**: Supply the requested sensors, circuit mappings and optional settings; review the ownership confirmation before enabling an automatic write feature
   - **Zones**: Configure the number of active rooms for each selected zone module
5. Review and confirm the configuration to finish. See [Configuration](Configuration) for changing the setup depth later.

### Setup flow

The same flow as a diagram. Every path ends in a working entry — the guided
levels only change how much is asked, never which features are available:

```mermaid
flowchart TD
    add["Add Integration → IDM Heatpump"] --> start{"Enter the address manually<br/>or scan the network?"}
    start -- "manually" --> prereq{"Modbus TCP enabled on<br/>the Navigator?"}
    start -- "network scan" --> scan["Subnet form (pre-filled from<br/>Home Assistant's adapters)"]
    scan --> scanres["Result list: IP plus<br/>reverse-DNS name,<br/>no Modbus data sent"]
    scanres --> prereq
    prereq -- "no" --> enable["Enable it on the controller:<br/>Building management system → Modbus TCP"]
    enable --> conn
    prereq -- "yes" --> conn["Connection form: name, host, port 502,<br/>slave ID 1, optional web PIN / proxy<br/>(host pre-filled after a scan)"]
    conn --> validate{"Connection validated:<br/>DNS/TCP check, Modbus probe,<br/>web login when a PIN is set"}
    validate -- "error" --> cause["Error form names the cause<br/>(see the table below)"]
    cause --> conn
    validate -- "Modbus unreachable,<br/>web PIN works" --> fallback{"Use web-only mode?"}
    fallback -- "yes" --> webonly["Web-only entry:<br/>read + limited control,<br/>Modbus options preserved"]
    fallback -- "retry Modbus" --> conn
    validate -- "ok" --> review["Detection review: confirm the Navigator model,<br/>detected plant (circuits, zones, cascade),<br/>choose the heat pump series and the setup depth"]
    review -- "Standard / Advanced / Expert" --> features["Feature categories:<br/>plant, profile, energy, health,<br/>comfort, forwarding, KNX"]
    features --> pages["Feature pages: requested sensors,<br/>circuit mappings, ownership<br/>confirmation for write features"]
    pages --> zones{"Zone modules<br/>selected?"}
    zones -- "yes" --> rooms["Zones: number of active<br/>rooms per zone module"]
    zones -- "no" --> finish
    rooms --> finish["Entry created — entities appear<br/>after the first successful poll"]
```

### Local Navigator web PIN (not cloud 2FA)

The optional web PIN is the **local network code configured on the Navigator
display**. It is separate from the myIDM app/cloud account, its password and
two-factor authentication.

On a German Navigator 2.0 display, configure it under:

**Einstellungen → Allgemeine Einstellungen → Netzwerkeinstellungen → Code
lokales Netzwerk**

Menu wording can vary by Navigator generation and firmware. An empty value or
`0` disables the local web interface. Entering cloud credentials or a temporary
two-factor code in Home Assistant will therefore be rejected.

Navigator 2.0 uses HTTP with or without CSRF, depending on firmware. Navigator 10 uses WebSocket. Pro zoning can occur with HTTP (`nav20`) or WebSocket (`nav10`). Check the detected protocol in diagnostics. Setup uses the
Modbus-detected model only to choose the first attempt, tries the other
supported protocol if necessary and stores the protocol that actually works.
Normal polling then stays on that known protocol. See [Local Navigator Web
Interface](Local-Web-Interface) for the complete lifecycle.

## Setup validation and error messages

The setup and reconfigure flows read a known IDM register. If that fails, a
short DNS/TCP check separates network failures from a reachable endpoint that
does not provide usable Modbus data. This allows Home Assistant to provide a
more useful cause instead of a generic connection error:

| Message | Meaning | What to check |
|---------|---------|---------------|
| Hostname not found | Local DNS/mDNS cannot resolve the entered name | Typing, local DNS, or use the heat pump IP |
| Connection refused | A device answered but rejected TCP | Modbus TCP is usually disabled, or the port is not 502 |
| Connection timed out | No TCP answer within 5 seconds | Wrong IP, powered-off controller, firewall, VLAN, or routing |
| Endpoint unreachable | The operating system cannot route to the address | Network/subnet/gateway configuration |
| No valid IDM register response | TCP works, but the Modbus probe failed | Slave ID (usually 1), proxy target, Modbus permission/activation |
| Web PIN rejected | Navigator web authentication failed | Correct the local PIN directly in the flow |
| Web interface unavailable | A PIN was supplied but web data cannot be read | Original web host, network access; clear PIN for Modbus-only mode |

The logs include host, port, slave ID, error class, and the recommended checks.
PIN values are never written to the log.

## Test the saved connection later

Open **Settings → Devices & Services → IDM Heatpump → Reconfigure → Test
current connection**. The test checks the saved Modbus endpoint and, when a
local web PIN is configured, the Navigator web endpoint. It is read-only: no
settings are saved and no heat-pump registers are written. The result can be
submitted again to repeat the test after correcting a network or controller
setting.

## Uninstallation

1. Go to **Settings → Devices & Services**
2. Find the **IDM Heatpump** integration
3. Click the three dots → **Delete**
4. (Optional) Delete the `custom_components/idm_heatpump/` folder
5. Restart Home Assistant

## Upgrade

Via the Marketplace (recommended) or HACS:
open the IDM Heatpump entry and choose **Update**, then restart Home
Assistant. New versions also appear as an update entity in Home Assistant's
**Updates** panel.

Manually: Repeat the manual installation (overwrites the old files).


## Automatic external power forwarding from Home Assistant

After the integration is installed, open the IDM Heatpump entry and choose
**Reconfigure → Features → External power forwarding**. Enabling forwarding
opens the sensor mapping page. Each field offers a searchable list of existing
Home Assistant sensor entities:

- PV surplus → IDM `pv_surplus` (registers 74–75)
- PV production → `pv_production` (78–79)
- House consumption → `house_consumption` (82–83)
- Battery charge/discharge → `battery_discharge` (84–85)
- Battery state of charge → `battery_soc` (86)
- Electric heater power → `electric_heater_power` (76–77)
- Bidirectional grid meter → derives `pv_surplus` (74–75); with a PV production sensor also `house_consumption` (82–83)

Power sensors must expose `W`, `kW` or `MW`; values are converted to kW before writing. Battery SOC must be a finite percentage from 0 to 100; fractional values are rounded. Invalid SOC is skipped, not forwarded as a replacement value. If the energy manager uses the openWB sign convention (negative means discharge), choose **Invert source sign**. Unavailable or invalid sensors are skipped; the integration never writes zero as a fallback.

When a battery is used, IDM support requires that register 84
(`battery_discharge`, battery charge/discharge) is written together with
battery SoC (register 86). Mapping only SoC is not sufficient and can make
the battery rows flicker or disappear; see
[#493](https://github.com/Xerolux/idm-heatpump-hass/issues/493).
Positive values mean discharge and negative values mean charging. For two
separate batteries, forward the sum of their signed power readings in the
same unit and sign convention. If the helper uses positive for charging,
enable the integration's battery-sign inversion.

A bidirectional grid meter can be selected directly (#519): choose its sign
convention (**positive = grid import** or **positive = export**), and the
integration normalizes the sign and derives the signed `pv_surplus`; together
with the PV production sensor it also derives `house_consumption`, including
mapped battery flow (charging counts negative). Explicitly selected surplus
and house-consumption sensors take precedence over the derivation, the grid
meter alone is never written as household consumption, and a mapping that
leaves the grid meter nothing to derive is rejected. See
[Smart Energy & Comfort](Smart-Energy-and-Comfort#bidirectional-grid-meter-as-the-surplus-source)
for the details.

### Important ownership rule

Only one system should actively write a given IDM GLT/PV register. Do not enable this forwarding for a register that is also written by SMARTFOX, openWB or another energy manager. Otherwise the last writer wins and values can oscillate.

### IDM Navigator preparation

1. On the Navigator/controller, open **BMS / Gebäudeleittechnik**.
2. Enable **Modbus TCP** and use port **502**. The normal Modbus slave/unit ID is **1**.
3. The GLT/energy-management input registers required by the installed system are released at the controller's installer level: **have your heating installer enable the GLT/PV function** — the integration never unlocks it. Some Navigator generations show a separate GLT/PV or energy-manager permission; the exact wording and access level depend on firmware and installer settings.
4. Save the setting and restart the controller only if the Navigator requests it.
5. Configure the Home Assistant options and verify the values in the Navigator GLT/energy-manager monitor, if available.

If the menu is missing or locked, ask the heating installer or iDM service to enable the GLT/Modbus-TCP function. SMARTFOX and openWB documentation confirms that these values are intended for an energy-manager/GLT interface, but the exact activation path is installation- and firmware-dependent.

**Release each value on the controller (Navigator 10).** The
**Gebäudeleittechnik** menu does more than switch Modbus TCP on. It holds a
separate **Yes/No** switch for every value the controller may take from the
building management system, and iDM's manual shows all of them set to **No**:
**GLT Außentemperatur** (outdoor temperature), **GLT Feuchtewert**
(humidity), **GLT Wärmespeichertemperatur** (heat storage temperature) and
**GLT Kältespeichertemperatur** (cold storage temperature). The manual states
that the controller uses such a value for its regulation only when its switch
is set to **Yes**. Have your installer set the switches for the values you
forward: **GLT Feuchtewert** for the humidity forwarding and for the humidity
written by `set_external_climate`, and the two storage switches for the
storage temperature forwarding. **GLT Außentemperatur** belongs to the library
register `ext_outdoor_temp`, which none of the forwarding options writes. The
PV and battery values are not in this list, and the manual does not say how
they are released. Not tested on a plant: whether a value written with its
switch at *No* is ignored without any error. iDM operating manual
`ba_de_812650` Rev 0, p. 68.

**Controller-side PV settings (Navigator 10, documented by iDM).** The same
manual (pp. 50–54) describes how the controller handles PV values:

- *Mindest-Batterieladestand* (minimum battery state of charge, 10–100 %,
  default 60 %): the heat pump uses PV power only above this value. The
  setting exists only on PV systems that also transmit battery values, and
  iDM recommends 60–80 %. This is a likely controller-side explanation for
  the register 84 requirement above, which iDM stated without giving a
  reason.
- *Zeitkonstante Mittelwert PV-Leistung* (installer level): the time interval
  over which the controller averages the PV power.
- The **PV Leistung** page shows the PV values the controller has received,
  depending on the configured PV signal, next to the power it expects for
  heating, cooling and hot water. It is the place to confirm that forwarding
  arrives.

The controller's own parameter help texts, served in the dictionary of its web
interface (read 2026-12-23), add three settings that the manual does not
describe:

- `PV025` *Trinkwarmwasser mit E-Heizstab* and `PV026`: the controller can
  raise hot water with its **own** heating element from PV surplus, in stages
  of 1–6 kW or directly with 6 kW; above the switchover temperature at sensor
  B41 only while the surplus exceeds the heat pump's power draw. This is not a
  heating element that another energy manager switches; see
  [Smart Energy & Comfort](Smart-Energy-and-Comfort#electric-heater-power-register-76).
- `SYSPV030` and `SYSPV031`: without a smart meter the controller calculates
  the surplus at the grid connection point from the PV yield and the house
  consumption it receives, adding the heat pump's power itself, with a static
  house consumption as the fallback. House consumption is therefore an input of
  the controller's own PV logic on this generation; whether the forwarded
  register 82 takes the place of the meter's live values is untested.

The manual names digital inputs, 0–10 V, S0 and the network as signal sources
but does not say which settings act on values written over Modbus; that has
not been tested with this integration.
