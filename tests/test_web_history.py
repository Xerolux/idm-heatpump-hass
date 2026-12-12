"""Tests for the logged-history and statistic-history reads (Navigator 10 WebSocket)."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC
from unittest.mock import AsyncMock, MagicMock
from zoneinfo import ZoneInfo

import pytest
from homeassistant.exceptions import HomeAssistantError
from idm_heatpump import (
    NAVIGATOR10_GRAPH_MAX_FROM_SECONDS,
    NAVIGATOR10_STATISTIC_HEAT_QUANTITIES,
    NAVIGATOR10_STATISTIC_PERIOD_WEEKLY,
    NAVIGATOR10_STATISTIC_RUNTIME_HEATPUMP,
    IdmNavigator10WebClient,
    IdmWebGraph,
    IdmWebGraphChannel,
    IdmWebResponseError,
    IdmWebStatisticRow,
    IdmWebStatisticSeries,
    parse_navigator_graph_response,
    parse_navigator_statistic_series_response,
)

from custom_components.idm_heatpump.coordinator import IdmCoordinator
from custom_components.idm_heatpump.web_data import IdmWebClientPool
from custom_components.idm_heatpump.web_history import (
    LOGGED_HISTORY_WINDOWS,
    STATISTIC_BLOCKS,
    STATISTIC_PERIODS,
    logged_history_response,
    raw_log_iso,
    read_logged_history,
    read_statistic_history,
    statistic_history_response,
)

# Live shape of a graph/detail answer on a Navigator 10 (2026-12-04), shortened.
GRAPH_DETAIL = json.dumps(
    {
        "remoteSessionId": "x",
        "graphDetail": {
            "channels": [
                {
                    "data": {"849710000": 1.25, "849720000": -0.5},
                    "id": 1,
                    "info": {
                        "bm": "B32",
                        "group": 1,
                        "id": 1,
                        "name": "T25x_AIN_TAUS",
                        "type": "line",
                        "unit": "N2_GRAD",
                    },
                    "originalName": "Außentemperatur",
                },
                {
                    "data": {"849710000": 1, "849718000": 0},
                    "id": 10001,
                    "info": {"bm": "", "id": 10001, "name": "N2_HEATING", "type": "binary", "unit": ""},
                },
            ],
            "graphs": [{"id": 1, "name": "System"}, {"id": 100, "name": "Leistung"}],
            "name": "System",
            "navigation": {"from": 849648000, "step": 0, "to": 849720000},
            "userLevel": 0,
        },
    }
)

STATISTIC_WEEKLY = json.dumps(
    {
        "statisticDetail": {
            "data": {
                "typeDict": {"heating": "N2_HEATING", "priority": "N2_HOTWATER"},
                "weekly": [
                    {"date": "2026-12-04", "heating": 97.17, "idx": 1, "priority": 0.85},
                    {"date": "2026-11-29", "heating": 135.58, "idx": 2, "priority": 5.75},
                ],
            },
            "name": "N2_RUNTIMEHEATPUMP",
            "type": 0,
        }
    }
)

STATISTIC_NOTE = json.dumps(
    {"statisticDetail": {"note": {"text": "specified statistic type [1] is not avaiable!", "type": "danger"}}}
)


def _graph() -> IdmWebGraph:
    return parse_navigator_graph_response(GRAPH_DETAIL)


@pytest.fixture(autouse=True)
def _utc_home_assistant(monkeypatch):
    """The response builders stamp with HA's zone; pin it so the machine zone cannot leak in."""
    from homeassistant.util import dt

    monkeypatch.setattr(dt, "DEFAULT_TIME_ZONE", UTC)


def _series() -> IdmWebStatisticSeries:
    return parse_navigator_statistic_series_response(STATISTIC_WEEKLY, period_type=NAVIGATOR10_STATISTIC_PERIOD_WEEKLY)


class _StubClient(IdmNavigator10WebClient):
    """Answers the three history reads like a controller; records every frame."""

    def __init__(self, responses: list[str]) -> None:
        super().__init__(host="192.0.2.10", pin="1234")
        self.responses = list(responses)
        self.captured: list[dict[str, object]] = []

    async def connect(self) -> None:
        return None

    async def _send_json_and_receive_text(self, payload: dict[str, object]) -> str:
        self.captured.append(payload)
        return self.responses.pop(0)


class TestWindowsAndBlocks:
    def test_the_longest_window_is_the_depth_the_controller_serves(self):
        assert LOGGED_HISTORY_WINDOWS["max"] == NAVIGATOR10_GRAPH_MAX_FROM_SECONDS == 1_000_000
        assert LOGGED_HISTORY_WINDOWS["8 d"] == 691_200

    def test_every_statistic_block_maps_onto_a_verified_selector(self):
        assert STATISTIC_BLOCKS["runtime_heat_pump"] == NAVIGATOR10_STATISTIC_RUNTIME_HEATPUMP
        assert STATISTIC_BLOCKS["heat_quantities"] == NAVIGATOR10_STATISTIC_HEAT_QUANTITIES
        assert STATISTIC_PERIODS == {"daily": 0, "weekly": 3}

    def test_raw_log_seconds_render_as_plant_local_time(self):
        # The controller clock shows local time; it is stamped, not converted.
        berlin = ZoneInfo("Europe/Berlin")
        assert raw_log_iso(0, UTC) == "2000-01-01T00:00:00+00:00"
        assert raw_log_iso(849720000, UTC) == "2026-12-04T17:20:00+00:00"
        assert raw_log_iso(849720000, berlin) == "2026-12-04T17:20:00+01:00"
        assert raw_log_iso(843_991_200, berlin) == "2026-09-29T10:00:00+02:00"

    def test_the_live_zone_comes_from_home_assistant(self, monkeypatch):
        from homeassistant.util import dt

        monkeypatch.setattr(dt, "DEFAULT_TIME_ZONE", ZoneInfo("Europe/Berlin"))
        # The window end of the first live call on 2026-12-04 (21:55:59 CET).
        assert raw_log_iso(849_736_559) == "2026-12-04T21:55:59+01:00"


class TestResponseShapes:
    def test_logged_history_lists_every_channel_oldest_point_first(self):
        response = logged_history_response(_graph(), 1, "2 h", None)

        assert response["graph"] == {"id": 1, "name": "System"}
        assert response["graphs"] == [{"id": 1, "name": "System"}, {"id": 100, "name": "Leistung"}]
        assert response["window"] == "2 h"
        assert response["window_seconds"] == 7200
        assert response["window_start"] == "2026-12-03T21:20:00+00:00"
        assert response["window_end"] == "2026-12-04T17:20:00+00:00"
        outdoor, heating = response["channels"]
        assert outdoor["id"] == 1
        assert outdoor["label"] == "Außentemperatur"
        assert outdoor["code"] == "B32"
        assert outdoor["unit"] == "N2_GRAD"
        assert [point["value"] for point in outdoor["points"]] == [1.25, -0.5]
        assert outdoor["points"][0]["time"] == "2026-12-04T14:33:20+00:00"
        assert heating["label"] == "N2_HEATING"
        assert heating["type"] == "binary"

    def test_a_channel_filter_keeps_only_the_listed_ids(self):
        response = logged_history_response(_graph(), 1, "2 h", [10001, 7])

        assert [channel["id"] for channel in response["channels"]] == [10001]

    def test_a_frame_without_navigation_leaves_the_window_open(self):
        graph = IdmWebGraph(
            name="System",
            time_from=None,
            time_to=None,
            channels=(IdmWebGraphChannel(1, "T25x_AIN_TAUS", "line", "N2_GRAD", "B32", "1"),),
        )

        response = logged_history_response(graph, 1, "max", None)

        assert response["window_start"] is None
        assert response["window_end"] is None
        assert response["channels"][0]["points"] == []
        assert response["channels"][0]["label"] == "T25x_AIN_TAUS"

    def test_statistic_rows_are_dated_and_oldest_first(self):
        response = statistic_history_response(_series(), "runtime_heat_pump", "weekly")

        assert response["block"] == "runtime_heat_pump"
        assert response["period"] == "weekly"
        assert response["name"] == "N2_RUNTIMEHEATPUMP"
        assert response["labels"] == {"heating": "N2_HEATING", "priority": "N2_HOTWATER"}
        assert [row["date"] for row in response["rows"]] == ["2026-11-29", "2026-12-04"]
        assert response["rows"][1] == {"date": "2026-12-04", "heating": 97.17, "priority": 0.85}

    def test_float32_artefacts_are_rounded_away(self):
        rows = (
            IdmWebStatisticRow("2025-03-02", {"heating": 424.07, "priority": 95.96000000000001}),
            IdmWebStatisticRow("2025-03-09", {"heating": 424.72, "priority": 0.35000000000000003}),
        )
        response = statistic_history_response(
            IdmWebStatisticSeries(None, None, 0, rows, {}), "heat_quantities", "daily"
        )

        assert [row["priority"] for row in response["rows"]] == [95.96, 0.35]

    def test_graph_values_are_rounded_to_three_decimals(self):
        graph = parse_navigator_graph_response(GRAPH_DETAIL)
        outdoor = graph.channels[0]
        noisy = replace(
            graph,
            channels=(
                replace(
                    outdoor,
                    points=tuple(replace(point, value=0.027489008381962776) for point in outdoor.points),
                ),
                *graph.channels[1:],
            ),
        )

        response = logged_history_response(noisy, 1, "2 h", [outdoor.id])

        assert [point["value"] for point in response["channels"][0]["points"]] == [0.027, 0.027]

    def test_a_series_without_a_name_answers_with_an_empty_one(self):
        series = IdmWebStatisticSeries(None, None, 0, (IdmWebStatisticRow("2026-12-04", {"heating": 1.0}),), {})

        response = statistic_history_response(series, "heat_quantities", "daily")

        assert response["name"] == ""
        assert response["rows"] == [{"date": "2026-12-04", "heating": 1.0}]

    def test_responses_are_json_serializable(self):
        payload = {
            "history": logged_history_response(_graph(), 1, "max", None),
            "statistic": statistic_history_response(_series(), "runtime_heat_pump", "daily"),
        }

        assert json.loads(json.dumps(payload)) == payload


class TestReads:
    def _coordinator(self, responses: list[str]) -> tuple[MagicMock, _StubClient]:
        client = _StubClient(responses)
        coordinator = MagicMock(spec=IdmCoordinator)
        coordinator.async_web_graph = AsyncMock(
            side_effect=lambda **kw: parse_navigator_graph_response(client.responses.pop(0))
        )
        coordinator.async_web_statistic_series = AsyncMock(return_value=_series())
        return coordinator, client

    async def test_logged_history_passes_the_window_and_graph_to_the_coordinator(self):
        coordinator, _ = self._coordinator([GRAPH_DETAIL])

        response = await read_logged_history(coordinator, "8 d", 100, [1])

        coordinator.async_web_graph.assert_awaited_once_with(seconds=691_200, graph_id=100)
        assert [channel["id"] for channel in response["channels"]] == [1]
        assert response["graph"]["id"] == 100

    async def test_an_unknown_window_is_an_error_before_anything_is_read(self):
        coordinator, _ = self._coordinator([])

        with pytest.raises(HomeAssistantError, match="Unknown logged-history window"):
            await read_logged_history(coordinator, "3 weeks", 1, None)
        coordinator.async_web_graph.assert_not_awaited()

    async def test_statistic_history_passes_the_verified_selectors(self):
        coordinator, _ = self._coordinator([])

        await read_statistic_history(coordinator, "heat_quantities", "weekly")

        coordinator.async_web_statistic_series.assert_awaited_once_with(
            NAVIGATOR10_STATISTIC_HEAT_QUANTITIES, NAVIGATOR10_STATISTIC_PERIOD_WEEKLY
        )

    async def test_a_block_the_firmware_lacks_becomes_a_translated_error(self):
        coordinator, _ = self._coordinator([])
        coordinator.async_web_statistic_series = AsyncMock(
            side_effect=IdmWebResponseError("Navigator 10 statistic detail has no data: not avaiable!")
        )

        with pytest.raises(HomeAssistantError) as info:
            await read_statistic_history(coordinator, "runtime_bivalence", "daily")

        assert info.value.translation_key == "web_history_statistic_unavailable"
        assert info.value.translation_placeholders == {
            "block": "runtime_bivalence",
            "reason": "Navigator 10 statistic detail has no data: not avaiable!",
        }

    async def test_an_unknown_block_or_period_is_an_error(self):
        coordinator, _ = self._coordinator([])

        with pytest.raises(HomeAssistantError, match="Unknown statistic block or period"):
            await read_statistic_history(coordinator, "energy_flow", "daily")
        with pytest.raises(HomeAssistantError, match="Unknown statistic block or period"):
            await read_statistic_history(coordinator, "heat_quantities", "monthly")
        coordinator.async_web_statistic_series.assert_not_awaited()


class TestCoordinatorClient:
    """The reads ride the pooled web session and insist on the Navigator 10 protocol."""

    def _coordinator(self, pool: IdmWebClientPool | None) -> MagicMock:
        coordinator = MagicMock(spec=IdmCoordinator)
        coordinator._web_client_pool = pool
        return coordinator

    def test_the_pooled_navigator10_client_is_reused(self):
        pool = IdmWebClientPool()
        client = object()
        pool.set(client, "nav10")

        assert IdmCoordinator._web_history_client(self._coordinator(pool)) is client

    def test_no_session_is_a_translated_error(self):
        with pytest.raises(HomeAssistantError) as info:
            IdmCoordinator._web_history_client(self._coordinator(IdmWebClientPool()))
        with pytest.raises(HomeAssistantError):
            IdmCoordinator._web_history_client(self._coordinator(None))

        assert info.value.translation_key == "web_history_no_session"

    def test_a_navigator20_session_is_a_translated_error(self):
        pool = IdmWebClientPool()
        pool.set(object(), "nav20")

        with pytest.raises(HomeAssistantError) as info:
            IdmCoordinator._web_history_client(self._coordinator(pool))

        assert info.value.translation_key == "web_history_not_navigator10"

    async def test_the_api_methods_are_called_with_the_service_arguments(self):
        client = _StubClient([GRAPH_DETAIL, STATISTIC_WEEKLY])
        pool = IdmWebClientPool()
        pool.set(client, "nav10")
        coordinator = self._coordinator(pool)
        # the spec'd mock has no real session lookup; hand it the stub client
        coordinator._web_history_client = MagicMock(return_value=client)

        await IdmCoordinator.async_web_graph(coordinator, seconds=7200, graph_id=1)
        await IdmCoordinator.async_web_statistic_series(coordinator, 0, 3)

        assert client.captured == [
            {"controller": "graph", "command": "detail", "data": {"id": 1, "fromSecs": 7200, "stepSecs": 0}},
            {
                "controller": "statistic",
                "command": "detail",
                "data": {"statisticType": 0, "periodType": 3, "statisticSubType": None},
            },
        ]

    async def test_a_window_over_the_served_depth_never_reaches_the_controller(self):
        client = _StubClient([GRAPH_DETAIL])
        pool = IdmWebClientPool()
        pool.set(client, "nav10")

        coordinator = self._coordinator(pool)
        coordinator._web_history_client = MagicMock(return_value=client)

        with pytest.raises(ValueError):
            await IdmCoordinator.async_web_graph(coordinator, seconds=1_000_001, graph_id=1)

        assert client.captured == []
