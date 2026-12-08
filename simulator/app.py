"""Brocade FOS REST-API HTTPS Simulator (supports FOS 9.1 and FOS 9.2 profiles)."""

from __future__ import annotations

import base64
import json
import os
import secrets
import ssl
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

from profiles import SwitchProfile

SIM_PROFILE = os.environ.get("SIM_PROFILE", "fos91_g720")
SIM_USER = os.environ.get("SIM_USER", "monitoring")
SIM_PASSWORD = os.environ.get("SIM_PASSWORD", "brocade123")
SIM_PORT = int(os.environ.get("SIM_PORT", "443"))
SIM_CERT = os.environ.get("SIM_CERT", "/certs/server.crt")
SIM_KEY = os.environ.get("SIM_KEY", "/certs/server.key")
MAX_SESSIONS = int(os.environ.get("SIM_MAX_SESSIONS", "10"))
SESSION_TTL_SEC = int(os.environ.get("SIM_SESSION_TTL", "900"))

profile = SwitchProfile(SIM_PROFILE)
sessions_lock = threading.Lock()
active_sessions: dict[str, float] = {}


def _prune_sessions() -> None:
    now = time.time()
    expired = [tok for tok, ts in active_sessions.items() if now - ts > SESSION_TTL_SEC]
    for tok in expired:
        active_sessions.pop(tok, None)


def _check_basic_auth(auth_header: str) -> bool:
    if not auth_header.startswith("Basic "):
        return False
    try:
        decoded = base64.b64decode(auth_header[6:].strip()).decode("utf-8")
        user, password = decoded.split(":", 1)
    except Exception:
        return False
    return user == SIM_USER and password == SIM_PASSWORD


def _check_session_auth(auth_header: str) -> str | None:
    if not auth_header.startswith("Custom_Basic "):
        return None
    token = auth_header[len("Custom_Basic "):].strip()
    with sessions_lock:
        _prune_sessions()
        if token in active_sessions:
            active_sessions[token] = time.time()
            return token
    return None


def _fos_error(err_type: str, err_tag: str, message: str) -> dict[str, Any]:
    return {
        "errors": {
            "error": [
                {
                    "error-type": err_type,
                    "error-tag": err_tag,
                    "error-message": message,
                }
            ]
        }
    }


class BrocadeFOSHandler(BaseHTTPRequestHandler):
    server_version = "Brocade-FOS-REST-Simulator/1.0"

    def log_message(self, fmt: str, *args: Any) -> None:
        print(f"[{SIM_PROFILE}] {self.address_string()} - {fmt % args}", flush=True)

    def _send_json(
        self,
        status: int,
        payload: dict[str, Any] | None,
        extra_headers: dict[str, str] | None = None,
        content_type: str | None = None,
    ) -> None:
        body = b"" if payload is None else json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type or profile.content_type)
        self.send_header("Content-Length", str(len(body)))
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        if body:
            self.wfile.write(body)

    def _parse_vf_id(self, query: dict[str, list[str]]) -> int | None:
        raw = query.get("vf-id")
        if not raw:
            return None
        return int(raw[0])

    # ------------------------------------------------------------------
    # POST handlers (/rest/login, /rest/logout, /_sim/scenario)
    # ------------------------------------------------------------------
    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/")

        if path == "/rest/login":
            auth = self.headers.get("Authorization", "")
            if not _check_basic_auth(auth):
                self._send_json(
                    401,
                    _fos_error("protocol", "access-denied", "Invalid username or password"),
                )
                return
            with sessions_lock:
                _prune_sessions()
                if len(active_sessions) >= MAX_SESSIONS:
                    self._send_json(
                        503,
                        _fos_error("application", "resource-denied", "Maximum REST sessions exceeded"),
                    )
                    return
                token = base64.b64encode(secrets.token_bytes(24)).decode("ascii")
                active_sessions[token] = time.time()
            self._send_json(
                200,
                None,
                extra_headers={"Authorization": f"Custom_Basic {token}"},
            )
            return

        if path == "/rest/logout":
            auth = self.headers.get("Authorization", "")
            token = _check_session_auth(auth)
            if not token:
                self._send_json(
                    401,
                    _fos_error("protocol", "access-denied", "Invalid or expired session token"),
                )
                return
            with sessions_lock:
                active_sessions.pop(token, None)
            self._send_json(204, None)
            return

        if path == "/_sim/scenario":
            length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(length) if length > 0 else b"{}"
            try:
                data = json.loads(raw_body.decode("utf-8"))
                scenario = data.get("scenario", "")
            except Exception:
                self._send_json(400, {"error": "Invalid JSON body"}, content_type="application/json")
                return
            if scenario not in ("healthy", "degraded", "critical"):
                self._send_json(
                    400,
                    {"error": "scenario must be one of: healthy, degraded, critical"},
                    content_type="application/json",
                )
                return
            profile.scenario = scenario
            self._send_json(
                200,
                {
                    "profile": profile.profile_name,
                    "fos_version": profile.fos_version,
                    "scenario": profile.scenario,
                },
                content_type="application/json",
            )
            return

        self._send_json(404, _fos_error("protocol", "unknown-element", f"Unknown POST path: {path}"))

    # ------------------------------------------------------------------
    # GET handlers (/rest/running/..., /_sim/status)
    # ------------------------------------------------------------------
    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/")
        query = parse_qs(parsed.query)

        # Simulator control/status endpoint (no FOS auth needed)
        if path in ("/_sim/status", "/_sim/scenario"):
            with sessions_lock:
                _prune_sessions()
                sess_count = len(active_sessions)
            self._send_json(
                200,
                {
                    "profile": profile.profile_name,
                    "fos_version": profile.fos_version,
                    "api_version": profile.api_version,
                    "vf_enabled": profile.vf_enabled,
                    "fids": list(profile.logical_switches.keys()),
                    "scenario": profile.scenario,
                    "active_sessions": sess_count,
                    "max_sessions": MAX_SESSIONS,
                },
                content_type="application/json",
            )
            return

        # All /rest/running/* endpoints require a valid FOS session token
        if not path.startswith("/rest/running/"):
            self._send_json(404, _fos_error("protocol", "unknown-element", f"Unknown path: {path}"))
            return

        auth = self.headers.get("Authorization", "")
        if not _check_session_auth(auth):
            self._send_json(
                401,
                _fos_error("protocol", "access-denied", "Authentication required. Call POST /rest/login first."),
            )
            return

        try:
            vf_id = self._parse_vf_id(query)
        except ValueError:
            self._send_json(400, _fos_error("protocol", "invalid-value", "Invalid vf-id parameter"))
            return

        resource = path[len("/rest/running/"):]

        try:
            payload = self._dispatch_resource(resource, vf_id)
        except KeyError as exc:
            self._send_json(400, _fos_error("application", "invalid-value", str(exc)))
            return

        if payload is None:
            self._send_json(
                400,
                _fos_error(
                    "application",
                    "operation-not-supported",
                    f"Resource '{resource}' is not enabled or supported on this switch.",
                ),
            )
            return

        self._send_json(200, payload)

    def _dispatch_resource(self, resource: str, vf_id: int | None) -> dict[str, Any] | None:
        routes: dict[str, Any] = {
            "brocade-module-version": lambda: profile.get_module_version(),
            "brocade-chassis/chassis": lambda: profile.get_chassis(),
            "brocade-chassis/ha-status": lambda: profile.get_ha_status(),
            "brocade-fru/fan": lambda: profile.get_fans(),
            "brocade-fru/power-supply": lambda: profile.get_power_supplies(),
            "brocade-fru/sensor": lambda: profile.get_sensors(),
            "brocade-fru/blade": lambda: profile.get_blades(),
            "brocade-fibrechannel-logical-switch/fibrechannel-logical-switch": lambda: profile.get_logical_switches(),
            "brocade-fibrechannel-switch/fibrechannel-switch": lambda: profile.get_switch(vf_id),
            "brocade-interface/fibrechannel": lambda: profile.get_ports(vf_id),
            "brocade-interface/fibrechannel-statistics": lambda: profile.get_port_statistics(vf_id),
            "brocade-media/media-rdp": lambda: profile.get_media_rdp(vf_id),
            "brocade-maps/system-resources": lambda: profile.get_system_resources(),
            "brocade-maps/switch-status-policy-report": lambda: profile.get_maps_switch_status(vf_id),
            "brocade-maps/dashboard-misc": lambda: profile.get_maps_dashboard_misc(vf_id),
            "brocade-license/license": lambda: profile.get_licenses(),
            "brocade-security/security-certificate": lambda: profile.get_security_certificates(),
            "brocade-fabric/fabric-switch": lambda: profile.get_fabric_switches(vf_id),
        }
        handler = routes.get(resource)
        if handler is None:
            return None
        return handler()


def main() -> None:
    httpd = ThreadingHTTPServer(("0.0.0.0", SIM_PORT), BrocadeFOSHandler)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(certfile=SIM_CERT, keyfile=SIM_KEY)
    httpd.socket = ctx.wrap_socket(httpd.socket, server_side=True)
    print(
        f"Starting Brocade FOS Simulator ({SIM_PROFILE}, FOS {profile.fos_version}) on https://0.0.0.0:{SIM_PORT}",
        flush=True,
    )
    httpd.serve_forever()


if __name__ == "__main__":
    main()
