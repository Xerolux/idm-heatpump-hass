"""Optional diagnostic health checks for IDM installations."""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from statistics import median
from typing import Any, Final, TypeVar

from homeassistant.components.binary_sensor import (
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.util import dt as dt_util

from .binary_semantics import binary_value_is_on
from .calculated_sensors import _cop
from .const import (
    CONF_LEGIONELLA_HOLD_MINUTES,
    CONF_LEGIONELLA_TEMPERATURE,
    DEFAULT_LEGIONELLA_HOLD_MINUTES,
    DEFAULT_LEGIONELLA_TEMPERATURE,
)
from .coordinator import IdmCoordinator
from .energy_ledger import EnergyLedger
from .energy_trends import dhw_efficiency_drop, efficiency_drop, mild_day_heater, standby_trend
from .entity import IdmCoordinatorEntityBase, build_entity_unique_id
from .ha_compat import BinarySensorDeviceClass
from .plant_history import PlantHistory
from .temperature_plausibility import is_uninitialized_temperature

#: A hot-water charge running this long without the tank lifting above its
#: switch-on temperature is treated as stuck (#713).
_DHW_STUCK_CHARGE_MINUTES: Final = 90.0
#: The standby trend needs the recent week plus the reference month.
_STANDBY_TREND_DAYS: Final = 37
_STANDBY_RECENT_WINDOW_DAYS: Final = 7
_STANDBY_REFERENCE_WINDOW_DAYS: Final = 30
_MILD_DAY_WINDOW_DAYS: Final = 7
#: One year plus a leap day reaches back to the previous window of the
#: hot-water comparison.
_DHW_WINDOW_DAYS: Final = 30
_DHW_LOOKBACK_DAYS: Final = _DHW_WINDOW_DAYS + 366


@dataclass(frozen=True)
class HealthCheck:
    """One conservative diagnostic check."""

    key: str
    label: str
    evaluate: Callable[[IdmCoordinator, Any], bool | None]
    icon: str
    #: Numbers behind the verdict for the entity attributes, empty without.
    evidence: Callable[[IdmCoordinator, Any], dict[str, Any]] | None = None


def _communication(coordinator: IdmCoordinator, _analysis: Any) -> bool | None:
    stats = coordinator.poll_statistics
    return stats.consecutive_failures >= 3


def _many_starts(coordinator: IdmCoordinator, analysis: Any) -> bool | None:
    if analysis is None or not analysis.supports_compressor:
        return None
    return bool(analysis.compressor_starts_last_hours(2) >= 6)


def _low_cop(coordinator: IdmCoordinator, _analysis: Any) -> bool | None:
    if not coordinator.data:
        return None
    cop = _cop(coordinator.data)
    return cop < 2.0 if cop is not None else None


def _dhw_charge_setting(data: Mapping[str, Any], unused: frozenset[str], key: str) -> float | None:
    """Return one finite positive charge-hysteresis setting from a snapshot."""
    if key in unused:
        return None
    value = data.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if not math.isfinite(value) or value <= 0.0:
        return None
    return float(value)


def _dhw_demand_active(
    coordinator: IdmCoordinator,
    data: Mapping[str, Any],
    unused: frozenset[str],
) -> bool | None:
    """Return whether the controller currently demands hot-water charging."""
    if "dhw_demand" not in data or "dhw_demand" in unused:
        return None
    value = data.get("dhw_demand")
    if value is None:
        return None
    register = None
    getter = getattr(coordinator, "get_register", None)
    if callable(getter):
        register = getter("dhw_demand")
    if register is not None:
        return binary_value_is_on(register, value)
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value != 0
    return None


def _analysis_dhw_charge_minutes(analysis: Any) -> float | None:
    """Return the running charge duration the analysis observed, if any."""
    getter = getattr(analysis, "dhw_charge_minutes", None)
    if not callable(getter):
        return None
    try:
        minutes = getter()
    except (TypeError, ValueError):
        return None
    if isinstance(minutes, bool) or not isinstance(minutes, (int, float)):
        return None
    if not math.isfinite(minutes):
        return None
    return float(minutes)


def _analysis_dhw_failed_charges(analysis: Any) -> int:
    """Return consecutive completed charges that missed their target."""
    value = getattr(analysis, "dhw_consecutive_charge_failures", 0)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return 0
    if not math.isfinite(value):
        return 0
    return int(value)


def _dhw_not_reaching_target(coordinator: IdmCoordinator, analysis: Any) -> bool | None:
    """Flag only a hot-water charge that fails against its own charge cycle.

    Navigator 10/2.0/Pro charge the tank on a hysteresis: charging starts at
    ``dhw_charge_on_temp`` and a completed charge must reach
    ``dhw_charge_off_temp`` — the tank then cools between charges without that
    being a fault (#713). Comparing the resting tank with ``dhw_setpoint``
    instead flagged every normal cool-down. Plants without the hysteresis
    registers keep the setpoint rule.
    """
    data = coordinator.data
    if not data or "dhw_temp_top" not in data or "dhw_setpoint" not in data:
        return None
    unused: frozenset[str] = getattr(coordinator, "unused_registers", frozenset())
    if "dhw_temp_top" in unused or "dhw_setpoint" in unused:
        return None
    try:
        current = float(data["dhw_temp_top"])
        target = float(data["dhw_setpoint"])
    except (TypeError, ValueError):
        return None
    if not all(math.isfinite(value) for value in (current, target)) or target in (-1.0, 0.0) or current <= -1.0:
        return None

    charge_on = _dhw_charge_setting(data, unused, "dhw_charge_on_temp")
    charge_off = _dhw_charge_setting(data, unused, "dhw_charge_off_temp")
    if charge_on is not None and charge_off is not None and charge_off > charge_on:
        demand_on = _dhw_demand_active(coordinator, data, unused)
        if demand_on is None:
            # Without the demand signal a resting tank and a failing charge
            # cannot be told apart.
            return None
        failed_charges = current < charge_on and _analysis_dhw_failed_charges(analysis) >= 2
        if not demand_on:
            return failed_charges
        minutes = _analysis_dhw_charge_minutes(analysis)
        stuck = minutes is not None and minutes >= _DHW_STUCK_CHARGE_MINUTES and current < charge_on
        return failed_charges or stuck

    # Legacy plants without the charge-hysteresis registers keep the setpoint rule.
    return current < target - 5.0


def _implausible_sensor(coordinator: IdmCoordinator, _analysis: Any) -> bool | None:
    data = coordinator.data
    if not data:
        return None
    unused: frozenset[str] = getattr(coordinator, "unused_registers", frozenset())
    candidates = [value for key, value in data.items() if ("temp" in key or "temperature" in key) and key not in unused]
    numeric = []
    for value in candidates:
        if isinstance(value, bool):
            continue
        try:
            number = float(value)
        except (TypeError, ValueError):
            continue
        # Uninitialized memory from an input without a wired sensor (about
        # -327 °C, #668) means "sensor not present", not an implausible
        # reading — the same rule the advisor has applied since #507.
        if (
            math.isfinite(number)
            and number not in (-1.0, 0.0, 6553.5, 65535.0)
            and not is_uninitialized_temperature(number)
        ):
            numeric.append(number)
    return any(value < -50.0 or value > 130.0 for value in numeric)


def _long_defrost(_coordinator: IdmCoordinator, analysis: Any) -> bool | None:
    """Flag only a currently observed defrost longer than 45 minutes."""
    if analysis is None or not hasattr(analysis, "current_defrost_minutes"):
        return None
    duration = analysis.current_defrost_minutes()
    if duration is None:
        return None
    return bool(duration > 45.0)


def _shortening_cycles(_coordinator: IdmCoordinator, analysis: Any) -> bool | None:
    """Compare recent completed cycles with this unit's earlier observed cycles."""
    if analysis is None or not analysis.supports_compressor:
        return None
    durations = analysis.completed_cycle_durations
    if len(durations) < 20:
        return None
    baseline = median(durations[-20:-5])
    recent = median(durations[-5:])
    if baseline <= 0:
        return None
    return bool(recent < 8 * 60 and recent < baseline * 0.5)


def _recurrent_alarms(_coordinator: IdmCoordinator, analysis: Any) -> bool | None:
    """Flag only observed alarm transitions, not the same persistent alarm on each poll."""
    if analysis is None or not getattr(analysis, "supports_alarm", False):
        return None
    return bool(analysis.alarm_starts_last_days(7) >= 3)


# ----------------------------------------------------------------------
# Checks over the daily plant history (tank temperature and fault flags)
# ----------------------------------------------------------------------

#: The tank-top observation tolerates these option ranges.
_LEGIONELLA_TEMPERATURE_RANGE: Final = (45.0, 75.0)
_LEGIONELLA_HOLD_RANGE: Final = (1.0, 120.0)
_FAULT_FLAG_WINDOW_DAYS: Final = 30


def _plant_history(coordinator: IdmCoordinator) -> PlantHistory | None:
    """The entry's daily tank-temperature and fault-flag history, None without the monitor."""
    history = getattr(coordinator, "plant_history", None)
    return history if isinstance(history, PlantHistory) else None


def _history_today() -> date:
    """Today's local date; the day records are keyed by local days."""
    return dt_util.as_local(datetime.now(UTC)).date()


def _legionella_settings(coordinator: IdmCoordinator) -> tuple[float, float]:
    """The clamped tank-top threshold and summed duration from the entry options."""
    options = getattr(getattr(coordinator, "config_entry", None), "options", {}) or {}
    low, high = _LEGIONELLA_TEMPERATURE_RANGE
    temperature = max(low, min(high, float(options.get(CONF_LEGIONELLA_TEMPERATURE, DEFAULT_LEGIONELLA_TEMPERATURE))))
    low, high = _LEGIONELLA_HOLD_RANGE
    hold = max(low, min(high, float(options.get(CONF_LEGIONELLA_HOLD_MINUTES, DEFAULT_LEGIONELLA_HOLD_MINUTES))))
    return temperature, hold


def _legionella_hold(coordinator: IdmCoordinator, _analysis: Any) -> bool | None:
    """Whether the tank top missed a configured threshold over the week.

    The duration is a daily sum, not a continuous hold. This observes the
    tank-top probe only; it cannot assess drinking-water hygiene.
    """
    history = _plant_history(coordinator)
    if history is None:
        return None
    temperature, hold = _legionella_settings(coordinator)
    reached = history.legionella_hold(today=_history_today(), temperature_c=temperature, hold_minutes=hold).reached
    return None if reached is None else not reached


def _legionella_evidence(coordinator: IdmCoordinator, _analysis: Any) -> dict[str, Any]:
    history = _plant_history(coordinator)
    if history is None:
        return {}
    temperature, hold = _legionella_settings(coordinator)
    result = history.legionella_hold(today=_history_today(), temperature_c=temperature, hold_minutes=hold)
    return {
        "threshold_c": result.threshold_c,
        "hold_minutes": result.hold_minutes,
        "measurement_scope": "tank_top_only",
        "duration_basis": "daily_sum",
        "drinking_water_hygiene_assessed": False,
        "window_days": result.window_days,
        "complete_days": result.complete_days,
        "best_day": result.best_day,
        "best_minutes": result.best_minutes,
        "minutes_by_day": result.minutes_by_day,
    }


def _outdoor_means(coordinator: IdmCoordinator, today: date) -> dict[date, float | None]:
    """The ledger's outdoor mean per day, for the temperature bands of the fault flags."""
    ledger = _energy_ledger(coordinator)
    means: dict[date, float | None] = {}
    if ledger is None:
        return means
    for day, record in ledger.day_records(today - timedelta(days=_FAULT_FLAG_WINDOW_DAYS), today):
        mean = record.outdoor_temp_hours / record.outdoor_hours if record.outdoor_hours > 0 else None
        means[day] = mean
    return means


def _recurrent_fault_flags(coordinator: IdmCoordinator, _analysis: Any) -> bool | None:
    """Flag a single fault flag that started repeatedly within thirty days.

    The aggregate alarm has its own check; this one names the flag and the
    outdoor band its starts fell into.
    """
    history = _plant_history(coordinator)
    if history is None:
        return None
    today = _history_today()
    return history.fault_flag_frequency(today=today, outdoor_means=_outdoor_means(coordinator, today)).problem


def _fault_flag_evidence(coordinator: IdmCoordinator, _analysis: Any) -> dict[str, Any]:
    history = _plant_history(coordinator)
    if history is None:
        return {}
    today = _history_today()
    result = history.fault_flag_frequency(today=today, outdoor_means=_outdoor_means(coordinator, today))
    return {
        "window_days": result.window_days,
        "observed_days": result.observed_days,
        "flag_observed_days": result.flag_observed_days,
        "starts_limit": result.starts_limit,
        "flags": result.flags,
    }


# ----------------------------------------------------------------------
# Seasonal checks over the energy statistics' day ledger
# ----------------------------------------------------------------------


def _energy_ledger(coordinator: IdmCoordinator) -> Any | None:
    """The energy statistics' day ledger, None while they are not set up."""
    return getattr(getattr(coordinator, "energy_statistics", None), "ledger", None)


_Trend = TypeVar("_Trend")


def _trend(ledger: Any, name: str, compute: Callable[[], _Trend]) -> _Trend:
    """Reuse the same numerical result for checks and entity attributes."""
    if isinstance(ledger, EnergyLedger):
        return ledger.cached_trend(name, compute)
    return compute()


def _standby_power_risen(coordinator: IdmCoordinator, _analysis: Any) -> bool | None:
    """Compare the last week's standby power with the previous month's."""
    ledger = _energy_ledger(coordinator)
    if ledger is None:
        return None
    today: date = ledger.today()
    return _trend(
        ledger,
        "standby_trend",
        lambda: standby_trend(ledger.day_records(today - timedelta(days=_STANDBY_TREND_DAYS), today), today=today),
    ).risen


def _heater_runs_on_mild_days(coordinator: IdmCoordinator, _analysis: Any) -> bool | None:
    """Flag backup-heater work on mild days, only on plants reporting it."""
    statistics = getattr(coordinator, "energy_statistics", None)
    if statistics is None or not getattr(statistics, "heater_energy_supported", False):
        return None
    ledger = _energy_ledger(coordinator)
    if ledger is None:
        return None
    today: date = ledger.today()
    return _trend(
        ledger,
        "mild_day_heater",
        lambda: mild_day_heater(ledger.day_records(today - timedelta(days=_MILD_DAY_WINDOW_DAYS), today), today=today),
    ).problem


def _efficiency_below_previous_season(coordinator: IdmCoordinator, _analysis: Any) -> bool | None:
    """Compare this season's electricity use against the previous season's."""
    ledger = _energy_ledger(coordinator)
    if ledger is None:
        return None
    return _trend(
        ledger, "efficiency_drop", lambda: efficiency_drop(ledger.season_records(), ledger.previous_season_records())
    ).problem


def _dhw_efficiency_below_last_year(coordinator: IdmCoordinator, _analysis: Any) -> bool | None:
    """Compare the hot-water COP with the same month one year earlier."""
    ledger = _energy_ledger(coordinator)
    if ledger is None:
        return None
    today: date = ledger.today()
    return _trend(
        ledger,
        "dhw_efficiency_drop",
        lambda: dhw_efficiency_drop(
            ledger.day_records(today - timedelta(days=_DHW_LOOKBACK_DAYS), today), today=today, days=_DHW_WINDOW_DAYS
        ),
    ).problem


def _standby_power_evidence(coordinator: IdmCoordinator, _analysis: Any) -> dict[str, Any]:
    ledger = _energy_ledger(coordinator)
    if ledger is None:
        return {}
    today: date = ledger.today()
    trend = _trend(
        ledger,
        "standby_trend",
        lambda: standby_trend(ledger.day_records(today - timedelta(days=_STANDBY_TREND_DAYS), today), today=today),
    )
    return {
        "recent_power_w": trend.recent_power_w,
        "reference_power_w": trend.reference_power_w,
        "recent_days": trend.recent_days,
        "reference_days": trend.reference_days,
        "recent_window_days": _STANDBY_RECENT_WINDOW_DAYS,
        "reference_window_days": _STANDBY_REFERENCE_WINDOW_DAYS,
    }


def _mild_day_evidence(coordinator: IdmCoordinator, _analysis: Any) -> dict[str, Any]:
    statistics = getattr(coordinator, "energy_statistics", None)
    if statistics is None or not getattr(statistics, "heater_energy_supported", False):
        return {}
    ledger = _energy_ledger(coordinator)
    if ledger is None:
        return {}
    today: date = ledger.today()
    result = _trend(
        ledger,
        "mild_day_heater",
        lambda: mild_day_heater(ledger.day_records(today - timedelta(days=_MILD_DAY_WINDOW_DAYS), today), today=today),
    )
    return {
        "heater_kwh": round(result.heater_kwh, 2),
        "mild_days": result.mild_days,
        "mild_from_c": 5.0,
        "limit_kwh": 2.0,
    }


def _efficiency_evidence(coordinator: IdmCoordinator, _analysis: Any) -> dict[str, Any]:
    ledger = _energy_ledger(coordinator)
    if ledger is None:
        return {}
    result = _trend(
        ledger, "efficiency_drop", lambda: efficiency_drop(ledger.season_records(), ledger.previous_season_records())
    )
    return {
        "drop_percent": result.drop_percent,
        "compared_days": result.compared_days,
        "compared_electrical_kwh": round(result.compared_electrical_kwh, 2),
    }


def _dhw_evidence(coordinator: IdmCoordinator, _analysis: Any) -> dict[str, Any]:
    ledger = _energy_ledger(coordinator)
    if ledger is None:
        return {}
    today: date = ledger.today()
    result = _trend(
        ledger,
        "dhw_efficiency_drop",
        lambda: dhw_efficiency_drop(
            ledger.day_records(today - timedelta(days=_DHW_LOOKBACK_DAYS), today), today=today, days=_DHW_WINDOW_DAYS
        ),
    )
    return {
        "current_cop": result.current_cop,
        "previous_cop": result.previous_cop,
        "drop_percent": result.drop_percent,
        "window_days": _DHW_WINDOW_DAYS,
    }


HEALTH_CHECKS: tuple[HealthCheck, ...] = (
    HealthCheck("health_communication", "Communication problem", _communication, "mdi:lan-disconnect"),
    HealthCheck("health_many_compressor_starts", "Too many compressor starts", _many_starts, "mdi:restart-alert"),
    HealthCheck("health_low_cop", "COP unusually low", _low_cop, "mdi:gauge-low"),
    HealthCheck(
        "health_dhw_not_reaching_target", "DHW does not reach target", _dhw_not_reaching_target, "mdi:water-alert"
    ),
    HealthCheck("health_implausible_sensor", "Implausible sensor value", _implausible_sensor, "mdi:alert-circle"),
    HealthCheck("health_long_defrost", "Defrost cycle unusually long", _long_defrost, "mdi:snowflake-alert"),
    HealthCheck(
        "health_shortening_cycles",
        "Compressor cycles getting shorter",
        _shortening_cycles,
        "mdi:chart-timeline-variant",
    ),
    HealthCheck("health_recurrent_alarms", "Recurring heat-pump alarms", _recurrent_alarms, "mdi:bell-alert"),
    HealthCheck(
        "health_standby_power_rise",
        "Standby power risen",
        _standby_power_risen,
        "mdi:power-standby",
        evidence=_standby_power_evidence,
    ),
    HealthCheck(
        "health_heater_on_mild_days",
        "Backup heater running on mild days",
        _heater_runs_on_mild_days,
        "mdi:radiator-electric",
        evidence=_mild_day_evidence,
    ),
    HealthCheck(
        "health_efficiency_drop",
        "Efficiency below the previous season",
        _efficiency_below_previous_season,
        "mdi:trending-down",
        evidence=_efficiency_evidence,
    ),
    HealthCheck(
        "health_dhw_efficiency_drop",
        "Hot-water efficiency below last year",
        _dhw_efficiency_below_last_year,
        "mdi:water-boiler",
        evidence=_dhw_evidence,
    ),
    HealthCheck(
        "health_recurrent_fault_flags",
        "Fault flag recurring",
        _recurrent_fault_flags,
        "mdi:alert-decagram-outline",
        evidence=_fault_flag_evidence,
    ),
)

#: An observation of a single probe is not a plant fault or a hygiene verdict.
#: Keep it visible locally, separate from the health score, readiness and AI reports.
_TANK_TOP_OBSERVATION: Final = HealthCheck(
    "health_legionella_hold",
    "Tank top: temperature threshold not reached",
    _legionella_hold,
    "mdi:water-thermometer",
    evidence=_legionella_evidence,
)

#: The checks the winter-readiness sensor summarises: everything that should
#: be in order before the heating season, apart from the score's efficiency
#: trends, which need a season of data.
_WINTER_CHECKS: Final[tuple[str, ...]] = (
    "health_communication",
    "health_implausible_sensor",
    "health_dhw_not_reaching_target",
    "health_heater_on_mild_days",
    "health_recurrent_alarms",
    "health_recurrent_fault_flags",
)
#: Verdicts the readiness sensor needs before it says *ok*.
_WINTER_MIN_EVALUATED: Final = 3


#: Severity weight deducted from the health score for each active check. The
#: score is 100 minus the summed weight of the active checks, clamped to [0, 100].
#: A communication outage costs the most because it invalidates every other
#: reading; recurring alarms come next; the seasonal efficiency comparison
#: weighs a little more than the single symptoms.
_HEALTH_CHECK_WEIGHTS: Final[dict[str, int]] = {
    "health_communication": 50,
    "health_recurrent_alarms": 20,
    "health_implausible_sensor": 15,
    "health_efficiency_drop": 15,
    "health_low_cop": 10,
    "health_dhw_not_reaching_target": 10,
    "health_long_defrost": 10,
    "health_shortening_cycles": 10,
    "health_many_compressor_starts": 10,
    "health_standby_power_rise": 10,
    "health_heater_on_mild_days": 10,
    "health_dhw_efficiency_drop": 10,
    "health_recurrent_fault_flags": 15,
}


def health_score(
    coordinator: IdmCoordinator,
    analysis: Any = None,
) -> tuple[int | None, list[str], list[str]]:
    """Return ``(score, active_keys, unknown_keys)`` for the current snapshot.

    The score is ``100`` minus the summed weight of every active check, clamped
    to ``[0, 100]``. A check that does not apply to this plant evaluates to
    ``None`` and costs nothing. While communication has failed the other checks
    are not evaluated — their data is stale — matching the report sensor.
    ``None`` as the score means *not yet determined*: nothing is active and no
    snapshot has arrived yet.
    """
    checks: dict[str, bool | None] = {}
    for check in HEALTH_CHECKS:
        if check.key == "health_communication" or coordinator.last_update_success is not False:
            checks[check.key] = check.evaluate(coordinator, analysis)
        else:
            checks[check.key] = None
    active = [key for key, value in checks.items() if value is True]
    unknown = [key for key, value in checks.items() if value is None]
    if not active and not coordinator.data:
        return None, [], unknown
    deduction = sum(_HEALTH_CHECK_WEIGHTS.get(key, 10) for key in active)
    return max(0, 100 - deduction), active, unknown


def health_binary_entities(coordinator: IdmCoordinator, analysis: Any = None) -> list[IdmHealthBinarySensor]:
    """Create optional diagnostic entities; they never write to the heat pump."""
    return [IdmHealthBinarySensor(coordinator, check, analysis) for check in (*HEALTH_CHECKS, _TANK_TOP_OBSERVATION)]


class IdmHealthBinarySensor(IdmCoordinatorEntityBase, BinarySensorEntity):
    """One health issue represented as a problem binary sensor."""

    def __init__(self, coordinator: IdmCoordinator, check: HealthCheck, analysis: Any) -> None:
        super().__init__(coordinator)
        assert coordinator.config_entry is not None
        self._check = check
        self._analysis = analysis
        self._attr_unique_id = build_entity_unique_id(coordinator.config_entry.entry_id, check.key)
        self.entity_description = BinarySensorEntityDescription(
            key=check.key,
            translation_key=check.key,
            icon=check.icon,
            device_class=None if check is _TANK_TOP_OBSERVATION else BinarySensorDeviceClass.PROBLEM,
            entity_category=EntityCategory.DIAGNOSTIC,
        )

    @property
    def is_on(self) -> bool | None:
        if self._check.key != "health_communication" and self.coordinator.last_update_success is False:
            return None
        return self._check.evaluate(self.coordinator, self._analysis)

    @property
    def available(self) -> bool:
        if self._check.key == "health_communication":
            return self.is_on is not None
        return super().available and self.is_on is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """The numbers behind the verdict; empty for the snapshot checks."""
        if self._check.evidence is None:
            return {}
        return self._check.evidence(self.coordinator, self._analysis)


class IdmHealthReportSensor(IdmCoordinatorEntityBase, SensorEntity):
    """Human-readable current diagnostic report with machine-readable details."""

    def __init__(self, coordinator: IdmCoordinator, analysis: Any = None) -> None:
        super().__init__(coordinator)
        assert coordinator.config_entry is not None
        self._analysis = analysis
        self._attr_unique_id = build_entity_unique_id(coordinator.config_entry.entry_id, "health_report")
        self._attr_options = ["ok", "problem"]
        self.entity_description = SensorEntityDescription(
            key="health_report",
            translation_key="health_report",
            icon="mdi:file-document-alert-outline",
            entity_category=EntityCategory.DIAGNOSTIC,
            device_class=SensorDeviceClass.ENUM,
        )

    @property
    def available(self) -> bool:
        return True

    @property
    def native_value(self) -> str | None:
        if self.coordinator.last_update_success is False:
            return "problem" if _communication(self.coordinator, self._analysis) else None
        active = [check.label for check in HEALTH_CHECKS if check.evaluate(self.coordinator, self._analysis)]
        if not self.coordinator.data:
            return "problem" if active else None
        return "problem" if active else "ok"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        checks = {
            check.key: check.evaluate(self.coordinator, self._analysis)
            if check.key == "health_communication" or self.coordinator.last_update_success is not False
            else None
            for check in HEALTH_CHECKS
        }
        active_checks = [key for key, value in checks.items() if value is True]
        return {
            "active_checks": active_checks,
            # plant_issue, sensor_issue, communication_issue, ok or sensor_or_data_unknown per check.
            "finding_classes": {key: classify_health_finding(key, value) for key, value in checks.items()},
            "unknown_checks": [key for key, value in checks.items() if value is None],
            "evaluated_checks": sum(isinstance(value, bool) for value in checks.values()),
            "report_version": 1,
            "report_purpose": "installer_diagnostic_summary",
            "summary": self.native_value,
            "communication_failures": self.coordinator.poll_statistics.consecutive_failures,
            "last_update_success": self.coordinator.last_update_success,
            "model": self.coordinator.model_name,
            "firmware": self.coordinator.firmware_version,
            "diagnostic_scope": "current_snapshot_and_persisted_operation_analysis",
            "write_actions": False,
        }


def health_report_entities(
    coordinator: IdmCoordinator, analysis: Any = None
) -> list[IdmHealthReportSensor | IdmWinterReadinessSensor]:
    return [IdmHealthReportSensor(coordinator, analysis), IdmWinterReadinessSensor(coordinator, analysis)]


class IdmWinterReadinessSensor(IdmCoordinatorEntityBase, SensorEntity):
    """Checklist of the checks that should pass before the heating season."""

    def __init__(self, coordinator: IdmCoordinator, analysis: Any = None) -> None:
        super().__init__(coordinator)
        assert coordinator.config_entry is not None
        self._analysis = analysis
        self._attr_unique_id = build_entity_unique_id(coordinator.config_entry.entry_id, "health_winter_readiness")
        self._attr_options = ["ok", "problem", "unknown"]
        self.entity_description = SensorEntityDescription(
            key="health_winter_readiness",
            translation_key="health_winter_readiness",
            icon="mdi:snowflake-alert",
            entity_category=EntityCategory.DIAGNOSTIC,
            device_class=SensorDeviceClass.ENUM,
        )

    def _checks(self) -> dict[str, bool | None]:
        checks = {
            check.key: check.evaluate(self.coordinator, self._analysis)
            if check.key == "health_communication" or self.coordinator.last_update_success is not False
            else None
            for check in HEALTH_CHECKS
            if check.key in _WINTER_CHECKS
        }
        return checks

    @property
    def native_value(self) -> str | None:
        checks = self._checks()
        if any(value is True for value in checks.values()):
            return "problem"
        if sum(value is False for value in checks.values()) >= _WINTER_MIN_EVALUATED:
            return "ok"
        return "unknown"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        checks = self._checks()
        return {
            "checks": checks,
            "problem_checks": [key for key, value in checks.items() if value is True],
            "unknown_checks": [key for key, value in checks.items() if value is None],
            "evaluated_checks": sum(isinstance(value, bool) for value in checks.values()),
            "write_actions": False,
        }


class IdmHealthScoreSensor(IdmCoordinatorEntityBase, SensorEntity):
    """Aggregate plant health score (0-100) from the snapshot checks."""

    def __init__(self, coordinator: IdmCoordinator, analysis: Any = None) -> None:
        super().__init__(coordinator)
        assert coordinator.config_entry is not None
        self._analysis = analysis
        self._attr_unique_id = build_entity_unique_id(coordinator.config_entry.entry_id, "health_score")
        self.entity_description = SensorEntityDescription(
            key="health_score",
            translation_key="health_score",
            icon="mdi:heart-pulse",
            entity_category=EntityCategory.DIAGNOSTIC,
        )

    @property
    def native_value(self) -> int | None:
        score, _active, _unknown = health_score(self.coordinator, self._analysis)
        return score

    @property
    def available(self) -> bool:
        return super().available and self.native_value is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        _score, active, unknown = health_score(self.coordinator, self._analysis)
        labels = {check.key: check.label for check in HEALTH_CHECKS}
        top_issues = sorted(active, key=lambda key: _HEALTH_CHECK_WEIGHTS.get(key, 10), reverse=True)
        return {
            "top_issues": [labels[key] for key in top_issues],
            "active_checks": active,
            "unknown_checks": unknown,
            "scoring": "100 minus the summed severity weight of every active check",
            "write_actions": False,
        }


def health_score_entities(coordinator: IdmCoordinator, analysis: Any = None) -> list[IdmHealthScoreSensor]:
    return [IdmHealthScoreSensor(coordinator, analysis)]


def classify_health_finding(check_key: str, active: bool | None) -> str:
    """Distinguish confirmed plant issues from sensor/communication uncertainty."""
    if active is None:
        return "sensor_or_data_unknown"
    if not active:
        return "ok"
    if "comm" in check_key or "connection" in check_key:
        return "communication_issue"
    if "sensor" in check_key or "frozen" in check_key or "implausible" in check_key:
        return "sensor_issue"
    return "plant_issue"


def summarize_health_trend(recent_scores: list[float]) -> str:
    """Classify a sequence of recent health scores into improving/stable/degrading/unknown."""
    if len(recent_scores) < 2:
        return "unknown"
    delta = recent_scores[-1] - recent_scores[0]
    if delta >= 5.0:
        return "improving"
    if delta <= -5.0:
        return "degrading"
    return "stable"
