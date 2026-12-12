"""One-time "what's new" notice in Home Assistant's Repairs area.

Many users update without reading the release notes. This places a single,
dismissible notice where they already look for problems (Settings → Repairs)
when a release adds user-visible features.

The notice fires **once per notice** — never on a fresh install, never again
on restarts, reloads or later updates of the same notice: each setup compares
the entry's ``last_run_version`` stamp with the running integration version
(manifest). They differ only right after an update was installed. On that
transition the notice is created unless the entry already saw it or already
has a heat-pump model (``whats_new_shown`` stamp in ``entry.data``). The
stamps live in ``entry.data`` and are fingerprint-exempt (see ``__init__``),
so writing them never reloads the entry. On top, the issue is persistent: Home
Assistant stores the user's dismissal and re-creating the issue preserves it.
It is a notice, not an error — the translated text says so.
"""

from __future__ import annotations

import inspect
import logging
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from typing import Any, Final

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir

from .const import CONF_PLANT_MODEL, DOMAIN

_LOGGER = logging.getLogger(__name__)

#: A stamp-less entry older than this at its first contact with the notice
#: code is a pre-existing installation that was just updated, not a fresh
#: install (fresh entries are minutes old at their first setup). Only the
#: release that introduces the stamp needs this; later releases rely on the
#: stamp alone.
_PRE_EXISTING_AFTER: Final = timedelta(hours=1)

#: Bump to the next version (and move the old id into _SUPERSEDED_IDS) when
#: a future release again warrants a notice. The id encodes the version so
#: Home Assistant tracks each notice's dismissal separately.
WHATS_NEW_ISSUE_ID: str = "whats_new_0_30_0"
WHATS_NEW_LEARN_MORE_URL: str = "https://xerolux.github.io/idm-heatpump-hass/docs/heat-pump-models/"

#: entry.data key holding the integration version this entry last ran with.
#: Must stay listed in ``_DETECTION_ONLY_DATA_KEYS`` so stamping it never
#: triggers the reload fingerprint.
LAST_RUN_VERSION_DATA_KEY: str = "last_run_version"

#: entry.data key naming the release notice this entry was already shown (or
#: was spared because its model was chosen). The notice id does not change
#: between patch releases, so without this stamp every update re-created the
#: same 0.30.0 notice; Home Assistant forgets a dismissal as soon as the
#: *Fix* flow completes, because it deletes the issue then.
NOTICE_SHOWN_DATA_KEY: str = "whats_new_shown"

_SUPERSEDED_IDS: tuple[str, ...] = ("whats_new_0_21_0", "whats_new_0_26_4", "whats_new_0_26_12")


def notice_already_handled(entry: ConfigEntry) -> bool:
    """Return whether the current notice has nothing left to tell this entry.

    True once the notice was shown before, or once a heat-pump model is
    stored — the notice only asks for that model, so an entry that has one
    (chosen in the notice, in the options, in the setup flow or detected)
    is never asked again.
    """
    data = entry.data if isinstance(entry.data, Mapping) else {}
    if data.get(NOTICE_SHOWN_DATA_KEY) == WHATS_NEW_ISSUE_ID:
        return True
    options = getattr(entry, "options", None)
    return bool(isinstance(options, Mapping) and str(options.get(CONF_PLANT_MODEL, "") or "").strip())


def retire_whats_new_issue(hass: HomeAssistant) -> None:
    """Remove the current notice; the entry is done with it for good."""
    ir.async_delete_issue(hass, DOMAIN, WHATS_NEW_ISSUE_ID)


def ensure_whats_new_issue(hass: HomeAssistant) -> None:
    """Show the current release notice; dismissed notices stay dismissed.

    Re-creating an already dismissed issue keeps its dismissal (Home
    Assistant's issue registry preserves ``dismissed_version``).
    """
    for old_id in _SUPERSEDED_IDS:
        ir.async_delete_issue(hass, DOMAIN, old_id)
    ir.async_create_issue(
        hass,
        DOMAIN,
        WHATS_NEW_ISSUE_ID,
        # The *Fix* button is the direct way into the model selection.
        is_fixable=True,
        is_persistent=True,
        severity=ir.IssueSeverity.WARNING,
        translation_key=WHATS_NEW_ISSUE_ID,
        # The wiki link lives in the text: an issue with a fix flow may not
        # also carry learn_more_url (hassfest exclusion group "fixable").
        translation_placeholders={"activation_url": WHATS_NEW_LEARN_MORE_URL},
    )
    _LOGGER.debug("IDM what's-new notice ensured (%s)", WHATS_NEW_ISSUE_ID)


async def async_note_release(hass: HomeAssistant, entry: ConfigEntry, current_version: str | None) -> None:
    """Fire the notice once per notice, on the update transition.

    ``current_version`` is the running integration version (manifest). The
    stored stamp equals it on every normal setup (restart, reload) — then
    nothing happens at all. A fresh install has no stamp: it is written
    without a notice, because a new user did not update anything. Only a
    stored *different* version means an update was just installed.

    An update shows the notice only if this entry never saw it and has no
    heat-pump model yet. Every later update leaves it alone — whether the
    user chose the model in the notice, in the options, or dismissed it.
    """
    if not current_version:
        return
    data = dict(entry.data) if isinstance(entry.data, Mapping) else {}
    stored = data.get(LAST_RUN_VERSION_DATA_KEY)
    if stored == current_version:
        return
    is_update = isinstance(stored, str) and bool(stored)
    if not is_update:
        # No stamp: either a fresh install, or an entry from a release before
        # the stamp existed (exactly this release's upgrade cohort). An old
        # ``created_at`` distinguishes them: existing installations get their
        # one notice, brand-new entries are stamped silently.
        created = getattr(entry, "created_at", None)
        is_update = (
            isinstance(created, datetime)
            and created.tzinfo is not None
            and (datetime.now(UTC) - created) > _PRE_EXISTING_AFTER
        )
    if is_update and notice_already_handled(entry):
        # Shown and handled before: make sure nothing is left on screen.
        retire_whats_new_issue(hass)
    elif is_update:
        # An older version ran before: an update was just installed.
        ensure_whats_new_issue(hass)
    # Fresh installs and handled notices count as seen: no later update of
    # this notice line may bring it back.
    data[NOTICE_SHOWN_DATA_KEY] = WHATS_NEW_ISSUE_ID
    data[LAST_RUN_VERSION_DATA_KEY] = current_version
    update = getattr(hass.config_entries, "async_update_entry", None)
    if update is None:
        return
    result: Any = update(entry, data=data)
    if inspect.isawaitable(result):
        await result
