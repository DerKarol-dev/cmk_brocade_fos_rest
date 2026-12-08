# Changelog

All notable changes to `brocade_fos_rest` are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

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
