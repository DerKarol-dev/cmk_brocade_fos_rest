# Copyright (C) 2026 DerKarol
# SPDX-License-Identifier: GPL-2.0-or-later
"""Server-side call definition for the Brocade FOS REST API special agent."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from typing import Literal

from pydantic import BaseModel

from cmk.server_side_calls.v1 import (
    HostConfig,
    Secret,
    SpecialAgentCommand,
    SpecialAgentConfig,
)


class BrocadeFOSParams(BaseModel):
    username: str
    password: Secret
    protocol: Literal["https", "http"] = "https"
    port: int = 443
    verify_ssl: bool = True
    address_source: Literal["hostname", "ip"] = "hostname"
    dns_domain: str | None = None
    custom_host: str | None = None
    timeout: int = 15
    max_runtime: int = 50
    cache_ttl_sfp: int = 0
    cache_ttl_static: int = 0
    max_sessions: int = 3
    vf_ids: Sequence[int] | None = None
    scan_offline_vf: bool = False
    sections: Sequence[str] | None = None


def _resolve_target_host(params: BrocadeFOSParams, host_config: HostConfig) -> str:
    if params.custom_host and params.custom_host.strip():
        return params.custom_host.strip()
    if params.address_source == "ip":
        try:
            return host_config.primary_ip_config.address
        except ValueError:
            return host_config.name
    target = host_config.name.strip()
    if params.dns_domain and "." not in target and ":" not in target:
        suffix = params.dns_domain.strip().lstrip(".")
        if suffix:
            return f"{target}.{suffix}"
    return target


def _generate_special_agent_commands(
    params: BrocadeFOSParams,
    host_config: HostConfig,
) -> Iterator[SpecialAgentCommand]:
    args: list[str | Secret] = [
        f"--username={params.username}",
        "--password-id",
        params.password,
        "--protocol",
        params.protocol,
        "--port",
        str(params.port),
        "--timeout",
        str(params.timeout),
        "--max-runtime",
        str(params.max_runtime),
        "--cache-ttl-sfp",
        str(params.cache_ttl_sfp),
        "--cache-ttl-static",
        str(params.cache_ttl_static),
        "--max-sessions",
        str(params.max_sessions),
    ]

    if not params.verify_ssl:
        args.append("--no-cert-check")

    if params.vf_ids:
        args.extend(["--vf-ids", ",".join(str(fid) for fid in params.vf_ids)])

    if params.scan_offline_vf:
        args.append("--scan-offline-vf")

    if params.sections:
        args.extend(["--sections", ",".join(params.sections)])

    args.extend(["--", _resolve_target_host(params, host_config)])

    yield SpecialAgentCommand(command_arguments=args)


special_agent_brocade_fos_rest = SpecialAgentConfig(
    name="brocade_fos_rest",
    parameter_parser=BrocadeFOSParams.model_validate,
    commands_function=_generate_special_agent_commands,
)
