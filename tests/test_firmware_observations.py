"""Independent firmware consent and minimal metadata privacy boundary."""

from __future__ import annotations

import asyncio
import time
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import pytest
from test_telemetry import make_telemetry

from custom_components.idm_heatpump.const import (
    CONF_FIRMWARE_CHECK,
    CONF_FIRMWARE_CONSENT_AT,
    CONF_FIRMWARE_POLICY,
    CONF_PLANT_MODEL,
    CONF_TELEMETRY,
)
from custom_components.idm_heatpump.firmware_observations import (
    FIRMWARE_CHECK_DATA_KEY,
    FIRMWARE_POLICY,
    FIRMWARE_RESULT_DATA_KEY,
    FirmwareObservations,
    _restorable_result,
)


def make_firmware(enabled=True):
    _, entry, coordinator = make_telemetry(False)
    hass = MagicMock()
    hass.config_entries.async_update_entry.side_effect = lambda target, **kwargs: setattr(
        target, "data", kwargs["data"]
    )
    entry.options.update(
        {
            CONF_FIRMWARE_CHECK: enabled,
            CONF_FIRMWARE_POLICY: FIRMWARE_POLICY,
            CONF_FIRMWARE_CONSENT_AT: "2026-11-05T10:00:00+00:00",
        }
    )
    entry.options.pop("telemetry_myidm_id", None)
    coordinator.myidm_id = None
    return FirmwareObservations(hass, entry, coordinator), entry, coordinator


STORED_ANSWER = {
    "latest_firmware": "NAV10_20.24-11",
    "installed_firmware": "NAV10_20.24-9",
    "matching_model": "AERO ALM",
    "series": "nav10_20",
    "status": "observed",
    "model_scope": "controller_and_plant_model",
    "component_status": "reported_component",
    "source": "community_telemetry",
    "newer_observed": True,
    "observations": 3,
    "last_checked": "2026-11-09T12:00:00+00:00",
}


def _session_with_answer(query, latest, newer_observed, *, series="nav10_20"):
    response = MagicMock(status=200)
    response.json = AsyncMock(
        return_value={
            "query": query,
            "source": "community_telemetry",
            "status": "observed",
            "latest_firmware": latest,
            "series": series,
            "observations": 3,
            "newer_observed": newer_observed,
            "model_scope": "controller_and_plant_model",
        }
    )
    context = MagicMock()
    context.__aenter__ = AsyncMock(return_value=response)
    context.__aexit__ = AsyncMock(return_value=False)
    session = MagicMock()
    session.post.return_value = context
    return session


_NAV10_QUERY = {
    "navigator": "navigator_10",
    "navigator_model": "Navigator 10",
    "heatpump_model": "AERO ALM",
    "firmware": "NAV10_20.24-9",
}


def _nav10_session(latest="NAV10_20.24-11", newer_observed=True):
    return _session_with_answer(_NAV10_QUERY, latest, newer_observed)


@pytest.mark.parametrize(
    ("model", "installed", "latest", "family", "controller"),
    [
        ("Navigator 1.7", "n1.7z72", "n1.7z100", "navigator_17", "Navigator 1.7"),
        ("Navigator 1.7", "n1.0z12", "n1.0z14", "navigator_1_0", "Navigator 1.0"),
        ("Navigator 1.0", "n1.0z12", "n1.0z14", "navigator_1_0", "Navigator 1.0"),
    ],
)
async def test_legacy_firmware_payload_and_response(model, installed, latest, family, controller):
    firmware, _, coordinator = make_firmware()
    coordinator.model_name = model
    coordinator.firmware_version = "1.7"
    coordinator.web_supplement.legacy_firmware = installed
    query = {
        "navigator": family,
        "navigator_model": controller,
        "heatpump_model": "AERO ALM",
        "firmware": installed,
    }
    session = _session_with_answer(query, latest, True, series=installed[:5])
    with patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession", return_value=session):
        await firmware.async_refresh_firmware()
    assert session.post.call_args.kwargs["json"] == query
    assert firmware.firmware_result["latest_firmware"] == latest


async def test_no_firmware_query_without_consent():
    telemetry, _, _ = make_firmware(False)
    with patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession") as session:
        await FirmwareObservations.async_refresh_firmware(telemetry)
    session.assert_not_called()


async def test_firmware_response_is_bound_to_requested_plant_metadata():
    telemetry, _, _ = make_firmware()
    telemetry._coordinator.firmware_version = "NAV10_20.24-9"
    response = MagicMock(status=200)
    query = {
        "navigator": "navigator_10",
        "navigator_model": "Navigator 10",
        "heatpump_model": "AERO ALM",
        "firmware": "NAV10_20.24-9",
    }
    response.json = AsyncMock(
        return_value={
            "query": query,
            "source": "community_telemetry",
            "status": "observed",
            "latest_firmware": "NAV10_20.24-11",
            "series": "nav10_20",
            "observations": 2,
            "newer_observed": True,
        }
    )
    context = MagicMock()
    context.__aenter__ = AsyncMock(return_value=response)
    context.__aexit__ = AsyncMock(return_value=False)
    session = MagicMock()
    session.post.return_value = context
    listener = MagicMock()
    remove = telemetry.async_add_firmware_listener(listener)
    with patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession", return_value=session):
        await FirmwareObservations.async_refresh_firmware(telemetry)
    assert session.post.call_args.kwargs["json"] == query
    assert telemetry._entry.options[CONF_TELEMETRY] is False
    assert telemetry.firmware_result["latest_firmware"] == "NAV10_20.24-11"
    listener.assert_called_once()
    remove()
    response.json.return_value["query"] = query | {"heatpump_model": "OTHER MODEL"}
    telemetry.firmware_result = {}
    with patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession", return_value=session):
        await FirmwareObservations.async_refresh_firmware(telemetry)
    assert telemetry.firmware_result.get("latest_firmware") is None
    assert set(telemetry.firmware_result) == {"next_check"}


async def test_withdrawal_cancels_firmware_request_as_well_as_upload():
    telemetry, entry, _ = make_firmware()
    started = asyncio.Event()

    async def wait_forever():
        started.set()
        await asyncio.Future()

    context = MagicMock()
    context.__aenter__ = AsyncMock(side_effect=wait_forever)
    context.__aexit__ = AsyncMock(return_value=False)
    session = MagicMock()
    session.post.return_value = context
    with patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession", return_value=session):
        task = asyncio.create_task(FirmwareObservations.async_refresh_firmware(telemetry))
        await asyncio.wait_for(started.wait(), timeout=2)
        entry.options[CONF_FIRMWARE_CHECK] = False
        await telemetry.async_options_updated(None, entry)
        with pytest.raises(asyncio.CancelledError):
            await task
    assert telemetry._firmware_task is None


def test_firmware_series_keeps_test_and_stable_channels_separate():
    from custom_components.idm_heatpump.telemetry import _firmware_series

    assert _firmware_series("T_NAV10_20.24-1580-g02a20b66f") == "t_nav10_20"
    assert _firmware_series("NAV10_20.24-1580.iup") == "nav10_20"
    assert _firmware_series("m_20.23-165") == "m_20"
    assert _firmware_series("unknown") is None
    assert _firmware_series(None) is None


@pytest.mark.parametrize(
    "options",
    [{}, {"firmware_check": True}, {"firmware_check": True, "firmware_policy": "old", "firmware_consent_at": "yes"}],
)
async def test_firmware_refusal_has_no_timer_storage_or_contact(options):
    client, entry, _ = make_firmware()
    entry.options = options
    with (
        patch("custom_components.idm_heatpump.cloud_scheduler.async_track_time_interval") as timer,
        patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession") as session,
    ):
        assert await client.async_start() is False
        await client.async_tick(datetime.now(UTC))
    timer.assert_not_called()
    session.assert_not_called()
    assert not hasattr(client, "_store")


async def test_firmware_has_independent_lifecycle_and_six_hour_timer():
    client, entry, _ = make_firmware()
    client.async_refresh_firmware = AsyncMock()
    with patch("custom_components.idm_heatpump.cloud_scheduler.async_track_time_interval") as timer:
        assert await client.async_start()
        assert timer.call_args.args[2].total_seconds() == 60
    client.async_refresh_firmware.assert_not_awaited()
    client._next_firmware_check = 0
    await client.async_tick(datetime.now(UTC))
    assert client.async_refresh_firmware.await_count == 1
    entry.options[CONF_TELEMETRY] = False
    await client.async_options_updated(None, entry)
    assert client.enabled
    entry.options[CONF_FIRMWARE_CHECK] = False
    await client.async_options_updated(None, entry)
    assert not client.enabled


async def test_unknown_firmware_consent_never_contacts_server():
    firmware, entry, _ = make_firmware()
    entry.options[CONF_FIRMWARE_POLICY] = "unsupported-policy"
    with patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession") as session:
        await firmware.async_refresh_firmware()
    assert not firmware.enabled
    session.assert_not_called()


@pytest.mark.parametrize("scope,expected", [("controller_and_plant_model", False), ("unconfirmed_component", None)])
async def test_existing_consent_and_single_report_show_latest_without_update_notice(scope, expected):
    firmware, entry, coordinator = make_firmware()
    assert entry.options[CONF_FIRMWARE_POLICY] == "idm-firmware-v1"
    coordinator.firmware_version = "NAV10_20.24-9"
    query = {
        "navigator": "navigator_10",
        "navigator_model": "Navigator 10",
        "heatpump_model": "AERO ALM",
        "firmware": coordinator.firmware_version,
    }
    response = MagicMock(status=200)
    response.json = AsyncMock(
        return_value={
            "query": query,
            "source": "community_telemetry",
            "status": "observed",
            "latest_firmware": query["firmware"],
            "series": "nav10_20",
            "observations": 1,
            "newer_observed": scope == "unconfirmed_component",
            "model_scope": scope,
            "component_status": "reported_component",
        }
    )
    context = MagicMock()
    context.__aenter__ = AsyncMock(return_value=response)
    context.__aexit__ = AsyncMock(return_value=False)
    session = MagicMock()
    session.post.return_value = context
    with patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession", return_value=session):
        await firmware.async_refresh_firmware()
    assert firmware.enabled
    assert firmware.firmware_result["latest_firmware"] == query["firmware"]
    assert firmware.firmware_result["newer_observed"] is expected
    assert firmware.firmware_result["component_status"] == "reported_component"


async def test_restart_restores_last_answer_without_contacting_the_server():
    """The sensor keeps its value across restarts; the load delay bridges it."""
    firmware, entry, _ = make_firmware()
    entry.data[FIRMWARE_RESULT_DATA_KEY] = dict(STORED_ANSWER)
    with (
        patch("custom_components.idm_heatpump.cloud_scheduler.async_track_time_interval"),
        patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession") as session,
    ):
        assert await firmware.async_start()
        session.assert_not_called()
    restored = firmware.firmware_result
    assert restored["latest_firmware"] == "NAV10_20.24-11"
    assert restored["newer_observed"] is True
    assert restored["last_checked"] == "2026-11-09T12:00:00+00:00"
    assert restored["status"] == "observed"
    assert "next_check" in restored
    firmware.stop()


async def test_startup_publishes_the_restored_answer_to_registered_listeners():
    """An entity that subscribed before the observer started learns the restored answer."""
    firmware, entry, _ = make_firmware()
    entry.data[FIRMWARE_RESULT_DATA_KEY] = dict(STORED_ANSWER)
    listener = MagicMock()
    firmware.async_add_firmware_listener(listener)
    with (
        patch("custom_components.idm_heatpump.cloud_scheduler.async_track_time_interval"),
        patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession") as session,
    ):
        assert await firmware.async_start()
        session.assert_not_called()
    listener.assert_called_once()
    assert firmware.firmware_result["latest_firmware"] == "NAV10_20.24-11"
    firmware.stop()


async def test_startup_with_unreadable_entry_data_stays_scheduled():
    """A corrupt entry store never breaks the startup; the observer just has no old answer."""
    firmware, entry, _ = make_firmware()
    entry.data = None
    with (
        patch("custom_components.idm_heatpump.cloud_scheduler.async_track_time_interval"),
        patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession") as session,
    ):
        assert await firmware.async_start()
        session.assert_not_called()
    assert firmware.firmware_result["status"] == "scheduled"
    assert "next_check" in firmware.firmware_result
    firmware.stop()


async def test_answer_is_saved_and_kept_until_a_newer_one_replaces_it():
    firmware, entry, coordinator = make_firmware()
    coordinator.firmware_version = "NAV10_20.24-9"
    query = {
        "navigator": "navigator_10",
        "navigator_model": "Navigator 10",
        "heatpump_model": "AERO ALM",
        "firmware": "NAV10_20.24-9",
    }
    session = _session_with_answer(query, "NAV10_20.24-11", True)
    with patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession", return_value=session):
        await firmware.async_refresh_firmware()
    stored = entry.data[FIRMWARE_RESULT_DATA_KEY]
    assert stored["latest_firmware"] == "NAV10_20.24-11"
    assert stored["newer_observed"] is True

    # Restart: the same entry restores the stored answer without a request.
    restarted = FirmwareObservations(firmware._hass, entry, coordinator)
    with (
        patch("custom_components.idm_heatpump.cloud_scheduler.async_track_time_interval"),
        patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession") as session2,
    ):
        assert await restarted.async_start()
        session2.assert_not_called()
    assert restarted.firmware_result["latest_firmware"] == "NAV10_20.24-11"
    restarted.stop()

    # The next answer replaces the stored one; nothing older survives.
    session = _session_with_answer(query, "NAV10_20.24-12", True)
    with patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession", return_value=session):
        await firmware.async_refresh_firmware()
    assert entry.data[FIRMWARE_RESULT_DATA_KEY]["latest_firmware"] == "NAV10_20.24-12"


async def test_a_completed_check_survives_an_unreadable_entry_store():
    """The catalog answer is still reported when nothing can be written to entry.data."""
    firmware, entry, coordinator = make_firmware()
    coordinator.firmware_version = "NAV10_20.24-9"
    entry.data = None
    with patch(
        "custom_components.idm_heatpump.firmware_observations.async_get_clientsession",
        return_value=_nav10_session(),
    ):
        assert await firmware.async_refresh_firmware() == "completed"
    assert firmware.firmware_result["latest_firmware"] == "NAV10_20.24-11"
    assert firmware.check_state == "completed"


async def test_a_completed_check_survives_a_missing_entry_updater():
    """Without a usable config-entries API nothing is stored, but the check stays complete."""
    firmware, entry, coordinator = make_firmware()
    coordinator.firmware_version = "NAV10_20.24-9"
    firmware._hass.config_entries.async_update_entry = None
    with patch(
        "custom_components.idm_heatpump.firmware_observations.async_get_clientsession",
        return_value=_nav10_session(),
    ):
        assert await firmware.async_refresh_firmware() == "completed"
    assert FIRMWARE_RESULT_DATA_KEY not in entry.data
    assert FIRMWARE_CHECK_DATA_KEY not in entry.data
    assert firmware.check_status()["last_outcome"] == "completed"


async def test_a_failing_persistence_is_logged_and_keeps_the_check_outcome():
    """A broken registry must not break the firmware check itself."""
    firmware, _, coordinator = make_firmware()
    coordinator.firmware_version = "NAV10_20.24-9"
    firmware._hass.config_entries.async_update_entry.side_effect = RuntimeError("registry gone")
    with (
        patch(
            "custom_components.idm_heatpump.firmware_observations.async_get_clientsession",
            return_value=_nav10_session(),
        ),
        patch("custom_components.idm_heatpump.firmware_observations._LOGGER") as logger,
    ):
        assert await firmware.async_refresh_firmware() == "completed"
    # Both persistence attempts (result and check outcome) failed safely.
    assert logger.debug.call_count == 2
    assert all(call.kwargs["exc_info"] is True for call in logger.debug.call_args_list)
    assert firmware.check_status()["last_outcome"] == "completed"


@pytest.mark.parametrize(
    "payload",
    [
        None,
        "NAV10_20.24-11",
        STORED_ANSWER | {"source": "manufacturer"},
        STORED_ANSWER | {"status": "withdrawn"},
        {key: value for key, value in STORED_ANSWER.items() if key != "status"},
        {key: value for key, value in STORED_ANSWER.items() if key != "last_checked"},
    ],
)
def test_corrupt_or_foreign_persisted_answers_are_ignored(payload):
    assert _restorable_result(payload) is None


def test_mistyped_fields_fall_back_to_none_but_keep_the_answer():
    restored = _restorable_result(STORED_ANSWER | {"latest_firmware": 11, "observations": "many"})
    assert restored is not None
    assert restored["latest_firmware"] is None
    assert restored["observations"] is None
    assert restored["newer_observed"] is True


@pytest.mark.parametrize(
    ("stored", "expected"),
    [(True, None), (False, None), (3.0, 3)],
)
def test_stored_observation_counts_are_type_checked_before_restoring(stored, expected):
    """Booleans are not counts; a whole-number float restores as its integer."""
    restored = _restorable_result(STORED_ANSWER | {"observations": stored})
    assert restored is not None
    assert restored["observations"] == expected


async def test_stop_keeps_the_notice_but_withdrawal_clears_notice_and_stored_answer():
    from custom_components.idm_heatpump import _entry_reload_fingerprint

    firmware, entry, _ = make_firmware()
    entry.data[FIRMWARE_RESULT_DATA_KEY] = dict(STORED_ANSWER)
    fingerprint_before = _entry_reload_fingerprint(entry)
    with patch("custom_components.idm_heatpump.firmware_notice.ir.async_delete_issue") as delete_issue:
        firmware.stop()
        delete_issue.assert_not_called()
    assert _entry_reload_fingerprint(entry) == fingerprint_before
    firmware._stopped = False

    entry.options[CONF_FIRMWARE_CHECK] = False
    entry.options.pop(CONF_FIRMWARE_CONSENT_AT, None)
    with (
        patch("custom_components.idm_heatpump.firmware_notice.ir.async_get") as registry,
        patch("custom_components.idm_heatpump.firmware_notice.ir.async_delete_issue") as delete_issue,
    ):
        registry.return_value.issues = {("idm_heatpump", "firmware_observed_private-entry-id_ab"): None}
        await firmware.async_options_updated(None, entry)
        delete_issue.assert_called_once()
    assert FIRMWARE_RESULT_DATA_KEY not in entry.data
    assert not firmware.enabled


def test_stored_answer_key_never_triggers_an_entry_reload():
    from custom_components.idm_heatpump import _entry_reload_fingerprint

    _, entry, _ = make_firmware()
    before = _entry_reload_fingerprint(entry)
    entry.data[FIRMWARE_RESULT_DATA_KEY] = dict(STORED_ANSWER)
    assert _entry_reload_fingerprint(entry) == before


async def test_startup_check_load_spreads_within_fifteen_minutes():
    import secrets as secrets_module

    client, _, _ = make_firmware()
    with (
        patch("custom_components.idm_heatpump.cloud_scheduler.async_track_time_interval"),
        patch(
            "custom_components.idm_heatpump.firmware_observations.secrets.randbelow",
            wraps=secrets_module.randbelow,
        ) as spread,
        patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession") as session,
    ):
        assert await client.async_start()
        assert {call.args[0] for call in spread.call_args_list} == {900}
        session.assert_not_called()
    client.stop()


def _context(status):
    response = MagicMock(status=status)
    context = MagicMock()
    context.__aenter__ = AsyncMock(return_value=response)
    context.__aexit__ = AsyncMock(return_value=False)
    return context


async def test_a_refused_start_forgets_the_answer_of_a_consent_that_no_longer_holds():
    firmware, entry, _ = make_firmware()
    entry.data = {FIRMWARE_RESULT_DATA_KEY: dict(STORED_ANSWER), "host": "private-plant-endpoint"}
    entry.options[CONF_FIRMWARE_POLICY] = "idm-firmware-v0"
    with (
        patch("custom_components.idm_heatpump.cloud_scheduler.async_track_time_interval") as timer,
        patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession") as session,
        patch("custom_components.idm_heatpump.firmware_observations.clear_notices") as clear,
    ):
        assert await firmware.async_start() is False
    # The stored answer and its notice belong to the withdrawn notice revision.
    assert FIRMWARE_RESULT_DATA_KEY not in entry.data
    assert "host" in entry.data
    clear.assert_called_once()
    timer.assert_not_called()
    session.assert_not_called()


async def test_a_catalog_answer_is_reported_as_completed():
    firmware, _, coordinator = make_firmware()
    coordinator.firmware_version = "NAV10_20.24-9"
    query = {
        "navigator": "navigator_10",
        "navigator_model": "Navigator 10",
        "heatpump_model": "AERO ALM",
        "firmware": "NAV10_20.24-9",
    }
    session = _session_with_answer(query, "NAV10_20.24-11", True)
    with patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession", return_value=session):
        assert await firmware.async_refresh_firmware() == "completed"
    assert firmware.firmware_result["installed_firmware"] == "NAV10_20.24-9"
    status = firmware.check_status()
    assert status["last_outcome"] == "completed"
    assert status["last_check"] == firmware.firmware_result["last_checked"]


async def test_an_answer_from_another_series_is_discarded():
    """A cross-series answer never becomes an observation of this plant."""
    firmware, entry, coordinator = make_firmware()
    coordinator.firmware_version = "NAV10_20.24-9"
    session = _session_with_answer(_NAV10_QUERY, "NAV10_19.23-5", True, series="nav10_19")
    with (
        patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession", return_value=session),
        patch("custom_components.idm_heatpump.firmware_observations._LOGGER") as logger,
    ):
        assert await firmware.async_refresh_firmware() == "unavailable"
    assert firmware.firmware_result.get("status") is None
    assert FIRMWARE_RESULT_DATA_KEY not in entry.data
    assert firmware.check_status()["last_error_reason"] == "series_mismatch"
    assert logger.debug.call_args.args[0] == (
        "IDM firmware catalog answer left the installed series; the last observation is kept"
    )


async def test_an_answer_with_an_unknown_status_is_discarded():
    firmware, entry, coordinator = make_firmware()
    coordinator.firmware_version = "NAV10_20.24-9"
    session = _nav10_session()
    response = session.post.return_value.__aenter__.return_value
    response.json.return_value["status"] = "withdrawn"
    with patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession", return_value=session):
        assert await firmware.async_refresh_firmware() == "unavailable"
    assert firmware.firmware_result.get("status") is None
    assert FIRMWARE_RESULT_DATA_KEY not in entry.data
    assert firmware.check_status()["last_error_reason"] == "unknown_status"


async def test_a_timeout_is_reported_as_unavailable_without_a_result():
    firmware, _, _ = make_firmware()
    context = MagicMock()
    context.__aenter__ = AsyncMock(side_effect=TimeoutError())
    context.__aexit__ = AsyncMock(return_value=False)
    session = MagicMock()
    session.post.return_value = context
    with (
        patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession", return_value=session),
        patch("custom_components.idm_heatpump.firmware_observations._LOGGER") as logger,
    ):
        assert await firmware.async_refresh_firmware() == "unavailable"
    assert firmware.check_status()["last_error_reason"] == "timeout"
    assert firmware.check_status()["consecutive_failures"] == 1
    assert firmware.firmware_result.get("status") is None
    # Only the fixed phrase is logged, never endpoint or query details.
    assert logger.debug.call_args.args == (
        "IDM firmware observations unavailable (TimeoutError); local plant operation is unaffected",
    )


async def test_invalid_json_from_the_catalog_is_reported_as_unavailable():
    firmware, _, _ = make_firmware()
    response = MagicMock(status=200)
    response.json = AsyncMock(side_effect=ValueError("not json"))
    context = MagicMock()
    context.__aenter__ = AsyncMock(return_value=response)
    context.__aexit__ = AsyncMock(return_value=False)
    session = MagicMock()
    session.post.return_value = context
    with (
        patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession", return_value=session),
        patch("custom_components.idm_heatpump.firmware_observations._LOGGER") as logger,
    ):
        assert await firmware.async_refresh_firmware() == "unavailable"
    assert firmware.check_status()["last_error_reason"] == "invalid_json"
    assert firmware.check_status()["consecutive_failures"] == 1
    assert logger.debug.call_args.args == (
        "IDM firmware observations unavailable (ValueError); local plant operation is unaffected",
    )


@pytest.mark.parametrize("status", [204, 302, 400, 429, 500, 503])
async def test_a_catalog_without_an_ok_answer_is_reported_and_logged_without_content(status):
    firmware, _, _ = make_firmware()
    session = MagicMock()
    session.post.return_value = _context(status)
    with (
        patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession", return_value=session),
        patch("custom_components.idm_heatpump.firmware_observations._LOGGER") as logger,
    ):
        assert await firmware.async_refresh_firmware() == "unavailable"
    assert firmware.firmware_result.get("status") is None
    # The status code is a lazy logging argument; no answer content is logged.
    assert logger.debug.call_args.args == (
        "IDM firmware catalog answered with HTTP %s; the last observation is kept",
        status,
    )
    assert firmware.check_status()["last_outcome"] == "unavailable"
    # A failed check keeps its regular six-hour slot instead of retrying at once.
    assert firmware._next_firmware_check > time.time() + 21500


async def test_an_answer_that_does_not_belong_to_this_plant_is_reported_as_unavailable():
    firmware, _, coordinator = make_firmware()
    coordinator.firmware_version = "NAV10_20.24-9"
    other_query = {
        "navigator": "navigator_10",
        "navigator_model": "Navigator 10",
        "heatpump_model": "AERO ALM",
        "firmware": "NAV10_20.24-99",
    }
    session = _session_with_answer(other_query, "NAV10_20.24-11", True)
    with patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession", return_value=session):
        assert await firmware.async_refresh_firmware() == "unavailable"
    assert firmware.firmware_result.get("status") is None


async def test_a_network_error_is_reported_as_unavailable_without_exception_text():
    firmware, _, _ = make_firmware()
    context = MagicMock()
    context.__aenter__ = AsyncMock(side_effect=aiohttp.ClientConnectionError("private detail"))
    context.__aexit__ = AsyncMock(return_value=False)
    session = MagicMock()
    session.post.return_value = context
    with (
        patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession", return_value=session),
        patch("custom_components.idm_heatpump.firmware_observations._LOGGER") as logger,
    ):
        assert await firmware.async_refresh_firmware() == "unavailable"
    assert firmware.check_status()["last_outcome"] == "unavailable"
    # Only the exception type reaches the log, never its text.
    assert logger.debug.call_args.args[1] == "ClientConnectionError"
    assert "private detail" not in logger.debug.call_args.args[0]


async def test_a_check_running_twice_reports_the_second_as_in_progress():
    firmware, _, _ = make_firmware()
    entered = asyncio.Event()
    release = asyncio.Event()

    async def enter():
        entered.set()
        await asyncio.wait_for(release.wait(), timeout=5)
        return MagicMock(status=503)

    context = MagicMock()
    context.__aenter__ = AsyncMock(side_effect=enter)
    context.__aexit__ = AsyncMock(return_value=False)
    session = MagicMock()
    session.post.return_value = context
    with patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession", return_value=session):
        first = asyncio.create_task(firmware.async_refresh_firmware())
        await asyncio.wait_for(entered.wait(), timeout=5)
        try:
            assert await firmware.async_refresh_firmware() == "in_progress"
        finally:
            release.set()
        assert await asyncio.wait_for(first, timeout=5) == "unavailable"
    assert session.post.call_count == 1


async def test_no_recheck_before_the_first_scheduled_check():
    firmware, _, coordinator = make_firmware()
    coordinator.firmware_version = "NAV10_20.24-9"
    session = MagicMock()
    with (
        patch("custom_components.idm_heatpump.cloud_scheduler.async_track_time_interval"),
        patch("custom_components.idm_heatpump.firmware_observations.secrets.randbelow", return_value=600),
        patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession", return_value=session),
    ):
        assert await firmware.async_start() is True
        observe = coordinator.async_add_listener.call_args.args[0]
        spread_slot = firmware._next_firmware_check

        # A change right after startup keeps the random startup slot; the
        # spread must not collapse for every client that restarts.
        coordinator.firmware_version = "NAV10_20.24-12"
        observe()
        assert firmware._next_firmware_check == spread_slot
        session.assert_not_called()


async def test_a_firmware_that_appears_only_after_a_first_check_without_one_is_a_change():
    firmware, _, coordinator = make_firmware()
    coordinator.firmware_version = None
    session = MagicMock()
    with (
        patch("custom_components.idm_heatpump.cloud_scheduler.async_track_time_interval"),
        patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession", return_value=session),
    ):
        assert await firmware.async_start() is True
        observe = coordinator.async_add_listener.call_args.args[0]
        asked = {
            "navigator": "navigator_10",
            "navigator_model": "Navigator 10",
            "heatpump_model": "AERO ALM",
            "firmware": None,
        }
        session.post.return_value = _session_with_answer(asked, None, False).post.return_value
        firmware._next_firmware_check = 0.0
        await firmware.async_tick(datetime.now(UTC))
        assert session.post.call_count == 1
        assert firmware._queried_firmware is None
        firmware._last_firmware_check = time.time() - 901

        coordinator.firmware_version = "NAV10_20.24-12"
        observe()
        assert firmware._next_firmware_check == 0.0


async def test_withdrawing_consent_during_a_check_reports_the_withdrawal():
    firmware, entry, coordinator = make_firmware()
    coordinator.firmware_version = "NAV10_20.24-9"
    asked = {
        "navigator": "navigator_10",
        "navigator_model": "Navigator 10",
        "heatpump_model": "AERO ALM",
        "firmware": "NAV10_20.24-9",
    }
    response = _session_with_answer(asked, "NAV10_20.24-11", True).post.return_value.__aenter__.return_value

    async def enter():
        # Consent is withdrawn while the request is in flight.
        entry.options[CONF_FIRMWARE_CHECK] = False
        return response

    context = MagicMock()
    context.__aenter__ = AsyncMock(side_effect=enter)
    context.__aexit__ = AsyncMock(return_value=False)
    session = MagicMock()
    session.post.return_value = context
    with patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession", return_value=session):
        assert await firmware.async_refresh_firmware() == "consent_required"
    assert firmware.firmware_result.get("status") is None


async def test_a_changed_firmware_is_checked_at_the_next_tick_instead_of_hours_later():
    firmware, _, coordinator = make_firmware()
    coordinator.firmware_version = "NAV10_20.24-9"
    session = MagicMock()
    with (
        patch("custom_components.idm_heatpump.cloud_scheduler.async_track_time_interval"),
        patch("custom_components.idm_heatpump.firmware_observations.secrets.randbelow", return_value=600),
        patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession", return_value=session),
    ):
        assert await firmware.async_start() is True
        coordinator.async_add_listener.assert_called_once()
        observe = coordinator.async_add_listener.call_args.args[0]

        # The first scheduled check asked about the startup firmware.
        asked = {
            "navigator": "navigator_10",
            "navigator_model": "Navigator 10",
            "heatpump_model": "AERO ALM",
            "firmware": "NAV10_20.24-9",
        }
        session.post.return_value = _session_with_answer(asked, "NAV10_20.24-11", True).post.return_value
        firmware._next_firmware_check = 0.0
        await firmware.async_tick(datetime.now(UTC))
        assert session.post.call_count == 1
        # A quarter of an hour has passed since that check.
        firmware._last_firmware_check = time.time() - 901

        coordinator.firmware_version = "NAV10_20.24-12"
        observe()
        assert firmware._next_firmware_check == 0.0
        query = {
            "navigator": "navigator_10",
            "navigator_model": "Navigator 10",
            "heatpump_model": "AERO ALM",
            "firmware": "NAV10_20.24-12",
        }
        session.post.return_value = _session_with_answer(query, "NAV10_20.24-14", True).post.return_value
        await firmware.async_tick(datetime.now(UTC))
        assert session.post.call_count == 2
        assert session.post.call_args.kwargs["json"] == query
        assert firmware.firmware_result["installed_firmware"] == "NAV10_20.24-12"
        regular_slot = firmware._next_firmware_check
        assert regular_slot > time.time() + 21500

        # The same firmware again, or a second change right after a check, waits
        # for the regular slot: the catalog must not see a retry storm.
        observe()
        assert firmware._next_firmware_check == regular_slot
        coordinator.firmware_version = "NAV10_20.24-15"
        observe()
        assert firmware._next_firmware_check == regular_slot


def test_an_unconfirmed_pro_component_answer_survives_a_restart():
    restored = _restorable_result({**STORED_ANSWER, "component_status": "unconfirmed_pro_component"})

    assert restored is not None
    assert restored["component_status"] == "unconfirmed_pro_component"


async def test_firmware_query_falls_back_to_the_entered_plant_model():
    firmware, entry, coordinator = make_firmware()
    entry.options[CONF_PLANT_MODEL] = "AERO ALM 6-15"
    coordinator.web_supplement.heatpump_model = None
    coordinator.firmware_version = "NAV10_20.24-9"
    query = {
        "navigator": "navigator_10",
        "navigator_model": "Navigator 10",
        "heatpump_model": "AERO ALM 6-15",
        "firmware": "NAV10_20.24-9",
    }
    session = _session_with_answer(query, "NAV10_20.24-11", True)
    with patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession", return_value=session):
        await firmware.async_refresh_firmware()
    assert session.post.call_args.kwargs["json"] == query
    assert set(session.post.call_args.kwargs["json"]) == {"navigator", "navigator_model", "heatpump_model", "firmware"}


async def _check_with(answer_session):
    firmware, entry, coordinator = make_firmware()
    coordinator.firmware_version = "NAV10_20.24-9"
    with patch(
        "custom_components.idm_heatpump.firmware_observations.async_get_clientsession", return_value=answer_session
    ):
        outcome = await firmware.async_refresh_firmware()
    firmware.stop()
    return outcome, entry, coordinator


def _offline_session():
    context = MagicMock()
    context.__aenter__ = AsyncMock(side_effect=OSError("down"))
    context.__aexit__ = AsyncMock(return_value=False)
    session = MagicMock()
    session.post.return_value = context
    return session


async def test_check_outcome_and_time_survive_a_restart():
    """The status sensor keeps completed (or unavailable) and its real time."""
    query = {
        "navigator": "navigator_10",
        "navigator_model": "Navigator 10",
        "heatpump_model": "AERO ALM",
        "firmware": "NAV10_20.24-9",
    }
    outcome, entry, coordinator = await _check_with(_session_with_answer(query, "NAV10_20.24-11", True))
    assert outcome == "completed"
    first_time = entry.data[FIRMWARE_CHECK_DATA_KEY]["checked_at"]
    assert entry.data[FIRMWARE_CHECK_DATA_KEY]["outcome"] == "completed"

    with (
        patch("custom_components.idm_heatpump.cloud_scheduler.async_track_time_interval"),
        patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession") as session,
    ):
        firmware = FirmwareObservations(MagicMock(), entry, coordinator)
        assert await firmware.async_start()
        session.assert_not_called()
    assert firmware.check_state == "completed"
    assert firmware.check_status()["last_outcome"] == "completed"
    assert firmware.check_status()["last_check"] == first_time
    # The firmware known at startup is not a change: the startup slot stays.
    slot = firmware._next_firmware_check
    firmware.observe_firmware()
    assert firmware._next_firmware_check == slot
    firmware.stop()


async def test_an_unavailable_outcome_survives_a_restart_too():
    outcome, entry, coordinator = await _check_with(_offline_session())
    assert outcome == "unavailable"
    offline_time = entry.data[FIRMWARE_CHECK_DATA_KEY]["checked_at"]
    with (
        patch("custom_components.idm_heatpump.cloud_scheduler.async_track_time_interval"),
        patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession") as session,
    ):
        firmware = FirmwareObservations(MagicMock(), entry, coordinator)
        assert await firmware.async_start()
        session.assert_not_called()
    assert firmware.check_state == "unavailable"
    assert firmware.check_status()["last_check"] == offline_time
    firmware.stop()


@pytest.mark.parametrize(
    "stored",
    [
        {"outcome": "completed", "checked_at": "2999-01-01T00:00:00+00:00"},
        {"outcome": "completed", "checked_at": "2026-11-09T12:00:00"},
        {"outcome": "consent_required", "checked_at": "2026-11-09T12:00:00+00:00"},
        {"outcome": "completed", "checked_at": "yesterday"},
        {"checked_at": "2026-11-09T12:00:00+00:00"},
        "completed",
        None,
    ],
)
async def test_only_a_known_past_check_is_restored(stored):
    _, entry, coordinator = make_firmware()
    entry.data[FIRMWARE_CHECK_DATA_KEY] = stored
    with (
        patch("custom_components.idm_heatpump.cloud_scheduler.async_track_time_interval"),
        patch("custom_components.idm_heatpump.firmware_observations.async_get_clientsession") as session,
    ):
        firmware = FirmwareObservations(MagicMock(), entry, coordinator)
        assert await firmware.async_start()
        session.assert_not_called()
    assert firmware.check_state == "not_checked"
    assert firmware.check_status()["last_check"] is None
    firmware.stop()


async def test_persisting_the_check_never_reloads_the_entry_and_withdrawal_removes_it():
    from custom_components.idm_heatpump import _entry_reload_fingerprint

    outcome, entry, coordinator = await _check_with(_offline_session())
    assert outcome == "unavailable"
    assert FIRMWARE_CHECK_DATA_KEY in entry.data
    assert _entry_reload_fingerprint(entry) is not None
    entry.options[CONF_FIRMWARE_CHECK] = False
    # The test double whose async_update_entry really writes entry.data.
    firmware, _, _ = make_firmware()
    hass = firmware._hass
    firmware = FirmwareObservations(hass, entry, coordinator)
    del coordinator
    with (
        patch("custom_components.idm_heatpump.cloud_scheduler.async_track_time_interval") as timer,
        patch("custom_components.idm_heatpump.firmware_notice.ir.async_get"),
        patch("custom_components.idm_heatpump.firmware_notice.clear_notices"),
    ):
        assert not await firmware.async_start()
        timer.assert_not_called()
    assert FIRMWARE_CHECK_DATA_KEY not in entry.data


async def test_withdrawing_consent_drops_the_stored_check():
    firmware, entry, coordinator = make_firmware()
    entry.data[FIRMWARE_CHECK_DATA_KEY] = {"outcome": "completed", "checked_at": "2026-11-09T12:00:00+00:00"}
    entry.options[CONF_FIRMWARE_CHECK] = False
    entry.options.pop(CONF_FIRMWARE_CONSENT_AT, None)
    with (
        patch("custom_components.idm_heatpump.firmware_notice.ir.async_get"),
        patch("custom_components.idm_heatpump.firmware_notice.clear_notices"),
    ):
        await firmware.async_options_updated(None, entry)
    assert FIRMWARE_CHECK_DATA_KEY not in entry.data
    del coordinator


async def test_withdrawal_without_a_working_updater_cannot_partially_remove_the_entry():
    """No usable config-entries API, no removal: the entry stays whole, never half-cleared."""
    firmware, entry, _ = make_firmware()
    entry.data = {
        FIRMWARE_RESULT_DATA_KEY: dict(STORED_ANSWER),
        FIRMWARE_CHECK_DATA_KEY: {"outcome": "completed", "checked_at": "2026-11-09T12:00:00+00:00"},
    }
    entry.options[CONF_FIRMWARE_CHECK] = False
    entry.options.pop(CONF_FIRMWARE_CONSENT_AT, None)
    firmware._hass.config_entries.async_update_entry = None
    with (
        patch("custom_components.idm_heatpump.firmware_notice.ir.async_get"),
        patch("custom_components.idm_heatpump.firmware_notice.clear_notices"),
        patch("custom_components.idm_heatpump.firmware_observations._LOGGER") as logger,
    ):
        await firmware.async_options_updated(None, entry)
    logger.debug.assert_not_called()
    assert FIRMWARE_RESULT_DATA_KEY in entry.data
    assert FIRMWARE_CHECK_DATA_KEY in entry.data


async def test_a_failing_entry_removal_during_withdrawal_is_logged_and_leaves_the_entry():
    firmware, entry, _ = make_firmware()
    entry.data = {
        FIRMWARE_RESULT_DATA_KEY: dict(STORED_ANSWER),
        FIRMWARE_CHECK_DATA_KEY: {"outcome": "completed", "checked_at": "2026-11-09T12:00:00+00:00"},
    }
    entry.options[CONF_FIRMWARE_CHECK] = False
    entry.options.pop(CONF_FIRMWARE_CONSENT_AT, None)
    firmware._hass.config_entries.async_update_entry.side_effect = RuntimeError("registry gone")
    with (
        patch("custom_components.idm_heatpump.firmware_notice.ir.async_get"),
        patch("custom_components.idm_heatpump.firmware_notice.clear_notices"),
        patch("custom_components.idm_heatpump.firmware_observations._LOGGER") as logger,
    ):
        await firmware.async_options_updated(None, entry)
    assert logger.debug.call_count == 1
    assert logger.debug.call_args.kwargs["exc_info"] is True
    assert FIRMWARE_RESULT_DATA_KEY in entry.data
    assert FIRMWARE_CHECK_DATA_KEY in entry.data


async def test_consecutive_failures_and_error_reason_reset_on_success():
    firmware, _, coordinator = make_firmware()
    coordinator.firmware_version = "NAV10_20.24-9"
    query = {
        "navigator": "navigator_10",
        "navigator_model": "Navigator 10",
        "heatpump_model": "AERO ALM",
        "firmware": "NAV10_20.24-9",
    }
    with patch(
        "custom_components.idm_heatpump.firmware_observations.async_get_clientsession",
        return_value=_offline_session(),
    ):
        assert await firmware.async_refresh_firmware() == "unavailable"
        assert await firmware.async_refresh_firmware() == "unavailable"
    status = firmware.check_status()
    assert status["consecutive_failures"] == 2
    assert status["last_error_reason"] == "connection_error"

    with patch(
        "custom_components.idm_heatpump.firmware_observations.async_get_clientsession",
        return_value=_session_with_answer(query, "NAV10_20.24-11", True),
    ):
        assert await firmware.async_refresh_firmware() == "completed"
    status = firmware.check_status()
    assert status["consecutive_failures"] == 0
    assert status["last_error_reason"] is None
    firmware.stop()
