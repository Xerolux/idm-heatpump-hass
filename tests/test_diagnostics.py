from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import MagicMock

from idm_heatpump import IdmModelInfo

from custom_components.idm_heatpump.coordinator import PollStatistics
from custom_components.idm_heatpump.diagnostics import async_get_config_entry_diagnostics


def _make_hass_with_coordinator(mock_hass, mock_config_entry):
    coord = MagicMock()
    coord.update_interval = timedelta(seconds=10)
    coord.registers_count = 42
    coord.last_update_success = True
    coord.poll_statistics = PollStatistics(
        last_success=datetime(2026, 7, 27, 12, 0, tzinfo=UTC),
        last_duration=0.25,
        consecutive_failures=0,
        total_polls=12,
        total_failures=1,
        planned_registers=40,
        known_registers=42,
        jitter_percent=10,
        write_cooldown_seconds=30.0,
    )
    coord.model_name = "Navigator 10"
    coord.firmware_version = "2.34"
    coord.data = {}
    coord.operation_analysis = None
    coord.energy_statistics = None
    coord.web_enabled = True
    coord.web_supplement = MagicMock()
    coord.web_supplement.system_overview = None
    coord.web_supplement.status = None
    coord.last_web_error = None
    coord.web_value_keys = ("navigator_version", "software_version")
    coord.missing_web_core_values = ("heatpump_model",)
    coord.model_info = IdmModelInfo(
        model_name="Navigator 10",
        active_heating_circuits=["A", "B"],
        zone_modules=2,
        has_solar=True,
        has_isc=False,
        has_pv=True,
        has_cascade=False,
        features={"heating_circuits", "zone_modules", "solar", "pv"},
    )
    coord.unused_registers = {"room_9_temperature"}
    coord.unsupported_registers = {"power_limit_hp"}
    coord.model_conflict_summary = {
        "selected_family": "navigator_10",
        "stored_family": "navigator_10",
        "web_variant": "nav10",
        "software_version": "2.34",
        "manual_override": "auto",
        "conflict": False,
    }
    coord.sensor_descriptions = [1, 2, 3]
    coord.binary_sensor_descriptions = [1]
    coord.number_descriptions = [1, 2]
    coord.select_descriptions = [1, 2, 3, 4]
    coord.switch_descriptions = []

    # Use runtime_data (new architecture)
    mock_config_entry.runtime_data = MagicMock()
    mock_config_entry.runtime_data.coordinator = coord
    return coord


class TestDiagnostics:
    async def test_returns_dict(self, mock_hass, mock_config_entry):
        _make_hass_with_coordinator(mock_hass, mock_config_entry)
        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)
        assert isinstance(result, dict)

    async def test_contains_entry_key(self, mock_hass, mock_config_entry):
        _make_hass_with_coordinator(mock_hass, mock_config_entry)
        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)
        assert "entry" in result

    async def test_contains_data_key(self, mock_hass, mock_config_entry):
        _make_hass_with_coordinator(mock_hass, mock_config_entry)
        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)
        assert "data" in result

    async def test_data_contains_coordinator_info(self, mock_hass, mock_config_entry):
        _make_hass_with_coordinator(mock_hass, mock_config_entry)
        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)
        data = result["data"]
        assert data["scan_interval"] == 10.0
        assert data["registers_count"] == 42
        assert data["last_update_success"] is True
        assert data["communication"]["last_poll_duration_seconds"] == 0.25
        assert data["communication"]["polling_jitter_percent"] == 10
        assert data["communication"]["write_cooldown_seconds"] == 30.0
        assert data["model_name"] == "Navigator 10"
        assert data["firmware_version"] == "2.34"
        assert data["versions"]["integration"] == "0.5.0"
        assert isinstance(data["versions"]["idm_heatpump_api"], str)
        assert isinstance(data["versions"]["modbus_connection"], str)
        assert isinstance(data["versions"]["tmodbus"], str)
        assert isinstance(data["versions"]["home_assistant"], str)
        assert isinstance(data["versions"]["python"], str)
        assert data["web_supplement"] == {
            "navigator_pro_zones_observed": False,
            "enabled": True,
            "available": True,
            "last_error": None,
            "available_values": ["navigator_version", "software_version"],
            "missing_core_values": ["heatpump_model"],
            "unavailable_heating_circuits": [],
        }
        assert data["sensor_count"] == 3
        assert data["binary_sensor_count"] == 1
        assert data["number_count"] == 2
        assert data["select_count"] == 4
        assert data["switch_count"] == 0

    async def test_heating_circuit_types_from_the_web_supplement(self, mock_hass, mock_config_entry):
        from types import SimpleNamespace

        coordinator = _make_hass_with_coordinator(mock_hass, mock_config_entry)
        coordinator.web_supplement.system_overview = SimpleNamespace(
            heating_circuits=(
                SimpleNamespace(circuit_id="a", type=2),
                SimpleNamespace(circuit_id="D", type=4),
                SimpleNamespace(circuit_id=None, type=2),
            )
        )

        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)

        assert result["data"]["heating_circuit_types"] == {"A": 2, "D": 4}

    async def test_heating_circuit_types_absent_without_web_frame(self, mock_hass, mock_config_entry):
        _make_hass_with_coordinator(mock_hass, mock_config_entry)

        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)

        assert result["data"]["heating_circuit_types"] is None

    async def test_sensitive_fields_redacted(self, mock_hass, mock_config_entry):
        """Network fields should not appear in entry diagnostics."""
        mock_config_entry.as_dict = MagicMock(
            return_value={
                "data": {
                    "host": "192.168.1.100",
                    "port": 502,
                    "slave_id": 1,
                    "web_host": "192.168.1.101",
                    "web_pin": "1234",
                    "name": "IDM",
                },
                "options": {
                    "host": "192.168.1.100",
                    "port": 502,
                    "slave_id": 1,
                    "web_host": "192.168.1.101",
                    "web_pin": "1234",
                },
            }
        )
        _make_hass_with_coordinator(mock_hass, mock_config_entry)
        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)
        entry_data = result["entry"].get("data", {})
        entry_options = result["entry"].get("options", {})
        assert "host" not in entry_data
        assert "port" not in entry_data
        assert "slave_id" not in entry_data
        assert "web_host" not in entry_data
        assert "web_pin" not in entry_data
        assert "host" not in entry_options
        assert "port" not in entry_options
        assert "slave_id" not in entry_options
        assert "web_host" not in entry_options
        assert "web_pin" not in entry_options

    async def test_web_error_diagnostics_do_not_expose_connection_details(self, mock_hass, mock_config_entry):
        coord = _make_hass_with_coordinator(mock_hass, mock_config_entry)
        coord.last_web_error = "ClientConnectorError: Cannot connect to ws://192.168.1.101:61220/?auth_code=1234"

        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)

        assert result["data"]["web_supplement"]["last_error"] == "ClientConnectorError"

        coord.last_web_error = "ws://192.168.1.101:61220/?auth_code=1234"
        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)
        assert result["data"]["web_supplement"]["last_error"] == "Web supplement error"

    async def test_client_diagnostics_last_error_does_not_expose_host(self, mock_hass, mock_config_entry):
        """A raw transport connection error carries the plaintext host:port
        (e.g. "could not connect to 192.168.1.100:502"). async_redact_data
        only redacts by dict key, so this free-text field must be sanitized
        before it ever reaches the exported diagnostics.
        """
        coord = _make_hass_with_coordinator(mock_hass, mock_config_entry)
        coord.client_diagnostics = MagicMock(
            return_value={
                "last_error": "could not connect to 192.168.1.100:502",
                "transport": {"host": "192.168.1.100", "connected": False},
            }
        )

        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)

        client_diag = result["data"]["client_diagnostics"]
        assert "192.168.1.100" not in str(client_diag)
        assert client_diag["last_error"] == "Modbus request error"

    async def test_contains_detected_model_details(self, mock_hass, mock_config_entry):
        _make_hass_with_coordinator(mock_hass, mock_config_entry)
        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)
        model_info = result["data"]["model_info"]
        assert model_info == {
            "detected": True,
            "active_heating_circuits": ["A", "B"],
            "zone_modules": 2,
            "features": ["heating_circuits", "pv", "solar", "zone_modules"],
            "capabilities": {
                "solar": True,
                "isc": False,
                "pv": True,
                "cascade": False,
            },
        }
        assert result["data"]["unused_registers"] == ["room_9_temperature"]
        assert result["data"]["unsupported_registers"] == ["power_limit_hp"]

    async def test_handles_missing_model_info(self, mock_hass, mock_config_entry):
        coord = _make_hass_with_coordinator(mock_hass, mock_config_entry)
        coord.model_info = None
        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)
        assert result["data"]["model_info"] == {
            "detected": False,
            "active_heating_circuits": [],
            "zone_modules": 0,
            "features": [],
            "capabilities": {},
        }

    async def test_coordinator_counts_match(self, mock_hass, mock_config_entry):
        coord = _make_hass_with_coordinator(mock_hass, mock_config_entry)
        coord.sensor_descriptions = list(range(10))
        coord.switch_descriptions = [1, 2]
        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)
        assert result["data"]["sensor_count"] == 10
        assert result["data"]["switch_count"] == 2

    async def test_web_only_null_update_interval(self, mock_hass, mock_config_entry):
        coord = _make_hass_with_coordinator(mock_hass, mock_config_entry)
        coord.update_interval = None
        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)
        assert result["data"]["scan_interval"] is None

    async def test_model_conflict_block_present_and_structured(self, mock_hass, mock_config_entry):
        _make_hass_with_coordinator(mock_hass, mock_config_entry)
        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)
        block = result["data"]["model_conflict"]
        assert set(block) == {
            "selected_family",
            "stored_family",
            "web_variant",
            "expected_web_variant",
            "web_variant_conflict",
            "software_version",
            "manual_override",
            "conflict",
        }
        assert block["selected_family"] == "navigator_10"
        assert block["web_variant"] == "nav10"
        assert block["manual_override"] == "auto"
        assert block["conflict"] is False

    async def test_model_conflict_block_reflects_conflict_and_override(self, mock_hass, mock_config_entry):
        coord = _make_hass_with_coordinator(mock_hass, mock_config_entry)
        coord.model_conflict_summary = {
            "selected_family": "navigator_10",
            "stored_family": "navigator_20",
            "web_variant": "nav20",
            "software_version": "NAV10.2",
            "manual_override": "navigator_10",
            "conflict": True,
        }
        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)
        block = result["data"]["model_conflict"]
        assert block["conflict"] is True
        assert block["stored_family"] == "navigator_20"
        assert block["manual_override"] == "navigator_10"

    async def test_model_conflict_block_redacts_private_data(self, mock_hass, mock_config_entry):
        """No host/PIN/serial/myIDM identifier may appear in diagnostics."""
        mock_config_entry.as_dict = MagicMock(
            return_value={
                "data": {
                    "host": "192.168.1.100",
                    "port": 502,
                    "slave_id": 1,
                    "web_host": "192.168.1.101",
                    "web_pin": "1234",
                    "myidm_id": "IDM-SECRET-123",
                    "serial_number": "SN-456",
                },
            }
        )
        _make_hass_with_coordinator(mock_hass, mock_config_entry)
        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)
        entry_data = result["entry"].get("data", {})
        assert "host" not in entry_data
        assert "web_pin" not in entry_data
        assert "myidm_id" not in entry_data
        assert "serial_number" not in entry_data


class TestConnectionDiagnostics:
    """The Phase 1 detection-summary block names the active data paths."""

    async def test_connection_block_reports_auto_defaults(self, mock_hass, mock_config_entry):
        _make_hass_with_coordinator(mock_hass, mock_config_entry)

        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)

        connection = result["data"]["connection"]
        assert connection["mode"] == "auto"
        assert connection["modbus_used"] is True
        # No PIN in the fixture data, so the supplement is not in use.
        assert connection["web_pin_configured"] is False

    async def test_connection_block_reports_explicit_mode(self, mock_hass, mock_config_entry):
        _make_hass_with_coordinator(mock_hass, mock_config_entry)
        mock_config_entry.options = {**mock_config_entry.options, "connection_mode": "modbus_only"}

        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)

        connection = result["data"]["connection"]
        assert connection["mode"] == "modbus_only"
        assert connection["web_supplement_used"] is False

    async def test_connection_block_carries_detection_facts(self, mock_hass, mock_config_entry):
        _make_hass_with_coordinator(mock_hass, mock_config_entry)

        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)

        connection = result["data"]["connection"]
        assert connection["controller_family"] == "Navigator 10"
        assert connection["firmware_version"] == "2.34"

    async def test_communication_block_reports_suppressed_transient_zeros(self, mock_hass, mock_config_entry):
        _make_hass_with_coordinator(mock_hass, mock_config_entry)
        mock_config_entry.runtime_data.coordinator.transient_zero_suppressed = 3

        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)

        assert result["data"]["communication"]["transient_zero_suppressed"] == 3

    async def test_connection_block_reports_web_status_facts(self, mock_hass, mock_config_entry):
        from idm_heatpump import IdmWebStatus

        _make_hass_with_coordinator(mock_hass, mock_config_entry)
        mock_config_entry.data = {**mock_config_entry.data, "web_pin": "1234"}
        coordinator = mock_config_entry.runtime_data.coordinator
        supplement = coordinator.web_supplement
        supplement.status = IdmWebStatus(
            json_version=11,
            userlevel=0,
            timestamp_ms=1790576788000,
        )

        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)

        connection = result["data"]["connection"]
        assert connection["web_json_version"] == 11
        assert connection["web_userlevel"] == 0
        assert connection["controller_clock"] == "2026-09-28T06:26:28+00:00"

    async def test_connection_block_without_a_status_frame_stays_none(self, mock_hass, mock_config_entry):
        _make_hass_with_coordinator(mock_hass, mock_config_entry)
        mock_config_entry.runtime_data.coordinator.web_supplement.status = None

        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)

        connection = result["data"]["connection"]
        assert connection["web_json_version"] is None
        assert connection["web_userlevel"] is None
        assert connection["controller_clock"] is None

    async def test_connection_block_never_contains_the_pin_value(self, mock_hass, mock_config_entry):
        _make_hass_with_coordinator(mock_hass, mock_config_entry)
        mock_config_entry.data = {**mock_config_entry.data, "web_pin": "1234"}

        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)

        serialized = str(result["data"]["connection"])
        assert "1234" not in serialized
        assert result["data"]["connection"]["web_pin_configured"] is True


class TestControllerStatsCrossReference:
    """The diagnostics export emits a cross-reference between library
    register names and the controller's internal syscount keys / KNX
    object numbers. Lets users correlate HA readings with on-device
    counters without pulling the SD card."""

    async def test_block_present_even_when_data_empty(self, mock_hass, mock_config_entry):
        _make_hass_with_coordinator(mock_hass, mock_config_entry)
        # Default MagicMock.data is a MagicMock that iterates as empty.
        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)
        assert "controller_stats_cross_reference" in result["data"]
        assert result["data"]["controller_stats_cross_reference"] == {}

    async def test_emits_only_registers_present_in_data(self, mock_hass, mock_config_entry):
        coord = _make_hass_with_coordinator(mock_hass, mock_config_entry)
        coord.data = {"energy_heating": 27198.71, "pv_surplus": 7.56, "unrelated_register": 0}
        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)
        block = result["data"]["controller_stats_cross_reference"]
        assert set(block.keys()) == {"energy_heating", "pv_surplus"}
        # Unrelated registers are omitted.
        assert "unrelated_register" not in block

    async def test_row_contains_syscount_key_for_energy_register(self, mock_hass, mock_config_entry):
        coord = _make_hass_with_coordinator(mock_hass, mock_config_entry)
        coord.data = {"energy_heating": 27198.71}
        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)
        row = result["data"]["controller_stats_cross_reference"]["energy_heating"]
        assert row["syscount_key"] == "ZQHPH"
        assert row["internal_stats_id"] == 477
        assert row["knx_object"] == 400
        assert "Heizen" in row["label"] or "Wärmemenge" in row["label"]

    async def test_row_handles_register_without_syscount_key(self, mock_hass, mock_config_entry):
        """pv_surplus has no syscount key but a KNX object number."""
        coord = _make_hass_with_coordinator(mock_hass, mock_config_entry)
        coord.data = {"pv_surplus": 7.56}
        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)
        row = result["data"]["controller_stats_cross_reference"]["pv_surplus"]
        assert row["syscount_key"] is None
        assert row["internal_stats_id"] == 495
        assert row["knx_object"] == 995

    async def test_no_register_values_leak_into_cross_reference(self, mock_hass, mock_config_entry):
        """The cross-reference must emit ONLY labels/keys, never the
        actual sensor value. Values live elsewhere in diagnostics if at all."""
        coord = _make_hass_with_coordinator(mock_hass, mock_config_entry)
        coord.data = {"energy_heating": 27198.71, "pv_surplus": 7.56}
        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)
        block = result["data"]["controller_stats_cross_reference"]
        # Each row has exactly the four label fields - nothing else.
        for row in block.values():
            assert set(row.keys()) == {"syscount_key", "internal_stats_id", "knx_object", "label"}
            assert 27198.71 not in row.values()
            assert 7.56 not in row.values()


class TestRegisterReadReport:
    """The diagnostics export emits one row per register of the resolved map:
    address, type, documented range, read status and — via the library's
    read outcomes — the last value even when it was rejected, plus the raw
    wire words. This is what makes a field report self-sufficient (issue #364:
    a UINT16 register that actually carries half of a 32-bit float)."""

    def _register_fixture(self, mock_hass, mock_config_entry):
        from idm_heatpump import DataType, RegisterDef

        coord = _make_hass_with_coordinator(mock_hass, mock_config_entry)
        registers = {
            "outdoor_temp": RegisterDef(1000, DataType.FLOAT, "outdoor_temp", unit="°C"),
            "hc_a_status": RegisterDef(1502, DataType.UINT16, "hc_a_status", min_val=0, max_val=2),
            "room_9_temperature": RegisterDef(1030, DataType.FLOAT, "room_9_temperature", unit="°C"),
            "dhw_setpoint": RegisterDef(2152, DataType.UINT16, "dhw_setpoint", min_val=35, max_val=60, unit="°C"),
            "error_acknowledge": RegisterDef(1999, DataType.UCHAR, "error_acknowledge", writable=True, write_only=True),
            "power_limit_hp": RegisterDef(806, DataType.UINT16, "power_limit_hp"),
            "flaky_energy": RegisterDef(1076, DataType.FLOAT, "flaky_energy", unit="kWh"),
            "hidden_config": RegisterDef(9000, DataType.UINT16, "hidden_config"),
        }
        coord.register_map_names = frozenset(registers)
        coord.get_register = registers.get
        # Polled plan: everything except hidden_config.
        coord.active_registers = tuple(reg for name, reg in registers.items() if name != "hidden_config")
        coord.data = {"outdoor_temp": 10.7, "room_9_temperature": -1.0, "dhw_setpoint": 46}
        coord.unused_registers = {"room_9_temperature"}
        coord.unsupported_registers = {"power_limit_hp"}

        client = MagicMock()
        client.get_register_outcomes.return_value = {
            "outdoor_temp": {
                "address": 1000,
                "status": "ok",
                "value": 10.7,
                "raw_words": (0, 16968),
                "reason": None,
            },
            "hc_a_status": {
                "address": 1502,
                "status": "suspect",
                "value": 47358,
                "raw_words": (47358,),
                "reason": "above_max",
            },
            "dhw_setpoint": {
                "address": 2152,
                "status": "ok",
                "value": 46,
                "raw_words": (46,),
                "reason": None,
            },
        }
        client.get_batch_unsafe_registers.return_value = ("dhw_setpoint",)
        coord.client = client
        return coord

    async def test_section_present_with_status_counts(self, mock_hass, mock_config_entry):
        self._register_fixture(mock_hass, mock_config_entry)
        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)
        report = result["data"]["register_read_report"]
        assert report["total"] == 8
        assert report["outcomes_available"] is True
        assert report["by_status"] == {
            "ok": 2,
            "unused_sentinel": 1,
            "range_rejected": 1,
            "unsupported": 1,
            "write_only": 1,
            "no_data": 1,
            "not_polled": 1,
        }

    async def test_ok_row_has_value_raw_words_and_unit(self, mock_hass, mock_config_entry):
        self._register_fixture(mock_hass, mock_config_entry)
        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)
        rows = {row["name"]: row for row in result["data"]["register_read_report"]["registers"]}
        row = rows["outdoor_temp"]
        assert row["address"] == 1000
        assert row["status"] == "ok"
        assert row["datatype"] == "FLOAT"
        assert row["value"] == 10.7
        assert row["raw_words"] == [0, 16968]
        assert row["unit"] == "°C"
        # No range declared -> no range field; nothing rejected -> no reason.
        assert "documented_range" not in row
        assert "reason" not in row

    async def test_rejected_value_survives_with_reason_and_range(self, mock_hass, mock_config_entry):
        """The #364 shape: an out-of-range read shows value, raw word, reason
        and the documented range instead of disappearing."""
        self._register_fixture(mock_hass, mock_config_entry)
        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)
        rows = {row["name"]: row for row in result["data"]["register_read_report"]["registers"]}
        row = rows["hc_a_status"]
        assert row["address"] == 1502
        assert row["status"] == "range_rejected"
        assert row["datatype"] == "UINT16"
        assert row["value"] == 47358
        assert row["raw_words"] == [47358]
        assert row["documented_range"] == [0, 2]
        assert row["reason"] == "above_max"

    async def test_write_only_unsupported_unused_and_batch_unsafe_flags(self, mock_hass, mock_config_entry):
        self._register_fixture(mock_hass, mock_config_entry)
        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)
        rows = {row["name"]: row for row in result["data"]["register_read_report"]["registers"]}
        assert rows["error_acknowledge"]["status"] == "write_only"
        assert "value" not in rows["error_acknowledge"]
        assert rows["power_limit_hp"]["status"] == "unsupported"
        assert rows["room_9_temperature"]["status"] == "unused_sentinel"
        assert rows["room_9_temperature"]["value"] == -1.0
        assert rows["dhw_setpoint"]["status"] == "ok"
        assert rows["dhw_setpoint"]["batch_unsafe"] is True
        assert "batch_unsafe" not in rows["outdoor_temp"]

    async def test_rows_sorted_by_address(self, mock_hass, mock_config_entry):
        self._register_fixture(mock_hass, mock_config_entry)
        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)
        addresses = [row["address"] for row in result["data"]["register_read_report"]["registers"]]
        assert addresses == sorted(addresses)

    async def test_degrades_without_library_outcomes(self, mock_hass, mock_config_entry):
        """With an older idm-heatpump-api the report still works, without
        values for rejected reads or raw words."""
        coord = self._register_fixture(mock_hass, mock_config_entry)
        coord.client = object()  # no get_register_outcomes / get_batch_unsafe_registers
        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)
        report = result["data"]["register_read_report"]
        assert report["outcomes_available"] is False
        rows = {row["name"]: row for row in report["registers"]}
        # The rejected register degrades to no_data; healthy data survives.
        assert rows["hc_a_status"]["status"] == "no_data"
        assert rows["outdoor_temp"]["value"] == 10.7
        assert "raw_words" not in rows["outdoor_temp"]
        assert rows["dhw_setpoint"]["status"] == "ok"

    async def test_empty_map_yields_empty_report(self, mock_hass, mock_config_entry):
        """Web-only entries have no register map — the section stays present
        and empty instead of crashing."""
        coord = _make_hass_with_coordinator(mock_hass, mock_config_entry)
        coord.register_map_names = frozenset()
        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)
        assert result["data"]["register_read_report"] == {
            "total": 0,
            "outcomes_available": False,
            "by_status": {},
            "registers": [],
        }


class TestDiagnosticHelpersEdgeCases:
    def test_sanitized_error_preserves_the_web_no_data_marker(self) -> None:
        from custom_components.idm_heatpump.diagnostics import _sanitized_error_message

        marker = "No web supplement data returned"
        assert _sanitized_error_message(marker, fallback="x") == marker
        assert _sanitized_error_message("ValueError: boom", fallback="x") == "ValueError"
        assert _sanitized_error_message("   ", fallback="x") is None
        assert _sanitized_error_message("plain words", fallback="x") == "x"

    def test_client_diagnostics_tolerate_missing_or_uncallable_helper(self) -> None:
        from custom_components.idm_heatpump.diagnostics import _client_diagnostics

        class _Plain:
            pass

        assert _client_diagnostics(_Plain()) == {}
        assert _client_diagnostics(SimpleNamespace(client_diagnostics="not callable")) == {}
        assert _client_diagnostics(SimpleNamespace(client_diagnostics=lambda: "not a dict")) == {}

    def test_model_conflict_block_without_a_summary_lists_empty_fields(self) -> None:
        from custom_components.idm_heatpump.diagnostics import _model_conflict_diagnostics

        block = _model_conflict_diagnostics(SimpleNamespace(model_conflict_summary="junk"))

        assert block["selected_family"] is None
        assert block["web_variant_conflict"] is False

    def test_connection_diagnostics_survive_an_overflowing_controller_clock(self) -> None:
        from custom_components.idm_heatpump.diagnostics import _connection_diagnostics

        entry = SimpleNamespace(options={}, data={})
        coordinator = MagicMock()
        coordinator.web_supplement = SimpleNamespace(status=SimpleNamespace(timestamp_ms=10**30))

        block = _connection_diagnostics(entry, coordinator)  # type: ignore[arg-type]

        assert block["controller_clock"] is None

    def test_register_report_marks_device_and_decode_errors_and_sorts_by_outcome_address(self) -> None:
        from custom_components.idm_heatpump.diagnostics import _register_read_report

        reg_a = SimpleNamespace(
            name="reg_a", address=5, write_only=False, register_type=None, min_val=None, max_val=None
        )
        coordinator = SimpleNamespace(
            register_map_names=frozenset({"reg_a", "reg_b", "reg_c"}),
            data={},
            unused_registers=[],
            unsupported_registers=[],
            active_registers=[],
            client=SimpleNamespace(
                get_register_outcomes=lambda: {
                    "reg_a": {"status": "device_error"},
                    "reg_b": {"status": "decode_error", "address": 2},
                },
                get_batch_unsafe_registers=list,
            ),
            get_register=lambda name: reg_a if name == "reg_a" else None,
        )

        report = _register_read_report(coordinator)
        rows = {row["name"]: row for row in report["registers"]}

        assert rows["reg_a"]["status"] == "device_error"
        assert rows["reg_b"]["status"] == "decode_error"
        assert rows["reg_b"]["address"] == 2  # register missing: address from the outcome
        assert rows["reg_c"]["status"] == "not_polled"
        # reg_c has no address anywhere and sorts by name at 0; reg_b carries
        # outcome address 2; reg_a its register address 5.
        assert [row["name"] for row in report["registers"]] == ["reg_c", "reg_b", "reg_a"]

    def test_register_report_marks_web_fallback_with_modbus_and_web_values(self) -> None:
        from custom_components.idm_heatpump.diagnostics import _register_read_report

        reg_flow = SimpleNamespace(
            name="heat_sink_flow_rate",
            address=1072,
            write_only=False,
            register_type=None,
            datatype=SimpleNamespace(value="UCHAR"),
            min_val=None,
            max_val=None,
            unit="L/min",
        )
        coordinator = SimpleNamespace(
            register_map_names=frozenset({"heat_sink_flow_rate"}),
            data={"heat_sink_flow_rate": 33.9},
            unused_registers=set(),
            web_fallback_registers={"heat_sink_flow_rate"},
            unsupported_registers=set(),
            active_registers=[reg_flow],
            client=SimpleNamespace(
                get_register_outcomes=lambda: {
                    "heat_sink_flow_rate": {"status": "ok", "value": 0.0, "raw_words": (0,)}
                },
                get_batch_unsafe_registers=list,
            ),
            get_register=lambda name: reg_flow if name == "heat_sink_flow_rate" else None,
        )

        report = _register_read_report(coordinator)
        assert report["by_status"] == {"web_fallback": 1}
        row = report["registers"][0]
        assert row["status"] == "web_fallback"
        assert row["value"] == 0.0
        assert row["web_value"] == 33.9


class TestAdvisorAndEnergySections:
    def _runtime(self, mock_hass) -> tuple:
        from custom_components.idm_heatpump.advisor_analytics import AdvisorAnalytics
        from custom_components.idm_heatpump.advisor_engine import AdvisorEngine
        from custom_components.idm_heatpump.energy_statistics import EnergyStatistics
        from custom_components.idm_heatpump.predictive_advisor import PredictiveAdvisor

        coordinator = MagicMock()
        coordinator.hass = mock_hass
        coordinator.data = {"power_consumption_hp": 1.0, "thermal_power_flow_sensor": 4.0}
        coordinator.config_entry = SimpleNamespace(entry_id="entry1", options={})
        advisor = PredictiveAdvisor(coordinator)
        # Ten days before "now": the stage assertions must not depend on the
        # calendar date the test happens to run (same discipline as #622; a
        # fixed date drifted past the 30-day boundary on 2026-11-10).
        advisor._first_observed = datetime.now(UTC) - timedelta(days=10)
        analytics = AdvisorAnalytics(mock_hass, "entry1")
        engine = AdvisorEngine(mock_hass, coordinator, advisor, analytics)
        statistics = EnergyStatistics(mock_hass, "entry1", 30)
        statistics.heating_electrical_kwh = 10.0
        statistics.heating_thermal_kwh = 40.0
        statistics.dhw_electrical_kwh = 5.0
        statistics.dhw_thermal_kwh = 10.0
        coordinator.energy_statistics = statistics

        runtime = SimpleNamespace(
            coordinator=coordinator,
            predictive_advisor=advisor,
            advisor_engine=engine,
        )
        return runtime, advisor

    async def test_advisor_section_publishes_quality_and_efficiency(self, mock_hass, mock_config_entry) -> None:
        runtime, _advisor = self._runtime(mock_hass)
        mock_config_entry.runtime_data = runtime
        coordinator = runtime.coordinator
        coordinator.update_interval = timedelta(seconds=30)
        coordinator.poll_statistics = MagicMock(
            last_success=None,
            last_duration=0.2,
            consecutive_failures=0,
            total_polls=1,
            total_failures=0,
            planned_registers=1,
            known_registers=1,
            jitter_percent=0,
            write_cooldown_seconds=0,
        )
        coordinator.registers_count = 1
        coordinator.model_name = "Navigator 10"
        coordinator.firmware_version = "1"
        coordinator.web_supplement = None
        coordinator.model_conflict_summary = None
        coordinator.model_info = None
        coordinator.heating_circuit_types = {}
        coordinator.sensor_descriptions = []
        coordinator.binary_sensor_descriptions = []
        coordinator.number_descriptions = []
        coordinator.select_descriptions = []
        coordinator.switch_descriptions = []
        coordinator.operation_analysis = None

        from custom_components.idm_heatpump.diagnostics import (
            _energy_statistics_diagnostics,
            _predictive_advisor_diagnostics,
        )

        advisor_section = _predictive_advisor_diagnostics(mock_config_entry)
        assert advisor_section is not None
        assert advisor_section["stage"] == "recommending"
        assert advisor_section["usable_fraction"] is None
        assert "data_quality" in advisor_section
        assert advisor_section["write_actions"] is False
        assert "efficiency" in advisor_section  # engine present

        energy_section = _energy_statistics_diagnostics(coordinator)
        assert energy_section is not None
        assert energy_section["heating_cop_total"] == 4.0
        assert energy_section["dhw_cop_total"] == 2.0
        assert energy_section["heating_electrical_kwh"] == 10.0

    async def test_sections_are_none_without_the_modules(self, mock_hass, mock_config_entry) -> None:
        from custom_components.idm_heatpump.diagnostics import (
            _energy_statistics_diagnostics,
            _predictive_advisor_diagnostics,
        )

        mock_config_entry.runtime_data = SimpleNamespace(coordinator=MagicMock())
        assert _predictive_advisor_diagnostics(mock_config_entry) is None
        assert _energy_statistics_diagnostics(SimpleNamespace(energy_statistics=None)) is None

    async def test_knx_bridge_section_is_none_without_a_bridge(self, mock_hass, mock_config_entry) -> None:
        """An entry without the optional KNX bridge exports an empty section."""
        _make_hass_with_coordinator(mock_hass, mock_config_entry)
        mock_config_entry.runtime_data.knx_bridge = None

        result = await async_get_config_entry_diagnostics(mock_hass, mock_config_entry)

        assert result["data"]["knx_bridge"] is None
