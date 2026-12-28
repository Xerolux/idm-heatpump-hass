---
name: Bug report
about: Report reproducible incorrect behavior
title: "[BUG] "
labels: bug
assignees: ""

---

**Describe the bug**
Describe the problem and what you expected instead.

**To Reproduce**
Steps to reproduce the behavior:
1.
2.
3.

**Expected behavior**
A clear and concise description of what you expected to happen.

**Screenshots**
If applicable, add screenshots to help explain your problem.

**Environment**
- Home Assistant version:
- Integration version:
- `idm-heatpump-api` version:
- `pymodbus` version, if known:
- Heat-pump model (e.g. IDM Navigator 2.0 / 10 / Pro):
- Controller or Navigator version:
- Firmware version:
- Active heating circuits:
- Zone modules and rooms:
- Operating system: HA OS / Container / Core / Supervised / other:
- Connection path: direct / proxy / other:

**Error Logs**
Please enable debug logging and paste relevant log entries:
```yaml
logger:
  default: info
  logs:
    custom_components.idm_heatpump: debug
```

```
Paste logs here...
```

**Diagnostics**
Please download the diagnostics data from the integration page and attach it.
Remove credentials, hostnames, IP addresses, and serial numbers before posting.

**IDM Web Capture reference number**
Run **IDM Web Capture** against your Navigator — download it at
https://idmtools.xerolux.de/en/#download (Windows 10/11 x64:
https://idmtools.xerolux.de/download/idm-web-capture-1.19.18-windows-x64.zip —
extract and start; it updates itself). It only reads the local web interface and
all known readable Modbus registers and changes no settings. Upload the capture
only with your consent; the tool then shows a reference number (*Vorgangsnummer*):
32 characters made of the digits 0-9 and the letters a-f. Never attach a capture
or its receipt to this issue.

- Reference number shown after the upload (or "not run" and why):

**Additional context**
Add any other context about the problem here.
