---
name: Field diagnostics / real-system data
about: Provide read-only diagnostics for flow-target, binary-register, firmware or Modbus transport validation
title: "[Field diagnostics]: "
labels: diagnostics, field-data
assignees: ''
---

## What should be validated?

Please select all that apply:

- [ ] Flow target / flow deviation (`hp_flow_temp` versus requested flow target)
- [ ] Binary register semantics (0/1, active-low, sentinel, firmware-specific values)
- [ ] COP validation data for DHW, defrost or another firmware version
- [ ] Modbus transport behavior / shared-connection preparation
- [ ] Other read-only validation

## Device and setup

- Heat pump model:
- Navigator generation: 2.0 / 10 / Pro / unknown
- Navigator firmware/software version:
- Active heating circuits:
- Zone modules / rooms:
- Optional modules: Solar / ISC / PV / Cascade / Booster / unknown
- Integration version:
- `idm-heatpump-api` version:
- Home Assistant version:

## Attachments

Please attach only data you are comfortable sharing publicly. Redact host names,
IP addresses, serial numbers, locations and personal information if needed.

- [ ] Home Assistant integration diagnostics export
- [ ] Screenshot(s) from the Navigator showing the same moment in time
- [ ] Relevant Home Assistant log excerpt

## IDM Web Capture

Raw values belong in a private capture, not in this issue.
Run **IDM Web Capture** against your Navigator — download it at
https://idmtools.xerolux.de/en/#download (Windows 10/11 x64:
https://idmtools.xerolux.de/download/idm-web-capture-1.19.18-windows-x64.zip —
extract and start; it updates itself). It only reads the local web interface and
all known readable Modbus registers and changes no settings. Upload the capture
only with your consent; the tool then shows a reference number (*Vorgangsnummer*):
32 characters made of the digits 0-9 and the letters a-f. Never attach a capture
or its receipt to this issue.

- [ ] I uploaded an IDM Web Capture of the time window below.
- Reference number shown after the upload:

## Time window

- Start time:
- End time:
- Approximate sampling interval:
- Operating state during capture: heating / DHW / cooling / defrost / standby / mixed

## Values visible in Home Assistant

Please list the relevant entity IDs and values, for example:

```text
sensor.idm_heatpump_hp_flow_temp =
sensor.idm_heatpump_thermal_power_flow_sensor =
sensor.idm_heatpump_power_consumption_hp =
binary_sensor.idm_heatpump_compressor_1 =
```

## Values visible on the Navigator

Please list the labels and values shown on the Navigator at the same time:

```text
Navigator label = value
Navigator label = value
```

## Safety confirmation

- [ ] I only collected read-only data.
- [ ] I did not run direct `write_register` tests against a real heat pump for this issue.
- [ ] I redacted private network and personal data where necessary.
