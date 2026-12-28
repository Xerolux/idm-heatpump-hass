"""The room target follows the circuit mode on every entity that edits it.

Field report #890: a heating circuit in Eco mode showed the normal target on
its thermostat, and a change overwrote the normal target. 0.44.3 fixed the two
climate cards. These tests pin that the neighbouring entities — the web-only
room-setpoint number, the preset selectors and the advisor — make the same
decision for the same mode.
"""

from __future__ import annotations

from dataclasses import replace as dc_replace
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.components.climate import PRESET_COMFORT, PRESET_ECO
from homeassistant.exceptions import HomeAssistantError
from idm_heatpump import (
    IdmWebHeatingCircuit,
    IdmWebHeatingCircuitChoice,
    IdmWebHeatingCircuitRef,
    IdmWebHeatingCircuitValue,
    RegisterDef,
)

from custom_components.idm_heatpump.const import CONNECTION_MODE_WEB_ONLY, CircuitMode, RoomMode
from custom_components.idm_heatpump.library_adapter import _numbers_from_register_map
from custom_components.idm_heatpump.web_control_entities import (
    web_control_heatingcircuit_entities,
)
from custom_components.idm_heatpump.web_data import IdmWebSupplement
from tests.test_advisor_engine import _engine
from tests.test_platforms_climate import _hc_climate, _hc_registers, _make_coordinator, _make_register, _zone_climate


def _value(parameter_id: str, value: float, minimum: float, maximum: float) -> IdmWebHeatingCircuitValue:
    return IdmWebHeatingCircuitValue(
        parameter_id=parameter_id, value=value, min_value=minimum, max_value=maximum, increment="0.5"
    )


def _circuit_a(mode_value: int, *, eco: IdmWebHeatingCircuitValue | None = None) -> IdmWebHeatingCircuit:
    """Circuit A running ``mode_value`` with a normal target of 21.5 °C."""
    return IdmWebHeatingCircuit(
        hc_id="A",
        display_name="A OG",
        mode_value=mode_value,
        mode_parameter_id="HKA01",
        mode_options=(
            IdmWebHeatingCircuitChoice(0, "N2_OFF"),
            IdmWebHeatingCircuitChoice(1, "N2_TIMETABLE"),
            IdmWebHeatingCircuitChoice(2, "N2_NORMAL"),
            IdmWebHeatingCircuitChoice(3, "N2_ECO"),
        ),
        setpoint_normal=_value("HKA04", 21.5, 15.0, 30.0),
        setpoint_eco=eco,
        room_temperature=20.0,
        pump_active=True,
        available_circuits=(IdmWebHeatingCircuitRef("A", "A OG", 1),),
    )


def _web_coordinator(*circuits: IdmWebHeatingCircuit) -> MagicMock:
    coordinator = MagicMock()
    coordinator.web_supplement = IdmWebSupplement(web_variant="nav10", heating_circuits=tuple(circuits))
    coordinator.async_web_set_heatingcircuit_parameter = AsyncMock()
    entry = coordinator.config_entry
    entry.entry_id = "web_entry"
    entry.options = {"connection_mode": CONNECTION_MODE_WEB_ONLY}
    entry.data = {}
    return coordinator


def _setpoint_number(coordinator: MagicMock) -> MagicMock:
    entities = web_control_heatingcircuit_entities(coordinator)
    return next(
        entity for entity in entities if "setpoint" in entity._attr_unique_id and "_a_" in entity._attr_unique_id
    )


class TestWebRoomSetpointNumberFollowsTheMode:
    """The web-only number sits beside the web climate card and must agree with it."""

    async def test_eco_mode_shows_and_writes_the_eco_target(self) -> None:
        coordinator = _web_coordinator(_circuit_a(3, eco=_value("HKA05", 18.0, 10.0, 25.0)))
        number_a = _setpoint_number(coordinator)

        assert number_a.native_value == 18.0
        assert number_a.native_min_value == 10.0
        assert number_a.native_max_value == 25.0

        await number_a.async_set_native_value(19.0)

        coordinator.async_web_set_heatingcircuit_parameter.assert_awaited_once_with(
            "HKA05", 19.0, min_value=10.0, max_value=25.0
        )

    async def test_manual_cooling_offers_no_heating_target_and_writes_nothing(self) -> None:
        coordinator = _web_coordinator(_circuit_a(5))
        number_a = _setpoint_number(coordinator)

        assert number_a.available is False
        assert number_a.native_value is None

        await number_a.async_set_native_value(22.0)

        coordinator.async_web_set_heatingcircuit_parameter.assert_not_awaited()

    async def test_normal_off_and_timed_modes_keep_the_normal_target(self) -> None:
        for mode_value in (2, 0, 1):
            coordinator = _web_coordinator(_circuit_a(mode_value, eco=_value("HKA05", 18.0, 10.0, 25.0)))
            number_a = _setpoint_number(coordinator)

            assert number_a.native_value == 21.5, mode_value
            assert (number_a.native_min_value, number_a.native_max_value) == (15.0, 30.0), mode_value

            await number_a.async_set_native_value(22.0)

            coordinator.async_web_set_heatingcircuit_parameter.assert_awaited_once_with(
                "HKA04", 22.0, min_value=15.0, max_value=30.0
            )

    async def test_an_unknown_mode_offers_no_target(self) -> None:
        number_a = _setpoint_number(_web_coordinator(_circuit_a(255)))

        assert number_a.native_value is None

    def test_a_circuit_without_an_eco_parameter_stays_on_the_normal_target_in_eco(self) -> None:
        """A controller that serves no Eco parameter: the number goes away rather
        than silently editing the normal target of an Eco circuit."""
        number_a = _setpoint_number(_web_coordinator(_circuit_a(3)))

        assert number_a.native_value is None
        assert number_a.available is False


def _mode_select(coordinator: MagicMock) -> MagicMock:
    entities = web_control_heatingcircuit_entities(coordinator)
    return next(entity for entity in entities if "_mode" in entity._attr_unique_id and "_a_" in entity._attr_unique_id)


class TestWebModeSelectNeverOffersNotConfigured:
    """Without a device choicelist the select falls back to the register map's
    modes. "Not configured" (255) is a status that map refuses to write, so it
    must not become selectable on the web path either."""

    def test_a_circuit_without_a_choicelist_offers_the_selectable_modes_only(self) -> None:
        coordinator = _web_coordinator(dc_replace(_circuit_a(2), mode_options=()))

        options = _mode_select(coordinator).options

        assert "not_configured" not in options
        assert {"off", "timed_program", "normal", "eco"} <= set(options)

    async def test_selecting_not_configured_is_refused_before_any_write(self) -> None:
        coordinator = _web_coordinator(dc_replace(_circuit_a(2), mode_options=()))
        select_a = _mode_select(coordinator)

        with pytest.raises(ValueError):
            await select_a.async_select_option("not_configured")

        coordinator.async_web_set_heatingcircuit_parameter.assert_not_awaited()


class TestPresetNeverChangesTheOperatingMode:
    """A preset is a comfort level, not an operating mode.

    Choosing one on a circuit that is off or follows its time program used to
    write ECO/NORMAL, which started the circuit or abandoned the program.
    """

    @pytest.mark.parametrize(
        ("mode", "translation_key"),
        [
            (CircuitMode.OFF, "preset_mode_unavailable_while_off"),
            (CircuitMode.TIMED, "preset_mode_unavailable_on_time_program"),
        ],
    )
    async def test_heating_circuit_refuses_the_preset_and_writes_nothing(
        self, mode: CircuitMode, translation_key: str
    ) -> None:
        climate, coord = _hc_climate({"hc_a_mode": mode})

        with pytest.raises(HomeAssistantError) as info:
            await climate.async_set_preset_mode(PRESET_ECO)

        coord.async_write_register.assert_not_awaited()
        assert info.value.translation_key == translation_key

    @pytest.mark.parametrize(
        ("mode", "translation_key"),
        [
            (RoomMode.OFF, "zone_room_preset_mode_unavailable_while_off"),
            (RoomMode.AUTOMATIC, "zone_room_preset_mode_unavailable_on_time_program"),
        ],
    )
    async def test_zone_room_refuses_the_preset_and_writes_nothing(self, mode: RoomMode, translation_key: str) -> None:
        climate, coord = _zone_climate({"zm1_room2_mode": mode})

        with pytest.raises(HomeAssistantError) as info:
            await climate.async_set_preset_mode(PRESET_COMFORT)

        coord.async_write_register.assert_not_awaited()
        assert info.value.translation_key == translation_key

    async def test_a_manually_heating_circuit_still_accepts_a_preset(self) -> None:
        climate, coord = _hc_climate({"hc_a_mode": CircuitMode.NORMAL})

        await climate.async_set_preset_mode(PRESET_ECO)

        coord.async_write_register.assert_awaited_once_with(climate._mode_reg, CircuitMode.ECO)

    async def test_a_zone_room_in_manual_mode_still_accepts_a_preset(self) -> None:
        climate, coord = _zone_climate({"zm1_room2_mode": RoomMode.NORMAL})

        await climate.async_set_preset_mode(PRESET_COMFORT)

        coord.async_write_register.assert_awaited_once_with(climate._mode_reg, RoomMode.COMFORT)


_T0 = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)


def _hc_climate_with_mode_target(mode: CircuitMode, register: str) -> tuple[Any, MagicMock]:
    """A circuit whose Eco/cooling target register exists but is reported unused by the poll."""
    from custom_components.idm_heatpump.climate import IdmHeatingCircuitClimate

    coord = _make_coordinator(data={"hc_a_mode": mode, register: 20.0})
    coord.unused_registers = {register}
    mode_reg, target_reg, current_reg = _hc_registers("a")
    mode_target = _make_register(register, 1417)
    coord.active_registers = [mode_reg, target_reg, current_reg, mode_target]
    coord.get_register = MagicMock(
        side_effect=lambda name: next((reg for reg in coord.active_registers if reg.name == name), None)
    )
    return IdmHeatingCircuitClimate(coord, "a", mode_reg, target_reg, current_reg), coord


class TestAdvisorTracksHeatingComfortOnlyForCircuitsThatHeat:
    """The room deviation feeds the baseline behind the heating-curve
    recommendation. A circuit that is off or cooling used to contribute its
    room temperature measured against the heating target on every poll."""

    @pytest.mark.parametrize(
        ("mode", "active", "room"),
        [
            (CircuitMode.OFF, 0, 15.0),
            (CircuitMode.MANUAL_COOL, 2, 25.0),
            (CircuitMode.TIMED, 2, 25.0),
            (255, 1, 20.0),
            ("n/a", 1, 20.0),
        ],
    )
    def test_circuits_without_heating_comfort_contribute_no_sample(
        self, mode: CircuitMode | int | str, active: int, room: float
    ) -> None:
        engine, _advisor, analytics, _coordinator = _engine(
            {
                "hc_a_mode": mode,
                "hc_a_active_mode": active,
                "hc_a_room_temp": room,
                "hc_a_room_setpoint_heat_normal": 21.0,
                "hc_a_heating_curve": 0.35,
            }
        )

        engine.observe(_T0)

        assert analytics.metric_today_samples("room_deviation_a", _T0) == 0
        assert engine.comfort_reading()[1] is None

    @pytest.mark.parametrize(
        ("mode", "active", "expected"),
        [
            (CircuitMode.NORMAL, 1, -1.0),
            (CircuitMode.NORMAL, 0, -1.0),
            (CircuitMode.ECO, 1, 2.0),
            (CircuitMode.TIMED, 1, -1.0),
        ],
    )
    def test_heating_circuits_keep_their_sample(self, mode: CircuitMode, active: int, expected: float) -> None:
        engine, _advisor, analytics, _coordinator = _engine(
            {
                "hc_a_mode": mode,
                "hc_a_active_mode": active,
                "hc_a_room_temp": 20.0,
                "hc_a_room_setpoint_heat_normal": 21.0,
                "hc_a_room_setpoint_heat_eco": 18.0,
                "hc_a_heating_curve": 0.35,
            }
        )

        with patch.object(analytics, "observe_metric", wraps=analytics.observe_metric) as recorded:
            engine.observe(_T0)

        deviations = [call.args[1] for call in recorded.call_args_list if call.args[0] == "room_deviation_a"]
        assert deviations == [pytest.approx(expected)]
        assert engine.comfort_reading()[1] is not None


class TestRefusedTargetWriteNamesTheUnusableRegister:
    """The refusal used to name the mode register in every case, although the
    register the selected mode cannot offer is the Eco or cooling target."""

    @pytest.mark.parametrize(
        ("mode", "register"),
        [
            (CircuitMode.ECO, "hc_a_room_setpoint_heat_eco"),
            (CircuitMode.MANUAL_COOL, "hc_a_room_setpoint_cool_normal"),
        ],
    )
    async def test_an_unusable_mode_target_is_named(self, mode: CircuitMode, register: str) -> None:
        climate, coord = _hc_climate_with_mode_target(mode, register)

        with pytest.raises(HomeAssistantError) as info:
            await climate.async_set_temperature(temperature=19)

        coord.async_write_register.assert_not_awaited()
        assert info.value.translation_placeholders == {"register": register}

    async def test_an_unknown_mode_still_names_the_mode_register(self) -> None:
        climate, coord = _hc_climate({"hc_a_mode": 255})

        with pytest.raises(HomeAssistantError) as info:
            await climate.async_set_temperature(temperature=19)

        coord.async_write_register.assert_not_awaited()
        assert info.value.translation_placeholders == {"register": "hc_a_mode"}

    async def test_a_mode_target_missing_from_the_register_map_is_named(self) -> None:
        """Eco is selected, but the register map of this heat pump has no Eco target."""
        climate, coord = _hc_climate({"hc_a_mode": CircuitMode.ECO})

        with pytest.raises(HomeAssistantError) as info:
            await climate.async_set_temperature(temperature=19)

        coord.async_write_register.assert_not_awaited()
        assert info.value.translation_placeholders == {"register": "hc_a_room_setpoint_heat_eco"}

    async def test_a_cooling_target_missing_from_the_register_map_is_named(self) -> None:
        """Manual cooling is selected, but the register map has no cooling target."""
        climate, coord = _hc_climate({"hc_a_mode": CircuitMode.MANUAL_COOL})

        with pytest.raises(HomeAssistantError) as info:
            await climate.async_set_temperature(temperature=19)

        coord.async_write_register.assert_not_awaited()
        assert info.value.translation_placeholders == {"register": "hc_a_room_setpoint_cool_normal"}

    def test_a_zone_room_has_no_mode_specific_target(self) -> None:
        climate, _coord = _zone_climate({"zm1_room2_mode": RoomMode.NORMAL})

        assert climate._mode_target_name() is None

    async def test_a_zone_room_writes_its_target_through_the_shared_write_path(self) -> None:
        """A zone room has no heating-circuit profile to guard: its target goes to the shared path."""
        climate, coord = _zone_climate({"zm1_room2_mode": RoomMode.NORMAL})

        await climate.async_set_temperature(temperature=21)

        coord.async_write_register.assert_awaited_once()
        register, value = coord.async_write_register.await_args.args
        assert register.name == "zm1_room2_setpoint"
        assert value == 21


class TestZoneRoomSetpointRangeMatchesTheThermostatCard:
    """The library lists no bounds for a zone module room's setpoint. The
    thermostat card of the same register offers 10..35 °C; the number entity
    fell back to −999..999 for it."""

    @staticmethod
    def _range(register: RegisterDef) -> tuple[float | None, float | None]:
        [number] = _numbers_from_register_map({register.name: register})
        return number["description"].native_min_value, number["description"].native_max_value

    def test_the_zone_room_setpoint_number_offers_the_card_range(self) -> None:
        assert self._range(_make_register("zm1_room1_setpoint", 3001, writable=True)) == (10.0, 35.0)

    def test_declared_bounds_are_kept(self) -> None:
        register = _make_register("zm1_room1_setpoint", 3001, writable=True, min_val=12.0, max_val=28.0)

        assert self._range(register) == (12.0, 28.0)

    def test_other_unbounded_numbers_keep_their_wide_range(self) -> None:
        assert self._range(_make_register("zm1_room1_offset", 3003, writable=True)) == (-999, 999)
