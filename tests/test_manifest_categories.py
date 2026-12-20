"""Drift guard for the manifest's ``categories``.

Home Assistant reads the categories and hands them to the Marketplace catalog
without validating them, HACS reports a manifest that has none and validates
the ones it finds against Home Assistant's list, and hassfest accepts one to
three unique values shaped ``name`` or ``parent.name`` and asks for a parent to
be dropped when one of its subcategories is listed. The rules below are pinned
from the categories page:

https://contributors.home-assistant.io/core/integrations/categories/
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "custom_components" / "idm_heatpump" / "manifest.json"

# hassfest's manifest schema: ``^[a-z0-9_]+(\.[a-z0-9_]+)?$``, one to three unique values
CATEGORY_SHAPE = re.compile(r"^[a-z0-9_]+(\.[a-z0-9_]+)?$")
MAX_CATEGORIES = 3

# Categories describe the product, not its entities: an IDM heat pump, which
# also makes the domestic hot water. The primary category comes first.
EXPECTED_CATEGORIES = ("climate.heat_pumps_air_conditioning", "climate.water_heaters")


def _manifest() -> Any:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def _categories() -> Any:
    return _manifest()["categories"]


def test_manifest_keys_keep_the_order_hassfest_demands() -> None:
    """hassfest rejects any order but domain, name, then the rest alphabetically."""
    keys = list(_manifest())
    assert keys[:2] == ["domain", "name"]
    assert keys[2:] == sorted(keys[2:]), keys


def test_manifest_names_the_product_categories_primary_first() -> None:
    """HACS reports a manifest without categories; the primary one comes first."""
    assert _categories() == list(EXPECTED_CATEGORIES)


def test_categories_are_one_to_three_unique_well_formed_values() -> None:
    """hassfest and HACS refuse anything else."""
    categories = _categories()
    assert isinstance(categories, list)
    assert 1 <= len(categories) <= MAX_CATEGORIES
    assert all(isinstance(category, str) for category in categories)
    assert len(set(categories)) == len(categories)
    assert all(CATEGORY_SHAPE.match(category) for category in categories)


def test_no_category_is_implied_by_a_listed_subcategory() -> None:
    """hassfest asks for a parent to be removed next to one of its subcategories."""
    categories = _categories()
    assert isinstance(categories, list)
    parents = {category.split(".", 1)[0] for category in categories if "." in category}
    assert not parents & set(categories)
