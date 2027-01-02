"""Telemetry consent, scope, rate limiting and cancellation regression tests."""

from __future__ import annotations

import asyncio
import json
import time
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import pytest

from custom_components.idm_heatpump import fleet
from custom_components.idm_heatpump.const import (
    CONF_PLANT_MODEL,
    CONF_TELEMETRY,
    CONF_TELEMETRY_CONSENT_AT,
    CONF_TELEMETRY_MYIDM,
    CONF_TELEMETRY_POLICY,
)
from custom_components.idm_heatpump.telemetry import (
    Telemetry,
    _firmware_identity,
    _label,
    _number,
    _version,
    valid_myidm,
)


def make_telemetry(enabled=True):
    entry = MagicMock()
    entry.entry_id = "private-entry-id"
    entry.data = {"host": "private-plant-endpoint", "web_pin": "private-pin"}
    entry.options = {
        CONF_TELEMETRY_POLICY: "idm-telemetry-v3",
        CONF_TELEMETRY: enabled,
        CONF_TELEMETRY_MYIDM: "TEST-Serial-123",
        CONF_TELEMETRY_CONSENT_AT: "2026-11-05T10:00:00+00:00",
    }
    coordinator = MagicMock()
    coordinator.data = {"error_number": 42, "flow_temp": 30, "private": "never-send"}
    coordinator.unused_registers = set()
    coordinator.last_update_success = True
    coordinator.model_name = "Navigator 10"
    coordinator.firmware_version = "V1.23.4"
    coordinator.web_variant = "nav10"
    coordinator.web_alive = True
    coordinator.web_supplement = SimpleNamespace(heatpump_model="AERO ALM")
    coordinator.model_info = SimpleNamespace(has_solar=False, has_pv=True, has_cascade=False, has_isc=False)
    coordinator.poll_statistics = SimpleNamespace(total_polls=100, total_failures=2)
    coordinator.operation_analysis = SimpleNamespace(total_compressor_starts=12, mode_durations={"heating": 100})
    coordinator.energy_statistics = SimpleNamespace(total_electrical_kwh=50, total_thermal_kwh=150)
    with patch("custom_components.idm_heatpump.telemetry.Store") as store:
        store.return_value.async_load = AsyncMock(return_value=None)
        store.return_value.async_save = AsyncMock()
        store.return_value.async_remove = AsyncMock()
        telemetry = Telemetry(MagicMock(), entry, coordinator, "0.25.0-b9")
    return telemetry, entry, coordinator


def fleet_rows(now):
    return [
        {
            "observed": now - (20 - i) * 900,
            "outdoor": -2,
            "indoor": 21,
            "meters": {"heat": i * 0.8, "power": i * 0.2, "starts": i // 4, "defrost": 0},
        }
        for i in range(21)
    ]


def test_fleet_intervals_and_receipt_boundaries():
    now = int(time.time())
    rows = fleet_rows(now)
    stamp = datetime.fromtimestamp(now - 18000, UTC).isoformat()
    own = fleet.contribution(rows, stamp, now)
    partial = fleet.contribution(rows, datetime.fromtimestamp(now - 17999, UTC).isoformat(), now)
    assert partial and partial["minutes"] == 285
    assert own == {"cop": 400, "minutes": 300, "starts": 240, "defrost": 0, "band": -5}
    assert fleet.contribution(rows, datetime.fromtimestamp(now - 900, UTC).isoformat(), now) is None
    assert fleet.consent({fleet.TOGGLE: True, fleet.NOTICE: fleet.POLICY, fleet.STAMP: "invalid"}) == ""
    for bad in [
        None,
        {"policy": fleet.POLICY, "medians": {"cop": True}},
        {"policy": fleet.POLICY, "medians": {}, "status": "ready"},
    ]:
        with pytest.raises(ValueError):
            fleet.receipt(bad, own)
    rows[1]["outdoor"] = 7
    rows[4]["meters"]["power"] = 500
    assert not fleet.contribution(rows, stamp, now)
    rows = fleet_rows(now)
    for row in rows:
        row["meters"].pop("defrost")
    assert fleet.contribution(rows, stamp, now)["defrost"] is None
    other = [{**r, "observed": r["observed"] - 20000, "outdoor": 7} for r in rows]
    assert fleet.contribution(other + rows, datetime.fromtimestamp(now - 40000, UTC).isoformat(), now)["band"] == 5


async def test_fleet_second_post_is_optional_minimal_and_isolated():
    telemetry, entry, _ = make_telemetry()
    assert telemetry.fleet_status() == {"status": "off"}
    now = int(time.time())
    stamp = datetime.fromtimestamp(now - 20000, UTC).isoformat()
    entry.options.update({fleet.TOGGLE: True, fleet.NOTICE: fleet.POLICY, fleet.STAMP: stamp})
    telemetry._fleet_stamp = stamp
    entry.runtime_data.optimizer = None
    assert telemetry.fleet_status()["status"] == "waiting"
    report = telemetry.payload() | {"report_id": "a" * 32}
    await telemetry._share_fleet(report)
    assert telemetry.fleet_status()["status"] == "setup"
    entry.runtime_data.optimizer = SimpleNamespace(rows=[])
    await telemetry._share_fleet(report)
    entry.runtime_data.optimizer.rows = fleet_rows(now)
    with patch("custom_components.idm_heatpump.telemetry.async_get_clientsession") as session:
        post = session.return_value.post
        ok = MagicMock()
        ok.__aenter__.return_value.status = 201
        comparison = MagicMock()
        comparison.__aenter__.return_value.status = 200
        comparison.__aenter__.return_value.json = AsyncMock(
            return_value={"status": "ready", "policy": fleet.POLICY, "medians": {"cop": 370}}
        )
        post.side_effect = [ok, comparison]
        assert await telemetry.async_send_now() == "accepted"
        assert post.call_count == 2
        packet = post.call_args.kwargs["json"]
        assert set(packet) == {"policy", "report_id", "consent_at", "band", "minutes", "cop", "starts", "defrost"}
        assert packet["report_id"] == post.call_args_list[0].kwargs["json"]["report_id"]
        assert telemetry.fleet_status()["medians"] == {"cop": 370}
        saved = telemetry._serialize()
        telemetry._store.async_load.return_value = saved
        await telemetry.async_start()
        await telemetry._share_fleet(report)
        assert post.call_count == 2
        telemetry._fleet_at = 0
        post.side_effect = TimeoutError
        await telemetry._share_fleet(report)
        assert telemetry.fleet_status()["status"] == "unavailable"
        telemetry._fleet_at = 0

        async def withdraw(snapshot):
            entry.options[fleet.TOGGLE] = False

        telemetry._store.async_save.side_effect = withdraw
        await telemetry._share_fleet(report)
        assert post.call_count == 3 and telemetry.fleet_status()["status"] == "off"


async def test_no_means_no_collection_storage_timer_or_network():
    telemetry, entry, _ = make_telemetry(False)
    with (
        patch("custom_components.idm_heatpump.cloud_scheduler.async_track_time_interval") as timer,
        patch("custom_components.idm_heatpump.telemetry.async_get_clientsession") as session,
    ):
        await telemetry.async_start()
        telemetry.observe()
        await telemetry.async_tick(datetime.now(UTC))
    telemetry._store.async_load.assert_not_called()
    telemetry._store.async_save.assert_not_called()
    telemetry._store.async_remove.assert_not_called()
    entry.async_on_unload.assert_not_called()
    timer.assert_not_called()
    session.assert_not_called()
    assert not telemetry._errors


async def test_telemetry_alone_never_queries_firmware_catalog():
    telemetry, _, _ = make_telemetry()
    with patch("custom_components.idm_heatpump.telemetry.async_get_clientsession") as session:
        assert await telemetry.async_start()
        await telemetry.async_tick(datetime.now(UTC))
    session.assert_not_called()
    assert not hasattr(telemetry, "firmware_result")


@pytest.mark.parametrize(
    ("policy", "consent"),
    [("idm-telemetry-v2", "2026-11-05T10:00:00+00:00"), ("idm-telemetry-v3", "")],
)
async def test_a_refused_start_erases_data_collected_under_a_consent_that_no_longer_holds(policy, consent):
    telemetry, entry, _ = make_telemetry()
    entry.options[CONF_TELEMETRY_POLICY] = policy
    entry.options[CONF_TELEMETRY_CONSENT_AT] = consent
    with (
        patch("custom_components.idm_heatpump.cloud_scheduler.async_track_time_interval") as timer,
        patch("custom_components.idm_heatpump.telemetry.async_get_clientsession") as session,
    ):
        assert await telemetry.async_start() is False
    # The stored aggregate and frozen report belong to a void notice; nothing
    # may reuse them, so they must not stay on disk until a later disable.
    telemetry._store.async_load.assert_not_called()
    telemetry._store.async_remove.assert_awaited_once()
    entry.async_on_unload.assert_not_called()
    timer.assert_not_called()
    session.assert_not_called()


@pytest.mark.parametrize("myidm,consent", [("", "yes"), ("invalid@serial", "yes"), ("TEST-123", "")])
async def test_missing_serial_or_consent_never_starts(myidm, consent):
    telemetry, entry, _ = make_telemetry()
    entry.options[CONF_TELEMETRY_MYIDM] = myidm
    entry.options[CONF_TELEMETRY_CONSENT_AT] = consent
    assert await telemetry.async_start() is False
    telemetry._store.async_load.assert_not_called()
    telemetry._store.async_remove.assert_awaited_once()


async def test_persisted_daily_reservation_and_unload_callbacks():
    telemetry, entry, _ = make_telemetry()
    with patch("custom_components.idm_heatpump.cloud_scheduler.async_track_time_interval") as timer:
        await telemetry.async_start()
        assert timer.call_count == 1
        assert entry.async_on_unload.call_count == 4
    assert telemetry._last_attempt <= time.time()
    with patch("custom_components.idm_heatpump.telemetry.async_get_clientsession") as session:
        await telemetry.async_tick(datetime.now(UTC))
        session.assert_not_called()
    telemetry._store.async_load.return_value = {
        "last_attempt": time.time() - 100,
        "consent_at": entry.options[CONF_TELEMETRY_CONSENT_AT],
    }
    with patch("custom_components.idm_heatpump.cloud_scheduler.async_track_time_interval"):
        await telemetry.async_start()
    assert 99 < time.time() - telemetry._last_attempt < 105


def test_complete_allowlist_keeps_serial_unchanged_and_excludes_other_ha_data():
    telemetry, _, coordinator = make_telemetry()
    telemetry.observe()
    telemetry.observe()
    coordinator.web_alive = False
    telemetry.observe()
    coordinator.poll_statistics.total_polls += 4
    coordinator.operation_analysis.total_compressor_starts += 1
    coordinator.energy_statistics.total_electrical_kwh += 2
    payload = telemetry.payload()
    assert payload["myidm_id"] == "TEST-Serial-123"
    assert payload["firmware"] == "V1.23.4"
    assert payload["heatpump_model"] == "AERO ALM"
    assert payload["counters"]["modbus_polls"] == 4
    assert payload["counters"]["compressor_starts"] == 1
    assert payload["counters"]["electrical_kwh"] == 2
    assert payload["counters"]["web_outages"] == 1
    assert payload["error_transitions"] == {"42": 1}
    assert payload["capabilities"]["pv"] is True
    encoded = json.dumps(payload)
    for secret in ("private-entry-id", "private-plant-endpoint", "private-pin", "flow_temp", "never-send"):
        assert secret not in encoded
    assert set(payload) == {
        "schema",
        "policy",
        "myidm_id",
        "consent_at",
        "integration_version",
        "navigator",
        "navigator_model",
        "heatpump_model",
        "firmware",
        "connection_mode",
        "web_variant",
        "capabilities",
        "register_count",
        "observed_hours",
        "counters",
        "error_transitions",
    }
    coordinator.model_info = None
    coordinator.operation_analysis = None
    coordinator.energy_statistics = None
    coordinator.web_supplement = None
    coordinator.web_variant = "unknown"
    payload = telemetry.payload()
    assert payload["heatpump_model"] is None and payload["capabilities"] == {}
    assert set(payload["counters"]) == {"modbus_polls", "modbus_failures", "web_outages"}
    assert payload["web_variant"] is None


@pytest.mark.parametrize("value", [None, True, -1, float("nan"), float("inf"), 1e15, "12"])
def test_invalid_numbers_are_absent(value):
    assert _number(value) is None


@pytest.mark.parametrize("value", ["", None, "bad@email", "ab", "\r\nserial"])
def test_invalid_myidm_is_rejected(value):
    assert not valid_myidm(value)


def test_metadata_validation():
    assert _version("0.25.0-b9") == "0.25.0-b9"
    assert _version("private.host") is None
    assert _label("AERO ALM") == "AERO ALM"
    assert _label("unsafe\ntext") is None
    assert _label("x" * 81) is None


@pytest.mark.parametrize(
    ("model", "firmware", "identity"),
    [
        # A Navigator 1.0 coil map reporting a 1.7 revision is an inconsistent
        # pair: no family, no model — never the wrong identity.
        ("Navigator 1.0", "n1.7z72", (None, None)),
        ("Navigator 1.0", "n1.0z12", ("navigator_1_0", "Navigator 1.0")),
        # Without a readable legacy revision the plant stays anonymous beyond
        # the family label the controller itself reported.
        ("Navigator 1.7", None, (None, "Navigator 1.x")),
        ("Navigator 1.7", "garbage", (None, "Navigator 1.x")),
        ("Navigator 1.7", "n1.7z9", ("navigator_17", "Navigator 1.7")),
        ("Navigator 1.7", "n1.0z12", ("navigator_1_0", "Navigator 1.0")),
        ("Navigator 10", "NAV10_20.24-9", ("navigator_10", "Navigator 10")),
    ],
)
def test_firmware_identity_resolves_legacy_revisions_without_trusting_the_pair(model, firmware, identity):
    assert _firmware_identity(model, firmware) == identity


def test_payload_tolerates_a_partial_options_dictionary():
    telemetry, entry, _ = make_telemetry()
    del entry.options[CONF_TELEMETRY_CONSENT_AT]
    assert telemetry.payload()["consent_at"] == ""


def test_error_transition_quality_and_bounds():
    telemetry, entry, coordinator = make_telemetry()
    coordinator.last_update_success = False
    telemetry.observe()
    coordinator.last_update_success = True
    coordinator.unused_registers = {"error_number"}
    telemetry.observe()
    coordinator.unused_registers = set()
    for value in (None, 1.5, 65536):
        coordinator.data["error_number"] = value
        telemetry.observe()
    assert not telemetry._errors
    for value in range(1, 100):
        coordinator.data["error_number"] = value
        telemetry.observe()
    assert len(telemetry._errors) == 64
    entry.options[CONF_TELEMETRY] = False
    telemetry.observe()
    assert len(telemetry._errors) == 64


@pytest.mark.parametrize("status", [201, 400, 302])
async def test_submission_reserves_slot_before_io_and_never_follows_redirects(status):
    telemetry, entry, _ = make_telemetry()
    telemetry._last_attempt = time.time() - 90000
    response = MagicMock(status=status)
    context = MagicMock()
    context.__aenter__ = AsyncMock(return_value=response)
    context.__aexit__ = AsyncMock(return_value=False)
    session = MagicMock()
    session.post.return_value = context
    with patch("custom_components.idm_heatpump.telemetry.async_get_clientsession", return_value=session):
        await telemetry.async_tick(datetime.now(UTC))
        await telemetry.async_tick(datetime.now(UTC))
    assert session.post.call_count == 1
    assert session.post.call_args.kwargs["allow_redirects"] is False
    # The report is frozen and persisted before I/O for every outcome; only a
    # retryable outcome keeps it, a permanent rejection drops it, and success
    # clears it. Every path persists its final state before returning.
    assert telemetry._store.async_save.await_count == (1 if status == 302 else 2)
    assert telemetry._active_task is None
    assert telemetry._last_result == {201: "accepted", 400: "rejected", 302: "unavailable"}[status]
    assert telemetry._failed_attempts == (0 if status == 201 else 1)
    entry.options[CONF_TELEMETRY] = False
    await telemetry.async_options_updated(None, entry)
    assert telemetry._stopped


@pytest.mark.parametrize("status", [201, 400, 503])
async def test_manual_send_reports_the_real_outcome(status):
    telemetry, _, _ = make_telemetry()
    response = MagicMock(status=status)
    context = MagicMock()
    context.__aenter__ = AsyncMock(return_value=response)
    context.__aexit__ = AsyncMock(return_value=False)
    session = MagicMock()
    session.post.return_value = context
    with patch("custom_components.idm_heatpump.telemetry.async_get_clientsession", return_value=session):
        # A permanent rejection used to answer like an accepted report.
        assert await telemetry.async_send_now() == {201: "accepted", 400: "rejected", 503: "unavailable"}[status]


async def test_manual_send_within_cooldown_reports_that_nothing_was_sent():
    telemetry, _, _ = make_telemetry()
    telemetry._last_attempt = time.time()
    assert await telemetry.async_send_now() is None


def test_the_entered_plant_model_fills_in_only_when_the_controller_reports_none():
    telemetry, entry, coordinator = make_telemetry()
    entry.options[CONF_PLANT_MODEL] = "  AERO   ALM 6-15 "
    coordinator.web_supplement = SimpleNamespace(heatpump_model=None)
    assert telemetry.payload()["heatpump_model"] == "AERO ALM 6-15"

    # The controller's own label always wins.
    coordinator.web_supplement.heatpump_model = "AERO ALM 8-16"
    assert telemetry.payload()["heatpump_model"] == "AERO ALM 8-16"

    # Text the report schema cannot carry is left out rather than shortened.
    coordinator.web_supplement.heatpump_model = None
    entry.options[CONF_PLANT_MODEL] = "x" * 81
    assert telemetry.payload()["heatpump_model"] is None


@pytest.mark.parametrize("model", [["SECRET", "TOKEN"], {"a": 1}, 42, "ALM \U0001f600 6-15", "ALM\x1b[0m"])
def test_model_text_that_is_not_a_plain_label_is_left_out(model):
    telemetry, entry, coordinator = make_telemetry()
    entry.options[CONF_PLANT_MODEL] = model
    coordinator.web_supplement = SimpleNamespace(heatpump_model=None)

    # Only plain letters, digits and a few separators travel; never a rendered
    # container, never control or picture characters.
    assert telemetry.payload()["heatpump_model"] is None


async def test_a_consent_that_lapses_under_a_running_collector_stops_collection_and_removes_the_store():
    telemetry, entry, _ = make_telemetry()
    with patch("custom_components.idm_heatpump.cloud_scheduler.async_track_time_interval"):
        assert await telemetry.async_start() is True
    delayed_saves = telemetry._store.async_delay_save.call_count
    entry.options[CONF_TELEMETRY_POLICY] = "idm-telemetry-v2"

    telemetry.observe()
    assert telemetry._store.async_delay_save.call_count == delayed_saves
    assert telemetry._serialize() == {}
    await telemetry.async_stop()
    telemetry._store.async_remove.assert_awaited_once()
    assert set(telemetry.payload()) == {
        "schema",
        "myidm_id",
        "consent_at",
        "policy",
        "integration_version",
        "navigator",
        "navigator_model",
        "heatpump_model",
        "firmware",
        "connection_mode",
        "web_variant",
        "capabilities",
        "register_count",
        "observed_hours",
        "counters",
        "error_transitions",
    }


async def test_permanent_rejection_drops_the_frozen_report_and_prepares_a_fresh_one():
    telemetry, _, _ = make_telemetry()
    telemetry._last_attempt = time.time() - 90000
    response = MagicMock(status=404)
    context = MagicMock()
    context.__aenter__ = AsyncMock(return_value=response)
    context.__aexit__ = AsyncMock(return_value=False)
    session = MagicMock()
    session.post.return_value = context
    with patch("custom_components.idm_heatpump.telemetry.async_get_clientsession", return_value=session):
        await telemetry.async_tick(datetime.now(UTC))
    assert telemetry._outbox is None
    assert telemetry._pending_report_id is None
    assert telemetry.status()["pending_report"] is False
    # The dropped report is persisted as dropped: no silent resurrection.
    saved = telemetry._store.async_save.call_args.args[0]
    assert saved["outbox"] is None
    assert saved["last_result"] == "rejected"


@pytest.mark.parametrize("status", [429, 500, 503])
async def test_throttling_and_server_faults_keep_the_frozen_report(status):
    telemetry, _, _ = make_telemetry()
    telemetry._last_attempt = time.time() - 90000
    response = MagicMock(status=status)
    context = MagicMock()
    context.__aenter__ = AsyncMock(return_value=response)
    context.__aexit__ = AsyncMock(return_value=False)
    session = MagicMock()
    session.post.return_value = context
    with patch("custom_components.idm_heatpump.telemetry.async_get_clientsession", return_value=session):
        await telemetry.async_tick(datetime.now(UTC))
    assert telemetry._outbox is not None
    assert telemetry._pending_report_id == telemetry._outbox["report_id"]
    assert telemetry._last_result == "unavailable"
    assert telemetry._failed_attempts == 1


async def test_repair_notice_requires_a_week_of_failures_and_clears_on_success():
    telemetry, _, _ = make_telemetry()
    telemetry._last_attempt = time.time() - 90000
    response = MagicMock(status=503)
    context = MagicMock()
    context.__aenter__ = AsyncMock(return_value=response)
    context.__aexit__ = AsyncMock(return_value=False)
    session = MagicMock()
    session.post.return_value = context
    failing = patch("custom_components.idm_heatpump.telemetry.async_get_clientsession", return_value=session)
    with (
        failing,
        patch("custom_components.idm_heatpump.telemetry.ir.async_create_issue") as create_issue,
        patch("custom_components.idm_heatpump.telemetry.ir.async_delete_issue") as delete_issue,
    ):
        for _ in range(6):
            telemetry._last_attempt = time.time() - 90000
            telemetry._next_attempt = 0
            await telemetry.async_tick(datetime.now(UTC))
        create_issue.assert_not_called()
        telemetry._last_attempt = time.time() - 90000
        telemetry._next_attempt = 0
        await telemetry.async_tick(datetime.now(UTC))
        assert telemetry._failed_attempts == 7
        create_issue.assert_called_once()
        issue_id = create_issue.call_args.args[2]
        assert issue_id.startswith("telemetry_failing_")
        # Recovery clears the notice and the streak.
        response.status = 201
        telemetry._last_attempt = time.time() - 90000
        telemetry._next_attempt = 0
        delete_issue.reset_mock()
        await telemetry.async_tick(datetime.now(UTC))
        assert telemetry._last_result == "accepted"
        assert telemetry._failed_attempts == 0
        delete_issue.assert_called_once()
        create_issue.assert_called_once()


async def test_rejection_streak_survives_restart_and_withdrawal_removes_the_notice():
    telemetry, _, _ = make_telemetry()
    telemetry._failed_attempts = 7
    telemetry._last_result = "unavailable"
    state = telemetry._serialize()
    restored, _, _ = make_telemetry()
    restored._store.async_load.return_value = state
    with patch("custom_components.idm_heatpump.cloud_scheduler.async_track_time_interval"):
        await restored.async_start()
    assert restored._failed_attempts == 7
    assert restored._last_result == "unavailable"
    with patch("custom_components.idm_heatpump.telemetry.ir.async_delete_issue") as delete_issue:
        restored.stop()
    delete_issue.assert_called_once()
    assert delete_issue.call_args.args[2].startswith("telemetry_failing_")


def test_manual_cooldown_reports_the_remaining_wait():
    telemetry, _, _ = make_telemetry()
    assert telemetry.manual_cooldown == 0.0
    telemetry._last_attempt = time.time() - 10
    assert 40 < telemetry.manual_cooldown <= 60


def test_consent_active_is_the_complete_gate_for_callers():
    telemetry, entry, _ = make_telemetry()
    assert telemetry.consent_active is True
    # An outdated notice revision no longer inherits the old consent.
    entry.options[CONF_TELEMETRY_POLICY] = "idm-telemetry-v2"
    assert telemetry.consent_active is False
    entry.options[CONF_TELEMETRY_POLICY] = "idm-telemetry-v3"
    # A stopped collector gates every caller, whatever the options say.
    telemetry._stopped = True
    assert telemetry.consent_active is False
    assert make_telemetry(False)[0].consent_active is False


async def test_a_stopped_collector_records_its_result_without_raising_a_repair_notice():
    telemetry, _, _ = make_telemetry()
    telemetry._failed_attempts = 7
    with (
        patch("custom_components.idm_heatpump.telemetry.ir.async_create_issue") as create_issue,
        patch("custom_components.idm_heatpump.telemetry.ir.async_delete_issue") as delete_issue,
    ):
        telemetry.stop()
        delete_issue.assert_called_once()
        telemetry._record_result("unavailable")
        # The delivery outcome is still recorded locally, but the repair
        # notice is not resurrected by a collector that has stopped.
        create_issue.assert_not_called()
    status = telemetry.status()
    assert status["status"] == "unavailable"
    assert status["failed_attempts"] == 8


def test_status_snapshot_stays_local_and_notifies_listeners():
    telemetry, _, _ = make_telemetry()
    assert telemetry.status() == {
        "status": "not_sent",
        "last_attempt": None,
        "next_attempt": None,
        "last_result_at": None,
        "failed_attempts": 0,
        "pending_report": False,
        "policy": "idm-telemetry-v3",
    }
    listener = MagicMock()
    remove = telemetry.async_add_status_listener(listener)
    telemetry._last_attempt = time.time()
    telemetry._record_result("accepted")
    listener.assert_called_once()
    remove()
    telemetry._record_result("unavailable")
    listener.assert_called_once()
    status = telemetry.status()
    assert status["status"] == "unavailable"
    assert status["failed_attempts"] == 1
    assert status["last_attempt"] is not None and status["last_result_at"] is not None


async def test_schema_changed_outbox_keeps_its_report_id():
    telemetry, entry, _ = make_telemetry()
    stale = {**telemetry.payload(), "report_id": "b" * 32, "future_field": 1}
    telemetry._store.async_load.return_value = {
        "consent_at": entry.options[CONF_TELEMETRY_CONSENT_AT],
        "outbox": stale,
    }
    with patch("custom_components.idm_heatpump.cloud_scheduler.async_track_time_interval"):
        await telemetry.async_start()
    assert telemetry._outbox is None
    assert telemetry._pending_report_id == "b" * 32
    telemetry._last_attempt = time.time() - 90000
    telemetry._next_attempt = 0
    response = MagicMock(status=503)
    context = MagicMock()
    context.__aenter__ = AsyncMock(return_value=response)
    context.__aexit__ = AsyncMock(return_value=False)
    session = MagicMock()
    session.post.return_value = context
    with patch("custom_components.idm_heatpump.telemetry.async_get_clientsession", return_value=session):
        await telemetry.async_tick(datetime.now(UTC))
    assert telemetry._outbox["report_id"] == "b" * 32
    assert "future_field" not in telemetry._outbox


@pytest.mark.parametrize("error", [aiohttp.ClientError(), TimeoutError(), OSError()])
async def test_failure_does_not_retry_or_log_private_error(error):
    telemetry, _, _ = make_telemetry()
    telemetry._last_attempt = time.time() - 90000
    session = MagicMock()
    session.post.side_effect = error
    with patch("custom_components.idm_heatpump.telemetry.async_get_clientsession", return_value=session):
        await telemetry.async_tick(datetime.now(UTC))
        await telemetry.async_tick(datetime.now(UTC))
    assert session.post.call_count == 1
    assert telemetry._last_result == "unavailable"
    assert telemetry._outbox is not None


async def test_in_flight_request_is_cancelled_on_withdrawal():
    telemetry, entry, _ = make_telemetry()
    telemetry._last_attempt = time.time() - 90000
    started = asyncio.Event()

    async def wait_forever():
        started.set()
        await asyncio.Future()

    context = MagicMock()
    context.__aenter__ = AsyncMock(side_effect=wait_forever)
    context.__aexit__ = AsyncMock(return_value=False)
    session = MagicMock()
    session.post.return_value = context
    with patch("custom_components.idm_heatpump.telemetry.async_get_clientsession", return_value=session):
        task = asyncio.create_task(telemetry.async_tick(datetime.now(UTC)))
        await asyncio.wait_for(started.wait(), timeout=2)
        entry.options[CONF_TELEMETRY] = False
        await telemetry.async_options_updated(None, entry)
        with pytest.raises(asyncio.CancelledError):
            await task
    assert telemetry._active_task is None


async def test_withdrawal_during_reservation_prevents_contact():
    telemetry, entry, _ = make_telemetry()
    telemetry._last_attempt = time.time() - 90000

    async def withdraw(data):
        entry.options[CONF_TELEMETRY] = False

    telemetry._store.async_save.side_effect = withdraw
    with patch("custom_components.idm_heatpump.telemetry.async_get_clientsession") as session:
        await telemetry.async_tick(datetime.now(UTC))
        session.assert_not_called()


async def test_aggregates_and_frozen_outbox_survive_reload_without_counting_downtime():
    telemetry, _, coordinator = make_telemetry()
    telemetry.observe()
    coordinator.poll_statistics.total_polls += 25
    coordinator.energy_statistics.total_electrical_kwh += 3
    telemetry._last_attempt = time.time() - 90000
    session = MagicMock()
    session.post.side_effect = OSError()
    with patch("custom_components.idm_heatpump.telemetry.async_get_clientsession", return_value=session):
        await telemetry.async_tick(datetime.now(UTC))
    saved = telemetry._store.async_save.call_args.args[0]
    frozen = saved["outbox"]
    assert frozen["counters"]["modbus_polls"] == 25
    restored, new_entry, new_coordinator = make_telemetry()
    new_coordinator.energy_statistics.total_electrical_kwh = 53
    restored._store.async_load.return_value = saved
    with patch("custom_components.idm_heatpump.cloud_scheduler.async_track_time_interval"):
        await restored.async_start()
    assert restored._outbox == frozen
    assert restored.payload()["counters"]["modbus_polls"] == 25
    assert restored.payload()["counters"]["electrical_kwh"] == 3
    assert restored.payload()["error_transitions"] == {"42": 1}
    new_coordinator.poll_statistics.total_polls += 5
    assert restored.payload()["counters"]["modbus_polls"] == 30
    await restored.async_stop()
    assert restored._store.async_save.call_args.args[0]["counters"]["modbus_polls"] == 30
    new_entry.options[CONF_TELEMETRY] = False
    await restored.async_stop()
    restored._store.async_remove.assert_awaited_once()


async def test_new_consent_never_reuses_old_observations_or_daily_slot():
    telemetry, _, _ = make_telemetry()
    telemetry._store.async_load.return_value = {
        "consent_at": "previous-consent",
        "last_attempt": 1,
        "counters": {"modbus_polls": 10000},
    }
    with patch("custom_components.idm_heatpump.cloud_scheduler.async_track_time_interval"):
        await telemetry.async_start()
    assert time.time() - telemetry._last_attempt < 5
    assert telemetry.payload()["counters"]["modbus_polls"] == 0


async def test_frequent_observations_do_not_postpone_persistence_forever():
    telemetry, _, _ = make_telemetry()
    for _ in range(100):
        telemetry.observe()
    telemetry._store.async_delay_save.assert_called_once()
    state = telemetry._delayed_snapshot()
    assert state["error_transitions"] == {"42": 1}
    telemetry.observe()
    assert telemetry._store.async_delay_save.call_count == 2
    telemetry.stop()
    assert telemetry._delayed_snapshot() == {}


async def test_telemetry_uses_controller_myidm_without_exposing_unrelated_data():
    telemetry, entry, coordinator = make_telemetry()
    entry.options[CONF_TELEMETRY_MYIDM] = ""
    coordinator.myidm_id = "TEST-MYIDM-123"
    assert telemetry.payload()["myidm_id"] == "TEST-MYIDM-123"
    with patch("custom_components.idm_heatpump.cloud_scheduler.async_track_time_interval"):
        assert await telemetry.async_start()


async def test_manual_send_respects_consent_and_cooldown():
    telemetry, entry, _ = make_telemetry(False)
    with patch("custom_components.idm_heatpump.telemetry.async_get_clientsession") as session:
        assert not await telemetry.async_send_now()
        entry.options[CONF_TELEMETRY] = True
        entry.options[CONF_TELEMETRY_POLICY] = "old"
        assert not await telemetry.async_send_now()
        entry.options[CONF_TELEMETRY_POLICY] = "idm-telemetry-v3"
        telemetry._last_attempt = __import__("time").time()
        assert not await telemetry.async_send_now()
        session.assert_not_called()


async def test_manual_send_uses_frozen_outbox_and_replans_daily_slot():
    telemetry, _, _ = make_telemetry()
    response = MagicMock(status=201)
    context = MagicMock()
    context.__aenter__ = AsyncMock(return_value=response)
    context.__aexit__ = AsyncMock(return_value=None)
    telemetry._next_attempt = 1e12
    with patch("custom_components.idm_heatpump.telemetry.async_get_clientsession") as session:
        session.return_value.post.return_value = context
        assert await telemetry.async_send_now()
        assert not await telemetry.async_send_now()
        session.return_value.post.assert_called_once()
    assert telemetry._outbox is None
    assert 86400 <= telemetry._next_attempt - telemetry._last_attempt <= 90000


async def test_restart_does_not_backfill_newer_analysis_without_elapsed_time():
    clock = [1000.0]
    with patch("custom_components.idm_heatpump.telemetry.time.monotonic", side_effect=lambda: clock[0]):
        first, _, coordinator = make_telemetry()
        clock[0] += 600
        coordinator.operation_analysis.mode_durations["heating"] += 600
        saved = first._serialize()
        assert saved["counters"]["heating_seconds"] == 600
        restored, _, newer = make_telemetry()
        # The independent operating analysis was persisted ten minutes later.
        newer.operation_analysis.mode_durations["heating"] = 1300
        restored._store.async_load.return_value = saved
        with patch("custom_components.idm_heatpump.cloud_scheduler.async_track_time_interval"):
            await restored.async_start()
        assert restored.payload()["counters"]["heating_seconds"] == 600
        clock[0] += 60
        newer.operation_analysis.mode_durations["heating"] += 60
        assert restored.payload()["counters"]["heating_seconds"] == 660
        assert restored.payload()["observed_hours"] == round(660 / 3600, 2)


async def test_legacy_duration_window_is_omitted_until_success_without_changing_outbox():
    telemetry, entry, _ = make_telemetry()
    frozen = {**telemetry.payload(), "report_id": "a" * 32}
    frozen["counters"]["heating_seconds"] = 9000
    telemetry._store.async_load.return_value = {
        "consent_at": entry.options[CONF_TELEMETRY_CONSENT_AT],
        "observed_seconds": 3600,
        "counters": {"heating_seconds": 9000, "modbus_polls": 90},
        "outbox": frozen,
    }
    with patch("custom_components.idm_heatpump.cloud_scheduler.async_track_time_interval"):
        await telemetry.async_start()
    assert telemetry._outbox == frozen
    assert "heating_seconds" not in telemetry.payload()["counters"]
    assert telemetry.payload()["counters"]["modbus_polls"] == 90
    assert telemetry._serialize()["duration_ready"] is False
    telemetry._last_attempt = time.time() - 90
    response = MagicMock(status=201)
    context = MagicMock()
    context.__aenter__ = AsyncMock(return_value=response)
    context.__aexit__ = AsyncMock(return_value=None)
    with patch("custom_components.idm_heatpump.telemetry.async_get_clientsession") as session:
        session.return_value.post.return_value = context
        assert await telemetry.async_send_now()
        assert session.return_value.post.call_args.kwargs["json"] == frozen
    assert telemetry._duration_ready is True
    assert telemetry.payload()["counters"]["heating_seconds"] == 0
