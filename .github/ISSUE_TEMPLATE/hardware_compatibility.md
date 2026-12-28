---
name: Hardware compatibility
about: Share whether a specific IDM model and firmware combination works
title: "[HARDWARE] "
labels: compatibility, hardware
assignees: ""
---

## Device

- Heat-pump model:
- Controller or Navigator version:
- Firmware version:
- Modbus TCP enabled:
- Connection path: direct / proxy / other:

## Installed versions

- Home Assistant version:
- Integration version:
- `idm-heatpump-api` version:
- `pymodbus` version, if known:

## Configuration

- Heating circuits in use:
- Zone modules and rooms:
- Solar / ISC / PV / cascade:

## Result

- Setup succeeds:
- First poll succeeds:
- Entities look correct:
- Any unavailable or missing entities:
- Any repair issues shown in Home Assistant:

## Diagnostics

Attach the integration diagnostics file if possible.
Remove credentials, hostnames, IP addresses, and serial numbers before posting.

## IDM Web Capture

A capture of a working plant is as valuable as one of a failing plant.
Run **IDM Web Capture** against your Navigator — download it at
https://idmtools.xerolux.de/en/#download (Windows 10/11 x64:
https://idmtools.xerolux.de/download/idm-web-capture-1.19.18-windows-x64.zip —
extract and start; it updates itself). It only reads the local web interface and
all known readable Modbus registers and changes no settings. Upload the capture
only with your consent; the tool then shows a reference number (*Vorgangsnummer*):
32 characters made of the digits 0-9 and the letters a-f. Never attach a capture
or its receipt to this issue.

- Reference number shown after the upload (or "not run" and why):
