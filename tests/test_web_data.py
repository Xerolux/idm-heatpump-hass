"""Tests for optional IDM local web supplement handling."""

import asyncio
import logging
import sys
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import idm_heatpump
import pytest
from idm_heatpump import (
    IdmWebResponseError,
    IdmWebSettingParameter,
    IdmWebSettingUnavailableError,
    IdmWebWebSocketError,
)

from custom_components.idm_heatpump import web_data
from custom_components.idm_heatpump.const import MODEL
from custom_components.idm_heatpump.web_data import (
    IdmWebAuthenticationFailed,
    IdmWebClientPool,
    IdmWebSensorValue,
    IdmWebSupplement,
    _create_nav20_client,
    _is_ip_literal,
    _is_wrong_variant_error,
    _preferred_web_variant,
    _read_optional_system_overview,
    async_read_web_supplement,
    merge_model_info,
    web_pin_configured,
)


class _FakeWebClient:
    def __init__(
        self,
        data=None,
        error: Exception | None = None,
        notifications=None,
        notification_error: Exception | None = None,
        statistics=None,
        statistics_error: Exception | None = None,
        freshwater=None,
        freshwater_error: Exception | None = None,
        status=None,
        status_error: Exception | None = None,
    ) -> None:
        self.data = data
        self.error = error
        self.notifications = notifications
        self.notification_error = notification_error
        self.statistics = statistics
        self.statistics_error = statistics_error
        self.freshwater = freshwater
        self.freshwater_error = freshwater_error
        self.status = status
        self.status_error = status_error
        self.statistic_calls: list[tuple[int, int, str]] = []
        self.closed = False

    async def read_data(self):
        if self.error is not None:
            raise self.error
        return self.data

    async def read_notifications(self):
        if self.notification_error is not None:
            raise self.notification_error
        return self.notifications

    async def read_statistics(self, statistic_type: int, period_type: int, prefix: str):
        if self.statistics_error is not None:
            raise self.statistics_error
        self.statistic_calls.append((statistic_type, period_type, prefix))
        return self.statistics

    async def read_freshwater_overview(self):
        if self.freshwater_error is not None:
            raise self.freshwater_error
        return self.freshwater

    async def read_status_overview(self):
        if self.status_error is not None:
            raise self.status_error
        return self.status

    async def close(self) -> None:
        self.closed = True


class IdmWebAuthenticationError(Exception):
    """Fake API authentication error."""


def test_is_ip_literal_accepts_direct_addresses() -> None:
    assert _is_ip_literal("192.168.1.50")
    assert _is_ip_literal("192.168.1.50:80")
    assert _is_ip_literal("2001:db8::1")
    assert _is_ip_literal("[2001:db8::1]")
    assert not _is_ip_literal("idm-navigator.local")


async def test_nav20_factory_uses_unsafe_cookie_jar_for_ip_hosts(monkeypatch: pytest.MonkeyPatch) -> None:
    created_sessions: list[object] = []
    created_cookie_jars: list[object] = []
    client = _FakeWebClient()

    class FakeCookieJar:
        def __init__(self, *, unsafe: bool = False) -> None:
            self.unsafe = unsafe
            created_cookie_jars.append(self)

    class FakeClientSession:
        def __init__(self, *, cookie_jar: object) -> None:
            self.cookie_jar = cookie_jar
            self.closed = False
            created_sessions.append(self)

        async def close(self) -> None:
            self.closed = True

    def create_client(host: str, pin: str, *, session: object | None = None) -> _FakeWebClient:
        assert host == "192.168.1.50"
        assert pin == "1234"
        assert session is created_sessions[0]
        return client

    monkeypatch.setattr(idm_heatpump, "create_optional_navigator20_web_client", create_client, raising=False)
    monkeypatch.setitem(
        __import__("sys").modules, "aiohttp", SimpleNamespace(ClientSession=FakeClientSession, CookieJar=FakeCookieJar)
    )

    wrapped = _create_nav20_client("192.168.1.50", "1234")

    assert wrapped is not None
    assert created_cookie_jars[0].unsafe is True
    await wrapped.close()
    assert client.closed
    assert created_sessions[0].closed


async def test_nav20_factory_does_not_create_ip_cookie_session_for_hostnames(monkeypatch: pytest.MonkeyPatch) -> None:
    client = _FakeWebClient()

    def create_client(host: str, pin: str, *, session: object | None = None) -> _FakeWebClient:
        assert session is None
        return client

    monkeypatch.setattr(idm_heatpump, "create_optional_navigator20_web_client", create_client, raising=False)

    assert _create_nav20_client("idm-navigator.local", "1234") is client


async def test_web_client_uses_the_home_assistant_session_for_hostnames(monkeypatch: pytest.MonkeyPatch) -> None:
    """A hostname reuses Home Assistant's shared client session (inject-websession)."""
    client = _FakeWebClient()
    shared = object()
    used: list[object] = []

    def create_client(host: str, pin: str, *, session: object | None = None) -> _FakeWebClient:
        used.append(session)
        return client

    monkeypatch.setattr(idm_heatpump, "create_optional_navigator20_web_client", create_client, raising=False)
    monkeypatch.setattr(web_data, "async_get_clientsession", lambda hass: shared)

    hass = MagicMock()
    assert _create_nav20_client("idm-navigator.local", "1234", hass) is client
    assert used == [shared]


async def test_web_client_lets_home_assistant_create_the_ip_cookie_session(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An IP host needs an unsafe cookie jar, still created through Home Assistant.

    Home Assistant wraps ``close()`` on every session its helpers hand out and
    logs the custom integration that calls it, so the session is released with
    ``detach()`` — and created with ``auto_cleanup=False``, because a rebuilt
    client would otherwise pin every session until Home Assistant stops.
    """
    client = _FakeWebClient()
    created: list[dict] = []

    class _Session:
        def __init__(self) -> None:
            self.detached = False

        def detach(self) -> None:
            self.detached = True

        async def close(self) -> None:
            raise AssertionError("a Home Assistant session must never be closed")

    session = _Session()

    def create_session(hass: object, **kwargs: object) -> _Session:
        created.append(kwargs)
        return session

    def create_client(host: str, pin: str, *, session: object | None = None) -> _FakeWebClient:
        assert session is not None
        return client

    class _CookieJar:
        def __init__(self, unsafe: bool = False) -> None:
            self.unsafe = unsafe

    monkeypatch.setattr(idm_heatpump, "create_optional_navigator20_web_client", create_client, raising=False)
    monkeypatch.setattr(web_data, "async_create_clientsession", create_session)
    monkeypatch.setattr(web_data, "_unsafe_cookie_jar", lambda: _CookieJar(unsafe=True))

    wrapped = _create_nav20_client("192.168.1.50", "1234", MagicMock())

    assert wrapped is not None
    assert created and getattr(created[0]["cookie_jar"], "unsafe", None) is True
    assert created[0]["auto_cleanup"] is False, "Home Assistant must not pin the session until it stops"
    await wrapped.close()
    assert client.closed
    assert session.detached, "a Home Assistant session created per client must be detached with it"


async def test_the_shared_home_assistant_session_is_never_released(monkeypatch: pytest.MonkeyPatch) -> None:
    """A hostname borrows the shared session; closing the client must not touch it."""
    client = _FakeWebClient()

    class _Shared:
        def detach(self) -> None:
            raise AssertionError("the shared session must never be detached")

        async def close(self) -> None:
            raise AssertionError("the shared session must never be closed")

    def create_client(host: str, pin: str, *, session: object | None = None) -> _FakeWebClient:
        return client

    monkeypatch.setattr(idm_heatpump, "create_optional_navigator20_web_client", create_client, raising=False)
    monkeypatch.setattr(web_data, "async_get_clientsession", lambda hass: _Shared())

    wrapped = _create_nav20_client("idm-navigator.local", "1234", MagicMock())

    assert wrapped is client, "no wrapper is needed for a session we do not own"
    await wrapped.close()
    assert client.closed


def test_web_pin_configured_without_api_symbol() -> None:
    assert web_pin_configured(" 1234 ")
    assert not web_pin_configured("")
    assert not web_pin_configured(" 0 ")
    assert not web_pin_configured(None)


def test_wrong_variant_detection_handles_os_error_subclasses() -> None:
    """Transport subclasses should trigger fallback to the other web variant."""
    assert _is_wrong_variant_error(ConnectionRefusedError("connection refused"))
    assert _is_wrong_variant_error(ConnectionResetError("connection reset"))


async def test_legacy_web_settings_supply_only_the_firmware(monkeypatch: pytest.MonkeyPatch) -> None:
    import json
    from types import SimpleNamespace

    response = json.dumps(
        [
            {"items": [{"value": "<b>Navigator Version:&nbsp</b>n1.7z72<br><b>myIDMID:</b>local-only<br>"}]},
        ]
    )
    raw = {"/data/settings.php": response}
    seen = []

    async def read_data(*, include_raw=False):
        seen.append(include_raw)
        return SimpleNamespace(simple_values={}, raw_responses=raw)

    async def close():
        pass

    client = SimpleNamespace(read_data=read_data, close=close)
    monkeypatch.setattr("custom_components.idm_heatpump.web_data._create_nav20_client", lambda *_: client)
    monkeypatch.setattr("custom_components.idm_heatpump.web_data._create_nav10_client", lambda *_: None)
    supplement = await async_read_web_supplement(
        "192.0.2.10", "1234", model_hint="Navigator 1.7", preferred_variant="nav20"
    )
    assert seen == [True]
    assert supplement is not None and supplement.legacy_firmware == "n1.7z72"
    assert not raw
    assert "local-only" not in str(supplement)


def test_an_oversized_legacy_settings_page_is_not_scanned() -> None:
    """The legacy firmware scan is bounded: a payload over 1 MiB is rejected wholesale."""
    oversized = "x" * (1024 * 1024 + 1)

    assert web_data._legacy_firmware_from_settings(oversized) is None


def test_a_non_json_legacy_page_is_still_scanned_for_the_firmware() -> None:
    """A page the JSON parser cannot read falls back to a plain-text scan."""
    raw = "<html><b>Navigator Version : </b>n1.7z12</body>"

    assert web_data._legacy_firmware_from_settings(raw) == "n1.7z12"


async def test_async_read_web_supplement_returns_none_without_pin() -> None:
    assert await async_read_web_supplement("192.0.2.10", None) is None


async def test_async_read_web_supplement_reads_navigator10(monkeypatch: pytest.MonkeyPatch) -> None:
    web_data = SimpleNamespace(
        navigator_version="Navigator 10",
        software_version="NAV10_20.23-903.iup",
        heatpump_model="iPump",
        simple_values={"software_version": "NAV10_20.23-903.iup"},
    )
    nav10 = _FakeWebClient(web_data)
    nav20 = _FakeWebClient(web_data)

    monkeypatch.setattr(idm_heatpump, "web_pin_configured", lambda pin: bool(pin.strip()), raising=False)
    monkeypatch.setattr(
        idm_heatpump,
        "create_optional_navigator10_web_client",
        lambda host, pin: nav10,
        raising=False,
    )
    monkeypatch.setattr(
        idm_heatpump,
        "create_optional_navigator20_web_client",
        lambda host, pin: nav20,
        raising=False,
    )

    result = await async_read_web_supplement("192.0.2.10", "1234")

    assert result == IdmWebSupplement(
        navigator_version="Navigator 10",
        software_version="NAV10_20.23-903.iup",
        heatpump_model="iPump",
        web_variant="nav10",
        values={
            "software_version": "NAV10_20.23-903.iup",
            "navigator_version": "Navigator 10",
            "heatpump_model": "iPump",
        },
        sensor_values={
            "software_version": IdmWebSensorValue("NAV10_20.23-903.iup", "NAV10_20.23-903.iup"),
            "navigator_version": IdmWebSensorValue("Navigator 10", "Navigator 10"),
            "heatpump_model": IdmWebSensorValue("iPump", "iPump"),
        },
    )
    assert nav10.closed
    assert not nav20.closed


async def test_async_read_web_supplement_adds_navigator10_notifications(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    web_data = SimpleNamespace(
        navigator_version="Navigator 10",
        software_version="NAV10_20.23-903.iup",
        heatpump_model="iPump",
        simple_values={},
    )
    notifications = SimpleNamespace(count=2, summary="E123: Fehler | W456: Filter pruefen")
    nav10 = _FakeWebClient(web_data, notifications=notifications)

    monkeypatch.setattr(idm_heatpump, "web_pin_configured", lambda pin: bool(pin.strip()), raising=False)
    monkeypatch.setattr(
        idm_heatpump,
        "create_optional_navigator10_web_client",
        lambda host, pin: nav10,
        raising=False,
    )
    monkeypatch.setattr(
        idm_heatpump,
        "create_optional_navigator20_web_client",
        lambda host, pin: None,
        raising=False,
    )

    result = await async_read_web_supplement("192.0.2.10", "1234")

    assert result is not None
    assert result.values["infosystem_notification_count"] == "2"
    assert result.values["infosystem_notifications"] == "E123: Fehler | W456: Filter pruefen"
    assert result.sensor_values["infosystem_notification_count"].native_value == 2.0
    assert result.sensor_values["infosystem_notifications"].native_value == "E123: Fehler | W456: Filter pruefen"


def _install_fake_clients(monkeypatch: pytest.MonkeyPatch, nav10: _FakeWebClient) -> None:
    import idm_heatpump

    monkeypatch.setattr(idm_heatpump, "web_pin_configured", lambda pin: bool(pin.strip()), raising=False)
    monkeypatch.setattr(
        idm_heatpump,
        "create_optional_navigator10_web_client",
        lambda host, pin: nav10,
        raising=False,
    )
    monkeypatch.setattr(
        idm_heatpump,
        "create_optional_navigator20_web_client",
        lambda host, pin: None,
        raising=False,
    )


def _nav10_base_data() -> SimpleNamespace:
    return SimpleNamespace(
        navigator_version="Navigator 10",
        software_version="NAV10_20.23-903.iup",
        heatpump_model="iPump",
        simple_values={},
    )


async def test_async_read_web_supplement_adds_heat_quantity_statistics(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    nav10 = _FakeWebClient(_nav10_base_data())

    async def statistics(statistic_type: int, period: int, prefix: str) -> SimpleNamespace:
        nav10.statistic_calls.append((statistic_type, period, prefix))
        if period == 7:
            return SimpleNamespace(
                values={
                    "hq_total_heating": SimpleNamespace(value="27316.22"),
                    "hq_total_priority": SimpleNamespace(value="3587.84"),
                    "hq_current_year_heating": SimpleNamespace(value="1250"),
                }
            )
        return SimpleNamespace(
            values={
                "hq_today_heating": SimpleNamespace(value="7.15"),
                "hq_today_priority": SimpleNamespace(value="0"),
                "hq_total_heating": SimpleNamespace(value="28965.97"),
            }
        )

    monkeypatch.setattr(nav10, "read_statistics", statistics)
    _install_fake_clients(monkeypatch, nav10)

    result = await async_read_web_supplement("192.0.2.10", "1234")

    assert result is not None
    assert result.sensor_values["heat_quantity_heating_total"].native_value == 27316.22
    assert result.sensor_values["heat_quantity_heating_total"].unit == "kWh"
    assert result.sensor_values["heat_quantity_hotwater_total"].native_value == 3587.84
    assert result.sensor_values["heat_quantity_heating_today"].native_value == 7.15
    assert result.sensor_values["heat_quantity_hotwater_today"].native_value == 0.0
    # The heat-quantity block is requested with the live-verified selectors:
    # statisticType 6 with the lifetime-total and the today aggregation.
    assert nav10.statistic_calls == [(6, 7, "hq"), (6, 1, "hq")]


async def test_async_read_web_supplement_statistics_failure_is_not_fatal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    nav10 = _FakeWebClient(
        _nav10_base_data(),
        statistics_error=RuntimeError("statistic controller unavailable"),
    )
    _install_fake_clients(monkeypatch, nav10)

    result = await async_read_web_supplement("192.0.2.10", "1234")

    assert result is not None
    assert "heat_quantity_heating_total" not in result.sensor_values


async def test_async_read_web_supplement_adds_freshwater_detail(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from idm_heatpump import IdmWebFreshwater

    freshwater = IdmWebFreshwater(
        circulation_active=True,
        status=16,
        system_mode=1,
    )
    nav10 = _FakeWebClient(_nav10_base_data(), freshwater=freshwater)
    _install_fake_clients(monkeypatch, nav10)

    result = await async_read_web_supplement("192.0.2.10", "1234")

    assert result is not None
    assert result.freshwater is freshwater
    assert result.sensor_values["dhw_circulation_active"].native_value == 1.0
    assert result.sensor_values["dhw_circulation_active"].value == "on"
    assert result.sensor_values["dhw_status_info"].native_value == 16.0


async def test_async_read_web_supplement_freshwater_failure_is_not_fatal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    nav10 = _FakeWebClient(_nav10_base_data(), freshwater_error=RuntimeError("no freshwater controller"))
    _install_fake_clients(monkeypatch, nav10)

    result = await async_read_web_supplement("192.0.2.10", "1234")

    assert result is not None
    assert result.freshwater is None
    assert "dhw_status_info" not in result.sensor_values


async def test_async_read_web_supplement_adds_status_overview(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from idm_heatpump import IdmWebStatus

    status = IdmWebStatus(
        json_version=11,
        userlevel=0,
        language="de",
        notification_count=0,
        timestamp_ms=1790576788000,
        frost_protection_active=False,
        network=True,
        authentication_enabled=True,
    )
    nav10 = _FakeWebClient(_nav10_base_data(), status=status)
    _install_fake_clients(monkeypatch, nav10)

    result = await async_read_web_supplement("192.0.2.10", "1234")

    assert result is not None
    assert result.status is status
    # The status frame carries metadata only; it must not invent sensor values.
    assert "json_version" not in result.sensor_values


async def test_async_read_web_supplement_adds_dhw_setpoint_parameter(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from idm_heatpump import IdmWebSettingParameter

    class _Client(_FakeWebClient):
        async def read_setting_parameter(self, setting_id: str):
            assert setting_id == "13256"
            return IdmWebSettingParameter(
                setting_id="13256",
                name="N2_HOT_WATER_DESIRED_TEMP",
                param="FW030",
                value=48,
                min_value=30,
                max_value=60,
                increment="0.5",
            )

    nav10 = _Client(_nav10_base_data())
    _install_fake_clients(monkeypatch, nav10)

    result = await async_read_web_supplement("192.0.2.10", "1234")

    assert result is not None
    parameter = result.dhw_setpoint
    assert parameter is not None
    assert parameter.value == 48
    assert parameter.min_value == 30
    assert parameter.max_value == 60


async def test_async_read_web_supplement_adds_nav20_statistics(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from idm_heatpump.web import IdmWebValue

    class _Nav20Client(_FakeWebClient):
        async def read_statistics(self):
            return SimpleNamespace(
                values={
                    "stat_runtime_total_defrost": SimpleNamespace(value="-1", unit="h"),
                    "stat_genheat_total_hotwater": SimpleNamespace(value="NaN", unit="kWh"),
                    "stat_runtime_total_heating": IdmWebValue(
                        name="stat_runtime_total_heating",
                        value="3379.48",
                        raw_key="Heizen",
                        unit="h",
                        numeric_value=3379.48,
                    ),
                    "stat_elcons_total_heating": IdmWebValue(
                        name="stat_elcons_total_heating",
                        value="5.0",
                        raw_key="Heating",
                        unit="kWh",
                        numeric_value=5.0,
                    ),
                }
            )

    nav20 = _Nav20Client(
        SimpleNamespace(
            navigator_version="Navigator 2.0",
            software_version=None,
            heatpump_model=None,
            simple_values={},
        )
    )
    import idm_heatpump

    monkeypatch.setattr(idm_heatpump, "web_pin_configured", lambda pin: bool(pin.strip()), raising=False)
    monkeypatch.setattr(idm_heatpump, "create_optional_navigator10_web_client", lambda host, pin: None, raising=False)
    monkeypatch.setattr(
        idm_heatpump,
        "create_optional_navigator20_web_client",
        lambda host, pin: nav20,
        raising=False,
    )

    result = await async_read_web_supplement("192.0.2.10", "1234")

    assert result is not None
    assert result.web_variant == "nav20"
    for invalid in ("stat_runtime_total_defrost", "stat_genheat_total_hotwater"):
        assert invalid not in result.values and invalid not in result.sensor_values
    assert result.sensor_values["stat_runtime_total_heating"].native_value == 3379.48
    assert result.sensor_values["stat_elcons_total_heating"].native_value == 5.0


async def test_nav20_statistics_failure_is_not_fatal(monkeypatch: pytest.MonkeyPatch) -> None:
    class _Nav20Client(_FakeWebClient):
        async def read_statistics(self):
            raise RuntimeError("statistics page down")

    nav20 = _Nav20Client(
        SimpleNamespace(
            navigator_version="Navigator 2.0",
            software_version=None,
            heatpump_model=None,
            simple_values={},
        )
    )
    import idm_heatpump

    monkeypatch.setattr(idm_heatpump, "web_pin_configured", lambda pin: bool(pin.strip()), raising=False)
    monkeypatch.setattr(idm_heatpump, "create_optional_navigator10_web_client", lambda host, pin: None, raising=False)
    monkeypatch.setattr(
        idm_heatpump,
        "create_optional_navigator20_web_client",
        lambda host, pin: nav20,
        raising=False,
    )

    result = await async_read_web_supplement("192.0.2.10", "1234")

    assert result is not None
    assert "stat_runtime_total_heating" not in result.sensor_values


async def test_async_read_web_supplement_adds_heating_circuits(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from idm_heatpump import IdmWebHeatingCircuit, IdmWebHeatingCircuitRef, IdmWebHeatingCircuitValue

    circuit_a = IdmWebHeatingCircuit(
        hc_id="A",
        mode_value=2,
        mode_parameter_id="HKA01",
        setpoint_normal=IdmWebHeatingCircuitValue("HKA04", 21.5, 15, 30, "0.1"),
        available_circuits=(IdmWebHeatingCircuitRef("A"), IdmWebHeatingCircuitRef("D")),
    )
    circuit_d = IdmWebHeatingCircuit(hc_id="D", mode_value=0, mode_parameter_id="HKD01")

    class _Client(_FakeWebClient):
        def __init__(self, data):
            super().__init__(data)
            self.calls: list[str] = []

        async def read_heatingcircuit(self, hc_id: str):
            self.calls.append(hc_id)
            return circuit_a if hc_id == "A" else circuit_d

    nav10 = _Client(_nav10_base_data())
    _install_fake_clients(monkeypatch, nav10)

    result = await async_read_web_supplement("192.0.2.10", "1234")

    assert result is not None
    assert nav10.calls == ["A", "D"]
    assert [c.hc_id for c in result.heating_circuits] == ["A", "D"]


async def test_async_read_web_supplement_ignores_mismatched_setpoint_param(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from idm_heatpump import IdmWebSettingParameter

    class _Client(_FakeWebClient):
        async def read_setting_parameter(self, setting_id: str):
            return IdmWebSettingParameter(setting_id="13256", param="FW999", value=1)

    nav10 = _Client(_nav10_base_data())
    _install_fake_clients(monkeypatch, nav10)

    result = await async_read_web_supplement("192.0.2.10", "1234")

    assert result is not None
    assert result.dhw_setpoint is None


async def test_async_read_web_supplement_status_failure_is_not_fatal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    nav10 = _FakeWebClient(_nav10_base_data(), status_error=RuntimeError("status frame failed"))
    _install_fake_clients(monkeypatch, nav10)

    result = await async_read_web_supplement("192.0.2.10", "1234")

    assert result is not None
    assert result.status is None


async def test_async_read_web_supplement_extracts_myidm_id_local_part(monkeypatch: pytest.MonkeyPatch) -> None:
    web_data = SimpleNamespace(
        navigator_version="Navigator 10",
        software_version="NAV10_20.23-903.iup",
        heatpump_model="iPump",
        simple_values={"myidm_id": "m123456@example.invalid"},
    )
    nav10 = _FakeWebClient(web_data)

    monkeypatch.setattr(idm_heatpump, "web_pin_configured", lambda pin: bool(pin.strip()), raising=False)
    monkeypatch.setattr(
        idm_heatpump,
        "create_optional_navigator10_web_client",
        lambda host, pin: nav10,
        raising=False,
    )
    monkeypatch.setattr(
        idm_heatpump,
        "create_optional_navigator20_web_client",
        lambda host, pin: None,
        raising=False,
    )

    result = await async_read_web_supplement("192.0.2.10", "1234")

    assert result is not None
    assert result.myidm_id == "m123456"
    assert result.values["myidm_id"] == "m123456"
    assert result.sensor_values["myidm_id"].native_value == "m123456"


async def test_async_read_web_supplement_ignores_notification_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    web_data = SimpleNamespace(
        navigator_version="Navigator 10",
        software_version="NAV10_20.23-903.iup",
        heatpump_model="iPump",
        simple_values={},
    )
    nav10 = _FakeWebClient(web_data, notification_error=RuntimeError("notifications unavailable"))

    monkeypatch.setattr(idm_heatpump, "web_pin_configured", lambda pin: bool(pin.strip()), raising=False)
    monkeypatch.setattr(
        idm_heatpump,
        "create_optional_navigator10_web_client",
        lambda host, pin: nav10,
        raising=False,
    )
    monkeypatch.setattr(
        idm_heatpump,
        "create_optional_navigator20_web_client",
        lambda host, pin: None,
        raising=False,
    )

    result = await async_read_web_supplement("192.0.2.10", "1234")

    assert result is not None
    assert result.navigator_version == "Navigator 10"
    assert "infosystem_notification_count" not in result.sensor_values


async def test_async_read_web_supplement_falls_back_to_navigator20(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    nav10 = _FakeWebClient(error=RuntimeError("websocket refused"))
    nav20 = _FakeWebClient(
        SimpleNamespace(
            navigator_version="Navigator 2.0",
            software_version="2.35",
            heatpump_model=None,
            simple_values={},
        )
    )

    monkeypatch.setattr(idm_heatpump, "web_pin_configured", lambda pin: bool(pin.strip()), raising=False)
    monkeypatch.setattr(
        idm_heatpump,
        "create_optional_navigator10_web_client",
        lambda host, pin: nav10,
        raising=False,
    )
    monkeypatch.setattr(
        idm_heatpump,
        "create_optional_navigator20_web_client",
        lambda host, pin: nav20,
        raising=False,
    )

    result = await async_read_web_supplement("192.0.2.10", "1234")

    assert result is not None
    assert result.navigator_version == "Navigator 2.0"
    assert result.software_version == "2.35"
    assert result.sensor_values["navigator_version"].native_value == "Navigator 2.0"
    assert result.sensor_values["software_version"].native_value == "2.35"
    assert nav10.closed
    assert nav20.closed


async def test_async_read_web_supplement_falls_back_to_navigator20_after_nav10_auth_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    nav10 = _FakeWebClient(error=IdmWebAuthenticationError("not navigator 10"))
    nav20 = _FakeWebClient(
        SimpleNamespace(
            navigator_version="Navigator 2.0",
            software_version="2.35",
            heatpump_model="TERRA SWM 6-17 HGL",
            simple_values={},
        )
    )

    monkeypatch.setattr(idm_heatpump, "IdmWebAuthenticationError", IdmWebAuthenticationError, raising=False)
    monkeypatch.setattr(idm_heatpump, "web_pin_configured", lambda pin: bool(pin.strip()), raising=False)
    monkeypatch.setattr(
        idm_heatpump,
        "create_optional_navigator10_web_client",
        lambda host, pin: nav10,
        raising=False,
    )
    monkeypatch.setattr(
        idm_heatpump,
        "create_optional_navigator20_web_client",
        lambda host, pin: nav20,
        raising=False,
    )

    result = await async_read_web_supplement("192.0.2.10", "1234")

    assert result is not None
    assert result.navigator_version == "Navigator 2.0"
    assert result.software_version == "2.35"
    assert result.heatpump_model == "TERRA SWM 6-17 HGL"
    assert nav10.closed
    assert nav20.closed


async def test_async_read_web_supplement_raises_authentication_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    nav10 = _FakeWebClient(error=IdmWebAuthenticationError("bad pin"))

    monkeypatch.setattr(idm_heatpump, "IdmWebAuthenticationError", IdmWebAuthenticationError, raising=False)
    monkeypatch.setattr(idm_heatpump, "web_pin_configured", lambda pin: bool(pin.strip()), raising=False)
    monkeypatch.setattr(
        idm_heatpump,
        "create_optional_navigator10_web_client",
        lambda host, pin: nav10,
        raising=False,
    )
    monkeypatch.setattr(
        idm_heatpump,
        "create_optional_navigator20_web_client",
        lambda host, pin: None,
        raising=False,
    )

    with pytest.raises(IdmWebAuthenticationFailed):
        await async_read_web_supplement("192.0.2.10", "0000")

    assert nav10.closed


async def test_async_read_web_supplement_prefers_nav20_auth_error_over_nav10_connection_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    nav10 = _FakeWebClient(error=RuntimeError("Cannot connect to host 192.0.2.10:61220"))
    nav20 = _FakeWebClient(error=IdmWebAuthenticationError("bad pin"))

    monkeypatch.setattr(idm_heatpump, "IdmWebAuthenticationError", IdmWebAuthenticationError, raising=False)
    monkeypatch.setattr(idm_heatpump, "web_pin_configured", lambda pin: bool(pin.strip()), raising=False)
    monkeypatch.setattr(
        idm_heatpump,
        "create_optional_navigator10_web_client",
        lambda host, pin: nav10,
        raising=False,
    )
    monkeypatch.setattr(
        idm_heatpump,
        "create_optional_navigator20_web_client",
        lambda host, pin: nav20,
        raising=False,
    )

    with pytest.raises(IdmWebAuthenticationFailed):
        await async_read_web_supplement("192.0.2.10", "0000")

    assert nav10.closed
    assert nav20.closed


async def test_async_read_web_supplement_switches_on_wrong_variant_response_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A response-format error on the first variant must trigger the other variant."""

    class IdmWebResponseError(Exception):
        """Fake API response error (wrong variant signal)."""

    nav10 = _FakeWebClient(error=IdmWebResponseError("Navigator 10 authorization response was not recognized"))
    nav20 = _FakeWebClient(
        SimpleNamespace(
            navigator_version="Navigator 2.0",
            software_version="2.35",
            heatpump_model="TERRA SWM 6-17 HGL",
            simple_values={},
        )
    )

    monkeypatch.setattr(idm_heatpump, "IdmWebResponseError", IdmWebResponseError, raising=False)
    monkeypatch.setattr(idm_heatpump, "web_pin_configured", lambda pin: bool(pin.strip()), raising=False)
    monkeypatch.setattr(
        idm_heatpump,
        "create_optional_navigator10_web_client",
        lambda host, pin: nav10,
        raising=False,
    )
    monkeypatch.setattr(
        idm_heatpump,
        "create_optional_navigator20_web_client",
        lambda host, pin: nav20,
        raising=False,
    )

    result = await async_read_web_supplement("192.0.2.10", "1234")

    assert result is not None
    assert result.navigator_version == "Navigator 2.0"
    assert nav10.closed
    assert nav20.closed


async def test_async_read_web_supplement_tries_both_variants_before_invalid_pin(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An auth error on the first variant does not stop us from trying the other one."""
    nav10 = _FakeWebClient(error=IdmWebAuthenticationError("not navigator 10"))
    nav20 = _FakeWebClient(error=IdmWebAuthenticationError("bad pin"))

    monkeypatch.setattr(idm_heatpump, "IdmWebAuthenticationError", IdmWebAuthenticationError, raising=False)
    monkeypatch.setattr(idm_heatpump, "web_pin_configured", lambda pin: bool(pin.strip()), raising=False)
    monkeypatch.setattr(
        idm_heatpump,
        "create_optional_navigator10_web_client",
        lambda host, pin: nav10,
        raising=False,
    )
    monkeypatch.setattr(
        idm_heatpump,
        "create_optional_navigator20_web_client",
        lambda host, pin: nav20,
        raising=False,
    )

    with pytest.raises(IdmWebAuthenticationFailed):
        await async_read_web_supplement("192.0.2.10", "0000")

    assert nav10.closed
    assert nav20.closed


def test_merge_model_info_prefers_web_supplement() -> None:
    model_name, firmware_version = merge_model_info(
        MODEL,
        None,
        IdmWebSupplement(navigator_version="Navigator 10", software_version="NAV10_20.23"),
    )

    assert model_name == "Navigator 10"
    assert firmware_version == "NAV10_20.23"


# ---------------------------------------------------------------------------
# Model-aware web client selection
# ---------------------------------------------------------------------------


def _patch_web_factories(monkeypatch: pytest.MonkeyPatch, nav10: _FakeWebClient, nav20: _FakeWebClient) -> None:
    monkeypatch.setattr(idm_heatpump, "web_pin_configured", lambda pin: bool(pin.strip()), raising=False)
    monkeypatch.setattr(
        idm_heatpump,
        "create_optional_navigator10_web_client",
        lambda host, pin: nav10,
        raising=False,
    )
    monkeypatch.setattr(
        idm_heatpump,
        "create_optional_navigator20_web_client",
        lambda host, pin: nav20,
        raising=False,
    )


def test_preferred_web_variant_detects_navigator_20() -> None:
    assert _preferred_web_variant("Navigator 2.0") == "nav20"
    assert _preferred_web_variant("IDM Navigator 2.0") == "nav20"


def test_preferred_web_variant_detects_navigator_10() -> None:
    assert _preferred_web_variant("Navigator 10") == "nav10"
    assert _preferred_web_variant("IDM Navigator 10") == "nav10"


def test_preferred_web_variant_detects_navigator_pro() -> None:
    assert _preferred_web_variant("Navigator Pro") == "nav10"


def test_preferred_web_variant_returns_none_for_generic_or_unknown() -> None:
    assert _preferred_web_variant(MODEL) is None
    assert _preferred_web_variant("Navigator 2.0 / 10") is None
    assert _preferred_web_variant(None) is None
    assert _preferred_web_variant("") is None
    assert _preferred_web_variant("Terra SWM") is None


async def test_model_hint_navigator20_tries_nav20_first(monkeypatch: pytest.MonkeyPatch) -> None:
    """With a Nav 2.0 model hint, the HTTP client must be tried first."""
    nav10 = _FakeWebClient(
        SimpleNamespace(navigator_version="Navigator 10", software_version=None, heatpump_model=None, simple_values={})
    )
    nav20 = _FakeWebClient(
        SimpleNamespace(
            navigator_version="Navigator 2.0", software_version="2.35", heatpump_model=None, simple_values={}
        )
    )
    _patch_web_factories(monkeypatch, nav10, nav20)

    result = await async_read_web_supplement("192.0.2.10", "1234", model_hint="Navigator 2.0")

    assert result is not None
    assert result.navigator_version == "Navigator 2.0"
    assert nav20.closed  # Nav 20 was tried (and succeeded)
    assert not nav10.closed  # Nav 10 WebSocket was never attempted


async def test_model_hint_navigator10_tries_nav10_first(monkeypatch: pytest.MonkeyPatch) -> None:
    """With a Nav 10 model hint, the WebSocket client must be tried first."""
    nav10 = _FakeWebClient(
        SimpleNamespace(
            navigator_version="Navigator 10", software_version="NAV10_1.0", heatpump_model=None, simple_values={}
        )
    )
    nav20 = _FakeWebClient(
        SimpleNamespace(
            navigator_version="Navigator 2.0", software_version="2.35", heatpump_model=None, simple_values={}
        )
    )
    _patch_web_factories(monkeypatch, nav10, nav20)

    result = await async_read_web_supplement("192.0.2.10", "1234", model_hint="Navigator 10")

    assert result is not None
    assert result.navigator_version == "Navigator 10"
    assert nav10.closed  # Nav 10 was tried (and succeeded)
    assert not nav20.closed  # Nav 20 HTTP was never attempted


async def test_preferred_variant_overrides_model_hint(monkeypatch: pytest.MonkeyPatch) -> None:
    """Cached preferred_variant takes priority over model_hint."""
    nav10 = _FakeWebClient(
        SimpleNamespace(navigator_version="Navigator 10", software_version=None, heatpump_model=None, simple_values={})
    )
    nav20 = _FakeWebClient(
        SimpleNamespace(
            navigator_version="Navigator 2.0", software_version="2.35", heatpump_model=None, simple_values={}
        )
    )
    _patch_web_factories(monkeypatch, nav10, nav20)

    # model_hint says Nav 10 but cached variant says Nav 20
    result = await async_read_web_supplement("192.0.2.10", "1234", model_hint="Navigator 10", preferred_variant="nav20")

    assert result is not None
    assert result.navigator_version == "Navigator 2.0"
    assert nav20.closed
    assert not nav10.closed


async def test_preferred_variant_accepts_family_name(monkeypatch: pytest.MonkeyPatch) -> None:
    """Preferred variant also accepts the internal navigator family name."""
    nav10 = _FakeWebClient(
        SimpleNamespace(navigator_version="Navigator 10", software_version=None, heatpump_model=None, simple_values={})
    )
    nav20 = _FakeWebClient(
        SimpleNamespace(
            navigator_version="Navigator 2.0", software_version="2.35", heatpump_model=None, simple_values={}
        )
    )
    _patch_web_factories(monkeypatch, nav10, nav20)

    result = await async_read_web_supplement(
        "192.0.2.10", "1234", model_hint="Navigator 10", preferred_variant="navigator_20"
    )

    assert result is not None
    assert result.navigator_version == "Navigator 2.0"
    assert nav20.closed
    assert not nav10.closed


async def test_no_hint_keeps_default_nav10_first(monkeypatch: pytest.MonkeyPatch) -> None:
    """Without any hint, Nav 10 WebSocket is tried first (current generation)."""
    nav10 = _FakeWebClient(
        SimpleNamespace(navigator_version="Navigator 10", software_version=None, heatpump_model=None, simple_values={})
    )
    nav20 = _FakeWebClient(
        SimpleNamespace(
            navigator_version="Navigator 2.0", software_version="2.35", heatpump_model=None, simple_values={}
        )
    )
    _patch_web_factories(monkeypatch, nav10, nav20)

    result = await async_read_web_supplement("192.0.2.10", "1234")

    assert result is not None
    assert result.navigator_version == "Navigator 10"
    assert nav10.closed
    assert not nav20.closed


async def test_nav20_hint_falls_back_to_nav10_on_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    """If the preferred Nav 20 client fails, we still fall back to Nav 10."""
    nav10 = _FakeWebClient(
        SimpleNamespace(
            navigator_version="Navigator 10", software_version="NAV10_1.0", heatpump_model=None, simple_values={}
        )
    )
    nav20 = _FakeWebClient(error=RuntimeError("HTTP 500"))
    _patch_web_factories(monkeypatch, nav10, nav20)

    result = await async_read_web_supplement("192.0.2.10", "1234", model_hint="Navigator 2.0")

    assert result is not None
    assert result.navigator_version == "Navigator 10"
    assert nav20.closed  # Nav 20 was tried first (and failed)
    assert nav10.closed  # Nav 10 was tried as fallback (and succeeded)


def _web_data_snapshot(navigator_version="Navigator 10", software_version="NAV10_1.0"):
    return SimpleNamespace(
        navigator_version=navigator_version,
        software_version=software_version,
        heatpump_model="iPump",
        simple_values={"software_version": software_version},
    )


class TestWebClientPool:
    """Cover persistent web client reuse (P1)."""

    async def test_reuses_cached_client_across_polls_without_closing(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """A successful client is cached and reused on the next poll (no reconnect)."""
        creation_count = {"nav10": 0, "nav20": 0}

        def make_nav10(host, pin):
            creation_count["nav10"] += 1
            return _FakeWebClient(_web_data_snapshot())

        def make_nav20(host, pin):
            creation_count["nav20"] += 1
            return _FakeWebClient(_web_data_snapshot())

        monkeypatch.setattr(idm_heatpump, "web_pin_configured", lambda pin: bool(pin.strip()), raising=False)
        monkeypatch.setattr(idm_heatpump, "create_optional_navigator10_web_client", make_nav10, raising=False)
        monkeypatch.setattr(idm_heatpump, "create_optional_navigator20_web_client", make_nav20, raising=False)
        pool = IdmWebClientPool()

        first = await async_read_web_supplement("192.0.2.10", "1234", client_pool=pool)
        second = await async_read_web_supplement("192.0.2.10", "1234", client_pool=pool)

        assert first is not None and second is not None
        # The nav10 client was created exactly once (first poll) and reused on
        # the second poll instead of reconnecting. nav20 was never created.
        assert creation_count["nav10"] == 1
        assert creation_count["nav20"] == 0
        assert pool.get() is not None

    async def test_invalidates_cached_client_on_failure(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """On a read failure the cached client is dropped and the next poll rebuilds."""
        nav10_first = _FakeWebClient(_web_data_snapshot())
        nav10_second = _FakeWebClient(_web_data_snapshot())
        # The factory returns the first client on the first call, the second on
        # the next call (simulating a reconnect after the cached client failed).
        clients = [nav10_first, nav10_second]

        def factory(host, pin):
            return clients.pop(0) if clients else _FakeWebClient(_web_data_snapshot())

        monkeypatch.setattr(idm_heatpump, "web_pin_configured", lambda pin: bool(pin.strip()), raising=False)
        monkeypatch.setattr(idm_heatpump, "create_optional_navigator10_web_client", factory, raising=False)
        monkeypatch.setattr(
            idm_heatpump, "create_optional_navigator20_web_client", lambda host, pin: None, raising=False
        )
        pool = IdmWebClientPool()

        first = await async_read_web_supplement("192.0.2.10", "1234", client_pool=pool)
        assert first is not None
        assert not nav10_first.closed  # cached after success

        # Force a failure on the cached client by making read_data raise.
        nav10_first.error = RuntimeError("connection reset")
        # Retry: cached client fails → invalidated → fresh client built.
        second = await async_read_web_supplement("192.0.2.10", "1234", client_pool=pool)
        assert second is not None
        assert nav10_first.closed  # failed cached client was closed on invalidation
        assert not nav10_second.closed  # new client cached

    async def test_locked_nav20_reconnect_never_probes_nav10(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """A known Nav 2.0 installation must stay on its HTTP protocol."""
        created = {"nav10": 0, "nav20": 0}

        def make_nav10(host, pin):
            created["nav10"] += 1
            return _FakeWebClient(_web_data_snapshot())

        def make_nav20(host, pin):
            created["nav20"] += 1
            return _FakeWebClient(error=RuntimeError("HTTP session unavailable"))

        monkeypatch.setattr(idm_heatpump, "web_pin_configured", lambda pin: bool(pin.strip()), raising=False)
        monkeypatch.setattr(idm_heatpump, "create_optional_navigator10_web_client", make_nav10, raising=False)
        monkeypatch.setattr(idm_heatpump, "create_optional_navigator20_web_client", make_nav20, raising=False)

        with pytest.raises(RuntimeError, match="HTTP session unavailable"):
            await async_read_web_supplement(
                "192.0.2.10",
                "1234",
                preferred_variant="nav20",
                allow_variant_fallback=False,
            )

        assert created == {"nav10": 0, "nav20": 1}

    async def test_cached_auth_error_reconnects_same_locked_variant(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """An expired session rebuilds the known client without generation probing."""
        first = _FakeWebClient(
            SimpleNamespace(
                navigator_version="Navigator 2.0",
                software_version="2.35",
                heatpump_model=None,
                simple_values={},
            )
        )
        second = _FakeWebClient(
            SimpleNamespace(
                navigator_version="Navigator 2.0",
                software_version="2.35",
                heatpump_model=None,
                simple_values={},
            )
        )
        clients = [first, second]
        created = {"nav10": 0, "nav20": 0}

        def make_nav10(host, pin):
            created["nav10"] += 1
            return _FakeWebClient(_web_data_snapshot())

        def make_nav20(host, pin):
            created["nav20"] += 1
            return clients.pop(0)

        monkeypatch.setattr(idm_heatpump, "IdmWebAuthenticationError", IdmWebAuthenticationError, raising=False)
        monkeypatch.setattr(idm_heatpump, "web_pin_configured", lambda pin: bool(pin.strip()), raising=False)
        monkeypatch.setattr(idm_heatpump, "create_optional_navigator10_web_client", make_nav10, raising=False)
        monkeypatch.setattr(idm_heatpump, "create_optional_navigator20_web_client", make_nav20, raising=False)
        pool = IdmWebClientPool()

        await async_read_web_supplement(
            "192.0.2.10",
            "1234",
            preferred_variant="nav20",
            client_pool=pool,
            allow_variant_fallback=False,
        )
        first.error = IdmWebAuthenticationError("session expired")
        result = await async_read_web_supplement(
            "192.0.2.10",
            "1234",
            preferred_variant="nav20",
            client_pool=pool,
            allow_variant_fallback=False,
        )

        assert result is not None
        assert result.web_variant == "nav20"
        assert first.closed
        assert created == {"nav10": 0, "nav20": 2}

    async def test_close_releases_held_client(self, monkeypatch: pytest.MonkeyPatch) -> None:
        nav10 = _FakeWebClient(_web_data_snapshot())
        nav20 = _FakeWebClient(_web_data_snapshot())
        _patch_web_factories(monkeypatch, nav10, nav20)
        pool = IdmWebClientPool()

        await async_read_web_supplement("192.0.2.10", "1234", client_pool=pool)
        assert pool.get() is not None

        await pool.close()
        assert pool.get() is None
        assert nav10.closed

    async def test_without_pool_keeps_legacy_close_after_read(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Without a pool, a successful read still closes the client (backward compat)."""
        nav10 = _FakeWebClient(_web_data_snapshot())
        nav20 = _FakeWebClient(_web_data_snapshot())
        _patch_web_factories(monkeypatch, nav10, nav20)

        result = await async_read_web_supplement("192.0.2.10", "1234")
        assert result is not None
        assert nav10.closed  # legacy behaviour preserved


class TestWebValueNormalisation:
    """The Navigator web API is loosely typed; every shape must stay usable."""

    def test_myidm_id_is_read_from_mail_style_fields(self) -> None:
        data = SimpleNamespace(myidm_id=None, myIDMId="   ", myidm_email="m12345@idm-energie.at")

        assert web_data._read_myidm_id(data, {}) == "m12345"

    def test_myidm_id_falls_back_to_value_keys(self) -> None:
        data = SimpleNamespace()

        assert web_data._read_myidm_id(data, {"myIDMid": "m999"}) == "m999"
        assert web_data._read_myidm_id(data, {"customer_myidm_account": "m111"}) == "m111"
        assert web_data._read_myidm_id(data, {"email": "m222@example.org"}) == "m222"
        assert web_data._read_myidm_id(data, {"email": "someone@example.org"}) is None
        assert web_data._read_myidm_id(data, {"email": None}) is None

    def test_local_part_rejects_unusable_values(self) -> None:
        assert web_data._local_part(None) is None
        assert web_data._local_part("   ") is None
        assert web_data._local_part("@example.org") is None

    def test_numeric_values_are_used_directly(self) -> None:
        value = web_data._normalize_sensor_value(SimpleNamespace(value="21.5 °C", numeric_value=21.5, unit="°C"))

        assert value.native_value == 21.5
        assert value.unit == "°C"

    def test_a_unit_suffix_is_parsed_out_of_the_text(self) -> None:
        value = web_data._normalize_sensor_value("18,4 °C")

        assert value.native_value == 18.4
        assert value.unit == "°C"

    def test_text_without_a_number_stays_text(self) -> None:
        value = web_data._normalize_sensor_value("Heizen")

        assert value.native_value == "Heizen"
        assert value.unit is None

    def test_placeholder_text_maps_to_no_value(self) -> None:
        """The web page's own "---" placeholder means the slot has no value.

        Issue #532: passing the text through as the state of a numeric kW
        sensor made Home Assistant reject the entity on every coordinator
        update (273 listener errors plus a log-flood notice).
        """
        value = web_data._normalize_sensor_value(SimpleNamespace(value="---", numeric_value=None, unit="kW"))

        assert value.native_value is None
        assert value.value == "---"
        assert value.unit == "kW"

        # Bare string input takes the same path.
        assert web_data._normalize_sensor_value("---").native_value is None


class TestSystemFrames:
    async def test_system_frames_are_attached_for_nav10(self) -> None:
        supplement = IdmWebSupplement(web_variant="nav10")

        async def _ok(name: str):
            async def _read(*args, **kwargs):
                return name

            return _read

        client = SimpleNamespace(
            read_performance=await _ok("performance-frame"),
            read_weather=await _ok("weather-frame"),
            read_ion=await _ok("ion-frame"),
            read_energyflow=await _ok("energyflow-frame"),
        )

        result = await web_data._read_optional_system_frames(client, supplement)

        assert result.performance == "performance-frame"
        assert result.weather == "weather-frame"
        assert result.ion == "ion-frame"
        assert result.energyflow == "energyflow-frame"

    async def test_other_variants_and_failures_keep_the_snapshot(self) -> None:
        nav20 = IdmWebSupplement(web_variant="nav20")
        assert await web_data._read_optional_system_frames(SimpleNamespace(), nav20) is nav20

        async def _boom():
            raise RuntimeError("controller missing")

        supplement = IdmWebSupplement(web_variant="nav10")
        client = SimpleNamespace(
            read_performance=_boom,
            read_weather=_boom,
            read_ion=_boom,
            read_energyflow=_boom,
        )
        result = await web_data._read_optional_system_frames(client, supplement)
        assert result.performance is None
        assert result.weather is None
        assert result.ion is None
        assert result.energyflow is None

    async def test_clients_without_the_readers_are_accepted(self) -> None:
        supplement = IdmWebSupplement(web_variant="nav10")

        result = await web_data._read_optional_system_frames(SimpleNamespace(), supplement)

        assert result is supplement


class TestWebSupplementHelpers:
    async def test_clients_without_notifications_are_accepted(self) -> None:
        supplement = IdmWebSupplement(values={})

        assert await web_data._read_optional_notifications(SimpleNamespace(), supplement) is supplement

    async def test_a_failing_notification_read_keeps_the_snapshot(self) -> None:
        supplement = IdmWebSupplement(values={})

        async def _read():
            raise RuntimeError("no notifications")

        client = SimpleNamespace(read_notifications=_read)

        assert await web_data._read_optional_notifications(client, supplement) is supplement

    def test_an_empty_host_is_not_an_ip_literal(self) -> None:
        assert web_data._is_ip_literal("   ") is False

    def test_a_factory_without_a_signature_gets_no_session(self) -> None:
        assert web_data._session_factory_supports_session(print) is False

    def test_a_conflicting_model_hint_picks_no_variant(self) -> None:
        assert web_data._preferred_web_variant("Navigator 2.0 / 10") is None

    def test_firmware_prefix_identifies_navigator_10(self) -> None:
        assert web_data._firmware_indicates_nav10("NAV10_20.24-880") is True
        assert web_data._firmware_indicates_nav10("nav20_1.2") is False
        assert web_data._firmware_indicates_nav10(None) is False

    def test_merge_keeps_the_modbus_model_for_the_generic_web_name(self) -> None:
        supplement = IdmWebSupplement(values={}, navigator_version=MODEL, software_version=None)

        assert merge_model_info("Navigator 10", "1.2", supplement) == ("Navigator 10", "1.2")

    async def test_closing_a_broken_client_is_tolerated(self) -> None:
        class _Client:
            async def close(self) -> None:
                raise RuntimeError("already gone")

        await web_data._safe_close(_Client())

    async def test_a_client_wrapper_forwards_reads_and_reports_close_errors(self) -> None:
        class _Client:
            model = "Navigator 10"

            async def read_data(self):
                return {"values": {}}

            async def close(self) -> None:
                raise RuntimeError("client close failed")

        class _Session:
            def __init__(self) -> None:
                self.closed = False

            async def close(self) -> None:
                self.closed = True

        session = _Session()
        wrapper = web_data._SessionReleasingWebClient(_Client(), session.close)

        assert wrapper.model == "Navigator 10"
        assert await wrapper.read_data() == {"values": {}}
        with pytest.raises(RuntimeError, match="client close failed"):
            await wrapper.close()
        assert session.closed, "the session must be released even when the client fails"

    async def test_the_client_wrapper_forwards_the_raw_read_flag(self) -> None:
        """The legacy firmware extraction needs raw_responses, so the flag must survive."""
        seen: list[bool] = []

        class _Client:
            async def read_data(self, *, include_raw: bool = False):
                seen.append(include_raw)
                return "raw page" if include_raw else {"values": {}}

        wrapper = web_data._SessionReleasingWebClient(_Client(), None)

        assert await wrapper.read_data(include_raw=True) == "raw page"
        assert await wrapper.read_data() == {"values": {}}
        assert seen == [True, False]

    async def test_a_failing_factory_releases_the_session(self, monkeypatch: pytest.MonkeyPatch) -> None:
        closed: list[bool] = []

        class _Session:
            async def close(self) -> None:
                closed.append(True)

        def factory(host: str, pin: str, *, session: object | None = None):
            raise RuntimeError("factory failed")

        session = _Session()
        monkeypatch.setattr(web_data, "_web_session", lambda hass, host: (session, session.close))

        with pytest.raises(RuntimeError, match="factory failed"):
            web_data._create_web_client_with_optional_ip_session(factory, "192.168.1.50", "1234", MagicMock())
        await asyncio.sleep(0)

        assert closed == [True]

    async def test_a_factory_without_a_client_releases_the_session(self, monkeypatch: pytest.MonkeyPatch) -> None:
        closed: list[bool] = []

        class _Session:
            async def close(self) -> None:
                closed.append(True)

        def factory(host: str, pin: str, *, session: object | None = None):
            return None

        session = _Session()
        monkeypatch.setattr(web_data, "_web_session", lambda hass, host: (session, session.close))

        assert (
            web_data._create_web_client_with_optional_ip_session(factory, "192.168.1.50", "1234", MagicMock()) is None
        )
        await asyncio.sleep(0)

        assert closed == [True]

    async def test_without_an_api_web_client_the_supplement_stays_none(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delattr(idm_heatpump, "create_optional_navigator10_web_client", raising=False)
        monkeypatch.delattr(idm_heatpump, "create_optional_navigator20_web_client", raising=False)

        assert await async_read_web_supplement("192.0.2.10", "1234") is None


@pytest.mark.asyncio
async def test_a_hung_read_is_bounded_by_the_timeout():
    """A Navigator that accepts the connection and goes quiet must not stall.

    The web client brings its own connect timeout, but nothing bounded the read
    itself, so a silent controller could hold the poll loop — or, at setup,
    entity creation — open indefinitely.
    """

    class _HangingClient:
        async def read_data(self):
            await asyncio.sleep(60)

        async def close(self):
            return None

    with (
        patch.object(web_data, "_ordered_web_factories", return_value=[("nav10", lambda *a: _HangingClient())]),
        pytest.raises(TimeoutError),
    ):
        await web_data.async_read_web_supplement("192.0.2.10", "1234", read_timeout=0.01)


@pytest.mark.parametrize(
    "error",
    [
        idm_heatpump.IdmWebResponseError("missing settingDetail"),
        TimeoutError("read stalled"),
        IdmWebAuthenticationError("reconnect rejected"),
    ],
)
async def test_authenticated_nav10_never_falls_back(monkeypatch: pytest.MonkeyPatch, error: Exception) -> None:
    class AuthenticatedClient(_FakeWebClient):
        def diagnostics(self) -> SimpleNamespace:
            return SimpleNamespace(navigator_type="nav10", last_success_monotonic=0.0)

    nav10 = AuthenticatedClient(error=error)
    fallback = MagicMock(side_effect=AssertionError("NAV2 must not be probed"))
    monkeypatch.setattr(web_data, "_create_nav10_client", lambda *args: nav10)
    monkeypatch.setattr(web_data, "_create_nav20_client", fallback)
    expected = IdmWebAuthenticationFailed if isinstance(error, IdmWebAuthenticationError) else type(error)
    with pytest.raises(expected):
        await async_read_web_supplement("192.0.2.10", "1234")
    assert nav10.closed
    fallback.assert_not_called()


async def test_cached_protocol_stays_locked_with_default_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    pool = IdmWebClientPool()
    old = _FakeWebClient(error=TimeoutError())
    fresh = _FakeWebClient(error=TimeoutError())
    pool.set(old, "nav10")
    monkeypatch.setattr(web_data, "_create_nav10_client", lambda *args: fresh)
    fallback = MagicMock(side_effect=AssertionError("NAV2 must not be probed"))
    monkeypatch.setattr(web_data, "_create_nav20_client", fallback)
    with pytest.raises(TimeoutError):
        await async_read_web_supplement("192.0.2.10", "1234", client_pool=pool)
    assert old.closed and fresh.closed
    assert pool.get() is None
    fallback.assert_not_called()


async def test_a_displaced_pool_client_is_closed_in_the_background() -> None:
    """A client replaced by a newer successful variant is closed, not leaked."""
    pool = IdmWebClientPool()
    displaced = _FakeWebClient()
    fresh = _FakeWebClient()
    pool.set(displaced, "nav10")
    assert pool.get() == (displaced, "nav10")

    scheduled_before = set(web_data._pending_session_releases)
    pool.set(fresh, "nav10")
    assert pool.get() == (fresh, "nav10")
    scheduled = web_data._pending_session_releases - scheduled_before
    assert len(scheduled) == 1

    await asyncio.gather(*scheduled)
    await asyncio.sleep(0)  # let the done callbacks discard the finished task
    assert displaced.closed, "the displaced client must be closed"
    assert not fresh.closed
    assert web_data._pending_session_releases == scheduled_before

    # Re-setting the very same client displaces nothing.
    pool.set(fresh, "nav10")
    assert web_data._pending_session_releases == scheduled_before
    assert not fresh.closed


class _SystemOverviewStubClient:
    """Minimal client surface for the system/overview reader."""

    def __init__(self, overview=None, error: Exception | None = None) -> None:
        self._overview = overview
        self._error = error

    async def read_system_overview(self):
        if self._error is not None:
            raise self._error
        return self._overview


class _NoSystemOverviewClient:
    """A client from an older API release: no read_system_overview at all."""


async def test_system_overview_reader_stores_the_frame() -> None:
    from types import SimpleNamespace

    supplement = IdmWebSupplement(web_variant="nav10")
    overview = SimpleNamespace(heating_circuits=())

    result = await _read_optional_system_overview(_SystemOverviewStubClient(overview), supplement)

    assert result.system_overview is overview


async def test_system_overview_reader_tolerates_failures() -> None:
    supplement = IdmWebSupplement(web_variant="nav10")

    result = await _read_optional_system_overview(
        _SystemOverviewStubClient(error=RuntimeError("controller silent")), supplement
    )

    assert result.system_overview is None


async def test_system_overview_reader_skips_non_nav10() -> None:
    supplement = IdmWebSupplement(web_variant="nav20")

    result = await _read_optional_system_overview(_SystemOverviewStubClient(object()), supplement)

    assert result.system_overview is None


async def test_system_overview_reader_tolerates_older_api_clients() -> None:
    supplement = IdmWebSupplement(web_variant="nav10")

    result = await _read_optional_system_overview(_NoSystemOverviewClient(), supplement)

    assert result.system_overview is None


async def test_release_session_later_holds_the_reference_and_reports_failures(caplog) -> None:
    """The deferred session release must stay referenced and never fail silently.

    An unreferenced asyncio task can be garbage-collected mid-flight and its
    exception is never retrieved — Home Assistant reports that as a
    floating-task risk (#493 self-audit).
    """
    finished = asyncio.Event()

    async def failing_release() -> None:
        await asyncio.sleep(0)
        raise RuntimeError("session close failed")

    async def working_release() -> None:
        await asyncio.sleep(0)
        finished.set()

    web_data._release_session_later(failing_release)
    web_data._release_session_later(working_release)
    assert len(web_data._pending_session_releases) == 2

    await asyncio.wait_for(finished.wait(), 2)
    await asyncio.sleep(0)  # let the done callbacks discard the finished tasks
    assert web_data._pending_session_releases == set()
    assert "Could not release the IDM web client session" in caplog.text


class TestOptionalReaderRobustness:
    """Every optional Navigator reader must tolerate missing and failing clients."""

    async def test_clients_without_statistics_are_accepted_for_nav10(self) -> None:
        supplement = IdmWebSupplement(web_variant="nav10")

        assert await web_data._read_optional_statistics(SimpleNamespace(), supplement) is supplement

    async def test_clients_without_freshwater_are_accepted(self) -> None:
        supplement = IdmWebSupplement(web_variant="nav10")

        assert await web_data._read_optional_freshwater(SimpleNamespace(), supplement) is supplement

    async def test_a_non_numeric_freshwater_status_is_not_published_as_a_number(self) -> None:
        """A textual status info stays out of the numeric values, the frame still lands."""
        freshwater = SimpleNamespace(circulation_active=True, status="heiss")

        async def read_freshwater_overview():
            return freshwater

        client = SimpleNamespace(read_freshwater_overview=read_freshwater_overview)
        supplement = IdmWebSupplement(web_variant="nav10")

        result = await web_data._read_optional_freshwater(client, supplement)

        assert result.freshwater is freshwater
        assert result.sensor_values["dhw_circulation_active"].native_value == 1.0
        assert "dhw_status_info" not in result.sensor_values

    async def test_clients_without_status_are_accepted(self) -> None:
        supplement = IdmWebSupplement(web_variant="nav10")

        assert await web_data._read_optional_status(SimpleNamespace(), supplement) is supplement

    async def test_clients_without_nav20_statistics_are_accepted(self) -> None:
        supplement = IdmWebSupplement(web_variant="nav20")

        assert await web_data._read_optional_nav20_statistics(SimpleNamespace(), supplement) is supplement

    async def test_home_overview_frame_is_stored(self) -> None:
        overview = SimpleNamespace(mode_value=2, selectable_values=(0, 1, 2))

        async def read_home_overview():
            return overview

        client = SimpleNamespace(read_home_overview=read_home_overview)

        result = await web_data._read_optional_home_overview(client, IdmWebSupplement(web_variant="nav10"))

        assert result.home_overview is overview

    async def test_home_overview_failure_keeps_the_snapshot(self) -> None:
        async def read_home_overview():
            raise RuntimeError("home controller silent")

        client = SimpleNamespace(read_home_overview=read_home_overview)
        supplement = IdmWebSupplement(web_variant="nav10")

        assert await web_data._read_optional_home_overview(client, supplement) is supplement

    async def test_dhw_setpoint_failure_keeps_the_snapshot(self) -> None:
        async def read_setting_parameter(setting_id: str):
            raise RuntimeError("settings tree unavailable")

        client = SimpleNamespace(read_setting_parameter=read_setting_parameter)
        supplement = IdmWebSupplement(web_variant="nav10")

        assert await web_data._read_optional_dhw_setpoint(client, supplement) is supplement

    async def test_heatingcircuit_failure_keeps_the_snapshot(self) -> None:
        async def read_heatingcircuit(hc_id: str):
            raise RuntimeError("circuit controller silent")

        client = SimpleNamespace(read_heatingcircuit=read_heatingcircuit)
        supplement = IdmWebSupplement(web_variant="nav10")

        assert await web_data._read_optional_heatingcircuits(client, supplement) is supplement

    async def test_heatingcircuit_failure_mid_walk_keeps_the_snapshot(self) -> None:
        """A circuit list that answers but then dies must not leak a partial walk."""
        from idm_heatpump import IdmWebHeatingCircuit, IdmWebHeatingCircuitRef

        first = IdmWebHeatingCircuit(
            hc_id="A",
            mode_value=0,
            mode_parameter_id="HKA01",
            available_circuits=(IdmWebHeatingCircuitRef("A"), IdmWebHeatingCircuitRef("D")),
        )

        async def read_heatingcircuit(hc_id: str):
            if hc_id == "A":
                return first
            raise RuntimeError("circuit D silent")

        client = SimpleNamespace(read_heatingcircuit=read_heatingcircuit)
        supplement = IdmWebSupplement(web_variant="nav10")

        assert await web_data._read_optional_heatingcircuits(client, supplement) is supplement

    async def test_a_stuck_home_detail_read_is_bounded(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """A home/detail read that never answers must not stall the supplement."""
        monkeypatch.setattr(web_data, "WEB_READ_TIMEOUT", 0.01)

        async def read_home_detail():
            await asyncio.sleep(30)

        client = SimpleNamespace(read_home_detail=read_home_detail)
        supplement = IdmWebSupplement(web_variant="nav10")

        assert await web_data._read_optional_demand_reason(client, supplement) is supplement

    async def test_home_detail_frame_is_stored(self) -> None:
        from idm_heatpump import IdmWebHomeDetail

        detail = IdmWebHomeDetail(demand_reasons=())

        async def read_home_detail():
            return detail

        client = SimpleNamespace(read_home_detail=read_home_detail)

        result = await web_data._read_optional_demand_reason(client, IdmWebSupplement(web_variant="nav10"))

        assert result.demand_reason is detail


class TestStatisticValueNormalisation:
    def test_unparseable_heat_quantities_have_no_numeric_value(self) -> None:
        value = web_data._statistic_sensor_value("--")

        assert value == IdmWebSensorValue(value="--", native_value=None, unit="kWh")

    def test_a_non_finite_statistic_has_no_numeric_value(self) -> None:
        """An overflow to infinity (or NaN) must not become a numeric kWh sensor."""
        value = web_data._statistic_sensor_value("inf")

        assert value == IdmWebSensorValue(value="inf", native_value=None, unit="kWh")
        assert web_data._statistic_sensor_value(float("nan")).native_value is None


async def test_web_counter_sentinel_and_recovery(monkeypatch: pytest.MonkeyPatch) -> None:
    base = _nav10_base_data()
    client = _FakeWebClient(base)
    _install_fake_clients(monkeypatch, client)
    for reading in ("4188.3", "-1", "4188.4", "0"):
        base.simple_values = {
            "runtime_heating_hours": reading,
            "switch_cycles_stage_1": "-1",
            "controller_online_hours": "---",
            "outside_air_temperature": "-1",
        }
        result = await async_read_web_supplement("192.0.2.10", "1234")
        assert result is not None
        if reading == "-1":
            assert "runtime_heating_hours" not in result.sensor_values
            assert "runtime_heating_hours" not in result.values
        else:
            assert result.sensor_values["runtime_heating_hours"].native_value == float(reading)
        assert "switch_cycles_stage_1" not in result.sensor_values
        assert "controller_online_hours" not in result.sensor_values
        assert result.sensor_values["outside_air_temperature"].native_value == -1


@pytest.mark.parametrize("mode", ["heating", "hotwater"])
def test_web_lifetime_counter_across_midnight(monkeypatch: pytest.MonkeyPatch, mode: str) -> None:
    total_key, today_key = f"heat_quantity_{mode}_total", f"heat_quantity_{mode}_today"

    def sample(total: float, today: float) -> IdmWebSupplement:
        values = {total_key: str(total), today_key: str(today)}
        return IdmWebSupplement(
            web_variant="nav10",
            values=values,
            sensor_values={k: IdmWebSensorValue(v, float(v), "kWh") for k, v in values.items()},
        )

    monkeypatch.setattr(web_data.dt_util, "now", lambda: datetime(2026, 11, 26, 23, 59))
    previous = sample(28826.14, 139.83)
    spike = sample(28965.97, 139.83)
    cold_start = web_data.guard_heat_quantity_rollover(spike, None)
    assert total_key not in cold_start.sensor_values and total_key not in cold_start.values
    assert cold_start.sensor_values[today_key].native_value == 139.83
    for incoming, expected in (
        (spike, 28826.14),
        (sample(28965.97, 0), 28826.14),
        (sample(28826.14, 0), 28826.14),
        (sample(28826.25, 0.11), 28826.25),
    ):
        previous = web_data.guard_heat_quantity_rollover(incoming, previous)
        assert previous.sensor_values[total_key].native_value == expected
        assert float(previous.values[total_key]) == expected
        assert previous.values[today_key] == incoming.values[today_key]
    monkeypatch.setattr(web_data.dt_util, "now", lambda: datetime(2026, 11, 27, 0, 5))
    recovered = sample(28827.2, 1.06)
    assert web_data.guard_heat_quantity_rollover(recovered, cold_start) is recovered


def test_heat_quantity_rollover_leaves_other_variants_untouched() -> None:
    """Only the Navigator 10 web counters have the midnight rollover hazard."""
    nav20 = IdmWebSupplement(web_variant="nav20")

    assert web_data.guard_heat_quantity_rollover(nav20, None) is nav20


class TestApiSymbolFallbacks:
    """The readers must keep working on API releases without the newer symbols."""

    def test_authentication_detection_survives_a_missing_api_symbol(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delattr(idm_heatpump, "IdmWebAuthenticationError")

        # The class-name check still recognizes an authentication rejection.
        assert web_data._is_authentication_error(IdmWebAuthenticationError("pin rejected")) is True
        assert web_data._is_authentication_error(RuntimeError("unrelated")) is False

    def test_web_pin_configured_assumes_a_pin_without_the_api_symbol(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delattr(idm_heatpump, "web_pin_configured")

        assert web_pin_configured(" 1234 ") is True

    def test_the_dual_label_sensor_map_import_is_optional(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """An API release without the web module must not break the import-time hook."""
        from idm_heatpump.web import SENSOR_NAME_MAP

        snapshot = dict(SENSOR_NAME_MAP)
        monkeypatch.setitem(sys.modules, "idm_heatpump.web", None)

        web_data._register_dual_label_sensors()

        assert dict(SENSOR_NAME_MAP) == snapshot
        # The disabled-endpoint codes stay "not configured" without the API.
        assert web_pin_configured("0") is False

    def test_wrong_variant_detection_survives_a_missing_api_symbol(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delattr(idm_heatpump, "IdmWebResponseError")

        class ClientConnectorError(Exception):
            """Fake transport error name from the fallback list."""

        assert web_data._is_wrong_variant_error(ClientConnectorError("refused")) is True
        assert web_data._is_wrong_variant_error(RuntimeError("unrelated")) is False


class TestSessionHandling:
    def test_a_factory_without_an_inspectable_signature_gets_no_session(self) -> None:
        assert web_data._session_factory_supports_session(min) is False

    def test_no_ip_cookie_session_without_aiohttp(self, monkeypatch: pytest.MonkeyPatch) -> None:
        import sys

        monkeypatch.setitem(sys.modules, "aiohttp", None)

        assert web_data._create_ip_cookie_session("192.168.1.50") is None

    async def test_unsafe_cookie_jar_is_an_aiohttp_jar(self) -> None:
        import aiohttp

        jar = web_data._unsafe_cookie_jar()

        assert isinstance(jar, aiohttp.CookieJar)


class TestWebToRegisterAliases:
    def test_known_web_values_bridge_to_register_names(self) -> None:
        assert web_data.web_to_register_value("flow_temperature") == "hp_flow_temp"
        assert web_data.web_to_register_value("water_temp_top") == "dhw_temp_top"
        assert web_data.web_to_register_value("compressor_1") == "compressor_status_1"

    def test_intermediate_circuit_values_are_not_modbus_aliases(self) -> None:
        """#887: only the explicit web-only bridge can use the separate loop as a proxy."""
        assert web_data.web_to_register_value("intermediate_flow_temperature") is None
        assert web_data.web_to_register_value("intermediate_return_temperature") is None

    def test_heating_circuit_web_values_bridge_per_circuit(self) -> None:
        assert web_data.web_to_register_value("flow_temp_HK_D") == "hc_d_flow_temp"
        assert web_data.web_to_register_value("room_temperature_HK_A") == "hc_a_room_temp"

    def test_unknown_values_do_not_bridge(self) -> None:
        assert web_data.web_to_register_value("mysterious_value") is None


def test_a_hint_naming_both_generations_picks_no_variant() -> None:
    """A hint that names Navigator 2 and Navigator 10 is ambiguous, not wrong."""
    assert _preferred_web_variant("Navigator 2.0 und Navigator 10") is None


def test_merge_model_info_without_a_web_supplement() -> None:
    assert merge_model_info("Navigator 10", "1.2", None) == ("Navigator 10", "1.2")


def test_model_name_falls_back_to_the_heatpump_model() -> None:
    supplement = IdmWebSupplement(heatpump_model="TERRA SWC 6-17")

    assert supplement.model_name == "TERRA SWC 6-17"


def test_dual_label_sensors_registered_in_sensor_name_map() -> None:
    """Dual-label sensors map to their own intermediate-circuit value keys.

    Mapping B33/B113 onto ``flow_temperature`` made ``sensor.py`` suppress the
    entities whenever a Modbus connection is active (issue #598 field report:
    the sensors vanished on v0.23.2-b3 with Modbus enabled). The library
    itself ships that mapping since idm-heatpump-api 2.14.5b2, so the
    registration must override it — seed the library value first to keep the
    test meaningful on every API pin.
    """
    from idm_heatpump.web import SENSOR_NAME_MAP

    SENSOR_NAME_MAP["B33/B113"] = "flow_temperature"
    SENSOR_NAME_MAP["B34/B114"] = "return_temperature"

    web_data._register_dual_label_sensors()
    assert SENSOR_NAME_MAP.get("B33/B113") == "intermediate_flow_temperature"
    assert SENSOR_NAME_MAP.get("B34/B114") == "intermediate_return_temperature"


async def test_unavailable_circuit_does_not_discard_other_web_circuits() -> None:
    from idm_heatpump import IdmWebHeatingCircuit, IdmWebHeatingCircuitRef, IdmWebHeatingCircuitUnavailableError

    first = IdmWebHeatingCircuit(
        hc_id="A", available_circuits=(IdmWebHeatingCircuitRef(hc_id="D"), IdmWebHeatingCircuitRef(hc_id="E"))
    )

    async def read(hc_id: str):
        if hc_id == "D":
            raise IdmWebHeatingCircuitUnavailableError("D")
        return first if hc_id == "A" else IdmWebHeatingCircuit(hc_id=hc_id)

    client = SimpleNamespace(read_heatingcircuit=read)
    result = await web_data._read_optional_heatingcircuits(client, IdmWebSupplement(web_variant="nav10"))
    assert [item.hc_id for item in result.heating_circuits] == ["A", "E"]
    assert result.unavailable_heating_circuits == ("D",)


async def test_first_circuit_unavailable_never_invents_a_control() -> None:
    from idm_heatpump import IdmWebHeatingCircuitUnavailableError

    async def read(hc_id: str):
        raise IdmWebHeatingCircuitUnavailableError(hc_id)

    result = await web_data._read_optional_heatingcircuits(
        SimpleNamespace(read_heatingcircuit=read), IdmWebSupplement(web_variant="nav10")
    )
    assert result.heating_circuits == ()
    assert result.unavailable_heating_circuits == tuple("ABCDEFG")


async def test_circuit_discovery_continues_when_a_is_missing() -> None:
    from idm_heatpump import IdmWebHeatingCircuit, IdmWebHeatingCircuitRef, IdmWebHeatingCircuitUnavailableError

    requested = []

    async def read(hc_id: str):
        requested.append(hc_id)
        if hc_id in "ABC":
            raise IdmWebHeatingCircuitUnavailableError(hc_id)
        if hc_id == "E":
            raise IdmWebHeatingCircuitUnavailableError(hc_id)
        return IdmWebHeatingCircuit(hc_id=hc_id, available_circuits=(IdmWebHeatingCircuitRef(hc_id="E"),))

    supplement = IdmWebSupplement(web_variant="nav10")
    result = await web_data._read_optional_heatingcircuits(SimpleNamespace(read_heatingcircuit=read), supplement)
    assert requested == list("ABCDE")
    assert [circuit.hc_id for circuit in result.heating_circuits] == ["D"]
    assert result.unavailable_heating_circuits == tuple("ABCE")


@pytest.mark.parametrize(("raw", "expected"), [("-1%", None), ("0%", 0.0), ("42%", 42.0)])
def test_station_pump_percentage_ignores_only_the_negative_marker(raw: str, expected: float | None) -> None:
    key = "hotwater_station_pump_percentage"
    data = SimpleNamespace(simple_values={key: raw}, values={key: raw})
    supplement = web_data._normalize_web_data(data, "nav10")
    if expected is None:
        assert key not in supplement.values
        assert key not in supplement.sensor_values
    else:
        assert supplement.sensor_values[key].native_value == expected


@pytest.mark.parametrize(("raw", "expected"), [("-1%", None), ("0%", 0.0), ("35.5%", 35.5)])
def test_diff_temp_pump_signal_ignores_only_the_negative_marker(raw: str, expected: float | None) -> None:
    """The M88 off sentinel is -1 %, exactly like the station pump (issue #750)."""
    key = "diff_temp_pump_signal"
    data = SimpleNamespace(simple_values={key: raw}, values={key: raw})
    supplement = web_data._normalize_web_data(data, "nav10")
    if expected is None:
        assert key not in supplement.values
        assert key not in supplement.sensor_values
    else:
        assert supplement.sensor_values[key].native_value == expected


async def test_system_overview_reader_adds_differential_temperature_values() -> None:
    """The structured diffTempControl block flows into the sensor_values pipeline.

    Issue #750 capture: temperatures.buffer is the B84 sensor (20.1 matches
    its setting-table row), reference the other side of the regulated delta
    and pumpActive the M88 pump state.
    """
    overview = SimpleNamespace(
        heating_circuits=(),
        diff_temp_buffer_temperature=20.1,
        diff_temp_reference_temperature=40.3,
        diff_temp_pump_active=False,
    )

    result = await web_data._read_optional_system_overview(
        _SystemOverviewStubClient(overview), IdmWebSupplement(web_variant="nav10")
    )

    assert result.system_overview is overview
    assert result.sensor_values["diff_temp_buffer_temp"].native_value == 20.1
    assert result.sensor_values["diff_temp_buffer_temp"].unit == "°C"
    assert result.sensor_values["diff_temp_reference_temp"].native_value == 40.3
    assert result.sensor_values["diff_temp_reference_temp"].unit == "°C"
    assert result.sensor_values["diff_temp_pump_active"].value == "off"
    assert result.sensor_values["diff_temp_pump_active"].native_value == 0.0


async def test_system_overview_reader_pump_active_maps_to_on() -> None:
    overview = SimpleNamespace(
        heating_circuits=(),
        diff_temp_buffer_temperature=None,
        diff_temp_reference_temperature=None,
        diff_temp_pump_active=True,
    )

    result = await web_data._read_optional_system_overview(
        _SystemOverviewStubClient(overview), IdmWebSupplement(web_variant="nav10")
    )

    assert result.sensor_values["diff_temp_pump_active"].value == "on"
    assert result.sensor_values["diff_temp_pump_active"].native_value == 1.0
    assert "diff_temp_buffer_temp" not in result.sensor_values


async def test_system_overview_reader_without_diff_temp_fields_adds_nothing() -> None:
    """An overview object from an older API release injects no diff-temp values."""
    overview = SimpleNamespace(heating_circuits=())

    result = await web_data._read_optional_system_overview(
        _SystemOverviewStubClient(overview), IdmWebSupplement(web_variant="nav10")
    )

    assert "diff_temp_buffer_temp" not in result.sensor_values
    assert "diff_temp_reference_temp" not in result.sensor_values
    assert "diff_temp_pump_active" not in result.sensor_values


# ---------------------------------------------------------------------------
# Hot-water setpoint definition (#804)
# ---------------------------------------------------------------------------

UNAVAILABLE_NOTE = "no setting item found for setting id [13256]!"


def _dhw_parameter(value: int = 48) -> IdmWebSettingParameter:
    return IdmWebSettingParameter(
        setting_id="13256",
        name="N2_HOT_WATER_DESIRED_TEMP",
        param="FW030",
        value=value,
        min_value=30,
        max_value=60,
        increment="0.5",
    )


class _LegacySetpointClient:
    """A client of an API without the by-name read: only the fixed-ID read exists."""

    def __init__(self, answer: object) -> None:
        self.answer = answer
        self.asks: list[str] = []

    async def read_setting_parameter(self, setting_id: str):
        self.asks.append(setting_id)
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


class _SetpointClient(_LegacySetpointClient):
    """Answers the by-name read and the fixed-ID read with the same thing."""

    async def read_dhw_setpoint_setting(self):
        self.asks.append("by name")
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


class _SlottedSetpointClient:
    """Cannot be referenced weakly, so the latch cannot hold it."""

    __slots__ = ("answer", "asks")

    def __init__(self, answer: Exception) -> None:
        self.answer = answer
        self.asks = 0

    async def read_dhw_setpoint_setting(self):
        self.asks += 1
        raise self.answer


class _UnavailableSetpointFakeClient(_FakeWebClient):
    def __init__(self, data, unavailable: Exception) -> None:
        super().__init__(data)
        self.unavailable = unavailable
        self.asks = 0

    async def read_dhw_setpoint_setting(self):
        self.asks += 1
        raise self.unavailable


class TestDhwSetpointRead:
    async def test_the_definition_read_locates_the_item_by_name(self) -> None:
        client = _SetpointClient(_dhw_parameter())

        result = await web_data._read_optional_dhw_setpoint(client, IdmWebSupplement(web_variant="nav10"))

        assert result.dhw_setpoint == _dhw_parameter()
        assert client.asks == ["by name"]

    async def test_a_client_without_the_definition_read_falls_back_to_the_fixed_id(self) -> None:
        client = _LegacySetpointClient(_dhw_parameter())

        result = await web_data._read_optional_dhw_setpoint(client, IdmWebSupplement(web_variant="nav10"))

        assert result.dhw_setpoint == _dhw_parameter()
        assert client.asks == ["13256"]

    async def test_a_definition_that_is_not_freshwater_is_ignored(self) -> None:
        client = _SetpointClient(IdmWebSettingParameter(setting_id="13256", param="FW028", value=50))

        result = await web_data._read_optional_dhw_setpoint(client, IdmWebSupplement(web_variant="nav10"))

        assert result.dhw_setpoint is None

    @pytest.mark.parametrize("reason", ["not_found", "not_accessible", "not_a_detail_item"])
    async def test_an_unavailable_setting_is_asked_once_per_client(self, caplog, reason: str) -> None:
        error = IdmWebSettingUnavailableError("13256", reason, UNAVAILABLE_NOTE)
        client = _SetpointClient(error)
        supplement = IdmWebSupplement(web_variant="nav10")

        with caplog.at_level(logging.INFO, logger="custom_components.idm_heatpump.web_data"):
            assert await web_data._read_optional_dhw_setpoint(client, supplement) is supplement
            assert await web_data._read_optional_dhw_setpoint(client, supplement) is supplement

        assert client.asks == ["by name"]
        messages = [record.message for record in caplog.records if "hot-water setpoint" in record.message]
        assert len(messages) == 1
        assert f"({reason})" in messages[0]

    async def test_the_latch_dies_with_the_client(self) -> None:
        error = IdmWebSettingUnavailableError("13256", "not_found", UNAVAILABLE_NOTE)
        first = _SetpointClient(error)
        second = _SetpointClient(error)
        supplement = IdmWebSupplement(web_variant="nav10")

        await web_data._read_optional_dhw_setpoint(first, supplement)
        await web_data._read_optional_dhw_setpoint(first, supplement)
        # A rebuilt client — reconnect or entry reload — asks once more.
        await web_data._read_optional_dhw_setpoint(second, supplement)

        assert first.asks == ["by name"]
        assert second.asks == ["by name"]

    async def test_a_generic_response_error_is_latched_as_well(self, caplog) -> None:
        """An API without the dedicated error raises the generic one for the same answer."""
        client = _LegacySetpointClient(IdmWebResponseError("Navigator 10 response does not contain settingDetail"))
        supplement = IdmWebSupplement(web_variant="nav10")

        with caplog.at_level(logging.INFO, logger="custom_components.idm_heatpump.web_data"):
            await web_data._read_optional_dhw_setpoint(client, supplement)
            await web_data._read_optional_dhw_setpoint(client, supplement)

        assert client.asks == ["13256"]
        messages = [record.message for record in caplog.records if "hot-water setpoint" in record.message]
        assert len(messages) == 1
        assert "(unexpected response)" in messages[0]

    async def test_a_transport_failure_is_retried_on_the_next_cycle(self, caplog) -> None:
        client = _SetpointClient(IdmWebWebSocketError("Navigator 10 websocket was closed by the device"))
        supplement = IdmWebSupplement(web_variant="nav10")

        with caplog.at_level(logging.DEBUG, logger="custom_components.idm_heatpump.web_data"):
            assert await web_data._read_optional_dhw_setpoint(client, supplement) is supplement
            assert await web_data._read_optional_dhw_setpoint(client, supplement) is supplement

        assert client.asks == ["by name", "by name"]
        assert sum(1 for record in caplog.records if record.exc_info) == 2
        assert not any(record.levelno >= logging.INFO for record in caplog.records)

    async def test_a_client_that_cannot_be_held_weakly_is_asked_again(self) -> None:
        client = _SlottedSetpointClient(IdmWebSettingUnavailableError("13256", "not_found", UNAVAILABLE_NOTE))
        supplement = IdmWebSupplement(web_variant="nav10")

        await web_data._read_optional_dhw_setpoint(client, supplement)
        await web_data._read_optional_dhw_setpoint(client, supplement)

        assert client.asks == 2

    async def test_a_pooled_client_is_asked_once_across_polls(self, monkeypatch: pytest.MonkeyPatch) -> None:
        client = _UnavailableSetpointFakeClient(
            _nav10_base_data(), IdmWebSettingUnavailableError("13256", "not_found", UNAVAILABLE_NOTE)
        )
        _install_fake_clients(monkeypatch, client)
        pool = IdmWebClientPool()

        first = await async_read_web_supplement("192.0.2.10", "1234", client_pool=pool)
        second = await async_read_web_supplement("192.0.2.10", "1234", client_pool=pool)

        assert first is not None and first.dhw_setpoint is None
        assert second is not None and second.dhw_setpoint is None
        assert client.asks == 1

    async def test_a_pooled_client_that_serves_the_setting_is_read_on_every_poll(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        class _Serving(_FakeWebClient):
            def __init__(self, data) -> None:
                super().__init__(data)
                self.asks = 0

            async def read_dhw_setpoint_setting(self):
                self.asks += 1
                return _dhw_parameter()

        client = _Serving(_nav10_base_data())
        _install_fake_clients(monkeypatch, client)
        pool = IdmWebClientPool()

        first = await async_read_web_supplement("192.0.2.10", "1234", client_pool=pool)
        second = await async_read_web_supplement("192.0.2.10", "1234", client_pool=pool)

        assert first is not None and first.dhw_setpoint == _dhw_parameter()
        assert second is not None and second.dhw_setpoint == _dhw_parameter()
        assert client.asks == 2

    @pytest.mark.parametrize("variant", ["nav20", None])
    async def test_other_variants_never_ask(self, variant) -> None:
        client = _SetpointClient(_dhw_parameter())
        supplement = IdmWebSupplement(web_variant=variant)

        assert await web_data._read_optional_dhw_setpoint(client, supplement) is supplement
        assert client.asks == []


# ---------------------------------------------------------------------------
# Hot water station detection (#809)
# ---------------------------------------------------------------------------


class _Client:
    """A web client double that can be referenced weakly, like the real one."""

    def __init__(self, read_settings_tree=None) -> None:
        if read_settings_tree is not None:
            self.read_settings_tree = read_settings_tree


def _tree_item(name: str, type_: str = "hparam", setting_id: str = "1") -> object:
    from idm_heatpump import IdmWebSettingItem

    return IdmWebSettingItem(setting_id=setting_id, name=name, type=type_, index=1)


def _settings_tree(*items: object, complete: bool = True) -> object:
    from idm_heatpump import IdmWebSettingPage, IdmWebSettingsTree

    return IdmWebSettingsTree(
        pages=(IdmWebSettingPage(setting_id="-1", name="N2_SETTINGS", items=tuple(items)),),
        truncated=not complete,
    )


STATION_PAGE = _tree_item("N2_HWS_3", "sub", "13231")
STATION_SETPOINT = _tree_item("N2_HOT_WATER_DESIRED_TEMP", "hparam", "13256")
STATION_INFO = _tree_item("N2_HWS_INFO", "info", "13259")
TANK_CHARGE = _tree_item("N2_HOTWATER_MAX_TEMP", "hparam", "9948")


class TestHotwaterStationDetection:
    def test_the_tree_rule_counts_the_station_page_and_its_setpoint(self) -> None:
        assert web_data._tree_shows_hotwater_station(_settings_tree(STATION_PAGE))
        assert web_data._tree_shows_hotwater_station(_settings_tree(STATION_SETPOINT))
        assert web_data._tree_shows_hotwater_station(_settings_tree(TANK_CHARGE, STATION_PAGE))

    def test_a_storage_tank_alone_is_no_station(self) -> None:
        assert not web_data._tree_shows_hotwater_station(_settings_tree(TANK_CHARGE))
        assert not web_data._tree_shows_hotwater_station(_settings_tree())

    def test_the_stations_information_entry_decides_nothing(self) -> None:
        """Whether a plant without a station lists N2_HWS_INFO is not known, so it never counts."""
        assert not web_data._tree_shows_hotwater_station(_settings_tree(STATION_INFO))
        assert not web_data._tree_shows_hotwater_station(_settings_tree(TANK_CHARGE, STATION_INFO))
        # Only a page of the station family counts, not any item with the prefix.
        assert not web_data._tree_shows_hotwater_station(_settings_tree(_tree_item("N2_HWS_3", "info", "13231")))

    def test_only_a_complete_negative_answer_counts_as_absent(self) -> None:
        assert web_data.hotwater_station_absent(None) is False
        assert web_data.hotwater_station_absent(IdmWebSupplement()) is False
        assert web_data.hotwater_station_absent(IdmWebSupplement(hotwater_station=True)) is False
        assert web_data.hotwater_station_absent(IdmWebSupplement(hotwater_station=False)) is True

    async def test_a_served_setpoint_is_a_station_and_needs_no_tree(self) -> None:
        asks: list[int] = []

        async def read_settings_tree() -> object:
            asks.append(1)
            return _settings_tree(TANK_CHARGE)

        client = _Client(read_settings_tree=read_settings_tree)
        supplement = IdmWebSupplement(web_variant="nav10", dhw_setpoint=_dhw_parameter())

        result = await web_data._read_optional_hotwater_station(client, supplement)

        assert result.hotwater_station is True
        assert asks == []

    async def test_a_complete_tree_without_a_station_is_logged_once_per_client(self, caplog) -> None:
        client = _Client(read_settings_tree=self._tree(TANK_CHARGE))
        supplement = IdmWebSupplement(web_variant="nav10")

        with caplog.at_level(logging.INFO, logger="custom_components.idm_heatpump.web_data"):
            first = await web_data._read_optional_hotwater_station(client, supplement)
            second = await web_data._read_optional_hotwater_station(client, supplement)

        assert first.hotwater_station is False
        assert second.hotwater_station is False
        messages = [record.message for record in caplog.records if "hot water station" in record.message]
        assert len(messages) == 1
        assert "left out on this plant" in messages[0]

    async def test_a_client_that_cannot_be_held_weakly_is_reported_again(self, caplog) -> None:
        """Without a weak reference the fact cannot be remembered; nothing leaks instead."""

        class _Slotted:
            __slots__ = ("read_settings_tree",)

        client = _Slotted()
        client.read_settings_tree = self._tree(TANK_CHARGE)
        supplement = IdmWebSupplement(web_variant="nav10")

        with caplog.at_level(logging.INFO, logger="custom_components.idm_heatpump.web_data"):
            first = await web_data._read_optional_hotwater_station(client, supplement)
            await web_data._read_optional_hotwater_station(client, supplement)

        assert first.hotwater_station is False
        assert sum(1 for record in caplog.records if "hot water station" in record.message) == 2

    async def test_a_tree_with_the_station_page_is_not_logged(self, caplog) -> None:
        client = _Client(read_settings_tree=self._tree(TANK_CHARGE, STATION_PAGE))

        with caplog.at_level(logging.INFO, logger="custom_components.idm_heatpump.web_data"):
            result = await web_data._read_optional_hotwater_station(client, IdmWebSupplement(web_variant="nav10"))

        assert result.hotwater_station is True
        assert not any("hot water station" in record.message for record in caplog.records)

    async def test_an_incomplete_tree_leaves_the_flag_unset(self, caplog) -> None:
        client = _Client(read_settings_tree=self._tree(TANK_CHARGE, complete=False))

        with caplog.at_level(logging.INFO, logger="custom_components.idm_heatpump.web_data"):
            result = await web_data._read_optional_hotwater_station(client, IdmWebSupplement(web_variant="nav10"))

        assert result.hotwater_station is None
        assert not any("hot water station" in record.message for record in caplog.records)

    async def test_a_failed_tree_read_leaves_the_flag_unset(self, caplog) -> None:
        async def read_settings_tree() -> object:
            raise RuntimeError("settings tree unavailable")

        with caplog.at_level(logging.DEBUG, logger="custom_components.idm_heatpump.web_data"):
            result = await web_data._read_optional_hotwater_station(
                _Client(read_settings_tree=read_settings_tree), IdmWebSupplement(web_variant="nav10")
            )

        assert result.hotwater_station is None
        assert any(record.exc_info for record in caplog.records)
        assert not any(record.levelno >= logging.INFO for record in caplog.records)

    async def test_clients_without_the_tree_read_leave_the_flag_unset(self) -> None:
        result = await web_data._read_optional_hotwater_station(_Client(), IdmWebSupplement(web_variant="nav10"))

        assert result.hotwater_station is None

    async def test_other_variants_are_untouched(self) -> None:
        for variant in ("nav20", None):
            supplement = IdmWebSupplement(web_variant=variant)
            assert await web_data._read_optional_hotwater_station(_Client(), supplement) is supplement

    @staticmethod
    def _tree(*items: object, complete: bool = True):
        async def read_settings_tree() -> object:
            return _settings_tree(*items, complete=complete)

        return read_settings_tree


class TestHotwaterStationInSupplement:
    async def test_a_plant_without_a_station_is_flagged_on_every_poll(self, monkeypatch: pytest.MonkeyPatch) -> None:
        class _TankOnly(_UnavailableSetpointFakeClient):
            def __init__(self, data) -> None:
                super().__init__(data, IdmWebSettingUnavailableError("13256", "not_found", UNAVAILABLE_NOTE))
                self.tree_reads = 0

            async def read_settings_tree(self):
                self.tree_reads += 1
                return _settings_tree(TANK_CHARGE, STATION_INFO)

        client = _TankOnly(_nav10_base_data())
        _install_fake_clients(monkeypatch, client)
        pool = IdmWebClientPool()

        first = await async_read_web_supplement("192.0.2.10", "1234", client_pool=pool)
        second = await async_read_web_supplement("192.0.2.10", "1234", client_pool=pool)

        assert first is not None and first.hotwater_station is False
        assert second is not None and second.hotwater_station is False
        assert client.tree_reads == 2
        assert len(first.sensor_values) == len(second.sensor_values)

    async def test_a_plant_with_a_station_never_reads_the_tree(self, monkeypatch: pytest.MonkeyPatch) -> None:
        class _WithStation(_FakeWebClient):
            def __init__(self, data) -> None:
                super().__init__(data)
                self.tree_reads = 0

            async def read_dhw_setpoint_setting(self):
                return _dhw_parameter()

            async def read_settings_tree(self):
                self.tree_reads += 1
                return _settings_tree(TANK_CHARGE)

        client = _WithStation(_nav10_base_data())
        _install_fake_clients(monkeypatch, client)

        result = await async_read_web_supplement("192.0.2.10", "1234")

        assert result is not None and result.hotwater_station is True
        assert result.dhw_setpoint == _dhw_parameter()
        assert client.tree_reads == 0

    async def test_a_client_without_tree_support_leaves_the_flag_unset(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        nav10 = _FakeWebClient(_nav10_base_data())
        _install_fake_clients(monkeypatch, nav10)

        result = await async_read_web_supplement("192.0.2.10", "1234")

        assert result is not None and result.hotwater_station is None


@pytest.mark.parametrize("station", [True, False])
async def test_nav10_donations_station_visibility_is_plant_specific(station: bool) -> None:
    items = [_tree_item("N2_HW_CIRCULATION", "sub"), _tree_item("N2_DHW_HEATING", "sub")]
    if station:
        items.extend([STATION_PAGE, STATION_SETPOINT])

    async def read_settings_tree():
        return _settings_tree(*items)

    client = _Client(read_settings_tree=read_settings_tree)
    # Both controllers report tank charging. Station visibility is independent.
    supplement = IdmWebSupplement(web_variant="nav10", values={"water_temp_top": "51.0"})
    result = await web_data._read_optional_hotwater_station(client, supplement)
    assert result.hotwater_station is station
    assert result.values["water_temp_top"] == "51.0"
    assert "water_temp_top" not in web_data.HOTWATER_STATION_VALUE_KEYS


def test_http_pro_zone_evidence_is_independent_of_controller_and_circuit_order() -> None:
    from custom_components.idm_heatpump.diagnostics import _web_supplement_diagnostics

    data = SimpleNamespace(navigator_version="Navigator 2.0", navigator_pro_zones_observed=True)
    supplement = web_data._normalize_web_data(data, "nav20")
    assert supplement.model_name == "Navigator 2.0"
    assert _web_supplement_diagnostics(SimpleNamespace(web_supplement=supplement))["navigator_pro_zones_observed"]
    assert not web_data._normalize_web_data(data, "nav10").navigator_pro_zones_observed
    assert web_data.web_to_register_value("flow_setpoint_HK_A") == "hc_a_setpoint_flow_temp"
    assert web_data.web_to_register_value("flow_setpoint_HK_C") == "hc_c_setpoint_flow_temp"
    assert web_data.web_to_register_value("flow_setpoint_HK_X") is None


@pytest.mark.parametrize(
    ("variant", "circuit_id", "parameter", "mode", "keys", "expected"),
    [
        ("nav10", "C", "HKC01", 3, (0, 1, 2, 3, 4), False),
        ("nav10", "C", "HKC01", 3, (0, 1, 2, 3, 4, 5), True),
        ("nav10", "A", "HKA01", 2, (0, 1, 2), None),
        ("nav10", "C", "HKA01", 2, (0, 1, 2), None),
        ("nav10", "C", "HKC01", 2, (), None),
        ("nav10", "C", "HKC01", 2, (2,), None),
        ("nav10", "C", "HKC01", 2, (0, 1, 2), False),
        ("nav10", "C", "HKC01", 5, (0, 1, 2), None),
        ("nav20", "C", "HKC01", 2, (0, 1, 2), None),
    ],
)
def test_manual_cooling_offered_uses_matching_explicit_chooselist(variant, circuit_id, parameter, mode, keys, expected):
    from idm_heatpump import IdmWebHeatingCircuit, IdmWebHeatingCircuitChoice

    circuit = IdmWebHeatingCircuit(
        hc_id=circuit_id,
        mode_parameter_id=parameter,
        mode_value=mode,
        mode_options=tuple(IdmWebHeatingCircuitChoice(key=key) for key in keys),
    )
    supplement = IdmWebSupplement(web_variant=variant, heating_circuits=(circuit,))
    assert web_data.manual_cooling_offered(supplement, "c") is expected
    assert web_data.manual_cooling_offered(None, "c") is None
