"""Tests for the reference-heater cost and CO2 estimate."""

from __future__ import annotations

import pytest

from custom_components.idm_heatpump.reference_heater import (
    REFERENCE_GAS_CO2_KG_PER_KWH,
    REFERENCE_OIL_CO2_KG_PER_KWH,
    REFERENCE_OIL_KWH_PER_LITRE,
    ReferenceHeaterConfig,
    reference_heater_estimate,
)


def test_gas_estimate_math() -> None:
    config = ReferenceHeaterConfig(fuel="gas", price=0.10, efficiency_percent=80)
    estimate = reference_heater_estimate(100.0, config)
    assert estimate is not None
    assert estimate.heat_input_kwh == pytest.approx(125.0)
    assert estimate.cost_eur == pytest.approx(12.5)
    assert estimate.co2_kg == pytest.approx(125.0 * REFERENCE_GAS_CO2_KG_PER_KWH)


def test_oil_estimate_math_prices_per_litre() -> None:
    config = ReferenceHeaterConfig(fuel="oil", price=1.10, efficiency_percent=70)
    estimate = reference_heater_estimate(106.0, config)
    assert estimate is not None
    assert estimate.heat_input_kwh == pytest.approx(106.0 / 0.7)
    litres = estimate.heat_input_kwh / REFERENCE_OIL_KWH_PER_LITRE
    assert estimate.cost_eur == pytest.approx(litres * 1.10)
    assert estimate.co2_kg == pytest.approx(estimate.heat_input_kwh * REFERENCE_OIL_CO2_KG_PER_KWH)


def test_boundary_efficiencies_and_free_fuel_are_valid() -> None:
    for efficiency in (50.0, 110.0):
        config = ReferenceHeaterConfig(fuel="gas", price=0.0, efficiency_percent=efficiency)
        estimate = reference_heater_estimate(10.0, config)
        assert estimate is not None
        assert estimate.cost_eur == 0.0


def test_zero_and_negative_heat_have_no_estimate() -> None:
    config = ReferenceHeaterConfig(fuel="gas", price=0.10, efficiency_percent=90)
    assert reference_heater_estimate(0.0, config) is None
    assert reference_heater_estimate(-1.0, config) is None


@pytest.mark.parametrize(
    ("config",),
    [
        (ReferenceHeaterConfig(fuel="wood", price=0.10, efficiency_percent=90),),
        (ReferenceHeaterConfig(fuel="", price=0.10, efficiency_percent=90),),
        (ReferenceHeaterConfig(fuel="gas", price=-0.01, efficiency_percent=90),),
        (ReferenceHeaterConfig(fuel="gas", price=0.10, efficiency_percent=49.0),),
        (ReferenceHeaterConfig(fuel="oil", price=1.0, efficiency_percent=111.0),),
    ],
)
def test_invalid_configs_have_no_estimate(config: ReferenceHeaterConfig) -> None:
    assert config.is_valid() is False
    assert reference_heater_estimate(100.0, config) is None


def test_valid_configs_pass_the_guard() -> None:
    assert ReferenceHeaterConfig(fuel="gas", price=0.0, efficiency_percent=50.0).is_valid() is True
    assert ReferenceHeaterConfig(fuel="oil", price=2.0, efficiency_percent=110.0).is_valid() is True
    assert ReferenceHeaterConfig(fuel="gas", price=0.10, efficiency_percent=90).is_valid() is True


@pytest.mark.parametrize("bad", [float("inf"), float("-inf"), float("nan")])
def test_non_finite_heat_and_prices(bad):
    assert reference_heater_estimate(bad, ReferenceHeaterConfig("gas", 1, 90)) is None
    assert reference_heater_estimate(20, ReferenceHeaterConfig("gas", bad, 90)) is None


@pytest.mark.parametrize("fuel", ["gas", "oil"])
def test_an_oversized_heat_demand_overflows_to_no_estimate(fuel: str) -> None:
    """A finite input whose figures overflow returns None, not an infinite estimate."""
    # 1e308 kWh of heat at 50 percent efficiency needs 2e308 kWh of fuel:
    # beyond the largest finite float, so the estimate must be refused.
    config = ReferenceHeaterConfig(fuel=fuel, price=1.0, efficiency_percent=50.0)
    assert reference_heater_estimate(1e308, config) is None
