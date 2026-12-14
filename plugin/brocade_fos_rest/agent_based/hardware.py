# Copyright (C) 2026 DerKarol
# SPDX-License-Identifier: GPL-2.0-or-later
"""Hardware FRU check plugins: Blades, Power Supplies, Fans, and Temperature Sensors."""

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
    is_absent_state,
    parse_json_section,
    safe_bool,
    safe_float,
    safe_int,
)

# ======================================================================
# 1. Director Blades
# ======================================================================
def parse_blades(string_table: Any) -> dict[str, dict[str, Any]]:
    raw = ensure_dict_list(parse_json_section(string_table))
    if not raw:
        return {}
    parsed: dict[str, dict[str, Any]] = {}
    for idx, b in enumerate(raw, start=1):
        slot_num = b.get("slot-number")
        if slot_num is None:
            slot_num = idx
        parsed[f"Slot {slot_num}"] = b
    return parsed


agent_section_brocade_fos_rest_blades = AgentSection(
    name="brocade_fos_rest_blades",
    parse_function=parse_blades,
)


def discover_blades(
    params: Mapping[str, Any],
    section: dict[str, dict[str, Any]],
) -> DiscoveryResult:
    discover_absent = bool(params.get("discover_absent_blades", False))
    for item, blade in section.items():
        if is_absent_state(blade.get("blade-state")) and not discover_absent:
            continue
        yield Service(item=item)


def check_blades(item: str, section: dict[str, dict[str, Any]]) -> CheckResult:
    blade = section.get(item)
    if not blade:
        return

    raw_state = str(blade.get("blade-state", "unknown")).lower()
    if raw_state in ("enabled", "online", "ok"):
        state = State.OK
    elif raw_state in ("degraded", "marginal", "testing", "disabled", "vacant"):
        state = State.WARN
    else:
        state = State.CRIT

    model = blade.get("model-name") or "unknown"
    btype = blade.get("blade-type") or "blade"
    power = safe_float(blade.get("power-consumption"))
    ports = safe_int(blade.get("fc-port-count"))

    summary = f"{model} ({btype}), State: {raw_state}"
    if ports is not None and ports > 0:
        summary += f", FC Ports: {ports}"
    if power is not None:
        summary += f", Power: {power:.0f} W"
        yield Metric("brocade_fos_rest_blade_power", power)

    yield Result(
        state=state,
        summary=summary,
        details=(
            f"Slot: {blade.get('slot-number')}\n"
            f"Model: {model}\n"
            f"Type: {btype}\n"
            f"Serial: {blade.get('serial-number', 'n/a')}\n"
            f"Part Number: {blade.get('part-number', 'n/a')}\n"
            f"Firmware: {blade.get('firmware-version', 'n/a')}"
        ),
    )


check_plugin_brocade_fos_rest_blades = CheckPlugin(
    name="brocade_fos_rest_blades",
    service_name="Blade %s",
    discovery_function=discover_blades,
    discovery_ruleset_name="brocade_fos_rest_hardware_discovery",
    discovery_default_parameters=dict(HARDWARE_DISCOVERY_DEFAULTS),
    check_function=check_blades,
)


# ======================================================================
# 2. Power Supplies
# ======================================================================
def parse_psu(string_table: Any) -> dict[str, dict[str, Any]]:
    raw = ensure_dict_list(parse_json_section(string_table))
    if not raw:
        return {}
    parsed: dict[str, dict[str, Any]] = {}
    for idx, p in enumerate(raw, start=1):
        unit = p.get("unit-number")
        if unit is None:
            unit = idx
        parsed[str(unit)] = p
    return parsed


agent_section_brocade_fos_rest_psu = AgentSection(
    name="brocade_fos_rest_psu",
    parse_function=parse_psu,
)


def discover_psu(
    params: Mapping[str, Any],
    section: dict[str, dict[str, Any]],
) -> DiscoveryResult:
    discover_absent = bool(params.get("discover_absent_fru", False))
    for item, psu in section.items():
        if is_absent_state(psu.get("operational-state")) and not discover_absent:
            continue
        yield Service(item=item)


def check_psu(item: str, params: Mapping[str, Any], section: dict[str, dict[str, Any]]) -> CheckResult:
    psu = section.get(item)
    if not psu:
        return

    op_state = str(psu.get("operational-state", "unknown")).lower()
    if op_state == "ok":
        state = State.OK
    elif op_state in ("degraded", "warning", "below-minimum", "above-maximum"):
        state = State.WARN
    else:
        state = State.CRIT

    yield Result(
        state=state,
        summary=f"State: {op_state}",
        details=(
            f"Unit: {item}\n"
            f"Part Number: {psu.get('part-number', 'n/a')}\n"
            f"Serial Number: {psu.get('serial-number', 'n/a')}\n"
            f"Source: {psu.get('power-source', 'n/a')}\n"
            f"Airflow: {psu.get('airflow-direction', 'n/a')}"
        ),
    )

    power_usage_obj = psu.get("power-usage")
    power_used = (
        safe_float(power_usage_obj.get("power-consumption"))
        if isinstance(power_usage_obj, dict)
        else safe_float(psu.get("power-consumption"))
    )
    power_max = safe_float(psu.get("power-production"))
    voltage = safe_float(psu.get("input-voltage"))
    temp = safe_float(psu.get("temperature"))

    if power_used is not None:
        yield Metric("brocade_fos_rest_psu_power", power_used)
        if power_max and power_max > 0:
            load_pct = (power_used / power_max) * 100.0
            yield from check_levels(
                load_pct,
                levels_upper=params.get("load_levels"),
                metric_name="brocade_fos_rest_psu_load",
                render_func=render.percent,
                label=f"Load ({power_used:.0f}/{power_max:.0f} W)",
                boundaries=(0.0, 100.0),
            )
        else:
            yield Result(state=State.OK, summary=f"Power: {power_used:.0f} W")

    if voltage is not None:
        yield Metric("brocade_fos_rest_psu_voltage", voltage)
        yield Result(state=State.OK, summary=f"Voltage: {voltage:.1f} V")

    if temp is not None and safe_bool(psu.get("temperature-sensor-supported"), True):
        yield from check_levels(
            temp,
            levels_upper=params.get("temp_levels"),
            metric_name="temp",
            render_func=lambda v: f"{v:.1f} °C",
            label="Temp",
        )


check_plugin_brocade_fos_rest_psu = CheckPlugin(
    name="brocade_fos_rest_psu",
    service_name="PSU %s",
    discovery_function=discover_psu,
    discovery_ruleset_name="brocade_fos_rest_hardware_discovery",
    discovery_default_parameters=dict(HARDWARE_DISCOVERY_DEFAULTS),
    check_function=check_psu,
    check_ruleset_name="brocade_fos_rest_psu",
    check_default_parameters={
        "load_levels": ("fixed", (80.0, 90.0)),
        "temp_levels": ("fixed", (55.0, 65.0)),
    },
)


# ======================================================================
# 3. Fans
# ======================================================================
def parse_fans(string_table: Any) -> dict[str, dict[str, Any]]:
    raw = ensure_dict_list(parse_json_section(string_table))
    if not raw:
        return {}
    parsed: dict[str, dict[str, Any]] = {}
    for idx, f in enumerate(raw, start=1):
        unit = f.get("unit-number")
        if unit is None:
            unit = idx
        parsed[str(unit)] = f
    return parsed


agent_section_brocade_fos_rest_fans = AgentSection(
    name="brocade_fos_rest_fans",
    parse_function=parse_fans,
)


def discover_fans(
    params: Mapping[str, Any],
    section: dict[str, dict[str, Any]],
) -> DiscoveryResult:
    discover_absent = bool(params.get("discover_absent_fru", False))
    for item, fan in section.items():
        if is_absent_state(fan.get("operational-state")) and not discover_absent:
            continue
        yield Service(item=item)


def check_fans(item: str, params: Mapping[str, Any], section: dict[str, dict[str, Any]]) -> CheckResult:
    fan = section.get(item)
    if not fan:
        return

    op_state = str(fan.get("operational-state", "unknown")).lower()
    if op_state == "ok":
        state = State.OK
    elif op_state in ("below-minimum", "above-maximum", "warning", "degraded"):
        state = State.WARN
    else:
        state = State.CRIT

    airflow = fan.get("airflow-direction", "n/a")
    yield Result(
        state=state,
        summary=f"State: {op_state}",
        details=(
            f"Unit: {item}\n"
            f"Part Number: {fan.get('part-number', 'n/a')}\n"
            f"Serial Number: {fan.get('serial-number', 'n/a')}\n"
            f"Airflow: {airflow}"
        ),
    )

    speed = safe_int(fan.get("speed"))
    if speed is not None:
        yield from check_levels(
            speed,
            levels_lower=params.get("levels_lower"),
            levels_upper=params.get("levels_upper"),
            metric_name="fan",
            render_func=lambda v: f"{int(v)} RPM",
            label="Speed",
        )


check_plugin_brocade_fos_rest_fans = CheckPlugin(
    name="brocade_fos_rest_fans",
    service_name="Fan %s",
    discovery_function=discover_fans,
    discovery_ruleset_name="brocade_fos_rest_hardware_discovery",
    discovery_default_parameters=dict(HARDWARE_DISCOVERY_DEFAULTS),
    check_function=check_fans,
    check_ruleset_name="brocade_fos_rest_fan",
    check_default_parameters={
        "levels_lower": ("fixed", (2500, 1500)),
        "levels_upper": ("fixed", (12000, 14000)),
    },
)


# ======================================================================
# 4. Temperature Sensors
# ======================================================================
def parse_sensors(string_table: Any) -> dict[str, dict[str, Any]]:
    raw = ensure_dict_list(parse_json_section(string_table))
    if not raw:
        return {}
    parsed: dict[str, dict[str, Any]] = {}
    for idx, s in enumerate(raw, start=1):
        category = str(s.get("category", "temperature")).lower()
        if category != "temperature" and "temperature" not in s:
            continue
        slot = s.get("slot-number")
        sid = s.get("id")
        if sid is None:
            sid = idx
        item = f"Slot {slot} Sensor {sid}" if slot is not None else f"Sensor {sid}"
        parsed[item] = s
    return parsed


agent_section_brocade_fos_rest_sensors = AgentSection(
    name="brocade_fos_rest_sensors",
    parse_function=parse_sensors,
)


def discover_sensors(
    params: Mapping[str, Any],
    section: dict[str, dict[str, Any]],
) -> DiscoveryResult:
    discover_absent = bool(params.get("discover_absent_sensors", False))
    for item, sensor in section.items():
        if is_absent_state(sensor.get("state")) and not discover_absent:
            continue
        yield Service(item=item)


def check_sensors(item: str, params: Mapping[str, Any], section: dict[str, dict[str, Any]]) -> CheckResult:
    sensor = section.get(item)
    if not sensor:
        return

    raw_state = str(sensor.get("state", "unknown")).lower()
    if raw_state in ("ok", "nominal"):
        hw_state = State.OK
    elif raw_state in ("warning", "marginal", "above-maximum", "below-minimum"):
        hw_state = State.WARN
    else:
        hw_state = State.CRIT

    if hw_state != State.OK:
        yield Result(state=hw_state, summary=f"Hardware state: {raw_state}")

    temp = safe_float(sensor.get("temperature"))
    if temp is not None:
        yield from check_levels(
            temp,
            levels_upper=params.get("levels_upper"),
            levels_lower=params.get("levels_lower"),
            metric_name="temp",
            render_func=lambda v: f"{v:.1f} °C",
            label="Temperature",
        )
    elif hw_state == State.OK:
        yield Result(state=State.OK, summary=f"State: {raw_state}")


check_plugin_brocade_fos_rest_sensors = CheckPlugin(
    name="brocade_fos_rest_sensors",
    service_name="Temp %s",
    discovery_function=discover_sensors,
    discovery_ruleset_name="brocade_fos_rest_hardware_discovery",
    discovery_default_parameters=dict(HARDWARE_DISCOVERY_DEFAULTS),
    check_function=check_sensors,
    check_ruleset_name="brocade_fos_rest_sensor",
    check_default_parameters={
        "levels_upper": ("fixed", (65.0, 75.0)),
        "levels_lower": ("fixed", (5.0, 0.0)),
    },
)
