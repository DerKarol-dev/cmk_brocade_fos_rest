#!/usr/bin/env python3
# Copyright (C) 2026 DerKarol
# SPDX-License-Identifier: GPL-2.0-or-later
"""Special Agent for monitoring Brocade FOS Fibre Channel switches via REST API.

Supports Brocade FOS 9.1, 9.2+ (and prepared for FOS 10.0 API versioning),
including Virtual Fabrics (auto-discovery of FIDs), max-3 concurrent REST
session limiting per switch, global runtime budget, SIGTERM-safe session
logout, and optional site-local caching for slow/static endpoints.
"""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import ipaddress
import json
import os
import re
import signal
import ssl
import stat
import sys
import tempfile
import time
import zlib
from collections.abc import Iterable, Sequence
from typing import Any

import requests
from requests.adapters import HTTPAdapter
import urllib3


MAX_RESPONSE_BYTES = 16 * 1024 * 1024  # 16 MiB memory-DoS guard
MAX_AUTH_RESPONSE_BYTES = 64 * 1024    # 64 KiB cap for login/logout responses
MAX_CONCURRENT_SESSIONS_HARD_CAP = 3   # Brocade FOS allows max 5; keep 2 slots free for admins/SANnav
STALE_CACHE_MAX_AGE = 3600             # Allow stale cache fallback up to 1 hour on transient timeout
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]+")
_HOSTNAME_RE = re.compile(
    r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*\.?$"
)

# Field whitelists (projections) to shrink agent stdout, cache size, and Checkmk JSON parsing
_CHASSIS_KEYS = frozenset({
    "product-name", "fos-version", "serial-number", "vendor-serial-number",
    "vendor-part-number", "chassis-wwn", "chassis-user-friendly-name",
    "part-number", "manufacturer", "vf-enabled", "vf-supported", "max-blades-supported",
})
_HA_KEYS = frozenset({
    "ha-enabled", "active-cp", "standby-cp", "heartbeat-up", "ha-synchronized", "standby-health",
})
_SYSTEM_KEYS = frozenset({"cpu-usage", "memory-usage", "flash-usage"})
_BLADE_KEYS = frozenset({
    "slot-number", "blade-state", "model-name", "blade-type", "power-consumption",
    "fc-port-count", "serial-number", "part-number", "firmware-version",
})
_PSU_KEYS = frozenset({
    "unit-number", "operational-state", "part-number", "serial-number",
    "power-source", "airflow-direction", "power-usage", "power-consumption",
    "power-production", "input-voltage", "temperature", "temperature-sensor-supported",
})
_FAN_KEYS = frozenset({
    "unit-number", "operational-state", "airflow-direction", "part-number", "serial-number", "speed",
})
_SENSOR_KEYS = frozenset({"category", "slot-number", "id", "state", "temperature"})
_LICENSE_KEYS = frozenset({
    "name", "features", "capacity", "consumed", "expiration-date",
    "generation-date", "active-firmware-version", "target-firmware-version",
})
_SWITCH_KEYS = frozenset({
    "name", "user-friendly-name", "operational-status", "is-enabled-state",
    "domain-id", "fabric-user-friendly-name", "principal", "up-time",
    "fcid-hex", "firmware-version",
})
_FABRIC_MEMBER_KEYS = frozenset({"name", "switch-user-friendly-name", "domain-id"})
_PORT_KEYS = frozenset({
    "name", "physical-state", "operational-status-string", "operational-status",
    "persistent-disable", "persistent-disable-v2", "is-enabled-state",
    "user-friendly-name", "port-type-string", "speed", "max-speed",
    "neighbor", "trunk-port-enabled", "trunk-port-enabled-v2",
})
_STATS_KEYS = frozenset({
    "name", "in-octets", "out-octets", "in-frames", "out-frames", "in-rate", "out-rate",
    "crc-errors", "class-3-discards", "link-failures", "loss-of-sync",
    "encoding-disparity-errors", "bb-credit-zero",
})
_MEDIA_KEYS = frozenset({
    "name", "rx-power", "tx-power", "temperature", "voltage", "current",
    "remote-media-signal-loss-v2", "remote-media-signal-loss",
    "vendor-name", "part-number", "serial-number", "wavelength", "connector", "media-distance",
    "low-warning-rx-power", "low-alarm-rx-power", "high-warning-rx-power", "high-alarm-rx-power",
    "low-warning-tx-power", "low-alarm-tx-power", "high-warning-tx-power", "high-alarm-tx-power",
    "high-warning-temperature", "high-alarm-temperature",
})


def _safe_bool(value: Any, default: bool = False) -> bool:
    """Safely convert JSON booleans, numeric 0/1, or string booleans ('true'/'false')."""
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        low = value.strip().lower()
        if low in ("true", "1", "yes", "on", "enabled"):
            return True
        if low in ("false", "0", "no", "off", "disabled", ""):
            return False
    return default


_PORT_OP_INT_MAP: dict[int, str] = {
    2: "online",
    3: "offline",
    5: "faulty",
    6: "testing",
}


def _port_op_status(port_info: dict[str, Any]) -> str:
    raw_str = str(port_info.get("operational-status-string") or "").strip().lower()
    if raw_str:
        return raw_str
    op_raw = port_info.get("operational-status")
    if isinstance(op_raw, str) and op_raw.strip() and not op_raw.strip().isdigit():
        return op_raw.strip().lower()
    try:
        op_int = int(op_raw) if op_raw is not None else None
    except (TypeError, ValueError):
        op_int = None
    if op_int is not None and op_int in _PORT_OP_INT_MAP:
        return _PORT_OP_INT_MAP[op_int]
    return ""


def _sanitize_log_text(text: str, max_len: int = 200) -> str:
    """Remove control characters/newlines and cap length to prevent log injection."""
    return _CONTROL_CHARS_RE.sub(" ", text).strip()[:max_len]


def _pick_keys(obj: dict[str, Any], allowed_keys: Iterable[str]) -> dict[str, Any]:
    """Return a compact dict containing only the whitelisted keys present in obj."""
    return {k: obj[k] for k in allowed_keys if k in obj}


def _strip_cert_hexdump(cert: dict[str, Any]) -> dict[str, Any]:
    """Keep all Brocade certificate fields except the large unused certificate-hexdump."""
    return {k: v for k, v in cert.items() if k != "certificate-hexdump"}


def _is_trufos_license(lic: dict[str, Any]) -> bool:
    """Detect Brocade TruFOS certificates returned under brocade-license/license."""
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


def _license_to_trufos_cert(lic: dict[str, Any]) -> dict[str, Any]:
    """Normalize a TruFOS entry from brocade-license/license into the certificates schema."""
    exp = str(lic.get("expiration-date") or "").strip()
    gen = str(lic.get("generation-date") or "").strip()
    return {
        "certificate-entity": "trufos",
        "certificate-type": "trufos",
        "certificate-name": str(lic.get("name") or "TRUFOS_CERT"),
        "issuer": "Broadcom TruFOS",
        "valid-from": gen,
        "valid-to": exp,
        "expiration-date": exp,
        "active-firmware-version": str(lic.get("active-firmware-version") or ""),
        "target-firmware-version": str(lic.get("target-firmware-version") or ""),
    }


def _resolve_ssl_verify(verify_ssl: bool) -> bool | str:
    """Use Checkmk's site CA bundle when verify_ssl=True even with trust_env=False."""
    if not verify_ssl:
        return False
    omd_root = os.environ.get("OMD_ROOT")
    if omd_root:
        ca_bundle = os.path.join(omd_root, "var", "ssl", "ca-certificates.crt")
        if os.path.isfile(ca_bundle):
            return ca_bundle
    return True


def _format_and_validate_host(host: str) -> str:
    """Validate hostname or IPv4/IPv6 address to prevent URL/authority injection."""
    clean = host.strip()
    if not clean or len(clean) > 253:
        raise ValueError("Invalid target host.")
    candidate = clean[1:-1] if clean.startswith("[") and clean.endswith("]") else clean
    try:
        ip = ipaddress.ip_address(candidate)
        return f"[{ip}]" if ip.version == 6 else str(ip)
    except ValueError:
        pass
    if not _HOSTNAME_RE.match(clean):
        raise ValueError(f"Invalid hostname syntax: {clean!r}")
    return clean


DEFAULT_SECTIONS = (
    "chassis",
    "ha",
    "system",
    "fans",
    "psu",
    "sensors",
    "blades",
    "certificates",
    "switches",
    "fcports",
    "sfp",
)


def _get_cache_root(host_key: str) -> str | None:
    """Return a site-local cache directory under $OMD_ROOT/tmp/check_mk/cache/brocade_fos_rest/."""
    omd_root = os.environ.get("OMD_ROOT")
    if not omd_root:
        return None
    parent_dir = os.path.join(omd_root, "tmp", "check_mk", "cache", "brocade_fos_rest")
    cache_dir = os.path.join(parent_dir, host_key)
    uid = os.getuid()
    try:
        for target_dir in (parent_dir, cache_dir):
            if os.path.lexists(target_dir):
                st = os.lstat(target_dir)
                if stat.S_ISLNK(st.st_mode) or not stat.S_ISDIR(st.st_mode) or st.st_uid != uid:
                    return None
            else:
                os.makedirs(target_dir, mode=0o700, exist_ok=True)
                st = os.lstat(target_dir)
                if stat.S_ISLNK(st.st_mode) or not stat.S_ISDIR(st.st_mode) or st.st_uid != uid:
                    return None
            os.chmod(target_dir, 0o700)
    except OSError:
        return None
    return cache_dir


class _SwitchSessionSlot:
    """Limits concurrent REST sessions per switch across parallel Checkmk workers (max 3)."""

    def __init__(
        self,
        cache_dir: str | None,
        max_sessions: int,
        deadline: float,
        log_fn: Any,
    ) -> None:
        self.cache_dir = cache_dir
        self.max_sessions = max(1, min(max_sessions, MAX_CONCURRENT_SESSIONS_HARD_CAP))
        self.deadline = deadline
        self.log = log_fn
        self._fd: int | None = None
        self._slot_idx: int | None = None

    def acquire(self) -> None:
        if not self.cache_dir:
            return
        open_flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
        waited = False
        while True:
            for idx in range(self.max_sessions):
                lock_path = os.path.join(self.cache_dir, f"session_slot_{idx}.lock")
                fd: int | None = None
                try:
                    fd = os.open(lock_path, open_flags, 0o600)
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    self._fd = fd
                    self._slot_idx = idx
                    if waited:
                        self.log(f"Acquired REST session slot {idx + 1}/{self.max_sessions}.")
                    return
                except BlockingIOError:
                    if fd is not None:
                        os.close(fd)
                except OSError:
                    if fd is not None:
                        os.close(fd)
                    return

            if time.monotonic() >= self.deadline - 5.0:
                raise RuntimeError(
                    f"Timed out waiting for a free Brocade REST session slot "
                    f"(max {self.max_sessions} concurrent sessions per switch)."
                )
            if not waited:
                self.log(
                    f"All {self.max_sessions} REST session slots busy for this switch; waiting..."
                )
                waited = True
            time.sleep(0.25)

    def release(self) -> None:
        if self._fd is not None:
            try:
                fcntl.flock(self._fd, fcntl.LOCK_UN)
            except OSError:
                pass
            try:
                os.close(self._fd)
            except OSError:
                pass
            self._fd = None
            self._slot_idx = None


class _SectionCache:
    """Atomic, owner-only (0600) site-local cache for slow/static REST sections."""

    def __init__(self, cache_dir: str | None) -> None:
        self.cache_dir = cache_dir

    def _path(self, name: str) -> str | None:
        if not self.cache_dir:
            return None
        safe_name = re.sub(r"[^a-zA-Z0-9_-]", "_", name)
        return os.path.join(self.cache_dir, f"section_{safe_name}.json")

    def load(self, name: str, ttl: int) -> tuple[Any, int, bool]:
        """Return (payload, timestamp, is_fresh). Returns (None, 0, False) if unavailable."""
        path = self._path(name)
        if not path:
            return None, 0, False
        fd: int | None = None
        try:
            fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode) or st.st_size > MAX_RESPONSE_BYTES:
                os.close(fd)
                return None, 0, False
            with os.fdopen(fd, "r", encoding="utf-8") as fh:
                fd = None
                wrapper = json.load(fh)
            if not isinstance(wrapper, dict) or "ts" not in wrapper or "payload" not in wrapper:
                return None, 0, False
            ts = int(wrapper["ts"])
            age = int(time.time()) - ts
            if age < 0:
                return None, 0, False
            is_fresh = ttl > 0 and age < ttl
            if is_fresh or age <= max(ttl * 6, STALE_CACHE_MAX_AGE):
                return wrapper["payload"], ts, is_fresh
        except (OSError, ValueError, TypeError):
            if fd is not None:
                try:
                    os.close(fd)
                except OSError:
                    pass
        return None, 0, False

    def save(self, name: str, payload: Any, ts: int) -> None:
        path = self._path(name)
        if not path or not self.cache_dir:
            return
        tmp_path: str | None = None
        try:
            fd, tmp_path = tempfile.mkstemp(prefix=".tmp_", suffix=".json", dir=self.cache_dir)
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump({"ts": ts, "payload": payload}, fh, separators=(",", ":"))
            os.chmod(tmp_path, 0o600)
            os.replace(tmp_path, path)
            tmp_path = None
        except OSError:
            pass
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass


class _ReusableTLSAdapter(HTTPAdapter):
    """HTTPAdapter reusing a single pre-loaded SSLContext to avoid repeated CA bundle parsing."""

    def __init__(self, ssl_context: ssl.SSLContext | None = None, **kwargs: Any) -> None:
        self._ssl_context = ssl_context
        super().__init__(**kwargs)

    def init_poolmanager(self, *args: Any, **kwargs: Any) -> Any:
        if self._ssl_context is not None:
            kwargs["ssl_context"] = self._ssl_context
        return super().init_poolmanager(*args, **kwargs)

    def cert_verify(self, conn: Any, url: str, verify: Any, cert: Any) -> None:
        if self._ssl_context is not None and verify:
            conn.cert_reqs = "CERT_REQUIRED"
            conn.ca_certs = None
            conn.ca_cert_dir = None
            return
        super().cert_verify(conn, url, verify, cert)


class BrocadeFOSClient:
    """HTTP/HTTPS REST client for Brocade Fabric OS with deadline enforcement."""

    def __init__(
        self,
        host: str,
        username: str,
        password: str,
        *,
        protocol: str = "https",
        port: int = 443,
        verify_ssl: bool = True,
        timeout: int = 15,
        max_runtime: int = 50,
        debug: bool = False,
    ) -> None:
        validated_host = _format_and_validate_host(host)
        if not (1 <= port <= 65535):
            raise ValueError(f"Invalid TCP port: {port}")
        if not (1 <= timeout <= 120):
            raise ValueError(f"Invalid timeout (must be 1..120s): {timeout}")
        if not (10 <= max_runtime <= 300):
            raise ValueError(f"Invalid max-runtime (must be 10..300s): {max_runtime}")
        if not username or any(ch in username for ch in ("\r", "\n", "\x00")):
            raise ValueError("Invalid username: must be non-empty and contain no control characters.")

        self.base_url = f"{protocol}://{validated_host}:{port}"
        self.username = username
        self.password = password
        self.verify_ssl = _resolve_ssl_verify(verify_ssl)
        self.timeout = timeout
        self.max_runtime = max_runtime
        self.start_mono = time.monotonic()
        self.deadline = self.start_mono + max_runtime
        self.budget_exhausted = False
        self.debug = debug
        self.session = requests.Session()
        # Prevent unintended credential/token leakage via HTTP(S)_PROXY or ~/.netrc
        self.session.trust_env = False
        self.auth_token: str | None = None
        self.api_version: str = ""

        if not verify_ssl:
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
        else:
            ca_file = self.verify_ssl if isinstance(self.verify_ssl, str) else None
            ssl_ctx = ssl.create_default_context(cafile=ca_file)
            ssl_ctx.check_hostname = True
            ssl_ctx.verify_mode = ssl.CERT_REQUIRED
            self.session.mount("https://", _ReusableTLSAdapter(ssl_context=ssl_ctx))

        self.session.headers.update(
            {
                "Accept": "application/yang-data+json",
                "Content-Type": "application/yang-data+json",
                "Accept-Encoding": "identity",
            }
        )
        if self.timeout >= self.max_runtime:
            self._log(
                f"Warning: --timeout ({self.timeout}s) >= --max-runtime ({self.max_runtime}s); "
                f"requests are capped by remaining total runtime budget."
            )

    def connection_count(self) -> int:
        """Return total TCP/TLS connections opened across the session pool (1 = ideal Keep-Alive)."""
        total = 0
        for adapter in self.session.adapters.values():
            pm = getattr(adapter, "poolmanager", None)
            pools = getattr(pm, "pools", None)
            if pools is None:
                continue
            try:
                for key in list(pools.keys()):
                    pool = pools.get(key)
                    if pool is not None:
                        total += int(getattr(pool, "num_connections", 0))
            except Exception:  # noqa: BLE001
                continue
        return total

    def _log(self, message: str) -> None:
        if self.debug:
            elapsed = time.monotonic() - self.start_mono
            sys.stderr.write(f"[agent_brocade_fos_rest +{elapsed:5.2f}s] {message}\n")

    def remaining_budget(self, reserve: float = 3.0) -> float:
        """Seconds left before we must wrap up and execute clean logout."""
        return self.deadline - reserve - time.monotonic()

    def _read_limited(self, resp: requests.Response, max_bytes: int, context: str) -> bytes:
        """Read response with strict size cap, bypassing urllib3 streaming decompression (CVE-2025-66418/66471)."""
        raw_ce = resp.headers.get("Content-Encoding", "").strip()
        encodings = [e.strip().lower() for e in raw_ce.split(",") if e.strip()] if raw_ce else []
        if len(encodings) > 1:
            raise RuntimeError(
                f"{context} rejected stacked Content-Encoding header: {_sanitize_log_text(raw_ce, 80)}"
            )
        encoding = encodings[0] if encodings else "identity"
        if encoding not in ("identity", "gzip", "x-gzip", "deflate"):
            raise RuntimeError(
                f"{context} rejected unsupported Content-Encoding: {_sanitize_log_text(encoding, 40)}"
            )

        decompressor = None
        if encoding in ("gzip", "x-gzip"):
            decompressor = zlib.decompressobj(16 + zlib.MAX_WBITS)
        elif encoding == "deflate":
            decompressor = zlib.decompressobj(zlib.MAX_WBITS)

        raw_chunks = bytearray()
        for chunk in resp.raw.stream(65536, decode_content=False):
            if not chunk:
                continue
            if decompressor is not None:
                remaining = (max_bytes - len(raw_chunks)) + 1
                try:
                    decoded = decompressor.decompress(chunk, remaining)
                except zlib.error as exc:
                    raise RuntimeError(
                        f"{context} failed to decompress response ({encoding}): {_sanitize_log_text(str(exc), 120)}"
                    ) from exc
                raw_chunks.extend(decoded)
                if len(raw_chunks) > max_bytes or decompressor.unconsumed_tail:
                    raise RuntimeError(
                        f"{context} exceeded maximum allowed response size ({max_bytes} bytes)"
                    )
            else:
                raw_chunks.extend(chunk)
                if len(raw_chunks) > max_bytes:
                    raise RuntimeError(
                        f"{context} exceeded maximum allowed response size ({max_bytes} bytes)"
                    )

        if decompressor is not None:
            remaining = (max_bytes - len(raw_chunks)) + 1
            try:
                tail = decompressor.flush(remaining)
            except zlib.error as exc:
                raise RuntimeError(
                    f"{context} failed to finalize decompression ({encoding}): {_sanitize_log_text(str(exc), 120)}"
                ) from exc
            raw_chunks.extend(tail)
            if len(raw_chunks) > max_bytes:
                raise RuntimeError(
                    f"{context} exceeded maximum allowed response size ({max_bytes} bytes)"
                )

        # Mark body consumed so requests.Response.close() returns the socket to the Keep-Alive pool
        resp._content_consumed = True  # noqa: SLF001
        return bytes(raw_chunks)

    def login(self) -> None:
        url = f"{self.base_url}/rest/login"
        rem = self.remaining_budget()
        if rem < 2.0:
            raise RuntimeError("Global runtime budget exhausted before login.")
        req_timeout = (min(float(self.timeout), 10.0, rem), min(float(self.timeout), rem))
        t0 = time.monotonic()
        self._log(f"POST {url}")
        with self.session.post(
            url,
            auth=(self.username, self.password),
            verify=self.verify_ssl,
            timeout=req_timeout,
            allow_redirects=False,
            stream=True,
        ) as resp:
            status_code = resp.status_code
            token = resp.headers.get("Authorization")
            content_type = resp.headers.get("Content-Type", "")
            raw_body = self._read_limited(resp, MAX_AUTH_RESPONSE_BYTES, "POST /rest/login")
        dur = time.monotonic() - t0
        if status_code not in (200, 204):
            err_msg = _sanitize_log_text(raw_body.decode("utf-8", errors="replace"))
            raise RuntimeError(
                f"Login failed on {self.base_url} (HTTP {status_code} in {dur:.2f}s): {err_msg}"
            )
        if not token:
            raise RuntimeError(
                f"Login succeeded on {self.base_url}, but no Authorization token header was returned."
            )
        self.auth_token = token
        self.password = ""
        self.session.headers["Authorization"] = token
        self._extract_api_version(content_type)
        self._log(f"Login succeeded ({dur:.2f}s, api={self.api_version or 'default'}).")

    def logout(self) -> None:
        try:
            if not self.auth_token:
                return
            url = f"{self.base_url}/rest/logout"
            t0 = time.monotonic()
            self._log(f"POST {url}")
            with self.session.post(
                url,
                verify=self.verify_ssl,
                timeout=(3.0, min(float(self.timeout), 5.0)),
                allow_redirects=False,
                stream=True,
            ) as resp:
                self._read_limited(resp, MAX_AUTH_RESPONSE_BYTES, "POST /rest/logout")
            self._log(
                f"Logout finished ({time.monotonic() - t0:.2f}s, "
                f"tcp_connections_opened={self.connection_count()})."
            )
        except Exception as exc:  # noqa: BLE001
            self._log(f"Logout warning: {_sanitize_log_text(str(exc))}")
        finally:
            self.password = ""
            self.auth_token = None
            self.session.headers.pop("Authorization", None)
            self.session.close()

    def _extract_api_version(self, content_type: str) -> None:
        if "version=" in content_type:
            part = content_type.split("version=", 1)[1]
            self.api_version = part.split(";", 1)[0].strip()

    def get(
        self,
        resource: str,
        *,
        vf_id: int | None = None,
        optional: bool = True,
        timeout_override: int | None = None,
    ) -> dict[str, Any] | None:
        rem = self.remaining_budget()
        if rem < 1.5:
            self.budget_exhausted = True
            self._log(f"Skipping {resource} (runtime budget exhausted, {rem:.2f}s left).")
            if not optional:
                raise RuntimeError(f"Runtime budget exhausted before GET {resource}.")
            return None

        url = f"{self.base_url}/rest/running/{resource.lstrip('/')}"
        params = {"vf-id": str(vf_id)} if vf_id is not None else None
        effective_read = min(float(timeout_override or self.timeout), max(1.0, rem))
        req_timeout = (min(effective_read, 10.0), effective_read)
        t0 = time.monotonic()
        self._log(f"GET {resource} params={params} (timeout={effective_read:.1f}s)")
        try:
            with self.session.get(
                url,
                params=params,
                verify=self.verify_ssl,
                timeout=req_timeout,
                allow_redirects=False,
                stream=True,
            ) as resp:
                if not self.api_version:
                    self._extract_api_version(resp.headers.get("Content-Type", ""))

                raw_bytes = self._read_limited(resp, MAX_RESPONSE_BYTES, f"GET {resource}")
                status_code = resp.status_code
                raw_text = raw_bytes.decode("utf-8", errors="replace")
        except (requests.exceptions.ConnectTimeout, requests.exceptions.ConnectionError) as exc:
            dur = time.monotonic() - t0
            safe_exc = _sanitize_log_text(str(exc))
            self._log(f"Connection error on {resource} after {dur:.2f}s: {safe_exc}")
            raise RuntimeError(
                f"Connection to {self.base_url} lost during GET {resource}: {safe_exc}"
            ) from exc
        except requests.exceptions.ReadTimeout as exc:
            dur = time.monotonic() - t0
            self._log(f"TIMEOUT on {resource} after {dur:.2f}s")
            if optional:
                return None
            raise RuntimeError(f"GET {resource} timed out after {dur:.2f}s") from exc
        except requests.RequestException as exc:
            dur = time.monotonic() - t0
            safe_exc = _sanitize_log_text(str(exc))
            if optional:
                self._log(f"Optional GET {resource} failed after {dur:.2f}s: {safe_exc}")
                return None
            raise RuntimeError(f"GET {resource} failed: {safe_exc}") from exc

        dur = time.monotonic() - t0
        self._log(f"  -> HTTP {status_code} ({dur:.2f}s, {len(raw_bytes)} B)")

        if status_code == 200:
            try:
                data = json.loads(raw_text)
            except ValueError as exc:
                if not optional:
                    raise RuntimeError(
                        f"GET {resource} returned invalid JSON payload (HTTP 200)."
                    ) from exc
                self._log(f"  -> Optional resource {resource} returned invalid JSON.")
                return None
            if isinstance(data, dict) and "Response" in data:
                resp_obj = data["Response"]
                if isinstance(resp_obj, dict):
                    return resp_obj
            if isinstance(data, dict):
                return data
            if not optional:
                raise RuntimeError(
                    f"GET {resource} returned unexpected non-object JSON payload (HTTP 200)."
                )
            return None

        if status_code in (204, 400, 404) and optional:
            if status_code != 204 and raw_text.strip():
                self._log(
                    f"  -> Optional resource {resource} returned HTTP {status_code}: "
                    f"{_sanitize_log_text(raw_text, 160)}"
                )
            return None

        safe_err = _sanitize_log_text(raw_text)
        if optional:
            self._log(f"Optional resource {resource} returned HTTP {status_code}: {safe_err[:160]}")
            return None

        raise RuntimeError(
            f"GET {resource} failed (HTTP {status_code}): {safe_err}"
        )


def _ensure_list(value: Any) -> list[dict[str, Any]]:
    if value is None:
        return []
    if isinstance(value, list):
        return [item for item in value if isinstance(item, dict)]
    if isinstance(value, dict):
        return [value]
    return []


def _is_switch_offline(sw_entry: dict[str, Any]) -> bool:
    """Return True if a logical switch reports offline or administratively disabled."""
    if not sw_entry:
        return False
    op_raw = sw_entry.get("operational-status")
    if isinstance(op_raw, str):
        if op_raw.strip().lower() == "offline":
            return True
        try:
            if int(op_raw.strip()) == 3:
                return True
        except ValueError:
            pass
    elif isinstance(op_raw, (int, float)) and int(op_raw) == 3:
        return True
    enabled_raw = sw_entry.get("is-enabled-state")
    if enabled_raw is False or (
        isinstance(enabled_raw, str) and enabled_raw.strip().lower() == "false"
    ):
        return True
    return False


def _emit_section(
    name: str,
    payload: Any,
    *,
    cached_ts: int | None = None,
    cache_ttl: int = 0,
) -> None:
    if payload is None:
        return
    serialized = json.dumps(payload, separators=(",", ":")).replace("\r", "").replace("\n", "")
    if cached_ts is not None and cache_ttl > 0:
        sys.stdout.write(f"<<<brocade_fos_rest_{name}:sep(0):cached({int(cached_ts)},{int(cache_ttl)})>>>\n")
    else:
        sys.stdout.write(f"<<<brocade_fos_rest_{name}:sep(0)>>>\n")
    sys.stdout.write(serialized + "\n")


def _is_allowed_password_store_path(pw_file: str) -> bool:
    """Restrict fallback file reads strictly to the Checkmk site's var/check_mk directory."""
    omd_root = os.environ.get("OMD_ROOT")
    if not omd_root:
        return False
    allowed_dir = os.path.realpath(os.path.join(omd_root, "var", "check_mk"))
    resolved_file = os.path.realpath(pw_file)
    try:
        return os.path.commonpath([allowed_dir, resolved_file]) == allowed_dir
    except ValueError:
        return False


def _resolve_password(password: str | None, password_id: str | None) -> str:
    """Resolve password securely from Checkmk Password Store (--password-id) or CLI (--password)."""
    if password is not None:
        return password
    if not password_id:
        raise RuntimeError("Either --password-id or --password must be provided.")

    # 1. Checkmk 2.5+ password store API
    try:
        from cmk.password_store.v1_unstable import dereference_secret  # type: ignore[import-not-found]

        secret = dereference_secret(password_id)
        return secret.reveal() if hasattr(secret, "reveal") else str(secret)
    except Exception:  # noqa: BLE001
        pass

    # 2. Checkmk 2.3 / 2.4 password store helper (format: "<id>:<path>")
    if ":" in password_id:
        pw_id, pw_file = password_id.split(":", 1)
        try:
            from pathlib import Path
            from cmk.utils import password_store  # type: ignore[import-not-found]

            if hasattr(password_store, "load"):
                store = password_store.load(Path(pw_file))
                if pw_id in store:
                    val = store[pw_id]
                    return val.reveal() if hasattr(val, "reveal") else str(val)
            if hasattr(password_store, "extract"):
                extracted = password_store.extract(pw_id)
                if extracted is not None:
                    return extracted.reveal() if hasattr(extracted, "reveal") else str(extracted)
        except Exception:  # noqa: BLE001
            pass

        # 3. Direct fallback for unencrypted Checkmk merged password store ("id:secret")
        if _is_allowed_password_store_path(pw_file):
            try:
                with open(pw_file, encoding="utf-8") as fh:
                    for line in fh:
                        if ":" in line:
                            key, val = line.rstrip("\r\n").split(":", 1)
                            if key == pw_id:
                                return val
            except OSError:
                pass

    raise RuntimeError("Failed to resolve password from Checkmk password store reference.")


def _parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Checkmk Special Agent for Brocade FOS REST API"
    )
    parser.add_argument("host", help="Hostname or IP address of the Brocade switch")
    parser.add_argument("--username", required=True, help="REST API username")
    pw_group = parser.add_mutually_exclusive_group(required=True)
    pw_group.add_argument(
        "--password-id",
        default=None,
        help="Checkmk Password Store reference (secure, avoids plaintext in process list)",
    )
    pw_group.add_argument(
        "--password",
        default=None,
        help="REST API password (for manual CLI testing)",
    )
    parser.add_argument(
        "--protocol",
        choices=("https", "http"),
        default="https",
        help="HTTP protocol (default: https)",
    )
    parser.add_argument("--port", type=int, default=443, help="TCP port (default: 443)")
    parser.add_argument(
        "--no-cert-check",
        action="store_true",
        help="Disable TLS certificate verification",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=15,
        help="HTTP request timeout in seconds per call (default: 15)",
    )
    parser.add_argument(
        "--max-runtime",
        type=int,
        default=50,
        help="Maximum total agent runtime in seconds before clean logout (default: 50)",
    )
    parser.add_argument(
        "--cache-ttl-sfp",
        type=int,
        default=0,
        help="Optional cache interval in seconds for SFP/media-rdp queries (0 = always live, default: 0)",
    )
    parser.add_argument(
        "--cache-ttl-static",
        type=int,
        default=0,
        help="Optional cache interval in seconds for static sections like chassis, certificates & licenses (0 = always live, default: 0)",
    )
    parser.add_argument(
        "--max-sessions",
        type=int,
        default=MAX_CONCURRENT_SESSIONS_HARD_CAP,
        help="Maximum concurrent REST sessions per switch (1..3, default: 3)",
    )
    parser.add_argument(
        "--vf-ids",
        default="",
        help="Comma-separated list of Virtual Fabric IDs (FIDs) to query; empty = auto-discover all",
    )
    parser.add_argument(
        "--scan-offline-vf",
        action="store_true",
        help="Also scan FC ports, SFPs, and fabric members for offline/disabled Virtual Fabrics",
    )
    parser.add_argument(
        "--sections",
        default=",".join(DEFAULT_SECTIONS),
        help="Comma-separated list of sections to fetch",
    )
    parser.add_argument("--debug", action="store_true", help="Enable debug timing log to stderr")
    return parser.parse_args(argv)


def _discover_fids(
    client: BrocadeFOSClient,
    chassis_data: dict[str, Any],
    requested_fids: list[int],
) -> tuple[bool, list[int | None]]:
    vf_enabled = _safe_bool(chassis_data.get("vf-enabled"), False)
    if not vf_enabled:
        if requested_fids:
            return False, [fid for fid in requested_fids]
        return False, [None]

    logical_resp = client.get(
        "brocade-fibrechannel-logical-switch/fibrechannel-logical-switch",
        optional=True,
    )
    logical_switches = _ensure_list(
        logical_resp.get("fibrechannel-logical-switch") if logical_resp else None
    )

    if logical_switches:
        discovered = [
            int(sw["fabric-id"])
            for sw in logical_switches
            if "fabric-id" in sw and sw["fabric-id"] is not None
        ]
        if requested_fids:
            fids: list[int | None] = [fid for fid in discovered if fid in requested_fids]
            if not fids:
                fids = [fid for fid in requested_fids]
        else:
            fids = [fid for fid in discovered]
        return True, fids

    if requested_fids:
        return True, [fid for fid in requested_fids]

    return False, [None]


def main(argv: Sequence[str] | None = None) -> int:
    args = _parse_args(argv)
    enabled_sections = {s.strip() for s in args.sections.split(",") if s.strip()}
    client: BrocadeFOSClient | None = None
    slot: _SwitchSessionSlot | None = None

    def _handle_termination(signum: int, _frame: Any) -> None:
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGTERM, _handle_termination)
    signal.signal(signal.SIGINT, _handle_termination)

    try:
        if not (0 <= args.cache_ttl_sfp <= 86400):
            raise ValueError(f"Invalid cache-ttl-sfp (must be 0..86400): {args.cache_ttl_sfp}")
        if not (0 <= args.cache_ttl_static <= 86400):
            raise ValueError(f"Invalid cache-ttl-static (must be 0..86400): {args.cache_ttl_static}")
        if not (1 <= args.max_sessions <= MAX_CONCURRENT_SESSIONS_HARD_CAP):
            raise ValueError(
                f"Invalid max-sessions (must be 1..{MAX_CONCURRENT_SESSIONS_HARD_CAP}): {args.max_sessions}"
            )

        requested_fids: list[int] = []
        if args.vf_ids.strip():
            for raw_fid in args.vf_ids.split(","):
                raw_fid = raw_fid.strip()
                if raw_fid:
                    fid_int = int(raw_fid)
                    if not (1 <= fid_int <= 128):
                        raise ValueError(f"Invalid Virtual Fabric ID (must be 1..128): {fid_int}")
                    requested_fids.append(fid_int)

        resolved_password = _resolve_password(args.password, args.password_id)

        client = BrocadeFOSClient(
            host=args.host,
            username=args.username,
            password=resolved_password,
            protocol=args.protocol,
            port=args.port,
            verify_ssl=not args.no_cert_check,
            timeout=args.timeout,
            max_runtime=args.max_runtime,
            debug=args.debug,
        )

        # Separate slot directory per switch host:port, and cache key including requested FIDs & VF scan mode
        switch_hash = hashlib.sha256(f"{args.host.strip().lower()}:{args.port}".encode()).hexdigest()[:24]
        fid_suffix = "_".join(str(f) for f in sorted(requested_fids)) or "all"
        vf_scan_suffix = "scan_offline" if args.scan_offline_vf else "skip_offline"
        cache_key = hashlib.sha256(
            f"{switch_hash}:{fid_suffix}:{vf_scan_suffix}".encode()
        ).hexdigest()[:24]
        slot_dir = _get_cache_root(switch_hash)
        cache_dir = _get_cache_root(cache_key)
        cache = _SectionCache(cache_dir)

        # Pre-load caches to avoid login/session-slot entirely if all requested sections are fresh
        now_ts = int(time.time())
        cached_chassis, chassis_ts, chassis_fresh = (
            cache.load("chassis", args.cache_ttl_static)
            if args.cache_ttl_static > 0
            else (None, 0, False)
        )
        cached_certs, certs_ts, certs_fresh = (
            cache.load("certificates", args.cache_ttl_static)
            if ("certificates" in enabled_sections and args.cache_ttl_static > 0)
            else (None, 0, False)
        )
        cached_licenses, licenses_ts, licenses_fresh = (
            cache.load("licenses", args.cache_ttl_static)
            if ("licenses" in enabled_sections and args.cache_ttl_static > 0)
            else (None, 0, False)
        )
        cached_sfp, sfp_ts, sfp_fresh = (
            cache.load("sfp", args.cache_ttl_sfp)
            if ("sfp" in enabled_sections and args.cache_ttl_sfp > 0)
            else (None, 0, False)
        )

        live_sections = {"ha", "system", "fans", "psu", "sensors", "blades", "switches", "fcports"}
        has_valid_cached_chassis = chassis_fresh and isinstance(cached_chassis, dict)
        has_valid_cached_certs = certs_fresh and cached_certs is not None
        has_valid_cached_licenses = licenses_fresh and cached_licenses is not None
        has_valid_cached_sfp = sfp_fresh and cached_sfp is not None
        need_sfp_refresh = "sfp" in enabled_sections and not has_valid_cached_sfp

        need_live_login = bool(
            (not has_valid_cached_chassis)
            or ("certificates" in enabled_sections and not has_valid_cached_certs)
            or ("licenses" in enabled_sections and not has_valid_cached_licenses)
            or need_sfp_refresh
            or (enabled_sections & live_sections)
        )

        if need_live_login:
            slot = _SwitchSessionSlot(slot_dir, args.max_sessions, client.deadline, client._log)
            slot.acquire()
            client.login()
        else:
            client._log("All requested sections served from fresh local cache; skipping REST login.")

        # 1. Chassis & Virtual Fabric discovery (deferred emit so FOS version can fall back to switch/blade/license)
        chassis_from_cache = False
        if has_valid_cached_chassis and isinstance(cached_chassis, dict):
            client._log(f"Using cached chassis & VF discovery (age={now_ts - chassis_ts}s).")
            chassis_from_cache = True
            chassis_payload = cached_chassis
            chassis_data = cached_chassis.get("chassis", {})
            if not isinstance(chassis_data, dict):
                chassis_data = {}
            vf_enabled = _safe_bool(cached_chassis.get("vf_enabled"), False)
            raw_fids = cached_chassis.get("fids", [])
            fids: list[int | None] = [int(f) for f in raw_fids] if raw_fids else [None]
        else:
            chassis_resp = client.get("brocade-chassis/chassis", optional=False)
            raw_chassis = (chassis_resp or {}).get("chassis")
            if not isinstance(raw_chassis, dict) or not raw_chassis:
                raise RuntimeError(
                    "GET brocade-chassis/chassis returned an empty or malformed chassis payload."
                )
            chassis_data = _pick_keys(raw_chassis, _CHASSIS_KEYS)

            vf_enabled, fids = _discover_fids(client, chassis_data, requested_fids)
            chassis_payload = {
                "chassis": chassis_data,
                "api_version": client.api_version,
                "vf_enabled": vf_enabled,
                "fids": [fid for fid in fids if fid is not None],
            }

        switch_fos_version = ""
        blade_fos_version = ""
        license_fos_version = ""

        # 2. Fast real-time chassis-scoped endpoints
        if "ha" in enabled_sections and not client.budget_exhausted:
            ha_resp = client.get("brocade-chassis/ha-status", optional=True)
            if ha_resp and isinstance(ha_resp.get("ha-status"), dict):
                _emit_section("ha", _pick_keys(ha_resp["ha-status"], _HA_KEYS))

        if "system" in enabled_sections and not client.budget_exhausted:
            sys_resp = client.get("brocade-maps/system-resources", optional=True)
            if sys_resp and isinstance(sys_resp.get("system-resources"), dict):
                _emit_section("system", _pick_keys(sys_resp["system-resources"], _SYSTEM_KEYS))

        if "fans" in enabled_sections and not client.budget_exhausted:
            fan_resp = client.get("brocade-fru/fan", optional=True)
            fans = [_pick_keys(f, _FAN_KEYS) for f in _ensure_list((fan_resp or {}).get("fan"))]
            if fans:
                _emit_section("fans", fans)

        if "psu" in enabled_sections and not client.budget_exhausted:
            psu_resp = client.get("brocade-fru/power-supply", optional=True)
            psus = [_pick_keys(p, _PSU_KEYS) for p in _ensure_list((psu_resp or {}).get("power-supply"))]
            if psus:
                _emit_section("psu", psus)

        if "sensors" in enabled_sections and not client.budget_exhausted:
            sensor_resp = client.get("brocade-fru/sensor", optional=True)
            sensors = [_pick_keys(s, _SENSOR_KEYS) for s in _ensure_list((sensor_resp or {}).get("sensor"))]
            if sensors:
                _emit_section("sensors", sensors)

        if "blades" in enabled_sections and not client.budget_exhausted:
            blade_resp = client.get("brocade-fru/blade", optional=True)
            blades = [_pick_keys(b, _BLADE_KEYS) for b in _ensure_list((blade_resp or {}).get("blade"))]
            if blades:
                for b in blades:
                    fw = str(b.get("firmware-version") or "").strip()
                    if fw:
                        blade_fos_version = fw
                        break
                _emit_section("blades", blades)

        # 3. Logical-Switch (FID) scoped live endpoints (Switches, FC Ports, SFPs)
        # Queried before slower certificate/license endpoints so live port/SFP telemetry
        # is never starved by slow certificate payloads on high-latency WAN links.
        if "sfp" in enabled_sections and has_valid_cached_sfp:
            client._log(f"Using cached SFP/media-rdp data (age={now_ts - sfp_ts}s).")
            _emit_section("sfp", cached_sfp, cached_ts=sfp_ts, cache_ttl=args.cache_ttl_sfp)

        switches_out: list[dict[str, Any]] = []
        fcports_out: list[dict[str, Any]] = []
        sfps_out: list[dict[str, Any]] = []
        sfp_attempted_fids = 0
        sfp_failed_fids = 0
        sfp_budget_aborted = False

        need_per_fid = bool(
            ("switches" in enabled_sections)
            or ("fcports" in enabled_sections)
            or need_sfp_refresh
        )
        need_switch_status = ("switches" in enabled_sections) or (
            vf_enabled and not args.scan_offline_vf
        )
        if need_per_fid and not client.budget_exhausted:
            for fid in fids:
                if client.budget_exhausted:
                    sfp_budget_aborted = True
                    break

                sw_entry: dict[str, Any] = {}
                sw_name = str(chassis_data.get("chassis-user-friendly-name") or args.host)
                skip_offline_scan = False

                if need_switch_status:
                    sw_resp = client.get(
                        "brocade-fibrechannel-switch/fibrechannel-switch",
                        vf_id=fid,
                        optional=True,
                    )
                    sw_list = _ensure_list((sw_resp or {}).get("fibrechannel-switch"))
                    sw_entry = _pick_keys(sw_list[0], _SWITCH_KEYS) if sw_list else {}
                    vf_offline = vf_enabled and _is_switch_offline(sw_entry)
                    skip_offline_scan = vf_offline and not args.scan_offline_vf

                    if sw_entry:
                        if not switch_fos_version:
                            sw_fw = str(sw_entry.get("firmware-version") or "").strip()
                            if sw_fw:
                                switch_fos_version = sw_fw
                        sw_name = str(sw_entry.get("user-friendly-name") or sw_name)
                        if "switches" in enabled_sections:
                            fabric_members: list[dict[str, Any]] = []
                            if not skip_offline_scan and not client.budget_exhausted:
                                fabric_resp = client.get(
                                    "brocade-fabric/fabric-switch",
                                    vf_id=fid,
                                    optional=True,
                                )
                                fabric_members = [
                                    _pick_keys(m, _FABRIC_MEMBER_KEYS)
                                    for m in _ensure_list((fabric_resp or {}).get("fabric-switch"))
                                ]
                            switches_out.append(
                                {
                                    "fid": fid,
                                    "vf_enabled": vf_enabled,
                                    "switch": sw_entry,
                                    "fabric_members": fabric_members,
                                }
                            )

                if skip_offline_scan:
                    client._log(
                        f"Skipping fabric/port/SFP scan for offline Virtual Fabric FID {fid} ({sw_name})."
                    )
                    continue

                ports_by_name: dict[str, dict[str, Any]] = {}
                if ("fcports" in enabled_sections or need_sfp_refresh) and not client.budget_exhausted:
                    ports_resp = client.get(
                        "brocade-interface/fibrechannel",
                        vf_id=fid,
                        optional=True,
                    )
                    for port in _ensure_list((ports_resp or {}).get("fibrechannel")):
                        pname = str(port.get("name", ""))
                        if pname:
                            ports_by_name[pname] = _pick_keys(port, _PORT_KEYS)

                if "fcports" in enabled_sections and ports_by_name and not client.budget_exhausted:
                    stats_resp = client.get(
                        "brocade-interface/fibrechannel-statistics",
                        vf_id=fid,
                        optional=True,
                    )
                    stats_by_name = {
                        str(st.get("name", "")): _pick_keys(st, _STATS_KEYS)
                        for st in _ensure_list((stats_resp or {}).get("fibrechannel-statistics"))
                        if st.get("name")
                    }
                    for pname, port in ports_by_name.items():
                        fcports_out.append(
                            {
                                "fid": fid,
                                "vf_enabled": vf_enabled,
                                "switch_name": sw_name,
                                "port": port,
                                "stats": stats_by_name.get(pname, {}),
                            }
                        )

                if need_sfp_refresh:
                    if client.budget_exhausted:
                        sfp_budget_aborted = True
                    else:
                        sfp_attempted_fids += 1
                        media_resp = client.get(
                            "brocade-media/media-rdp",
                            vf_id=fid,
                            optional=True,
                        )
                        if media_resp is None:
                            sfp_failed_fids += 1
                        else:
                            for media in _ensure_list(media_resp.get("media-rdp")):
                                raw_name = str(media.get("name", ""))
                                clean_port = raw_name[3:] if raw_name.startswith("fc/") else raw_name
                                port_info = ports_by_name.get(clean_port, {})
                                p_disabled = _safe_bool(
                                    port_info.get(
                                        "persistent-disable-v2",
                                        port_info.get("persistent-disable"),
                                    ),
                                    False,
                                )
                                sfps_out.append(
                                    {
                                        "fid": fid,
                                        "vf_enabled": vf_enabled,
                                        "switch_name": sw_name,
                                        "port_name": clean_port,
                                        "port_alias": str(port_info.get("user-friendly-name", "")),
                                        "port_state": _port_op_status(port_info),
                                        "persistent_disable": p_disabled,
                                        "media": _pick_keys(media, _MEDIA_KEYS),
                                    }
                                )

        # 4. Certificates (incl. TruFOS via brocade-license/license) & optional Licenses
        need_certs_fetch = "certificates" in enabled_sections and not has_valid_cached_certs
        need_licenses_fetch = "licenses" in enabled_sections and not has_valid_cached_licenses
        raw_licenses: list[dict[str, Any]] | None = None

        if (need_certs_fetch or need_licenses_fetch) and not client.budget_exhausted:
            lic_resp = client.get("brocade-license/license", optional=True)
            if lic_resp is not None:
                raw_licenses = [
                    _pick_keys(lic, _LICENSE_KEYS)
                    for lic in _ensure_list(lic_resp.get("license"))
                ]
                for lic in raw_licenses:
                    fw = str(lic.get("active-firmware-version") or "").strip()
                    if fw:
                        license_fos_version = fw
                        break

        if "certificates" in enabled_sections:
            if has_valid_cached_certs:
                client._log(f"Using cached certificates (age={now_ts - certs_ts}s).")
                _emit_section(
                    "certificates",
                    cached_certs,
                    cached_ts=certs_ts,
                    cache_ttl=args.cache_ttl_static,
                )
            elif not client.budget_exhausted:
                cert_resp = client.get("brocade-security/security-certificate", optional=True)
                certs = [
                    _strip_cert_hexdump(c)
                    for c in _ensure_list((cert_resp or {}).get("security-certificate"))
                ]
                # Merge TruFOS certificates from brocade-license/license if no populated TruFOS entry exists
                if raw_licenses:
                    has_trufos = any(
                        (
                            "trufos" in str(c.get("certificate-entity") or "").lower()
                            or "trufos" in str(c.get("certificate-type") or "").lower()
                        )
                        and bool(
                            str(c.get("valid-to") or c.get("expiration-date") or "").strip()
                            or str(c.get("certificate-verbose") or "").strip()
                            or "-----BEGIN CERTIFICATE-----" in str(c.get("certificate") or "")
                        )
                        for c in certs
                    )
                    if not has_trufos:
                        for lic in raw_licenses:
                            if _is_trufos_license(lic):
                                certs.append(_license_to_trufos_cert(lic))

                if cert_resp is not None or raw_licenses is not None:
                    if args.cache_ttl_static > 0:
                        cache.save("certificates", certs, now_ts)
                    if certs:
                        _emit_section(
                            "certificates",
                            certs,
                            cached_ts=now_ts if args.cache_ttl_static > 0 else None,
                            cache_ttl=args.cache_ttl_static,
                        )
                elif cached_certs:
                    client._log("Falling back to cached certificates after transient failure.")
                    _emit_section(
                        "certificates",
                        cached_certs,
                        cached_ts=certs_ts,
                        cache_ttl=max(args.cache_ttl_static, 600),
                    )

        if "licenses" in enabled_sections:
            if has_valid_cached_licenses:
                client._log(f"Using cached licenses (age={now_ts - licenses_ts}s).")
                _emit_section(
                    "licenses",
                    cached_licenses,
                    cached_ts=licenses_ts,
                    cache_ttl=args.cache_ttl_static,
                )
            elif raw_licenses is not None:
                if args.cache_ttl_static > 0:
                    cache.save("licenses", raw_licenses, now_ts)
                if raw_licenses:
                    _emit_section(
                        "licenses",
                        raw_licenses,
                        cached_ts=now_ts if args.cache_ttl_static > 0 else None,
                        cache_ttl=args.cache_ttl_static,
                    )
            elif cached_licenses:
                client._log("Falling back to cached licenses after transient failure.")
                _emit_section(
                    "licenses",
                    cached_licenses,
                    cached_ts=licenses_ts,
                    cache_ttl=max(args.cache_ttl_static, 600),
                )

        # Populate chassis fos-version from switch/blade/license if brocade-chassis omitted it
        if not str(chassis_data.get("fos-version") or chassis_data.get("firmware-version") or "").strip():
            resolved_fos = switch_fos_version or blade_fos_version or license_fos_version
            if resolved_fos:
                chassis_data["fos-version"] = resolved_fos
                chassis_payload["chassis"] = chassis_data
        if not chassis_from_cache and args.cache_ttl_static > 0:
            cache.save("chassis", chassis_payload, now_ts)
        if "chassis" in enabled_sections:
            _emit_section(
                "chassis",
                chassis_payload,
                cached_ts=chassis_ts if chassis_from_cache else (now_ts if args.cache_ttl_static > 0 else None),
                cache_ttl=args.cache_ttl_static,
            )

        if switches_out:
            _emit_section("switches", switches_out)
        if fcports_out:
            _emit_section("fcports", fcports_out)
        if need_sfp_refresh:
            sfp_complete = (
                sfp_attempted_fids > 0
                and sfp_failed_fids == 0
                and not sfp_budget_aborted
                and not client.budget_exhausted
            )
            if sfp_complete:
                if args.cache_ttl_sfp > 0:
                    cache.save("sfp", sfps_out, now_ts)
                if sfps_out:
                    _emit_section(
                        "sfp",
                        sfps_out,
                        cached_ts=now_ts if args.cache_ttl_sfp > 0 else None,
                        cache_ttl=args.cache_ttl_sfp,
                    )
            elif cached_sfp:
                client._log(
                    "Falling back to cached SFP/media-rdp data after partial/failed fetch "
                    f"(attempted={sfp_attempted_fids}, failed={sfp_failed_fids}, "
                    f"budget_aborted={sfp_budget_aborted})."
                )
                _emit_section(
                    "sfp",
                    cached_sfp,
                    cached_ts=sfp_ts,
                    cache_ttl=max(args.cache_ttl_sfp, 600),
                )
            elif sfps_out:
                client._log(
                    "Emitting partial SFP/media-rdp data without caching due to incomplete multi-VF fetch."
                )
                _emit_section("sfp", sfps_out)

    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001
        sys.stderr.write(f"ERROR: {_sanitize_log_text(str(exc), max_len=400)}\n")
        return 1
    finally:
        if client is not None:
            client.logout()
        if slot is not None:
            slot.release()

    return 0


if __name__ == "__main__":
    sys.exit(main())
