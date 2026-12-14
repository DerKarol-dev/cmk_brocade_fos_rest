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


def test_client_get_mandatory_raises_on_invalid_json(monkeypatch: pytest.MonkeyPatch) -> None:
    """HTTP 200 with malformed JSON on a mandatory endpoint must raise RuntimeError."""
    import types

    client = BrocadeFOSClient("switch01", "user", "pass", verify_ssl=False)

    class _FakeResp:
        status_code = 200
        headers: dict[str, str] = {"Content-Type": "application/yang-data+json"}
        _content_consumed = False

        def __init__(self, body: bytes) -> None:
            self._body = body
            self.raw = types.SimpleNamespace(stream=lambda _n, decode_content=False: iter([self._body]))

        def __enter__(self) -> _FakeResp:
            return self

        def __exit__(self, *_args: object) -> None:
            pass

    monkeypatch.setattr(client.session, "get", lambda *a, **kw: _FakeResp(b"<html>not json</html>"))
    assert client.get("brocade-fru/fan", optional=True) is None
    with pytest.raises(RuntimeError, match="invalid JSON"):
        client.get("brocade-chassis/chassis", optional=False)


def test_cached_chassis_preserves_manual_fids_when_vf_disabled(
    tmp_path: object,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Cached chassis payload must keep explicit --vf-ids even if vf-enabled is False."""
    import cmk_addons.plugins.brocade_fos_rest.special_agents.agent_brocade_fos_rest as agent_mod

    monkeypatch.setenv("OMD_ROOT", str(tmp_path))
    requested_vf_ids: list[int | None] = []

    class _FakeClient:
        def __init__(self, *_a: object, **_kw: object) -> None:
            self.api_version = "1.24.0"
            self.budget_exhausted = False
            self.deadline = 9999999999.0

        def _log(self, _msg: str) -> None:
            pass

        def login(self) -> None:
            pass

        def logout(self) -> None:
            pass

        def get(self, resource: str, *, vf_id: int | None = None, **_kw: object) -> dict[str, object] | None:
            if resource == "brocade-chassis/chassis":
                return {"chassis": {"product-name": "G720", "vf-enabled": False}}
            if resource == "brocade-interface/fibrechannel":
                requested_vf_ids.append(vf_id)
                return {"fibrechannel": []}
            return None

    monkeypatch.setattr(agent_mod, "BrocadeFOSClient", _FakeClient)
    argv = [
        "--username", "monitoring",
        "--password", "secret",
        "--no-cert-check",
        "--vf-ids", "5",
        "--cache-ttl-static", "300",
        "--sections", "chassis,fcports",
        "switch01",
    ]
    assert agent_mod.main(argv) == 0
    assert agent_mod.main(argv) == 0
    assert requested_vf_ids == [5, 5]


def test_manifest_uses_modern_checkman_path_only() -> None:
    """Checkman pages must live under cmk_addons_plugins and manifest must match all plugin files."""
    import ast
    import os
    from pathlib import Path

    repo_root = Path(__file__).resolve().parent.parent
    manifest = ast.literal_eval((repo_root / "plugin" / "manifest").read_text(encoding="utf-8"))
    files = manifest["files"]

    assert set(files.keys()) == {"cmk_addons_plugins"}
    addon_files = files["cmk_addons_plugins"]
    checkman_entries = [f for f in addon_files if f.startswith("brocade_fos_rest/checkman/")]
    assert len(checkman_entries) == 12
    for rel in addon_files:
        assert (repo_root / "plugin" / rel).is_file(), f"Missing manifest file: {rel}"

    actual_files = {
        p.relative_to(repo_root / "plugin").as_posix()
        for p in (repo_root / "plugin" / "brocade_fos_rest").rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and not p.name.endswith(".pyc")
    }
    assert actual_files == set(addon_files)

    libexec_bin = repo_root / "plugin" / "brocade_fos_rest" / "libexec" / "agent_brocade_fos_rest"
    assert os.access(libexec_bin, os.X_OK), "Special agent entrypoint must be executable"
