"""Pure parsing of the Navigator 10 controller time programs."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from homeassistant.util import dt as dt_util
from idm_heatpump import (
    IdmWebSettingItem,
    IdmWebSettingPage,
    IdmWebSettingsTree,
)

from custom_components.idm_heatpump.time_programs import (
    KIND_CIRCULATION,
    KIND_GRID_LOCK,
    KIND_HEATING,
    KIND_HOT_WATER,
    day_blocks,
    find_time_program_items,
    level_at,
    level_key,
    next_change,
    parse_time_program,
    program_events,
    program_kind,
)

# Measured on the owner's Navigator 10 (read-only captures, 2026-12-26).
HC_A_PROGRAM_DAY = "000000000000111111111111111111111111111111110000"
HC_A_TTW = ",".join([HC_A_PROGRAM_DAY] * 7)
EVU_TT1 = "000000000000000000000000000000000000000000000000"

BERLIN = ZoneInfo("Europe/Berlin")


@pytest.fixture
def _default_zone():
    """Point Home Assistant's default time zone at Europe/Berlin and restore it."""
    previous = dt_util.DEFAULT_TIME_ZONE
    dt_util.DEFAULT_TIME_ZONE = BERLIN
    try:
        yield BERLIN
    finally:
        dt_util.DEFAULT_TIME_ZONE = previous


def _heating_a() -> object:
    return parse_time_program("N2_HC_A_PROGRAM", "6952", "HKA06", "ttw", HC_A_TTW)


class TestProgramKind:
    def test_heating_circuit_letters_are_recognised(self):
        assert program_kind("N2_HC_A_PROGRAM") == (KIND_HEATING, "A")
        assert program_kind("N2_HC_G_PROGRAM") == (KIND_HEATING, "G")

    def test_the_other_programs_are_recognised(self):
        assert program_kind("N2_HOTWATER_PROGRAM") == (KIND_HOT_WATER, None)
        assert program_kind("N2_CIRCULATION_PROGRAM") == (KIND_CIRCULATION, None)
        assert program_kind("N2_EVU_PROGRAM") == (KIND_GRID_LOCK, None)

    @pytest.mark.parametrize(
        "name",
        [
            "",
            "N2_HC_PROGRAM",
            "N2_HC_1_PROGRAM",
            "N2_HC_A_PROGRAMS",
            "n2_hc_a_program",
            "N2_HC_a_PROGRAM",
            "N2_HOT_WATER_PROGRAM",
            "N2_WEATHER_PROGRAM",
            "N2_SETDATETIME",
        ],
    )
    def test_wrong_names_are_rejected(self, name: str):
        assert program_kind(name) is None


class TestFindTimeProgramItems:
    def _tree(self) -> IdmWebSettingsTree:
        first = IdmWebSettingPage(
            "-1",
            "N2_SETTINGS",
            (
                IdmWebSettingItem("4488", "N2_GENERAL_SETTINGS", "sub", 2),
                IdmWebSettingItem("4719", "N2_BIVALENTMANUAL", "hparam", 15),
            ),
        )
        hc_page = IdmWebSettingPage(
            "6742",
            "N2_HEATING_CIRCUIT_A",
            (
                IdmWebSettingItem("6945", "N2_HC_A_MODE", "hparam", 5),
                IdmWebSettingItem("6952", "N2_HC_A_PROGRAM", "hparam", 6),
            ),
        )
        dhw_page = IdmWebSettingPage(
            "10151",
            "N2_DHW_HEATING",
            (
                IdmWebSettingItem("9997", "N2_HOTWATER_PROGRAM", "hparam", 4),
                IdmWebSettingItem("10235", "N2_CIRCULATION_PROGRAM", "hparam", 9),
            ),
        )
        grid_page = IdmWebSettingPage(
            "10424",
            "N2_SMART_GRID",
            (
                IdmWebSettingItem("10424", "N2_SMART_GRID", "sub", 1),
                IdmWebSettingItem("10431", "N2_EVU_PROGRAM", "hparam", 3),
                IdmWebSettingItem("10438", "N2_EVU_BLOCK_TIME", "iparam", 4),
            ),
        )
        return IdmWebSettingsTree(pages=(first, hc_page, dhw_page, grid_page))

    def test_program_items_are_returned_in_tree_order(self):
        items = find_time_program_items(self._tree())
        assert [item.setting_id for item in items] == ["6952", "9997", "10235", "10431"]
        assert [item.name for item in items] == [
            "N2_HC_A_PROGRAM",
            "N2_HOTWATER_PROGRAM",
            "N2_CIRCULATION_PROGRAM",
            "N2_EVU_PROGRAM",
        ]

    def test_an_empty_tree_has_no_programs(self):
        assert find_time_program_items(IdmWebSettingsTree()) == []

    def test_a_program_listed_on_two_pages_is_deduplicated(self):
        hc_page = IdmWebSettingPage(
            "6742", "N2_HEATING_CIRCUIT_A", (IdmWebSettingItem("6952", "N2_HC_A_PROGRAM", "hparam", 6),)
        )
        summary_page = IdmWebSettingPage(
            "1", "N2_SUMMARY", (IdmWebSettingItem("6952", "N2_HC_A_PROGRAM", "hparam", 6),)
        )
        tree = IdmWebSettingsTree(pages=(hc_page, summary_page))

        items = find_time_program_items(tree)

        # The same parameter on two pages must not produce duplicate entities.
        assert [(item.name, item.setting_id) for item in items] == [("N2_HC_A_PROGRAM", "6952")]


class TestParseTimeProgram:
    def test_the_measured_ttw_heating_program_parses(self):
        program = parse_time_program("N2_HC_A_PROGRAM", "6952", "HKA06", "ttw", HC_A_TTW)
        assert program is not None
        assert program.name == "N2_HC_A_PROGRAM"
        assert program.setting_id == "6952"
        assert program.param == "HKA06"
        assert program.kind == KIND_HEATING
        assert program.circuit == "A"
        assert program.days == tuple([HC_A_PROGRAM_DAY] * 7)
        assert program.weekly is True
        assert program.slug == "hc_a"

    def test_the_measured_tt1_utility_lock_parses_and_repeats_for_every_day(self):
        program = parse_time_program("N2_EVU_PROGRAM", "10431", "EV002", "tt1", EVU_TT1)
        assert program is not None
        assert program.kind == KIND_GRID_LOCK
        assert program.circuit is None
        assert program.days == (EVU_TT1,) * 7
        assert program.weekly is False
        assert program.slug == "grid_lock"

    def test_slug_of_the_other_kinds(self):
        assert parse_time_program("N2_HOTWATER_PROGRAM", "9997", "FW025", "ttw", HC_A_TTW).slug == "hot_water"
        assert parse_time_program("N2_CIRCULATION_PROGRAM", "10235", "FW040", "ttw", HC_A_TTW).slug == "circulation"

    def test_a_value_that_is_not_a_string_returns_none(self):
        assert parse_time_program("N2_HC_A_PROGRAM", "6952", "HKA06", "ttw", ["0000"]) is None
        assert parse_time_program("N2_HC_A_PROGRAM", "6952", "HKA06", "ttw", None) is None

    def test_a_ttw_without_exactly_seven_parts_returns_none(self):
        six = ",".join([HC_A_PROGRAM_DAY] * 6)
        eight = ",".join([HC_A_PROGRAM_DAY] * 8)
        assert parse_time_program("N2_HC_A_PROGRAM", "6952", "HKA06", "ttw", six) is None
        assert parse_time_program("N2_HC_A_PROGRAM", "6952", "HKA06", "ttw", eight) is None

    def test_a_day_of_the_wrong_length_returns_none(self):
        short = ",".join(["0" * 47] * 7)
        long = ",".join(["0" * 49] * 7)
        assert parse_time_program("N2_HC_A_PROGRAM", "6952", "HKA06", "ttw", short) is None
        assert parse_time_program("N2_HC_A_PROGRAM", "6952", "HKA06", "ttw", long) is None

    def test_non_digit_characters_return_none(self):
        letters = ",".join(["a" * 48] * 7)
        assert parse_time_program("N2_HC_A_PROGRAM", "6952", "HKA06", "ttw", letters) is None
        assert parse_time_program("N2_EVU_PROGRAM", "10431", "EV002", "tt1", "0" * 47 + "x") is None

    def test_an_unknown_type_returns_none(self):
        assert parse_time_program("N2_HC_A_PROGRAM", "6952", "HKA06", "float", "1.0") is None
        assert parse_time_program("N2_HC_A_PROGRAM", "6952", "HKA06", None, HC_A_TTW) is None

    def test_a_tt1_value_carrying_a_whole_week_returns_none(self):
        # A single-day program whose value still holds seven comma separated
        # days is a type/value mismatch: it must not be parsed as one day.
        assert parse_time_program("N2_EVU_PROGRAM", "10431", "EV002", "tt1", EVU_TT1 + "," + EVU_TT1) is None

    def test_an_unknown_name_returns_none(self):
        assert parse_time_program("N2_WEATHER_PROGRAM", "1", None, "ttw", HC_A_TTW) is None


class TestLevelAt:
    def test_slot_boundaries_of_the_measured_heating_program(self, _default_zone):
        program = _heating_a()
        monday = datetime(2026, 3, 2, tzinfo=BERLIN)
        assert level_at(program, monday.replace(hour=5, minute=29)) == 0
        assert level_at(program, monday.replace(hour=5, minute=30)) == 0
        assert level_at(program, monday.replace(hour=6, minute=0)) == 1
        assert level_at(program, monday.replace(hour=21, minute=59)) == 1
        assert level_at(program, monday.replace(hour=22, minute=0)) == 0

    def test_the_week_boundary_sunday_to_monday(self, _default_zone):
        # Saturday all reduced, Sunday off, Monday from midnight normal.
        days = [
            "1" * 48,  # Monday
            "0" * 48,
            "0" * 48,
            "0" * 48,
            "0" * 48,
            "1" * 48,  # Saturday
            "0" * 48,  # Sunday
        ]
        program = parse_time_program("N2_HC_A_PROGRAM", "6952", "HKA06", "ttw", ",".join(days))
        sunday_late = datetime(2026, 3, 29, 23, 45, tzinfo=BERLIN)
        monday_early = datetime(2026, 3, 30, 0, 15, tzinfo=BERLIN)
        assert level_at(program, sunday_late) == 0
        assert level_at(program, monday_early) == 1


class TestNextChange:
    def test_within_one_day(self, _default_zone):
        program = _heating_a()
        moment = datetime(2026, 3, 2, 7, 0, tzinfo=BERLIN)
        change = next_change(program, moment)
        assert change == (datetime(2026, 3, 2, 22, 0, tzinfo=BERLIN), 0)

    def test_across_the_week_boundary(self, _default_zone):
        days = ["1" * 48] * 6 + ["0" * 48]
        program = parse_time_program("N2_HC_A_PROGRAM", "6952", "HKA06", "ttw", ",".join(days))
        saturday = datetime(2026, 3, 28, 12, 0, tzinfo=BERLIN)
        change = next_change(program, saturday)
        assert change == (datetime(2026, 3, 29, 0, 0, tzinfo=BERLIN), 0)

    def test_a_constant_program_never_changes(self, _default_zone):
        program = parse_time_program("N2_EVU_PROGRAM", "10431", "EV002", "tt1", EVU_TT1)
        assert next_change(program, datetime(2026, 3, 2, 7, 0, tzinfo=BERLIN)) is None


class TestDayBlocks:
    def test_runs_of_equal_slots_are_coalesced(self):
        assert day_blocks(HC_A_PROGRAM_DAY) == [(0, 12, 0), (12, 44, 1), (44, 48, 0)]

    def test_a_constant_day_is_one_block(self):
        assert day_blocks("1" * 48) == [(0, 48, 1)]
        assert day_blocks("0" * 48) == [(0, 48, 0)]

    def test_alternating_blocks(self):
        day = "0" * 10 + "1" * 4 + "0" * 6 + "1" * 4 + "0" * 24
        assert day_blocks(day) == [(0, 10, 0), (10, 14, 1), (14, 20, 0), (20, 24, 1), (24, 48, 0)]


class TestProgramEvents:
    def test_events_overlap_the_window_only(self, _default_zone):
        program = _heating_a()
        start = datetime(2026, 3, 2, 10, 0, tzinfo=BERLIN)
        end = datetime(2026, 3, 3, 2, 0, tzinfo=BERLIN)
        events = program_events(program, start.astimezone(UTC), end.astimezone(UTC))
        assert events == [
            (datetime(2026, 3, 2, 6, 0, tzinfo=BERLIN), datetime(2026, 3, 2, 22, 0, tzinfo=BERLIN), 1),
            (datetime(2026, 3, 2, 22, 0, tzinfo=BERLIN), datetime(2026, 3, 3, 0, 0, tzinfo=BERLIN), 0),
            (datetime(2026, 3, 3, 0, 0, tzinfo=BERLIN), datetime(2026, 3, 3, 6, 0, tzinfo=BERLIN), 0),
        ]

    def test_a_window_around_midnight_keeps_both_days(self, _default_zone):
        program = _heating_a()
        start = datetime(2026, 3, 2, 21, 0, tzinfo=BERLIN)
        end = datetime(2026, 3, 3, 1, 0, tzinfo=BERLIN)
        events = program_events(program, start.astimezone(UTC), end.astimezone(UTC))
        starts = [event[0] for event in events]
        assert datetime(2026, 3, 2, 6, 0, tzinfo=BERLIN) in starts
        assert datetime(2026, 3, 2, 22, 0, tzinfo=BERLIN) in starts
        assert datetime(2026, 3, 3, 0, 0, tzinfo=BERLIN) in starts
        assert all(event[1] > start and event[0] < end for event in events)

    def test_the_dst_switch_follows_wall_clock_time(self, _default_zone):
        # 2026-03-29: Germany springs from 02:00 CET to 03:00 CEST. The
        # program keeps its wall-clock slots, so the 02:00 block starts in
        # CET and its 06:00 end is already CEST.
        program = parse_time_program("N2_EVU_PROGRAM", "10431", "EV002", "tt1", "0" * 4 + "1" * 8 + "0" * 36)
        start = datetime(2026, 3, 29, 1, 30, tzinfo=BERLIN)
        end = datetime(2026, 3, 29, 5, 30, tzinfo=BERLIN)
        events = program_events(program, start.astimezone(UTC), end.astimezone(UTC))
        assert events == [
            (
                datetime(2026, 3, 29, 0, 0, tzinfo=BERLIN),
                datetime(2026, 3, 29, 2, 0, tzinfo=BERLIN, fold=0),
                0,
            ),
            (
                datetime(2026, 3, 29, 2, 0, tzinfo=BERLIN, fold=0),
                datetime(2026, 3, 29, 6, 0, tzinfo=BERLIN),
                1,
            ),
        ]
        # The second event spans the switch: 02:00 resolves to CET (the
        # offset before the transition), 06:00 is CEST.
        assert events[1][0].utcoffset() == timedelta(hours=1)
        assert events[1][1].utcoffset() == timedelta(hours=2)

    def test_a_block_inside_the_spring_forward_gap_is_skipped(self, _default_zone):
        # 2027-03-28, Europe/Berlin: 02:00 CET becomes 03:00 CEST. A block
        # that covers only the vanished wall-clock hour collapses to zero
        # length (its 02:00 start resolves to the same absolute instant as
        # its 03:00 end) and must not reach the calendar.
        day = "0000" + "11" + "0" * 42
        program = parse_time_program("N2_HC_A_PROGRAM", "6952", "HKA06", "ttw", ",".join([day] * 7))
        assert program is not None
        start = datetime(2027, 3, 28, 0, 0, tzinfo=BERLIN)
        end = datetime(2027, 3, 29, 0, 0, tzinfo=BERLIN)

        events = program_events(program, start.astimezone(UTC), end.astimezone(UTC))

        # Absolute instants: a naive comparison treats the vanished hour as
        # an ordinary hour because both datetimes share one zone object.
        assert all(event_end.timestamp() > event_start.timestamp() for event_start, event_end, _level in events)
        # The level-1 block inside the gap is gone; the day around it remains.
        assert [level for _s, _e, level in events] == [0, 0]
        assert events[0][0] == datetime(2027, 3, 28, 0, 0, tzinfo=BERLIN)
        assert events[1][1] == datetime(2027, 3, 29, 0, 0, tzinfo=BERLIN)


class TestLevelKey:
    def test_heating_levels(self):
        program = _heating_a()
        assert level_key(program, 0) == "reduced"
        assert level_key(program, 1) == "normal"
        assert level_key(program, 2) == "comfort"
        assert level_key(program, 3) == "other"

    def test_hot_water_levels(self):
        program = parse_time_program("N2_HOTWATER_PROGRAM", "9997", "FW025", "ttw", HC_A_TTW)
        assert level_key(program, 0) == "off"
        assert level_key(program, 1) == "charging"
        assert level_key(program, 2) == "boost"
        assert level_key(program, 5) == "other"

    def test_circulation_and_grid_lock_levels(self):
        circulation = parse_time_program("N2_CIRCULATION_PROGRAM", "10235", "FW040", "ttw", HC_A_TTW)
        grid_lock = parse_time_program("N2_EVU_PROGRAM", "10431", "EV002", "tt1", EVU_TT1)
        assert level_key(circulation, 0) == "off"
        assert level_key(circulation, 1) == "on"
        assert level_key(circulation, 2) == "other"
        assert level_key(grid_lock, 0) == "off"
        assert level_key(grid_lock, 1) == "on"
        assert level_key(grid_lock, 7) == "other"
