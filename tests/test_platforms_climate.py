"""Tests for button, water_heater and climate platforms.

These three platforms are registered in ``PLATFORMS`` (see ``__init__.py``)
but previously had no unit tests at all (0 % coverage). The behaviour is
purely coordinator-driven, so the tests follow the same MagicMock-coordinator
pattern used in ``test_platforms.py``.
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest
from idm_heatpump import DataType, RegisterDef

from custom_components.idm_heatpump.const import (
    CircuitMode,
    HeatPumpStatus,
    RoomMode,
)
from custom_components.idm_heatpump.coordinator import IdmCoordinator

# ---------------------------------------------------------------------------
# Shared helpers (mirror the style of test_platforms.py)
# ---------------------------------------------------------------------------


def _make_register(name="temp", address=100, writable=False, **kwargs):
    return RegisterDef(
        address=address, datatype=kwargs.pop("datatype", DataType.FLOAT), name=name, writable=writable, **kwargs
    )


def _make_coordinator(data=None, last_update_success=True):
    coord = MagicMock()
    coord.data = data if data is not None else {}
    coord.last_update_success = last_update_success
    coord.client = MagicMock()
    coord.client.write_register = AsyncMock()
    coord.config_entry = MagicMock()
    coord.config_entry.entry_id = "test_entry"
    coord.config_entry.title = "IDM"
    coord.async_write_register = AsyncMock()
    coord.async_request_refresh = AsyncMock()
    coord.unused_registers = set()
    # climate.py iterates the coordinator's private register list directly
    coord.active_registers = []
    coord.get_register = MagicMock(return_value=None)
    coord.model_name = "Navigator 2.0 / 10"
    coord.firmware_version = None
    coord.myidm_id = None
    # build_device_info delegates to the coordinator, and
    # set_hierarchy_device_ids has to land where hierarchy_device_ids reads, so
    # the mock gets the real implementations of both.
    coord._device_info_cache = None
    coord.device_info = lambda: IdmCoordinator.device_info(coord)
    coord.hierarchy_device_ids = {}
    coord.set_hierarchy_device_ids = lambda ids, _c=coord: setattr(_c, "hierarchy_device_ids", dict(ids))
    return coord


def _entry(coord):
    entry = MagicMock()
    entry.runtime_data.coordinator = coord
    # These platform tests do not exercise the KNX bridge; a truthy MagicMock
    # here would silently add the KNX resend button and shift the button list.
    entry.runtime_data.knx_bridge = None
    return entry


# ---------------------------------------------------------------------------
# Button platform
# ---------------------------------------------------------------------------


def _shared_acknowledge_register():
    """The Navigator 2.0/10 acknowledge register (holding 1999)."""
    return _make_register("error_acknowledge", 1999, writable=True, datatype=DataType.UCHAR, write_only=True)


class TestButtonAsyncSetupEntry:
    async def test_creates_acknowledge_errors_button(self):
        from custom_components.idm_heatpump.button import IdmAcknowledgeErrorsButton, async_setup_entry

        coord = _make_coordinator()
        coord.get_register = MagicMock(
            side_effect=lambda name: _shared_acknowledge_register() if name == "error_acknowledge" else None
        )
        added = []
        await async_setup_entry(MagicMock(), _entry(coord), lambda e: added.extend(e))

        assert len(added) == 2  # acknowledge button + connection reload button
        assert isinstance(added[0], IdmAcknowledgeErrorsButton)
        assert added[0]._attr_unique_id == "test_entry_acknowledge_errors"

    async def test_no_button_without_model_acknowledge_register(self):
        """A map without a writable acknowledge gets no button at all instead
        of a button writing the undocumented fallback address (issue #319)."""
        from custom_components.idm_heatpump.button import async_setup_entry

        coord = _make_coordinator()
        coord.get_register = MagicMock(return_value=None)
        added = []
        await async_setup_entry(MagicMock(), _entry(coord), lambda e: added.extend(e))

        assert [type(e).__name__ for e in added] == ["IdmConnectionReloadButton"]

    async def test_knx_resend_button_with_bridge(self):
        """The KNX resend button appears only when the bridge is enabled (0.33.0)."""
        from custom_components.idm_heatpump.button import async_setup_entry

        coord = _make_coordinator()
        coord.get_register = MagicMock(return_value=None)
        entry = _entry(coord)
        entry.runtime_data.knx_bridge = MagicMock()
        added = []
        await async_setup_entry(MagicMock(), entry, lambda e: added.extend(e))

        assert [type(e).__name__ for e in added] == ["IdmKnxResendValuesButton", "IdmConnectionReloadButton"]
        resend = added[0]
        assert resend._attr_unique_id == "test_entry_knx_resend_values"


class TestIdmAcknowledgeErrorsButton:
    def test_init_attributes(self):
        from custom_components.idm_heatpump.button import IdmAcknowledgeErrorsButton

        coord = _make_coordinator()
        reg = _shared_acknowledge_register()
        button = IdmAcknowledgeErrorsButton(coord, reg)
        assert button._attr_translation_key == "acknowledge_errors"
        assert button._attr_icon == "mdi:alert-circle-check"
        # Button targets exactly the register the detected model provides.
        assert button._register is reg

    async def test_async_press_writes_one(self):
        from custom_components.idm_heatpump.button import IdmAcknowledgeErrorsButton

        coord = _make_coordinator()
        button = IdmAcknowledgeErrorsButton(coord, _shared_acknowledge_register())
        await button.async_press()
        coord.async_write_register.assert_awaited_once()
        written_reg, written_value = coord.async_write_register.await_args.args
        assert written_reg is button._register
        assert written_value == 1

    async def test_translated_coordinator_error_is_not_replaced(self):
        """The button must not reclassify an already-actionable error (#237)."""
        from homeassistant.exceptions import HomeAssistantError

        cooldown_error = HomeAssistantError(
            translation_domain="idm_heatpump",
            translation_key="write_cooldown_active",
            translation_placeholders={"register": "error_acknowledge", "remaining": "2.3", "cooldown": "5"},
        )
        from custom_components.idm_heatpump.button import IdmAcknowledgeErrorsButton

        coord = _make_coordinator()
        coord.async_write_register = AsyncMock(side_effect=cooldown_error)
        button = IdmAcknowledgeErrorsButton(coord, _shared_acknowledge_register())

        with pytest.raises(HomeAssistantError) as exc_info:
            await button.async_press()

        assert exc_info.value is cooldown_error

    async def test_async_press_raises_translated_error(self):
        from homeassistant.exceptions import HomeAssistantError

        from custom_components.idm_heatpump.button import IdmAcknowledgeErrorsButton

        coord = _make_coordinator()
        coord.async_write_register = AsyncMock(side_effect=Exception("write failed"))
        button = IdmAcknowledgeErrorsButton(coord, _shared_acknowledge_register())

        with pytest.raises(HomeAssistantError) as exc_info:
            await button.async_press()
        # classify_write_error produces a write_* translation key
        assert exc_info.value.translation_key.startswith("write_")
        assert exc_info.value.translation_placeholders == {
            "register": "error_acknowledge",
            "detail": "Exception: write failed",
        }


# ---------------------------------------------------------------------------
# DHW boost buttons
# ---------------------------------------------------------------------------


class _StubBoostManager:
    """Minimal stand-in for DhwBoostManager used by the boost buttons."""

    def __init__(self) -> None:
        self.default_target_temperature = 60
        self.default_timeout_minutes = 60
        self.active = False
        self.state_attributes = {"active": False, "status": "idle"}
        self.start_calls: list[tuple[int, int]] = []
        self.cancel_calls: list[bool] = []
        self.start_error: Exception | None = None
        self.cancel_error: Exception | None = None
        self.shutdown_called = False

    async def async_start(self, *, target_temperature, timeout_minutes):
        self.start_calls.append((target_temperature, timeout_minutes))
        if self.start_error is not None:
            raise self.start_error

    async def async_cancel(self):
        self.cancel_calls.append(True)
        if self.cancel_error is not None:
            raise self.cancel_error

    async def async_shutdown(self):
        self.shutdown_called = True


class TestDhwBoostStartButton:
    def _make(self, manager=None):
        from custom_components.idm_heatpump.button import IdmDhwBoostStartButton

        manager = manager or _StubBoostManager()
        coord = _make_coordinator()
        button = IdmDhwBoostStartButton(coord, manager)
        return button, manager, coord

    def test_uses_translation_key_not_hardcoded_name(self):
        button, _, _ = self._make()
        # H1 fix: name is localized via translation_key, not hardcoded German.
        assert button._attr_translation_key == "dhw_boost_start"
        assert not hasattr(button, "_attr_name") or button._attr_name is None

    def test_unique_id(self):
        button, _, _ = self._make()
        assert button._attr_unique_id == "test_entry_dhw_boost_start"

    async def test_async_press_delegates_with_defaults(self):
        button, manager, _ = self._make()
        await button.async_press()
        assert manager.start_calls == [(60, 60)]

    async def test_async_press_translates_dhw_boost_error(self):
        from homeassistant.exceptions import HomeAssistantError

        from custom_components.idm_heatpump.dhw_boost import DhwBoostError

        button, manager, _ = self._make()
        manager.start_error = DhwBoostError(
            "intern",
            translation_key="dhw_boost_already_active",
        )

        with pytest.raises(HomeAssistantError) as exc_info:
            await button.async_press()

        assert exc_info.value.translation_key == "dhw_boost_already_active"
        assert exc_info.value.translation_domain == "idm_heatpump"

    async def test_removing_start_button_leaves_entry_manager_running(self, monkeypatch):
        from homeassistant.helpers.update_coordinator import CoordinatorEntity

        monkeypatch.setattr(CoordinatorEntity, "async_will_remove_from_hass", AsyncMock(), raising=False)
        button, manager, _coord = self._make()
        await button.async_will_remove_from_hass()
        assert not manager.shutdown_called


class TestDhwBoostCancelButton:
    def _make(self, manager=None):
        from custom_components.idm_heatpump.button import IdmDhwBoostCancelButton

        manager = manager or _StubBoostManager()
        coord = _make_coordinator()
        button = IdmDhwBoostCancelButton(coord, manager)
        return button, manager, coord

    def test_uses_translation_key(self):
        button, _, _ = self._make()
        assert button._attr_translation_key == "dhw_boost_cancel"
        assert not hasattr(button, "_attr_name") or button._attr_name is None

    def test_unique_id(self):
        button, _, _ = self._make()
        assert button._attr_unique_id == "test_entry_dhw_boost_cancel"

    def test_available_follows_manager_active(self):
        _button, manager, _ = self._make()
        manager.active = False
        # Coordinator reports success and data is present; only manager.active
        # gates availability for the cancel button.
        button2, manager2, coord2 = self._make()
        coord2.data = {"dhw_temp_top": 50.0, "dhw_setpoint": 55.0}
        coord2.unused_registers = set()
        manager2.active = True
        assert button2.available is True

    async def test_async_press_delegates_cancel(self):
        button, manager, _ = self._make()
        await button.async_press()
        assert manager.cancel_calls == [True]

    async def test_async_press_translates_dhw_boost_error(self):
        from homeassistant.exceptions import HomeAssistantError

        from custom_components.idm_heatpump.dhw_boost import DhwBoostError

        button, manager, _ = self._make()
        manager.cancel_error = DhwBoostError(
            "intern",
            translation_key="dhw_boost_restore_failed",
        )

        with pytest.raises(HomeAssistantError) as exc_info:
            await button.async_press()

        assert exc_info.value.translation_key == "dhw_boost_restore_failed"


# ---------------------------------------------------------------------------
# Water heater platform
# ---------------------------------------------------------------------------


class TestWaterHeaterAsyncSetupEntry:
    async def test_creates_entity_when_dhw_registers_present(self):
        from custom_components.idm_heatpump.water_heater import IdmWaterHeater, async_setup_entry

        coord = _make_coordinator()
        current = _make_register("dhw_temp_top", 100)
        target = _make_register("dhw_setpoint", 200)
        coord.get_register = MagicMock(side_effect=lambda name: {"dhw_temp_top": current, "dhw_setpoint": target}[name])

        added = []
        await async_setup_entry(MagicMock(), _entry(coord), lambda e: added.extend(e))
        assert len(added) == 1
        assert isinstance(added[0], IdmWaterHeater)

    async def test_no_entity_when_registers_missing(self):
        from custom_components.idm_heatpump.water_heater import async_setup_entry

        coord = _make_coordinator()
        coord.get_register = MagicMock(return_value=None)

        added = []
        await async_setup_entry(MagicMock(), _entry(coord), lambda e: added.extend(e))
        assert added == []


class TestIdmWaterHeater:
    def _make(self, data=None, current=None, target=None):
        from custom_components.idm_heatpump.water_heater import IdmWaterHeater

        coord = _make_coordinator(data=data)
        current = current or _make_register("dhw_temp_top", 100)
        target = target or _make_register(
            "dhw_setpoint",
            200,
            writable=True,
            datatype=DataType.UCHAR,
        )
        return IdmWaterHeater(coord, current, target), coord

    def test_unique_id(self):
        wh, _ = self._make()
        assert wh._attr_unique_id == "test_entry_water_heater"

    def test_current_temperature(self):
        wh, _ = self._make(data={"dhw_temp_top": 52.5})
        assert wh.native_current_temperature == 52.5

    def test_current_temperature_none_when_missing(self):
        wh, _ = self._make(data={})
        assert wh.native_current_temperature is None

    def test_current_temperature_none_when_data_none(self):
        wh, _ = self._make(data=None)
        assert wh.native_current_temperature is None

    def test_current_temperature_none_when_register_is_unused(self):
        """An unused storage sensor must not be published as a temperature."""
        wh, coord = self._make(data={"dhw_temp_top": -1})
        coord.unused_registers = {"dhw_temp_top"}
        assert wh.native_current_temperature is None

    def test_current_temperature_none_when_value_is_not_finite(self):
        """NaN reached the water heater card as a literal 'nan' reading."""
        wh, _ = self._make(data={"dhw_temp_top": float("nan")})
        assert wh.native_current_temperature is None

    def test_target_temperature_none_when_register_is_unused(self):
        wh, coord = self._make(data={"dhw_setpoint": 65535})
        coord.unused_registers = {"dhw_setpoint"}
        assert wh.native_target_temperature is None

    def test_target_temperature(self):
        wh, _ = self._make(data={"dhw_setpoint": 55.0})
        assert wh.native_target_temperature == 55.0

    def test_min_max_temp_from_register_bounds(self):
        target = _make_register("dhw_setpoint", 200, min_val=45.0, max_val=65.0)
        wh, _ = self._make(target=target)
        assert wh.min_temp == 45.0
        assert wh.max_temp == 65.0

    def test_min_max_temp_defaults_without_register_bounds(self):
        wh, _ = self._make()
        assert wh.min_temp == 30.0
        assert wh.max_temp == 65.0

    def test_target_temperature_step_uses_register_datatype(self):
        wh, _ = self._make()
        assert wh._attr_target_temperature_step == 1.0

    async def test_async_set_temperature_routes_through_coordinator(self):
        wh, coord = self._make(data={"dhw_setpoint": 50.0})
        await wh.async_set_temperature(temperature=55.0)
        # Writes go through the centralized coordinator path (alias handling,
        # repair issue, background refresh) rather than the raw client.
        coord.async_write_register.assert_awaited_once_with(wh._target_reg, 55.0)
        coord.client.write_register.assert_not_awaited()

    async def test_async_set_temperature_noop_without_temperature(self):
        wh, coord = self._make(data={"dhw_setpoint": 50.0})
        await wh.async_set_temperature()  # no temperature kwarg
        coord.async_write_register.assert_not_awaited()

    async def test_async_set_temperature_propagates_write_error(self):
        from homeassistant.exceptions import HomeAssistantError

        wh, coord = self._make(data={"dhw_setpoint": 50.0})
        coord.async_write_register = AsyncMock(side_effect=RuntimeError("boom"))
        # Writable platforms wrap communication failures as translated HomeAssistantError.
        with pytest.raises(HomeAssistantError):
            await wh.async_set_temperature(temperature=55.0)

    def test_available_false_when_coordinator_update_failed(self):
        wh, coord = self._make(data={"dhw_temp_top": 50.0, "dhw_setpoint": 55.0})
        coord.last_update_success = False
        assert wh.available is False

    def test_available_false_when_data_missing(self):
        wh, _ = self._make(data={})
        assert wh.available is False

    def test_available_false_when_dhw_register_unused(self):
        """H2 fix: entity must hide when DHW registers report unused sentinels."""
        wh, coord = self._make(data={"dhw_temp_top": -1.0, "dhw_setpoint": -1.0})
        coord.unused_registers = {"dhw_temp_top", "dhw_setpoint"}
        assert wh.available is False

    def test_available_true_when_registers_present_and_used(self):
        wh, coord = self._make(data={"dhw_temp_top": 50.0, "dhw_setpoint": 55.0})
        coord.unused_registers = set()
        assert wh.available is True

    def test_available_false_when_only_one_register_unused(self):
        wh, coord = self._make(data={"dhw_temp_top": 50.0, "dhw_setpoint": -1.0})
        coord.unused_registers = {"dhw_setpoint"}
        assert wh.available is False


# ---------------------------------------------------------------------------
# Climate platform
# ---------------------------------------------------------------------------


def _hc_registers(circuit="a"):
    """Build the register triple the climate platform needs for one heating circuit."""
    mode = _make_register(f"hc_{circuit}_mode", 1405, writable=True, datatype=DataType.UCHAR)
    target = _make_register(f"hc_{circuit}_room_setpoint_heat_normal", 1406)
    current = _make_register(f"hc_{circuit}_room_temp", 1402)
    return mode, target, current


class TestClimateAsyncSetupEntry:
    async def test_creates_heating_circuit_climates(self):
        from custom_components.idm_heatpump.climate import IdmHeatingCircuitClimate, async_setup_entry

        coord = _make_coordinator()
        mode, target, current = _hc_registers("a")
        mode_b, target_b, current_b = _hc_registers("b")
        coord.active_registers = [mode, target, current, mode_b, target_b, current_b]

        def _get(name):
            for reg in coord.active_registers:
                if reg.name == name:
                    return reg
            return None

        coord.get_register = MagicMock(side_effect=_get)

        added = []
        await async_setup_entry(MagicMock(), _entry(coord), lambda e: added.extend(e))
        assert len(added) == 2
        assert all(isinstance(e, IdmHeatingCircuitClimate) for e in added)
        circuits = {e._circuit for e in added}
        assert circuits == {"A", "B"}

    async def test_skips_circuit_without_mode_or_target(self):
        from custom_components.idm_heatpump.climate import async_setup_entry

        coord = _make_coordinator()
        mode, target, current = _hc_registers("a")
        # circuit b has only a current_temp register — no mode/target pair
        only_current_b = _make_register("hc_b_room_temp", 1422)
        coord.active_registers = [mode, target, current, only_current_b]
        coord.get_register = MagicMock(
            side_effect=lambda name: next((r for r in coord.active_registers if r.name == name), None)
        )

        added = []
        await async_setup_entry(MagicMock(), _entry(coord), lambda e: added.extend(e))
        assert len(added) == 1
        assert added[0]._circuit == "A"

    async def test_creates_zone_room_climates(self):
        from custom_components.idm_heatpump.climate import IdmZoneRoomClimate, async_setup_entry

        coord = _make_coordinator()
        z1_mode = _make_register("zm1_room1_mode", 3000, datatype=DataType.UCHAR, writable=True)
        z1_target = _make_register("zm1_room1_setpoint", 3001)
        z1_current = _make_register("zm1_room1_temp", 3002)
        coord.active_registers = [z1_mode, z1_target, z1_current]
        coord.get_register = MagicMock(
            side_effect=lambda name: next((r for r in coord.active_registers if r.name == name), None)
        )

        added = []
        await async_setup_entry(MagicMock(), _entry(coord), lambda e: added.extend(e))
        assert len(added) == 1
        assert isinstance(added[0], IdmZoneRoomClimate)
        assert added[0]._zone == 1
        assert added[0]._room == 1

    async def test_no_entities_without_matching_registers(self):
        from custom_components.idm_heatpump.climate import async_setup_entry

        coord = _make_coordinator()
        coord.active_registers = [_make_register("outdoor_temp", 1000)]
        coord.get_register = MagicMock(return_value=None)

        added = []
        await async_setup_entry(MagicMock(), _entry(coord), lambda e: added.extend(e))
        assert added == []


class TestIdmHeatingCircuitClimate:
    def _make(self, data=None):
        from custom_components.idm_heatpump.climate import IdmHeatingCircuitClimate

        coord = _make_coordinator(data=data)
        mode, target, current = _hc_registers("a")
        return IdmHeatingCircuitClimate(coord, "a", mode, target, current), coord

    def test_unique_id_and_translation(self):
        climate, _ = self._make()
        assert climate._attr_unique_id == "test_entry_climate_hc_a"
        assert climate._attr_translation_key == "heating_circuit"
        assert climate._attr_translation_placeholders == {"circuit": "A"}
        assert climate._attr_target_temperature_step == 0.5

    def test_hvac_modes_advertised(self):
        from homeassistant.components.climate import HVACMode

        climate, _ = self._make()
        assert set(climate._attr_hvac_modes) == {HVACMode.OFF, HVACMode.AUTO, HVACMode.HEAT, HVACMode.COOL}

    def test_hvac_mode_mapping(self):
        from homeassistant.components.climate import HVACMode

        for raw, expected in [
            (CircuitMode.OFF, HVACMode.OFF),
            (CircuitMode.TIMED, HVACMode.AUTO),
            (CircuitMode.NORMAL, HVACMode.HEAT),
            (CircuitMode.ECO, HVACMode.HEAT),
            (CircuitMode.MANUAL_HEAT, HVACMode.HEAT),
            (CircuitMode.MANUAL_COOL, HVACMode.COOL),
        ]:
            climate, _ = self._make(data={"hc_a_mode": raw})
            assert climate.hvac_mode == expected, f"raw={raw}"

    def test_hvac_mode_none_without_data(self):
        climate, _ = self._make(data=None)
        assert climate.hvac_mode is None

    def test_preset_mapping(self):
        from homeassistant.components.climate import PRESET_ECO, PRESET_NONE

        for raw, expected in [
            (CircuitMode.ECO, PRESET_ECO),
            (CircuitMode.NORMAL, PRESET_NONE),
            (CircuitMode.MANUAL_HEAT, PRESET_NONE),
        ]:
            climate, _ = self._make(data={"hc_a_mode": raw})
            assert climate.preset_mode == expected, f"raw={raw}"

    def test_preset_none_for_unknown_mode(self):
        climate, _ = self._make(data={"hc_a_mode": CircuitMode.TIMED})
        assert climate.preset_mode is None

    def test_hvac_action_off_when_circuit_off(self):
        from homeassistant.components.climate import HVACAction

        climate, _ = self._make(data={"hc_a_mode": CircuitMode.OFF})
        assert climate.hvac_action == HVACAction.OFF

    def test_hvac_action_reflects_heatpump_status(self):
        """The hvac_action follows the heatpump operating-mode register."""
        from homeassistant.components.climate import HVACAction

        # HEATING bit set
        climate, _ = self._make(
            data={"hc_a_mode": CircuitMode.NORMAL, "hp_operating_mode": int(HeatPumpStatus.HEATING)}
        )
        assert climate.hvac_action == HVACAction.HEATING

        # COOLING bit set
        climate, _ = self._make(
            data={"hc_a_mode": CircuitMode.NORMAL, "hp_operating_mode": int(HeatPumpStatus.COOLING)}
        )
        assert climate.hvac_action == HVACAction.COOLING

    def test_hvac_action_idle_when_no_status(self):
        from homeassistant.components.climate import HVACAction

        climate, _ = self._make(data={"hc_a_mode": CircuitMode.NORMAL})
        assert climate.hvac_action == HVACAction.IDLE

    async def test_async_set_hvac_mode_routes_through_coordinator(self):
        from homeassistant.components.climate import HVACMode

        climate, coord = self._make(data={"hc_a_mode": CircuitMode.NORMAL})
        await climate.async_set_hvac_mode(HVACMode.COOL)
        coord.async_write_register.assert_awaited_once_with(climate._mode_reg, CircuitMode.MANUAL_COOL)
        coord.client.write_register.assert_not_awaited()

    async def test_async_set_hvac_mode_heat_maps_to_normal(self):
        from homeassistant.components.climate import HVACMode

        climate, coord = self._make(data={"hc_a_mode": CircuitMode.OFF})
        await climate.async_set_hvac_mode(HVACMode.HEAT)
        coord.async_write_register.assert_awaited_once_with(climate._mode_reg, CircuitMode.NORMAL)

    async def test_async_set_preset_mode_routes_through_coordinator(self):
        from homeassistant.components.climate import PRESET_ECO, PRESET_NONE

        climate, coord = self._make(data={"hc_a_mode": CircuitMode.NORMAL})

        await climate.async_set_preset_mode(PRESET_ECO)
        coord.async_write_register.assert_awaited_with(climate._mode_reg, CircuitMode.ECO)

        await climate.async_set_preset_mode(PRESET_NONE)
        coord.async_write_register.assert_awaited_with(climate._mode_reg, CircuitMode.NORMAL)

    async def test_write_failure_propagates_from_coordinator(self):
        from homeassistant.components.climate import HVACMode
        from homeassistant.exceptions import HomeAssistantError

        climate, coord = self._make(data={"hc_a_mode": CircuitMode.NORMAL})
        coord.async_write_register = AsyncMock(side_effect=RuntimeError("link down"))
        # Climate wraps failures with translated HomeAssistantError (same as IdmEntity).
        with pytest.raises(HomeAssistantError):
            await climate.async_set_hvac_mode(HVACMode.AUTO)

    async def test_async_set_temperature_routes_through_coordinator(self):
        climate, coord = self._make(data={"hc_a_room_setpoint_heat_normal": 21.0})
        await climate.async_set_temperature(temperature=22.5)
        coord.async_write_register.assert_awaited_once_with(climate._target_reg, 22.5)
        coord.client.write_register.assert_not_awaited()

    async def test_async_set_temperature_noop_without_temp(self):
        climate, coord = self._make(data={"hc_a_room_setpoint_heat_normal": 21.0})
        await climate.async_set_temperature()
        coord.async_write_register.assert_not_awaited()


class TestIdmZoneRoomClimate:
    def _make(self, data=None):
        from custom_components.idm_heatpump.climate import IdmZoneRoomClimate

        coord = _make_coordinator(data=data)
        mode = _make_register("zm1_room2_mode", 3000, datatype=DataType.UCHAR, writable=True)
        target = _make_register("zm1_room2_setpoint", 3001)
        current = _make_register("zm1_room2_temp", 3002)
        return IdmZoneRoomClimate(coord, 1, 2, mode, target, current), coord

    def test_unique_id_and_translation(self):
        climate, _ = self._make()
        assert climate._attr_unique_id == "test_entry_climate_zm1_room2"
        assert climate._attr_translation_key == "zone_room"
        assert climate._attr_translation_placeholders == {"zone": "1", "room": "2"}
        assert climate._attr_target_temperature_step == 0.5

    def test_hvac_mode_mapping(self):
        from homeassistant.components.climate import HVACMode

        for raw, expected in [
            (RoomMode.OFF, HVACMode.OFF),
            (RoomMode.AUTOMATIC, HVACMode.AUTO),
            (RoomMode.NORMAL, HVACMode.HEAT),
            (RoomMode.ECO, HVACMode.HEAT),
            (RoomMode.COMFORT, HVACMode.HEAT),
        ]:
            climate, _ = self._make(data={"zm1_room2_mode": raw})
            assert climate.hvac_mode == expected, f"raw={raw}"

    def test_preset_mapping(self):
        from homeassistant.components.climate import PRESET_COMFORT, PRESET_ECO, PRESET_NONE

        for raw, expected in [
            (RoomMode.ECO, PRESET_ECO),
            (RoomMode.COMFORT, PRESET_COMFORT),
            (RoomMode.NORMAL, PRESET_NONE),
        ]:
            climate, _ = self._make(data={"zm1_room2_mode": raw})
            assert climate.preset_mode == expected, f"raw={raw}"

    def test_hvac_action_heating_when_target_above_current(self):
        from homeassistant.components.climate import HVACAction

        climate, _ = self._make(
            data={
                "zm1_room2_mode": RoomMode.NORMAL,
                "zm1_room2_setpoint": 22.0,
                "zm1_room2_temp": 19.0,
            }
        )
        assert climate.hvac_action == HVACAction.HEATING

    def test_hvac_action_idle_when_target_close_to_current(self):
        from homeassistant.components.climate import HVACAction

        climate, _ = self._make(
            data={
                "zm1_room2_mode": RoomMode.NORMAL,
                "zm1_room2_setpoint": 20.0,
                "zm1_room2_temp": 19.9,  # within 0.2 tolerance
            }
        )
        assert climate.hvac_action == HVACAction.IDLE

    def test_hvac_action_off_when_room_off(self):
        from homeassistant.components.climate import HVACAction

        climate, _ = self._make(data={"zm1_room2_mode": RoomMode.OFF})
        assert climate.hvac_action == HVACAction.OFF

    async def test_async_set_hvac_mode_routes_through_coordinator(self):
        from homeassistant.components.climate import HVACMode

        climate, coord = self._make(data={"zm1_room2_mode": RoomMode.NORMAL})
        await climate.async_set_hvac_mode(HVACMode.OFF)
        coord.async_write_register.assert_awaited_once_with(climate._mode_reg, RoomMode.OFF)
        coord.client.write_register.assert_not_awaited()

    async def test_async_set_preset_mode_routes_through_coordinator(self):
        from homeassistant.components.climate import PRESET_COMFORT, PRESET_ECO

        climate, coord = self._make(data={"zm1_room2_mode": RoomMode.NORMAL})
        await climate.async_set_preset_mode(PRESET_COMFORT)
        coord.async_write_register.assert_awaited_with(climate._mode_reg, RoomMode.COMFORT)
        await climate.async_set_preset_mode(PRESET_ECO)
        coord.async_write_register.assert_awaited_with(climate._mode_reg, RoomMode.ECO)


class TestClimateSharedBehaviour:
    """Availability, write errors and the state paths shared by both climates."""

    def _hc(self, data=None, **coord_kwargs):
        from custom_components.idm_heatpump.climate import IdmHeatingCircuitClimate

        coord = _make_coordinator(data=data, **coord_kwargs)
        mode, target, current = _hc_registers("a")
        return IdmHeatingCircuitClimate(coord, "a", mode, target, current), coord

    def _zone(self, data=None):
        from custom_components.idm_heatpump.climate import IdmZoneRoomClimate

        coord = _make_coordinator(data=data)
        mode = _make_register("zm1_room2_mode", 3000, datatype=DataType.UCHAR, writable=True)
        target = _make_register("zm1_room2_setpoint", 3001)
        current = _make_register("zm1_room2_temp", 3002)
        return IdmZoneRoomClimate(coord, 1, 2, mode, target, current), coord

    def test_availability_needs_both_control_registers(self):
        climate, coord = self._hc(data={"hc_a_mode": CircuitMode.NORMAL})
        assert climate.available is False, "a missing target register must hide the thermostat"

        climate, coord = self._hc(data={"hc_a_mode": CircuitMode.NORMAL, "hc_a_room_setpoint_heat_normal": 21.0})
        assert climate.available is True

        coord.unused_registers = {"hc_a_room_setpoint_heat_normal"}
        assert climate.available is False

    def test_availability_without_data_or_a_failed_poll(self):
        climate, _coord = self._hc(data={})
        assert climate.available is False

        climate, _coord = self._hc(data={"hc_a_mode": 1}, last_update_success=False)
        assert climate.available is False

    def test_device_info_falls_back_to_the_main_device(self):
        climate, coord = self._hc()

        assert climate.device_info["identifiers"] == {("idm_heatpump", coord.config_entry.entry_id)}

    def test_temperatures_are_none_without_data(self):
        climate, _coord = self._hc(data={})

        assert climate.native_current_temperature is None
        assert climate.native_target_temperature is None
        assert climate.hvac_action is None

    def test_hvac_action_follows_this_circuit_not_the_plant(self):
        """A circuit that is idle must not report heating because another is.

        hvac_action read the plant-wide hp_operating_mode, so every circuit
        showed "heating" whenever any circuit was heating — and during a hot
        water charge as well, although no circuit water was moving.
        """
        from homeassistant.components.climate import HVACAction

        climate, _coord = self._hc(
            data={
                "hc_a_mode": CircuitMode.NORMAL,
                "hc_a_room_setpoint_heat_normal": 21.0,
                "hc_a_active_mode": 0,
                "hp_operating_mode": int(HeatPumpStatus.HEATING),
            }
        )

        assert climate.hvac_action == HVACAction.IDLE

    def test_hvac_action_reports_this_circuit_heating_and_cooling(self):
        from homeassistant.components.climate import HVACAction

        for active, expected in ((1, HVACAction.HEATING), (2, HVACAction.COOLING)):
            climate, _coord = self._hc(
                data={
                    "hc_a_mode": CircuitMode.NORMAL,
                    "hc_a_room_setpoint_heat_normal": 21.0,
                    "hc_a_active_mode": active,
                    "hp_operating_mode": 0,
                }
            )
            assert climate.hvac_action == expected

    def test_hvac_action_falls_back_to_the_plant_without_a_circuit_state(self):
        """Older firmware may not answer the per-circuit register."""
        from homeassistant.components.climate import HVACAction

        climate, _coord = self._hc(
            data={
                "hc_a_mode": CircuitMode.NORMAL,
                "hc_a_room_setpoint_heat_normal": 21.0,
                "hp_operating_mode": int(HeatPumpStatus.HEATING),
            }
        )

        assert climate.hvac_action == HVACAction.HEATING

    def test_current_temperature_none_when_the_room_sensor_is_unused(self):
        """A circuit without a physical room sensor reports no temperature.

        The register still answers, with the unused sentinel the API declares
        for it. Publishing that showed an invented room temperature on the
        thermostat card while the circuit itself stayed available.
        """
        climate, coord = self._hc(
            data={
                "hc_a_mode": CircuitMode.NORMAL,
                "hc_a_room_setpoint_heat_normal": 21.0,
                "hc_a_room_temp": -1,
            }
        )
        coord.unused_registers = {"hc_a_room_temp"}

        assert climate.native_current_temperature is None
        assert climate.available is True, "the circuit stays usable without a room sensor"

    def test_current_temperature_none_when_the_reading_is_not_finite(self):
        climate, _coord = self._hc(
            data={
                "hc_a_mode": CircuitMode.NORMAL,
                "hc_a_room_setpoint_heat_normal": 21.0,
                "hc_a_room_temp": float("nan"),
            }
        )

        assert climate.native_current_temperature is None

    def test_current_temperature_none_when_sensor_reports_uninitialized_memory(self):
        """An unwired sensor answers with memory garbage, not a measurement (#668)."""
        climate, coord = self._hc(
            data={
                "hc_a_mode": CircuitMode.NORMAL,
                "hc_a_room_setpoint_heat_normal": 21.0,
                "hc_a_room_temp": -327.22,
            }
        )
        coord.unused_registers = set()

        assert climate.native_current_temperature is None
        assert climate.available is True, "the circuit stays usable without a room sensor"

    def test_zone_room_current_temperature_none_when_unused(self):
        climate, coord = self._zone(
            data={
                "zm1_room2_mode": 1,
                "zm1_room2_setpoint": 21.0,
                "zm1_room2_temp": float("inf"),
            }
        )
        coord.unused_registers = set()

        assert climate.native_current_temperature is None

    async def test_a_translated_write_error_is_passed_through(self):
        from homeassistant.exceptions import HomeAssistantError

        climate, coord = self._hc(data={"hc_a_mode": CircuitMode.NORMAL})
        coord.async_write_register = AsyncMock(side_effect=HomeAssistantError("write cooldown"))

        with pytest.raises(HomeAssistantError, match="write cooldown"):
            await climate._async_write_register(climate._mode_reg, 1, action_label="set mode")

    async def test_an_unknown_write_error_is_translated(self):
        from homeassistant.exceptions import HomeAssistantError

        climate, coord = self._hc(data={"hc_a_mode": CircuitMode.NORMAL})
        coord.async_write_register = AsyncMock(side_effect=RuntimeError("bus error"))

        with pytest.raises(HomeAssistantError) as err:
            await climate._async_write_register(climate._mode_reg, 1, action_label="set mode")

        assert err.value.translation_key

    def test_the_base_class_has_no_mode_mapping(self):
        from custom_components.idm_heatpump.climate import IdmClimateBase

        climate, _coord = self._hc()
        with pytest.raises(NotImplementedError):
            IdmClimateBase.async_set_hvac_mode(climate, "heat").send(None)

    def test_an_unmappable_circuit_mode_has_no_hvac_mode(self):
        climate, _coord = self._hc(data={"hc_a_mode": 254})

        assert climate.hvac_mode is None
        assert climate.preset_mode is None

    def test_an_unreadable_status_reports_idle(self):
        from homeassistant.components.climate import HVACAction

        climate, _coord = self._hc(data={"hc_a_mode": CircuitMode.NORMAL, "hp_operating_mode": "not a number"})

        assert climate.hvac_action == HVACAction.IDLE

    async def test_an_unsupported_hvac_mode_is_ignored(self):
        climate, coord = self._hc(data={"hc_a_mode": CircuitMode.NORMAL})

        await climate.async_set_hvac_mode("dry")

        coord.async_write_register.assert_not_awaited()

    async def test_off_is_written_as_the_circuit_off_mode(self):
        from homeassistant.components.climate import HVACMode

        climate, coord = self._hc(data={"hc_a_mode": CircuitMode.NORMAL})

        await climate.async_set_hvac_mode(HVACMode.OFF)

        coord.async_write_register.assert_awaited_once_with(climate._mode_reg, CircuitMode.OFF)

    async def test_setting_a_preset_while_cooling_is_refused(self):
        from homeassistant.components.climate import PRESET_ECO
        from homeassistant.exceptions import HomeAssistantError

        climate, coord = self._hc(data={"hc_a_mode": CircuitMode.MANUAL_COOL})

        with pytest.raises(HomeAssistantError):
            await climate.async_set_preset_mode(PRESET_ECO)

        coord.async_write_register.assert_not_awaited()

    def test_zone_room_states_without_data(self):
        climate, _coord = self._zone(data={})

        assert climate.hvac_mode is None
        assert climate.preset_mode is None
        assert climate.hvac_action is None

    def test_an_unmappable_room_mode_has_no_state(self):
        climate, _coord = self._zone(data={"zm1_room2_mode": 254})

        assert climate.hvac_mode is None
        assert climate.preset_mode is None

    async def test_zone_room_hvac_modes_are_mapped_to_room_modes(self):
        from homeassistant.components.climate import HVACMode

        for mode, expected in (
            (HVACMode.OFF, RoomMode.OFF),
            (HVACMode.AUTO, RoomMode.AUTOMATIC),
            (HVACMode.HEAT, RoomMode.NORMAL),
        ):
            climate, coord = self._zone(data={"zm1_room2_mode": RoomMode.ECO})
            await climate.async_set_hvac_mode(mode)
            coord.async_write_register.assert_awaited_once_with(climate._mode_reg, expected)

        climate, coord = self._zone(data={"zm1_room2_mode": RoomMode.ECO})
        await climate.async_set_hvac_mode("dry")
        coord.async_write_register.assert_not_awaited()


# ---------------------------------------------------------------------------
# Additional edge cases for previously uncovered branches
# ---------------------------------------------------------------------------


def _hc_climate(data=None):
    """Build one heating-circuit climate on a fresh mocked coordinator."""
    from custom_components.idm_heatpump.climate import IdmHeatingCircuitClimate

    coord = _make_coordinator(data=data)
    mode, target, current = _hc_registers("a")
    return IdmHeatingCircuitClimate(coord, "a", mode, target, current), coord


def _zone_climate(data=None):
    """Build one zone-room climate on a fresh mocked coordinator."""
    from custom_components.idm_heatpump.climate import IdmZoneRoomClimate

    coord = _make_coordinator(data=data)
    mode = _make_register("zm1_room2_mode", 3000, datatype=DataType.UCHAR, writable=True)
    target = _make_register("zm1_room2_setpoint", 3001)
    current = _make_register("zm1_room2_temp", 3002)
    return IdmZoneRoomClimate(coord, 1, 2, mode, target, current), coord


class TestClimateSetupDifferentialCircuits:
    """A circuit opted into differential control is served by its own
    translated measurement registers, not by a room-setpoint climate card."""

    async def test_configured_differential_circuit_is_skipped(self):
        from custom_components.idm_heatpump.climate import async_setup_entry

        coord = _make_coordinator()
        mode, target, current = _hc_registers("a")
        coord.active_registers = [mode, target, current]
        coord.get_register = MagicMock(
            side_effect=lambda name: next((r for r in coord.active_registers if r.name == name), None)
        )
        coord.config_entry.options = {"heating_circuits": ["a"], "differential_circuits": ["a"]}

        added = []
        await async_setup_entry(MagicMock(), _entry(coord), lambda e: added.extend(e))

        assert added == []

    async def test_non_differential_circuit_is_still_created(self):
        from custom_components.idm_heatpump.climate import IdmHeatingCircuitClimate, async_setup_entry

        coord = _make_coordinator()
        mode, target, current = _hc_registers("a")
        coord.active_registers = [mode, target, current]
        coord.get_register = MagicMock(
            side_effect=lambda name: next((r for r in coord.active_registers if r.name == name), None)
        )
        # Only circuit b is differential; circuit a keeps its climate card.
        coord.config_entry.options = {"heating_circuits": ["a", "b"], "differential_circuits": ["b"]}

        added = []
        await async_setup_entry(MagicMock(), _entry(coord), lambda e: added.extend(e))

        assert len(added) == 1
        assert isinstance(added[0], IdmHeatingCircuitClimate)
        assert added[0]._circuit == "A"


class TestClimateNonNumericReadings:
    """A reading that is not a number must never reach the climate card."""

    def test_current_temperature_none_when_the_reading_is_not_numeric(self):
        climate, _coord = _hc_climate(
            data={
                "hc_a_mode": CircuitMode.NORMAL,
                "hc_a_room_setpoint_heat_normal": 21.0,
                "hc_a_room_temp": "sensor error",
            }
        )

        assert climate.native_current_temperature is None

    def test_target_temperature_none_when_the_setpoint_is_not_numeric(self):
        climate, _coord = _hc_climate(
            data={
                "hc_a_mode": CircuitMode.NORMAL,
                "hc_a_room_setpoint_heat_normal": "-",
            }
        )

        assert climate.native_target_temperature is None

    def test_hvac_action_idle_when_the_circuit_active_mode_is_not_numeric(self):
        """A garbled per-circuit state is an idle circuit, not a crash."""
        from homeassistant.components.climate import HVACAction

        climate, _coord = _hc_climate(
            data={
                "hc_a_mode": CircuitMode.NORMAL,
                "hc_a_room_setpoint_heat_normal": 21.0,
                "hc_a_active_mode": "not a number",
                "hp_operating_mode": int(HeatPumpStatus.HEATING),
            }
        )

        # The per-circuit register answered, so the plant fallback is not used.
        assert climate.hvac_action == HVACAction.IDLE


class TestClimatePresetEdgeCases:
    def test_preset_mode_none_with_an_empty_snapshot(self):
        climate, _coord = _hc_climate(data={})

        assert climate.preset_mode is None

    async def test_zone_room_preset_falls_back_to_normal(self):
        """Any preset that is neither eco nor comfort writes NORMAL."""
        from homeassistant.components.climate import PRESET_NONE

        climate, coord = _zone_climate(data={"zm1_room2_mode": RoomMode.ECO})

        await climate.async_set_preset_mode(PRESET_NONE)

        coord.async_write_register.assert_awaited_once_with(climate._mode_reg, RoomMode.NORMAL)


@pytest.mark.parametrize(
    "mode, suffix, value", [(CircuitMode.ECO, "heat_eco", 18), (CircuitMode.MANUAL_COOL, "cool_normal", 24)]
)
async def test_circuit_c_target_tracks_mode_and_never_overwrites_normal(mode, suffix, value):
    from homeassistant.exceptions import HomeAssistantError

    from custom_components.idm_heatpump.climate import IdmHeatingCircuitClimate

    reg = _make_register(f"hc_c_room_setpoint_{suffix}", writable=True, min_val=10, max_val=25)
    coord = _make_coordinator({"hc_c_mode": mode, "hc_c_room_setpoint_heat_normal": 22, reg.name: value})
    climate = IdmHeatingCircuitClimate(coord, "c", *_hc_registers("c"))
    coord.get_register.side_effect = {reg.name: reg}.get
    assert climate.native_target_temperature == value
    assert (climate.min_temp, climate.max_temp) == (10, 25)
    await climate.async_set_temperature(temperature=value + 0.5)
    coord.async_write_register.assert_awaited_once_with(reg, value + 0.5)
    coord.unused_registers.add(reg.name)
    assert climate.native_target_temperature is None
    with pytest.raises(HomeAssistantError):
        await climate.async_set_temperature(temperature=20)
    coord.async_write_register.assert_awaited_once()
    coord.data["hc_c_mode"] = CircuitMode.NORMAL
    assert climate.native_target_temperature == 22


def _pending_climate():
    climate, coord = _hc_climate(
        {"hc_a_mode": CircuitMode.NORMAL, "hc_a_room_setpoint_heat_normal": 22, "hc_a_room_setpoint_heat_eco": 18}
    )
    from dataclasses import replace

    from custom_components.idm_heatpump.manual_writes import ManualWrites

    climate._mode_reg = replace(climate._mode_reg, eeprom_sensitive=True)
    coord.manual_writes = ManualWrites(coord)
    coord._async_write_checked = coord.async_write_register
    coord.client.read_register = AsyncMock(return_value=CircuitMode.NORMAL)
    coord.poll_statistics.consecutive_failures = 0
    coord.write_protection = False
    coord.get_register.return_value = _make_register("hc_a_room_setpoint_heat_eco")
    coord.config_entry.async_create_background_task.side_effect = lambda hass, coro, name: asyncio.create_task(coro)
    coord.async_write_register.side_effect = RuntimeError(
        "EEPROM-sensitive register 'hc_a_mode' was written too recently (try again in 0.0s)"
    )
    return climate, coord


@pytest.mark.parametrize("outcome", ["success", "failure", "external", "other_write", "unload", "undo", "replace"])
async def test_deferred_mode_only_applies_latest_intent(outcome):
    from homeassistant.components.climate import PRESET_ECO, PRESET_NONE, HVACMode

    climate, coord = _pending_climate()
    await climate.async_set_preset_mode(PRESET_ECO)
    task = coord.manual_writes.pending[climate._mode_reg.address].task
    assert climate.preset_mode == PRESET_ECO
    assert climate.native_target_temperature == 18
    assert coord.data["hc_a_mode"] == CircuitMode.NORMAL
    if outcome == "unload":
        coord.manual_writes.close()
    elif outcome == "undo":
        await climate.async_set_preset_mode(PRESET_NONE)
    elif outcome == "replace":
        await climate.async_set_hvac_mode(HVACMode.OFF)
        assert climate.hvac_mode == HVACMode.OFF
        assert coord.manual_writes.pending[climate._mode_reg.address].task is not task
        task = coord.manual_writes.pending[climate._mode_reg.address].task
    elif outcome == "external":
        coord.data["hc_a_mode"] = CircuitMode.OFF
    elif outcome == "other_write":
        coord.manual_writes.discard(climate._mode_reg.address)
    if outcome in ("unload", "undo", "other_write"):
        with pytest.raises(asyncio.CancelledError):
            await task
        coord.async_write_register.assert_awaited_once()
        return
    coord.async_write_register.side_effect = RuntimeError("link down") if outcome == "failure" else None
    await task
    assert not coord.manual_writes.pending
    if outcome in ("external", "other_write"):
        coord.async_write_register.assert_awaited_once()
    else:
        coord.async_write_register.assert_awaited_with(
            climate._mode_reg, CircuitMode.OFF if outcome == "replace" else CircuitMode.ECO
        )
        assert coord.async_write_register.await_count == (3 if outcome == "replace" else 2)
    if outcome == "failure":
        assert climate.native_target_temperature == 22
        coord.async_request_refresh.assert_awaited_once()


async def test_general_cooldown_then_eeprom_is_bounded():
    from homeassistant.exceptions import HomeAssistantError

    climate, coord = _pending_climate()
    cooldown = HomeAssistantError(
        translation_key="write_cooldown_active", translation_placeholders={"remaining": "0.0"}
    )
    coord.async_write_register.side_effect = [cooldown, coord.async_write_register.side_effect, None]
    await climate._async_write_mode(CircuitMode.ECO)
    await coord.manual_writes.pending[climate._mode_reg.address].task
    assert coord.async_write_register.await_count == 3


async def test_eco_card_survives_missing_normal_and_rejects_unknown_mode():
    from homeassistant.exceptions import HomeAssistantError

    climate, coord = _hc_climate({"hc_a_mode": CircuitMode.ECO, "hc_a_room_setpoint_heat_eco": 18})
    coord.get_register.return_value = _make_register("hc_a_room_setpoint_heat_eco")
    assert climate.available
    assert climate.native_target_temperature == 18
    coord.data.update(hc_a_mode=255, hc_a_room_setpoint_heat_normal=22)
    assert climate.native_target_temperature is None
    with pytest.raises(HomeAssistantError):
        await climate.async_set_temperature(temperature=20)
    coord.async_write_register.assert_not_awaited()


@pytest.mark.parametrize("mode", [CircuitMode.ECO, CircuitMode.MANUAL_COOL])
async def test_reject_setpoint_during_pending_profile_switch(mode):
    from dataclasses import replace

    from homeassistant.exceptions import HomeAssistantError

    climate, coord = _pending_climate()
    suffix = "heat_eco" if mode == CircuitMode.ECO else "cool_normal"
    target = _make_register(f"hc_a_room_setpoint_{suffix}", address=1408, writable=True)
    coord.get_register.return_value = target
    coord.data[target.name] = 18
    climate._mode_reg = replace(climate._mode_reg, eeprom_sensitive=True)
    await climate._async_write_mode(mode)
    task = coord.manual_writes.pending[climate._mode_reg.address].task
    assert climate.native_target_temperature == 18
    with pytest.raises(HomeAssistantError) as error:
        await climate.async_set_temperature(temperature=19)
    assert error.value.translation_key == "climate_profile_changed"
    coord.async_write_register.assert_awaited_once_with(climate._mode_reg, mode)
    assert len(coord.manual_writes.pending) == 1
    coord.manual_writes.close()
    with pytest.raises(asyncio.CancelledError):
        await task


async def test_profile_guard_rechecks_after_waiting_for_queue_lock():
    from homeassistant.exceptions import HomeAssistantError

    climate, coord = _pending_climate()
    coord.async_write_register.side_effect = None
    async with coord.manual_writes.lock:
        edit = asyncio.create_task(climate.async_set_temperature(temperature=21))
        await asyncio.sleep(0)
        coord.data["hc_a_mode"] = CircuitMode.ECO
    with pytest.raises(HomeAssistantError) as error:
        await edit
    assert error.value.translation_key == "climate_profile_changed"
    coord.async_write_register.assert_not_awaited()


async def test_pending_climate_target_cancelled_if_profile_changes_before_retry():
    from dataclasses import replace

    climate, coord = _pending_climate()
    climate._target_reg = replace(climate._target_reg, writable=True, eeprom_sensitive=True)
    coord.client.read_register.return_value = 22
    await climate.async_set_temperature(temperature=21)
    task = coord.manual_writes.pending[climate._target_reg.address].task
    assert climate.native_target_temperature == 21
    coord.data["hc_a_mode"] = CircuitMode.ECO
    coord.async_write_register.side_effect = None
    await task
    # The first preflight failed. There must not be a second attempt.
    coord.async_write_register.assert_awaited_once_with(climate._target_reg, 21)
    assert not coord.manual_writes.pending
    assert climate.native_target_temperature == 18
    coord.async_request_refresh.assert_awaited_once()


def test_heating_circuit_advertises_presets_only_while_heating():
    from homeassistant.components.climate import PRESET_ECO, PRESET_NONE, ClimateEntityFeature

    climate, coord = _hc_climate({"hc_a_mode": CircuitMode.NORMAL})
    for mode in (
        CircuitMode.NORMAL,
        CircuitMode.MANUAL_COOL,
        CircuitMode.OFF,
        CircuitMode.TIMED,
        255,
        CircuitMode.ECO,
        CircuitMode.MANUAL_HEAT,
    ):
        coord.data["hc_a_mode"] = mode
        heating = mode in (CircuitMode.NORMAL, CircuitMode.ECO, CircuitMode.MANUAL_HEAT)
        assert bool(climate.supported_features & ClimateEntityFeature.PRESET_MODE) == heating
        assert climate.preset_modes == ([PRESET_NONE, PRESET_ECO] if heating else None)
        assert climate.supported_features & ClimateEntityFeature.TARGET_TEMPERATURE
        assert climate.supported_features & ClimateEntityFeature.TURN_ON
        assert climate.supported_features & ClimateEntityFeature.TURN_OFF


@pytest.mark.parametrize(("keys", "expected"), [((0, 1, 2, 3, 4), False), ((0, 1, 2, 3, 4, 5), True), ((), True)])
async def test_heating_circuit_manual_cooling_matches_explicit_web_modes(keys, expected):
    from homeassistant.components.climate import HVACMode
    from homeassistant.exceptions import HomeAssistantError
    from idm_heatpump import IdmWebHeatingCircuit, IdmWebHeatingCircuitChoice

    from custom_components.idm_heatpump.web_data import IdmWebSupplement

    climate, coord = TestIdmHeatingCircuitClimate()._make(data={"hc_a_mode": 2})
    coord.web_supplement = IdmWebSupplement(
        web_variant="nav10",
        heating_circuits=(
            IdmWebHeatingCircuit(
                hc_id="A",
                mode_parameter_id="HKA01",
                mode_value=2,
                mode_options=tuple(IdmWebHeatingCircuitChoice(key=key) for key in keys),
            ),
            IdmWebHeatingCircuit(
                hc_id="C",
                mode_parameter_id="HKC01",
                mode_value=2,
                mode_options=tuple(IdmWebHeatingCircuitChoice(key=key) for key in (0, 1, 2, 3, 4, 5)),
            ),
        ),
    )
    assert (HVACMode.COOL in climate.hvac_modes) is expected
    if expected:
        await climate.async_set_hvac_mode(HVACMode.COOL)
        coord.async_write_register.assert_awaited_once_with(climate._mode_reg, CircuitMode.MANUAL_COOL)
    else:
        with pytest.raises(HomeAssistantError) as error:
            await climate.async_set_hvac_mode(HVACMode.COOL)
        assert error.value.translation_key == "climate_cooling_not_offered"
        coord.async_write_register.assert_not_awaited()
        # A conflicting or newer observed operating state must still be shown
        # truthfully, but the explicit missing option prevents a new write.
        coord.data["hc_a_mode"] = 5
        assert climate.hvac_mode == HVACMode.COOL
        assert HVACMode.COOL in climate.hvac_modes
        with pytest.raises(HomeAssistantError):
            await climate.async_set_hvac_mode(HVACMode.COOL)
        coord.async_write_register.assert_not_awaited()
        await climate.async_set_hvac_mode(HVACMode.OFF)
        coord.async_write_register.assert_awaited_once_with(climate._mode_reg, CircuitMode.OFF)
