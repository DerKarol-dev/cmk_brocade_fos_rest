"""Unit tests for Chassis, HA, System Resources, and Logical Switch checks."""

from __future__ import annotations

import json

from cmk.agent_based.v2 import Metric, Result, Service, State

from cmk_addons.plugins.brocade_fos_rest.agent_based.chassis_system import (
    check_chassis,
    check_ha,
    check_plugin_brocade_fos_rest_system,
    check_switches,
    check_system,
    discover_chassis,
    discover_ha,
    discover_switches,
    discover_system,
    parse_switches,
)


def test_chassis_discovery_and_check() -> None:
    section = {
        "api_version": "2.0.0",
        "vf_enabled": True,
        "fids": [128, 10],
        "chassis": {
            "product-name": "Brocade X7-4 Director",
            "fos-version": "v9.2.1a",
            "serial-number": "CHX2410Q092",
            "chassis-wwn": "10:00:c4:f5:7c:22:92:00",
        },
    }
    assert list(discover_chassis(section)) == [Service()]
    results = list(check_chassis(section))
    assert len(results) == 1
    assert isinstance(results[0], Result)
    assert results[0].state == State.OK
    assert "Brocade X7-4 Director" in results[0].summary
    assert "VF enabled (FIDs: 128, 10)" in results[0].summary


def test_ha_single_cp_and_director_states() -> None:
    single_cp = {"ha-enabled": False, "active-cp": "cp0"}
    assert list(discover_ha(single_cp)) == [Service()]
    res = list(check_ha(single_cp))
    assert res[0].state == State.OK
    assert "single CP" in res[0].summary

    ha_crit = {
        "ha-enabled": "true",
        "active-cp": "cp0",
        "standby-cp": "cp1",
        "heartbeat-up": "false",
        "ha-synchronized": False,
        "standby-health": "faulty",
    }
    res_crit = [r for r in check_ha(ha_crit) if isinstance(r, Result)]
    assert all(r.state == State.CRIT for r in res_crit)


def test_system_resources_levels() -> None:
    params = check_plugin_brocade_fos_rest_system.check_default_parameters
    assert params is not None

    ok_section = {"cpu-usage": 20.0, "memory-usage": 40.0, "flash-usage": 30.0}
    assert list(discover_system(ok_section)) == [Service()]
    ok_res = [r for r in check_system(params, ok_section) if isinstance(r, Result)]
    assert all(r.state == State.OK for r in ok_res)

    crit_section = {"cpu-usage": 95.0, "memory-usage": 85.0, "flash-usage": 92.0}
    crit_res = [r for r in check_system(params, crit_section) if isinstance(r, Result)]
    assert [r.state for r in crit_res] == [State.CRIT, State.WARN, State.CRIT]


def test_switches_parse_discover_offline_filter_and_check() -> None:
    payload = [
        {
            "vf_enabled": True,
            "fid": 10,
            "switch": {
                "user-friendly-name": "sw-prod",
                "operational-status": 2,
                "is-enabled-state": True,
                "domain-id": 31,
                "principal": 1,
                "fabric-user-friendly-name": "FAB_A",
                "up-time": 3600,
            },
            "fabric_members": [{"switch-user-friendly-name": "sw-prod", "domain-id": 31}],
        },
        {
            "vf_enabled": True,
            "fid": 20,
            "switch": {
                "user-friendly-name": "sw-disabled",
                "operational-status": 3,
                "is-enabled-state": False,
                "domain-id": 41,
            },
            "fabric_members": [],
        },
    ]
    section = parse_switches([[json.dumps(payload)]])
    assert set(section.keys()) == {"FID 10 sw-prod", "FID 20 sw-disabled"}

    # Offline VF excluded by default
    assert list(discover_switches({"discover_offline_vf": False}, section)) == [
        Service(item="FID 10 sw-prod")
    ]
    # Included when opt-in is enabled
    assert len(list(discover_switches({"discover_offline_vf": True}, section))) == 2

    ok_out = list(check_switches("FID 10 sw-prod", section))
    assert any(isinstance(x, Metric) and x.name == "uptime" for x in ok_out)
    assert any(isinstance(x, Result) and x.state == State.OK for x in ok_out)

    crit_out = list(check_switches("FID 20 sw-disabled", section))
    assert any(isinstance(x, Result) and x.state == State.CRIT for x in crit_out)

    # Principal flag may also be returned as boolean/string 'true'
    str_principal_section = {
        "sw-bool": {
            "vf_enabled": False,
            "fid": None,
            "switch": {"operational-status": "online", "domain-id": 1, "principal": "true"},
            "fabric_members": [],
        }
    }
    bool_out = [r for r in check_switches("sw-bool", str_principal_section) if isinstance(r, Result)]
    assert bool_out and "Role: Principal" in bool_out[0].summary
