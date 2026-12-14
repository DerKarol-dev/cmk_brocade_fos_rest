# Copyright (C) 2026 DerKarol
# SPDX-License-Identifier: GPL-2.0-or-later
"""Fibre Channel Port check plugin (status, throughput, frames, and error rates)."""

from __future__ import annotations

import time
from collections.abc import Mapping
from typing import Any

from cmk.agent_based.v2 import (
    AgentSection,
    CheckPlugin,
    CheckResult,
    DiscoveryResult,
    GetRateError,
    Metric,
    Result,
    Service,
    State,
    check_levels,
    get_rate,
    get_value_store,
    render,
)

from cmk_addons.plugins.brocade_fos_rest.agent_based.common import (
    ensure_dict_list,
    format_fid_item,
    parse_json_section,
    safe_bool,
    safe_float,
    safe_int,
)

_PORT_OP_INT_MAP: dict[int, str] = {
    2: "online",
    3: "offline",
    5: "faulty",
    6: "testing",
}


def _port_op_status(port: Mapping[str, Any], default: str = "unknown") -> str:
    raw_str = str(port.get("operational-status-string") or "").strip().lower()
    if raw_str:
        return raw_str
    op_raw = port.get("operational-status")
    if isinstance(op_raw, str) and op_raw.strip() and not op_raw.strip().isdigit():
        return op_raw.strip().lower()
    op_int = safe_int(op_raw)
    if op_int is not None and op_int in _PORT_OP_INT_MAP:
        return _PORT_OP_INT_MAP[op_int]
    return default


def _is_persistent_disabled(port: Mapping[str, Any]) -> bool:
    if "persistent-disable-v2" in port:
        return safe_bool(port.get("persistent-disable-v2"), False)
    return safe_bool(port.get("persistent-disable"), False)


def _is_trunk_port(port: Mapping[str, Any]) -> bool:
    if "trunk-port-enabled-v2" in port:
        return safe_bool(port.get("trunk-port-enabled-v2"), False)
    return safe_bool(port.get("trunk-port-enabled"), False)


def parse_fcports(string_table: Any) -> dict[str, dict[str, Any]]:
    raw = ensure_dict_list(parse_json_section(string_table))
    if not raw:
        return {}
    parsed: dict[str, dict[str, Any]] = {}
    for entry in raw:
        port = entry.get("port")
        if not isinstance(port, dict):
            continue
        pname = str(port.get("name", ""))
        if not pname:
            continue
        item = format_fid_item(bool(entry.get("vf_enabled", False)), entry.get("fid"), pname)
        parsed[item] = entry
    return parsed


agent_section_brocade_fos_rest_fcports = AgentSection(
    name="brocade_fos_rest_fcports",
    parse_function=parse_fcports,
)


def discover_fcports(
    params: Mapping[str, Any],
    section: dict[str, dict[str, Any]],
) -> DiscoveryResult:
    discover_persistent = bool(params.get("discover_persistent_disabled", False))
    for item, entry in section.items():
        port = entry.get("port", {})
        phys = str(port.get("physical-state", "")).lower().replace("_", "-")
        op = _port_op_status(port, default="")
        persistent_disabled = _is_persistent_disabled(port)

        # Persistent disabled ports are excluded by default (opt-in via discovery rule)
        if persistent_disabled and not discover_persistent:
            continue

        # Skip empty unpopulated slots without SFP
        if phys == "no-module" and op == "offline":
            continue

        yield Service(item=item)


def _format_fc_speed(speed_bps: int | None) -> str:
    if not speed_bps or speed_bps <= 0:
        return "0 G"
    gbps = speed_bps / 1_000_000_000.0
    if gbps >= 1.0:
        return f"{gbps:.0f} G"
    return f"{speed_bps} bps"


def check_fcports(
    item: str,
    params: Mapping[str, Any],
    section: dict[str, dict[str, Any]],
) -> CheckResult:
    entry = section.get(item)
    if not entry:
        return

    port = entry.get("port", {})
    stats = entry.get("stats", {})

    op_str = _port_op_status(port, default="unknown")
    phys_str = str(port.get("physical-state", "unknown")).lower()
    phys_norm = phys_str.replace("_", "-")
    is_enabled = safe_bool(port.get("is-enabled-state"), True)
    is_persistent_disabled = _is_persistent_disabled(port)
    is_trunk_port = _is_trunk_port(port)
    alias = str(port.get("user-friendly-name", "")).strip()
    ptype = str(port.get("port-type-string", "unknown"))
    speed = safe_int(port.get("speed")) or 0
    max_speed = safe_int(port.get("max-speed")) or 0
    neighbor_obj = port.get("neighbor")
    raw_wwn = neighbor_obj.get("wwn") if isinstance(neighbor_obj, dict) else None
    if isinstance(raw_wwn, str):
        neighbors = [raw_wwn.strip()] if raw_wwn.strip() else []
    elif isinstance(raw_wwn, list):
        neighbors = [str(w).strip() for w in raw_wwn if w]
    else:
        neighbors = []

    state_disabled = State(int(params.get("state_disabled", 2)))  # Default CRIT
    state_no_light = State(int(params.get("state_no_light", 1)))  # Default WARN

    if op_str == "online":
        port_state = State.OK
    elif is_enabled is False or phys_norm == "disabled":
        port_state = state_disabled
    elif phys_norm in ("no-light", "no-sigdet"):
        port_state = state_no_light
    elif op_str == "offline":
        port_state = State.WARN if params.get("warn_on_offline", False) else State.OK
    elif op_str in ("testing", "in-sync"):
        port_state = State.WARN
    else:
        # faulty, laser-flt, port-fault, mod-inv, unknown
        port_state = State.CRIT

    status_detail = phys_str
    if is_persistent_disabled:
        status_detail = f"{phys_str}, persistent-disabled"
    elif is_enabled is False and phys_norm != "disabled":
        status_detail = f"{phys_str}, disabled"

    header_parts = []
    if alias:
        header_parts.append(f"[{alias}]")
    header_parts.append(f"Status: {op_str} ({status_detail})")
    header_parts.append(f"Type: {ptype}")
    header_parts.append(f"Speed: {_format_fc_speed(speed)}")

    yield Result(
        state=port_state,
        summary=", ".join(header_parts),
        details=(
            f"Port: {port.get('name', item)}\n"
            f"Switch: {entry.get('switch_name', 'n/a')}\n"
            f"Alias: {alias or 'n/a'}\n"
            f"Operational Status: {op_str}\n"
            f"Physical State: {phys_str}\n"
            f"Enabled: {is_enabled}\n"
            f"Persistent Disabled: {is_persistent_disabled}\n"
            f"Port Type: {ptype}\n"
            f"Speed: {_format_fc_speed(speed)} (Max: {_format_fc_speed(max_speed)})\n"
            f"Trunk Port: {is_trunk_port}\n"
            f"Neighbor WWN: {', '.join(neighbors) if neighbors else 'none'}"
        ),
    )

    if not stats:
        return

    now = time.time()
    value_store = get_value_store()

    def _counter_rate(key: str, counter_val: float | None) -> float | None:
        if counter_val is None:
            return None
        try:
            return get_rate(
                value_store,
                f"brocade_fos_rest_fcport.{item}.{key}",
                now,
                counter_val,
                raise_overflow=True,
            )
        except GetRateError:
            return None

    in_octets = safe_float(stats.get("in-octets"))
    out_octets = safe_float(stats.get("out-octets"))
    in_frames = safe_float(stats.get("in-frames"))
    out_frames = safe_float(stats.get("out-frames"))

    # Prefer counter-derived rate, fall back to switch-reported in-rate / out-rate on first cycle
    in_bps = _counter_rate("in_octets", in_octets)
    if in_bps is None:
        in_bps = safe_float(stats.get("in-rate"))
    out_bps = _counter_rate("out_octets", out_octets)
    if out_bps is None:
        out_bps = safe_float(stats.get("out-rate"))

    if in_bps is not None:
        yield Metric("brocade_fos_rest_fc_in_bytes", in_bps)
        yield Result(state=State.OK, summary=f"In: {render.iobandwidth(in_bps)}")
    if out_bps is not None:
        yield Metric("brocade_fos_rest_fc_out_bytes", out_bps)
        yield Result(state=State.OK, summary=f"Out: {render.iobandwidth(out_bps)}")

    if speed > 0 and in_bps is not None and out_bps is not None:
        # Fibre Channel effective payload rate is ~100 MB/s per nominal Gbps
        # (8G ≈ 800 MB/s, 16G ≈ 1600 MB/s, 32G ≈ 3200 MB/s, 64G ≈ 6400 MB/s)
        max_bytes_sec = speed / 10.0
        peak_util = (max(in_bps, out_bps) / max_bytes_sec) * 100.0
        yield from check_levels(
            peak_util,
            levels_upper=params.get("utilization_levels"),
            metric_name="brocade_fos_rest_fc_util",
            render_func=render.percent,
            label="Peak Util",
            boundaries=(0.0, 100.0),
        )

    in_fps = _counter_rate("in_frames", in_frames)
    out_fps = _counter_rate("out_frames", out_frames)
    if in_fps is not None:
        yield Metric("brocade_fos_rest_fc_in_frames", in_fps)
    if out_fps is not None:
        yield Metric("brocade_fos_rest_fc_out_frames", out_fps)

    # Error counter rates
    crc_rate = _counter_rate("crc", safe_float(stats.get("crc-errors")))
    c3_rate = _counter_rate("c3_discards", safe_float(stats.get("class-3-discards")))
    lf_rate = _counter_rate("link_failures", safe_float(stats.get("link-failures")))
    los_rate = _counter_rate("loss_of_sync", safe_float(stats.get("loss-of-sync")))
    enc_rate = _counter_rate("enc_errors", safe_float(stats.get("encoding-disparity-errors")))
    bb_rate = _counter_rate("bb_credit_zero", safe_float(stats.get("bb-credit-zero")))

    if crc_rate is not None:
        yield from check_levels(
            crc_rate,
            levels_upper=params.get("crc_error_rate"),
            metric_name="brocade_fos_rest_fc_crc_errors",
            render_func=lambda v: f"{v:.2f}/s",
            label="CRC errors",
            notice_only=True,
        )
    if c3_rate is not None:
        yield from check_levels(
            c3_rate,
            levels_upper=params.get("c3_discard_rate"),
            metric_name="brocade_fos_rest_fc_c3_discards",
            render_func=lambda v: f"{v:.2f}/s",
            label="C3 discards",
            notice_only=True,
        )
    if lf_rate is not None:
        yield from check_levels(
            lf_rate,
            levels_upper=params.get("link_failure_rate"),
            metric_name="brocade_fos_rest_fc_link_failures",
            render_func=lambda v: f"{v:.2f}/s",
            label="Link failures",
            notice_only=True,
        )
    if los_rate is not None:
        yield Metric("brocade_fos_rest_fc_loss_of_sync", los_rate)
    if enc_rate is not None:
        yield Metric("brocade_fos_rest_fc_enc_errors", enc_rate)
    if bb_rate is not None:
        yield Metric("brocade_fos_rest_fc_bb_credit_zero", bb_rate)


check_plugin_brocade_fos_rest_fcports = CheckPlugin(
    name="brocade_fos_rest_fcports",
    service_name="FC Port %s",
    discovery_function=discover_fcports,
    discovery_ruleset_name="brocade_fos_rest_fcport_discovery",
    discovery_default_parameters={
        "discover_persistent_disabled": False,
    },
    check_function=check_fcports,
    check_ruleset_name="brocade_fos_rest_fcport",
    check_default_parameters={
        "crc_error_rate": ("fixed", (0.1, 1.0)),
        "c3_discard_rate": ("fixed", (0.1, 1.0)),
        "link_failure_rate": ("fixed", (0.05, 0.2)),
        "utilization_levels": ("fixed", (80.0, 90.0)),
        "state_disabled": 2,
        "state_no_light": 1,
        "warn_on_offline": False,
    },
)
