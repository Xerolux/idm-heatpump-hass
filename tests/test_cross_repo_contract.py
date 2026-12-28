"""Cross-repo register-to-entity contract tests."""

from __future__ import annotations

from collections import defaultdict
from typing import Any
from unittest.mock import MagicMock

import pytest
from idm_heatpump import (
    MODEL_NAVIGATOR_10,
    MODEL_NAVIGATOR_17,
    MODEL_NAVIGATOR_20,
    MODEL_NAVIGATOR_PRO,
    IdmModelInfo,
    build_register_map,
)
from idm_heatpump.transport import IdmModbusTransport

from custom_components.idm_heatpump.const import THERMAL_POWER_REGISTERS
from custom_components.idm_heatpump.registers import (
    collect_all_registers,
    get_all_binary_sensor_descriptions,
    get_all_number_descriptions,
    get_all_select_descriptions,
    get_all_sensor_descriptions,
    get_all_switch_descriptions,
)

ALL_CIRCUITS = list("abcdefg")
ALL_ZONE_ROOMS = {idx: 6 for idx in range(10)}


def _navigator_10() -> IdmModelInfo:
    return IdmModelInfo(
        model_name=MODEL_NAVIGATOR_10,
        active_heating_circuits=[c.upper() for c in ALL_CIRCUITS],
        zone_modules=10,
        has_solar=True,
        has_isc=True,
        has_pv=True,
        has_cascade=True,
    )


def _navigator_20() -> IdmModelInfo:
    return IdmModelInfo(
        model_name=MODEL_NAVIGATOR_20,
        active_heating_circuits=["A"],
        zone_modules=0,
        has_solar=False,
        has_isc=False,
        has_pv=False,
        has_cascade=False,
    )


def _platform_descriptions(model_info: IdmModelInfo) -> dict[str, list[dict[str, Any]]]:
    return {
        "sensor": get_all_sensor_descriptions(ALL_CIRCUITS, 10, ALL_ZONE_ROOMS, True, model_info),
        "binary_sensor": get_all_binary_sensor_descriptions(ALL_CIRCUITS, 10, ALL_ZONE_ROOMS, True, model_info),
        "number": get_all_number_descriptions(ALL_CIRCUITS, 10, ALL_ZONE_ROOMS, True, model_info),
        "select": get_all_select_descriptions(ALL_CIRCUITS, 10, ALL_ZONE_ROOMS, True, model_info),
        "switch": get_all_switch_descriptions(ALL_CIRCUITS, 10, ALL_ZONE_ROOMS, True, model_info),
    }


@pytest.mark.parametrize("model_name", [MODEL_NAVIGATOR_20, MODEL_NAVIGATOR_10, MODEL_NAVIGATOR_PRO])
def test_thermal_source_1072_stays_exclusive_to_navigator_17(model_name: str) -> None:
    """Issue #838: 1072 is the flow rate, never a heat output, on the shared family."""
    full = {**vars(_navigator_10()), "model_name": model_name}
    shared = build_register_map(model_info=IdmModelInfo(**full))
    navigator_17 = build_register_map(model_info=IdmModelInfo(**{**full, "model_name": MODEL_NAVIGATOR_17}))

    assert THERMAL_POWER_REGISTERS[-1] == "thermal_power_total"
    assert navigator_17["thermal_power_total"].address == 1072
    assert not set(THERMAL_POWER_REGISTERS[:-1]) & set(navigator_17)

    assert "thermal_power_total" not in shared
    assert {reg.address for name, reg in shared.items() if name in THERMAL_POWER_REGISTERS} <= {1790, 4126}
    assert [name for name, reg in shared.items() if reg.address == 1072] in ([], ["heat_sink_flow_rate"])


def test_each_entity_description_uses_stable_register_key() -> None:
    for platform, descriptions in _platform_descriptions(_navigator_10()).items():
        keys: set[str] = set()
        for item in descriptions:
            reg = item["register"]
            desc = item["description"]
            assert desc.key == reg.name, f"{platform} description key drifted for {reg.name}"
            assert desc.key not in keys, f"{platform} has duplicate entity key {desc.key}"
            keys.add(desc.key)


def test_entity_descriptions_have_valid_measurement_metadata() -> None:
    descriptions = _platform_descriptions(_navigator_10())

    for item in descriptions["sensor"]:
        reg = item["register"]
        desc = item["description"]
        if reg.unit:
            assert desc.native_unit_of_measurement is not None, reg.name
        if getattr(desc, "device_class", None) is not None:
            assert getattr(desc, "state_class", None) is not None or reg.enum_options, reg.name

    for item in descriptions["number"]:
        desc = item["description"]
        assert desc.native_min_value <= desc.native_max_value, item["register"].name


def test_writable_registers_only_use_write_capable_platforms_or_glt_sensor_dual_exposure() -> None:
    descriptions = _platform_descriptions(_navigator_10())
    sensor_names = {item["register"].name for item in descriptions["sensor"]}
    write_platform_names = {
        item["register"].name for platform in ("number", "select", "switch") for item in descriptions[platform]
    }

    for name, reg in build_register_map(model_info=_navigator_10()).items():
        if not reg.writable or reg.write_only:
            continue
        assert name in write_platform_names, f"{name} is writable but has no write-capable entity"
        if name in sensor_names:
            assert (
                name.startswith("pv_")
                or "_room" in name
                or name
                in {
                    "house_consumption",
                    "battery_discharge",
                    "battery_soc",
                    "electric_heater_power",
                }
            )


def test_address_duplicates_are_documented_aliases_only() -> None:
    registers = collect_all_registers(ALL_CIRCUITS, 10, ALL_ZONE_ROOMS, True, _navigator_10())
    names_by_address: dict[int, list[str]] = defaultdict(list)
    for reg in registers:
        names_by_address[reg.address].append(reg.name)

    duplicates = {address: sorted(names) for address, names in names_by_address.items() if len(set(names)) > 1}

    assert duplicates == {}


def test_navigator_20_excludes_navigator_10_entities() -> None:
    model_info = _navigator_20()
    descriptions = _platform_descriptions(model_info)
    entity_names = {
        item["register"].name for platform_descriptions in descriptions.values() for item in platform_descriptions
    }

    assert "outdoor_temp" in entity_names
    assert "power_limit_hp" not in entity_names
    assert "heat_sink_flow_rate" not in entity_names


def test_every_navigator_web_value_reaches_an_entity() -> None:
    """A web value the API can deliver must not be dropped silently.

    The integration filters Navigator web values against static allowlists, so
    every value name the API learns has to be added there as well. Circuits B-G
    showed what happens otherwise: `idm-heatpump-api` mapped their pump, mixer
    and flow-temperature codes, the values arrived on every poll, and the
    integration discarded them because only the circuit-A keys were listed.
    """
    # The stubbed API used when the pinned library is unavailable ships no web
    # module, so this contract is only checkable against the real package.
    web = pytest.importorskip("idm_heatpump.web")

    from custom_components.idm_heatpump.sensor import all_supported_web_value_names

    api_value_names = {
        *getattr(web, "SENSOR_NAME_MAP", {}).values(),
        *getattr(web, "NAVIGATOR10_SETTING_NAME_MAP", {}).values(),
        *getattr(web, "WEB_VALUE_DESCRIPTIONS", {}),
    }
    assert api_value_names, "idm-heatpump-api exposes no web value names — the contract source moved"

    unexposed = sorted(api_value_names - all_supported_web_value_names())
    assert not unexposed, (
        "idm-heatpump-api delivers web values the integration never turns into entities: "
        f"{unexposed}. Add them to _WEB_VALUE_NAMES (sensor.py) or to the binary sensor "
        "definitions (web_binary_sensors.py), together with a German name and translations - "
        "or, for a value consumed without an entity, to _WEB_ATTRIBUTE_VALUE_NAMES."
    )


@pytest.mark.parametrize("model_info", [_navigator_20(), _navigator_10()])
def test_system_mode_selector_options_pass_api_validation(model_info: IdmModelInfo) -> None:
    """Issue #596: an HA option must not be rejected by the real API map."""
    from idm_heatpump import IdmModbusClient

    from custom_components.idm_heatpump.adapter_enums import get_slug_map_and_key

    item = next(item for item in _platform_descriptions(model_info)["select"] if item["register"].name == "system_mode")
    reg = item["register"]
    slugs, _ = get_slug_map_and_key(reg.name)
    assert slugs is not None and slugs[3] == "holiday"
    assert reg.enum_options is not None
    assert set(slugs) == set(reg.enum_options)
    for value in slugs:
        assert IdmModbusClient._suspect_reason(reg, value) is None


@pytest.mark.parametrize("model_name", [MODEL_NAVIGATOR_20, MODEL_NAVIGATOR_10, MODEL_NAVIGATOR_PRO])
def test_smart_grid_status_passes_its_no_value_sentinel(model_name: str) -> None:
    """Issue #894: a Navigator 10 answers 255 on register 90 for as long as the
    utility lock program is enabled. 255 is the UCHAR "no value" sentinel, not a
    fifth traffic light: the library must pass it through its validated poll so
    the unused-register rule reports the entity as unavailable, quietly. Every
    other undocumented value stays rejected."""
    from idm_heatpump import IdmModbusClient

    model_info = IdmModelInfo(**{**vars(_navigator_10()), "model_name": model_name})
    sensors = _platform_descriptions(model_info)["sensor"]
    reg = next(item["register"] for item in sensors if item["register"].name == "smart_grid_status")

    # Only the validation rule is asked; no client is built and nothing is sent.
    assert reg.address == 90
    assert set(reg.enum_options) == {0, 1, 2, 4}
    for state in (0, 1, 2, 4):
        assert IdmModbusClient._suspect_reason(reg, state) is None
    assert 255 in reg.effective_sentinel_values
    assert IdmModbusClient._suspect_reason(reg, 255) is None
    for value in (3, 5, 254):
        assert IdmModbusClient._suspect_reason(reg, value) == "not_in_enum"


@pytest.mark.parametrize("model_info", [_navigator_20(), _navigator_10()])
def test_forwarding_sentinel_passes_api_validation_only_on_request(model_info: IdmModelInfo) -> None:
    """Issue #819: room temperature forwarding writes each circuit's declared "no value"
    sentinel when every source is unavailable. That sentinel lies outside the
    register's valid range, so the write depends on the API opt-in of 2.24.0;
    an older API must fail here instead of blocking the write on every interval."""
    from idm_heatpump import IdmModbusClient

    # Home Assistant's runtime has no pymodbus, so the client must not build
    # its built-in transport. This test only validates; nothing is sent.
    transport = MagicMock(spec=IdmModbusTransport)
    transport.connected = True
    client = IdmModbusClient("192.0.2.1", transport=transport)
    room_registers = {
        name: reg for name, reg in build_register_map(model_info=model_info).items() if name.endswith("_ext_room_temp")
    }
    assert room_registers
    for reg in room_registers.values():
        sentinel = float(reg.sentinel_values[0])
        assert reg.min_val is not None and sentinel < reg.min_val
        # Default: the sentinel is an out-of-range value like any other.
        with pytest.raises(ValueError, match="below minimum"):
            client.simulate_write(reg, sentinel)
        # On request: the declared sentinel alone is admitted.
        plan = client.simulate_write(reg, sentinel, allow_sentinel=True)
        assert list(plan.encoded_registers) == client.encode_value(sentinel, reg)
        with pytest.raises(ValueError, match="below minimum"):
            client.simulate_write(reg, float(reg.min_val) - 0.5, allow_sentinel=True)
