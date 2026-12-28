"""Tests for Home Assistant repair flows."""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.helpers import issue_registry as ir

from custom_components.idm_heatpump.const import (
    CONF_DETECTED_NAVIGATOR_VERSION,
    CONF_DETECTED_SOFTWARE_VERSION,
    CONF_DETECTED_WEB_VARIANT,
    CONF_SOLAR_THERMAL,
    CONF_WEB_ENABLED,
    CONF_WEB_PIN,
)
from custom_components.idm_heatpump.firmware_notice import fingerprint
from custom_components.idm_heatpump.repairs import async_create_fix_flow
from custom_components.idm_heatpump.web_data import IdmWebAuthenticationFailed

_ROOT = Path(__file__).resolve().parents[1]
_COMPONENT = _ROOT / "custom_components" / "idm_heatpump"
#: ``strings.json`` plus the two full runtime translations. Home Assistant
#: serves a custom integration from ``translations/<language>.json``; the
#: partial language files fall back to English for what they do not carry.
_DIALOG_FILES = (
    _COMPONENT / "strings.json",
    _COMPONENT / "translations" / "en.json",
    _COMPONENT / "translations" / "de.json",
)
_PLACEHOLDER = re.compile(r"\{([a-z_]+)\}")


@pytest.fixture
def repair_entry(mock_config_entry):
    mock_config_entry.options = {**mock_config_entry.options, CONF_WEB_ENABLED: True}
    mock_config_entry.data = {**mock_config_entry.data, CONF_WEB_PIN: ""}
    return mock_config_entry


@pytest.mark.asyncio
async def test_web_pin_missing_repair_requires_a_choice(mock_hass, repair_entry) -> None:
    mock_hass.config_entries.async_entries.return_value = [repair_entry]
    flow = await async_create_fix_flow(mock_hass, "web_pin_missing", {"entry_id": repair_entry.entry_id})

    result = await flow.async_step_init()

    assert result["type"] == "form"
    assert result["step_id"] == "init"


@pytest.mark.asyncio
async def test_web_pin_missing_repair_disables_web_supplement(mock_hass, repair_entry) -> None:
    mock_hass.config_entries.async_entries.return_value = [repair_entry]
    flow = await async_create_fix_flow(mock_hass, "web_pin_missing", {"entry_id": repair_entry.entry_id})

    result = await flow.async_step_disable_web({})

    assert result["type"] == "create_entry"
    mock_hass.config_entries.async_update_entry.assert_called_once()
    _, kwargs = mock_hass.config_entries.async_update_entry.call_args
    assert kwargs["data"][CONF_WEB_PIN] == ""
    assert kwargs["options"][CONF_WEB_ENABLED] is False
    ir.async_delete_issue.assert_any_call(mock_hass, "idm_heatpump", f"web_pin_missing_{repair_entry.entry_id}")
    ir.async_delete_issue.assert_any_call(
        mock_hass, "idm_heatpump", f"web_authentication_failed_{repair_entry.entry_id}"
    )
    mock_hass.config_entries.async_reload.assert_awaited_once_with(repair_entry.entry_id)


@pytest.mark.asyncio
async def test_web_pin_missing_repair_sets_valid_pin(mock_hass, repair_entry) -> None:
    mock_hass.config_entries.async_entries.return_value = [repair_entry]
    flow = await async_create_fix_flow(mock_hass, "web_pin_missing", {"entry_id": repair_entry.entry_id})
    supplement = SimpleNamespace(
        navigator_version="Navigator 10",
        software_version="NAV10_20.24",
        web_variant="nav10",
    )

    with patch(
        "custom_components.idm_heatpump.repairs.async_read_web_supplement",
        new=AsyncMock(return_value=supplement),
    ) as read_web:
        result = await flow.async_step_set_pin({CONF_WEB_PIN: " 1234 "})

    assert result["type"] == "create_entry"
    read_web.assert_awaited_once_with("192.168.1.100", "1234", hass=flow.hass)
    _, kwargs = mock_hass.config_entries.async_update_entry.call_args
    assert kwargs["data"][CONF_WEB_PIN] == "1234"
    assert kwargs["data"][CONF_DETECTED_NAVIGATOR_VERSION] == "Navigator 10"
    assert kwargs["data"][CONF_DETECTED_SOFTWARE_VERSION] == "NAV10_20.24"
    assert kwargs["data"][CONF_DETECTED_WEB_VARIANT] == "nav10"
    assert kwargs["options"][CONF_WEB_ENABLED] is True
    ir.async_delete_issue.assert_any_call(mock_hass, "idm_heatpump", f"web_pin_missing_{repair_entry.entry_id}")
    ir.async_delete_issue.assert_any_call(
        mock_hass, "idm_heatpump", f"web_authentication_failed_{repair_entry.entry_id}"
    )


@pytest.mark.asyncio
async def test_web_authentication_repair_uses_same_pin_flow(mock_hass, repair_entry) -> None:
    mock_hass.config_entries.async_entries.return_value = [repair_entry]
    flow = await async_create_fix_flow(
        mock_hass,
        "web_authentication_failed",
        {"entry_id": repair_entry.entry_id},
    )

    result = await flow.async_step_init()

    assert result["type"] == "form"
    assert result["step_id"] == "init"


@pytest.mark.asyncio
async def test_web_pin_missing_repair_rejects_invalid_pin(mock_hass, repair_entry) -> None:
    mock_hass.config_entries.async_entries.return_value = [repair_entry]
    flow = await async_create_fix_flow(mock_hass, "web_pin_missing", {"entry_id": repair_entry.entry_id})

    with patch(
        "custom_components.idm_heatpump.repairs.async_read_web_supplement",
        new=AsyncMock(side_effect=IdmWebAuthenticationFailed),
    ):
        result = await flow.async_step_set_pin({CONF_WEB_PIN: "0000"})

    assert result["type"] == "form"
    assert result["step_id"] == "set_pin"
    assert result["errors"][CONF_WEB_PIN] == "invalid_web_pin"
    mock_hass.config_entries.async_update_entry.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize("web_result", [None, TimeoutError("web timeout")])
async def test_web_pin_repair_rejects_unreachable_web_interface(mock_hass, repair_entry, web_result) -> None:
    mock_hass.config_entries.async_entries.return_value = [repair_entry]
    flow = await async_create_fix_flow(mock_hass, "web_authentication_failed", {"entry_id": repair_entry.entry_id})
    read_result = (
        AsyncMock(side_effect=web_result) if isinstance(web_result, Exception) else AsyncMock(return_value=web_result)
    )

    with patch("custom_components.idm_heatpump.repairs.async_read_web_supplement", new=read_result):
        result = await flow.async_step_set_pin({CONF_WEB_PIN: "1234"})

    assert result["type"] == "form"
    assert result["errors"]["base"] == "web_cannot_connect"
    mock_hass.config_entries.async_update_entry.assert_not_called()


@pytest.mark.asyncio
async def test_repair_aborts_without_its_config_entry(mock_hass) -> None:
    """A repair for a removed entry must abort instead of writing nowhere."""
    mock_hass.config_entries.async_entries.return_value = []
    flow = await async_create_fix_flow(mock_hass, "web_pin_missing", {"entry_id": "gone"})

    assert (await flow.async_step_init())["reason"] == "entry_not_found"
    assert (await flow.async_step_set_pin())["reason"] == "entry_not_found"
    assert (await flow.async_step_disable_web())["reason"] == "entry_not_found"


@pytest.mark.asyncio
async def test_repair_finds_the_only_entry_without_an_id(mock_hass, repair_entry) -> None:
    mock_hass.config_entries.async_entries.return_value = [repair_entry]
    flow = await async_create_fix_flow(mock_hass, "web_pin_missing", {})

    result = await flow.async_step_init()

    assert result["step_id"] == "init"
    # The resolved entry is cached for the following steps.
    assert flow._get_entry() is repair_entry


@pytest.mark.asyncio
async def test_repair_routes_the_selected_action(mock_hass, repair_entry) -> None:
    mock_hass.config_entries.async_entries.return_value = [repair_entry]
    flow = await async_create_fix_flow(mock_hass, "web_pin_missing", {"entry_id": repair_entry.entry_id})

    set_pin = await flow.async_step_init({"action": "set_pin"})
    assert set_pin["step_id"] == "set_pin"

    disable = await flow.async_step_init({"action": "disable_web"})
    assert disable["step_id"] == "disable_web"

    unknown = await flow.async_step_init({"action": "something_else"})
    assert unknown["step_id"] == "init"


@pytest.mark.asyncio
async def test_repair_rejects_an_empty_pin(mock_hass, repair_entry) -> None:
    mock_hass.config_entries.async_entries.return_value = [repair_entry]
    flow = await async_create_fix_flow(mock_hass, "web_pin_missing", {"entry_id": repair_entry.entry_id})

    result = await flow.async_step_set_pin({CONF_WEB_PIN: "  "})

    assert result["step_id"] == "set_pin"
    assert result["errors"] == {CONF_WEB_PIN: "web_pin_required"}


@pytest.mark.asyncio
async def test_disable_web_step_shows_its_confirmation(mock_hass, repair_entry) -> None:
    mock_hass.config_entries.async_entries.return_value = [repair_entry]
    flow = await async_create_fix_flow(mock_hass, "web_pin_missing", {"entry_id": repair_entry.entry_id})

    result = await flow.async_step_disable_web(None)

    assert result["step_id"] == "disable_web"


@pytest.mark.asyncio
async def test_solar_unused_repair_asks_for_a_choice(mock_hass, repair_entry) -> None:
    mock_hass.config_entries.async_entries.return_value = [repair_entry]
    flow = await async_create_fix_flow(
        mock_hass, f"solar_module_unused_{repair_entry.entry_id}", {"entry_id": repair_entry.entry_id}
    )

    result = await flow.async_step_init()

    assert result["type"] == "form"
    assert result["step_id"] == "init"


@pytest.mark.asyncio
async def test_solar_unused_repair_disables_the_module(mock_hass, repair_entry) -> None:
    ir.async_delete_issue.reset_mock()
    mock_hass.config_entries.async_entries.return_value = [repair_entry]
    flow = await async_create_fix_flow(
        mock_hass, f"solar_module_unused_{repair_entry.entry_id}", {"entry_id": repair_entry.entry_id}
    )

    result = await flow.async_step_disable({})

    assert result["type"] == "create_entry"
    mock_hass.config_entries.async_update_entry.assert_called_once()
    _, kwargs = mock_hass.config_entries.async_update_entry.call_args
    assert kwargs["options"][CONF_SOLAR_THERMAL] is False
    ir.async_delete_issue.assert_called_once_with(
        mock_hass, "idm_heatpump", f"solar_module_unused_{repair_entry.entry_id}"
    )
    mock_hass.config_entries.async_reload.assert_awaited_once_with(repair_entry.entry_id)


@pytest.mark.asyncio
async def test_solar_unused_repair_keep_dismisses_the_suggestion(mock_hass, repair_entry) -> None:
    ir.async_delete_issue.reset_mock()
    coordinator = MagicMock()
    repair_entry.runtime_data = SimpleNamespace(coordinator=coordinator)
    mock_hass.config_entries.async_entries.return_value = [repair_entry]
    flow = await async_create_fix_flow(
        mock_hass, f"solar_module_unused_{repair_entry.entry_id}", {"entry_id": repair_entry.entry_id}
    )

    result = await flow.async_step_keep({})

    assert result["type"] == "create_entry"
    coordinator.dismiss_solar_suggestion.assert_called_once()
    ir.async_delete_issue.assert_called_once_with(
        mock_hass, "idm_heatpump", f"solar_module_unused_{repair_entry.entry_id}"
    )
    mock_hass.config_entries.async_reload.assert_not_awaited()


@pytest.mark.asyncio
async def test_solar_repair_without_a_matching_entry_id_aborts_both_steps(mock_hass, repair_entry) -> None:
    """Neither step may touch an entry it was not created for."""
    mock_hass.config_entries.async_entries.return_value = [repair_entry]
    flow = await async_create_fix_flow(mock_hass, "solar_module_unused_other", {"entry_id": "other"})

    disabled = await flow.async_step_disable({})
    assert disabled["type"] == "abort"
    assert disabled["reason"] == "entry_not_found"

    kept = await flow.async_step_keep({})
    assert kept["type"] == "abort"
    assert kept["reason"] == "entry_not_found"


@pytest.mark.asyncio
async def test_solar_repair_with_several_entries_and_no_id_cannot_pick_one(mock_hass, repair_entry) -> None:
    second = MagicMock()
    second.entry_id = "other_entry"
    mock_hass.config_entries.async_entries.return_value = [repair_entry, second]
    flow = await async_create_fix_flow(mock_hass, "solar_module_unused", {})

    result = await flow.async_step_disable({})

    assert result["type"] == "abort"
    assert result["reason"] == "entry_not_found"


@pytest.mark.asyncio
async def test_solar_repair_init_routes_the_keep_action(mock_hass, repair_entry) -> None:
    from custom_components.idm_heatpump.repairs import _ACTION_KEEP_SOLAR

    ir.async_delete_issue.reset_mock()
    coordinator = MagicMock()
    repair_entry.runtime_data = SimpleNamespace(coordinator=coordinator)
    mock_hass.config_entries.async_entries.return_value = [repair_entry]
    flow = await async_create_fix_flow(
        mock_hass, f"solar_module_unused_{repair_entry.entry_id}", {"entry_id": repair_entry.entry_id}
    )

    result = await flow.async_step_init({"action": _ACTION_KEEP_SOLAR})

    assert result["type"] == "create_entry"
    coordinator.dismiss_solar_suggestion.assert_called_once_with()


@pytest.mark.asyncio
async def test_solar_repair_init_routes_the_disable_action(mock_hass, repair_entry) -> None:
    from custom_components.idm_heatpump.repairs import _ACTION_DISABLE_SOLAR

    ir.async_delete_issue.reset_mock()
    mock_hass.config_entries.async_entries.return_value = [repair_entry]
    flow = await async_create_fix_flow(
        mock_hass, f"solar_module_unused_{repair_entry.entry_id}", {"entry_id": repair_entry.entry_id}
    )

    result = await flow.async_step_init({"action": _ACTION_DISABLE_SOLAR})

    assert result["type"] == "create_entry"
    _, kwargs = mock_hass.config_entries.async_update_entry.call_args
    assert kwargs["options"][CONF_SOLAR_THERMAL] is False
    ir.async_delete_issue.assert_called_once_with(
        mock_hass, "idm_heatpump", f"solar_module_unused_{repair_entry.entry_id}"
    )
    mock_hass.config_entries.async_reload.assert_awaited_once_with(repair_entry.entry_id)


@pytest.mark.asyncio
async def test_solar_repair_finds_the_only_entry_without_an_id(mock_hass, repair_entry) -> None:
    """Like the web-pin flow: a single entry is picked without an issue entry id."""
    ir.async_delete_issue.reset_mock()
    mock_hass.config_entries.async_entries.return_value = [repair_entry]
    flow = await async_create_fix_flow(mock_hass, "solar_module_unused", {})

    result = await flow.async_step_disable({})

    assert result["type"] == "create_entry"
    _, kwargs = mock_hass.config_entries.async_update_entry.call_args
    assert kwargs["options"][CONF_SOLAR_THERMAL] is False
    mock_hass.config_entries.async_reload.assert_awaited_once_with(repair_entry.entry_id)


def _scan_interval_entry(mock_config_entry, *, suggestion: int | None) -> MagicMock:
    entry = mock_config_entry
    if suggestion is None:
        entry.runtime_data = SimpleNamespace(coordinator=SimpleNamespace())
    else:
        entry.runtime_data = SimpleNamespace(
            coordinator=SimpleNamespace(suggested_scan_interval_seconds=lambda: suggestion)
        )
    return entry


@pytest.mark.asyncio
async def test_scan_interval_repair_flow_is_dispatched(mock_hass, repair_entry) -> None:
    mock_hass.config_entries.async_entries.return_value = [repair_entry]

    flow = await async_create_fix_flow(
        mock_hass, f"scan_interval_too_low_{repair_entry.entry_id}", {"entry_id": repair_entry.entry_id}
    )

    assert type(flow).__name__ == "IdmScanIntervalRepairFlow"


@pytest.mark.asyncio
async def test_scan_interval_repair_prefills_the_live_suggestion(mock_hass, mock_config_entry) -> None:
    entry = _scan_interval_entry(mock_config_entry, suggestion=35)
    mock_hass.config_entries.async_entries.return_value = [entry]
    flow = await async_create_fix_flow(
        mock_hass, f"scan_interval_too_low_{entry.entry_id}", {"entry_id": entry.entry_id, "suggested_interval": 25}
    )

    result = await flow.async_step_init()

    assert result["type"] == "form"
    assert result["step_id"] == "init"
    assert result["description_placeholders"] == {"current_interval": "10", "suggested_interval": "35"}
    assert flow._suggested_interval(entry) == 35


@pytest.mark.asyncio
async def test_scan_interval_repair_falls_back_to_the_issue_data(mock_hass, mock_config_entry) -> None:
    """Without a live coordinator the frozen suggestion from the issue data serves."""
    entry = _scan_interval_entry(mock_config_entry, suggestion=None)
    mock_hass.config_entries.async_entries.return_value = [entry]
    flow = await async_create_fix_flow(
        mock_hass, f"scan_interval_too_low_{entry.entry_id}", {"entry_id": entry.entry_id, "suggested_interval": 25}
    )

    result = await flow.async_step_init()

    assert result["description_placeholders"] == {"current_interval": "10", "suggested_interval": "25"}


@pytest.mark.asyncio
async def test_scan_interval_repair_falls_back_to_current_plus_step(mock_hass, mock_config_entry) -> None:
    entry = _scan_interval_entry(mock_config_entry, suggestion=None)
    mock_hass.config_entries.async_entries.return_value = [entry]
    flow = await async_create_fix_flow(
        mock_hass, f"scan_interval_too_low_{entry.entry_id}", {"entry_id": entry.entry_id}
    )

    result = await flow.async_step_init()

    assert result["description_placeholders"] == {"current_interval": "10", "suggested_interval": "15"}


@pytest.mark.asyncio
async def test_scan_interval_repair_applies_the_confirmed_interval(mock_hass, mock_config_entry) -> None:
    from custom_components.idm_heatpump.const import CONF_SCAN_INTERVAL

    entry = _scan_interval_entry(mock_config_entry, suggestion=30)
    mock_hass.config_entries.async_entries.return_value = [entry]
    ir.async_delete_issue.reset_mock()
    flow = await async_create_fix_flow(
        mock_hass, f"scan_interval_too_low_{entry.entry_id}", {"entry_id": entry.entry_id, "suggested_interval": 30}
    )

    result = await flow.async_step_init({CONF_SCAN_INTERVAL: 30})

    assert result["type"] == "create_entry"
    _, kwargs = mock_hass.config_entries.async_update_entry.call_args
    assert kwargs["options"][CONF_SCAN_INTERVAL] == 30
    ir.async_delete_issue.assert_called_once_with(mock_hass, "idm_heatpump", f"scan_interval_too_low_{entry.entry_id}")
    mock_hass.config_entries.async_reload.assert_awaited_once_with(entry.entry_id)


@pytest.mark.asyncio
async def test_scan_interval_repair_rejects_out_of_bounds_values(mock_hass, mock_config_entry) -> None:
    from custom_components.idm_heatpump.const import CONF_SCAN_INTERVAL

    entry = _scan_interval_entry(mock_config_entry, suggestion=30)
    mock_hass.config_entries.async_entries.return_value = [entry]
    flow = await async_create_fix_flow(
        mock_hass, f"scan_interval_too_low_{entry.entry_id}", {"entry_id": entry.entry_id}
    )

    result = await flow.async_step_init({CONF_SCAN_INTERVAL: 500})

    assert result["type"] == "form"
    assert result["errors"] == {"base": "invalid_scan_interval"}
    mock_hass.config_entries.async_update_entry.assert_not_called()


@pytest.mark.asyncio
async def test_scan_interval_repair_aborts_without_its_entry(mock_hass) -> None:
    mock_hass.config_entries.async_entries.return_value = []

    flow = await async_create_fix_flow(mock_hass, "scan_interval_too_low", {"entry_id": "missing"})

    result = await flow.async_step_init()

    assert result["type"] == "abort"
    assert result["reason"] == "entry_not_found"


@pytest.mark.asyncio
async def test_release_notice_fix_flow_picks_series_and_model(mock_hass, repair_entry) -> None:
    repair_entry.options = {**repair_entry.options, "plant_model": "TERRA SWM 3-13", "kept": 1}
    mock_hass.config_entries.async_entries.return_value = [repair_entry]
    flow = await async_create_fix_flow(mock_hass, "whats_new_0_30_0", {"entry_id": repair_entry.entry_id})

    result = await flow.async_step_init()
    assert result["type"] == "form" and result["step_id"] == "init"

    result = await flow.async_step_init({"plant_model_family": "AERO ALM"})
    assert result["step_id"] == "plant_model"

    result = await flow.async_step_plant_model({"plant_model": "bad\x00char"})
    assert result["errors"] == {"plant_model": "plant_model_invalid"}

    result = await flow.async_step_plant_model({"plant_model": "aero alm 6-15"})
    assert result["type"] == "create_entry"
    saved = mock_hass.config_entries.async_update_entry.call_args
    assert saved.args[0] is repair_entry
    assert saved.kwargs["options"] == {
        "plant_model": "AERO ALM 6-15",
        "kept": 1,
        **{key: value for key, value in repair_entry.options.items() if key != "plant_model"},
    }
    # Completing the dialog counts as having seen the notice: no later update brings it back.
    assert saved.kwargs["data"]["whats_new_shown"] == "whats_new_0_30_0"
    mock_hass.config_entries.async_update_entry.assert_called_once()
    ir.async_delete_issue.assert_called_with(mock_hass, "idm_heatpump", "whats_new_0_30_0")


@pytest.mark.asyncio
async def test_release_notice_fix_flow_types_or_clears_the_model(mock_hass, repair_entry) -> None:
    repair_entry.options = {**repair_entry.options, "plant_model": "My old IDM"}
    mock_hass.config_entries.async_entries.return_value = [repair_entry]
    flow = await async_create_fix_flow(mock_hass, "whats_new_0_30_0", {})
    assert flow.async_step_init  # the notice alone (no entry id) resolves the single entry

    result = await flow.async_step_init({"plant_model_family": "other"})
    assert result["step_id"] == "plant_model_other"
    await flow.async_step_plant_model_other({"plant_model_other": "bad\x00char"})
    result = await flow.async_step_plant_model_other({"plant_model_other": "  my   idm "})
    assert result["type"] == "create_entry"
    assert mock_hass.config_entries.async_update_entry.call_args.kwargs["options"]["plant_model"] == "my idm"

    mock_hass.config_entries.async_update_entry.reset_mock()
    result = await flow.async_step_init({"plant_model_family": "none"})
    assert result["type"] == "create_entry"
    assert mock_hass.config_entries.async_update_entry.call_args.kwargs["options"]["plant_model"] == ""

    mock_hass.config_entries.async_entries.return_value = []
    result = await flow.async_step_init()
    assert result["type"] == "abort" and result["reason"] == "entry_not_found"


# --- Repair dialogs: every text the frontend looks up exists and formats ------------


def _schema_fields(result: dict) -> list[str]:
    """Names of the fields a form shows, with the real and the stubbed voluptuous."""
    schema = getattr(result.get("data_schema"), "schema", {})
    names = [
        getattr(key, "schema", None) or getattr(key, "key", key) for key in (schema if isinstance(schema, dict) else ())
    ]
    return [name for name in names if isinstance(name, str)]


def _dialog_problems(issue_key: str, issue_placeholders: set[str], result: dict) -> list[str]:
    """Describe every text of a Repairs dialog step that the frontend cannot render.

    The Repairs dialog resolves ``issues.<key>.fix_flow.<step|error|abort>``
    in the loaded translation file and formats it with the step's
    ``description_placeholders`` laid over the issue's own
    ``translation_placeholders`` (frontend ``mergePlaceholders``). A missing
    text is shown as the raw lookup path, or not at all; a placeholder nobody
    supplies is shown as ``format.js Error: MISSING_VALUE`` instead of the
    text, which is what 0.30.0 to 0.30.2 printed under the series field of
    the release notice.

    ``issue_placeholders`` are what the issue's creation passes as
    ``translation_placeholders``; see ``_fixable_issues``.
    """
    problems: list[str] = []
    for path in _DIALOG_FILES:
        name = f"{path.name}: {issue_key}"
        issue = json.loads(path.read_text(encoding="utf-8"))["issues"].get(issue_key, {})
        if "fix_flow" not in issue:
            problems.append(f"{name} has a fix flow but no fix_flow texts for its dialog")
            continue
        flow = issue["fix_flow"]
        # The step's placeholders win over the issue's, as in the frontend.
        supplied = issue_placeholders | set(result.get("description_placeholders") or {})
        texts: dict[str, str] = {}
        if result["type"] == "abort":
            reason = result["reason"]
            if reason in flow.get("abort", {}):
                texts[f"abort.{reason}"] = flow["abort"][reason]
            else:
                problems.append(f"{name} aborts with '{reason}' and has no text for it")
        else:
            step_id = result["step_id"]
            step = flow.get("step", {}).get(step_id)
            if step is None:
                problems.append(f"{name} shows step '{step_id}' and has no text for it")
            else:
                for key in ("title", "description"):
                    if key in step:
                        texts[f"step.{step_id}.{key}"] = step[key]
                for field in _schema_fields(result):
                    if field in step.get("data", {}):
                        texts[f"step.{step_id}.data.{field}"] = step["data"][field]
                    else:
                        problems.append(f"{name} step '{step_id}' has no label for field '{field}'")
                for field, template in step.get("data_description", {}).items():
                    texts[f"step.{step_id}.data_description.{field}"] = template
                for error in (result.get("errors") or {}).values():
                    if error in flow.get("error", {}):
                        texts[f"error.{error}"] = flow["error"][error]
                    else:
                        problems.append(f"{name} raises '{error}' and has no text for it")
        for lookup, template in texts.items():
            missing = sorted(set(_PLACEHOLDER.findall(template)) - supplied)
            if missing:
                problems.append(f"{name}.{lookup} needs {missing}, the flow supplies {sorted(supplied)}")
    return problems


@pytest.mark.asyncio
async def test_every_repair_dialog_renders_its_texts(mock_hass, repair_entry) -> None:
    """Each repair flow is driven through every form and abort it can show.

    The flows are built by their factory, as Home Assistant's repairs manager
    does; every form and abort they return is rendered against the texts of
    ``strings.json`` and of both full translations.
    """
    from custom_components.idm_heatpump.const import CONF_SCAN_INTERVAL

    entry_id = repair_entry.entry_id
    mock_hass.config_entries.async_entries.return_value = [repair_entry]
    mock_hass.config_entries.async_get_entry.return_value = repair_entry
    dialogs: list[tuple[str, dict]] = []

    # Both web-PIN issues share one flow: the menu, the PIN form with its
    # validation error and the confirmation.
    for key in ("web_pin_missing", "web_authentication_failed"):
        flow = await async_create_fix_flow(mock_hass, f"{key}_{entry_id}", {"entry_id": entry_id})
        dialogs += [
            (key, await flow.async_step_init()),
            (key, await flow.async_step_init({"action": "set_pin"})),
            (key, await flow.async_step_set_pin({CONF_WEB_PIN: "  "})),
            (key, await flow.async_step_init({"action": "disable_web"})),
        ]

    solar = await async_create_fix_flow(mock_hass, f"solar_module_unused_{entry_id}", {"entry_id": entry_id})
    dialogs.append(("solar_module_unused", await solar.async_step_init()))

    scan = await async_create_fix_flow(mock_hass, f"scan_interval_too_low_{entry_id}", {"entry_id": entry_id})
    dialogs += [
        ("scan_interval_too_low", await scan.async_step_init()),
        ("scan_interval_too_low", await scan.async_step_init({CONF_SCAN_INTERVAL: 500})),
    ]

    firmware = "NAV10_20.24-1580"
    observed = await async_create_fix_flow(
        mock_hass,
        f"firmware_observed_{entry_id}_{fingerprint(firmware)[:16]}",
        {
            "entry_id": entry_id,
            "firmware": firmware,
            "fingerprint": fingerprint(firmware),
            "installed": "NAV10_20.24-880",
        },
    )
    dialogs.append(("firmware_observed", await observed.async_step_init()))

    notice = await async_create_fix_flow(mock_hass, "whats_new_0_30_0", {"entry_id": entry_id})
    dialogs += [
        ("whats_new_0_30_0", await notice.async_step_init()),
        ("whats_new_0_30_0", await notice.async_step_init({"plant_model_family": "AERO ALM"})),
        ("whats_new_0_30_0", await notice.async_step_plant_model({"plant_model": "bad\x00char"})),
    ]
    typed = await async_create_fix_flow(mock_hass, "whats_new_0_30_0", {})
    dialogs.append(("whats_new_0_30_0", await typed.async_step_init({"plant_model_family": "other"})))

    # A removed config entry aborts each flow; the abort needs its text too.
    firmware_data = {"entry_id": "gone", "firmware": firmware, "fingerprint": fingerprint(firmware)}
    orphans = (
        ("whats_new_0_30_0", "whats_new_0_30_0", "async_step_init", {}),
        ("web_pin_missing_gone", "web_pin_missing", "async_step_init", {}),
        ("web_authentication_failed_gone", "web_authentication_failed", "async_step_init", {}),
        ("solar_module_unused_gone", "solar_module_unused", "async_step_disable", {}),
        ("scan_interval_too_low_gone", "scan_interval_too_low", "async_step_init", {}),
        (f"firmware_observed_gone_{fingerprint(firmware)[:16]}", "firmware_observed", "async_step_init", firmware_data),
    )
    mock_hass.config_entries.async_entries.return_value = []
    mock_hass.config_entries.async_get_entry.return_value = None
    for issue_id, issue_key, step, data in orphans:
        flow = await async_create_fix_flow(mock_hass, issue_id, data)
        dialogs.append((issue_key, await getattr(flow, step)({})))

    assert len(dialogs) == 22
    issues = _fixable_issues()
    problems: list[str] = []
    for issue_key, result in dialogs:
        assert result["type"] in ("form", "abort"), (issue_key, result)
        problems += _dialog_problems(issue_key, issues[issue_key], result)
    assert not problems, "\n".join(problems)


#: hassfest validates these two files and nothing else. The other languages
#: merge over English and may carry any subset of the keys.
_HASSFEST_FILES = (_COMPONENT / "strings.json", _COMPONENT / "translations" / "en.json")


@pytest.mark.parametrize("path", _HASSFEST_FILES, ids=lambda path: path.name)
def test_an_issue_explains_itself_once(path: Path) -> None:
    """An issue carries a description or a fix flow, never both (hassfest).

    Home Assistant's translations validator puts the two in one exclusion
    group: a fixable issue explains itself in the first step of its dialog,
    every other issue on its card. The rejected-PIN notice failed hassfest
    with both once it got its dialog texts; its explanation now opens with
    the dialog and its card shows the title only.
    """
    issues = json.loads(path.read_text(encoding="utf-8"))["issues"]
    twice = sorted(key for key, issue in issues.items() if "description" in issue and "fix_flow" in issue)
    never = sorted(key for key, issue in issues.items() if "description" not in issue and "fix_flow" not in issue)
    assert not twice and not never, f"{path.name}: both in {twice}; neither in {never}"


def _fixable_issues() -> dict[str, set[str]]:
    """Map the translation key of every fixable issue to the placeholders its creation supplies.

    Read from the source rather than a table: an issue created with
    ``is_fixable=True`` gets a *Fix* button, and ``translation_placeholders``
    of that call reach every step of its dialog.
    """
    trees = [ast.parse(path.read_text(encoding="utf-8")) for path in sorted(_COMPONENT.glob("*.py"))]
    # ``translation_key`` is often a module constant; None marks a name that
    # holds different strings in different modules and cannot be resolved.
    constants: dict[str, str | None] = {}
    for tree in trees:
        for node in ast.walk(tree):
            targets = (
                node.targets
                if isinstance(node, ast.Assign)
                else [node.target]
                if isinstance(node, ast.AnnAssign)
                else []
            )
            value = getattr(node, "value", None)
            for target in targets:
                if isinstance(target, ast.Name) and isinstance(value, ast.Constant) and isinstance(value.value, str):
                    constants[target.id] = value.value if constants.get(target.id, value.value) == value.value else None

    def _string(node: ast.expr | None) -> str:
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return node.value
        resolved = constants.get(getattr(node, "id", ""))
        assert isinstance(resolved, str), (
            f"translation_key is not a string constant: {ast.dump(node) if node else None}"
        )
        return resolved

    def _placeholder_names(node: ast.expr | None) -> set[str]:
        assert isinstance(node, (ast.Dict, type(None))), (
            f"translation_placeholders is not a dict literal: {ast.dump(node) if node is not None else None}"
        )
        names = set()
        for key in node.keys if node is not None else ():
            assert isinstance(key, ast.Constant) and isinstance(key.value, str), (
                f"placeholder name is not a string constant: {ast.dump(key) if key is not None else None}"
            )
            names.add(key.value)
        return names

    issues: dict[str, set[str]] = {}
    for tree in trees:
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and getattr(node.func, "attr", None) == "async_create_issue":
                keywords = {keyword.arg: keyword.value for keyword in node.keywords}
                fixable = keywords.get("is_fixable")
                if isinstance(fixable, ast.Constant) and fixable.value is True:
                    issues[_string(keywords["translation_key"])] = _placeholder_names(
                        keywords.get("translation_placeholders")
                    )
    return issues


def test_every_fixable_issue_has_dialog_texts() -> None:
    """An issue created fixable gets a *Fix* button, and its dialog needs texts.

    hassfest cannot see ``is_fixable=True`` in Python, so nothing else notices a
    fixable issue without a ``fix_flow`` block: ``web_authentication_failed``
    had none from its introduction on, and its dialog showed raw lookup paths.
    """
    issues = _fixable_issues()
    assert {"web_pin_missing", "web_authentication_failed", "whats_new_0_30_0"} <= set(issues), sorted(issues)
    for path in _DIALOG_FILES:
        texts = json.loads(path.read_text(encoding="utf-8"))["issues"]
        without = sorted(
            f"{key} ({path.name})" for key in issues if not texts.get(key, {}).get("fix_flow", {}).get("step")
        )
        assert not without, f"fixable issues without fix-flow texts: {without}"


@pytest.mark.asyncio
async def test_release_notice_fix_flow_aborts_when_the_entry_vanishes_mid_dialog(mock_hass, repair_entry) -> None:
    """An entry deleted between two form steps must not be written into."""
    repair_entry.options = {**repair_entry.options, "plant_model": "TERRA SWM 3-13"}
    mock_hass.config_entries.async_entries.return_value = [repair_entry]
    flow = await async_create_fix_flow(mock_hass, "whats_new_0_30_0", {"entry_id": repair_entry.entry_id})

    shown = await flow.async_step_init({"plant_model_family": "AERO ALM"})
    assert shown["step_id"] == "plant_model"

    mock_hass.config_entries.async_entries.return_value = []
    ir.async_delete_issue.reset_mock()
    result = await flow.async_step_plant_model({"plant_model": "aero alm 6-15"})

    assert result == {"type": "abort", "reason": "entry_not_found"}
    mock_hass.config_entries.async_update_entry.assert_not_called()
    ir.async_delete_issue.assert_not_called()


@pytest.mark.asyncio
async def test_scan_interval_repair_resolves_a_single_entry_without_an_id(mock_hass, mock_config_entry) -> None:
    """Without an issue entry id the flow serves the one existing entry."""
    entry = _scan_interval_entry(mock_config_entry, suggestion=30)
    mock_hass.config_entries.async_entries.return_value = [entry]
    flow = await async_create_fix_flow(mock_hass, "scan_interval_too_low", {})

    result = await flow.async_step_init()

    assert result["type"] == "form"
    assert result["step_id"] == "init"
    # The live suggestion proves the single entry was actually resolved.
    assert result["description_placeholders"]["suggested_interval"] == "30"


@pytest.mark.asyncio
async def test_scan_interval_repair_tolerates_a_non_numeric_input(mock_hass, mock_config_entry) -> None:
    from custom_components.idm_heatpump.const import CONF_SCAN_INTERVAL

    entry = _scan_interval_entry(mock_config_entry, suggestion=30)
    mock_hass.config_entries.async_entries.return_value = [entry]
    flow = await async_create_fix_flow(
        mock_hass, f"scan_interval_too_low_{entry.entry_id}", {"entry_id": entry.entry_id}
    )

    result = await flow.async_step_init({CONF_SCAN_INTERVAL: "not-a-number"})

    assert result["type"] == "form"
    assert result["errors"] == {"base": "invalid_scan_interval"}
    mock_hass.config_entries.async_update_entry.assert_not_called()
    mock_hass.config_entries.async_reload.assert_not_awaited()
