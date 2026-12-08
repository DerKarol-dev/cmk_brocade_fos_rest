"""Unit tests for Director Blades, PSUs, Fans, and Temperature Sensors."""

from __future__ import annotations

import json

from cmk.agent_based.v2 import Metric, Result, Service, State

from cmk_addons.plugins.brocade_fos_rest.agent_based.hardware import (
    check_blades,
    check_fans,
    check_plugin_brocade_fos_rest_fans,
    check_plugin_brocade_fos_rest_psu,
    check_plugin_brocade_fos_rest_sensors,
    check_psu,
    check_sensors,
    discover_blades,
    discover_fans,
    discover_psu,
    discover_sensors,
    parse_blades,
    parse_fans,
    parse_psu,
    parse_sensors,
)


def test_blades_absent_filtering_and_states() -> None:
    raw = [
        {"slot-number": 1, "blade-state": "enabled", "model-name": "FC64-48", "blade-type": "sw blade", "fc-port-count": 48, "power-consumption": 180},
        {"slot-number": 4, "blade-state": "vacant"},
        {"slot-number": 6, "blade-state": "degraded", "model-name": "CPX7"},
        {"slot-number": 7, "blade-state": "absent"},
    ]
    section = parse_blades([[json.dumps(raw)]])
    assert set(section.keys()) == {"Slot 1", "Slot 4", "Slot 6", "Slot 7"}

    assert list(discover_blades({"discover_absent_blades": False}, section)) == [
        Service(item="Slot 1"),
        Service(item="Slot 6"),
    ]
    assert len(list(discover_blades({"discover_absent_blades": True}, section))) == 4

    ok_out = list(check_blades("Slot 1", section))
    assert any(isinstance(x, Metric) and x.name == "brocade_fos_rest_blade_power" for x in ok_out)
    assert any(isinstance(x, Result) and x.state == State.OK for x in ok_out)

    warn_out = list(check_blades("Slot 6", section))
    assert any(isinstance(x, Result) and x.state == State.WARN for x in warn_out)


def test_psu_discovery_and_levels() -> None:
    raw = [
        {
            "unit-number": 1,
            "operational-state": "ok",
            "power-production": 1000,
            "power-usage": {"power-consumption": 850},
            "input-voltage": 230.0,
            "temperature": 66.0,
            "temperature-sensor-supported": True,
        },
        {"unit-number": 2, "operational-state": "absent"},
    ]
    section = parse_psu([[json.dumps(raw)]])
    assert list(discover_psu({"discover_absent_fru": False}, section)) == [Service(item="1")]
    assert len(list(discover_psu({"discover_absent_fru": True}, section))) == 2

    params = check_plugin_brocade_fos_rest_psu.check_default_parameters
    assert params is not None
    results = [r for r in check_psu("1", params, section) if isinstance(r, Result)]
    states = [r.state for r in results]
    assert State.WARN in states  # 85% load >= 80% WARN
    assert State.CRIT in states  # 66 C >= 65 C CRIT


def test_fans_discovery_and_rpm_levels() -> None:
    raw = [
        {"unit-number": 1, "operational-state": "ok", "speed": 5200},
        {"unit-number": 2, "operational-state": "below-minimum", "speed": 1400},
        {"unit-number": 3, "operational-state": "absent", "speed": 0},
    ]
    section = parse_fans([[json.dumps(raw)]])
    assert list(discover_fans({"discover_absent_fru": False}, section)) == [
        Service(item="1"),
        Service(item="2"),
    ]
    params = check_plugin_brocade_fos_rest_fans.check_default_parameters
    assert params is not None

    ok_res = [r for r in check_fans("1", params, section) if isinstance(r, Result)]
    assert all(r.state == State.OK for r in ok_res)

    bad_res = [r for r in check_fans("2", params, section) if isinstance(r, Result)]
    assert State.WARN in [r.state for r in bad_res]
    assert State.CRIT in [r.state for r in bad_res]


def test_sensors_discovery_and_temperature() -> None:
    raw = [
        {"id": 1, "slot-number": 0, "category": "temperature", "state": "ok", "temperature": 42.0},
        {"id": 2, "slot-number": 1, "category": "temperature", "state": "warning", "temperature": 76.0},
        {"id": 3, "slot-number": 4, "category": "temperature", "state": "absent"},
        {"id": 4, "slot-number": 0, "category": "fan", "state": "ok"},
    ]
    section = parse_sensors([[json.dumps(raw)]])
    assert set(section.keys()) == {"Slot 0 Sensor 1", "Slot 1 Sensor 2", "Slot 4 Sensor 3"}

    assert list(discover_sensors({"discover_absent_sensors": False}, section)) == [
        Service(item="Slot 0 Sensor 1"),
        Service(item="Slot 1 Sensor 2"),
    ]
    params = check_plugin_brocade_fos_rest_sensors.check_default_parameters
    assert params is not None

    ok_res = [r for r in check_sensors("Slot 0 Sensor 1", params, section) if isinstance(r, Result)]
    assert all(r.state == State.OK for r in ok_res)

    crit_res = [r for r in check_sensors("Slot 1 Sensor 2", params, section) if isinstance(r, Result)]
    assert State.CRIT in [r.state for r in crit_res]
