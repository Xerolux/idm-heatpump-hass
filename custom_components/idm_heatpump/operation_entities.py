"""Home Assistant entities for persisted IDM operating analysis."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, UnitOfTime

from .coordinator import IdmCoordinator
from .entity import IdmCoordinatorEntityBase, build_entity_unique_id
from .ha_compat import BinarySensorDeviceClass
from .operation_analysis import OperationAnalysis
from .polling_plan import ensure_entity_aware_polling

AnalysisValue = int | float | datetime | None


@dataclass(frozen=True)
class OperationSensorDefinition:
    """Metadata and value function for one operating-analysis sensor."""

    key: str
    value: Callable[[OperationAnalysis], AnalysisValue]
    icon: str
    source: str
    unit: str | None = None
    device_class: SensorDeviceClass | None = None
    state_class: SensorStateClass | None = None
    enabled_by_default: bool = True
    precision: int | None = None
    # Extra per-sensor attributes rendered next to the shared recording keys.
    attributes: Callable[[OperationAnalysis], dict[str, Any]] | None = None


def _operating_share(mode: str) -> Callable[[OperationAnalysis], AnalysisValue]:
    """Return the reader for one operating mode's share."""

    def _value(analysis: OperationAnalysis) -> AnalysisValue:
        return analysis.operating_share(mode)

    return _value


_OPERATION_SENSOR_DEFINITIONS: tuple[OperationSensorDefinition, ...] = (
    OperationSensorDefinition(
        key="analysis_heat_pump_cycles_recorded",
        value=lambda analysis: analysis.total_compressor_starts,
        icon="mdi:counter",
        source="compressor",
        state_class=SensorStateClass.TOTAL_INCREASING,
    ),
    OperationSensorDefinition(
        key="analysis_heat_pump_cycles_today",
        value=lambda analysis: analysis.compressor_starts_today(),
        icon="mdi:calendar-today",
        source="compressor",
        state_class=SensorStateClass.MEASUREMENT,
    ),
    OperationSensorDefinition(
        key="analysis_heat_pump_cycles_2h",
        value=lambda analysis: analysis.compressor_starts_last_hours(2),
        icon="mdi:history",
        source="compressor",
        state_class=SensorStateClass.MEASUREMENT,
        enabled_by_default=False,
    ),
    OperationSensorDefinition(
        key="analysis_heat_pump_cycles_4h",
        value=lambda analysis: analysis.compressor_starts_last_hours(4),
        icon="mdi:history",
        source="compressor",
        state_class=SensorStateClass.MEASUREMENT,
        enabled_by_default=False,
    ),
    OperationSensorDefinition(
        key="analysis_current_cycle_duration",
        value=lambda analysis: analysis.current_cycle_minutes(),
        icon="mdi:timer-play-outline",
        source="compressor",
        unit=UnitOfTime.MINUTES,
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
        precision=1,
    ),
    OperationSensorDefinition(
        key="analysis_average_cycle_duration",
        value=lambda analysis: analysis.average_cycle_minutes(),
        icon="mdi:timer-sand-complete",
        source="compressor",
        unit=UnitOfTime.MINUTES,
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
        precision=1,
    ),
    OperationSensorDefinition(
        key="analysis_last_compressor_start",
        value=lambda analysis: analysis.last_compressor_start,
        icon="mdi:clock-start",
        source="compressor",
        device_class=SensorDeviceClass.TIMESTAMP,
    ),
    OperationSensorDefinition(
        key="analysis_last_cycle_duration",
        value=lambda analysis: (
            round(analysis.last_cycle_duration / 60.0, 1) if analysis.last_cycle_duration is not None else None
        ),
        icon="mdi:timer-check-outline",
        source="compressor",
        unit=UnitOfTime.MINUTES,
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
        precision=1,
        enabled_by_default=False,
    ),
    OperationSensorDefinition(
        key="analysis_defrost_starts_recorded",
        value=lambda analysis: analysis.total_defrost_starts,
        icon="mdi:snowflake-melt",
        source="mode",
        state_class=SensorStateClass.TOTAL_INCREASING,
        enabled_by_default=False,
    ),
    OperationSensorDefinition(
        key="analysis_defrost_starts_today",
        value=lambda analysis: analysis.defrost_starts_today(),
        icon="mdi:snowflake-melt",
        source="mode",
        state_class=SensorStateClass.MEASUREMENT,
    ),
    OperationSensorDefinition(
        key="analysis_last_defrost_start",
        value=lambda analysis: analysis.last_defrost_start,
        icon="mdi:snowflake-clock",
        source="mode",
        device_class=SensorDeviceClass.TIMESTAMP,
    ),
    OperationSensorDefinition(
        key="analysis_time_since_last_defrost",
        value=lambda analysis: analysis.minutes_since_last_defrost(),
        icon="mdi:timer-snowflake",
        source="mode",
        unit=UnitOfTime.MINUTES,
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
        precision=1,
    ),
    *(
        OperationSensorDefinition(
            key=f"analysis_operating_share_{mode}",
            value=_operating_share(mode),
            icon=icon,
            source="mode",
            unit=PERCENTAGE,
            state_class=SensorStateClass.MEASUREMENT,
            enabled_by_default=False,
            precision=1,
        )
        for mode, icon in (
            ("heating", "mdi:radiator"),
            ("dhw", "mdi:water-boiler"),
            ("cooling", "mdi:snowflake"),
            ("defrost", "mdi:snowflake-melt"),
        )
    ),
    # === Cycling figures (package 2B): everything derives from the recorded
    # starts and runs; nothing is written to the plant. ===
    OperationSensorDefinition(
        key="analysis_shortest_pause_today",
        value=lambda analysis: analysis.shortest_pause_today(),
        icon="mdi:timer-pause-outline",
        source="compressor",
        unit=UnitOfTime.MINUTES,
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
        precision=1,
        enabled_by_default=False,
    ),
    OperationSensorDefinition(
        key="analysis_short_runs_today",
        value=lambda analysis: analysis.short_runs_today(),
        icon="mdi:run-fast",
        source="compressor",
        state_class=SensorStateClass.MEASUREMENT,
        enabled_by_default=False,
    ),
    OperationSensorDefinition(
        key="analysis_critical_runs_today",
        value=lambda analysis: analysis.critical_runs_last_day(),
        icon="mdi:timer-alert-outline",
        source="compressor",
        state_class=SensorStateClass.MEASUREMENT,
    ),
    OperationSensorDefinition(
        key="analysis_minutes_per_start_week",
        value=lambda analysis: analysis.minutes_per_start_week(),
        icon="mdi:timer-outline",
        source="compressor",
        unit=UnitOfTime.MINUTES,
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
        precision=1,
    ),
    OperationSensorDefinition(
        key="analysis_minutes_per_start_month",
        value=lambda analysis: analysis.minutes_per_start_month(),
        icon="mdi:calendar-clock",
        source="compressor",
        unit=UnitOfTime.MINUTES,
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
        precision=1,
        enabled_by_default=False,
    ),
    OperationSensorDefinition(
        key="analysis_defrost_minutes_today",
        value=lambda analysis: round(analysis.defrost_seconds_today() / 60.0, 1),
        icon="mdi:snowflake-melt",
        source="mode",
        unit=UnitOfTime.MINUTES,
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
        precision=1,
        enabled_by_default=False,
    ),
    OperationSensorDefinition(
        key="analysis_defrosts_yesterday",
        value=lambda analysis: analysis.defrost_starts_yesterday(),
        icon="mdi:snowflake-melt",
        source="mode",
        state_class=SensorStateClass.MEASUREMENT,
        enabled_by_default=False,
        attributes=lambda analysis: {
            "defrost_minutes_yesterday": round(analysis.defrost_seconds_yesterday() / 60.0, 1),
        },
    ),
    OperationSensorDefinition(
        key="analysis_cycles_yesterday",
        value=lambda analysis: analysis.compressor_starts_yesterday(),
        icon="mdi:history",
        source="compressor",
        state_class=SensorStateClass.MEASUREMENT,
    ),
    OperationSensorDefinition(
        key="analysis_cycles_season",
        value=lambda analysis: analysis.compressor_starts_season(),
        icon="mdi:calendar-range",
        source="compressor",
        state_class=SensorStateClass.MEASUREMENT,
        attributes=lambda analysis: {
            "season_start": analysis.season_start(),
            "season_start_month": analysis.season_start_month,
        },
    ),
)


def runtime_operation_analysis(runtime_data: Any) -> OperationAnalysis | None:
    """Return only a real tracker, never a truthy MagicMock or legacy placeholder."""
    analysis = getattr(runtime_data, "operation_analysis", None)
    return analysis if isinstance(analysis, OperationAnalysis) else None


def operation_sensor_entities(
    coordinator: IdmCoordinator,
    analysis: OperationAnalysis | None,
) -> list[IdmOperationSensor]:
    """Create analysis sensors only for verified source registers."""
    if analysis is None:
        return []
    ensure_entity_aware_polling(coordinator)
    return [
        IdmOperationSensor(coordinator, analysis, definition)
        for definition in _OPERATION_SENSOR_DEFINITIONS
        if (definition.source == "compressor" and analysis.supports_compressor)
        or (definition.source == "mode" and analysis.supports_operating_mode)
    ]


class IdmOperationSensor(IdmCoordinatorEntityBase, SensorEntity):
    """Sensor backed by the restart-safe operation analysis tracker."""

    def __init__(
        self,
        coordinator: IdmCoordinator,
        analysis: OperationAnalysis,
        definition: OperationSensorDefinition,
    ) -> None:
        super().__init__(coordinator)
        self._analysis = analysis
        self._definition = definition
        entry_id = coordinator.config_entry.entry_id  # type: ignore[union-attr]
        self._attr_unique_id = build_entity_unique_id(entry_id, definition.key)
        self.entity_description = SensorEntityDescription(
            key=definition.key,
            translation_key=definition.key,
            icon=definition.icon,
            native_unit_of_measurement=definition.unit,
            device_class=definition.device_class,
            state_class=definition.state_class,
            entity_registry_enabled_default=definition.enabled_by_default,
            suggested_display_precision=definition.precision,
        )

    @property
    def native_value(self) -> AnalysisValue:
        return self._definition.value(self._analysis)

    @property
    def available(self) -> bool:
        return super().available and self.native_value is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        attributes: dict[str, Any] = {
            "recording_scope": "observed_since_feature_activation",
            "compressor_counting_method": "aggregate_any_compressor_off_to_on_except_defrost_runs",
        }
        if self._definition.key.startswith("analysis_compressor") or self._definition.key.startswith(
            "analysis_average_cycle"
        ):
            attributes["completed_cycles_used_for_average"] = len(self._analysis.completed_cycle_durations)
        if self._definition.attributes is not None:
            attributes.update(self._definition.attributes(self._analysis))
        return attributes


def short_cycle_binary_entities(
    coordinator: IdmCoordinator,
    analysis: OperationAnalysis | None,
) -> list[IdmShortCycleBinarySensor]:
    """Create the short-cycle warning only for verified compressor sources."""
    if analysis is None or not analysis.supports_compressor:
        return []
    ensure_entity_aware_polling(coordinator)
    return [IdmShortCycleBinarySensor(coordinator, analysis)]


class IdmShortCycleBinarySensor(IdmCoordinatorEntityBase, BinarySensorEntity):
    """Problem sensor indicating that the last fully observed cycle was short."""

    def __init__(self, coordinator: IdmCoordinator, analysis: OperationAnalysis) -> None:
        super().__init__(coordinator)
        self._analysis = analysis
        entry_id = coordinator.config_entry.entry_id  # type: ignore[union-attr]
        self._attr_unique_id = build_entity_unique_id(
            entry_id,
            "analysis_last_cycle_short",
        )
        self.entity_description = BinarySensorEntityDescription(
            key="analysis_last_cycle_short",
            name="Letzter Verdichtertakt zu kurz",
            translation_key="analysis_last_cycle_short",
            icon="mdi:timer-alert-outline",
            device_class=BinarySensorDeviceClass.PROBLEM,
        )

    @property
    def is_on(self) -> bool | None:
        return self._analysis.last_cycle_was_short

    @property
    def available(self) -> bool:
        return super().available and self.is_on is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        duration = self._analysis.last_cycle_duration
        return {
            "threshold_minutes": self._analysis.short_cycle_minutes,
            "last_cycle_minutes": round(duration / 60.0, 1) if duration is not None else None,
            "last_cycle_ended": self._analysis.last_cycle_ended,
        }


def conspicuous_cycling_binary_entities(
    coordinator: IdmCoordinator,
    analysis: OperationAnalysis | None,
) -> list[IdmConspicuousCyclingBinarySensor]:
    """Create the cycling marker only for verified compressor sources."""
    if analysis is None or not analysis.supports_compressor:
        return []
    ensure_entity_aware_polling(coordinator)
    return [IdmConspicuousCyclingBinarySensor(coordinator, analysis)]


class IdmConspicuousCyclingBinarySensor(IdmCoordinatorEntityBase, BinarySensorEntity):
    """Problem sensor marking conspicuous cycling against configurable limits.

    The assessment derives purely from observed starts and runs; an automation
    can react to it without any write reaching the heat pump.
    """

    def __init__(self, coordinator: IdmCoordinator, analysis: OperationAnalysis) -> None:
        super().__init__(coordinator)
        self._analysis = analysis
        entry_id = coordinator.config_entry.entry_id  # type: ignore[union-attr]
        self._attr_unique_id = build_entity_unique_id(
            entry_id,
            "analysis_conspicuous_cycling",
        )
        self.entity_description = BinarySensorEntityDescription(
            key="analysis_conspicuous_cycling",
            translation_key="analysis_conspicuous_cycling",
            icon="mdi:flash-alert",
            device_class=BinarySensorDeviceClass.PROBLEM,
        )

    @property
    def is_on(self) -> bool | None:
        # Before the first valid compressor observation the recorder cannot
        # judge anything; stay unavailable instead of reporting a verdict.
        if not self._analysis.compressor_reconciled:
            return None
        return self._analysis.conspicuous_cycling().conspicuous

    @property
    def available(self) -> bool:
        return super().available and self.is_on is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        assessment = self._analysis.conspicuous_cycling()
        return {
            "triggers": list(assessment.triggers),
            "starts_last_hour": assessment.starts_last_hour,
            "max_starts_any_hour_24h": assessment.max_starts_any_hour_24h,
            "starts_last_day": assessment.starts_last_day,
            "critical_runs_last_day": assessment.critical_runs_last_day,
            "limits": {
                "starts_per_hour": self._analysis.cycling_starts_per_hour,
                "critical_run_minutes": self._analysis.cycling_critical_run_minutes,
                "starts_per_day": self._analysis.cycling_starts_per_day,
            },
            "recording_scope": "observed_since_feature_activation",
            "compressor_counting_method": "aggregate_any_compressor_off_to_on_except_defrost_runs",
        }
