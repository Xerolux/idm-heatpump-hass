"""Tests for sensor, binary_sensor, number, select, switch platforms."""

import math
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from zoneinfo import ZoneInfo

import pytest
from idm_heatpump import DataType, RegisterDef

from custom_components.idm_heatpump.const import UNUSED_VALUE
from custom_components.idm_heatpump.coordinator import IdmCoordinator, PollStatistics
from custom_components.idm_heatpump.web_data import IdmWebSensorValue, IdmWebSupplement


def _make_register(name="temp", address=100, writable=False, enum_options=None, datatype=DataType.FLOAT):
    return RegisterDef(
        address=address,
        datatype=datatype,
        name=name,
        writable=writable,
        enum_options=enum_options,
    )


def _make_coordinator(data=None, hide_unused=False, last_update_success=True):
    coord = MagicMock()
    coord.hide_unused = hide_unused
    coord.data = data if data is not None else {}
    coord.last_update_success = last_update_success
    coord.client = MagicMock()
    coord.client.host = "192.168.1.100"
    coord.client.port = 502
    coord.config_entry = MagicMock()
    coord.config_entry.entry_id = "test_entry"
    coord.config_entry.title = "IDM"
    coord.async_write_register = AsyncMock()
    coord.unsupported_registers = set()

    # Mirror the real coordinator's sentinel rules so platform tests exercise
    # realistic unused detection (consistent with test_entity.py's mock).
    def _is_unused(register_name, value):
        if not hide_unused:
            return False
        if value is None:
            return True
        if isinstance(value, (int, float)):
            if abs(value - UNUSED_VALUE) < 0.01:
                return True
            if value in (255, 65535, -32768):
                return True
            if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
                return True
        return False

    coord.is_register_unused = MagicMock(side_effect=_is_unused)
    # The real coordinator precomputes this set on each poll; IdmEntity.available
    # consumes it directly.
    unused_set: set = set()
    if isinstance(coord.data, dict):
        for register_name, value in coord.data.items():
            if _is_unused(register_name, value):
                unused_set.add(register_name)
    coord.unused_registers = unused_set
    # build_device_info delegates to the coordinator, and
    # set_hierarchy_device_ids has to land where hierarchy_device_ids reads, so
    # the mock gets the real implementations of both.
    coord.poll_statistics = PollStatistics(
        last_success=None,
        last_duration=None,
        consecutive_failures=0,
        total_polls=0,
        total_failures=0,
        planned_registers=0,
        known_registers=0,
        jitter_percent=0,
        write_cooldown_seconds=5.0,
    )
    coord._device_info_cache = None
    coord.device_info = lambda: IdmCoordinator.device_info(coord)
    coord.hierarchy_device_ids = {}
    coord.set_hierarchy_device_ids = lambda ids, _c=coord: setattr(_c, "hierarchy_device_ids", dict(ids))
    return coord


def _make_desc(key="temp"):
    desc = MagicMock()
    desc.key = key
    desc.name = key
    return desc


def _unique_ids(entities):
    return [entity._attr_unique_id for entity in entities]


def test_communication_diagnostic_entities_expose_runtime_metrics():
    from custom_components.idm_heatpump.sensor import _communication_diagnostic_entities

    coordinator = _make_coordinator()
    coordinator.poll_statistics = PollStatistics(
        last_success=None,
        last_duration=0.4567,
        consecutive_failures=2,
        total_polls=10,
        total_failures=3,
        planned_registers=42,
        known_registers=50,
        jitter_percent=0,
        write_cooldown_seconds=5.0,
    )

    entities = _communication_diagnostic_entities(coordinator)
    values = {entity.entity_description.key: entity.native_value for entity in entities}

    assert values == {
        "modbus_last_success": None,
        "modbus_poll_duration": 0.457,
        "modbus_consecutive_failures": 2,
        "modbus_active_registers": 42,
        "modbus_request_metrics": None,
    }
    failure_sensor = next(
        entity for entity in entities if entity.entity_description.key == "modbus_consecutive_failures"
    )
    assert failure_sensor.extra_state_attributes == {"total_polls": 10, "total_failures": 3}


# ---------------------------------------------------------------------------
# Sensor platform
# ---------------------------------------------------------------------------


class TestDecodeBitflag:
    def test_zero_returns_aus(self):
        from custom_components.idm_heatpump.sensor import _decode_bitflag

        opts = {0: "Aus", 1: "Heizen", 2: "Kuehlen"}
        assert _decode_bitflag(0, opts) == "Aus"

    def test_zero_with_no_zero_key_returns_fallback(self):
        from custom_components.idm_heatpump.sensor import _decode_bitflag

        opts = {1: "Heizen", 2: "Kuehlen"}
        # no 0-key; default fallback is "Aus"
        assert _decode_bitflag(0, opts) == "Aus"

    def test_single_bit_set(self):
        from custom_components.idm_heatpump.sensor import _decode_bitflag

        opts = {0: "Aus", 1: "Heizen", 2: "Kuehlen", 4: "Warmwasser"}
        assert _decode_bitflag(1, opts) == "Heizen"
        assert _decode_bitflag(2, opts) == "Kuehlen"
        assert _decode_bitflag(4, opts) == "Warmwasser"

    def test_multiple_bits_set_pipe_separated(self):
        from custom_components.idm_heatpump.sensor import _decode_bitflag

        opts = {0: "Aus", 1: "Heizen", 2: "Kuehlen", 4: "Warmwasser", 8: "Abtauen"}
        result = _decode_bitflag(0b0101, opts)  # bits 1 and 4
        parts = result.split("|")
        assert "Heizen" in parts
        assert "Warmwasser" in parts
        assert len(parts) == 2

    def test_all_bits_set(self):
        from custom_components.idm_heatpump.sensor import _decode_bitflag

        opts = {0: "Aus", 1: "A", 2: "B", 4: "C", 8: "D"}
        result = _decode_bitflag(0b00001111, opts)
        parts = result.split("|")
        assert set(parts) == {"A", "B", "C", "D"}

    def test_unknown_value_returns_unbekannt(self):
        from custom_components.idm_heatpump.sensor import _decode_bitflag

        opts = {1: "Heizen"}
        # Value 2 has no mapping
        result = _decode_bitflag(2, opts)
        assert "Unbekannt" in result or "2" in result


class TestIdmSensor:
    def test_native_value_plain(self):
        from custom_components.idm_heatpump.sensor import IdmSensor

        coord = _make_coordinator(data={"temp": 22.5})
        reg = _make_register("temp")
        sensor = IdmSensor(coord, reg, _make_desc("temp"))
        assert sensor.native_value == 22.5

    def test_native_value_none_when_missing(self):
        from custom_components.idm_heatpump.sensor import IdmSensor

        coord = _make_coordinator(data={})
        reg = _make_register("temp")
        sensor = IdmSensor(coord, reg, _make_desc("temp"))
        assert sensor.native_value is None

    def test_native_value_enum_lookup(self):
        from custom_components.idm_heatpump.sensor import IdmSensor

        enum_opts = {0: "Standby", 1: "Automatic"}
        coord = _make_coordinator(data={"mode": 1})
        reg = _make_register("mode", enum_options=enum_opts, datatype=DataType.UCHAR)
        sensor = IdmSensor(coord, reg, _make_desc("mode"))
        assert sensor.native_value == "Automatic"

    def test_native_value_hc_active_mode_uses_the_status_value_set(self):
        """Active mode reports what the circuit runs, not the selected mode.

        The read-only registers 1498–1504 carry their own value set
        (0 off / 1 heating / 2 cooling / 255 not configured). Mapping them
        through the selected-mode table made a heating circuit report
        "timed_program" and a cooling one "normal" (issue #772).
        """
        from idm_heatpump import get_heating_circuit_registers

        from custom_components.idm_heatpump.sensor import IdmSensor

        reg = get_heating_circuit_registers("b")["hc_b_active_mode"]
        for raw, expected in ((0, "off"), (1, "heating"), (2, "cooling"), (255, "not_configured")):
            coord = _make_coordinator(data={"hc_b_active_mode": raw})
            sensor = IdmSensor(coord, reg, _make_desc("hc_b_active_mode"))
            assert sensor.native_value == expected, raw
        assert "timed_program" not in sensor._enum_slug_map.values()

    def test_native_value_enum_unknown(self):
        """An undocumented enum value is unknown, not an invented label.

        The old fallback built a German "Unbekannt (99)" string. With
        device_class "enum" Home Assistant rejects a state outside the declared
        options and logs an error on every poll, so the sensor reports no value
        and keeps the raw number as an attribute for bug reports.
        """
        from custom_components.idm_heatpump.sensor import IdmSensor

        enum_opts = {0: "Standby"}
        coord = _make_coordinator(data={"mode": 99})
        reg = _make_register("mode", enum_options=enum_opts, datatype=DataType.UCHAR)
        sensor = IdmSensor(coord, reg, _make_desc("mode"))

        assert sensor.native_value is None
        assert sensor.extra_state_attributes == {"raw_value": 99}

    def test_native_value_enum_known_value_is_unaffected(self):
        from custom_components.idm_heatpump.sensor import IdmSensor

        coord = _make_coordinator(data={"mode": 0})
        reg = _make_register("mode", enum_options={0: "Standby"}, datatype=DataType.UCHAR)
        sensor = IdmSensor(coord, reg, _make_desc("mode"))

        assert sensor.native_value == "Standby"
        assert sensor.extra_state_attributes is None

    def test_native_value_none_with_enum_returns_none(self):
        from custom_components.idm_heatpump.sensor import IdmSensor

        enum_opts = {0: "Standby"}
        coord = _make_coordinator(data={})
        reg = _make_register("mode", enum_options=enum_opts)
        sensor = IdmSensor(coord, reg, _make_desc("mode"))
        assert sensor.native_value is None

    def test_native_value_bitflag_decoded(self):
        """BITFLAG sensors use _decode_bitflag instead of direct enum lookup."""
        from custom_components.idm_heatpump.sensor import IdmSensor

        opts = {0: "Aus", 1: "Heizen", 2: "Kuehlen"}
        coord = _make_coordinator(data={"hp_status": 1})
        reg = _make_register("hp_status", enum_options=opts, datatype=DataType.BITFLAG)
        sensor = IdmSensor(coord, reg, _make_desc("hp_status"))
        assert sensor.native_value == "Heizen"

    def test_native_value_bitflag_multi_bit(self):
        """Multiple BITFLAG bits produce pipe-separated string."""
        from custom_components.idm_heatpump.sensor import IdmSensor

        opts = {0: "Aus", 1: "Heizen", 2: "Kuehlen", 4: "Warmwasser"}
        coord = _make_coordinator(data={"hp_status": 3})  # bits 1 and 2
        reg = _make_register("hp_status", enum_options=opts, datatype=DataType.BITFLAG)
        sensor = IdmSensor(coord, reg, _make_desc("hp_status"))
        result = sensor.native_value
        assert "Heizen" in result
        assert "Kuehlen" in result

    def test_internal_message_native_value_formats_known_code(self):
        from custom_components.idm_heatpump.sensor import IdmSensor

        coord = _make_coordinator(data={"internal_message": 20})
        reg = _make_register("internal_message", datatype=DataType.UINT16)
        sensor = IdmSensor(coord, reg, _make_desc("internal_message"))
        assert sensor.native_value == "020 - Waermepumpenvorlauf Maximaltemperatur"
        # The curated wording stays primary; the vendor database adds the
        # warning flag and the remediation texts as attributes.
        attributes = sensor.extra_state_attributes
        assert attributes is not None
        assert attributes["message_code"] == 20
        assert attributes["message_text"] == "Waermepumpenvorlauf Maximaltemperatur"
        assert attributes["warning"] is True
        assert attributes["user_description"]
        assert attributes["service_description"]

    def test_internal_message_native_value_formats_database_code(self):
        from custom_components.idm_heatpump.sensor import IdmSensor

        # 150 is not in the hand-collected table; the packaged vendor database
        # resolves it exactly instead of the generic range label.
        coord = _make_coordinator(data={"internal_message": 150})
        reg = _make_register("internal_message", datatype=DataType.UINT16)
        sensor = IdmSensor(coord, reg, _make_desc("internal_message"))
        assert sensor.native_value == "150 - Verdampferaustritt 1 Kurzschluss"
        attributes = sensor.extra_state_attributes
        assert attributes is not None
        assert attributes["message_text"] == "Verdampferaustritt 1 Kurzschluss"
        assert attributes["warning"] is False

    def test_internal_message_text_precedence(self, monkeypatch: pytest.MonkeyPatch):
        from custom_components.idm_heatpump import internal_messages

        # The curated table wins over the vendor database (stable wording).
        assert internal_messages.internal_message_text(20) == "Waermepumpenvorlauf Maximaltemperatur"
        # A database exact text beats the generic range label.
        assert internal_messages.internal_message_text(150) == "Verdampferaustritt 1 Kurzschluss"
        # Without a database entry the range labels still apply.
        monkeypatch.setattr(internal_messages, "get_error_code_info", lambda code: None)
        assert internal_messages.internal_message_text(150) == "Fuehlerstoerung"

    def test_internal_message_native_value_formats_unknown_code(self):
        from custom_components.idm_heatpump.sensor import IdmSensor

        # 68 exists neither in the curated table, the ranges nor the database.
        coord = _make_coordinator(data={"internal_message": 68})
        reg = _make_register("internal_message", datatype=DataType.UINT16)
        sensor = IdmSensor(coord, reg, _make_desc("internal_message"))
        assert sensor.native_value == "068 - Unbekannte Meldung - siehe Navigator-Handbuch"
        attributes = sensor.extra_state_attributes
        assert attributes is not None
        assert attributes["message_code"] == 68

    def test_error_number_native_value_formats_known_code(self):
        from custom_components.idm_heatpump.sensor import IdmSensor

        coord = _make_coordinator(data={"error_number": 22})
        reg = _make_register("error_number", datatype=DataType.UINT16)
        sensor = IdmSensor(coord, reg, _make_desc("error_number"))
        assert sensor.native_value == "022 - Niederdruck K1 Druckstörung"
        attributes = sensor.extra_state_attributes
        assert attributes is not None
        assert attributes["error_code"] == 22
        assert attributes["error_text"] == "Niederdruck K1 Druckstörung"
        assert attributes["warning"] is False
        assert attributes["service_description"]

    def test_error_number_keeps_plain_value_for_unknown_code(self):
        from custom_components.idm_heatpump.sensor import IdmSensor

        # Codes outside the vendor database (including 0 = no error) keep the
        # plain numeric value.
        coord = _make_coordinator(data={"error_number": 0})
        reg = _make_register("error_number", datatype=DataType.UINT16)
        sensor = IdmSensor(coord, reg, _make_desc("error_number"))
        assert sensor.native_value == 0


class TestSensorAsyncSetupEntry:
    async def test_ai_report_requires_explicit_boolean_opt_in(self):
        from custom_components.idm_heatpump.ai_advisor import AiAdvisor
        from custom_components.idm_heatpump.ai_advisor_entities import IdmAiReportSensor
        from custom_components.idm_heatpump.sensor import async_setup_entry

        for enabled in (False, "false", True):
            coord = _make_coordinator()
            coord.sensor_descriptions = []
            entry = coord.config_entry
            entry.options = {"ai_advisor": enabled, "feature_profile": "vanilla"}
            entry.runtime_data.coordinator = coord
            entry.runtime_data.ai_advisor = None
            added = []
            await async_setup_entry(MagicMock(), entry, MagicMock(side_effect=added.extend))
            assert sum(isinstance(entity, IdmAiReportSensor) for entity in added) == (enabled is True)
            assert isinstance(entry.runtime_data.ai_advisor, AiAdvisor) == (enabled is True)

    async def test_ai_collection_runs_entry_level_without_added_entities(self):
        """Collection and scheduling must not depend on the report entity."""
        import time

        from custom_components.idm_heatpump.sensor import async_setup_entry

        coord = _make_coordinator()
        coord.sensor_descriptions = []
        listeners: list = []
        coord.async_add_listener = lambda cb: (listeners.append(cb), lambda: listeners.remove(cb))[1]
        coord.async_update_listeners = lambda: [callback() for callback in list(listeners)]
        entry = coord.config_entry
        entry.options = {"ai_advisor": True, "feature_profile": "vanilla", "ai_interval_hours": 24}
        entry.runtime_data.coordinator = coord
        entry.runtime_data.ai_advisor = None
        unsubscribed = []
        entry.async_on_unload = unsubscribed.append
        await async_setup_entry(MagicMock(), entry, MagicMock())

        advisor = entry.runtime_data.ai_advisor
        assert len(advisor.records) == 1  # the setup-time observe ran
        assert advisor._scheduler is not None  # scheduling started without entities
        # Shared evidence and AI report collection each own one entry listener.
        assert len(listeners) == 2
        advisor.records[-1]["at"] = time.time() - 400
        previous = advisor.records[-1]
        coord.async_update_listeners()
        assert len(advisor.records) == 1 and advisor.records[-1] is not previous
        assert advisor.history_samples == len(coord.analysis_history.records)
        assert not advisor.storage_payload()["records"]
        for unsubscribe in unsubscribed:
            unsubscribe()
        advisor.records[-1]["at"] = time.time() - 400
        previous = advisor.records[-1]
        coord.async_update_listeners()
        assert advisor.records[-1] is previous  # unsubscribed listeners stop collecting
        await advisor.async_stop()

    async def test_creates_sensors_from_coordinator(self):
        from custom_components.idm_heatpump.sensor import async_setup_entry

        coord = _make_coordinator()
        reg1 = _make_register("outdoor_temp", 100)
        reg2 = _make_register("flow_temp", 101)
        coord.sensor_descriptions = [
            {"register": reg1, "description": _make_desc("outdoor_temp")},
            {"register": reg2, "description": _make_desc("flow_temp")},
        ]

        entry = MagicMock()
        entry.runtime_data.coordinator = coord
        entry.options = {}

        added_entities = []
        async_add = MagicMock(side_effect=lambda entities: added_entities.extend(entities))

        await async_setup_entry(MagicMock(), entry, async_add)
        assert len(added_entities) == 7  # + maintenance + config drift + connection mode + web last success
        assert len(added_entities) == 7  # + maintenance + config drift + connection mode + web last success

    async def test_adds_runtime_api_version_diagnostic_sensor(self):
        from custom_components.idm_heatpump.sensor import IdmApiVersionSensor, async_setup_entry

        coord = _make_coordinator()
        coord.sensor_descriptions = []
        entry = MagicMock()
        entry.runtime_data.coordinator = coord
        entry.options = {}
        added_entities = []

        await async_setup_entry(
            MagicMock(),
            entry,
            MagicMock(side_effect=lambda entities: added_entities.extend(entities)),
        )

        version_sensor = next(entity for entity in added_entities if isinstance(entity, IdmApiVersionSensor))
        assert version_sensor._attr_unique_id == "test_entry_idm_api_version"
        assert isinstance(version_sensor.native_value, str)
        assert version_sensor.extra_state_attributes["integration_version"] == "0.5.0"
        assert isinstance(version_sensor.extra_state_attributes["modbus_connection_version"], str)
        assert isinstance(version_sensor.extra_state_attributes["tmodbus_version"], str)
        assert isinstance(version_sensor.extra_state_attributes["home_assistant_version"], str)
        assert isinstance(version_sensor.extra_state_attributes["python_version"], str)
        assert version_sensor.available is True

    async def test_unused_sensor_is_not_registered_when_hide_unused_enabled(self):
        from custom_components.idm_heatpump.sensor import async_setup_entry

        coord = _make_coordinator(data={"room_temp": -9999.0}, hide_unused=True)
        coord.is_register_unused = MagicMock(return_value=True)
        reg = _make_register("room_temp", 100)
        coord.sensor_descriptions = [
            {"register": reg, "description": _make_desc("room_temp")},
        ]

        entry = MagicMock()
        entry.runtime_data.coordinator = coord
        entry.options = {}

        added_entities = []
        async_add = MagicMock(side_effect=lambda entities: added_entities.extend(entities))

        await async_setup_entry(MagicMock(), entry, async_add)

        assert len(added_entities) == 5  # + maintenance + config drift + connection mode + web last success
        assert len(added_entities) == 5  # + maintenance + config drift + connection mode + web last success
        assert added_entities[0]._attr_unique_id == "test_entry_idm_api_version"

    async def test_unused_sensor_is_registered_when_hide_unused_disabled(self):
        from custom_components.idm_heatpump.sensor import async_setup_entry

        coord = _make_coordinator(data={"room_temp": -9999.0}, hide_unused=False)
        coord.is_register_unused = MagicMock(return_value=False)
        reg = _make_register("room_temp", 100)
        coord.sensor_descriptions = [
            {"register": reg, "description": _make_desc("room_temp")},
        ]

        entry = MagicMock()
        entry.runtime_data.coordinator = coord
        entry.options = {}

        added_entities = []
        async_add = MagicMock(side_effect=lambda entities: added_entities.extend(entities))

        await async_setup_entry(MagicMock(), entry, async_add)

        assert (
            len(added_entities) == 6  # + maintenance
        )  # config drift + unused sensor + API version + connection mode + web last success
        assert added_entities[0]._attr_unique_id == "test_entry_room_temp"

    async def test_excludes_writable_enum_uchar_sensors(self):
        """Writable UCHAR enum registers are select entities, not sensors -> excluded."""
        from custom_components.idm_heatpump.sensor import async_setup_entry

        coord = _make_coordinator()
        reg_normal = _make_register("temp", 100)
        # writable=True UCHAR enum -> this is a select entity, should be excluded from sensor
        reg_enum_uchar = _make_register(
            "mode", 200, datatype=DataType.UCHAR, writable=True, enum_options={0: "off", 1: "on"}
        )
        coord.sensor_descriptions = [
            {"register": reg_normal, "description": _make_desc("temp")},
            {"register": reg_enum_uchar, "description": _make_desc("mode")},
        ]

        entry = MagicMock()
        entry.runtime_data.coordinator = coord
        entry.options = {}

        added_entities = []
        async_add = MagicMock(side_effect=lambda entities: added_entities.extend(entities))

        await async_setup_entry(MagicMock(), entry, async_add)
        assert (
            len(added_entities) == 6
        )  # config drift +  regular sensor + API version + connection mode + web last success

    async def test_readonly_enum_uchar_sensor_included(self):
        """Read-only UCHAR enum registers ARE included in sensor platform."""
        from custom_components.idm_heatpump.sensor import async_setup_entry

        coord = _make_coordinator()
        # writable=False UCHAR enum -> read-only status sensor, should be included
        reg_enum_uchar = _make_register(
            "status", 200, datatype=DataType.UCHAR, writable=False, enum_options={0: "off", 1: "on"}
        )
        coord.sensor_descriptions = [
            {"register": reg_enum_uchar, "description": _make_desc("status")},
        ]

        entry = MagicMock()
        entry.runtime_data.coordinator = coord
        entry.options = {}

        added_entities = []
        async_add = MagicMock(side_effect=lambda entities: added_entities.extend(entities))

        await async_setup_entry(MagicMock(), entry, async_add)
        assert (
            len(added_entities) == 6
        )  # config drift +  read-only enum + API version + connection mode + web last success

    async def test_sorts_regular_and_web_sensors_into_functional_blocks(self):
        from custom_components.idm_heatpump.sensor import IdmSensor, IdmWebSensor, async_setup_entry

        coord = _make_coordinator(data={"pv_surplus": 1.2, "hotwater_temperature": 48.0, "failure_eheating": 0})
        coord.sensor_descriptions = [
            {"register": _make_register("pv_surplus", address=1003), "description": _make_desc("pv_surplus")},
            {
                "register": _make_register("hotwater_temperature", address=1002),
                "description": _make_desc("hotwater_temperature"),
            },
            {
                "register": _make_register("failure_eheating", address=1001),
                "description": _make_desc("failure_eheating"),
            },
        ]
        coord.web_enabled = True
        coord.active_registers = []
        coord.web_supplement = IdmWebSupplement(
            navigator_version="Navigator 10",
            software_version="NAV10_20.23",
            sensor_values={
                "runtime_heating_hours": IdmWebSensorValue("10h", 10.0, "h"),
                "hotgas_temperature": IdmWebSensorValue("72.5°C", 72.5, "°C"),
            },
        )

        entry = MagicMock()
        entry.runtime_data.coordinator = coord
        entry.options = {}

        added_entities = []
        async_add = MagicMock(side_effect=lambda entities: added_entities.extend(entities))

        await async_setup_entry(MagicMock(), entry, async_add)

        modbus_ids = [entity._attr_unique_id for entity in added_entities if isinstance(entity, IdmSensor)]
        web_ids = [entity._attr_unique_id for entity in added_entities if isinstance(entity, IdmWebSensor)]

        assert modbus_ids == [
            "test_entry_failure_eheating",
            "test_entry_hotwater_temperature",
            "test_entry_pv_surplus",
        ]
        # The heat pump model is deliberately not a web sensor (see
        # test_heatpump_model_is_an_attribute_not_an_entity).
        assert "test_entry_web_heatpump_model" not in web_ids
        assert web_ids.index("test_entry_web_hotgas_temperature") < web_ids.index(
            "test_entry_web_runtime_heating_hours"
        )

    async def test_web_placeholder_value_reports_unavailable(self):
        """A web slot the controller fills with "---" is unavailable, not a text state.

        Issue #532: the projected hot-water power reads "---" while no DHW
        demand runs; the text state on a kW power sensor made Home Assistant
        raise ValueError on every coordinator update.
        """
        from custom_components.idm_heatpump.sensor import async_setup_entry

        coord = _make_coordinator()
        coord.sensor_descriptions = []
        coord.web_enabled = True
        coord.active_registers = []
        coord.web_supplement = IdmWebSupplement(
            navigator_version="Navigator 2.0",
            software_version="20.24-311",
            sensor_values={
                "current_expected_power_hotwater": IdmWebSensorValue("---", None, "kW"),
                "hotgas_temperature": IdmWebSensorValue("72.5°C", 72.5, "°C"),
            },
        )

        entry = MagicMock()
        entry.runtime_data.coordinator = coord
        entry.options = {}

        added_entities = []
        async_add = MagicMock(side_effect=lambda entities: added_entities.extend(entities))
        await async_setup_entry(MagicMock(), entry, async_add)

        hotwater = next(
            e for e in added_entities if e._attr_unique_id == "test_entry_web_current_expected_power_hotwater"
        )
        hotgas = next(e for e in added_entities if e._attr_unique_id == "test_entry_web_hotgas_temperature")

        assert hotwater.available is False
        assert hotwater.native_value is None
        # A neighbouring slot with a real value stays fully functional.
        assert hotgas.available is True
        assert hotgas.native_value == 72.5

    async def test_heatpump_model_is_an_attribute_not_an_entity(self):
        """The heat pump model rides on the navigator-version sensor.

        Firmware T_NAV10_20.24-1580 (installed 2026-09-29) removed the model
        row from the Navigator 10 sensor page - live-verified: none of the six
        accessible setting pages nor any WebSocket frame carries it anymore -
        so a model entity could never gain a value there and only showed as
        unavailable noise. Where firmware still delivers the row (Navigator
        2.0 web, older Navigator 10 firmware) the value stays visible as an
        attribute of the controller identity.
        """
        from custom_components.idm_heatpump.sensor import IdmWebSensor, async_setup_entry

        coord = _make_coordinator()
        coord.sensor_descriptions = []
        coord.web_enabled = True
        coord.active_registers = []
        coord.web_supplement = IdmWebSupplement(
            navigator_version="Navigator 10",
            software_version="NAV10_20.23-880",
            heatpump_model="iDM ALM 6-15",
            sensor_values={
                "heatpump_model": IdmWebSensorValue("iDM ALM 6-15", "iDM ALM 6-15"),
            },
        )

        entry = MagicMock()
        entry.runtime_data.coordinator = coord
        entry.options = {}

        added_entities = []
        async_add = MagicMock(side_effect=lambda entities: added_entities.extend(entities))
        await async_setup_entry(MagicMock(), entry, async_add)

        web_ids = [e._attr_unique_id for e in added_entities if isinstance(e, IdmWebSensor)]
        assert "test_entry_web_heatpump_model" not in web_ids
        navigator = next(e for e in added_entities if e._attr_unique_id == "test_entry_web_navigator_version")
        assert navigator.extra_state_attributes == {"heatpump_model": "iDM ALM 6-15"}

        # Firmware without the row: the attribute is omitted, never empty.
        coord.web_supplement = IdmWebSupplement(
            navigator_version="Navigator 10",
            software_version="T_NAV10_20.24-1580",
        )
        assert navigator.extra_state_attributes == {}

    async def test_adds_web_only_sensors_when_web_enabled(self):
        from custom_components.idm_heatpump.sensor import IdmWebSensor, async_setup_entry

        coord = _make_coordinator()
        coord.sensor_descriptions = []
        coord.web_enabled = True
        coord.model_name = "Navigator 10"
        coord.firmware_version = "NAV10_20.23"
        coord.active_registers = [_make_register("outdoor_temp"), _make_register("heat_sink_flow_rate")]
        coord.web_supplement = IdmWebSupplement(
            navigator_version="Navigator 10",
            software_version="NAV10_20.23",
            sensor_values={
                "hotgas_temperature": IdmWebSensorValue("72.5°C", 72.5, "°C"),
                "software_version": IdmWebSensorValue("NAV10_20.23", "NAV10_20.23"),
                "outside_air_temperature": IdmWebSensorValue("7.0°C", 7.0, "°C"),
            },
        )

        entry = MagicMock()
        entry.runtime_data.coordinator = coord
        entry.options = {}

        added_entities = []
        async_add = MagicMock(side_effect=lambda entities: added_entities.extend(entities))

        await async_setup_entry(MagicMock(), entry, async_add)

        web_entities = [entity for entity in added_entities if isinstance(entity, IdmWebSensor)]
        web_keys = {entity.entity_description.key for entity in web_entities}
        assert "web_hotgas_temperature" in web_keys
        assert "web_software_version" in web_keys
        assert "web_outside_air_temperature" not in web_keys
        hotgas = next(entity for entity in web_entities if entity.entity_description.key == "web_hotgas_temperature")
        assert hotgas.native_value == 72.5
        assert hotgas.available is True

    async def test_statistic_and_freshwater_web_sensors_carry_energy_metadata(self):
        from custom_components.idm_heatpump.sensor import IdmWebSensor, async_setup_entry

        coord = _make_coordinator()
        coord.sensor_descriptions = []
        coord.web_enabled = True
        coord.model_name = "Navigator 10"
        coord.firmware_version = "NAV10_20.23"
        coord.active_registers = []
        coord.web_supplement = IdmWebSupplement(
            navigator_version="Navigator 10",
            software_version="NAV10_20.23",
            sensor_values={
                "heat_quantity_heating_total": IdmWebSensorValue("27316.22", 27316.22, "kWh"),
                "heat_quantity_hotwater_total": IdmWebSensorValue("3587.84", 3587.84, "kWh"),
                "heat_quantity_heating_today": IdmWebSensorValue("7.15", 7.15, "kWh"),
                "dhw_status_info": IdmWebSensorValue("16", 16.0),
            },
        )

        entry = MagicMock()
        entry.runtime_data.coordinator = coord
        entry.options = {}

        added_entities = []
        async_add = MagicMock(side_effect=lambda entities: added_entities.extend(entities))

        await async_setup_entry(MagicMock(), entry, async_add)

        web_entities = {
            entity.entity_description.key: entity for entity in added_entities if isinstance(entity, IdmWebSensor)
        }
        total = web_entities["web_heat_quantity_heating_total"]
        assert total.native_value == 27316.22
        assert str(total.entity_description.device_class) == "energy"
        assert str(total.entity_description.state_class) == "total_increasing"
        today = web_entities["web_heat_quantity_heating_today"]
        assert today.native_value == 7.15
        status_info = web_entities["web_dhw_status_info"]
        assert status_info.native_value == 16.0
        from homeassistant.helpers.entity import EntityCategory

        assert status_info.entity_description.entity_category == EntityCategory.DIAGNOSTIC

    async def test_web_sensor_uses_api_metadata_when_available(self, monkeypatch):
        import custom_components.idm_heatpump.sensor as sensor_module
        from custom_components.idm_heatpump.sensor import IdmWebSensor, async_setup_entry

        monkeypatch.setattr(
            sensor_module,
            "WEB_VALUE_DESCRIPTIONS",
            {
                "hotgas_temperature": {
                    "preferred_unit": "K",
                    "device_class": "temperature",
                    "state_class": "measurement",
                    "enabled_by_default": False,
                }
            },
        )

        class _SensorDeviceClass:
            def __call__(self, value):
                return value

        class _SensorStateClass:
            TOTAL_INCREASING = "total_increasing"

            def __call__(self, value):
                return value

        monkeypatch.setattr(sensor_module, "SensorDeviceClass", _SensorDeviceClass())
        monkeypatch.setattr(sensor_module, "SensorStateClass", _SensorStateClass())

        coord = _make_coordinator()
        coord.sensor_descriptions = []
        coord.web_enabled = True
        coord.active_registers = []
        coord.web_supplement = IdmWebSupplement(
            sensor_values={"hotgas_temperature": IdmWebSensorValue("345K", 345.0, "K")}
        )

        entry = MagicMock()
        entry.runtime_data.coordinator = coord
        entry.options = {}

        added_entities = []
        async_add = MagicMock(side_effect=lambda entities: added_entities.extend(entities))

        await async_setup_entry(MagicMock(), entry, async_add)

        hotgas = next(
            entity
            for entity in added_entities
            if isinstance(entity, IdmWebSensor) and entity.entity_description.key == "web_hotgas_temperature"
        )
        assert hotgas.entity_description.native_unit_of_measurement == "K"
        assert hotgas.entity_description.device_class == "temperature"
        assert hotgas.entity_description.state_class == "measurement"
        assert hotgas.entity_description.entity_registry_enabled_default is False

    async def test_controller_online_web_sensor_keeps_legacy_unitless_total_metadata(self):
        from custom_components.idm_heatpump.sensor import IdmWebSensor, async_setup_entry

        coord = _make_coordinator()
        coord.sensor_descriptions = []
        coord.web_enabled = True
        coord.active_registers = []
        coord.web_supplement = IdmWebSupplement(
            sensor_values={"controller_online_hours": IdmWebSensorValue("123 h", 123.0, "h")}
        )

        entry = MagicMock()
        entry.runtime_data.coordinator = coord
        entry.options = {}

        added_entities = []
        async_add = MagicMock(side_effect=lambda entities: added_entities.extend(entities))

        await async_setup_entry(MagicMock(), entry, async_add)

        controller_online = next(
            entity
            for entity in added_entities
            if isinstance(entity, IdmWebSensor) and entity.entity_description.key == "web_controller_online_hours"
        )
        assert controller_online.entity_description.native_unit_of_measurement is None
        assert controller_online.entity_description.state_class == "total_increasing"
        assert controller_online.native_value == 123.0

    async def test_web_sensor_device_info_uses_latest_firmware_metadata(self):
        from custom_components.idm_heatpump.sensor import IdmWebSensor, async_setup_entry

        coord = _make_coordinator()
        coord.sensor_descriptions = []
        coord.web_enabled = True
        coord.model_name = "Navigator 2.0 / 10"
        coord.firmware_version = None
        coord.active_registers = []
        coord.web_supplement = None

        entry = MagicMock()
        entry.runtime_data.coordinator = coord
        entry.options = {}

        added_entities = []
        async_add = MagicMock(side_effect=lambda entities: added_entities.extend(entities))

        await async_setup_entry(MagicMock(), entry, async_add)

        software = next(
            entity
            for entity in added_entities
            if isinstance(entity, IdmWebSensor) and entity.entity_description.key == "web_software_version"
        )
        assert "sw_version" not in software.device_info

        coord.model_name = "Navigator 10"
        coord.firmware_version = "NAV10_20.24-880-g265e09c4a"
        # Invalidate the device info cache as the coordinator would after a metadata change.
        coord._device_info_cache = None

        assert software.device_info["model"] == "Navigator 10"
        assert software.device_info["sw_version"] == "NAV10_20.24-880-g265e09c4a"

    async def test_does_not_add_web_sensors_when_web_disabled(self):
        from custom_components.idm_heatpump.sensor import IdmWebSensor, async_setup_entry

        coord = _make_coordinator()
        coord.sensor_descriptions = []
        coord.web_enabled = False
        coord.web_supplement = IdmWebSupplement(
            sensor_values={"hotgas_temperature": IdmWebSensorValue("72.5°C", 72.5, "°C")}
        )

        entry = MagicMock()
        entry.runtime_data.coordinator = coord
        entry.options = {}

        added_entities = []
        async_add = MagicMock(side_effect=lambda entities: added_entities.extend(entities))

        await async_setup_entry(MagicMock(), entry, async_add)

        assert not any(isinstance(entity, IdmWebSensor) for entity in added_entities)

    async def test_adds_hydraulic_visualization_web_sensors(self):
        """The Navigator 10 hydraulic-visualization values reach entities (#750)."""
        from custom_components.idm_heatpump.sensor import IdmWebSensor, async_setup_entry

        coord = _make_coordinator()
        coord.sensor_descriptions = []
        coord.web_enabled = True
        coord.model_name = "Navigator 10"
        coord.firmware_version = "NAV10_20.24"
        coord.active_registers = []
        coord.web_supplement = IdmWebSupplement(
            navigator_version="Navigator 10",
            software_version="NAV10_20.24",
            sensor_values={
                "diff_temp_buffer_temp": IdmWebSensorValue("20.1°C", 20.1, "°C"),
                "diff_temp_reference_temp": IdmWebSensorValue("40.3°C", 40.3, "°C"),
                "diff_temp_pump_signal": IdmWebSensorValue("35.5%", 35.5, "%"),
                "hgl_mixer_signal": IdmWebSensorValue("2.0V", 2.0, "V"),
                "valve_heating_cooling": IdmWebSensorValue("Heizen", "Heizen"),
            },
        )

        entry = MagicMock()
        entry.runtime_data.coordinator = coord
        entry.options = {}

        added_entities = []
        async_add = MagicMock(side_effect=lambda entities: added_entities.extend(entities))

        await async_setup_entry(MagicMock(), entry, async_add)

        web_entities = {
            entity.entity_description.key: entity for entity in added_entities if isinstance(entity, IdmWebSensor)
        }
        buffer_sensor = web_entities["web_diff_temp_buffer_temp"]
        assert buffer_sensor.native_value == 20.1
        assert buffer_sensor.entity_description.native_unit_of_measurement == "°C"
        reference = web_entities["web_diff_temp_reference_temp"]
        assert reference.entity_description.native_unit_of_measurement == "°C"
        pump_signal = web_entities["web_diff_temp_pump_signal"]
        assert pump_signal.entity_description.native_unit_of_measurement == "%"
        mixer = web_entities["web_hgl_mixer_signal"]
        assert mixer.entity_description.native_unit_of_measurement == "V"
        # The M61 valve passes the controller's own wording through as text.
        valve = web_entities["web_valve_heating_cooling"]
        assert valve.native_value == "Heizen"
        assert valve.entity_description.native_unit_of_measurement is None


class TestIdmBinarySensor:
    def test_is_on_true(self):
        from custom_components.idm_heatpump.binary_sensor import IdmBinarySensor

        coord = _make_coordinator(data={"fault": 1})
        reg = _make_register("fault")
        sensor = IdmBinarySensor(coord, reg, _make_desc("fault"))
        assert sensor.is_on is True

    def test_is_on_false(self):
        from custom_components.idm_heatpump.binary_sensor import IdmBinarySensor

        coord = _make_coordinator(data={"fault": 0})
        reg = _make_register("fault")
        sensor = IdmBinarySensor(coord, reg, _make_desc("fault"))
        assert sensor.is_on is False

    def test_is_on_none_returns_false(self):
        from custom_components.idm_heatpump.binary_sensor import IdmBinarySensor

        coord = _make_coordinator(data={})
        reg = _make_register("fault")
        sensor = IdmBinarySensor(coord, reg, _make_desc("fault"))
        assert sensor.is_on is False

    def test_is_on_false_when_data_is_none(self):
        from custom_components.idm_heatpump.binary_sensor import IdmBinarySensor

        coord = _make_coordinator(data=None)
        reg = _make_register("fault")
        sensor = IdmBinarySensor(coord, reg, _make_desc("fault"))
        assert sensor.is_on is False


class TestBinarySensorAsyncSetupEntry:
    async def test_creates_entities(self):
        from custom_components.idm_heatpump.binary_sensor import async_setup_entry

        coord = _make_coordinator()
        coord.web_enabled = False
        coord.binary_sensor_descriptions = [
            {"register": _make_register("fault"), "description": _make_desc("fault")},
        ]

        entry = MagicMock()
        entry.runtime_data.coordinator = coord

        added = []
        async_add = MagicMock(side_effect=lambda e: added.extend(e))
        await async_setup_entry(MagicMock(), entry, async_add)
        # The fault register plus the always-present write-protection diagnostic.
        assert len(added) == 2

    async def test_skips_missing_entities_when_hide_unused_enabled(self):
        from custom_components.idm_heatpump.binary_sensor import async_setup_entry

        coord = _make_coordinator(data={"other_fault": 0}, hide_unused=True)
        coord.web_enabled = False
        coord.binary_sensor_descriptions = [
            {"register": _make_register("fault"), "description": _make_desc("fault")},
        ]

        entry = MagicMock()
        entry.runtime_data.coordinator = coord

        added = []
        async_add = MagicMock(side_effect=lambda e: added.extend(e))
        await async_setup_entry(MagicMock(), entry, async_add)
        # Only the always-present write-protection diagnostic remains.
        assert _unique_ids(added) == ["test_entry_write_protection_active"]

    async def test_empty_descriptions(self):
        from custom_components.idm_heatpump.binary_sensor import async_setup_entry

        coord = _make_coordinator()
        coord.web_enabled = False
        coord.binary_sensor_descriptions = []

        entry = MagicMock()
        entry.runtime_data.coordinator = coord

        added = []
        async_add = MagicMock(side_effect=lambda e: added.extend(e))
        await async_setup_entry(MagicMock(), entry, async_add)
        # The always-present write-protection diagnostic.
        assert len(added) == 1

    async def test_adds_pv_surplus_operation_entity(self):
        """Issue #353: the derived PV surplus binary sensor joins the platform."""
        from custom_components.idm_heatpump.binary_sensor import async_setup_entry

        coord = _make_coordinator(data={"pv_surplus": 1.5, "hp_operating_mode": 1})
        coord.web_enabled = False
        coord.binary_sensor_descriptions = []

        entry = MagicMock()
        entry.runtime_data.coordinator = coord

        added = []
        async_add = MagicMock(side_effect=lambda e: added.extend(e))
        await async_setup_entry(MagicMock(), entry, async_add)

        surplus = next(e for e in added if e._attr_unique_id == "test_entry_calculated_pv_surplus_operation")
        assert surplus.is_on is True

    async def test_sorts_entities_into_functional_blocks(self):
        from custom_components.idm_heatpump.binary_sensor import async_setup_entry

        coord = _make_coordinator()
        coord.web_enabled = False
        coord.binary_sensor_descriptions = [
            {"register": _make_register("pv_surplus", address=1003), "description": _make_desc("pv_surplus")},
            {
                "register": _make_register("hotwater_station_flow_switch", address=1002),
                "description": _make_desc("hotwater_station_flow_switch"),
            },
            {
                "register": _make_register("failure_eheating", address=1001),
                "description": _make_desc("failure_eheating"),
            },
        ]

        entry = MagicMock()
        entry.runtime_data.coordinator = coord

        added = []
        async_add = MagicMock(side_effect=lambda e: added.extend(e))
        await async_setup_entry(MagicMock(), entry, async_add)
        assert _unique_ids(added) == [
            "test_entry_failure_eheating",
            "test_entry_hotwater_station_flow_switch",
            "test_entry_pv_surplus",
            # The write-protection diagnostic joins every entry, last.
            "test_entry_write_protection_active",
        ]


# ---------------------------------------------------------------------------
# Number platform
# ---------------------------------------------------------------------------


class TestIdmNumber:
    def test_native_value(self):
        from custom_components.idm_heatpump.number import IdmNumber

        coord = _make_coordinator(data={"dhw_target": 48.0})
        reg = _make_register("dhw_target", writable=True)
        num = IdmNumber(coord, reg, _make_desc("dhw_target"))
        assert num.native_value == 48.0

    def test_handle_coordinator_update_logs_sentinel_readback(self, caplog):
        """A sentinel readback on a writable control is logged once per poll cycle.

        The controller occasionally erases a GLT RAM input between two
        forwarding writes; the entity then reports unknown for that sample.
        The debug line makes those events countable against the write
        cadence instead of leaving them visible only as graph dips (#493).
        """
        import logging as logging_module

        from custom_components.idm_heatpump.number import IdmNumber

        coord = _make_coordinator(data={"dhw_target": -1})
        coord.unused_registers = {"dhw_target"}
        reg = _make_register("dhw_target", writable=True)
        num = IdmNumber(coord, reg, _make_desc("dhw_target"))
        assert num.native_value is None

        with caplog.at_level(logging_module.DEBUG, logger="custom_components.idm_heatpump.number"):
            num._handle_coordinator_update()

        assert any("unset sentinel" in record.message and "dhw_target" in record.message for record in caplog.records)

    def test_handle_coordinator_update_stays_silent_on_healthy_readback(self, caplog):
        """A healthy readback must not produce sentinel debug lines."""
        import logging as logging_module

        from custom_components.idm_heatpump.number import IdmNumber

        coord = _make_coordinator(data={"dhw_target": 48.0})
        reg = _make_register("dhw_target", writable=True)
        num = IdmNumber(coord, reg, _make_desc("dhw_target"))

        with caplog.at_level(logging_module.DEBUG, logger="custom_components.idm_heatpump.number"):
            num._handle_coordinator_update()

        assert not any("unset sentinel" in record.message for record in caplog.records)

    def test_handle_coordinator_update_logs_an_unset_control_once(self, caplog):
        """An unset readback is logged once, not on every listener notification.

        The coordinator notifies its listeners after every poll, every web
        refresh and every successful write. A register that is never forwarded
        stays unset, so logging on each notification repeated the same line
        for it on every update (#805).
        """
        import logging as logging_module

        from custom_components.idm_heatpump.number import IdmNumber

        coord = _make_coordinator(data={"dhw_target": -1})
        coord.unused_registers = {"dhw_target"}
        reg = _make_register("dhw_target", writable=True)
        num = IdmNumber(coord, reg, _make_desc("dhw_target"))

        with caplog.at_level(logging_module.DEBUG, logger="custom_components.idm_heatpump.number"):
            for _ in range(5):
                num._handle_coordinator_update()

        assert sum(1 for record in caplog.records if "unset sentinel" in record.message) == 1

    def test_handle_coordinator_update_logs_each_erase_of_a_forwarded_value(self, caplog):
        """Turning unset again is the countable event: one line per erase (#493)."""
        import logging as logging_module

        from custom_components.idm_heatpump.number import IdmNumber

        def sentinel() -> None:
            coord.data = {"dhw_target": -1}
            coord.unused_registers = {"dhw_target"}

        def forwarded(value: float) -> None:
            coord.data = {"dhw_target": value}
            coord.unused_registers = set()

        coord = _make_coordinator(data={"dhw_target": 48.0})
        reg = _make_register("dhw_target", writable=True)
        num = IdmNumber(coord, reg, _make_desc("dhw_target"))

        def sentinel_lines() -> int:
            return sum(1 for record in caplog.records if "unset sentinel" in record.message)

        with caplog.at_level(logging_module.DEBUG, logger="custom_components.idm_heatpump.number"):
            num._handle_coordinator_update()
            assert sentinel_lines() == 0
            sentinel()
            num._handle_coordinator_update()
            num._handle_coordinator_update()
            assert sentinel_lines() == 1
            forwarded(49.0)
            num._handle_coordinator_update()
            assert sentinel_lines() == 1
            sentinel()
            num._handle_coordinator_update()
            assert sentinel_lines() == 2

    def test_native_value_none_when_data_is_none(self):
        from custom_components.idm_heatpump.number import IdmNumber

        coord = _make_coordinator(data=None)
        reg = _make_register("dhw_target", writable=True)
        num = IdmNumber(coord, reg, _make_desc("dhw_target"))
        assert num.native_value is None

    def test_native_value_none_when_missing(self):
        from custom_components.idm_heatpump.number import IdmNumber

        coord = _make_coordinator(data={})
        reg = _make_register("dhw_target", writable=True)
        num = IdmNumber(coord, reg, _make_desc("dhw_target"))
        assert num.native_value is None

    def test_native_value_converts_to_float(self):
        from custom_components.idm_heatpump.number import IdmNumber

        coord = _make_coordinator(data={"dhw_target": 48})
        reg = _make_register("dhw_target", writable=True)
        num = IdmNumber(coord, reg, _make_desc("dhw_target"))
        assert isinstance(num.native_value, float)
        assert num.native_value == 48.0

    def test_native_value_none_for_a_boolean_readback(self):
        """A web value bridged into the snapshot as a boolean is a state flag,
        never a setpoint the UI may prefill with 1.0/0.0."""
        from custom_components.idm_heatpump.number import IdmNumber

        coord = _make_coordinator(data={"dhw_target": True})
        reg = _make_register("dhw_target", writable=True)
        num = IdmNumber(coord, reg, _make_desc("dhw_target"))
        assert num.native_value is None

    def test_native_value_none_for_an_unparsable_text_readback(self):
        """A text placeholder in the snapshot reports unknown instead of crashing."""
        from custom_components.idm_heatpump.number import IdmNumber

        coord = _make_coordinator(data={"dhw_target": "keine Daten"})
        reg = _make_register("dhw_target", writable=True)
        num = IdmNumber(coord, reg, _make_desc("dhw_target"))
        assert num.native_value is None

    async def test_async_set_native_value(self):
        from custom_components.idm_heatpump.number import IdmNumber

        coord = _make_coordinator(data={"dhw_target": 48.0})
        reg = _make_register("dhw_target", writable=True)
        num = IdmNumber(coord, reg, _make_desc("dhw_target"))
        await num.async_set_native_value(55.0)
        coord.async_write_register.assert_called_once_with(reg, 55.0)

    async def test_async_set_native_value_raises_on_error(self):
        from homeassistant.exceptions import HomeAssistantError

        from custom_components.idm_heatpump.number import IdmNumber

        coord = _make_coordinator()
        coord.async_write_register = AsyncMock(side_effect=Exception("write failed"))
        reg = _make_register("dhw_target", writable=True)
        num = IdmNumber(coord, reg, _make_desc("dhw_target"))
        with pytest.raises(HomeAssistantError) as exc_info:
            await num.async_set_native_value(55.0)
        # Centralized write-error helper must raise with the write_failed key
        # so the UI shows a translated message.
        assert exc_info.value.translation_key == "write_failed"
        assert exc_info.value.translation_placeholders == {
            "register": "dhw_target",
            "detail": "Exception: write failed",
        }

    async def test_translated_coordinator_error_is_not_replaced(self):
        """An already-actionable error must survive the platform write helper.

        The coordinator raises a translated ``HomeAssistantError`` for the write
        cooldown that names the remaining wait. Reclassifying it into the
        generic ``write_failed`` key threw that away and left the user without
        the actual reason (#237).
        """
        from homeassistant.exceptions import HomeAssistantError

        from custom_components.idm_heatpump.number import IdmNumber

        cooldown_error = HomeAssistantError(
            translation_domain="idm_heatpump",
            translation_key="write_cooldown_active",
            translation_placeholders={"register": "dhw_target", "remaining": "2.3", "cooldown": "5"},
        )
        coord = _make_coordinator()
        coord.async_write_register = AsyncMock(side_effect=cooldown_error)
        reg = _make_register("dhw_target", writable=True)
        num = IdmNumber(coord, reg, _make_desc("dhw_target"))

        with pytest.raises(HomeAssistantError) as exc_info:
            await num.async_set_native_value(55.0)

        assert exc_info.value is cooldown_error
        assert exc_info.value.translation_key == "write_cooldown_active"
        assert exc_info.value.translation_placeholders == {
            "register": "dhw_target",
            "remaining": "2.3",
            "cooldown": "5",
        }

    def test_glt_measurement_number_gets_unique_id_suffix(self):
        # GLT-Messwerte existieren zusätzlich als Sensor — die Number braucht
        # ein "_set"-Suffix, damit die unique_ids nicht kollidieren.
        from custom_components.idm_heatpump.number import IdmNumber

        coord = _make_coordinator(data={"pv_surplus": 1.5})
        reg = _make_register("pv_surplus", writable=True)
        num = IdmNumber(coord, reg, _make_desc("pv_surplus"))
        assert num._attr_unique_id.endswith("pv_surplus_set")

    def test_regular_number_keeps_unique_id(self):
        from custom_components.idm_heatpump.number import IdmNumber

        coord = _make_coordinator(data={"dhw_target": 48.0})
        reg = _make_register("dhw_target", writable=True)
        num = IdmNumber(coord, reg, _make_desc("dhw_target"))
        assert num._attr_unique_id.endswith("dhw_target")
        assert not num._attr_unique_id.endswith("_set")


class TestNumberAsyncSetupEntry:
    async def test_creates_entities(self):
        from custom_components.idm_heatpump.number import async_setup_entry

        coord = _make_coordinator()
        coord.number_descriptions = [
            {"register": _make_register("dhw_target", writable=True), "description": _make_desc("dhw_target")},
        ]

        entry = MagicMock()
        entry.runtime_data.coordinator = coord

        added = []
        async_add = MagicMock(side_effect=lambda e: added.extend(e))
        await async_setup_entry(MagicMock(), entry, async_add)
        assert len(added) == 1

    async def test_creates_writable_entity_under_sentinel_when_hide_unused_enabled(self):
        # #172: a writable target present in the poll dataset is still created
        # when hide_unused is enabled, even if its value is an unset sentinel.
        from custom_components.idm_heatpump.number import async_setup_entry

        coord = _make_coordinator(data={"dhw_target": 65535}, hide_unused=True)
        coord.is_register_unused = MagicMock(return_value=True)
        coord.number_descriptions = [
            {"register": _make_register("dhw_target", writable=True), "description": _make_desc("dhw_target")},
        ]

        entry = MagicMock()
        entry.runtime_data.coordinator = coord

        added = []
        async_add = MagicMock(side_effect=lambda e: added.extend(e))
        await async_setup_entry(MagicMock(), entry, async_add)
        assert len(added) == 1

    async def test_skips_absent_register_when_hide_unused_enabled(self):
        # A writable register missing from a non-empty poll dataset is NOT created.
        from custom_components.idm_heatpump.number import async_setup_entry

        coord = _make_coordinator(data={"other_register": 1}, hide_unused=True)
        coord.number_descriptions = [
            {"register": _make_register("dhw_target", writable=True), "description": _make_desc("dhw_target")},
        ]

        entry = MagicMock()
        entry.runtime_data.coordinator = coord

        added = []
        async_add = MagicMock(side_effect=lambda e: added.extend(e))
        await async_setup_entry(MagicMock(), entry, async_add)
        assert added == []

    async def test_sorts_entities_into_functional_blocks(self):
        from custom_components.idm_heatpump.number import async_setup_entry

        coord = _make_coordinator()
        coord.number_descriptions = [
            {
                "register": _make_register("pv_surplus", address=1003, writable=True),
                "description": _make_desc("pv_surplus"),
            },
            {
                "register": _make_register("hotwater_temperature", address=1002, writable=True),
                "description": _make_desc("hotwater_temperature"),
            },
            {
                "register": _make_register("enable_cooling", address=1001, writable=True),
                "description": _make_desc("enable_cooling"),
            },
        ]

        entry = MagicMock()
        entry.runtime_data.coordinator = coord

        added = []
        async_add = MagicMock(side_effect=lambda e: added.extend(e))
        await async_setup_entry(MagicMock(), entry, async_add)
        assert _unique_ids(added) == [
            "test_entry_enable_cooling",
            "test_entry_hotwater_temperature",
            "test_entry_pv_surplus_set",
        ]


# ---------------------------------------------------------------------------
# Select platform
# ---------------------------------------------------------------------------


class TestIdmSelect:
    def test_init_sets_options(self):
        from custom_components.idm_heatpump.select import IdmSelect

        enum_opts = {0: "Standby", 1: "Automatic", 2: "Away"}
        coord = _make_coordinator()
        reg = _make_register("system_mode", writable=True, enum_options=enum_opts)
        sel = IdmSelect(coord, reg, _make_desc("system_mode"))
        # system_mode uses slug map, so options are slug keys
        assert set(sel._attr_options) == {
            "standby",
            "automatic",
            "absent",
            "holiday",
            "hot_water_only",
            "heating_cooling_only",
        }

    def test_current_option_found(self):
        from custom_components.idm_heatpump.select import IdmSelect

        enum_opts = {0: "Standby", 1: "Automatic"}
        coord = _make_coordinator(data={"system_mode": 1})
        reg = _make_register("system_mode", enum_options=enum_opts)
        sel = IdmSelect(coord, reg, _make_desc("system_mode"))
        # system_mode uses slug map, so current_option returns slug key
        assert sel.current_option == "automatic"

    def test_current_option_none_when_missing(self):
        from custom_components.idm_heatpump.select import IdmSelect

        enum_opts = {0: "Standby"}
        coord = _make_coordinator(data={})
        reg = _make_register("system_mode", enum_options=enum_opts)
        sel = IdmSelect(coord, reg, _make_desc("system_mode"))
        assert sel.current_option is None

    def test_current_option_none_when_raw_none(self):
        from custom_components.idm_heatpump.select import IdmSelect

        enum_opts = {0: "Standby"}
        coord = _make_coordinator(data={"system_mode": None})
        reg = _make_register("system_mode", enum_options=enum_opts)
        sel = IdmSelect(coord, reg, _make_desc("system_mode"))
        assert sel.current_option is None

    def test_option_to_value(self):
        from custom_components.idm_heatpump.select import IdmSelect

        enum_opts = {0: "Standby", 1: "Automatic"}
        coord = _make_coordinator()
        reg = _make_register("system_mode", enum_options=enum_opts)
        sel = IdmSelect(coord, reg, _make_desc("system_mode"))
        # system_mode uses slug map, so option key is the slug
        assert sel._option_to_value("automatic") == 1

    def test_option_to_value_accepts_uppercase_slug(self):
        from custom_components.idm_heatpump.select import IdmSelect

        enum_opts = {0: "Standby", 1: "Automatic"}
        coord = _make_coordinator()
        reg = _make_register("system_mode", enum_options=enum_opts)
        sel = IdmSelect(coord, reg, _make_desc("system_mode"))
        assert sel._option_to_value("AUTOMATIC") == 1

    def test_exclude_from_write_is_honored_without_a_slug_map(self):
        """A writable enum register with no translation slug map must still
        drop exclude_from_write values from its options, matching what
        library_adapter.py's own description builder already filters out.
        """
        from custom_components.idm_heatpump.select import IdmSelect

        reg = RegisterDef(
            address=100,
            datatype=DataType.UCHAR,
            name="not_a_slug_mapped_register",
            writable=True,
            enum_options={0: "Normal", 255: "Reserved"},
            exclude_from_write={255},
        )
        coord = _make_coordinator()
        sel = IdmSelect(coord, reg, _make_desc("not_a_slug_mapped_register"))

        assert sel._attr_options == ["Normal"]

    def test_option_to_value_skips_excluded_write_values_without_a_slug_map(self):
        """Without a slug map the reverse lookup must skip excluded enum values:
        the reserved value stays selectable nowhere and rejects the write."""
        from custom_components.idm_heatpump.select import IdmSelect

        reg = RegisterDef(
            address=100,
            datatype=DataType.UCHAR,
            name="not_a_slug_mapped_register",
            writable=True,
            enum_options={0: "Normal", 255: "Reserved"},
            exclude_from_write={255},
        )
        coord = _make_coordinator()
        sel = IdmSelect(coord, reg, _make_desc("not_a_slug_mapped_register"))

        assert sel._option_to_value("normal") == 0
        with pytest.raises(ValueError, match="Unknown option"):
            sel._option_to_value("reserved")

    def test_room_mode_automatic_uses_stable_slug_value(self):
        from custom_components.idm_heatpump.select import IdmSelect

        enum_opts = {0: "Off", 1: "Automatic", 2: "Eco"}
        coord = _make_coordinator()
        reg = _make_register("zm0_room1_mode", enum_options=enum_opts)
        sel = IdmSelect(coord, reg, _make_desc("zm0_room1_mode"))
        assert sel._option_to_value("automatic") == 1
        assert sel._option_to_value("AUTOMATIC") == 1

    def test_option_to_value_raises_on_unknown(self):
        from custom_components.idm_heatpump.select import IdmSelect

        enum_opts = {0: "Standby"}
        coord = _make_coordinator()
        reg = _make_register("system_mode", enum_options=enum_opts)
        sel = IdmSelect(coord, reg, _make_desc("system_mode"))
        with pytest.raises(ValueError):
            sel._option_to_value("NonExistent")

    def test_register_without_options_has_no_choices(self):
        from custom_components.idm_heatpump.select import IdmSelect

        coord = _make_coordinator()
        reg = _make_register("not_a_slug_mapped_register", writable=True)
        sel = IdmSelect(coord, reg, _make_desc("not_a_slug_mapped_register"))

        assert sel._attr_options == []
        with pytest.raises(ValueError, match="No options defined"):
            sel._option_to_value("Normal")

    def test_a_non_numeric_raw_value_has_no_current_option(self):
        from custom_components.idm_heatpump.select import IdmSelect

        coord = _make_coordinator(data={"system_mode": "not a number"})
        reg = _make_register("system_mode", enum_options={0: "Standby"})
        sel = IdmSelect(coord, reg, _make_desc("system_mode"))

        assert sel.current_option is None

    def test_registers_without_a_slug_map_use_their_library_options(self):
        from custom_components.idm_heatpump.select import IdmSelect

        coord = _make_coordinator(data={"not_a_slug_mapped_register": 1})
        reg = _make_register("not_a_slug_mapped_register", writable=True, enum_options={0: "Normal", 1: "Boost"})
        sel = IdmSelect(coord, reg, _make_desc("not_a_slug_mapped_register"))

        assert sel.current_option == "Boost"
        assert sel._option_to_value("boost") == 1
        with pytest.raises(ValueError, match="Unknown option"):
            sel._option_to_value("Nope")

    def test_a_register_without_options_reports_no_current_option(self):
        from custom_components.idm_heatpump.select import IdmSelect

        coord = _make_coordinator(data={"not_a_slug_mapped_register": 1})
        reg = _make_register("not_a_slug_mapped_register", writable=True)
        sel = IdmSelect(coord, reg, _make_desc("not_a_slug_mapped_register"))

        assert sel.current_option is None

    async def test_async_select_option(self):
        from custom_components.idm_heatpump.select import IdmSelect

        enum_opts = {0: "Standby", 1: "Automatic"}
        coord = _make_coordinator(data={"system_mode": 0})
        reg = _make_register("system_mode", writable=True, enum_options=enum_opts)
        sel = IdmSelect(coord, reg, _make_desc("system_mode"))
        # system_mode uses slug map, so option key is the slug
        await sel.async_select_option("automatic")
        coord.async_write_register.assert_called_once_with(reg, 1)

    async def test_async_select_option_raises_on_error(self):
        from homeassistant.exceptions import HomeAssistantError

        from custom_components.idm_heatpump.select import IdmSelect

        enum_opts = {0: "Standby", 1: "Automatic"}
        coord = _make_coordinator()
        coord.async_write_register = AsyncMock(side_effect=Exception("write error"))
        reg = _make_register("system_mode", writable=True, enum_options=enum_opts)
        sel = IdmSelect(coord, reg, _make_desc("system_mode"))
        with pytest.raises(HomeAssistantError):
            await sel.async_select_option("automatic")


class TestSelectAsyncSetupEntry:
    async def test_creates_entities_with_enum(self):
        from custom_components.idm_heatpump.select import async_setup_entry

        coord = _make_coordinator()
        enum_opts = {0: "Standby", 1: "Auto"}
        coord.select_descriptions = [
            {"register": _make_register("mode", enum_options=enum_opts), "description": _make_desc("mode")},
        ]

        entry = MagicMock()
        entry.runtime_data.coordinator = coord

        added = []
        async_add = MagicMock(side_effect=lambda e: added.extend(e))
        await async_setup_entry(MagicMock(), entry, async_add)
        assert len(added) == 1

    async def test_skips_missing_entities_when_hide_unused_enabled(self):
        from custom_components.idm_heatpump.select import async_setup_entry

        coord = _make_coordinator(data={"system_mode": 1}, hide_unused=True)
        enum_opts = {0: "Standby", 1: "Auto"}
        coord.select_descriptions = [
            {"register": _make_register("missing_mode", enum_options=enum_opts), "description": _make_desc("mode")},
        ]

        entry = MagicMock()
        entry.runtime_data.coordinator = coord

        added = []
        async_add = MagicMock(side_effect=lambda e: added.extend(e))
        await async_setup_entry(MagicMock(), entry, async_add)
        assert added == []

    async def test_excludes_entries_without_enum(self):
        from custom_components.idm_heatpump.select import async_setup_entry

        coord = _make_coordinator()
        coord.select_descriptions = [
            # No enum_options -> should be excluded
            {"register": _make_register("temp"), "description": _make_desc("temp")},
        ]

        entry = MagicMock()
        entry.runtime_data.coordinator = coord

        added = []
        async_add = MagicMock(side_effect=lambda e: added.extend(e))
        await async_setup_entry(MagicMock(), entry, async_add)
        assert len(added) == 0

    async def test_sorts_entities_into_functional_blocks(self):
        from custom_components.idm_heatpump.select import async_setup_entry

        enum_opts = {0: "Off", 1: "On"}
        coord = _make_coordinator()
        coord.select_descriptions = [
            {
                "register": _make_register("hc_a_mode", address=1002, enum_options=enum_opts),
                "description": _make_desc("hc_a_mode"),
            },
            {
                "register": _make_register("system_mode", address=1001, enum_options=enum_opts),
                "description": _make_desc("system_mode"),
            },
            {
                "register": _make_register("zm1_room1_mode", address=1003, enum_options=enum_opts),
                "description": _make_desc("zm1_room1_mode"),
            },
        ]

        entry = MagicMock()
        entry.runtime_data.coordinator = coord

        added = []
        async_add = MagicMock(side_effect=lambda e: added.extend(e))
        await async_setup_entry(MagicMock(), entry, async_add)
        assert _unique_ids(added) == [
            "test_entry_system_mode",
            "test_entry_hc_a_mode",
            "test_entry_zm1_room1_mode",
        ]


# ---------------------------------------------------------------------------
# Switch platform
# ---------------------------------------------------------------------------


class TestIdmSwitch:
    def test_is_on_true(self):
        from custom_components.idm_heatpump.switch import IdmSwitch

        coord = _make_coordinator(data={"heating_request": 1})
        reg = _make_register("heating_request", writable=True)
        sw = IdmSwitch(coord, reg, _make_desc("heating_request"))
        assert sw.is_on is True

    def test_is_on_false(self):
        from custom_components.idm_heatpump.switch import IdmSwitch

        coord = _make_coordinator(data={"heating_request": 0})
        reg = _make_register("heating_request", writable=True)
        sw = IdmSwitch(coord, reg, _make_desc("heating_request"))
        assert sw.is_on is False

    def test_is_on_none_returns_false(self):
        from custom_components.idm_heatpump.switch import IdmSwitch

        coord = _make_coordinator(data={})
        reg = _make_register("heating_request", writable=True)
        sw = IdmSwitch(coord, reg, _make_desc("heating_request"))
        assert sw.is_on is False

    def test_is_on_false_when_data_is_none(self):
        from custom_components.idm_heatpump.switch import IdmSwitch

        coord = _make_coordinator(data=None)
        reg = _make_register("heating_request", writable=True)
        sw = IdmSwitch(coord, reg, _make_desc("heating_request"))
        assert sw.is_on is False

    async def test_async_turn_on(self):
        from custom_components.idm_heatpump.switch import IdmSwitch

        coord = _make_coordinator(data={"heating_request": 0})
        reg = _make_register("heating_request", writable=True)
        sw = IdmSwitch(coord, reg, _make_desc("heating_request"))
        await sw.async_turn_on()
        coord.async_write_register.assert_called_once_with(reg, True)

    async def test_async_turn_off(self):
        from custom_components.idm_heatpump.switch import IdmSwitch

        coord = _make_coordinator(data={"heating_request": 1})
        reg = _make_register("heating_request", writable=True)
        sw = IdmSwitch(coord, reg, _make_desc("heating_request"))
        await sw.async_turn_off()
        coord.async_write_register.assert_called_once_with(reg, False)

    async def test_async_turn_on_raises_on_error(self):
        from homeassistant.exceptions import HomeAssistantError

        from custom_components.idm_heatpump.switch import IdmSwitch

        coord = _make_coordinator()
        coord.async_write_register = AsyncMock(side_effect=Exception("write error"))
        reg = _make_register("heating_request", writable=True)
        sw = IdmSwitch(coord, reg, _make_desc("heating_request"))
        with pytest.raises(HomeAssistantError):
            await sw.async_turn_on()

    async def test_async_turn_off_raises_on_error(self):
        from homeassistant.exceptions import HomeAssistantError

        from custom_components.idm_heatpump.switch import IdmSwitch

        coord = _make_coordinator()
        coord.async_write_register = AsyncMock(side_effect=Exception("write error"))
        reg = _make_register("heating_request", writable=True)
        sw = IdmSwitch(coord, reg, _make_desc("heating_request"))
        with pytest.raises(HomeAssistantError):
            await sw.async_turn_off()


class TestSwitchAsyncSetupEntry:
    async def test_creates_entities(self):
        from custom_components.idm_heatpump.switch import async_setup_entry

        coord = _make_coordinator()
        coord.switch_descriptions = [
            {"register": _make_register("glt_heating", writable=True), "description": _make_desc("glt_heating")},
        ]

        entry = MagicMock()
        entry.runtime_data.coordinator = coord

        added = []
        async_add = MagicMock(side_effect=lambda e: added.extend(e))
        await async_setup_entry(MagicMock(), entry, async_add)
        assert len(added) == 1

    async def test_creates_forwarding_control_switches_with_the_forwarder(self):
        from custom_components.idm_heatpump.room_temp_forwarding import (
            RoomTempForwarder,
            RoomTempForwardingConfig,
        )
        from custom_components.idm_heatpump.switch import async_setup_entry

        coord = _make_coordinator()
        coord.switch_descriptions = []
        forwarder = RoomTempForwarder(
            MagicMock(),
            coord,
            RoomTempForwardingConfig(entities={"a": ["sensor.one", "sensor.two"]}, interval=300, tolerance=0.2),
            persist_key="idm_heatpump.room_forwarding.platform_test",
        )

        entry = MagicMock()
        entry.runtime_data.coordinator = coord
        entry.runtime_data.room_temp_forwarder = forwarder

        added = []
        async_add = MagicMock(side_effect=lambda e: added.extend(e))
        await async_setup_entry(MagicMock(), entry, async_add)
        # Master switch plus one switch per configured source.
        assert [type(entity).__name__ for entity in added] == [
            "IdmRoomForwardingMasterSwitch",
            "IdmRoomForwardingSourceSwitch",
            "IdmRoomForwardingSourceSwitch",
        ]

    async def test_creates_writable_entity_under_sentinel_when_hide_unused_enabled(self):
        # #172: a writable switch present in the poll dataset is still created
        # when hide_unused is enabled, even if its value is an unset sentinel (255).
        from custom_components.idm_heatpump.switch import async_setup_entry

        coord = _make_coordinator(data={"glt_heating": 255}, hide_unused=True)
        coord.is_register_unused = MagicMock(return_value=True)
        coord.switch_descriptions = [
            {"register": _make_register("glt_heating", writable=True), "description": _make_desc("glt_heating")},
        ]

        entry = MagicMock()
        entry.runtime_data.coordinator = coord

        added = []
        async_add = MagicMock(side_effect=lambda e: added.extend(e))
        await async_setup_entry(MagicMock(), entry, async_add)
        assert len(added) == 1

    async def test_sorts_entities_into_functional_blocks(self):
        from custom_components.idm_heatpump.switch import async_setup_entry

        coord = _make_coordinator()
        coord.switch_descriptions = [
            {
                "register": _make_register("pv_surplus", address=1003, writable=True),
                "description": _make_desc("pv_surplus"),
            },
            {
                "register": _make_register("external_request", address=1001, writable=True),
                "description": _make_desc("external_request"),
            },
            {
                "register": _make_register("hotwater_circulation_pump", address=1002, writable=True),
                "description": _make_desc("hotwater_circulation_pump"),
            },
        ]

        entry = MagicMock()
        entry.runtime_data.coordinator = coord

        added = []
        async_add = MagicMock(side_effect=lambda e: added.extend(e))
        await async_setup_entry(MagicMock(), entry, async_add)
        assert _unique_ids(added) == [
            "test_entry_external_request",
            "test_entry_hotwater_circulation_pump",
            "test_entry_pv_surplus",
        ]


class TestWritableControlSentinelState:
    """A writable control reports unknown (None) state under a sentinel and stays available."""

    async def test_battery_number_can_recover_after_forwarding_stops(self) -> None:
        """Issue #493: an unset GLT input remains writable with its real limits."""
        from idm_heatpump.registers import get_register

        from custom_components.idm_heatpump.number import IdmNumber
        from custom_components.idm_heatpump.sensor import IdmSensor

        reg = get_register("battery_soc")
        coord = _make_coordinator(data={reg.name: 60.0}, hide_unused=True)
        coord.is_register_unused = MagicMock(side_effect=lambda name, value: value in reg.effective_sentinel_values)
        number = IdmNumber(coord, reg, _make_desc(reg.name))
        sensor = IdmSensor(coord, reg, _make_desc(reg.name))
        assert number.available is True
        assert sensor.available is True

        coord.data[reg.name] = -1.0
        coord.unused_registers = {reg.name}
        assert number.available is True
        assert number.native_value is None
        assert sensor.available is False
        await number.async_set_native_value(61.0)
        coord.async_write_register.assert_awaited_once_with(reg, 61.0)

        coord.data[reg.name] = 61.0
        coord.unused_registers.clear()
        assert number.available is True
        assert number.native_value == 61.0
        assert sensor.available is True

        coord.data[reg.name] = 101.0
        assert number.available is False

        coord.data.clear()
        assert number.available is False

    def test_number_native_value_none_under_sentinel_and_available(self):
        from custom_components.idm_heatpump.number import IdmNumber

        coord = _make_coordinator(data={"dhw_target": 65535}, hide_unused=True)
        coord.is_register_unused = MagicMock(return_value=True)
        coord.unused_registers = {"dhw_target"}
        reg = _make_register("dhw_target", writable=True)
        num = IdmNumber(coord, reg, _make_desc("dhw_target"))
        assert num.is_writable_control() is True
        assert num.native_value is None
        assert num.available is True

    def test_switch_is_on_none_under_sentinel_255_and_available(self):
        from custom_components.idm_heatpump.switch import IdmSwitch

        coord = _make_coordinator(data={"glt_heating": 255}, hide_unused=True)
        coord.is_register_unused = MagicMock(return_value=True)
        coord.unused_registers = {"glt_heating"}
        reg = _make_register("glt_heating", writable=True)
        sw = IdmSwitch(coord, reg, _make_desc("glt_heating"))
        assert sw.is_on is None
        assert sw.available is True

    def test_select_current_option_none_under_sentinel(self):
        from custom_components.idm_heatpump.select import IdmSelect

        enum_opts = {0: "Standby", 1: "Automatic"}
        coord = _make_coordinator(data={"system_mode": 65535}, hide_unused=True)
        coord.is_register_unused = MagicMock(return_value=True)
        coord.unused_registers = {"system_mode"}
        reg = _make_register("system_mode", writable=True, enum_options=enum_opts)
        sel = IdmSelect(coord, reg, _make_desc("system_mode"))
        assert sel.current_option is None

    def test_number_shows_real_value_when_not_sentinel(self):
        from custom_components.idm_heatpump.number import IdmNumber

        coord = _make_coordinator(data={"dhw_target": 48.0}, hide_unused=True)
        reg = _make_register("dhw_target", writable=True)
        num = IdmNumber(coord, reg, _make_desc("dhw_target"))
        assert num.native_value == 48.0


class TestClassifySetpoints170:
    """MODEL-01: separates #172-resolved setpoints from a genuine model-exclusion defect."""

    async def test_supported_setpoint_created_under_sentinel(self):
        # The #170 setpoints are writable; when model-supported (present in the
        # poll dataset), the #172 fix keeps them as addressable write targets.
        from custom_components.idm_heatpump.number import async_setup_entry

        coord = _make_coordinator(data={"pv_surplus": -1.0}, hide_unused=True)
        coord.is_register_unused = MagicMock(return_value=True)
        coord.number_descriptions = [
            {"register": _make_register("pv_surplus", writable=True), "description": _make_desc("pv_surplus")},
        ]
        entry = MagicMock()
        entry.runtime_data.coordinator = coord
        added = []
        async_add = MagicMock(side_effect=lambda e: added.extend(e))
        await async_setup_entry(MagicMock(), entry, async_add)
        assert len(added) == 1

    async def test_excluded_setpoint_absent_when_not_in_dataset(self):
        # When the register is not part of the detected model's poll dataset, the
        # entity is NOT created — a detection defect stays observable and separable
        # from the #172 filter behavior.
        from custom_components.idm_heatpump.number import async_setup_entry

        coord = _make_coordinator(data={"unrelated": 1.0}, hide_unused=True)
        coord.number_descriptions = [
            {"register": _make_register("pv_surplus", writable=True), "description": _make_desc("pv_surplus")},
        ]
        entry = MagicMock()
        entry.runtime_data.coordinator = coord
        added = []
        async_add = MagicMock(side_effect=lambda e: added.extend(e))
        await async_setup_entry(MagicMock(), entry, async_add)
        assert added == []


class TestConfiguredHeatingCircuitEntities:
    """A circuit the user enabled must not lose its sensors to one unlucky poll.

    Entities are only built while the config entry loads. A circuit enabled
    through the options flow typically still reports its unused sentinel in that
    very snapshot, which used to drop its read-only sensors permanently — the
    circuit's writable controls appeared, its flow, room and setpoint
    temperatures did not.
    """

    def test_read_only_registers_of_a_configured_circuit_are_created_under_a_sentinel(self):
        from custom_components.idm_heatpump.entity import should_add_entity

        coord = _make_coordinator(
            data={"hc_d_flow_temp": UNUSED_VALUE, "hc_d_setpoint_flow_temp": UNUSED_VALUE},
            hide_unused=True,
        )
        coord.config_entry.options = {"heating_circuits": ["a", "d"]}
        coord.active_registers = []
        assert coord.is_register_unused("hc_d_flow_temp", UNUSED_VALUE) is True

        for name in ("hc_d_flow_temp", "hc_d_setpoint_flow_temp"):
            assert should_add_entity(coord, _make_register(name)) is True, name

    def test_registers_of_an_unconfigured_circuit_stay_hidden(self):
        from custom_components.idm_heatpump.entity import should_add_entity

        coord = _make_coordinator(data={"hc_b_flow_temp": UNUSED_VALUE}, hide_unused=True)
        coord.config_entry.options = {"heating_circuits": ["a", "d"]}
        coord.active_registers = []

        assert should_add_entity(coord, _make_register("hc_b_flow_temp")) is False

    def test_unsupported_circuit_registers_are_never_created(self):
        from custom_components.idm_heatpump.entity import should_add_entity

        coord = _make_coordinator(data={"hc_d_room_temp": UNUSED_VALUE}, hide_unused=True)
        coord.config_entry.options = {"heating_circuits": ["a", "d"]}
        coord.active_registers = []
        coord.unsupported_registers = {"hc_d_room_temp"}

        assert should_add_entity(coord, _make_register("hc_d_room_temp")) is False

    def test_non_circuit_registers_keep_the_unchanged_filter(self):
        from custom_components.idm_heatpump.entity import should_add_entity

        coord = _make_coordinator(data={"unrelated_input": UNUSED_VALUE}, hide_unused=True)
        coord.config_entry.options = {"heating_circuits": ["a", "d"]}
        coord.active_registers = []

        assert should_add_entity(coord, _make_register("unrelated_input")) is False


class TestDualExposedGlt:
    """GLT entities survive unset startup readings and recover without reload."""

    async def test_number_and_sensor_created_under_same_sentinel(self):
        from custom_components.idm_heatpump.entity import should_add_entity
        from custom_components.idm_heatpump.number import async_setup_entry as number_setup

        coord = _make_coordinator(data={"pv_surplus": UNUSED_VALUE}, hide_unused=True)
        assert coord.is_register_unused("pv_surplus", UNUSED_VALUE) is True

        # Keep the sensor so later valid controller readings can recover it.
        sensor_reg = _make_register("pv_surplus", writable=False)
        assert should_add_entity(coord, sensor_reg) is True

        # Number side (writable "Vorgabe"): still created and gets the dual-exposed "_set" suffix.
        coord.number_descriptions = [
            {"register": _make_register("pv_surplus", writable=True), "description": _make_desc("pv_surplus")},
        ]
        entry = MagicMock()
        entry.runtime_data.coordinator = coord
        added = []
        async_add = MagicMock(side_effect=lambda e: added.extend(e))
        await number_setup(MagicMock(), entry, async_add)
        assert len(added) == 1
        assert added[0]._attr_unique_id.endswith("pv_surplus_set")

    @pytest.mark.parametrize("forwarding", [False, True])
    def test_battery_sensor_recovers_after_unset_startup(self, forwarding):
        from custom_components.idm_heatpump.entity import should_add_entity
        from custom_components.idm_heatpump.sensor import IdmSensor

        coord = _make_coordinator(data={"battery_soc": -1}, hide_unused=True)
        coord.config_entry.options = {"external_power_forwarding": forwarding}
        reg = _make_register("battery_soc", writable=True, datatype=DataType.INT16)
        assert should_add_entity(coord, reg)
        sensor = IdmSensor(coord, reg, _make_desc("battery_soc"))
        unique_id = sensor._attr_unique_id
        assert not sensor.available
        coord.data = {"battery_soc": 73}
        coord.unused_registers = set()
        assert sensor.available
        assert sensor.native_value == 73
        coord.data = {"battery_soc": -1}
        coord.unused_registers = {"battery_soc"}
        assert not sensor.available
        assert sensor._attr_unique_id == unique_id

    @pytest.mark.parametrize(
        "data,unsupported", [({"outdoor_temp": 10}, set()), ({"battery_soc": -1}, {"battery_soc"})]
    )
    def test_absent_or_unsupported_glt_sensor_stays_filtered(self, data, unsupported):
        from custom_components.idm_heatpump.entity import should_add_entity

        coord = _make_coordinator(data=data, hide_unused=True)
        coord.unsupported_registers = unsupported
        assert not should_add_entity(coord, _make_register("battery_soc"))


# ---------------------------------------------------------------------------
# Sensor platform: option-gated advisory, health and communication entities
# ---------------------------------------------------------------------------


class TestSensorSetupOptionGatedEntities:
    async def test_smart_profile_adds_comfort_and_health_entities(self):
        from custom_components.idm_heatpump.comfort_advisory import (
            ComfortAdvisorySensor,
            WeatherForecastAdvisorySensor,
        )
        from custom_components.idm_heatpump.health_monitor import IdmHealthReportSensor
        from custom_components.idm_heatpump.sensor import async_setup_entry

        coord = _make_coordinator()
        coord.sensor_descriptions = []

        entry = MagicMock()
        entry.runtime_data.coordinator = coord
        # The feature profile defaults to "smart"; the three options below are
        # all opt-in and must each contribute their entity.
        entry.options = {
            "heating_curve_assistant": True,
            "weather_preheat_advisory": True,
            "weather_entity": "weather.home",
            "weather_preheat_threshold": 2.0,
            "health_monitor": True,
        }

        added_entities = []
        async_add = MagicMock(side_effect=lambda entities: added_entities.extend(entities))

        await async_setup_entry(MagicMock(), entry, async_add)

        unique_ids = _unique_ids(added_entities)
        assert "test_entry_heating_curve_advice" in unique_ids
        assert "test_entry_weather_preheat_advice" in unique_ids
        assert "test_entry_health_report" in unique_ids

        heating_curve = next(e for e in added_entities if e._attr_unique_id == "test_entry_heating_curve_advice")
        weather = next(e for e in added_entities if e._attr_unique_id == "test_entry_weather_preheat_advice")
        health = next(e for e in added_entities if e._attr_unique_id == "test_entry_health_report")

        assert isinstance(heating_curve, ComfortAdvisorySensor)
        assert heating_curve.entity_description.key == "heating_curve_advice"
        assert isinstance(weather, WeatherForecastAdvisorySensor)
        # The configured weather entity and threshold reach the advisory sensor.
        assert weather._weather_entity == "weather.home"
        assert weather._threshold == 2.0
        assert isinstance(health, IdmHealthReportSensor)

    async def test_off_by_default_options_add_no_extra_entities(self):
        from custom_components.idm_heatpump.comfort_advisory import ComfortAdvisorySensor
        from custom_components.idm_heatpump.health_monitor import IdmHealthReportSensor
        from custom_components.idm_heatpump.sensor import IdmCommunicationDiagnosticSensor, async_setup_entry

        coord = _make_coordinator()
        coord.sensor_descriptions = []

        entry = MagicMock()
        entry.runtime_data.coordinator = coord
        entry.options = {}

        added_entities = []
        async_add = MagicMock(side_effect=lambda entities: added_entities.extend(entities))

        await async_setup_entry(MagicMock(), entry, async_add)

        assert not any(isinstance(e, ComfortAdvisorySensor) for e in added_entities)
        assert not any(isinstance(e, IdmHealthReportSensor) for e in added_entities)
        assert not any(isinstance(e, IdmCommunicationDiagnosticSensor) for e in added_entities)

    async def test_communication_diagnostics_option_adds_entities(self):
        from custom_components.idm_heatpump.sensor import IdmCommunicationDiagnosticSensor, async_setup_entry

        coord = _make_coordinator()
        coord.sensor_descriptions = []

        entry = MagicMock()
        entry.runtime_data.coordinator = coord
        entry.options = {"communication_diagnostics": True}

        added_entities = []
        async_add = MagicMock(side_effect=lambda entities: added_entities.extend(entities))

        await async_setup_entry(MagicMock(), entry, async_add)

        diagnostic_keys = {
            entity.entity_description.key
            for entity in added_entities
            if isinstance(entity, IdmCommunicationDiagnosticSensor)
        }
        assert diagnostic_keys == {
            "modbus_last_success",
            "modbus_poll_duration",
            "modbus_consecutive_failures",
            "modbus_active_registers",
            "modbus_request_metrics",
        }

    async def test_bridge_diagnostics_option_adds_the_bridge_sensors(self):
        from custom_components.idm_heatpump.bridge_entities import FIELDS, BridgeSensor
        from custom_components.idm_heatpump.const import DOMAIN
        from custom_components.idm_heatpump.sensor import async_setup_entry

        coord = _make_coordinator()
        coord.sensor_descriptions = []
        entry = MagicMock()
        entry.entry_id = "test_entry"
        entry.runtime_data.coordinator = coord
        # No bridge limit manager yet: the diagnostics must answer unknown,
        # not fabricated values.
        entry.runtime_data.bridge_limit = None
        entry.options = {"bridge_diagnostics": True}

        added_entities = []
        async_add = MagicMock(side_effect=lambda entities: added_entities.extend(entities))

        await async_setup_entry(MagicMock(), entry, async_add)

        bridge = [entity for entity in added_entities if isinstance(entity, BridgeSensor)]
        assert {entity._attr_unique_id for entity in bridge} == {f"test_entry_bridge_{key}" for key in FIELDS}
        assert all(entity.native_value is None for entity in bridge)
        # The diagnostics join the EEBUS sub-device, not the heat pump itself.
        assert all((DOMAIN, "test_entry_eebus") in entity._attr_device_info["identifiers"] for entity in bridge)


class TestCommunicationDiagnosticSensors:
    def test_sensors_stay_available_and_attributes_only_on_failures(self):
        from custom_components.idm_heatpump.sensor import _communication_diagnostic_entities

        coordinator = _make_coordinator()
        entities = {entity.entity_description.key: entity for entity in _communication_diagnostic_entities(coordinator)}

        # Communication diagnostics stay visible after a failed poll.
        for entity in entities.values():
            assert entity.available is True

        assert entities["modbus_consecutive_failures"].extra_state_attributes == {
            "total_polls": 0,
            "total_failures": 0,
        }
        assert entities["modbus_poll_duration"].extra_state_attributes is None
        assert entities["modbus_last_success"].extra_state_attributes is None
        assert entities["modbus_active_registers"].extra_state_attributes is None


# ---------------------------------------------------------------------------
# Sensor platform: state narrowing and enum guards
# ---------------------------------------------------------------------------


class TestSensorStateNarrowing:
    def test_native_value_stringifies_exotic_decoded_values(self):
        from decimal import Decimal

        from custom_components.idm_heatpump.sensor import IdmSensor

        coord = _make_coordinator(data={"temp": Decimal("12.5")})
        reg = _make_register("temp")
        sensor = IdmSensor(coord, reg, _make_desc("temp"))
        assert sensor.native_value == "12.5"

    def test_native_value_none_when_register_absent_from_populated_snapshot(self):
        from custom_components.idm_heatpump.sensor import IdmSensor

        coord = _make_coordinator(data={"other": 1})
        reg = _make_register("temp")
        sensor = IdmSensor(coord, reg, _make_desc("temp"))
        assert sensor.native_value is None

    def test_enum_register_passes_non_numeric_value_through_as_text(self):
        """A decode artefact the enum lookup cannot int() must not crash the poll."""
        from custom_components.idm_heatpump.sensor import IdmSensor

        coord = _make_coordinator(data={"mode": "busy"})
        reg = _make_register("mode", enum_options={0: "Standby"}, datatype=DataType.UCHAR)
        sensor = IdmSensor(coord, reg, _make_desc("mode"))
        assert sensor.native_value == "busy"
        # The raw-value attribute path cannot int() the value either.
        assert sensor.extra_state_attributes is None

    def test_undocumented_enum_value_is_logged_once(self, caplog):
        import logging

        from custom_components.idm_heatpump.sensor import IdmSensor

        coord = _make_coordinator(data={"mode": 99})
        reg = _make_register("mode", enum_options={0: "Standby"}, datatype=DataType.UCHAR)
        sensor = IdmSensor(coord, reg, _make_desc("mode"))

        with caplog.at_level(logging.DEBUG, logger="custom_components.idm_heatpump.sensor"):
            assert sensor.native_value is None
            assert sensor.native_value is None

        reports = [record for record in caplog.records if "undocumented value" in record.getMessage()]
        assert len(reports) == 1
        assert sensor._reported_unmapped_values == {99}
        # The raw value stays reachable for a bug report on every poll.
        assert sensor.extra_state_attributes == {"raw_value": 99}


class TestInternalMessageErrorAttributes:
    def test_attributes_none_without_coordinator_data(self):
        from custom_components.idm_heatpump.sensor import IdmSensor

        coord = _make_coordinator(data=None)
        for name in ("internal_message", "error_number"):
            reg = _make_register(name, datatype=DataType.UINT16)
            sensor = IdmSensor(coord, reg, _make_desc(name))
            assert sensor.extra_state_attributes is None, name

    def test_attributes_none_when_value_missing_from_snapshot(self):
        from custom_components.idm_heatpump.sensor import IdmSensor

        coord = _make_coordinator(data={"other": 5})
        for name in ("internal_message", "error_number"):
            reg = _make_register(name, datatype=DataType.UINT16)
            sensor = IdmSensor(coord, reg, _make_desc(name))
            assert sensor.extra_state_attributes is None, name

    def test_attributes_none_when_value_is_not_numeric(self):
        from custom_components.idm_heatpump.sensor import IdmSensor

        coord = _make_coordinator(data={"internal_message": "garbage", "error_number": "garbage"})
        for name in ("internal_message", "error_number"):
            reg = _make_register(name, datatype=DataType.UINT16)
            sensor = IdmSensor(coord, reg, _make_desc(name))
            assert sensor.extra_state_attributes is None, name


# ---------------------------------------------------------------------------
# Sensor platform: web sensor definition filtering
# ---------------------------------------------------------------------------


class TestWebSensorDefinitionFiltering:
    def test_duplicate_heating_circuit_keys_are_added_once(self, monkeypatch):
        import custom_components.idm_heatpump.sensor as sensor_module

        monkeypatch.setattr(
            sensor_module,
            "_web_heating_circuit_value_names",
            lambda coordinator: ("flow_temp_HK_a", "flow_temp_HK_a"),
        )
        coord = _make_coordinator()
        coord.active_registers = []

        keys = [definition.key for definition in sensor_module._web_sensor_definitions(coord)]

        assert keys.count("flow_temp_HK_a") == 1

    def test_web_values_backed_by_modbus_registers_are_not_duplicated(self):
        from custom_components.idm_heatpump.sensor import _web_sensor_definitions

        coord = _make_coordinator()
        coord.active_registers = [_make_register("hotgas_temperature")]

        keys = {definition.key for definition in _web_sensor_definitions(coord)}

        # The Modbus register already serves this value.
        assert "hotgas_temperature" not in keys
        # Web-only values survive the filter.
        assert "myidm_id" in keys

    @pytest.mark.parametrize(
        ("family", "variant", "has_modbus", "has_flow_register", "expected"),
        [
            ("Navigator 2.0", "nav20", True, False, True),
            ("Navigator 10", "nav10", True, True, False),
            ("Navigator 10", "nav10", False, False, True),
        ],
    )
    def test_web_flowmeter_only_deduplicates_an_existing_flow_register(
        self, family, variant, has_modbus, has_flow_register, expected
    ):
        """A successful Modbus connection alone is not a duplicate (#909)."""
        from custom_components.idm_heatpump.sensor import IdmWebSensor, _web_sensor_definitions

        coord = _make_coordinator()
        coord.update_interval = timedelta(seconds=30) if has_modbus else None
        coord.active_registers = [_make_register("outdoor_temp")] if has_modbus else []
        if has_flow_register:
            coord.active_registers.append(_make_register("heat_sink_flow_rate"))
        coord.model_name = family
        coord.web_variant = variant
        # Initially the coordinator may not have completed a web poll.
        coord.web_supplement = None
        definitions = {d.key: d for d in _web_sensor_definitions(coord)}
        assert ("flowmeter" in definitions) is expected
        if not expected:
            return

        entity = IdmWebSensor(coord, definitions["flowmeter"])
        assert entity._attr_unique_id == "test_entry_web_flowmeter"
        assert not entity.available
        assert entity.native_value is None
        for reading in (0.0, 17.5, None):
            coord.web_supplement = IdmWebSupplement(
                sensor_values={"flowmeter": IdmWebSensorValue(str(reading), reading, "L/min")}
            )
            assert entity.native_value == reading
            assert entity.available is (reading is not None)

    @pytest.mark.parametrize(
        ("web_key", "counterpart"),
        [
            ("current_electrical_power", "power_consumption_hp"),
            ("flow_temperature", "hp_flow_temp"),
            ("flowmeter", "heat_sink_flow_rate"),
            ("heatstore_temperature", "storage_temp"),
            ("hotwater_temperature", "dhw_tapping_temp"),
            ("outside_air_temperature", "outdoor_temp"),
            ("return_temperature", "hp_return_temp"),
            ("water_temp_bottom", "dhw_temp_bottom"),
            ("water_temp_top", "dhw_temp_top"),
            *[(f"flow_temp_HK_{letter}", f"hc_{letter.lower()}_flow_temp") for letter in "ABCDEFG"],
            *[(f"room_temperature_HK_{letter}", f"hc_{letter.lower()}_room_temp") for letter in "ABCDEFG"],
        ],
    )
    def test_web_dedup_checks_each_counterpart_and_full_map(self, web_key, counterpart):
        """No unrelated Modbus register suppresses any of the 23 aliases (#909)."""
        from custom_components.idm_heatpump.sensor import _web_sensor_definitions

        coord = _make_coordinator()
        coord.update_interval = timedelta(seconds=30)
        coord.active_registers = [_make_register("system_status")]
        coord.register_map_names = frozenset({"system_status"})
        coord.config_entry.options = {"heating_circuits": list("ABCDEFG")}
        coord.web_supplement = IdmWebSupplement(sensor_values={web_key: IdmWebSensorValue("17.5", 17.5)})

        def keys():
            return {d.key for d in _web_sensor_definitions(coord)}

        assert web_key in keys()
        # A known but currently unpolled register is still a real counterpart.
        coord.register_map_names |= {counterpart}
        assert web_key not in keys()
        coord.active_registers.append(_make_register(counterpart))
        assert web_key not in keys()

    def test_unconfigured_web_circuit_without_evidence_stays_hidden_in_mixed_mode(self):
        from custom_components.idm_heatpump.sensor import _web_sensor_definitions

        coord = _make_coordinator()
        coord.active_registers = [_make_register("outdoor_temp")]
        coord.register_map_names = frozenset({"outdoor_temp"})
        coord.config_entry.options = {"heating_circuits": ["A"]}
        coord.update_interval = timedelta(seconds=30)
        coord.web_supplement = None

        def keys():
            return {d.key for d in _web_sensor_definitions(coord)}

        assert "room_temperature_HK_G" not in keys()
        assert "room_temperature_HK_A" in keys()
        coord.web_supplement = IdmWebSupplement(
            sensor_values={"room_temperature_HK_G": IdmWebSensorValue("19 °C", 19.0, "°C")}
        )
        assert "room_temperature_HK_G" in keys()

    def test_nav20_observed_source_readings_and_precedence(self):
        from custom_components.idm_heatpump.sensor import _web_sensor_definitions

        coord = _make_coordinator()
        coord.web_variant = "nav20"
        coord.model_name = "Navigator 2.0"
        coord.active_registers = []
        inlet = "nav20_heat_source_inlet_temp"
        coord.web_supplement = IdmWebSupplement(sensor_values={inlet: IdmWebSensorValue("9 °C", 9.0, "°C")})
        keys = {x.key for x in _web_sensor_definitions(coord)}
        assert inlet in keys
        assert "nav20_heat_source_outlet_temp" not in keys
        coord.active_registers = [_make_register("heat_source_inlet_temp")]
        coord.update_interval = timedelta(seconds=30)
        assert inlet not in {x.key for x in _web_sensor_definitions(coord)}
        coord.active_registers = []
        coord.web_variant = "nav10"
        assert inlet not in {x.key for x in _web_sensor_definitions(coord)}

    def test_nav20_read_only_setpoints_and_modbus_precedence(self):
        from custom_components.idm_heatpump.sensor import _web_sensor_definitions

        coord = _make_coordinator()
        coord.web_variant = "nav20"
        coord.model_name = "Navigator 2.0"
        coord.active_registers = []
        expected = {
            "nav20_dhw_setpoint",
            "nav20_hc_a_heat_normal_setpoint",
            "nav20_hc_a_heat_eco_setpoint",
            "nav20_dhw_boost_target",
            "nav20_hc_a_cooling_normal_setpoint",
            "nav20_hc_a_cooling_eco_setpoint",
        }

        def nav20_keys():
            return {item.key for item in _web_sensor_definitions(coord) if item.key.startswith("nav20_")}

        assert nav20_keys() == expected
        coord.active_registers = [_make_register("hc_a_room_setpoint_cool_normal")]
        coord.update_interval = timedelta(seconds=30)
        assert nav20_keys() == expected - {"nav20_hc_a_cooling_normal_setpoint"}
        coord.active_registers = [_make_register("dhw_setpoint"), _make_register("hc_a_room_setpoint_heat_normal")]
        assert nav20_keys() == expected - {"nav20_dhw_setpoint", "nav20_hc_a_heat_normal_setpoint"}
        coord.web_variant = "nav10"
        assert not nav20_keys()
        coord.web_variant = None
        assert nav20_keys()

    def test_nav20_setpoints_of_a_differential_circuit_are_suppressed(self):
        """Circuit A selected as a differential circuit is served through the
        differential description set, so its ordinary Navigator 2.0 web
        setpoints must disappear; clearing the selection brings them back."""
        from custom_components.idm_heatpump.sensor import _web_sensor_definitions

        coord = _make_coordinator()
        coord.web_variant = "nav20"
        coord.model_name = "Navigator 2.0"
        coord.active_registers = []
        coord.web_differential_circuits = frozenset({"a"})

        keys = {item.key for item in _web_sensor_definitions(coord) if item.key.startswith("nav20_")}

        assert "nav20_hc_a_heat_normal_setpoint" not in keys
        assert "nav20_hc_a_heat_eco_setpoint" not in keys
        assert "nav20_hc_a_cooling_normal_setpoint" not in keys
        # Values outside the differential circuit keep working.
        assert "nav20_dhw_setpoint" in keys

        coord.web_differential_circuits = frozenset()
        keys = {item.key for item in _web_sensor_definitions(coord) if item.key.startswith("nav20_")}
        assert "nav20_hc_a_heat_normal_setpoint" in keys

    def test_intermediate_circuit_sensors_survive_active_modbus_connection(self):
        """Issue #598: dual-label sensors must exist next to Modbus flow/return.

        Plants with a separation heat exchanger report B33/B113 and B34/B114
        as ``intermediate_flow_temperature``/``intermediate_return_temperature``.
        These are distinct physical sensors, so an active Modbus connection
        must not suppress them — while the plain web flow/return keys stay
        suppressed as duplicates of the Modbus registers.
        """
        from custom_components.idm_heatpump.sensor import _web_sensor_definitions

        coord = _make_coordinator()
        coord.active_registers = [_make_register("hp_flow_temp"), _make_register("hp_return_temp")]

        keys = {definition.key for definition in _web_sensor_definitions(coord)}

        assert "intermediate_flow_temperature" in keys
        assert "intermediate_return_temperature" in keys
        assert "flow_temperature" not in keys
        assert "return_temperature" not in keys


class TestWebMetadataCoercion:
    def test_invalid_web_metadata_classes_are_dropped(self, monkeypatch):
        """An unknown API metadata label must degrade to inference, not crash setup."""
        import custom_components.idm_heatpump.sensor as sensor_module

        class _StrictEnum:
            """Stand-in that validates like a real enum and rejects the rest."""

            def __init__(self, valid: set[str]) -> None:
                self._valid = valid

            def __call__(self, value: object) -> object:
                if value not in self._valid:
                    raise ValueError(value)
                return value

        monkeypatch.setattr(sensor_module, "SensorDeviceClass", _StrictEnum({"temperature", "enum"}))
        monkeypatch.setattr(sensor_module, "SensorStateClass", _StrictEnum({"measurement", "total_increasing"}))

        assert sensor_module._coerce_web_device_class("temperature") == "temperature"
        assert sensor_module._coerce_web_device_class("no_such_class") is None
        assert sensor_module._coerce_web_device_class(None) is None
        assert sensor_module._coerce_web_state_class("measurement") == "measurement"
        assert sensor_module._coerce_web_state_class("no_such_state") is None
        assert sensor_module._coerce_web_state_class(None) is None


# ---------------------------------------------------------------------------
# Sensor platform: web sensor availability and identity
# ---------------------------------------------------------------------------


class TestIdmWebSensorAvailability:
    def test_web_sensor_without_supplement_is_unavailable_and_valueless(self):
        from custom_components.idm_heatpump.sensor import IdmWebSensor, _web_sensor_definition

        coord = _make_coordinator()
        coord.web_supplement = None
        navigator = IdmWebSensor(coord, _web_sensor_definition("navigator_version"))
        hotgas = IdmWebSensor(coord, _web_sensor_definition("hotgas_temperature"))

        assert navigator.available is False
        assert hotgas.available is False
        assert navigator.native_value is None
        assert hotgas.native_value is None

    def test_navigator_version_sensor_follows_reported_version(self):
        from custom_components.idm_heatpump.sensor import IdmWebSensor, _web_sensor_definition

        coord = _make_coordinator()
        coord.web_supplement = IdmWebSupplement(navigator_version=None)
        navigator = IdmWebSensor(coord, _web_sensor_definition("navigator_version"))

        assert navigator.available is False
        assert navigator.native_value is None
        assert navigator.extra_state_attributes == {}

        coord.web_supplement = IdmWebSupplement(navigator_version="Navigator 10")
        assert navigator.available is True
        assert navigator.native_value == "Navigator 10"

    def test_web_sensor_without_reported_value_stays_unavailable(self):
        from custom_components.idm_heatpump.sensor import IdmWebSensor, _web_sensor_definition

        coord = _make_coordinator()
        coord.web_supplement = IdmWebSupplement(sensor_values={})
        hotgas = IdmWebSensor(coord, _web_sensor_definition("hotgas_temperature"))

        assert hotgas.available is False
        assert hotgas.native_value is None
        # Only the controller identity carries the heat pump model attribute.
        assert hotgas.extra_state_attributes == {}


class TestWaterHeaterSetupEntry:
    async def test_web_water_heater_entities_are_added(self):
        """A web-only entry serves its hot-water card before any register lookup."""
        from unittest.mock import patch

        from custom_components.idm_heatpump import water_heater

        coord = _make_coordinator()
        coord.get_register = MagicMock(return_value=None)
        entry = MagicMock()
        entry.runtime_data.coordinator = coord

        web_entities = [MagicMock(name="web_water_heater")]
        added: list = []
        with patch.object(water_heater, "web_water_heater_entities", return_value=web_entities):
            await water_heater.async_setup_entry(MagicMock(), entry, MagicMock(side_effect=added.extend))

        assert added == web_entities

    async def test_web_only_entry_adds_no_register_backed_card(self):
        """With web-only operation (`update_interval=None`) the platform stops
        after the web card: it never looks the DHW registers up, so no
        register-backed water heater can appear next to it."""
        from unittest.mock import patch

        from custom_components.idm_heatpump import water_heater

        coord = _make_coordinator()
        coord.update_interval = None
        coord.get_register = MagicMock()
        entry = MagicMock()
        entry.runtime_data.coordinator = coord

        added: list = []
        with patch.object(water_heater, "web_water_heater_entities", return_value=[]):
            await water_heater.async_setup_entry(MagicMock(), entry, MagicMock(side_effect=added.extend))

        coord.get_register.assert_not_called()
        assert added == []


class TestWaterHeaterEntityEdges:
    def _make(self, data=None):
        from custom_components.idm_heatpump.water_heater import IdmWaterHeater

        coord = _make_coordinator(data=data)
        current = _make_register("dhw_temp_top", 100)
        target = _make_register("dhw_setpoint", 200, writable=True, datatype=DataType.UCHAR)
        return IdmWaterHeater(coord, current, target), coord

    def test_device_info_falls_back_to_the_main_device(self):
        """Without a DHW subdevice scope the card joins the main device."""
        from unittest.mock import patch

        from custom_components.idm_heatpump import water_heater

        wh, coord = self._make()
        fallback = {"identifiers": {("idm_heatpump", "test_entry")}}

        with (
            patch.object(water_heater, "build_subdevice_info", return_value=None) as subdevice,
            patch.object(water_heater, "build_device_info", return_value=fallback) as device_info,
        ):
            assert wh.device_info is fallback

        subdevice.assert_called_once_with(coord, "dhw_setpoint")
        device_info.assert_called_once_with(coord)

    def test_available_false_when_a_register_is_missing_from_the_snapshot(self):
        """A poll that omits one DHW register must hide the entity, not show
        a card built from half the data."""
        wh, _coord = self._make(data={"dhw_temp_top": 50.0})

        assert wh.available is False

    def test_current_temperature_none_when_the_reading_is_not_numeric(self):
        wh, _coord = self._make(data={"dhw_temp_top": "sensor error", "dhw_setpoint": 55})

        assert wh.native_current_temperature is None

    def test_current_temperature_none_when_sensor_reports_uninitialized_memory(self):
        """An unwired sensor answers with memory garbage, not a measurement (#668)."""
        wh, coord = self._make(data={"dhw_temp_top": -327.22, "dhw_setpoint": 55})
        coord.unused_registers = set()

        assert wh.native_current_temperature is None

    def test_target_temperature_none_when_the_setpoint_is_not_numeric(self):
        wh, _coord = self._make(data={"dhw_temp_top": 50.0, "dhw_setpoint": "-"})

        assert wh.native_target_temperature is None


# ---------------------------------------------------------------------------
# Button platform
# ---------------------------------------------------------------------------


def _button_entry(coord, options):
    entry = MagicMock()
    entry.runtime_data.coordinator = coord
    entry.options = options
    return entry


class TestButtonSetupEntryOptionalButtons:
    async def test_smart_profile_with_writable_dhw_registers_adds_boost_buttons(self):
        from custom_components.idm_heatpump.button import (
            IdmDhwBoostCancelButton,
            IdmDhwBoostStartButton,
            async_setup_entry,
        )
        from custom_components.idm_heatpump.const import (
            CONF_FEATURE_PROFILE,
            FEATURE_PROFILE_SMART,
        )

        coord = _make_coordinator()
        registers = {
            "system_mode": _make_register("system_mode", 1050, writable=True, datatype=DataType.UCHAR),
            "dhw_setpoint": _make_register("dhw_setpoint", 1000, writable=True, datatype=DataType.UCHAR),
            "dhw_temp_top": _make_register("dhw_temp_top", 1001),
        }
        coord.get_register = MagicMock(side_effect=registers.get)
        coord.hass = MagicMock()
        coord.async_add_listener = MagicMock(return_value=lambda: None)

        added: list = []
        await async_setup_entry(
            MagicMock(), _button_entry(coord, {CONF_FEATURE_PROFILE: FEATURE_PROFILE_SMART}), lambda e: added.extend(e)
        )

        types = {type(entity).__name__ for entity in added}
        assert "IdmDhwBoostStartButton" in types
        assert "IdmDhwBoostCancelButton" in types
        boost = next(entity for entity in added if isinstance(entity, IdmDhwBoostStartButton))
        cancel = next(entity for entity in added if isinstance(entity, IdmDhwBoostCancelButton))
        assert boost._attr_unique_id == "test_entry_dhw_boost_start"
        assert cancel._attr_unique_id == "test_entry_dhw_boost_cancel"
        # One shared manager drives both buttons.
        assert boost._manager is cancel._manager

    async def test_no_boost_buttons_when_a_dhw_register_is_not_writable(self):
        from custom_components.idm_heatpump.button import async_setup_entry
        from custom_components.idm_heatpump.const import (
            CONF_FEATURE_PROFILE,
            FEATURE_PROFILE_SMART,
        )

        coord = _make_coordinator()
        registers = {
            "system_mode": _make_register("system_mode", 1050, writable=True, datatype=DataType.UCHAR),
            "dhw_setpoint": _make_register("dhw_setpoint", 1000, datatype=DataType.UCHAR),
            "dhw_temp_top": _make_register("dhw_temp_top", 1001),
        }
        coord.get_register = MagicMock(side_effect=registers.get)

        added: list = []
        await async_setup_entry(
            MagicMock(), _button_entry(coord, {CONF_FEATURE_PROFILE: FEATURE_PROFILE_SMART}), lambda e: added.extend(e)
        )

        assert "IdmDhwBoostStartButton" not in {type(entity).__name__ for entity in added}

    async def test_ai_report_buttons_added_when_the_option_is_enabled(self):
        from custom_components.idm_heatpump.ai_advisor import REPORT_TYPES
        from custom_components.idm_heatpump.ai_advisor_entities import IdmAiReportButton
        from custom_components.idm_heatpump.button import async_setup_entry
        from custom_components.idm_heatpump.const import (
            CONF_AI_ADVISOR,
            CONF_FEATURE_PROFILE,
            FEATURE_PROFILE_VANILLA,
        )

        coord = _make_coordinator()
        coord.get_register = MagicMock(return_value=None)

        added: list = []
        await async_setup_entry(
            MagicMock(),
            _button_entry(coord, {CONF_FEATURE_PROFILE: FEATURE_PROFILE_VANILLA, CONF_AI_ADVISOR: True}),
            lambda e: added.extend(e),
        )

        ai_buttons = [entity for entity in added if isinstance(entity, IdmAiReportButton)]
        assert {button.report_type for button in ai_buttons} == set(REPORT_TYPES)
        assert {button._attr_unique_id for button in ai_buttons} == {
            f"test_entry_ai_report_{kind}{suffix}" for kind in REPORT_TYPES for suffix in ("", "_read")
        }

    async def test_no_ai_report_buttons_when_the_option_is_off(self):
        from custom_components.idm_heatpump.ai_advisor_entities import IdmAiReportButton
        from custom_components.idm_heatpump.button import async_setup_entry
        from custom_components.idm_heatpump.const import (
            CONF_AI_ADVISOR,
            CONF_FEATURE_PROFILE,
            FEATURE_PROFILE_VANILLA,
        )

        coord = _make_coordinator()
        coord.get_register = MagicMock(return_value=None)

        added: list = []
        await async_setup_entry(
            MagicMock(),
            _button_entry(coord, {CONF_FEATURE_PROFILE: FEATURE_PROFILE_VANILLA, CONF_AI_ADVISOR: False}),
            lambda e: added.extend(e),
        )

        assert not [entity for entity in added if isinstance(entity, IdmAiReportButton)]


class TestButtonDeviceInfo:
    def test_register_button_falls_back_to_the_main_device(self):
        from custom_components.idm_heatpump.button import IdmAcknowledgeErrorsButton
        from custom_components.idm_heatpump.const import DOMAIN

        coord = _make_coordinator()
        button = IdmAcknowledgeErrorsButton(coord, _make_register("error_acknowledge", 1999, writable=True))

        info = button.device_info

        assert (DOMAIN, "test_entry") in info["identifiers"]

    def test_boost_button_falls_back_to_the_main_device(self):
        from types import SimpleNamespace

        from custom_components.idm_heatpump.button import IdmDhwBoostStartButton
        from custom_components.idm_heatpump.const import DOMAIN

        coord = _make_coordinator()
        manager = SimpleNamespace(state_attributes={"active": False})
        button = IdmDhwBoostStartButton(coord, manager)

        info = button.device_info

        assert (DOMAIN, "test_entry") in info["identifiers"]

    def test_boost_buttons_expose_the_manager_state_attributes(self):
        from types import SimpleNamespace

        from custom_components.idm_heatpump.button import IdmDhwBoostCancelButton, IdmDhwBoostStartButton

        coord = _make_coordinator()
        manager = SimpleNamespace(state_attributes={"active": True, "status": "boosting"})
        start = IdmDhwBoostStartButton(coord, manager)
        cancel = IdmDhwBoostCancelButton(coord, manager)

        assert start.extra_state_attributes == {"active": True, "status": "boosting"}
        assert cancel.extra_state_attributes == {"active": True, "status": "boosting"}


class TestButtonBridgeRevokeSetup:
    """The EEBUS bridge revoke button exists only while a control lease is held."""

    async def test_bridge_diagnostics_with_a_control_hash_adds_the_revoke_button(self):
        from custom_components.idm_heatpump.bridge_entities import BridgeRevoke
        from custom_components.idm_heatpump.button import async_setup_entry

        coord = _make_coordinator()
        coord.get_register = MagicMock(return_value=None)
        entry = MagicMock()
        entry.entry_id = "test_entry"
        entry.runtime_data.coordinator = coord
        entry.options = {"bridge_diagnostics": True, "bridge_control_hash": "hash"}

        added: list = []
        await async_setup_entry(MagicMock(), entry, lambda entities: added.extend(entities))

        revoke = [entity for entity in added if isinstance(entity, BridgeRevoke)]
        assert len(revoke) == 1
        assert revoke[0]._attr_unique_id == "test_entry_bridge_revoke"
        assert revoke[0].entry is entry

    async def test_bridge_diagnostics_without_a_control_hash_adds_no_revoke_button(self):
        """Diagnostics alone never get the revocation: there is nothing to
        revoke without a locally held control hash."""
        from custom_components.idm_heatpump.bridge_entities import BridgeRevoke
        from custom_components.idm_heatpump.button import async_setup_entry

        coord = _make_coordinator()
        coord.get_register = MagicMock(return_value=None)
        entry = MagicMock()
        entry.entry_id = "test_entry"
        entry.runtime_data.coordinator = coord
        entry.options = {"bridge_diagnostics": True}

        added: list = []
        await async_setup_entry(MagicMock(), entry, lambda entities: added.extend(entities))

        assert not [entity for entity in added if isinstance(entity, BridgeRevoke)]


class TestKnxResendValuesButton:
    def test_device_info_joins_the_main_device(self):
        from custom_components.idm_heatpump.button import IdmKnxResendValuesButton
        from custom_components.idm_heatpump.const import DOMAIN

        coord = _make_coordinator()
        button = IdmKnxResendValuesButton(coord)

        assert button._attr_translation_key == "knx_resend_values"
        assert (DOMAIN, "test_entry") in button.device_info["identifiers"]

    async def test_press_republishes_all_known_values_exactly_once(self):
        from custom_components.idm_heatpump.button import IdmKnxResendValuesButton

        coord = _make_coordinator()
        resend = MagicMock()
        coord.config_entry.runtime_data = SimpleNamespace(knx_bridge=SimpleNamespace(resend_all=resend))
        button = IdmKnxResendValuesButton(coord)

        await button.async_press()

        resend.assert_called_once_with()

    async def test_press_without_a_running_bridge_raises_a_clear_error(self):
        from homeassistant.exceptions import HomeAssistantError

        from custom_components.idm_heatpump.button import IdmKnxResendValuesButton

        coord = _make_coordinator()
        coord.config_entry.runtime_data = SimpleNamespace(knx_bridge=None)
        button = IdmKnxResendValuesButton(coord)

        with pytest.raises(HomeAssistantError, match="KNX bridge is not enabled or not running"):
            await button.async_press()


# ---------------------------------------------------------------------------
# Binary sensor platform: optional health-monitor entities
# ---------------------------------------------------------------------------


class TestBinarySensorHealthMonitorSetup:
    async def test_smart_profile_with_health_monitor_adds_health_entities(self):
        from custom_components.idm_heatpump.binary_sensor import async_setup_entry
        from custom_components.idm_heatpump.const import (
            CONF_FEATURE_PROFILE,
            CONF_HEALTH_MONITOR,
            FEATURE_PROFILE_SMART,
        )
        from custom_components.idm_heatpump.health_monitor import IdmHealthBinarySensor

        coord = _make_coordinator()
        coord.web_enabled = False
        coord.binary_sensor_descriptions = []
        entry = MagicMock()
        entry.runtime_data.coordinator = coord
        entry.options = {CONF_FEATURE_PROFILE: FEATURE_PROFILE_SMART, CONF_HEALTH_MONITOR: True}

        added: list = []
        await async_setup_entry(MagicMock(), entry, MagicMock(side_effect=added.extend))

        health = [entity for entity in added if isinstance(entity, IdmHealthBinarySensor)]
        assert health
        assert len(health) == len({entity._attr_unique_id for entity in health})

    async def test_health_monitor_off_adds_no_health_entities(self):
        from custom_components.idm_heatpump.binary_sensor import async_setup_entry
        from custom_components.idm_heatpump.const import (
            CONF_FEATURE_PROFILE,
            CONF_HEALTH_MONITOR,
            FEATURE_PROFILE_SMART,
        )
        from custom_components.idm_heatpump.health_monitor import IdmHealthBinarySensor

        coord = _make_coordinator()
        coord.web_enabled = False
        coord.binary_sensor_descriptions = []
        entry = MagicMock()
        entry.runtime_data.coordinator = coord
        entry.options = {CONF_FEATURE_PROFILE: FEATURE_PROFILE_SMART, CONF_HEALTH_MONITOR: False}

        added: list = []
        await async_setup_entry(MagicMock(), entry, MagicMock(side_effect=added.extend))

        assert not [entity for entity in added if isinstance(entity, IdmHealthBinarySensor)]


class TestBinarySensorConspicuousCyclingSetup:
    @staticmethod
    def _analysis(monkeypatch):
        """A real operation analysis so the runtime gate accepts it."""
        from idm_heatpump import DataType, RegisterDef

        from custom_components.idm_heatpump import operation_analysis as analysis_module
        from custom_components.idm_heatpump.operation_analysis import OperationAnalysis

        class _Store:
            def __init__(self, *args, **kwargs):
                pass

            async def async_load(self):
                return None

            async def async_save(self, data):
                pass

            def async_delay_save(self, data_func, delay):
                pass

        monkeypatch.setattr(analysis_module, "Store", _Store)
        registers = {
            f"compressor_status_{index}": RegisterDef(
                address=1099 + index,
                datatype=DataType.UCHAR,
                name=f"compressor_status_{index}",
                binary=True,
            )
            for index in range(1, 5)
        }
        registers["hp_operating_mode"] = RegisterDef(
            address=1090,
            datatype=DataType.UCHAR,
            name="hp_operating_mode",
        )
        analysis = OperationAnalysis(
            MagicMock(), "entry", registers.get, short_cycle_minutes=15, expected_poll_interval=10
        )
        return analysis

    async def test_smart_profile_adds_the_cycling_marker_next_to_the_short_cycle(self, monkeypatch):
        from custom_components.idm_heatpump.binary_sensor import (
            IdmConspicuousCyclingBinarySensor,
            IdmShortCycleBinarySensor,
            async_setup_entry,
        )
        from custom_components.idm_heatpump.const import CONF_FEATURE_PROFILE, FEATURE_PROFILE_SMART

        coord = _make_coordinator()
        coord.web_enabled = False
        coord.binary_sensor_descriptions = []
        entry = MagicMock()
        entry.runtime_data.coordinator = coord
        entry.runtime_data.operation_analysis = self._analysis(monkeypatch)
        entry.options = {CONF_FEATURE_PROFILE: FEATURE_PROFILE_SMART}

        added: list = []
        await async_setup_entry(MagicMock(), entry, MagicMock(side_effect=added.extend))

        cycling = [entity for entity in added if isinstance(entity, IdmConspicuousCyclingBinarySensor)]
        short_cycle = [entity for entity in added if isinstance(entity, IdmShortCycleBinarySensor)]
        assert len(cycling) == 1
        assert len(short_cycle) == 1
        assert cycling[0].entity_description.key == "analysis_conspicuous_cycling"

    async def test_vanilla_profile_adds_no_cycling_marker(self, monkeypatch):
        from custom_components.idm_heatpump.binary_sensor import IdmConspicuousCyclingBinarySensor, async_setup_entry
        from custom_components.idm_heatpump.const import CONF_FEATURE_PROFILE, FEATURE_PROFILE_VANILLA

        coord = _make_coordinator()
        coord.web_enabled = False
        coord.binary_sensor_descriptions = []
        entry = MagicMock()
        entry.runtime_data.coordinator = coord
        entry.runtime_data.operation_analysis = self._analysis(monkeypatch)
        entry.options = {CONF_FEATURE_PROFILE: FEATURE_PROFILE_VANILLA}

        added: list = []
        await async_setup_entry(MagicMock(), entry, MagicMock(side_effect=added.extend))

        assert not [entity for entity in added if isinstance(entity, IdmConspicuousCyclingBinarySensor)]


# ---------------------------------------------------------------------------
# Sensor platform: controller time-program level sensors (Navigator 10 web)
# ---------------------------------------------------------------------------


#: A Navigator 10 weekly program that is ON 06:00-22:00 every day (30-minute slots).
_HC_A_PROGRAM_DAY = "000000000000" + "1" * 32 + "0000"
_HC_A_TTW = ",".join([_HC_A_PROGRAM_DAY] * 7)


def _hc_a_time_program():
    from custom_components.idm_heatpump.time_programs import parse_time_program

    return parse_time_program("N2_HC_A_PROGRAM", "6952", "HKA06", "ttw", _HC_A_TTW)


class _FakeTimeProgramObserver:
    """Just the surface of ``TimeProgramObserver`` the level sensor consumes."""

    def __init__(self, programs=()):
        self.entry = SimpleNamespace(entry_id="tp_entry")
        self.programs = programs
        self.last_success = None
        self.last_error = None
        self.listeners: list = []

    def add_listener(self, callback):
        self.listeners.append(callback)
        return lambda: self.listeners.remove(callback)

    def is_stale(self, now):
        return False


@pytest.fixture
def _utc_default_zone(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pin Home Assistant's default zone so program slots are machine-independent."""
    from homeassistant.util import dt as dt_util

    monkeypatch.setattr(dt_util, "DEFAULT_TIME_ZONE", ZoneInfo("UTC"))


def _freeze_now(monkeypatch: pytest.MonkeyPatch, hour: int) -> None:
    from homeassistant.util import dt as dt_util

    fixed = datetime(2026, 3, 2, hour, 0, tzinfo=UTC)  # a Monday

    def _now(time_zone=None):
        return fixed if time_zone is None else fixed.astimezone(time_zone)

    monkeypatch.setattr(dt_util, "now", _now)


class TestIdmTimeProgramLevelSensorLifecycle:
    async def test_level_sensor_reports_the_active_controller_level(self, _utc_default_zone, monkeypatch):
        from custom_components.idm_heatpump.sensor import IdmTimeProgramLevelSensor

        program = _hc_a_time_program()
        observer = _FakeTimeProgramObserver((program,))
        observer.last_success = datetime(2026, 3, 2, 7, 0, tzinfo=UTC)
        sensor = IdmTimeProgramLevelSensor(_make_coordinator(), observer, program)
        _freeze_now(monkeypatch, 7)

        assert sensor.available is True
        assert sensor._attr_options == ["reduced", "normal", "comfort", "other"]
        assert sensor._attr_translation_placeholders == {"circuit": "A"}
        assert sensor.native_value == "normal"

        attributes = sensor.extra_state_attributes
        assert attributes["level"] == 1
        assert attributes["next_level"] == 0
        assert attributes["next_change"] == datetime(2026, 3, 2, 22, 0, tzinfo=UTC).isoformat()
        assert attributes["program"] == "N2_HC_A_PROGRAM"
        assert attributes["param"] == "HKA06"
        assert attributes["weekly"] is True
        assert attributes["slot_minutes"] == 30
        assert attributes["stale"] is False
        assert attributes["last_error"] is None
        assert attributes["source"] == "controller"

    async def test_level_sensor_renders_on_observer_updates_and_unsubscribes_on_removal(self):
        from unittest.mock import patch

        from custom_components.idm_heatpump.sensor import IdmTimeProgramLevelSensor

        program = _hc_a_time_program()
        observer = _FakeTimeProgramObserver((program,))
        observer.last_success = datetime(2026, 3, 2, 7, 0, tzinfo=UTC)
        sensor = IdmTimeProgramLevelSensor(_make_coordinator(), observer, program)
        sensor.hass = MagicMock()

        await sensor.async_added_to_hass()
        assert len(observer.listeners) == 1

        # The observer's refresh notification re-renders the entity.
        with patch.object(sensor, "async_write_ha_state") as re_render:
            observer.listeners[0]()
            re_render.assert_called_once_with()

        await sensor.async_will_remove_from_hass()
        assert observer.listeners == []
        assert sensor._unsub_observer is None
        # A second removal (unload after a failed add) must not raise.
        await sensor.async_will_remove_from_hass()

    async def test_a_renamed_program_reports_unknown_with_no_attributes(self):
        """A firmware that renames the program must not leave a sensor behind
        that keeps reporting a level it can no longer read."""
        from custom_components.idm_heatpump.sensor import IdmTimeProgramLevelSensor

        program = _hc_a_time_program()
        observer = _FakeTimeProgramObserver((program,))
        observer.last_success = datetime(2026, 3, 2, 7, 0, tzinfo=UTC)
        sensor = IdmTimeProgramLevelSensor(_make_coordinator(), observer, program)
        assert sensor.available is True

        observer.programs = ()

        assert sensor.available is False
        assert sensor.native_value is None
        assert sensor.extra_state_attributes == {}


@pytest.mark.parametrize(("keys", "expected"), [((0, 1, 2, 3, 4), False), ((0, 1, 2, 3, 4, 5), True), ((), True)])
async def test_select_heating_circuit_cooling_matches_explicit_web_modes(keys, expected):
    from homeassistant.exceptions import HomeAssistantError
    from idm_heatpump import IdmWebHeatingCircuit, IdmWebHeatingCircuitChoice

    from custom_components.idm_heatpump.select import IdmSelect
    from custom_components.idm_heatpump.web_data import IdmWebSupplement

    coord = _make_coordinator(data={"hc_c_mode": 2})
    reg = _make_register("hc_c_mode", writable=True, enum_options={0: "Off", 2: "Normal", 5: "Manual Cool"})
    sel = IdmSelect(coord, reg, _make_desc("hc_c_mode"))
    coord.web_supplement = IdmWebSupplement(
        web_variant="nav10",
        heating_circuits=(
            IdmWebHeatingCircuit(
                hc_id="C",
                mode_parameter_id="HKC01",
                mode_value=2,
                mode_options=tuple(IdmWebHeatingCircuitChoice(key=key) for key in keys),
            ),
        ),
    )
    assert ("manual_cooling" in sel.options) is expected
    if expected:
        await sel.async_select_option("manual_cooling")
        coord.async_write_register.assert_awaited_once_with(reg, 5)
    else:
        with pytest.raises(HomeAssistantError) as error:
            await sel.async_select_option("manual_cooling")
        assert error.value.translation_key == "climate_cooling_not_offered"
        coord.async_write_register.assert_not_awaited()
        coord.data["hc_c_mode"] = 5
        assert sel.current_option == "manual_cooling"
        assert "manual_cooling" in sel.options
        await sel.async_select_option("off")
        coord.async_write_register.assert_awaited_once_with(reg, 0)


async def test_nav10_settings_scope_and_precedence():
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from custom_components.idm_heatpump.sensor import _web_sensor_definitions
    from custom_components.idm_heatpump.web_data import _read_observed_settings, web_to_register_value

    original = IdmWebSupplement(web_variant="nav10")
    client = SimpleNamespace(
        read_observed_settings=AsyncMock(
            side_effect=[
                TimeoutError(),
                None,
                {"FW027": 41, "FW028": 48, "HKC01": 2, "HKC04": 21, "HKC05": 18, "CF110": 6, "unknown": 7},
            ]
        )
    )
    assert await _read_observed_settings(None, original) is original
    assert await _read_observed_settings(client, original) is original
    assert await _read_observed_settings(client, original) is original
    result = await _read_observed_settings(client, original)
    assert result.observed_settings == {"CF110": 6}
    assert web_to_register_value("nav10_hc_c_mode") is None
    assert web_to_register_value("nav10_dhw_charge_on_temp") == "dhw_charge_on_temp"
    coord = _make_coordinator()
    coord.web_variant = "nav10"
    coord.active_registers = []
    coord.web_supplement = result

    def keys():
        return {s.key for s in _web_sensor_definitions(coord) if s.key in result.sensor_values}

    assert len(keys()) == 5
    coord.active_registers = [_make_register("dhw_charge_on_temp")]
    coord.update_interval = timedelta(seconds=30)
    coord.web_differential_circuits = frozenset({"c"})
    assert keys() == {"nav10_dhw_charge_off_temp"}


def test_meter_comparison_only_with_two_numeric_readings():
    from types import SimpleNamespace

    from custom_components.idm_heatpump.diagnostics import _thermal_power_comparison

    assert _thermal_power_comparison(None) is None
    for invalid in [True, None, -1, float("nan"), "4"]:
        assert (
            _thermal_power_comparison(SimpleNamespace(data={"current_power": invalid, "thermal_power_flow_sensor": 1}))
            is None
        )
    assert (
        _thermal_power_comparison(SimpleNamespace(data={"current_power": 0, "thermal_power_flow_sensor": 1.25}))[
            "primary_minus_meter_kw"
        ]
        == -1.25
    )
