"""Consent gates and complete firmware-entity removal."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from test_firmware_observations import _context, _session_with_answer, make_firmware

from custom_components.idm_heatpump.const import (
    CONF_FIRMWARE_CHECK,
    CONF_FIRMWARE_POLICY,
    CONF_TELEMETRY,
    CONF_TELEMETRY_CONSENT_AT,
    CONF_TELEMETRY_POLICY,
)
from custom_components.idm_heatpump.firmware_observations import FIRMWARE_POLICY
from custom_components.idm_heatpump.telemetry import TELEMETRY_POLICY
from custom_components.idm_heatpump.telemetry_entities import (
    IdmFirmwareStatusSensor,
    IdmTelemetryFirmwareSensor,
    IdmTelemetryStatusSensor,
    firmware_binary_sensor_entities,
    firmware_sensor_entities,
    telemetry_status_sensor_entities,
)


def test_sensors_are_absent_and_their_old_registry_entries_are_removed_without_consent():
    entry = MagicMock(entry_id="test-entry", options={})
    registry = MagicMock()
    registry.async_get_entity_id.return_value = "sensor.idm_latest_reported_firmware"
    with patch("custom_components.idm_heatpump.telemetry_entities.er.async_get", return_value=registry):
        assert firmware_sensor_entities(MagicMock(), entry, MagicMock()) == []
    # The latest-firmware sensor and the check-status sensor are both looked up.
    assert registry.async_get_entity_id.call_count == 2
    assert registry.async_remove.call_count == 2
    assert all(call.args == ("sensor.idm_latest_reported_firmware",) for call in registry.async_remove.call_args_list)


def test_telemetry_consent_alone_never_creates_firmware_sensor():
    entry = MagicMock(entry_id="test-entry", options={"telemetry": True, "telemetry_policy": "idm-telemetry-v3"})
    registry = MagicMock()
    with patch("custom_components.idm_heatpump.telemetry_entities.er.async_get", return_value=registry):
        assert firmware_sensor_entities(MagicMock(), entry, MagicMock()) == []


def test_enabled_sensor_uses_only_the_opt_in_telemetry_result():
    telemetry, entry, coordinator = make_firmware()
    coordinator.config_entry = entry
    entry.runtime_data = SimpleNamespace(firmware=telemetry)
    entry.options[CONF_FIRMWARE_POLICY] = FIRMWARE_POLICY
    sensors = firmware_sensor_entities(MagicMock(), entry, coordinator)
    assert [type(sensor).__name__ for sensor in sensors] == [
        "IdmTelemetryFirmwareSensor",
        "IdmFirmwareStatusSensor",
    ]
    sensor = sensors[0]
    assert not sensor.available and sensor.native_value is None
    telemetry.firmware_result = {
        "latest_firmware": "T_NAV10_20.24-1581",
        "newer_observed": True,
        "source": "community_telemetry",
    }
    assert sensor.available and sensor.native_value == "T_NAV10_20.24-1581"
    assert sensor.extra_state_attributes["newer_observed"] is True
    entry.runtime_data.firmware = None
    assert sensor.extra_state_attributes == {"status": "not_ready"}


async def test_disabling_removes_the_registry_entity_immediately():
    telemetry, entry, coordinator = make_firmware()
    coordinator.config_entry = entry
    entry.runtime_data = SimpleNamespace(firmware=telemetry)
    sensor = IdmTelemetryFirmwareSensor(coordinator)
    sensor.entity_id = "sensor.idm_latest_reported_firmware"
    registry = MagicMock(entities={sensor.entity_id: MagicMock()})
    entry.options[CONF_FIRMWARE_CHECK] = False
    with patch("custom_components.idm_heatpump.telemetry_entities.er.async_get", return_value=registry):
        await sensor._async_options_updated(MagicMock(), entry)
    registry.async_remove.assert_called_once_with(sensor.entity_id)
    registry.entities = {}
    sensor.async_remove = AsyncMock()
    with patch("custom_components.idm_heatpump.telemetry_entities.er.async_get", return_value=registry):
        await sensor._async_options_updated(MagicMock(), entry)
    sensor.async_remove.assert_awaited_once()


def test_valid_catalog_without_matching_reports_is_unknown_with_explanation():
    telemetry, entry, coordinator = make_firmware()
    coordinator.config_entry = entry
    entry.runtime_data = SimpleNamespace(firmware=telemetry)
    sensor = IdmTelemetryFirmwareSensor(coordinator)
    telemetry.firmware_result = {
        "status": "no_matching_observations",
        "model_scope": "controller_series_only",
        "latest_firmware": None,
    }
    assert sensor.available
    assert sensor.native_value is None
    assert sensor.extra_state_attributes["status"] == "no_matching_observations"


def _make_status_setup():
    from test_telemetry import make_telemetry

    telemetry, entry, coordinator = make_telemetry()
    coordinator.config_entry = entry
    entry.runtime_data = SimpleNamespace(telemetry=telemetry)
    entry.options[CONF_TELEMETRY_POLICY] = TELEMETRY_POLICY
    entry.options[CONF_TELEMETRY_CONSENT_AT] = "2026-11-05T10:00:00+00:00"
    return telemetry, entry, coordinator


def test_status_sensor_is_absent_without_telemetry_consent():
    entry = MagicMock(entry_id="test-entry", options={"firmware_check": True})
    registry = MagicMock()
    registry.async_get_entity_id.return_value = "sensor.idm_telemetry_report_status"
    with patch("custom_components.idm_heatpump.telemetry_entities.er.async_get", return_value=registry):
        assert telemetry_status_sensor_entities(MagicMock(), entry, MagicMock()) == []
    registry.async_remove.assert_called_once_with("sensor.idm_telemetry_report_status")


def test_status_sensor_follows_local_delivery_without_telemetry_contact():
    telemetry, entry, coordinator = _make_status_setup()
    sensors = telemetry_status_sensor_entities(MagicMock(), entry, coordinator)
    assert len(sensors) == 1
    sensor = sensors[0]
    assert sensor.available
    assert sensor.native_value == "not_sent"
    telemetry._record_result("accepted")
    assert sensor.native_value == "accepted"
    attributes = sensor.extra_state_attributes
    assert attributes["failed_attempts"] == 0
    assert attributes["pending_report"] is False
    assert "not part of the transmitted data" in attributes["availability_note"]
    entry.runtime_data.telemetry = None
    assert not sensor.available
    assert sensor.extra_state_attributes == {"status": "not_ready"}


async def test_disabling_telemetry_removes_the_status_entity_immediately():
    _, entry, coordinator = _make_status_setup()
    sensor = IdmTelemetryStatusSensor(coordinator)
    sensor.entity_id = "sensor.idm_telemetry_report_status"
    registry = MagicMock(entities={sensor.entity_id: MagicMock()})
    entry.options[CONF_TELEMETRY] = False
    with patch("custom_components.idm_heatpump.telemetry_entities.er.async_get", return_value=registry):
        await sensor._async_options_updated(MagicMock(), entry)
    registry.async_remove.assert_called_once_with(sensor.entity_id)


async def test_status_entity_never_added_to_hass_removes_itself_on_withdrawal():
    """A status entity that was never registered still removes itself on withdrawal."""
    _, entry, coordinator = _make_status_setup()
    sensor = IdmTelemetryStatusSensor(coordinator)
    sensor.entity_id = None
    sensor.async_remove = AsyncMock()
    registry = MagicMock(entities={})
    entry.options[CONF_TELEMETRY] = False
    with patch("custom_components.idm_heatpump.telemetry_entities.er.async_get", return_value=registry):
        await sensor._async_options_updated(MagicMock(), entry)
    sensor.async_remove.assert_awaited_once()


def test_binary_orientation_entity_is_consent_gated_and_reports_only_bools():
    firmware, entry, coordinator = make_firmware()
    coordinator.config_entry = entry
    entry.runtime_data = SimpleNamespace(firmware=firmware)
    sensors = firmware_binary_sensor_entities(MagicMock(), entry, coordinator)
    assert [type(sensor).__name__ for sensor in sensors] == ["IdmFirmwareObservedBinarySensor"]
    sensor = sensors[0]
    # Without a validated observation the orientation stays unknown — never
    # "no update available".
    assert not sensor.available and sensor.is_on is None
    firmware.firmware_result = {"newer_observed": True, "latest_firmware": "NAV10_20.24-12"}
    assert sensor.available and sensor.is_on is True
    firmware.firmware_result = {"newer_observed": False}
    assert sensor.available and sensor.is_on is False
    # A non-boolean value is not an observation and hides the entity again.
    firmware.firmware_result = {"newer_observed": "yes"}
    assert not sensor.available and sensor.is_on is None

    # Without the firmware consent the entity is absent and its registry
    # remnant is removed, including after a restart.
    registry = MagicMock()
    registry.async_get_entity_id.return_value = "binary_sensor.idm_firmware_update_observed"
    entry.options[CONF_FIRMWARE_CHECK] = False
    with patch("custom_components.idm_heatpump.telemetry_entities.er.async_get", return_value=registry):
        assert firmware_binary_sensor_entities(MagicMock(), entry, coordinator) == []
    registry.async_remove.assert_called_once_with("binary_sensor.idm_firmware_update_observed")


async def test_status_sensor_subscribes_to_delivery_changes():
    telemetry, _, coordinator = _make_status_setup()
    sensor = IdmTelemetryStatusSensor(coordinator)
    sensor.async_write_ha_state = MagicMock()
    sensor.hass = MagicMock()
    await sensor.async_added_to_hass()
    telemetry._record_result("rejected")
    sensor.async_write_ha_state.assert_called_once()
    assert sensor.native_value == "rejected"


def _make_firmware_status_setup():
    telemetry, entry, coordinator = make_firmware()
    coordinator.config_entry = entry
    coordinator.firmware_version = "NAV10_20.24-9"
    entry.runtime_data = SimpleNamespace(firmware=telemetry)
    entry.options[CONF_FIRMWARE_POLICY] = FIRMWARE_POLICY
    return telemetry, entry, coordinator


def test_firmware_status_sensor_starts_unchecked_and_needs_the_running_observer():
    _telemetry, entry, coordinator = _make_firmware_status_setup()
    status = IdmFirmwareStatusSensor(coordinator)

    assert status.available
    assert status.native_value == "not_checked"
    attributes = status.extra_state_attributes
    assert attributes["last_check"] is None
    assert attributes["last_checked"] is None
    assert attributes["next_check"] is None
    assert attributes["firmware_status"] is None
    assert "not part of the transmitted data" in attributes["availability_note"]
    entry.runtime_data.firmware = None
    assert not status.available
    assert status.extra_state_attributes == {"status": "not_ready"}


async def test_firmware_status_sensor_follows_each_check():
    telemetry, _, coordinator = _make_firmware_status_setup()
    status = IdmFirmwareStatusSensor(coordinator)
    status.async_write_ha_state = MagicMock()
    status.hass = MagicMock()
    await status.async_added_to_hass()
    query = {
        "navigator": "navigator_10",
        "navigator_model": "Navigator 10",
        "heatpump_model": "AERO ALM",
        "firmware": "NAV10_20.24-9",
    }
    session = _session_with_answer(query, "NAV10_20.24-11", True)
    with patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession", return_value=session):
        assert await telemetry.async_refresh_firmware() == "completed"

    assert status.native_value == "completed"
    attributes = status.extra_state_attributes
    assert attributes["firmware_status"] == "observed"
    assert attributes["latest_firmware"] == "NAV10_20.24-11"
    assert attributes["installed_firmware"] == "NAV10_20.24-9"
    assert attributes["newer_observed"] is True
    assert attributes["last_check"] == attributes["last_checked"]
    assert attributes["next_check"] is not None

    # A failed check shows as unavailable while the last valid observation stays visible.
    session = MagicMock()
    session.post.return_value = _context(503)
    with patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession", return_value=session):
        assert await telemetry.async_refresh_firmware() == "unavailable"
    assert status.native_value == "unavailable"
    assert status.extra_state_attributes["latest_firmware"] == "NAV10_20.24-11"
    assert status.extra_state_attributes["firmware_status"] == "observed"


async def test_disabling_firmware_consent_removes_the_status_entity():
    _, entry, coordinator = _make_firmware_status_setup()
    status = IdmFirmwareStatusSensor(coordinator)
    status.entity_id = "sensor.idm_firmware_check_status"
    registry = MagicMock(entities={status.entity_id: MagicMock()})
    entry.options[CONF_FIRMWARE_CHECK] = False
    with patch("custom_components.idm_heatpump.telemetry_entities.er.async_get", return_value=registry):
        await status._async_options_updated(MagicMock(), entry)
    registry.async_remove.assert_called_once_with(status.entity_id)
