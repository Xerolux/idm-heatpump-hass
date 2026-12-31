"""Translation-key parity guard across strings.json, en.json and de.json.

Home Assistant loads a custom integration's runtime translations from
``translations/<language>.json`` only — ``strings.json`` is the source
template, not a runtime fallback. A key that exists in ``strings.json`` but
not in ``translations/en.json`` (or in ``en.json`` but not ``de.json``) makes
the UI fall back to raw field keys in one or both languages. That happened
with the energy-manager option fields (labels and descriptions existed in
``strings.json`` and in the guided-flow sections, but the plain options step
carried them in neither translation file), and the #478 flow-field guard only
validates ``strings.json``, so the gap stayed invisible.

Rules enforced here:

1. every leaf key in ``strings.json`` exists in ``translations/en.json``
   with an identical value (English source of truth);
2. every leaf key in ``translations/en.json`` exists in ``translations/de.json``
   (no English fallback in the German UI) and is non-empty;
3. ``translations/de.json`` carries no keys ``en.json`` lacks.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from custom_components.idm_heatpump import entity_names_i18n

ROOT = Path(__file__).resolve().parents[1]
COMPONENT = ROOT / "custom_components" / "idm_heatpump"
STRINGS = json.loads((COMPONENT / "strings.json").read_text(encoding="utf-8"))
EN = json.loads((COMPONENT / "translations" / "en.json").read_text(encoding="utf-8"))
DE = json.loads((COMPONENT / "translations" / "de.json").read_text(encoding="utf-8"))


def _flatten(node: object, prefix: str = "") -> dict[str, str]:
    flat: dict[str, str] = {}
    if isinstance(node, dict):
        for key, value in node.items():
            flat.update(_flatten(value, f"{prefix}.{key}" if prefix else key))
    else:
        assert isinstance(node, str)
        flat[prefix] = node
    return flat


STRINGS_FLAT = _flatten(STRINGS)
EN_FLAT = _flatten(EN)
DE_FLAT = _flatten(DE)


def test_strings_json_is_translated_in_english() -> None:
    missing = sorted(set(STRINGS_FLAT) - set(EN_FLAT))
    assert not missing, (
        "translations/en.json is missing keys that strings.json declares "
        "(the English UI would show raw field keys): " + ", ".join(missing)
    )
    diverging = [k for k in STRINGS_FLAT if EN_FLAT.get(k) != STRINGS_FLAT[k]]
    assert not diverging, (
        "translations/en.json values must equal strings.json (English source "
        "of truth); diverging: " + ", ".join(diverging)
    )


def test_english_is_fully_translated_to_german() -> None:
    missing = sorted(set(EN_FLAT) - set(DE_FLAT))
    assert not missing, (
        "translations/de.json is missing keys that translations/en.json has "
        "(the German UI would fall back to English): " + ", ".join(missing)
    )
    empty = sorted(k for k in EN_FLAT if not DE_FLAT.get(k, "").strip())
    assert not empty, "empty German translations: " + ", ".join(empty)


def test_german_has_no_orphan_keys() -> None:
    orphans = sorted(set(DE_FLAT) - set(EN_FLAT))
    assert not orphans, "translations/de.json carries keys the English file lacks (dead or renamed keys): " + ", ".join(
        orphans
    )


# Partial runtime translations shipped alongside the full en/de pair. Home
# Assistant merges translations/<lang>.json over translations/en.json, so a
# subset file is valid: translated keys appear in the user's language and the
# remainder falls back to English. The guard keeps the subset honest — no
# orphan keys, no empty values, and every {placeholder} of the English source
# must survive the translation.
PARTIAL_LANGUAGES = ("es", "it", "nl", "ro", "cs", "pl")
_PLACEHOLDER = re.compile(r"\{[a-z_]+\}")


@pytest.mark.parametrize("language", PARTIAL_LANGUAGES)
def test_partial_translation_files_stay_translatable_subsets(language: str) -> None:
    path = COMPONENT / "translations" / f"{language}.json"
    assert path.exists(), f"translations/{language}.json is declared but missing"
    flat = _flatten(json.loads(path.read_text(encoding="utf-8")))

    orphans = sorted(set(flat) - set(EN_FLAT))
    assert not orphans, (
        f"translations/{language}.json carries keys the English file lacks "
        "(dead or renamed keys): " + ", ".join(orphans)
    )

    empty = sorted(k for k, v in flat.items() if not v.strip())
    assert not empty, f"empty {language} translations: " + ", ".join(empty)

    broken = []
    for key, value in flat.items():
        expected = sorted(_PLACEHOLDER.findall(EN_FLAT[key]))
        actual = sorted(_PLACEHOLDER.findall(value))
        if expected != actual:
            broken.append(f"{key}: expected {expected}, got {actual}")
    assert not broken, (
        f"translations/{language}.json lost or invented placeholders "
        "(the UI would render raw template values): " + "; ".join(broken)
    )


def test_french_entity_names_preserve_placeholders_and_translate() -> None:
    """The French pilot publishes a complete entity block: every key keeps the
    English placeholders and the user-facing keys are actually translated."""
    path = COMPONENT / "translations" / "fr.json"
    fr = json.loads(path.read_text(encoding="utf-8"))
    entity = fr["entity"]

    # Every English entity name must exist in the French block (the generator
    # fills untranslated keys with the English fallback, so the block is whole).
    en_entity = EN["entity"]
    for platform, keys in en_entity.items():
        for key, payload in keys.items():
            assert platform in entity and key in entity[platform], f"fr.json is missing {platform}.{key}"
            assert entity[platform][key].get("name"), f"fr.json has no name for {platform}.{key}"
            fr_name = entity[platform][key]["name"]
            expected = sorted(_PLACEHOLDER.findall(payload["name"]))
            actual = sorted(_PLACEHOLDER.findall(fr_name))
            assert expected == actual, f"fr.{platform}.{key} placeholders: {fr_name!r} vs {payload['name']!r}"

    # The pilot is a translation, not just the English fallback, for the keys
    # a French user sees first.
    assert entity["sensor"]["health_score"]["name"] == "Score de santé de l'installation"
    assert entity["sensor"]["outdoor_temp"]["name"] == "Température extérieure"
    assert entity["sensor"]["calculated_cop"]["name"] == "Coefficient de performance (actuel)"
    assert entity["sensor"]["energy_cop_total"]["name"] == "COP PAC total"
    assert entity["binary_sensor"]["health_low_cop"]["name"] == "COP anormalement bas"
    assert entity["button"]["acknowledge_errors"]["name"] == "Acquitter les erreurs"


def test_extra_language_override_tables_are_in_sync_with_the_published_names() -> None:
    """``entity_names_i18n`` is the source of every entity block beyond en/de.

    A table name that differs from the published file means the generator was
    not re-run after the table changed, and a placeholder that drifted from the
    English name renders a raw template value in that language. The generator
    matches register-backed keys by key across platforms and keeps the declared
    platform only for keys the English block does not have (see
    ``build_language_block``), so both are checked here.
    """
    table = entity_names_i18n.EXTRA_LANGUAGE_NAMES
    assert entity_names_i18n.PUBLISHED_LANGUAGES == tuple(sorted(table))
    assert not {"en", "de"} & set(table), "English and German are the source of truth, not overrides"
    assert table, "the override table is empty although PUBLISHED_LANGUAGES is derived from it"

    for language in entity_names_i18n.PUBLISHED_LANGUAGES:
        path = COMPONENT / "translations" / f"{language}.json"
        assert path.exists(), f"{language} is published but has no translation file"
        published = json.loads(path.read_text(encoding="utf-8"))["entity"]
        stale = []
        for platform, names in table[language].items():
            assert platform in EN["entity"], f"{language}.{platform} is not an entity platform"
            assert names, f"{language}.{platform} is an empty table"
            for key, name in names.items():
                assert name == name.strip() and name, f"{language}.{platform}.{key} is blank or padded"
                homes = [item for item, keys in EN["entity"].items() if key in keys]
                for target in homes or [platform]:
                    if homes:
                        expected = sorted(_PLACEHOLDER.findall(EN["entity"][target][key]["name"]))
                        assert sorted(_PLACEHOLDER.findall(name)) == expected, (
                            f"{language}.{target}.{key} placeholders: {name!r} vs {EN['entity'][target][key]['name']!r}"
                        )
                    if published.get(target, {}).get(key, {}).get("name") != name:
                        stale.append(f"{target}.{key}: table {name!r} vs {language}.json")
        assert not stale, (
            f"entity_names_i18n.py and translations/{language}.json differ "
            "(re-run scripts/generate_entity_translations.py): " + "; ".join(stale)
        )


@pytest.mark.parametrize("translations", [STRINGS, EN, DE])
def test_setup_dialog_labels_and_knx_field_help(translations: dict) -> None:
    config = translations["config"]
    step = config["step"]["plant_model"]
    assert step["data"]["plant_model"] != "plant_model"
    assert "{family}" in step["description"]
    assert config["error"]["already_configured"] == config["abort"]["already_configured"]
    for section in ("config", "options"):
        for key, text in _flatten(translations[section]).items():
            if key.endswith(".data_description.knx_base_address"):
                assert "{generator_url}" in text


@pytest.mark.parametrize("language", ("cs", "fr", "it", "nl", "pl"))
def test_cloud_consent_translation_discloses_new_forecast_scope(language: str) -> None:
    """A renewed consent cannot be presented using the old operating-data text."""
    flat = _flatten(json.loads((COMPONENT / "translations" / f"{language}.json").read_text(encoding="utf-8")))
    fields = [value for key, value in flat.items() if key.endswith(".ai_cloud_consent_incl_forecast")]
    assert fields
    terms = {"cs": "prognóz", "fr": "prévisions", "it": "previsioni", "nl": "prognoses", "pl": "prognoz"}
    assert all(terms[language] in value.lower() for value in fields)
    assert not any(key.endswith(".ai_cloud_consent") for key in flat)
