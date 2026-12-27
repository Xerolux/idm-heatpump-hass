"""Pure parsing of the Navigator 10 controller time programs.

The controller runs weekly time programs (heating circuits, hot water,
circulation, utility lock) as ``hparam`` entries of its settings tree. Their
value is one character per half hour: type ``ttw`` carries seven comma
separated day strings (Monday first), type ``tt1`` a single day repeated for
the whole week. Everything in this module is pure computation over those
strings — no I/O, no Home Assistant state, and nothing that could write to
the plant.

The IDs of the program items belong to one firmware, so programs are found
by their controller name (``N2_HC_A_PROGRAM``), never by ID.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Any, Final

from homeassistant.util import dt as dt_util

from idm_heatpump import IdmWebSettingItem, IdmWebSettingsTree

KIND_HEATING: Final = "heating"
KIND_HOT_WATER: Final = "hot_water"
KIND_CIRCULATION: Final = "circulation"
KIND_GRID_LOCK: Final = "grid_lock"

_SLOTS_PER_DAY: Final = 48
_SLOT_MINUTES: Final = 30
_DAYS_PER_WEEK: Final = 7

_HEATING_PROGRAM_NAME: Final = re.compile(r"^N2_HC_([A-Z])_PROGRAM$")

#: Human-readable level meaning per program kind, per the controller
#: dictionary and its web app. Level 3 on heating circuits is unconfirmed.
LEVEL_KEYS: Final[dict[str, dict[int, str]]] = {
    KIND_HEATING: {0: "reduced", 1: "normal", 2: "comfort"},
    KIND_HOT_WATER: {0: "off", 1: "charging", 2: "boost"},
    KIND_CIRCULATION: {0: "off", 1: "on"},
    KIND_GRID_LOCK: {0: "off", 1: "on"},
}

_OTHER_LEVEL_KEY: Final = "other"

#: Home Assistant translation keys of the calendar entities, per program kind.
#: One shared table: the calendar platform, the level sensors and the
#: observer's label lookup all read it from here.
CALENDAR_ENTITY_KEYS: Final[dict[str, str]] = {
    KIND_HEATING: "web_time_program_calendar_hc",
    KIND_HOT_WATER: "web_time_program_calendar_hot_water",
    KIND_CIRCULATION: "web_time_program_calendar_circulation",
    KIND_GRID_LOCK: "web_time_program_calendar_grid_lock",
}

#: Home Assistant translation keys of the level sensors, per program kind.
LEVEL_SENSOR_ENTITY_KEYS: Final[dict[str, str]] = {
    KIND_HEATING: "web_time_program_level_hc",
    KIND_HOT_WATER: "web_time_program_level_hot_water",
    KIND_CIRCULATION: "web_time_program_level_circulation",
    KIND_GRID_LOCK: "web_time_program_level_grid_lock",
}

#: Display order of the program kinds (heating circuits by circuit letter).
_KIND_ORDER: Final[dict[str, int]] = {
    KIND_HEATING: 0,
    KIND_HOT_WATER: 1,
    KIND_CIRCULATION: 2,
    KIND_GRID_LOCK: 3,
}


@dataclass(frozen=True)
class TimeProgram:
    """One parsed controller time program."""

    name: str
    setting_id: str
    param: str | None
    kind: str
    circuit: str | None
    days: tuple[str, ...]
    weekly: bool

    @property
    def slug(self) -> str:
        """Stable entity suffix, e.g. ``hc_a`` or ``hot_water``."""
        if self.kind == KIND_HEATING and self.circuit:
            return f"hc_{self.circuit.lower()}"
        return {
            KIND_HEATING: "heating",
            KIND_HOT_WATER: "hot_water",
            KIND_CIRCULATION: "circulation",
            KIND_GRID_LOCK: "grid_lock",
        }.get(self.kind, self.kind)

    @property
    def sort_key(self) -> tuple[int, str]:
        """Order programs by kind, heating circuits by circuit letter."""
        return (_KIND_ORDER.get(self.kind, len(_KIND_ORDER)), self.circuit or "")


def program_kind(name: str) -> tuple[str, str | None] | None:
    """Map a controller item name to its program kind and circuit letter."""
    if match := _HEATING_PROGRAM_NAME.match(name):
        return KIND_HEATING, match.group(1)
    return {
        "N2_HOTWATER_PROGRAM": (KIND_HOT_WATER, None),
        "N2_CIRCULATION_PROGRAM": (KIND_CIRCULATION, None),
        "N2_EVU_PROGRAM": (KIND_GRID_LOCK, None),
    }.get(name)


def find_time_program_items(tree: IdmWebSettingsTree) -> list[IdmWebSettingItem]:
    """Return the settings-tree items that name a time program, in tree order.

    An item listed on two pages (a summary page and its section page) is
    returned once, so one batch of entities never carries a duplicate
    unique ID.
    """
    items: list[IdmWebSettingItem] = []
    seen: set[tuple[str, str]] = set()
    for item in tree.items():
        if item.name is None or program_kind(item.name) is None:
            continue
        key = (item.name, item.setting_id)
        if key in seen:
            continue
        seen.add(key)
        items.append(item)
    return items


def _day_strings(type_: str, value: Any) -> tuple[tuple[str, ...], bool] | None:
    """Split a controller value into day strings; ``weekly`` for a ttw week."""
    if not isinstance(value, str):
        return None
    if type_ == "ttw":
        parts = value.split(",")
        if len(parts) != _DAYS_PER_WEEK:
            return None
        days = tuple(parts)
        weekly = True
    elif type_ == "tt1":
        if "," in value:
            return None
        days = (value,) * _DAYS_PER_WEEK
        weekly = False
    else:
        return None
    if not all(_is_day_string(day) for day in days):
        return None
    return days, weekly


def _is_day_string(day: str) -> bool:
    return len(day) == _SLOTS_PER_DAY and all("0" <= character <= "9" for character in day)


def parse_time_program(
    name: str,
    setting_id: str,
    param: str | None,
    type_: str | None,
    value: Any,
) -> TimeProgram | None:
    """Parse one ``ttw``/``tt1`` parameter value; ``None`` when unusable."""
    kind = program_kind(name)
    if kind is None:
        return None
    parsed_kind, circuit = kind
    split = _day_strings(str(type_) if type_ is not None else "", value)
    if split is None:
        return None
    days, weekly = split
    return TimeProgram(
        name=name,
        setting_id=setting_id,
        param=param,
        kind=parsed_kind,
        circuit=circuit,
        days=days,
        weekly=weekly,
    )


def _local_slot(moment: datetime) -> tuple[int, int]:
    """Return (weekday, slot index) of a moment in Home Assistant's local time."""
    local = dt_util.as_local(moment)
    slot = local.hour * 2 + (1 if local.minute >= 30 else 0)
    return local.weekday(), slot


def level_at(program: TimeProgram, moment: datetime) -> int:
    """Return the program level active at ``moment`` (local wall clock)."""
    weekday, slot = _local_slot(moment)
    day = program.days[weekday]
    return int(day[slot])


def day_blocks(day: str) -> list[tuple[int, int, int]]:
    """Coalesce consecutive equal slots into ``(start, end_exclusive, level)``."""
    blocks: list[tuple[int, int, int]] = []
    for slot, character in enumerate(day):
        level = int(character)
        if blocks and blocks[-1][2] == level:
            start, _end, _same = blocks[-1]
            blocks[-1] = (start, slot + 1, level)
        else:
            blocks.append((slot, slot + 1, level))
    return blocks


def next_change(program: TimeProgram, moment: datetime) -> tuple[datetime, int] | None:
    """Return the start and level of the next slot with a different level.

    The search walks one week ahead across the week boundary and builds the
    answer in Home Assistant's default time zone; ``None`` for a program
    that never changes.
    """
    weekday, slot = _local_slot(moment)
    current = level_at(program, moment)
    zone = dt_util.get_default_time_zone()
    for step in range(1, _DAYS_PER_WEEK * _SLOTS_PER_DAY + 1):
        index = slot + step
        day_offset, index = divmod(index, _SLOTS_PER_DAY)
        next_weekday = (weekday + day_offset) % _DAYS_PER_WEEK
        level = int(program.days[next_weekday][index])
        if level != current:
            local = dt_util.as_local(moment)
            next_date: date = local.date() + timedelta(days=day_offset)
            start = datetime.combine(next_date, time.min, tzinfo=zone) + timedelta(minutes=index * _SLOT_MINUTES)
            return start, level
    return None


def program_events(
    program: TimeProgram,
    start: datetime,
    end_date_time: datetime,
) -> list[tuple[datetime, datetime, int]]:
    """Return the program blocks overlapping ``[start, end_date_time)``.

    Events are built per local day in Home Assistant's default time zone
    (``datetime.combine`` keeps the wall-clock slots, so a DST switch moves
    the absolute times but not the display). Events are kept whole, never
    truncated: they are kept when they end after ``start`` and start before
    ``end_date_time``. A block that covers only the hour a spring-forward
    switch vanishes collapses to zero length in absolute time and is
    skipped — the instants are compared, not the wall-clock values, because
    same-zone datetimes compare naively.
    """
    zone = dt_util.get_default_time_zone()
    local_start = dt_util.as_local(start).date()
    local_end = dt_util.as_local(end_date_time).date()
    events: list[tuple[datetime, datetime, int]] = []
    day: date = local_start
    while day <= local_end:
        midnight = datetime.combine(day, time.min, tzinfo=zone)
        for start_slot, end_slot, level in day_blocks(program.days[day.weekday()]):
            event_start = midnight + timedelta(minutes=start_slot * _SLOT_MINUTES)
            event_end = midnight + timedelta(minutes=end_slot * _SLOT_MINUTES)
            if event_end.timestamp() <= event_start.timestamp():
                continue
            if event_end > start and event_start < end_date_time:
                events.append((event_start, event_end, level))
        day += timedelta(days=1)
    return events


def level_key(program: TimeProgram, level: int) -> str:
    """Return the translated level key, ``other`` for unconfirmed levels."""
    return LEVEL_KEYS.get(program.kind, {}).get(level, _OTHER_LEVEL_KEY)
