"""Home Assistant response shapes for the Navigator 10 logged history reads.

The controller serves its logged history (``graph/detail``) and its statistic
history (``statistic/detail``) through the local WebSocket that the web
supplement already uses. This module keeps that read-only: it renders the API
results as JSON-able service responses. Nothing here writes to the controller
or to an SD card.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, tzinfo
from typing import TYPE_CHECKING

from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util
from homeassistant.util.json import JsonValueType

from idm_heatpump import (
    NAVIGATOR10_GRAPH_DEFAULT_ID,
    NAVIGATOR10_GRAPH_MAX_FROM_SECONDS,
    NAVIGATOR10_STATISTIC_EMEH,
    NAVIGATOR10_STATISTIC_EMHP,
    NAVIGATOR10_STATISTIC_HEAT_QUANTITIES,
    NAVIGATOR10_STATISTIC_PERIOD_DAILY,
    NAVIGATOR10_STATISTIC_PERIOD_WEEKLY,
    NAVIGATOR10_STATISTIC_RUNTIME_BIVALENCE,
    NAVIGATOR10_STATISTIC_RUNTIME_HEATPUMP,
    IdmWebGraph,
    IdmWebResponseError,
    IdmWebStatisticSeries,
)

from .const import DOMAIN

if TYPE_CHECKING:
    from .coordinator import IdmCoordinator

# Seconds since 2000-01-01 on the controller clock: the epoch of the SD-card
# raw log and of every graph point the controller answers. The controller clock
# shows plant local time (see ``set_controller_clock``), so a point is rendered
# as that wall time in Home Assistant's time zone, not as UTC.
RAW_LOG_EPOCH = datetime(2000, 1, 1, tzinfo=UTC)

# The controller answers float32 values; their binary artefacts (95.96000000000001)
# carry no information beyond these precisions.
GRAPH_VALUE_DECIMALS = 3
STATISTIC_VALUE_DECIMALS = 2

# The windows the vendor web interface offers, plus the longest window the
# controller serves. A longer request returns the same shortened window, so
# the maximum is offered explicitly instead of letting a number overshoot.
LOGGED_HISTORY_WINDOWS: dict[str, int] = {
    "40 min": 40 * 60,
    "2 h": 2 * 60 * 60,
    "30 h": 30 * 60 * 60,
    "4 d": 4 * 24 * 60 * 60,
    "8 d": 8 * 24 * 60 * 60,
    "max": NAVIGATOR10_GRAPH_MAX_FROM_SECONDS,
}
DEFAULT_LOGGED_HISTORY_WINDOW = "2 h"
DEFAULT_LOGGED_HISTORY_GRAPH_ID = NAVIGATOR10_GRAPH_DEFAULT_ID

# Service spellings of the ``statisticType`` selectors; the energy-flow block
# is left out because it nests its values by group instead of listing them.
STATISTIC_BLOCKS: dict[str, int] = {
    "runtime_heat_pump": NAVIGATOR10_STATISTIC_RUNTIME_HEATPUMP,
    "runtime_bivalence": NAVIGATOR10_STATISTIC_RUNTIME_BIVALENCE,
    "energy_management_heat_pump": NAVIGATOR10_STATISTIC_EMHP,
    "energy_management_heating_element": NAVIGATOR10_STATISTIC_EMEH,
    "heat_quantities": NAVIGATOR10_STATISTIC_HEAT_QUANTITIES,
}
DEFAULT_STATISTIC_BLOCK = "runtime_heat_pump"

STATISTIC_PERIODS: dict[str, int] = {
    "daily": NAVIGATOR10_STATISTIC_PERIOD_DAILY,
    "weekly": NAVIGATOR10_STATISTIC_PERIOD_WEEKLY,
}
DEFAULT_STATISTIC_PERIOD = "daily"


def raw_log_iso(raw_seconds: int, time_zone: tzinfo | None = None) -> str:
    """Render controller-clock seconds since 2000-01-01 as an ISO timestamp.

    The wall time is the controller clock's, i.e. plant local time; it is
    stamped with ``time_zone`` (default: Home Assistant's configured zone).
    """
    moment = RAW_LOG_EPOCH + timedelta(seconds=raw_seconds)
    if time_zone is None:
        time_zone = dt_util.as_local(moment).tzinfo
    return moment.replace(tzinfo=time_zone).isoformat()


def logged_history_response(
    graph: IdmWebGraph,
    graph_id: int,
    window: str,
    channel_ids: list[int] | None,
) -> dict[str, JsonValueType]:
    """Render a graph frame as the ``get_logged_history`` response.

    ``points`` are ISO timestamps on the controller clock (plant local time in
    Home Assistant's time zone), oldest first, with values rounded to
    ``GRAPH_VALUE_DECIMALS``. A channel filter keeps only the listed channel
    ids; a listed id that is missing from the answer means the chosen graph
    does not plot it.
    """
    time_zone = dt_util.get_default_time_zone()
    channels: list[JsonValueType] = []
    for channel in graph.channels:
        if channel_ids is not None and channel.id not in channel_ids:
            continue
        points: list[JsonValueType] = [
            {"time": raw_log_iso(point.time, time_zone), "value": round(point.value, GRAPH_VALUE_DECIMALS)}
            for point in channel.points
        ]
        channels.append(
            {
                "id": channel.id,
                "name": channel.name,
                "label": channel.original_name or channel.name,
                "type": channel.type,
                "unit": channel.unit,
                "code": channel.bm,
                "points": points,
            }
        )
    return {
        "graph": {"id": graph_id, "name": graph.name},
        "graphs": [{"id": entry_id, "name": name} for entry_id, name in graph.graphs],
        "window": window,
        "window_seconds": LOGGED_HISTORY_WINDOWS[window],
        "window_start": raw_log_iso(graph.time_from, time_zone) if graph.time_from is not None else None,
        "window_end": raw_log_iso(graph.time_to, time_zone) if graph.time_to is not None else None,
        "channels": channels,
    }


def statistic_history_response(series: IdmWebStatisticSeries, block: str, period: str) -> dict[str, JsonValueType]:
    """Render a statistic series as the ``get_statistic_history`` response.

    Values (hours, kWh) are rounded to ``STATISTIC_VALUE_DECIMALS``.
    """
    rows: list[JsonValueType] = [
        {"date": row.date, **{key: round(value, STATISTIC_VALUE_DECIMALS) for key, value in sorted(row.values.items())}}
        for row in series.rows
    ]
    return {
        "block": block,
        "period": period,
        "name": series.name or "",
        "labels": dict(sorted(series.type_dict.items())),
        "rows": rows,
    }


async def read_logged_history(
    coordinator: IdmCoordinator,
    window: str,
    graph_id: int,
    channel_ids: list[int] | None,
) -> dict[str, JsonValueType]:
    """Read one logged-history window and render the ``get_logged_history`` response."""
    seconds = LOGGED_HISTORY_WINDOWS.get(window)
    if seconds is None:
        raise HomeAssistantError(f"Unknown logged-history window: {window}")
    graph = await coordinator.async_web_graph(seconds=seconds, graph_id=graph_id)
    return logged_history_response(graph, graph_id, window, channel_ids)


async def read_statistic_history(
    coordinator: IdmCoordinator,
    block: str,
    period: str,
) -> dict[str, JsonValueType]:
    """Read one statistic history series and render the ``get_statistic_history`` response.

    A block the firmware does not serve answers with a danger note; the API
    turns that into :class:`IdmWebResponseError`, which becomes a translated
    service error carrying the controller's text.
    """
    statistic_type = STATISTIC_BLOCKS.get(block)
    period_type = STATISTIC_PERIODS.get(period)
    if statistic_type is None or period_type is None:
        raise HomeAssistantError(f"Unknown statistic block or period: {block}, {period}")
    try:
        series = await coordinator.async_web_statistic_series(statistic_type, period_type)
    except IdmWebResponseError as err:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="web_history_statistic_unavailable",
            translation_placeholders={"block": block, "reason": str(err)},
        ) from err
    return statistic_history_response(series, block, period)
