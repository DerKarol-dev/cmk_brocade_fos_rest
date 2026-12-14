# Copyright (C) 2026 DerKarol
# SPDX-License-Identifier: GPL-2.0-or-later
"""Shared helpers for Brocade FOS agent-based check plugins."""

from __future__ import annotations

import json
import math
from collections.abc import Mapping
from typing import Any

from cmk.agent_based.v2 import StringTable

ABSENT_STATES = frozenset({"absent", "vacant"})

HARDWARE_DISCOVERY_DEFAULTS: dict[str, bool] = {
    "discover_absent_blades": False,
    "discover_absent_fru": False,
    "discover_absent_sensors": False,
    "discover_offline_vf": False,
}


def parse_json_section(string_table: StringTable) -> Any:
    """Parse a :sep(0) single-line or multi-line JSON agent section."""
    if not string_table:
        return None
    raw = "\n".join(line[0] for line in string_table if line)
    if not raw.strip():
        return None
    try:
        return json.loads(raw)
    except ValueError:
        return None


def parse_json_dict_section(string_table: StringTable) -> dict[str, Any]:
    """Parse a JSON section expecting a top-level JSON object."""
    raw = parse_json_section(string_table)
    return raw if isinstance(raw, dict) else {}


def ensure_dict_list(raw: Any) -> list[dict[str, Any]]:
    """Safely extract a list of dicts from a parsed JSON section."""
    if isinstance(raw, list):
        return [entry for entry in raw if isinstance(entry, dict)]
    if isinstance(raw, dict):
        return [raw]
    return []


def format_fid_item(vf_enabled: bool, fid: int | None, name: str) -> str:
    """Build a collision-free service item name across Virtual Fabrics."""
    if vf_enabled and fid is not None:
        return f"FID {fid} {name}"
    return name


def uw_to_dbm(power_uw: float) -> float | None:
    """Convert optical power from microwatts (µW) to dBm."""
    if power_uw <= 0:
        return None
    return 10.0 * math.log10(power_uw / 1000.0)


def safe_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(parsed):
        return None
    return parsed


def safe_int(value: Any) -> int | None:
    parsed = safe_float(value)
    if parsed is None:
        return None
    return int(parsed)


def safe_bool(value: Any, default: bool = False) -> bool:
    """Safely convert JSON booleans, numeric 0/1, or string booleans ('true'/'false')."""
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        low = value.strip().lower()
        if low in ("true", "1", "yes", "on", "enabled"):
            return True
        if low in ("false", "0", "no", "off", "disabled", ""):
            return False
    return default


def is_absent_state(state_value: Any) -> bool:
    """Return True if a Brocade FRU, blade, or sensor reports absent or vacant."""
    return str(state_value or "").strip().lower() in ABSENT_STATES


def is_switch_offline(sw: Mapping[str, Any]) -> bool:
    """Return True if a Brocade logical switch is offline or administratively disabled."""
    if not sw:
        return False
    op_raw = sw.get("operational-status")
    if isinstance(op_raw, str) and op_raw.strip().lower() == "offline":
        return True
    if safe_int(op_raw) == 3:  # Brocade FOS: 2=online, 3=offline, 7=testing
        return True
    if not safe_bool(sw.get("is-enabled-state"), True):
        return True
    return False
