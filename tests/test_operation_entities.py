"""Tests for Home Assistant operation-analysis entities."""

from __future__ import annotations

from datetime import UTC, date, datetime
from unittest.mock import MagicMock

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import UnitOfTime
from idm_heatpump import DataType, RegisterDef

from custom_components.idm_heatpump.coordinator import IdmCoordinator
from custom_components.idm_heatpump.cycling_analysis import CyclingAssessment
from custom_components.idm_heatpump.operation_analysis import OperationAnalysis
from custom_components.idm_heatpump.operation_entities import (
    IdmOperationSensor,
    OperationSensorDefinition,
    conspicuous_cycling_binary_entities,
    operation_sensor_entities,
    runtime_operation_analysis,
    short_cycle_binary_entities,
)


def _coordinator() -> MagicMock:
    coordinator = MagicMock(spec=IdmCoordinator)
    coordinator.config_entry = MagicMock()
    coordinator.config_entry.entry_id = "entry"
    coordinator.config_entry.title = "IDM"
    coordinator.model_name = "Navigator 10"
    coordinator.firmware_version = None
    coordinator.myidm_id = None
    coordinator.last_update_success = True
    coordinator._device_info_cache = None
    return coordinator


def _assessment() -> CyclingAssessment:
    return CyclingAssessment(
        conspicuous=True,
        triggers=("starts_per_hour",),
        starts_last_hour=4,
        max_starts_any_hour_24h=5,
        starts_last_day=9,
        critical_runs_last_day=2,
    )


def _analysis() -> MagicMock:
    analysis = MagicMock()
    analysis.supports_compressor = True
    analysis.supports_operating_mode = True
    analysis.total_compressor_starts = 12
    analysis.total_defrost_starts = 3
    analysis.completed_cycle_durations = [600.0, 1200.0]
    analysis.last_compressor_start = datetime(2026, 7, 20, 8, 0, tzinfo=UTC)
    analysis.last_defrost_start = datetime(2026, 7, 20, 7, 0, tzinfo=UTC)
    analysis.last_cycle_duration = 600.0
    analysis.last_cycle_ended = datetime(2026, 7, 20, 8, 10, tzinfo=UTC)
    analysis.short_cycle_minutes = 15
    analysis.last_cycle_was_short = True
    analysis.compressor_starts_today.return_value = 4
    analysis.compressor_starts_last_hours.side_effect = lambda hours: {2: 2, 4: 3}[hours]
    analysis.current_cycle_minutes.return_value = 5.0
    analysis.average_cycle_minutes.return_value = 15.0
    analysis.defrost_starts_today.return_value = 1
    analysis.minutes_since_last_defrost.return_value = 60.0
    analysis.operating_share.side_effect = {
        "heating": 50.0,
        "dhw": 25.0,
        "cooling": 15.0,
        "defrost": 10.0,
    }.get
    # Cycling figures (package 2B)
    analysis.compressor_reconciled = True
    analysis.cycling_starts_per_hour = 3
    analysis.cycling_critical_run_minutes = 6
    analysis.cycling_starts_per_day = 0
    analysis.season_start_month = 10
    analysis.conspicuous_cycling.return_value = _assessment()
    analysis.shortest_pause_today.return_value = 12.5
    analysis.short_runs_today.return_value = 2
    analysis.critical_runs_last_day.return_value = 2
    analysis.minutes_per_start_week.return_value = 18.0
    analysis.minutes_per_start_month.return_value = 21.5
    analysis.defrost_seconds_today.return_value = 300.0
    analysis.defrost_seconds_yesterday.return_value = 240.0
    analysis.defrost_starts_yesterday.return_value = 2
    analysis.compressor_starts_yesterday.return_value = 5
    analysis.compressor_starts_season.return_value = 42
    analysis.season_start.return_value = date(2026, 10, 1)
    return analysis


def _by_key(entities):
    return {entity.entity_description.key: entity for entity in entities}


def test_creates_compressor_and_mode_entities() -> None:
    entities = _by_key(operation_sensor_entities(_coordinator(), _analysis()))

    assert entities["analysis_heat_pump_cycles_recorded"].native_value == 12
    assert entities["analysis_heat_pump_cycles_today"].native_value == 4
    assert entities["analysis_defrost_starts_today"].native_value == 1
    assert entities["analysis_operating_share_heating"].native_value == 50.0


def test_total_start_sensor_is_total_increasing() -> None:
    sensor = _by_key(operation_sensor_entities(_coordinator(), _analysis()))["analysis_heat_pump_cycles_recorded"]

    assert sensor.entity_description.state_class == SensorStateClass.TOTAL_INCREASING
    assert sensor._attr_unique_id == "entry_analysis_heat_pump_cycles_recorded"


def test_duration_and_timestamp_metadata() -> None:
    entities = _by_key(operation_sensor_entities(_coordinator(), _analysis()))

    assert entities["analysis_current_cycle_duration"].entity_description.device_class == SensorDeviceClass.DURATION
    assert entities["analysis_last_compressor_start"].entity_description.device_class == SensorDeviceClass.TIMESTAMP


def test_advanced_window_and_share_sensors_are_disabled_by_default() -> None:
    entities = _by_key(operation_sensor_entities(_coordinator(), _analysis()))

    assert entities["analysis_heat_pump_cycles_2h"].entity_description.entity_registry_enabled_default is False
    assert entities["analysis_operating_share_defrost"].entity_description.entity_registry_enabled_default is False


def test_source_capabilities_filter_entities() -> None:
    analysis = _analysis()
    analysis.supports_compressor = False
    entities = _by_key(operation_sensor_entities(_coordinator(), analysis))

    assert all("compressor" not in key and "cycle" not in key for key in entities)
    assert "analysis_defrost_starts_today" in entities


def test_short_cycle_warning_metadata_and_attributes() -> None:
    sensor = short_cycle_binary_entities(_coordinator(), _analysis())[0]

    assert sensor.is_on is True
    assert sensor.entity_description.device_class == BinarySensorDeviceClass.PROBLEM
    assert sensor._attr_unique_id == "entry_analysis_last_cycle_short"
    assert sensor.extra_state_attributes["threshold_minutes"] == 15
    assert sensor.extra_state_attributes["last_cycle_minutes"] == 10.0


def test_no_entities_without_analysis() -> None:
    assert operation_sensor_entities(_coordinator(), None) == []
    assert short_cycle_binary_entities(_coordinator(), None) == []


def test_no_warning_without_verified_compressor_source() -> None:
    analysis = _analysis()
    analysis.supports_compressor = False

    assert short_cycle_binary_entities(_coordinator(), analysis) == []


def test_register_fixture_documents_verified_sources() -> None:
    compressor = RegisterDef(
        address=1100,
        datatype=DataType.UCHAR,
        name="compressor_status_1",
        binary=True,
    )
    mode = RegisterDef(
        address=1090,
        datatype=DataType.UCHAR,
        name="hp_operating_mode",
    )

    assert compressor.binary is True
    assert mode.address == 1090


def test_runtime_tracker_rejects_truthy_placeholder() -> None:
    runtime_data = MagicMock()
    runtime_data.operation_analysis = MagicMock()

    assert runtime_operation_analysis(runtime_data) is None


def test_runtime_tracker_accepts_real_instance() -> None:
    runtime_data = MagicMock()
    analysis = object.__new__(OperationAnalysis)
    runtime_data.operation_analysis = analysis

    assert runtime_operation_analysis(runtime_data) is analysis


def test_sensor_availability_requires_a_native_value() -> None:
    entities = _by_key(operation_sensor_entities(_coordinator(), _analysis()))
    assert entities["analysis_heat_pump_cycles_today"].available is True

    # An analysis without the value behind one sensor makes it unavailable,
    # not a sensor publishing a wrong default.
    analysis = _analysis()
    analysis.last_compressor_start = None
    entities = _by_key(operation_sensor_entities(_coordinator(), analysis))
    assert entities["analysis_last_compressor_start"].native_value is None
    assert entities["analysis_last_compressor_start"].available is False


def test_extra_state_attributes_document_the_recording_scope() -> None:
    entities = _by_key(operation_sensor_entities(_coordinator(), _analysis()))

    attributes = entities["analysis_defrost_starts_today"].extra_state_attributes

    assert attributes == {
        "recording_scope": "observed_since_feature_activation",
        "compressor_counting_method": "aggregate_any_compressor_off_to_on_except_defrost_runs",
    }


def test_compressor_scoped_sensor_adds_cycle_sample_count() -> None:
    definition = OperationSensorDefinition(
        key="analysis_compressor_probe",
        value=lambda _analysis: 0,
        icon="mdi:counter",
        source="compressor",
    )

    sensor = IdmOperationSensor(_coordinator(), _analysis(), definition)

    attributes = sensor.extra_state_attributes
    assert attributes["recording_scope"] == "observed_since_feature_activation"
    assert attributes["completed_cycles_used_for_average"] == 2
    assert sensor.native_value == 0


def test_short_cycle_availability_requires_a_decidable_state() -> None:
    sensor = short_cycle_binary_entities(_coordinator(), _analysis())[0]
    assert sensor.is_on is True
    assert sensor.available is True

    analysis = _analysis()
    analysis.last_cycle_was_short = None
    sensor = short_cycle_binary_entities(_coordinator(), analysis)[0]
    assert sensor.is_on is None
    assert sensor.available is False


def test_cycling_figures_publish_values_and_units() -> None:
    entities = _by_key(operation_sensor_entities(_coordinator(), _analysis()))

    assert entities["analysis_shortest_pause_today"].native_value == 12.5
    assert entities["analysis_short_runs_today"].native_value == 2
    assert entities["analysis_critical_runs_today"].native_value == 2
    assert entities["analysis_minutes_per_start_week"].native_value == 18.0
    assert entities["analysis_minutes_per_start_month"].native_value == 21.5
    assert entities["analysis_defrost_minutes_today"].native_value == 5.0
    assert entities["analysis_defrosts_yesterday"].native_value == 2
    assert entities["analysis_cycles_yesterday"].native_value == 5
    assert entities["analysis_cycles_season"].native_value == 42

    for key in (
        "analysis_shortest_pause_today",
        "analysis_minutes_per_start_week",
        "analysis_minutes_per_start_month",
        "analysis_defrost_minutes_today",
    ):
        assert entities[key].entity_description.native_unit_of_measurement == UnitOfTime.MINUTES
        assert entities[key].entity_description.device_class == SensorDeviceClass.DURATION


def test_cycling_sensor_attributes() -> None:
    entities = _by_key(operation_sensor_entities(_coordinator(), _analysis()))

    yesterday = entities["analysis_defrosts_yesterday"].extra_state_attributes
    assert yesterday["defrost_minutes_yesterday"] == 4.0
    assert yesterday["recording_scope"] == "observed_since_feature_activation"

    season = entities["analysis_cycles_season"].extra_state_attributes
    assert season["season_start"] == date(2026, 10, 1)
    assert season["season_start_month"] == 10

    # Sensors without their own attributes keep only the shared keys.
    today = entities["analysis_cycles_yesterday"].extra_state_attributes
    assert "season_start" not in today
    assert today["compressor_counting_method"] == "aggregate_any_compressor_off_to_on_except_defrost_runs"


def test_cycling_figures_default_enabled_flags() -> None:
    entities = _by_key(operation_sensor_entities(_coordinator(), _analysis()))

    for key in (
        "analysis_critical_runs_today",
        "analysis_minutes_per_start_week",
        "analysis_cycles_yesterday",
        "analysis_cycles_season",
    ):
        assert entities[key].entity_description.entity_registry_enabled_default is True, key
    for key in (
        "analysis_shortest_pause_today",
        "analysis_short_runs_today",
        "analysis_minutes_per_start_month",
        "analysis_defrost_minutes_today",
        "analysis_defrosts_yesterday",
    ):
        assert entities[key].entity_description.entity_registry_enabled_default is False, key


def test_cycling_figures_become_unavailable_without_a_value() -> None:
    entities = _by_key(operation_sensor_entities(_coordinator(), _analysis()))
    assert entities["analysis_shortest_pause_today"].available is True

    analysis = _analysis()
    analysis.shortest_pause_today.return_value = None
    analysis.minutes_per_start_week.return_value = None
    entities = _by_key(operation_sensor_entities(_coordinator(), analysis))

    assert entities["analysis_shortest_pause_today"].native_value is None
    assert entities["analysis_shortest_pause_today"].available is False
    assert entities["analysis_minutes_per_start_week"].available is False
    # Counts stay available with a zero value.
    assert entities["analysis_cycles_yesterday"].available is True


def test_definition_attributes_render_next_to_the_shared_keys() -> None:
    definition = OperationSensorDefinition(
        key="analysis_probe",
        value=lambda _analysis: 0,
        icon="mdi:counter",
        source="compressor",
        attributes=lambda _analysis: {"probe_extra": "x"},
    )

    sensor = IdmOperationSensor(_coordinator(), _analysis(), definition)

    attributes = sensor.extra_state_attributes
    assert attributes["probe_extra"] == "x"
    assert attributes["recording_scope"] == "observed_since_feature_activation"


def test_conspicuous_cycling_binary_metadata_and_attributes() -> None:
    sensor = conspicuous_cycling_binary_entities(_coordinator(), _analysis())[0]

    assert sensor.is_on is True
    assert sensor.entity_description.device_class == BinarySensorDeviceClass.PROBLEM
    assert sensor.entity_description.key == "analysis_conspicuous_cycling"
    assert sensor._attr_unique_id == "entry_analysis_conspicuous_cycling"

    attributes = sensor.extra_state_attributes
    assert attributes["triggers"] == ["starts_per_hour"]
    assert attributes["starts_last_hour"] == 4
    assert attributes["max_starts_any_hour_24h"] == 5
    assert attributes["starts_last_day"] == 9
    assert attributes["critical_runs_last_day"] == 2
    assert attributes["limits"] == {"starts_per_hour": 3, "critical_run_minutes": 6, "starts_per_day": 0}
    assert attributes["recording_scope"] == "observed_since_feature_activation"
    assert attributes["compressor_counting_method"] == "aggregate_any_compressor_off_to_on_except_defrost_runs"


def test_conspicuous_cycling_binary_availability_requires_a_reconciled_compressor() -> None:
    sensor = conspicuous_cycling_binary_entities(_coordinator(), _analysis())[0]
    assert sensor.available is True

    analysis = _analysis()
    analysis.compressor_reconciled = False
    sensor = conspicuous_cycling_binary_entities(_coordinator(), analysis)[0]
    assert sensor.is_on is None
    assert sensor.available is False


def test_conspicuous_cycling_binary_off_when_not_conspicuous() -> None:
    analysis = _analysis()
    analysis.conspicuous_cycling.return_value = CyclingAssessment(
        conspicuous=False,
        triggers=(),
        starts_last_hour=1,
        max_starts_any_hour_24h=2,
        starts_last_day=3,
        critical_runs_last_day=0,
    )

    sensor = conspicuous_cycling_binary_entities(_coordinator(), analysis)[0]

    assert sensor.is_on is False
    assert sensor.available is True
    assert sensor.extra_state_attributes["triggers"] == []


def test_no_cycling_marker_without_verified_compressor_source() -> None:
    analysis = _analysis()
    analysis.supports_compressor = False

    assert conspicuous_cycling_binary_entities(_coordinator(), analysis) == []
    assert conspicuous_cycling_binary_entities(_coordinator(), None) == []
