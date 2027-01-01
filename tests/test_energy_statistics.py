"""Tests for persistent IDM energy integration."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from homeassistant.util import dt as dt_util

from custom_components.idm_heatpump import energy_ledger as ledger_module
from custom_components.idm_heatpump import energy_statistics as module
from custom_components.idm_heatpump.energy_ledger import DayRecord
from custom_components.idm_heatpump.energy_statistics import EnergyStatistics
from custom_components.idm_heatpump.energy_statistics_entities import energy_statistics_entities
from custom_components.idm_heatpump.reference_heater import ReferenceHeaterConfig


def test_snapshot_integration_and_cop():
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30, min_period_energy_kwh=0.0)
    start = datetime(2026, 1, 1, tzinfo=UTC)
    stats.process_snapshot(
        {"power_consumption_hp": 2.0, "thermal_power_flow_sensor": 6.0},
        now=start,
    )
    stats.process_snapshot(
        {"power_consumption_hp": 2.0, "thermal_power_flow_sensor": 6.0},
        now=start + timedelta(minutes=1),
    )

    assert stats.total_electrical_kwh == 2.0 / 60.0
    assert stats.total_thermal_kwh == 6.0 / 60.0
    assert stats.total_cop == 3.0
    assert stats.today_cop == 3.0


@pytest.mark.parametrize("day", [2, 32])
def test_daily_pv_energy_resets_even_without_a_valid_power_sample(day: int) -> None:
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30)
    start = datetime(2026, 1, 1, 12, tzinfo=UTC)
    stats.process_snapshot({}, now=start)
    stats.today_pv_self_consumed_kwh = 2.0
    stats.month_pv_self_consumed_kwh = 5.0
    stats.total_pv_self_consumed_kwh = 10.0
    stats.process_snapshot({}, now=start + timedelta(days=day - 1))
    assert stats.today_pv_self_consumed_kwh == 0.0
    assert stats.month_pv_self_consumed_kwh == (5.0 if day == 2 else 0.0)
    assert stats.total_pv_self_consumed_kwh == 10.0


def test_invalid_sample_breaks_interval_instead_of_inventing_energy():
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30)
    start = datetime(2026, 1, 1, tzinfo=UTC)
    stats.process_snapshot({"power_consumption_hp": 1.0, "thermal_power_flow_sensor": 3.0}, now=start)
    stats.process_snapshot(
        {"power_consumption_hp": -1.0, "thermal_power_flow_sensor": 3.0}, now=start + timedelta(minutes=1)
    )
    stats.process_snapshot(
        {"power_consumption_hp": 1.0, "thermal_power_flow_sensor": 3.0}, now=start + timedelta(minutes=2)
    )

    assert stats.total_electrical_kwh == 0.0
    assert stats.total_thermal_kwh == 0.0


async def test_persisted_totals_are_validated_and_restored() -> None:
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30)
    stats._store.data = {
        "total_electrical_kwh": 3.5,
        "total_thermal_kwh": "bad",
        "today_electrical_kwh": 1.0,
        "period_day": "2026-09-17",
        "period_month": "2026-09",
    }
    await stats.async_load()
    assert stats.total_electrical_kwh == 3.5
    assert stats.total_thermal_kwh == 0.0
    assert stats.today_electrical_kwh == 1.0
    assert stats._period_day == "2026-09-17"
    await stats.async_save()
    assert stats._store.data["total_electrical_kwh"] == 3.5

    stats._store.async_load = AsyncMock(side_effect=OSError("disk"))
    await stats.async_load()
    assert stats.total_electrical_kwh == 3.5


def test_periods_roll_over_and_costs_follow_energy() -> None:
    stats = EnergyStatistics(
        SimpleNamespace(), "entry", 30, price_per_kwh=0.4, co2_g_per_kwh=500, min_period_energy_kwh=0.0
    )
    start = datetime(2026, 1, 31, 12, 0, tzinfo=UTC)
    stats.process_snapshot({"power_consumption_hp": 2, "thermal_power_flow_sensor": 4}, now=start)
    stats.process_snapshot(
        {"power_consumption_hp": 2, "thermal_power_flow_sensor": 4}, now=start + timedelta(minutes=1)
    )
    assert stats.total_cost > 0
    assert stats.total_co2_kg >= 0
    assert stats.today_cop == 2
    stats.process_snapshot({"power_consumption_hp": 2, "thermal_power_flow_sensor": 4}, now=start + timedelta(days=2))
    assert stats.today_electrical_kwh == 0
    assert stats.month_electrical_kwh == 0
    assert stats.month_cop is None


def test_dynamic_price_integrates_observed_tariffs_and_skips_invalid_prices() -> None:
    price = SimpleNamespace(state="20", attributes={"unit_of_measurement": "ct/kWh"})
    hass = SimpleNamespace(states=SimpleNamespace(get=lambda _: price))
    stats = EnergyStatistics(hass, "entry", 30, price_source="sensor.tariff")
    start = datetime(2026, 1, 1, tzinfo=UTC)
    sample = {"power_consumption_hp": 3, "thermal_power_flow_sensor": 6}
    stats.process_snapshot(sample, now=start)
    stats.process_snapshot(sample, now=start + timedelta(minutes=1))
    price.state = "0.40"
    price.attributes["unit_of_measurement"] = "EUR/kWh"
    stats.process_snapshot(sample, now=start + timedelta(minutes=2))
    assert round(stats.total_cost_eur, 3) == 0.03
    price.state = "unavailable"
    stats.process_snapshot(sample, now=start + timedelta(minutes=3))
    assert stats.unpriced_energy_kwh == 3 / 60
    assert round(stats.total_electrical_kwh, 3) == 0.15
    assert round(stats.total_cost_eur, 3) == 0.03
    price.state = "-1"
    assert stats._current_price() is None
    price.state = "6"
    assert stats._current_price() is None
    price.state = "0.5"
    price.attributes["unit_of_measurement"] = "W"
    assert stats._current_price() is None
    price.attributes["unit_of_measurement"] = "€/kWh"
    assert stats._current_price() == 0.5


async def test_previous_fixed_price_cost_is_migrated_once() -> None:
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30, price_per_kwh=0.4)
    stats._store.data = {"total_electrical_kwh": 10.0, "today_electrical_kwh": 2.0}
    await stats.async_load()
    assert stats.total_cost == 4.0
    assert stats.today_cost == 0.8
    await stats.async_save()
    again = EnergyStatistics(SimpleNamespace(), "entry", 30, price_per_kwh=0.6)
    again._store.data = stats._store.data
    await again.async_load()
    assert again.total_cost == 4.0


def test_pv_self_consumption_is_capped_and_bad_sources_ignored() -> None:
    state = SimpleNamespace(state="3000", attributes={"unit_of_measurement": "W"})
    hass = SimpleNamespace(states=SimpleNamespace(get=lambda _: state))
    stats = EnergyStatistics(hass, "entry", 30, pv_source="sensor.pv")
    start = datetime(2026, 1, 1, tzinfo=UTC)
    stats.process_snapshot({"power_consumption_hp": 1, "thermal_power_flow_sensor": 2}, now=start)
    stats.process_snapshot(
        {"power_consumption_hp": 1, "thermal_power_flow_sensor": 2}, now=start + timedelta(minutes=1)
    )
    assert stats.total_pv_self_consumed_kwh == stats.total_electrical_kwh
    assert stats.today_pv_self_consumed_kwh == stats.total_electrical_kwh
    state.state = "unknown"
    assert stats._pv_power_kw() is None
    state.state = -1
    assert stats._pv_power_kw() is None
    state.state = 1
    state.attributes["unit_of_measurement"] = "bad"
    assert stats._pv_power_kw() is None
    state.attributes["unit_of_measurement"] = "MW"
    assert stats._pv_power_kw() == 1000
    assert module._power(True) is None
    assert module._power("bad") is None
    assert stats._ratio(0, 1) is None


def test_energy_entities_require_sources_and_publish_all_metrics() -> None:
    coordinator = MagicMock()
    coordinator.config_entry.entry_id = "entry"
    coordinator.last_update_success = True
    coordinator.energy_statistics = None
    coordinator.data = {}
    assert energy_statistics_entities(coordinator) == []

    coordinator.energy_statistics = EnergyStatistics(SimpleNamespace(), "entry", 30)
    assert energy_statistics_entities(coordinator) == []
    coordinator.data = {"power_consumption_hp": 1, "thermal_power_flow_sensor": 3}
    entities = energy_statistics_entities(coordinator)
    assert len(entities) == 38
    assert entities[0].native_value == 0
    assert entities[0].available is True
    assert entities[6].native_value is None
    assert entities[6].available is False
    assert entities[0].entity_description.native_unit_of_measurement == "kWh"
    assert entities[15].entity_description.native_unit_of_measurement == "€"
    for entity in entities:
        description = entity.entity_description
        if description.device_class == "energy":
            assert description.state_class == "total_increasing"


def test_per_mode_cop_attribution_follows_the_operating_mode() -> None:
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30, min_period_energy_kwh=0.0)
    start = datetime(2026, 1, 1, tzinfo=UTC)
    # One minute heating (COP 4), one minute hot water (COP 2), one minute
    # defrost: the defrost interval must not feed either per-mode bucket.
    stats.process_snapshot(
        {"power_consumption_hp": 1.0, "thermal_power_flow_sensor": 4.0, "hp_operating_mode": 1}, now=start
    )
    stats.process_snapshot(
        {"power_consumption_hp": 1.0, "thermal_power_flow_sensor": 4.0, "hp_operating_mode": 1},
        now=start + timedelta(minutes=1),
    )
    stats.process_snapshot(
        {"power_consumption_hp": 2.0, "thermal_power_flow_sensor": 4.0, "hp_operating_mode": 4},
        now=start + timedelta(minutes=2),
    )
    stats.process_snapshot(
        {"power_consumption_hp": 2.0, "thermal_power_flow_sensor": 4.0, "hp_operating_mode": 4},
        now=start + timedelta(minutes=3),
    )
    stats.process_snapshot(
        {"power_consumption_hp": 3.0, "thermal_power_flow_sensor": 3.0, "hp_operating_mode": 9},  # defrost
        now=start + timedelta(minutes=4),
    )
    stats.process_snapshot(
        {"power_consumption_hp": 3.0, "thermal_power_flow_sensor": 3.0, "hp_operating_mode": 9},
        now=start + timedelta(minutes=5),
    )

    assert stats.heating_cop_today == 4.0
    assert stats.heating_cop_month == 4.0
    assert stats.dhw_cop_today == 2.0
    assert stats.dhw_cop_month == 2.0
    assert stats.heating_electrical_kwh == pytest.approx(1.0 / 60.0)
    assert stats.heating_thermal_kwh == pytest.approx(4.0 / 60.0)
    assert stats.heating_cop_total == 4.0
    assert stats.dhw_electrical_kwh == pytest.approx(2.0 / 60.0)
    assert stats.dhw_thermal_kwh == pytest.approx(4.0 / 60.0)
    assert stats.dhw_cop_total == 2.0
    # The trapezoid across the two mode switches adds half-and-half
    # transition intervals to the all-mode totals only.
    assert stats.total_electrical_kwh == pytest.approx(10.0 / 60.0)
    assert stats.total_thermal_kwh == pytest.approx(18.5 / 60.0)
    assert stats.total_cop == pytest.approx(1.85)


def test_mode_domain_rejects_non_flag_values() -> None:
    assert EnergyStatistics._mode_domain(-1) is None  # not a valid flag value
    assert EnergyStatistics._mode_domain(True) is None  # bools are not modes
    assert EnergyStatistics._mode_domain(1.5) is None  # floats are not modes
    assert EnergyStatistics._mode_domain("1") is None


@pytest.mark.parametrize("mode", [3, 6, 17, 20, -15, -12])
def test_ambiguous_modes_do_not_feed_heating_or_dhw_totals(mode: int) -> None:
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30)
    start = datetime(2026, 1, 1, tzinfo=UTC)
    sample = {"power_consumption_hp": 1.0, "thermal_power_flow_sensor": 4.0, "hp_operating_mode": mode}
    stats.process_snapshot(sample, now=start)
    stats.process_snapshot(sample, now=start + timedelta(minutes=1))
    assert stats.total_electrical_kwh == pytest.approx(1.0 / 60.0)
    assert stats.total_thermal_kwh == pytest.approx(4.0 / 60.0)
    assert stats.heating_electrical_kwh == 0.0
    assert stats.heating_thermal_kwh == 0.0
    assert stats.dhw_electrical_kwh == 0.0
    assert stats.dhw_thermal_kwh == 0.0


def test_mode_change_between_samples_stays_in_the_totals_only() -> None:
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30)
    start = datetime(2026, 1, 1, tzinfo=UTC)
    stats.process_snapshot(
        {"power_consumption_hp": 1.0, "thermal_power_flow_sensor": 4.0, "hp_operating_mode": 1}, now=start
    )
    # The compressor switched to hot water within the interval: the energy
    # belongs to both modes in unknown shares, so no per-mode bucket gets it.
    stats.process_snapshot(
        {"power_consumption_hp": 1.0, "thermal_power_flow_sensor": 4.0, "hp_operating_mode": 4},
        now=start + timedelta(minutes=1),
    )
    assert stats.total_electrical_kwh == pytest.approx(1.0 / 60.0)
    assert stats.heating_electrical_kwh == 0.0
    assert stats.dhw_electrical_kwh == 0.0
    # Mixed and cooling flags never attribute either.
    for mode in (5, 2, 0):
        stats.process_snapshot(
            {"power_consumption_hp": 1.0, "thermal_power_flow_sensor": 4.0, "hp_operating_mode": mode},
            now=start + timedelta(minutes=2),
        )
        stats.process_snapshot(
            {"power_consumption_hp": 1.0, "thermal_power_flow_sensor": 4.0, "hp_operating_mode": mode},
            now=start + timedelta(minutes=3),
        )
        assert stats.heating_electrical_kwh == 0.0
        assert stats.dhw_electrical_kwh == 0.0


async def test_per_mode_period_resets_and_persistence_round_trip() -> None:
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30)
    start = datetime(2026, 1, 1, 12, tzinfo=UTC)
    stats.process_snapshot(
        {"power_consumption_hp": 1.0, "thermal_power_flow_sensor": 4.0, "hp_operating_mode": 1}, now=start
    )
    stats.process_snapshot(
        {"power_consumption_hp": 1.0, "thermal_power_flow_sensor": 4.0, "hp_operating_mode": 1},
        now=start + timedelta(minutes=1),
    )
    assert stats.today_heating_electrical_kwh == pytest.approx(1.0 / 60.0)

    # A new day resets the per-mode today counters, not the lifetime ones.
    stats.process_snapshot(
        {"power_consumption_hp": 1.0, "thermal_power_flow_sensor": 4.0, "hp_operating_mode": 1},
        now=start + timedelta(days=2),
    )
    assert stats.today_heating_electrical_kwh == 0.0
    assert stats.heating_electrical_kwh == pytest.approx(1.0 / 60.0)

    restored = EnergyStatistics(SimpleNamespace(), "entry", 30)
    restored._store.data = stats._serialize()
    await restored.async_load()
    assert restored.heating_electrical_kwh == pytest.approx(1.0 / 60.0)
    assert restored.dhw_thermal_kwh == 0.0


def test_per_mode_cop_entities_publish_values_and_energies() -> None:
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30)
    stats.heating_electrical_kwh = 10.0
    stats.heating_thermal_kwh = 40.0
    stats.dhw_electrical_kwh = 5.0
    stats.dhw_thermal_kwh = 10.0
    coordinator = MagicMock()
    coordinator.config_entry.entry_id = "entry"
    coordinator.last_update_success = True
    coordinator.energy_statistics = stats
    coordinator.data = {"power_consumption_hp": 1, "thermal_power_flow_sensor": 3}
    entities = {entity.entity_description.key: entity for entity in energy_statistics_entities(coordinator)}

    heating = entities["energy_cop_heating_total"]
    assert heating.native_value == 4.0
    assert heating.available is True
    assert heating.extra_state_attributes == {"electrical_kwh": 10.0, "thermal_kwh": 40.0}
    dhw = entities["energy_cop_dhw_total"]
    assert dhw.native_value == 2.0
    assert entities["energy_cop_heating_today"].native_value is None
    assert entities["energy_cop_dhw_month"].native_value is None
    plain = entities["energy_cop_total"]
    assert plain.extra_state_attributes == {}


def test_tariff_and_pv_helpers_reject_unparseable_states() -> None:
    stats = EnergyStatistics(
        SimpleNamespace(states=None), "entry", 30, price_source="sensor.price", pv_source="sensor.pv"
    )
    states = {
        "sensor.price": SimpleNamespace(state="not-a-number", attributes={"unit_of_measurement": "EUR/kWh"}),
        "sensor.pv": SimpleNamespace(state="garbage", attributes={"unit_of_measurement": "kW"}),
    }
    stats._hass = SimpleNamespace(states=SimpleNamespace(get=states.get))

    assert stats._current_price() is None
    assert stats._pv_power_kw() is None


def test_month_cost_and_month_co2_round_from_month_totals() -> None:
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30, price_per_kwh=0.4, co2_g_per_kwh=500)
    stats.month_electrical_kwh = 1.234
    stats.month_cost_eur = 0.4936

    assert stats.month_cost == 0.49
    assert stats.month_co2_kg == 0.62


def test_snapshot_integration_falls_back_to_current_power() -> None:
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30)
    start = datetime(2026, 1, 1, tzinfo=UTC)
    stats.process_snapshot(
        {"power_consumption_hp": 1.0, "thermal_power_flow_sensor": 0.0, "current_power": 4.0},
        now=start,
    )
    stats.process_snapshot(
        {"power_consumption_hp": 1.0, "thermal_power_flow_sensor": 0.0, "current_power": 4.0},
        now=start + timedelta(minutes=1),
    )

    assert stats.total_electrical_kwh == pytest.approx(1.0 / 60.0)
    assert stats.total_thermal_kwh == pytest.approx(4.0 / 60.0)
    assert stats.total_cop == 4.0

    coordinator = MagicMock()
    coordinator.config_entry.entry_id = "entry"
    coordinator.last_update_success = True
    coordinator.energy_statistics = stats
    coordinator.data = {"power_consumption_hp": 1.0, "current_power": 4.0}
    entities = energy_statistics_entities(coordinator)
    assert len(entities) == 38


def test_external_electric_power_source_overrides_idm_register() -> None:
    states = {
        "sensor.shelly_hp_power": SimpleNamespace(state="2000", attributes={"unit_of_measurement": "W"}),
    }
    hass = SimpleNamespace(states=SimpleNamespace(get=states.get))
    stats = EnergyStatistics(hass, "entry", 30, electric_power_source="sensor.shelly_hp_power")
    start = datetime(2026, 1, 1, tzinfo=UTC)
    stats.process_snapshot({"power_consumption_hp": 0.0, "thermal_power_flow_sensor": 8.0}, now=start)
    stats.process_snapshot(
        {"power_consumption_hp": 0.0, "thermal_power_flow_sensor": 8.0},
        now=start + timedelta(minutes=1),
    )

    assert stats.total_electrical_kwh == pytest.approx(2.0 / 60.0)
    assert stats.total_thermal_kwh == pytest.approx(8.0 / 60.0)
    assert stats.total_cop == 4.0


@pytest.mark.parametrize(("mode", "attribute"), [(1, "heating_cop_total"), (4, "dhw_cop_total")])
def test_navigator_17_thermal_power_feeds_the_per_mode_cop(mode: int, attribute: str) -> None:
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30)
    start = datetime(2026, 1, 1, tzinfo=UTC)
    sample = {"power_consumption_hp": 2.0, "thermal_power_total": 9.0, "hp_operating_mode": mode}
    stats.process_snapshot(sample, now=start)
    stats.process_snapshot(sample, now=start + timedelta(minutes=1))

    assert stats.total_cop == 4.5
    assert getattr(stats, attribute) == 4.5


def test_navigator_17_thermal_power_creates_the_energy_entities_and_stays_polled() -> None:
    """Issue #838: 1072 alone must be enough for entity creation and polling."""
    coordinator = MagicMock()
    coordinator.config_entry.entry_id = "entry"
    coordinator.energy_statistics = EnergyStatistics(SimpleNamespace(), "entry", 30)
    coordinator.data = {"power_consumption_hp": 0.0, "thermal_power_total": 0.0}

    keys = {entity.entity_description.key for entity in energy_statistics_entities(coordinator)}

    assert {"energy_cop_total", "energy_cop_heating_total", "energy_cop_dhw_total"} <= keys
    assert "thermal_power_total" in EnergyStatistics.required_registers

    coordinator.data = {"thermal_power_total": 9.0}
    assert energy_statistics_entities(coordinator) == []


# ---------------------------------------------------------------------------
# Day-by-day energy ledger behind the period figures
# ---------------------------------------------------------------------------


def _day_of(stats: EnergyStatistics, moment: datetime) -> date:
    """Local calendar day the ledger files an interval ending at ``moment`` under."""
    return stats.ledger.today(moment)


def test_interval_ledger_buckets_domain_standby_and_costs() -> None:
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30, min_period_energy_kwh=0.0)
    start = datetime(2026, 1, 1, 12, tzinfo=UTC)
    heating = {"power_consumption_hp": 1.0, "thermal_power_flow_sensor": 4.0, "hp_operating_mode": 1}
    dhw = {**heating, "hp_operating_mode": 4}
    off = {**heating, "hp_operating_mode": 0}
    stats.process_snapshot(heating, now=start)
    stats.process_snapshot(heating, now=start + timedelta(minutes=1))
    stats.process_snapshot(dhw, now=start + timedelta(minutes=2))
    stats.process_snapshot(dhw, now=start + timedelta(minutes=3))
    day = _day_of(stats, start)
    totals = stats.ledger.totals(day, day + timedelta(days=1))
    assert totals.electrical_kwh == pytest.approx(3.0 / 60.0)
    assert totals.heating_electrical_kwh == pytest.approx(1.0 / 60.0)
    assert totals.dhw_electrical_kwh == pytest.approx(1.0 / 60.0)
    assert totals.standby_electrical_kwh == 0.0
    assert totals.cost_eur == pytest.approx(3.0 / 60.0 * 0.3)
    assert totals.unpriced_kwh == 0.0

    stats.process_snapshot(heating, now=start + timedelta(minutes=4))
    stats.process_snapshot(off, now=start + timedelta(minutes=5))
    stats.process_snapshot(off, now=start + timedelta(minutes=6))
    stats.process_snapshot(off, now=start + timedelta(minutes=7))
    totals = stats.ledger.totals(day, day + timedelta(days=1))
    # Standby needs the raw mode Off at both ends: the intervals that end on
    # a mode switch carry no standby, the two full Off intervals do.
    assert totals.standby_electrical_kwh == pytest.approx(2.0 / 60.0)
    assert totals.electrical_kwh == pytest.approx(7.0 / 60.0)
    assert totals.heating_electrical_kwh == pytest.approx(1.0 / 60.0)
    assert stats.total_standby_electrical_kwh == pytest.approx(2.0 / 60.0)


def test_heater_counter_intervals_jumps_and_gaps() -> None:
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30, min_period_energy_kwh=0.0)
    start = datetime(2026, 1, 1, 12, tzinfo=UTC)
    plain = {"power_consumption_hp": 1.0, "thermal_power_flow_sensor": 4.0}
    stats.process_snapshot(plain, now=start)
    stats.process_snapshot(plain, now=start + timedelta(minutes=1))
    # Without the heater register no interval carries a heater reading.
    assert stats.heater_energy_supported is False

    day = _day_of(stats, start)
    stats.process_snapshot({**plain, "energy_electric_heater": 5.0}, now=start + timedelta(minutes=2))
    assert stats.heater_energy_supported is False  # the first reading only reconciles
    stats.process_snapshot({**plain, "energy_electric_heater": 5.4}, now=start + timedelta(minutes=3))
    assert stats.heater_energy_supported is True
    totals = stats.ledger.totals(day, day + timedelta(days=1))
    assert totals.heater_kwh == pytest.approx(0.4)
    assert totals.heater_hours == pytest.approx(1.0 / 60.0)

    # A 94.6 kWh jump within one interval is a counter artefact.
    stats.process_snapshot({**plain, "energy_electric_heater": 100.0}, now=start + timedelta(minutes=4))
    stats.process_snapshot({**plain, "energy_electric_heater": 100.2}, now=start + timedelta(minutes=5))
    # A counter that restarts at zero loses only the pre-reset interval.
    stats.process_snapshot({**plain, "energy_electric_heater": 0.0}, now=start + timedelta(minutes=6))
    stats.process_snapshot({**plain, "energy_electric_heater": 0.1}, now=start + timedelta(minutes=7))
    totals = stats.ledger.totals(day, day + timedelta(days=1))
    assert totals.heater_kwh == pytest.approx(0.4 + 0.2 + 0.1)
    assert totals.heater_hours == pytest.approx(3.0 / 60.0)

    # An unusable sample resets the last heater reading like every other field.
    stats.process_snapshot(
        {**plain, "power_consumption_hp": -1.0, "energy_electric_heater": 0.5}, now=start + timedelta(minutes=8)
    )
    stats.process_snapshot({**plain, "energy_electric_heater": 0.5}, now=start + timedelta(minutes=9))
    totals = stats.ledger.totals(day, day + timedelta(days=1))
    assert totals.heater_kwh == pytest.approx(0.4 + 0.2 + 0.1)

    # A communication gap longer than three poll intervals is not integrated.
    stats.process_snapshot({**plain, "energy_electric_heater": 0.9}, now=start + timedelta(minutes=14))
    stats.process_snapshot({**plain, "energy_electric_heater": 1.0}, now=start + timedelta(minutes=15))
    totals = stats.ledger.totals(day, day + timedelta(days=1))
    # Only the post-gap difference from the reconciled reading counts.
    assert totals.heater_kwh == pytest.approx(0.4 + 0.2 + 0.1 + 0.1)
    assert totals.heater_hours == pytest.approx(4.0 / 60.0)


def test_interval_carnot_prefers_the_heat_source_and_skips_standby() -> None:
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30, min_period_energy_kwh=0.0)
    start = datetime(2026, 1, 1, 12, tzinfo=UTC)
    sample = {
        "power_consumption_hp": 1.0,
        "thermal_power_flow_sensor": 4.0,
        "hp_flow_temp": 35.0,
        "heat_source_inlet_temp": 10.0,
        "outdoor_temp": 2.0,
    }
    # Thermal energy of one 60 s interval, and the ideal demand behind it.
    interval_thermal = 4.0 / 60.0
    brine_ideal = interval_thermal / ((35.0 + 273.15) / 25.0)
    outdoor_ideal = interval_thermal / ((35.0 + 273.15) / 33.0)
    stats.process_snapshot(sample, now=start)
    stats.process_snapshot(sample, now=start + timedelta(minutes=1))
    day = _day_of(stats, start)
    totals = stats.ledger.totals(day, day + timedelta(days=1))
    assert totals.carnot_ideal_kwh == pytest.approx(brine_ideal)

    # Without the brine inlet the outdoor temperature stands in; each
    # interval is judged by the temperatures at its end.
    without_source = {key: value for key, value in sample.items() if key != "heat_source_inlet_temp"}
    stats.process_snapshot(without_source, now=start + timedelta(minutes=2))
    stats.process_snapshot(without_source, now=start + timedelta(minutes=3))
    totals = stats.ledger.totals(day, day + timedelta(days=1))
    assert totals.carnot_ideal_kwh == pytest.approx(brine_ideal + 2.0 * outdoor_ideal)

    # Standby intervals and lifts below 2 K carry no ideal demand. The
    # interval ending on the first Off sample is not standby (the preceding
    # sample carried no mode value), so it still records brine ideal demand.
    off = {**sample, "hp_operating_mode": 0}
    stats.process_snapshot(off, now=start + timedelta(minutes=4))
    stats.process_snapshot(off, now=start + timedelta(minutes=5))
    small_lift = {**sample, "hp_flow_temp": 11.5}
    stats.process_snapshot(small_lift, now=start + timedelta(minutes=6))
    stats.process_snapshot(small_lift, now=start + timedelta(minutes=7))
    # An implausible outdoor reading is ignored but the brine source remains.
    implausible = {**sample, "outdoor_temp": 60.0}
    stats.process_snapshot(implausible, now=start + timedelta(minutes=8))
    stats.process_snapshot(implausible, now=start + timedelta(minutes=9))
    totals = stats.ledger.totals(day, day + timedelta(days=1))
    assert totals.carnot_ideal_kwh == pytest.approx(4.0 * brine_ideal + 2.0 * outdoor_ideal)


def test_ledger_files_intervals_after_a_day_rollover() -> None:
    """The interval straddles local midnight in every time zone."""
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30, min_period_energy_kwh=0.0)
    midnight = dt_util.now().replace(hour=0, minute=0, second=0, microsecond=0)
    start = midnight - timedelta(minutes=1)
    end = midnight + timedelta(minutes=1)
    sample = {"power_consumption_hp": 2.0, "thermal_power_flow_sensor": 6.0}
    stats.process_snapshot(sample, now=start)
    stats.process_snapshot(sample, now=end)
    start_day = _day_of(stats, start)
    end_day = _day_of(stats, end)
    assert start_day != end_day
    everything = stats.ledger.totals(start_day, end_day + timedelta(days=1))
    assert everything.electrical_kwh == pytest.approx(4.0 / 60.0)
    # The interval is assigned whole to the local day of its end.
    assert stats.ledger.totals(end_day, end_day + timedelta(days=1)).electrical_kwh == pytest.approx(4.0 / 60.0)
    assert stats.ledger.totals(start_day, start_day + timedelta(days=1)).electrical_kwh == 0.0


async def test_standby_total_persists_and_restores() -> None:
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30, min_period_energy_kwh=0.0)
    start = datetime(2026, 1, 1, 12, tzinfo=UTC)
    off = {"power_consumption_hp": 0.05, "thermal_power_flow_sensor": 0.0, "hp_operating_mode": 0}
    stats.process_snapshot(off, now=start)
    stats.process_snapshot(off, now=start + timedelta(minutes=1))
    assert stats.total_standby_electrical_kwh == pytest.approx(0.05 / 60.0)
    assert stats.standby_kwh_total == pytest.approx(0.05 / 60.0)
    await stats.async_save()
    assert stats._store.data["total_standby_electrical_kwh"] == pytest.approx(0.05 / 60.0)

    restored = EnergyStatistics(SimpleNamespace(), "entry", 30)
    restored._store.data = stats._store.data
    await restored.async_load()
    assert restored.total_standby_electrical_kwh == pytest.approx(0.05 / 60.0)

    # Older stores without the key start the accumulator at zero.
    legacy = EnergyStatistics(SimpleNamespace(), "entry", 30)
    legacy._store.data = {"total_electrical_kwh": 5.0}
    await legacy.async_load()
    assert legacy.total_standby_electrical_kwh == 0.0


def test_mwh_tariff_units_are_priced_and_unusable_sensors_stay_unpriced() -> None:
    price = SimpleNamespace(state="80", attributes={"unit_of_measurement": "EUR/MWh"})
    hass = SimpleNamespace(states=SimpleNamespace(get=lambda _: price))
    stats = EnergyStatistics(hass, "entry", 30, price_source="sensor.tariff", min_period_energy_kwh=0.0)
    assert stats._current_price() == pytest.approx(0.08)
    price.attributes["unit_of_measurement"] = "€/MWh"
    assert stats._current_price() == pytest.approx(0.08)

    start = datetime(2026, 1, 1, 12, tzinfo=UTC)
    sample = {"power_consumption_hp": 1.0, "thermal_power_flow_sensor": 4.0}
    stats.process_snapshot(sample, now=start)
    stats.process_snapshot(sample, now=start + timedelta(minutes=1))
    # 1/60 kWh at 0.08 €/kWh
    assert stats.total_cost_eur == pytest.approx(0.08 / 60.0)

    price.state = "unavailable"
    stats.process_snapshot(sample, now=start + timedelta(minutes=2))
    assert stats.unpriced_energy_kwh == pytest.approx(1.0 / 60.0)
    day = _day_of(stats, start)
    totals = stats.ledger.totals(day, day + timedelta(days=1))
    assert totals.cost_eur == pytest.approx(0.08 / 60.0)
    assert totals.unpriced_kwh == pytest.approx(1.0 / 60.0)


def test_min_period_energy_guard_applies_to_period_cops_not_totals(monkeypatch: pytest.MonkeyPatch) -> None:
    """Recorded under today, so the day sits inside today's month and season."""
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30)  # default minimum: 0.5 kWh
    start = dt_util.now().replace(hour=12, minute=0, second=0, microsecond=0)
    _pin_ledger_clock(monkeypatch, start + timedelta(minutes=2))
    sample = {"power_consumption_hp": 2.0, "thermal_power_flow_sensor": 6.0, "hp_operating_mode": 1}
    stats.process_snapshot(sample, now=start)
    stats.process_snapshot(sample, now=start + timedelta(minutes=1))
    # 1/30 kWh of electricity is below the default minimum.
    assert stats.today_cop is None
    assert stats.month_cop is None
    assert stats.heating_cop_today is None
    assert stats.season_cop is None
    # The lifetime totals keep the old rule.
    assert stats.total_cop == 3.0
    assert stats.heating_cop_total == 3.0

    stats.min_period_energy_kwh = 0.0
    assert stats.today_cop == 3.0
    assert stats.month_cop == 3.0
    assert stats.heating_cop_today == 3.0
    assert stats.season_cop == 3.0


def test_period_properties_without_history() -> None:
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30)
    assert stats.yesterday_cop is None
    assert stats.heating_cop_yesterday is None
    assert stats.dhw_cop_yesterday is None
    assert stats.season_cop is None
    assert stats.heating_cop_season is None
    assert stats.dhw_cop_season is None
    assert stats.previous_season_cop is None
    assert stats.previous_heating_cop is None
    assert stats.previous_dhw_cop is None
    assert stats.standby_kwh_total == 0.0
    assert stats.standby_kwh_week == 0.0
    assert stats.standby_hours_week == 0.0
    assert stats.standby_power_week_w is None
    assert stats.heater_share_month_percent is None
    assert stats.heater_share_season_percent is None
    assert stats.season_cost_eur is None
    assert stats.season_unpriced_kwh == 0.0
    assert stats.heat_cost_month_per_kwh is None
    assert stats.heat_cost_season_per_kwh is None
    assert stats.yesterday_totals.days == 0
    assert stats.season_totals.days == 0
    assert stats.heater_energy_supported is False
    assert stats.season_start == stats.ledger.season_start()


def test_period_properties_with_history(monkeypatch: pytest.MonkeyPatch) -> None:
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30, price_per_kwh=0.30)
    _pin_ledger_clock(monkeypatch, dt_util.now())
    today = stats.ledger.today()
    yesterday = today - timedelta(days=1)
    stats.ledger._days = {
        # The rolling week counts complete days before today, so the standby
        # day sits on yesterday.
        yesterday: DayRecord(
            electrical_kwh=10.0,
            thermal_kwh=40.0,
            standby_electrical_kwh=1.0,
            standby_hours=24.0,
            hours=24.0,
        ),
        today: DayRecord(
            electrical_kwh=5.0,
            thermal_kwh=20.0,
            heating_electrical_kwh=3.0,
            heating_thermal_kwh=15.0,
            dhw_electrical_kwh=2.0,
            dhw_thermal_kwh=5.0,
            heater_kwh=2.0,
            heater_hours=4.0,
            cost_eur=1.5,
            unpriced_kwh=0.0,
            hours=24.0,
        ),
    }
    assert stats.yesterday_cop == 4.0
    assert stats.yesterday_totals.electrical_kwh == pytest.approx(10.0)
    assert stats.heating_cop_yesterday is None
    assert stats.dhw_cop_yesterday is None

    season = stats.season_totals
    # Yesterday sits outside the season when today is its first day, and
    # outside the calendar month when today is the first of the month.
    in_season_yesterday = yesterday >= stats.ledger.season_start()
    in_month_yesterday = yesterday >= today.replace(day=1)
    season_electrical = 15.0 if in_season_yesterday else 5.0
    season_thermal = 60.0 if in_season_yesterday else 20.0
    month_electrical = 15.0 if in_month_yesterday else 5.0
    month_thermal = 60.0 if in_month_yesterday else 20.0
    assert season.electrical_kwh == pytest.approx(season_electrical)
    assert stats.season_cop == pytest.approx(round(season_thermal / season_electrical, 2))
    assert stats.heating_cop_season == 5.0
    assert stats.dhw_cop_season == 2.5
    assert stats.standby_kwh_week == pytest.approx(1.0)
    assert stats.standby_hours_week == pytest.approx(24.0)
    assert stats.standby_power_week_w == pytest.approx(round(1.0 / 24.0 * 1000.0, 1))
    assert stats.heater_share_month_percent == pytest.approx(round(2.0 / month_electrical * 100.0, 1))
    assert stats.heater_share_season_percent == pytest.approx(round(2.0 / season_electrical * 100.0, 1))
    assert stats.season_cost_eur == pytest.approx(1.5)
    assert stats.season_unpriced_kwh == 0.0
    assert stats.heat_cost_month_per_kwh == pytest.approx(round(1.5 / month_thermal, 3))
    assert stats.heat_cost_season_per_kwh == pytest.approx(round(1.5 / season_thermal, 3))
    assert stats.season_start == stats.ledger.season_start()

    # A day inside the completed season before this one.
    previous_day = stats.ledger.season_start() - timedelta(days=1)
    stats.ledger._days[previous_day] = DayRecord(electrical_kwh=8.0, thermal_kwh=32.0, hours=24.0)
    assert stats.previous_season_cop == 4.0
    assert stats.previous_heating_cop is None
    assert stats.previous_dhw_cop is None


# ---------------------------------------------------------------------------
# Seasonal figures: Carnot factor, degree days, reference heater
# ---------------------------------------------------------------------------


def test_seasonal_carnot_and_degree_day_properties_without_history() -> None:
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30)
    assert stats.carnot_factor_season is None
    assert stats.previous_season_carnot_factor is None
    assert stats.degree_days_season.degree_days is None
    assert stats.degree_days_season.counted_days == 0
    assert stats.degree_days_season.heat_kwh == 0.0
    assert stats.previous_season_degree_days.degree_days is None
    assert stats.reference_heater is None
    assert stats.reference_heater_cost_season is None
    assert stats.reference_heater_savings_season is None
    assert stats.reference_heater_co2_savings_kg is None
    assert stats.reference_heater_details is None


def test_seasonal_carnot_and_degree_day_properties_with_history() -> None:
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30, min_period_energy_kwh=0.0)
    today = stats.ledger.today()
    season_day = today
    previous_day = stats.ledger.season_start() - timedelta(days=1)
    stats.ledger._days = {
        season_day: DayRecord(
            electrical_kwh=10.0,
            thermal_kwh=40.0,
            heating_thermal_kwh=15.0,
            hours=24.0,
            # Ideal demand 3 kWh of the 10 kWh used -> factor 30 %.
            carnot_ideal_kwh=3.0,
            carnot_electrical_kwh=10.0,
            carnot_thermal_kwh=40.0,
            # Outdoor mean 0 °C over 18 observed hours -> 20 degree days.
            outdoor_hours=18.0,
            outdoor_temp_hours=0.0,
        ),
        previous_day: DayRecord(
            electrical_kwh=5.0,
            thermal_kwh=20.0,
            hours=24.0,
            carnot_ideal_kwh=1.0,
            carnot_electrical_kwh=5.0,
            carnot_thermal_kwh=20.0,
            outdoor_hours=24.0,
            outdoor_temp_hours=10.0 * 24.0,
        ),
    }
    assert stats.carnot_factor_season == 30.0
    assert stats.previous_season_carnot_factor == 20.0
    degree_days = stats.degree_days_season
    assert degree_days.degree_days == pytest.approx(20.0)
    assert degree_days.counted_days == 1
    assert degree_days.heat_kwh == pytest.approx(15.0)
    assert degree_days.heat_per_degree_day == pytest.approx(0.75)
    previous_degree_days = stats.previous_season_degree_days
    # A 10 °C mean is below the 15 °C heating limit: 10 degree days.
    assert previous_degree_days.degree_days == pytest.approx(10.0)
    assert previous_degree_days.counted_days == 1
    # The previous season's heating heat stays at zero, so no specific heat.
    assert previous_degree_days.heat_per_degree_day is None


def _statistics_with_season_days() -> EnergyStatistics:
    """Statistics with one season day at 0 °C and one previous-season day at 17 °C outdoor mean."""
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30, min_period_energy_kwh=0.0)
    today = stats.ledger.today()
    previous_day = stats.ledger.season_start() - timedelta(days=1)
    stats.ledger._days = {
        today: DayRecord(hours=24.0, outdoor_hours=18.0, heating_thermal_kwh=15.0),
        previous_day: DayRecord(hours=24.0, outdoor_hours=24.0, outdoor_temp_hours=17.0 * 24.0),
    }
    return stats


def test_plant_degree_days_need_a_usable_building_heating_limit() -> None:
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30)
    assert stats.heating_limit_c is None
    assert stats.heating_limit_source == "standard_vdi_3807"
    assert stats.plant_degree_days_season is None
    assert stats.previous_plant_degree_days_season is None

    # A fitted limit inside the building model's plausible range is used.
    stats.heating_limit_provider = lambda: 18.0
    assert stats.heating_limit_c == 18.0
    assert stats.heating_limit_source == "building_model"
    # A limit outside the plausible range falls back to the standard figure.
    stats.heating_limit_provider = lambda: 45.0
    assert stats.heating_limit_c is None
    assert stats.heating_limit_source == "standard_vdi_3807"
    stats.heating_limit_provider = lambda: None
    assert stats.heating_limit_c is None


def test_plant_degree_days_recompute_the_same_days_with_the_building_limit() -> None:
    stats = _statistics_with_season_days()
    stats.heating_limit_provider = lambda: 18.0

    # The standard figure stays untouched: 20 K·d today; the mild day lies above
    # the 15 °C standard heating limit and counts 0 K·d.
    assert stats.degree_days_season.degree_days == pytest.approx(20.0)
    assert stats.previous_season_degree_days.degree_days == pytest.approx(0.0)
    # With the building's limit of 18 °C the mild day counts half from 16 °C: 1.5 K·d.
    plant = stats.plant_degree_days_season
    previous_plant = stats.previous_plant_degree_days_season
    assert plant is not None and previous_plant is not None
    assert plant.degree_days == pytest.approx(20.0)
    assert previous_plant.degree_days == pytest.approx(1.5)
    assert plant.heat_per_degree_day == pytest.approx(0.75)


def test_reference_heater_properties_with_a_valid_gas_config() -> None:
    stats = EnergyStatistics(
        SimpleNamespace(),
        "entry",
        30,
        price_per_kwh=0.30,
        co2_g_per_kwh=350.0,
        reference_heater=ReferenceHeaterConfig(fuel="gas", price=0.08, efficiency_percent=80),
    )
    today = stats.ledger.today()
    stats.ledger._days = {
        today: DayRecord(
            electrical_kwh=40.0,
            thermal_kwh=100.0,
            cost_eur=8.0,
            hours=24.0,
        ),
    }
    # 100 kWh heat at 80 % efficiency: 125 kWh fuel, 10.00 EUR, 25.25 kg CO2.
    assert stats.reference_heater_cost_season == pytest.approx(10.0)
    assert stats.reference_heater_savings_season == pytest.approx(2.0)
    assert stats.reference_heater_co2_savings_kg == pytest.approx(25.25 - 14.0)
    assert stats.reference_heater_details == {
        "fuel": "gas",
        "fuel_price": 0.08,
        "fuel_price_unit": "€/kWh",
        "efficiency_percent": 80.0,
        "heat_input_kwh": 125.0,
        "reference_co2_kg": 25.25,
        "estimate": True,
    }


def test_reference_heater_properties_price_oil_per_litre() -> None:
    stats = EnergyStatistics(
        SimpleNamespace(),
        "entry",
        30,
        reference_heater=ReferenceHeaterConfig(fuel="oil", price=1.10, efficiency_percent=100),
    )
    today = stats.ledger.today()
    stats.ledger._days = {today: DayRecord(electrical_kwh=40.0, thermal_kwh=106.0, cost_eur=8.0, hours=24.0)}
    estimate = stats.reference_heater_cost_season
    assert estimate is not None
    assert estimate == pytest.approx(106.0 / 10.6 * 1.10)
    details = stats.reference_heater_details
    assert details is not None
    assert details["fuel_price_unit"] == "€/l"


def test_reference_heater_savings_needs_a_reliable_season_cost() -> None:
    stats = EnergyStatistics(
        SimpleNamespace(),
        "entry",
        30,
        reference_heater=ReferenceHeaterConfig(fuel="gas", price=0.10, efficiency_percent=100),
    )
    today = stats.ledger.today()
    stats.ledger._days = {
        today: DayRecord(
            electrical_kwh=40.0,
            thermal_kwh=100.0,
            cost_eur=10.0,
            # 10 kWh of 40 unpriced: the season cost is not reliable.
            unpriced_kwh=5.0,
            hours=24.0,
        ),
    }
    assert stats.season_cost_eur is None
    # The estimate itself and its CO2 comparison stay available.
    assert stats.reference_heater_cost_season == pytest.approx(10.0)
    assert stats.reference_heater_co2_savings_kg is not None
    assert stats.reference_heater_savings_season is None


def test_reference_heater_properties_without_a_valid_config() -> None:
    stats = EnergyStatistics(
        SimpleNamespace(),
        "entry",
        30,
        reference_heater=ReferenceHeaterConfig(fuel="wood", price=0.10, efficiency_percent=90),
    )
    today = stats.ledger.today()
    stats.ledger._days = {today: DayRecord(electrical_kwh=40.0, thermal_kwh=100.0, hours=24.0)}
    assert stats.reference_heater_cost_season is None
    assert stats.reference_heater_savings_season is None
    assert stats.reference_heater_co2_savings_kg is None
    assert stats.reference_heater_details is None

    # No season heat: the estimate stays None even with a valid config.
    stats_valid = EnergyStatistics(
        SimpleNamespace(),
        "entry",
        30,
        reference_heater=ReferenceHeaterConfig(fuel="gas", price=0.10, efficiency_percent=90),
    )
    assert stats_valid.reference_heater_cost_season is None
    assert stats_valid.reference_heater_details is None


# ---------------------------------------------------------------------------
# Entities for the period figures, standby electricity and the heater share
# ---------------------------------------------------------------------------


def _entity_coordinator(stats: EnergyStatistics, *, heater_in_data: bool = True) -> MagicMock:
    coordinator = MagicMock()
    coordinator.config_entry.entry_id = "entry"
    coordinator.last_update_success = True
    coordinator.energy_statistics = stats
    data = {"power_consumption_hp": 1, "thermal_power_flow_sensor": 3}
    if heater_in_data:
        data["energy_electric_heater"] = 5.0
    coordinator.data = data
    return coordinator


def _pin_ledger_clock(monkeypatch: pytest.MonkeyPatch, moment: datetime) -> None:
    """Freeze the ledger's wall clock so a test cannot straddle a real day boundary."""
    monkeypatch.setattr(ledger_module, "_utcnow", lambda: moment)


def _entity_map(stats: EnergyStatistics, *, heater_in_data: bool = True) -> dict:
    return {
        entity.entity_description.key: entity
        for entity in energy_statistics_entities(_entity_coordinator(stats, heater_in_data=heater_in_data))
    }


def test_period_entities_gate_the_heater_share_and_pin_their_count() -> None:
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30, min_period_energy_kwh=0.0)
    # A plant whose snapshot does not carry the heater counter gets 38
    # sensors (35 plus the three ungated seasonal figures); the share pair is
    # not offered at all.
    assert len(energy_statistics_entities(_entity_coordinator(stats, heater_in_data=False))) == 38
    keys = set(_entity_map(stats, heater_in_data=False))
    assert "energy_heater_share_month" not in keys
    assert "energy_heater_share_season" not in keys

    # A plant that meters the heater gets both sensors immediately at setup —
    # long before any integrated interval could carry a heater difference.
    # The time before the first difference is covered by `available`, not by
    # a missing entity.
    assert len(_entity_map(stats)) == 40
    month = _entity_map(stats)["energy_heater_share_month"]
    assert month.native_value is None
    assert month.available is False


def test_bridge_sensor_publishes_the_split_and_computes_once_per_day(monkeypatch: pytest.MonkeyPatch) -> None:
    # Before two weeks of day records the sensor is unavailable.
    assert (
        _entity_map(EnergyStatistics(SimpleNamespace(), "entry", 30, min_period_energy_kwh=0.0))[
            "energy_bridge_week"
        ].available
        is False
    )

    stats = EnergyStatistics(SimpleNamespace(), "entry", 30, min_period_energy_kwh=0.0)
    today = stats.ledger.today()
    for offset in range(1, 15):
        colder = offset <= 7
        stats.ledger._days[today - timedelta(days=offset)] = DayRecord(
            hours=24.0,
            electrical_kwh=4.0 if colder else 3.0,
            outdoor_hours=24.0,
            outdoor_temp_hours=0.0 if colder else 240.0,
        )

    bridge = _entity_map(stats)["energy_bridge_week"]
    assert bridge.entity_description.native_unit_of_measurement == "kWh"
    assert bridge.entity_description.state_class == "measurement"
    assert bridge.native_value == 7.0
    assert bridge.available is True
    assert bridge.extra_state_attributes == {
        "weather_kwh": None,
        "hot_water_kwh": None,
        "efficiency_kwh": 0.0,
        "other_kwh": 7.0,
        "recent_electrical_kwh": 28.0,
        "previous_electrical_kwh": 21.0,
        "degree_days_recent": 140.0,
        "degree_days_previous": 70.0,
        "analysis": True,
    }

    # The trend is memoized on the ledger until midnight like every other trend figure.
    calls = []
    original = module.energy_bridge

    def _counting_bridge(*args: object, **kwargs: object) -> object:
        calls.append(args)
        return original(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(module, "energy_bridge", _counting_bridge)
    assert stats.bridge_week is stats.bridge_week
    assert calls == []


def test_heater_share_sensor_is_unavailable_before_any_heater_reading() -> None:
    # The plant's data carries the heater register, but no interval has
    # carried a usable counter difference yet.
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30, min_period_energy_kwh=0.0)
    share = _entity_map(stats)["energy_heater_share_month"]
    assert share.native_value is None
    assert share.available is False


def test_heater_share_sensor_publishes_share_unit_and_period_energies(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30, min_period_energy_kwh=0.0)
    start = datetime.now(UTC)
    # The samples reach three minutes ahead of the start. Right before
    # midnight their intervals would land on a day the ledger's "today" does
    # not contain yet, so the clock reads after the last sample.
    _pin_ledger_clock(monkeypatch, start + timedelta(minutes=4))
    plain = {"power_consumption_hp": 2.0, "thermal_power_flow_sensor": 4.0}
    stats.process_snapshot(plain, now=start)
    stats.process_snapshot({**plain, "energy_electric_heater": 0.0}, now=start + timedelta(minutes=1))
    stats.process_snapshot({**plain, "energy_electric_heater": 0.005}, now=start + timedelta(minutes=2))
    stats.process_snapshot({**plain, "energy_electric_heater": 0.010}, now=start + timedelta(minutes=3))

    month = _entity_map(stats)["energy_heater_share_month"]
    season = _entity_map(stats)["energy_heater_share_season"]
    for sensor in (month, season):
        assert sensor.entity_description.native_unit_of_measurement == "%"
        assert sensor.entity_description.device_class is None
        assert sensor.entity_description.state_class == "measurement"
        assert sensor.available is True
    # 0.01 kWh heater energy of 0.1 kWh electricity.
    assert month.native_value == pytest.approx(10.0)
    assert season.native_value == pytest.approx(10.0)
    assert month.extra_state_attributes == {
        "heater_kwh": pytest.approx(0.01),
        "electrical_kwh": pytest.approx(0.1),
    }


def test_cop_season_entity_publishes_figures_and_season_attributes(monkeypatch: pytest.MonkeyPatch) -> None:
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30, min_period_energy_kwh=0.0)
    _pin_ledger_clock(monkeypatch, dt_util.now())
    today = stats.ledger.today()
    stats.ledger._days = {
        today: DayRecord(
            electrical_kwh=5.0,
            thermal_kwh=20.0,
            heating_electrical_kwh=3.0,
            heating_thermal_kwh=15.0,
            hours=24.0,
        )
    }
    season = _entity_map(stats)["energy_cop_season"]
    assert season.native_value == 4.0
    assert season.available is True
    assert season.entity_description.native_unit_of_measurement is None
    assert season.entity_description.device_class is None
    assert season.entity_description.state_class == "measurement"
    assert season.extra_state_attributes == {
        "electrical_kwh": pytest.approx(5.0),
        "thermal_kwh": pytest.approx(20.0),
        "days_recorded": 1,
        "season_start": stats.season_start.isoformat(),
        "previous_season_cop": None,
    }

    heating = _entity_map(stats)["energy_cop_heating_season"]
    assert heating.native_value == 5.0
    assert heating.extra_state_attributes == {
        "electrical_kwh": pytest.approx(3.0),
        "thermal_kwh": pytest.approx(15.0),
        "previous_season_cop": None,
    }


def test_standby_entities_publish_total_power_and_week_figures(monkeypatch: pytest.MonkeyPatch) -> None:
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30, min_period_energy_kwh=0.0)
    stats.total_standby_electrical_kwh = 12.34
    _pin_ledger_clock(monkeypatch, dt_util.now())
    yesterday = stats.ledger.today() - timedelta(days=1)
    stats.ledger._days = {
        yesterday: DayRecord(
            electrical_kwh=1.44,
            standby_electrical_kwh=1.44,
            standby_hours=24.0,
            hours=24.0,
        )
    }
    entities = _entity_map(stats)

    total = entities["energy_electrical_standby_total"]
    assert total.native_value == pytest.approx(12.34)
    assert total.entity_description.native_unit_of_measurement == "kWh"
    assert total.entity_description.device_class == "energy"
    assert total.entity_description.state_class == "total_increasing"
    assert total.extra_state_attributes == {"week_kwh": pytest.approx(1.44), "week_power_w": 60.0}

    power = entities["energy_standby_power_week"]
    assert power.native_value == 60.0
    assert power.entity_description.native_unit_of_measurement == "W"
    assert power.entity_description.device_class == "power"
    assert power.entity_description.state_class == "measurement"
    assert power.extra_state_attributes == {"standby_kwh": pytest.approx(1.44), "standby_hours": pytest.approx(24.0)}


def test_cost_season_sensor_publishes_the_unpriced_share(monkeypatch: pytest.MonkeyPatch) -> None:
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30, price_per_kwh=0.30, min_period_energy_kwh=0.0)
    _pin_ledger_clock(monkeypatch, dt_util.now())
    today = stats.ledger.today()
    stats.ledger._days = {
        today: DayRecord(
            electrical_kwh=10.0,
            thermal_kwh=40.0,
            cost_eur=3.0,
            unpriced_kwh=0.25,
            hours=24.0,
        )
    }
    season = _entity_map(stats)["energy_cost_season"]
    assert season.native_value == pytest.approx(3.0)
    assert season.extra_state_attributes == {"unpriced_kwh": pytest.approx(0.25)}

    # Without a season there is no attribute at all (None → no attributes).
    empty = EnergyStatistics(SimpleNamespace(), "entry", 30)
    assert not _entity_map(empty)["energy_cost_season"].extra_state_attributes


# ---------------------------------------------------------------------------
# Entities for the seasonal figures and the reference heater
# ---------------------------------------------------------------------------


def test_seasonal_entities_publish_carnot_and_degree_day_figures(monkeypatch: pytest.MonkeyPatch) -> None:
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30, min_period_energy_kwh=0.0)
    _pin_ledger_clock(monkeypatch, dt_util.now())
    today = stats.ledger.today()
    stats.ledger._days = {
        today: DayRecord(
            electrical_kwh=10.0,
            thermal_kwh=40.0,
            heating_thermal_kwh=15.0,
            hours=24.0,
            carnot_ideal_kwh=3.0,
            carnot_electrical_kwh=10.0,
            carnot_thermal_kwh=40.0,
            outdoor_hours=18.0,
            outdoor_temp_hours=0.0,
        ),
    }
    entities = _entity_map(stats)

    carnot = entities["energy_carnot_factor_season"]
    assert carnot.native_value == 30.0
    assert carnot.available is True
    assert carnot.entity_description.native_unit_of_measurement == "%"
    assert carnot.entity_description.device_class is None
    assert carnot.entity_description.state_class == "measurement"
    assert carnot.extra_state_attributes == {
        "previous_season_percent": None,
        "thermal_kwh": pytest.approx(40.0),
        "electrical_kwh": pytest.approx(10.0),
        "days_recorded": 1,
        "season_start": stats.season_start.isoformat(),
    }

    degree_days = entities["energy_degree_days_season"]
    assert degree_days.native_value == pytest.approx(20.0)
    assert degree_days.entity_description.native_unit_of_measurement == "K·d"
    assert degree_days.entity_description.device_class is None
    assert degree_days.entity_description.state_class is None
    assert degree_days.extra_state_attributes == {
        "previous_season": None,
        "counted_days": 1,
        "excluded_days": 0,
        "season_start": stats.season_start.isoformat(),
        "heating_limit_source": "standard_vdi_3807",
        "heating_limit_c": None,
        "plant_degree_days": None,
    }

    heat_per_degree_day = entities["energy_heat_per_degree_day_season"]
    assert heat_per_degree_day.native_value == pytest.approx(0.75)
    assert heat_per_degree_day.entity_description.native_unit_of_measurement == "kWh/K·d"
    assert heat_per_degree_day.entity_description.state_class is None
    assert heat_per_degree_day.extra_state_attributes == {
        "previous_season": None,
        "heat_kwh": pytest.approx(15.0),
        "season_start": stats.season_start.isoformat(),
        "heating_limit_source": "standard_vdi_3807",
        "heating_limit_c": None,
        "plant_heat_per_degree_day": None,
    }

    # With a building heating limit the plant-specific figures join as attributes.
    stats.heating_limit_provider = lambda: 18.0
    entities = _entity_map(stats)
    attributes = entities["energy_degree_days_season"].extra_state_attributes
    assert attributes["heating_limit_source"] == "building_model"
    assert attributes["heating_limit_c"] == 18.0
    assert attributes["plant_degree_days"] == pytest.approx(20.0)
    assert entities["energy_heat_per_degree_day_season"].extra_state_attributes["plant_heat_per_degree_day"] == (
        pytest.approx(0.75)
    )

    # Without any history the values are unpublished and the sensors unavailable.
    empty = EnergyStatistics(SimpleNamespace(), "entry", 30)
    for key in ("energy_degree_days_season", "energy_heat_per_degree_day_season", "energy_carnot_factor_season"):
        sensor = _entity_map(empty)[key]
        assert sensor.native_value is None
        assert sensor.available is False


def test_reference_heater_entities_gate_on_a_valid_config_and_pin_their_count(monkeypatch: pytest.MonkeyPatch) -> None:
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30, min_period_energy_kwh=0.0)
    # Frozen: the entity reads "today" again when the season is summed.
    _pin_ledger_clock(monkeypatch, dt_util.now())
    today = stats.ledger.today()
    stats.ledger._days = {today: DayRecord(electrical_kwh=40.0, thermal_kwh=100.0, cost_eur=8.0, hours=24.0)}
    # No configuration or an invalid fuel: both entities are not offered (37
    # sensors of the metered-plant set plus the three ungated seasonal figures).
    assert len(energy_statistics_entities(_entity_coordinator(stats))) == 40
    assert "energy_reference_heater_cost_season" not in _entity_map(stats)
    assert "energy_reference_heater_savings_season" not in _entity_map(stats)

    # An invalid fuel is still not offered.
    stats.reference_heater = ReferenceHeaterConfig(fuel="wood", price=0.1, efficiency_percent=90)
    assert len(energy_statistics_entities(_entity_coordinator(stats))) == 40

    stats.reference_heater = ReferenceHeaterConfig(fuel="gas", price=0.08, efficiency_percent=80)
    entities = _entity_map(stats)
    assert len(entities) == 42

    cost = entities["energy_reference_heater_cost_season"]
    assert cost.native_value == pytest.approx(10.0)
    assert cost.available is True
    assert cost.entity_description.native_unit_of_measurement == "€"
    assert cost.entity_description.device_class is None
    assert cost.extra_state_attributes["reference_heater_details"]["fuel"] == "gas"
    assert cost.extra_state_attributes["reference_heater_details"]["estimate"] is True

    savings = entities["energy_reference_heater_savings_season"]
    assert savings.native_value == pytest.approx(2.0)
    assert savings.entity_description.native_unit_of_measurement == "€"
    attributes = savings.extra_state_attributes
    assert attributes["co2_savings_kg"] == pytest.approx(11.25)
    assert attributes["reference_heater_details"]["estimate"] is True

    # No season heat: the entities exist but stay unpublished.
    stats.ledger._days = {}
    for key in ("energy_reference_heater_cost_season", "energy_reference_heater_savings_season"):
        sensor = _entity_map(stats)[key]
        assert sensor.native_value is None
        assert sensor.available is False


def test_heat_cost_entities_publish_their_period_energies(monkeypatch: pytest.MonkeyPatch) -> None:
    """The heat-cost sensors carry the month/season energies behind their figure."""
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30, price_per_kwh=0.30, min_period_energy_kwh=0.0)
    _pin_ledger_clock(monkeypatch, dt_util.now())
    today = stats.ledger.today()
    stats.ledger._days = {
        today: DayRecord(electrical_kwh=10.0, thermal_kwh=40.0, cost_eur=1.2, hours=24.0),
    }
    entities = _entity_map(stats)

    expected = {"cost_eur": 1.2, "thermal_kwh": 40.0}
    month = entities["energy_heat_cost_month"]
    season = entities["energy_heat_cost_season"]
    assert month.extra_state_attributes == expected
    assert season.extra_state_attributes == expected
    assert month.native_value == pytest.approx(0.03)
    assert season.native_value == pytest.approx(0.03)
    assert month.entity_description.native_unit_of_measurement == "€/kWh"
    assert month.available is True


def test_interval_carnot_cop_rejects_implausible_temperatures() -> None:
    """Flow or source readings outside the plausible band yield no ideal COP."""
    plausible = EnergyStatistics._interval_carnot_cop({"hp_flow_temp": 35.0, "heat_source_inlet_temp": 10.0}, 5.0)
    assert plausible is not None and plausible > 1.0
    # A flow temperature outside -100..200 °C is a sentinel or a sensor fault.
    assert EnergyStatistics._interval_carnot_cop({"hp_flow_temp": 327.0, "heat_source_inlet_temp": 10.0}, 5.0) is None
    assert EnergyStatistics._interval_carnot_cop({"hp_flow_temp": -327.0, "heat_source_inlet_temp": 10.0}, 5.0) is None
    # A non-finite source reading with no outdoor fallback leaves the interval without a COP.
    nan_source = EnergyStatistics._interval_carnot_cop(
        {"hp_flow_temp": 35.0, "heat_source_inlet_temp": float("nan")}, None
    )
    assert nan_source is None


def test_paired_controller_heat():
    stats = EnergyStatistics(SimpleNamespace(), "entry", 30)
    start = datetime(2026, 1, 1, tzinfo=UTC)

    def sample(seconds, heat, web, age=0):
        now = start + timedelta(seconds=seconds)
        data = {
            "power_consumption_hp": 2,
            "thermal_power_flow_sensor": 6,
            "energy_heating": heat,
            "energy_defrost": 2,
            "hp_operating_mode": module.HeatPumpStatus.HEATING,
        }
        stats.process_snapshot(data, now=now)
        stats.observe_heat(data, web, now - timedelta(seconds=age))
        return stats.heat_comparison

    assert not sample(0, 100, 120)["interval"]
    assert not sample(30, 100.05, 120, 30)["interval"]
    info = sample(60, 100.1, 120.12)
    assert info["interval"]["web_vs_modbus_pct"] == 20
    assert info["interval"]["analytics_cop"] == 3
    assert info["interval"]["heating_cop"] == 3
    assert info["interval"]["defrost_kwh"] == 0
    assert not sample(90, 100.05, 120.14)["interval"]
    assert not sample(600, 110, 130)["interval"]
    assert not sample(630, 111, 131, 300)
    assert not sample(660, 112, None)
    assert not sample(690, -1, 132)
