"""Unit tests for HW/SW Inventory, Special Agent security helpers, and Simulator profiles."""

from __future__ import annotations

import pytest
from cmk.agent_based.v2 import Attributes, TableRow

from cmk_addons.plugins.brocade_fos_rest.agent_based.inventory import inventory_brocade_fos_rest
from cmk_addons.plugins.brocade_fos_rest.special_agents.agent_brocade_fos_rest import (
    BrocadeFOSClient,
    _format_and_validate_host,
    _is_trufos_license,
    _license_to_trufos_cert,
    _pick_keys,
    _sanitize_log_text,
    _strip_cert_hexdump,
)
from profiles import SwitchProfile


def test_inventory_populates_hardware_os_blades_and_sfps() -> None:
    chassis_sec = {
        "chassis": {
            "manufacturer": "Brocade",
            "product-name": "Brocade X7-4 Director",
            "serial-number": "CHX2410Q092",
            "part-number": "40-1002700-02",
            "fos-version": "v9.2.1a",
        }
    }
    blades_sec = {
        "Slot 1": {"slot-number": 1, "blade-state": "enabled", "model-name": "FC64-48", "blade-type": "sw blade"},
        "Slot 4": {"slot-number": 4, "blade-state": "vacant"},
    }
    sfp_sec = {
        "FID 128 1/0": {
            "port_alias": "ISL_EDGE",
            "media": {
                "vendor-name": "BROCADE",
                "part-number": "57-1000495-01",
                "serial-number": "SFP001",
                "wavelength": 850,
                "connector": "lc",
                "rx-power": 500.0,
                "tx-power": 600.0,
            },
        }
    }

    items = list(inventory_brocade_fos_rest(chassis_sec, blades_sec, sfp_sec))
    attrs = [x for x in items if isinstance(x, Attributes)]
    rows = [x for x in items if isinstance(x, TableRow)]

    assert len(attrs) == 2
    assert attrs[0].path == ["hardware", "system"]
    assert attrs[1].path == ["software", "os"]
    # Vacant Slot 4 must be excluded from blade inventory
    blade_rows = [r for r in rows if r.path == ["hardware", "components", "modules"]]
    assert len(blade_rows) == 1
    assert blade_rows[0].key_columns == {"index": "1"}

    sfp_rows = [r for r in rows if r.path == ["networking", "transceivers"]]
    assert len(sfp_rows) == 1
    assert sfp_rows[0].status_columns["rx_power_uw"] == 500.0
    assert sfp_rows[0].status_columns["rx_power_dbm"] is not None


@pytest.mark.parametrize(
    "valid_host",
    ["brocade-sim-91", "san-x7-01.example.local", "10.0.0.1", "2001:db8::1", "[2001:db8::1]"],
)
def test_validate_host_accepts_valid_inputs(valid_host: str) -> None:
    result = _format_and_validate_host(valid_host)
    assert result


@pytest.mark.parametrize(
    "bad_host",
    ["", "evil.com@brocade-sim-91", "brocade-sim-91/rest", "host with space", "https://switch01"],
)
def test_validate_host_rejects_injections(bad_host: str) -> None:
    with pytest.raises(ValueError):
        _format_and_validate_host(bad_host)


def test_agent_client_input_bounds_and_sanitizing() -> None:
    with pytest.raises(ValueError):
        BrocadeFOSClient("switch01", "user", "pass", port=99999)
    with pytest.raises(ValueError):
        BrocadeFOSClient("switch01", "user", "pass", timeout=500)
    with pytest.raises(ValueError):
        BrocadeFOSClient("switch01", "bad\nuser", "pass")

    assert _sanitize_log_text("line1\r\nline2\x00end") == "line1 line2 end"
    assert _pick_keys({"a": 1, "b": 2, "c": 3}, ("a", "c")) == {"a": 1, "c": 3}
    assert "certificate-hexdump" not in _strip_cert_hexdump({"issuer": "CA", "certificate-hexdump": "deadbeef"})


def test_trufos_license_conversion() -> None:
    lic = {
        "name": "TRUFOS_CERT",
        "features": {"feature": ["Trusted FOS Certificate"]},
        "generation-date": "2026-01-01",
        "expiration-date": "2027-01-01",
    }
    assert _is_trufos_license(lic) is True
    cert = _license_to_trufos_cert(lic)
    assert cert["certificate-entity"] == "trufos"
    assert cert["valid-to"] == "2027-01-01"


@pytest.mark.parametrize("profile_name", ["fos91_g720", "fos92_x7"])
def test_simulator_profiles_all_scenarios(profile_name: str) -> None:
    prof = SwitchProfile(profile_name)
    for scenario in ("healthy", "degraded", "critical"):
        prof.scenario = scenario
        assert "chassis" in prof.get_chassis()["Response"]
        assert "ha-status" in prof.get_ha_status()["Response"]
        assert "system-resources" in prof.get_system_resources()["Response"]
        assert "fan" in prof.get_fans()["Response"]
        assert "power-supply" in prof.get_power_supplies()["Response"]
        assert "sensor" in prof.get_sensors()["Response"]
        assert "fibrechannel-switch" in prof.get_switch()["Response"]
        assert "fibrechannel" in prof.get_ports()["Response"]
        assert "fibrechannel-statistics" in prof.get_port_statistics()["Response"]
        assert "media-rdp" in prof.get_media_rdp()["Response"]
        assert "security-certificate" in prof.get_security_certificates()["Response"]
        assert "license" in prof.get_licenses()["Response"]
