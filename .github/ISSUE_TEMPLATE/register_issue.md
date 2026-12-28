---
name: Register issue
about: Report a wrong, missing, unsafe, or unsupported Modbus register
title: "[REGISTER] "
labels: register, compatibility
assignees: ""
---

## Register

- Register key, if known:
- Address, if known:
- Read or write:
- Data type or unit, if known:

## Device

- Heat-pump model:
- Controller or Navigator version:
- Firmware version:
- Active heating circuits:
- Zone modules and rooms:
- Integration version:
- `idm-heatpump-api` version:

## Observed behavior

Describe what Home Assistant shows or what the register returns.

## Expected behavior

Describe what the device UI or documentation suggests should happen.

## IDM Web Capture

Run **IDM Web Capture** against your Navigator — download it at
https://idmtools.xerolux.de/en/#download (Windows 10/11 x64:
https://idmtools.xerolux.de/download/idm-web-capture-1.19.18-windows-x64.zip —
extract and start; it updates itself). It only reads the local web interface and
all known readable Modbus registers and changes no settings. Upload the capture
only with your consent; the tool then shows a reference number (*Vorgangsnummer*):
32 characters made of the digits 0-9 and the letters a-f. Never attach a capture
or its receipt to this issue.

- Reference number shown after the upload:

## Evidence

Attach diagnostics, debug logs, screenshots, or documentation excerpts.
Raw register values go through the IDM Web Capture upload, not into this issue.
Remove credentials, hostnames, IP addresses, and serial numbers before posting.

## Safety note

Do not test writes to EEPROM-sensitive, service, or unknown registers unless a maintainer explicitly asks for a controlled reproduction.
