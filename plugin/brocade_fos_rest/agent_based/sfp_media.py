"""SFP / Media Transceiver check plugin displaying BOTH µW and dBm optical power."""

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
)

from cmk_addons.plugins.brocade_fos_rest.agent_based.common import (
    ensure_dict_list,
    format_fid_item,
    parse_json_section,
    safe_bool,
    safe_float,
    uw_to_dbm,
)


def parse_sfp(string_table: Any) -> dict[str, dict[str, Any]]:
    raw = ensure_dict_list(parse_json_section(string_table))
    if not raw:
        return {}
    parsed: dict[str, dict[str, Any]] = {}
    for entry in raw:
        port_name = str(entry.get("port_name") or "")
        if not port_name:
            continue
        item = format_fid_item(bool(entry.get("vf_enabled", False)), entry.get("fid"), port_name)
        parsed[item] = entry
    return parsed


agent_section_brocade_fos_rest_sfp = AgentSection(
    name="brocade_fos_rest_sfp",
    parse_function=parse_sfp,
)


def discover_sfp(
    params: Mapping[str, Any],
    section: dict[str, dict[str, Any]],
) -> DiscoveryResult:
    discover_persistent = bool(params.get("discover_persistent_disabled", False))
    for item, entry in section.items():
        if safe_bool(entry.get("persistent_disable"), False) and not discover_persistent:
            continue
        yield Service(item=item)


def _switch_fixed_levels(warn: float | None, crit: float | None) -> tuple[str, tuple[float, float]] | None:
    if warn is not None and crit is not None:
        return ("fixed", (warn, crit))
    return None


def _render_optical_power(uw_val: float) -> str:
    dbm = uw_to_dbm(uw_val)
    if dbm is None:
        return f"{uw_val:.1f} µW (-inf dBm)"
    return f"{uw_val:.1f} µW ({dbm:.2f} dBm)"


def _parse_loss_db(value: Any) -> float | None:
    if isinstance(value, str):
        cleaned = value.strip()
        if cleaned.lower().endswith("db"):
            cleaned = cleaned[:-2].strip()
        val = safe_float(cleaned)
    else:
        val = safe_float(value)
    # Brocade uses sentinel values like -99.99 when RDP attenuation is unavailable
    if val is None or val <= -90.0:
        return None
    return val


def _parse_remote_signal_loss(media: Mapping[str, Any]) -> tuple[bool, float | None, float | None]:
    """Parse Brocade media-rdp remote-media-signal-loss(-v2).

    In Brocade FOS REST API, remote-media-signal-loss(-v2) is a container with
    optical cable attenuation in dB (not a boolean alarm):
      - FOS >= 9.2.1: {"up-stream-v2": <float>, "down-stream-v2": <float>}
      - FOS <  9.2.1: {"up-stream": "<float|str>", "down-stream": "<float|str>"}
    Only an explicit boolean True is treated as a signal-loss alert flag.
    """
    raw = media.get("remote-media-signal-loss-v2")
    if raw is None:
        raw = media.get("remote-media-signal-loss")

    if isinstance(raw, bool):
        return raw, None, None

    if isinstance(raw, Mapping):
        up_db = _parse_loss_db(raw.get("up-stream-v2", raw.get("up-stream")))
        down_db = _parse_loss_db(raw.get("down-stream-v2", raw.get("down-stream")))
        return False, up_db, down_db

    return False, None, None


def check_sfp(
    item: str,
    params: Mapping[str, Any],
    section: dict[str, dict[str, Any]],
) -> CheckResult:
    entry = section.get(item)
    if not entry:
        return

    media = entry.get("media", {})
    alias = entry.get("port_alias") or ""
    port_state = str(entry.get("port_state") or "").lower()
    use_hw = bool(params.get("use_switch_thresholds", True))
    ignore_offline = bool(params.get("ignore_offline_ports", True))
    is_offline = port_state == "offline"

    rx_uw = safe_float(media.get("rx-power"))
    tx_uw = safe_float(media.get("tx-power"))
    temp_c = safe_float(media.get("temperature"))
    voltage_mv = safe_float(media.get("voltage"))
    current_ma = safe_float(media.get("current"))

    remote_los, rdp_up_db, rdp_down_db = _parse_remote_signal_loss(media)

    loss_parts: list[str] = []
    if rdp_up_db is not None:
        loss_parts.append(f"Up {rdp_up_db:.2f} dB")
    if rdp_down_db is not None:
        loss_parts.append(f"Down {rdp_down_db:.2f} dB")
    rdp_loss_line = (
        f"\nOptical Link Loss (RDP): {', '.join(loss_parts)}" if loss_parts else ""
    )

    sfp_details = (
        f"Port: {entry.get('port_name', item)}\n"
        f"Port State: {port_state or 'unknown'}\n"
        f"Vendor: {media.get('vendor-name', 'n/a')}\n"
        f"Part Number: {media.get('part-number', 'n/a')}\n"
        f"Serial Number: {media.get('serial-number', 'n/a')}\n"
        f"Wavelength: {media.get('wavelength', 'n/a')} nm\n"
        f"Connector: {media.get('connector', 'n/a')}\n"
        f"Distance: {media.get('media-distance', 'n/a')}"
        f"{rdp_loss_line}"
    )
    if alias:
        yield Result(
            state=State.OK,
            summary=f"[{alias}]",
            details=sfp_details,
        )
    else:
        yield Result(
            state=State.OK,
            notice=f"SFP {media.get('vendor-name', 'n/a')} ({media.get('part-number', 'n/a')})",
            details=sfp_details,
        )

    if remote_los:
        yield Result(
            state=State.CRIT,
            summary="Remote media signal loss detected",
        )

    # RX Optical Power (µW primary + dBm metric & display)
    if rx_uw is not None:
        rx_dbm = uw_to_dbm(rx_uw)
        if rx_dbm is not None:
            yield Metric("brocade_fos_rest_sfp_rx_power_dbm", rx_dbm)

        rx_lower = params.get("rx_power_uw_lower")
        rx_upper = params.get("rx_power_uw_upper")
        if rx_lower is None and use_hw:
            rx_lower = _switch_fixed_levels(
                safe_float(media.get("low-warning-rx-power")),
                safe_float(media.get("low-alarm-rx-power")),
            )
        if rx_upper is None and use_hw:
            rx_upper = _switch_fixed_levels(
                safe_float(media.get("high-warning-rx-power")),
                safe_float(media.get("high-alarm-rx-power")),
            )

        if is_offline and ignore_offline:
            yield Metric("brocade_fos_rest_sfp_rx_power_uw", rx_uw)
            yield Result(state=State.OK, summary=f"RX: {_render_optical_power(rx_uw)} (port offline)")
        else:
            yield from check_levels(
                rx_uw,
                levels_lower=rx_lower,
                levels_upper=rx_upper,
                metric_name="brocade_fos_rest_sfp_rx_power_uw",
                render_func=_render_optical_power,
                label="RX",
            )

    # TX Optical Power (µW primary + dBm metric & display)
    if tx_uw is not None:
        tx_dbm = uw_to_dbm(tx_uw)
        if tx_dbm is not None:
            yield Metric("brocade_fos_rest_sfp_tx_power_dbm", tx_dbm)

        tx_lower = params.get("tx_power_uw_lower")
        tx_upper = params.get("tx_power_uw_upper")
        if tx_lower is None and use_hw:
            tx_lower = _switch_fixed_levels(
                safe_float(media.get("low-warning-tx-power")),
                safe_float(media.get("low-alarm-tx-power")),
            )
        if tx_upper is None and use_hw:
            tx_upper = _switch_fixed_levels(
                safe_float(media.get("high-warning-tx-power")),
                safe_float(media.get("high-alarm-tx-power")),
            )

        if is_offline and ignore_offline:
            yield Metric("brocade_fos_rest_sfp_tx_power_uw", tx_uw)
            yield Result(state=State.OK, summary=f"TX: {_render_optical_power(tx_uw)} (port offline)")
        else:
            yield from check_levels(
                tx_uw,
                levels_lower=tx_lower,
                levels_upper=tx_upper,
                metric_name="brocade_fos_rest_sfp_tx_power_uw",
                render_func=_render_optical_power,
                label="TX",
            )

    # SFP Temperature
    if temp_c is not None:
        t_upper = params.get("temp_upper")
        if t_upper is None and use_hw:
            t_upper = _switch_fixed_levels(
                safe_float(media.get("high-warning-temperature")),
                safe_float(media.get("high-alarm-temperature")),
            )
        yield from check_levels(
            temp_c,
            levels_upper=t_upper,
            metric_name="brocade_fos_rest_sfp_temp",
            render_func=lambda v: f"{v:.1f} °C",
            label="Temp",
        )

    # Laser bias current (mA) & Supply Voltage (V)
    if current_ma is not None:
        yield Metric("brocade_fos_rest_sfp_current", current_ma)
        yield Result(state=State.OK, notice=f"Laser Current: {current_ma:.2f} mA")

    if voltage_mv is not None:
        voltage_v = voltage_mv / 1000.0 if voltage_mv > 100.0 else voltage_mv
        yield Metric("brocade_fos_rest_sfp_voltage", voltage_v)
        yield Result(state=State.OK, notice=f"Supply Voltage: {voltage_v:.2f} V")


check_plugin_brocade_fos_rest_sfp = CheckPlugin(
    name="brocade_fos_rest_sfp",
    service_name="SFP %s",
    discovery_function=discover_sfp,
    discovery_ruleset_name="brocade_fos_rest_fcport_discovery",
    discovery_default_parameters={
        "discover_persistent_disabled": False,
    },
    check_function=check_sfp,
    check_ruleset_name="brocade_fos_rest_sfp",
    check_default_parameters={
        "use_switch_thresholds": True,
        "ignore_offline_ports": True,
        "rx_power_uw_lower": ("fixed", (300.0, 100.0)),
        "tx_power_uw_lower": ("fixed", (300.0, 100.0)),
    },
)
