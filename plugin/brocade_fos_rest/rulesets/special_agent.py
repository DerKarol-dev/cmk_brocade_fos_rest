# Copyright (C) 2026 DerKarol
# SPDX-License-Identifier: GPL-2.0-or-later
"""Special Agent ruleset for Brocade FOS REST API."""

from __future__ import annotations

from cmk.rulesets.v1 import Help, Label, Message, Title
from cmk.rulesets.v1.form_specs import (
    BooleanChoice,
    DefaultValue,
    DictElement,
    Dictionary,
    Integer,
    List,
    MultipleChoice,
    MultipleChoiceElement,
    Password,
    SingleChoice,
    SingleChoiceElement,
    String,
    migrate_to_password,
    validators,
)
from cmk.rulesets.v1.rule_specs import SpecialAgent, Topic


def _parameter_form() -> Dictionary:
    return Dictionary(
        title=Title("Brocade FOS (REST API)"),
        help_text=Help(
            "Monitors Brocade Fabric OS (FOS 9.1, 9.2+) Fibre Channel switches and "
            "directors via the native YANG/JSON REST API, including automatic "
            "Virtual Fabrics (FID) discovery. "
            "IMPORTANT: Always restrict this rule under Conditions (e.g. Explicit hosts, "
            "a dedicated Folder, or Host tags/labels) to your Brocade switches! "
            "Without a host condition, Checkmk will apply this special agent to all "
            "hosts in the folder and replace the standard Checkmk agent."
        ),
        elements={
            "username": DictElement(
                required=True,
                parameter_form=String(
                    title=Title("Username"),
                    help_text=Help("REST API user account on the Brocade switch."),
                    custom_validate=(validators.LengthInRange(min_value=1),),
                ),
            ),
            "password": DictElement(
                required=True,
                parameter_form=Password(
                    title=Title("Password"),
                    help_text=Help(
                        "Password for the Brocade REST API account (supports Checkmk Password Store)."
                    ),
                    migrate=migrate_to_password,
                    custom_validate=(validators.LengthInRange(min_value=1),),
                ),
            ),
            "protocol": DictElement(
                required=False,
                parameter_form=SingleChoice(
                    title=Title("Protocol"),
                    help_text=Help(
                        "Always use HTTPS in production. HTTP transmits credentials in plaintext "
                        "via Basic Auth and requires adjusting the TCP port below (e.g. to 80)."
                    ),
                    prefill=DefaultValue("https"),
                    elements=[
                        SingleChoiceElement(name="https", title=Title("HTTPS (recommended)")),
                        SingleChoiceElement(name="http", title=Title("HTTP (insecure, testing only)")),
                    ],
                ),
            ),
            "port": DictElement(
                required=False,
                parameter_form=Integer(
                    title=Title("TCP Port"),
                    prefill=DefaultValue(443),
                    custom_validate=(validators.NumberInRange(min_value=1, max_value=65535),),
                ),
            ),
            "verify_ssl": DictElement(
                required=False,
                parameter_form=BooleanChoice(
                    title=Title("SSL certificate verification"),
                    label=Label("Verify TLS certificate of the switch"),
                    help_text=Help(
                        "Automatically trusts CAs configured in Checkmk Global Settings. "
                        "Disable only for testing with self-signed certificates."
                    ),
                    prefill=DefaultValue(True),
                ),
            ),
            "address_source": DictElement(
                required=False,
                parameter_form=SingleChoice(
                    title=Title("Target address for connection / TLS"),
                    help_text=Help(
                        "Select whether the agent connects via the Checkmk host name/FQDN "
                        "(recommended so TLS certificate DNS SANs match) or via the host's "
                        "resolved primary IP address."
                    ),
                    prefill=DefaultValue("hostname"),
                    elements=[
                        SingleChoiceElement(
                            name="hostname",
                            title=Title("Checkmk host name / FQDN (recommended for TLS)"),
                        ),
                        SingleChoiceElement(
                            name="ip",
                            title=Title("Primary IP address of the host"),
                        ),
                    ],
                ),
            ),
            "dns_domain": DictElement(
                required=False,
                parameter_form=String(
                    title=Title("DNS domain suffix for short host names (optional)"),
                    help_text=Help(
                        "Optional domain suffix (e.g. 'corp.local') automatically appended to short "
                        "Checkmk host names when connecting by host name (e.g. 'san-x6-01' -> "
                        "'san-x6-01.corp.local') so TLS FQDN certificates match using a single rule. "
                        "Ignored if the host name already contains a dot or if IP mode / custom host is used."
                    ),
                    custom_validate=(
                        validators.LengthInRange(min_value=1, max_value=253),
                        validators.MatchRegex(
                            regex=r"^\.?[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*\.?$",
                            error_msg=Message(
                                "Enter a valid DNS domain suffix (e.g. 'corp.local') without spaces or protocol prefix."
                            ),
                        ),
                    ),
                ),
            ),
            "custom_host": DictElement(
                required=False,
                parameter_form=String(
                    title=Title("Custom target hostname / FQDN (optional override)"),
                    help_text=Help(
                        "Optional hostname or FQDN to connect to instead of the Checkmk host name/IP "
                        "(useful if the Checkmk host uses a short alias while the switch's TLS "
                        "certificate SAN contains the FQDN)."
                    ),
                    custom_validate=(validators.LengthInRange(min_value=1, max_value=253),),
                ),
            ),
            "timeout": DictElement(
                required=False,
                parameter_form=Integer(
                    title=Title("HTTP timeout per request (seconds)"),
                    help_text=Help(
                        "Maximum wait time for a single REST API request. Automatically capped "
                        "by the maximum total runtime below."
                    ),
                    prefill=DefaultValue(15),
                    custom_validate=(validators.NumberInRange(min_value=3, max_value=120),),
                ),
            ),
            "max_runtime": DictElement(
                required=False,
                parameter_form=Integer(
                    title=Title("Maximum total agent runtime (seconds)"),
                    help_text=Help(
                        "Global runtime budget so the agent always finishes cleanly with "
                        "POST /rest/logout before Checkmk aborts the check on timeout. "
                        "Recommended: 50s (or up to 90s on large Directors if your check timeout allows)."
                    ),
                    prefill=DefaultValue(50),
                    custom_validate=(validators.NumberInRange(min_value=10, max_value=300),),
                ),
            ),
            "cache_ttl_sfp": DictElement(
                required=False,
                parameter_form=Integer(
                    title=Title("Enable SFP / media-rdp caching (seconds)"),
                    help_text=Help(
                        "Disabled by default (always live). Enable this option only on very large "
                        "X6/X7 Directors where media-rdp queries approach the check timeout. "
                        "When enabled (e.g. 600s = 10 min), SFP data is cached locally between cycles."
                    ),
                    prefill=DefaultValue(600),
                    custom_validate=(validators.NumberInRange(min_value=0, max_value=86400),),
                ),
            ),
            "cache_ttl_static": DictElement(
                required=False,
                parameter_form=Integer(
                    title=Title("Enable static sections caching (seconds)"),
                    help_text=Help(
                        "Disabled by default (always live). Enable this option to cache slowly "
                        "changing sections (Chassis/VF discovery, Certificates, Licenses). "
                        "Hardware FRUs, HA, System Resources, and FC Ports are always queried live."
                    ),
                    prefill=DefaultValue(600),
                    custom_validate=(validators.NumberInRange(min_value=0, max_value=86400),),
                ),
            ),
            "max_sessions": DictElement(
                required=False,
                parameter_form=Integer(
                    title=Title("Max concurrent REST sessions per switch"),
                    help_text=Help(
                        "Brocade switches allow at most 5 parallel REST sessions. Limiting the agent "
                        "to at most 3 concurrent sessions per switch keeps slots free for admins/SANnav."
                    ),
                    prefill=DefaultValue(3),
                    custom_validate=(validators.NumberInRange(min_value=1, max_value=3),),
                ),
            ),
            "vf_ids": DictElement(
                required=False,
                parameter_form=List(
                    title=Title("Restrict to specific Virtual Fabric IDs (FIDs)"),
                    help_text=Help(
                        "Leave empty to automatically discover and monitor all Virtual Fabrics "
                        "configured on the switch."
                    ),
                    element_template=Integer(
                        title=Title("Fabric ID (FID)"),
                        custom_validate=(validators.NumberInRange(min_value=1, max_value=128),),
                    ),
                ),
            ),
            "scan_offline_vf": DictElement(
                required=False,
                parameter_form=BooleanChoice(
                    title=Title("Scan offline Virtual Fabrics (ports, SFPs & fabric)"),
                    label=Label("Query FC ports, SFPs, and fabric members even for offline Virtual Fabrics"),
                    help_text=Help(
                        "By default, when Virtual Fabrics are enabled, offline or disabled Virtual "
                        "Fabrics (such as a deactivated default FID 128) are not scanned for ports, "
                        "SFPs, or fabric members to save REST API calls and avoid unwanted checks. "
                        "Enable this option to scan offline Virtual Fabrics anyway."
                    ),
                    prefill=DefaultValue(False),
                ),
            ),
            "sections": DictElement(
                required=False,
                parameter_form=MultipleChoice(
                    title=Title("Information sections to fetch"),
                    help_text=Help("Select which REST-API sections the special agent should collect."),
                    custom_validate=(
                        validators.LengthInRange(
                            min_value=1,
                            error_msg=Message("Select at least one section to fetch."),
                        ),
                    ),
                    prefill=DefaultValue(
                        [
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
                        ]
                    ),
                    elements=[
                        MultipleChoiceElement(name="chassis", title=Title("Chassis & Firmware")),
                        MultipleChoiceElement(name="ha", title=Title("HA / Redundancy Status")),
                        MultipleChoiceElement(name="system", title=Title("System Resources (CPU/RAM/Flash)")),
                        MultipleChoiceElement(name="fans", title=Title("Fans")),
                        MultipleChoiceElement(name="psu", title=Title("Power Supplies")),
                        MultipleChoiceElement(name="sensors", title=Title("Temperature Sensors")),
                        MultipleChoiceElement(name="blades", title=Title("Director Blades")),
                        MultipleChoiceElement(name="certificates", title=Title("Certificates (incl. TruFOS)")),
                        MultipleChoiceElement(name="licenses", title=Title("Switch Licenses (optional)")),
                        MultipleChoiceElement(name="switches", title=Title("Logical Switches & Fabric")),
                        MultipleChoiceElement(name="fcports", title=Title("Fibre Channel Ports & Statistics")),
                        MultipleChoiceElement(name="sfp", title=Title("SFP / Media Transceivers (uW & dBm)")),
                    ],
                ),
            ),
        },
    )


rule_spec_brocade_fos_rest_special_agent = SpecialAgent(
    name="brocade_fos_rest",
    title=Title("Brocade FOS REST API"),
    topic=Topic.STORAGE,
    parameter_form=_parameter_form,
)
