# Setup and configuration walkthrough

Follow the first connection in order, or jump to the area you need. This guide shows **IDM Heatpump 0.44.0–0.44.1** in Home Assistant 2026.11.0 with a simulated Navigator 10. The addresses, sensors and scan results are examples. Use the values from your own system.

<video class="flow-video" controls playsinline preload="none" width="100%" poster="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/poster.jpg" aria-label="Setup and configuration walkthrough"><source src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/walkthrough.mp4" type="video/mp4"><track kind="captions" src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/walkthrough.vtt" srclang="en" label="English"></video>

[Watch or download the video](https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/walkthrough.mp4) · [Captions](https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/walkthrough.vtt) · 1:48 · English narration (synthetic voice)

**Video chapters** · 0:00 Setup · 0:30 Options · 0:39 Calendars · 0:50 Energy · 1:00 Sensors · 1:11 Advice · 1:21 Permissions · 1:38 Diagnostics

For a first look, turn on **plant write protection** at the review step. Expand a screenshot below to see the controls and select the image for full size. The [configuration reference](Configuration) explains individual values.

## First connection

**Choose a setup method**

After [installation](Installation-and-Setup), go to **Settings → Devices & services → Add integration** and search for **IDM**. Choose manual entry if you know the address. A discovered controller can also open a prefilled form.

<figure class="flow-shot"><a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/start.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/start.png" alt="Choose a setup method" width="560" loading="lazy"></a></figure>

**Scan a local subnet**

Enter the network of the heat pump in CIDR notation. Check the suggested network, especially if Home Assistant runs in a container. Scan only networks you administer.

<details class="flow-shot"><summary>Screenshot 02 · Scan a local subnet</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/scan.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/scan.png" alt="Scan a local subnet" width="560" loading="lazy"></a>

</details>

**Select a result**

An open Modbus port makes a device a candidate. Select the matching address and check it in the next form. The connection test follows there.

<details class="flow-shot"><summary>Screenshot 03 · Select a result</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/results.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/results.png" alt="Select a result" width="560" loading="lazy"></a>

</details>

**Enter connection details**

Use a descriptive name. Enter the controller address, TCP port and slave ID. **502** and **1** are common defaults. For a proxy, enter its Modbus address here and the controller’s direct address for web access. Web access uses the local network code from the Navigator display.

<details class="flow-shot"><summary>Screenshot 04 · Enter connection details</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/manual.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/manual.png" alt="Enter connection details" width="560" loading="lazy"></a>

</details>

**Resolve a missing PIN**

With local web access selected, supply the local PIN. For Modbus alone, turn that switch off. Keep the PIN private. A myIDM password or a one-time code will fail here.

<details class="flow-shot"><summary>Screenshot 05 · Resolve a missing PIN</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/validation.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/validation.png" alt="Resolve a missing PIN" width="560" loading="lazy"></a>

</details>

**Review detection and write protection**

With Modbus, **Standard** is preselected for local readings and controls. **Advanced** adds local analysis and the Predictive Advisor. Check the circuit letters and zone count. Leave the Navigator override on automatic unless detection is wrong. The example detects two circuits over Modbus without a web software version. Enable **Plant write protection** to start with monitoring. A previously started action can still restore its original state.

<figure class="flow-shot"><a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/review.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/review.png" alt="Review detection and write protection" width="560" loading="lazy"></a></figure>

**Choose the heat pump series**

Use the series on the nameplate. It identifies the physical model for optional firmware comparison and telemetry. This is separate from the Navigator controller type.

<details class="flow-shot"><summary>Screenshot 07 · Choose the heat pump series</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/family.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/family.png" alt="Choose the heat pump series" width="560" loading="lazy"></a>

</details>

**Select the exact model**

If a series needs clarification, choose the exact output range. A recognized model in the same series can skip this page.

<details class="flow-shot"><summary>Screenshot 08 · Select the exact model</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/model.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/model.png" alt="Select the exact model" width="560" loading="lazy"></a>

</details>

**Use a model outside the list**

Choose **Another model** and type the designation. Leave out serial numbers, addresses and owner details.

<details class="flow-shot"><summary>Screenshot 09 · Use a model outside the list</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/custom.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/custom.png" alt="Use a model outside the list" width="560" loading="lazy"></a>

</details>

**Assign areas and finish**

After saving, Home Assistant may offer device names and areas. Assign them now or skip this step. Confirm the new entry appears under Devices & services.

<details class="flow-shot"><summary>Screenshot 10 · Assign areas and finish</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/finish.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/finish.png" alt="Assign areas and finish" width="560" loading="lazy"></a>

</details>

## If Modbus fails

**Retry or use local web access**

Check that Modbus TCP is enabled on the controller, then check host, port and slave ID. With a PIN, the flow can offer a web-only fallback. This screenshot shows a simulated refusal. For monitoring only, enable write protection in the next step. See [local web support](Local-Web-Interface) for the controls available on your controller.

<details class="flow-shot"><summary>Screenshot 11 · Retry or use local web access</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/fallback.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/fallback.png" alt="Retry or use local web access" width="560" loading="lazy"></a>

</details>

**Set web polling**

Choose the web interval and write protection. Only data available from the web interface can appear. Once Modbus works, return to **Reconfigure → Change connection settings** and test again.

<details class="flow-shot"><summary>Screenshot 12 · Set web polling</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/web-only.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/web-only.png" alt="Set web polling" width="560" loading="lazy"></a>

</details>

## Find the right settings

**Gear or three-dot menu?**

Find your entry under **Settings → Devices & services → IDM Heatpump**. The gear on the entry opens options. The three dots next to it lead to Reconfigure. In this example the demo has multiple subdevices.

<figure class="flow-shot"><a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/entry.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/entry.png" alt="Gear or three-dot menu?" width="760" loading="lazy"></a></figure>

**Choose one of five areas**

A check mark indicates an enabled option. A dash means off. These symbols describe configuration, not current connectivity. Open a single area and expand the rows you need. Saving reloads the entry.

<figure class="flow-shot"><a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/menu.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/menu.png" alt="Choose one of five areas" width="560" loading="lazy"></a></figure>

**Review a new write or beta feature**

When prompted, read what the newly enabled function can change. If another system already controls the same function, close the dialog and check ownership first. Routine edits usually save directly.

<details class="flow-shot"><summary>Screenshot 15 · Review a new write or beta feature</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/notice.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/notice.png" alt="Review a new write or beta feature" width="560" loading="lazy"></a>

</details>

## 1 · Plant and safety

**Circuits, interval and write protection**

Keep **A** selected and add only installed circuits. Start with the existing polling interval. For monitoring, leave write protection on. To change only the interval, save this form without expanding another section.

<details class="flow-shot"><summary>Screenshot 16 · Circuits, interval and write protection</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/plant.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/plant.png" alt="Circuits, interval and write protection" width="560" loading="lazy"></a>

</details>

**Bring calendar entities back**

On a supported Navigator 10, store the PIN via Reconfigure. Enable additional web data, **Controller time programs** and **Time-program calendars**. For level sensors alone leave the final switch off. Check the [time programs](Time-Programs) after the next refresh.

<details class="flow-shot"><summary>Screenshot 17 · Bring calendar entities back</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/calendars.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/calendars.png" alt="Bring calendar entities back" width="560" loading="lazy"></a>

</details>

**Equipment and zones**

Choose Standard (Vanilla) or Advanced (Smart), then match the cascade, zones and active rooms to the installation. Room counts beyond the chosen module count are ignored. Use differential mode only for suitable circuits.

<details class="flow-shot"><summary>Screenshot 18 · Equipment and zones</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/equipment.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/equipment.png" alt="Equipment and zones" width="560" loading="lazy"></a>

</details>

**Connection mode and polling**

Check the connection mode before adjusting retries and timeout. Modbus-only mode prevents web reads. Change one timing value at a time and verify the effect in diagnostics.

<details class="flow-shot"><summary>Screenshot 19 · Connection mode and polling</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/transport.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/transport.png" alt="Connection mode and polling" width="560" loading="lazy"></a>

</details>

**Comfort schedule**

Check the circuit, time windows and target temperature. Automatic scheduling can write setpoints. Only confirm exclusive control if no other schedule manages those values.

<details class="flow-shot"><summary>Screenshot 20 · Comfort schedule</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/comfort.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/comfort.png" alt="Comfort schedule" width="560" loading="lazy"></a>

</details>

## 2 · Energy, PV and tariffs

**Tariff and heating comparison**

Select the electricity price and optional PV forecast. Choose your season start, then select the comparison fuel and enter its price and efficiency. Leave the fuel off if you do not need a comparison.

<details class="flow-shot"><summary>Screenshot 21 · Tariff and heating comparison</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/energy.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/energy.png" alt="Tariff and heating comparison" width="560" loading="lazy"></a>

</details>

**Costs and minimum energy**

Check the fixed energy price and carbon factor. The minimum energy threshold delays period efficiency figures until the sample is large enough.

<details class="flow-shot"><summary>Screenshot 22 · Costs and minimum energy</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/costs.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/costs.png" alt="Costs and minimum energy" width="560" loading="lazy"></a>

</details>

**Hot water from surplus power**

Check the source first, then the minimum surplus, battery reserve, target and maximum duration. Enabling this automation can start hot-water charging. See [Smart Energy & Comfort](Smart-Energy-and-Comfort).

<details class="flow-shot"><summary>Screenshot 23 · Hot water from surplus power</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/surplus.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/surplus.png" alt="Hot water from surplus power" width="560" loading="lazy"></a>

</details>

**Forward external power**

Check W versus kW and the signs for battery discharge and grid import. Compare the selected readings with your meter before enabling writes. Leave unused sources empty.

<details class="flow-shot"><summary>Screenshot 24 · Forward external power</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/power.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/power.png" alt="Forward external power" width="560" loading="lazy"></a>

</details>

## 3 · Sensors and forwarding

**Decide which values to send**

The three switches enable room temperature, humidity and storage temperature forwarding separately. Start by configuring the sources with forwarding off.

<details class="flow-shot"><summary>Screenshot 25 · Decide which values to send</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/sensors.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/sensors.png" alt="Decide which values to send" width="560" loading="lazy"></a>

</details>

**Assign room sensors and offsets**

Match each sensor to its heating circuit. Check the season boundaries and apply a correction only for a known measurement offset. A correction changes the value sent to the controller.

<details class="flow-shot"><summary>Screenshot 26 · Assign room sensors and offsets</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/rooms.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/rooms.png" alt="Assign room sensors and offsets" width="560" loading="lazy"></a>

</details>

**Humidity and storage sensors**

Select a humidity source and verify the physical position of each storage sensor. Top and bottom readings are separate. Clear unused assignments.

<details class="flow-shot"><summary>Screenshot 27 · Humidity and storage sensors</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/sources.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/sources.png" alt="Humidity and storage sensors" width="560" loading="lazy"></a>

</details>

**Intervals and tolerances**

Start with defaults. An interval controls the update cadence, and a tolerance filters small changes. Check the actual value at the controller after enabling forwarding.

<details class="flow-shot"><summary>Screenshot 28 · Intervals and tolerances</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/timing.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/timing.png" alt="Intervals and tolerances" width="560" loading="lazy"></a>

</details>

**KNX bridge**

Review send and receive permissions separately. Receiving commands can change heat pump settings. Check the base address and overrides against ETS. The link under the base address opens the [group address generator](https://xerolux.github.io/idm-heatpump-hass/docs/knx-generator/) directly.

<details class="flow-shot"><summary>Screenshot 29 · KNX bridge</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/knx.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/knx.png" alt="KNX bridge" width="560" loading="lazy"></a>

</details>

## 4 · Advice and AI

**Separate advice from automation**

Choose predictive advice and optional room sources. Sensors selected here inform recommendations. To send temperatures to the controller, use Sensors and forwarding instead. The experimental AI adviser has separate settings.

<details class="flow-shot"><summary>Screenshot 30 · Separate advice from automation</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/advice.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/advice.png" alt="Separate advice from automation" width="560" loading="lazy"></a>

</details>

**Building and weather**

Enter known design values only. Select an available weather entity when enabling the weather recommendation. These settings help interpret demand.

<details class="flow-shot"><summary>Screenshot 31 · Building and weather</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/building.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/building.png" alt="Building and weather" width="560" loading="lazy"></a>

</details>

**Health and cycling**

Review compressor starts and short run times together. The thresholds flag patterns for investigation. They do not set a compressor limit.

<details class="flow-shot"><summary>Screenshot 32 · Health and cycling</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/health.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/health.png" alt="Health and cycling" width="560" loading="lazy"></a>

</details>

**Reporting and learning**

Choose notification preferences, schedule, learning and storage budget. Start with a manual report to check the selected language and data.

<details class="flow-shot"><summary>Screenshot 33 · Reporting and learning</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/reports.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/reports.png" alt="Reporting and learning" width="560" loading="lazy"></a>

</details>

**Provider and consent**

Check which service receives data before granting cloud consent. For a local setup, verify the local endpoint. Never post credentials or include them in screenshots. See [AI adviser](Experimental-AI-Adviser).

<details class="flow-shot"><summary>Screenshot 34 · Provider and consent</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/provider.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/provider.png" alt="Provider and consent" width="560" loading="lazy"></a>

</details>

**Observe or simulate**

Choose the mode on the main form. Expand observation, select a weather source and enter **PROGNOSE** when enabling or switching modes. Start with observation. Simulation evaluates hypothetical actions without operating the plant.

<details class="flow-shot"><summary>Screenshot 35 · Observe or simulate</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/optimizer.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/optimizer.png" alt="Observe or simulate" width="560" loading="lazy"></a>

</details>

## 5 · External interfaces

**Check existing permissions**

The menu shows separate read and control grants. Leave both disabled unless a trusted bridge needs them. In the next two images, dark bars conceal the entry ID and generated keys.

<figure class="flow-shot"><a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/interfaces.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/interfaces.png" alt="Check existing permissions" width="560" loading="lazy"></a></figure>

**Read power and tariff data**

Use HTTPS. Enable only the data the client needs. An existing key stays valid until you explicitly replace or revoke it. Configure a replacement in the client before relying on its readings.

<details class="flow-shot"><summary>Screenshot 37 · Read power and tariff data</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/bridge-read.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/bridge-read.png" alt="Read power and tariff data" width="560" loading="lazy"></a>

</details>

**Experimental power limit**

Read access alone does not grant control. A control key can limit power and stop the compressor. A communication failure can leave a limit active. Check the permitted client, the limits and your recovery procedure before authorizing control.

<details class="flow-shot"><summary>Screenshot 38 · Experimental power limit</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/bridge-control.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/bridge-control.png" alt="Experimental power limit" width="560" loading="lazy"></a>

</details>

**Revoke one or both permissions**

Choose **Revoke access** and select just the keys to remove. Save and reopen the menu to check the status. Verify any active limit separately at the plant.

<details class="flow-shot"><summary>Screenshot 39 · Revoke one or both permissions</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/revoke.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/revoke.png" alt="Revoke one or both permissions" width="560" loading="lazy"></a>

</details>

## Reconfigure an existing entry

**Choose a maintenance task**

Use the three dots on the entry and **Reconfigure**. Features leads to the same five areas. Heat pump model opens the series and model selection shown above.

<figure class="flow-shot"><a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/reconfigure.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/reconfigure.png" alt="Choose a maintenance task" width="560" loading="lazy"></a></figure>

**Change address or PIN**

If the router assigned a new address, edit the existing entry here. Confirm the direct web host when using a proxy. Disabling web access here removes the stored PIN when saved.

<details class="flow-shot"><summary>Screenshot 41 · Change address or PIN</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/connection.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/connection.png" alt="Change address or PIN" width="560" loading="lazy"></a>

</details>

**Test without saving**

Select **Test current connection**. Check Modbus and web results separately. The example has a successful Modbus response and skips the web test because no PIN is stored. This test leaves settings unchanged.

<details class="flow-shot"><summary>Screenshot 42 · Test without saving</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/diagnostics.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/diagnostics.png" alt="Test without saving" width="560" loading="lazy"></a>

</details>

**Optional plant reports**

Read the list of transmitted fields before deciding. The unchanged myIDM ID associates reports with the same installation. Local operation works without enabling reports.

<details class="flow-shot"><summary>Screenshot 43 · Optional plant reports</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/telemetry.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/telemetry.png" alt="Optional plant reports" width="560" loading="lazy"></a>

</details>

**Optional firmware comparison**

Review this consent separately. The comparison uses community observations. A reported version is neither an official update offer nor an instruction to install firmware.

<details class="flow-shot"><summary>Screenshot 44 · Optional firmware comparison</summary>

<a href="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/firmware.png"><img src="https://xerolux.github.io/idm-heatpump-hass/docs/images/config-flow/en/firmware.png" alt="Optional firmware comparison" width="560" loading="lazy"></a>

</details>
