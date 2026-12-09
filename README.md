# Checkmk Plugin Brocade FOS REST-API Monitoring (`brocade_fos_rest`)

[![CI](https://github.com/DerKarol-dev/cmk_brocade_fos_rest/actions/workflows/ci.yml/badge.svg)](https://github.com/DerKarol-dev/cmk_brocade_fos_rest/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/DerKarol-dev/cmk_brocade_fos_rest)](https://github.com/DerKarol-dev/cmk_brocade_fos_rest/releases)
[![License: GPL v2](https://img.shields.io/badge/License-GPL_v2-blue.svg)](LICENSE)

Hey Guys, since Checkmk does not officially support switch monitoring via REST API—relying instead on SNMP, which can cause high CPU load—I decided to build a custom plugin. It queries the switch's REST API directly without requiring SANnav.
Modern Checkmk 2.3+ Extension Package (`.mkp`) for monitoring **Brocade Fabric OS (FOS 9.1, 9.2+)** Fibre Channel switches and directors natively via the YANG/JSON REST API — **100% REST API, no SNMP required**.

- **Package Name:** `brocade_fos_rest`
- **Title:** `Brocade FOS REST-API Monitoring`
- **Author:** DerKarol
- **Version:** `1.0.2`
- **Minimum Checkmk Version:** `2.3.0` (tested on Checkmk **2.3**, **2.4**, and **2.5**; compatible with Raw/Community, Enterprise/Pro, and Cloud/Ultimate editions)
- **Namespace:** `local/lib/python3/cmk_addons/plugins/brocade_fos_rest/`
- **Repository:** <https://github.com/DerKarol-dev/cmk_brocade_fos_rest>
- **License:** GNU General Public License v2 ([LICENSE](LICENSE))

---

## Highlights

- **100% Native Brocade FOS REST API:** Clean session lifecycle (`POST /rest/login` → `Custom_Basic` token → guaranteed `POST /rest/logout`, even on `SIGTERM`/`SIGINT`).
- **Switch-Safe Concurrency & Runtime Budget:** Inter-process `flock` slot limiter caps concurrent REST sessions to at most **3 per switch** (leaving 2 of Brocade's 5 slots free for admins/SANnav) alongside a configurable global runtime budget (`--max-runtime`).
- **Automatic Virtual Fabrics (FID) Discovery:** Automatically discovers and monitors all active Virtual Fabrics (`?vf-id=<fid>`) or restricts to explicit FIDs.
- **Dual-Unit Optical SFP Monitoring:** Displays and graphs optical RX/TX power in **both µW and dBm**, evaluates hardware warning/alarm thresholds, parses FOS 9.1 & 9.2 RDP optical link-loss attenuation (dB), and handles offline ports cleanly.
- **Enterprise-Ready Security:** `trust_env=False` (no proxy-hijacking / `.netrc` leaks), Checkmk Password Store support, TLS certificate verification using Checkmk's site CA bundle, and payload/decompression guards. See [SECURITY.md](SECURITY.md) for details.

---

## Screenshots

### Brocade X7-4 Director (FOS 9.2, Virtual Fabrics, Blades, TruFOS — Lab `critical` Scenario)
![Brocade X7-4 Director Services](docs/screenshots/X7-4_sim.png)

### Brocade G720 Switch (FOS 9.1 — Lab `degraded` Scenario)
![Brocade G720 Switch Services](docs/screenshots/G720_sim.png)

### SFP Optical Power Details & Dual Graphs (µW & dBm + RDP Link Loss)
![SFP Optical Power Graphs in uW and dBm](docs/screenshots/sfp_graph.png)

### Special Agent Configuration Rule
![Brocade FOS REST API Special Agent Rule](docs/screenshots/brocade_rule.png)

---

## Installation & Setup

1. Download the latest `brocade_fos_rest-<version>.mkp` from [GitHub Releases](https://github.com/DerKarol-dev/cmk_brocade_fos_rest/releases) (or the Checkmk Exchange).
2. Install and enable the package via **Setup → Maintenance → Extension packages** (or CLI: `mkp add brocade_fos_rest-1.0.2.mkp && mkp enable brocade_fos_rest 1.0.2`).
3. Create a rule under **Setup → Agents → Other integrations → Brocade FOS REST API**:
   - **Important:** Always restrict the rule under **Conditions** (*Explicit hosts*, a dedicated *Folder*, or *Host tags/labels*) to your Brocade switches! Without a host condition, Checkmk applies the special agent to all hosts in the folder and replaces the standard Checkmk agent.
   - **Least-privilege switch account:** Create a dedicated **read-only** monitoring user on the Brocade switch (e.g. role `user` with `Security=O` if HTTPS certificate inspection is desired) — never use `admin`. Store the password in the **Checkmk Password Store**.
   - **TLS & Internal CAs:** Certificate verification (`verify_ssl=True`) is enabled by default and automatically trusts CAs configured under **Setup → General → Global Settings → Trusted certificate authorities for SSL**. If Checkmk hosts use short names while switch certificates use FQDNs, configure the optional **DNS domain suffix** in the rule.
   - **Live vs. Optional Caching:** All sections (including SFPs) are queried **live by default** (`0s`). Optional caching (`cache_ttl_sfp`, `cache_ttl_static`) can be enabled per rule for very large directors to reduce API request volume and runtime; a live REST login still occurs whenever live sections (FRUs, HA, FC ports, switches) are enabled.
4. On your Brocade switch hosts, set **Checkmk agent / API integrations** to **`Configured API integrations, no Checkmk agent`** (and **SNMP** to **`No SNMP`**).
5. Run **Service discovery** and activate changes.

---

## Monitored Services & Rulesets

| Service | Plugin Name | Key Metrics / Details | Ruleset |
| --- | --- | --- | --- |
| `Chassis` | `brocade_fos_rest_chassis` | Model, FOS version, REST API version, S/N, WWN, VF FIDs | — |
| `HA Status` | `brocade_fos_rest_ha` | Active/standby CP, heartbeat, sync state, standby health | — |
| `System Resources` | `brocade_fos_rest_system` | CPU, Memory, Flash utilization (%) | *Brocade FOS REST System Resources* |
| `Switch <item>` | `brocade_fos_rest_switches` | Operational state, Domain ID, role, fabric members, uptime | *Hardware, Sensor & VF Discovery* |
| `Blade <item>` | `brocade_fos_rest_blades` | Slot, model, type, state, FC port count, power (W) | *Hardware, Sensor & VF Discovery* |
| `PSU <item>` | `brocade_fos_rest_psu` | State, power (W), load (%), input voltage (V), temp (°C) | *Brocade FOS REST Power Supplies* |
| `Fan <item>` | `brocade_fos_rest_fans` | State, RPM speed, airflow direction | *Brocade FOS REST Fans* |
| `Temp <item>` | `brocade_fos_rest_sensors` | Sensor hardware state and temperature (°C) | *Brocade FOS REST Temperature Sensors* |
| `FC Port <item>` | `brocade_fos_rest_fcports` | State, alias, type, speed, RX/TX throughput, peak util, frames, CRC/C3/link errors | *Brocade FOS REST Fibre Channel Ports* & *FC Port & SFP Discovery* |
| `SFP <item>` | `brocade_fos_rest_sfp` | Optical RX/TX in **µW & dBm**, temp (°C), bias current (mA), voltage (V), RDP link loss (dB) | *Brocade FOS REST SFP / Media Transceivers* & *FC Port & SFP Discovery* |
| `Certificate <item>` | `brocade_fos_rest_certificates` | HTTPS & TruFOS expiration date and remaining days (`valid-to`, OpenSSL verbose, PEM) | *Brocade FOS REST Certificates (incl. TruFOS)* |
| `License <item>` *(opt-in)* | `brocade_fos_rest_licenses` | Installed features, POD capacity, time-based license expiry | *Brocade FOS REST Switch Licenses* |

- **HW/SW Inventory (`brocade_fos_rest`):** Populates `hardware.system`, `software.os` (Brocade Fabric OS), `hardware.components.modules` (populated director blades), and `networking.transceivers` (SFPs incl. serials, wavelengths, and RX/TX power in µW & dBm).
- **SFP Optical Thresholds:** By default, transceiver warning/alarm thresholds reported by the Brocade switch are evaluated (`Use SFP hardware thresholds from switch`). You can override them at any time via **Brocade FOS REST SFP / Media Transceivers** (e.g. custom lower RX/TX levels such as `300 / 100 µW`). On offline ports, only lower optical thresholds are suppressed while upper thresholds remain active. Disabling switch thresholds without configuring custom levels disables optical threshold alerting (graphing only).
- **Clean Discovery Defaults:** Empty blade/PSU/fan/sensor slots (`absent`/`vacant`), offline Virtual Fabrics, unpopulated FC ports (`no-module`), `persistent-disable` ports, and empty certificate slots/CSRs are automatically skipped by default (configurable via discovery rulesets).

---

## Local Test Environment (Podman / Docker)

The repository ships with a self-contained lab under [`env/`](env/) and [`simulator/`](simulator/) using official Checkmk images and two lightweight Brocade FOS REST simulators:

- **`cmk-dev`:** Checkmk 2.5 Community (`http://127.0.0.1:8080/cmk/check_mk/`, `cmkadmin` / `cmkadmin`)
- **`cmk-23`:** Checkmk 2.3 Raw (`http://127.0.0.1:8081/cmk/check_mk/`, `cmkadmin` / `cmkadmin`)
- **`cmk-24`** *(optional profile `cmk24`)*: Checkmk 2.4 Raw (`http://127.0.0.1:8082/cmk/check_mk/`, `cmkadmin` / `cmkadmin`)
- **`brocade-sim-91`:** Simulated Brocade G720 (FOS `v9.1.1c`, API `1.24.0`, VF disabled) on `https://127.0.0.1:8441` (`monitoring` / `brocade123`)
- **`brocade-sim-92`:** Simulated Brocade X7-4 Director (FOS `v9.2.1a`, API `2.0.0`, VF enabled: FID `128`, `10`, offline `20`, Blades, TruFOS) on `https://127.0.0.1:8442` (`monitoring` / `brocade123`)

> A pre-built simulator image is also published automatically to `ghcr.io/derkarol-dev/cmk_brocade_fos_rest-simulator:latest`.

### Quickstart Lab

```bash
cd env
podman compose up -d --build
# Optional: also start Checkmk 2.4
# podman compose --profile cmk24 up -d

# Wait until Checkmk is ready, then configure simulator hosts & special agent rule:
podman exec -i -u cmk cmk-23 python3 - < setup_checkmk_hosts.py
podman exec -i -u cmk cmk-dev python3 - < setup_checkmk_hosts.py
```

### Switching Simulator Scenarios Live

Available scenarios: `healthy`, `degraded`, `critical`.

```bash
curl -sk -X POST https://127.0.0.1:8441/_sim/scenario -d '{"scenario":"degraded"}'
curl -sk -X POST https://127.0.0.1:8442/_sim/scenario -d '{"scenario":"critical"}'
curl -sk https://127.0.0.1:8442/_sim/status
```

### Running Unit Tests & Security E2E Suite

```bash
# Fast standalone unit tests (no Checkmk installation required)
pytest -v

# Full 11-point Security & End-to-End Audit Suite against the running lab
./env/security_test.sh
```

### Rebuilding the Universal `.mkp` Package

```bash
podman exec -u cmk cmk-23 bash -lc '
  mkp disable brocade_fos_rest 1.0.2 2>/dev/null || true
  mkp remove brocade_fos_rest 1.0.2 2>/dev/null || true
  rm -rf ~/local/lib/python3/cmk_addons/plugins/brocade_fos_rest &&
  mkdir -p ~/local/lib/python3/cmk_addons/plugins &&
  cp -r /workspace/plugin/brocade_fos_rest ~/local/lib/python3/cmk_addons/plugins/brocade_fos_rest &&
  chmod +x ~/local/lib/python3/cmk_addons/plugins/brocade_fos_rest/libexec/agent_brocade_fos_rest &&
  mkp package /workspace/plugin/manifest &&
  cp ~/var/check_mk/packages_local/brocade_fos_rest-1.0.2.mkp /workspace/dist/brocade_fos_rest-1.0.2.mkp &&
  chmod 644 /workspace/dist/brocade_fos_rest-1.0.2.mkp
'
```

---

## Contributing & Changelog

- See [CHANGELOG.md](CHANGELOG.md) for version history.
- Found a bug or want to request support for another Brocade FOS REST endpoint? Please open an issue via [GitHub Issues](https://github.com/DerKarol-dev/cmk_brocade_fos_rest/issues).
- For security vulnerabilities, please follow [SECURITY.md](SECURITY.md).
