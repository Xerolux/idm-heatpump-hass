"""Generate the wiki page that lists every IDM heat pump of the model catalogue.

Writes ``docs/wiki/Heat-Pump-Models.md`` and its German mirror from
``custom_components/idm_heatpump/plant_models.py`` so the published list can
never drift from the list the config flow offers.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from custom_components.idm_heatpump.plant_models import (
    PLANT_MODEL_CATALOGUE,
    PLANT_MODEL_FAMILIES,
)

PAGE_EN = REPO_ROOT / "docs" / "wiki" / "Heat-Pump-Models.md"
PAGE_DE = REPO_ROOT / "docs" / "wiki" / "de" / "Heat-Pump-Models.md"

# Which series the iDM price list 2026 still carries, and which only the
# earlier model lists know. Documentation evidence, not a controller fact.
CURRENT = (
    "AERO ALM",
    "AERO SLM",
    "TERRA AL",
    "TERRA SWM",
    "TERRA SW Twin",
    "TERRA SW Max",
    "iPUMP",
    "Booster",
)
EARLIER = ("AERO ILM", "TERRA CL", "TERRA D", "TERRA IL", "TERRA ML", "TERRA MAX SW", "TERRA SW")

_INTRO_EN = """# IDM heat pump models

The Navigator does not tell which heat pump it belongs to: a Navigator 10
reports no model, so the model is your choice. Pick it once and the optional
[firmware comparison](Telemetry#firmware-orientation) and the
[plant telemetry](Telemetry) take it over. Nothing is written to the heat pump
and nothing is sent until you enable one of the two.

## Where to choose it

- **New setup**: the review step after the connection test offers *Heat pump
  series*. A series the controller did not report asks for the exact model
  next. *Another model* takes a typed name.
- **Existing setup**: **Reconfigure → Heat pump model**. The consent forms
  show the model on file and no longer ask for it.
- **Right after the update**: Settings → Repairs shows a dismissible notice
  whose *Fix* button opens the same selection. It appears once per notice:
  completing the dialog, dismissing it or having a model on file ends it for
  good; later updates do not bring it back.

The list below is generated from the integration's catalogue: {count} models
in {series} series. A plant that is not listed keeps the free-text entry.

## Series in the iDM price list 2026
"""

_INTRO_DE = """# IDM-Wärmepumpen-Modelle

Der Navigator verrät nicht, zu welcher Wärmepumpe er gehört: Ein Navigator 10
meldet kein Modell, die Wahl liegt also bei dir. Einmal gewählt, übernehmen
der optionale [Firmware-Vergleich](Telemetry#firmware-orientierung) und die
[Anlagen-Telemetrie](Telemetry) das Modell. In die Wärmepumpe wird nichts
geschrieben, und gesendet wird nichts, bevor du eines von beiden aktivierst.

## Wo du es wählst

- **Neue Einrichtung**: Die Übersicht nach dem Verbindungstest bietet
  *Wärmepumpen-Baureihe*. Eine Baureihe, die der Regler nicht gemeldet hat,
  fragt als Nächstes das genaue Modell ab. *Anderes Modell* nimmt einen
  eingetragenen Namen.
- **Bestehende Einrichtung**: **Neu konfigurieren → Wärmepumpen-Modell**. Die
  Einwilligungsformulare zeigen das hinterlegte Modell und fragen nicht mehr
  danach.
- **Direkt nach dem Update**: Unter Einstellungen → Repairs erscheint ein
  verwerfbarer Hinweis, dessen Schaltfläche *Beheben* dieselbe Auswahl öffnet.
  Er erscheint einmal pro Hinweis: Der abgeschlossene Dialog, das Verwerfen
  oder ein hinterlegtes Modell beenden ihn endgültig; spätere Updates holen
  ihn nicht zurück.

Die Liste unten wird aus dem Katalog der Integration erzeugt: {count} Modelle
in {series} Baureihen. Eine nicht gelistete Anlage bleibt beim Freitext.

## Baureihen der iDM-Preisliste 2026
"""


def _table(names: tuple[str, ...]) -> str:
    rows = "".join(f"| {name} |\n" for name in names)
    return f"| Model |\n|---|\n{rows}"


def _table_de(names: tuple[str, ...]) -> str:
    rows = "".join(f"| {name} |\n" for name in names)
    return f"| Modell |\n|---|\n{rows}"


def _sections(families: tuple[str, ...], table) -> str:
    return "\n".join(f"### {family}\n\n{table(PLANT_MODEL_FAMILIES[family])}" for family in families)


_OUTRO_EN = (
    """
## Earlier series

These series appear in the iDM model lists for 2011–2026 but no longer in the
price list 2026. They stay selectable so an older plant is not forced into
free text.

"""
    + _sections(EARLIER, _table)
    + """

## Sources and limits

- The names follow the iDM price list 2026 (valid 2026-04-01 to 2027-03-31)
  and the iDM model lists for 2011–2026, which cite the BAFA heat-pump lists
  and earlier price lists. `TERRA SW 140 Max H` is known from the price list
  2024 only.
- This is documentation evidence. No name was verified against a nameplate or
  read from a plant. Spelling variants such as `MAX` or `TWIN` in uppercase
  resolve to the same model.
- A model the controller reports wins over your choice. When that label names
  a catalogue model it is reported under the catalogue spelling, so one plant
  is never split by case or spacing; an unlisted label is sent as spelled.
- Free text accepts letters, digits and the separators space, dot, plus,
  slash, hyphen and underscore, up to 80 characters.
"""
)

_OUTRO_DE = (
    """
## Frühere Baureihen

Diese Baureihen stehen in den iDM-Modelllisten 2011–2026, aber nicht mehr in
der Preisliste 2026. Sie bleiben wählbar, damit eine ältere Anlage nicht in
Freitext gezwungen wird.

"""
    + _sections(EARLIER, _table_de)
    + """

## Quellen und Grenzen

- Die Namen folgen der iDM-Preisliste 2026 (gültig 01.04.2026 bis 31.03.2027)
  und den iDM-Modelllisten 2011–2026, die die BAFA-Wärmepumpenlisten und
  frühere Preislisten als Quellen nennen. `TERRA SW 140 Max H` ist nur aus der
  Preisliste 2024 bekannt.
- Das ist Dokumentationsbeleg. Kein Name wurde gegen ein Typenschild geprüft
  oder aus einer Anlage gelesen. Schreibweisen wie `MAX` oder `TWIN` in
  Großbuchstaben führen zum selben Modell.
- Ein Modell, das der Regler meldet, geht vor deiner Wahl. Nennt diese
  Bezeichnung ein Katalogmodell, wird es in der Katalogschreibweise gemeldet,
  damit eine Anlage nicht durch Groß- oder Kleinschreibung getrennt wird; eine
  nicht gelistete Bezeichnung wird so gesendet, wie sie gemeldet wird.
- Freitext akzeptiert Buchstaben, Ziffern und die Trennzeichen Leerzeichen,
  Punkt, Plus, Schrägstrich, Bindestrich und Unterstrich, höchstens 80
  Zeichen.
"""
)


def render_en() -> str:
    count, series = len(PLANT_MODEL_CATALOGUE), len(PLANT_MODEL_FAMILIES)
    assert set(CURRENT) | set(EARLIER) == set(PLANT_MODEL_FAMILIES)
    return _INTRO_EN.format(count=count, series=series) + "\n" + _sections(CURRENT, _table) + _OUTRO_EN


def render_de() -> str:
    count, series = len(PLANT_MODEL_CATALOGUE), len(PLANT_MODEL_FAMILIES)
    return _INTRO_DE.format(count=count, series=series) + "\n" + _sections(CURRENT, _table_de) + _OUTRO_DE


def main(argv: list[str] | None = None) -> int:
    """Write both pages; ``--check`` only reports whether they are current."""
    check = "--check" in (argv if argv is not None else sys.argv[1:])
    for path, text in ((PAGE_EN, render_en()), (PAGE_DE, render_de())):
        if check:
            if not path.exists() or path.read_text(encoding="utf-8") != text:
                print(f"out of date: {path.relative_to(REPO_ROOT)}")
                return 1
            continue
        path.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {path.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
