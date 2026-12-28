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


def test_building_only_uses_cold_idle_pairs_with_plausible_readings():
    """Cooldown observations need an idle pair, numeric rooms, a small drift
    and a gap above 5 K; the quarter hour right after heating counts as lag."""
    now = ITEM["observed"]
    t = now - 7200

    def row(at, **extra):
        base = {"observed": at, "mode": 0, "indoor": 21.0, "outdoor": 3.0, "readings": {}}
        base.update(extra)
        return base

    heated = [row(t, mode=1), row(t + 900, mode=1), row(t + 1800), row(t + 2700, indoor=20.8)]
    model = s.building(heated, now)
    # The idle pair 15 minutes after the last heated sample is lag, not cooldown.
    assert model["lag"]["n"] == 1
    assert model["cool"]["n"] == 0
    assert model["wind"]["n"] == 0 and model["calm"]["n"] == 0

    # Sub-sample windows never measure a rate.
    assert s.building([row(t), row(t + 300)], now)["cool"]["n"] == 0
    # Unreadable room readings are skipped, not treated as 0 °C.
    assert s.building([row(t), row(t + 900, indoor="cold")], now)["cool"]["n"] == 0
    # A jump beyond 1 K is a setpoint change or a sensor glitch, not a rate.
    assert s.building([row(t), row(t + 900, indoor=23.0)], now)["cool"]["n"] == 0
    # Below 5 K indoor-outdoor difference the house loses no measurable heat.
    assert s.building([row(t, indoor=20.0, outdoor=18.0), row(t + 900)], now)["cool"]["n"] == 0


def test_review_skips_rows_without_a_completed_trial():
    assert s.review([{"observed": 1, "trial": {}}, {"observed": 1000}], []) == {
        "checked": 0,
        "available": 0,
        "recent": [],
    }


def test_insights_flags_a_power_draw_above_similar_days():
    """Yesterday drew clearly more power than equally warm, equally long days."""
    now = ITEM["observed"]
    rows = []
    heat = power = 0.0
    for at in range(now - 8 * 86400, now + 1, 900):
        rate = 2.0 if at > now - 86400 else 1.0
        heat += 1.0 * 0.25
        power += rate * 0.25
        rows.append({"observed": at, "meters": {"heat": heat, "power": power}})
    assert s.insights({"observed": now}, rows, []) == ["high_power"]


def test_load_profile_only_uses_the_recent_fortnight():
    """Samples older than 14 days are history, not today's load profile."""
    now = ITEM["observed"]  # fixed timestamp; the recent samples sit in one Berlin hour
    recent = now - 3600
    old = now - 15 * 86400

    def house(at, watt):
        return {"observed": at, "readings": {"house": watt}}

    profile = s.load_profile(
        [
            house(old, 5000),
            house(old + 900, 5000),
            house(old + 1800, 5000),
            house(old + 2700, 5000),
            house(recent, 300),
            house(recent + 900, 400),
            house(recent + 1800, 500),
            house(recent + 2700, 600),
        ],
        TZ,
        now,
    )
    # Only the recent hour shapes the single bucket: median(300..600) = 450.
    assert list(profile.items()) == [(datetime.fromtimestamp(recent, TZ).hour, 450)]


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
