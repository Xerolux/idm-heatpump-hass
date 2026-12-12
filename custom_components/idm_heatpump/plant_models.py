"""Catalogue of IDM heat-pump models offered in the config flow.

Current models follow the official iDM price list 2026 (valid 2026-04-01 to
2027-03-31); earlier series are taken from the iDM model lists for 2011–2026
(BAFA lists and price lists). The catalogue is a convenience and never a gate:
a plant that is not listed keeps the free-text entry.
"""

from __future__ import annotations

from typing import Final

#: Select value for no model.
PLANT_MODEL_UNSPECIFIED: Final = "none"

#: Select value for a model that is not in the catalogue.
PLANT_MODEL_OTHER: Final = "other"

_STORAGES = ("Sole BA (HGL) (PU)", "Sole-H BA", "Wasser BA (HGL) (PU)", "Wasser-H BA")
_COMPLETED = ("(Complete HGL)", "(HGL Complete / BA)")


def _named(prefix: str, sizes: tuple[int, ...], suffix: str = "") -> tuple[str, ...]:
    return tuple(f"{prefix} {size}{suffix}" for size in sizes)


def _sw_legacy(sizes: tuple[int, ...], variants: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(f"TERRA SW {size} {variant}" for size in sizes for variant in variants)


#: Model families in menu order, each with its model names. A name is the
#: stored and the reported value, so it must stay byte-identical once released.
PLANT_MODEL_FAMILIES: Final[dict[str, tuple[str, ...]]] = {
    "AERO ALM": (
        "AERO ALM 2-8",
        "AERO ALM 4-12",
        "AERO ALM 6-15",
        "AERO ALM 8-18",
        "AERO ALM 10-24",
        "AERO ALM 10-50 Max",
    ),
    "AERO SLM": ("AERO SLM 3-11", "AERO SLM 6-17"),
    "AERO ILM": (
        "AERO ILM 2-7",
        "AERO ILM 2-7 Teilbar",
        "AERO ILM 4-13",
        "AERO ILM 4-13 HGL",
        "AERO ILM 4-13 Teilbar",
        "AERO ILM 7-13",
    ),
    "TERRA AL": (
        "TERRA AL 17 Twin (P)",
        "TERRA AL 24 Twin (P)",
        "TERRA AL 32 Twin",
        "TERRA AL 32 Twin (P)",
        "TERRA AL 50 Max",
    ),
    "TERRA CL": (
        "TERRA CL 8 (HGL)",
        "TERRA CL 8 BA (HGL) (PU)",
        "TERRA CL 10 (HGL)",
        "TERRA CL 10 BA (HGL) (PU)",
        "TERRA CL 12 (HGL)",
        "TERRA CL 12 BA (HGL) (PU)",
        "TERRA CL 15 (HGL)",
        "TERRA CL 15 BA (HGL)",
        "TERRA CL 20 Twin (HGL) (P)",
        "TERRA CL 22 BA (HGL)",
        "TERRA CL 25 Twin (HGL) (P)",
        "TERRA CL 27 BA (HGL)",
        "TERRA CL 30 Twin (HGL) (P)",
        "TERRA CL 33",
        "TERRA CL 33 BA (HGL)",
    ),
    "TERRA D": _named("TERRA D", (5, 7, 9, 11, 13, 16, 18, 21, 23, 28, 33), " HGL")
    + _named("TERRA DE", (7, 9, 11, 13, 16), " HGL"),
    "TERRA IL": _named("TERRA IL", (7, 9, 11), " Complete"),
    "TERRA ML": (
        "TERRA ML 6 BA",
        "TERRA ML 8-13 (Complete) (HGL)",
        "TERRA ML 11-18 (Complete) (HGL)",
        "TERRA ML 12 (HGL)",
    ),
    "TERRA MAX SW": tuple(
        f"TERRA MAX {size} SW {variant}"
        for size, storages in ((50, (0, 2)), (60, (0, 2)), (70, (0, 2)), (90, (0,)))
        for variant in tuple(_STORAGES[i] for i in storages)
    ),
    "TERRA SW": _sw_legacy((5, 7), _STORAGES[2:])
    + _sw_legacy((15,), _STORAGES)
    + _sw_legacy((19,), _STORAGES)
    + _sw_legacy((22,), _STORAGES[:2] + _STORAGES[3:])
    + _sw_legacy((26,), _STORAGES)
    + _sw_legacy((30,), _STORAGES[1:])
    + _sw_legacy((37, 45), _STORAGES[2:])
    + _sw_legacy((6, 13), _COMPLETED)
    + _sw_legacy((8,), _COMPLETED + _STORAGES[1:])
    + _sw_legacy((10,), _COMPLETED + _STORAGES)
    + _sw_legacy((12,), _STORAGES)
    + _sw_legacy((17,), _COMPLETED + _STORAGES)
    + _named("TERRA SW", (6, 8, 10, 13, 17))
    + ("TERRA SW 10 H",),
    "TERRA SW Twin": _named("TERRA SW", (13, 19, 22), " Twin H") + _named("TERRA SW", (20, 26, 32, 35, 42), " Twin"),
    "TERRA SW Max": (
        "TERRA SW 35 Max H",
        "TERRA SW 50 Max (HGL) (P)",
        "TERRA SW 50 Max H",
        "TERRA SW 50 Max H 513",
        "TERRA SW 55 Max",
        "TERRA SW 60 Max (HGL) (P)",
        "TERRA SW 70 Max",
        "TERRA SW 70 Max (HGL) (P)",
        "TERRA SW 70 Max H",
        "TERRA SW 70 Max H 513",
        "TERRA SW 85 Max",
        "TERRA SW 90 Max (HGL) (P)",
        "TERRA SW 90 Max H",
        "TERRA SW 90 Max H 513",
        "TERRA SW 110 Max",
        "TERRA SW 140 Max",
        "TERRA SW 140 Max H",
        "TERRA SW 170 Max",
        "TERRA SW 180 Max H",
        "TERRA SW 220 Max",
        "TERRA SW 280 Max",
    ),
    "TERRA SWM": ("TERRA SWM 3-13", "TERRA SWM 6-17"),
    "iPUMP": (
        "iPUMP A 2-7",
        "iPUMP A 3-11",
        "iPUMP A8 ONE",
        "iPUMP A12 ONE",
        "iPUMP ALM 2-8",
        "iPUMP ALM 4-12",
        "iPUMP N5",
        "iPUMP T 2-8",
        "iPUMP T 3-13",
        "iPUMP T7",
        "iPUMP T7 ONE",
        "iPUMP T7 Prozessumkehr",
        "iPUMP T9 BOOSTER",
        "iPUMP T18",
    ),
    "Booster": ("Booster 10", "Booster 20"),
}

#: Every catalogue name in family order.
PLANT_MODEL_CATALOGUE: Final[tuple[str, ...]] = tuple(name for names in PLANT_MODEL_FAMILIES.values() for name in names)

_FAMILY_OF: Final[dict[str, str]] = {name: family for family, names in PLANT_MODEL_FAMILIES.items() for name in names}
_FOLD = str.maketrans({"–": "-", "—": "-"})
_DROP = str.maketrans({char: None for char in " ()/-+"})


def _key(value: str) -> str:
    return "".join(value.translate(_FOLD).casefold().translate(_DROP).split())


_KEYS: Final[dict[str, str]] = {_key(name): name for name in PLANT_MODEL_CATALOGUE}


def canonical_plant_model(value: object) -> str | None:
    """Return the catalogue name a label refers to, ignoring case and separators.

    Controller labels such as ``AERO ALM6-15`` resolve to ``AERO ALM 6-15`` so
    one plant is always reported under one spelling.
    """
    if value is None:
        return None
    return _KEYS.get(_key(str(value)))


def plant_model_family(name: object) -> str | None:
    """Return the family of a catalogue model, else ``None``."""
    known = canonical_plant_model(name)
    return _FAMILY_OF.get(known) if known is not None else None


def plant_model_select_default(stored: object) -> str:
    """Select value that represents a stored model: a catalogue name, other, or none."""
    if stored in (None, ""):
        return PLANT_MODEL_UNSPECIFIED
    known = canonical_plant_model(stored)
    if known is not None:
        return known
    return PLANT_MODEL_OTHER


def stored_plant_model(value: object) -> str | None:
    """The model a report carries for a stored value: a catalogue name, else a plain label."""
    known = canonical_plant_model(value)
    if known is not None:
        return known
    from .telemetry import plant_model_text

    return plant_model_text(value)
