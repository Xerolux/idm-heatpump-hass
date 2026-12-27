"""Home Assistant entities for the read-only predictive advisor."""

from __future__ import annotations

import math
from datetime import datetime, timedelta
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.util import dt as dt_util

from .advisor_engine import AdvisorEngine
from .advisor_evidence import REVIEW_STATES, AnalysisHistory, render_analysis
from .advisor_operation_reason import OperationReason, compose_operation_reason
from .const import DEFAULT_ADVISOR_DESIGN_OUTDOOR_TEMP, DEFAULT_ADVISOR_RATED_POWER_KW
from .coordinator import IdmCoordinator
from .entity import IdmCoordinatorEntityBase, build_entity_unique_id
from .ha_compat import BinarySensorDeviceClass
from .polling_plan import ensure_entity_aware_polling
from .predictive_advisor import (
    ADVISOR_STAGES,
    PredictiveAdvisor,
    confidence_level,
)


def runtime_predictive_advisor(runtime_data: Any) -> PredictiveAdvisor | None:
    """Return only a real advisor, never a truthy MagicMock or legacy placeholder."""
    advisor = getattr(runtime_data, "predictive_advisor", None)
    return advisor if isinstance(advisor, PredictiveAdvisor) else None


def runtime_advisor_engine(runtime_data: Any) -> AdvisorEngine | None:
    """Return only a real engine, never a truthy MagicMock."""
    engine = getattr(runtime_data, "advisor_engine", None)
    return engine if isinstance(engine, AdvisorEngine) else None


def predictive_advisor_sensor_entities(
    coordinator: IdmCoordinator,
    advisor: PredictiveAdvisor | None,
) -> list[IdmAdvisorStatusSensor | IdmAdvisorRecommendationSensor]:
    """Create the advisor status and recommendation sensors."""
    if advisor is None:
        return []
    ensure_entity_aware_polling(coordinator)
    return [IdmAdvisorStatusSensor(coordinator, advisor), IdmAdvisorRecommendationSensor(coordinator, advisor)]


def predictive_advisor_binary_entities(
    coordinator: IdmCoordinator,
    advisor: PredictiveAdvisor | None,
) -> list[IdmAdvisorOptimizationBinarySensor]:
    """Create the optimization-available binary sensor."""
    if advisor is None:
        return []
    return [IdmAdvisorOptimizationBinarySensor(coordinator, advisor)]


def predictive_advisor_producer_entities(
    coordinator: IdmCoordinator,
    advisor: PredictiveAdvisor | None,
    engine: AdvisorEngine | None,
    *,
    design_outdoor_temp_c: float = DEFAULT_ADVISOR_DESIGN_OUTDOOR_TEMP,
    rated_power_kw: float = DEFAULT_ADVISOR_RATED_POWER_KW,
) -> list[AdvisorProducerEntity]:
    """Create the producer-backed advisor sensors (roadmap phases 2-9).

    ``design_outdoor_temp_c`` is the local standard's outdoor design point
    behind the design heat load and the oversize factor; a ``rated_power_kw``
    of 0 keeps the oversize factor off.
    """
    if advisor is None or engine is None:
        return []
    ensure_entity_aware_polling(coordinator)
    entities: list[AdvisorProducerEntity] = [
        IdmAdvisorConfidenceSensor(coordinator, advisor),
        IdmAdvisorOperationReasonSensor(coordinator, engine),
        IdmAdvisorHealthScoreSensor(coordinator, engine),
        IdmAdvisorEfficiencySensor(coordinator, engine),
        IdmAdvisorExpectedCopSensor(coordinator, engine),
        IdmAdvisorBuildingHeatLossSensor(coordinator, engine),
        IdmAdvisorBuildingInertiaSensor(coordinator, engine),
        IdmAdvisorOptimalFlowSensor(coordinator, engine),
        IdmAdvisorHeatingLimitSensor(coordinator, engine),
        IdmAdvisorDesignHeatLoadSensor(coordinator, engine, design_outdoor_temp_c=design_outdoor_temp_c),
        IdmAdvisorDhwWindowSensor(coordinator, engine),
        IdmAdvisorHeatDemandSensor(coordinator, engine),
        IdmAdvisorPlanSensor(coordinator, engine),
        IdmAdvisorEvidenceSensor(coordinator, "advisor_changes"),
        IdmAdvisorEvidenceSensor(coordinator, "advisor_optimization_review"),
    ]
    if rated_power_kw > 0:
        entities.append(
            IdmAdvisorOversizeFactorSensor(
                coordinator,
                engine,
                rated_power_kw=rated_power_kw,
                design_outdoor_temp_c=design_outdoor_temp_c,
            )
        )
    entities.extend(IdmAdvisorCurveSensor(coordinator, engine, circuit) for circuit in engine.circuits)
    return entities


def predictive_advisor_anomaly_binary(
    coordinator: IdmCoordinator,
    advisor: PredictiveAdvisor | None,
    engine: AdvisorEngine | None,
) -> list[IdmAdvisorAnomalyBinarySensor]:
    """Create the anomaly binary sensor (binary_sensor platform)."""
    if advisor is None or engine is None:
        return []
    return [IdmAdvisorAnomalyBinarySensor(coordinator, engine)]


class IdmAdvisorStatusSensor(IdmCoordinatorEntityBase, SensorEntity):
    """Observation stage, capabilities and data quality of the advisor."""

    def __init__(self, coordinator: IdmCoordinator, advisor: PredictiveAdvisor) -> None:
        super().__init__(coordinator)
        self._advisor = advisor
        entry_id = coordinator.config_entry.entry_id  # type: ignore[union-attr]
        self._attr_unique_id = build_entity_unique_id(entry_id, "advisor_status")
        self._attr_options = list(ADVISOR_STAGES)
        self.entity_description = SensorEntityDescription(
            key="advisor_status",
            translation_key="advisor_status",
            icon="mdi:progress-clock",
            entity_category=EntityCategory.DIAGNOSTIC,
            device_class=SensorDeviceClass.ENUM,
        )

    @property
    def native_value(self) -> str | None:
        return self._advisor.stage if self._advisor.first_observed is not None else None

    @property
    def available(self) -> bool:
        return super().available and self.native_value is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        # Deliberately free of values that change every snapshot: attributes
        # are part of the state, and per-sample counters would persist a
        # recorder row per scan interval. The full per-key quality table
        # lives in the config-entry diagnostics; the confidence *level*
        # stands in for the float (the confidence sensor publishes the
        # precise value).
        return {
            "observation_days": int(self._advisor.observation_days or 0),
            "recommendations_allowed_after_days": 7,
            "long_term_baselines_after_days": 30,
            "confidence_level": str(confidence_level(self._advisor.confidence)),
            "capabilities": self._advisor.capabilities.as_dict(),
            "active_recommendations": [rec.id for rec in self._advisor.active_recommendations],
            "history_entries": len(self._advisor.history),
            "event": "idm_advisor_recommendation",
            "write_actions": False,
        }


class IdmAdvisorRecommendationSensor(IdmCoordinatorEntityBase, SensorEntity):
    """Active advisor recommendations with their full, explainable payloads."""

    _unrecorded_attributes = frozenset({"recommendations", "history"})

    def __init__(self, coordinator: IdmCoordinator, advisor: PredictiveAdvisor) -> None:
        super().__init__(coordinator)
        self._advisor = advisor
        entry_id = coordinator.config_entry.entry_id  # type: ignore[union-attr]
        self._attr_unique_id = build_entity_unique_id(entry_id, "advisor_recommendations")
        self.entity_description = SensorEntityDescription(
            key="advisor_recommendations",
            translation_key="advisor_recommendations",
            icon="mdi:playlist-check",
            entity_category=EntityCategory.DIAGNOSTIC,
        )

    @property
    def native_value(self) -> int:
        return self._advisor.recommendation_count

    @property
    def available(self) -> bool:
        return super().available and self._advisor.first_observed is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        language = getattr(getattr(getattr(self, "hass", None), "config", None), "language", "en")
        language = language if isinstance(language, str) else "en"
        return {
            "recommendations": [rec.summary(language) for rec in self._advisor.active_recommendations],
            "history": [rec.summary(language) for rec in list(self._advisor.history)[-20:]],
            "event": "idm_advisor_recommendation",
            "write_actions": False,
        }


class IdmAdvisorOptimizationBinarySensor(IdmCoordinatorEntityBase, BinarySensorEntity):
    """On while at least one unhandled advisor recommendation is active."""

    def __init__(self, coordinator: IdmCoordinator, advisor: PredictiveAdvisor) -> None:
        super().__init__(coordinator)
        self._advisor = advisor
        entry_id = coordinator.config_entry.entry_id  # type: ignore[union-attr]
        self._attr_unique_id = build_entity_unique_id(entry_id, "advisor_optimization_available")
        self.entity_description = BinarySensorEntityDescription(
            key="advisor_optimization_available",
            translation_key="advisor_optimization_available",
            icon="mdi:thumb-up-outline",
        )

    @property
    def is_on(self) -> bool:
        return self._advisor.optimization_available

    @property
    def available(self) -> bool:
        return super().available and self._advisor.first_observed is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "unhandled_recommendations": [
                rec.id for rec in self._advisor.active_recommendations if rec.status in ("new", "viewed")
            ],
            "write_actions": False,
        }


# ----------------------------------------------------------------------
# Producer entities (roadmap phases 2-9)
# ----------------------------------------------------------------------


def _coordinator_number(coordinator: IdmCoordinator, key: str) -> float | None:
    value = coordinator.data.get(key) if isinstance(coordinator.data, dict) else None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    numeric = float(value)
    return numeric if math.isfinite(numeric) else None


class IdmAdvisorConfidenceSensor(IdmCoordinatorEntityBase, SensorEntity):
    """Framework-level confidence in percent with the documented level."""

    def __init__(self, coordinator: IdmCoordinator, advisor: PredictiveAdvisor) -> None:
        super().__init__(coordinator)
        self._advisor = advisor
        entry_id = coordinator.config_entry.entry_id  # type: ignore[union-attr]
        self._attr_unique_id = build_entity_unique_id(entry_id, "advisor_confidence")
        self.entity_description = SensorEntityDescription(
            key="advisor_confidence",
            translation_key="advisor_confidence",
            icon="mdi:gauge",
            entity_category=EntityCategory.DIAGNOSTIC,
            native_unit_of_measurement="%",
        )

    @property
    def native_value(self) -> int | None:
        if self._advisor.first_observed is None:
            return None
        return round(self._advisor.confidence * 100)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "level": str(confidence_level(self._advisor.confidence)),
            "formula": "60% observation coverage (14 days) + 40% usable samples",
            "write_actions": False,
        }


class IdmAdvisorOperationReasonSensor(IdmCoordinatorEntityBase, SensorEntity):
    """Why the heat pump runs right now, with the numbers behind it."""

    def __init__(self, coordinator: IdmCoordinator, engine: AdvisorEngine) -> None:
        super().__init__(coordinator)
        self._engine = engine
        entry_id = coordinator.config_entry.entry_id  # type: ignore[union-attr]
        self._attr_unique_id = build_entity_unique_id(entry_id, "advisor_operation_reason")
        self.entity_description = SensorEntityDescription(
            key="advisor_operation_reason",
            translation_key="advisor_operation_reason",
            icon="mdi:help-circle-outline",
            entity_category=EntityCategory.DIAGNOSTIC,
        )
        # The composed reason is identical for one snapshot; caching it by
        # data identity keeps native_value/available/attributes from
        # recomputing it three times per coordinator refresh.
        self._reason_data: dict[str, Any] | None = None
        self._reason_value: OperationReason | None = None

    def _reason(self) -> OperationReason | None:
        data = self.coordinator.data
        if not isinstance(data, dict):
            return None
        if data is not self._reason_data:
            self._reason_data = data
            self._reason_value = compose_operation_reason(
                data,
                demand_reason=self._engine.demand_reason_label,
                circuits=self._engine.circuits,
                unused_registers=getattr(self.coordinator, "unused_registers", frozenset()),
            )
        return self._reason_value

    @property
    def native_value(self) -> str | None:
        reason = self._reason()
        return reason.label if reason is not None else None

    @property
    def available(self) -> bool:
        return super().available and self._reason() is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        reason = self._reason()
        if reason is None:
            return {"write_actions": False}
        return {**reason.details, "explanation": reason.explanation, "mode": reason.mode_label, "write_actions": False}


class IdmAdvisorAnomalyBinarySensor(IdmCoordinatorEntityBase, BinarySensorEntity):
    """On while the advisor holds at least one anomaly recommendation."""

    def __init__(self, coordinator: IdmCoordinator, engine: AdvisorEngine) -> None:
        super().__init__(coordinator)
        self._engine = engine
        entry_id = coordinator.config_entry.entry_id  # type: ignore[union-attr]
        self._attr_unique_id = build_entity_unique_id(entry_id, "advisor_anomaly_detected")
        self.entity_description = BinarySensorEntityDescription(
            key="advisor_anomaly_detected",
            translation_key="advisor_anomaly_detected",
            icon="mdi:alert-circle-check-outline",
            device_class=BinarySensorDeviceClass.PROBLEM,
        )

    @property
    def is_on(self) -> bool:
        return self._engine.anomaly_active

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"findings": self._engine.anomaly_findings, "write_actions": False}


class IdmAdvisorHealthScoreSensor(IdmCoordinatorEntityBase, SensorEntity):
    """Plant health score with its documented component composition."""

    def __init__(self, coordinator: IdmCoordinator, engine: AdvisorEngine) -> None:
        super().__init__(coordinator)
        self._engine = engine
        entry_id = coordinator.config_entry.entry_id  # type: ignore[union-attr]
        self._attr_unique_id = build_entity_unique_id(entry_id, "advisor_health_score")
        self.entity_description = SensorEntityDescription(
            key="advisor_health_score",
            translation_key="advisor_health_score",
            icon="mdi:heart-pulse",
            entity_category=EntityCategory.DIAGNOSTIC,
        )

    @property
    def native_value(self) -> int | None:
        score = self._engine.health["score"]
        return score if isinstance(score, int) else None

    @property
    def available(self) -> bool:
        return super().available and self.native_value is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        health = self._engine.health
        return {
            "components": health["components"],
            "composition": "100 - 30 per warning / 12 per hint finding per domain; mean of available domains",
            "write_actions": False,
        }


class IdmAdvisorEfficiencySensor(IdmCoordinatorEntityBase, SensorEntity):
    """Efficiency score: observed COP vs. the learned COP map."""

    def __init__(self, coordinator: IdmCoordinator, engine: AdvisorEngine) -> None:
        super().__init__(coordinator)
        self._engine = engine
        entry_id = coordinator.config_entry.entry_id  # type: ignore[union-attr]
        self._attr_unique_id = build_entity_unique_id(entry_id, "advisor_efficiency_score")
        self.entity_description = SensorEntityDescription(
            key="advisor_efficiency_score",
            translation_key="advisor_efficiency_score",
            icon="mdi:leaf",
            entity_category=EntityCategory.DIAGNOSTIC,
        )

    @property
    def native_value(self) -> int | None:
        score = self._engine.efficiency["score"]
        return score if isinstance(score, int) else None

    @property
    def available(self) -> bool:
        return super().available and self.native_value is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        efficiency = self._engine.efficiency
        return {
            "expected_cop": efficiency["expected_cop"],
            "observed_cop_7d": efficiency["observed_cop"],
            "observed_cop_heating_7d": efficiency["observed_cop_heating_7d"],
            "observed_cop_dhw_7d": efficiency["observed_cop_dhw_7d"],
            "deviation_percent": efficiency["deviation_percent"],
            "write_actions": False,
        }


class IdmAdvisorExpectedCopSensor(IdmCoordinatorEntityBase, SensorEntity):
    """COP the learned map expects at the current operating point."""

    _unrecorded_attributes = frozenset({"cop_curve"})

    def __init__(self, coordinator: IdmCoordinator, engine: AdvisorEngine) -> None:
        super().__init__(coordinator)
        self._engine = engine
        entry_id = coordinator.config_entry.entry_id  # type: ignore[union-attr]
        self._attr_unique_id = build_entity_unique_id(entry_id, "advisor_expected_cop")
        self.entity_description = SensorEntityDescription(
            key="advisor_expected_cop",
            translation_key="advisor_expected_cop",
            icon="mdi:medal-outline",
            entity_category=EntityCategory.DIAGNOSTIC,
            suggested_display_precision=2,
        )

    @property
    def native_value(self) -> float | None:
        cop = self._engine.efficiency["expected_cop"]
        return float(cop) if isinstance(cop, (int, float)) else None

    @property
    def available(self) -> bool:
        return super().available and self.native_value is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        efficiency = self._engine.efficiency
        return {
            "learned_hours": efficiency["expected_cop_hours"],
            "deviation_percent": efficiency["deviation_percent"],
            # The full learned curve per outdoor bin; excluded from the
            # recorder so the attribute churn does not build state history.
            "cop_curve": self._engine.analytics.cop_curve(),
            "write_actions": False,
        }


class IdmAdvisorBuildingHeatLossSensor(IdmCoordinatorEntityBase, SensorEntity):
    """Building heat loss from the thermal-power regression."""

    def __init__(self, coordinator: IdmCoordinator, engine: AdvisorEngine) -> None:
        super().__init__(coordinator)
        self._engine = engine
        entry_id = coordinator.config_entry.entry_id  # type: ignore[union-attr]
        self._attr_unique_id = build_entity_unique_id(entry_id, "advisor_building_heat_loss")
        self.entity_description = SensorEntityDescription(
            key="advisor_building_heat_loss",
            translation_key="advisor_building_heat_loss",
            icon="mdi:home-outline",
            entity_category=EntityCategory.DIAGNOSTIC,
            native_unit_of_measurement="W/K",
            suggested_display_precision=1,
        )

    @property
    def native_value(self) -> float | None:
        return self._engine.analytics.heat_loss_w_per_k

    @property
    def available(self) -> bool:
        return super().available and self.native_value is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {**self._engine.analytics.building_model, "write_actions": False}


class IdmAdvisorBuildingInertiaSensor(IdmCoordinatorEntityBase, SensorEntity):
    """Thermal inertia estimate from observed cooldown episodes."""

    def __init__(self, coordinator: IdmCoordinator, engine: AdvisorEngine) -> None:
        super().__init__(coordinator)
        self._engine = engine
        entry_id = coordinator.config_entry.entry_id  # type: ignore[union-attr]
        self._attr_unique_id = build_entity_unique_id(entry_id, "advisor_building_thermal_inertia")
        self.entity_description = SensorEntityDescription(
            key="advisor_building_thermal_inertia",
            translation_key="advisor_building_thermal_inertia",
            icon="mdi:timer-sand",
            entity_category=EntityCategory.DIAGNOSTIC,
            native_unit_of_measurement="kWh/K",
            suggested_display_precision=1,
        )

    @property
    def native_value(self) -> float | None:
        return self._engine.analytics.thermal_inertia_kwh_per_k

    @property
    def available(self) -> bool:
        return super().available and self.native_value is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {**self._engine.analytics.building_model, "write_actions": False}


class IdmAdvisorOptimalFlowSensor(IdmCoordinatorEntityBase, SensorEntity):
    """Flow temperature the learned building curve needs right now."""

    def __init__(self, coordinator: IdmCoordinator, engine: AdvisorEngine) -> None:
        super().__init__(coordinator)
        self._engine = engine
        entry_id = coordinator.config_entry.entry_id  # type: ignore[union-attr]
        self._attr_unique_id = build_entity_unique_id(entry_id, "advisor_optimal_flow_temp")
        self.entity_description = SensorEntityDescription(
            key="advisor_optimal_flow_temp",
            translation_key="advisor_optimal_flow_temp",
            icon="mdi:thermometer-lines",
            entity_category=EntityCategory.DIAGNOSTIC,
            device_class=SensorDeviceClass.TEMPERATURE,
            native_unit_of_measurement="°C",
            suggested_display_precision=1,
        )

    @property
    def native_value(self) -> float | None:
        outdoor = _coordinator_number(self.coordinator, "outdoor_temp")
        if outdoor is None:
            return None
        return self._engine.analytics.optimal_flow_temp(outdoor)

    @property
    def available(self) -> bool:
        return super().available and self.native_value is not None


class IdmAdvisorHeatingLimitSensor(IdmCoordinatorEntityBase, SensorEntity):
    """Outdoor temperature where the fitted building demand reaches zero."""

    def __init__(self, coordinator: IdmCoordinator, engine: AdvisorEngine) -> None:
        super().__init__(coordinator)
        self._engine = engine
        entry_id = coordinator.config_entry.entry_id  # type: ignore[union-attr]
        self._attr_unique_id = build_entity_unique_id(entry_id, "advisor_heating_limit")
        self.entity_description = SensorEntityDescription(
            key="advisor_heating_limit",
            translation_key="advisor_heating_limit",
            icon="mdi:thermometer-low",
            entity_category=EntityCategory.DIAGNOSTIC,
            device_class=SensorDeviceClass.TEMPERATURE,
            native_unit_of_measurement="°C",
            state_class=None,
            suggested_display_precision=1,
        )

    @property
    def native_value(self) -> float | None:
        return self._engine.analytics.heating_limit_c()

    @property
    def available(self) -> bool:
        return super().available and self.native_value is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"write_actions": False}


class IdmAdvisorDesignHeatLoadSensor(IdmCoordinatorEntityBase, SensorEntity):
    """Heat demand of the fitted building at the configured design point."""

    def __init__(self, coordinator: IdmCoordinator, engine: AdvisorEngine, *, design_outdoor_temp_c: float) -> None:
        super().__init__(coordinator)
        self._engine = engine
        self._design_outdoor_temp_c = design_outdoor_temp_c
        entry_id = coordinator.config_entry.entry_id  # type: ignore[union-attr]
        self._attr_unique_id = build_entity_unique_id(entry_id, "advisor_design_heat_load")
        self.entity_description = SensorEntityDescription(
            key="advisor_design_heat_load",
            translation_key="advisor_design_heat_load",
            icon="mdi:radiator",
            entity_category=EntityCategory.DIAGNOSTIC,
            device_class=SensorDeviceClass.POWER,
            native_unit_of_measurement="kW",
            state_class=None,
            suggested_display_precision=2,
        )

    @property
    def native_value(self) -> float | None:
        return self._engine.analytics.design_heat_load_kw(self._design_outdoor_temp_c)

    @property
    def available(self) -> bool:
        return super().available and self.native_value is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "design_outdoor_temp": self._design_outdoor_temp_c,
            "design_indoor_temp": 20.0,
            "heat_loss_w_per_k": self._engine.analytics.heat_loss_w_per_k,
            "write_actions": False,
        }


class IdmAdvisorOversizeFactorSensor(IdmCoordinatorEntityBase, SensorEntity):
    """Rated heating capacity against the fitted design heat load.

    Offered only when a rated power is configured (the factory gate). The
    rated capacity is the numerator, so the factor reads as "times the design
    demand": well above 1 is a plant with more capacity than the design point
    asks for (oversized), below 1 one that could not cover the design point
    alone.
    """

    def __init__(
        self,
        coordinator: IdmCoordinator,
        engine: AdvisorEngine,
        *,
        rated_power_kw: float,
        design_outdoor_temp_c: float,
    ) -> None:
        super().__init__(coordinator)
        self._engine = engine
        self._rated_power_kw = rated_power_kw
        self._design_outdoor_temp_c = design_outdoor_temp_c
        entry_id = coordinator.config_entry.entry_id  # type: ignore[union-attr]
        self._attr_unique_id = build_entity_unique_id(entry_id, "advisor_oversize_factor")
        self.entity_description = SensorEntityDescription(
            key="advisor_oversize_factor",
            translation_key="advisor_oversize_factor",
            icon="mdi:scale",
            entity_category=EntityCategory.DIAGNOSTIC,
            state_class=None,
            suggested_display_precision=2,
        )

    @property
    def native_value(self) -> float | None:
        design_load = self._engine.analytics.design_heat_load_kw(self._design_outdoor_temp_c)
        if design_load is None or design_load <= 0:
            return None
        return self._rated_power_kw / design_load

    @property
    def available(self) -> bool:
        return super().available and self.native_value is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "rated_power_kw": self._rated_power_kw,
            "design_heat_load_kw": self._engine.analytics.design_heat_load_kw(self._design_outdoor_temp_c),
            "design_outdoor_temp": self._design_outdoor_temp_c,
            "write_actions": False,
        }


class IdmAdvisorCurveSensor(IdmCoordinatorEntityBase, SensorEntity):
    """Per-circuit heating-curve recommendation state."""

    def __init__(self, coordinator: IdmCoordinator, engine: AdvisorEngine, circuit: str) -> None:
        super().__init__(coordinator)
        self._engine = engine
        self._circuit = circuit
        entry_id = coordinator.config_entry.entry_id  # type: ignore[union-attr]
        self._attr_unique_id = build_entity_unique_id(entry_id, f"advisor_hc_{circuit}_curve_recommendation")
        self._attr_translation_placeholders = {"circuit": circuit.upper()}
        self.entity_description = SensorEntityDescription(
            key=f"advisor_hc_{circuit}_curve_recommendation",
            translation_key="advisor_curve_recommendation",
            icon="mdi:chart-bell-curve",
            entity_category=EntityCategory.DIAGNOSTIC,
            suggested_display_precision=2,
        )

    @property
    def native_value(self) -> float | None:
        recommendation = self._engine.curve_recommendations.get(self._circuit)
        return recommendation["recommended"] if recommendation else None

    @property
    def available(self) -> bool:
        return super().available and self.native_value is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        recommendation = self._engine.curve_recommendations.get(self._circuit)
        return {**(recommendation or {}), "write_actions": False}


class IdmAdvisorDhwWindowSensor(IdmCoordinatorEntityBase, SensorEntity):
    """Recommended hot-water charging window from PV or price forecasts."""

    def __init__(self, coordinator: IdmCoordinator, engine: AdvisorEngine) -> None:
        super().__init__(coordinator)
        self._engine = engine
        entry_id = coordinator.config_entry.entry_id  # type: ignore[union-attr]
        self._attr_unique_id = build_entity_unique_id(entry_id, "advisor_dhw_recommendation")
        self.entity_description = SensorEntityDescription(
            key="advisor_dhw_recommendation",
            translation_key="advisor_dhw_recommendation",
            icon="mdi:water-boiler",
            entity_category=EntityCategory.DIAGNOSTIC,
        )

    @property
    def native_value(self) -> str | None:
        window = self._engine.dhw_window
        if window is None:
            return None
        start = datetime.fromisoformat(window["start"])
        end = start + timedelta(hours=int(window.get("hours", 3)))
        # The window timestamps are UTC; render them in the user's zone.
        return f"{dt_util.as_local(start).strftime('%H:%M')}-{dt_util.as_local(end).strftime('%H:%M')}"

    @property
    def available(self) -> bool:
        return super().available and self.native_value is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {**(self._engine.dhw_window or {}), "write_actions": False}


class IdmAdvisorHeatDemandSensor(IdmCoordinatorEntityBase, SensorEntity):
    """Predicted thermal heat demand for the next 24 hours."""

    def __init__(self, coordinator: IdmCoordinator, engine: AdvisorEngine) -> None:
        super().__init__(coordinator)
        self._engine = engine
        entry_id = coordinator.config_entry.entry_id  # type: ignore[union-attr]
        self._attr_unique_id = build_entity_unique_id(entry_id, "advisor_predicted_heat_demand")
        self.entity_description = SensorEntityDescription(
            key="advisor_predicted_heat_demand",
            translation_key="advisor_predicted_heat_demand",
            icon="mdi:radiator",
            entity_category=EntityCategory.DIAGNOSTIC,
            device_class=SensorDeviceClass.ENERGY,
            native_unit_of_measurement="kWh",
            suggested_display_precision=1,
        )

    @property
    def native_value(self) -> float | None:
        plan = self._engine.plan or {}
        value = plan.get("predicted_heat_demand_kwh")
        return float(value) if isinstance(value, (int, float)) else None

    @property
    def available(self) -> bool:
        return super().available and self.native_value is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        plan = self._engine.plan or {}
        return {
            "expected_pv_kwh": plan.get("expected_pv_kwh"),
            "indoor_reference": "measured room temperature, 21 C fallback",
            "write_actions": False,
        }


class IdmAdvisorPlanSensor(IdmCoordinatorEntityBase, SensorEntity):
    """The joined 24-hour plan summary."""

    def __init__(self, coordinator: IdmCoordinator, engine: AdvisorEngine) -> None:
        super().__init__(coordinator)
        self._engine = engine
        entry_id = coordinator.config_entry.entry_id  # type: ignore[union-attr]
        self._attr_unique_id = build_entity_unique_id(entry_id, "advisor_next_24h")
        self._attr_options = ["ok", "attention"]
        self.entity_description = SensorEntityDescription(
            key="advisor_next_24h",
            translation_key="advisor_next_24h",
            icon="mdi:calendar-clock",
            entity_category=EntityCategory.DIAGNOSTIC,
            device_class=SensorDeviceClass.ENUM,
        )

    @property
    def native_value(self) -> str | None:
        plan = self._engine.plan
        if plan is None:
            return None
        return "attention" if plan.get("dhw_window_conflicts_with_expensive_hours") else "ok"

    @property
    def available(self) -> bool:
        return super().available and self.native_value is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {**(self._engine.plan or {}), "write_actions": False}


class IdmAdvisorEvidenceSensor(IdmCoordinatorEntityBase, SensorEntity):
    """Expose the shared changes and optimization review without enabling AI."""

    def __init__(self, coordinator: IdmCoordinator, key: str) -> None:
        super().__init__(coordinator)
        assert coordinator.config_entry is not None
        self._attr_unique_id = build_entity_unique_id(coordinator.config_entry.entry_id, key)
        self.entity_description = SensorEntityDescription(
            key=key,
            translation_key=key,
            icon="mdi:chart-timeline-variant" if key == "advisor_changes" else "mdi:clipboard-check-outline",
            entity_category=EntityCategory.DIAGNOSTIC,
            device_class=SensorDeviceClass.ENUM if key == "advisor_optimization_review" else None,
        )
        if key == "advisor_optimization_review":
            self._attr_options = list(REVIEW_STATES)

    def _analysis(self) -> dict[str, Any] | None:
        history = getattr(self.coordinator, "analysis_history", None)
        return history.analysis() if isinstance(history, AnalysisHistory) else None

    @property
    def native_value(self) -> str | int | None:
        analysis = self._analysis()
        if analysis is None:
            return None
        if self.entity_description.key == "advisor_changes":
            return (
                len(analysis["changes"])
                if analysis["changes"] or analysis["comparison"].get("status") == "observed_comparison"
                else None
            )
        return str(analysis["optimization_review"]["status"])

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        analysis = self._analysis()
        if analysis is None:
            return {"write_actions": False}
        language = getattr(getattr(getattr(self, "hass", None), "config", None), "language", "en")
        language = language if isinstance(language, str) else "en"
        review = self.entity_description.key == "advisor_optimization_review"
        return {
            "findings": analysis["optimization_review"] if review else analysis["changes"],
            "explanation": render_analysis(analysis, language, topic="optimization" if review else "changes"),
            "missing_evidence": analysis["missing_evidence"],
            "write_actions": False,
        }


AdvisorProducerEntity = (
    IdmAdvisorConfidenceSensor
    | IdmAdvisorOperationReasonSensor
    | IdmAdvisorHealthScoreSensor
    | IdmAdvisorEfficiencySensor
    | IdmAdvisorExpectedCopSensor
    | IdmAdvisorBuildingHeatLossSensor
    | IdmAdvisorBuildingInertiaSensor
    | IdmAdvisorOptimalFlowSensor
    | IdmAdvisorHeatingLimitSensor
    | IdmAdvisorDesignHeatLoadSensor
    | IdmAdvisorOversizeFactorSensor
    | IdmAdvisorCurveSensor
    | IdmAdvisorDhwWindowSensor
    | IdmAdvisorHeatDemandSensor
    | IdmAdvisorPlanSensor
    | IdmAdvisorEvidenceSensor
)
