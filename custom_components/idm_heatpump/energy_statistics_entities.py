"""Home Assistant sensors for persistent IDM energy statistics."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorEntityDescription, SensorStateClass
from homeassistant.const import UnitOfEnergy

from .const import THERMAL_POWER_REGISTERS
from .coordinator import IdmCoordinator
from .energy_ledger import DayTotals
from .energy_statistics import EnergyStatistics
from .entity import IdmCoordinatorEntityBase, build_entity_unique_id


class _Definition:
    def __init__(
        self,
        key: str,
        value: Callable[[EnergyStatistics], Any],
        icon: str,
        state_class: SensorStateClass | None,
        # An attributes callable may return None: no attributes at all (the
        # season cost sensor before its first season).
        attributes: Callable[[EnergyStatistics], dict[str, Any] | None] | None = None,
        *,
        unit: str | None = None,
        device_class: SensorDeviceClass | None = None,
        precision: int | None = None,
        requires_reference_heater: bool = False,
    ) -> None:
        self.key = key
        self.value = value
        self.icon = icon
        self.state_class = state_class
        self.attributes = attributes
        # Explicit unit/class override the key-prefix inference below;
        # ``requires_reference_heater`` hides the entity until a valid gas or
        # oil reference heater is configured.
        self.unit = unit
        self.device_class = device_class
        self.precision = precision
        self.requires_reference_heater = requires_reference_heater


def _plant_figure(statistics: EnergyStatistics, figure: str) -> Any:
    """One figure of the plant-specific degree days, None without a building heating limit."""
    plant = statistics.plant_degree_days_season
    return getattr(plant, figure) if plant is not None else None


_ENERGY_DEFINITIONS = (
    _Definition(
        "energy_electrical_total", lambda s: s.total_electrical_kwh, "mdi:flash", SensorStateClass.TOTAL_INCREASING
    ),
    _Definition(
        "energy_thermal_total", lambda s: s.total_thermal_kwh, "mdi:heat-wave", SensorStateClass.TOTAL_INCREASING
    ),
    _Definition(
        "energy_electrical_today",
        lambda s: s.today_electrical_kwh,
        "mdi:calendar-today",
        SensorStateClass.TOTAL_INCREASING,
    ),
    _Definition(
        "energy_thermal_today", lambda s: s.today_thermal_kwh, "mdi:calendar-today", SensorStateClass.TOTAL_INCREASING
    ),
    _Definition(
        "energy_electrical_month",
        lambda s: s.month_electrical_kwh,
        "mdi:calendar-month",
        SensorStateClass.TOTAL_INCREASING,
    ),
    _Definition(
        "energy_thermal_month", lambda s: s.month_thermal_kwh, "mdi:calendar-month", SensorStateClass.TOTAL_INCREASING
    ),
    _Definition("energy_cop_total", lambda s: s.total_cop, "mdi:gauge", SensorStateClass.MEASUREMENT),
    _Definition("energy_cop_today", lambda s: s.today_cop, "mdi:gauge", SensorStateClass.MEASUREMENT),
    _Definition("energy_cop_month", lambda s: s.month_cop, "mdi:gauge", SensorStateClass.MEASUREMENT),
    # Per-mode COP: only unambiguous intervals count (pure heating / pure
    # hot-water charging); mixed, defrost and cooling stay in the totals.
    _Definition(
        "energy_cop_heating_total",
        lambda s: s.heating_cop_total,
        "mdi:radiator",
        SensorStateClass.MEASUREMENT,
        lambda s: {
            "electrical_kwh": round(s.heating_electrical_kwh, 2),
            "thermal_kwh": round(s.heating_thermal_kwh, 2),
        },
    ),
    _Definition(
        "energy_cop_heating_today",
        lambda s: s.heating_cop_today,
        "mdi:radiator",
        SensorStateClass.MEASUREMENT,
        lambda s: {
            "electrical_kwh": round(s.today_heating_electrical_kwh, 2),
            "thermal_kwh": round(s.today_heating_thermal_kwh, 2),
        },
    ),
    _Definition(
        "energy_cop_heating_month",
        lambda s: s.heating_cop_month,
        "mdi:radiator",
        SensorStateClass.MEASUREMENT,
        lambda s: {
            "electrical_kwh": round(s.month_heating_electrical_kwh, 2),
            "thermal_kwh": round(s.month_heating_thermal_kwh, 2),
        },
    ),
    _Definition(
        "energy_cop_dhw_total",
        lambda s: s.dhw_cop_total,
        "mdi:water-boiler",
        SensorStateClass.MEASUREMENT,
        lambda s: {
            "electrical_kwh": round(s.dhw_electrical_kwh, 2),
            "thermal_kwh": round(s.dhw_thermal_kwh, 2),
        },
    ),
    _Definition(
        "energy_cop_dhw_today",
        lambda s: s.dhw_cop_today,
        "mdi:water-boiler",
        SensorStateClass.MEASUREMENT,
        lambda s: {
            "electrical_kwh": round(s.today_dhw_electrical_kwh, 2),
            "thermal_kwh": round(s.today_dhw_thermal_kwh, 2),
        },
    ),
    _Definition(
        "energy_cop_dhw_month",
        lambda s: s.dhw_cop_month,
        "mdi:water-boiler",
        SensorStateClass.MEASUREMENT,
        lambda s: {
            "electrical_kwh": round(s.month_dhw_electrical_kwh, 2),
            "thermal_kwh": round(s.month_dhw_thermal_kwh, 2),
        },
    ),
    _Definition("energy_cost_total", lambda s: s.total_cost, "mdi:currency-eur", SensorStateClass.MEASUREMENT),
    _Definition("energy_cost_today", lambda s: s.today_cost, "mdi:currency-eur", SensorStateClass.MEASUREMENT),
    _Definition("energy_cost_month", lambda s: s.month_cost, "mdi:currency-eur", SensorStateClass.MEASUREMENT),
    _Definition("energy_co2_total", lambda s: s.total_co2_kg, "mdi:molecule-co2", SensorStateClass.MEASUREMENT),
    _Definition("energy_co2_month", lambda s: s.month_co2_kg, "mdi:molecule-co2", SensorStateClass.MEASUREMENT),
    _Definition(
        "energy_pv_self_consumed_total",
        lambda s: s.total_pv_self_consumed_kwh,
        "mdi:solar-power",
        SensorStateClass.TOTAL_INCREASING,
    ),
    _Definition(
        "energy_pv_self_consumed_today",
        lambda s: s.today_pv_self_consumed_kwh,
        "mdi:solar-power",
        SensorStateClass.TOTAL_INCREASING,
    ),
    _Definition(
        "energy_pv_self_consumed_month",
        lambda s: s.month_pv_self_consumed_kwh,
        "mdi:solar-power",
        SensorStateClass.TOTAL_INCREASING,
    ),
    # Period figures, standby electricity and the backup-heater share from the
    # day-by-day energy ledger behind the statistics.
    _Definition(
        "energy_cop_yesterday",
        lambda s: s.yesterday_cop,
        "mdi:heat-pump",
        SensorStateClass.MEASUREMENT,
        lambda s: {
            "electrical_kwh": round(s.yesterday_totals.electrical_kwh, 2),
            "thermal_kwh": round(s.yesterday_totals.thermal_kwh, 2),
            "heating_cop": s.heating_cop_yesterday,
            "dhw_cop": s.dhw_cop_yesterday,
        },
    ),
    _Definition(
        "energy_cop_heating_yesterday",
        lambda s: s.heating_cop_yesterday,
        "mdi:heat-pump",
        SensorStateClass.MEASUREMENT,
        lambda s: {
            "electrical_kwh": round(s.yesterday_totals.heating_electrical_kwh, 2),
            "thermal_kwh": round(s.yesterday_totals.heating_thermal_kwh, 2),
        },
    ),
    _Definition(
        "energy_cop_dhw_yesterday",
        lambda s: s.dhw_cop_yesterday,
        "mdi:heat-pump",
        SensorStateClass.MEASUREMENT,
        lambda s: {
            "electrical_kwh": round(s.yesterday_totals.dhw_electrical_kwh, 2),
            "thermal_kwh": round(s.yesterday_totals.dhw_thermal_kwh, 2),
        },
    ),
    _Definition(
        "energy_cop_season",
        lambda s: s.season_cop,
        "mdi:heat-pump",
        SensorStateClass.MEASUREMENT,
        lambda s: {
            "electrical_kwh": round(s.season_totals.electrical_kwh, 2),
            "thermal_kwh": round(s.season_totals.thermal_kwh, 2),
            "days_recorded": s.season_totals.days,
            "season_start": s.season_start.isoformat(),
            "previous_season_cop": s.previous_season_cop,
        },
    ),
    _Definition(
        "energy_cop_heating_season",
        lambda s: s.heating_cop_season,
        "mdi:heat-pump",
        SensorStateClass.MEASUREMENT,
        lambda s: {
            "electrical_kwh": round(s.season_totals.heating_electrical_kwh, 2),
            "thermal_kwh": round(s.season_totals.heating_thermal_kwh, 2),
            "previous_season_cop": s.previous_heating_cop,
        },
    ),
    _Definition(
        "energy_cop_dhw_season",
        lambda s: s.dhw_cop_season,
        "mdi:heat-pump",
        SensorStateClass.MEASUREMENT,
        lambda s: {
            "electrical_kwh": round(s.season_totals.dhw_electrical_kwh, 2),
            "thermal_kwh": round(s.season_totals.dhw_thermal_kwh, 2),
            "previous_season_cop": s.previous_dhw_cop,
        },
    ),
    _Definition(
        "energy_electrical_standby_total",
        lambda s: s.standby_kwh_total,
        "mdi:flash",
        SensorStateClass.TOTAL_INCREASING,
        lambda s: {
            "week_kwh": round(s.standby_kwh_week, 2),
            "week_power_w": s.standby_power_week_w,
        },
    ),
    _Definition(
        "energy_standby_power_week",
        lambda s: s.standby_power_week_w,
        "mdi:power-standby",
        SensorStateClass.MEASUREMENT,
        lambda s: {
            "standby_kwh": round(s.standby_kwh_week, 2),
            "standby_hours": round(s.standby_hours_week, 2),
        },
        unit="W",
        device_class=SensorDeviceClass.POWER,
        precision=1,
    ),
    _Definition(
        "energy_bridge_week",
        lambda s: s.bridge_week.delta_kwh,
        "mdi:source-branch",
        SensorStateClass.MEASUREMENT,
        lambda s: {
            "weather_kwh": s.bridge_week.weather_kwh,
            "hot_water_kwh": s.bridge_week.hot_water_kwh,
            "efficiency_kwh": s.bridge_week.efficiency_kwh,
            "other_kwh": s.bridge_week.other_kwh,
            "recent_electrical_kwh": s.bridge_week.recent_electrical_kwh,
            "previous_electrical_kwh": s.bridge_week.previous_electrical_kwh,
            "degree_days_recent": s.bridge_week.degree_days_recent,
            "degree_days_previous": s.bridge_week.degree_days_previous,
            "analysis": True,
        },
        unit=UnitOfEnergy.KILO_WATT_HOUR,
        precision=1,
    ),
    _Definition(
        "energy_heater_share_month",
        lambda s: s.heater_share_month_percent,
        "mdi:radiator-electric",
        SensorStateClass.MEASUREMENT,
        lambda s: _heater_share_attributes(s.month_totals),
        unit="%",
    ),
    _Definition(
        "energy_heater_share_season",
        lambda s: s.heater_share_season_percent,
        "mdi:radiator-electric",
        SensorStateClass.MEASUREMENT,
        lambda s: _heater_share_attributes(s.ledger.season()),
        unit="%",
    ),
    _Definition(
        "energy_cost_season",
        lambda s: s.season_cost_eur,
        "mdi:currency-eur",
        SensorStateClass.MEASUREMENT,
        # The unpriced share behind the figure; no attributes before a season
        # exists.
        lambda s: {"unpriced_kwh": round(s.season_unpriced_kwh, 2)} if s.season_totals.days else None,
    ),
    _Definition(
        "energy_heat_cost_month",
        lambda s: s.heat_cost_month_per_kwh,
        "mdi:cash-multiple",
        SensorStateClass.MEASUREMENT,
        lambda s: _heat_cost_attributes(s.month_totals),
        unit="€/kWh",
        precision=3,
    ),
    _Definition(
        "energy_heat_cost_season",
        lambda s: s.heat_cost_season_per_kwh,
        "mdi:cash-multiple",
        SensorStateClass.MEASUREMENT,
        lambda s: _heat_cost_attributes(s.ledger.season()),
        unit="€/kWh",
        precision=3,
    ),
    # Seasonal figures: measured Carnot efficiency, degree days and the
    # reference-heater estimate over the ledger's season window.
    _Definition(
        "energy_carnot_factor_season",
        lambda s: s.carnot_factor_season,
        "mdi:heat-pump",
        SensorStateClass.MEASUREMENT,
        lambda s: {
            "previous_season_percent": s.previous_season_carnot_factor,
            "thermal_kwh": round(s.season_totals.thermal_kwh, 2),
            "electrical_kwh": round(s.season_totals.electrical_kwh, 2),
            "days_recorded": s.season_totals.days,
            "season_start": s.season_start.isoformat(),
        },
        unit="%",
    ),
    _Definition(
        "energy_degree_days_season",
        lambda s: s.degree_days_season.degree_days,
        "mdi:sun-snowflake",
        None,
        lambda s: {
            "previous_season": s.previous_season_degree_days.degree_days,
            "counted_days": s.degree_days_season.counted_days,
            "excluded_days": s.degree_days_season.excluded_days,
            "season_start": s.season_start.isoformat(),
            "heating_limit_source": s.heating_limit_source,
            "heating_limit_c": s.heating_limit_c,
            "plant_degree_days": _plant_figure(s, "degree_days"),
        },
        unit="K·d",
    ),
    _Definition(
        "energy_heat_per_degree_day_season",
        lambda s: s.degree_days_season.heat_per_degree_day,
        "mdi:radiator",
        None,
        lambda s: {
            "previous_season": s.previous_season_degree_days.heat_per_degree_day,
            "heat_kwh": round(s.degree_days_season.heat_kwh, 2),
            "season_start": s.season_start.isoformat(),
            "heating_limit_source": s.heating_limit_source,
            "heating_limit_c": s.heating_limit_c,
            "plant_heat_per_degree_day": _plant_figure(s, "heat_per_degree_day"),
        },
        unit="kWh/K·d",
    ),
    _Definition(
        "energy_reference_heater_cost_season",
        lambda s: s.reference_heater_cost_season,
        "mdi:fire",
        SensorStateClass.MEASUREMENT,
        lambda s: {"reference_heater_details": s.reference_heater_details},
        unit="€",
        requires_reference_heater=True,
    ),
    _Definition(
        "energy_reference_heater_savings_season",
        lambda s: s.reference_heater_savings_season,
        "mdi:piggy-bank",
        SensorStateClass.MEASUREMENT,
        lambda s: {
            "reference_heater_details": s.reference_heater_details,
            "co2_savings_kg": s.reference_heater_co2_savings_kg,
        },
        unit="€",
        requires_reference_heater=True,
    ),
)


def _heater_share_attributes(totals: DayTotals) -> dict[str, Any]:
    """Period energies behind one backup-heater share figure."""
    return {
        "heater_kwh": round(totals.heater_kwh, 2),
        "electrical_kwh": round(totals.electrical_kwh, 2),
    }


def _heat_cost_attributes(totals: DayTotals) -> dict[str, Any]:
    """Period energies behind one heat-cost-per-kWh figure."""
    return {
        "cost_eur": round(totals.cost_eur, 2),
        "thermal_kwh": round(totals.thermal_kwh, 2),
    }


_HEATER_SHARE_KEYS = frozenset({"energy_heater_share_month", "energy_heater_share_season"})


def energy_statistics_entities(coordinator: IdmCoordinator) -> list[IdmEnergyStatisticsSensor]:
    statistics = coordinator.energy_statistics
    if statistics is None:
        return []
    data = coordinator.data or {}
    if "power_consumption_hp" not in data or not set(THERMAL_POWER_REGISTERS) & set(data):
        return []
    unused = coordinator.unused_registers
    heater_registered = "energy_electric_heater" in data and "energy_electric_heater" not in unused
    reference_heater = statistics.reference_heater
    reference_heater_valid = reference_heater is not None and reference_heater.is_valid()
    return [
        IdmEnergyStatisticsSensor(coordinator, statistics, definition)
        for definition in _ENERGY_DEFINITIONS
        if (heater_registered or definition.key not in _HEATER_SHARE_KEYS)
        and (not definition.requires_reference_heater or reference_heater_valid)
    ]


class IdmEnergyStatisticsSensor(IdmCoordinatorEntityBase, SensorEntity):
    """One persisted energy statistic."""

    def __init__(self, coordinator: IdmCoordinator, statistics: EnergyStatistics, definition: _Definition) -> None:
        super().__init__(coordinator)
        assert coordinator.config_entry is not None
        self._statistics = statistics
        self._definition = definition
        self._attr_unique_id = build_entity_unique_id(coordinator.config_entry.entry_id, definition.key)
        is_cop = definition.key.startswith("energy_cop_")
        is_cost = definition.key.startswith("energy_cost_")
        is_co2 = definition.key.startswith("energy_co2_")
        native_unit: str | UnitOfEnergy | None
        device_class: SensorDeviceClass | None
        if definition.unit is not None:
            # Explicit definition: unit and its (possibly None) device class
            # replace the key-prefix inference entirely.
            native_unit = definition.unit
            device_class = definition.device_class
        else:
            native_unit = "€" if is_cost else "kg" if is_co2 else None if is_cop else UnitOfEnergy.KILO_WATT_HOUR
            device_class = None if is_cop or is_cost or is_co2 else SensorDeviceClass.ENERGY
        self.entity_description = SensorEntityDescription(
            key=definition.key,
            translation_key=definition.key,
            icon=definition.icon,
            native_unit_of_measurement=native_unit,
            device_class=device_class,
            state_class=definition.state_class,
            suggested_display_precision=definition.precision if definition.precision is not None else 2,
        )

    @property
    def native_value(self) -> Any:
        return self._definition.value(self._statistics)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        attributes = self._definition.attributes
        return attributes(self._statistics) if attributes is not None else {}

    @property
    def available(self) -> bool:
        return super().available and self.native_value is not None
