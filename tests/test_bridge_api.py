"""Verify the IDM bridge API is scoped and can be revoked."""

import asyncio
import json
import logging
import time
from datetime import UTC, datetime, timedelta
from secrets import token_urlsafe
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiohttp import web
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.http import KEY_HASS
from multidict import CIMultiDict

from custom_components.idm_heatpump.bridge_api import (
    BRIDGE_KEY_HEADER,
    CONF_BRIDGE_KEY_HASH,
    BridgeLimit,
    IdmBridgeForecastView,
    IdmBridgeLimitView,
    IdmBridgePowerView,
    IdmBridgePricesView,
    bridge_key_hash,
    bridge_target,
    tls_context,
)
from custom_components.idm_heatpump.config_flow import IdmHeatpumpOptionsFlow
from custom_components.idm_heatpump.const import CONF_DYNAMIC_PRICE_ENTITY, DOMAIN


@pytest.mark.asyncio
async def test_bridge_read_requires_current_key_and_fresh_power():
    key = token_urlsafe(32)
    coordinator = SimpleNamespace(
        last_update_success=True,
        poll_statistics=SimpleNamespace(last_success=datetime.now(UTC)),
        data={"power_consumption_hp": 4.09},
    )
    entry = SimpleNamespace(
        domain=DOMAIN,
        options={CONF_BRIDGE_KEY_HASH: bridge_key_hash(key)},
        state=ConfigEntryState.LOADED,
        runtime_data=SimpleNamespace(coordinator=coordinator),
    )
    hass = MagicMock()
    hass.config_entries.async_get_entry.return_value = entry
    request = SimpleNamespace(app={KEY_HASS: hass}, headers={BRIDGE_KEY_HEADER: key}, secure=True, remote="192.0.2.4")
    view = IdmBridgePowerView()
    request.secure = False
    with pytest.raises(web.HTTPForbidden):
        await view.get(request, "entry")
    request.secure = True
    entry.options["bridge_diagnostics"] = True
    request.headers["X-IDM-Status"] = "test"
    response = await view.get(request, "entry")
    assert response.status == 200
    assert '"electrical_power_w": 4090' in response.text
    assert response.headers["Cache-Control"] == "no-store"
    coordinator.poll_statistics.last_success -= timedelta(seconds=61)
    with pytest.raises(web.HTTPServiceUnavailable):
        await view.get(request, "entry")
    entry.options[CONF_BRIDGE_KEY_HASH] = bridge_key_hash(token_urlsafe(32))
    with pytest.raises(web.HTTPUnauthorized):
        await view.get(request, "entry")
    entry.options.clear()
    with pytest.raises(web.HTTPNotFound):
        await view.get(request, "entry")


@pytest.mark.asyncio
async def test_options_store_only_hash_and_revoke():
    flow = IdmHeatpumpOptionsFlow()
    flow.config_entry = MagicMock()
    flow.config_entry.entry_id = "entry"
    flow.config_entry.options = {"existing": True}
    await flow.async_step_init()
    flow.async_show_form = MagicMock(wraps=flow.async_show_form)
    await flow.async_step_bridge_api()
    key = flow.async_show_form.call_args.kwargs["description_placeholders"]["bridge_key"]
    result = await flow.async_step_bridge_api({"enable": True})
    assert result["data"] == {"existing": True, CONF_BRIDGE_KEY_HASH: bridge_key_hash(key)}
    await flow.async_step_bridge_api()
    result = await flow.async_step_bridge_api({"enable": True, "diagnostics": True})
    assert result["data"][CONF_BRIDGE_KEY_HASH] == bridge_key_hash(key)
    result = await flow.async_step_bridge_api({"enable": True, "replace_key": True})
    assert result["data"][CONF_BRIDGE_KEY_HASH] != bridge_key_hash(key)
    result = await flow.async_step_bridge_api({"enable": False})
    assert result["errors"]["enable"] == "use_revoke"
    result = await flow.async_step_revoke({"read": True})
    assert result["data"] == {"existing": True}


@pytest.mark.asyncio
async def test_bridge_prices_use_only_configured_tariff_and_normalize_cents():
    key = token_urlsafe(32)
    now = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    entry = SimpleNamespace(
        domain=DOMAIN,
        state=ConfigEntryState.LOADED,
        options={CONF_BRIDGE_KEY_HASH: bridge_key_hash(key), CONF_DYNAMIC_PRICE_ENTITY: "sensor.idm_tariff"},
    )
    hass = MagicMock()
    hass.config_entries.async_get_entry.return_value = entry
    hass.states.get.return_value = SimpleNamespace(
        state="-10",
        last_updated=now,
        attributes={
            "unit_of_measurement": "ct/kWh",
            "prices": [
                {"start": (now + timedelta(hours=1)).isoformat(), "price": 25},
                {
                    "start": (now + timedelta(hours=2)).isoformat(),
                    "end": (now + timedelta(hours=2, minutes=15)).isoformat(),
                    "price": 1,
                },
            ],
        },
    )
    request = SimpleNamespace(app={KEY_HASS: hass}, headers={}, secure=True)
    view = IdmBridgePricesView()
    with pytest.raises(web.HTTPUnauthorized):
        await view.get(request, "entry")
    hass.states.get.assert_not_called()
    request.headers[BRIDGE_KEY_HEADER] = key
    data = json.loads((await view.get(request, "entry")).text)
    assert data["unit"] == "EUR/kWh"
    assert data["current_price"] == pytest.approx(-0.1)
    assert [slot["price"] for slot in data["hourly_prices"]] == [0.25]
    hass.states.get.assert_called_once_with("sensor.idm_tariff")

    hass.states.get.return_value.attributes["unit_of_measurement"] = "USD/kWh"
    with pytest.raises(web.HTTPServiceUnavailable):
        await view.get(request, "entry")


@pytest.mark.asyncio
async def test_control_options_independent_rotation():
    flow = IdmHeatpumpOptionsFlow()
    flow.config_entry = MagicMock()
    flow.config_entry.entry_id = "entry"
    old = bridge_key_hash(token_urlsafe(32))
    flow.config_entry.options = {CONF_BRIDGE_KEY_HASH: old}
    await flow.async_step_init()
    await flow.async_step_bridge_control()
    key = flow._control_key
    invalid = await flow.async_step_bridge_control({"enable": True, "client_ip": "invalid"})
    assert invalid["errors"]
    invalid = await flow.async_step_bridge_control({"enable": True, "client_ip": "0.0.0.0"})
    assert invalid["errors"]
    result = await flow.async_step_bridge_control({"enable": True, "client_ip": "192.0.2.8", "limit_w": 4200})
    assert result["data"] == {
        CONF_BRIDGE_KEY_HASH: old,
        "bridge_control_ip": "192.0.2.8",
        "bridge_limit_w": 4200,
        "bridge_control_hash": bridge_key_hash(key),
        "bridge_control_target": bridge_target(flow.config_entry),
    }
    await flow.async_step_bridge_control()
    assert flow._control_key != key
    result = await flow.async_step_bridge_control({"enable": True, "client_ip": "192.0.2.8", "limit_w": 4100})
    assert result["data"]["bridge_control_hash"] == bridge_key_hash(key)
    result = await flow.async_step_bridge_control({"enable": False})
    assert result["errors"]["enable"] == "use_revoke"
    result = await flow.async_step_revoke({"control": True})
    assert result["data"] == {CONF_BRIDGE_KEY_HASH: old}


@pytest.fixture
def limit_lab():
    device = SimpleNamespace(value=-1.0, writes=[], restoring=[])

    async def read(reg):
        assert reg.address == 4108
        return device.value

    async def write(reg, value, *, confirm, restoring=False):
        assert reg.address == 4108 and not confirm
        device.value = value
        device.writes.append(value)
        device.restoring.append(restoring)

    reg = SimpleNamespace(address=4108, unit="kW", writable=True)
    coordinator = SimpleNamespace(
        power_limit_lock=asyncio.Lock(),
        client=SimpleNamespace(read_register=read),
        get_register=lambda name: reg if name == "power_limit_hp" else None,
        async_write_locked=write,
        update_interval=10,
        write_protection=False,
    )
    read_key, control_key = token_urlsafe(32), token_urlsafe(32)
    options = {
        CONF_BRIDGE_KEY_HASH: bridge_key_hash(read_key),
        "bridge_control_hash": bridge_key_hash(control_key),
        "bridge_control_ip": "192.0.2.8",
        "bridge_limit_w": 4200,
    }
    entry = SimpleNamespace(
        options=options,
        entry_id="entry",
        data={},
        domain=DOMAIN,
        state=ConfigEntryState.LOADED,
        runtime_data=SimpleNamespace(coordinator=coordinator),
    )
    hass = MagicMock()
    hass.config_entries.async_get_entry.return_value = entry
    manager = BridgeLimit(hass, entry)
    entry.runtime_data.bridge_limit = manager
    options["bridge_control_target"] = manager.target
    transport = MagicMock()
    transport.get_extra_info.side_effect = {"ssl_object": object(), "peername": ("192.0.2.8", 1234)}.get
    req = SimpleNamespace(
        app={KEY_HASS: hass},
        headers=CIMultiDict({"X-IDM-Control-Key": control_key}),
        secure=True,
        transport=transport,
        query_string="",
        can_read_body=False,
    )
    return SimpleNamespace(
        req=req, manager=manager, entry=entry, device=device, view=IdmBridgeLimitView(), read_key=read_key
    )


async def issue(lab, value):
    reply = await lab.view.get(lab.req, "entry")
    lab.req.headers["X-IDM-Nonce"] = json.loads(reply.text)["nonce"]
    lab.req.headers["X-IDM-Limit-W"] = value
    return await lab.view.post(lab.req, "entry")


@pytest.mark.asyncio
async def test_control_authentication(limit_lab):
    lab = limit_lab
    req = lab.req
    opts = lab.entry.options
    key = req.headers.pop("X-IDM-Control-Key")
    req.headers[BRIDGE_KEY_HEADER] = lab.read_key
    with pytest.raises(web.HTTPUnauthorized):
        await lab.view.get(req, "entry")
    req.headers["X-IDM-Control-Key"] = lab.read_key
    with pytest.raises(web.HTTPUnauthorized):
        await lab.view.get(req, "entry")
    req.headers["X-IDM-Control-Key"] = key
    req.secure = False
    with pytest.raises(web.HTTPForbidden):
        await lab.view.get(req, "entry")
    req.secure = True
    for header in ("Origin", "X-Forwarded-For", "Forwarded"):
        req.headers[header] = "test"
        with pytest.raises(web.HTTPForbidden):
            await lab.view.get(req, "entry")
        del req.headers[header]
    opts["bridge_control_ip"] = "192.0.2.9"
    with pytest.raises(web.HTTPForbidden):
        await lab.view.get(req, "entry")
    opts["bridge_control_ip"] = "192.0.2.8"
    req.headers.add("X-IDM-Control-Key", key)
    with pytest.raises(web.HTTPUnauthorized):
        await lab.view.get(req, "entry")
    req.headers["X-IDM-Control-Key"] = key
    await lab.view.get(req, "entry")
    lab.entry.data["host"] = "changed"
    with pytest.raises(web.HTTPServiceUnavailable):
        await lab.view.get(req, "entry")
    lab.entry.data.clear()
    opts.pop("bridge_control_hash")
    with pytest.raises(web.HTTPNotFound):
        await lab.view.post(req, "entry")
    assert not lab.device.writes


@pytest.mark.asyncio
async def test_limit_replay_renew_release(limit_lab):
    lab = limit_lab
    for value in ("0", "-1", "4201", "NaN", "4.2", "4108", "4200.0"):
        with pytest.raises(web.HTTPBadRequest):
            await issue(lab, value)
    with pytest.raises(web.HTTPBadRequest):
        await lab.view.post(
            SimpleNamespace(
                **{**vars(lab.req), "headers": CIMultiDict({"X-IDM-Control-Key": lab.req.headers["X-IDM-Control-Key"]})}
            ),
            "entry",
        )
    assert not lab.device.writes
    assert (await issue(lab, "4200")).status == 200
    with pytest.raises(web.HTTPConflict):
        await lab.view.post(lab.req, "entry")
    await issue(lab, "4200")
    assert lab.device.writes == [4.2]
    await issue(lab, "release")
    assert lab.device.writes == [4.2, -1]
    assert lab.manager.expected is None and lab.manager.timer is None
    await issue(lab, "release")
    assert len(lab.device.writes) == 2


@pytest.mark.asyncio
async def test_limit_manual_override_and_timeout(limit_lab):
    lab = limit_lab
    lab.device.value = 2.5
    with pytest.raises(web.HTTPConflict):
        await issue(lab, "4200")
    lab.device.value = -1
    await issue(lab, "4200")
    lab.device.value = 2.3
    assert await lab.manager.stop()
    assert lab.device.writes == [4.2] and lab.device.value == 2.3
    with pytest.raises(web.HTTPServiceUnavailable):
        await issue(lab, "4200")


@pytest.mark.asyncio
async def test_limit_recovery_and_retry(limit_lab):
    lab = limit_lab
    await issue(lab, "4200")
    lab.manager.timer.cancel()
    fresh = BridgeLimit(lab.manager.hass, lab.entry)
    fresh.store = lab.manager.store
    lab.device.value = None
    await fresh.start()
    assert fresh.expected == 4200 and fresh.timer
    assert not await fresh.stop()
    lab.device.value = 4.2
    fresh.timer.cancel()
    fresh.timer = None
    await fresh.expire()
    assert lab.device.writes == [4.2, -1]
    assert not await fresh.store.async_load()


@pytest.mark.asyncio
async def test_control_reads_back_and_expires(limit_lab):
    lab = limit_lab
    c = lab.manager.coordinator
    async with c.power_limit_lock:
        with pytest.raises(web.HTTPConflict):
            await issue(lab, "4200")
    c.client.read_register = AsyncMock(side_effect=[-1.0, -1.0, 3.8, 4.2, -1.0])
    with pytest.raises(web.HTTPServiceUnavailable):
        await issue(lab, "4200")
    assert lab.manager.expected == 4200
    lab.manager.timer.cancel()
    lab.manager.hass.async_create_task = asyncio.create_task
    lab.manager._fire()
    await asyncio.sleep(0)
    assert lab.device.writes == [4.2, -1]
    assert lab.manager.expected is None


@pytest.mark.asyncio
async def test_expired_control_challenge_and_failed_release(limit_lab):
    lab = limit_lab
    await issue(lab, "4200")
    result = await lab.view.get(lab.req, "entry")
    lab.req.headers["X-IDM-Nonce"] = json.loads(result.text)["nonce"]
    lab.manager.until = 0
    with pytest.raises(web.HTTPConflict):
        await lab.view.post(lab.req, "entry")
    lab.device.value = None
    with pytest.raises(web.HTTPServiceUnavailable):
        await issue(lab, "release")
    assert lab.manager.timer.when() - asyncio.get_running_loop().time() <= 15
    lab.device.value = 4.2
    assert await lab.manager.stop()
    assert lab.device.writes == [4.2, -1]


@pytest.mark.asyncio
async def test_release_retry_cannot_be_cancelled_by_renewal(limit_lab):
    lab = limit_lab
    await issue(lab, "4200")
    lab.device.value = None
    with pytest.raises(web.HTTPServiceUnavailable):
        await issue(lab, "release")
    timer = lab.manager.timer
    lab.device.value = 4.2
    with pytest.raises(web.HTTPConflict):
        await issue(lab, "4200")
    assert lab.manager.timer is timer
    response = await lab.view.get(lab.req, "entry")
    status = json.loads(response.text)
    assert status["release_pending"] and status["owned_limit_w"] == 4200
    await issue(lab, "release")
    assert lab.device.writes == [4.2, -1]


@pytest.mark.asyncio
async def test_control_revoked_during_renewal_read(limit_lab):
    lab = limit_lab
    await issue(lab, "4200")
    timer = lab.manager.timer

    async def revoke(reg):
        lab.entry.options.pop("bridge_control_hash")
        return 4.2

    c = lab.manager.coordinator
    c.client.read_register = revoke
    with pytest.raises(web.HTTPForbidden):
        await issue(lab, "4200")
    assert lab.manager.timer is timer
    c.client.read_register = AsyncMock(side_effect=[4.2, -1.0])
    assert await lab.manager.stop()


@pytest.mark.asyncio
async def test_manual_limit_during_persistence_wins(limit_lab):
    lab = limit_lab
    lab.manager.coordinator.client.read_register = AsyncMock(side_effect=[-1.0, 2.1])
    with pytest.raises(web.HTTPConflict):
        await issue(lab, "4200")
    assert not lab.device.writes
    assert not await lab.manager.store.async_load()


@pytest.mark.asyncio
async def test_manual_writes_cannot_replace_bridge_ownership(limit_lab):
    from custom_components.idm_heatpump.coordinator import IdmCoordinator

    lab = limit_lab
    await issue(lab, "4200")
    c = lab.manager.coordinator
    c.config_entry = lab.entry
    from custom_components.idm_heatpump.manual_writes import ManualWrites

    # Exercise the real serialization and reserved-address checks.
    c.manual_writes = ManualWrites(c)
    c._async_write_checked = IdmCoordinator._async_write_checked.__get__(c)
    c._refuse_write = lambda restoring: None
    c.async_write_locked = AsyncMock()
    from homeassistant.exceptions import HomeAssistantError
    from idm_heatpump import DataType, RegisterDef

    for address in (4108, 4109, 4107, 90, 89, 1097, 1098):
        reg = RegisterDef(address=address, datatype=DataType.FLOAT, name=f"manual_{address}", writable=True)
        with pytest.raises(HomeAssistantError):
            await IdmCoordinator.async_write_register(c, reg, -1, allow_custom_register=True)
    with pytest.raises(HomeAssistantError):
        await IdmCoordinator.async_write_register(c, c.get_register("power_limit_hp"), 4.2)
    c.async_write_locked.assert_not_awaited()
    assert lab.manager.expected == 4200 and lab.device.writes == [4.2]
    await lab.manager.stop()


@pytest.mark.asyncio
async def test_scoped_automatic_lease(limit_lab):
    from custom_components.idm_heatpump.optimizer import Optimizer

    lab = limit_lab
    observer = Optimizer(lab.manager.hass, lab.entry)
    lab.entry.runtime_data.optimizer = observer
    h = lab.req.headers
    h["X-IDM-Lease"] = "a" * 32
    with pytest.raises(web.HTTPBadRequest):
        await issue(lab, "4200")
    h["X-IDM-Operation"] = "renew"
    with pytest.raises(web.HTTPConflict):
        await issue(lab, "4200")
    h["X-IDM-Operation"] = "acquire"
    assert json.loads((await issue(lab, "4200")).text)["operation"] == "acquire"
    with pytest.raises(web.HTTPConflict):
        await issue(lab, "4200")
    h["X-IDM-Operation"] = "renew"
    await issue(lab, "4200")
    h["X-IDM-Lease"] = "b" * 32
    with pytest.raises(web.HTTPConflict):
        await issue(lab, "4200")
    h["X-IDM-Operation"] = "release"
    with pytest.raises(web.HTTPConflict):
        await issue(lab, "release")
    h["X-IDM-Lease"] = "a" * 32
    await issue(lab, "release")
    assert lab.device.writes == [4.2, -1.0]
    assert [(e["kind"], e["before"], e["after"]) for e in observer.events] == [
        ("limit", None, 4200),
        ("release", 4200, None),
    ]
    h["X-IDM-Operation"] = "renew"
    with pytest.raises(web.HTTPConflict):
        await issue(lab, "4200")
    assert lab.device.value == -1.0


@pytest.mark.asyncio
async def test_manual_release_cannot_override_automatic_lease(limit_lab):
    lab = limit_lab
    h = lab.req.headers
    h["X-IDM-Lease"] = "a" * 32
    h["X-IDM-Operation"] = "acquire"
    await issue(lab, "4200")
    del h["X-IDM-Lease"]
    del h["X-IDM-Operation"]
    with pytest.raises(web.HTTPConflict):
        await issue(lab, "4200")
    with pytest.raises(web.HTTPConflict):
        await issue(lab, "release")
    assert lab.manager.owner == "a" * 32
    assert await lab.manager.stop()
    fresh = BridgeLimit(lab.manager.hass, lab.entry)
    fresh.store = lab.manager.store
    await fresh.start()
    assert fresh.expected == 4200 and fresh.timer and fresh.releasing
    assert lab.device.writes == [4.2]
    fresh.timer.cancel()
    fresh.timer = None
    fresh.protected_until = 0
    await fresh.expire()
    assert lab.device.writes == [4.2, -1]


@pytest.mark.asyncio
async def test_write_protection_refuses_a_new_limit_but_releases_the_lease(limit_lab):
    """With the plant write protection on, control writes are refused before
    any state changes and the release of an owned limit still reaches 4108."""
    lab = limit_lab
    lab.manager.coordinator.write_protection = True

    with pytest.raises(web.HTTPForbidden):
        await issue(lab, "4200")
    assert lab.device.writes == []
    assert lab.manager.expected is None

    # An owned limit (leased before the option was switched on) can still be
    # ended; its release is a restoration write.
    lab.manager.expected = 4200
    lab.manager.releasing = True
    lab.device.value = 4.2
    assert (await issue(lab, "release")).status == 200
    assert lab.device.writes == [-1.0]
    assert lab.device.restoring == [True]


@pytest.mark.asyncio
async def test_write_protection_recovery_starts_without_the_control_listener(limit_lab):
    """Recovery releases a saved lease under write protection; no new control."""
    lab = limit_lab
    await issue(lab, "4200")
    lab.manager.timer.cancel()
    fresh = BridgeLimit(lab.manager.hass, lab.entry)
    fresh.store = lab.manager.store
    fresh.coordinator.write_protection = True
    lab.device.value = None
    await fresh.start(control=False)
    assert fresh.expected == 4200 and fresh.timer
    fresh.timer.cancel()
    fresh.timer = None
    lab.device.value = 4.2
    await fresh.expire()
    assert lab.device.writes == [4.2, -1]
    assert lab.device.restoring == [False, True]


async def test_partial_setup_stops_listener(limit_lab):
    from custom_components.idm_heatpump import _async_teardown_partial_setup

    limit_lab.manager.runner = runner = AsyncMock()
    await _async_teardown_partial_setup(limit_lab.manager.hass, limit_lab.entry)
    runner.cleanup.assert_awaited_once()
    assert limit_lab.manager.closed and limit_lab.manager.runner is None


@pytest.mark.asyncio
async def test_unknown_or_foreign_entry_is_not_found():
    hass = MagicMock()
    hass.config_entries.async_get_entry.return_value = None
    request = SimpleNamespace(app={KEY_HASS: hass}, headers={}, secure=True)
    with pytest.raises(web.HTTPNotFound):
        await IdmBridgePowerView().get(request, "missing")
    hass.config_entries.async_get_entry.return_value = SimpleNamespace(domain="other_domain")
    with pytest.raises(web.HTTPNotFound):
        await IdmBridgePowerView().get(request, "entry")


@pytest.mark.asyncio
async def test_read_key_refuses_bogus_peer_addresses():
    key = token_urlsafe(32)
    coordinator = SimpleNamespace(
        last_update_success=True,
        poll_statistics=SimpleNamespace(last_success=datetime.now(UTC)),
        data={"power_consumption_hp": 4.09},
    )
    entry = SimpleNamespace(
        domain=DOMAIN,
        options={CONF_BRIDGE_KEY_HASH: bridge_key_hash(key)},
        state=ConfigEntryState.LOADED,
        runtime_data=SimpleNamespace(coordinator=coordinator),
    )
    hass = MagicMock()
    hass.config_entries.async_get_entry.return_value = entry
    transport = MagicMock()
    request = SimpleNamespace(
        app={KEY_HASS: hass},
        headers={BRIDGE_KEY_HEADER: key},
        secure=False,
        remote="127.0.0.1",
        transport=transport,
    )
    view = IdmBridgePowerView()
    transport.get_extra_info.return_value = ("not-an-address", 1234)
    with pytest.raises(web.HTTPForbidden):
        await view.get(request, "entry")
    transport.get_extra_info.return_value = ("127.0.0.1", 1234)
    request.remote = "not-an-address"
    with pytest.raises(web.HTTPForbidden):
        await view.get(request, "entry")
    request.remote = "127.0.0.1"
    assert (await view.get(request, "entry")).status == 200


@pytest.mark.asyncio
async def test_control_view_refuses_unloaded_entry(limit_lab):
    lab = limit_lab
    lab.entry.state = ConfigEntryState.SETUP_RETRY
    with pytest.raises(web.HTTPServiceUnavailable):
        await lab.view.get(lab.req, "entry")
    lab.entry.state = ConfigEntryState.LOADED
    assert (await lab.view.get(lab.req, "entry")).status == 200


@pytest.mark.asyncio
async def test_forecast_without_limit_manager_is_unavailable():
    key = token_urlsafe(32)
    entry = SimpleNamespace(
        domain=DOMAIN,
        state=ConfigEntryState.LOADED,
        options={CONF_BRIDGE_KEY_HASH: bridge_key_hash(key), "bridge_forecast": {"weather": "weather.home"}},
        runtime_data=SimpleNamespace(bridge_limit=None),
    )
    hass = MagicMock()
    hass.config_entries.async_get_entry.return_value = entry
    request = SimpleNamespace(app={KEY_HASS: hass}, headers={BRIDGE_KEY_HEADER: key}, secure=True)
    with pytest.raises(web.HTTPServiceUnavailable):
        await IdmBridgeForecastView().get(request, "entry")


@pytest.mark.asyncio
async def test_forecast_refuses_sources_changed_during_read(limit_lab, monkeypatch):
    from custom_components.idm_heatpump import bridge_api

    lab = limit_lab
    lab.req.headers[BRIDGE_KEY_HEADER] = lab.read_key
    lab.entry.options["bridge_forecast"] = {"weather": "weather.home"}

    async def mutating_read(hass, sources):
        lab.entry.options["bridge_forecast"] = {k: v for k, v in sources.items() if k != "weather"}
        return ([], {})

    monkeypatch.setattr(bridge_api, "read_inputs", mutating_read)
    with pytest.raises(web.HTTPForbidden):
        await IdmBridgeForecastView().get(lab.req, "entry")
    assert lab.manager.forecast_next > time.monotonic()


@pytest.mark.asyncio
async def test_power_view_feeds_diagnostics_status_sample(limit_lab):
    lab = limit_lab
    now = int(time.time())
    lab.entry.options["bridge_diagnostics"] = True
    coordinator = lab.manager.coordinator
    coordinator.last_update_success = True
    coordinator.poll_statistics = SimpleNamespace(last_success=datetime.now(UTC))
    coordinator.data = {"power_consumption_hp": 4.09}
    lab.req.headers[BRIDGE_KEY_HEADER] = lab.read_key
    lab.req.headers["X-IDM-Status"] = json.dumps(
        {"at": now, "beat": now - 1, "state": "limited", "watts": 3100, "comparison": "within"}
    )
    response = await IdmBridgePowerView().get(lab.req, "entry")
    assert response.status == 200
    assert lab.manager.sample["watts"] == 3100 and lab.manager.sample["state"] == "limited"


@pytest.mark.asyncio
async def test_power_view_refuses_stale_or_invalid_readings(limit_lab):
    lab = limit_lab
    coordinator = lab.manager.coordinator
    coordinator.last_update_success = True
    coordinator.poll_statistics = SimpleNamespace(last_success=datetime.now(UTC))
    coordinator.data = {"power_consumption_hp": float("nan")}
    lab.req.headers[BRIDGE_KEY_HEADER] = lab.read_key
    view = IdmBridgePowerView()
    with pytest.raises(web.HTTPServiceUnavailable):
        await view.get(lab.req, "entry")
    coordinator.data["power_consumption_hp"] = True
    with pytest.raises(web.HTTPServiceUnavailable):
        await view.get(lab.req, "entry")
    coordinator.data["power_consumption_hp"] = 4.09
    assert (await view.get(lab.req, "entry")).status == 200


@pytest.mark.asyncio
async def test_prices_refuse_missing_and_unusable_tariff_states():
    key = token_urlsafe(32)
    entry = SimpleNamespace(
        domain=DOMAIN,
        state=ConfigEntryState.LOADED,
        options={CONF_BRIDGE_KEY_HASH: bridge_key_hash(key), CONF_DYNAMIC_PRICE_ENTITY: "sensor.idm_tariff"},
    )
    hass = MagicMock()
    hass.config_entries.async_get_entry.return_value = entry
    hass.states.get.return_value = None
    request = SimpleNamespace(app={KEY_HASS: hass}, headers={BRIDGE_KEY_HEADER: key}, secure=True)
    view = IdmBridgePricesView()
    with pytest.raises(web.HTTPServiceUnavailable):
        await view.get(request, "entry")
    hass.states.get.assert_called_once_with("sensor.idm_tariff")
    hass.states.get.return_value = SimpleNamespace(
        state="unavailable", last_updated=datetime.now(UTC), attributes={"unit_of_measurement": "EUR/kWh"}
    )
    with pytest.raises(web.HTTPServiceUnavailable) as unavailable:
        await view.get(request, "entry")
    assert unavailable.value.__suppress_context__
    hass.states.get.return_value.state = "nan"
    with pytest.raises(web.HTTPServiceUnavailable):
        await view.get(request, "entry")
    del entry.options[CONF_DYNAMIC_PRICE_ENTITY]
    hass.states.get.reset_mock()
    with pytest.raises(web.HTTPServiceUnavailable):
        await view.get(request, "entry")
    hass.states.get.assert_not_called()


@pytest.mark.asyncio
async def test_status_sample_rejects_bad_comparison_and_watts(limit_lab):
    lab = limit_lab
    now = int(time.time())
    row = {"at": now, "beat": now - 2, "state": "limited", "watts": 3100}
    lab.manager.receive(json.dumps({**row, "comparison": "within"}))
    assert lab.manager.sample == {
        "at": now,
        "beat": now - 2,
        "state": "limited",
        "watts": 3100,
        "comparison": "within",
    }
    lab.manager.receive(json.dumps({**row, "comparison": "tampered"}))
    lab.manager.receive(json.dumps({**row, "comparison": "within", "watts": "3100"}))
    lab.manager.receive(json.dumps({**row, "comparison": "within", "watts": -5}))
    assert lab.manager.sample["watts"] == 3100 and lab.manager.sample["comparison"] == "within"


@pytest.mark.asyncio
async def test_tls_listener_failure_closes_manager_and_reports(limit_lab, tmp_path):
    lab = limit_lab
    lab.manager.hass.config.path.return_value = str(tmp_path)
    executor = AsyncMock(side_effect=OSError(13, "no certificates"))
    lab.manager.hass.async_add_executor_job = executor
    lab.entry.options["bridge_tls_port"] = 8443
    await lab.manager.start()
    assert lab.manager.closed and lab.manager.runner is None
    assert executor.await_args.args[0] is tls_context
    tls_issues = [c for c in ir.async_create_issue.call_args_list if c.kwargs.get("translation_key") == "bridge_tls"]
    assert tls_issues and tls_issues[-1].args[2] == "bridge_tls_entry"
    assert not await lab.manager.store.async_load()


@pytest.mark.asyncio
async def test_recovery_record_that_does_not_match_is_refused(limit_lab, caplog):
    lab = limit_lab
    for record in (
        {"watts": 4200, "target": "another-plant"},
        {"watts": 900, "target": lab.manager.target},
        {"watts": None, "target": lab.manager.target},
    ):
        fresh = BridgeLimit(lab.manager.hass, lab.entry)
        fresh.store = lab.manager.store
        await fresh.store.async_save(dict(record))
        with caplog.at_level(logging.ERROR, logger="custom_components.idm_heatpump.bridge_api"):
            await fresh.start()
        assert fresh.closed and fresh.expected is None
        assert lab.device.writes == []
    assert "does not match installation" in caplog.text
    assert any(c.args[2] == "bridge_release_entry" for c in ir.async_create_issue.call_args_list)


@pytest.mark.asyncio
async def test_expire_without_lease_keeps_the_register_untouched(limit_lab):
    lab = limit_lab
    fresh = BridgeLimit(lab.manager.hass, lab.entry)
    fresh.store = lab.manager.store
    await fresh.expire()
    assert lab.device.writes == []
    await issue(lab, "4200")
    timer = lab.manager.timer
    await lab.manager.expire()
    assert lab.manager.expected == 4200 and lab.manager.timer is timer
    assert len(lab.device.writes) == 1
    lab.manager.timer.cancel()


@pytest.mark.asyncio
async def test_journal_failure_does_not_interrupt_release(limit_lab, caplog):
    from custom_components.idm_heatpump.optimizer import Optimizer

    lab = limit_lab
    observer = Optimizer(lab.manager.hass, lab.entry)
    observer.grid_event = MagicMock(side_effect=RuntimeError("journal closed"))
    lab.entry.runtime_data.optimizer = observer
    await issue(lab, "4200")
    lab.device.value = 2.3
    lab.manager.timer.cancel()
    lab.manager.timer = None
    with caplog.at_level(logging.WARNING, logger="custom_components.idm_heatpump.bridge_api"):
        await lab.manager.expire()
    assert lab.manager.expected is None
    assert lab.manager.command == "external"
    assert len(lab.device.writes) == 1
    assert "Unable to record the grid transition" in caplog.text


@pytest.mark.asyncio
async def test_apply_refuses_when_4108_is_missing(limit_lab):
    lab = limit_lab
    lab.manager.coordinator.get_register = lambda name: None
    with pytest.raises(web.HTTPServiceUnavailable):
        await issue(lab, "4200")
    assert lab.device.writes == []
    assert not await lab.manager.store.async_load()


@pytest.mark.asyncio
async def test_external_register_change_refuses_the_requested_limit(limit_lab):
    lab = limit_lab
    await issue(lab, "4200")
    lab.device.value = 2.3
    with pytest.raises(web.HTTPConflict):
        await issue(lab, "4200")
    assert lab.manager.expected is None
    assert lab.manager.command == "external"
    assert lab.device.writes == [4.2]
    assert not await lab.manager.store.async_load()


@pytest.mark.asyncio
async def test_different_ceiling_cannot_replace_the_leased_one(limit_lab):
    lab = limit_lab
    lab.entry.options["bridge_min_w"] = 2500
    await issue(lab, "4200")
    with pytest.raises(web.HTTPConflict):
        await issue(lab, "3100")
    assert lab.manager.expected == 4200
    assert (await lab.manager.store.async_load())["watts"] == 4200
    assert lab.device.writes == [4.2]
    lab.manager.timer.cancel()


@pytest.mark.asyncio
async def test_lost_lease_timer_fails_the_write_confirmation(limit_lab):
    lab = limit_lab
    manager = lab.manager

    async def forgetful_write(reg, value, *, confirm, restoring=False):
        lab.device.value = value
        lab.device.writes.append(value)
        lab.device.restoring.append(restoring)
        if manager.timer:
            manager.timer.cancel()
        manager.timer = None

    manager.coordinator.async_write_locked = forgetful_write
    manager.coordinator.client.read_register = AsyncMock(side_effect=[-1.0, -1.0, 4.2])
    with pytest.raises(web.HTTPServiceUnavailable):
        await issue(lab, "4200")
    assert manager.expected == 4200 and manager.releasing
    assert (await manager.store.async_load())["watts"] == 4200
    assert lab.device.writes == [4.2]


@pytest.mark.asyncio
async def test_control_revoked_after_write_schedules_the_release(limit_lab):
    lab = limit_lab
    reads = iter([-1.0, -1.0])

    async def sequenced_read(reg):
        if (value := next(reads, None)) is not None:
            return value
        lab.entry.options.pop("bridge_control_hash")
        return 4.2

    lab.manager.coordinator.client.read_register = sequenced_read
    with pytest.raises(web.HTTPForbidden):
        await issue(lab, "4200")
    assert "bridge_control_hash" not in lab.entry.options
    assert lab.manager.expected == 4200 and lab.manager.releasing
    assert lab.manager.timer is not None
    assert lab.device.writes == [4.2]
    lab.manager.timer.cancel()


@pytest.mark.asyncio
async def test_controller_failure_is_not_disclosed(limit_lab):
    lab = limit_lab
    lab.manager.coordinator.client.read_register = AsyncMock(side_effect=RuntimeError("controller gone"))
    with pytest.raises(web.HTTPServiceUnavailable) as failure:
        await issue(lab, "4200")
    assert failure.value.__suppress_context__
    assert lab.device.writes == []
    assert not await lab.manager.store.async_load()


@pytest.mark.asyncio
async def test_route_dispatches_to_the_matching_view(limit_lab):
    lab = limit_lab
    base = lab.req
    coordinator = lab.manager.coordinator
    coordinator.last_update_success = True
    coordinator.poll_statistics = SimpleNamespace(last_success=datetime.now(UTC))
    coordinator.data = {"power_consumption_hp": 4.09}
    lab.entry.options[CONF_DYNAMIC_PRICE_ENTITY] = "sensor.idm_tariff"
    lab.manager.hass.states.get.return_value = SimpleNamespace(
        state="10",
        last_updated=datetime.now(UTC),
        attributes={
            "unit_of_measurement": "ct/kWh",
            "prices": [{"start": (datetime.now(UTC) + timedelta(hours=1)).isoformat(), "price": 25}],
        },
    )

    def request(path, method, headers):
        req = SimpleNamespace(**vars(base), path=path, method=method, match_info={"entry_id": "entry"})
        req.headers = CIMultiDict(headers)
        return req

    route = lab.manager.route
    control = {"X-IDM-Control-Key": base.headers["X-IDM-Control-Key"]}
    read = {"X-IDM-Bridge-Key": lab.read_key}
    prefix = "/api/idm_heatpump/bridge/v1/entry"

    with pytest.raises(web.HTTPForbidden):
        await route(request(f"{prefix}/rotate", "POST", control))
    with pytest.raises(web.HTTPBadRequest):
        await route(request(f"{prefix}/limit", "POST", control))
    with pytest.raises(web.HTTPNotFound):
        await route(request(f"{prefix}/forecast", "GET", read))
    power = await route(request(f"{prefix}/power", "GET", read))
    assert "electrical_power_w" in power.text
    prices = await route(request(f"{prefix}/prices", "GET", read))
    assert "current_price" in prices.text
    limit = await route(request(f"{prefix}/limit", "GET", control))
    assert "nonce" in limit.text


async def test_bridge_listener_requires_client_certificate(limit_lab, tmp_path, monkeypatch):
    import ssl

    lab = limit_lab
    ctx = MagicMock()
    factory = MagicMock(return_value=ctx)
    monkeypatch.setattr(ssl, "SSLContext", factory)
    site = MagicMock()
    site.return_value.start = AsyncMock()
    monkeypatch.setattr(web, "TCPSite", site)
    lab.manager.hass.config.path.return_value = str(tmp_path)
    lab.manager.hass.async_add_executor_job = AsyncMock(side_effect=lambda fn, path: fn(path))
    lab.entry.options["bridge_tls_port"] = 8443
    await lab.manager.start()
    try:
        factory.assert_called_once_with(ssl.PROTOCOL_TLS_SERVER)
        assert ctx.minimum_version == ssl.TLSVersion.TLSv1_2
        ctx.load_cert_chain.assert_called_once_with(tmp_path / "server.pem", tmp_path / "server.key")
        ctx.load_verify_locations.assert_called_once_with(cafile=str(tmp_path / "client-ca.pem"))
        assert ctx.verify_mode == ssl.CERT_REQUIRED
        assert lab.manager.runner is not None
        assert site.call_args.kwargs["ssl_context"] is ctx
        site.return_value.start.assert_awaited_once()
    finally:
        if lab.manager.runner is not None:
            await lab.manager.runner.cleanup()
