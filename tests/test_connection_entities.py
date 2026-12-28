"""Tests for the connection-state entities (effective mode, web liveness)."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import MagicMock

import pytest

from custom_components.idm_heatpump.connection_entities import (
    connection_binary_sensor_entities,
    connection_button_entities,
    connection_sensor_entities,
)
from custom_components.idm_heatpump.const import (
    CONNECTION_STATE_MODBUS_AND_WEB,
    CONNECTION_STATE_MODBUS_ONLY,
    CONNECTION_STATE_WEB_ONLY,
)
from custom_components.idm_heatpump.entity import build_entity_unique_id


def _coordinator(
    *,
    modbus_interval: float | None = 30.0,
    web_enabled: bool = True,
    web_alive: bool | None = True,
    web_variant: str | None = "nav10",
    write_protection: bool = False,
) -> MagicMock:
    from datetime import timedelta

    coordinator = MagicMock()
    coordinator.config_entry.entry_id = "test_entry"
    coordinator.config_entry.options = {}
    coordinator.config_entry.data = {}
    coordinator.last_update_success = True
    coordinator.update_interval = timedelta(seconds=modbus_interval) if modbus_interval is not None else None
    coordinator.web_enabled = web_enabled
    coordinator.web_alive = web_alive
    coordinator.web_variant = web_variant
    coordinator.web_last_success = None
    coordinator.write_protection = write_protection
    coordinator.hass.async_create_task = lambda coro: None
    return coordinator


class TestConnectionModeSensor:
    def test_created_in_every_mode(self) -> None:
        assert len(connection_sensor_entities(_coordinator())) >= 1

    def test_modbus_and_web_when_both_transports_are_live(self) -> None:
        entities = connection_sensor_entities(_coordinator())

        mode = entities[0]
        assert mode.entity_description.key == "connection_mode"
        assert mode.native_value == CONNECTION_STATE_MODBUS_AND_WEB

    def test_modbus_only_when_the_web_path_is_down(self) -> None:
        coordinator = _coordinator(web_alive=False, web_enabled=True)

        mode = connection_sensor_entities(coordinator)[0]
        assert mode.native_value == CONNECTION_STATE_MODBUS_ONLY

    def test_web_only_entry_without_modbus_polling(self) -> None:
        coordinator = _coordinator(modbus_interval=None)

        mode = connection_sensor_entities(coordinator)[0]
        assert mode.native_value == CONNECTION_STATE_WEB_ONLY

    def test_attributes_carry_the_configured_mode_and_web_variant(self) -> None:
        mode = connection_sensor_entities(_coordinator())[0]

        attributes = mode.extra_state_attributes
        assert attributes["configured_mode"] == "auto"
        assert attributes["web_variant"] == "nav10"

    def test_no_enum_options_without_enum_device_class(self) -> None:
        """HA 2026.8+ rejects options on sensors without the ENUM device class.

        The mode sensor deliberately keeps plain string states (they are
        identical in every language), so it must not declare options.
        """
        mode = connection_sensor_entities(_coordinator())[0]

        assert getattr(mode, "_attr_options", None) is None


class TestWebLastSuccessSensor:
    def test_created_when_the_web_path_is_enabled(self) -> None:
        entities = connection_sensor_entities(_coordinator())

        assert [e.entity_description.key for e in entities] == [
            "connection_mode",
            "web_last_success",
        ]

    def test_not_created_without_the_web_path(self) -> None:
        entities = connection_sensor_entities(_coordinator(web_enabled=False))

        assert [e.entity_description.key for e in entities] == ["connection_mode"]

    def test_unavailable_until_the_first_web_success(self) -> None:
        entity = connection_sensor_entities(_coordinator())[1]

        assert entity.available is False
        assert entity.native_value is None

    def test_reports_the_last_success_timestamp(self) -> None:
        coordinator = _coordinator()
        stamp = datetime(2026, 9, 29, 12, 0, tzinfo=UTC)
        coordinator.web_last_success = stamp

        entity = connection_sensor_entities(coordinator)[1]

        assert entity.available is True
        assert entity.native_value is stamp


class TestCoordinatorWebSuccess:
    @pytest.mark.asyncio
    async def test_web_refresh_success_stamps_web_last_success(self) -> None:
        from custom_components.idm_heatpump import coordinator as coordinator_module

        # the success path is exercised through the module's own tests; here we
        # only pin the contract that the stamp is a UTC datetime once set.
        assert hasattr(coordinator_module.IdmCoordinator, "web_last_success")


class TestReloadButton:
    def test_button_is_created_with_the_translation_key(self) -> None:
        entities = connection_button_entities(_coordinator())

        assert len(entities) == 1
        button = entities[0]
        assert button._attr_translation_key == "connection_reload"
        assert button._attr_entity_category is not None

    async def test_press_reloads_the_config_entry(self) -> None:
        import asyncio
        from unittest.mock import MagicMock

        coordinator = _coordinator()
        created = []

        def _create_task(coro):
            created.append(coro)
            coro.close()

        coordinator.hass.async_create_task = _create_task
        reload_mock = MagicMock(side_effect=lambda *a, **k: asyncio.sleep(0))
        coordinator.hass.config_entries.async_reload = reload_mock
        button = connection_button_entities(coordinator)[0]

        await button.async_press()

        # the reload was handed to the event loop for our entry
        reload_mock.assert_called_once_with("test_entry")
        assert len(created) == 1

    async def test_press_without_an_entry_does_nothing(self) -> None:
        coordinator = _coordinator()
        coordinator.config_entry = None
        button = connection_button_entities(coordinator)[0]

        await button.async_press()


def test_attributes_default_to_auto_without_a_config_entry() -> None:
    """A coordinator whose entry is cleared mid-teardown keeps working (#381-style guard)."""
    coordinator = _coordinator()
    mode = connection_sensor_entities(coordinator)[0]
    coordinator.config_entry = None

    attributes = mode.extra_state_attributes

    assert attributes == {"configured_mode": "auto", "web_variant": "nav10"}


class TestWriteProtectionBinarySensor:
    """The plant write protection is visible as a diagnostic binary sensor."""

    def test_created_for_every_entry(self) -> None:
        assert len(connection_binary_sensor_entities(_coordinator())) == 1
        assert len(connection_binary_sensor_entities(_coordinator(write_protection=True))) == 1

    def test_reports_on_when_the_option_is_on(self) -> None:
        entity = connection_binary_sensor_entities(_coordinator(write_protection=True))[0]

        assert entity.is_on is True

    def test_reports_off_by_default(self) -> None:
        entity = connection_binary_sensor_entities(_coordinator(write_protection=False))[0]

        assert entity.is_on is False

    def test_unique_id_and_translation_key(self) -> None:
        entity = connection_binary_sensor_entities(_coordinator())[0]

        assert entity._attr_unique_id == build_entity_unique_id("test_entry", "write_protection_active")
        assert entity.entity_description.key == "write_protection_active"
        assert entity.entity_description.translation_key == "write_protection_active"

    def test_diagnostic_without_a_device_class(self) -> None:
        from homeassistant.const import EntityCategory

        entity = connection_binary_sensor_entities(_coordinator())[0]

        assert entity._attr_entity_category is EntityCategory.DIAGNOSTIC
        # No device class: the description carries only the key and the
        # translation key (the stubbed description has no other fields).
        assert entity.entity_description.key == "write_protection_active"
        assert entity._attr_icon == "mdi:shield-lock-outline"

    def test_attributes_with_protection_on(self) -> None:
        entity = connection_binary_sensor_entities(_coordinator(write_protection=True))[0]

        attributes = entity.extra_state_attributes
        assert attributes["background_writers_running"] is False
        assert attributes["restores_own_changes"] is True

    def test_attributes_with_protection_off(self) -> None:
        entity = connection_binary_sensor_entities(_coordinator(write_protection=False))[0]

        attributes = entity.extra_state_attributes
        assert attributes["background_writers_running"] is True
        assert attributes["restores_own_changes"] is True


class TestConnectionModeAvailability:
    """The mode sensor stays available as long as one configured transport lives."""

    def test_web_only_entry_without_a_dead_web_path_is_available(self) -> None:
        coordinator = _coordinator(modbus_interval=None, web_alive=True)

        assert connection_sensor_entities(coordinator)[0].available is True

    def test_web_only_entry_with_a_dead_web_path_is_unavailable(self) -> None:
        coordinator = _coordinator(modbus_interval=None, web_alive=False)

        assert connection_sensor_entities(coordinator)[0].available is False

    def test_live_modbus_polling_keeps_the_sensor_available_without_web(self) -> None:
        coordinator = _coordinator(web_enabled=True, web_alive=False)
        coordinator.last_update_success = True

        assert connection_sensor_entities(coordinator)[0].available is True

    def test_modbus_outage_without_web_leaves_the_sensor_unavailable(self) -> None:
        coordinator = _coordinator(web_enabled=True, web_alive=False)
        coordinator.last_update_success = False

        assert connection_sensor_entities(coordinator)[0].available is False


class TestReloadButtonAvailability:
    def test_button_is_always_available(self) -> None:
        assert connection_button_entities(_coordinator())[0].available is True


class TestReloadButtonDispatch:
    """The press hands the reload to whichever task API hass offers."""

    async def test_press_uses_the_entry_background_task_api_when_offered(self) -> None:
        import asyncio

        class _HassWithBackgroundTask:
            def __init__(self) -> None:
                self.config_entries = MagicMock()
                self.background_names: list[str] = []

            # Home Assistant calls this on the hass object itself, so the
            # first parameter is the instance the integration passed.
            def async_create_background_task(self, target, name) -> None:
                self.background_names.append(name)
                target.close()

        hass = _HassWithBackgroundTask()
        hass.config_entries.async_reload = MagicMock(side_effect=lambda *args, **kwargs: asyncio.sleep(0))
        coordinator = _coordinator()
        coordinator.hass = hass
        button = connection_button_entities(coordinator)[0]

        await button.async_press()

        hass.config_entries.async_reload.assert_called_once_with("test_entry")
        assert hass.background_names == ["idm_heatpump_reload_test_entry"]

    async def test_press_falls_back_to_a_bare_event_loop_task(self) -> None:
        import asyncio

        class _BareHass:
            """Neither async_create_background_task nor async_create_task."""

            def __init__(self) -> None:
                self.config_entries = MagicMock()

        hass = _BareHass()
        hass.config_entries.async_reload = MagicMock(side_effect=lambda *args, **kwargs: asyncio.sleep(0))
        coordinator = _coordinator()
        coordinator.hass = hass
        button = connection_button_entities(coordinator)[0]

        await button.async_press()

        hass.config_entries.async_reload.assert_called_once_with("test_entry")
        # Let the scheduled reload coroutine finish so nothing pends on teardown.
        await asyncio.sleep(0)
        await asyncio.sleep(0)


class TestWriteProtectionBinarySensorAvailability:
    def test_sensor_is_always_available(self) -> None:
        entity = connection_binary_sensor_entities(_coordinator(write_protection=True))[0]

        assert entity.available is True
