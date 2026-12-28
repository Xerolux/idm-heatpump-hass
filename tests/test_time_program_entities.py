"""Calendar and level-sensor entities of the controller time programs."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock
from zoneinfo import ZoneInfo

import pytest
from homeassistant.components.calendar import CalendarEvent
from homeassistant.helpers import translation
from homeassistant.util import dt as dt_util
from idm_heatpump import (
    IdmWebSettingItem,
    IdmWebSettingPage,
    IdmWebSettingParameter,
    IdmWebSettingsTree,
)

from custom_components.idm_heatpump.calendar import IdmTimeProgramCalendar
from custom_components.idm_heatpump.calendar import async_setup_entry as calendar_setup
from custom_components.idm_heatpump.coordinator import IdmCoordinator
from custom_components.idm_heatpump.sensor import IdmTimeProgramLevelSensor, register_time_program_level_sensor_factory
from custom_components.idm_heatpump.time_programs import parse_time_program
from custom_components.idm_heatpump.web_time_programs import TimeProgramObserver

BERLIN = ZoneInfo("Europe/Berlin")
# A Monday.
T0 = datetime(2026, 3, 2, 12, 0, tzinfo=UTC)

# Measured on the owner's Navigator 10 (read-only captures, 2026-12-26).
HC_A_PROGRAM_DAY = "000000000000111111111111111111111111111111110000"
HC_A_TTW = ",".join([HC_A_PROGRAM_DAY] * 7)
HOT_WATER_DAY = "000000000000001100000000001100000000110000000000"
HOT_WATER_TTW = ",".join([HOT_WATER_DAY] * 7)
CIRCULATION_DAY = "000000000000" + "1" * 36
CIRCULATION_TTW = ",".join([CIRCULATION_DAY] * 7)
EVU_TT1 = "000000000000000000000000000000000000000000000000"

PARAMS: dict[str, IdmWebSettingParameter] = {
    "6952": IdmWebSettingParameter(
        setting_id="6952", name="N2_HC_A_PROGRAM", param="HKA06", type="ttw", value=HC_A_TTW
    ),
    "9997": IdmWebSettingParameter(
        setting_id="9997", name="N2_HOTWATER_PROGRAM", param="FW025", type="ttw", value=HOT_WATER_TTW
    ),
    "10235": IdmWebSettingParameter(
        setting_id="10235", name="N2_CIRCULATION_PROGRAM", param="FW040", type="ttw", value=CIRCULATION_TTW
    ),
    "10431": IdmWebSettingParameter(
        setting_id="10431", name="N2_EVU_PROGRAM", param="EV002", type="tt1", value=EVU_TT1
    ),
}


def _tree() -> IdmWebSettingsTree:
    hc_page = IdmWebSettingPage(
        "6742", "N2_HEATING_CIRCUIT_A", (IdmWebSettingItem("6952", "N2_HC_A_PROGRAM", "hparam", 6),)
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
        "10424", "N2_SMART_GRID", (IdmWebSettingItem("10431", "N2_EVU_PROGRAM", "hparam", 3),)
    )
    return IdmWebSettingsTree(pages=(hc_page, dhw_page, grid_page))


async def _observer(*, labels: dict[str, str] | None = None) -> TimeProgramObserver:
    coordinator = MagicMock(spec=IdmCoordinator)
    coordinator.async_web_settings_tree = AsyncMock(return_value=_tree())
    coordinator.async_web_setting_parameter = AsyncMock(side_effect=lambda setting_id: PARAMS[setting_id])
    # The entities are CoordinatorEntities; keep their availability honest
    # (the spec mock does not carry the instance attribute on its own).
    coordinator.last_update_success = True
    hass = MagicMock()
    hass.config.language = "en"
    translation.async_get_translations.return_value = labels or {}
    entry = MagicMock()
    entry.entry_id = "tp_entry"
    observer = TimeProgramObserver(hass, entry, coordinator)
    assert await observer.async_refresh(T0) is True
    return observer


@pytest.fixture
def _default_zone():
    previous = dt_util.DEFAULT_TIME_ZONE
    dt_util.DEFAULT_TIME_ZONE = BERLIN
    try:
        yield BERLIN
    finally:
        dt_util.DEFAULT_TIME_ZONE = previous


def _freeze_now(monkeypatch, hour: int, minute: int = 0) -> None:
    local_now = datetime(2026, 3, 2, hour, minute, tzinfo=BERLIN)

    def _now(time_zone=None):
        return local_now.astimezone(time_zone) if time_zone else local_now

    monkeypatch.setattr(dt_util, "now", _now)


class TestCalendarEntity:
    async def test_event_at_a_boundary_falls_back_to_the_level_key(self, _default_zone, monkeypatch):
        observer = await _observer()
        entity = IdmTimeProgramCalendar(observer, "N2_HC_A_PROGRAM")

        _freeze_now(monkeypatch, 7)
        event = entity.event
        assert isinstance(event, CalendarEvent)
        assert event.summary == "normal"
        assert event.description == "N2_HC_A_PROGRAM (HKA06) · normal"
        assert event.start == datetime(2026, 3, 2, 6, 0, tzinfo=BERLIN)
        assert event.end == datetime(2026, 3, 2, 22, 0, tzinfo=BERLIN)

        _freeze_now(monkeypatch, 5)
        assert entity.event is not None and entity.event.summary == "reduced"

        _freeze_now(monkeypatch, 23, 30)
        assert entity.event is not None and entity.event.summary == "reduced"

    async def test_event_is_none_without_a_matching_program(self, _default_zone, monkeypatch):
        observer = await _observer()
        entity = IdmTimeProgramCalendar(observer, "N2_HC_Z_PROGRAM")
        _freeze_now(monkeypatch, 7)
        assert entity.event is None
        events = await entity.async_get_events(MagicMock(), T0, T0 + timedelta(hours=1))
        assert events == []

    async def test_unavailable_when_the_program_is_no_longer_found(self, _default_zone):
        # A firmware that renames the program leaves the calendar available=no
        # instead of a silent entity that answers no events.
        observer = await _observer()
        entity = IdmTimeProgramCalendar(observer, "N2_HC_A_PROGRAM")
        assert entity.available is True

        observer.programs = ()
        assert entity.available is False

    async def test_get_events_are_bounded_and_capped(self, _default_zone):
        observer = await _observer()
        entity = IdmTimeProgramCalendar(observer, "N2_HC_A_PROGRAM")
        start = datetime(2026, 3, 2, 0, 0, tzinfo=BERLIN).astimezone(UTC)
        end = datetime(2026, 3, 4, 0, 0, tzinfo=BERLIN).astimezone(UTC)

        events = await entity.async_get_events(MagicMock(), start, end)
        assert len(events) == 6
        assert all(event.end > start and event.start < end for event in events)
        assert events[0].start == datetime(2026, 3, 2, 0, 0, tzinfo=BERLIN)
        assert events[1] == CalendarEvent(
            start=datetime(2026, 3, 2, 6, 0, tzinfo=BERLIN),
            end=datetime(2026, 3, 2, 22, 0, tzinfo=BERLIN),
            summary="normal",
            description="N2_HC_A_PROGRAM (HKA06) · normal",
            uid="hc_a-20260302-12",
        )

        capped = await entity.async_get_events(MagicMock(), start, start + timedelta(days=62))
        huge = await entity.async_get_events(MagicMock(), start, start + timedelta(days=1000))
        assert huge == capped

    async def test_labels_translate_the_summary(self, _default_zone, monkeypatch):
        observer = await _observer(labels={"entity.sensor.web_time_program_level_hot_water.state.charging": "Laden"})
        entity = IdmTimeProgramCalendar(observer, "N2_HOTWATER_PROGRAM")

        _freeze_now(monkeypatch, 7, 15)
        event = entity.event
        assert event is not None
        assert event.summary == "Laden"
        assert event.description == "N2_HOTWATER_PROGRAM (FW025) · charging"

    async def test_without_labels_the_level_key_is_the_summary(self, _default_zone, monkeypatch):
        observer = await _observer()
        entity = IdmTimeProgramCalendar(observer, "N2_HOTWATER_PROGRAM")
        _freeze_now(monkeypatch, 7, 15)
        assert entity.event is not None
        assert entity.event.summary == "charging"

    async def test_added_to_hass_re_renders_on_a_refresh_and_unsubscribes_on_removal(self, _default_zone):
        observer = await _observer()
        entity = IdmTimeProgramCalendar(observer, "N2_HC_A_PROGRAM")
        entity.hass = MagicMock()
        writes: list[str] = []
        entity.async_write_ha_state = lambda: writes.append("write")

        # Subscribing on add: the next successful observer refresh re-renders.
        await entity.async_added_to_hass()
        assert await observer.async_refresh(T0 + timedelta(minutes=10, seconds=1)) is True
        assert writes == ["write"]

        # After removal the subscription is gone; a refresh writes nothing.
        await entity.async_will_remove_from_hass()
        writes.clear()
        assert await observer.async_refresh(T0 + timedelta(minutes=20, seconds=2)) is True
        assert writes == []


class TestCalendarFactory:
    async def test_setup_adds_calendars_for_the_programs_found_so_far(self, _default_zone):
        observer = await _observer()
        entry = MagicMock()
        entry.entry_id = "tp_entry"
        entry.runtime_data.time_program_observer = observer
        add_entities = MagicMock()

        await calendar_setup(MagicMock(), entry, add_entities)

        assert add_entities.call_count == 1
        added = add_entities.call_args[0][0]
        assert sorted(entity._attr_unique_id for entity in added) == [
            "tp_entry_web_time_program_calendar_circulation",
            "tp_entry_web_time_program_calendar_grid_lock",
            "tp_entry_web_time_program_calendar_hc_a",
            "tp_entry_web_time_program_calendar_hot_water",
        ]

    async def test_a_later_refresh_adds_new_programs_exactly_once(self, _default_zone):
        coordinator = MagicMock(spec=IdmCoordinator)
        coordinator.async_web_settings_tree = AsyncMock(return_value=_tree())
        coordinator.async_web_setting_parameter = AsyncMock(side_effect=lambda setting_id: PARAMS[setting_id])
        observer = TimeProgramObserver(MagicMock(), MagicMock(), coordinator)
        entry = MagicMock()
        entry.entry_id = "tp_entry"
        entry.runtime_data.time_program_observer = observer
        add_entities = MagicMock()

        await calendar_setup(MagicMock(), entry, add_entities)
        add_entities.assert_not_called()

        # The first successful refresh finds the programs; the factory runs.
        assert await observer.async_refresh(T0) is True
        assert add_entities.call_count == 1
        added = add_entities.call_args[0][0]
        assert len(added) == 4

        # A second refresh with the same programs adds nothing.
        assert await observer.async_refresh(T0 + timedelta(minutes=10, seconds=1)) is True
        assert add_entities.call_count == 1

    async def test_setup_without_an_observer_adds_nothing(self, _default_zone):
        entry = MagicMock()
        entry.runtime_data.time_program_observer = None
        add_entities = MagicMock()

        await calendar_setup(MagicMock(), entry, add_entities)

        add_entities.assert_not_called()


class TestLateLevelSensorFactory:
    """The level sensors join through a deferred factory on the observer.

    At platform setup the observer has usually read nothing (its first read
    runs on the first per-minute tick), so the sensor platform registers a
    factory and the entities appear after the first successful refresh.
    """

    def _empty_observer(self) -> tuple[TimeProgramObserver, MagicMock]:
        coordinator = MagicMock(spec=IdmCoordinator)
        coordinator.async_web_settings_tree = AsyncMock(return_value=_tree())
        coordinator.async_web_setting_parameter = AsyncMock(side_effect=lambda setting_id: PARAMS[setting_id])
        hass = MagicMock()
        hass.config.language = "en"
        translation.async_get_translations.return_value = {}
        entry = MagicMock()
        entry.entry_id = "tp_entry"
        entry.options = {"web_time_programs": True}
        observer = TimeProgramObserver(hass, entry, coordinator)
        entry.runtime_data.time_program_observer = observer
        return observer, entry

    async def test_level_sensors_appear_after_the_first_successful_refresh(self, _default_zone):
        observer, entry = self._empty_observer()
        add_entities = MagicMock()

        register_time_program_level_sensor_factory(entry, MagicMock(), add_entities)
        # Nothing has been read yet: the setup batch is empty.
        add_entities.assert_not_called()

        assert await observer.async_refresh(T0) is True
        add_entities.assert_called_once()
        added = add_entities.call_args[0][0]
        assert {entity._attr_unique_id for entity in added} == {
            "tp_entry_web_time_program_level_hc_a",
            "tp_entry_web_time_program_level_hot_water",
            "tp_entry_web_time_program_level_circulation",
            "tp_entry_web_time_program_level_grid_lock",
        }

        # A later refresh with the same programs adds nothing new.
        assert await observer.async_refresh(T0 + timedelta(minutes=10, seconds=1)) is True
        add_entities.assert_called_once()

    async def test_the_factory_registers_nothing_without_the_option(self):
        observer, entry = self._empty_observer()
        entry.options = {}
        register_time_program_level_sensor_factory(entry, MagicMock(), MagicMock())

        assert await observer.async_refresh(T0) is True
        assert observer.programs  # the read succeeded …
        # … but no factory was registered, so nothing was added.

    async def test_a_freshly_registered_factory_only_adds_unknown_programs(self, _default_zone):
        observer, entry = self._empty_observer()
        assert await observer.async_refresh(T0) is True
        add_entities = MagicMock()

        register_time_program_level_sensor_factory(entry, MagicMock(), add_entities)

        added = add_entities.call_args[0][0]
        assert len(added) == 4


def _factory_sensors(observer: TimeProgramObserver, entry: MagicMock) -> list[IdmTimeProgramLevelSensor]:
    """Register the level-sensor factory and return the entities it added."""
    add_entities = MagicMock()
    register_time_program_level_sensor_factory(entry, MagicMock(), add_entities)
    if not add_entities.call_args:
        return []
    return list(add_entities.call_args[0][0])


def _level_entry(observer: TimeProgramObserver) -> MagicMock:
    entry = MagicMock()
    entry.entry_id = "tp_entry"
    entry.options = {"web_time_programs": True}
    entry.runtime_data.time_program_observer = observer
    return entry


class TestLevelSensors:
    async def test_state_options_and_attributes_per_kind(self, _default_zone, monkeypatch):
        observer = await _observer()
        _freeze_now(monkeypatch, 7)

        sensors = _factory_sensors(observer, _level_entry(observer))
        assert {sensor._attr_unique_id for sensor in sensors} == {
            "tp_entry_web_time_program_level_hc_a",
            "tp_entry_web_time_program_level_hot_water",
            "tp_entry_web_time_program_level_circulation",
            "tp_entry_web_time_program_level_grid_lock",
        }
        by_slug = {sensor.extra_state_attributes["program"]: sensor for sensor in sensors}

        heating = by_slug["N2_HC_A_PROGRAM"]
        assert heating._attr_options == ["reduced", "normal", "comfort", "other"]
        assert heating.native_value == "normal"

        hot_water = by_slug["N2_HOTWATER_PROGRAM"]
        assert hot_water._attr_options == ["off", "charging", "boost", "other"]
        assert hot_water.native_value == "charging"

        circulation = by_slug["N2_CIRCULATION_PROGRAM"]
        assert circulation._attr_options == ["off", "on", "other"]
        assert circulation.native_value == "on"

        grid_lock = by_slug["N2_EVU_PROGRAM"]
        assert grid_lock._attr_options == ["off", "on", "other"]
        assert grid_lock.native_value == "off"

        attributes = heating.extra_state_attributes
        assert attributes["level"] == 1
        assert attributes["next_level"] == 0
        assert attributes["next_change"] == datetime(2026, 3, 2, 22, 0, tzinfo=BERLIN).isoformat()
        assert attributes["program"] == "N2_HC_A_PROGRAM"
        assert attributes["param"] == "HKA06"
        assert attributes["weekly"] is True
        assert attributes["slot_minutes"] == 30
        assert attributes["stale"] is False
        assert attributes["last_error"] is None
        assert attributes["source"] == "controller"
        assert attributes["write_actions"] is False

    async def test_a_constant_program_has_no_next_change(self, _default_zone):
        observer = await _observer()
        grid_lock = next(
            sensor
            for sensor in _factory_sensors(observer, _level_entry(observer))
            if sensor._attr_unique_id == "tp_entry_web_time_program_level_grid_lock"
        )
        attributes = grid_lock.extra_state_attributes
        assert attributes["next_change"] is None
        assert attributes["next_level"] is None

    async def test_available_after_the_first_read_and_while_stale(self, _default_zone):
        observer = await _observer()
        sensor = _factory_sensors(observer, _level_entry(observer))[0]
        assert sensor.available is True

        observer.last_success = T0 - timedelta(hours=3)
        assert sensor.available is True
        assert sensor.extra_state_attributes["stale"] is True

    async def test_unavailable_when_the_program_is_no_longer_found(self, _default_zone):
        # A firmware that renames the program must not leave a sensor behind
        # that keeps reporting a level it can no longer read.
        observer = await _observer()
        sensor = _factory_sensors(observer, _level_entry(observer))[0]
        assert sensor.available is True

        observer.programs = ()
        assert sensor.available is False

    async def test_unavailable_before_the_first_read(self, _default_zone):
        observer = TimeProgramObserver(MagicMock(), MagicMock(), MagicMock(spec=IdmCoordinator))
        program = parse_time_program("N2_HC_A_PROGRAM", "6952", "HKA06", "ttw", HC_A_TTW)
        sensor = IdmTimeProgramLevelSensor(MagicMock(), observer, program)
        assert sensor.available is False

        observer.last_success = T0
        observer.programs = (program,)
        assert sensor.available is True

    def test_factory_requires_option_and_observer(self):
        add_entities = MagicMock()
        entry = MagicMock()
        entry.options = {}
        entry.runtime_data.time_program_observer = None
        register_time_program_level_sensor_factory(entry, MagicMock(), add_entities)

        entry.options = {"web_time_programs": True}
        entry.runtime_data.time_program_observer = None
        register_time_program_level_sensor_factory(entry, MagicMock(), add_entities)

        add_entities.assert_not_called()
