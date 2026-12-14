# Copyright (C) 2026 DerKarol
# SPDX-License-Identifier: GPL-2.0-or-later
"""Certificate check plugin (incl. Brocade TruFOS and HTTPS certificates)."""

from __future__ import annotations

import datetime as dt
import re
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
    parse_json_section,
    safe_int,
)

MAX_PEM_BYTES = 65536
_NOT_AFTER_RE = re.compile(r"Not\s+After\s*:\s*([^\r\n]+)", re.IGNORECASE)
_NOT_BEFORE_RE = re.compile(r"Not\s+Before\s*:\s*([^\r\n]+)", re.IGNORECASE)
_ISSUER_RE = re.compile(r"^\s*Issuer\s*:\s*([^\r\n]+)", re.IGNORECASE | re.MULTILINE)


def _parse_date_str(raw_date: str) -> dt.date | None:
    raw = " ".join(raw_date.strip().split())
    if not raw or raw.lower() in ("none", "n/a", "null"):
        return None
    # Strip trailing timezone labels like GMT / UTC
    clean = re.sub(r"\s+(GMT|UTC)$", "", raw, flags=re.IGNORECASE).strip()
    for candidate, fmt in (
        (clean[:10], "%Y-%m-%d"),
        (clean[:10], "%m/%d/%Y"),
        (clean[:19], "%Y-%m-%dT%H:%M:%S"),
        (clean[:19], "%Y-%m-%d %H:%M:%S"),
        (clean, "%b %d %H:%M:%S %Y"),
        (clean, "%b %d %Y"),
        (clean, "%d %b %Y"),
        (clean, "%m/%d/%Y"),
    ):
        try:
            return dt.datetime.strptime(candidate, fmt).date()
        except ValueError:
            continue
    return None


def _extract_cert_info(cert: dict[str, Any]) -> tuple[dt.date | None, str, str, str]:
    """Extract (expiration_date, valid_to_display, valid_from_display, issuer)."""
    valid_to_raw = str(cert.get("valid-to") or cert.get("expiration-date") or "").strip()
    valid_from_raw = str(cert.get("valid-from") or cert.get("generation-date") or "").strip()
    issuer = str(cert.get("issuer") or "").strip()
    verbose = str(cert.get("certificate-verbose") or "")
    pem = str(cert.get("certificate") or "")

    # 1. Explicit valid-to / expiration-date field (e.g., TruFOS or normalized payloads)
    exp_date = _parse_date_str(valid_to_raw)
    if exp_date is not None:
        return exp_date, valid_to_raw, valid_from_raw or "n/a", issuer or "n/a"

    # 2. Brocade FOS certificate-verbose text (OpenSSL format: "Not After : Aug 16 10:31:43 2024 GMT")
    if verbose:
        m_after = _NOT_AFTER_RE.search(verbose)
        if m_after:
            not_after_str = m_after.group(1).strip()
            exp_date = _parse_date_str(not_after_str)
            if not valid_from_raw:
                m_before = _NOT_BEFORE_RE.search(verbose)
                if m_before:
                    valid_from_raw = m_before.group(1).strip()
            if not issuer:
                m_issuer = _ISSUER_RE.search(verbose)
                if m_issuer:
                    issuer = m_issuer.group(1).strip()
            if exp_date is not None:
                return exp_date, not_after_str, valid_from_raw or "n/a", issuer or "n/a"
            if not valid_to_raw:
                valid_to_raw = not_after_str

    # 3. Raw PEM certificate block via cryptography (bundled with Checkmk Python)
    if "-----BEGIN CERTIFICATE-----" in pem and len(pem) <= MAX_PEM_BYTES:
        try:
            from cryptography import x509  # type: ignore[import-not-found]

            x509_cert = x509.load_pem_x509_certificate(pem.encode("utf-8"))
            not_after = getattr(x509_cert, "not_valid_after_utc", None) or x509_cert.not_valid_after
            not_before = getattr(x509_cert, "not_valid_before_utc", None) or x509_cert.not_valid_before
            if not issuer:
                issuer = x509_cert.issuer.rfc4514_string()
            return (
                not_after.date(),
                not_after.date().isoformat(),
                not_before.date().isoformat(),
                issuer or "n/a",
            )
        except Exception:  # noqa: BLE001
            pass

    return None, valid_to_raw, valid_from_raw or "n/a", issuer or "n/a"


def _is_certificate_installed(cert: dict[str, Any]) -> bool:
    """Return False for CSRs and empty/uninstalled Brocade certificate slots."""
    entity = str(cert.get("certificate-entity") or "").strip().lower()
    if entity == "csr":
        return False
    valid_to = str(cert.get("valid-to") or cert.get("expiration-date") or "").strip()
    verbose = str(cert.get("certificate-verbose") or "").strip()
    pem = str(cert.get("certificate") or "").strip()
    if "CERTIFICATE REQUEST-----" in pem and "-----BEGIN CERTIFICATE-----" not in pem:
        return False
    has_payload = bool(
        (valid_to and valid_to.lower() not in ("none", "n/a", "null"))
        or verbose
        or ("-----BEGIN CERTIFICATE-----" in pem)
    )
    return has_payload


def parse_certificates(string_table: Any) -> dict[str, dict[str, Any]]:
    raw = ensure_dict_list(parse_json_section(string_table))
    if not raw:
        return {}
    parsed: dict[str, dict[str, Any]] = {}
    for idx, cert in enumerate(raw, start=1):
        entity = str(cert.get("certificate-entity") or cert.get("certificate-type") or f"cert-{idx}").strip()
        ctype = str(cert.get("certificate-type") or entity).strip()
        if entity.lower() in ("trufos", "https"):
            item = entity.upper()
        elif ctype.lower() in ("trufos", "https") and entity.lower() in ("switch", "cert", "ca-server"):
            item = ctype.upper()
        elif entity.lower() == ctype.lower():
            item = entity
        else:
            item = f"{entity} ({ctype})"
        if item in parsed:
            if not _is_certificate_installed(cert):
                continue
            if _is_certificate_installed(parsed[item]):
                cname = str(cert.get("certificate-name") or "").strip()
                suffix = cname if cname and cname.lower() != "none" else f"#{idx}"
                candidate = f"{item} {suffix}"
                if candidate in parsed:
                    candidate = f"{item} {suffix} #{idx}"
                counter = 2
                while candidate in parsed:
                    candidate = f"{item} #{idx}_{counter}"
                    counter += 1
                item = candidate
        parsed[item] = cert
    return parsed


agent_section_brocade_fos_rest_certificates = AgentSection(
    name="brocade_fos_rest_certificates",
    parse_function=parse_certificates,
)


def discover_certificates(section: dict[str, dict[str, Any]]) -> DiscoveryResult:
    for item, cert in section.items():
        if not _is_certificate_installed(cert):
            continue
        yield Service(item=item)


def check_certificates(
    item: str,
    params: Mapping[str, Any],
    section: dict[str, dict[str, Any]],
) -> CheckResult:
    cert = section.get(item)
    if not cert or not _is_certificate_installed(cert):
        return

    exp_date, valid_to_raw, valid_from_raw, issuer = _extract_cert_info(cert)

    if exp_date is None:
        yield Result(
            state=State.UNKNOWN,
            summary=f"Unable to parse expiration date: '{valid_to_raw}'",
        )
        return

    today = dt.datetime.now(dt.timezone.utc).date()
    days_left = (exp_date - today).days

    if days_left < 0:
        yield Metric("brocade_fos_rest_cert_days_left", days_left)
        yield Result(
            state=State.CRIT,
            summary=f"Certificate EXPIRED {abs(days_left)} days ago (expired {exp_date.isoformat()})",
            details=f"Issuer: {issuer}\nValid From: {valid_from_raw}\nValid To: {valid_to_raw}",
        )
        return

    yield from check_levels(
        days_left,
        levels_lower=params.get("days_left_levels"),
        metric_name="brocade_fos_rest_cert_days_left",
        render_func=lambda v: f"{int(v)} days",
        label="Valid for",
    )
    yield Result(
        state=State.OK,
        summary=f"Expires: {exp_date.isoformat()}",
        details=f"Expires: {exp_date.isoformat()}\nIssuer: {issuer}\nValid from: {valid_from_raw}",
    )


check_plugin_brocade_fos_rest_certificates = CheckPlugin(
    name="brocade_fos_rest_certificates",
    service_name="Certificate %s",
    discovery_function=discover_certificates,
    check_function=check_certificates,
    check_ruleset_name="brocade_fos_rest_certificates",
    check_default_parameters={
        "days_left_levels": ("fixed", (30, 14)),
    },
)


# ======================================================================
# Optional Switch Licenses (opt-in via Special Agent 'licenses' section)
# ======================================================================
def _is_trufos_license_entry(lic: dict[str, Any]) -> bool:
    name = str(lic.get("name") or "").lower()
    if "trufos" in name:
        return True
    features_obj = lic.get("features")
    if isinstance(features_obj, dict):
        feats = features_obj.get("feature", [])
        if isinstance(feats, str):
            feats = [feats]
        if isinstance(feats, list):
            for feat in feats:
                low = str(feat).lower()
                if "trufos" in low or "trusted fos" in low:
                    return True
    if lic.get("active-firmware-version") or lic.get("target-firmware-version"):
        return True
    return False


def parse_licenses(string_table: Any) -> dict[str, dict[str, Any]]:
    raw = ensure_dict_list(parse_json_section(string_table))
    if not raw:
        return {}
    parsed: dict[str, dict[str, Any]] = {}
    for idx, lic in enumerate(raw, start=1):
        name = str(lic.get("name") or f"license-{idx}").strip()
        parsed[name] = lic
    return parsed


agent_section_brocade_fos_rest_licenses = AgentSection(
    name="brocade_fos_rest_licenses",
    parse_function=parse_licenses,
)


def discover_licenses(section: dict[str, dict[str, Any]]) -> DiscoveryResult:
    for item, lic in section.items():
        # TruFOS entries are monitored by the dedicated 'Certificate TRUFOS' check
        if _is_trufos_license_entry(lic):
            continue
        yield Service(item=item)


def check_licenses(
    item: str,
    params: Mapping[str, Any],
    section: dict[str, dict[str, Any]],
) -> CheckResult:
    lic = section.get(item)
    if not lic:
        return

    features_obj = lic.get("features")
    feature_list: list[str] = []
    if isinstance(features_obj, dict):
        raw_feats = features_obj.get("feature", [])
        if isinstance(raw_feats, str):
            feature_list = [raw_feats]
        elif isinstance(raw_feats, list):
            feature_list = [str(f) for f in raw_feats if f]

    capacity = safe_int(lic.get("capacity"))
    consumed = safe_int(lic.get("consumed"))
    exp_raw = str(lic.get("expiration-date") or "").strip()

    summary_parts: list[str] = []
    if feature_list:
        summary_parts.append(", ".join(feature_list))
    else:
        summary_parts.append("Installed")
    if capacity is not None and capacity > 0:
        summary_parts.append(f"Capacity: {consumed or 0}/{capacity}")

    exp_date = _parse_date_str(exp_raw) if exp_raw else None
    if exp_date is not None:
        today = dt.datetime.now(dt.timezone.utc).date()
        days_left = (exp_date - today).days
        if days_left < 0:
            yield Result(
                state=State.CRIT,
                summary=f"{', '.join(summary_parts)}, EXPIRED {abs(days_left)} days ago ({exp_date.isoformat()})",
            )
            return
        yield Result(state=State.OK, summary=", ".join(summary_parts))
        yield from check_levels(
            days_left,
            levels_lower=params.get("days_left_levels"),
            render_func=lambda v: f"{int(v)} days (expires {exp_date.isoformat()})",
            label="Valid for",
        )
    else:
        yield Result(state=State.OK, summary=", ".join(summary_parts))


check_plugin_brocade_fos_rest_licenses = CheckPlugin(
    name="brocade_fos_rest_licenses",
    service_name="License %s",
    discovery_function=discover_licenses,
    check_function=check_licenses,
    check_ruleset_name="brocade_fos_rest_licenses",
    check_default_parameters={
        "days_left_levels": ("fixed", (30, 14)),
    },
)
