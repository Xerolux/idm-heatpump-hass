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
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.translation import async_get_translations
from homeassistant.util import dt as dt_util

from idm_heatpump import (
    IdmWebSettingItem,
    IdmWebSettingsTree,
    IdmWebSettingUnavailableError,
)

from .const import DOMAIN
from .coordinator import IdmCoordinator
from .error_messages import web_error_chain_names
from .time_programs import (
    LEVEL_KEYS,
    LEVEL_SENSOR_ENTITY_KEYS,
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
        self._level_sensor_factory: Callable[[tuple[TimeProgram, ...]], None] | None = None
        self._refresh_task: asyncio.Task[None] | None = None
        self._unloaded = False
        self._warned_error_keys: set[str] = set()
        self._level_labels: dict[str, str] | None = None
        self._labels_language: str | None = None
        #: The programs of the last successful read, ordered by kind.
        self.programs: tuple[TimeProgram, ...] = ()
        #: Local time of the last successful read, ``None`` before the first.
        self.last_success: datetime | None = None
        #: Class name of the last failure, or the translated error key when
        #: the controller reports a structural reason (no web session, not a
        #: Navigator 10) — never a message with plant data.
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

    def set_level_sensor_factory(self, factory: Callable[[tuple[TimeProgram, ...]], None] | None) -> None:
        """Register the sensor platform's idempotent per-slug entity factory.

        The level sensors join the same way the calendars do: the platform
        registers this factory during setup — usually before the observer has
        read anything — and the entities appear after the first successful
        refresh.
        """
        self._level_sensor_factory = factory

    def release(self) -> None:
        """Stop observing: cancel a running refresh and detach the factories.

        Registered as an entry-unload remover, so unload never waits on a
        refresh that is stuck on a hung socket, and a refresh that finishes
        after the unload is a no-op that touches no entity platform.
        """
        self._unloaded = True
        self._listeners.clear()
        self._calendar_factory = None
        self._level_sensor_factory = None
        task = self._refresh_task
        self._refresh_task = None
        if task is not None and not task.done():
            task.cancel()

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
        if self._unloaded or self._refreshing or not self._refresh_due(now):
            return
        # The handle is kept so :meth:`release` can cancel a refresh that is
        # still running at entry unload; HA waits for foreground tasks there.
        self._refresh_task = self.entry.async_create_task(
            self._hass, self._refresh_and_discard(now), name=f"{DOMAIN}_time_programs"
        )

    async def _refresh_and_discard(self, now: datetime) -> None:
        """Run one refresh as a task; its result is recorded on the observer."""
        await self.async_refresh(now)

    def _refresh_due(self, now: datetime) -> bool:
        if self._tree_read_at is None or self._params_read_at is None:
            return True
        return now - self._tree_read_at >= _TREE_INTERVAL or now - self._params_read_at >= _PARAMETER_INTERVAL

    async def async_refresh(self, now: datetime | None = None) -> bool:
        """Read the tree and the program parameters once; ``False`` on failure.

        A refresh that cannot complete keeps the previous programs and only
        records the exception class name (or the translated error key of a
        structural reason). Never starts twice concurrently, and a refresh
        that outlives the entry is a no-op.
        """
        moment = now or dt_util.now()
        if self._unloaded or self._refreshing:
            return False
        self._refreshing = True
        try:
            async with asyncio.timeout(_REFRESH_TIMEOUT):
                programs = await self._async_read(moment)
            if not self._unloaded:
                await self._async_refresh_labels()
        except Exception as err:  # noqa: BLE001 - a read must never break the shared timer; the failure is recorded
            if not self._unloaded:
                self._record_error(moment, err)
            return False
        finally:
            self._refreshing = False
        if self._unloaded:
            return False
        self.programs = tuple(sorted(programs, key=lambda program: program.sort_key))
        self.last_success = moment
        self.last_error = None
        for listener in tuple(self._listeners):
            try:
                listener()
            except Exception as listener_err:  # noqa: BLE001 - one listener must not skip the rest
                _LOGGER.debug("A time-program listener failed (%s)", type(listener_err).__name__)
        if self._calendar_factory is not None and self.programs:
            self._calendar_factory(self.programs)
        if self._level_sensor_factory is not None and self.programs:
            self._level_sensor_factory(self.programs)
        return True

    def _record_error(self, moment: datetime, err: Exception) -> None:
        """Record a failed refresh without ever formatting a web error message.

        The web clients connect with the authentication code in the request
        URL, so an exception chain can carry it: only class names (or the
        translated key of a structural reason) are ever recorded or logged.
        """
        key = getattr(err, "translation_key", None)
        if isinstance(key, str) and key:
            # Structural reason from the coordinator (no web session yet, or
            # the controller is not a Navigator 10): named, and warned once,
            # so a wrong model is not a silent hourly info line.
            self.last_error = key
            if key not in self._warned_error_keys:
                self._warned_error_keys.add(key)
                _LOGGER.warning(
                    "The time programs are not available through the web interface (%s); "
                    "the entities keep showing the last successful read",
                    key,
                )
        else:
            self.last_error = type(err).__name__
        if self._last_error_info_log is None or moment - self._last_error_info_log >= _ERROR_INFO_INTERVAL:
            self._last_error_info_log = moment
            _LOGGER.info(
                "Time-program read failed (%s); keeping the previously read programs",
                self.last_error,
            )
        else:
            _LOGGER.debug("Time-program read failed (%s)", web_error_chain_names(err))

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
            translations = await async_get_translations(self._hass, language, "entity", integrations=[DOMAIN])
        except Exception:  # noqa: BLE001 - labels are optional; the keys fall back
            _LOGGER.debug("Time-program level labels are unavailable; falling back to the level keys")
            return
        keys = sorted({key for mapping in LEVEL_KEYS.values() for key in mapping.values()} | {"other"})
        labels: dict[str, str] = {}
        for key in keys:
            for entity_key in sorted(set(LEVEL_SENSOR_ENTITY_KEYS.values())):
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
