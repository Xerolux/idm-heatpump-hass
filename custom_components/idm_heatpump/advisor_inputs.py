"""Normalize read-only advisor inputs consistently across models and quality."""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any

from homeassistant.const import UnitOfTemperature
from homeassistant.util.unit_conversion import TemperatureConverter

from .const import CircuitMode


def heating_target_key(data: Mapping[str, Any], circuit: str) -> str:
    """An explicit Eco selection must never borrow the normal heating target."""
    profile = "eco" if data.get(f"hc_{circuit}_mode") == CircuitMode.ECO else "normal"
    return f"hc_{circuit}_room_setpoint_heat_{profile}"


def circuit_cools(data: Mapping[str, Any], circuit: str) -> bool:
    """Whether the circuit currently cools, so its flow temperature is a cooled surface.

    Mirrors :func:`circuit_heats`: manual cooling always cools, a
    time-program circuit cools while its active mode reads 2, and every
    other selection does not.
    """
    selected = data.get(f"hc_{circuit}_mode")
    if selected is None:
        return False
    try:
        mode = CircuitMode(int(selected))
    except (TypeError, ValueError):
        return False
    if mode is CircuitMode.MANUAL_COOL:
        return True
    if mode is not CircuitMode.TIMED:
        return False
    active = data.get(f"hc_{circuit}_active_mode")
    return isinstance(active, int | float) and not isinstance(active, bool) and int(active) == 2


def circuit_heats(data: Mapping[str, Any], circuit: str) -> bool:
    """Whether the circuit's selected mode gives its heating target a meaning.

    A circuit that is switched off or cooling has no heating comfort to track,
    and a time-program circuit that is currently cooling (active mode 2) has
    none either. Measuring their room temperature against the heating target
    fed the baseline behind the heating-curve recommendation with samples from
    circuits that never heated.
    """
    selected = data.get(f"hc_{circuit}_mode")
    if selected is not None:
        try:
            mode = CircuitMode(int(selected))
        except (TypeError, ValueError):
            return False
        if mode in (CircuitMode.OFF, CircuitMode.MANUAL_COOL):
            return False
    active = data.get(f"hc_{circuit}_active_mode")
    return not (isinstance(active, int | float) and not isinstance(active, bool) and int(active) == 2)


def room_temperature_celsius(state: Any) -> float | None:
    """Read a mapped HA temperature; absent units retain Celsius compatibility.

    Unavailable or mismatched sources never fall back to an unrelated register.
    NaN represents present but unusable data for the advisor quality classifier.
    """
    raw = getattr(state, "state", None)
    if raw is None or raw in ("unknown", "unavailable", "none"):
        return None
    if isinstance(raw, bool):
        return math.nan
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return math.nan
    attributes = getattr(state, "attributes", {})
    unit = attributes.get("unit_of_measurement") if isinstance(attributes, Mapping) else None
    if unit in (None, "", UnitOfTemperature.CELSIUS):
        return value
    if unit not in (UnitOfTemperature.FAHRENHEIT, UnitOfTemperature.KELVIN):
        return math.nan
    return float(TemperatureConverter.convert(value, unit, UnitOfTemperature.CELSIUS))
