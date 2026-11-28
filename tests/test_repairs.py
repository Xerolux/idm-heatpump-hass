"""Tests for Home Assistant repair flows."""

from __future__ import annotations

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
from custom_components.idm_heatpump.repairs import async_create_fix_flow
from custom_components.idm_heatpump.web_data import IdmWebAuthenticationFailed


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


@pytest.mark.asyncio
async def test_release_notice_fix_flow_types_or_clears_the_model(mock_hass, repair_entry) -> None:
    repair_entry.options = {**repair_entry.options, "plant_model": "My old IDM"}
    mock_hass.config_entries.async_entries.return_value = [repair_entry]
    flow = await async_create_fix_flow(mock_hass, "whats_new_0_30_0", {})
    assert flow.async_step_init  # the notice alone (no entry id) resolves the single entry

    result = await flow.async_step_init({"plant_model_family": "other"})
    assert result["step_id"] == "plant_model_other"
    await flow.async_step_plant_model({"plant_model_other": "bad\x00char"})
    result = await flow.async_step_plant_model({"plant_model_other": "  my   idm "})
    assert result["type"] == "create_entry"
    assert mock_hass.config_entries.async_update_entry.call_args.kwargs["options"]["plant_model"] == "my idm"

    mock_hass.config_entries.async_update_entry.reset_mock()
    result = await flow.async_step_init({"plant_model_family": "none"})
    assert result["type"] == "create_entry"
    assert mock_hass.config_entries.async_update_entry.call_args.kwargs["options"]["plant_model"] == ""

    mock_hass.config_entries.async_entries.return_value = []
    result = await flow.async_step_init()
    assert result["type"] == "abort" and result["reason"] == "entry_not_found"
