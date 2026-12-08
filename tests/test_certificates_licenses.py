"""Unit tests for Certificate (incl. TruFOS/verbose/expired) and optional License checks."""

from __future__ import annotations

import datetime as dt
import json

from cmk.agent_based.v2 import Metric, Result, Service, State

from cmk_addons.plugins.brocade_fos_rest.agent_based.certificates import (
    check_certificates,
    check_licenses,
    check_plugin_brocade_fos_rest_certificates,
    check_plugin_brocade_fos_rest_licenses,
    discover_certificates,
    discover_licenses,
    parse_certificates,
    parse_licenses,
)


def _date_offset(days: int) -> dt.date:
    return dt.datetime.now(dt.timezone.utc).date() + dt.timedelta(days=days)


def test_certificates_discovery_skips_empty_and_csr() -> None:
    future_iso = _date_offset(120).isoformat()
    future_openssl = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=180)).strftime(
        "%b %d %H:%M:%S %Y GMT"
    )
    raw = [
        {"certificate-entity": "trufos", "certificate-type": "trufos", "valid-to": future_iso},
        {
            "certificate-entity": "switch",
            "certificate-type": "https",
            "certificate-verbose": f"Issuer: CN=test-ca\nNot After : {future_openssl}\n",
        },
        {"certificate-entity": "syslog", "certificate-type": "syslog", "valid-to": "", "certificate": ""},
        {"certificate-entity": "csr", "certificate-type": "https", "certificate": "-----BEGIN CERTIFICATE REQUEST-----"},
    ]
    section = parse_certificates([[json.dumps(raw)]])
    discovered = list(discover_certificates(section))
    assert discovered == [Service(item="TRUFOS"), Service(item="HTTPS")]


def test_certificates_ok_warn_crit_and_expired() -> None:
    params = check_plugin_brocade_fos_rest_certificates.check_default_parameters
    assert params is not None

    section = {
        "OK_CERT": {"certificate-entity": "https", "valid-to": _date_offset(90).isoformat()},
        "WARN_CERT": {"certificate-entity": "trufos", "valid-to": _date_offset(20).isoformat()},
        "CRIT_CERT": {"certificate-entity": "trufos", "valid-to": _date_offset(5).isoformat()},
        "EXPIRED_CERT": {"certificate-entity": "trufos", "valid-to": _date_offset(-3).isoformat()},
    }

    assert all(r.state == State.OK for r in check_certificates("OK_CERT", params, section) if isinstance(r, Result))
    assert any(r.state == State.WARN for r in check_certificates("WARN_CERT", params, section) if isinstance(r, Result))
    assert any(r.state == State.CRIT for r in check_certificates("CRIT_CERT", params, section) if isinstance(r, Result))

    exp_out = list(check_certificates("EXPIRED_CERT", params, section))
    assert any(isinstance(x, Metric) and x.name == "brocade_fos_rest_cert_days_left" and x.value < 0 for x in exp_out)
    assert any(isinstance(x, Result) and x.state == State.CRIT and "EXPIRED" in x.summary for x in exp_out)


def test_licenses_skips_trufos_and_checks_capacity_and_expiry() -> None:
    params = check_plugin_brocade_fos_rest_licenses.check_default_parameters
    assert params is not None

    raw = [
        {"name": "POD_CAPACITY", "features": {"feature": ["Ports on Demand"]}, "capacity": 96, "consumed": 64},
        {"name": "TRUFOS_CERT", "features": {"feature": ["Trusted FOS Certificate"]}, "expiration-date": _date_offset(5).isoformat()},
        {"name": "TEMP_EVAL", "features": {"feature": ["Fabric Vision"]}, "expiration-date": _date_offset(10).isoformat()},
    ]
    section = parse_licenses([[json.dumps(raw)]])
    assert list(discover_licenses(section)) == [Service(item="POD_CAPACITY"), Service(item="TEMP_EVAL")]

    pod_out = [r for r in check_licenses("POD_CAPACITY", params, section) if isinstance(r, Result)]
    assert pod_out[0].state == State.OK
    assert "Capacity: 64/96" in pod_out[0].summary

    eval_out = [r for r in check_licenses("TEMP_EVAL", params, section) if isinstance(r, Result)]
    assert any(r.state == State.CRIT for r in eval_out)
