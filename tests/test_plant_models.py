from __future__ import annotations

from pathlib import Path

import pytest

from custom_components.idm_heatpump.plant_models import (
    PLANT_MODEL_CATALOGUE,
    PLANT_MODEL_FAMILIES,
    PLANT_MODEL_OTHER,
    PLANT_MODEL_UNSPECIFIED,
    canonical_plant_model,
    plant_model_family,
    plant_model_select_default,
    stored_plant_model,
)


def test_catalogue_is_unique_and_every_model_has_its_series() -> None:
    assert len(PLANT_MODEL_CATALOGUE) == len(set(PLANT_MODEL_CATALOGUE)) == 168
    assert PLANT_MODEL_UNSPECIFIED not in PLANT_MODEL_CATALOGUE
    assert PLANT_MODEL_OTHER not in PLANT_MODEL_CATALOGUE
    assert PLANT_MODEL_OTHER not in PLANT_MODEL_FAMILIES
    assert {plant_model_family(name) for name in PLANT_MODEL_CATALOGUE} == set(PLANT_MODEL_FAMILIES)


def test_every_stored_name_is_a_label_the_report_schema_carries() -> None:
    from custom_components.idm_heatpump.telemetry import plant_model_text

    assert all(stored_plant_model(name) == name for name in PLANT_MODEL_CATALOGUE)
    # Variant brackets are outside the plain-label schema on purpose.
    assert plant_model_text("TERRA CL 8 (HGL)") is None


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("AERO ALM 6-15", "AERO ALM 6-15"),
        ("aero alm6-15", "AERO ALM 6-15"),
        ("AERO ALM 10-50 MAX", "AERO ALM 10-50 Max"),
        ("  Terra   SWM 3–13 ", "TERRA SWM 3-13"),
        ("terra sw 13 twin h", "TERRA SW 13 Twin H"),
        ("terra cl 8 ba hgl pu", "TERRA CL 8 BA (HGL) (PU)"),
        ("AERO ALM 3-10", None),
        ("", None),
        (None, None),
        (7, None),
    ],
)
def test_canonical_plant_model(value: object, expected: str | None) -> None:
    assert canonical_plant_model(value) == expected


@pytest.mark.parametrize(
    ("stored", "expected"),
    [
        ("", "none"),
        (None, "none"),
        ("AERO ALM 6-15", "AERO ALM 6-15"),
        ("Terra SWM 3-13", "TERRA SWM 3-13"),
        ("Wärmepumpe 2019", "other"),
    ],
)
def test_select_default(stored: object, expected: str) -> None:
    assert plant_model_select_default(stored) == expected


def test_family_of_unknown_model_is_none() -> None:
    assert plant_model_family("nope") is None
    assert plant_model_family("AERO SLM 3-11") == "AERO SLM"


def test_wiki_model_pages_list_the_whole_catalogue_and_are_current() -> None:
    from scripts.generate_heat_pump_model_page import main

    for path in (
        "docs/wiki/Heat-Pump-Models.md",
        "docs/wiki/de/Heat-Pump-Models.md",
    ):
        page = Path(path).read_text(encoding="utf-8")
        assert all(f"| {name} |" in page for name in PLANT_MODEL_CATALOGUE)
    assert main(["--check"]) == 0
