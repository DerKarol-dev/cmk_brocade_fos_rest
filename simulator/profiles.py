"""Realistic Brocade FOS 9.1 and FOS 9.2 switch profiles for the REST API simulator."""

from __future__ import annotations

import datetime as dt
import math
import time
from typing import Any


def _utc_iso(days_offset: int = 0) -> str:
    target = dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=days_offset)
    return target.strftime("%Y-%m-%dT%H:%M:%SZ")


def _trufos_date(days_offset: int) -> str:
    target = dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=days_offset)
    return target.strftime("%Y-%m-%d")


def _openssl_date(days_offset: int) -> str:
    target = dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=days_offset)
    return target.strftime("%b %d %H:%M:%S %Y GMT")


class SwitchProfile:
    """Generates realistic FOS REST-API payloads for a switch profile."""

    def __init__(self, profile_name: str) -> None:
        self.profile_name = profile_name
        self.start_time = time.time()
        self.scenario = "healthy"  # healthy | degraded | critical

        if profile_name == "fos91_g720":
            self._init_fos91_g720()
        elif profile_name == "fos92_x7":
            self._init_fos92_x7()
        else:
            raise ValueError(f"Unknown simulator profile: {profile_name}")

    # ------------------------------------------------------------------
    # Profile definitions
    # ------------------------------------------------------------------
    def _init_fos91_g720(self) -> None:
        self.fos_version = "v9.1.1c"
        self.api_version = "1.24.0"
        self.content_type = f"application/yang-data+json;version={self.api_version}"
        self.is_v2 = False
        self.vf_enabled = False
        self.is_director = False
        self.default_fid = 128

        self.chassis_info = {
            "chassis-user-friendly-name": "brocade-sim-91",
            "chassis-wwn": "10:00:c4:f5:7c:11:91:00",
            "vendor-part-number": "BR-G720-24-32G-R",
            "vendor-serial-number": "CHQ1941Q091",
            "serial-number": "CHQ1941Q091",
            "part-number": "40-1001720-01",
            "product-name": "Brocade G720",
            "manufacturer": "Brocade Communications Systems LLC",
            "max-blades-supported": 1,
            "vf-enabled": False,
            "vf-supported": True,
            "fos-version": self.fos_version,
            "date": _utc_iso(0),
        }

        self.logical_switches: dict[int, dict[str, Any]] = {
            128: {
                "switch-name": "brocade-sim-91",
                "switch-wwn": "10:00:c4:f5:7c:11:91:00",
                "domain-id": 11,
                "fcid-hex": "0xfffc0b",
                "fabric-user-friendly-name": "SAN_FABRIC_A",
                "principal": 1,
                "ports": [
                    ("0/0", "ESX01_HBA0", "online", "f-port", 32000000000, True, "10:00:00:90:fa:91:00:01"),
                    ("0/1", "ESX02_HBA0", "online", "f-port", 32000000000, True, "10:00:00:90:fa:91:00:02"),
                    ("0/2", "NETAPP01_FC0A", "online", "f-port", 32000000000, True, "50:0a:09:81:80:91:00:03"),
                    ("0/3", "NETAPP01_FC0B", "online", "f-port", 32000000000, True, "50:0a:09:81:80:91:00:04"),
                    ("0/4", "ISL_CORE_01", "online", "e-port", 64000000000, True, "20:04:c4:f5:7c:22:92:00"),
                    ("0/5", "BACKUP_LIB_01", "online", "f-port", 16000000000, True, "50:01:43:80:12:91:00:06"),
                    ("0/6", "PARKED_PERSISTENT_06", "offline", "unknown", 0, True, ""),
                    ("0/7", "UNPOPULATED_07", "offline", "unknown", 0, False, ""),
                    ("0/8", "APP_HOST_08", "online", "f-port", 32000000000, True, "10:00:00:90:fa:91:00:08"),
                ],
            }
        }

    def _init_fos92_x7(self) -> None:
        self.fos_version = "v9.2.1a"
        self.api_version = "2.0.0"
        self.content_type = f"application/yang-data+json;version={self.api_version}"
        self.is_v2 = True
        self.vf_enabled = True
        self.is_director = True
        self.default_fid = 128

        self.chassis_info = {
            "chassis-user-friendly-name": "brocade-sim-92",
            "chassis-wwn": "10:00:c4:f5:7c:22:92:00",
            "vendor-part-number": "BR-X7-4-DIR-R",
            "vendor-serial-number": "CHX2410Q092",
            "serial-number": "CHX2410Q092",
            "part-number": "40-1002700-02",
            "product-name": "Brocade X7-4 Director",
            "manufacturer": "Brocade Communications Systems LLC",
            "max-blades-supported": 8,
            "vf-enabled": True,
            "vf-supported": True,
            "fos-version": self.fos_version,
            "date": _utc_iso(0),
        }

        self.logical_switches = {
            128: {
                "switch-name": "brocade-sim-92-core",
                "switch-wwn": "10:00:c4:f5:7c:22:92:80",
                "domain-id": 21,
                "fcid-hex": "0xfffc15",
                "fabric-user-friendly-name": "SAN_CORE_A",
                "principal": 1,
                "ports": [
                    ("1/0", "ISL_EDGE_91", "online", "e-port", 64000000000, True, "20:04:c4:f5:7c:11:91:00"),
                    ("1/1", "PURE01_CT0_FC0", "online", "f-port", 64000000000, True, "52:4a:93:7e:92:00:01:01"),
                    ("1/2", "PURE01_CT1_FC0", "online", "f-port", 64000000000, True, "52:4a:93:7e:92:00:01:02"),
                    ("1/3", "SAP_HANA_01", "online", "f-port", 32000000000, True, "10:00:00:90:fa:92:01:03"),
                    ("1/4", "SAP_HANA_02", "online", "f-port", 32000000000, True, "10:00:00:90:fa:92:01:04"),
                    ("1/5", "SPARE_1_5", "offline", "unknown", 0, False, ""),
                ],
            },
            10: {
                "switch-name": "brocade-sim-92-prod",
                "switch-wwn": "10:00:c4:f5:7c:22:92:0a",
                "domain-id": 31,
                "fcid-hex": "0xfffc1f",
                "fabric-user-friendly-name": "SAN_PROD_VF10",
                "principal": 1,
                "ports": [
                    ("2/0", "DB_CLUSTER_01", "online", "f-port", 32000000000, True, "10:00:00:90:fa:92:02:00"),
                    ("2/1", "DB_CLUSTER_02", "online", "f-port", 32000000000, True, "10:00:00:90:fa:92:02:01"),
                    ("2/2", "IBM_FS9500_P1", "online", "f-port", 64000000000, True, "50:05:07:68:10:92:02:02"),
                    ("2/3", "IBM_FS9500_P2", "online", "f-port", 64000000000, True, "50:05:07:68:10:92:02:03"),
                ],
            },
            20: {
                "switch-name": "brocade-sim-92-disabled",
                "switch-wwn": "10:00:c4:f5:7c:22:92:14",
                "domain-id": 41,
                "fcid-hex": "0xfffc29",
                "fabric-user-friendly-name": "SAN_DISABLED_VF20",
                "principal": 0,
                "offline": True,
                "ports": [
                    ("1/6", "UNUSED_VF20_0", "offline", "unknown", 0, True, ""),
                ],
            },
        }

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _elapsed(self) -> float:
        return max(1.0, time.time() - self.start_time)

    def _resolve_fid(self, vf_id: int | None) -> int:
        if vf_id is None:
            return self.default_fid
        if vf_id not in self.logical_switches:
            raise KeyError(f"Unknown vf-id {vf_id}")
        return vf_id

    # ------------------------------------------------------------------
    # Endpoint payloads
    # ------------------------------------------------------------------
    def get_module_version(self) -> dict[str, Any]:
        return {
            "Response": {
                "brocade-module-version": {
                    "module": [
                        {"module-name": "brocade-chassis", "version": "1.12.0" if not self.is_v2 else "1.15.0"},
                        {"module-name": "brocade-fru", "version": "1.10.0" if not self.is_v2 else "1.14.0"},
                        {"module-name": "brocade-interface", "version": "1.18.0" if not self.is_v2 else "2.0.0"},
                        {"module-name": "brocade-media", "version": "1.11.0" if not self.is_v2 else "2.0.0"},
                        {"module-name": "brocade-maps", "version": "1.14.0" if not self.is_v2 else "2.0.0"},
                        {"module-name": "brocade-license", "version": "1.8.0" if not self.is_v2 else "1.11.0"},
                    ]
                }
            }
        }

    def get_chassis(self) -> dict[str, Any]:
        data = dict(self.chassis_info)
        data["date"] = _utc_iso(0)
        return {"Response": {"chassis": data}}

    def get_ha_status(self) -> dict[str, Any]:
        if self.is_director:
            ha_sync = self.scenario != "critical"
            heartbeat = self.scenario != "critical"
            return {
                "Response": {
                    "ha-status": {
                        "active-cp": "cp0",
                        "standby-cp": "cp1",
                        "active-slot": 5,
                        "standby-slot": 6,
                        "ha-enabled": True,
                        "heartbeat-up": heartbeat,
                        "ha-synchronized": ha_sync,
                        "standby-health": "healthy" if ha_sync else "faulty",
                        "recovery-type": "warm",
                    }
                }
            }
        return {
            "Response": {
                "ha-status": {
                    "active-cp": "cp0",
                    "ha-enabled": False,
                    "heartbeat-up": True,
                    "ha-synchronized": True,
                    "recovery-type": "warm",
                }
            }
        }

    def get_fans(self) -> dict[str, Any]:
        t = self._elapsed()
        jitter = int(45 * math.sin(t / 15.0))
        fans = [
            {
                "unit-number": 1,
                "part-number": "60-1003203-04",
                "serial-number": f"FAN{self.profile_name[-2:]}0001",
                "operational-state": "ok",
                "speed": 5200 + jitter,
                "airflow-direction": "non-portside intake",
                "time-alive": 4120,
                "time-awake": 480,
            },
            {
                "unit-number": 2,
                "part-number": "60-1003203-04",
                "serial-number": f"FAN{self.profile_name[-2:]}0002",
                "operational-state": "ok",
                "speed": 5150 - jitter,
                "airflow-direction": "non-portside intake",
                "time-alive": 4120,
                "time-awake": 480,
            },
            {
                "unit-number": 3,
                "part-number": "60-1003203-04",
                "serial-number": f"FAN{self.profile_name[-2:]}0003",
                "operational-state": "ok",
                "speed": 5280 + jitter,
                "airflow-direction": "non-portside intake",
                "time-alive": 4120,
                "time-awake": 480,
            },
        ]
        if self.scenario == "degraded":
            fans[2]["operational-state"] = "below-minimum"
            fans[2]["speed"] = 2100
        elif self.scenario == "critical":
            fans[2]["operational-state"] = "faulty"
            fans[2]["speed"] = 0
        if self.is_director:
            fans.append(
                {
                    "unit-number": 4,
                    "part-number": "",
                    "serial-number": "",
                    "operational-state": "absent",
                    "speed": 0,
                    "airflow-direction": "unknown",
                    "time-alive": 0,
                    "time-awake": 0,
                }
            )
        return {"Response": {"fan": fans}}

    def get_power_supplies(self) -> dict[str, Any]:
        count = 4 if self.is_director else 2
        psus = []
        for idx in range(1, count + 1):
            state = "ok"
            power_prod = 1450 if self.is_director else 650
            power_used = 410 if self.is_director else 135
            temp = 33.5 + idx * 0.8
            voltage = 231.2
            if idx == count and self.scenario == "degraded":
                temp = 58.0
                power_used = int(power_prod * 0.85)
            elif idx == count and self.scenario == "critical":
                state = "faulty"
                power_used = 0
                voltage = 0.0
                temp = 26.0
            psus.append(
                {
                    "unit-number": idx,
                    "part-number": "23-0000161-01",
                    "serial-number": f"PSU{self.profile_name[-2:]}00{idx}",
                    "vendor-id": "BROCADE",
                    "power-production": power_prod,
                    "input-voltage": voltage,
                    "airflow-direction": "non-portside intake",
                    "power-source": "AC",
                    "operational-state": state,
                    "temperature": round(temp, 1),
                    "temperature-sensor-supported": True,
                    "power-usage": {"power-consumption": power_used},
                    "time-alive": 4120,
                    "time-awake": 480,
                }
            )
        if self.is_director:
            psus.append(
                {
                    "unit-number": count + 1,
                    "part-number": "",
                    "serial-number": "",
                    "vendor-id": "",
                    "power-production": 0,
                    "input-voltage": 0.0,
                    "airflow-direction": "unknown",
                    "power-source": "unknown",
                    "operational-state": "absent",
                    "temperature": 0.0,
                    "temperature-sensor-supported": False,
                    "power-usage": {"power-consumption": 0},
                    "time-alive": 0,
                    "time-awake": 0,
                }
            )
        return {"Response": {"power-supply": psus}}

    def get_sensors(self) -> dict[str, Any]:
        t = self._elapsed()
        wave = round(1.2 * math.sin(t / 25.0), 1)
        sensors = [
            {"id": 1, "slot-number": 0, "category": "temperature", "state": "ok", "temperature": round(36.0 + wave, 1), "index": 1},
            {"id": 2, "slot-number": 0, "category": "temperature", "state": "ok", "temperature": round(41.5 + wave, 1), "index": 2},
            {"id": 3, "slot-number": 0, "category": "temperature", "state": "ok", "temperature": round(44.0 + wave, 1), "index": 3},
            {"id": 4, "slot-number": 1 if self.is_director else 0, "category": "temperature", "state": "ok", "temperature": round(47.2 + wave, 1), "index": 4},
        ]
        if self.is_director:
            sensors.extend(
                [
                    {"id": 5, "slot-number": 2, "category": "temperature", "state": "ok", "temperature": round(46.0 + wave, 1), "index": 5},
                    {"id": 6, "slot-number": 5, "category": "temperature", "state": "ok", "temperature": round(43.0 + wave, 1), "index": 6},
                    {"id": 7, "slot-number": 4, "category": "temperature", "state": "absent", "index": 7},
                ]
            )
        if self.scenario == "degraded":
            sensors[2]["temperature"] = 69.5
            sensors[2]["state"] = "warning"
        elif self.scenario == "critical":
            sensors[2]["temperature"] = 84.0
            sensors[2]["state"] = "faulty"
        return {"Response": {"sensor": sensors}}

    def get_blades(self) -> dict[str, Any] | None:
        if not self.is_director:
            return None
        blades = [
            {
                "slot-number": 1,
                "blade-id": 212,
                "blade-type": "sw blade",
                "blade-state": "enabled",
                "model-name": "FC64-48",
                "part-number": "60-1004001-01",
                "serial-number": "BLD92SLOT01",
                "fc-port-count": 48,
                "power-consumption": 185,
                "firmware-version": self.fos_version,
            },
            {
                "slot-number": 2,
                "blade-id": 212,
                "blade-type": "sw blade",
                "blade-state": "enabled" if self.scenario != "critical" else "faulty",
                "model-name": "FC64-48",
                "part-number": "60-1004001-01",
                "serial-number": "BLD92SLOT02",
                "fc-port-count": 48,
                "power-consumption": 180 if self.scenario != "critical" else 0,
                "firmware-version": self.fos_version,
            },
            {
                "slot-number": 3,
                "blade-id": 215,
                "blade-type": "core blade",
                "blade-state": "enabled",
                "model-name": "CR64-4",
                "part-number": "60-1004005-01",
                "serial-number": "BLD92SLOT03",
                "fc-port-count": 16,
                "power-consumption": 210,
                "firmware-version": self.fos_version,
            },
            {
                "slot-number": 4,
                "blade-id": 0,
                "blade-type": "unknown",
                "blade-state": "vacant",
                "model-name": "",
                "part-number": "",
                "serial-number": "",
                "fc-port-count": 0,
                "power-consumption": 0,
                "firmware-version": "",
            },
            {
                "slot-number": 5,
                "blade-id": 210,
                "blade-type": "cp blade",
                "blade-state": "enabled",
                "model-name": "CPX7",
                "part-number": "60-1004010-01",
                "serial-number": "BLD92SLOT05",
                "fc-port-count": 0,
                "power-consumption": 75,
                "firmware-version": self.fos_version,
            },
            {
                "slot-number": 6,
                "blade-id": 210,
                "blade-type": "cp blade",
                "blade-state": "enabled" if self.scenario != "degraded" else "degraded",
                "model-name": "CPX7",
                "part-number": "60-1004010-01",
                "serial-number": "BLD92SLOT06",
                "fc-port-count": 0,
                "power-consumption": 72,
                "firmware-version": self.fos_version,
            },
            {
                "slot-number": 7,
                "blade-id": 0,
                "blade-type": "unknown",
                "blade-state": "absent",
                "model-name": "",
                "part-number": "",
                "serial-number": "",
                "fc-port-count": 0,
                "power-consumption": 0,
                "firmware-version": "",
            },
        ]
        return {"Response": {"blade": blades}}

    def get_logical_switches(self) -> dict[str, Any] | None:
        if not self.vf_enabled:
            return None
        items = []
        for fid, cfg in self.logical_switches.items():
            items.append(
                {
                    "fabric-id": fid,
                    "switch-wwn": cfg["switch-wwn"],
                    "default-switch": fid == 128,
                    "base-switch-enabled-v2": False,
                    "logical-isl-enabled-v2": True,
                    "ficon-mode-enabled-v2": False,
                    "port-member-list": {
                        "port-member": [p[0] for p in cfg["ports"]]
                    },
                }
            )
        return {"Response": {"fibrechannel-logical-switch": items}}

    def get_switch(self, vf_id: int | None = None) -> dict[str, Any]:
        fid = self._resolve_fid(vf_id)
        cfg = self.logical_switches[fid]
        is_offline = bool(cfg.get("offline", False))
        op_state = 3 if is_offline else 2  # 2 = online, 3 = offline, 7 = testing
        if self.scenario == "critical" and fid == self.default_fid and not is_offline:
            op_state = 2  # switch still reachable, but ports/hardware degraded
        return {
            "Response": {
                "fibrechannel-switch": [
                    {
                        "name": cfg["switch-wwn"],
                        "user-friendly-name": cfg["switch-name"],
                        "domain-id": cfg["domain-id"],
                        "fcid-hex": cfg["fcid-hex"],
                        "fabric-user-friendly-name": cfg["fabric-user-friendly-name"],
                        "operational-status": op_state,
                        "is-enabled-state": not is_offline,
                        "principal": cfg["principal"],
                        "firmware-version": self.fos_version,
                        "ip-address": {"ip-address": ["10.10.91.10" if not self.is_v2 else "10.10.92.10"]},
                        "model": "183" if not self.is_director else "179",
                        "up-time": int(86400 * 42 + self._elapsed()),
                        "banner": "Brocade FOS REST Simulator",
                        "fabric-id": fid,
                    }
                ]
            }
        }

    def get_ports(self, vf_id: int | None = None) -> dict[str, Any]:
        fid = self._resolve_fid(vf_id)
        cfg = self.logical_switches[fid]
        result = []
        for idx, (port_name, alias, op_str, port_type, speed, has_sfp, neighbor_wwn) in enumerate(cfg["ports"]):
            cur_op = op_str
            is_persistent_disabled = port_name == "0/6"
            is_enabled = not is_persistent_disabled
            if is_persistent_disabled:
                phys_state = "disabled"
            elif op_str == "online":
                phys_state = "in-sync"
            else:
                phys_state = "no-light" if has_sfp else "no-module"

            slot2_down = self.is_director and self.scenario == "critical" and port_name.startswith("2/")
            if slot2_down:
                cur_op = "faulty"
                phys_state = "port-fault"
                is_enabled = True
            elif port_name == "0/8" and self.scenario == "degraded":
                cur_op = "offline"
                phys_state = "no-light"
                is_enabled = True
            elif port_name == "0/8" and self.scenario == "critical":
                cur_op = "offline"
                phys_state = "disabled"
                is_enabled = False
            elif idx == 1 and self.scenario == "critical":
                cur_op = "faulty"
                phys_state = "laser-flt"

            op_num = {"online": 2, "offline": 3, "faulty": 4}.get(cur_op, 3)
            result.append(
                {
                    "name": port_name,
                    "user-friendly-name": alias,
                    "index": idx,
                    "operational-status": op_num,
                    "operational-status-string": cur_op,
                    "physical-state": phys_state,
                    "is-enabled-state": is_enabled,
                    "persistent-disable": is_persistent_disabled,
                    "port-type-string": port_type,
                    "speed": speed if cur_op == "online" else 0,
                    "max-speed": 64000000000 if self.is_director else 32000000000,
                    "auto-negotiate": True,
                    "trunk-port-enabled": port_type == "e-port",
                    "neighbor": {"wwn": [neighbor_wwn]} if neighbor_wwn and cur_op == "online" else {},
                }
            )
        return {"Response": {"fibrechannel": result}}

    def get_port_statistics(self, vf_id: int | None = None) -> dict[str, Any]:
        fid = self._resolve_fid(vf_id)
        cfg = self.logical_switches[fid]
        elapsed = self._elapsed()
        result = []
        for idx, (port_name, _alias, op_str, port_type, speed, _has_sfp, _n) in enumerate(cfg["ports"]):
            slot2_down = self.is_director and self.scenario == "critical" and port_name.startswith("2/")
            is_up = op_str == "online" and not (idx == 1 and self.scenario == "critical") and not slot2_down
            # Dynamic realistic throughput based on speed & port index
            base_bps = (speed / 8.0) * (0.18 + 0.05 * (idx % 4)) if is_up else 0.0
            if port_type == "e-port" and is_up:
                base_bps *= 1.8
            wave = 1.0 + 0.25 * math.sin((elapsed / 20.0) + idx)
            in_rate = int(base_bps * wave)
            out_rate = int(base_bps * (0.85 + 0.2 * math.cos((elapsed / 17.0) + idx)))

            in_octets = int(50_000_000_000 + elapsed * base_bps) if is_up else 0
            out_octets = int(42_000_000_000 + elapsed * base_bps * 0.9) if is_up else 0
            in_frames = in_octets // 2048
            out_frames = out_octets // 2048

            crc_errors = 0
            c3_discards = 0
            link_failures = 0
            loss_of_sync = 0
            loss_of_signal = 0
            enc_errors = 0
            bb_credit_zero = int(elapsed * 0.05) if (is_up and idx == 2) else 0

            if idx == 1 and self.scenario == "degraded":
                crc_errors = int(elapsed * 0.4) + 5
                c3_discards = int(elapsed * 0.2) + 2
                enc_errors = int(elapsed * 0.6) + 8
            elif idx == 1 and self.scenario == "critical":
                crc_errors = int(elapsed * 3.5) + 45
                c3_discards = int(elapsed * 1.5) + 20
                link_failures = int(elapsed * 0.2) + 4
                loss_of_sync = int(elapsed * 0.3) + 6
                loss_of_signal = int(elapsed * 0.2) + 3
                enc_errors = int(elapsed * 5.0) + 60

            result.append(
                {
                    "name": port_name,
                    "time-generated": _utc_iso(0),
                    "in-octets": in_octets,
                    "out-octets": out_octets,
                    "in-frames": in_frames,
                    "out-frames": out_frames,
                    "in-rate": in_rate,
                    "out-rate": out_rate,
                    "crc-errors": crc_errors,
                    "in-crc-errors": crc_errors,
                    "class-3-discards": c3_discards,
                    "in-lcs": 0,
                    "link-failures": link_failures,
                    "loss-of-sync": loss_of_sync,
                    "loss-of-signal": loss_of_signal,
                    "invalid-transmission-words": enc_errors,
                    "encoding-disparity-errors": enc_errors,
                    "bad-eofs-received": crc_errors // 2,
                    "bb-credit-zero": bb_credit_zero,
                    "in-link-resets": 0,
                    "out-link-resets": 0,
                }
            )
        return {"Response": {"fibrechannel-statistics": result}}

    def get_media_rdp(self, vf_id: int | None = None) -> dict[str, Any]:
        """Return Brocade media-rdp entries with real optical power in microwatts (uW)."""
        fid = self._resolve_fid(vf_id)
        cfg = self.logical_switches[fid]
        t = self._elapsed()
        result = []
        for idx, (port_name, _alias, op_str, _ptype, speed, has_sfp, _n) in enumerate(cfg["ports"]):
            if not has_sfp:
                continue
            wave = round(8.0 * math.sin((t / 30.0) + idx), 1)
            # Healthy SWL 32G/64G SFP: ~450-650 uW (-3.5 to -1.9 dBm)
            rx_uw = round(480.0 + idx * 18.0 + wave, 1) if op_str == "online" else 2.5
            tx_uw = round(560.0 + idx * 12.0 + wave * 0.5, 1) if op_str == "online" else 520.0
            temp_c = round(39.0 + idx * 1.1 + 0.5 * math.sin(t / 40.0), 1)
            voltage_mv = round(3310.0 + (idx % 3) * 8.0, 1)
            current_ma = round(7.2 + idx * 0.25, 2)

            slot2_down = self.is_director and self.scenario == "critical" and port_name.startswith("2/")
            if slot2_down:
                rx_uw = 0.0
                tx_uw = 0.0
                temp_c = 25.0
                current_ma = 0.0
                voltage_mv = 0.0
            elif idx == 1 and self.scenario == "degraded":
                rx_uw = 118.4  # ~ -9.27 dBm (low RX warning)
                temp_c = 67.5
            elif idx == 1 and self.scenario == "critical":
                rx_uw = 24.8  # ~ -16.06 dBm (critical RX)
                tx_uw = 95.0  # ~ -10.22 dBm
                temp_c = 79.2

            entry: dict[str, Any] = {
                "name": f"fc/{port_name}",
                "identifier": "sfp",
                "connector": "lc",
                "vendor-name": "BROCADE",
                "part-number": "57-1000495-01" if speed >= 64000000000 else "57-1000485-01",
                "serial-number": f"HAA{self.profile_name[-2:]}{fid:03d}{idx:02d}",
                "wavelength": 850,
                "media-distance": "short-distance",
                "temperature": temp_c,
                "voltage": voltage_mv,
                "current": current_ma,
                "rx-power": rx_uw,
                "tx-power": tx_uw,
                "high-alarm-temperature": 75.0,
                "high-warning-temperature": 65.0,
                "low-warning-temperature": 0.0,
                "low-alarm-temperature": -5.0,
                "high-alarm-rx-power": 1995.3,   # +3.0 dBm
                "high-warning-rx-power": 1584.9,  # +2.0 dBm
                "low-warning-rx-power": 158.5,    # -8.0 dBm
                "low-alarm-rx-power": 79.4,       # -11.0 dBm
                "high-alarm-tx-power": 1995.3,
                "high-warning-tx-power": 1584.9,
                "low-warning-tx-power": 199.5,    # -7.0 dBm
                "low-alarm-tx-power": 125.9,      # -9.0 dBm
            }
            # Authentic FOS 9.1 vs 9.2 RDP optical link-loss container (dB attenuation, not boolean!)
            up_loss = round(0.45 + idx * 0.08, 2)
            down_loss = round(0.52 + idx * 0.07, 2)
            if self.is_v2:
                entry["remote-media-signal-loss-v2"] = {
                    "up-stream-v2": up_loss,
                    "down-stream-v2": down_loss,
                }
            else:
                entry["remote-media-signal-loss"] = {
                    "up-stream": f"{up_loss:.2f}",
                    "down-stream": f"{down_loss:.2f}",
                }

            result.append(entry)
        return {"Response": {"media-rdp": result}}

    def get_system_resources(self) -> dict[str, Any]:
        t = self._elapsed()
        cpu = round(14.0 + 4.0 * math.sin(t / 18.0), 1)
        mem = round(34.0 + 1.5 * math.cos(t / 35.0), 1)
        flash = 28.0
        if self.scenario == "degraded":
            cpu = 78.5
            mem = 81.2
            flash = 82.0
        elif self.scenario == "critical":
            cpu = 93.4
            mem = 92.8
            flash = 94.0
        return {
            "Response": {
                "system-resources": {
                    "cpu-usage": cpu,
                    "memory-usage": mem,
                    "total-memory": 16384000 if self.is_director else 8192000,
                    "flash-usage": flash,
                    "free-kernel-memory": 0,
                }
            }
        }

    def get_maps_switch_status(self, vf_id: int | None = None) -> dict[str, Any]:
        _ = self._resolve_fid(vf_id)
        overall = "healthy"
        fan_state = "healthy"
        ps_state = "healthy"
        temp_state = "healthy"
        sfp_state = "healthy"
        port_state = "healthy"
        if self.scenario == "degraded":
            overall = "marginal"
            fan_state = "marginal"
            temp_state = "marginal"
            sfp_state = "marginal"
            port_state = "marginal"
        elif self.scenario == "critical":
            overall = "down"
            fan_state = "down"
            ps_state = "down"
            temp_state = "down"
            sfp_state = "down"
            port_state = "down"
        return {
            "Response": {
                "switch-status-policy-report": {
                    "switch-health": overall,
                    "power-supply-health": ps_state,
                    "fan-health": fan_state,
                    "temperature-sensor-health": temp_state,
                    "flash-health": "healthy" if self.scenario == "healthy" else overall,
                    "marginal-port-health": port_state,
                    "faulty-port-health": port_state,
                    "missing-sfp-health": "healthy",
                    "error-port-health": port_state,
                    "expired-certificate-health": "healthy" if self.scenario != "critical" else "marginal",
                    "airflow-mismatch-health": "healthy",
                    "sfp-health": sfp_state,
                }
            }
        }

    def get_maps_dashboard_misc(self, vf_id: int | None = None) -> dict[str, Any]:
        _ = self._resolve_fid(vf_id)
        return {
            "Response": {
                "dashboard-misc": {
                    "maps-start-time": "2026-10-20T08:00:00Z",
                    "clear-data-time": "2026-11-01T00:00:00Z",
                    "active-policy": "dflt_conservative_policy",
                }
            }
        }

    def get_licenses(self) -> dict[str, Any]:
        licenses = [
            {
                "name": "FABRIC_VISION",
                "features": {"feature": ["Fabric Vision", "MAPS", "Flow Vision"]},
                "capacity": 0,
                "consumed": 0,
                "expiration-date": "",
            },
            {
                "name": "TRUNKING",
                "features": {"feature": ["Trunking"]},
                "capacity": 0,
                "consumed": 0,
                "expiration-date": "",
            },
            {
                "name": "POD_CAPACITY",
                "features": {"feature": ["Ports on Demand"]},
                "capacity": 96 if self.is_director else 24,
                "consumed": 64 if self.is_director else 16,
                "expiration-date": "",
            },
        ]
        if self.is_v2:
            exp_days = 240
            if self.scenario == "degraded":
                exp_days = 22
            elif self.scenario == "critical":
                exp_days = 4
            licenses.append(
                {
                    "name": "TRUFOS_CERT",
                    "features": {"feature": ["Trusted FOS Certificate"]},
                    "capacity": 0,
                    "consumed": 0,
                    "expiration-date": _trufos_date(exp_days),
                }
            )
        return {"Response": {"license": licenses}}

    def get_security_certificates(self) -> dict[str, Any]:
        exp_days = 240
        if self.scenario == "degraded":
            exp_days = 22
        elif self.scenario == "critical":
            exp_days = 4
        if self.is_v2:
            # Real Brocade FOS certificate-verbose format (no top-level valid-to leaf)
            certs: list[dict[str, Any]] = [
                {
                    "certificate-entity": "switch",
                    "certificate-type": "https",
                    "certificate-name": "https-cert.pem",
                    "certificate-verbose": (
                        "Certificate:\n"
                        "    Data:\n"
                        "        Issuer: CN=brocade-sim-92-ca\n"
                        "        Validity\n"
                        f"            Not Before: {_openssl_date(-120)}\n"
                        f"            Not After : {_openssl_date(365)}\n"
                    ),
                },
                {
                    "certificate-entity": "trufos",
                    "certificate-type": "trufos",
                    "issuer": "CN=Broadcom TruFOS CA",
                    "valid-from": _trufos_date(-125),
                    "valid-to": _trufos_date(exp_days),
                },
                {
                    # Empty / uninstalled certificate slot (must be skipped in discovery)
                    "certificate-entity": "syslog",
                    "certificate-type": "syslog",
                    "certificate-name": "none",
                    "certificate": "",
                    "certificate-verbose": "",
                    "valid-to": "",
                },
            ]
        else:
            certs = [
                {
                    "certificate-entity": "https",
                    "certificate-type": "https",
                    "issuer": "CN=brocade-sim-ca",
                    "valid-from": _trufos_date(-120),
                    "valid-to": _trufos_date(365),
                },
                {
                    # Empty / uninstalled slot
                    "certificate-entity": "ldap",
                    "certificate-type": "ldap",
                    "certificate": "",
                    "certificate-verbose": "",
                    "valid-to": "",
                },
            ]
        return {"Response": {"security-certificate": certs}}

    def get_fabric_switches(self, vf_id: int | None = None) -> dict[str, Any]:
        fid = self._resolve_fid(vf_id)
        cfg = self.logical_switches[fid]
        members = [
            {
                "name": cfg["switch-wwn"],
                "switch-user-friendly-name": cfg["switch-name"],
                "domain-id": cfg["domain-id"],
                "fcid-hex": cfg["fcid-hex"],
                "principal": 1,
                "firmware-version": self.fos_version,
                "ip-address": "10.10.91.10" if not self.is_v2 else "10.10.92.10",
            }
        ]
        if fid == 128:
            # Peer switch in Fabric A
            peer_is_92 = not self.is_v2
            members.append(
                {
                    "name": "10:00:c4:f5:7c:22:92:80" if peer_is_92 else "10:00:c4:f5:7c:11:91:00",
                    "switch-user-friendly-name": "brocade-sim-92-core" if peer_is_92 else "brocade-sim-91",
                    "domain-id": 21 if peer_is_92 else 11,
                    "fcid-hex": "0xfffc15" if peer_is_92 else "0xfffc0b",
                    "principal": 0,
                    "firmware-version": "v9.2.1a" if peer_is_92 else "v9.1.1c",
                    "ip-address": "10.10.92.10" if peer_is_92 else "10.10.91.10",
                }
            )
        return {"Response": {"fabric-switch": members}}
