"""Read-only AI boundaries, period coverage, failure handling and HA lifecycle."""

from __future__ import annotations

import asyncio
import json
import time
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import HomeAssistantError

from custom_components.idm_heatpump import ai_advisor as ai
from custom_components.idm_heatpump import ai_cloud
from custom_components.idm_heatpump.ai_advisor_entities import IdmAiReportButton, IdmAiReportSensor
from custom_components.idm_heatpump.config_flow import IdmHeatpumpOptionsFlow
from custom_components.idm_heatpump.services import _handle_generate_ai_report


def coordinator():
    entry = SimpleNamespace(
        entry_id="test",
        options={ai.CONF_AI_ADVISOR: True, ai.CONF_AI_UNVERIFIED_TEXT: True, ai.CONF_AI_URL: "http://127.0.0.1:11434"},
    )
    entry.runtime_data = SimpleNamespace(ai_advisor=None)
    return SimpleNamespace(
        config_entry=entry,
        last_update_success=True,
        data={"outdoor_temp": 5.0, "dhw_temp_top": 45.0, "dhw_setpoint": 50.0, "web_pin": "SECRET"},
        energy_statistics=SimpleNamespace(total_electrical_kwh=10.0, total_thermal_kwh=30.0),
        operation_analysis=None,
        poll_statistics=SimpleNamespace(consecutive_failures=0, last_success=datetime.now(UTC)),
    )


def manager():
    coord = coordinator()
    result = ai.AiAdvisor(SimpleNamespace(), coord.config_entry, coord)
    coord.config_entry.runtime_data.ai_advisor = result
    return result


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com",
        "http://8.8.8.8",
        "http://169.254.169.254",
        "http://0.0.0.0",
        "http://127.0.0.1:0",
        "http://user:pass@127.0.0.1",
        "http://127.0.0.1/path",
        "http://127.0.0.1?q=1",
        "http://127.0.0.1#x",
        "http://127.0.0.1:bad",
        "file:///etc/passwd",
    ],
)
def test_reject_nonlocal_or_ambiguous_endpoints(url):
    with pytest.raises(ai.AdvisorError, match="invalid_ai_endpoint"):
        ai.validate_settings(url, "gemma3:4b", "de")


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1:11434/",
        "http://192.168.1.20:11434",
        "https://10.0.0.1",
        "http://[::1]:11434",
        "http://[fd00::1]:11434",
    ],
)
def test_accept_literal_local_endpoints(url):
    assert ai.validate_settings(url, "gemma3:4b", "en") == url.rstrip("/")


@pytest.mark.parametrize(
    ("model", "language", "error"),
    [("x:cloud", "de", "invalid_ai_model"), ("", "en", "invalid_ai_model"), ("x", "fr", "invalid_ai_language")],
)
def test_model_and_language_validation(model, language, error):
    with pytest.raises(ai.AdvisorError, match=error):
        ai.validate_settings("http://127.0.0.1", model, language)


def test_snapshot_has_numeric_allowlist_and_no_private_data():
    coord = coordinator()
    coord.data.update(hp_flow_temp=float("nan"), hp_return_temp=True, dhw_temp_top=65535)
    coord.poll_statistics.last_success = datetime.fromtimestamp(100, UTC)
    snapshot = ai.capture_sample(coord, 100)
    assert "SECRET" not in json.dumps(snapshot)
    assert snapshot["hp_flow_temp"] is None
    assert snapshot["hp_return_temp"] is None
    assert snapshot["dhw_temp_top"] is None
    coord.last_update_success = False
    assert ai.capture_sample(coord, 200)["total_electrical_kwh"] is None


@pytest.mark.parametrize(("failures", "expected"), [(1, None), (3, True)])
def test_health_report_distinguishes_poll_failure_from_stale_measurements(failures, expected):
    obj = manager()
    obj._coordinator.last_update_success = False
    obj._coordinator.poll_statistics.consecutive_failures = failures
    checks = obj.build_facts("health", time.time())["health_checks_current"]
    assert checks.pop("health_communication") is expected
    assert all(value is None for value in checks.values())


def test_learning_breaks_interval_on_poll_failure_inside_sample_throttle():
    obj = manager()
    obj._options[ai.CONF_AI_LEARNING] = True
    coord = obj._coordinator
    coord.data["hp_operating_mode"] = 1
    start = time.time()
    obj.observe(start)
    coord.last_update_success = False
    obj.observe(start + 60)
    assert len(obj.records) == 1
    coord.last_update_success = True
    for offset in (300, 600):
        # A whole second before the sample: converting a float timestamp to a
        # datetime and back can round it a microsecond into the sample's
        # future, which would read as a stale poll.
        coord.poll_statistics.last_success = datetime.fromtimestamp(int(start) + offset - 1, UTC)
        coord.energy_statistics.total_electrical_kwh += 0.1
        coord.energy_statistics.total_thermal_kwh += 0.3
        obj.observe(start + offset)
        assert sum(row[2] for row in obj.learning.buckets.values()) == offset - 300


def test_period_integrates_only_valid_counter_intervals():
    coord = coordinator()
    coord.poll_statistics.last_success = datetime.fromtimestamp(100, UTC)
    first = ai.capture_sample(coord, 100)
    coord.energy_statistics.total_electrical_kwh += 1
    coord.energy_statistics.total_thermal_kwh += 4
    second = ai.capture_sample(coord, 400)
    summary = ai.summarize_period([first, second], 0, 1000)
    assert summary["electrical_kwh_observed"] == 1
    assert summary["cop_observed"] == 4
    assert summary["energy_counter_coverage_percent"] == 30
    for changed in ({"at": 2000}, {"connected": False}, {"total_electrical_kwh": None}, {"total_electrical_kwh": 0}):
        assert ai.summarize_period([first, second | changed], 0, 3000)["cop_observed"] is None
    assert ai.summarize_period([], 0, 100)["outdoor_c_min"] is None


async def test_history_is_bounded_persistent_and_allowlisted():
    obj = manager()
    now = time.time()
    obj._store.data = {
        "records": [
            None,
            {},
            {"at": now - 15 * 86400},
            ai.capture_sample(obj._coordinator, now - 600) | {"pin": "SECRET"},
        ]
    }
    await obj.async_load()
    assert len(obj.records) == 1
    assert "SECRET" not in json.dumps(obj.records)
    obj.observe(now)
    obj.observe(now + 10)
    assert len(obj.records) == 2
    facts = obj.build_facts("weekly", now)
    assert facts["period"]["energy_counter_coverage_percent"] < 1
    # One entry per actual health check, including the recurring fault flags.
    # A tank-top temperature observation is not a plant or hygiene verdict.
    assert len(facts["health_checks_current"]) == 13
    assert "health_legionella_hold" not in facts["health_checks_current"]
    obj._coordinator.last_update_success = False
    assert all(v is None for v in obj.build_facts("health", now)["health_checks_current"].values())
    await obj.async_stop()
    obj.observe(now + 600)
    assert len(obj.records) == 2
    await obj.async_stop()


async def test_history_storage_errors_are_nonfatal(caplog):
    obj = manager()
    obj._store.async_load = AsyncMock(side_effect=OSError("SECRET"))
    obj._store.async_save = AsyncMock(side_effect=OSError("SECRET"))
    await obj.async_load()
    await obj.async_stop()
    assert "SECRET" not in caplog.text


async def test_generate_is_opt_in_bounded_and_preserves_last_success():
    obj = manager()
    with patch.object(ai, "async_local_report", AsyncMock(return_value='["health"]')) as generate:
        result = await obj.async_generate()
        assert result["quality"]["model_highlights"] == ["health"]
        assert "Messwertbericht – mit KI-Schwerpunkten" in result["report"]
        assert obj.status == "ready"
        assert "SECRET" not in json.dumps(generate.call_args.args[3])
        with pytest.raises(ai.AdvisorError, match="ai_cooldown"):
            await obj.async_generate()
        obj._last_request = -1e20
        generate.side_effect = ai.AdvisorError("ai_unavailable")
        with pytest.raises(ai.AdvisorError, match="ai_unavailable"):
            await obj.async_generate("efficiency")
        assert obj.report == result["report"] and obj.status == "error"
    obj._options[ai.CONF_AI_ADVISOR] = False
    with pytest.raises(ai.AdvisorError, match="ai_disabled"):
        await obj.async_generate()
    obj._options[ai.CONF_AI_ADVISOR] = True
    with pytest.raises(ai.AdvisorError, match="ai_invalid_report_type"):
        await obj.async_generate("write_register")


async def test_busy_request_and_unload_cancel_generation():
    obj = manager()
    started = asyncio.Event()

    async def pending(*args):
        started.set()
        await asyncio.Event().wait()

    with patch.object(ai, "async_local_report", pending):
        task = asyncio.create_task(obj.async_generate())
        await started.wait()
        with pytest.raises(ai.AdvisorError, match="ai_busy"):
            await obj.async_generate()
        await obj.async_stop()
        assert task.cancelled()
        assert obj.status == "idle"


LOCAL_MODEL = {
    "details": {"format": "gguf"},
    "model_info": {"general.architecture": "gemma3"},
    "capabilities": ["completion"],
}
VALID_RESPONSE = {"done": True, "done_reason": "stop", "message": {"content": "Local report"}}


@pytest.mark.parametrize("language", ["de", "en"])
async def test_local_request_has_no_tools_or_device_identifiers(language):
    with patch.object(ai, "_post", AsyncMock(side_effect=[LOCAL_MODEL, VALID_RESPONSE])) as post:
        facts = {"current": {"outdoor_temp": 1, "host": "SECRET", "total_electrical_kwh": 99999}}
        assert await ai.async_local_report("http://127.0.0.1", "gemma3:4b", language, facts) == "Local report"
    assert post.call_args_list[0].args[1].endswith("/api/show")
    body = post.call_args.args[2]
    assert "tools" not in body
    assert body["stream"] is False
    assert "JSON array" in body["messages"][0]["content"]
    content = body["messages"][1]["content"]
    assert json.loads(content)["current"]["outdoor_temp"] == 1
    assert "SECRET" not in content and "99999" not in content


@pytest.mark.parametrize(
    "metadata",
    [
        {},
        LOCAL_MODEL | {"remote_host": "ollama.com"},
        LOCAL_MODEL | {"remote_model": "remote"},
        LOCAL_MODEL | {"details": None},
    ],
)
async def test_reject_remote_model_before_sending_facts(metadata):
    with (
        patch.object(ai, "_post", AsyncMock(return_value=metadata)) as post,
        pytest.raises(ai.AdvisorError, match="ai_local_model_required"),
    ):
        await ai.async_local_report("http://127.0.0.1", "x", "de", {"private_plant_data": 1})
    assert post.await_count == 1
    assert "private_plant_data" not in str(post.call_args)


@pytest.mark.parametrize(
    "response",
    [
        {},
        VALID_RESPONSE | {"done": False},
        VALID_RESPONSE | {"done_reason": "length"},
        VALID_RESPONSE | {"message": {"content": "x", "tool_calls": [1]}},
        VALID_RESPONSE | {"message": {"content": " "}},
        VALID_RESPONSE | {"message": {"content": "x" * 6001}},
    ],
)
async def test_reject_invalid_and_tool_responses(response):
    with (
        patch.object(ai, "_post", AsyncMock(side_effect=[LOCAL_MODEL, response])),
        pytest.raises(ai.AdvisorError, match="ai_invalid_response"),
    ):
        await ai.async_local_report("http://127.0.0.1", "x", "de", {})


@pytest.mark.parametrize("error", [TimeoutError(), aiohttp.ClientError("SECRET")])
async def test_network_error_is_sanitized(error):
    with (
        patch.object(ai, "_post", AsyncMock(side_effect=error)),
        pytest.raises(ai.AdvisorError, match="^ai_unavailable$"),
    ):
        await ai.async_local_report("http://127.0.0.1", "x", "de", {})


@pytest.mark.parametrize(
    ("status", "body", "error"),
    ids=["valid", "redirect", "oversized", "invalid-json", "not-object", "error"],
    argvalues=[
        (200, b'{"ok":true}', None),
        (302, b"", "ai_server_error"),
        (200, b"x" * 65537, "ai_invalid_response"),
        (200, b"bad", "ai_invalid_response"),
        (200, b"[]", "ai_invalid_response"),
        (200, b'{"error":"secret"}', "ai_invalid_response"),
    ],
)
async def test_http_response_bounds_and_redirects(status, body, error):
    async def chunks(_size):
        yield body

    response = SimpleNamespace(status=status, content=SimpleNamespace(iter_chunked=chunks))
    context = AsyncMock()
    context.__aenter__.return_value = response
    session = MagicMock()
    session.post.return_value = context
    if error:
        with pytest.raises(ai.AdvisorError, match=error):
            await ai._post(session, "http://127.0.0.1/api/chat", {})
    else:
        assert await ai._post(session, "http://127.0.0.1/api/chat", {}) == {"ok": True}
    assert session.post.call_args.kwargs["allow_redirects"] is False


async def test_explicit_service_entry_and_report_button(mock_hass):
    obj = manager()
    entry = obj._coordinator.config_entry
    entry.domain, entry.state = "idm_heatpump", ConfigEntryState.LOADED
    mock_hass.config_entries.async_get_entry.return_value = entry
    obj.async_generate = AsyncMock(return_value={"report": "test"})
    call = SimpleNamespace(data={"entry_id": "test", "report_type": "weekly"})
    assert await _handle_generate_ai_report(mock_hass, call) == {"report": "test"}
    button = IdmAiReportButton(obj._coordinator, "daily")
    await button.async_press()
    obj.async_generate.assert_awaited_with("daily")
    obj.async_generate.side_effect = ai.AdvisorError("ai_busy")
    with pytest.raises(HomeAssistantError):
        await _handle_generate_ai_report(mock_hass, call)
    with pytest.raises(HomeAssistantError):
        await button.async_press()
    entry.runtime_data.ai_advisor = None
    with pytest.raises(HomeAssistantError):
        await button.async_press()
    with pytest.raises(HomeAssistantError):
        await _handle_generate_ai_report(mock_hass, call)
    mock_hass.config_entries.async_get_entry.return_value = None
    with pytest.raises(HomeAssistantError):
        await _handle_generate_ai_report(mock_hass, call)


async def test_read_button_displays_the_saved_report_of_its_own_type(mock_hass):
    obj = manager()
    obj.report = "Latest weekly report"
    obj.reports = {
        "weekly": {"report": obj.report, "generated_at": "2026-12-16T08:20:00+00:00"},
        "daily": {"report": "Saved daily report: <value>\nSecond line", "generated_at": "2026-12-16T08:19:00+00:00"},
    }
    obj.async_generate = AsyncMock()
    mock_hass.services.async_call = AsyncMock()
    button = IdmAiReportButton(obj._coordinator, "daily", read_saved=True)
    button.hass = mock_hass
    button.name = "AI daily report — Read (experimental)"
    button.unique_id = button._attr_unique_id

    await button.async_press()

    mock_hass.services.async_call.assert_awaited_once_with(
        "persistent_notification",
        "create",
        {
            "title": button.name,
            "message": "2026-12-16T08:19:00+00:00\n\nSaved daily report: &lt;value&gt;\nSecond line",
            "notification_id": "idm_test_ai_report_daily_read",
        },
        blocking=True,
    )
    obj.async_generate.assert_not_called()


async def test_read_button_explains_when_its_report_has_not_been_generated(mock_hass):
    obj = manager()
    obj.reports["weekly"] = {"report": "Saved weekly report", "generated_at": "2026-12-16T08:20:00+00:00"}
    obj.async_generate = AsyncMock()
    mock_hass.services.async_call = AsyncMock()
    button = IdmAiReportButton(obj._coordinator, "daily", read_saved=True)
    button.hass = mock_hass

    with pytest.raises(HomeAssistantError) as err:
        await button.async_press()

    assert err.value.translation_key == "ai_report_not_saved"
    mock_hass.services.async_call.assert_not_called()
    obj.async_generate.assert_not_called()


@pytest.mark.parametrize(
    ("language", "archive_label", "old_prefix"),
    [
        ("de", "Flottenvergleich (Archiv, kein Live-Vergleich)", "Flottenvergleich · letzte Meldung bei"),
        ("en", "Fleet comparison (archive, not live)", "Fleet comparison · latest submission at"),
    ],
)
async def test_fleet_median_is_local_only(language, archive_label, old_prefix):
    obj = manager()
    obj._options[ai.CONF_AI_LANGUAGE] = language
    obj._options[ai.CONF_AI_UNVERIFIED_TEXT] = False
    stamp = datetime(2027, 1, 2, 8, 15, tzinfo=UTC)
    obj._coordinator.config_entry.runtime_data.telemetry = SimpleNamespace(
        fleet_status=lambda: {
            "status": "ready",
            "medians": {"cop": 425},
            "own": {"cop": 310, "band": 5},
            "at": stamp.timestamp(),
        }
    )
    result = await obj.async_generate()
    assert "4.25" in result["report"] and "3.10" in result["report"]
    assert archive_label in result["report"] and "2027-01-02 08:15 UTC" in result["report"]
    assert old_prefix not in result["report"]
    assert "fleet" not in obj.facts and "4.25" not in json.dumps(obj.facts)
    await obj.async_stop()
    restored = manager()
    restored._store.data = obj._store.data
    restored._coordinator.config_entry.runtime_data.telemetry = SimpleNamespace(fleet_status=lambda: {"status": "off"})
    await restored.async_load()
    assert restored.report == result["report"]
    assert restored.reports["daily"]["report"] == result["report"]
    sensor = IdmAiReportSensor(restored._coordinator, restored)
    assert archive_label in sensor.extra_state_attributes["report"]
    restored._options[ai.CONF_AI_UNVERIFIED_TEXT] = False
    ordinary = await restored.async_generate()
    assert archive_label not in ordinary["report"]


@pytest.mark.parametrize(
    ("prefix", "archive_label", "unknown_time"),
    [
        (
            "Flottenvergleich · letzte Meldung bei",
            "Flottenvergleich (Archiv, kein Live-Vergleich)",
            "Zeitpunkt nicht gespeichert",
        ),
        (
            "Fleet comparison · latest submission at",
            "Fleet comparison (archive, not live)",
            "submission time not recorded",
        ),
    ],
)
async def test_relabel_only_legacy_fleet_report_suffix(prefix, archive_label, unknown_time):
    obj = manager()
    obj._options[ai.CONF_AI_UNVERIFIED_TEXT] = False
    result = await obj.async_generate()
    original = f"{result['report']}\n\n{prefix} 5 bis 10 °C. 3.10 / 4.25"
    obj.reports["daily"]["report"] = original
    obj.reports["weekly"] = {**obj.reports["daily"], "report": f"{prefix} inside a regular report\n\nOther evidence"}
    await obj.async_stop()
    restored = manager()
    restored._store.data = obj._store.data
    await restored.async_load()
    daily = restored.reports["daily"]["report"]
    assert daily.startswith(result["report"] + "\n\n")
    assert archive_label in daily and unknown_time in daily
    assert prefix not in daily and daily.endswith("5 bis 10 °C. 3.10 / 4.25")
    assert restored.reports["weekly"]["report"] == obj.reports["weekly"]["report"]
    await restored.async_stop()
    again = manager()
    again._store.data = restored._store.data
    await again.async_load()
    assert again.reports == restored.reports


def test_relabel_does_not_make_saved_report_too_long_to_restore():
    suffix = "\n\nFleet comparison · latest submission at 5 to below 10 °C. 3.10 / 4.25"
    base_report = "x" * (6000 - len(suffix))
    assert ai._label_archived_fleet_report(base_report + suffix) == base_report
    assert ai._label_archived_fleet_report("Plain report") == "Plain report"


async def test_optional_fleet_paragraph_never_prevents_measured_report_restore():
    obj = manager()
    obj._options[ai.CONF_AI_UNVERIFIED_TEXT] = False
    obj._coordinator.config_entry.runtime_data.telemetry = SimpleNamespace(
        fleet_status=lambda: {
            "status": "ready",
            "medians": {"cop": 400},
            "own": {"cop": 320, "band": 5},
            "at": time.time(),
        }
    )
    with patch.object(ai, "fact_report", return_value="x" * 5850):
        result = await obj.async_generate()
    assert 5850 < len(result["report"]) <= 6000
    assert "Flottenvergleich" not in result["report"]
    await obj.async_stop()
    restored = manager()
    restored._store.data = obj._store.data
    await restored.async_load()
    assert restored.report == result["report"]


async def test_sensor_report_attributes_and_teardown():
    obj = manager()
    sensor = IdmAiReportSensor(obj._coordinator, obj)
    assert sensor.available and sensor.native_value == "idle"
    assert sensor.extra_state_attributes["read_only"]
    obj.async_stop = AsyncMock()
    sensor.async_write_ha_state = MagicMock()
    sensor.hass = MagicMock()
    with (
        patch(
            "custom_components.idm_heatpump.ai_advisor_entities.IdmCoordinatorEntityBase.async_added_to_hass",
            new=AsyncMock(),
            create=True,
        ),
        patch(
            "custom_components.idm_heatpump.ai_advisor_entities.IdmCoordinatorEntityBase._handle_coordinator_update",
            create=True,
        ),
    ):
        await sensor.async_added_to_hass()
        sensor._handle_coordinator_update()
    # Collection is driven by the entry-level coordinator listener, not by the
    # entity: a coordinator update must not observe anything here.
    assert len(obj.records) == 0
    obj.on_update()
    sensor.async_write_ha_state.assert_called_once()
    with patch(
        "custom_components.idm_heatpump.ai_advisor_entities.IdmCoordinatorEntityBase.async_will_remove_from_hass",
        new=AsyncMock(),
        create=True,
    ):
        await sensor.async_will_remove_from_hass()
    # Removing or disabling the entity must not stop the entry-level adviser;
    # it only detaches the state-write callback.
    obj.async_stop.assert_not_awaited()
    obj.on_update()
    sensor.async_write_ha_state.assert_called_once()


async def test_guided_opt_in_validates_local_endpoint():
    flow = IdmHeatpumpOptionsFlow()
    flow.config_entry = MagicMock(options={}, title="IDM")
    await flow.async_step_init()
    await flow.async_step_guided_mode({"setup_level": "expert"})
    await flow.async_step_guided_choose({"selected_features": ["ai_advisor"]})
    result = await flow.async_step_guided_toggle({ai.CONF_AI_ADVISOR: True})
    assert result["step_id"] == "guided_detail"
    values = {
        ai.CONF_AI_UNVERIFIED_TEXT: True,
        ai.CONF_AI_URL: "http://example.com",
        ai.CONF_AI_MODEL: "gemma3:4b",
        ai.CONF_AI_LANGUAGE: "de",
    }
    result = await flow.async_step_guided_detail(values)
    assert result["errors"]["base"] == "invalid_ai_endpoint"
    values[ai.CONF_AI_URL] = "http://127.0.0.1:11434/"
    result = await flow.async_step_guided_detail(values)
    assert result["step_id"] == "guided_review"
    assert flow._options[ai.CONF_AI_URL] == "http://127.0.0.1:11434"
    assert (await flow.async_step_guided_review({"save_configuration": True}))["step_id"] == "feature_notice"


async def test_model_metadata_has_a_separate_bounded_budget():
    with patch.object(ai, "_post", AsyncMock(side_effect=[LOCAL_MODEL, VALID_RESPONSE])) as post:
        await ai.async_local_report("http://127.0.0.1", "gemma3:4b", "en", {})
    assert post.call_args_list[0].kwargs["max_bytes"] == 1048576
    assert "max_bytes" not in post.call_args_list[1].kwargs


def test_stale_data_and_start_counts_are_explicit():
    obj = manager()
    now = time.time()
    obj._coordinator.operation_analysis = MagicMock()
    obj._coordinator.operation_analysis.compressor_starts_last_hours.return_value = 4
    with patch.object(ai, "HEALTH_CHECKS", ()):
        assert obj.build_facts("daily", now)["compressor_starts_last_24_hours"] == 4
    assert ai.capture_sample(obj._coordinator, now + 901)["connected"] is False
    assert ai.capture_sample(obj._coordinator, now - 901)["connected"] is False


async def test_partial_setup_cancels_optional_adviser():
    from custom_components.idm_heatpump import _async_cancel_entry_tasks

    obj = manager()
    obj.async_stop = AsyncMock()
    await _async_cancel_entry_tasks(SimpleNamespace(ai_advisor=obj))
    obj.async_stop.assert_awaited_once()


async def test_larger_model_request_keeps_bounded_http_deadlines():
    async def post(session, url, payload, **kwargs):
        assert session.timeout.total == 300
        assert session.timeout.connect == 10
        return LOCAL_MODEL if url.endswith("/api/show") else VALID_RESPONSE

    with patch.object(ai, "_post", post):
        assert await ai.async_local_report("http://127.0.0.1", "gemma3:12b", "de", {}) == "Local report"


async def test_report_deadline_cancels_stalled_inference():
    cancelled = asyncio.Event()

    async def stalled(session, url, payload, **kwargs):
        if url.endswith("/api/show"):
            return LOCAL_MODEL
        try:
            await asyncio.Event().wait()
        finally:
            cancelled.set()

    with (
        patch.object(ai, "_REPORT_TIMEOUT", 0.01),
        patch.object(ai, "_post", stalled),
        pytest.raises(ai.AdvisorError, match="ai_unavailable"),
    ):
        await ai.async_local_report("http://127.0.0.1", "gemma3:12b", "de", {})
    assert cancelled.is_set()


def test_fact_report_tolerates_a_non_mapping_health_section():
    """Corrupted persisted facts degrade to unknown checks, not a crash."""
    facts = {
        "period": {
            "start_utc": "2026-10-11T00:00:00+00:00",
            "end_utc": "2026-10-12T00:00:00+00:00",
            "energy_counter_coverage_percent": 30.0,
            "electrical_kwh_observed": 1.0,
            "thermal_kwh_observed": 4.0,
            "cop_observed": 4.0,
            "first_observation_utc": None,
        },
        "current": {
            "connected": True,
            "outdoor_temp": 5.0,
            "hp_flow_temp": 30.0,
            "hp_return_temp": 25.0,
            "dhw_temp_top": 45.0,
            "dhw_setpoint": 50.0,
        },
        "health_checks_current": "corrupted",
    }

    text = ai.fact_report(facts, "en")

    assert "Flagged measurement checks: 0" in text
    assert f"Checks without sufficient data: {len(ai.HEALTH_CHECKS)}" in text
    # The measured values still render.
    assert "5.00 °C" in text


def test_storage_shrink_drops_learning_buckets_before_giving_up():
    """Eviction order: records first, then learning buckets, never reports."""
    obj = manager()
    obj._options[ai.CONF_AI_STORAGE] = 5  # smallest budget: 5 MiB
    obj.records = []
    obj.learning.buckets = {
        "20000:1:0": [1.0, 2.0, 3.0, 4.0],
        "20000:2:0": [5.0, 6.0, 7.0, 8.0],
    }
    # A report that alone exceeds the budget: buckets go, then the loop stops.
    obj.reports = {"daily": {"report": "x" * (6 * 1024 * 1024)}}

    payload = obj.storage_payload()

    assert payload["records"] == []
    assert obj.learning.buckets == {}
    assert obj.storage_bytes > 5 * 1024 * 1024


async def test_schedule_loop_keeps_waiting_without_a_next_run():
    """No scheduled run is invented while next_run is unset."""
    obj = manager()
    obj.next_run = None
    real_sleep = asyncio.sleep
    spins = 0

    async def fast_sleep(_delay: float) -> None:
        nonlocal spins
        spins += 1
        await real_sleep(0)

    with patch.object(ai, "asyncio", SimpleNamespace(sleep=fast_sleep)):
        task = asyncio.create_task(obj._schedule_loop(3600))
        await real_sleep(0.1)
        obj._stopped = True
        await asyncio.wait_for(task, timeout=5)

    assert spins >= 3
    assert obj.status == "idle"
    assert obj.report is None


def test_a_clean_full_coverage_report_has_no_highlights_section():
    """Nothing to highlight: no flagged checks, full coverage, no observed figures."""
    facts = {
        "purpose": "daily",
        "period": {
            "start_utc": "2026-10-11T00:00:00+00:00",
            "end_utc": "2026-10-12T00:00:00+00:00",
            "energy_counter_coverage_percent": 100.0,
        },
        "current": {"connected": True, "outdoor_temp": 5.0},
        "health_checks_current": {check.key: False for check in ai.HEALTH_CHECKS},
    }

    text = ai.fact_report(facts, "en")

    assert "without AI interpretation" in text
    assert "#### Highlights" not in text
    assert "Flagged measurement checks: 0" in text
    assert "Checks without sufficient data: 0" in text


def test_an_unknown_time_zone_falls_back_to_utc_learning():
    """A configured zone the runtime cannot resolve degrades to UTC, not a crash."""
    hass = SimpleNamespace(config=SimpleNamespace(time_zone="Mars/Olympus_Mons"))
    coord = coordinator()

    advisor = ai.AiAdvisor(hass, coord.config_entry, coord)

    assert advisor.learning.timezone == UTC


async def test_start_uses_the_background_task_home_assistant_returned():
    """When HA's factory hands back a real task, the adviser adopts it as scheduler."""
    obj = manager()
    obj._options[ai.CONF_AI_INTERVAL] = 1
    created: list[asyncio.Task] = []

    class _BackgroundHass:
        @staticmethod
        def async_create_background_task(coro, name=None):
            task = asyncio.ensure_future(coro)
            created.append(task)
            return task

    obj._hass = _BackgroundHass()
    obj.start()

    await asyncio.sleep(0)
    assert created and created[0] is obj._scheduler
    await obj.async_stop()
    assert obj._scheduler is None


def test_an_unrenderable_recommendation_title_is_skipped():
    """One recommendation with an unfilled placeholder must not break the facts."""
    obj = manager()
    obj._coordinator.config_entry.runtime_data.predictive_advisor = SimpleNamespace(
        active_recommendations=[
            SimpleNamespace(title_key="anomaly_flow_rate_low", title_values={"percent": "15"}),
            SimpleNamespace(title_key="anomaly_flow_rate_low", title_values={"percent": "5", "days": "7"}),
        ]
    )

    facts = obj.build_facts("daily", time.time())

    assert facts["local_recommendations"] == ["Der Heizkreis-Volumenstrom liegt 5 % unter der 7-Tage-Baseline"]


# ----------------------------------------------------------------------
# Forecast group (numeric summary of the configured forecast sources)
# ----------------------------------------------------------------------


_FORECAST_SUMMARY = {
    "weather_24h_min_c": 3.0,
    "weather_24h_max_c": 5.0,
    "weather_24h_mean_c": 4.0,
    "weather_8d_min_c": -8.0,
    "price_24h_min_eur_per_kwh": 0.06,
    "price_24h_max_eur_per_kwh": 0.2,
    "price_24h_mean_eur_per_kwh": 0.13,
    "price_cheapest_hour_utc": 2,
    "pv_24h_kwh": 1.0,
}


def test_build_facts_carries_the_forecast_summary_of_the_advisor_engine():
    obj = manager()
    obj._coordinator.config_entry.runtime_data.advisor_engine = SimpleNamespace(
        forecast_summary=lambda: _FORECAST_SUMMARY
    )

    facts = obj.build_facts("daily", time.time())

    assert facts["forecast"] == _FORECAST_SUMMARY
    report = ai.fact_report(facts, "de")
    assert "#### Prognosequellen" in report
    assert "3,00" in report and "0,06" in report and "02" in report
    assert "#### Forecast sources" in ai.fact_report(facts, "en")


def test_forecast_group_reaches_cloud_providers_only_through_the_numeric_projection():
    obj = manager()
    obj._coordinator.config_entry.runtime_data.advisor_engine = SimpleNamespace(
        forecast_summary=lambda: {**_FORECAST_SUMMARY, "price_cheapest_hour_utc": "SECRET", "host": "SECRET"}
    )
    facts = obj.build_facts("daily", time.time())

    # Both cloud paths project the same explicit allowlist; unknown names and non-numbers drop out.
    projected = ai_cloud.cloud_facts(facts)["forecast"]
    assert projected["weather_24h_min_c"] == 3.0
    assert projected["price_cheapest_hour_utc"] is None
    assert "host" not in projected
    assert "SECRET" not in json.dumps(ai_cloud.compact_cloud_facts(facts))


def test_forecast_group_is_empty_without_engine_or_hours():
    obj = manager()

    assert obj.build_facts("daily", time.time())["forecast"] is None
    obj._coordinator.config_entry.runtime_data.advisor_engine = SimpleNamespace(forecast_summary=dict)
    facts = obj.build_facts("daily", time.time())
    assert facts["forecast"] is None
    assert "Prognosequellen" not in ai.fact_report(facts, "de")


def test_forecast_summary_without_any_hours_renders_no_block():
    obj = manager()
    # The engine answers with a summary whose every figure is unknown.
    obj._coordinator.config_entry.runtime_data.advisor_engine = SimpleNamespace(
        forecast_summary=lambda: dict.fromkeys(_FORECAST_SUMMARY)
    )

    report = ai.fact_report(obj.build_facts("daily", time.time()), "en")

    assert "Forecast sources" not in report


def test_fact_report_lists_only_the_available_forecast_figures():
    obj = manager()
    obj._coordinator.config_entry.runtime_data.advisor_engine = SimpleNamespace(
        forecast_summary=lambda: {**_FORECAST_SUMMARY, "price_24h_min_eur_per_kwh": None, "pv_24h_kwh": None}
    )

    report = ai.fact_report(obj.build_facts("daily", time.time()), "de")

    assert "Außentemperatur 24 h" in report
    assert "Strompreis" not in report
    assert "PV" not in report
