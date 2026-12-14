# Copyright (C) 2026 DerKarol
# SPDX-License-Identifier: GPL-2.0-or-later
"""HW/SW Inventory plugin for Brocade FOS switches (Chassis, Blades, FC Ports, SFPs)."""

from __future__ import annotations

from typing import Any

from cmk.agent_based.v2 import (
    Attributes,
    InventoryPlugin,
    InventoryResult,
    TableRow,
)

from cmk_addons.plugins.brocade_fos_rest.agent_based.common import (
    is_absent_state,
    safe_float,
    uw_to_dbm,
)


def inventory_brocade_fos_rest(
    section_brocade_fos_rest_chassis: dict[str, Any] | None,
    section_brocade_fos_rest_blades: dict[str, dict[str, Any]] | None,
    section_brocade_fos_rest_sfp: dict[str, dict[str, Any]] | None,
) -> InventoryResult:
    if section_brocade_fos_rest_chassis:
        chassis = section_brocade_fos_rest_chassis.get("chassis", {})
        if chassis:
            yield Attributes(
                path=["hardware", "system"],
                inventory_attributes={
                    "manufacturer": chassis.get("manufacturer", "Brocade"),
                    "product": chassis.get("product-name"),
                    "serial": chassis.get("serial-number") or chassis.get("vendor-serial-number"),
                    "model": chassis.get("vendor-part-number") or chassis.get("part-number"),
                },
            )
            yield Attributes(
                path=["software", "os"],
                inventory_attributes={
                    "name": "Brocade Fabric OS",
                    "version": chassis.get("fos-version") or chassis.get("firmware-version"),
                },
            )

    if section_brocade_fos_rest_blades:
        for slot_item, blade in section_brocade_fos_rest_blades.items():
            if is_absent_state(blade.get("blade-state")):
                continue
            yield TableRow(
                path=["hardware", "components", "modules"],
                key_columns={"index": str(blade.get("slot-number", slot_item))},
                inventory_columns={
                    "name": slot_item,
                    "model": blade.get("model-name"),
                    "type": blade.get("blade-type"),
                    "serial": blade.get("serial-number"),
                    "firmware": blade.get("firmware-version"),
                },
                status_columns={
                    "state": blade.get("blade-state"),
                },
            )

    if section_brocade_fos_rest_sfp:
        for item, entry in section_brocade_fos_rest_sfp.items():
            media = entry.get("media", {})
            rx_uw = safe_float(media.get("rx-power"))
            tx_uw = safe_float(media.get("tx-power"))
            rx_dbm = uw_to_dbm(rx_uw) if rx_uw is not None else None
            tx_dbm = uw_to_dbm(tx_uw) if tx_uw is not None else None
            yield TableRow(
                path=["networking", "transceivers"],
                key_columns={"port": item},
                inventory_columns={
                    "alias": entry.get("port_alias") or "",
                    "vendor": media.get("vendor-name"),
                    "part_number": media.get("part-number"),
                    "serial": media.get("serial-number"),
                    "wavelength_nm": media.get("wavelength"),
                    "connector": media.get("connector"),
                },
                status_columns={
                    "rx_power_uw": round(rx_uw, 1) if rx_uw is not None else None,
                    "rx_power_dbm": round(rx_dbm, 2) if rx_dbm is not None else None,
                    "tx_power_uw": round(tx_uw, 1) if tx_uw is not None else None,
                    "tx_power_dbm": round(tx_dbm, 2) if tx_dbm is not None else None,
                },
            )


inventory_plugin_brocade_fos_rest = InventoryPlugin(
    name="brocade_fos_rest",
    sections=["brocade_fos_rest_chassis", "brocade_fos_rest_blades", "brocade_fos_rest_sfp"],
    inventory_function=inventory_brocade_fos_rest,
)
