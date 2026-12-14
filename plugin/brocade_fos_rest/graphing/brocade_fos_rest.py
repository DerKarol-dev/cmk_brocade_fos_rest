# Copyright (C) 2026 DerKarol
# SPDX-License-Identifier: GPL-2.0-or-later
"""Metrics, graphs, and perfometers for Brocade FOS REST API monitoring."""

from __future__ import annotations

from cmk.graphing.v1 import Title
from cmk.graphing.v1.graphs import Bidirectional, Graph, MinimalRange
from cmk.graphing.v1.metrics import (
    AutoPrecision,
    Color,
    DecimalNotation,
    IECNotation,
    Metric,
    SINotation,
    StrictPrecision,
    Unit,
)
from cmk.graphing.v1.perfometers import (
    Bidirectional as BidirectionalPerfometer,
    Closed,
    FocusRange,
    Open,
    Perfometer,
)

# ----------------------------------------------------------------------
# Units
# ----------------------------------------------------------------------
UNIT_PERCENT = Unit(DecimalNotation("%"), AutoPrecision(1))
UNIT_MICROWATT = Unit(DecimalNotation("µW"), StrictPrecision(1))
UNIT_DBM = Unit(DecimalNotation("dBm"), StrictPrecision(2))
UNIT_CELSIUS = Unit(DecimalNotation("°C"), StrictPrecision(1))
UNIT_MILLIAMP = Unit(DecimalNotation("mA"), StrictPrecision(2))
UNIT_VOLT = Unit(DecimalNotation("V"), StrictPrecision(2))
UNIT_WATT = Unit(SINotation("W"), AutoPrecision(1))
UNIT_BYTES_PER_SEC = Unit(IECNotation("B/s"), AutoPrecision(2))
UNIT_PER_SEC = Unit(DecimalNotation("/s"), AutoPrecision(2))
UNIT_DAYS = Unit(DecimalNotation("days"), StrictPrecision(0))

# ----------------------------------------------------------------------
# System Resources Metrics, Graph & Perfometer
# ----------------------------------------------------------------------
metric_brocade_fos_rest_cpu_util = Metric(
    name="brocade_fos_rest_cpu_util",
    title=Title("CPU utilization"),
    unit=UNIT_PERCENT,
    color=Color.BLUE,
)
metric_brocade_fos_rest_mem_util = Metric(
    name="brocade_fos_rest_mem_util",
    title=Title("Memory utilization"),
    unit=UNIT_PERCENT,
    color=Color.GREEN,
)
metric_brocade_fos_rest_flash_util = Metric(
    name="brocade_fos_rest_flash_util",
    title=Title("Flash usage"),
    unit=UNIT_PERCENT,
    color=Color.ORANGE,
)

graph_brocade_fos_rest_system_resources = Graph(
    name="brocade_fos_rest_system_resources",
    title=Title("Brocade FOS REST System Resources"),
    minimal_range=MinimalRange(0, 100),
    simple_lines=[
        "brocade_fos_rest_cpu_util",
        "brocade_fos_rest_mem_util",
        "brocade_fos_rest_flash_util",
    ],
)

perfometer_brocade_fos_rest_cpu_util = Perfometer(
    name="brocade_fos_rest_cpu_util",
    focus_range=FocusRange(Closed(0), Closed(100)),
    segments=["brocade_fos_rest_cpu_util"],
)

# ----------------------------------------------------------------------
# Hardware / PSU / Blade Metrics & Perfometers
# ----------------------------------------------------------------------
metric_brocade_fos_rest_psu_power = Metric(
    name="brocade_fos_rest_psu_power",
    title=Title("PSU power consumption"),
    unit=UNIT_WATT,
    color=Color.ORANGE,
)
metric_brocade_fos_rest_psu_load = Metric(
    name="brocade_fos_rest_psu_load",
    title=Title("PSU power load"),
    unit=UNIT_PERCENT,
    color=Color.BLUE,
)
metric_brocade_fos_rest_psu_voltage = Metric(
    name="brocade_fos_rest_psu_voltage",
    title=Title("PSU input voltage"),
    unit=UNIT_VOLT,
    color=Color.PURPLE,
)
metric_brocade_fos_rest_blade_power = Metric(
    name="brocade_fos_rest_blade_power",
    title=Title("Blade power consumption"),
    unit=UNIT_WATT,
    color=Color.ORANGE,
)

perfometer_brocade_fos_rest_psu_load = Perfometer(
    name="brocade_fos_rest_psu_load",
    focus_range=FocusRange(Closed(0), Closed(100)),
    segments=["brocade_fos_rest_psu_load"],
)

# ----------------------------------------------------------------------
# FC Port Metrics, Graphs & Perfometer
# ----------------------------------------------------------------------
metric_brocade_fos_rest_fc_in_bytes = Metric(
    name="brocade_fos_rest_fc_in_bytes",
    title=Title("FC RX throughput"),
    unit=UNIT_BYTES_PER_SEC,
    color=Color.GREEN,
)
metric_brocade_fos_rest_fc_out_bytes = Metric(
    name="brocade_fos_rest_fc_out_bytes",
    title=Title("FC TX throughput"),
    unit=UNIT_BYTES_PER_SEC,
    color=Color.BLUE,
)
metric_brocade_fos_rest_fc_util = Metric(
    name="brocade_fos_rest_fc_util",
    title=Title("FC peak link utilization"),
    unit=UNIT_PERCENT,
    color=Color.CYAN,
)
metric_brocade_fos_rest_fc_in_frames = Metric(
    name="brocade_fos_rest_fc_in_frames",
    title=Title("FC RX frames"),
    unit=UNIT_PER_SEC,
    color=Color.LIGHT_GREEN,
)
metric_brocade_fos_rest_fc_out_frames = Metric(
    name="brocade_fos_rest_fc_out_frames",
    title=Title("FC TX frames"),
    unit=UNIT_PER_SEC,
    color=Color.LIGHT_BLUE,
)
metric_brocade_fos_rest_fc_crc_errors = Metric(
    name="brocade_fos_rest_fc_crc_errors",
    title=Title("CRC errors"),
    unit=UNIT_PER_SEC,
    color=Color.RED,
)
metric_brocade_fos_rest_fc_c3_discards = Metric(
    name="brocade_fos_rest_fc_c3_discards",
    title=Title("Class-3 discards"),
    unit=UNIT_PER_SEC,
    color=Color.ORANGE,
)
metric_brocade_fos_rest_fc_link_failures = Metric(
    name="brocade_fos_rest_fc_link_failures",
    title=Title("Link failures"),
    unit=UNIT_PER_SEC,
    color=Color.PURPLE,
)
metric_brocade_fos_rest_fc_loss_of_sync = Metric(
    name="brocade_fos_rest_fc_loss_of_sync",
    title=Title("Loss of sync"),
    unit=UNIT_PER_SEC,
    color=Color.BROWN,
)
metric_brocade_fos_rest_fc_enc_errors = Metric(
    name="brocade_fos_rest_fc_enc_errors",
    title=Title("Encoding disparity errors"),
    unit=UNIT_PER_SEC,
    color=Color.YELLOW,
)
metric_brocade_fos_rest_fc_bb_credit_zero = Metric(
    name="brocade_fos_rest_fc_bb_credit_zero",
    title=Title("BB credit zero"),
    unit=UNIT_PER_SEC,
    color=Color.PINK,
)

graph_brocade_fos_rest_fc_throughput = Bidirectional(
    name="brocade_fos_rest_fc_throughput",
    title=Title("Brocade FOS REST FC Port Throughput"),
    lower=Graph(
        name="brocade_fos_rest_fc_throughput_out",
        title=Title("TX"),
        compound_lines=["brocade_fos_rest_fc_out_bytes"],
    ),
    upper=Graph(
        name="brocade_fos_rest_fc_throughput_in",
        title=Title("RX"),
        compound_lines=["brocade_fos_rest_fc_in_bytes"],
    ),
)

graph_brocade_fos_rest_fc_frames = Bidirectional(
    name="brocade_fos_rest_fc_frames",
    title=Title("Brocade FOS REST FC Port Frames"),
    lower=Graph(
        name="brocade_fos_rest_fc_frames_out",
        title=Title("TX Frames"),
        compound_lines=["brocade_fos_rest_fc_out_frames"],
    ),
    upper=Graph(
        name="brocade_fos_rest_fc_frames_in",
        title=Title("RX Frames"),
        compound_lines=["brocade_fos_rest_fc_in_frames"],
    ),
)

graph_brocade_fos_rest_fc_errors = Graph(
    name="brocade_fos_rest_fc_errors",
    title=Title("Brocade FOS REST FC Port Errors"),
    simple_lines=[
        "brocade_fos_rest_fc_crc_errors",
        "brocade_fos_rest_fc_c3_discards",
        "brocade_fos_rest_fc_link_failures",
        "brocade_fos_rest_fc_loss_of_sync",
        "brocade_fos_rest_fc_enc_errors",
        "brocade_fos_rest_fc_bb_credit_zero",
    ],
)

perfometer_brocade_fos_rest_fc_throughput = BidirectionalPerfometer(
    name="brocade_fos_rest_fc_throughput",
    left=Perfometer(
        name="brocade_fos_rest_fc_in",
        focus_range=FocusRange(Closed(0), Open(1_000_000_000)),
        segments=["brocade_fos_rest_fc_in_bytes"],
    ),
    right=Perfometer(
        name="brocade_fos_rest_fc_out",
        focus_range=FocusRange(Closed(0), Open(1_000_000_000)),
        segments=["brocade_fos_rest_fc_out_bytes"],
    ),
)

# ----------------------------------------------------------------------
# SFP / Media Metrics, Graphs (µW AND dBm!) & Perfometer
# ----------------------------------------------------------------------
metric_brocade_fos_rest_sfp_rx_power_uw = Metric(
    name="brocade_fos_rest_sfp_rx_power_uw",
    title=Title("SFP RX optical power (µW)"),
    unit=UNIT_MICROWATT,
    color=Color.GREEN,
)
metric_brocade_fos_rest_sfp_tx_power_uw = Metric(
    name="brocade_fos_rest_sfp_tx_power_uw",
    title=Title("SFP TX optical power (µW)"),
    unit=UNIT_MICROWATT,
    color=Color.BLUE,
)
metric_brocade_fos_rest_sfp_rx_power_dbm = Metric(
    name="brocade_fos_rest_sfp_rx_power_dbm",
    title=Title("SFP RX optical power (dBm)"),
    unit=UNIT_DBM,
    color=Color.DARK_GREEN,
)
metric_brocade_fos_rest_sfp_tx_power_dbm = Metric(
    name="brocade_fos_rest_sfp_tx_power_dbm",
    title=Title("SFP TX optical power (dBm)"),
    unit=UNIT_DBM,
    color=Color.DARK_BLUE,
)
metric_brocade_fos_rest_sfp_temp = Metric(
    name="brocade_fos_rest_sfp_temp",
    title=Title("SFP temperature"),
    unit=UNIT_CELSIUS,
    color=Color.ORANGE,
)
metric_brocade_fos_rest_sfp_current = Metric(
    name="brocade_fos_rest_sfp_current",
    title=Title("SFP laser bias current"),
    unit=UNIT_MILLIAMP,
    color=Color.PURPLE,
)
metric_brocade_fos_rest_sfp_voltage = Metric(
    name="brocade_fos_rest_sfp_voltage",
    title=Title("SFP supply voltage"),
    unit=UNIT_VOLT,
    color=Color.CYAN,
)

graph_brocade_fos_rest_sfp_power_uw = Graph(
    name="brocade_fos_rest_sfp_power_uw",
    title=Title("SFP Optical Power (µW)"),
    minimal_range=MinimalRange(0, 1000),
    simple_lines=[
        "brocade_fos_rest_sfp_rx_power_uw",
        "brocade_fos_rest_sfp_tx_power_uw",
    ],
)

graph_brocade_fos_rest_sfp_power_dbm = Graph(
    name="brocade_fos_rest_sfp_power_dbm",
    title=Title("SFP Optical Power (dBm)"),
    minimal_range=MinimalRange(-15, 3),
    simple_lines=[
        "brocade_fos_rest_sfp_rx_power_dbm",
        "brocade_fos_rest_sfp_tx_power_dbm",
    ],
)

perfometer_brocade_fos_rest_sfp_power_uw = BidirectionalPerfometer(
    name="brocade_fos_rest_sfp_power_uw",
    left=Perfometer(
        name="brocade_fos_rest_sfp_rx_uw",
        focus_range=FocusRange(Closed(0), Open(1000)),
        segments=["brocade_fos_rest_sfp_rx_power_uw"],
    ),
    right=Perfometer(
        name="brocade_fos_rest_sfp_tx_uw",
        focus_range=FocusRange(Closed(0), Open(1000)),
        segments=["brocade_fos_rest_sfp_tx_power_uw"],
    ),
)

# ----------------------------------------------------------------------
# Certificates (TruFOS / HTTPS) Metric & Perfometer
# ----------------------------------------------------------------------
metric_brocade_fos_rest_cert_days_left = Metric(
    name="brocade_fos_rest_cert_days_left",
    title=Title("Certificate days remaining"),
    unit=UNIT_DAYS,
    color=Color.GREEN,
)

perfometer_brocade_fos_rest_cert_days_left = Perfometer(
    name="brocade_fos_rest_cert_days_left",
    focus_range=FocusRange(Closed(0), Closed(365)),
    segments=["brocade_fos_rest_cert_days_left"],
)
