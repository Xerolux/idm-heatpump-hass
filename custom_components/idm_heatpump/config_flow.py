"""Config flow for IDM Heatpump integration."""

from __future__ import annotations

# IDM Heatpump for Home Assistant
# © 2026 Xerolux — unofficial community integration for IDM Navigator 2.0 / 10 heat pumps
# Created by Xerolux | https://github.com/Xerolux/idm-heatpump-hass
# SPDX-License-Identifier: MIT
import logging
from collections.abc import Mapping
from time import monotonic
from typing import Any

from homeassistant import config_entries
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_PORT
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    BooleanSelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .config_flow_options import (
    _EXTERNAL_POWER_KEYS as _EXTERNAL_POWER_KEYS,  # noqa: PLC0414
)
from .config_flow_options import (
    _GUIDED_FEATURES as _GUIDED_FEATURES,  # noqa: PLC0414
)
from .config_flow_options import (
    _GUIDED_LEVELS as _GUIDED_LEVELS,  # noqa: PLC0414
)
from .config_flow_options import (
    _LEGACY_OPTION_KEYS as _LEGACY_OPTION_KEYS,  # noqa: PLC0414
)
from .config_flow_options import (
    IdmHeatpumpOptionsFlow as IdmHeatpumpOptionsFlow,  # noqa: PLC0414
)
from .config_flow_options import (
    _build_advisor_room_sources_schema as _build_advisor_room_sources_schema,  # noqa: PLC0414
)
from .config_flow_options import (
    _build_external_power_forwarding_schema as _build_external_power_forwarding_schema,  # noqa: PLC0414
)
from .config_flow_options import (
    _build_guided_field_schema as _build_guided_field_schema,  # noqa: PLC0414
)
from .config_flow_options import (
    _build_humidity_forwarding_schema as _build_humidity_forwarding_schema,  # noqa: PLC0414
)
from .config_flow_options import (
    _build_knx_bridge_schema as _build_knx_bridge_schema,  # noqa: PLC0414
)
from .config_flow_options import (
    _build_room_temp_forwarding_schema as _build_room_temp_forwarding_schema,  # noqa: PLC0414
)
from .config_flow_options import (
    _build_storage_temp_forwarding_schema as _build_storage_temp_forwarding_schema,  # noqa: PLC0414
)
from .config_flow_options import (
    _build_zones_schema as _build_zones_schema,  # noqa: PLC0414
)
from .config_flow_options import (
    _default_options as _default_options,  # noqa: PLC0414
)
from .config_flow_options import (
    _drop_legacy_options as _drop_legacy_options,  # noqa: PLC0414
)
from .config_flow_options import (
    _flatten_options_input as _flatten_options_input,  # noqa: PLC0414
)
from .config_flow_options import (
    _guided_detail_keys as _guided_detail_keys,  # noqa: PLC0414
)
from .config_flow_options import (
    _IdmOptionsStepsMixin as _IdmOptionsStepsMixin,  # noqa: PLC0414
)
from .config_flow_options import (
    _normalize_room_forwarding_options as _normalize_room_forwarding_options,  # noqa: PLC0414
)
from .config_flow_options import (
    _parse_knx_overrides as _parse_knx_overrides,  # noqa: PLC0414
)
from .config_flow_options import (
    _room_temp_forwarding_enabled as _room_temp_forwarding_enabled,  # noqa: PLC0414
)
from .config_flow_options import (
    _storage_temp_forwarding_enabled as _storage_temp_forwarding_enabled,  # noqa: PLC0414
)
from .config_flow_options import (
    _store_advisor_room_temp_entities as _store_advisor_room_temp_entities,  # noqa: PLC0414
)
from .config_flow_options import (
    _store_external_power_forwarding_entities as _store_external_power_forwarding_entities,  # noqa: PLC0414
)
from .config_flow_probe import (
    _SETUP_WEB_ACCESS,
    ConnectionProbe,
    _clean_pin,
    _connection_errors,
    _ModbusConnectionStatus,
    _normalize_model_override,
    _reconfigure_model_override,
    _stored_web_host,
    _uses_modbus_proxy,
    _web_access_requested,
    _web_host_for_input,
    _WebSupplementConnectionFailed,
    _without_setup_fields,
)
from .config_flow_probe import (
    _has_duplicate_endpoint as _has_duplicate_endpoint,  # noqa: PLC0414 - compatibility export
)
from .config_flow_schemas import (
    _OPTIONS_SECTION_KEYS as _OPTIONS_SECTION_KEYS,  # noqa: PLC0414
)
from .config_flow_schemas import (
    _build_options_schema as _build_options_schema,  # noqa: PLC0414
)
from .config_flow_schemas import (
    _offset_field_default as _offset_field_default,  # noqa: PLC0414 - compatibility export
)
from .config_flow_schemas import (
    _season_field_default as _season_field_default,  # noqa: PLC0414 - compatibility export
)
from .const import (
    CONF_CONNECTION_MODE,
    CONF_DETECTED_NAVIGATOR_VERSION,
    CONF_DETECTED_SOFTWARE_VERSION,
    CONF_ENABLE_CASCADE,
    CONF_FEATURE_PROFILE,
    CONF_HEATING_CIRCUITS,
    CONF_MODBUS_PROXY,
    CONF_MODEL_OVERRIDE,
    CONF_PLANT_MODEL,
    CONF_SLAVE_ID,
    CONF_WEB_ENABLED,
    CONF_WEB_HOST,
    CONF_WEB_ONLY,
    CONF_WEB_PIN,
    CONF_WEB_SCAN_INTERVAL,
    CONF_WRITE_PROTECTION,
    CONF_ZONE_COUNT,
    CONNECTION_MODE_AUTO,
    CONNECTION_MODE_MODBUS_ONLY,
    CONNECTION_MODE_MODBUS_WEB,
    DEFAULT_CONNECTION_MODE,
    DEFAULT_MODEL_OVERRIDE,
    DEFAULT_PORT,
    DEFAULT_SLAVE_ID,
    DEFAULT_WEB_SCAN_INTERVAL,
    DOMAIN,
    FEATURE_PROFILE_SMART,
    FEATURE_PROFILE_VANILLA,
    MODEL_OVERRIDE_OPTIONS,
)
from .ha_compat import vol
from .network_scan import (
    InvalidSubnetError,
    ModbusTcpHost,
    async_get_default_subnet,
    async_scan_modbus_tcp_hosts,
)
from .plant_models import (
    PLANT_MODEL_FAMILIES,
    PLANT_MODEL_OTHER,
    PLANT_MODEL_UNSPECIFIED,
    canonical_plant_model,
    plant_model_family,
    plant_model_select_default,
)
from .telemetry import plant_model_text
from .web_data import IdmWebAuthenticationFailed, web_pin_configured

_LOGGER = logging.getLogger(__name__)


_MODBUS_SETUP_URL = (
    "https://xerolux.github.io/idm-heatpump-hass/docs/installation-and-setup/#enable-modbus-tcp-on-the-idm-heat-pump"
)


def _connection_error_key(result: _ModbusConnectionStatus | bool) -> str | None:
    """Translate a connection result to a config-flow error key."""
    if result is True or result is _ModbusConnectionStatus.SUCCESS:
        return None
    if isinstance(result, _ModbusConnectionStatus):
        return result.value
    return _ModbusConnectionStatus.FAILED.value


# Optional manual Navigator model override. Initial setup asks for it only after
# automatic detection so users can make an informed choice. Reconfigure keeps it
# available as an advanced field for repairing an existing entry.
_MODEL_OVERRIDE_SELECTOR: SelectSelector = SelectSelector(
    SelectSelectorConfig(
        options=list(MODEL_OVERRIDE_OPTIONS),
        mode=SelectSelectorMode.DROPDOWN,
        translation_key="model_override",
    )
)


# Network scan step: the subnet field the scan form asks for, and the
# fallback suggestion when Home Assistant's adapter list yields nothing.
_SCAN_SUBNET = "scan_subnet"
_DEFAULT_SCAN_SUBNET = "192.168.1.0/24"


# Navigator web access is optional and requires a verified PIN.
STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_NAME): TextSelector(TextSelectorConfig(type=TextSelectorType.TEXT)),
        vol.Required(CONF_HOST): TextSelector(TextSelectorConfig(type=TextSelectorType.TEXT)),
        vol.Required(CONF_PORT, default=DEFAULT_PORT): NumberSelector(
            NumberSelectorConfig(min=1, max=65535, mode=NumberSelectorMode.BOX)
        ),
        vol.Optional(
            CONF_SLAVE_ID,
            default=DEFAULT_SLAVE_ID,
            description={"advanced": True},
        ): NumberSelector(NumberSelectorConfig(min=1, max=247, mode=NumberSelectorMode.BOX)),
        vol.Required(_SETUP_WEB_ACCESS, default=False): BooleanSelector(BooleanSelectorConfig()),
        vol.Optional(CONF_WEB_PIN): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
        vol.Optional(CONF_MODBUS_PROXY, default=False): BooleanSelector(BooleanSelectorConfig()),
        vol.Optional(CONF_WEB_HOST): TextSelector(TextSelectorConfig(type=TextSelectorType.TEXT)),
    }
)

# Schema for reconfigure – values are injected via add_suggested_values_to_schema
_PLANT_FAMILY = "plant_model_family"
_PLANT_MODEL_TEXT = "plant_model_other"
_PLANT_FAMILY_SELECTOR: SelectSelector = SelectSelector(
    SelectSelectorConfig(
        options=[PLANT_MODEL_UNSPECIFIED, *PLANT_MODEL_FAMILIES, PLANT_MODEL_OTHER],
        mode=SelectSelectorMode.DROPDOWN,
        translation_key="plant_model_family",
    )
)
_PLANT_MODEL_SELECTORS: dict[str, SelectSelector] = {
    family: SelectSelector(
        SelectSelectorConfig(options=list(models), mode=SelectSelectorMode.DROPDOWN, translation_key="plant_model")
    )
    for family, models in PLANT_MODEL_FAMILIES.items()
}


def _plant_free_text(stored: object) -> str:
    """Free text a form offers again for a stored unlisted model."""
    if stored is None or plant_model_select_default(stored) != PLANT_MODEL_OTHER:
        return ""
    return str(stored)


def _plant_family_default(stored: object) -> str:
    """Family select value for a stored model: its family, other, or none."""
    family = plant_model_family(stored)
    return family if family is not None else plant_model_select_default(stored)


def _plant_model_default(stored: object, family: str) -> str:
    """Model a family form preselects: the stored one when it belongs to the family."""
    known = canonical_plant_model(stored)
    if known is not None and plant_model_family(known) == family:
        return known
    return PLANT_MODEL_FAMILIES.get(family, ("",))[0]


def _resolve_plant_model(user_input: Mapping[str, Any], stored: object) -> tuple[str, bool]:
    """Resolve the family and model fields of one form.

    Returns the model to store and whether it is usable. The model is ``""``
    for none; the form is unusable only when a text was entered that the
    report schema cannot carry.
    """
    family = user_input.get(_PLANT_FAMILY)
    if family == PLANT_MODEL_OTHER:
        text = user_input.get(_PLANT_MODEL_TEXT, _plant_free_text(stored))
        model = plant_model_text(text) or ""
        return model, bool(model) or not str(text or "").strip()
    choice = user_input.get(CONF_PLANT_MODEL)
    model = canonical_plant_model(choice) or plant_model_text(choice) or ""
    return model, bool(model)


STEP_RECONFIGURE_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): TextSelector(TextSelectorConfig(type=TextSelectorType.TEXT)),
        vol.Required(CONF_PORT, default=DEFAULT_PORT): NumberSelector(
            NumberSelectorConfig(min=1, max=65535, mode=NumberSelectorMode.BOX)
        ),
        vol.Optional(
            CONF_SLAVE_ID,
            default=DEFAULT_SLAVE_ID,
            description={"advanced": True},
        ): NumberSelector(NumberSelectorConfig(min=1, max=247, mode=NumberSelectorMode.BOX)),
        vol.Required(_SETUP_WEB_ACCESS, default=True): BooleanSelector(BooleanSelectorConfig()),
        vol.Optional(CONF_WEB_PIN): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
        vol.Optional(CONF_MODBUS_PROXY, default=False): BooleanSelector(BooleanSelectorConfig()),
        vol.Optional(CONF_WEB_HOST): TextSelector(TextSelectorConfig(type=TextSelectorType.TEXT)),
        vol.Optional(
            CONF_MODEL_OVERRIDE,
            default=DEFAULT_MODEL_OVERRIDE,
            description={"advanced": True},
        ): _MODEL_OVERRIDE_SELECTOR,
    }
)


def _build_modbus_failed_schema(data: dict[str, Any], action: str = "retry") -> vol.Schema:
    """Build the recovery form shown after a failed Modbus check.

    ``action`` preselects what the user just chose so an error re-show does
    not silently reset the dropdown to the default.
    """
    schema: dict[Any, Any] = {
        vol.Required("action", default=action): SelectSelector(
            SelectSelectorConfig(
                options=["retry", "web_only"],
                mode=SelectSelectorMode.DROPDOWN,
                translation_key="modbus_failed_action",
            )
        ),
        vol.Required(CONF_WEB_PIN, default=_clean_pin(data.get(CONF_WEB_PIN))): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        ),
    }
    if _uses_modbus_proxy(data):
        schema[vol.Required(CONF_WEB_HOST, default=str(data.get(CONF_WEB_HOST, "")))] = TextSelector(
            TextSelectorConfig(type=TextSelectorType.TEXT)
        )
    return vol.Schema(schema)


def _apply_detected_plant(options: dict[str, Any], detected: dict[str, Any] | None) -> dict[str, Any]:
    """Seed the plant topology a live detection read into fresh options.

    Heating circuits, zone count and cascade come from the controller itself,
    so the following steps open with the real plant instead of the safe
    defaults. ``None`` (no or unusable detection) keeps the defaults: a flaky
    probe must never block onboarding.
    """
    if not detected:
        return options
    seeded = dict(options)
    seeded[CONF_HEATING_CIRCUITS] = list(dict.fromkeys(["a", *detected["circuits"]]))
    seeded[CONF_ZONE_COUNT] = int(detected["zone_count"])
    seeded[CONF_ENABLE_CASCADE] = bool(detected["cascade"])
    return seeded


def _detected_plant_summary(detected: dict[str, Any] | None, *, german: bool = False) -> str:
    """Render the detected topology in the language of the review form."""
    if not detected:
        return "nicht erkannt" if german else "not detected"
    circuits = ", ".join(circuit.upper() for circuit in detected["circuits"])
    zones = int(detected["zone_count"])
    parts = [f"{detected['model']}", f"Heizkreise {circuits}" if german else f"heating circuits {circuits}"]
    if zones:
        parts.append(f"Zonenmodule {zones}" if german else f"{zones} zone module{'s' if zones != 1 else ''}")
    if detected["cascade"]:
        parts.append("Kaskade" if german else "cascade present")
    return ", ".join(parts)


def _build_setup_review_schema(data: dict[str, Any], stored_model: object = "") -> vol.Schema:
    """Build the post-detection review: heat pump family, Navigator check and write protection."""
    return vol.Schema(
        {
            vol.Required(CONF_FEATURE_PROFILE, default=FEATURE_PROFILE_VANILLA): SelectSelector(
                SelectSelectorConfig(
                    options=[FEATURE_PROFILE_VANILLA, FEATURE_PROFILE_SMART],
                    mode=SelectSelectorMode.LIST,
                    translation_key="feature_profile",
                )
            ),
            vol.Required(_PLANT_FAMILY, default=_plant_family_default(stored_model)): _PLANT_FAMILY_SELECTOR,
            vol.Required(
                CONF_MODEL_OVERRIDE,
                default=data.get(CONF_MODEL_OVERRIDE, DEFAULT_MODEL_OVERRIDE),
            ): _MODEL_OVERRIDE_SELECTOR,
            vol.Required(CONF_WRITE_PROTECTION, default=False): BooleanSelector(BooleanSelectorConfig()),
        }
    )


class IdmHeatpumpConfigFlow(ConnectionProbe, _IdmOptionsStepsMixin, config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1
    MINOR_VERSION = 3

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self._options: dict[str, Any] = {}
        self._previous_options: dict[str, Any] = {}
        self._feature_notice_confirmed = False
        self._guided_selected: list[str] = []
        self._guided_index = 0
        self._guided_level = "standard"
        self._guided_active = False
        self._modbus_error = _ModbusConnectionStatus.FAILED.value
        self._reconfigure_entry: config_entries.ConfigEntry | None = None
        self._detected_plant: dict[str, Any] | None = None
        # Network scan state: cached results plus the host picked from them,
        # which pre-fills the manual step after selection.
        self._scan_results: list[ModbusTcpHost] = []
        self._discovered_host: str | None = None
        self._discovered_hostname: str | None = None
        self._web_heatpump_model: str | None = None
        # Heat-pump model selection: the family being completed, the model
        # stored so far, and what the setup review waits for.
        self._plant_family = ""
        self._plant_stored: object = ""
        self._plant_model_reconfigure = False
        self._plant_review_input: dict[str, Any] = {}

    async def async_step_dhcp(self, discovery_info: Any) -> ConfigFlowResult:
        """Handle automatic DHCP discovery of an IDM Navigator on the local network."""
        host = str(getattr(discovery_info, "ip", "") or "").strip()
        hostname = str(getattr(discovery_info, "hostname", "") or "").strip()
        if not host:
            return self.async_abort(reason="cannot_connect")
        # Discoverable flows must set a unique ID (hassfest): the DHCP MAC is
        # the stable device identity; the endpoint is the fallback when a
        # discovery payload arrives without one. Legacy entries created before
        # discovery existed carry no unique ID, so the endpoint check below
        # still guards them.
        mac = str(getattr(discovery_info, "macaddress", "") or "").replace(":", "").strip().lower()
        await self.async_set_unique_id(mac or f"{host}:{DEFAULT_PORT}:{DEFAULT_SLAVE_ID}")
        self._abort_if_unique_id_configured()
        if _has_duplicate_endpoint(self.hass, host, DEFAULT_PORT, DEFAULT_SLAVE_ID):
            return self.async_abort(reason="already_configured")
        self._discovered_host = host
        self._discovered_hostname = hostname or host
        self.context["title_placeholders"] = {"name": self._discovered_hostname, "host": host}
        return await self.async_step_manual()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Let the user choose between manual entry and a network scan.

        The first setup step deliberately offers both paths: typing the
        Modbus address by hand stays the direct route, while the scan helps
        when the heat pump's IP address is unknown.
        """
        return self.async_show_menu(step_id="user", menu_options=["manual", "scan"])

    async def async_step_manual(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            # A host picked in the scan-results step pre-fills the form; treat
            # it as the answer when the submission comes back without one.
            if not str(user_input.get(CONF_HOST, "")).strip() and self._discovered_host:
                user_input = {**user_input, CONF_HOST: self._discovered_host}

            name = user_input.get(CONF_NAME, "").strip()
            host = user_input.get(CONF_HOST, "").strip()

            if not name:
                errors[CONF_NAME] = "name_required"
            else:
                errors = _connection_errors(self.hass, user_input, host)
            if not errors:
                connection_error = _connection_error_key(await self._test_connection(user_input))
                if connection_error is not None:
                    self._modbus_error = connection_error
                    web_pin = _clean_pin(user_input.get(CONF_WEB_PIN)) if _web_access_requested(user_input) else ""
                    if web_pin_configured(web_pin):
                        _LOGGER.info(
                            "IDM Modbus connection to %s failed, but web PIN is configured; offering web-only fallback",
                            host,
                        )
                        # A proxy setup without a web host was already rejected
                        # by the validation above, so the host is usable here.
                        web_host = _web_host_for_input(user_input, host)
                        self._data = {
                            **_without_setup_fields(user_input),
                            CONF_HOST: host,
                            CONF_NAME: name,
                            CONF_WEB_PIN: web_pin,
                            CONF_MODBUS_PROXY: _uses_modbus_proxy(user_input),
                            CONF_WEB_HOST: _stored_web_host(web_host, host),
                            # The setup review that stores the override comes
                            # only after a working Modbus connection: keep the
                            # typed value for the retry and for web-only setup.
                            CONF_MODEL_OVERRIDE: _normalize_model_override(user_input),
                        }
                        return await self.async_step_modbus_failed()
                    _LOGGER.warning(
                        "IDM Modbus connection to %s failed and no web PIN configured; cannot set up integration",
                        host,
                    )
                    errors["base"] = connection_error
                else:
                    web_requested = _web_access_requested(user_input)
                    web_pin = _clean_pin(user_input.get(CONF_WEB_PIN)) if web_requested else ""
                    web_host = _web_host_for_input(user_input, host) if web_requested else host
                    try:
                        detected = await self._async_detect_web_supplement(
                            web_host,
                            web_pin,
                            model_hint=(getattr(self, "_detected_plant", None) or {}).get("model")
                            or self._data.get(CONF_DETECTED_NAVIGATOR_VERSION),
                            required=web_requested,
                        )
                    except IdmWebAuthenticationFailed:
                        _LOGGER.warning("IDM Navigator web PIN was rejected during setup for host %s", web_host)
                        errors[CONF_WEB_PIN] = "invalid_web_pin"
                    except _WebSupplementConnectionFailed:
                        _LOGGER.warning(
                            "IDM Navigator web interface at %s could not be read during setup; "
                            "check the web host or clear the PIN for Modbus-only operation",
                            web_host,
                        )
                        errors["base"] = "web_cannot_connect"
                    else:
                        self._data = {
                            **_without_setup_fields(user_input),
                            CONF_HOST: host,
                            CONF_NAME: name,
                            CONF_WEB_PIN: web_pin,
                            CONF_MODBUS_PROXY: _uses_modbus_proxy(user_input) if web_requested else False,
                            CONF_WEB_HOST: _stored_web_host(web_host, host),
                            **detected,
                        }
                        return await self.async_step_setup_review()

        suggested: dict[str, Any] = dict(user_input or {})
        if CONF_HOST not in suggested and self._discovered_host:
            suggested[CONF_HOST] = self._discovered_host
        if CONF_NAME not in suggested and self._discovered_hostname:
            suggested[CONF_NAME] = self._discovered_hostname
        return self.async_show_form(
            step_id="manual",
            data_schema=self.add_suggested_values_to_schema(STEP_USER_DATA_SCHEMA, suggested),
            description_placeholders={"wiki_url": _MODBUS_SETUP_URL},
            errors=errors,
        )

    async def async_step_scan(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the subnet to scan, then probe it for Modbus TCP hosts.

        The subnet field is pre-filled with the default-routed LAN network
        from Home Assistant's adapter list so the typical home user only has
        to click submit. The scan itself sends no Modbus bytes (see
        :mod:`.network_scan`) and only runs on this explicit request.
        """
        errors: dict[str, str] = {}
        if user_input is not None:
            subnet = str(user_input.get(_SCAN_SUBNET, "")).strip()
            try:
                self._scan_results = await async_scan_modbus_tcp_hosts(subnet)
            except InvalidSubnetError:
                _LOGGER.warning("Network scan rejected subnet %s", subnet)
                errors["base"] = "invalid_subnet"
            else:
                if not self._scan_results:
                    _LOGGER.info("Network scan of %s found no Modbus TCP hosts", subnet)
                    errors["base"] = "no_candidates"
                else:
                    return await self.async_step_scan_results()

        default_subnet = await async_get_default_subnet(self.hass) or _DEFAULT_SCAN_SUBNET
        scan_schema = vol.Schema(
            {
                vol.Required(_SCAN_SUBNET, default=default_subnet): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.TEXT)
                ),
            }
        )
        if user_input is not None:
            # An error re-show suggests the subnet the user typed instead of
            # silently falling back to the auto-detected default.
            scan_schema = self.add_suggested_values_to_schema(scan_schema, {_SCAN_SUBNET: subnet})
        return self.async_show_form(
            step_id="scan",
            data_schema=scan_schema,
            errors=errors,
        )

    async def async_step_scan_results(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Pick the heat pump from the cached scan result list.

        Every host that answered on the Modbus port is offered — the scan
        cannot tell an IDM controller from another Modbus device without
        talking to it, so the list may contain unrelated devices. Selecting
        one continues in the manual step with the address pre-filled, where
        the connection test and the remaining settings (web access, proxy)
        are completed as usual.
        """
        if user_input is not None:
            selected = str(user_input.get(CONF_HOST, "")).strip()
            candidate = next((host for host in self._scan_results if host.ip == selected), None)
            self._discovered_host = selected
            self._discovered_hostname = candidate.hostname if candidate else None
            return await self.async_step_manual()

        options = [SelectOptionDict(value=host.ip, label=host.label) for host in self._scan_results]
        return self.async_show_form(
            step_id="scan_results",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_HOST): SelectSelector(
                        SelectSelectorConfig(options=options, mode=SelectSelectorMode.DROPDOWN)
                    ),
                }
            ),
        )

    async def async_step_setup_review(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show detected endpoints and offer write protection."""
        if user_input is not None:
            self._plant_review_input = user_input
            self._data[CONF_MODEL_OVERRIDE] = _normalize_model_override(user_input)
            known = canonical_plant_model(self._web_heatpump_model) or canonical_plant_model(
                self._options.get(CONF_PLANT_MODEL, "")
            )
            family = str(user_input.get(_PLANT_FAMILY, _plant_family_default(known)))
            if family not in (*PLANT_MODEL_FAMILIES, PLANT_MODEL_OTHER):
                family = PLANT_MODEL_UNSPECIFIED
            # A family other than the one already known asks for the exact model.
            if family != PLANT_MODEL_UNSPECIFIED and plant_model_family(known) != family:
                self._plant_stored = known or ""
                self._plant_model_reconfigure = False
                self._plant_family = family
                return await self.async_step_plant_model()
            return await self._finish_setup_review((known or "") if family != PLANT_MODEL_UNSPECIFIED else "")

        return self._show_setup_review({})

    async def _finish_setup_review(self, model: str) -> ConfigFlowResult:
        """Create the entry with detected topology and no optional write features."""
        self._options = _apply_detected_plant(_default_options(), self._detected_plant)
        self._options[CONF_PLANT_MODEL] = model
        self._options[CONF_WRITE_PROTECTION] = bool(self._plant_review_input.get(CONF_WRITE_PROTECTION))
        self._options[CONF_WEB_ENABLED] = _web_access_requested(self._data)
        # Default only new installations to core controls. Preserve the legacy fallback on reload.
        self._options[CONF_FEATURE_PROFILE] = self._plant_review_input.get(
            CONF_FEATURE_PROFILE, FEATURE_PROFILE_VANILLA
        )
        return await self._async_finish_options()

    def _show_setup_review(self, errors: dict[str, str]) -> ConfigFlowResult:
        """Show the detected endpoints and offer the plant model and write protection."""
        german = getattr(getattr(getattr(self, "hass", None), "config", None), "language", None) == "de"
        unknown = "nicht erkannt" if german else "not detected"
        web_enabled = web_pin_configured(_clean_pin(self._data.get(CONF_WEB_PIN)))
        return self.async_show_form(
            step_id="setup_review",
            data_schema=_build_setup_review_schema(self._data, self._web_heatpump_model),
            description_placeholders={
                "host": str(self._data.get(CONF_HOST, "")),
                "port": str(self._data.get(CONF_PORT, DEFAULT_PORT)),
                "slave_id": str(self._data.get(CONF_SLAVE_ID, DEFAULT_SLAVE_ID)),
                "navigator": str(self._data.get(CONF_DETECTED_NAVIGATOR_VERSION, unknown)),
                "software": str(self._data.get(CONF_DETECTED_SOFTWARE_VERSION, unknown)),
                "web": ("verbunden" if german else "connected")
                if web_enabled
                else ("nicht eingerichtet" if german else "not configured"),
                "plant": _detected_plant_summary(self._detected_plant, german=german),
            },
            errors=errors,
        )

    async def async_step_plant_model_other(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Validate free text through the shared model step."""
        return await self.async_step_plant_model(user_input)

    async def async_step_plant_model(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Pick the heat-pump model inside the chosen family, or type an unlisted one."""
        family = self._plant_family
        errors: dict[str, str] = {}
        if user_input is not None:
            model, usable = _resolve_plant_model({_PLANT_FAMILY: family, **user_input}, self._plant_stored)
            if not usable:
                error_field = _PLANT_MODEL_TEXT if family == PLANT_MODEL_OTHER else CONF_PLANT_MODEL
                errors[error_field] = "plant_model_invalid"
            elif self._plant_model_reconfigure:
                entry = self._get_reconfigure_entry()
                return self.async_update_and_abort(entry, options={**entry.options, CONF_PLANT_MODEL: model})
            else:
                return await self._finish_setup_review(model)
        if family == PLANT_MODEL_OTHER:
            schema: vol.Schema = vol.Schema(
                {vol.Required(_PLANT_MODEL_TEXT, default=_plant_free_text(self._plant_stored)): str}
            )
            if errors and user_input:
                # An error re-show suggests the text the user just typed
                # instead of silently falling back to the stored model.
                schema = self.add_suggested_values_to_schema(
                    schema, {_PLANT_MODEL_TEXT: str(user_input.get(_PLANT_MODEL_TEXT, ""))}
                )
        else:
            schema = vol.Schema(
                {
                    vol.Required(CONF_PLANT_MODEL, default=_plant_model_default(self._plant_stored, family)): (
                        _PLANT_MODEL_SELECTORS.get(family, _PLANT_FAMILY_SELECTOR)
                    )
                }
            )
        return self.async_show_form(
            step_id="plant_model_other" if family == PLANT_MODEL_OTHER else "plant_model",
            data_schema=schema,
            description_placeholders={"family": family},
            errors=errors,
        )

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show connection editing and non-destructive diagnostics choices."""
        if user_input is not None:
            next_step = user_input.get("next_step_id")
            if next_step == "plant_model_family":
                return await self.async_step_plant_model_family(user_input)
            if next_step == "features":
                return await self.async_step_features()
            if next_step == "diagnostics":
                return await self.async_step_diagnostics()
            if next_step == "telemetry":
                return await self.async_step_telemetry()
            if next_step == "firmware":
                return await self.async_step_firmware()
            return await self.async_step_connection(user_input)
        return self.async_show_menu(
            step_id="reconfigure",
            menu_options=["connection", "features", "plant_model_family", "diagnostics", "telemetry", "firmware"],
        )

    async def async_step_plant_model_family(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Choose the family of the heat pump for an existing config entry."""
        entry = self._get_reconfigure_entry()
        stored = entry.options.get(CONF_PLANT_MODEL, "")
        if user_input is not None and _PLANT_FAMILY in user_input:
            family = str(user_input.get(_PLANT_FAMILY))
            if family not in (*PLANT_MODEL_FAMILIES, PLANT_MODEL_OTHER, PLANT_MODEL_UNSPECIFIED):
                family = PLANT_MODEL_UNSPECIFIED
            if family == PLANT_MODEL_UNSPECIFIED:
                return self.async_update_and_abort(entry, options={**entry.options, CONF_PLANT_MODEL: ""})
            self._plant_family = family
            self._plant_stored = stored
            self._plant_model_reconfigure = True
            return await self.async_step_plant_model()
        return self.async_show_form(
            step_id="plant_model_family",
            data_schema=vol.Schema(
                {vol.Required(_PLANT_FAMILY, default=_plant_family_default(stored)): _PLANT_FAMILY_SELECTOR}
            ),
        )

    async def async_step_telemetry(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Save one explicit consent for identifiable telemetry with its myIDM ID."""
        from datetime import UTC, datetime

        from . import fleet
        from .const import (
            CONF_TELEMETRY,
            CONF_TELEMETRY_CONSENT_AT,
            CONF_TELEMETRY_MYIDM,
            CONF_TELEMETRY_POLICY,
        )
        from .telemetry import TELEMETRY_POLICY, TELEMETRY_PRIVACY_URL, valid_myidm

        entry = self._get_reconfigure_entry()
        coordinator = getattr(getattr(entry, "runtime_data", None), "coordinator", None)
        detected = getattr(coordinator, "myidm_id", None)
        known_myidm = detected if valid_myidm(detected) else entry.options.get(CONF_TELEMETRY_MYIDM, "")
        errors: dict[str, str] = {}
        if user_input is not None:
            enabled = user_input.get(CONF_TELEMETRY) is True
            myidm = user_input.get(CONF_TELEMETRY_MYIDM, known_myidm)
            if enabled and not valid_myidm(myidm):
                errors[CONF_TELEMETRY_MYIDM] = "telemetry_myidm_required"
            else:
                # Resubmitting the same switch under the same notice is not a new
                # consent: the collected window and the next slot stay as they are.
                unchanged_consent = (
                    enabled
                    and entry.options.get(CONF_TELEMETRY) is True
                    and entry.options.get(CONF_TELEMETRY_POLICY) == TELEMETRY_POLICY
                    and bool(entry.options.get(CONF_TELEMETRY_CONSENT_AT))
                )
                options = dict(entry.options)
                options[CONF_TELEMETRY] = enabled
                options[CONF_TELEMETRY_MYIDM] = myidm if enabled else ""
                options[CONF_TELEMETRY_CONSENT_AT] = (
                    entry.options[CONF_TELEMETRY_CONSENT_AT]
                    if unchanged_consent
                    else (datetime.now(UTC).isoformat() if enabled else "")
                )
                options[CONF_TELEMETRY_POLICY] = TELEMETRY_POLICY if enabled else ""
                if enabled and user_input.get(fleet.TOGGLE) is True:
                    prior = (
                        fleet.consent(options)
                        if unchanged_consent and myidm == entry.options.get(CONF_TELEMETRY_MYIDM)
                        else ""
                    )
                    options.update(
                        {
                            fleet.TOGGLE: True,
                            fleet.NOTICE: fleet.POLICY,
                            fleet.STAMP: prior or datetime.now(UTC).isoformat(),
                        }
                    )
                else:
                    for key in (fleet.TOGGLE, fleet.NOTICE, fleet.STAMP):
                        options.pop(key, None)
                return self.async_update_and_abort(entry, options=options)
        stored_toggle = (
            entry.options.get(CONF_TELEMETRY) is True and entry.options.get(CONF_TELEMETRY_POLICY) == TELEMETRY_POLICY
        )
        if user_input is not None:
            # An error re-show keeps the consent state the user just submitted
            # visible instead of falling back to the stored options.
            shown_toggle = enabled
            shown_myidm = myidm
        else:
            shown_toggle = stored_toggle
            shown_myidm = known_myidm
        return self.async_show_form(
            step_id="telemetry",
            description_placeholders={
                "privacy_url": TELEMETRY_PRIVACY_URL,
                "plant_model": str(entry.options.get(CONF_PLANT_MODEL) or "—"),
            },
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_TELEMETRY, default=shown_toggle): BooleanSelector(BooleanSelectorConfig()),
                    vol.Optional(CONF_TELEMETRY_MYIDM, default=shown_myidm): str,
                    vol.Optional(
                        fleet.TOGGLE,
                        default=bool(
                            stored_toggle
                            and fleet.consent(entry.options)
                            and known_myidm == entry.options.get(CONF_TELEMETRY_MYIDM)
                        )
                        if user_input is None
                        else user_input.get(fleet.TOGGLE) is True,
                    ): BooleanSelector(BooleanSelectorConfig()),
                }
            ),
            errors=errors,
        )

    async def async_step_firmware(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Save independent consent for a minimal firmware metadata query."""
        from datetime import UTC, datetime

        from .const import CONF_FIRMWARE_CHECK, CONF_FIRMWARE_CONSENT_AT, CONF_FIRMWARE_POLICY
        from .firmware_observations import FIRMWARE_POLICY
        from .telemetry import TELEMETRY_PRIVACY_URL

        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            enabled = user_input.get(CONF_FIRMWARE_CHECK) is True
            unchanged_consent = (
                enabled
                and entry.options.get(CONF_FIRMWARE_CHECK) is True
                and entry.options.get(CONF_FIRMWARE_POLICY) == FIRMWARE_POLICY
                and bool(entry.options.get(CONF_FIRMWARE_CONSENT_AT))
            )
            options = dict(entry.options)
            options[CONF_FIRMWARE_CHECK] = enabled
            options[CONF_FIRMWARE_CONSENT_AT] = (
                entry.options[CONF_FIRMWARE_CONSENT_AT]
                if unchanged_consent
                else (datetime.now(UTC).isoformat() if enabled else "")
            )
            options[CONF_FIRMWARE_POLICY] = FIRMWARE_POLICY if enabled else ""
            return self.async_update_and_abort(entry, options=options)
        return self.async_show_form(
            step_id="firmware",
            description_placeholders={
                "privacy_url": TELEMETRY_PRIVACY_URL + "#firmware",
                "plant_model": str(entry.options.get(CONF_PLANT_MODEL) or "—"),
            },
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_FIRMWARE_CHECK,
                        default=entry.options.get(CONF_FIRMWARE_CHECK) is True
                        and entry.options.get(CONF_FIRMWARE_POLICY) == FIRMWARE_POLICY,
                    ): BooleanSelector(BooleanSelectorConfig()),
                }
            ),
            errors=errors,
        )

    async def async_step_features(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Edit feature options from the reconfigure menu."""
        entry = self._get_reconfigure_entry()
        self._reconfigure_entry = entry
        self._data = dict(entry.data)
        self._previous_options = dict(entry.options)
        self._options = dict(entry.options)
        return self._show_hub("features")

    async def async_step_connection(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Validate and update connection settings."""
        errors: dict[str, str] = {}
        entry = self._get_reconfigure_entry()
        self._reconfigure_entry = entry

        if user_input is not None:
            host = user_input.get(CONF_HOST, "").strip()
            errors = _connection_errors(self.hass, user_input, host, entry.entry_id)
            if not errors:
                connection_error = _connection_error_key(await self._test_connection(user_input))
                if connection_error is not None:
                    self._modbus_error = connection_error
                    web_pin = _clean_pin(user_input.get(CONF_WEB_PIN)) if _web_access_requested(user_input) else ""
                    if web_pin_configured(web_pin):
                        _LOGGER.info(
                            "IDM Modbus connection to %s failed during reconfigure, but web PIN is configured; offering web-only fallback",
                            host,
                        )
                        # A proxy setup without a web host was already rejected
                        # by the validation above, so the host is usable here.
                        web_host = _web_host_for_input(user_input, host)
                        self._data = {
                            **_without_setup_fields(user_input),
                            CONF_HOST: host,
                            CONF_NAME: entry.title,
                            CONF_WEB_PIN: web_pin,
                            CONF_MODBUS_PROXY: _uses_modbus_proxy(user_input),
                            CONF_WEB_HOST: _stored_web_host(web_host, host),
                            # This path never returns to the connection form's
                            # own save below: carry the override for the retry
                            # that re-shows it and for the web-only entry.
                            CONF_MODEL_OVERRIDE: _reconfigure_model_override(user_input, entry.data),
                        }
                        return await self.async_step_modbus_failed()
                    else:
                        errors["base"] = connection_error
                else:
                    web_requested = _web_access_requested(user_input)
                    web_pin = _clean_pin(user_input.get(CONF_WEB_PIN)) if web_requested else ""
                    web_host = _web_host_for_input(user_input, host) if web_requested else host
                    try:
                        detected = await self._async_detect_web_supplement(
                            web_host,
                            web_pin,
                            model_hint=(getattr(self, "_detected_plant", None) or {}).get("model")
                            or entry.data.get(CONF_DETECTED_NAVIGATOR_VERSION),
                            required=web_requested,
                        )
                    except IdmWebAuthenticationFailed:
                        _LOGGER.warning(
                            "IDM Navigator web PIN was rejected during reconfiguration for host %s", web_host
                        )
                        errors[CONF_WEB_PIN] = "invalid_web_pin"
                    except _WebSupplementConnectionFailed:
                        _LOGGER.warning(
                            "IDM Navigator web interface at %s could not be read during reconfiguration; "
                            "check the web host or clear the PIN for Modbus-only operation",
                            web_host,
                        )
                        errors["base"] = "web_cannot_connect"
                    else:
                        _LOGGER.info(
                            "IDM reconfiguration validated for host=%s port=%d slave_id=%d; "
                            "web supplement=%s; web-only mode will be disabled",
                            host,
                            int(user_input.get(CONF_PORT, DEFAULT_PORT)),
                            int(user_input.get(CONF_SLAVE_ID, DEFAULT_SLAVE_ID)),
                            "enabled" if web_pin else "disabled",
                        )
                        # Keep a deliberately paused supplement on ordinary network edits.
                        changes: dict[str, Any] = {}
                        if web_requested != _web_access_requested(entry.data):
                            changes["options"] = {**entry.options, CONF_WEB_ENABLED: web_requested}
                        return self.async_update_and_abort(
                            entry,
                            **changes,
                            data_updates={
                                CONF_HOST: host,
                                CONF_PORT: int(user_input.get(CONF_PORT, DEFAULT_PORT)),
                                CONF_SLAVE_ID: int(user_input.get(CONF_SLAVE_ID, DEFAULT_SLAVE_ID)),
                                CONF_WEB_PIN: web_pin,
                                CONF_MODBUS_PROXY: _uses_modbus_proxy(user_input) if web_requested else False,
                                CONF_WEB_HOST: _stored_web_host(web_host, host),
                                CONF_MODEL_OVERRIDE: _reconfigure_model_override(user_input, entry.data),
                                CONF_WEB_ONLY: False,
                                **detected,
                            },
                        )

        # Re-show the user's just-typed values on a validation/detection
        # failure, not the stale stored entry data — self._data is only
        # populated on success paths above, so falling back to it here would
        # silently discard whatever the user just corrected and re-submitted.
        current_data = user_input or self._data or entry.data
        suggested = {
            CONF_HOST: current_data.get(CONF_HOST, entry.data.get(CONF_HOST, "")),
            CONF_PORT: current_data.get(CONF_PORT, DEFAULT_PORT),
            CONF_SLAVE_ID: current_data.get(CONF_SLAVE_ID, DEFAULT_SLAVE_ID),
            _SETUP_WEB_ACCESS: _web_access_requested(current_data),
            CONF_WEB_PIN: current_data.get(CONF_WEB_PIN, ""),
            CONF_MODBUS_PROXY: bool(current_data.get(CONF_MODBUS_PROXY) or current_data.get(CONF_WEB_HOST)),
            CONF_WEB_HOST: current_data.get(CONF_WEB_HOST, ""),
            CONF_MODEL_OVERRIDE: current_data.get(CONF_MODEL_OVERRIDE, DEFAULT_MODEL_OVERRIDE),
        }

        return self.async_show_form(
            step_id="connection",
            data_schema=self.add_suggested_values_to_schema(STEP_RECONFIGURE_SCHEMA, suggested),
            description_placeholders={
                "name": entry.title,
                "host": entry.data[CONF_HOST],
                "wiki_url": _MODBUS_SETUP_URL,
            },
            errors=errors,
        )

    async def async_step_diagnostics(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Test configured endpoints without changing the config entry."""
        started = monotonic()
        entry = self._get_reconfigure_entry()
        self._reconfigure_entry = entry
        connection_data = dict(entry.data)
        self._data = connection_data
        host = str(connection_data.get(CONF_HOST, "")).strip()
        port = int(connection_data.get(CONF_PORT, DEFAULT_PORT))
        slave_id = int(connection_data.get(CONF_SLAVE_ID, DEFAULT_SLAVE_ID))

        connection_error = _connection_error_key(await self._test_connection(connection_data))
        if connection_error is not None:
            _LOGGER.warning(
                "IDM diagnostics test failed for host=%s port=%d slave_id=%d: %s",
                host,
                port,
                slave_id,
                connection_error,
            )
            return self._show_diagnostics_result(
                "diagnostics_failed",
                host,
                port,
                slave_id,
                errors={"base": connection_error},
                duration=monotonic() - started,
                modbus_status="failed",
                web_status="not tested",
            )

        web_pin = _clean_pin(connection_data.get(CONF_WEB_PIN))
        if not web_pin_configured(web_pin):
            _LOGGER.info(
                "IDM diagnostics test succeeded for host=%s port=%d slave_id=%d; web test skipped (no PIN)",
                host,
                port,
                slave_id,
            )
            return self._show_diagnostics_result(
                "diagnostics_modbus_success",
                host,
                port,
                slave_id,
                duration=monotonic() - started,
                modbus_status="connected",
                web_status="not configured",
            )

        web_host = str(connection_data.get(CONF_WEB_HOST) or host).strip()
        try:
            await self._async_detect_web_supplement(
                web_host,
                web_pin,
                model_hint=connection_data.get(CONF_DETECTED_NAVIGATOR_VERSION),
                required=True,
            )
        except IdmWebAuthenticationFailed:
            _LOGGER.warning("IDM diagnostics test: Navigator web PIN rejected by %s", web_host)
            return self._show_diagnostics_result(
                "diagnostics_failed",
                host,
                port,
                slave_id,
                errors={"base": "invalid_web_pin"},
                duration=monotonic() - started,
                modbus_status="connected",
                web_status="authentication failed",
            )
        except _WebSupplementConnectionFailed:
            _LOGGER.warning("IDM diagnostics test: Navigator web interface %s is unavailable", web_host)
            return self._show_diagnostics_result(
                "diagnostics_failed",
                host,
                port,
                slave_id,
                errors={"base": "web_cannot_connect"},
                duration=monotonic() - started,
                modbus_status="connected",
                web_status="unreachable",
            )

        _LOGGER.info(
            "IDM diagnostics test succeeded for Modbus %s:%d (slave %d) and web host %s",
            host,
            port,
            slave_id,
            web_host,
        )
        return self._show_diagnostics_result(
            "diagnostics_success",
            host,
            port,
            slave_id,
            duration=monotonic() - started,
            modbus_status="connected",
            web_status="connected",
        )

    def _show_diagnostics_result(
        self,
        step_id: str,
        host: str,
        port: int,
        slave_id: int,
        *,
        errors: dict[str, str] | None = None,
        duration: float = 0.0,
        modbus_status: str = "unknown",
        web_status: str = "unknown",
    ) -> ConfigFlowResult:
        """Render a translated, repeatable diagnostics result."""
        return self.async_show_form(
            step_id=step_id,
            data_schema=vol.Schema({}),
            description_placeholders={
                "host": host,
                "port": str(port),
                "slave_id": str(slave_id),
                "duration": f"{duration:.2f}",
                "modbus_status": modbus_status,
                "web_status": web_status,
                "navigator": str(self._data.get(CONF_DETECTED_NAVIGATOR_VERSION, "not detected")),
                "software": str(self._data.get(CONF_DETECTED_SOFTWARE_VERSION, "not detected")),
            },
            errors=errors or {},
        )

    async def async_step_diagnostics_success(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Repeat a successful full diagnostics test."""
        return await self.async_step_diagnostics()

    async def async_step_diagnostics_modbus_success(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Repeat a successful Modbus-only diagnostics test."""
        return await self.async_step_diagnostics()

    async def async_step_diagnostics_failed(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Repeat a failed diagnostics test."""
        return await self.async_step_diagnostics()

    def _flow_name_placeholder(self) -> str:
        return str(self._data.get(CONF_NAME, ""))

    def _create_flow_entry(self) -> ConfigFlowResult:
        self._prepare_options_for_save()
        if self._reconfigure_entry is not None:
            _LOGGER.info(
                "Updating existing IDM entry %s while preserving its connection settings",
                self._reconfigure_entry.entry_id,
            )
            return self.async_update_and_abort(
                self._reconfigure_entry,
                data_updates=self._data,
                options=self._options,
            )
        return self.async_create_entry(
            title=self._data[CONF_NAME],
            data=self._data,
            options=self._options,
        )

    async def async_step_modbus_failed(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {"base": self._modbus_error}
        host = str(self._data.get(CONF_HOST, ""))

        if user_input is not None:
            web_pin = _clean_pin(user_input.get(CONF_WEB_PIN, self._data.get(CONF_WEB_PIN)))
            self._data[CONF_WEB_PIN] = web_pin
            if _uses_modbus_proxy(self._data):
                self._data[CONF_WEB_HOST] = str(
                    user_input.get(CONF_WEB_HOST, self._data.get(CONF_WEB_HOST, ""))
                ).strip()

            action = user_input.get("action")
            if action == "retry":
                if self._reconfigure_entry is not None:
                    return await self.async_step_connection()
                # The stored retry data has no setup_web_access form control,
                # so suggesting it keeps the toggle the user turned on visible
                # while every typed value is restored unchanged. The PIN may
                # have been cleared on this recovery form, and the toggle
                # follows it: web access needs a PIN.
                return self.async_show_form(
                    step_id="manual",
                    data_schema=self.add_suggested_values_to_schema(
                        STEP_USER_DATA_SCHEMA, {**self._data, _SETUP_WEB_ACCESS: web_pin_configured(web_pin)}
                    ),
                    description_placeholders={"wiki_url": _MODBUS_SETUP_URL},
                )
            if action == "web_only":
                if not web_pin_configured(web_pin):
                    errors = {CONF_WEB_PIN: "web_pin_required"}
                    return self.async_show_form(
                        step_id="modbus_failed",
                        data_schema=_build_modbus_failed_schema(self._data, action="web_only"),
                        description_placeholders={"host": host},
                        errors=errors,
                    )
                web_host = str(self._data.get(CONF_WEB_HOST) or host).strip()
                _LOGGER.info(
                    "Attempting IDM web-only setup for %s via %s; auto-detecting Navigator web variant",
                    host,
                    web_host,
                )
                try:
                    detected = await self._async_detect_web_supplement(
                        web_host,
                        web_pin,
                        model_hint=self._data.get(CONF_DETECTED_NAVIGATOR_VERSION),
                        required=True,
                    )
                except IdmWebAuthenticationFailed:
                    _LOGGER.warning(
                        "IDM Navigator web interface at %s rejected the PIN during web-only setup",
                        web_host,
                    )
                    errors = {CONF_WEB_PIN: "invalid_web_pin"}
                    return self.async_show_form(
                        step_id="modbus_failed",
                        data_schema=_build_modbus_failed_schema(self._data, action="web_only"),
                        description_placeholders={"host": host},
                        errors=errors,
                    )
                except _WebSupplementConnectionFailed:
                    _LOGGER.warning(
                        "IDM Navigator web interface at %s is unavailable during web-only setup",
                        web_host,
                    )
                    errors = {"base": "web_cannot_connect"}
                    return self.async_show_form(
                        step_id="modbus_failed",
                        data_schema=_build_modbus_failed_schema(self._data, action="web_only"),
                        description_placeholders={"host": host},
                        errors=errors,
                    )
                _LOGGER.info(
                    "IDM web-only setup for %s succeeded; detected=%s",
                    host,
                    sorted(detected.keys()) if detected else "none",
                )
                self._data[CONF_WEB_ONLY] = True
                if detected:
                    self._data.update(detected)
                return await self.async_step_web_only_options()

        return self.async_show_form(
            step_id="modbus_failed",
            data_schema=_build_modbus_failed_schema(self._data),
            description_placeholders={"host": host},
            errors=errors,
        )

    async def async_step_web_only_options(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            if self._reconfigure_entry is not None:
                # Keep the user's Modbus feature choices while web-only mode is
                # active so they are restored when Modbus is enabled later. That
                # includes the sources of currently paused forwardings.
                self._options = dict(self._reconfigure_entry.options)
                self._keep_inactive_sources = True
                if self._options.get(CONF_CONNECTION_MODE, DEFAULT_CONNECTION_MODE) in (
                    CONNECTION_MODE_MODBUS_WEB,
                    CONNECTION_MODE_MODBUS_ONLY,
                ):
                    # An explicit Modbus mode ignores the web-only flag this
                    # fallback writes. The user has just chosen web-only
                    # operation, so follow the flag again; it clears itself the
                    # next time Modbus answers and the connection is saved.
                    self._options[CONF_CONNECTION_MODE] = CONNECTION_MODE_AUTO
            else:
                self._options = _default_options()
                self._options[CONF_FEATURE_PROFILE] = FEATURE_PROFILE_VANILLA
            self._options.update(
                {
                    CONF_WEB_ENABLED: True,
                    CONF_WRITE_PROTECTION: user_input.get(
                        CONF_WRITE_PROTECTION, self._options.get(CONF_WRITE_PROTECTION, False)
                    ),
                    CONF_WEB_SCAN_INTERVAL: int(user_input.get(CONF_WEB_SCAN_INTERVAL, DEFAULT_WEB_SCAN_INTERVAL)),
                }
            )
            return self._create_flow_entry()

        default_interval = DEFAULT_WEB_SCAN_INTERVAL
        if self._reconfigure_entry is not None:
            default_interval = int(
                self._reconfigure_entry.options.get(CONF_WEB_SCAN_INTERVAL, DEFAULT_WEB_SCAN_INTERVAL)
            )
        return self.async_show_form(
            step_id="web_only_options",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_WRITE_PROTECTION,
                        default=bool(
                            self._reconfigure_entry and self._reconfigure_entry.options.get(CONF_WRITE_PROTECTION)
                        ),
                    ): BooleanSelector(BooleanSelectorConfig()),
                    vol.Required(
                        CONF_WEB_SCAN_INTERVAL,
                        default=default_interval,
                    ): NumberSelector(
                        NumberSelectorConfig(
                            min=10,
                            max=1800,
                            step=10,
                            mode=NumberSelectorMode.SLIDER,
                            unit_of_measurement="s",
                        )
                    ),
                }
            ),
            description_placeholders={"name": self._data.get(CONF_NAME, "")},
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        return IdmHeatpumpOptionsFlow()
