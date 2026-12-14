# Changelog

All notable changes to `brocade_fos_rest` are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.3] - 2026-12-14

### Fixed
- **Special Agent Executable Permissions (`libexec/agent_brocade_fos_rest`):** Set mode `0755` (`+x`) directly in the repository and enforce executable-bit verification in CI, unit tests, and release MKP audits.
- **Ruleset Validation (`rulesets/special_agent.py`):** Require at least one selected section when overriding `Information sections to fetch` (prevents silently falling back to all sections on empty selection) and cap `custom_host` length to 253 characters.
- **Principal Switch Role Parsing (`agent_based/chassis_system.py`):** Use `safe_bool` when evaluating `principal` so boolean/string (`"true"`) values are recognized in addition to numeric `1`.

### Changed
- **Checkmk Exchange Readiness:** Added GPLv2 (`SPDX-License-Identifier: GPL-2.0-or-later`) headers to all packaged plugin files, aligned package docstring to Checkmk 2.3+, updated manifest description to include optional Switch Licenses, polished `README.md`, and added Checkmk Exchange upload documentation (`docs/CHECKMK_EXCHANGE.md`).

## [1.0.2] - 2026-12-09

### Fixed
- **Checkman Manual Page Location (`plugin/manifest`, `checkman/`):** Moved all 12 checkman manual pages from the deprecated legacy `local/share/check_mk/checkman/` package part into the modern Checkmk 2.3+ add-on layout (`local/lib/python3/cmk_addons/plugins/brocade_fos_rest/checkman/`). This eliminates the Checkmk 2.3/2.4 deprecation warnings in *Extension packages* / *Analyze configuration* ("Check man page uses an API (legacy)...") and ensures `cmk -M` resolves all manual pages on Checkmk 2.3, 2.4, and 2.5.

## [1.0.1] - 2026-12-08

### Fixed
- **SFP Hardware Thresholds (`sfp_media.py`):** Removed hardcoded default lower optical power levels (`300/100 µW`) from `check_default_parameters` so switch-reported transceiver warning/alarm thresholds are honored out-of-the-box when `Use SFP hardware thresholds from switch` is enabled (custom lower levels can still be set via the ruleset, where `300/100 µW` remains prefilled as a convenience suggestion).
- **SFP Offline Port Handling (`sfp_media.py`, `rulesets/check_parameters.py`):** `Ignore low optical power (RX/TX) on offline ports` now suppresses only lower optical power thresholds while keeping upper thresholds active, and updated the UI label to accurately reflect RX/TX behavior.
- **FC Port Utilization Calculation (`fcports.py`):** Switched effective payload bandwidth calculation from `speed / 8` to Fibre Channel's actual `speed / 10` payload rate (e.g. 16G ≈ 1,600 MB/s, 32G ≈ 3,200 MB/s, 64G ≈ 6,400 MB/s) so peak utilization reaches 100% under real full load.
- **Chassis Cache with Manual `--vf-ids` (`agent_brocade_fos_rest.py`):** Restoring cached chassis metadata now preserves manually configured `--vf-ids` even when `vf-enabled` is `false`.
- **Malformed Chassis Response Handling (`agent_brocade_fos_rest.py`):** Invalid or non-JSON HTTP 200 responses on mandatory (`optional=False`) endpoints such as `brocade-chassis/chassis` now raise a clear error instead of exiting with code 0 and an empty chassis section.

### Changed
- **HTTP Protocol Warning (`rulesets/special_agent.py`):** Added an explicit security warning on the `Protocol` option noting that HTTP transmits credentials in plaintext and requires adjusting the TCP port manually.
- **Documentation (`README.md`):** Clarified that optional caching reduces API request volume and runtime on large directors while live sections still perform a REST login.

## [1.0.0] - 2026-12-08

### Added
- **Special Agent (`agent_brocade_fos_rest`):**
  - 100% native Brocade Fabric OS (FOS 9.1, 9.2+) YANG/JSON REST API monitoring without SNMP.
  - Native FOS session authentication (`POST /rest/login` -> `Custom_Basic`) with guaranteed `POST /rest/logout` cleanup (including `SIGTERM`/`SIGINT` handling).
  - Automatic Virtual Fabrics (FID) discovery (`?vf-id=<fid>`) and optional manual FID filtering.
  - Inter-process `flock` concurrency cap (max. 3 concurrent REST sessions per switch to keep slots free for admins/SANnav).
  - Configurable global runtime budget (`--max-runtime`) and optional site-local caching (`cache_ttl_sfp`, `cache_ttl_static`; live by default).
  - Checkmk Password Store integration, TLS verification using Checkmk's site CA bundle, hostname/FQDN + optional DNS domain suffix support, and field-whitelisted payload trimming.
- **Check Plugins (Checkmk 2.3 / 2.4 / 2.5 `cmk.agent_based.v2`):**
  - `Chassis`: Product model, FOS version, REST API version, serial number, WWN, Virtual Fabric status.
  - `HA Status`: Active/standby CP, heartbeat, HA synchronization, and standby health.
  - `System Resources`: CPU, memory, and flash utilization with graphs and configurable thresholds.
  - `Switch %s`: Logical switch operational status, domain ID, role, fabric member count, and uptime.
  - `Blade %s`: Director blades with model, type, state, FC port count, and power consumption.
  - `PSU %s`: Power supply operational state, power consumption, load percentage, input voltage, and temperature.
  - `Fan %s`: Fan operational state, RPM speed with lower/upper thresholds, and airflow direction.
  - `Temp %s`: Hardware temperature sensors with configurable lower/upper levels.
  - `FC Port %s`: Operational/physical state, alias, port type, speed, throughput, frame rates, peak utilization, and error rates (CRC, Class-3 discards, link failures, loss of sync, encoding errors, BB-credit zero).
  - `SFP %s`: Optical RX/TX power displayed and graphed in both **µW** and **dBm**, temperature, laser current, supply voltage, switch hardware thresholds, offline-port handling, and FOS 9.1/9.2 RDP optical link-loss parsing.
  - `Certificate %s`: HTTPS and TruFOS certificate expiration monitoring (parses `valid-to`, OpenSSL `certificate-verbose`, and PEM certificates).
  - `License %s` *(optional)*: Installed features, POD capacity, and time-based license expirations.
- **Discovery & Check Parameter Rulesets (`cmk.rulesets.v1`):**
  - Discovery rulesets to exclude absent/vacant blades, FRUs, sensors, offline Virtual Fabrics, and persistent-disabled ports by default.
  - Parameter rulesets for System Resources, PSUs, Fans, Temperature Sensors, FC Ports, SFPs, Certificates, and Switch Licenses.
- **Graphing & HW/SW Inventory:**
  - Dedicated `cmk.graphing.v1` metrics, dual µW/dBm SFP optical power graphs, and perfometers.
  - HW/SW Inventory populating system hardware, Fabric OS version, director blades, and SFP transceivers.
- **Documentation, Tests & Lab:**
  - Checkman manual pages for all 12 check plugins.
  - `pytest` unit test suite and GitHub Actions CI/CD workflows.
  - Self-contained Podman/Docker lab with FOS 9.1 (G720) and FOS 9.2 (X7-4 Director) REST simulators and security E2E audit suite.
