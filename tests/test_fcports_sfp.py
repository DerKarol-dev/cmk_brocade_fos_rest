"""Unit tests for FC Ports and SFP / Media Transceiver checks."""

from __future__ import annotations

import json

from cmk.agent_based.v2 import Metric, Result, Service, State

from cmk_addons.plugins.brocade_fos_rest.agent_based.fcports import (
    check_fcports,
    check_plugin_brocade_fos_rest_fcports,
    discover_fcports,
    parse_fcports,
)
from cmk_addons.plugins.brocade_fos_rest.agent_based.sfp_media import (
    _parse_remote_signal_loss,
    check_plugin_brocade_fos_rest_sfp,
    check_sfp,
    discover_sfp,
    parse_sfp,
)


def test_fcports_discovery_excludes_persistent_disabled_and_unpopulated() -> None:
    raw = [
        {
            "vf_enabled": False,
            "fid": 128,
            "port": {"name": "0/0", "operational-status-string": "online", "physical-state": "in-sync", "persistent-disable": False},
            "stats": {},
        },
        {
            "vf_enabled": False,
            "fid": 128,
            "port": {"name": "0/6", "operational-status-string": "offline", "physical-state": "disabled", "persistent-disable-v2": "true"},
            "stats": {},
        },
        {
            "vf_enabled": False,
            "fid": 128,
            "port": {"name": "0/7", "operational-status-string": "offline", "physical-state": "no-module", "persistent-disable": False},
            "stats": {},
        },
    ]
    section = parse_fcports([[json.dumps(raw)]])
    assert list(discover_fcports({"discover_persistent_disabled": False}, section)) == [Service(item="0/0")]
    assert list(discover_fcports({"discover_persistent_disabled": True}, section)) == [
        Service(item="0/0"),
        Service(item="0/6"),
    ]


def test_fcports_states_and_throughput() -> None:
    params = check_plugin_brocade_fos_rest_fcports.check_default_parameters
    assert params is not None

    section = {
        "0/0": {
            "port": {
                "name": "0/0",
                "user-friendly-name": "ESX01_HBA0",
                "operational-status-string": "online",
                "physical-state": "in-sync",
                "is-enabled-state": True,
                "port-type-string": "f-port",
                "speed": 32_000_000_000,
                "max-speed": 32_000_000_000,
            },
            "stats": {"in-rate": 100_000_000, "out-rate": 50_000_000},
        },
        "0/1": {
            "port": {
                "name": "0/1",
                "operational-status": 3,
                "physical-state": "no-light",
                "is-enabled-state": True,
                "port-type-string": "unknown",
                "speed": 0,
            },
            "stats": {},
        },
        "0/2": {
            "port": {
                "name": "0/2",
                "operational-status": 3,
                "physical-state": "disabled",
                "is-enabled-state": False,
                "port-type-string": "unknown",
                "speed": 0,
            },
            "stats": {},
        },
    }

    ok_out = list(check_fcports("0/0", params, section))
    assert any(isinstance(x, Result) and x.state == State.OK and "[ESX01_HBA0]" in x.summary for x in ok_out)
    assert any(isinstance(x, Metric) and x.name == "brocade_fos_rest_fc_in_bytes" for x in ok_out)

    warn_out = [r for r in check_fcports("0/1", params, section) if isinstance(r, Result)]
    assert warn_out[0].state == State.WARN

    crit_out = [r for r in check_fcports("0/2", params, section) if isinstance(r, Result)]
    assert crit_out[0].state == State.CRIT


def test_remote_signal_loss_parsing() -> None:
    # FOS 9.2 v2 attenuation container must NOT raise boolean signal-loss alarm
    los, up, down = _parse_remote_signal_loss(
        {"remote-media-signal-loss-v2": {"up-stream-v2": 0.65, "down-stream-v2": 0.72}}
    )
    assert los is False
    assert up == 0.65
    assert down == 0.72

    # FOS 9.1 string values & sentinel -99.99 ignored
    los_91, up_91, down_91 = _parse_remote_signal_loss(
        {"remote-media-signal-loss": {"up-stream": "1.20 dB", "down-stream": "-99.99"}}
    )
    assert los_91 is False
    assert up_91 == 1.20
    assert down_91 is None

    # Explicit boolean True still triggers alert
    assert _parse_remote_signal_loss({"remote-media-signal-loss-v2": True}) == (True, None, None)


def test_sfp_uw_and_dbm_metrics_and_offline_suppression() -> None:
    params = check_plugin_brocade_fos_rest_sfp.check_default_parameters
    assert params is not None

    raw = [
        {
            "vf_enabled": True,
            "fid": 10,
            "port_name": "2/0",
            "port_alias": "DB_CLUSTER_01",
            "port_state": "online",
            "persistent_disable": False,
            "media": {
                "rx-power": 500.0,
                "tx-power": 550.0,
                "temperature": 42.0,
                "voltage": 3310.0,
                "current": 7.5,
                "remote-media-signal-loss-v2": {"up-stream-v2": 0.5, "down-stream-v2": 0.6},
            },
        },
        {
            "vf_enabled": True,
            "fid": 10,
            "port_name": "2/1",
            "port_state": "offline",
            "persistent_disable": False,
            "media": {
                "rx-power": 1.0,
                "tx-power": 2.0,
                "temperature": 35.0,
            },
        },
        {
            "vf_enabled": True,
            "fid": 10,
            "port_name": "2/2",
            "port_state": "offline",
            "persistent_disable": "true",
            "media": {"rx-power": 1.0, "tx-power": 1.0},
        },
    ]
    section = parse_sfp([[json.dumps(raw)]])
    assert list(discover_sfp({"discover_persistent_disabled": False}, section)) == [
        Service(item="FID 10 2/0"),
        Service(item="FID 10 2/1"),
    ]

    online_out = list(check_sfp("FID 10 2/0", params, section))
    metric_names = {x.name for x in online_out if isinstance(x, Metric)}
    assert {
        "brocade_fos_rest_sfp_rx_power_uw",
        "brocade_fos_rest_sfp_rx_power_dbm",
        "brocade_fos_rest_sfp_tx_power_uw",
        "brocade_fos_rest_sfp_tx_power_dbm",
        "brocade_fos_rest_sfp_temp",
        "brocade_fos_rest_sfp_current",
        "brocade_fos_rest_sfp_voltage",
    }.issubset(metric_names)
    assert all(r.state == State.OK for r in online_out if isinstance(r, Result))
    assert any("Optical Link Loss (RDP): Up 0.50 dB, Down 0.60 dB" in r.details for r in online_out if isinstance(r, Result))

    # Offline port suppresses low RX and low TX alerts
    offline_out = [r for r in check_sfp("FID 10 2/1", params, section) if isinstance(r, Result)]
    assert all(r.state == State.OK for r in offline_out)


def test_sfp_uses_switch_hardware_lower_thresholds_by_default() -> None:
    """Default params must honor switch-reported lower thresholds (e.g. 450 uW alarm)."""
    params = check_plugin_brocade_fos_rest_sfp.check_default_parameters
    assert params is not None
    assert "rx_power_uw_lower" not in params
    assert "tx_power_uw_lower" not in params

    section = {
        "0/0": {
            "port_name": "0/0",
            "port_state": "online",
            "media": {
                "rx-power": 400.0,
                "tx-power": 600.0,
                "low-warning-rx-power": 500.0,
                "low-alarm-rx-power": 450.0,
                "low-warning-tx-power": 300.0,
                "low-alarm-tx-power": 200.0,
            },
        }
    }
    results = [r for r in check_sfp("0/0", params, section) if isinstance(r, Result)]
    assert any(r.state == State.CRIT and "RX:" in r.summary for r in results)


def test_sfp_offline_port_keeps_upper_thresholds_active() -> None:
    """Offline ports ignore low RX/TX power, but still alert on excessive optical power."""
    params = check_plugin_brocade_fos_rest_sfp.check_default_parameters
    assert params is not None

    section = {
        "0/1": {
            "port_name": "0/1",
            "port_state": "offline",
            "media": {
                "rx-power": 1.0,
                "tx-power": 2500.0,
                "low-warning-rx-power": 158.5,
                "low-alarm-rx-power": 79.4,
                "high-warning-tx-power": 1584.9,
                "high-alarm-tx-power": 1995.3,
            },
        }
    }
    results = [r for r in check_sfp("0/1", params, section) if isinstance(r, Result)]
    rx_res = [r for r in results if r.summary.startswith("RX")]
    tx_res = [r for r in results if r.summary.startswith("TX")]
    assert rx_res and rx_res[0].state == State.OK
    assert tx_res and tx_res[0].state == State.CRIT


def test_fcports_utilization_uses_fc_payload_rate() -> None:
    """16G FC full payload (~1600 MB/s) must report 100% utilization (CRIT)."""
    params = check_plugin_brocade_fos_rest_fcports.check_default_parameters
    assert params is not None

    section = {
        "0/0": {
            "port": {
                "name": "0/0",
                "operational-status-string": "online",
                "physical-state": "in-sync",
                "is-enabled-state": True,
                "port-type-string": "f-port",
                "speed": 16_000_000_000,
            },
            "stats": {"in-rate": 1_600_000_000, "out-rate": 100_000_000},
        }
    }
    out = list(check_fcports("0/0", params, section))
    util_metrics = [m for m in out if isinstance(m, Metric) and m.name == "brocade_fos_rest_fc_util"]
    assert util_metrics and util_metrics[0].value == 100.0
    assert any(isinstance(r, Result) and r.state == State.CRIT and "Peak Util" in r.summary for r in out)
