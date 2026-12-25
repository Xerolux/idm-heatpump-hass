"""Exercise the advisory-only boundary and compare forecasts with synthetic meter data."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, MagicMock
from zoneinfo import ZoneInfo

import pytest

from custom_components.idm_heatpump import advisor_simulation as s
from custom_components.idm_heatpump import optimizer as o

TZ = ZoneInfo("Europe/Berlin")
CFG = {**s.DEFAULTS, "draw": 1200, "capacity": 10, "feed_known": True, "feed": 0.1}
R = {
    "heater": 0,
    "thor": 0,
    "pv": 3200,
    "export": 2000,
    "soc": 80,
    "runtime": 13,
    "battery": 0,
    "dhw_gap": 3,
    "fault": False,
}
ITEM = {
    **o.live_check(R, False),
    "observed": 1800000000,
    "sg": "Yellow",
    "limit_kw": -1,
    "utility_free": True,
    "mode": 1,
    "running": True,
    "energy": {"surplus": 2000},
    "price": 0.3,
}


def test_permission_boundary():
    assert s.CHOICES == ("off", "observe", "simulate")
    for mode in ("automatic", "control", None, True, {}, 1):
        opt = {"optimizer_sources": {"weather": "weather.test"}, "optimizer_mode": mode}
        assert s.selected(opt) == "off"
        assert o.configure({}, {"mode": mode}) == {"base": "optimizer_mode_invalid"}
    opt = {}
    v = {"mode": "simulate", "ack": "PROGNOSE", "weather": "weather.test", "ev": "sensor.ev"}
    assert o.configure(opt, {**v, "ev": "switch.car"})
    for val in (True, float("nan"), -1, 200):
        assert o.configure(opt, {**v, "reserve": val})
    assert not opt
    assert not o.configure(opt, v) and s.selected(opt) == "simulate"
    assert not o.configure(opt, {"mode": "off"}) and not opt


@pytest.mark.parametrize(
    "changes",
    [
        {"reason": "fault"},
        {"reason": "red"},
        {"sg": None},
        {"sg": "Red"},
        {"limit_kw": 4.2},
        {"utility_free": False},
        {"mode": 8},
        {"running": None},
        {"cold": True},
        {"readings": {}},
        {"readings": {**R, "heater": 200}},
        {"readings": {**R, "thor": 50}},
        {"reason": "stale"},
        {"energy": {"surplus": 10}},
        {"dhw": False},
    ],
)
def test_veto(changes):
    t = s.simulate({**ITEM, **changes}, CFG, [])
    assert t["action"] == "wait" and "kwh" not in t


def test_virtual_cost_and_recheck():
    t = s.simulate(ITEM, CFG, [])
    assert t["action"] == "water" and t["eur"] == 0.06 and t["grid_w"] == 0
    a = {**ITEM, "trial": t}
    b = {**ITEM, "observed": ITEM["observed"] + 900}
    assert s.simulate(b, CFG, [a])["reason"] == "pause"
    assert s.review([a, b], [])["available"] == 1
    assert s.review([a, b], [{"kind": "limit", "at": b["observed"]}])["available"] == 0
    assert s.review([a, {**b, "observed": b["observed"] + 900}], [])["checked"] == 0
    for changes, action in [
        ({"price": 0.05}, "export"),
        ({"energy": {"reserve": 90}}, "store"),
        ({"expensive": True, "energy": {"margin": 2}}, "defer"),
        ({"dhw": False, "indoor": 20.9, "target": 21, "future_cold": True}, "heat"),
    ]:
        assert s.simulate({**ITEM, **changes}, CFG, [])["action"] == action
    assert "eur" not in s.simulate(ITEM, s.DEFAULTS, [])


def test_scores_and_clocks():
    start = datetime(2026, 3, 28, tzinfo=TZ)
    ts = int(start.timestamp())
    rows = []
    for i in range(96 * 6):
        at = ts + i * 900
        date = (datetime.fromtimestamp(at, TZ) + timedelta(days=1)).date()
        rows.append(
            {
                "observed": at,
                "meters": {"heat": i, "power": i * 0.25, "starts": i},
                "running": True,
                "cold": False,
                "readings": {"pv": 1000, "heater": 100},
                "tomorrow": {"date": str(date), "heat": 50, "power": 12.5, "cop": 4, "pv": 22},
            }
        )
    scores = s.scorecards(rows, rows[-1]["observed"], TZ)
    assert scores[0]["power"]["actual"] == 23 and scores[0]["cop"]["error"] == 0
    assert scores[0]["pv"]["actual"] == 23
    fit = s.calibration(scores)
    assert fit["heat"]["factor"] == 1.2
    assert s.adjusted([rows[0]["tomorrow"]], fit)[0]["heat"] == 60
    assert s.calibration(scores[:2])["power"]["factor"] == 1
    assert "heat" not in s.scorecards(rows[:100] + rows[160:], rows[-1]["observed"], TZ)[0]
    assert not s.scorecards([{**r, "imported": True} for r in rows], rows[-1]["observed"], TZ)
    assert set(
        s.insights({**rows[-1], "future_cold": True, "dhw": True, "cold": True, "reason": "limit"}, rows, [])
    ) == {"cycling", "heater", "colder", "water", "comfort", "limit"}


def test_building_and_energy():
    ts = ITEM["observed"]
    rows = [
        {
            "observed": ts - i * 900,
            "mode": 0,
            "indoor": 20 + i * 0.05,
            "outdoor": 3,
            "readings": {"wind": 6, "sun": 220, "house": 600},
        }
        for i in reversed(range(193))
    ]
    model = s.building(rows, ts)
    assert model["cool"]["rate"] == -0.2 and model["wind"]["rate"] < 0 and model["shade"]["rate"] is None
    solar = [(datetime.fromtimestamp(ts, UTC) + timedelta(hours=i), 1) for i in range(1, 25)]
    a = s.energy(
        {**ITEM, "cooling": -0.2, "indoor": 21, "target": 21, "readings": {**R, "soc": 20}}, CFG, rows, TZ, solar
    )
    assert a["margin"] == 2.5 and a["future"] == 8 and a["reserve"] == 36 and a["store"] == 1.6


async def test_live_sandbox():
    h = MagicMock()
    h.config.time_zone = "UTC"
    h.services.async_call = AsyncMock()
    now = datetime.now(UTC)
    c = NS(
        data={"evu_lock": 1, "power_limit_hp": -1, "hp_operating_mode": 1, "compressor_status_1": 1},
        last_update_success=True,
        poll_statistics=NS(last_success=now),
    )
    rt = NS(coordinator=c, energy_statistics=NS(heating_electrical_kwh=42))
    e = NS(entry_id="test", options={"optimizer_sources": {"weather": "weather.test"}}, runtime_data=rt)
    opt = o.Optimizer(h, e)
    opt.sg = "Yellow"
    assert "trial" not in opt.current(R)
    e.options["optimizer_mode"] = "simulate"
    opt = o.Optimizer(h, e)
    opt.sg = "Yellow"
    assert opt.current(R)["trial"]["action"] == "water"
    c.data["power_limit_hp"] = 2
    assert opt.current(R)["trial"]["action"] == "wait"
    e.options["optimizer_mode"] = "automatic"
    assert "trial" not in opt.current(R)
    msg = {"insights": ["limit"], "observed": ITEM["observed"]}
    await opt.notify(msg)
    h.services.async_call.assert_not_called()
    opt.settings["alerts"] = True
    await opt.notify(msg)
    await opt.notify(msg)
    assert h.services.async_call.await_count == 1 and h.services.async_call.await_args.args[:2] == (
        "persistent_notification",
        "create",
    )
