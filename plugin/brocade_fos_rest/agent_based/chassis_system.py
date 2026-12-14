# Copyright (C) 2026 DerKarol
# SPDX-License-Identifier: GPL-2.0-or-later
"""Chassis, HA, System Resources, and Logical Switch check plugins."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from cmk.agent_based.v2 import (
    AgentSection,
    CheckPlugin,
    CheckResult,
    DiscoveryResult,
    Metric,
    Result,
    Service,
    State,
    check_levels,
    render,
)

from cmk_addons.plugins.brocade_fos_rest.agent_based.common import (
    HARDWARE_DISCOVERY_DEFAULTS,
    ensure_dict_list,
    format_fid_item,
    is_switch_offline,
    parse_json_dict_section,
    parse_json_section,
    safe_bool,
    safe_float,
    safe_int,
)

# ======================================================================
# 1. Chassis Info
# ======================================================================
agent_section_brocade_fos_rest_chassis = AgentSection(
    name="brocade_fos_rest_chassis",
    parse_function=parse_json_dict_section,
)


def discover_chassis(section: dict[str, Any]) -> DiscoveryResult:
    if section and section.get("chassis"):
        yield Service()


def check_chassis(section: dict[str, Any]) -> CheckResult:
    chassis = section.get("chassis", {})
    if not chassis:
        return
    product = chassis.get("product-name") or "Brocade Switch"
    fos = chassis.get("fos-version") or chassis.get("firmware-version") or "unknown"
    serial = chassis.get("serial-number") or chassis.get("vendor-serial-number") or "unknown"
    wwn = chassis.get("chassis-wwn") or "unknown"
    api_ver = section.get("api_version") or "unknown"
    vf_enabled = section.get("vf_enabled", False)
    fids = section.get("fids", [])

    vf_text = f"VF enabled (FIDs: {', '.join(str(f) for f in fids)})" if vf_enabled else "VF disabled"
    yield Result(
        state=State.OK,
        summary=f"{product}, FOS {fos}, S/N: {serial}, {vf_text}",
        details=(
            f"Product: {product}\n"
            f"Chassis Name: {chassis.get('chassis-user-friendly-name', 'unknown')}\n"
            f"FOS Version: {fos}\n"
            f"REST API Version: {api_ver}\n"
            f"Serial Number: {serial}\n"
            f"Part Number: {chassis.get('part-number', 'unknown')}\n"
            f"Chassis WWN: {wwn}\n"
            f"Virtual Fabrics: {vf_text}"
        ),
    )


check_plugin_brocade_fos_rest_chassis = CheckPlugin(
    name="brocade_fos_rest_chassis",
    service_name="Chassis",
    discovery_function=discover_chassis,
    check_function=check_chassis,
)


# ======================================================================
# 2. HA / Redundancy Status
# ======================================================================
agent_section_brocade_fos_rest_ha = AgentSection(
    name="brocade_fos_rest_ha",
    parse_function=parse_json_dict_section,
)


def discover_ha(section: dict[str, Any]) -> DiscoveryResult:
    if section:
        yield Service()


def check_ha(section: dict[str, Any]) -> CheckResult:
    if not section:
        return

    ha_enabled = safe_bool(section.get("ha-enabled"), False)
    active_cp = section.get("active-cp", "unknown")
    standby_cp = section.get("standby-cp")

    if not ha_enabled:
        yield Result(
            state=State.OK,
            summary=f"HA not enabled (single CP: {active_cp})",
        )
        return

    heartbeat = safe_bool(section.get("heartbeat-up"), False)
    synced = safe_bool(section.get("ha-synchronized"), False)
    standby_health = str(section.get("standby-health", "unknown")).lower()

    yield Result(
        state=State.OK if heartbeat else State.CRIT,
        summary=f"Active: {active_cp}, Standby: {standby_cp or 'n/a'}, Heartbeat: {'up' if heartbeat else 'DOWN'}",
    )
    yield Result(
        state=State.OK if synced else State.CRIT,
        summary=f"Synchronized: {'yes' if synced else 'NO'}",
    )
    if standby_health != "unknown":
        st_state = State.OK if standby_health == "healthy" else (
            State.WARN if standby_health in ("degraded", "marginal") else State.CRIT
        )
        yield Result(state=st_state, summary=f"Standby health: {standby_health}")


check_plugin_brocade_fos_rest_ha = CheckPlugin(
    name="brocade_fos_rest_ha",
    service_name="HA Status",
    discovery_function=discover_ha,
    check_function=check_ha,
)


# ======================================================================
# 3. System Resources (CPU / Memory / Flash)
# ======================================================================
agent_section_brocade_fos_rest_system = AgentSection(
    name="brocade_fos_rest_system",
    parse_function=parse_json_dict_section,
)


def discover_system(section: dict[str, Any]) -> DiscoveryResult:
    if section:
        yield Service()


def check_system(params: Mapping[str, Any], section: dict[str, Any]) -> CheckResult:
    if not section:
        return

    cpu = safe_float(section.get("cpu-usage"))
    mem = safe_float(section.get("memory-usage"))
    flash = safe_float(section.get("flash-usage"))

    if cpu is not None:
        yield from check_levels(
            cpu,
            levels_upper=params.get("cpu_levels"),
            metric_name="brocade_fos_rest_cpu_util",
            render_func=render.percent,
            label="CPU",
            boundaries=(0.0, 100.0),
        )
    if mem is not None:
        yield from check_levels(
            mem,
            levels_upper=params.get("memory_levels"),
            metric_name="brocade_fos_rest_mem_util",
            render_func=render.percent,
            label="Memory",
            boundaries=(0.0, 100.0),
        )
    if flash is not None:
        yield from check_levels(
            flash,
            levels_upper=params.get("flash_levels"),
            metric_name="brocade_fos_rest_flash_util",
            render_func=render.percent,
            label="Flash",
            boundaries=(0.0, 100.0),
        )


check_plugin_brocade_fos_rest_system = CheckPlugin(
    name="brocade_fos_rest_system",
    service_name="System Resources",
    discovery_function=discover_system,
    check_function=check_system,
    check_ruleset_name="brocade_fos_rest_system",
    check_default_parameters={
        "cpu_levels": ("fixed", (75.0, 90.0)),
        "memory_levels": ("fixed", (80.0, 90.0)),
        "flash_levels": ("fixed", (80.0, 90.0)),
    },
)


# ======================================================================
# 4. Logical Switch & Fabric Status
# ======================================================================
def parse_switches(string_table: Any) -> dict[str, dict[str, Any]]:
    raw = ensure_dict_list(parse_json_section(string_table))
    if not raw:
        return {}
    parsed: dict[str, dict[str, Any]] = {}
    for entry in raw:
        vf_enabled = bool(entry.get("vf_enabled", False))
        fid = entry.get("fid")
        sw = entry.get("switch")
        if not isinstance(sw, dict):
            sw = {}
        sw_name = str(sw.get("user-friendly-name") or sw.get("name") or "Switch")
        item = format_fid_item(vf_enabled, fid, sw_name)
        parsed[item] = entry
    return parsed


agent_section_brocade_fos_rest_switches = AgentSection(
    name="brocade_fos_rest_switches",
    parse_function=parse_switches,
)


def discover_switches(
    params: Mapping[str, Any],
    section: dict[str, dict[str, Any]],
) -> DiscoveryResult:
    discover_offline_vf = bool(params.get("discover_offline_vf", False))
    for item, entry in section.items():
        vf_enabled = bool(entry.get("vf_enabled", False))
        sw = entry.get("switch", {})
        if vf_enabled and is_switch_offline(sw) and not discover_offline_vf:
            continue
        yield Service(item=item)


_SW_OP_STATUS = {
    2: ("online", State.OK),
    3: ("offline", State.CRIT),
    7: ("testing", State.WARN),
}
_SW_OP_STR_MAP = {
    "online": 2,
    "offline": 3,
    "testing": 7,
}


def check_switches(item: str, section: dict[str, dict[str, Any]]) -> CheckResult:
    entry = section.get(item)
    if not entry:
        return
    raw_sw = entry.get("switch")
    sw = raw_sw if isinstance(raw_sw, dict) else {}
    raw_members = entry.get("fabric_members")
    members = [m for m in raw_members if isinstance(m, dict)] if isinstance(raw_members, list) else []

    op_raw = sw.get("operational-status")
    op_code = safe_int(op_raw)
    if op_code is None and isinstance(op_raw, str):
        op_code = _SW_OP_STR_MAP.get(op_raw.strip().lower())
    op_label, op_state = _SW_OP_STATUS.get(op_code or -1, (f"state({op_raw})", State.WARN))
    domain_id = sw.get("domain-id", "?")
    fabric_name = sw.get("fabric-user-friendly-name") or "n/a"
    principal = "Principal" if safe_bool(sw.get("principal"), False) else "Subordinate"
    uptime = safe_float(sw.get("up-time"))
    wwn = sw.get("name", "unknown")
    member_names = [
        f"{m.get('switch-user-friendly-name', m.get('name', '?'))} (Domain {m.get('domain-id', '?')})"
        for m in members
    ]

    summary_parts = [
        f"Status: {op_label}",
        f"Domain: {domain_id}",
        f"Role: {principal}",
        f"Fabric: {fabric_name} ({len(members)} switches)",
    ]
    if uptime is not None:
        summary_parts.append(f"Uptime: {render.timespan(uptime)}")
        yield Metric("uptime", uptime)

    yield Result(
        state=op_state,
        summary=", ".join(summary_parts),
        details=(
            f"Switch WWN: {wwn}\n"
            f"FCID: {sw.get('fcid-hex', 'n/a')}\n"
            f"Firmware: {sw.get('firmware-version', 'n/a')}\n"
            f"Fabric Members: {', '.join(member_names) if member_names else 'none'}"
        ),
    )


check_plugin_brocade_fos_rest_switches = CheckPlugin(
    name="brocade_fos_rest_switches",
    service_name="Switch %s",
    discovery_function=discover_switches,
    discovery_ruleset_name="brocade_fos_rest_hardware_discovery",
    discovery_default_parameters=dict(HARDWARE_DISCOVERY_DEFAULTS),
    check_function=check_switches,
)
