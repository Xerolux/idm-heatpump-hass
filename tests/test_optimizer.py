"""Native optimizer isolation, safety, and evidence."""

import asyncio
import json
import logging
import sys
import time
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, MagicMock
from zoneinfo import ZoneInfo

import pytest
from aiohttp import web
from homeassistant.helpers.http import KEY_HASS

from custom_components.idm_heatpump import optimizer as o
from custom_components.idm_heatpump.config_flow import IdmHeatpumpOptionsFlow


def test_advisor_source_reasons_do_not_validate_stale_zeros():
    now = datetime.now(UTC)
    states = {
        "pv": NS(state="0.0", last_reported=now - timedelta(hours=2)),
        "battery": NS(state="3", last_reported=now - timedelta(hours=1)),
        "export": NS(state="-1", last_reported=now),
        "weather": NS(state="sunny"),
        "solar": NS(state="1", attributes={}),
        "dhw": NS(state="heat", last_reported=now),
        "wind": None,
    }
    report = o.source_report(NS(states=states), {k: k for k in states}, {"dhw_gap": 2}, now)
    assert {k: report[k]["status"] for k in states} == {
        "pv": "zero",
        "battery": "old",
        "export": "invalid",
        "weather": "configured",
        "solar": "forecast",
        "dhw": "ok",
        "wind": "offline",
    }
    assert report["house"]["status"] == "unset"


def test_advisor_panel_circuit_evidence(monkeypatch):
    from homeassistant.helpers import entity_registry as er

    registry = NS(async_get_entity_id=lambda domain, platform, uid: "sensor." + uid)
    monkeypatch.setattr(er, "async_get", lambda h: registry, raising=False)
    engine = NS(
        circuits=("a", "d", "e"),
        _room_temp_for=lambda k, data: {"a": 19.5, "d": 22, "e": None}[k],
        _room_temp_entities={"d": "sensor.custom"},
        comfort_reading=lambda: (19.5, 21),
        analytics=NS(_curve_epochs={"a": (0.3, 1234), "x": (0.1, 99)}),
        outlook_pv=[],
        plan={},
        dhw_window=None,
    )
    _, _, opt = make_optimizer(
        data={
            "hc_a_room_setpoint_heat_normal": 21,
            "hc_a_heating_curve": 0.3,
            "hc_d_active_mode": 2,
            "hc_d_room_setpoint_heat_normal": 21,
            "hc_e_room_setpoint_heat_normal": 20,
        },
        advisor_engine=engine,
        predictive_advisor=NS(stage="established"),
    )
    panel = opt.panel()
    assert panel["epochs"] == {"a": 1234}
    assert panel["history"]["d"] == "sensor.custom"
    assert panel["history"]["a"] == "sensor.test_hc_a_room_temp"
    rooms = panel["live"]["circuits"]
    assert rooms["a"] == {"cold": True, "room": 19.5, "target": 21, "floor": 20.5, "curve": 0.3}
    assert "cold" not in rooms["d"] and "cold" not in rooms["e"]


@pytest.mark.asyncio
async def test_options():
    f = IdmHeatpumpOptionsFlow()
    f.config_entry = MagicMock()
    f.config_entry.options = {"bridge_forecast": {"weather": "weather.test"}, "existing": 1}
    await f.async_step_init()
    await f.async_step_optimizer()
    await f.async_step_optimizer({"mode": "observe"})
    v = {"mode": "observe", "ack": "PROGNOSE", "retire": True}
    assert o.configure({}, v)
    v["weather"] = "weather.test"
    assert o.configure({}, dict(v, solar="switch.fake"))
    await f.async_step_optimizer(v)
    assert f._options["optimizer_sources"] == {"weather": "weather.test"} and f._options["optimizer_mode"] == "observe"
    await f.async_step_optimizer({"mode": "off"})
    assert f._options == {"existing": 1}


def test_score():
    t = int(time.time())
    hours = [{"time": datetime.fromtimestamp(t + n * 3600, UTC).isoformat(), "cloud": 10, "temp": 10} for n in range(3)]
    prices = {t // 3600 + i: v for i, v in enumerate([1, 0.05, 0.5])}
    solar = o.solar_map(NS(attributes={"watts": {x["time"]: 2000 for x in hours}}))
    r = {
        "dhw_gap": 3,
        "runtime": 15,
        "heater": 0,
        "thor": 0,
        "pv": 2500,
        "export": 2000,
        "battery": 0,
        "fault": False,
        "soc": 80,
    }

    def sample(block=False):
        return o.assess(hours, r, [{"observed": t, "readings": r}] * 8, ZoneInfo("UTC"), prices, solar, block)

    assert sample()["dhw"] and sample()["price"] == 0.05 and sample()["learned"] == 1
    assert sample(True)["reason"] == "limit"
    for key, value, reason in [
        ("runtime", 2, "runtime"),
        ("heater", 1, "heater"),
        ("fault", True, "fault"),
        ("battery", 500, "battery"),
        ("export", 0, "window"),
    ]:
        old = r[key]
        r[key] = value
        assert sample()["reason"] == reason
        r[key] = old
    del r["pv"]
    assert sample()["reason"] == "missing"


@pytest.mark.asyncio
async def test_observe_without_app(monkeypatch):
    h = MagicMock()
    h.config.components = set()
    h.config.time_zone = "UTC"
    h.data = {}
    h.states.get.return_value = NS(attributes={"temperature_unit": "°C"})
    now = datetime.now(UTC)
    rows = [
        {"datetime": (now + timedelta(hours=i)).isoformat(), "temperature": 10, "cloud_coverage": 20}
        for i in range(1, 5)
    ]
    h.services.async_call = AsyncMock(return_value={"weather.home": {"forecast": rows}})
    c = MagicMock(data={"evu_lock": 1, "power_limit_hp": -1, "power_consumption_hp": 1.5})
    c.poll_statistics.last_success = now
    entry = NS(
        entry_id="test",
        title="Test",
        runtime_data=NS(coordinator=c),
        options={"optimizer_sources": {"weather": "weather.home"}},
    )
    opt = o.Optimizer(h, entry)
    entry.runtime_data.optimizer = opt
    opt.store = NS(async_load=AsyncMock(return_value=None), async_save=AsyncMock())
    monkeypatch.setattr(o, "_spawn_background_task", lambda h, co, name: asyncio.create_task(co))
    await opt.start()
    await asyncio.sleep(0.01)
    assert opt.rows[0]["watts"] == 1500 and opt.rows[0]["reason"] == "missing"
    c.data["power_limit_hp"] = 1
    assert (await opt.sample())["reason"] == "limit"
    assert all(call.args[:2] == ("weather", "get_forecasts") for call in h.services.async_call.await_args_list)
    h.config_entries.async_entries.return_value = [entry]
    req = MagicMock()
    req.app = {KEY_HASS: h}
    view = o.OptimizerView()
    req.__getitem__.return_value.is_admin = False
    with pytest.raises(web.HTTPForbidden):
        await view.get(req)
    req.json = AsyncMock(side_effect=ValueError)
    with pytest.raises(web.HTTPForbidden):
        await view.post(req)
    req.json.assert_not_awaited()
    req.__getitem__.return_value.is_admin = True
    with pytest.raises(web.HTTPBadRequest):
        await view.post(req)
    t = int(time.time()) - 10
    records = [
        [t, "forecast", {"readings": {"soc": 30, "junk": "secret"}, "window": rows[0]["datetime"]}],
        [t - 1, "write", {}],
        [t - o.AGE, "unavailable", {}],
    ]
    req.json = AsyncMock(return_value={"entry_id": "test", "records": records})
    for field in ("mode", "action", "control"):
        req.json.return_value = {"entry_id": "test", "records": records, field: "automatic"}
        with pytest.raises(web.HTTPBadRequest):
            await view.post(req)
    req.json.return_value = {"entry_id": "test", "records": records}
    for count in (1, 0):
        assert json.loads((await view.post(req)).text)["added"] == count
    assert opt.rows[0]["imported"] and "secret" not in (await view.get(req)).text
    entry.runtime_data.advisor_engine = NS(
        curve_observations={"a": {"curve": 0.32, "days": 0}},
        plan={"predicted_heat_demand_kwh": 46},
        dhw_window={"start": rows[1]["datetime"], "hours": 3},
    )
    rec = NS(id="test", summary=lambda lang: {"title_localized": lang, "explanation": {"observation": "test"}})
    entry.runtime_data.predictive_advisor = NS(stage="established", active_recommendations=[rec])
    h.services.async_call.reset_mock()
    item = await opt.sample()
    assert "window" not in item and item["advisor"]["window"]["hours"] == 3
    assert item["reason"] == "limit"
    summary = json.loads((await view.get(req)).text)[0]["advisor"]
    assert summary["tips"][0]["de"]["title"] == "de"
    assert summary["curve_observations"]["a"] == {"curve": 0.32, "days": 0}
    h.services.async_call.assert_not_called()
    engine = entry.runtime_data.advisor_engine
    engine.planning_parameters = lambda: (120, 21, 3.8)
    engine.outlook_pv = []
    engine.outlook_weather = engine.weather_hours = [(now, 10)]
    rows[0].update(datetime=(now + timedelta(days=1)).isoformat(), templow=4)
    await opt.refresh_days()
    await opt.refresh_days()
    assert h.services.async_call.await_count == 1 and h.services.async_call.await_args.args[2]["type"] == "daily"
    assert opt.days[0]["source"] == "daily" and opt.days[0]["heat"] > 0
    from custom_components.idm_heatpump.bridge_api import BridgeLimit

    c.get_register.return_value = NS(enum_options={0: "Red", 1: "Yellow", 2: "Green", 4: "Supergreen"})
    # 255 is the "no value" sentinel a controller answers while the utility lock
    # program is enabled (#894): it is no state, so it does not end the gap.
    for val in (1, 1, 2, 4, 4, None, 255, 1):
        c.data["smart_grid_status"] = val
        opt.poll_grid()
    assert [x["kind"] for x in opt.events] == ["baseline", "sg", "sg", "gap", "baseline"]
    opt.sg = "Red"
    assert opt.current()["reason"] == "red" and opt.current()["dhw"] is False
    manager = NS(entry=entry)
    BridgeLimit.note_limit(manager, "limit", None, 2300)
    BridgeLimit.note_limit(manager, "release", 2300, None)
    assert opt.grid_status()["events"][-2]["after"] == 2300
    assert opt.grid_status()["events"][-1]["after"] is None
    await opt.stop()
    assert opt.task.cancelled()


def test_complete_days_and_no_extrapolation():
    now = datetime(2026, 3, 28, 12, tzinfo=ZoneInfo("Europe/Berlin"))
    first = datetime(2026, 3, 28, 23, tzinfo=UTC)
    series = [(first + timedelta(hours=i), 1) for i in range(23)]
    engine = NS(outlook_weather=series, outlook_pv=series, planning_parameters=lambda: (100, 21, 4))
    days = o.project_days(now, [{"datetime": "2026-03-30T12:00:00+02:00", "temperature": 12, "templow": 2}], engine)
    assert len(days) == 7
    assert days[0]["heat"] == 46 and days[0]["power"] == 11.5 and days[0]["pv"] == 23
    assert days[1]["source"] == "daily" and days[1]["heat"] == 33.6 and "pv" not in days[1]
    assert list(days[2]) == ["date"]


def make_optimizer(options=None, data=None, **runtime):
    """Optimizer with a controlled coordinator, fresh poll statistics and no side effects."""
    now = datetime.now(UTC)
    h = MagicMock()
    h.config.components = set()
    h.config.time_zone = "UTC"
    h.config.language = "en"
    h.data = {}
    h.states.get.return_value = None
    c = MagicMock(data={"evu_lock": 1, "power_limit_hp": -1, **(data or {})})
    c.last_update_success = True
    c.poll_statistics.last_success = now
    entry = NS(
        entry_id="test",
        title="Test",
        runtime_data=NS(coordinator=c, **runtime),
        options={"optimizer_sources": {"weather": "weather.home"}, **(options or {})},
    )
    return h, entry, o.Optimizer(h, entry)


def readings(**over):
    """Complete live reading set that live_check classifies as a surplus window."""
    base = {
        "dhw_gap": 3.0,
        "runtime": 15,
        "heater": 0,
        "thor": 0,
        "pv": 2500,
        "export": 2000,
        "battery": 0,
        "fault": False,
        "soc": 80,
    }
    base.update(over)
    return base


def test_forecast_config_needs_consent_and_valid_domains():
    assert o.forecast_config({}) == {}
    assert o.forecast_config({"enable": True}) == {}
    assert o.forecast_config({"forecast_consent": True, "weather": "weather.home"}) == {}
    accepted = {
        "enable": True,
        "forecast_consent": True,
        "weather": "weather.home",
        "pv": "switch.faker",
        "dhw": "water_heater.boiler",
        "fault": "binary_sensor.fault",
    }
    assert o.forecast_config(accepted) == {
        "weather": "weather.home",
        "dhw": "water_heater.boiler",
        "fault": "binary_sensor.fault",
    }


@pytest.mark.asyncio
async def test_read_inputs_rejects_failed_providers_and_useless_forecasts():
    now = datetime.now(UTC)
    rows = [
        {"datetime": (now + timedelta(hours=i)).isoformat(), "temperature": 10, "cloud_coverage": 20}
        for i in range(1, 4)
    ]

    warm = NS(attributes={"temperature_unit": "°C"})

    def hass_with(answer=None, provider=warm, fail=False):
        h = MagicMock()
        h.states.get.return_value = provider
        h.services.async_call = AsyncMock(
            side_effect=RuntimeError("provider down") if fail else None, return_value=answer
        )
        return h

    sources = {"weather": "weather.home"}
    with pytest.raises(web.HTTPServiceUnavailable):
        await o.read_inputs(hass_with(fail=True), sources)
    with pytest.raises(web.HTTPServiceUnavailable):
        await o.read_inputs(hass_with(answer={"weather.home": {"forecast": rows}}, provider=None), sources)
    with pytest.raises(web.HTTPServiceUnavailable):
        await o.read_inputs(
            hass_with(answer={"weather.home": {"forecast": rows}}, provider=NS(attributes={"temperature_unit": "°F"})),
            sources,
        )
    with pytest.raises(web.HTTPServiceUnavailable):
        await o.read_inputs(hass_with(answer={"weather.home": {"forecast": "junk"}}), sources)
    # Broken rows are skipped; with fewer than three usable hours the endpoint stays unavailable.
    broken = [
        {"datetime": "not-a-date", "temperature": 10, "cloud_coverage": 20},
        {"datetime": (now + timedelta(hours=1)).isoformat(), "temperature": 10, "cloud_coverage": 20},
        {"datetime": (now + timedelta(hours=2)).isoformat()},
    ]
    with pytest.raises(web.HTTPServiceUnavailable):
        await o.read_inputs(hass_with(answer={"weather.home": {"forecast": broken}}), sources)
    hours, measured = await o.read_inputs(hass_with(answer={"weather.home": {"forecast": rows}}), sources)
    assert len(hours) == 3 and hours[0]["temp"] == 10 and measured == {}


def test_measurements_reads_supported_units_and_skips_the_rest():
    now = datetime.now(UTC)
    recent = now - timedelta(seconds=60)
    stale = now - timedelta(seconds=2000)
    states = {
        "weather.home": NS(attributes={"temperature_unit": "°C"}, last_reported=recent),
        "sensor.roof": NS(state="100", attributes={"unit_of_measurement": "W"}, last_reported=recent),
        "sensor.soc": NS(state="45", attributes={"unit_of_measurement": "%"}, last_reported=recent),
        "sensor.runtime": NS(state="120", attributes={"unit_of_measurement": "min"}, last_reported=recent),
        "sensor.export": NS(state="1.5", attributes={"unit_of_measurement": "kW"}, last_reported=recent),
        "sensor.heater": NS(state="0", attributes={"unit_of_measurement": "W"}, last_reported=recent),
        "sensor.wind": NS(state="36", attributes={"unit_of_measurement": "km/h"}, last_reported=recent),
        "sensor.sun": NS(state="400", attributes={"unit_of_measurement": "W/m²"}, last_reported=recent),
        "binary_sensor.fault": NS(state="on", attributes={}, last_reported=recent),
        "water_heater.boiler": NS(
            state="50",
            attributes={"temperature_unit": "°C", "current_temperature": 45, "temperature": 50},
            last_reported=recent,
        ),
        "sensor.stale": NS(state="500", attributes={"unit_of_measurement": "W"}, last_reported=stale),
        "sensor.junk": NS(state="abc", attributes={"unit_of_measurement": "W"}, last_reported=recent),
    }
    h = MagicMock()
    h.states.get = lambda entity_id: states.get(entity_id)
    sources = {
        "weather": "weather.home",
        "solar": "sensor.roof",
        "soc": "sensor.soc",
        "runtime": "sensor.runtime",
        "export": "sensor.export",
        "heater": "sensor.heater",
        "wind": "sensor.wind",
        "sun": "sensor.sun",
        "fault": "binary_sensor.fault",
        "dhw": "water_heater.boiler",
        "pv": "sensor.stale",
        "house": "sensor.junk",
        "load": "sensor.absent",
    }
    assert o.measurements(h, sources, now) == {
        "soc": 45.0,
        "runtime": 120.0,
        "export": 1500,
        "heater": 0,
        "wind": 10.0,
        "sun": 400.0,
        "fault": True,
        "dhw_gap": 5.0,
    }
    states["sensor.wind"] = NS(state="5", attributes={"unit_of_measurement": "m/s"}, last_reported=recent)
    assert o.measurements(h, {"wind": "sensor.wind"}, now)["wind"] == 5.0


def test_configure_accepts_solar_and_extra_sources_with_bounds():
    values = {
        "mode": "observe",
        "ack": "PROGNOSE",
        "weather": "weather.test",
        "solar": "sensor.pv_roof",
        "house": "sensor.house",
        "reserve": 40,
        "alerts": True,
        "feed_known": True,
    }
    options = {}
    assert o.configure(options, values) == {}
    assert options["optimizer_sources"] == {
        "weather": "weather.test",
        "solar": "sensor.pv_roof",
        "house": "sensor.house",
    }
    assert options["optimizer_mode"] == "observe"
    assert options["optimizer_settings"]["reserve"] == 40
    assert options["optimizer_settings"]["alerts"] is True and options["optimizer_settings"]["feed_known"] is True
    assert o.configure({}, dict(values, wind=12)) == {"base": "optimizer_source"}
    assert o.configure({}, dict(values, wind="sensor.bad name")) == {"base": "optimizer_source"}
    assert o.configure({}, dict(values, reserve=1000)) == {"base": "optimizer_range"}
    assert o.configure({}, dict(values, reserve="40")) == {"base": "optimizer_range"}
    assert o.configure({}, {"mode": "automatic"}) == {"base": "optimizer_mode_invalid"}


def test_epoch_rejects_naive_timestamps():
    aware = "2026-01-02T03:04:05+00:00"
    assert o.epoch(aware) == int(datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC).timestamp())
    with pytest.raises(ValueError):
        o.epoch("2026-01-02T03:04:05")


def test_project_days_skips_rows_that_are_not_dicts():
    now = datetime(2026, 3, 28, 12, tzinfo=ZoneInfo("Europe/Berlin"))
    engine = NS(outlook_weather=[], outlook_pv=[], planning_parameters=lambda: (100, 21, 4))
    days = o.project_days(now, ["junk", None, {"datetime": "not-a-date", "temperature": 12, "templow": 2}], engine)
    assert len(days) == 7 and all(list(d) == ["date"] for d in days)


def test_legacy_import_filters_unusable_records():
    now = int(time.time())
    with pytest.raises(web.HTTPBadRequest):
        o.legacy({"not": "a list"}, now)
    with pytest.raises(web.HTTPBadRequest):
        o.legacy([None] * 2001, now)
    # Rows that are not three-element lists, carry a non-integer stamp, or fall
    # outside the 14-day window are silently ignored.
    assert o.legacy(["junk", [1, 2], [float(now), "forecast", {}], [now - o.AGE - 1, "forecast", {}]], now) == []
    imported = o.legacy(
        [
            [
                now,
                "forecast",
                {
                    "readings": {"soc": 30, "junk": "secret"},
                    "window": datetime.fromtimestamp(now, UTC).isoformat(),
                    "temperature": 11,
                    "price": 0.2,
                    "watts": 10**9,
                },
            ],
            [now, "unavailable", "text"],
        ],
        now,
    )
    assert imported[0]["reason"] == "legacy" and imported[0]["imported"] is True
    assert imported[0]["window"] == datetime.fromtimestamp(now, UTC).isoformat()
    assert imported[0]["readings"] == {"soc": 30} and imported[0]["missing"] == []
    assert imported[0]["temperature"] == 11 and imported[0]["price"] == 0.2 and "watts" not in imported[0]
    assert imported[1] == {"observed": now, "imported": True, "reason": "unavailable"}


def test_grid_event_trims_history_beyond_4096_entries():
    _h, _entry, opt = make_optimizer()
    base = int(time.time()) - 5000
    opt.events = [{"at": base + i, "kind": "external", "before": None, "after": None} for i in range(4096)]
    opt.grid_event("external", 1, 2)
    assert len(opt.events) == 4096
    assert opt.since == opt.events[0]["at"] == base + 1
    assert opt.events[-1]["kind"] == "external"
    assert opt.events[-1]["before"] == 1 and opt.events[-1]["after"] == 2
    assert opt.grid_store.data["events"][-1]["after"] == 2


async def test_start_is_inert_in_off_mode():
    h = MagicMock()
    h.config.time_zone = "UTC"
    h.data = {}
    entry = NS(entry_id="test", title="Test", runtime_data=NS(coordinator=MagicMock()), options={})
    opt = o.Optimizer(h, entry)
    opt.store = NS(async_load=AsyncMock(return_value=None))
    assert opt.mode == "off"
    await opt.start()
    opt.store.async_load.assert_not_awaited()
    assert opt.task is None and opt.unsubscribe is None and opt.release is None and opt.rows == []


async def test_start_registers_panel_once_and_removes_it_on_last_stop(monkeypatch):
    removed = []
    registered = {}
    spawned = []

    async def fake_register(hass, panel, name, **kwargs):
        registered.update(panel=panel, name=name, **kwargs)

    monkeypatch.setitem(sys.modules, "homeassistant.components.panel_custom", NS(async_register_panel=fake_register))
    monkeypatch.setitem(
        sys.modules,
        "homeassistant.components.frontend",
        NS(async_remove_panel=lambda hass, panel: removed.append(panel)),
    )
    monkeypatch.setattr(o, "_spawn_background_task", lambda hass, coro, name: spawned.append(coro))
    h, entry, opt = make_optimizer()
    opt.store = NS(async_load=AsyncMock(return_value=None), async_save=AsyncMock())
    opt.grid_store = NS(async_load=AsyncMock(return_value=None), async_save=AsyncMock())
    h.config.components = {"frontend"}
    await opt.start()
    assert registered["panel"] == o.PANEL and registered["name"] == "idm-smart-optimizer"
    assert registered["sidebar_title"] == "iDM Predictive Advisor"
    assert registered["require_admin"] is True
    assert registered["module_url"].startswith("/api/idm_heatpump/optimizer.js")
    assert h.data[o.PANEL] == {"test"}
    entry.runtime_data.coordinator.async_add_listener.assert_called_once_with(opt.poll_grid)
    spawned[0].close()
    await opt.stop()
    assert removed == [o.PANEL] and o.PANEL not in h.data
    opt.grid_store.async_save.assert_awaited_once()


async def test_start_cleans_up_panel_when_registration_fails(monkeypatch):
    async def failing_register(hass, panel, name, **kwargs):
        raise RuntimeError("panel refused")

    monkeypatch.setitem(sys.modules, "homeassistant.components.panel_custom", NS(async_register_panel=failing_register))
    h, _entry, opt = make_optimizer()
    opt.store = NS(async_load=AsyncMock(return_value=None))
    opt.grid_store = NS(async_load=AsyncMock(return_value=None))
    h.config.components = {"frontend"}
    with pytest.raises(RuntimeError):
        await opt.start()
    assert o.PANEL not in h.data
    assert opt.task is None


async def test_stop_keeps_panel_while_other_entries_remain():
    h, _entry, opt = make_optimizer()
    h.data[o.PANEL] = {"test", "other"}
    opt.unsubscribe = lambda: None
    opt.grid_store = NS(async_save=AsyncMock())
    opt.release = MagicMock()
    await opt.stop()
    assert h.data[o.PANEL] == {"other"}
    opt.release.assert_called_once()
    opt.grid_store.async_save.assert_awaited_once()


async def test_stop_logs_when_grid_history_cannot_persist(caplog):
    _h, _entry, opt = make_optimizer()
    opt.unsubscribe = lambda: None
    opt.grid_store = NS(async_save=AsyncMock(side_effect=OSError("disk full")))
    opt.release = MagicMock()
    with caplog.at_level(logging.WARNING, logger="custom_components.idm_heatpump.optimizer"):
        await opt.stop()
    assert "Unable to persist grid history" in caplog.text
    opt.release.assert_called_once()


def test_current_enriches_meters_comfort_and_prices():
    now = datetime.now(UTC)
    h, _entry, opt = make_optimizer(
        options={"dynamic_price_entity": "sensor.price"},
        data={"outdoor_temp": 6.0, "hp_operating_mode": 1, "power_consumption_hp": 1.5},
        advisor_engine=NS(plan={}, dhw_window=None, comfort_reading=lambda: (19.0, 21.0), outlook_pv=[]),
        predictive_advisor=NS(stage="established"),
        energy_statistics=NS(
            heating_electrical_kwh=1.5,
            heating_thermal_kwh=5.0,
            dhw_electrical_kwh=0.2,
            total_electrical_kwh=6.7,
        ),
        operation_analysis=NS(
            supports_compressor=True,
            total_compressor_starts=42,
            compressor_running=True,
            supports_operating_mode=True,
            total_defrost_starts=3,
        ),
    )
    opt.sg = "Green"
    opt.days = [{"date": (now.date() + timedelta(days=1)).isoformat(), "low": 0.0}]
    h.states.get.return_value = NS(
        state="0.25", attributes={"unit_of_measurement": "EUR/kWh"}, last_reported=now - timedelta(seconds=30)
    )
    item = opt.current(readings())
    assert item["meters"] == {"power": 1.5, "heat": 5.0, "water": 0.2, "total": 6.7, "starts": 42, "defrost": 3}
    assert item["running"] is True
    assert (item["indoor"], item["target"], item["cold"]) == (19.0, 21.0, True)
    assert (item["outdoor"], item["mode"]) == (6.0, 1)
    assert item["thresholds"] == {"reserve": 30.0, "gap": 2.0, "threshold": 1000.0, "min_run": 10.0}
    assert item["price"] == 0.25
    assert item["future_cold"] is True
    assert item["watts"] == 1500 and item["limit_kw"] == -1 and item["utility_free"] is True
    # Cold room outranks the surplus window, and the DHW suggestion is withdrawn.
    assert item["reason"] == "comfort" and item["dhw"] is False
    # Cent-price units convert into EUR/kWh.
    h.states.get.return_value.state = "25"
    h.states.get.return_value.attributes["unit_of_measurement"] = "c/kWh"
    assert opt.current(readings())["price"] == 0.25
    # An implausible price is dropped instead of passed on.
    h.states.get.return_value.state = "50"
    h.states.get.return_value.attributes["unit_of_measurement"] = "EUR/kWh"
    assert "price" not in opt.current(readings())


def test_current_marks_running_from_compressor_and_defrost_reason():
    _h, _entry, opt = make_optimizer(data={"hp_operating_mode": 8, "compressor_status_1": 1})
    opt.sg = "Green"
    item = opt.current(readings(export=0))
    assert item["reason"] == "defrost" and item["dhw"] is False
    assert item["running"] is True and item["meters"] == {}


def test_current_uses_configured_energy_price_without_dynamic_entity():
    _h, _entry, opt = make_optimizer(options={"energy_price_per_kwh": 0.31})
    opt.sg = "Green"
    item = opt.current(readings(export=0))
    assert item["price"] == 0.31 and item["reason"] == "window"


def test_current_flags_price_window_from_advisor_plan():
    now = datetime.now(UTC)
    engine = NS(
        plan={"expensive_hours": {"start": (now - timedelta(hours=1)).isoformat(), "hours": 3}}, dhw_window=None
    )
    _h, _entry, opt = make_optimizer(advisor_engine=engine, predictive_advisor=NS(stage="established"))
    opt.sg = "Green"
    item = opt.current(readings(export=0))
    assert item["expensive"] is True and item["reason"] == "price" and item["dhw"] is False
    # A malformed plan window must not crash the evaluation.
    engine.plan = {"expensive_hours": {"start": "not-a-date", "hours": 3}}
    assert "expensive" not in opt.current(readings(export=0))
    engine.plan = {"expensive_hours": {"start": now.isoformat()}}
    assert "expensive" not in opt.current(readings(export=0))


def test_current_reports_stale_when_declared_source_is_missing():
    _h, _entry, opt = make_optimizer(
        options={"optimizer_sources": {"weather": "weather.home", "house": "sensor.house"}}
    )
    opt.sg = "Green"
    item = opt.current(readings(export=0))
    assert item["reason"] == "stale" and item["dhw"] is False


def test_current_reports_stale_when_dynamic_price_is_unreadable():
    _h, _entry, opt = make_optimizer(options={"dynamic_price_entity": "sensor.price"})
    opt.sg = "Green"
    item = opt.current(readings(export=0))
    assert item["reason"] == "stale" and item["dhw"] is False


def test_current_keeps_window_reason_without_competing_signals():
    _h, _entry, opt = make_optimizer()
    opt.sg = "Green"
    item = opt.current(readings(export=0))
    assert item["reason"] == "window" and item["dhw"] is False and "expensive" not in item


def test_current_prefers_battery_reason_when_soc_below_reserve():
    _h, _entry, opt = make_optimizer()
    opt.sg = "Green"
    item = opt.current(readings(export=0, soc=10))
    assert item["reason"] == "battery" and item["dhw"] is False


def test_current_reports_fault_from_alarm_register():
    _h, _entry, opt = make_optimizer(data={"hp_sum_alarm": 1})
    item = opt.current(readings())
    assert item["reason"] == "fault" and item["readings"]["fault"] is True


def test_current_defers_to_unknown_grid_without_sg_state():
    _h, _entry, opt = make_optimizer()
    assert opt.sg is None
    item = opt.current(readings(export=0))
    assert item["reason"] == "unknown_grid" and item["dhw"] is False


def test_current_reports_conflict_between_dhw_window_and_expensive_hours():
    _h, _entry, opt = make_optimizer(
        advisor_engine=NS(plan={"dhw_window_conflicts_with_expensive_hours": True}, dhw_window=None),
        predictive_advisor=NS(stage="established"),
    )
    opt.sg = "Green"
    item = opt.current(readings())
    assert item["reason"] == "conflict" and item["dhw"] is False


def test_current_records_simulation_trial_in_simulate_mode():
    _h, _entry, opt = make_optimizer(options={"optimizer_mode": "simulate"})
    opt.sg = "Green"
    item = opt.current(readings(export=0))
    # The trial never runs while the plant is not in heating mode 1: it reports busy.
    assert item["trial"] == {"action": "wait", "reason": "busy", "minutes": 15}


@pytest.mark.asyncio
async def test_notify_posts_localized_alerts_once_per_day():
    h, _entry, opt = make_optimizer()
    h.config.language = "de"
    h.services.async_call = AsyncMock()
    opt.settings["alerts"] = True
    item = {"observed": int(time.time()), "insights": ["fault", "cycling"]}
    await opt.notify(item)
    args = h.services.async_call.await_args
    assert args.args[:2] == ("persistent_notification", "create")
    assert args.args[2]["notification_id"] == "idm_advisor_test"
    assert "Anlagenstörung" in args.args[2]["message"]
    assert "Mindestens vier Starts in einer Stunde" in args.args[2]["message"]
    assert "[Predictive Advisor](/idm-optimizer)" in args.args[2]["message"]
    assert set(opt.alert_times) == {"fault", "cycling"}
    # The same insight on the same day is not repeated.
    await opt.notify(item)
    assert h.services.async_call.await_count == 1


@pytest.mark.asyncio
async def test_notify_uses_english_titles_outside_german():
    h, _entry, opt = make_optimizer()
    h.services.async_call = AsyncMock()
    opt.settings["alerts"] = True
    await opt.notify({"observed": int(time.time()), "insights": ["fault"]})
    assert h.services.async_call.await_args.args[2]["message"].startswith("Plant fault")
    assert set(opt.alert_times) == {"fault"}


@pytest.mark.asyncio
async def test_sample_falls_back_to_current_when_weather_is_unavailable():
    h, _entry, opt = make_optimizer()
    h.services.async_call = AsyncMock(side_effect=RuntimeError("weather down"))
    item = await opt.sample()
    h.services.async_call.assert_awaited_once()
    # The forecast assessment was never reached; the live snapshot answers instead.
    assert "samples" not in item and "window" not in item
    assert item["missing"] and item["reason"] == "missing"


@pytest.mark.asyncio
async def test_sample_does_not_rank_incomplete_tariff_hours(monkeypatch):
    h, _entry, opt = make_optimizer(options={"dynamic_price_entity": "sensor.price"})
    now = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    hours = [{"time": (now + timedelta(hours=i)).isoformat(), "cloud": 20, "temp": 10} for i in range(1, 4)]
    monkeypatch.setattr(o, "read_inputs", AsyncMock(return_value=(hours, readings())))
    slots = [
        {
            "start": row["time"],
            "end": (datetime.fromisoformat(row["time"]) + timedelta(minutes=15)).isoformat(),
            "price": 0.06,
        }
        for row in hours
    ]
    state = NS(
        state="0.3", last_reported=datetime.now(UTC), attributes={"unit_of_measurement": "EUR/kWh", "prices": slots}
    )
    h.states.get.return_value = state
    item = await opt.sample()
    assert item["forecast_price"] is None
    for slot in slots:
        slot["end"] = (datetime.fromisoformat(slot["start"]) + timedelta(hours=1)).isoformat()
    item = await opt.sample()
    assert item["forecast_price"] == pytest.approx(0.06)


@pytest.mark.asyncio
async def test_refresh_days_falls_back_to_unprojected_days_when_daily_forecast_fails():
    h, _entry, opt = make_optimizer(
        advisor_engine=NS(outlook_weather=[], outlook_pv=[], planning_parameters=lambda: (100, 21, 4))
    )
    h.states.get.return_value = NS(attributes={"temperature_unit": "°C"})
    h.services.async_call = AsyncMock(side_effect=RuntimeError("daily provider down"))
    await opt.refresh_days()
    assert len(opt.days) == 7 and all(list(d) == ["date"] for d in opt.days)
    assert opt.days == opt.raw_days
    assert 899 < opt.refresh_at - time.monotonic() < 901


def _limit_sleep(monkeypatch):
    """Replace the 900 s idle wait so one run() cycle ends in a cancelled task."""
    real_sleep = asyncio.sleep

    async def fake_sleep(delay, *args, **kwargs):
        if delay >= 900:
            raise asyncio.CancelledError
        return await real_sleep(delay, *args, **kwargs)

    monkeypatch.setattr(asyncio, "sleep", fake_sleep)


@pytest.mark.asyncio
async def test_run_isolates_provider_and_storage_failures(monkeypatch, caplog):
    _h, _entry, opt = make_optimizer()
    opt.days = [{"date": "stale"}]
    opt.raw_days = [{"date": "stale-raw"}]
    opt.refresh_days = AsyncMock(side_effect=RuntimeError("provider gone"))
    opt.sample = AsyncMock(side_effect=RuntimeError("sample gone"))
    opt.store = NS(async_load=AsyncMock(return_value=None), async_save=AsyncMock(side_effect=OSError("disk full")))
    _limit_sleep(monkeypatch)
    with caplog.at_level(logging.WARNING, logger="custom_components.idm_heatpump.optimizer"):
        task = asyncio.create_task(opt.run())
        with pytest.raises(asyncio.CancelledError):
            await task
    # The daily projection is reset and history is not corrupted by the failed save.
    assert opt.days == [] and opt.raw_days == []
    assert opt.rows == []
    assert "Could not save optimizer history" in caplog.text


@pytest.mark.asyncio
async def test_run_attaches_tomorrow_and_persists_each_cycle(monkeypatch):
    h, _entry, opt = make_optimizer()
    opt.days = [{"date": "2099-01-01", "low": 2.0}]
    opt.settings["alerts"] = True
    h.services.async_call = AsyncMock()
    opt.refresh_days = AsyncMock()
    opt.sample = AsyncMock(
        return_value={"reason": "window", "observed": int(time.time()), "readings": readings(export=0), "cold": True}
    )
    opt.store = NS(async_load=AsyncMock(return_value=None), async_save=AsyncMock())
    _limit_sleep(monkeypatch)
    task = asyncio.create_task(opt.run())
    with pytest.raises(asyncio.CancelledError):
        await task
    stored = opt.rows[0]
    assert stored["tomorrow"] == {"date": "2099-01-01", "low": 2.0}
    assert stored["insights"] == ["comfort"]
    args = h.services.async_call.await_args
    assert args.args[:2] == ("persistent_notification", "create")
    assert args.args[2]["message"].startswith("Below comfort range\n\n[Predictive Advisor](/idm-optimizer)")
    assert opt.alert_times == {"comfort": stored["observed"]}
    opt.store.async_save.assert_awaited_once()
    assert "scores" in opt.analysis and "fit" in opt.analysis


@pytest.mark.asyncio
async def test_script_view_serves_local_module():
    response = await o.OptimizerScript().get(MagicMock())
    assert isinstance(response, web.FileResponse)
    assert response._path.name == "optimizer.js"
