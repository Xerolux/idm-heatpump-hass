"""Home Assistant calendar entities for the Navigator 10 controller time programs.

One calendar per controller time program. The entities are strictly
read-only views of the parsed programs the observer keeps: they render the
half-hour blocks as calendar events and never write anything to the plant.
Programs the controller adds later join through the observer's idempotent
calendar factory.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Final

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .entity import IdmCoordinatorEntityBase, build_entity_unique_id
from .time_programs import (
    CALENDAR_ENTITY_KEYS,
    KIND_HEATING,
    TimeProgram,
    level_key,
    program_events,
)
from .web_time_programs import TimeProgramObserver

#: Hard cap for one calendar query, so a distant window stays bounded.
_MAX_WINDOW_DAYS: Final = 62

#: One-minute probe window behind ``event``.
_NOW_WINDOW: Final = timedelta(minutes=1)

_CALENDAR_KEYS = CALENDAR_ENTITY_KEYS


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add a calendar per known program and follow newly discovered ones."""
    observer: TimeProgramObserver | None = getattr(entry.runtime_data, "time_program_observer", None)
    if observer is None:
        return
    factory = _CalendarFactory(observer, async_add_entities)
    observer.set_calendar_factory(factory.add_programs)
    if observer.programs:
        factory.add_programs(observer.programs)


class _CalendarFactory:
    """Add one calendar entity per program slug, exactly once."""

    def __init__(self, observer: TimeProgramObserver, async_add_entities: AddEntitiesCallback) -> None:
        self._observer = observer
        self._async_add_entities = async_add_entities
        self._known: set[str] = set()

    def add_programs(self, programs: tuple[TimeProgram, ...]) -> None:
        """Add calendars for programs whose slug was not added yet."""
        new_programs = [program for program in programs if program.slug not in self._known]
        if not new_programs:
            return
        for program in programs:
            self._known.add(program.slug)
        self._async_add_entities([IdmTimeProgramCalendar(self._observer, program.name) for program in new_programs])


class IdmTimeProgramCalendar(IdmCoordinatorEntityBase, CalendarEntity):
    """One controller time program as a read-only Home Assistant calendar.

    The program is looked up by its controller name on every read, so a
    refreshed parse (or a newly discovered program) is shown without a
    reload. A missing program answers no event at all.
    """

    _attr_should_poll = False
    _attr_icon = "mdi:calendar-clock"

    def __init__(self, observer: TimeProgramObserver, program_name: str) -> None:
        super().__init__(observer.coordinator)
        self._observer = observer
        self._program_name = program_name
        self._unsub_observer: Callable[[], None] | None = None
        entry_id = observer.entry.entry_id
        program = self._program()
        slug = program.slug if program is not None else program_name
        self._attr_unique_id = build_entity_unique_id(entry_id, f"web_time_program_calendar_{slug}")
        kind = program.kind if program is not None else None
        if kind is not None:
            self._attr_translation_key = _CALENDAR_KEYS.get(kind)
        if kind == KIND_HEATING and program is not None and program.circuit:
            self._attr_translation_placeholders = {"circuit": program.circuit}

    def _program(self) -> TimeProgram | None:
        """Return the current parse of this program, ``None`` when it is gone."""
        return next(
            (program for program in self._observer.programs if program.name == self._program_name),
            None,
        )

    @property
    def available(self) -> bool:
        """False once the controller no longer serves this program's name.

        A firmware that renames a program must not leave a silent calendar
        behind that answers no events; the entity reports unavailable until
        the name exists again.
        """
        return super().available and self._program() is not None

    def _calendar_event(self, event: tuple[datetime, datetime, int]) -> CalendarEvent:
        """Render one parsed block as a calendar event."""
        start, end, level = event
        program = self._program()
        key = level_key(program, level) if program is not None else "other"
        summary = self._observer.level_labels().get(key, key)
        description = f"{self._program_name} ({program.param if program else None}) · {key}"
        # One uid per day and start slot: two events of one calendar must
        # never share a uid.
        start_slot = start.hour * 2 + (1 if start.minute >= 30 else 0)
        uid = f"{self._slug()}-{start:%Y%m%d}-{start_slot}"
        return CalendarEvent(start=start, end=end, summary=summary, description=description, uid=uid)

    def _slug(self) -> str:
        program = self._program()
        return program.slug if program is not None else self._program_name

    @property
    def event(self) -> CalendarEvent | None:
        """The half-hour block active right now, if any."""
        program = self._program()
        if program is None:
            return None
        now = dt_util.now()
        active = next(
            (event for event in program_events(program, now, now + _NOW_WINDOW) if event[0] <= now < event[1]),
            None,
        )
        return self._calendar_event(active) if active is not None else None

    async def async_get_events(
        self,
        hass: HomeAssistant,
        start_date: datetime,
        end_date: datetime,
    ) -> list[CalendarEvent]:
        """Return the program blocks overlapping the window, capped at 62 days."""
        program = self._program()
        if program is None:
            return []
        window_end = min(end_date, start_date + timedelta(days=_MAX_WINDOW_DAYS))
        return [self._calendar_event(event) for event in program_events(program, start_date, window_end)]

    async def async_added_to_hass(self) -> None:
        """Subscribe to the observer so a refreshed parse re-renders at once."""
        await super().async_added_to_hass()
        self._unsub_observer = self._observer.add_listener(self._handle_programs_update)

    async def async_will_remove_from_hass(self) -> None:
        """Drop the observer subscription with the entity."""
        if self._unsub_observer is not None:
            self._unsub_observer()
            self._unsub_observer = None

    def _handle_programs_update(self) -> None:
        """Re-render after the observer read the programs again."""
        if getattr(self, "hass", None) is not None:
            self.async_write_ha_state()
