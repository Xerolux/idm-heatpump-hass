"""Device triggers for the plant events.

Every trigger is the ``idm_heatpump_event`` bus event filtered to the entry's
main device and one event type, so an automation starts with the event's
values under ``trigger.event.data`` (``type``, ``device_id``, and the payload
of the event type).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.components.device_automation import DEVICE_TRIGGER_BASE_SCHEMA
from homeassistant.components.homeassistant.triggers import event as event_trigger
from homeassistant.const import CONF_DEVICE_ID, CONF_DOMAIN, CONF_PLATFORM, CONF_TYPE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

from .const import DOMAIN
from .ha_compat import vol
from .plant_events import EVENT_IDM_HEATPUMP_EVENT, PLANT_EVENT_TYPES

if TYPE_CHECKING:
    from collections.abc import Mapping

    from homeassistant.core import CALLBACK_TYPE
    from homeassistant.helpers.trigger import TriggerActionType, TriggerInfo

TRIGGER_SCHEMA = DEVICE_TRIGGER_BASE_SCHEMA.extend({vol.Required(CONF_TYPE): vol.In(PLANT_EVENT_TYPES)})


def _is_main_device(hass: HomeAssistant, device_id: str) -> bool:
    """Return whether the device is an entry's main device.

    Optional sub-devices share the config entry, so Home Assistant asks for
    their triggers too, but the events only ever carry the main device's id.
    """
    device = dr.async_get(hass).async_get(device_id)
    if device is None:
        return False
    for identifier in device.identifiers:
        if identifier[0] != DOMAIN:
            continue
        entry = hass.config_entries.async_get_entry(identifier[1])
        if entry is not None and entry.domain == DOMAIN:
            return True
    return False


async def async_get_triggers(hass: HomeAssistant, device_id: str) -> list[dict[str, Any]]:
    """List the plant event triggers of an entry's main device."""
    if not _is_main_device(hass, device_id):
        return []
    return [
        {
            CONF_PLATFORM: "device",
            CONF_DOMAIN: DOMAIN,
            CONF_DEVICE_ID: device_id,
            CONF_TYPE: event_type,
        }
        for event_type in PLANT_EVENT_TYPES
    ]


async def async_attach_trigger(
    hass: HomeAssistant,
    config: Mapping[str, Any],
    action: TriggerActionType,
    trigger_info: TriggerInfo,
) -> CALLBACK_TYPE:
    """Subscribe to the plant event of the configured type on the device."""
    event_config = event_trigger.TRIGGER_SCHEMA(
        {
            CONF_PLATFORM: "event",
            "event_type": EVENT_IDM_HEATPUMP_EVENT,
            "event_data": {
                CONF_DEVICE_ID: config[CONF_DEVICE_ID],
                CONF_TYPE: config[CONF_TYPE],
            },
        }
    )
    return await event_trigger.async_attach_trigger(hass, event_config, action, trigger_info, platform_type="device")
