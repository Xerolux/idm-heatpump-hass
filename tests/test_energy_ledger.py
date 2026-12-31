"""Tests for the day-by-day energy ledger behind the period figures."""

from __future__ import annotations

import dataclasses
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from homeassistant.util import dt as dt_util

from custom_components.idm_heatpump.const import DEFAULT_SEASON_START_MONTH
from custom_components.idm_heatpump.energy_ledger import (
    DayRecord,
    DayTotals,
    EnergyInterval,
    EnergyLedger,
    degree_days,
    heating_degree_days,
)


def make_interval(
    observed_at: datetime,
    *,
    hours: float = 1.0,
    electrical_kwh: float = 1.0,
    thermal_kwh: float = 4.0,
    domain: str | None = None,
    standby: bool = False,
    outdoor_temp: float | None = None,
    carnot_cop: float | None = None,
    heater_kwh: float | None = None,
    cost_eur: float | None = None,
) -> EnergyInterval:
    """Build one ledger interval with the given figures."""
    return EnergyInterval(
        observed_at=observed_at,
        hours=hours,
        electrical_kwh=electrical_kwh,
        thermal_kwh=thermal_kwh,
        domain=domain,
        standby=standby,
        outdoor_temp=outdoor_temp,
        carnot_cop=carnot_cop,
        heater_kwh=heater_kwh,
        cost_eur=cost_eur,
    )


def make_ledger(entry_id: str = "entry", season_start_month: int = DEFAULT_SEASON_START_MONTH) -> EnergyLedger:
    """Build a ledger on the stubbed Store like the statistics tests do."""
    return EnergyLedger(SimpleNamespace(), entry_id, season_start_month=season_start_month)


# ---------------------------------------------------------------------------
# DayRecord
# ---------------------------------------------------------------------------


def test_from_interval_buckets_by_domain() -> None:
    noon = datetime(2026, 12, 26, 12, tzinfo=UTC)
    heating = DayRecord.from_interval(make_interval(noon, domain="heating"))
    assert heating.electrical_kwh == 1.0
    assert heating.thermal_kwh == 4.0
    assert heating.heating_electrical_kwh == 1.0
    assert heating.heating_thermal_kwh == 4.0
    assert heating.dhw_electrical_kwh == 0.0
    assert heating.dhw_thermal_kwh == 0.0

    dhw = DayRecord.from_interval(make_interval(noon, domain="dhw"))
    assert dhw.dhw_electrical_kwh == 1.0
    assert dhw.dhw_thermal_kwh == 4.0
    assert dhw.heating_electrical_kwh == 0.0
    assert dhw.heating_thermal_kwh == 0.0

    # Ambiguous intervals stay in the all-mode buckets only.
    mixed = DayRecord.from_interval(make_interval(noon, domain=None))
    assert mixed.heating_electrical_kwh == 0.0
    assert mixed.dhw_electrical_kwh == 0.0
    assert mixed.electrical_kwh == 1.0


def test_from_interval_buckets_standby_carnot_heater_cost_and_outdoor() -> None:
    noon = datetime(2026, 12, 26, 12, tzinfo=UTC)
    interval = make_interval(
        noon,
        hours=2.0,
        electrical_kwh=1.0,
        thermal_kwh=4.0,
        standby=True,
        outdoor_temp=5.0,
        carnot_cop=4.0,
        heater_kwh=0.2,
        cost_eur=0.3,
    )
    record = DayRecord.from_interval(interval)
    assert record.hours == 2.0
    assert record.standby_electrical_kwh == 1.0
    assert record.standby_hours == 2.0
    assert record.heater_kwh == 0.2
    assert record.heater_hours == 2.0
    assert record.cost_eur == 0.3
    assert record.unpriced_kwh == 0.0
    assert record.outdoor_temp_hours == pytest.approx(10.0)
    assert record.outdoor_hours == 2.0
    assert record.carnot_ideal_kwh == pytest.approx(4.0 / 4.0)
    assert record.carnot_electrical_kwh == 1.0
    assert record.carnot_thermal_kwh == 4.0


def test_from_interval_unpriced_energy_lands_in_the_unpriced_bucket() -> None:
    record = DayRecord.from_interval(make_interval(datetime(2026, 12, 26, 12, tzinfo=UTC), cost_eur=None))
    assert record.cost_eur == 0.0
    assert record.unpriced_kwh == 1.0


@pytest.mark.parametrize("invalid_carnot", [1.0, 0.5, float("nan"), float("inf")])
def test_from_interval_ignores_invalid_carnot(invalid_carnot: float) -> None:
    record = DayRecord.from_interval(make_interval(datetime(2026, 12, 26, 12, tzinfo=UTC), carnot_cop=invalid_carnot))
    assert record.carnot_ideal_kwh == 0.0
    assert record.carnot_electrical_kwh == 0.0
    assert record.carnot_thermal_kwh == 0.0


def test_from_interval_without_heater_reading_keeps_heater_buckets_empty() -> None:
    record = DayRecord.from_interval(make_interval(datetime(2026, 12, 26, 12, tzinfo=UTC), heater_kwh=None))
    assert record.heater_kwh == 0.0
    assert record.heater_hours == 0.0


def test_from_dict_restores_known_fields_and_tolerates_bad_values() -> None:
    record = DayRecord.from_dict(
        {
            "electrical_kwh": 2.0,
            "thermal_kwh": "bad",
            "heater_kwh": True,
            "cost_eur": -1.0,
            "unpriced_kwh": float("nan"),
            "hours": float("inf"),
            "standby_hours": 3.0,
            "unknown_key": 5.0,
        }
    )
    assert record.electrical_kwh == 2.0
    assert record.standby_hours == 3.0
    assert record.thermal_kwh == 0.0
    assert record.heater_kwh == 0.0
    assert record.cost_eur == 0.0
    assert record.unpriced_kwh == 0.0
    assert record.hours == 0.0


@pytest.mark.parametrize("bad", ["garbage", None, 42, ["days"], {"days": "not-a-dict"}])
def test_from_dict_of_non_records_is_empty(bad: object) -> None:
    assert DayRecord.from_dict(bad) == DayRecord()


def test_from_dict_keeps_the_default_for_an_integer_too_large_for_a_float() -> None:
    """JSON parses a 400-digit integer; it must not keep the whole ledger from loading."""
    record = DayRecord.from_dict({"electrical_kwh": 10**400, "thermal_kwh": 5.0})

    assert record.electrical_kwh == 0.0
    assert record.thermal_kwh == 5.0


def test_add_sums_every_field() -> None:
    first = DayRecord.from_interval(
        make_interval(
            datetime(2026, 12, 26, 12, tzinfo=UTC),
            domain="heating",
            outdoor_temp=2.0,
            carnot_cop=3.0,
            heater_kwh=0.5,
            cost_eur=1.0,
        )
    )
    second = DayRecord.from_interval(
        make_interval(datetime(2026, 12, 26, 13, tzinfo=UTC), domain="dhw", standby=True, cost_eur=None)
    )
    total = first + second
    assert isinstance(total, DayRecord)
    for field in dataclasses.fields(DayRecord):
        assert getattr(total, field.name) == pytest.approx(getattr(first, field.name) + getattr(second, field.name))


def test_to_dict_and_from_dict_round_trip() -> None:
    record = DayRecord.from_interval(
        make_interval(
            datetime(2026, 12, 26, 12, tzinfo=UTC),
            hours=3.0,
            domain="heating",
            outdoor_temp=1.5,
            carnot_cop=3.5,
            heater_kwh=0.1,
            cost_eur=0.9,
        )
    )
    assert DayRecord.from_dict(record.to_dict()) == record


def test_from_dict_keeps_negative_outdoor_temp_hours() -> None:
    """Σ T·h is negative on every sub-zero day; only that field may be negative."""
    record = DayRecord.from_interval(make_interval(datetime(2026, 1, 5, 12, tzinfo=UTC), hours=24.0, outdoor_temp=-3.0))
    assert record.outdoor_temp_hours == pytest.approx(-72.0)
    assert record.outdoor_hours == pytest.approx(24.0)
    assert DayRecord.from_dict(record.to_dict()) == record
    # Every other field stays non-negative.
    assert DayRecord.from_dict({"electrical_kwh": -1.0}).electrical_kwh == 0.0
    assert DayRecord.from_dict({"outdoor_hours": -1.0}).outdoor_hours == 0.0


# ---------------------------------------------------------------------------
# DayTotals guards
# ---------------------------------------------------------------------------


def test_cop_guard_follows_the_minimum_energy() -> None:
    below = DayTotals.from_records([DayRecord(electrical_kwh=0.49, thermal_kwh=1.96, hours=1.0)])
    assert below.cop(0.5) is None
    exact = DayTotals.from_records([DayRecord(electrical_kwh=0.5, thermal_kwh=2.0, hours=1.0)])
    assert exact.cop(0.5) == 4.0
    tiny = DayTotals.from_records([DayRecord(electrical_kwh=0.01, thermal_kwh=0.04, hours=1.0)])
    assert tiny.cop(0.0) == 4.0
    no_thermal = DayTotals.from_records([DayRecord(electrical_kwh=1.0, thermal_kwh=0.0, hours=1.0)])
    assert no_thermal.cop(0.0) is None


def test_domain_cops_use_their_own_buckets() -> None:
    totals = DayTotals.from_records(
        [
            DayRecord(
                electrical_kwh=10.0,
                thermal_kwh=30.0,
                heating_electrical_kwh=6.0,
                heating_thermal_kwh=24.0,
                dhw_electrical_kwh=4.0,
                dhw_thermal_kwh=6.0,
                hours=24.0,
            )
        ]
    )
    assert totals.heating_cop(0.0) == 4.0
    assert totals.dhw_cop(0.0) == 1.5
    assert totals.heating_cop(10.0) is None


def test_standby_power_needs_a_full_day() -> None:
    short = DayTotals.from_records([DayRecord(standby_electrical_kwh=0.5, standby_hours=23.9)])
    assert short.standby_power_w() is None
    full = DayTotals.from_records([DayRecord(standby_electrical_kwh=0.5, standby_hours=24.0)])
    assert full.standby_power_w() == 20.8


def test_outdoor_mean_and_heater_share() -> None:
    totals = DayTotals.from_records(
        [DayRecord(outdoor_temp_hours=200.0, outdoor_hours=20.0, electrical_kwh=10.0, heater_kwh=2.5, heater_hours=5.0)]
    )
    assert totals.outdoor_mean_c() == pytest.approx(10.0)
    assert totals.heater_share_percent() == 25.0
    assert DayTotals.from_records([DayRecord(outdoor_temp_hours=1.0)]).outdoor_mean_c() is None
    assert DayTotals.from_records([DayRecord(electrical_kwh=10.0)]).heater_share_percent() is None
    assert DayTotals.from_records([DayRecord(heater_kwh=1.0, heater_hours=2.0)]).heater_share_percent() is None


def test_carnot_factor_guard() -> None:
    good = DayTotals.from_records([DayRecord(carnot_electrical_kwh=1.0, carnot_thermal_kwh=4.0, carnot_ideal_kwh=0.5)])
    assert good.carnot_factor_percent(0.5) == 50.0
    small = DayTotals.from_records([DayRecord(carnot_electrical_kwh=0.2, carnot_thermal_kwh=4.0, carnot_ideal_kwh=0.1)])
    assert small.carnot_factor_percent(0.5) is None
    assert small.carnot_factor_percent(0.0) == 50.0
    # An ideal demand above the real electricity is physically impossible.
    over = DayTotals.from_records([DayRecord(carnot_electrical_kwh=1.0, carnot_thermal_kwh=4.0, carnot_ideal_kwh=1.2)])
    assert over.carnot_factor_percent(0.0) is None
    # Ideal electricity without observed thermal energy reports no factor either.
    without_thermal = DayTotals.from_records([DayRecord(carnot_electrical_kwh=1.0, carnot_ideal_kwh=0.5)])
    assert without_thermal.carnot_factor_percent(0.0) is None
    assert without_thermal.carnot_factor_percent(0.5) is None


def test_heat_cost_requires_reliable_costs() -> None:
    priced = DayTotals.from_records([DayRecord(electrical_kwh=10.0, thermal_kwh=40.0, cost_eur=1.2, unpriced_kwh=0.5)])
    assert priced.heat_cost_per_kwh(0.5) == pytest.approx(0.03)
    mostly_unpriced = DayTotals.from_records([DayRecord(electrical_kwh=10.0, thermal_kwh=40.0, unpriced_kwh=1.1)])
    assert mostly_unpriced.heat_cost_per_kwh(0.5) is None
    assert mostly_unpriced.cost_reliable() is False
    assert priced.cost_reliable() is True
    # No electricity at all is never cost reliable.
    empty = DayTotals.from_records([DayRecord(thermal_kwh=40.0, cost_eur=1.0)])
    assert empty.heat_cost_per_kwh(0.0) is None
    assert empty.cost_reliable() is False


def test_days_counts_days_with_recorded_hours() -> None:
    totals = DayTotals.from_records(
        [
            DayRecord(electrical_kwh=1.0, hours=24.0),
            DayRecord(electrical_kwh=1.0, hours=2.0),
            DayRecord(),
        ]
    )
    assert totals.days == 2
    assert totals.electrical_kwh == pytest.approx(2.0)


# ---------------------------------------------------------------------------
# Degree days
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("outdoor_mean_c", "expected"),
    [(12.9, 7.1), (13.0, 3.5), (14.9, 2.55), (15.0, 0.0), (20.0, 0.0)],
)
def test_heating_degree_days_vdi_3807(outdoor_mean_c: float, expected: float) -> None:
    assert heating_degree_days(outdoor_mean_c) == pytest.approx(expected)


@pytest.mark.parametrize(
    ("outdoor_mean_c", "expected"),
    [(12.9, 7.1), (15.9, 4.1), (16.0, 2.0), (17.9, 1.05), (18.0, 0.0), (25.0, 0.0)],
)
def test_heating_degree_days_follow_a_plant_heating_limit(outdoor_mean_c: float, expected: float) -> None:
    """The same VDI 3807 shape around the building model's own heating limit (half weight from limit - 2 K)."""
    assert heating_degree_days(outdoor_mean_c, heating_limit_c=18.0) == pytest.approx(expected)


def test_degree_days_with_a_plant_heating_limit() -> None:
    good = DayRecord(hours=24.0, outdoor_hours=20.0, outdoor_temp_hours=20.0 * 5.0, heating_thermal_kwh=10.0)
    warm_day = DayRecord(hours=24.0, outdoor_hours=24.0, outdoor_temp_hours=24.0 * 16.0, heating_thermal_kwh=2.0)
    little_heat = DayRecord(hours=24.0, outdoor_hours=24.0, outdoor_temp_hours=24.0 * 10.0, heating_thermal_kwh=0.5)
    result = degree_days(
        [(date(2026, 1, 1), good), (date(2026, 1, 3), warm_day), (date(2026, 1, 4), little_heat)],
        heating_limit_c=18.0,
    )
    # 15 K·d + 2 K·d (16 °C lies between 16 and 18 °C: half weight) + 10 K·d.
    assert result.degree_days == pytest.approx(27.0)
    assert result.counted_days == 3
    # The mild day now carries real degree days and feeds the specific heat too.
    assert result.heat_kwh == pytest.approx(12.0)
    assert result.heat_per_degree_day == pytest.approx(12.0 / 17.0)


def test_degree_days_excludes_low_coverage_and_small_heat_days() -> None:
    good = DayRecord(hours=24.0, outdoor_hours=20.0, outdoor_temp_hours=20.0 * 5.0, heating_thermal_kwh=10.0)
    low_coverage = DayRecord(hours=24.0, outdoor_hours=10.0, outdoor_temp_hours=10.0 * 5.0, heating_thermal_kwh=10.0)
    warm_day = DayRecord(hours=24.0, outdoor_hours=24.0, outdoor_temp_hours=24.0 * 16.0, heating_thermal_kwh=2.0)
    little_heat = DayRecord(hours=24.0, outdoor_hours=24.0, outdoor_temp_hours=24.0 * 10.0, heating_thermal_kwh=0.5)
    result = degree_days(
        [
            (date(2026, 1, 1), good),
            (date(2026, 1, 2), low_coverage),
            (date(2026, 1, 3), warm_day),
            (date(2026, 1, 4), little_heat),
        ]
    )
    assert result.counted_days == 3
    assert result.excluded_days == 1
    assert result.degree_days == pytest.approx(15.0 + 0.0 + 10.0)
    # Only the cold day with real heating demand feeds the specific heat.
    assert result.heat_kwh == pytest.approx(10.0)
    assert result.heat_per_degree_day == pytest.approx(10.0 / 15.0)


def test_degree_days_without_counted_days() -> None:
    empty = degree_days([])
    assert empty.degree_days is None
    assert empty.counted_days == 0
    assert empty.heat_per_degree_day is None
    assert empty.heat_kwh == 0.0
    warm_only = degree_days(
        [(date(2026, 7, 1), DayRecord(hours=24.0, outdoor_hours=24.0, outdoor_temp_hours=24.0 * 25.0))]
    )
    assert warm_only.degree_days == pytest.approx(0.0)
    assert warm_only.counted_days == 1


def test_degree_days_skip_days_without_recorded_hours() -> None:
    """A day that recorded no interval counts neither as counted nor as excluded."""
    empty = DayRecord(electrical_kwh=1.0, hours=0.0)
    good = DayRecord(hours=24.0, outdoor_hours=24.0, outdoor_temp_hours=24.0 * 5.0, heating_thermal_kwh=10.0)
    result = degree_days([(date(2026, 1, 1), empty), (date(2026, 1, 2), good)])
    assert result.counted_days == 1
    assert result.excluded_days == 0
    assert result.degree_days == pytest.approx(15.0)
    assert result.heat_kwh == pytest.approx(10.0)
    assert result.heat_per_degree_day == pytest.approx(10.0 / 15.0)


# ---------------------------------------------------------------------------
# EnergyLedger
# ---------------------------------------------------------------------------


def test_ledger_store_key_and_version() -> None:
    ledger = make_ledger("store-key")
    assert ledger._store.key == "idm_heatpump.energy_ledger.store-key"
    assert ledger._store.version == 1


def test_record_interval_files_under_the_local_day() -> None:
    ledger = make_ledger()
    noon = datetime(2026, 12, 26, 12, tzinfo=UTC)
    expected_day = dt_util.as_local(noon).date()
    ledger.record_interval(make_interval(noon, domain="heating"))
    ledger.record_interval(make_interval(noon + timedelta(hours=1), domain="dhw"))
    records = ledger.day_records(expected_day, expected_day + timedelta(days=1))
    assert [day for day, _ in records] == [expected_day]
    assert records[0][1].electrical_kwh == pytest.approx(2.0)
    assert records[0][1].heating_electrical_kwh == pytest.approx(1.0)
    assert records[0][1].dhw_electrical_kwh == pytest.approx(1.0)


def test_day_records_is_sorted_and_half_open() -> None:
    ledger = make_ledger()
    ledger._days = {
        date(2026, 1, 3): DayRecord(electrical_kwh=3.0),
        date(2026, 1, 1): DayRecord(electrical_kwh=1.0),
        date(2026, 1, 2): DayRecord(electrical_kwh=2.0),
    }
    records = ledger.day_records(date(2026, 1, 2), date(2026, 1, 4))
    assert [day for day, _ in records] == [date(2026, 1, 2), date(2026, 1, 3)]
    assert records[0][1].electrical_kwh == 2.0
    assert ledger.day_records(date(2026, 2, 1), date(2026, 3, 1)) == []


def test_record_interval_schedules_a_throttled_save() -> None:
    ledger = make_ledger()
    noon = datetime(2026, 12, 26, 12, tzinfo=UTC)
    day_key = dt_util.as_local(noon).date().isoformat()
    ledger.record_interval(make_interval(noon))
    assert ledger._last_save_schedule is not None
    first_schedule = ledger._last_save_schedule
    # Within the throttle window no new save is scheduled; the stubbed Store
    # keeps the first snapshot.
    ledger.record_interval(make_interval(noon + timedelta(hours=1)))
    assert ledger._last_save_schedule == first_schedule
    assert ledger._store.data["days"][day_key]["electrical_kwh"] == pytest.approx(1.0)
    # Once the throttle window has passed, the next recording saves again.
    ledger._last_save_schedule -= 60.0
    ledger.record_interval(make_interval(noon + timedelta(hours=2)))
    assert ledger._last_save_schedule != first_schedule
    assert ledger._store.data["days"][day_key]["electrical_kwh"] == pytest.approx(3.0)


def test_pruning_keeps_two_seasons_and_drops_older() -> None:
    """The previous season must survive a whole current season (740 days)."""
    ledger = make_ledger()
    today = ledger.today()
    ledger._days = {
        today - timedelta(days=750): DayRecord(electrical_kwh=1.0),
        today - timedelta(days=500): DayRecord(electrical_kwh=2.0),
    }
    # Recorded under today's local date regardless of the machine timezone.
    ledger.record_interval(make_interval(dt_util.now()))
    records = ledger.day_records(today - timedelta(days=800), today + timedelta(days=1))
    assert [day for day, _ in records] == [today - timedelta(days=500), today]
    assert records[0][1].electrical_kwh == 2.0
    assert records[1][1].hours == 1.0


def test_record_interval_files_and_prunes_relative_to_the_interval() -> None:
    """A stale interval must survive its own recording, not the wall clock."""
    ledger = make_ledger()
    observed = dt_util.now() - timedelta(days=500)
    ledger.record_interval(make_interval(observed, electrical_kwh=1.0))
    day = ledger._local_date(observed)
    assert [recorded for recorded, _ in ledger.day_records(day - timedelta(days=1), day + timedelta(days=1))] == [day]
    # Days beyond the interval's own retention window still go.
    ledger._days[day - timedelta(days=740)] = DayRecord(electrical_kwh=2.0)
    ledger.record_interval(make_interval(observed + timedelta(hours=1)))
    assert ledger.day_records(day - timedelta(days=741), day - timedelta(days=740)) == []


async def test_save_round_trip_through_store_and_async_load() -> None:
    ledger = make_ledger("roundtrip")
    noon = dt_util.now().replace(hour=12, minute=0, second=0, microsecond=0)
    ledger.record_interval(
        make_interval(noon, domain="heating", outdoor_temp=3.0, carnot_cop=4.0, heater_kwh=0.25, cost_eur=0.6)
    )
    await ledger.async_save()
    assert ledger._store.data["version"] == 1
    day_key = dt_util.as_local(noon).date().isoformat()
    assert day_key in ledger._store.data["days"]
    assert ledger._store.data["days"][day_key]["heating_thermal_kwh"] == pytest.approx(4.0)

    restored = make_ledger("roundtrip")
    restored._store.data = ledger._store.data
    await restored.async_load()
    day = dt_util.as_local(noon).date()
    totals = restored.totals(day, day + timedelta(days=1))
    assert totals.electrical_kwh == pytest.approx(1.0)
    assert totals.heating_thermal_kwh == pytest.approx(4.0)
    assert totals.heater_kwh == pytest.approx(0.25)
    assert totals.cost_eur == pytest.approx(0.6)
    assert totals.days == 1
    # The season of the recorded day starts at the default month.
    expected_start = date(day.year, DEFAULT_SEASON_START_MONTH, 1)
    if expected_start > day:
        expected_start = date(day.year - 1, DEFAULT_SEASON_START_MONTH, 1)
    assert restored.season_start(noon) == expected_start


@pytest.mark.parametrize("corrupt", ["garbage", 42, ["days"], None, {"version": 1}, {"days": "not-a-dict"}])
async def test_corrupt_store_loads_empty_without_raising(corrupt: object) -> None:
    ledger = make_ledger("corrupt")
    ledger._store.data = corrupt
    await ledger.async_load()
    assert ledger.totals(date(2020, 1, 1), date(2030, 1, 1)).days == 0


async def test_store_with_bad_date_keys_loads_partially() -> None:
    ledger = make_ledger("partial")
    today = ledger.today()
    empty_day = today - timedelta(days=2)
    good_day = today - timedelta(days=1)
    ledger._store.data = {
        "days": {
            "not-a-date": {"hours": 1.0},
            empty_day.isoformat(): "not-a-record",  # non-dict -> empty record, the day stays
            good_day.isoformat(): {"hours": 2.0, "electrical_kwh": 1.0, "negative": -5.0},
        }
    }
    await ledger.async_load()
    records = ledger.day_records(today - timedelta(days=3), today + timedelta(days=1))
    assert [day for day, _ in records] == [empty_day, good_day]
    assert records[0][1] == DayRecord()
    assert records[1][1].hours == 2.0
    assert records[1][1].electrical_kwh == 1.0
    totals = ledger.totals(today - timedelta(days=3), today + timedelta(days=1))
    assert totals.days == 1
    assert totals.hours == pytest.approx(2.0)


async def test_failing_store_load_logs_and_stays_empty() -> None:
    ledger = make_ledger("broken")
    ledger._store.async_load = AsyncMock(side_effect=OSError("disk"))
    await ledger.async_load()
    assert ledger.totals(date(2020, 1, 1), date(2030, 1, 1)).days == 0


def test_season_bounds_for_start_month_october() -> None:
    ledger = make_ledger()
    assert ledger.season_bounds(datetime(2026, 12, 26, 12, tzinfo=UTC)) == (date(2026, 10, 1), date(2027, 10, 1))
    assert ledger.season_bounds(datetime(2026, 9, 30, 12, tzinfo=UTC)) == (date(2025, 10, 1), date(2026, 10, 1))
    assert ledger.season_bounds(datetime(2026, 10, 1, 12, tzinfo=UTC)) == (date(2026, 10, 1), date(2027, 10, 1))


def test_season_bounds_for_calendar_year_season() -> None:
    ledger = make_ledger(season_start_month=1)
    assert ledger.season_bounds(datetime(2027, 1, 1, 12, tzinfo=UTC)) == (date(2027, 1, 1), date(2028, 1, 1))
    assert ledger.season_bounds(datetime(2026, 12, 31, 12, tzinfo=UTC)) == (date(2026, 1, 1), date(2027, 1, 1))


def test_season_start_month_is_clamped() -> None:
    december = make_ledger(season_start_month=13)
    assert december.season_bounds(datetime(2026, 6, 15, 12, tzinfo=UTC)) == (date(2025, 12, 1), date(2026, 12, 1))
    january = make_ledger(season_start_month=0)
    assert january.season_bounds(datetime(2026, 6, 15, 12, tzinfo=UTC)) == (date(2026, 1, 1), date(2027, 1, 1))


def _seed_history(ledger: EnergyLedger) -> None:
    """Seed a small season history around the 2026-12 window."""
    ledger._days = {
        date(2026, 9, 15): DayRecord(electrical_kwh=100.0, thermal_kwh=400.0, hours=24.0),
        date(2026, 12, 20): DayRecord(electrical_kwh=7.0, thermal_kwh=28.0, hours=24.0),
        date(2026, 12, 25): DayRecord(
            electrical_kwh=1.0,
            thermal_kwh=4.0,
            heating_electrical_kwh=0.5,
            heating_thermal_kwh=2.0,
            dhw_electrical_kwh=0.5,
            dhw_thermal_kwh=2.0,
            standby_electrical_kwh=0.2,
            standby_hours=5.0,
            heater_kwh=0.3,
            heater_hours=2.0,
            cost_eur=0.4,
            unpriced_kwh=0.1,
            outdoor_temp_hours=90.0,
            outdoor_hours=20.0,
            carnot_electrical_kwh=1.0,
            carnot_thermal_kwh=4.0,
            carnot_ideal_kwh=1.0,
            hours=24.0,
        ),
        date(2026, 12, 26): DayRecord(electrical_kwh=2.0, thermal_kwh=8.0, hours=12.0),
    }


def test_period_totals_on_a_synthetic_history() -> None:
    ledger = make_ledger()
    _seed_history(ledger)
    now = datetime(2026, 12, 26, 12, tzinfo=UTC)

    yesterday = ledger.yesterday(now)
    assert yesterday.electrical_kwh == pytest.approx(1.0)
    assert yesterday.thermal_kwh == pytest.approx(4.0)
    assert yesterday.days == 1
    assert yesterday.standby_electrical_kwh == pytest.approx(0.2)
    # Five standby hours are short of the one full day the figure requires.
    assert yesterday.standby_power_w() is None
    assert yesterday.outdoor_mean_c() == pytest.approx(4.5)
    assert yesterday.heater_share_percent() == 30.0
    assert yesterday.carnot_factor_percent(0.0) == 100.0

    week = ledger.last_days(7, now)
    assert week.days == 2
    assert week.electrical_kwh == pytest.approx(8.0)
    assert week.thermal_kwh == pytest.approx(32.0)

    season = ledger.season(now)
    assert season.days == 3
    assert season.electrical_kwh == pytest.approx(10.0)
    assert season.heating_thermal_kwh == pytest.approx(2.0)
    assert ledger.season_start(now) == date(2026, 10, 1)

    previous = ledger.previous_season(now)
    assert previous.days == 1
    assert previous.electrical_kwh == pytest.approx(100.0)

    records = ledger.season_records(now)
    assert [day for day, _ in records] == [date(2026, 12, 20), date(2026, 12, 25), date(2026, 12, 26)]
    previous_records = ledger.previous_season_records(now)
    assert [day for day, _ in previous_records] == [date(2026, 9, 15)]


def test_totals_sums_an_arbitrary_half_open_range() -> None:
    ledger = make_ledger()
    _seed_history(ledger)
    totals = ledger.totals(date(2026, 12, 1), date(2026, 12, 26), datetime(2026, 12, 26, 12, tzinfo=UTC))
    assert totals.days == 2
    assert totals.electrical_kwh == pytest.approx(8.0)
    assert totals.thermal_kwh == pytest.approx(32.0)


def test_today_uses_the_local_date() -> None:
    ledger = make_ledger()
    noon = datetime(2026, 12, 26, 12, tzinfo=UTC)
    assert ledger.today(noon) == dt_util.as_local(noon).date()
    assert ledger.today() == dt_util.as_local(dt_util.now()).date()


async def test_store_with_non_string_date_keys_ignores_them() -> None:
    """A store whose day keys are not ISO strings contributes no days."""
    ledger = make_ledger("int-keys")
    today = ledger.today()
    good_day = today - timedelta(days=1)
    ledger._store.data = {"days": {42: {"hours": 9.0}, good_day.isoformat(): {"hours": 2.0}}}
    await ledger.async_load()
    records = ledger.day_records(today - timedelta(days=2), today + timedelta(days=1))
    assert [day for day, _ in records] == [good_day]
    assert records[0][1].hours == 2.0
