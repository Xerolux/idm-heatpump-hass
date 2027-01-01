"""Persistent energy and COP statistics derived from IDM power registers."""

from __future__ import annotations

import logging
import math
import time
from collections.abc import Callable, Mapping
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any, Final

from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from idm_heatpump.heat_comparison import compare_heat

from .calculated_sensors import carnot_cop
from .const import (
    DEFAULT_ENERGY_MIN_PERIOD_KWH,
    DEFAULT_SEASON_START_MONTH,
    DOMAIN,
    THERMAL_POWER_REGISTERS,
    HeatPumpStatus,
    select_thermal_power,
)
from .energy_ledger import EnergyInterval, EnergyLedger, degree_days
from .energy_trends import EnergyBridge, energy_bridge
from .reference_heater import ReferenceHeaterConfig, ReferenceHeaterEstimate, reference_heater_estimate

if TYPE_CHECKING:
    from datetime import date

    from .energy_ledger import DayTotals, DegreeDays

_LOGGER = logging.getLogger(__name__)
_STORAGE_VERSION = 1
_MAX_INTERVAL_SECONDS = 180.0
_ELECTRIC_KEY = "power_consumption_hp"
_MODE_KEY: Final = "hp_operating_mode"
# Backup-heater energy counter (lifetime), the source of the heater share.
_HEATER_KEY: Final = "energy_electric_heater"
# Temperatures behind the interval's ideal COP; the same source choice as
# the Carnot efficiency sensor (calculated_sensors._CARNOT_SOURCE_REGISTERS).
_FLOW_TEMP_KEY: Final = "hp_flow_temp"
_HEAT_SOURCE_INLET_KEY: Final = "heat_source_inlet_temp"
_OUTDOOR_TEMP_KEY: Final = "outdoor_temp"
# Per-mode attribution only for unambiguous operating modes; mixed,
# defrost, cooling and unknown intervals stay in the all-mode totals.
_MODE_DOMAIN_HEATING: Final = "heating"
_MODE_DOMAIN_DHW: Final = "dhw"
#: A backup-heater counter that moves further than this within one interval
#: jumped or was reset; the difference is an artefact, not heater energy.
_MAX_HEATER_INTERVAL_KWH: Final = 20.0
#: The building model's heating limit is only used inside this range (°C);
#: it mirrors the plausible range of ``AdvisorAnalytics.heating_limit_c``.
_HEATING_LIMIT_RANGE: Final = (-10.0, 30.0)
#: Length in days of each of the two weeks the energy bridge compares.
_BRIDGE_WINDOW_DAYS: Final = 7
HEATING_LIMIT_SOURCE_STANDARD: Final = "standard_vdi_3807"
HEATING_LIMIT_SOURCE_MODEL: Final = "building_model"


def _power(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) and number >= 0 else None


def _temperature(value: Any) -> float | None:
    """Return one finite, plausible decoded temperature in °C."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    numeric = float(value)
    if not math.isfinite(numeric) or not -100.0 <= numeric <= 200.0:
        return None
    return numeric


def _outdoor_temperature(value: Any) -> float | None:
    """Return one finite outdoor temperature within the plausible -50..50 °C band."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    numeric = float(value)
    if not math.isfinite(numeric) or not -50.0 <= numeric <= 50.0:
        return None
    return numeric


class EnergyStatistics:
    """Integrate validated electrical and thermal power readings in kWh."""

    required_registers = frozenset(
        {_ELECTRIC_KEY, *THERMAL_POWER_REGISTERS, _MODE_KEY, "energy_heating", "energy_defrost"}
    )

    def __init__(
        self,
        hass: Any,
        entry_id: str,
        expected_poll_interval: float,
        *,
        price_per_kwh: float = 0.30,
        price_source: str | None = None,
        co2_g_per_kwh: float = 350.0,
        pv_source: str | None = None,
        electric_power_source: str | None = None,
        season_start_month: int = DEFAULT_SEASON_START_MONTH,
        min_period_energy_kwh: float = DEFAULT_ENERGY_MIN_PERIOD_KWH,
        reference_heater: ReferenceHeaterConfig | None = None,
    ) -> None:
        self._hass = hass
        self.price_per_kwh = max(0.0, float(price_per_kwh))
        self.price_source = price_source
        self.co2_g_per_kwh = max(0.0, float(co2_g_per_kwh))
        self.pv_source = pv_source
        self.electric_power_source = electric_power_source
        self.min_period_energy_kwh = max(0.0, float(min_period_energy_kwh))
        self.reference_heater = reference_heater
        # Supplies the building model's fitted heating limit (°C) for the
        # plant-specific degree days; None keeps the standard VDI figure only.
        self.heating_limit_provider: Callable[[], float | None] | None = None
        self._store: Store[dict[str, Any]] = Store(hass, _STORAGE_VERSION, f"{DOMAIN}.energy_statistics.{entry_id}")
        self.ledger = EnergyLedger(hass, entry_id, season_start_month=season_start_month)
        self._max_interval = max(_MAX_INTERVAL_SECONDS, expected_poll_interval * 3.0)
        self.total_electrical_kwh = 0.0
        self.total_thermal_kwh = 0.0
        self.today_electrical_kwh = 0.0
        self.today_thermal_kwh = 0.0
        self.month_electrical_kwh = 0.0
        self.month_thermal_kwh = 0.0
        # Pure space-heating and pure hot-water charging energies; intervals
        # whose mode is ambiguous (mixed, defrost, cooling, unknown) or that
        # span a mode change only feed the all-mode totals above.
        self.heating_electrical_kwh = 0.0
        self.heating_thermal_kwh = 0.0
        self.today_heating_electrical_kwh = 0.0
        self.today_heating_thermal_kwh = 0.0
        self.month_heating_electrical_kwh = 0.0
        self.month_heating_thermal_kwh = 0.0
        self.dhw_electrical_kwh = 0.0
        self.dhw_thermal_kwh = 0.0
        self.today_dhw_electrical_kwh = 0.0
        self.today_dhw_thermal_kwh = 0.0
        self.month_dhw_electrical_kwh = 0.0
        self.month_dhw_thermal_kwh = 0.0
        # Standby electricity of every integrated interval with the raw
        # operating mode Off at both ends; unlike the ledger it is unbounded.
        self.total_standby_electrical_kwh = 0.0
        self.total_pv_self_consumed_kwh = 0.0
        self.today_pv_self_consumed_kwh = 0.0
        self.month_pv_self_consumed_kwh = 0.0
        self.total_cost_eur = 0.0
        self.today_cost_eur = 0.0
        self.month_cost_eur = 0.0
        self.unpriced_energy_kwh = 0.0
        self._period_day: str | None = None
        self._period_month: str | None = None
        self.heat_comparison: dict[str, Any] = {}
        self._heat_start: tuple[datetime, dict[str, float]] | None = None
        self._heat_web_at: datetime | None = None
        self._last_sample_at: datetime | None = None
        self._last_electric: float | None = None
        self._last_thermal: float | None = None
        self._last_domain: str | None = None
        self._last_mode_value: int | None = None
        self._last_heater_kwh: float | None = None
        self._heater_supported = False
        self._last_save_schedule: float | None = None

    async def async_load(self) -> None:
        await self.ledger.async_load()
        try:
            stored = await self._store.async_load()
        except Exception:
            _LOGGER.warning("Could not load IDM energy statistics", exc_info=True)
            return
        if not isinstance(stored, dict):
            return
        for name in (
            "total_electrical_kwh",
            "total_thermal_kwh",
            "today_electrical_kwh",
            "today_thermal_kwh",
            "month_electrical_kwh",
            "month_thermal_kwh",
            "heating_electrical_kwh",
            "heating_thermal_kwh",
            "today_heating_electrical_kwh",
            "today_heating_thermal_kwh",
            "month_heating_electrical_kwh",
            "month_heating_thermal_kwh",
            "dhw_electrical_kwh",
            "dhw_thermal_kwh",
            "today_dhw_electrical_kwh",
            "today_dhw_thermal_kwh",
            "month_dhw_electrical_kwh",
            "month_dhw_thermal_kwh",
            "total_standby_electrical_kwh",
            "total_pv_self_consumed_kwh",
            "today_pv_self_consumed_kwh",
            "month_pv_self_consumed_kwh",
            "total_cost_eur",
            "today_cost_eur",
            "month_cost_eur",
            "unpriced_energy_kwh",
        ):
            value = _power(stored.get(name))
            if value is not None:
                setattr(self, name, value)
        # Older stores derived costs from the fixed price instead of storing
        # them. Preserve that estimate when switching to an hourly tariff.
        for cost_key, energy_key in (
            ("total_cost_eur", "total_electrical_kwh"),
            ("today_cost_eur", "today_electrical_kwh"),
            ("month_cost_eur", "month_electrical_kwh"),
        ):
            if cost_key not in stored:
                setattr(self, cost_key, getattr(self, energy_key) * self.price_per_kwh)
        self._period_day = stored.get("period_day") if isinstance(stored.get("period_day"), str) else None
        self._period_month = stored.get("period_month") if isinstance(stored.get("period_month"), str) else None

    def _serialize(self) -> dict[str, Any]:
        return {
            "total_electrical_kwh": self.total_electrical_kwh,
            "total_thermal_kwh": self.total_thermal_kwh,
            "today_electrical_kwh": self.today_electrical_kwh,
            "today_thermal_kwh": self.today_thermal_kwh,
            "month_electrical_kwh": self.month_electrical_kwh,
            "month_thermal_kwh": self.month_thermal_kwh,
            "heating_electrical_kwh": self.heating_electrical_kwh,
            "heating_thermal_kwh": self.heating_thermal_kwh,
            "today_heating_electrical_kwh": self.today_heating_electrical_kwh,
            "today_heating_thermal_kwh": self.today_heating_thermal_kwh,
            "month_heating_electrical_kwh": self.month_heating_electrical_kwh,
            "month_heating_thermal_kwh": self.month_heating_thermal_kwh,
            "dhw_electrical_kwh": self.dhw_electrical_kwh,
            "dhw_thermal_kwh": self.dhw_thermal_kwh,
            "today_dhw_electrical_kwh": self.today_dhw_electrical_kwh,
            "today_dhw_thermal_kwh": self.today_dhw_thermal_kwh,
            "month_dhw_electrical_kwh": self.month_dhw_electrical_kwh,
            "month_dhw_thermal_kwh": self.month_dhw_thermal_kwh,
            "total_standby_electrical_kwh": self.total_standby_electrical_kwh,
            "total_pv_self_consumed_kwh": self.total_pv_self_consumed_kwh,
            "today_pv_self_consumed_kwh": self.today_pv_self_consumed_kwh,
            "month_pv_self_consumed_kwh": self.month_pv_self_consumed_kwh,
            "total_cost_eur": self.total_cost_eur,
            "today_cost_eur": self.today_cost_eur,
            "month_cost_eur": self.month_cost_eur,
            "unpriced_energy_kwh": self.unpriced_energy_kwh,
            "period_day": self._period_day,
            "period_month": self._period_month,
        }

    async def async_save(self) -> None:
        await self.ledger.async_save()
        await self._store.async_save(self._serialize())

    def _ensure_periods(self, observed_at: datetime) -> None:
        local = dt_util.as_local(observed_at)
        day = local.date().isoformat()
        month = local.strftime("%Y-%m")
        if self._period_day != day:
            self.today_electrical_kwh = 0.0
            self.today_thermal_kwh = 0.0
            self.today_pv_self_consumed_kwh = 0.0
            self.today_cost_eur = 0.0
            self.today_heating_electrical_kwh = 0.0
            self.today_heating_thermal_kwh = 0.0
            self.today_dhw_electrical_kwh = 0.0
            self.today_dhw_thermal_kwh = 0.0
            self._period_day = day
        if self._period_month != month:
            self.month_electrical_kwh = 0.0
            self.month_thermal_kwh = 0.0
            self.month_cost_eur = 0.0
            self.month_pv_self_consumed_kwh = 0.0
            self.month_heating_electrical_kwh = 0.0
            self.month_heating_thermal_kwh = 0.0
            self.month_dhw_electrical_kwh = 0.0
            self.month_dhw_thermal_kwh = 0.0
            self._period_month = month

    @staticmethod
    def _mode_domain(value: Any) -> str | None:
        """Map the operating-mode bitfield onto a per-mode COP domain.

        ``heating`` and ``dhw`` require their flag set and the other's clear;
        defrost (its thermal reading is not a heating measurement), mixed
        heating+DHW, cooling and unreadable modes return None and stay in
        the all-mode totals only.
        """
        if isinstance(value, bool) or not isinstance(value, int):
            return None
        # Only exact, unambiguous modes can feed a dedicated COP bucket.
        # IntFlag would also accept unknown bits and wrap negative values.
        if value == HeatPumpStatus.HEATING:
            return _MODE_DOMAIN_HEATING
        if value == HeatPumpStatus.WATER:
            return _MODE_DOMAIN_DHW
        return None

    @staticmethod
    def _mode_value(value: Any) -> int | None:
        """Return the raw operating-mode value for standby detection."""
        if isinstance(value, bool) or not isinstance(value, int):
            return None
        return value

    def _reset_heat(self) -> None:
        self._heat_start = None
        self.heat_comparison = {}

    def observe_heat(self, data: Mapping[str, Any], web: Any, refreshed: datetime | None) -> None:
        """Pair each fresh web frame with the next integrated Modbus sample."""
        now = self._last_sample_at
        raw = {"modbus": data.get("energy_heating"), "web": web, "defrost": data.get("energy_defrost")}
        values = {
            k: float(v)
            for k, v in raw.items()
            if isinstance(v, (float, int)) and not isinstance(v, bool) and math.isfinite(v) and v >= 0
        }
        if (
            now is None
            or refreshed is None
            or not 0 <= (now - refreshed).total_seconds() <= self._max_interval
            or not {"modbus", "web"} <= values.keys()
        ):
            self._reset_heat()
            return
        if self._heat_web_at == refreshed:
            return
        self._heat_web_at = refreshed
        values.update(
            analytics=self.total_thermal_kwh,
            electric=self.total_electrical_kwh,
            heating=self.heating_thermal_kwh,
            heating_electric=self.heating_electrical_kwh,
        )
        previous = self.heat_comparison.get("last", {})
        if (
            self._heat_start is None
            or values.keys() != previous.keys()
            or any(v < previous[k] for k, v in values.items())
        ):
            self._heat_start = (now, values)
        start, base = self._heat_start
        self.heat_comparison = {
            "start": start.isoformat(),
            "end": now.isoformat(),
            "last": values,
            "web_age_s": (now - refreshed).total_seconds(),
            "counters": compare_heat({k: v for k, v in values.items() if k in raw}),
            "interval": compare_heat(values, base) if now > start else {},
        }

    def process_snapshot(self, data: dict[str, Any], *, now: datetime | None = None) -> None:
        observed_at = (now or datetime.now(UTC)).astimezone(UTC)
        electric = (
            self._entity_power_kw(self.electric_power_source)
            if self.electric_power_source
            else _power(data.get(_ELECTRIC_KEY))
        )
        thermal = select_thermal_power(_power(data.get(key)) for key in THERMAL_POWER_REGISTERS)
        self._ensure_periods(observed_at)
        mode_value = self._mode_value(data.get(_MODE_KEY))
        domain = self._mode_domain(data.get(_MODE_KEY))
        heater_reading = _power(data.get(_HEATER_KEY))
        if (
            electric is None
            or thermal is None
            or self._last_sample_at is None
            or not 0 < (observed_at - self._last_sample_at).total_seconds() <= self._max_interval
        ):
            self._reset_heat()
        if electric is None or thermal is None:
            self._last_sample_at = None
            self._last_electric = None
            self._last_thermal = None
            self._last_domain = None
            self._last_mode_value = None
            self._last_heater_kwh = None
            return
        if self._last_sample_at is not None and self._last_electric is not None and self._last_thermal is not None:
            elapsed = (observed_at - self._last_sample_at).total_seconds()
            if 0 < elapsed <= self._max_interval:
                hours = elapsed / 3600.0
                electrical = max(0.0, (self._last_electric + electric) / 2.0 * hours)
                thermal_energy = max(0.0, (self._last_thermal + thermal) / 2.0 * hours)
                pv_power = self._pv_power_kw()
                pv_energy = min(electrical, pv_power * hours) if pv_power is not None else 0.0
                self.total_electrical_kwh += electrical
                self.total_thermal_kwh += thermal_energy
                self.today_electrical_kwh += electrical
                self.today_thermal_kwh += thermal_energy
                self.month_electrical_kwh += electrical
                self.month_thermal_kwh += thermal_energy
                self.total_pv_self_consumed_kwh += pv_energy
                self.today_pv_self_consumed_kwh += pv_energy
                self.month_pv_self_consumed_kwh += pv_energy
                if domain is not None and domain == self._last_domain:
                    # Same unambiguous mode across the whole interval; feed
                    # the domain's total/today/month accumulators.
                    for prefix in (domain, f"today_{domain}", f"month_{domain}"):
                        setattr(
                            self, f"{prefix}_electrical_kwh", getattr(self, f"{prefix}_electrical_kwh") + electrical
                        )
                        setattr(self, f"{prefix}_thermal_kwh", getattr(self, f"{prefix}_thermal_kwh") + thermal_energy)
                price = self._current_price()
                if price is None:
                    self.unpriced_energy_kwh += electrical
                else:
                    self.total_cost_eur += electrical * price
                    self.today_cost_eur += electrical * price
                    self.month_cost_eur += electrical * price
                outdoor_temp = _outdoor_temperature(data.get(_OUTDOOR_TEMP_KEY))
                interval_domain = domain if domain == self._last_domain else None
                standby = self._last_mode_value == HeatPumpStatus.OFF and mode_value == HeatPumpStatus.OFF
                if standby:
                    self.total_standby_electrical_kwh += electrical
                heater_kwh = self._heater_delta(self._last_heater_kwh, heater_reading)
                if heater_kwh is not None:
                    self._heater_supported = True
                self.ledger.record_interval(
                    EnergyInterval(
                        observed_at=observed_at,
                        hours=hours,
                        electrical_kwh=electrical,
                        thermal_kwh=thermal_energy,
                        domain=interval_domain,
                        standby=standby,
                        outdoor_temp=outdoor_temp,
                        carnot_cop=None if standby else self._interval_carnot_cop(data, outdoor_temp),
                        heater_kwh=heater_kwh,
                        cost_eur=None if price is None else electrical * price,
                    )
                )
                now_mono = time.monotonic()
                if self._last_save_schedule is None or now_mono - self._last_save_schedule >= 30.0:
                    self._last_save_schedule = now_mono
                    self._store.async_delay_save(self._serialize, 10)
        self._last_sample_at = observed_at
        self._last_electric = electric
        self._last_thermal = thermal
        self._last_domain = domain
        self._last_mode_value = mode_value
        self._last_heater_kwh = heater_reading

    def _current_price(self) -> float | None:
        """Read an explicitly selected local HA tariff; reject stale units."""
        if not self.price_source:
            return self.price_per_kwh
        state = self._hass.states.get(self.price_source)
        if state is None or getattr(state, "state", None) in {"unknown", "unavailable"}:
            return None
        try:
            value = float(state.state)
        except (TypeError, ValueError):
            return None
        attrs = getattr(state, "attributes", None)
        unit = attrs.get("unit_of_measurement") if isinstance(attrs, Mapping) else None
        if unit in {"ct/kWh", "c/kWh"}:
            value /= 100.0
        elif unit in {"€/MWh", "EUR/MWh"}:
            value /= 1000.0
        elif unit not in {"€/kWh", "EUR/kWh"}:
            return None
        return value if math.isfinite(value) and 0.0 <= value <= 5.0 else None

    def _entity_power_kw(self, entity_id: str | None) -> float | None:
        if not entity_id:
            return None
        state = self._hass.states.get(entity_id)
        if state is None or getattr(state, "state", None) in {"unknown", "unavailable"}:
            return None
        try:
            value = float(state.state)
        except (TypeError, ValueError):
            return None
        attrs = getattr(state, "attributes", None)
        unit = attrs.get("unit_of_measurement") if isinstance(attrs, Mapping) else None
        if not math.isfinite(value) or value < 0:
            return None
        if unit == "W":
            return value / 1000.0
        if unit == "MW":
            return value * 1000.0
        return value if unit == "kW" else None

    def _pv_power_kw(self) -> float | None:
        return self._entity_power_kw(self.pv_source)

    @staticmethod
    def _heater_delta(previous: float | None, current: float | None) -> float | None:
        """Backup-heater counter difference of one interval, None when unknown.

        Missing readings and counter jumps or resets beyond
        ``_MAX_HEATER_INTERVAL_KWH`` are artefacts and carry no heater energy.
        """
        if previous is None or current is None:
            return None
        difference = current - previous
        if not 0.0 <= difference <= _MAX_HEATER_INTERVAL_KWH:
            return None
        return difference

    @staticmethod
    def _interval_carnot_cop(data: dict[str, Any], outdoor_temp: float | None) -> float | None:
        """Ideal COP at the interval's temperatures from the Carnot sensor's sources."""
        flow = _temperature(data.get(_FLOW_TEMP_KEY))
        source = _temperature(data.get(_HEAT_SOURCE_INLET_KEY))
        if source is None:
            source = outdoor_temp
        if flow is None or source is None:
            return None
        return carnot_cop(flow, source)

    def _ratio(self, thermal: float, electric: float) -> float | None:
        """COP behind the configured minimum-energy guard for period figures.

        Short periods would report noise: below ``min_period_energy_kwh`` of
        electricity no performance figure is shown.
        """
        if thermal <= 0 or electric < max(self.min_period_energy_kwh, 1e-9):
            return None
        return round(thermal / electric, 2)

    @staticmethod
    def _ratio_unguarded(thermal: float, electric: float) -> float | None:
        """COP of the lifetime totals, shown from the first kilowatt hour on."""
        if electric <= 0 or thermal <= 0:
            return None
        return round(thermal / electric, 2)

    @property
    def total_cop(self) -> float | None:
        return self._ratio_unguarded(self.total_thermal_kwh, self.total_electrical_kwh)

    @property
    def today_cop(self) -> float | None:
        return self._ratio(self.today_thermal_kwh, self.today_electrical_kwh)

    @property
    def month_cop(self) -> float | None:
        return self._ratio(self.month_thermal_kwh, self.month_electrical_kwh)

    @property
    def heating_cop_total(self) -> float | None:
        return self._ratio_unguarded(self.heating_thermal_kwh, self.heating_electrical_kwh)

    @property
    def heating_cop_today(self) -> float | None:
        return self._ratio(self.today_heating_thermal_kwh, self.today_heating_electrical_kwh)

    @property
    def heating_cop_month(self) -> float | None:
        return self._ratio(self.month_heating_thermal_kwh, self.month_heating_electrical_kwh)

    @property
    def dhw_cop_total(self) -> float | None:
        return self._ratio_unguarded(self.dhw_thermal_kwh, self.dhw_electrical_kwh)

    @property
    def dhw_cop_today(self) -> float | None:
        return self._ratio(self.today_dhw_thermal_kwh, self.today_dhw_electrical_kwh)

    @property
    def dhw_cop_month(self) -> float | None:
        return self._ratio(self.month_dhw_thermal_kwh, self.month_dhw_electrical_kwh)

    @property
    def total_cost(self) -> float:
        return round(self.total_cost_eur, 2)

    @property
    def today_cost(self) -> float:
        return round(self.today_cost_eur, 2)

    @property
    def month_cost(self) -> float:
        return round(self.month_cost_eur, 2)

    @property
    def total_co2_kg(self) -> float:
        return round(self.total_electrical_kwh * self.co2_g_per_kwh / 1000.0, 2)

    @property
    def month_co2_kg(self) -> float:
        return round(self.month_electrical_kwh * self.co2_g_per_kwh / 1000.0, 2)

    # ------------------------------------------------------------------
    # Period figures from the day-by-day ledger (yesterday, season, week).
    # ------------------------------------------------------------------

    def _period_cop(self, totals: DayTotals) -> float | None:
        """Guarded all-mode COP of one ledger period."""
        return self._ratio(totals.thermal_kwh, totals.electrical_kwh)

    def _period_heating_cop(self, totals: DayTotals) -> float | None:
        """Guarded space-heating COP of one ledger period."""
        return self._ratio(totals.heating_thermal_kwh, totals.heating_electrical_kwh)

    def _period_dhw_cop(self, totals: DayTotals) -> float | None:
        """Guarded hot-water COP of one ledger period."""
        return self._ratio(totals.dhw_thermal_kwh, totals.dhw_electrical_kwh)

    @property
    def month_totals(self) -> DayTotals:
        """Ledger totals of the current calendar month up to and including today."""
        today = self.ledger.today()
        return self.ledger.totals(today.replace(day=1), today + timedelta(days=1))

    @property
    def heater_energy_supported(self) -> bool:
        """Whether at least one interval carried a backup-heater counter reading."""
        return self._heater_supported

    @property
    def yesterday_totals(self) -> DayTotals:
        """Ledger totals of yesterday."""
        return self.ledger.yesterday()

    @property
    def season_totals(self) -> DayTotals:
        """Ledger totals of the current season up to and including today."""
        return self.ledger.season()

    @property
    def yesterday_cop(self) -> float | None:
        return self._period_cop(self.ledger.yesterday())

    @property
    def heating_cop_yesterday(self) -> float | None:
        return self._period_heating_cop(self.ledger.yesterday())

    @property
    def dhw_cop_yesterday(self) -> float | None:
        return self._period_dhw_cop(self.ledger.yesterday())

    @property
    def season_cop(self) -> float | None:
        return self._period_cop(self.ledger.season())

    @property
    def heating_cop_season(self) -> float | None:
        return self._period_heating_cop(self.ledger.season())

    @property
    def dhw_cop_season(self) -> float | None:
        return self._period_dhw_cop(self.ledger.season())

    @property
    def previous_season_cop(self) -> float | None:
        return self._period_cop(self.ledger.previous_season())

    @property
    def previous_heating_cop(self) -> float | None:
        return self._period_heating_cop(self.ledger.previous_season())

    @property
    def previous_dhw_cop(self) -> float | None:
        return self._period_dhw_cop(self.ledger.previous_season())

    @property
    def season_start(self) -> date:
        """First day of the current heating season."""
        return self.ledger.season_start()

    @property
    def standby_kwh_total(self) -> float:
        """Lifetime standby electricity of every integrated Off interval."""
        return self.total_standby_electrical_kwh

    @property
    def standby_kwh_week(self) -> float:
        """Standby electricity of the last seven complete days."""
        return self.ledger.last_days(7).standby_electrical_kwh

    @property
    def standby_hours_week(self) -> float:
        """Standby hours of the last seven complete days."""
        return self.ledger.last_days(7).standby_hours

    @property
    def standby_power_week_w(self) -> float | None:
        """Mean standby power of the last seven complete days."""
        return self.ledger.last_days(7).standby_power_w()

    @property
    def bridge_week(self) -> EnergyBridge:
        """The last week's electricity against the week before, split by cause."""
        today = self.ledger.today()
        return self.ledger.cached_trend(
            "energy_bridge",
            lambda: energy_bridge(
                self.ledger.day_records(today - timedelta(days=2 * _BRIDGE_WINDOW_DAYS), today), today=today
            ),
        )

    @property
    def heater_share_month_percent(self) -> float | None:
        """Backup-heater share of the calendar month's electricity."""
        return self.month_totals.heater_share_percent()

    @property
    def heater_share_season_percent(self) -> float | None:
        """Backup-heater share of the season's electricity."""
        return self.ledger.season().heater_share_percent()

    @property
    def season_cost_eur(self) -> float | None:
        """Electricity cost of the season, None while the costs are unreliable."""
        totals = self.ledger.season()
        if not totals.cost_reliable():
            return None
        return round(totals.cost_eur, 2)

    @property
    def season_unpriced_kwh(self) -> float:
        """Season electricity that carried no price."""
        return self.ledger.season().unpriced_kwh

    @property
    def heat_cost_month_per_kwh(self) -> float | None:
        """Heat cost per kilowatt hour of the calendar month."""
        return self.month_totals.heat_cost_per_kwh(self.min_period_energy_kwh)

    @property
    def heat_cost_season_per_kwh(self) -> float | None:
        """Heat cost per kilowatt hour of the season."""
        return self.ledger.season().heat_cost_per_kwh(self.min_period_energy_kwh)

    @property
    def carnot_factor_season(self) -> float | None:
        """Real electricity as a share of the ideal demand this season."""
        return self.ledger.season().carnot_factor_percent(self.min_period_energy_kwh)

    @property
    def previous_season_carnot_factor(self) -> float | None:
        """Carnot factor of the completed season before the current one."""
        return self.ledger.previous_season().carnot_factor_percent(self.min_period_energy_kwh)

    @property
    def degree_days_season(self) -> DegreeDays:
        """Degree days and specific heat of the current season."""
        return degree_days(self.ledger.season_records())

    @property
    def previous_season_degree_days(self) -> DegreeDays:
        """Degree days and specific heat of the completed season."""
        return degree_days(self.ledger.previous_season_records())

    @property
    def heating_limit_c(self) -> float | None:
        """The building model's heating limit, when it supplied a plausible one."""
        if self.heating_limit_provider is None:
            return None
        limit = _temperature(self.heating_limit_provider())
        if limit is None or not _HEATING_LIMIT_RANGE[0] <= limit <= _HEATING_LIMIT_RANGE[1]:
            return None
        return round(limit, 1)

    @property
    def heating_limit_source(self) -> str:
        """Which heating limit the plant-specific degree days are based on."""
        return HEATING_LIMIT_SOURCE_MODEL if self.heating_limit_c is not None else HEATING_LIMIT_SOURCE_STANDARD

    @property
    def plant_degree_days_season(self) -> DegreeDays | None:
        """Degree days of the current season around the building's own heating limit."""
        limit = self.heating_limit_c
        return degree_days(self.ledger.season_records(), limit) if limit is not None else None

    @property
    def previous_plant_degree_days_season(self) -> DegreeDays | None:
        """Plant-specific degree days of the completed season."""
        limit = self.heating_limit_c
        return degree_days(self.ledger.previous_season_records(), limit) if limit is not None else None

    # ------------------------------------------------------------------
    # Reference heater estimate: what gas or oil would have cost.
    # ------------------------------------------------------------------

    def _season_reference_heater_estimate(self) -> ReferenceHeaterEstimate | None:
        """Estimate the reference heater's demand for this season's heat."""
        config = self.reference_heater
        if config is None or not config.is_valid():
            return None
        return reference_heater_estimate(self.ledger.season().thermal_kwh, config)

    @property
    def reference_heater_cost_season(self) -> float | None:
        """What the reference heater would have cost this season, if configured."""
        estimate = self._season_reference_heater_estimate()
        return None if estimate is None else round(estimate.cost_eur, 2)

    @property
    def reference_heater_savings_season(self) -> float | None:
        """Estimate saving against the season's real electricity cost."""
        estimate = self._season_reference_heater_estimate()
        season_cost = self.season_cost_eur
        if estimate is None or season_cost is None:
            return None
        return round(estimate.cost_eur - season_cost, 2)

    @property
    def reference_heater_co2_savings_kg(self) -> float | None:
        """CO2 the heat pump saved against the reference heater this season."""
        estimate = self._season_reference_heater_estimate()
        if estimate is None:
            return None
        heat_pump_co2_kg = self.ledger.season().electrical_kwh * self.co2_g_per_kwh / 1000.0
        return round(estimate.co2_kg - heat_pump_co2_kg, 2)

    @property
    def reference_heater_details(self) -> dict[str, Any] | None:
        """Configuration and fuel demand behind the reference-heater figures."""
        config = self.reference_heater
        estimate = self._season_reference_heater_estimate()
        if config is None or estimate is None:
            return None
        return {
            "fuel": config.fuel,
            "fuel_price": config.price,
            "fuel_price_unit": "€/kWh" if config.fuel == "gas" else "€/l",
            "efficiency_percent": config.efficiency_percent,
            "heat_input_kwh": round(estimate.heat_input_kwh, 2),
            "reference_co2_kg": round(estimate.co2_kg, 2),
            "estimate": True,
        }
