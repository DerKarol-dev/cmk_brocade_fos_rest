# Checkmk Exchange Upload Guide (`brocade_fos_rest`)

This document contains the ready-to-paste metadata, Markdown description, release notes, and pre-upload checklist for publishing **`brocade_fos_rest`** on the [Checkmk Exchange](https://exchange.checkmk.com).

---

## Exchange Metadata Fields

- **Package file:** `dist/brocade_fos_rest-1.0.3.mkp`
- **Package name:** `brocade_fos_rest`
- **Title:** `Brocade FOS REST-API Monitoring`
- **Version:** `1.0.3`
- **Minimum Checkmk Version:** `2.3.0` (tested on Checkmk 2.3, 2.4, and 2.5 — all editions)
- **Usable until:** *(empty / `None`)*
- **Author:** `DerKarol`
- **License:** `GPLv2`
- **Category / Class:** `Storage` (or `Hardware` / `Networking`)
- **Project / Source URL:** `https://github.com/DerKarol-dev/cmk_brocade_fos_rest`
- **Dependencies:** None (uses only standard Checkmk Python libraries: `requests`, `urllib3`, `pydantic`, `cryptography`)
- **Short Summary:**
  > Native Brocade Fabric OS (FOS 9.1, 9.2+) REST-API monitoring for Fibre Channel switches and directors — 100% REST API, no SNMP and no SANnav required. Includes Virtual Fabrics auto-discovery, dual-unit SFP optical power (µW & dBm), TruFOS certificates, graphing, and HW/SW inventory.

---

## Screenshots to Upload on Checkmk Exchange

Upload the PNG files from `docs/screenshots/` directly in the Exchange upload form:

1. `docs/screenshots/X7-4_sim.png` — Brocade X7-4 Director (FOS 9.2, Virtual Fabrics, Blades, TruFOS)
2. `docs/screenshots/G720_sim.png` — Brocade G720 Switch (FOS 9.1)
3. `docs/screenshots/sfp_graph.png` — SFP Optical Power Dual Graphs (µW & dBm + RDP Link Loss)
4. `docs/screenshots/brocade_rule.png` — Brocade FOS REST API Special Agent Configuration Rule

---

## Exchange Description (Copy & Paste Markdown)

```markdown
# Brocade FOS REST-API Monitoring (`brocade_fos_rest`)

Modern Checkmk 2.3+ extension package for monitoring **Brocade Fabric OS (FOS 9.1, 9.2+)** Fibre Channel switches and directors natively via the YANG/JSON REST API — **100% REST API, no SNMP and no SANnav required**.

Built as a low-overhead alternative to SNMP polling (which can cause high CPU load on Brocade switches), this plugin uses Checkmk's modern APIs (`cmk.agent_based.v2`, `cmk.rulesets.v1`, `cmk.server_side_calls.v1`, `cmk.graphing.v1`) and works across **Checkmk 2.3, 2.4, and 2.5** (Raw/Community, Enterprise/Pro, and Cloud/Ultimate editions) without any external Python dependencies.

## Key Features

- **100% Native Brocade FOS REST API:** Clean session lifecycle (`POST /rest/login` → `Custom_Basic` token → guaranteed `POST /rest/logout`, even on `SIGTERM`/`SIGINT`).
- **Switch-Safe Session Limiter & Runtime Budget:** Inter-process `flock` slot limiter caps concurrent REST sessions to at most **3 per switch** (leaving 2 of Brocade's 5 slots free for admins/SANnav) alongside a configurable total runtime budget (`--max-runtime`).
- **Automatic Virtual Fabrics (FID) Discovery:** Automatically discovers and monitors all active Virtual Fabrics (`?vf-id=<fid>`) or restricts to explicit FIDs. Offline/disabled Virtual Fabrics are skipped by default.
- **Dual-Unit Optical SFP Monitoring:** Displays and graphs optical RX/TX power in **both µW and dBm**, evaluates transceiver hardware thresholds out-of-the-box (overridable via WATO rules), parses FOS 9.1 & 9.2 RDP optical link-loss attenuation (dB), and handles offline ports cleanly.
- **Security Hardened:** Checkmk Password Store support (zero plaintext credentials in `cmk -D`), TLS verification using Checkmk's site CA bundle (with optional DNS domain suffix for short hostnames), `trust_env=False` (no proxy hijacking / `.netrc` leaks), and strict payload/decompression guards.

## Monitored Services (12 Check Plugins + HW/SW Inventory)

| Service | Details & Metrics |
| --- | --- |
| **Chassis** | Product model, FOS firmware version, REST API version, S/N, WWN, Virtual Fabric FIDs |
| **HA Status** | Active/standby CP, heartbeat, HA synchronization, standby CP health |
| **System Resources** | CPU, Memory, and Flash utilization (%) with graphs & configurable thresholds |
| **Switch `<item>`** | Operational state, Domain ID, Principal/Subordinate role, fabric members, uptime |
| **Blade `<item>`** | Director blade slot, model, type, state, FC port count, power consumption (W) |
| **PSU `<item>`** | Operational state, power consumption (W), load (%), input voltage (V), temperature (°C) |
| **Fan `<item>`** | Operational state, RPM speed (lower/upper levels), airflow direction |
| **Temp `<item>`** | Hardware sensor state and temperature (°C) with lower/upper levels |
| **FC Port `<item>`** | Operational/physical state, alias, port type, speed, RX/TX throughput, peak utilization, frame rates, CRC/C3/link/sync/encoding/BB-credit-zero error rates |
| **SFP `<item>`** | Optical RX/TX power in **µW & dBm**, temperature (°C), laser bias current (mA), voltage (V), RDP optical link loss (dB) |
| **Certificate `<item>`** | HTTPS & TruFOS certificate expiration monitoring (`valid-to`, OpenSSL verbose, PEM) |
| **License `<item>`** *(opt-in)* | Installed features, POD capacity consumption, time-based license expiration |
| **HW/SW Inventory** | Populates `hardware.system`, `software.os`, `hardware.components.modules` (blades), and `networking.transceivers` (SFPs) |

## Quick Setup

1. Install and enable the `.mkp` package via **Setup → Maintenance → Extension packages** (or `mkp add` / `mkp enable`).
2. Create a dedicated **read-only** user on your Brocade switch (e.g. role `user`, with `Security=O` if HTTPS certificate inspection is needed) — never use `admin`. Store the password in the **Checkmk Password Store**.
3. Configure **Setup → Agents → Other integrations → Brocade FOS REST API**:
   - **Important:** Always restrict the rule under **Conditions** (explicit hosts, dedicated folder, or host tags/labels) to your Brocade switches!
   - Keep **SSL certificate verification** enabled in production (automatically trusts CAs configured in Checkmk Global Settings).
4. On your Brocade switch hosts, set **Checkmk agent / API integrations** to **Configured API integrations, no Checkmk agent** and **SNMP** to **No SNMP**.
5. Run **Service discovery** and activate changes.

## Source Code, Lab & Issues

- **GitHub Repository:** https://github.com/DerKarol-dev/cmk_brocade_fos_rest
- **Bug Reports & Feature Requests:** https://github.com/DerKarol-dev/cmk_brocade_fos_rest/issues
- **Security Policy:** https://github.com/DerKarol-dev/cmk_brocade_fos_rest/blob/main/SECURITY.md
```

---

## Release Notes for Version `1.0.3` (Copy & Paste)

```markdown
- Set executable permission (`0755`) directly on `libexec/agent_brocade_fos_rest` in source and enforced executable-bit verification in CI, tests, and MKP audits.
- Added GPLv2 (`SPDX-License-Identifier: GPL-2.0-or-later`) headers to all packaged plugin files.
- Added non-empty validation on the optional `Information sections to fetch` ruleset field and length limit on `custom_host`.
- Improved logical switch `principal` role parsing to also support boolean/string values (`"true"`).
- Modern Checkmk 2.3+ `cmk_addons_plugins` layout (including all 12 checkman manual pages — zero deprecation warnings on Checkmk 2.3, 2.4, and 2.5).
```

---

## Pre-Upload Checklist

- [x] SemVer 3-digit version (`1.0.3`) in `plugin/manifest`
- [x] Only modern `cmk_addons_plugins` layout (no legacy `checkman.tar`, `checks.tar`, or `web.tar`)
- [x] All 12 checkman manual pages resolved cleanly via `cmk -M`
- [x] `libexec/agent_brocade_fos_rest` executable (`0755`) inside MKP archive
- [x] Zero `.pyc`, `__pycache__`, world-writable files, or test credentials inside MKP archive
- [x] `ruff check` and `pytest` (all unit tests) passing
- [x] Built cleanly on Checkmk 2.3 container (`brocade_fos_rest-1.0.3.mkp` + `.sha256`)
- [ ] Create Git commit & tag `v1.0.3` and push to GitHub (triggers Release workflow)
- [ ] Upload `dist/brocade_fos_rest-1.0.3.mkp` + screenshots on https://exchange.checkmk.com
