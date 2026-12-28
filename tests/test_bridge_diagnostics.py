"""Supervised bridge qualification with a fake installation."""

import json
import time

import pytest
from aiohttp import web
from test_bridge_api import issue

pytest_plugins = ("test_bridge_api",)

from custom_components.idm_heatpump.bridge_entities import FIELDS, BridgeRevoke, BridgeSensor
from custom_components.idm_heatpump.config_flow import IdmHeatpumpOptionsFlow
from scripts.idm_technician_report import report


@pytest.mark.asyncio
async def test_range_and_emergency(limit_lab):
    lab = limit_lab
    flow = IdmHeatpumpOptionsFlow()
    flow.config_entry = lab.entry
    await flow.async_step_init()
    await flow.async_step_bridge_api()
    result = await flow.async_step_bridge_api(
        {
            "diagnostics": True,
            "enable": True,
            "standstill": 10,
            "rotation": True,
            "forecast_consent": True,
            "weather": "weather.home",
        }
    )
    assert result["data"]["bridge_diagnostics"]
    await flow.async_step_bridge_control()
    args = {"client_ip": "192.0.2.8", "enable": True, "limit_w": 4200, "min_w": 5000, "tls_port": 8443}
    assert (await flow.async_step_bridge_control(args))["errors"]
    args["min_w"] = 2500
    result = await flow.async_step_bridge_control(args)
    assert result["data"]["bridge_tls_port"] == 8443
    lab.entry.options["bridge_min_w"] = 2500
    with pytest.raises(web.HTTPBadRequest):
        await issue(lab, "2499")
    await issue(lab, "3100")
    m = lab.manager
    now = int(time.time())
    m.receive(json.dumps({"at": now, "beat": now - 2, "state": "limited", "watts": 3100, "comparison": "within"}))
    for bad in ["{", "x" * 513, "null", '{"state":"limited"}']:
        m.receive(bad)
    m.coordinator.data = {"power_consumption_hp": 2.4}
    m.coordinator.last_update_success = True
    values = {k: BridgeSensor(lab.entry, k).native_value for k in FIELDS}
    assert values["actual"] == 2400 and values["owned"] == 3100 and values["link"] == "online"
    from datetime import UTC, datetime
    from types import SimpleNamespace

    lab.entry.options["bridge_standstill"] = 10
    m.coordinator.data["compressor_status_1"] = False
    lab.entry.runtime_data.operation_analysis = SimpleNamespace(
        last_cycle_ended=datetime.now(UTC), current_cycle_started=None
    )
    assert 598 <= BridgeSensor(lab.entry, "restart").native_value <= 600
    await BridgeRevoke(lab.entry).async_press()
    assert m.closed and lab.device.value == -1
    assert "bridge_control_hash" not in m.hass.config_entries.async_update_entry.call_args.kwargs["options"]


@pytest.mark.asyncio
async def test_auth_backoff_and_no_tls_fallback(limit_lab):
    lab = limit_lab
    lab.entry.options["bridge_tls_port"] = 8443
    with pytest.raises(web.HTTPForbidden):
        await lab.view.get(lab.req, "entry")
    lab.entry.options.pop("bridge_tls_port")
    lab.req.headers["X-IDM-Control-Key"] = "bad"
    for _ in range(5):
        with pytest.raises(web.HTTPUnauthorized):
            await lab.view.get(lab.req, "entry")
    with pytest.raises(web.HTTPTooManyRequests):
        await lab.view.get(lab.req, "entry")
    assert lab.device.writes == []


def test_private_report():
    page = "N2_GENERAL_SETTINGS"
    html = report({"readings": {page: {"N2_DISPLAY_TIMEOUT": 5000, "N2_LANGUAGE": "<script>"}}}, {"readings": {}})
    assert "Verify range" in html and "<script>" not in html and "Δ" in html


@pytest.mark.asyncio
async def test_mutual_tls(limit_lab, tmp_path, unused_tcp_port):
    import asyncio
    import shutil
    import ssl
    import subprocess

    from aiohttp import ClientError, ClientSession

    executable = shutil.which("openssl")
    if not executable:
        pytest.skip("OpenSSL required")
    for role in ("server", "client"):
        await asyncio.to_thread(
            subprocess.run,
            [
                executable,
                "req",
                "-newkey",
                "ec",
                "-pkeyopt",
                "ec_paramgen_curve:prime256v1",
                "-nodes",
                "-x509",
                "-days",
                "1",
                "-subj",
                "/CN=localhost",
                "-addext",
                "subjectAltName=IP:127.0.0.1",
                "-keyout",
                role + ".key",
                "-out",
                role + ".pem",
            ],
            check=True,
            cwd=tmp_path,
        )
    shutil.copyfile(tmp_path / "client.pem", tmp_path / "client-ca.pem")
    manager = limit_lab.manager
    manager.hass.async_add_executor_job = asyncio.to_thread
    manager.hass.config.path.return_value = str(tmp_path)
    manager.entry.options.update(bridge_control_ip="127.0.0.1", bridge_tls_port=unused_tcp_port)
    await manager.listen(unused_tcp_port)
    assert manager.runner
    url = f"https://127.0.0.1:{unused_tcp_port}/api/idm_heatpump/bridge/v1/entry/limit"
    try:
        async with ClientSession() as session:
            ctx = ssl.create_default_context(cafile=str(tmp_path / "server.pem"))
            with pytest.raises((ClientError, OSError)):
                await session.get(url, ssl=ctx, headers=limit_lab.req.headers)
            ctx = ssl.create_default_context(cafile=str(tmp_path / "server.pem"))
            ctx.load_cert_chain(tmp_path / "client.pem", tmp_path / "client.key")
            async with session.get(url, ssl=ctx, headers=limit_lab.req.headers) as resp:
                assert resp.status == 200
                assert (await resp.json())["min_limit_w"] == 4200
    finally:
        await manager.stop()


@pytest.mark.asyncio
async def test_scoped_rotation(limit_lab):
    from secrets import token_urlsafe

    from custom_components.idm_heatpump.bridge_api import (
        BRIDGE_KEY_HEADER,
        TLS_ENTRY,
        IdmBridgeRotateView,
        bridge_key_hash,
    )

    lab = limit_lab
    view = IdmBridgeRotateView()
    req = lab.req
    req.remote = "127.0.0.1"
    req.headers["X-IDM-Next-Digest"] = bridge_key_hash(token_urlsafe(32))
    with pytest.raises(web.HTTPForbidden):
        await view.post(req, "entry")
    req.app[TLS_ENTRY] = "entry"
    with pytest.raises(web.HTTPForbidden):
        await view.post(req, "entry")
    lab.entry.options["bridge_rotation"] = True
    lab.manager.hass.config_entries.async_update_entry.side_effect = lambda entry, options: setattr(
        entry, "options", options
    )
    await issue(lab, "4200")
    with pytest.raises(web.HTTPConflict):
        await view.post(req, "entry")
    await issue(lab, "release")
    req.headers["X-IDM-Next-Digest"] = bridge_key_hash(lab.read_key)
    with pytest.raises(web.HTTPBadRequest):
        await view.post(req, "entry")
    new = token_urlsafe(32)
    from custom_components.idm_heatpump import _entry_reload_fingerprint, async_reload_entry

    lab.entry.runtime_data.reload_fingerprint = _entry_reload_fingerprint(lab.entry)
    req.headers["X-IDM-Next-Digest"] = bridge_key_hash(new)
    assert (await view.post(req, "entry")).status == 200
    await async_reload_entry(lab.manager.hass, lab.entry)
    lab.manager.hass.config_entries.async_reload.assert_not_called()
    with pytest.raises(web.HTTPUnauthorized):
        await view.post(req, "entry")
    req.headers.pop("X-IDM-Control-Key")
    req.app.pop(TLS_ENTRY)
    req.headers[BRIDGE_KEY_HEADER] = lab.read_key
    req.headers["X-IDM-Next-Digest"] = bridge_key_hash(token_urlsafe(32))
    with pytest.raises(web.HTTPForbidden):
        await view.post(req, "entry")
    req.transport.get_extra_info.side_effect = {"peername": ("127.0.0.1", 123)}.get
    req.secure = False
    assert (await view.post(req, "entry")).status == 200
    assert lab.entry.options["bridge_control_hash"] == bridge_key_hash(new)
    assert lab.device.writes == [4.2, -1]


@pytest.mark.asyncio
async def test_forecast_requires_consent_and_filters(limit_lab):
    from datetime import UTC, datetime, timedelta
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from custom_components.idm_heatpump.bridge_api import BRIDGE_KEY_HEADER, IdmBridgeForecastView, forecast_config

    lab = limit_lab
    req = lab.req
    req.headers.clear()
    req.headers[BRIDGE_KEY_HEADER] = lab.read_key
    view = IdmBridgeForecastView()
    assert not forecast_config({"enable": True, "weather": "weather.home"})
    with pytest.raises(web.HTTPNotFound):
        await view.get(req, "entry")
    lab.entry.options["bridge_forecast"] = forecast_config(
        {
            "enable": True,
            "weather": "weather.home",
            "forecast_consent": True,
            "pv": "sensor.pv",
            "dhw": "water_heater.test",
            "export": "sensor.grid",
            "soc": "sensor.soc",
            "fault": "binary_sensor.test",
            "runtime": "sensor.runtime",
        }
    )
    now = datetime.now(UTC)
    rows = [
        {"datetime": (now + timedelta(hours=i)).isoformat(), "temperature": 8, "cloud_coverage": 70}
        for i in range(1, 7)
    ]
    h = lab.manager.hass
    h.services.async_call = AsyncMock(return_value={"weather.home": {"forecast": rows + [{}]}})
    h.states.get.side_effect = lambda k: SimpleNamespace(
        last_reported=now,
        state="off" if k.startswith("binary") else "2",
        attributes={
            "temperature_unit": "°C",
            "current_temperature": 44,
            "temperature": 50,
            "unit_of_measurement": {"sensor.soc": "%", "sensor.runtime": "min"}.get(k, "kW"),
        },
    )
    data = json.loads((await view.get(req, "entry")).text)
    assert len(data["hours"]) == 6 and data["readings"] == {
        "pv": 2000,
        "export": 2000,
        "fault": False,
        "dhw_gap": 6,
        "runtime": 2,
        "soc": 2,
    }
    with pytest.raises(web.HTTPTooManyRequests):
        await view.get(req, "entry")
    assert lab.device.writes == []


async def test_bridge_sensor_without_manager_is_unavailable():
    from types import SimpleNamespace

    entry = SimpleNamespace(entry_id="entry", runtime_data=SimpleNamespace())
    assert BridgeSensor(entry, "link").native_value is None
