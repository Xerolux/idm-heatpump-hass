"""Read-only observer for the Navigator 10 controller time programs.

The controller runs its weekly time programs (heating circuits, hot water,
circulation, utility lock) as ``hparam`` entries of the settings tree. This
observer reads them through the coordinator's read-only accessors and keeps
the parsed programs for the calendar and level-sensor entities.

Strictly read-only: the observer calls only ``async_web_settings_tree``
(``setting/overview`` walk, cached by the client) and
``async_web_setting_parameter`` (``setting/detail``). It never sends a
``setting/save`` or any other write frame — there is deliberately no write
path in this module.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any, Final

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from idm_heatpump import (
    IdmWebSettingItem,
    IdmWebSettingsTree,
    IdmWebSettingUnavailableError,
)

from .const import DOMAIN
from .coordinator import IdmCoordinator
from .time_programs import (
    LEVEL_KEYS,
    TimeProgram,
    find_time_program_items,
    parse_time_program,
)

_LOGGER = logging.getLogger(__name__)

#: The settings-tree walk is cached per client; one read per hour suffices.
_TREE_INTERVAL = timedelta(hours=1)
#: The program values are cheap single-parameter reads, refreshed more often.
_PARAMETER_INTERVAL = timedelta(minutes=10)
#: Older than this and the entities mark themselves stale.
_STALE_AFTER = timedelta(hours=2)
#: Hard ceiling for one refresh, so a stuck WebSocket cannot pile up ticks.
_REFRESH_TIMEOUT = 30.0
#: A failing refresh is logged at info at most once per hour.
_ERROR_INFO_INTERVAL = timedelta(hours=1)

#: Translation keys of the level sensors, per program kind: the state labels
#: (``entity.sensor.<key>.state.<level>``) are the observer's level labels.
_LEVEL_LABEL_ENTITY_KEYS: Final = {
    "heating": "web_time_program_level_hc",
    "hot_water": "web_time_program_level_hot_water",
    "circulation": "web_time_program_level_circulation",
    "grid_lock": "web_time_program_level_grid_lock",
}


class TimeProgramObserver:
    """Read the controller time programs on a per-minute tick, read-only."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinator: IdmCoordinator) -> None:
        self._hass = hass
        self.entry = entry
        self._coordinator = coordinator
        self._refreshing = False
        self._tree: IdmWebSettingsTree | None = None
        self._items: list[IdmWebSettingItem] = []
        self._tree_read_at: datetime | None = None
        self._params_read_at: datetime | None = None
        self._latched_ids: set[str] = set()
        self._truncated_logged = False
        self._last_error_info_log: datetime | None = None
        self._listeners: set[Callable[[], None]] = set()
        self._calendar_factory: Callable[[tuple[TimeProgram, ...]], None] | None = None
        self._level_labels: dict[str, str] | None = None
        self._labels_language: str | None = None
        #: The programs of the last successful read, ordered by kind.
        self.programs: tuple[TimeProgram, ...] = ()
        #: Local time of the last successful read, ``None`` before the first.
        self.last_success: datetime | None = None
        #: Class name of the last failure — never a message with plant data.
        self.last_error: str | None = None

    def add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        """Call ``listener`` after every successful refresh; returns the unsubscribe callable."""
        self._listeners.add(listener)

        def _unsubscribe() -> None:
            self._listeners.discard(listener)

        return _unsubscribe

    @property
    def coordinator(self) -> IdmCoordinator:
        """The underlying coordinator, for entity bases and device info."""
        return self._coordinator

    def set_calendar_factory(self, factory: Callable[[tuple[TimeProgram, ...]], None] | None) -> None:
        """Register the calendar platform's idempotent per-slug entity factory."""
        self._calendar_factory = factory

    def is_stale(self, now: datetime | None = None) -> bool:
        """True before the first success or when the last one is older than two hours."""
        if self.last_success is None:
            return True
        moment = now or dt_util.now()
        return moment - self.last_success >= _STALE_AFTER

    def level_labels(self) -> dict[str, str]:
        """Level key -> label in the UI language, falling back to the key."""
        keys = sorted({key for mapping in LEVEL_KEYS.values() for key in mapping.values()} | {"other"})
        labels: dict[str, str] = {}
        for key in keys:
            labels[key] = (self._level_labels or {}).get(key) or key
        return labels

    async def async_tick(self, now: datetime) -> None:
        """Shared-timer callback: start a refresh on the entry when one is due."""
        if self._refreshing or not self._refresh_due(now):
            return
        self.entry.async_create_task(self._hass, self.async_refresh(now), name=f"{DOMAIN}_time_programs")

    def _refresh_due(self, now: datetime) -> bool:
        if self._tree_read_at is None or self._params_read_at is None:
            return True
        return now - self._tree_read_at >= _TREE_INTERVAL or now - self._params_read_at >= _PARAMETER_INTERVAL

    async def async_refresh(self, now: datetime | None = None) -> bool:
        """Read the tree and the program parameters once; ``False`` on failure.

        A refresh that cannot complete keeps the previous programs and only
        records the exception class name. Never starts twice concurrently.
        """
        moment = now or dt_util.now()
        if self._refreshing:
            return False
        self._refreshing = True
        try:
            async with asyncio.timeout(_REFRESH_TIMEOUT):
                programs = await self._async_read(moment)
        except Exception as err:
            self.last_error = type(err).__name__
            if self._last_error_info_log is None or moment - self._last_error_info_log >= _ERROR_INFO_INTERVAL:
                self._last_error_info_log = moment
                _LOGGER.info(
                    "Time-program read failed (%s); keeping the previously read programs",
                    type(err).__name__,
                )
            else:
                _LOGGER.debug("Time-program read failed", exc_info=True)
            return False
        finally:
            self._refreshing = False
        self.programs = tuple(sorted(programs, key=lambda program: program.sort_key))
        self.last_success = moment
        self.last_error = None
        await self._async_refresh_labels()
        for listener in tuple(self._listeners):
            listener()
        if self._calendar_factory is not None and self.programs:
            self._calendar_factory(self.programs)
        return True

    async def _async_read(self, moment: datetime) -> list[TimeProgram]:
        """Read what is due and parse the fresh parameters; raises on failure."""
        if self._tree_due(moment):
            tree = await self._coordinator.async_web_settings_tree()
            self._tree = tree
            self._tree_read_at = moment
            if tree.truncated and not self._truncated_logged:
                self._truncated_logged = True
                _LOGGER.info(
                    "The Navigator 10 settings-tree walk was truncated; using the time programs the walk reached"
                )
            self._items = find_time_program_items(tree)
        parameters: dict[str, Any] = {}
        for item in self._items:
            if item.setting_id in self._latched_ids:
                continue
            try:
                parameters[item.setting_id] = await self._coordinator.async_web_setting_parameter(item.setting_id)
            except IdmWebSettingUnavailableError:
                # The controller states it will not serve this id; asking
                # again would only repeat the note for this observer's life.
                self._latched_ids.add(item.setting_id)
                _LOGGER.debug(
                    "Controller reports no time program for %s (%s); not asked again",
                    item.name,
                    item.setting_id,
                )
        self._params_read_at = moment
        programs: list[TimeProgram] = []
        for item in self._items:
            parameter = parameters.get(item.setting_id)
            if parameter is None:
                continue
            program = parse_time_program(
                item.name or "",
                item.setting_id,
                parameter.param,
                parameter.type,
                parameter.value,
            )
            if program is None:
                _LOGGER.debug("Unparsable value for time program %s; skipped", item.name)
                continue
            programs.append(program)
        return programs

    def _tree_due(self, now: datetime) -> bool:
        return self._tree_read_at is None or now - self._tree_read_at >= _TREE_INTERVAL

    async def _async_refresh_labels(self) -> None:
        """Load the translated level labels once per UI language."""
        language = str(getattr(self._hass.config, "language", "") or "")
        if self._level_labels is not None and language == self._labels_language:
            return
        try:
            from homeassistant.helpers.translation import async_get_translations

            translations = await async_get_translations(self._hass, language, "entity", integrations=[DOMAIN])
        except Exception:  # noqa: BLE001 - labels are optional; the keys fall back
            _LOGGER.debug("Time-program level labels are unavailable; falling back to the level keys")
            return
        keys = sorted({key for mapping in LEVEL_KEYS.values() for key in mapping.values()} | {"other"})
        labels: dict[str, str] = {}
        for key in keys:
            for entity_key in sorted(set(_LEVEL_LABEL_ENTITY_KEYS.values())):
                # Home Assistant prefixes entity translations with
                # ``component.<domain>.``; accept the bare shape too.
                for path in (
                    f"component.{DOMAIN}.entity.sensor.{entity_key}.state.{key}",
                    f"entity.sensor.{entity_key}.state.{key}",
                ):
                    label = translations.get(path)
                    if label:
                        labels[key] = label
                        break
                if key in labels:
                    break
        self._level_labels = labels
        self._labels_language = language
