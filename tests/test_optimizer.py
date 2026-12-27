"""Native optimizer isolation, safety, and evidence."""

import asyncio
import json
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
    for val in (1, 1, 2, 4, 4, None, 1):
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
