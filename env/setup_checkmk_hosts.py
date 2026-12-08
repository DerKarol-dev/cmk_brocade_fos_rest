#!/usr/bin/env python3
"""Configure brocade-sim-91 and brocade-sim-92 in Checkmk 2.5 via REST API."""

from __future__ import annotations

import os
import pathlib
import sys
import uuid
import requests

API_BASE = "http://127.0.0.1:5000/cmk/check_mk/api/1.0"
SECRET_PATH = pathlib.Path(os.path.expanduser("~/var/check_mk/web/automation/automation.secret"))


def _get_session() -> requests.Session:
    session = requests.Session()
    session.headers.update({"Accept": "application/json", "Content-Type": "application/json"})
    if SECRET_PATH.exists():
        secret = SECRET_PATH.read_text(encoding="utf-8").strip()
        session.headers["Authorization"] = f"Bearer automation {secret}"
        return session
    session.auth = ("cmkadmin", "cmkadmin")
    return session


def _create_host(session: requests.Session, host_name: str, alias: str) -> None:
    check = session.get(f"{API_BASE}/objects/host_config/{host_name}")
    if check.status_code == 200:
        print(f"Host '{host_name}' already exists.")
        return

    payload = {
        "folder": "/",
        "host_name": host_name,
        "attributes": {
            "alias": alias,
            "tag_agent": "special-agents",
            "tag_snmp_ds": "no-snmp",
        },
    }
    resp = session.post(f"{API_BASE}/domain-types/host_config/collections/all", json=payload)
    if resp.status_code not in (200, 201):
        raise RuntimeError(f"Failed creating host {host_name}: {resp.status_code} {resp.text}")
    print(f"Created host '{host_name}' ({alias}).")


def _delete_legacy_rules(session: requests.Session) -> None:
    existing = session.get(
        f"{API_BASE}/domain-types/rule/collections/all",
        params={"ruleset_name": "special_agents:brocade_fos"},
    )
    if existing.status_code != 200:
        return
    for rule in existing.json().get("value", []):
        rule_id = rule.get("id")
        if rule_id:
            del_resp = session.delete(f"{API_BASE}/objects/rule/{rule_id}")
            if del_resp.status_code in (200, 204):
                print(f"Removed legacy rule 'special_agents:brocade_fos' ({rule_id}).")


def _ensure_special_agent_rule(session: requests.Session) -> None:
    existing = session.get(
        f"{API_BASE}/domain-types/rule/collections/all",
        params={"ruleset_name": "special_agents:brocade_fos_rest"},
    )
    if existing.status_code == 200:
        rules = existing.json().get("value", [])
        if rules:
            print(
                f"Special agent rule 'special_agents:brocade_fos_rest' already exists ({len(rules)} rule(s))."
            )
            return

    pw_uuid = str(uuid.uuid4())
    value_raw = repr(
        {
            "username": "monitoring",
            "password": ("cmk_postprocessed", "explicit_password", (pw_uuid, "brocade123")),
            "protocol": "https",
            "port": 443,
            "verify_ssl": False,
            "timeout": 15,
        }
    )

    payload = {
        "ruleset": "special_agents:brocade_fos_rest",
        "folder": "/",
        "properties": {
            "description": "Brocade FOS REST API Simulators (9.1 & 9.2)",
            "disabled": False,
        },
        "value_raw": value_raw,
        "conditions": {
            "host_name": {
                "match_on": ["brocade-sim-91", "brocade-sim-92"],
                "operator": "one_of",
            }
        },
    }
    resp = session.post(f"{API_BASE}/domain-types/rule/collections/all", json=payload)
    if resp.status_code not in (200, 201):
        raise RuntimeError(f"Failed creating rule: {resp.status_code} {resp.text}")
    print("Created special agent rule 'special_agents:brocade_fos_rest'.")


def _activate_changes(session: requests.Session) -> None:
    resp = session.post(
        f"{API_BASE}/domain-types/activation_run/actions/activate-changes/invoke",
        headers={"If-Match": "*"},
        json={"sites": ["cmk"], "force_foreign_changes": True},
    )
    if resp.status_code in (200, 204):
        print("Activated Checkmk changes.")
    elif resp.status_code == 422 and "no changes" in resp.text.lower():
        print("No pending changes to activate.")
    else:
        print(f"Activation response ({resp.status_code}): {resp.text[:300]}")


def main() -> int:
    session = _get_session()
    _create_host(session, "brocade-sim-91", "Brocade G720 (FOS 9.1.1c Simulator)")
    _create_host(session, "brocade-sim-92", "Brocade X7-4 Director (FOS 9.2.1a Simulator)")
    _delete_legacy_rules(session)
    _ensure_special_agent_rule(session)
    _activate_changes(session)
    return 0


if __name__ == "__main__":
    sys.exit(main())
