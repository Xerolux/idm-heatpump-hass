"""One local read or offline comparison. Print the self-contained HTML to PDF."""

import argparse
import asyncio
import html
import json
import os
import re
import sys
from getpass import getpass
from pathlib import Path


def report(current, previous=None, language="en"):
    wiki = Path(__file__).resolve().parents[1] / "docs/wiki"
    path = (wiki / "de" if language == "de" else wiki) / "Navigator-Technician-Reference.md"
    rows = []
    page = ""
    for line in path.read_text("utf8").splitlines():
        if re.fullmatch(r"`N2_\w+`", line):
            page = line.strip("`")
        if not line.startswith("|") or "`N2_" not in line:
            continue
        name, bounds, meaning, key = [x.strip(" `") for x in line.strip("|").split("|")]
        value = current["readings"].get(page, {}).get(key)
        old = (previous or {}).get("readings", {}).get(page, {}).get(key)
        flags = []
        if previous is not None and value != old:
            flags.append("Δ")
        limits = re.match(r"(-?[\d.,]+) … (-?[\d.,]+)", bounds)
        if limits and type(value) in (float, int):
            lo, hi = [float(v.replace(",", ".")) for v in limits.groups()]
            if not lo <= value <= hi:
                flags.append("Bereich am Regler prüfen" if language == "de" else "Verify range at controller")
        cells = [page, name, key, old, value, bounds, meaning, " ".join(flags)]
        rows.append(
            ('<tr class="warn">' if flags else "<tr>")
            + "".join("<td>" + html.escape(str(v if v is not None else "—")) + "</td>" for v in cells)
            + "</tr>"
        )
    titles = (
        "Menü|Parameter|API|Vorher|Jetzt|Bereich|Bedeutung|Prüfung"
        if language == "de"
        else "Menu|Field|API|Before|Now|Range|Meaning|Check"
    )
    return (
        """<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<style>body{font:14px system-ui;color:#123454}table{border-collapse:collapse;width:100%;table-layout:fixed}td,th{padding:7px;overflow-wrap:anywhere;border-bottom:1px solid #ccc;text-align:left}tr{break-inside:avoid}.warn{background:#ffedbb;font-weight:bold}@page{size:landscape}@media print{body{font-size:9pt}}</style>
<h1>iDM Navigator · Δ</h1><table><thead><tr><th>"""
        + "</th><th>".join(titles.split("|"))
        + "</th></tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table>"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--host")
    source.add_argument("--snapshot", type=Path)
    parser.add_argument("--compare", type=Path)
    parser.add_argument("--de", action="store_true")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(mode=0o700, exist_ok=False)
    previous = json.loads(args.compare.read_text("utf8")) if args.compare else None
    if args.host:
        from idm_heatpump.technician import read_technician_snapshot

        if not sys.stdin.isatty():
            raise SystemExit("Interactive terminal required")
        try:
            current = asyncio.run(
                read_technician_snapshot(
                    args.host, getpass("Network PIN: "), technician_code=getpass("Current technician code: ")
                )
            )
        except Exception:  # noqa: BLE001 - prevent disclosure of transport data
            raise SystemExit("Read failed. Do not retry automatically.") from None
        finally:
            print("Sign out locally now. Infosystem → delete 20005. Verify SERVICE is off.")
    else:
        current = json.loads(args.snapshot.read_text("utf8"))
    for name, content in [
        ("snapshot.json", json.dumps(current, indent=2)),
        ("report.html", report(current, previous, "de" if args.de else "en")),
    ]:
        with os.fdopen(
            os.open(args.output / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf8"
        ) as file:
            file.write(content)


if __name__ == "__main__":
    main()
