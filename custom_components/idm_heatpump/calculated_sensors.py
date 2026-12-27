"""Calculated sensors derived from one IDM coordinator snapshot."""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Final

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
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfTemperature
from homeassistant.helpers.device_registry import DeviceInfo

from .const import THERMAL_POWER_REGISTERS, select_thermal_power
from .coordinator import IdmCoordinator
from .device_hierarchy import build_subdevice_info
from .differential_circuits import configured_differential_circuits
from .entity import IdmCoordinatorEntityBase, build_entity_unique_id
from .temperature_plausibility import is_uninitialized_temperature


@dataclass(frozen=True)
class CalculatedSensorDefinition:
    """Metadata and calculation function for one derived sensor."""

    key: str
    sources: tuple[str, ...]
    calculate: Callable[[Mapping[str, Any]], float | None]
    icon: str
    suggested_display_precision: int = 1
    native_unit_of_measurement: str | None = UnitOfTemperature.CELSIUS
    device_class: SensorDeviceClass | None = SensorDeviceClass.TEMPERATURE
    # Register name used to resolve the subdevice this sensor belongs to when
    # device hierarchy is enabled. ``None`` keeps the sensor on the main device.
    # Only set for sensors introduced together with this field: changing it for
    # an existing sensor would move an already-registered entity to a different
    # device.
    device_scope_source: str | None = None
    # Entity name source. The translation key defaults to the entity key; the
    # per-circuit sensors share one key and pass the circuit as a placeholder.
    translation_key: str | None = None
    translation_placeholders: dict[str, str] | None = None
    # When False, the sensor is created as soon as every source register is
    # present in the snapshot, even if a source currently reads its unused
    # sentinel. Required for sources that legitimately report a sentinel while
    # the heat pump is idle: creating the entity only when it happens to be
    # running would make its existence depend on the moment Home Assistant
    # restarts. Runtime availability still requires usable sources.
    require_sources_used: bool = True
    # Optional OR-shaped source group: when non-empty, at least one register in
    # this tuple must be present and usable alongside every register in
    # ``sources``. Used by ``calculated_cop`` where installations without a
    # Vortex flow sensor report thermal output on ``current_power`` (1790) while
    # ``thermal_power_flow_sensor`` (4126) stays at 0.0 kW.
    any_of_sources: tuple[str, ...] = ()
    extra_attributes: Callable[[Mapping[str, Any]], dict[str, Any] | None] | None = None


def _temperature(data: Mapping[str, Any], key: str) -> float | None:
    """Return one finite, plausible decoded temperature."""
    value = data.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    numeric = float(value)
    if not math.isfinite(numeric) or not -100.0 <= numeric <= 200.0:
        return None
    return numeric


# A circuit that is not currently asking for heat reports a flow setpoint of
# 0.0. That is a normal operating state, not a sentinel, so the central unused
# filter lets it through — subtracting it would publish the measured flow
# temperature as if it were a deviation.
_NO_FLOW_REQUEST: float = 0.0


def _flow_deviation(flow_key: str, setpoint_key: str) -> Callable[[Mapping[str, Any]], float | None]:
    """Build the flow deviation, suppressed while the circuit requests nothing."""

    def calculate(data: Mapping[str, Any]) -> float | None:
        setpoint = _temperature(data, setpoint_key)
        if setpoint is None or setpoint == _NO_FLOW_REQUEST:
            return None
        flow = _temperature(data, flow_key)
        if flow is None:
            return None
        return round(flow - setpoint, 2)

    return calculate


def _difference(first_key: str, second_key: str) -> Callable[[Mapping[str, Any]], float | None]:
    """Build a signed temperature-difference calculation."""

    def calculate(data: Mapping[str, Any]) -> float | None:
        first = _temperature(data, first_key)
        second = _temperature(data, second_key)
        if first is None or second is None:
            return None
        return round(first - second, 2)

    return calculate


# COP source registers verified against live Navigator 10 installations (issue #135):
#   power_consumption_hp (4122) and thermal_power_flow_sensor (4126) are
# implemented and return plausible values when a flow sensor is fitted; plants
# without a flow-sensor power reading keep 4126 at 0.0 kW and report actual
# thermal output on current_power (1790). The road-map rule "no estimated
# values as measurements" (issue #135) is enforced inside _cop: while the
# heat pump is idle all sources report 0 kW and COP is suppressed (None).
#
# Broad 15-day field verification (Navigator 10, firmware NAV10_20.24,
# -7...+7 degC outdoor, 30 s sampling): the two source registers are stable
# in normal operation. Real thermal output reads in the unit's rated range
# 0..~16 kW for ~97% of samples (median ~6.7 kW, p99 ~13 kW); electrical
# input 0..~10 kW (p99 ~5 kW). The remaining samples sit outside that range
# during defrost / operating-state transitions and are measurement artefacts
# of the flow/delta-T calculation, NOT real power (e.g. isolated spikes to
# ~-48 kW). The "thermal <= 0" guard below correctly suppresses COP during
# these phases, and no smoothing is applied because estimating values is
# explicitly disallowed by issue #135.
_COP_ELECTRIC_POWER_REGISTER = "power_consumption_hp"
# Very low electrical input (<50 W) indicates standby/commissioning rather
# than real operation; refuse to emit a (misleading) high COP ratio in that
# band. Real heating operation reads in the kW range.
_COP_MIN_RELEVANT_POWER_KW = 0.05


def _power(data: Mapping[str, Any], key: str) -> float | None:
    """Return one finite, plausible decoded power value in kW."""
    value = data.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    numeric = float(value)
    if not math.isfinite(numeric) or numeric < 0.0:
        return None
    return numeric


def _thermal_power(data: Mapping[str, Any]) -> float | None:
    """Return thermal power in kW from the first source that reports output."""
    return select_thermal_power(_power(data, register) for register in THERMAL_POWER_REGISTERS)


def _cop(data: Mapping[str, Any]) -> float | None:
    """Coefficient of Performance = thermal power / electrical power.

    Returns None unless both source values are present, finite, and above
    the meaningful-operation threshold. This deliberately produces "no
    value" while the heat pump is idle (P_el = 0) so COP never exposes an
    estimated or division-by-zero value — see issue #135.
    """
    electric = _power(data, _COP_ELECTRIC_POWER_REGISTER)
    thermal = _thermal_power(data)
    if electric is None or thermal is None:
        return None
    if electric <= 0.0 or thermal <= 0.0:
        return None
    if electric < _COP_MIN_RELEVANT_POWER_KW:
        return None
    return round(thermal / electric, 2)


_CARNOT_MIN_DELTA_K: Final = 2.0
_CARNOT_SOURCE_REGISTERS: Final = ("heat_source_inlet_temp", "outdoor_temp")
_HEATING_CURVE_PREVIEW_TEMPS: Final = (-15, -10, -5, 0, 5, 10, 15, 20)
_HEATING_CURVE_DESIGN_OUTDOOR_C: Final = -10.0


def _carnot_source_temp(data: Mapping[str, Any]) -> tuple[float, str] | None:
    """Return the usable heat-source temperature and its register name."""
    for key in _CARNOT_SOURCE_REGISTERS:
        temp = _temperature(data, key)
        if temp is not None:
            return temp, key
    return None


def carnot_cop(flow_c: float, source_c: float) -> float | None:
    """Ideal (Carnot) COP between a flow and a heat-source temperature in °C.

    Same guards as the Carnot efficiency sensor: the temperature lift must
    reach ``_CARNOT_MIN_DELTA_K`` and a non-positive ideal COP is rejected.
    """
    delta_k = flow_c - source_c
    if delta_k < _CARNOT_MIN_DELTA_K:
        return None
    ideal = (flow_c + 273.15) / delta_k
    return ideal if ideal > 0.0 else None


def _carnot_details(data: Mapping[str, Any]) -> dict[str, Any] | None:
    """Compute Carnot COP and efficiency (%) from the current snapshot."""
    cop = _cop(data)
    if cop is None:
        return None
    flow = _temperature(data, "hp_flow_temp")
    source = _carnot_source_temp(data)
    if flow is None or source is None:
        return None
    source_temp, source_register = source
    ideal = carnot_cop(flow, source_temp)
    if ideal is None:
        return None
    efficiency = round((cop / ideal) * 100.0, 1)
    if not 0.0 < efficiency <= 100.0:
        return None
    return {
        "efficiency": efficiency,
        "carnot_cop": round(ideal, 2),
        "actual_cop": cop,
        "flow_temp": round(flow, 1),
        "source_temp": round(source_temp, 1),
        "source_register": source_register,
    }


def _carnot_efficiency(data: Mapping[str, Any]) -> float | None:
    """Return the Carnot efficiency (quality grade) in percent."""
    details = _carnot_details(data)
    return float(details["efficiency"]) if details is not None else None


def _carnot_efficiency_attributes(data: Mapping[str, Any]) -> dict[str, Any] | None:
    """Return diagnostic attributes for the Carnot efficiency sensor."""
    details = _carnot_details(data)
    if details is None:
        return None
    return {k: v for k, v in details.items() if k != "efficiency"}


def _heating_curve_preview_details(
    setpoint_key: str, slope_key: str
) -> Callable[[Mapping[str, Any]], dict[str, Any] | None]:
    """Build a heating-curve preview anchored at the controller's live setpoint."""

    def compute(data: Mapping[str, Any]) -> dict[str, Any] | None:
        setpoint = _temperature(data, setpoint_key)
        if setpoint is None or setpoint == _NO_FLOW_REQUEST:
            return None
        raw_slope = data.get(slope_key)
        if isinstance(raw_slope, bool) or not isinstance(raw_slope, (int, float)):
            return None
        slope = float(raw_slope)
        if not math.isfinite(slope) or not 0.0 <= slope <= 5.0:
            return None
        outdoor = _temperature(data, "outdoor_temp_avg")
        if outdoor is None:
            outdoor = _temperature(data, "outdoor_temp")
        if outdoor is None:
            return None
        points = {
            str(temp): round(setpoint + slope * (outdoor - float(temp)), 1) for temp in _HEATING_CURVE_PREVIEW_TEMPS
        }
        design_flow = round(setpoint + slope * (outdoor - _HEATING_CURVE_DESIGN_OUTDOOR_C), 1)
        return {
            "design_flow_temp": design_flow,
            "slope": round(slope, 2),
            "anchor_outdoor_temp": round(outdoor, 1),
            "anchor_flow_setpoint": round(setpoint, 1),
            "curve_points": points,
        }

    return compute


CALCULATED_SENSOR_DEFINITIONS: tuple[CalculatedSensorDefinition, ...] = (
    CalculatedSensorDefinition(
        key="calculated_hp_temperature_delta",
        sources=("hp_flow_temp", "hp_return_temp"),
        calculate=_difference("hp_flow_temp", "hp_return_temp"),
        device_class=SensorDeviceClass.TEMPERATURE_DELTA,
        icon="mdi:thermometer-lines",
    ),
    CalculatedSensorDefinition(
        key="calculated_heat_source_temperature_delta",
        sources=("heat_source_inlet_temp", "heat_source_outlet_temp"),
        calculate=_difference("heat_source_inlet_temp", "heat_source_outlet_temp"),
        device_class=SensorDeviceClass.TEMPERATURE_DELTA,
        icon="mdi:thermometer-water",
    ),
    CalculatedSensorDefinition(
        key="calculated_dhw_setpoint_deviation",
        sources=("dhw_temp_top", "dhw_setpoint"),
        calculate=_difference("dhw_temp_top", "dhw_setpoint"),
        device_class=SensorDeviceClass.TEMPERATURE_DELTA,
        icon="mdi:water-thermometer-outline",
    ),
    CalculatedSensorDefinition(
        key="calculated_cop",
        sources=(_COP_ELECTRIC_POWER_REGISTER,),
        any_of_sources=THERMAL_POWER_REGISTERS,
        calculate=_cop,
        icon="mdi:gauge",
        suggested_display_precision=2,
        # COP is a dimensionless ratio: no unit and no device class.
        native_unit_of_measurement=None,
        device_class=None,
    ),
    CalculatedSensorDefinition(
        key="calculated_carnot_efficiency",
        sources=(_COP_ELECTRIC_POWER_REGISTER, "hp_flow_temp"),
        any_of_sources=THERMAL_POWER_REGISTERS,
        calculate=_carnot_efficiency,
        extra_attributes=_carnot_efficiency_attributes,
        icon="mdi:percent-circle-outline",
        suggested_display_precision=1,
        native_unit_of_measurement=PERCENTAGE,
        device_class=None,
    ),
)


# Heating-circuit flow deviation = actual flow temperature minus the flow
# setpoint the controller currently requests for that circuit. Both source
# registers were verified on live Navigator 10 hardware (see
# docs/dev/open-work-audit.md): ``hc_{x}_setpoint_flow_temp`` (1378 ff., FLOAT,
# read-only) is the setpoint the heating curve computes for the circuit, and
# ``hc_{x}_flow_temp`` is the measured flow temperature of the same circuit.
#
# Scope note: this deliberately stays *per heating circuit*. The still-open
# roadmap item is the deviation at heat-pump level, which needs an unambiguous
# register for the flow setpoint the heat pump itself requests; heating-curve,
# mixer and maximum values must not be mixed there. Nothing is estimated here —
# both operands are decoded register values of one circuit.
#
# Values observed on real hardware: an unconfigured circuit reports -1.0 and an
# idle circuit reports 0.0. Only -1.0 is a declared sentinel, so the central
# ``is_register_unused`` filter catches that case and the sensor goes
# unavailable. The idle 0.0 is a normal operating state and passes that filter,
# which is why ``_flow_deviation`` suppresses it explicitly: without the guard
# the sensor published ``flow - 0`` and presented the measured flow temperature
# as a deviation. Suppressed means no value (state ``unknown``), matching how
# the COP sensor behaves while the heat pump is idle.
#
# Because the idle 0.0 is a normal operating state, the entity is created from
# register *presence* (``require_sources_used=False``) rather than from the
# momentary value.
FLOW_DEVIATION_CIRCUITS: tuple[str, ...] = ("a", "b", "c", "d", "e", "f", "g")


def flow_deviation_definition(circuit: str) -> CalculatedSensorDefinition:
    """Build the flow-deviation definition for one heating circuit."""
    flow_register = f"hc_{circuit}_flow_temp"
    setpoint_register = f"hc_{circuit}_setpoint_flow_temp"
    return CalculatedSensorDefinition(
        key=f"calculated_hc_{circuit}_flow_deviation",
        translation_key="calculated_hc_flow_deviation",
        translation_placeholders={"circuit": circuit.upper()},
        sources=(flow_register, setpoint_register),
        # Positive = flow runs above the requested setpoint (overshoot),
        # negative = the circuit does not reach its requested setpoint.
        calculate=_flow_deviation(flow_register, setpoint_register),
        device_class=SensorDeviceClass.TEMPERATURE_DELTA,
        icon="mdi:thermometer-chevron-up",
        # Belongs next to the other values of its circuit, not on the main device.
        device_scope_source=flow_register,
        require_sources_used=False,
    )


FLOW_DEVIATION_DEFINITIONS: tuple[CalculatedSensorDefinition, ...] = tuple(
    flow_deviation_definition(circuit) for circuit in FLOW_DEVIATION_CIRCUITS
)


def heating_curve_preview_definition(circuit: str) -> CalculatedSensorDefinition:
    """Build the heating-curve preview definition for one heating circuit."""
    setpoint_register = f"hc_{circuit}_setpoint_flow_temp"
    slope_register = f"hc_{circuit}_heating_curve"
    details_fn = _heating_curve_preview_details(setpoint_register, slope_register)

    def _value(data: Mapping[str, Any]) -> float | None:
        details = details_fn(data)
        return float(details["design_flow_temp"]) if details is not None else None

    def _attrs(data: Mapping[str, Any]) -> dict[str, Any] | None:
        details = details_fn(data)
        if details is None:
            return None
        return {k: v for k, v in details.items() if k != "design_flow_temp"}

    return CalculatedSensorDefinition(
        key=f"calculated_hc_{circuit}_heating_curve_preview",
        translation_key="calculated_hc_heating_curve_preview",
        translation_placeholders={"circuit": circuit.upper()},
        sources=(setpoint_register, slope_register),
        any_of_sources=("outdoor_temp_avg", "outdoor_temp"),
        calculate=_value,
        extra_attributes=_attrs,
        icon="mdi:chart-bell-curve-cumulative",
        device_scope_source=setpoint_register,
        require_sources_used=False,
    )


HEATING_CURVE_PREVIEW_DEFINITIONS: tuple[CalculatedSensorDefinition, ...] = tuple(
    heating_curve_preview_definition(circuit) for circuit in FLOW_DEVIATION_CIRCUITS
)


def differential_temperature_definition(circuit: str) -> CalculatedSensorDefinition:
    """Reference minus storage, using the reported circuit measurements (#429)."""
    storage = f"hc_{circuit}_flow_temp"
    reference = f"hc_{circuit}_room_temp"
    return CalculatedSensorDefinition(
        key=f"hc_{circuit}_temperature_difference",
        sources=(reference, storage),
        calculate=_difference(reference, storage),
        icon="mdi:thermometer-lines",
        native_unit_of_measurement="K",
        device_class=None,
        translation_key="hc_temperature_difference",
        translation_placeholders={"circuit": circuit.upper()},
        device_scope_source=storage,
        require_sources_used=False,
    )


DIFFERENTIAL_TEMPERATURE_DEFINITIONS: tuple[CalculatedSensorDefinition, ...] = tuple(
    differential_temperature_definition(circuit) for circuit in FLOW_DEVIATION_CIRCUITS
)


def differential_temperature_entities(coordinator: IdmCoordinator) -> list[IdmCalculatedSensor]:
    """Expose the circuit difference in every feature profile."""
    return [
        IdmCalculatedSensor(coordinator, definition)
        for circuit, definition in zip(FLOW_DEVIATION_CIRCUITS, DIFFERENTIAL_TEMPERATURE_DEFINITIONS, strict=True)
        if circuit in configured_differential_circuits(coordinator) and _definition_supported(coordinator, definition)
    ]


def _definition_supported(coordinator: IdmCoordinator, definition: CalculatedSensorDefinition) -> bool:
    """Return whether all required source registers exist on this installation."""
    data = coordinator.data
    if not data:
        return False
    if not definition.require_sources_used:
        return all(source in data for source in definition.sources) and (
            not definition.any_of_sources or any(source in data for source in definition.any_of_sources)
        )
    unused = coordinator.unused_registers
    return all(source in data and source not in unused for source in definition.sources) and (
        not definition.any_of_sources
        or any(source in data and source not in unused for source in definition.any_of_sources)
    )


def calculated_sensor_entities(coordinator: IdmCoordinator) -> list[IdmCalculatedSensor]:
    """Create only calculated sensors supported by the detected installation."""
    return [
        IdmCalculatedSensor(coordinator, definition)
        for definition in (
            *CALCULATED_SENSOR_DEFINITIONS,
            HP_FLOW_DEVIATION_DEFINITION,
            *(
                flow_deviation_definition(c)
                for c in FLOW_DEVIATION_CIRCUITS
                if c not in configured_differential_circuits(coordinator)
            ),
            *(
                heating_curve_preview_definition(c)
                for c in FLOW_DEVIATION_CIRCUITS
                if c not in configured_differential_circuits(coordinator)
            ),
        )
        if _definition_supported(coordinator, definition)
    ]


class IdmCalculatedSensor(IdmCoordinatorEntityBase, SensorEntity):
    """Sensor calculated exclusively from the current coordinator snapshot."""

    def __init__(self, coordinator: IdmCoordinator, definition: CalculatedSensorDefinition) -> None:
        super().__init__(coordinator)
        self._definition = definition
        entry_id = coordinator.config_entry.entry_id  # type: ignore[union-attr]
        self._attr_unique_id = build_entity_unique_id(entry_id, definition.key)
        if definition.translation_placeholders:
            self._attr_translation_placeholders = definition.translation_placeholders
        self.entity_description = SensorEntityDescription(
            key=definition.key,
            translation_key=definition.translation_key or definition.key,
            native_unit_of_measurement=definition.native_unit_of_measurement,
            device_class=definition.device_class,
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=definition.suggested_display_precision,
            icon=definition.icon,
        )

    @property
    def device_info(self) -> DeviceInfo:
        """Place the sensor on its subdevice when the definition names one."""
        scope_source = self._definition.device_scope_source
        if scope_source is not None and (subdevice := build_subdevice_info(self.coordinator, scope_source)):
            return subdevice
        return super().device_info

    def _source_usable(self, source: str, data: Mapping[str, Any]) -> bool:
        # During heating keep the explanation visible even without a measurement.
        if (
            self._definition is HP_FLOW_DEVIATION_DEFINITION
            and source == _HP_FLOW_DEVIATION_FLOW_REGISTER
            and data.get(_HP_OPERATING_MODE_REGISTER) == _HP_FLOW_DEVIATION_HEATING_MODE
        ):
            return True
        if source not in data or source in self.coordinator.unused_registers:
            return False
        value = data[source]
        if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
            return False
        return not is_uninitialized_temperature(value)

    def _sources_available(self) -> bool:
        """Return True when every source register is present, not unused, and finite.

        A calculated sensor is 'available' as long as its sources exist and are
        not in an unused/sentinel state; the calculated value may still be None
        (e.g. COP is suppressed while the heat pump is idle), in which case the
        state is 'unknown' rather than 'unavailable' (BL-003).
        """
        data = self.coordinator.data
        if not data:
            return False
        if not all(self._source_usable(source, data) for source in self._definition.sources):
            return False
        if self._definition.any_of_sources:
            return any(self._source_usable(source, data) for source in self._definition.any_of_sources)
        return True

    def _calculation_data(self) -> Mapping[str, Any]:
        """Keep the separated-loop proxy local to the HP deviation (#887)."""
        data = self.coordinator.data
        if self._definition is not HP_FLOW_DEVIATION_DEFINITION:
            return data
        key = _HP_FLOW_DEVIATION_FLOW_REGISTER
        flow = _temperature(data, key)
        sentinels = self.coordinator.hp_flow_sentinels
        if flow is not None and flow not in sentinels and key not in self.coordinator.unused_registers:
            return data

        # The mixed-mode bridge already tried plain B33. Never reuse a cached
        # supplement after a failed web refresh or alter the web-only pair policy.
        supplement = self.coordinator.web_supplement
        proxy = None
        if self.coordinator.update_interval is not None and self.coordinator.web_alive is True and supplement:
            entry = supplement.sensor_values.get(_INTERMEDIATE_FLOW)
            proxy = getattr(entry, "native_value", None)
        return {
            **data,
            key: None if proxy in sentinels else proxy,
            "web_hp_flow_temperature_source": _INTERMEDIATE_FLOW,
        }

    def _calculate(self) -> float | None:
        if not self._sources_available():
            return None
        return self._definition.calculate(self._calculation_data())

    @property
    def available(self) -> bool:
        return super().available and self._sources_available()

    @property
    def native_value(self) -> float | None:
        return self._calculate()

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self._definition.extra_attributes is None or not self._sources_available():
            return None
        return self._definition.extra_attributes(self._calculation_data())


# ---------------------------------------------------------------------------
# PV surplus operation (issue #353)
#
# The Navigator controllers do not expose an internal "PV surplus charging
# active" state register: the entire documented PV block (addresses 74-88)
# consists of GLT measurement inputs written by an external energy manager,
# and the SG-Ready signal (address 90) is an input as well. The derived
# diagnostic below therefore combines the two truthful halves of the state:
# surplus is currently being signalled to the controller AND the heat pump
# is actually drawing electrical power. Where the surplus is measured behind
# the heat pump feeder (the WP absorbs the surplus it is charged with), the
# reported pv_surplus value collapses toward zero while charging; the
# SG-Ready Supergreen signal (and the pv_production sensor) remain usable
# indicators on such installations.
# ---------------------------------------------------------------------------

_PV_SURPLUS_REGISTER: Final = "pv_surplus"
_SMART_GRID_REGISTER: Final = "smart_grid_status"
_HP_POWER_REGISTER: Final = "power_consumption_hp"
_HP_OPERATING_MODE_REGISTER: Final = "hp_operating_mode"

_PV_SURPLUS_SOURCE_REGISTERS: Final = (_PV_SURPLUS_REGISTER, _SMART_GRID_REGISTER)
_PV_CONSUMPTION_SOURCE_REGISTERS: Final = (_HP_POWER_REGISTER, _HP_OPERATING_MODE_REGISTER)

# 50 W mirrors the COP minimum-power guard: below that the controller
# reports standby noise, not surplus charging.
_PV_SURPLUS_MIN_KW: Final = 0.05
_HP_MIN_POWER_KW: Final = 0.05
# SG-Ready signal levels: 0=Red, 1=Yellow, 2=Green, 4=Supergreen. Only
# Supergreen requests surplus operation.
_SMART_GRID_SUPERGREEN: Final = 4
_SMART_GRID_VALID_VALUES: Final = frozenset({0, 1, 2, 4})
# Documented hp_operating_mode bitflag values (see operation_analysis).
_HP_OPERATING_MODE_OFF: Final = 0
_HP_OPERATING_MODE_VALID_VALUES: Final = frozenset({0, 1, 2, 4, 8})


# Heat-pump-level flow deviation = measured ``hp_flow_temp`` minus the highest
# circuit setpoint currently requesting flow, published only while the heat
# pump reports pure heating mode. The 2026-10-20 read-only probe on the
# reference plant (24 h of recorded history, heating/standby/DHW phases —
# see docs/dev/open-work-audit.md) established:
#   * No register exists for a heat-pump-level flow setpoint: the full
#     Navigator 10 map offers only per-circuit ``hc_*_setpoint_flow_temp``,
#     the configurable ``hc_*_setpoint_flow_constant``/``_cooling`` and
#     ``dhw_setpoint``. The requested level is therefore derived as the
#     maximum over the active circuit setpoints (0.0 = no request excluded,
#     -1.0 unused registers excluded by the sentinel filter).
#   * During a DHW charge the heat-pump flow rises to charging temperature
#     (observed 60-62 degC) while the circuit setpoints stay at their heating
#     curve values — an unsuppressed deviation would show a ~+16 K "overshoot"
#     that is really the DHW charge. The same applies to defrost and standby,
#     so only the exact Heating bitflag publishes; combined bitflags are
#     suppressed.
#   * Outside the heating phase the curve setpoints persist (the 0.0
#     "no request" case did not occur once in 24 h with rooms under setpoint),
#     so the mode gate — not a setpoint gate — is what keeps this sensor honest.
_INTERMEDIATE_FLOW: Final = "intermediate_flow_temperature"
_HP_FLOW_DEVIATION_FLOW_REGISTER: Final = "hp_flow_temp"
_HP_FLOW_DEVIATION_HEATING_MODE: Final = 1
_HP_FLOW_DEVIATION_SETPOINT_REGISTERS: Final = tuple(
    f"hc_{circuit}_setpoint_flow_temp" for circuit in FLOW_DEVIATION_CIRCUITS
)


def _hp_flow_comparison(data: Mapping[str, Any]) -> dict[str, Any] | None:
    """Explain the diagnostic's two operands without claiming a controller target."""
    mode = _enum_value(data, _HP_OPERATING_MODE_REGISTER, _HP_OPERATING_MODE_VALID_VALUES)
    if mode != _HP_FLOW_DEVIATION_HEATING_MODE:
        return None
    flow = _temperature(data, _HP_FLOW_DEVIATION_FLOW_REGISTER)
    setpoints = {
        key: value
        for key in _HP_FLOW_DEVIATION_SETPOINT_REGISTERS
        if (value := _temperature(data, key)) is not None and value > _NO_FLOW_REQUEST
    }
    if not setpoints:
        return None
    if flow is None:
        return {"diagnostic_reason": "no_usable_flow_temperature"}
    reference = max(setpoints.values())
    web_source = data.get("web_hp_flow_temperature_source")
    return {
        "flow_temperature_c": flow,
        "flow_temperature_source": f"web:{web_source}" if web_source else "modbus:hp_flow_temp",
        "reference_temperature_c": reference,
        "reference_kind": "highest_heating_circuit_flow_setpoint",
        "reference_registers": [key for key, value in setpoints.items() if value == reference],
    }


def _hp_flow_deviation(data: Mapping[str, Any]) -> float | None:
    """Heat-pump flow minus the highest circuit setpoint, heating mode only."""
    comparison = _hp_flow_comparison(data)
    if comparison is None or "flow_temperature_c" not in comparison:
        return None
    return round(float(comparison["flow_temperature_c"]) - float(comparison["reference_temperature_c"]), 2)


HP_FLOW_DEVIATION_DEFINITION = CalculatedSensorDefinition(
    key="calculated_hp_flow_deviation",
    sources=(_HP_FLOW_DEVIATION_FLOW_REGISTER, _HP_OPERATING_MODE_REGISTER),
    # A plant qualifies with at least one usable circuit setpoint; differential
    # circuits without a flow setpoint satisfy this through their siblings.
    any_of_sources=_HP_FLOW_DEVIATION_SETPOINT_REGISTERS,
    calculate=_hp_flow_deviation,
    extra_attributes=_hp_flow_comparison,
    device_class=SensorDeviceClass.TEMPERATURE_DELTA,
    icon="mdi:thermometer-chevron-up",
    # The 0.0 no-request and idle-mode states are normal while the heat pump
    # cycles, so the entity must exist independently of the momentary values.
    require_sources_used=False,
)


@dataclass(frozen=True)
class PvSurplusState:
    """One evaluated PV-surplus snapshot with its decisive sources."""

    surplus_available: bool | None
    heat_pump_running: bool | None
    surplus_sources: tuple[str, ...]
    pv_surplus_kw: float | None
    power_consumption_kw: float | None
    power_source: str | None

    @property
    def is_on(self) -> bool | None:
        """Return the combined state, or None while any half is undecidable."""
        if self.surplus_available is None or self.heat_pump_running is None:
            return None
        return self.surplus_available and self.heat_pump_running


def _finite_number(data: Mapping[str, Any], key: str) -> float | None:
    """Return one finite numeric register value (negatives allowed)."""
    value = data.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    numeric = float(value)
    if not math.isfinite(numeric):
        return None
    return numeric


def _enum_value(data: Mapping[str, Any], key: str, valid: frozenset[int]) -> int | None:
    """Return one documented enum/bitflag register value."""
    value = data.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    numeric = float(value)
    if not math.isfinite(numeric):
        return None
    integral = int(numeric)
    return integral if integral in valid else None


def evaluate_pv_surplus_state(
    data: Mapping[str, Any],
    unused_registers: set[str] | frozenset[str] = frozenset(),
) -> PvSurplusState:
    """Evaluate the PV surplus operation state from one coordinator snapshot."""
    surplus: bool | None = None
    surplus_sources: list[str] = []

    pv_surplus = None if _PV_SURPLUS_REGISTER in unused_registers else _finite_number(data, _PV_SURPLUS_REGISTER)
    if pv_surplus is not None:
        pv_available = pv_surplus >= _PV_SURPLUS_MIN_KW
        surplus = pv_available if surplus is None else (surplus or pv_available)
        if pv_available:
            surplus_sources.append(_PV_SURPLUS_REGISTER)

    smart_grid = (
        None
        if _SMART_GRID_REGISTER in unused_registers
        else _enum_value(data, _SMART_GRID_REGISTER, _SMART_GRID_VALID_VALUES)
    )
    if smart_grid is not None:
        supergreen = smart_grid == _SMART_GRID_SUPERGREEN
        surplus = supergreen if surplus is None else (surplus or supergreen)
        if supergreen:
            surplus_sources.append(_SMART_GRID_REGISTER)

    power_consumption: float | None = None
    power_source: str | None = None
    running: bool | None = None

    power = None if _HP_POWER_REGISTER in unused_registers else _power(data, _HP_POWER_REGISTER)
    if power is not None:
        power_consumption = power
        power_source = _HP_POWER_REGISTER
        running = power >= _HP_MIN_POWER_KW
    else:
        mode = (
            None
            if _HP_OPERATING_MODE_REGISTER in unused_registers
            else _enum_value(data, _HP_OPERATING_MODE_REGISTER, _HP_OPERATING_MODE_VALID_VALUES)
        )
        if mode is not None:
            power_source = _HP_OPERATING_MODE_REGISTER
            running = mode != _HP_OPERATING_MODE_OFF

    return PvSurplusState(
        surplus_available=surplus,
        heat_pump_running=running,
        surplus_sources=tuple(surplus_sources),
        pv_surplus_kw=pv_surplus,
        power_consumption_kw=power_consumption,
        power_source=power_source,
    )


def _register_usable(coordinator: IdmCoordinator, name: str) -> bool:
    """Return whether one source register is present, not unused, and finite."""
    data = coordinator.data
    if not data or name not in data or name in coordinator.unused_registers:
        return False
    value = data[name]
    return not (isinstance(value, float) and (math.isnan(value) or math.isinf(value)))


def pv_surplus_binary_entities(coordinator: IdmCoordinator) -> list[IdmPvSurplusBinarySensor]:
    """Create the PV surplus sensor only when both source halves are usable."""
    if not any(_register_usable(coordinator, name) for name in _PV_SURPLUS_SOURCE_REGISTERS):
        return []
    if not any(_register_usable(coordinator, name) for name in _PV_CONSUMPTION_SOURCE_REGISTERS):
        return []
    return [IdmPvSurplusBinarySensor(coordinator)]


class IdmPvSurplusBinarySensor(IdmCoordinatorEntityBase, BinarySensorEntity):
    """Diagnostic sensor: the heat pump is running on signalled PV surplus."""

    def __init__(self, coordinator: IdmCoordinator) -> None:
        super().__init__(coordinator)
        entry_id = coordinator.config_entry.entry_id  # type: ignore[union-attr]
        self._attr_unique_id = build_entity_unique_id(entry_id, "calculated_pv_surplus_operation")
        self.entity_description = BinarySensorEntityDescription(
            key="calculated_pv_surplus_operation",
            translation_key="calculated_pv_surplus_operation",
            icon="mdi:solar-power",
            entity_category=EntityCategory.DIAGNOSTIC,
        )

    @property
    def device_info(self) -> DeviceInfo:
        """Place the sensor on the analytics subdevice like the other derived values."""
        if subdevice := build_subdevice_info(self.coordinator, "calculated_pv_surplus_operation"):
            return subdevice
        return super().device_info

    def _sources_usable(self) -> bool:
        """Return True while both source halves exist and are not unused (BL-003)."""
        coordinator = self.coordinator
        return any(_register_usable(coordinator, name) for name in _PV_SURPLUS_SOURCE_REGISTERS) and any(
            _register_usable(coordinator, name) for name in _PV_CONSUMPTION_SOURCE_REGISTERS
        )

    @property
    def is_on(self) -> bool | None:
        data = self.coordinator.data
        if not data:
            return None
        unused: frozenset[str] = getattr(self.coordinator, "unused_registers", frozenset())
        return evaluate_pv_surplus_state(data, unused).is_on

    @property
    def available(self) -> bool:
        return super().available and self._sources_usable()

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self.coordinator.data
        if not data:
            return {}
        unused: frozenset[str] = getattr(self.coordinator, "unused_registers", frozenset())
        state = evaluate_pv_surplus_state(data, unused)
        return {
            "surplus_threshold_kw": _PV_SURPLUS_MIN_KW,
            "min_power_kw": _HP_MIN_POWER_KW,
            "surplus_sources_active": list(state.surplus_sources),
            "pv_surplus_kw": state.pv_surplus_kw,
            "power_consumption_kw": state.power_consumption_kw,
            "power_source": state.power_source,
            "calculation": "surplus_signalled AND heat_pump_consuming_power",
        }
