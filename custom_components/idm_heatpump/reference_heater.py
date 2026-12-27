"""Estimate what a reference gas or oil heater would have cost this season.

The estimate compares the season's measured heat against an electric backup
heater's fossil alternative: fuel input, cost and CO2 from the configured
price and boiler efficiency. Every figure is an estimate built from published
approximate factors — never a measurement.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from typing import Final

#: Natural gas, approximate German factor.
REFERENCE_GAS_CO2_KG_PER_KWH: Final = 0.202
#: Heating oil, approximate German factor.
REFERENCE_OIL_CO2_KG_PER_KWH: Final = 0.266
REFERENCE_OIL_KWH_PER_LITRE: Final = 10.6
_MIN_EFFICIENCY_PERCENT: Final = 50.0
_MAX_EFFICIENCY_PERCENT: Final = 110.0


@dataclass(frozen=True)
class ReferenceHeaterConfig:
    """The reference heater a plant is compared against."""

    fuel: str  # "gas" | "oil"
    price: float  # EUR/kWh for gas, EUR/l for oil
    efficiency_percent: float  # 50..110

    def is_valid(self) -> bool:
        """Whether the configuration describes a real gas or oil heater."""
        return (
            self.fuel in ("gas", "oil")
            and isfinite(self.price)
            and self.price >= 0.0
            and _MIN_EFFICIENCY_PERCENT <= self.efficiency_percent <= _MAX_EFFICIENCY_PERCENT
        )


@dataclass(frozen=True)
class ReferenceHeaterEstimate:
    """What the reference heater would have needed for the same heat."""

    cost_eur: float
    co2_kg: float
    heat_input_kwh: float


def reference_heater_estimate(
    thermal_kwh: float,
    config: ReferenceHeaterConfig,
) -> ReferenceHeaterEstimate | None:
    """Estimate the reference heater's demand for ``thermal_kwh`` of heat.

    ``None`` without heat or with a configuration that is not a valid gas or
    oil heater: a wrong unit or an unphysical efficiency must not invent a
    comparison.
    """
    if not isfinite(thermal_kwh) or thermal_kwh <= 0.0 or not config.is_valid():
        return None
    heat_input_kwh = thermal_kwh / (config.efficiency_percent / 100.0)
    if config.fuel == "gas":
        cost_eur = heat_input_kwh * config.price
        co2_kg = heat_input_kwh * REFERENCE_GAS_CO2_KG_PER_KWH
    else:
        cost_eur = heat_input_kwh / REFERENCE_OIL_KWH_PER_LITRE * config.price
        co2_kg = heat_input_kwh * REFERENCE_OIL_CO2_KG_PER_KWH
    if not all(map(isfinite, (heat_input_kwh, cost_eur, co2_kg))):
        return None
    return ReferenceHeaterEstimate(cost_eur=cost_eur, co2_kg=co2_kg, heat_input_kwh=heat_input_kwh)
