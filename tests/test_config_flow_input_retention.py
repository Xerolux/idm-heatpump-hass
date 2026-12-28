"""Input-retention tests for the IDM Heatpump config flow.

An error re-show that rebuilds a form from stored state must not drop what
the user has just typed. The unit suite's flow stubs used to return only
``type``/``step_id``/``errors`` from ``async_show_form`` and to make
``add_suggested_values_to_schema`` a passthrough, so this defect class was
invisible: the schema and the suggested values attached to it were discarded
before any assertion could look at them.

These tests render what a real Home Assistant frontend would show. HA
(2026.11 ``data_entry_flow.py``) applies suggested values by attaching
``{"suggested_value": value}`` to the marker's description; the frontend
shows the suggested value when present and the marker's default otherwise.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import voluptuous as vol

from custom_components.idm_heatpump import config_flow as flow_module
from custom_components.idm_heatpump.ai_advisor import REPORT_TYPES
from custom_components.idm_heatpump.config_flow import (
    _SETUP_WEB_ACCESS,
    IdmHeatpumpConfigFlow,
    IdmHeatpumpOptionsFlow,
    _ModbusConnectionStatus,
    _WebSupplementConnectionFailed,
)
from custom_components.idm_heatpump.const import (
    CONF_HOST,
    CONF_MODBUS_PROXY,
    CONF_NAME,
    CONF_PLANT_MODEL,
    CONF_PORT,
    CONF_SLAVE_ID,
    CONF_TELEMETRY,
    CONF_TELEMETRY_MYIDM,
    CONF_WEB_PIN,
)
from custom_components.idm_heatpump.plant_models import PLANT_MODEL_OTHER
from custom_components.idm_heatpump.web_data import IdmWebAuthenticationFailed


def _make_flow() -> IdmHeatpumpConfigFlow:
    flow = IdmHeatpumpConfigFlow()
    flow.hass = MagicMock()
    flow.hass.config_entries.async_entries = MagicMock(return_value=[])
    flow._test_tcp_endpoint = AsyncMock(return_value=_ModbusConnectionStatus.SUCCESS)
    return flow


def _add_suggested_values_to_schema(schema: vol.Schema, suggested_values: dict[str, Any]) -> vol.Schema:
    """Mirror Home Assistant's add_suggested_values_to_schema.

    Every key present in ``suggested_values`` gets a new marker of the same
    type whose description carries ``{"suggested_value": value}``. (Like HA's
    implementation, this intentionally does not copy an ``advanced`` flag —
    that is core behaviour, not ours.)
    """
    new_schema: dict[Any, Any] = {}
    for key, validator in schema.schema.items():
        if key in suggested_values:
            description = dict(getattr(key, "description", None) or {})
            description["suggested_value"] = suggested_values[key]
            new_key = type(key)(key.schema, description=description)
            new_schema[new_key] = validator
        else:
            new_schema[key] = validator
    return vol.Schema(new_schema)


def _marker_name(key: Any) -> str:
    """Key name of a voluptuous marker under the real library or the stub."""
    name = getattr(key, "schema", None)
    if not isinstance(name, str):
        name = getattr(key, "key", key)
    return str(name)


def rendered_defaults(form_result: dict[str, Any]) -> dict[str, Any]:
    """What the user sees per schema key of a shown form.

    The suggested value when one is attached to the marker, otherwise the
    marker's default — the precedence the Home Assistant frontend uses.
    """
    rendered: dict[str, Any] = {}
    for key in form_result["data_schema"].schema:
        name = _marker_name(key)
        description = getattr(key, "description", None) or {}
        if "suggested_value" in description:
            rendered[name] = description["suggested_value"]
            continue
        default = getattr(key, "default", None)
        if callable(default):
            default = default()
        rendered[name] = default
    return rendered


class TestManualRetryKeepsWebAccessToggle:
    async def test_manual_retry_after_modbus_failure_suggests_web_access_on(self) -> None:
        """The retry re-show keeps the web-access toggle ON.

        The user reached the recovery form with a web PIN typed and web access
        requested. The stored retry data drops the ``setup_web_access`` form
        control (it is transient), so the rebuilt form falls back to the
        marker default ``False`` while the PIN field stays prefilled — the
        resubmission would then create a Modbus-only entry although the user
        asked for web access.
        """
        flow = _make_flow()
        user_input = {
            CONF_NAME: "Heizraum",
            CONF_HOST: "192.168.1.50",
            CONF_PORT: 502,
            CONF_SLAVE_ID: 1,
            _SETUP_WEB_ACCESS: True,
            CONF_WEB_PIN: "1234",
            CONF_MODBUS_PROXY: False,
        }

        with (
            patch.object(flow, "_test_connection", return_value=_ModbusConnectionStatus.FAILED),
            patch.object(flow, "add_suggested_values_to_schema", side_effect=_add_suggested_values_to_schema),
        ):
            failed = await flow.async_step_manual(user_input)
            assert failed["step_id"] == "modbus_failed"

            retry = await flow.async_step_modbus_failed({"action": "retry", CONF_WEB_PIN: "1234"})

        assert retry["step_id"] == "manual"
        defaults = rendered_defaults(retry)
        # The typed PIN survives.
        assert defaults[CONF_WEB_PIN] == "1234"
        # The visible toggle must not silently flip to off.
        assert defaults[_SETUP_WEB_ACCESS] is True

    async def test_manual_retry_with_a_cleared_pin_suggests_web_access_off(self) -> None:
        """A PIN cleared on the recovery form turns the toggle off on retry.

        Web access needs a PIN; leaving the toggle on over an empty PIN
        field would only send the user straight back to ``web_pin_required``.
        """
        flow = _make_flow()
        user_input = {
            CONF_NAME: "Heizraum",
            CONF_HOST: "192.168.1.50",
            CONF_PORT: 502,
            CONF_SLAVE_ID: 1,
            _SETUP_WEB_ACCESS: True,
            CONF_WEB_PIN: "1234",
            CONF_MODBUS_PROXY: False,
        }

        with (
            patch.object(flow, "_test_connection", return_value=_ModbusConnectionStatus.FAILED),
            patch.object(flow, "add_suggested_values_to_schema", side_effect=_add_suggested_values_to_schema),
        ):
            await flow.async_step_manual(user_input)
            retry = await flow.async_step_modbus_failed({"action": "retry", CONF_WEB_PIN: ""})

        defaults = rendered_defaults(retry)
        assert defaults[CONF_WEB_PIN] == ""
        assert defaults[_SETUP_WEB_ACCESS] is False
        # Every other typed value is still restored.
        assert defaults[CONF_HOST] == "192.168.1.50"
        assert defaults[CONF_NAME] == "Heizraum"


class TestModbusFailedKeepsChosenAction:
    async def test_missing_pin_error_keeps_web_only_action(self) -> None:
        """After ``web_pin_required`` the dropdown still reads web-only.

        The re-show rebuilt the form from stored entry data, which never
        carries the chosen action, so the select fell back to its marker
        default "retry" while the user had picked "Continue with web data
        only".
        """
        flow = _make_flow()
        flow._data = {"name": "IDM", "host": "192.168.1.50", CONF_WEB_PIN: ""}

        result = await flow.async_step_modbus_failed({"action": "web_only", CONF_WEB_PIN: ""})

        assert result["step_id"] == "modbus_failed"
        assert result["errors"] == {CONF_WEB_PIN: "web_pin_required"}
        assert rendered_defaults(result)["action"] == "web_only"

    async def test_invalid_pin_error_keeps_web_only_action(self) -> None:
        """After ``invalid_web_pin`` the chosen action stays selected."""
        flow = _make_flow()
        flow._data = {"name": "IDM", "host": "192.168.1.50", CONF_WEB_PIN: "0000"}

        with patch.object(
            flow,
            "_async_detect_web_supplement",
            side_effect=IdmWebAuthenticationFailed("bad pin"),
        ):
            result = await flow.async_step_modbus_failed({"action": "web_only", CONF_WEB_PIN: "0000"})

        assert result["step_id"] == "modbus_failed"
        assert result["errors"] == {CONF_WEB_PIN: "invalid_web_pin"}
        defaults = rendered_defaults(result)
        assert defaults["action"] == "web_only"
        # The rejected PIN stays prefilled so only the wrong digit is fixed.
        assert defaults[CONF_WEB_PIN] == "0000"

    async def test_unreachable_web_error_keeps_web_only_action(self) -> None:
        """After ``web_cannot_connect`` the chosen action stays selected."""
        flow = _make_flow()
        flow._data = {"name": "IDM", "host": "192.168.1.50", CONF_WEB_PIN: "1234"}

        with patch.object(
            flow,
            "_async_detect_web_supplement",
            side_effect=_WebSupplementConnectionFailed,
        ):
            result = await flow.async_step_modbus_failed({"action": "web_only", CONF_WEB_PIN: "1234"})

        assert result["step_id"] == "modbus_failed"
        assert result["errors"] == {"base": "web_cannot_connect"}
        assert rendered_defaults(result)["action"] == "web_only"


class TestScanKeepsTypedSubnet:
    async def test_invalid_subnet_error_keeps_typed_subnet(self, monkeypatch) -> None:
        """After ``invalid_subnet`` the form shows the typed subnet.

        The re-show rebuilt the schema with the auto-detected default subnet
        as the marker default, so a typo in a hand-entered network came back
        looking like the suggestion had been corrected for the user.
        """
        monkeypatch.setattr(flow_module, "async_get_default_subnet", AsyncMock(return_value="10.0.0.0/24"))
        monkeypatch.setattr(
            flow_module,
            "async_scan_modbus_tcp_hosts",
            AsyncMock(side_effect=flow_module.InvalidSubnetError("bad subnet")),
        )
        flow = _make_flow()

        with patch.object(flow, "add_suggested_values_to_schema", side_effect=_add_suggested_values_to_schema):
            result = await flow.async_step_scan({"scan_subnet": "10.0.0.0/28"})

        assert result["step_id"] == "scan"
        assert result["errors"] == {"base": "invalid_subnet"}
        assert rendered_defaults(result)["scan_subnet"] == "10.0.0.0/28"

    async def test_no_candidates_error_keeps_typed_subnet(self, monkeypatch) -> None:
        """After ``no_candidates`` the scanned subnet stays in the field."""
        monkeypatch.setattr(flow_module, "async_get_default_subnet", AsyncMock(return_value="10.0.0.0/24"))
        monkeypatch.setattr(flow_module, "async_scan_modbus_tcp_hosts", AsyncMock(return_value=[]))
        flow = _make_flow()

        with patch.object(flow, "add_suggested_values_to_schema", side_effect=_add_suggested_values_to_schema):
            result = await flow.async_step_scan({"scan_subnet": "192.168.1.0/24"})

        assert result["step_id"] == "scan"
        assert result["errors"] == {"base": "no_candidates"}
        assert rendered_defaults(result)["scan_subnet"] == "192.168.1.0/24"


class TestTelemetryErrorKeepsSubmittedInput:
    async def test_myidm_required_keeps_toggle_and_typed_id(self) -> None:
        """After ``telemetry_myidm_required`` the submitted consent stays.

        The re-show rebuilt its defaults from the stored options only: the
        consent toggle snapped back to off and the typed myIDM ID vanished,
        even though the user had just turned the toggle on and entered one.
        """
        flow = _make_flow()
        entry = MagicMock()
        entry.data = {"host": "192.168.1.100", "port": 502, "slave_id": 1}
        entry.options = {CONF_PLANT_MODEL: "Navigator 2.0"}
        entry.runtime_data = None
        flow._reconfigure_entry = entry

        result = await flow.async_step_telemetry({CONF_TELEMETRY: True, CONF_TELEMETRY_MYIDM: "ab"})

        assert result["step_id"] == "telemetry"
        assert result["errors"] == {CONF_TELEMETRY_MYIDM: "telemetry_myidm_required"}
        defaults = rendered_defaults(result)
        assert defaults[CONF_TELEMETRY] is True
        assert defaults[CONF_TELEMETRY_MYIDM] == "ab"


class TestBridgeControlKeepsClientIp:
    async def test_invalid_client_ip_error_keeps_typed_address(self) -> None:
        """After ``bridge_client_ip`` the rejected address stays in the field.

        ``client_ip`` read its default straight from the stored options while
        its siblings (min_w, tls_port, limit_w) read the merged ``display``
        dict, so a mistyped address disappeared on the error re-show.
        """
        flow = IdmHeatpumpOptionsFlow()
        flow.config_entry = MagicMock()
        flow.config_entry.entry_id = "entry"
        flow.config_entry.options = {"bridge_control_ip": "192.168.1.20"}
        await flow.async_step_init()
        await flow.async_step_bridge_control()

        result = await flow.async_step_bridge_control({"enable": True, "client_ip": "10.0.0.300", "limit_w": 4200})

        assert result["step_id"] == "bridge_control"
        assert result["errors"] == {"client_ip": "bridge_client_ip"}
        defaults = rendered_defaults(result)
        # The rejected input is shown, not the stored address.
        assert defaults["client_ip"] == "10.0.0.300"
        # The sibling fields already retained their submitted values.
        assert defaults["limit_w"] == 4200

    async def test_initial_show_still_prefers_the_stored_address(self) -> None:
        """The first show keeps offering the stored address."""
        flow = IdmHeatpumpOptionsFlow()
        flow.config_entry = MagicMock()
        flow.config_entry.entry_id = "entry"
        flow.config_entry.options = {"bridge_control_ip": "192.168.1.20"}
        await flow.async_step_init()

        result = await flow.async_step_bridge_control()

        assert result["step_id"] == "bridge_control"
        assert rendered_defaults(result)["client_ip"] == "192.168.1.20"


class TestPlantModelOtherKeepsRejectedText:
    async def test_invalid_model_text_error_keeps_typed_text(self) -> None:
        """After ``plant_model_invalid`` the rejected free text stays.

        The re-show rebuilt the field from the stored model, so the text the
        user had just entered (and that was rejected for unreportable
        characters) vanished from the form.
        """
        flow = _make_flow()
        flow._plant_family = PLANT_MODEL_OTHER
        flow._plant_stored = ""

        with patch.object(flow, "add_suggested_values_to_schema", side_effect=_add_suggested_values_to_schema):
            result = await flow.async_step_plant_model_other({"plant_model_other": "Heatpump (9000)!"})

        assert result["step_id"] == "plant_model_other"
        assert result["errors"] == {"plant_model_other": "plant_model_invalid"}
        assert rendered_defaults(result)["plant_model_other"] == "Heatpump (9000)!"


class TestSelectOptionsCarryTranslationKeys:
    @staticmethod
    def _recorded_select_configs() -> list[dict[str, Any]]:
        """Build the full options schema and record every select config."""
        from custom_components.idm_heatpump import config_flow_schemas

        recorded: list[dict[str, Any]] = []
        original = config_flow_schemas.SelectSelectorConfig

        def _recording(**kwargs: Any) -> Any:
            recorded.append(kwargs)
            return original(**kwargs)

        with patch.object(config_flow_schemas, "SelectSelectorConfig", _recording):
            config_flow_schemas._build_options_schema({})
        return recorded

    def test_ai_schedule_report_options_are_translated(self) -> None:
        """The report-type dropdown must not render raw values.

        Without a translation key the dropdown showed ``daily``/``weekly``/
        ``health``/``efficiency`` verbatim instead of the localized labels.
        """
        recorded = self._recorded_select_configs()
        report = next(kwargs for kwargs in recorded if kwargs.get("options") == list(REPORT_TYPES))

        assert report.get("translation_key") == "ai_schedule_report"

    def test_comfort_schedule_circuit_options_are_translated(self) -> None:
        """The comfort circuit dropdown must not render bare letters.

        Mirrors the sibling heating-circuit picker: same values a-g, labeled
        through the shared ``selector.heating_circuit`` options.
        """
        recorded = self._recorded_select_configs()
        circuit = next(kwargs for kwargs in recorded if kwargs.get("options") == list("abcdefg"))

        assert circuit.get("translation_key") == "heating_circuit"

    def test_ai_schedule_report_options_exist_in_all_translations(self) -> None:
        """Every option value has a label in strings.json, en.json and de.json."""
        for path in ("strings.json", "translations/en.json", "translations/de.json"):
            data = json.loads((Path("custom_components/idm_heatpump") / path).read_text(encoding="utf-8"))
            options = data["selector"]["ai_schedule_report"]["options"]
            assert set(options) == set(REPORT_TYPES), path


class TestReconfigureAbortWording:
    def test_abort_text_covers_every_reconfigure_path(self) -> None:
        """The abort text is shared by every reconfigure path.

        Scan interval, plant model, telemetry consent and firmware consent
        changes also abort with ``reconfigure_successful``, so the wording
        must not claim that connection details were updated.
        """
        for path in ("strings.json", "translations/en.json"):
            data = json.loads((Path("custom_components/idm_heatpump") / path).read_text(encoding="utf-8"))
            assert (
                data["config"]["abort"]["reconfigure_successful"] == "Settings updated. The integration will restart."
            )
        data = json.loads((Path("custom_components/idm_heatpump") / "translations/de.json").read_text(encoding="utf-8"))
        assert data["config"]["abort"]["reconfigure_successful"] == (
            "Einstellungen wurden aktualisiert. Die Integration wird neu gestartet."
        )
