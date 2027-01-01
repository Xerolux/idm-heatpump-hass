"""Repair flows for IDM Heatpump."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any, TypeAlias

from homeassistant.components import repairs
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .config_guard import save_setpoint_snapshot
from .const import (
    CONF_DETECTED_NAVIGATOR_VERSION,
    CONF_DETECTED_SOFTWARE_VERSION,
    CONF_DETECTED_WEB_VARIANT,
    CONF_PLANT_MODEL,
    CONF_SCAN_INTERVAL,
    CONF_SOLAR_THERMAL,
    CONF_WEB_ENABLED,
    CONF_WEB_HOST,
    CONF_WEB_PIN,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    ISSUE_CONFIG_DRIFT,
    ISSUE_MAINTENANCE_DUE,
    SCAN_INTERVAL_MAX,
    SCAN_INTERVAL_MIN,
    SCAN_INTERVAL_SUGGESTION_STEP,
)
from .error_messages import scoped_issue_id
from .firmware_notice import ACK_KEY, fingerprint
from .ha_compat import vol
from .maintenance import reset_maintenance
from .web_data import IdmWebAuthenticationFailed, async_read_web_supplement, web_pin_configured
from .whats_new import NOTICE_SHOWN_DATA_KEY, WHATS_NEW_ISSUE_ID

if TYPE_CHECKING:
    # The canonical repairs-step return type; typed as Any by the
    # version-tolerant module so both HA generations accept it.
    from .ha_compat import RepairsFlowResult
else:
    RepairsFlowResult: TypeAlias = dict[str, Any]

_ISSUE_WEB_PIN_MISSING = "web_pin_missing"
_ISSUE_WEB_AUTH_FAILED = "web_authentication_failed"
_ISSUE_SOLAR_MODULE_UNUSED = "solar_module_unused"
_ISSUE_SCAN_INTERVAL_TOO_LOW = "scan_interval_too_low"
_ACTION_SET_PIN = "set_pin"
_ACTION_DISABLE_WEB = "disable_web"
_ACTION_DISABLE_SOLAR = "disable"
_ACTION_KEEP_SOLAR = "keep"
_LOGGER = logging.getLogger(__name__)


async def async_create_fix_flow(
    hass: HomeAssistant,
    issue_id: str,
    data: dict[str, Any] | None,
) -> repairs.RepairsFlow:
    """Create a repair flow for a fixable issue."""
    if issue_id.startswith("firmware_observed_"):
        return IdmFirmwareObservedRepairFlow(hass, issue_id, data or {})
    if issue_id.startswith(_ISSUE_SOLAR_MODULE_UNUSED):
        return IdmSolarUnusedRepairFlow(hass, data or {})
    if issue_id.startswith(ISSUE_MAINTENANCE_DUE):
        return IdmMaintenanceRepairFlow(hass, data or {})
    if issue_id.startswith(ISSUE_CONFIG_DRIFT):
        return IdmConfigDriftRepairFlow(hass, data or {})
    if issue_id.startswith(_ISSUE_SCAN_INTERVAL_TOO_LOW):
        return IdmScanIntervalRepairFlow(hass, data or {})
    if issue_id == WHATS_NEW_ISSUE_ID:
        return IdmPlantModelRepairFlow(hass, data or {})
    return IdmWebPinMissingRepairFlow(hass, data or {})


class IdmPlantModelRepairFlow(repairs.RepairsFlow):
    """Pick the heat-pump model straight from the release notice.

    The notice's *Fix* button leads here, so the model is entered where the
    user reads about it: series, then model, or a typed name. The form logic
    is the config flow's, so both paths validate and store identically.
    """

    def __init__(self, hass: HomeAssistant, data: dict[str, Any]) -> None:
        self.hass = hass
        self._issue_data = data
        self._family = ""

    def _get_entry(self) -> ConfigEntry | None:
        entry_id = self._issue_data.get("entry_id")
        entries = list(self.hass.config_entries.async_entries(DOMAIN))
        if entry_id:
            return next((entry for entry in entries if entry.entry_id == entry_id), None)
        if len(entries) == 1:
            return entries[0]
        return None

    def _stored(self) -> object:
        entry = self._get_entry()
        return entry.options.get(CONF_PLANT_MODEL, "") if entry is not None else ""

    def _save(self, model: str) -> RepairsFlowResult:
        entry = self._get_entry()
        if entry is None:
            return self.async_abort(reason="entry_not_found")
        # One call: the model, and the stamp that keeps the notice away for
        # good — even when the model is cleared again.
        self.hass.config_entries.async_update_entry(
            entry,
            options={**entry.options, CONF_PLANT_MODEL: model},
            data={**entry.data, NOTICE_SHOWN_DATA_KEY: WHATS_NEW_ISSUE_ID},
        )
        ir.async_delete_issue(self.hass, DOMAIN, WHATS_NEW_ISSUE_ID)
        return self.async_create_entry(title="", data={})

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> RepairsFlowResult:
        """Choose the series of the heat pump."""
        # Imported here: the config flow owns the shared form logic.
        from .config_flow import _PLANT_FAMILY, _PLANT_FAMILY_SELECTOR, _plant_family_default
        from .plant_models import PLANT_MODEL_FAMILIES, PLANT_MODEL_OTHER

        if self._get_entry() is None:
            return self.async_abort(reason="entry_not_found")
        if user_input is not None and _PLANT_FAMILY in user_input:
            family = str(user_input[_PLANT_FAMILY])
            if family not in (*PLANT_MODEL_FAMILIES, PLANT_MODEL_OTHER):
                return self._save("")
            self._family = family
            return await self.async_step_plant_model()
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {vol.Required(_PLANT_FAMILY, default=_plant_family_default(self._stored())): _PLANT_FAMILY_SELECTOR}
            ),
        )

    async def async_step_plant_model_other(self, user_input: dict[str, Any] | None = None) -> RepairsFlowResult:
        """Validate free text through the shared model step."""
        return await self.async_step_plant_model(user_input)

    async def async_step_plant_model(self, user_input: dict[str, Any] | None = None) -> RepairsFlowResult:
        """Pick the model inside the series, or type an unlisted one."""
        from .config_flow import (
            _PLANT_FAMILY,
            _PLANT_FAMILY_SELECTOR,
            _PLANT_MODEL_SELECTORS,
            _PLANT_MODEL_TEXT,
            _plant_free_text,
            _plant_model_default,
            _resolve_plant_model,
        )
        from .plant_models import PLANT_MODEL_OTHER

        stored = self._stored()
        errors: dict[str, str] = {}
        if user_input is not None:
            model, usable = _resolve_plant_model({_PLANT_FAMILY: self._family, **user_input}, stored)
            if usable:
                return self._save(model)
            error_field = _PLANT_MODEL_TEXT if self._family == PLANT_MODEL_OTHER else CONF_PLANT_MODEL
            errors[error_field] = "plant_model_invalid"
        if self._family == PLANT_MODEL_OTHER:
            step_id = "plant_model_other"
            schema: vol.Schema = vol.Schema({vol.Required(_PLANT_MODEL_TEXT, default=_plant_free_text(stored)): str})
        else:
            step_id = "plant_model"
            schema = vol.Schema(
                {
                    vol.Required(
                        CONF_PLANT_MODEL, default=_plant_model_default(stored, self._family)
                    ): _PLANT_MODEL_SELECTORS.get(self._family, _PLANT_FAMILY_SELECTOR),
                }
            )
        return self.async_show_form(
            step_id=step_id,
            data_schema=schema,
            description_placeholders={"family": self._family},
            errors=errors,
        )


class IdmFirmwareObservedRepairFlow(repairs.RepairsFlow):
    """Acknowledge seeing a version without installing or contacting a device."""

    def __init__(self, hass: HomeAssistant, issue_id: str, data: dict[str, Any]) -> None:
        self.hass = hass
        self._issue_id = issue_id
        self._issue_data = data

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> RepairsFlowResult:
        return await self.async_step_confirm(user_input)

    async def async_step_confirm(self, user_input: dict[str, Any] | None = None) -> RepairsFlowResult:
        entry = self.hass.config_entries.async_get_entry(self._issue_data.get("entry_id", ""))
        if entry is None:
            return self.async_abort(reason="entry_not_found")
        version = self._issue_data.get("firmware")
        if not isinstance(version, str) or self._issue_data.get("fingerprint") != fingerprint(version):
            return self.async_abort(reason="entry_not_found")
        if self._issue_id != f"firmware_observed_{entry.entry_id}_{fingerprint(version)[:16]}":
            return self.async_abort(reason="entry_not_found")
        if user_input is not None:
            previous = entry.data.get(ACK_KEY, [])
            acknowledged = [value for value in previous if isinstance(value, str)] if isinstance(previous, list) else []
            digest = fingerprint(version)
            if digest not in acknowledged:
                acknowledged.append(digest)
            self.hass.config_entries.async_update_entry(entry, data={**entry.data, ACK_KEY: acknowledged})
            ir.async_delete_issue(self.hass, DOMAIN, self._issue_id)
            return self.async_create_entry(title="", data={})
        return self.async_show_form(
            step_id="confirm",
            data_schema=vol.Schema({}),
            description_placeholders={
                "installed": str(self._issue_data.get("installed") or "unknown"),
                "observed": version,
            },
        )


class IdmScanIntervalRepairFlow(repairs.RepairsFlow):
    """Apply a measured scan interval to an entry that saturates its own polls.

    The coordinator derives the suggestion from the recorded poll durations
    (p95 divided by the slow-poll ratio, rounded up); the flow pre-fills that
    value, the user confirms or adjusts it inside the options-flow bounds, and
    the entry reloads with the new interval. Nothing adapts silently — without
    the confirmation the interval stays as configured.
    """

    def __init__(self, hass: HomeAssistant, data: dict[str, Any]) -> None:
        self.hass = hass
        self._issue_data = data

    def _get_entry(self) -> ConfigEntry | None:
        entry_id = self._issue_data.get("entry_id")
        entries = list(self.hass.config_entries.async_entries(DOMAIN))
        if entry_id:
            return next((entry for entry in entries if entry.entry_id == entry_id), None)
        if len(entries) == 1:
            return entries[0]
        return None

    def _suggested_interval(self, entry: ConfigEntry) -> int:
        """Prefer the coordinator's live measurement; fall back to issue data."""
        coordinator = getattr(getattr(entry, "runtime_data", None), "coordinator", None)
        suggestion = getattr(coordinator, "suggested_scan_interval_seconds", None)
        if callable(suggestion):
            live = suggestion()
            if isinstance(live, int) and SCAN_INTERVAL_MIN <= live <= SCAN_INTERVAL_MAX:
                return live
        fallback = self._issue_data.get("suggested_interval")
        current = int(entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))
        if isinstance(fallback, (int, float)) and SCAN_INTERVAL_MIN <= int(fallback) <= SCAN_INTERVAL_MAX:
            return max(int(fallback), current)
        return min(max(current + SCAN_INTERVAL_SUGGESTION_STEP, SCAN_INTERVAL_MIN), SCAN_INTERVAL_MAX)

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> RepairsFlowResult:
        """Show the measured suggestion and apply the confirmed interval."""
        entry = self._get_entry()
        if entry is None:
            return self.async_abort(reason="entry_not_found")

        if user_input is not None:
            try:
                scan_interval = int(user_input.get(CONF_SCAN_INTERVAL, 0))
            except (TypeError, ValueError):
                scan_interval = 0
            if not SCAN_INTERVAL_MIN <= scan_interval <= SCAN_INTERVAL_MAX:
                return self.async_show_form(
                    step_id="init",
                    data_schema=self._schema(entry),
                    errors={"base": "invalid_scan_interval"},
                    description_placeholders=self._placeholders(entry),
                )
            self.hass.config_entries.async_update_entry(
                entry,
                options={**entry.options, CONF_SCAN_INTERVAL: scan_interval},
            )
            ir.async_delete_issue(
                self.hass,
                DOMAIN,
                scoped_issue_id(entry.entry_id, _ISSUE_SCAN_INTERVAL_TOO_LOW),
            )
            await self.hass.config_entries.async_reload(entry.entry_id)
            return self.async_create_entry(title="", data={})

        return self.async_show_form(
            step_id="init",
            data_schema=self._schema(entry),
            description_placeholders=self._placeholders(entry),
        )

    def _schema(self, entry: ConfigEntry) -> vol.Schema:
        default = self._suggested_interval(entry)
        return vol.Schema(
            {
                vol.Required(CONF_SCAN_INTERVAL, default=default): NumberSelector(
                    NumberSelectorConfig(
                        min=SCAN_INTERVAL_MIN,
                        max=SCAN_INTERVAL_MAX,
                        step=1,
                        mode=NumberSelectorMode.BOX,
                        unit_of_measurement="s",
                    )
                )
            }
        )

    def _placeholders(self, entry: ConfigEntry) -> dict[str, str]:
        current = int(entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))
        return {
            "current_interval": f"{current:g}",
            "suggested_interval": f"{self._suggested_interval(entry):g}",
        }


class IdmWebPinMissingRepairFlow(repairs.RepairsFlow):
    """Resolve a missing local web PIN by setting it or disabling web data."""

    def __init__(self, hass: HomeAssistant, data: dict[str, Any]) -> None:
        self.hass = hass
        self._issue_data = data
        self._entry: ConfigEntry | None = None

    def _get_entry(self) -> ConfigEntry | None:
        if self._entry is not None:
            return self._entry

        entry_id = self._issue_data.get("entry_id")
        entries = list(self.hass.config_entries.async_entries(DOMAIN))
        if entry_id:
            self._entry = next((entry for entry in entries if entry.entry_id == entry_id), None)
        elif len(entries) == 1:
            self._entry = entries[0]
        return self._entry

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> RepairsFlowResult:
        """Choose how to resolve the missing PIN."""
        if self._get_entry() is None:
            return self.async_abort(reason="entry_not_found")

        if user_input is not None:
            action = user_input.get("action")
            if action == _ACTION_SET_PIN:
                return await self.async_step_set_pin()
            if action == _ACTION_DISABLE_WEB:
                return await self.async_step_disable_web()

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required("action"): SelectSelector(
                        SelectSelectorConfig(
                            options=[_ACTION_SET_PIN, _ACTION_DISABLE_WEB],
                            mode=SelectSelectorMode.DROPDOWN,
                            translation_key="web_pin_missing_action",
                        )
                    )
                }
            ),
        )

    async def async_step_set_pin(self, user_input: dict[str, Any] | None = None) -> RepairsFlowResult:
        """Store a valid local Navigator web PIN."""
        entry = self._get_entry()
        if entry is None:
            return self.async_abort(reason="entry_not_found")

        errors: dict[str, str] = {}
        if user_input is not None:
            web_pin = str(user_input.get(CONF_WEB_PIN, "")).strip()
            if not web_pin_configured(web_pin):
                errors[CONF_WEB_PIN] = "web_pin_required"
            else:
                try:
                    web_supplement = await async_read_web_supplement(
                        str(entry.data.get(CONF_WEB_HOST) or entry.data[CONF_HOST]),
                        web_pin,
                        hass=self.hass,
                    )
                except IdmWebAuthenticationFailed:
                    _LOGGER.warning(
                        "IDM Navigator web PIN was rejected while repairing entry %s",
                        entry.entry_id,
                    )
                    errors[CONF_WEB_PIN] = "invalid_web_pin"
                except Exception as err:  # noqa: BLE001
                    _LOGGER.warning(
                        "IDM Navigator web access test failed while repairing entry %s: %s: %s",
                        entry.entry_id,
                        err.__class__.__name__,
                        err,
                    )
                    errors["base"] = "web_cannot_connect"
                else:
                    if web_supplement is None:
                        errors["base"] = "web_cannot_connect"
                        return self.async_show_form(
                            step_id="set_pin",
                            data_schema=vol.Schema(
                                {
                                    vol.Required(CONF_WEB_PIN): TextSelector(
                                        TextSelectorConfig(type=TextSelectorType.PASSWORD)
                                    )
                                }
                            ),
                            errors=errors,
                        )
                    data = dict(entry.data)
                    data[CONF_WEB_PIN] = web_pin
                    if web_supplement is not None:
                        if web_supplement.navigator_version:
                            data[CONF_DETECTED_NAVIGATOR_VERSION] = web_supplement.navigator_version
                        if web_supplement.software_version:
                            data[CONF_DETECTED_SOFTWARE_VERSION] = web_supplement.software_version
                        web_variant = getattr(web_supplement, "web_variant", None)
                        if web_variant:
                            data[CONF_DETECTED_WEB_VARIANT] = web_variant

                    options = {**entry.options, CONF_WEB_ENABLED: True}
                    self.hass.config_entries.async_update_entry(entry, data=data, options=options)
                    ir.async_delete_issue(self.hass, DOMAIN, scoped_issue_id(entry.entry_id, _ISSUE_WEB_PIN_MISSING))
                    ir.async_delete_issue(self.hass, DOMAIN, scoped_issue_id(entry.entry_id, _ISSUE_WEB_AUTH_FAILED))
                    await self.hass.config_entries.async_reload(entry.entry_id)
                    return self.async_create_entry(title="", data={})

        return self.async_show_form(
            step_id="set_pin",
            data_schema=vol.Schema(
                {vol.Required(CONF_WEB_PIN): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))}
            ),
            errors=errors,
        )

    async def async_step_disable_web(self, user_input: dict[str, Any] | None = None) -> RepairsFlowResult:
        """Disable optional web supplement data and clear the repair issue."""
        entry = self._get_entry()
        if entry is None:
            return self.async_abort(reason="entry_not_found")

        if user_input is not None:
            data = {**entry.data, CONF_WEB_PIN: ""}
            options = {**entry.options, CONF_WEB_ENABLED: False}
            self.hass.config_entries.async_update_entry(entry, data=data, options=options)
            ir.async_delete_issue(self.hass, DOMAIN, scoped_issue_id(entry.entry_id, _ISSUE_WEB_PIN_MISSING))
            ir.async_delete_issue(self.hass, DOMAIN, scoped_issue_id(entry.entry_id, _ISSUE_WEB_AUTH_FAILED))
            await self.hass.config_entries.async_reload(entry.entry_id)
            return self.async_create_entry(title="", data={})

        return self.async_show_form(step_id="disable_web", data_schema=vol.Schema({}))


class IdmSolarUnusedRepairFlow(repairs.RepairsFlow):
    """Resolve the unused-solar-module suggestion.

    The issue is a suggestion, not a fault: a plant whose solar registers
    never report anything most likely has no collectors, and the fix either
    switches the module off (removing the empty *Solaranlage* group after a
    reload) or keeps it and dismisses this round of the suggestion.
    """

    def __init__(self, hass: HomeAssistant, data: dict[str, Any]) -> None:
        self.hass = hass
        self._issue_data = data

    def _get_entry(self) -> ConfigEntry | None:
        entry_id = self._issue_data.get("entry_id")
        entries = list(self.hass.config_entries.async_entries(DOMAIN))
        if entry_id:
            return next((entry for entry in entries if entry.entry_id == entry_id), None)
        if len(entries) == 1:
            return entries[0]
        return None

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> RepairsFlowResult:
        """Choose whether to switch the solar module off or keep it."""
        if user_input is not None:
            action = user_input.get("action")
            if action == _ACTION_DISABLE_SOLAR:
                return await self.async_step_disable()
            if action == _ACTION_KEEP_SOLAR:
                return await self.async_step_keep()

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required("action"): SelectSelector(
                        SelectSelectorConfig(
                            options=[_ACTION_DISABLE_SOLAR, _ACTION_KEEP_SOLAR],
                            mode=SelectSelectorMode.DROPDOWN,
                            translation_key="solar_unused_action",
                        )
                    )
                }
            ),
        )

    async def async_step_disable(self, user_input: dict[str, Any] | None = None) -> RepairsFlowResult:
        """Turn the solar thermal module off and reload the entry."""
        entry = self._get_entry()
        if entry is None:
            return self.async_abort(reason="entry_not_found")

        self.hass.config_entries.async_update_entry(
            entry,
            options={**entry.options, CONF_SOLAR_THERMAL: False},
        )
        ir.async_delete_issue(
            self.hass,
            DOMAIN,
            f"{_ISSUE_SOLAR_MODULE_UNUSED}_{entry.entry_id}",
        )
        await self.hass.config_entries.async_reload(entry.entry_id)
        return self.async_create_entry(title="", data={})

    async def async_step_keep(self, user_input: dict[str, Any] | None = None) -> RepairsFlowResult:
        """Keep the module and dismiss this round of the suggestion."""
        entry = self._get_entry()
        if entry is None:
            return self.async_abort(reason="entry_not_found")

        coordinator = getattr(getattr(entry, "runtime_data", None), "coordinator", None)
        dismiss = getattr(coordinator, "dismiss_solar_suggestion", None)
        if callable(dismiss):
            dismiss()
        ir.async_delete_issue(
            self.hass,
            DOMAIN,
            f"{_ISSUE_SOLAR_MODULE_UNUSED}_{entry.entry_id}",
        )
        return self.async_create_entry(title="", data={})


class IdmMaintenanceRepairFlow(repairs.RepairsFlow):
    """Start the service interval again after the maintenance was done.

    The issue appears when the controller's run-hour counter reached the
    configured interval since the last reset. The flow stores the current
    reading as the new baseline in Home Assistant; nothing is written to the
    plant.
    """

    def __init__(self, hass: HomeAssistant, data: dict[str, Any]) -> None:
        self.hass = hass
        self._issue_data = data

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> RepairsFlowResult:
        """Confirm that the interval starts again from the current counter reading."""
        if user_input is None:
            return self.async_show_form(step_id="init", data_schema=vol.Schema({}))
        entry_id = self._issue_data.get("entry_id")
        entry = self.hass.config_entries.async_get_entry(entry_id) if entry_id else None
        coordinator = getattr(getattr(entry, "runtime_data", None), "coordinator", None)
        if coordinator is None:
            return self.async_abort(reason="entry_not_found")
        try:
            await reset_maintenance(coordinator)
        except ServiceValidationError:
            return self.async_show_form(
                step_id="init", data_schema=vol.Schema({}), errors={"base": "maintenance_reading_unavailable"}
            )
        return self.async_create_entry(title="", data={})


class IdmConfigDriftRepairFlow(repairs.RepairsFlow):
    """Accept the plant's current setpoints as the new reference.

    The issue follows the ``config_drift`` sensor: a saved setpoint snapshot
    no longer matches the plant. The one action stores the current values as
    the new reference; nothing is written to the plant.
    """

    def __init__(self, hass: HomeAssistant, data: dict[str, Any]) -> None:
        self.hass = hass
        self._issue_data = data

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> RepairsFlowResult:
        """Confirm that the current values become the reference."""
        entry_id = self._issue_data.get("entry_id")
        entry = self.hass.config_entries.async_get_entry(entry_id) if entry_id else None
        coordinator = getattr(getattr(entry, "runtime_data", None), "coordinator", None)
        guard = getattr(coordinator, "config_guard", None)
        if user_input is None:
            return self.async_show_form(step_id="init", data_schema=vol.Schema({}))
        if guard is None:
            return self.async_abort(reason="entry_not_found")
        try:
            # The save clears the issue only after a confirmed matching comparison.
            await save_setpoint_snapshot(coordinator)
        except ServiceValidationError:
            return self.async_show_form(
                step_id="init", data_schema=vol.Schema({}), errors={"base": "setpoint_snapshot_incomplete"}
            )
        return self.async_create_entry(title="", data={})
