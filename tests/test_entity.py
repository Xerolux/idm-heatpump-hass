"""Tests for IdmEntity base class."""

import math
from unittest.mock import AsyncMock, MagicMock

from idm_heatpump import DataType, RegisterDef

from custom_components.idm_heatpump.const import DOMAIN, MANUFACTURER, MODEL, UNUSED_VALUE
from custom_components.idm_heatpump.coordinator import IdmCoordinator
from custom_components.idm_heatpump.entity import IdmEntity


def _make_register(name="temp", address=100):
    return RegisterDef(
        address=address,
        datatype=DataType.FLOAT,
        name=name,
        writable=False,
    )


def _make_coordinator(hide_unused=True, data=None, last_update_success=True, firmware_version=None):
    coord = MagicMock(spec=IdmCoordinator)
    coord.hide_unused = hide_unused
    coord.data = data if data is not None else {}
    coord.last_update_success = last_update_success
    coord.client = MagicMock()
    coord.client.host = "192.168.1.100"
    coord.client.port = 502
    coord.config_entry = MagicMock()
    coord.config_entry.entry_id = "test_entry_id"
    coord.config_entry.title = "IDM Test"
    coord.model_name = MODEL
    coord.firmware_version = firmware_version
    coord.myidm_id = None

    def _is_unused(register_name, value):
        if not hide_unused:
            return False
        if value is None:
            return True
        if isinstance(value, (int, float)):
            if abs(value - UNUSED_VALUE) < 0.01:
                return True
            if value == 65535 or value == 255:
                return True
            if value == -32768:
                return True
            if isinstance(value, float) and (math.isnan(value) or abs(value) == float("inf")):
                return True
        return False

    coord.is_register_unused = MagicMock(side_effect=_is_unused)

    # Mirror the real coordinator: unused_registers is a precomputed set that
    # _async_update_data populates from is_register_unused(). The IdmEntity
    # available property consumes this set directly (O(1)) instead of recomputing.
    unused_set: set[str] = set()
    if isinstance(coord.data, dict):
        for register_name, value in coord.data.items():
            if _is_unused(register_name, value):
                unused_set.add(register_name)
    coord.unused_registers = unused_set
    # build_device_info delegates to the coordinator, so the mock needs the
    # real implementation or the assertions would inspect a MagicMock.
    coord._device_info_cache = None
    coord.device_info = lambda: IdmCoordinator.device_info(coord)
    return coord


def _make_entity(coordinator=None, reg=None, entity_desc=None):
    if coordinator is None:
        coordinator = _make_coordinator()
    if reg is None:
        reg = _make_register()
    if entity_desc is None:
        entity_desc = MagicMock()
        entity_desc.key = reg.name
    return IdmEntity(coordinator, reg, entity_desc)


class TestIdmEntityInit:
    def test_unique_id_format(self):
        coord = _make_coordinator()
        reg = _make_register(name="outdoor_temp", address=100)
        entity = _make_entity(coordinator=coord, reg=reg)
        assert entity._attr_unique_id == "test_entry_id_outdoor_temp"

    def test_unique_id_ignores_connection_settings(self):
        coord = _make_coordinator()
        coord.client.host = "10.0.0.1"
        coord.client.port = 1502
        reg = _make_register(name="mode", address=200)
        entity = _make_entity(coordinator=coord, reg=reg)
        assert entity._attr_unique_id == "test_entry_id_mode"

    def test_device_info_has_domain_identifier(self):
        entity = _make_entity()
        assert (DOMAIN, "test_entry_id") in entity.device_info["identifiers"]

    def test_device_info_has_manufacturer(self):
        entity = _make_entity()
        assert entity.device_info["manufacturer"] == MANUFACTURER

    def test_device_info_has_model(self):
        entity = _make_entity()
        assert entity.device_info["model"] == MODEL

    def test_device_info_uses_entry_title(self):
        coord = _make_coordinator()
        coord.config_entry.title = "My Heat Pump"
        entity = _make_entity(coordinator=coord)
        assert entity.device_info["name"] == "My Heat Pump"

    def test_device_info_uses_detected_model(self):
        coord = _make_coordinator()
        coord.model_name = "Navigator 10"
        entity = _make_entity(coordinator=coord)
        assert entity.device_info["model"] == "Navigator 10"

    def test_device_info_has_sw_version_when_firmware_known(self):
        coord = _make_coordinator(firmware_version="1.2.3")
        entity = _make_entity(coordinator=coord)
        assert entity.device_info["sw_version"] == "1.2.3"

    def test_device_info_omits_sw_version_when_firmware_unknown(self):
        coord = _make_coordinator(firmware_version=None)
        entity = _make_entity(coordinator=coord)
        assert "sw_version" not in entity.device_info

    def test_device_info_has_serial_number_when_myidm_id_known(self):
        coord = _make_coordinator()
        coord.myidm_id = "m123456"
        entity = _make_entity(coordinator=coord)
        assert entity.device_info["serial_number"] == "m123456"

    def test_entity_description_set(self):
        desc = MagicMock()
        desc.key = "temp"
        entity = _make_entity(entity_desc=desc)
        assert entity.entity_description is desc

    def test_register_stored(self):
        reg = _make_register(name="flow_temp", address=50)
        entity = _make_entity(reg=reg)
        assert entity._register is reg

    def test_has_entity_name_true(self):
        entity = _make_entity()
        assert entity._attr_has_entity_name is True


class TestBuildDeviceInfoCache:
    """Verify the coordinator memoizes DeviceInfo (perf commit 9a6b5ff).

    The cache moved into the coordinator with the encapsulation change;
    build_device_info is the name every platform still imports.
    """

    def _make_cacheable_coordinator(self, model_name=MODEL, firmware_version=None, myidm_id=None, title="IDM Test"):
        coord = MagicMock(spec=IdmCoordinator)
        coord.model_name = model_name
        coord.firmware_version = firmware_version
        coord.myidm_id = myidm_id
        coord.config_entry = MagicMock()
        coord.config_entry.entry_id = "test_entry_id"
        coord.config_entry.title = title
        # Real attribute (not a MagicMock child) so the cache contract is
        # exercised, and the real implementation so the assertions inspect a
        # DeviceInfo rather than a MagicMock.
        coord._device_info_cache = None
        coord.device_info = lambda: IdmCoordinator.device_info(coord)
        return coord

    def test_caches_and_returns_same_object_on_second_call(self):
        from custom_components.idm_heatpump.entity import build_device_info

        coord = self._make_cacheable_coordinator(firmware_version="1.0")
        first = build_device_info(coord)
        second = build_device_info(coord)
        assert first is second
        # Cache is populated with a key derived from model/firmware/myidm/title.
        cached_key, cached_info = coord._device_info_cache
        assert cached_info is first
        assert cached_key == ("Navigator 2.0 / 10", "1.0", None, "IDM Test")

    def test_cache_invalidated_returns_rebuilt_object(self):
        from custom_components.idm_heatpump.entity import build_device_info

        coord = self._make_cacheable_coordinator(model_name="Navigator 2.0 / 10")
        first = build_device_info(coord)
        # Simulate model metadata change + cache invalidation (as the coordinator
        # does in _invalidate_device_info_cache after a web supplement update).
        coord.model_name = "Navigator 10"
        coord._device_info_cache = None
        rebuilt = build_device_info(coord)
        assert rebuilt is not first
        assert rebuilt["model"] == "Navigator 10"

    def test_renamed_config_entry_invalidates_cache_without_manual_clear(self):
        """A config-entry rename changes only ``entry.title``, with no full
        reload (``_entry_reload_fingerprint`` deliberately excludes title so a
        rename does not tear down Modbus/web/DHW tasks). The device name must
        still follow the rename on the very next call, without anything
        explicitly clearing ``_device_info_cache`` first.
        """
        from custom_components.idm_heatpump.entity import build_device_info

        coord = self._make_cacheable_coordinator(title="IDM Test")
        first = build_device_info(coord)
        assert first["name"] == "IDM Test"

        coord.config_entry.title = "Keller Wärmepumpe"
        renamed = build_device_info(coord)

        assert renamed is not first
        assert renamed["name"] == "Keller Wärmepumpe"


class TestIdmEntityAvailable:
    def test_unavailable_when_coordinator_unavailable(self):
        coord = _make_coordinator(data={"temp": 22.0}, last_update_success=False)
        entity = _make_entity(coordinator=coord, reg=_make_register("temp"))
        # Coordinator base class returns False when last_update_success is False
        # We simulate this by patching super().available
        # Actually in our stub, available is based on last_update_success
        coord.last_update_success = False

        # Patch the super().available call via the parent class
        from unittest import mock

        from homeassistant.helpers.update_coordinator import CoordinatorEntity

        with mock.patch.object(
            CoordinatorEntity,
            "available",
            new_callable=lambda: property(lambda self: self.coordinator.last_update_success),
        ):
            assert entity.available is False

    def test_unavailable_when_no_data(self):
        coord = _make_coordinator(data=None, last_update_success=True)
        entity = _make_entity(coordinator=coord, reg=_make_register("temp"))
        assert entity.available is False

    def test_unavailable_when_register_not_in_data(self):
        coord = _make_coordinator(data={"other_key": 5.0}, last_update_success=True)
        entity = _make_entity(coordinator=coord, reg=_make_register("temp"))
        assert entity.available is False

    def test_available_when_data_present(self):
        coord = _make_coordinator(data={"temp": 22.0}, last_update_success=True)
        entity = _make_entity(coordinator=coord, reg=_make_register("temp"))
        assert entity.available is True

    def test_unavailable_when_value_is_unused(self):
        coord = _make_coordinator(
            data={"temp": UNUSED_VALUE},
            last_update_success=True,
            hide_unused=True,
        )
        entity = _make_entity(coordinator=coord, reg=_make_register("temp"))
        assert entity.available is False

    def test_available_when_hide_unused_false_and_unused_value(self):
        coord = _make_coordinator(
            data={"temp": UNUSED_VALUE},
            last_update_success=True,
            hide_unused=False,
        )
        entity = _make_entity(coordinator=coord, reg=_make_register("temp"))
        assert entity.available is True
        assert entity._attr_unique_id == "test_entry_id_temp"

    def test_unavailable_when_temperature_reports_uninitialized_memory(self):
        """An unwired sensor's memory garbage is "not present", not a reading (#668)."""
        coord = _make_coordinator(data={"hc_a_room_temp": -327.22}, last_update_success=True, hide_unused=True)
        reg = _make_register("hc_a_room_temp")
        reg.unit = "°C"
        entity = _make_entity(coordinator=coord, reg=reg)
        assert entity.available is False

    def test_available_when_hide_unused_false_and_uninitialized_memory(self):
        coord = _make_coordinator(data={"hc_a_room_temp": -327.22}, last_update_success=True, hide_unused=False)
        reg = _make_register("hc_a_room_temp")
        reg.unit = "°C"
        entity = _make_entity(coordinator=coord, reg=reg)
        assert entity.available is True

    def test_uninitialized_memory_rule_stays_scoped_to_temperatures(self):
        coord = _make_coordinator(data={"external_power": -327.22}, last_update_success=True, hide_unused=True)
        entity = _make_entity(coordinator=coord, reg=_make_register("external_power"))
        assert entity.available is True

    def test_plausible_temperature_stays_available_with_unit(self):
        coord = _make_coordinator(data={"hc_a_room_temp": 21.4}, last_update_success=True, hide_unused=True)
        reg = _make_register("hc_a_room_temp")
        reg.unit = "°C"
        entity = _make_entity(coordinator=coord, reg=reg)
        assert entity.available is True

    def test_unused_entity_keeps_stable_unique_id_for_history(self):
        coord = _make_coordinator(
            data={"room_temp": UNUSED_VALUE},
            last_update_success=True,
            hide_unused=True,
        )
        entity = _make_entity(coordinator=coord, reg=_make_register("room_temp"))

        assert entity.available is False
        assert entity._attr_unique_id == "test_entry_id_room_temp"

    def test_unused_entity_becomes_available_again_without_unique_id_change(self):
        coord = _make_coordinator(
            data={"room_temp": UNUSED_VALUE},
            last_update_success=True,
            hide_unused=True,
        )
        entity = _make_entity(coordinator=coord, reg=_make_register("room_temp"))
        original_unique_id = entity._attr_unique_id

        assert entity.available is False
        # Simulate a successful poll that produces a real value. The real
        # coordinator recomputes unused_registers in _async_update_data, so we
        # mirror that here: a non-sentinel value means the register leaves the
        # unused set.
        coord.data = {"room_temp": 21.5}
        coord.unused_registers = set()

        assert entity.available is True
        assert entity._attr_unique_id == original_unique_id

    def test_available_normal_value_with_hide_unused(self):
        coord = _make_coordinator(
            data={"temp": 22.5},
            last_update_success=True,
            hide_unused=True,
        )
        entity = _make_entity(coordinator=coord, reg=_make_register("temp"))
        assert entity.available is True

    def test_unavailable_with_sentinel_minus_one(self):
        coord = _make_coordinator(
            data={"sensor": -1.0},
            last_update_success=True,
            hide_unused=True,
        )
        entity = _make_entity(coordinator=coord, reg=_make_register("sensor"))
        assert entity.available is False

    def test_available_zero_is_not_unused(self):
        coord = _make_coordinator(
            data={"sensor": 0.0},
            last_update_success=True,
            hide_unused=True,
        )
        entity = _make_entity(coordinator=coord, reg=_make_register("sensor"))
        assert entity.available is True

    def test_available_empty_dict_data_is_unavailable(self):
        coord = _make_coordinator(data={}, last_update_success=True)
        entity = _make_entity(coordinator=coord, reg=_make_register("temp"))
        # Empty dict – key "temp" is not in it
        assert entity.available is False

    def test_unavailable_when_value_is_65535(self):
        coord = _make_coordinator(data={"sensor": 65535}, last_update_success=True, hide_unused=True)
        entity = _make_entity(coordinator=coord, reg=_make_register("sensor"))
        assert entity.available is False

    def test_unavailable_when_value_is_255(self):
        coord = _make_coordinator(data={"sensor": 255}, last_update_success=True, hide_unused=True)
        entity = _make_entity(coordinator=coord, reg=_make_register("sensor"))
        assert entity.available is False

    def test_unavailable_when_value_is_minus_32768(self):
        coord = _make_coordinator(data={"sensor": -32768}, last_update_success=True, hide_unused=True)
        entity = _make_entity(coordinator=coord, reg=_make_register("sensor"))
        assert entity.available is False

    def test_available_when_hide_unused_false_and_65535(self):
        coord = _make_coordinator(data={"sensor": 65535}, last_update_success=True, hide_unused=False)
        entity = _make_entity(coordinator=coord, reg=_make_register("sensor"))
        assert entity.available is True

    def test_normal_positive_value_available(self):
        coord = _make_coordinator(data={"sensor": 42.5}, last_update_success=True, hide_unused=True)
        entity = _make_entity(coordinator=coord, reg=_make_register("sensor"))
        assert entity.available is True


def _make_writable_register(name="target", address=200):
    return RegisterDef(address=address, datatype=DataType.FLOAT, name=name, writable=True)


class _WritableControlEntity(IdmEntity):
    """Test stand-in for number/select/switch entities (_writable_control=True)."""

    _writable_control = True


def _make_writable_entity(coordinator, reg):
    desc = MagicMock()
    desc.key = reg.name
    return _WritableControlEntity(coordinator, reg, desc)


class TestWritableControlAvailability:
    """#172: writable controls stay available under a sentinel (reporting unknown state)."""

    def test_available_under_sentinel_minus_one(self):
        coord = _make_coordinator(data={"target": UNUSED_VALUE}, hide_unused=True)
        entity = _make_writable_entity(coord, _make_writable_register("target"))
        assert entity.available is True

    def test_available_under_sentinel_255(self):
        coord = _make_coordinator(data={"target": 255}, hide_unused=True)
        entity = _make_writable_entity(coord, _make_writable_register("target"))
        assert entity.available is True

    def test_unavailable_when_register_absent_from_dataset(self):
        coord = _make_coordinator(data={"other": 1.0}, hide_unused=True)
        entity = _make_writable_entity(coord, _make_writable_register("target"))
        assert entity.available is False

    def test_readonly_entity_still_unavailable_under_sentinel(self):
        # Non-writable controls keep the existing unused filter unchanged.
        coord = _make_coordinator(data={"target": UNUSED_VALUE}, hide_unused=True)
        entity = _make_entity(coordinator=coord, reg=_make_register("target"))
        assert entity.available is False


class TestDocumentedRangeAvailability:
    """Issue #364: readings beyond the documented MIN/MAX are garbage.

    Rev.0-era Navigator 1.x firmware answers undocumented status words with
    uninitialized memory instead of rejecting the address (register 1502
    returned random words on firmware N1.MLj). Such readings must not be
    surfaced as values — also not on writable controls, whose state is
    equally untrustworthy then.
    """

    def test_out_of_range_reading_is_unavailable(self):
        coord = _make_coordinator(data={"hc_a_status": 47358}, hide_unused=True)
        reg = RegisterDef(
            address=1502,
            datatype=DataType.UINT16,
            name="hc_a_status",
            min_val=0,
            max_val=2,
        )
        entity = _make_entity(coordinator=coord, reg=reg)
        assert entity.available is False

    def test_in_range_reading_is_available(self):
        coord = _make_coordinator(data={"hc_a_status": 2}, hide_unused=True)
        reg = RegisterDef(
            address=1502,
            datatype=DataType.UINT16,
            name="hc_a_status",
            min_val=0,
            max_val=2,
        )
        entity = _make_entity(coordinator=coord, reg=reg)
        assert entity.available is True

    def test_range_bounds_are_inclusive(self):
        coord = _make_coordinator(data={"solar_mode": 17}, hide_unused=True)
        reg = RegisterDef(
            address=1522,
            datatype=DataType.UINT16,
            name="solar_mode",
            min_val=0,
            max_val=17,
        )
        entity = _make_entity(coordinator=coord, reg=reg)
        assert entity.available is True

    def test_register_without_range_stays_untouched(self):
        # A register without documented bounds (e.g. the fault number) keeps
        # showing whatever the controller reports.
        coord = _make_coordinator(data={"error_number": 47358}, hide_unused=True)
        entity = _make_entity(coordinator=coord, reg=_make_register("error_number"))
        assert entity.available is True

    def test_hide_unused_opt_in_shows_raw_values(self):
        coord = _make_coordinator(data={"hc_a_status": 47358}, hide_unused=False)
        reg = RegisterDef(
            address=1502,
            datatype=DataType.UINT16,
            name="hc_a_status",
            min_val=0,
            max_val=2,
        )
        entity = _make_entity(coordinator=coord, reg=reg)
        assert entity.available is True

    def test_writable_control_with_garbage_readback_is_unavailable(self):
        # Unlike the sentinel case (#172), a writable control whose readback
        # is out of range goes offline: writing against random memory is
        # never safe.
        coord = _make_coordinator(data={"dhw_setpoint": 57912}, hide_unused=True)
        reg = RegisterDef(
            address=2152,
            datatype=DataType.UINT16,
            name="dhw_setpoint",
            writable=True,
            min_val=35,
            max_val=60,
        )
        entity = _make_entity(coordinator=coord, reg=reg)
        entity._writable_control = True
        assert entity.available is False

    def test_writable_control_in_range_stays_available(self):
        coord = _make_coordinator(data={"dhw_setpoint": 48}, hide_unused=True)
        reg = RegisterDef(
            address=2152,
            datatype=DataType.UINT16,
            name="dhw_setpoint",
            writable=True,
            min_val=35,
            max_val=60,
        )
        entity = _make_entity(coordinator=coord, reg=reg)
        entity._writable_control = True
        assert entity.available is True

    def test_non_numeric_value_is_never_out_of_range(self):
        coord = _make_coordinator(data={"web_value": "keine Daten"}, hide_unused=True)
        reg = RegisterDef(
            address=1502,
            datatype=DataType.UINT16,
            name="web_value",
            min_val=0,
            max_val=2,
        )
        entity = _make_entity(coordinator=coord, reg=reg)
        assert entity.available is True


class TestRegisterVisibilityAndRangeGuards:
    """Cover the empty-data and documented-range guard returns."""

    def test_should_add_entity_with_empty_snapshot_keeps_registers(self):
        from custom_components.idm_heatpump.entity import should_add_entity

        coordinator = _make_coordinator(hide_unused=True, data={})
        assert should_add_entity(coordinator, _make_register("temp")) is True

    def test_value_is_sentinel_with_empty_snapshot_is_false(self):
        coordinator = _make_coordinator(hide_unused=True, data={})
        entity = _make_entity(coordinator=coordinator)
        assert entity._value_is_sentinel() is False

    def test_documented_range_guard_with_empty_snapshot_is_false(self):
        coordinator = _make_coordinator(hide_unused=True, data={})
        entity = _make_entity(coordinator=coordinator)
        assert entity._value_out_of_documented_range() is False

    def test_reading_below_the_documented_minimum_is_garbage(self):
        coordinator = _make_coordinator(hide_unused=True, data={"temp": -5.0})
        reg = _make_register()
        reg.min_val = 0
        reg.max_val = 100
        entity = _make_entity(coordinator=coordinator, reg=reg)
        assert entity._value_out_of_documented_range() is True

    def test_uninitialized_temperature_guard_needs_a_snapshot(self):
        """Without any snapshot there is no reading to judge, so the guard stays out of the way."""
        coordinator = _make_coordinator(hide_unused=True, data={})
        reg = _make_register("hc_a_room_temp")
        reg.unit = "°C"
        entity = _make_entity(coordinator=coordinator, reg=reg)
        assert entity._value_is_uninitialized_temperature() is False


class TestAsyncWriteTranslated:
    """The one helper every platform write funnels through."""

    async def test_restoring_write_passes_the_restoring_flag_to_the_coordinator(self):
        """Only the write-protection bypass carries restoring=True: giving back
        a value this integration established earlier must reach the coordinator
        as a restore, or the protection would refuse it like any plant write."""
        from custom_components.idm_heatpump.entity import async_write_translated

        coord = _make_coordinator()
        coord.async_write_register = AsyncMock()
        reg = _make_writable_register("pv_surplus")

        await async_write_translated(coord, reg, 1500.0, action_label="restore pv_surplus", restoring=True)

        coord.async_write_register.assert_awaited_once_with(reg, 1500.0, restoring=True)

    async def test_plain_write_goes_through_the_coordinator_without_the_flag(self):
        """A normal platform write must not claim the restoring exemption."""
        from custom_components.idm_heatpump.entity import async_write_translated

        coord = _make_coordinator()
        coord.async_write_register = AsyncMock()
        reg = _make_writable_register("pv_surplus")

        await async_write_translated(coord, reg, 1500.0, action_label="set pv_surplus")

        coord.async_write_register.assert_awaited_once_with(reg, 1500.0)


class TestSentinelDetectionWithoutPrecomputedSet:
    """`_value_is_sentinel` falls back to the live check when the coordinator
    has not precomputed its unused-register set (e.g. before the first poll)."""

    def test_the_live_unused_check_decides_without_a_precomputed_set(self):
        coord = _make_coordinator(data={"target": UNUSED_VALUE}, hide_unused=True)
        coord.unused_registers = None
        entity = _make_writable_entity(coord, _make_writable_register("target"))

        assert entity._value_is_sentinel() is True

        coord.data = {"target": 21.5}
        assert entity._value_is_sentinel() is False


class TestNonFiniteReadings:
    """NaN/Inf readings are never serializable by Home Assistant, so they are
    garbage regardless of the raw-value opt-in (`hide_unused`)."""

    def test_nan_is_out_of_range_even_with_hide_unused_off(self):
        coord = _make_coordinator(data={"hc_a_status": float("nan")}, hide_unused=False)
        reg = RegisterDef(address=1502, datatype=DataType.UINT16, name="hc_a_status", min_val=0, max_val=2)
        entity = _make_entity(coordinator=coord, reg=reg)

        assert entity._value_out_of_documented_range() is True
        assert entity.available is False

    def test_infinity_is_out_of_range_even_with_hide_unused_off(self):
        coord = _make_coordinator(data={"hc_a_status": float("inf")}, hide_unused=False)
        reg = RegisterDef(address=1502, datatype=DataType.UINT16, name="hc_a_status", min_val=0, max_val=2)
        entity = _make_entity(coordinator=coord, reg=reg)

        assert entity._value_out_of_documented_range() is True
        assert entity.available is False
