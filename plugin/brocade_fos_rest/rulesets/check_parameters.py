# Copyright (C) 2026 DerKarol
# SPDX-License-Identifier: GPL-2.0-or-later
"""Check parameter rulesets for Brocade FOS REST API plugins."""

from __future__ import annotations

from cmk.rulesets.v1 import Help, Label, Title
from cmk.rulesets.v1.form_specs import (
    BooleanChoice,
    DefaultValue,
    DictElement,
    Dictionary,
    Float,
    Integer,
    LevelDirection,
    LevelsType,
    Percentage,
    ServiceState,
    SimpleLevels,
)
from cmk.rulesets.v1.rule_specs import (
    CheckParameters,
    DiscoveryParameters,
    HostAndItemCondition,
    HostCondition,
    Topic,
)


def _system_resources_form() -> Dictionary:
    return Dictionary(
        elements={
            "cpu_levels": DictElement(
                required=False,
                parameter_form=SimpleLevels(
                    title=Title("CPU utilization upper levels"),
                    level_direction=LevelDirection.UPPER,
                    form_spec_template=Percentage(),
                    prefill_levels_type=DefaultValue(LevelsType.FIXED),
                    prefill_fixed_levels=DefaultValue((75.0, 90.0)),
                ),
            ),
            "memory_levels": DictElement(
                required=False,
                parameter_form=SimpleLevels(
                    title=Title("Memory utilization upper levels"),
                    level_direction=LevelDirection.UPPER,
                    form_spec_template=Percentage(),
                    prefill_levels_type=DefaultValue(LevelsType.FIXED),
                    prefill_fixed_levels=DefaultValue((80.0, 90.0)),
                ),
            ),
            "flash_levels": DictElement(
                required=False,
                parameter_form=SimpleLevels(
                    title=Title("Flash usage upper levels"),
                    level_direction=LevelDirection.UPPER,
                    form_spec_template=Percentage(),
                    prefill_levels_type=DefaultValue(LevelsType.FIXED),
                    prefill_fixed_levels=DefaultValue((80.0, 90.0)),
                ),
            ),
        }
    )


rule_spec_brocade_fos_rest_system = CheckParameters(
    name="brocade_fos_rest_system",
    title=Title("Brocade FOS REST System Resources"),
    topic=Topic.STORAGE,
    parameter_form=_system_resources_form,
    condition=HostCondition(),
)


def _sensor_form() -> Dictionary:
    return Dictionary(
        elements={
            "levels_upper": DictElement(
                required=False,
                parameter_form=SimpleLevels(
                    title=Title("Upper temperature levels"),
                    level_direction=LevelDirection.UPPER,
                    form_spec_template=Float(unit_symbol="°C"),
                    prefill_levels_type=DefaultValue(LevelsType.FIXED),
                    prefill_fixed_levels=DefaultValue((65.0, 75.0)),
                ),
            ),
            "levels_lower": DictElement(
                required=False,
                parameter_form=SimpleLevels(
                    title=Title("Lower temperature levels"),
                    level_direction=LevelDirection.LOWER,
                    form_spec_template=Float(unit_symbol="°C"),
                    prefill_levels_type=DefaultValue(LevelsType.FIXED),
                    prefill_fixed_levels=DefaultValue((5.0, 0.0)),
                ),
            ),
        }
    )


rule_spec_brocade_fos_rest_sensor = CheckParameters(
    name="brocade_fos_rest_sensor",
    title=Title("Brocade FOS REST Temperature Sensors"),
    topic=Topic.STORAGE,
    parameter_form=_sensor_form,
    condition=HostAndItemCondition(item_title=Title("Sensor ID")),
)


def _fan_form() -> Dictionary:
    return Dictionary(
        elements={
            "levels_lower": DictElement(
                required=False,
                parameter_form=SimpleLevels(
                    title=Title("Lower fan speed levels"),
                    level_direction=LevelDirection.LOWER,
                    form_spec_template=Integer(unit_symbol="RPM"),
                    prefill_levels_type=DefaultValue(LevelsType.FIXED),
                    prefill_fixed_levels=DefaultValue((2500, 1500)),
                ),
            ),
            "levels_upper": DictElement(
                required=False,
                parameter_form=SimpleLevels(
                    title=Title("Upper fan speed levels"),
                    level_direction=LevelDirection.UPPER,
                    form_spec_template=Integer(unit_symbol="RPM"),
                    prefill_levels_type=DefaultValue(LevelsType.FIXED),
                    prefill_fixed_levels=DefaultValue((12000, 14000)),
                ),
            ),
        }
    )


rule_spec_brocade_fos_rest_fan = CheckParameters(
    name="brocade_fos_rest_fan",
    title=Title("Brocade FOS REST Fans"),
    topic=Topic.STORAGE,
    parameter_form=_fan_form,
    condition=HostAndItemCondition(item_title=Title("Fan Unit")),
)


def _psu_form() -> Dictionary:
    return Dictionary(
        elements={
            "load_levels": DictElement(
                required=False,
                parameter_form=SimpleLevels(
                    title=Title("PSU power load upper levels"),
                    level_direction=LevelDirection.UPPER,
                    form_spec_template=Percentage(),
                    prefill_levels_type=DefaultValue(LevelsType.FIXED),
                    prefill_fixed_levels=DefaultValue((80.0, 90.0)),
                ),
            ),
            "temp_levels": DictElement(
                required=False,
                parameter_form=SimpleLevels(
                    title=Title("PSU temperature upper levels"),
                    level_direction=LevelDirection.UPPER,
                    form_spec_template=Float(unit_symbol="°C"),
                    prefill_levels_type=DefaultValue(LevelsType.FIXED),
                    prefill_fixed_levels=DefaultValue((55.0, 65.0)),
                ),
            ),
        }
    )


rule_spec_brocade_fos_rest_psu = CheckParameters(
    name="brocade_fos_rest_psu",
    title=Title("Brocade FOS REST Power Supplies"),
    topic=Topic.STORAGE,
    parameter_form=_psu_form,
    condition=HostAndItemCondition(item_title=Title("PSU Unit")),
)


def _fcport_form() -> Dictionary:
    return Dictionary(
        elements={
            "crc_error_rate": DictElement(
                required=False,
                parameter_form=SimpleLevels(
                    title=Title("CRC error rate upper levels"),
                    level_direction=LevelDirection.UPPER,
                    form_spec_template=Float(unit_symbol="/s"),
                    prefill_levels_type=DefaultValue(LevelsType.FIXED),
                    prefill_fixed_levels=DefaultValue((0.1, 1.0)),
                ),
            ),
            "c3_discard_rate": DictElement(
                required=False,
                parameter_form=SimpleLevels(
                    title=Title("Class-3 discard rate upper levels"),
                    level_direction=LevelDirection.UPPER,
                    form_spec_template=Float(unit_symbol="/s"),
                    prefill_levels_type=DefaultValue(LevelsType.FIXED),
                    prefill_fixed_levels=DefaultValue((0.1, 1.0)),
                ),
            ),
            "link_failure_rate": DictElement(
                required=False,
                parameter_form=SimpleLevels(
                    title=Title("Link failure rate upper levels"),
                    level_direction=LevelDirection.UPPER,
                    form_spec_template=Float(unit_symbol="/s"),
                    prefill_levels_type=DefaultValue(LevelsType.FIXED),
                    prefill_fixed_levels=DefaultValue((0.05, 0.2)),
                ),
            ),
            "utilization_levels": DictElement(
                required=False,
                parameter_form=SimpleLevels(
                    title=Title("Bandwidth utilization upper levels"),
                    level_direction=LevelDirection.UPPER,
                    form_spec_template=Percentage(),
                    prefill_levels_type=DefaultValue(LevelsType.FIXED),
                    prefill_fixed_levels=DefaultValue((80.0, 90.0)),
                ),
            ),
            "state_disabled": DictElement(
                required=False,
                parameter_form=ServiceState(
                    title=Title("Monitoring state for disabled ports (non-persistent)"),
                    help_text=Help(
                        "Monitoring state when a discovered port is administratively disabled "
                        "(temporarily or due to an error, i.e. not persistent-disabled). Default: CRIT."
                    ),
                    prefill=DefaultValue(ServiceState.CRIT),
                ),
            ),
            "state_no_light": DictElement(
                required=False,
                parameter_form=ServiceState(
                    title=Title("Monitoring state for No_Light / No_SigDet ports"),
                    help_text=Help(
                        "Monitoring state when an enabled port with an SFP reports No_Light / No_SigDet. "
                        "Default: WARN."
                    ),
                    prefill=DefaultValue(ServiceState.WARN),
                ),
            ),
            "warn_on_offline": DictElement(
                required=False,
                parameter_form=BooleanChoice(
                    title=Title("Alert on other offline ports"),
                    label=Label("Report WARN when a discovered port is offline without No_Light or Disabled state"),
                    prefill=DefaultValue(False),
                ),
            ),
        }
    )


rule_spec_brocade_fos_rest_fcport = CheckParameters(
    name="brocade_fos_rest_fcport",
    title=Title("Brocade FOS REST Fibre Channel Ports"),
    topic=Topic.STORAGE,
    parameter_form=_fcport_form,
    condition=HostAndItemCondition(item_title=Title("FC Port")),
)


def _fcport_discovery_form() -> Dictionary:
    return Dictionary(
        elements={
            "discover_persistent_disabled": DictElement(
                required=False,
                parameter_form=BooleanChoice(
                    title=Title("Discover persistent-disabled ports"),
                    label=Label("Create FC Port and SFP checks for persistent-disabled ports"),
                    help_text=Help(
                        "By default, ports configured with 'persistent-disable' are excluded "
                        "from FC Port and SFP discovery. Enable this option to monitor them anyway."
                    ),
                    prefill=DefaultValue(False),
                ),
            ),
        }
    )


rule_spec_brocade_fos_rest_fcport_discovery = DiscoveryParameters(
    name="brocade_fos_rest_fcport_discovery",
    title=Title("Brocade FOS REST FC Port & SFP Discovery"),
    topic=Topic.STORAGE,
    parameter_form=_fcport_discovery_form,
)


def _hardware_discovery_form() -> Dictionary:
    return Dictionary(
        elements={
            "discover_absent_blades": DictElement(
                required=False,
                parameter_form=BooleanChoice(
                    title=Title("Discover vacant / absent blade slots"),
                    label=Label("Create Blade checks even if a slot reports 'absent' or 'vacant'"),
                    help_text=Help(
                        "By default, empty director blade slots reporting 'absent' or 'vacant' "
                        "are excluded from discovery. Enable this option to monitor them anyway."
                    ),
                    prefill=DefaultValue(False),
                ),
            ),
            "discover_absent_fru": DictElement(
                required=False,
                parameter_form=BooleanChoice(
                    title=Title("Discover absent / vacant PSU and Fan slots"),
                    label=Label("Create PSU and Fan checks even if a slot reports 'absent' or 'vacant'"),
                    help_text=Help(
                        "By default, unpopulated PSU and Fan slots reporting 'absent' or 'vacant' "
                        "are excluded from discovery. Enable this option to monitor them anyway."
                    ),
                    prefill=DefaultValue(False),
                ),
            ),
            "discover_absent_sensors": DictElement(
                required=False,
                parameter_form=BooleanChoice(
                    title=Title("Discover absent hardware / temperature sensors"),
                    label=Label("Create Temperature Sensor checks even if a sensor reports 'absent' or 'vacant'"),
                    help_text=Help(
                        "By default, hardware / temperature sensors reporting 'absent' or 'vacant' "
                        "are excluded from discovery. Enable this option to monitor them anyway."
                    ),
                    prefill=DefaultValue(False),
                ),
            ),
            "discover_offline_vf": DictElement(
                required=False,
                parameter_form=BooleanChoice(
                    title=Title("Discover offline Virtual Fabrics"),
                    label=Label("Create Switch checks for offline or disabled Virtual Fabrics (e.g. default FID 128)"),
                    help_text=Help(
                        "By default, when Virtual Fabrics are enabled on the chassis, offline or "
                        "disabled Virtual Fabrics are excluded from discovery. Enable this option "
                        "to discover Switch services for offline Virtual Fabrics as well."
                    ),
                    prefill=DefaultValue(False),
                ),
            ),
        }
    )


rule_spec_brocade_fos_rest_hardware_discovery = DiscoveryParameters(
    name="brocade_fos_rest_hardware_discovery",
    title=Title("Brocade FOS REST Hardware, Sensor & Virtual Fabric Discovery"),
    topic=Topic.STORAGE,
    parameter_form=_hardware_discovery_form,
)


def _sfp_form() -> Dictionary:
    return Dictionary(
        elements={
            "use_switch_thresholds": DictElement(
                required=False,
                parameter_form=BooleanChoice(
                    title=Title("Use SFP hardware thresholds from switch"),
                    label=Label("Evaluate Brocade media-rdp warning/alarm thresholds (µW & °C)"),
                    help_text=Help(
                        "When enabled, optical power (µW) and temperature thresholds reported by "
                        "the transceiver itself are used unless overridden below."
                    ),
                    prefill=DefaultValue(True),
                ),
            ),
            "ignore_offline_ports": DictElement(
                required=False,
                parameter_form=BooleanChoice(
                    title=Title("Ignore low optical power (RX/TX) on offline ports"),
                    label=Label(
                        "Do not alert on low RX/TX optical power if the port is offline "
                        "(upper thresholds remain active)"
                    ),
                    prefill=DefaultValue(True),
                ),
            ),
            "rx_power_uw_lower": DictElement(
                required=False,
                parameter_form=SimpleLevels(
                    title=Title("RX optical power lower levels (µW)"),
                    level_direction=LevelDirection.LOWER,
                    form_spec_template=Float(unit_symbol="µW"),
                    prefill_levels_type=DefaultValue(LevelsType.FIXED),
                    prefill_fixed_levels=DefaultValue((300.0, 100.0)),
                ),
            ),
            "rx_power_uw_upper": DictElement(
                required=False,
                parameter_form=SimpleLevels(
                    title=Title("RX optical power upper levels (µW)"),
                    level_direction=LevelDirection.UPPER,
                    form_spec_template=Float(unit_symbol="µW"),
                    prefill_levels_type=DefaultValue(LevelsType.FIXED),
                    prefill_fixed_levels=DefaultValue((1584.9, 1995.3)),
                ),
            ),
            "tx_power_uw_lower": DictElement(
                required=False,
                parameter_form=SimpleLevels(
                    title=Title("TX optical power lower levels (µW)"),
                    level_direction=LevelDirection.LOWER,
                    form_spec_template=Float(unit_symbol="µW"),
                    prefill_levels_type=DefaultValue(LevelsType.FIXED),
                    prefill_fixed_levels=DefaultValue((300.0, 100.0)),
                ),
            ),
            "tx_power_uw_upper": DictElement(
                required=False,
                parameter_form=SimpleLevels(
                    title=Title("TX optical power upper levels (µW)"),
                    level_direction=LevelDirection.UPPER,
                    form_spec_template=Float(unit_symbol="µW"),
                    prefill_levels_type=DefaultValue(LevelsType.FIXED),
                    prefill_fixed_levels=DefaultValue((1584.9, 1995.3)),
                ),
            ),
            "temp_upper": DictElement(
                required=False,
                parameter_form=SimpleLevels(
                    title=Title("SFP temperature upper levels"),
                    level_direction=LevelDirection.UPPER,
                    form_spec_template=Float(unit_symbol="°C"),
                    prefill_levels_type=DefaultValue(LevelsType.FIXED),
                    prefill_fixed_levels=DefaultValue((65.0, 75.0)),
                ),
            ),
        }
    )


rule_spec_brocade_fos_rest_sfp = CheckParameters(
    name="brocade_fos_rest_sfp",
    title=Title("Brocade FOS REST SFP / Media Transceivers"),
    topic=Topic.STORAGE,
    parameter_form=_sfp_form,
    condition=HostAndItemCondition(item_title=Title("SFP Port")),
)


def _certificates_form() -> Dictionary:
    return Dictionary(
        elements={
            "days_left_levels": DictElement(
                required=False,
                parameter_form=SimpleLevels(
                    title=Title("Certificate remaining validity lower levels"),
                    help_text=Help("Alert when a certificate (e.g. TruFOS or HTTPS) expires soon."),
                    level_direction=LevelDirection.LOWER,
                    form_spec_template=Integer(unit_symbol="days"),
                    prefill_levels_type=DefaultValue(LevelsType.FIXED),
                    prefill_fixed_levels=DefaultValue((30, 14)),
                ),
            ),
        }
    )


rule_spec_brocade_fos_rest_certificates = CheckParameters(
    name="brocade_fos_rest_certificates",
    title=Title("Brocade FOS REST Certificates (incl. TruFOS)"),
    topic=Topic.STORAGE,
    parameter_form=_certificates_form,
    condition=HostAndItemCondition(item_title=Title("Certificate")),
)


def _licenses_form() -> Dictionary:
    return Dictionary(
        elements={
            "days_left_levels": DictElement(
                required=False,
                parameter_form=SimpleLevels(
                    title=Title("Time-based license remaining validity lower levels"),
                    help_text=Help("Alert when a time-based Brocade license expires soon."),
                    level_direction=LevelDirection.LOWER,
                    form_spec_template=Integer(unit_symbol="days"),
                    prefill_levels_type=DefaultValue(LevelsType.FIXED),
                    prefill_fixed_levels=DefaultValue((30, 14)),
                ),
            ),
        }
    )


rule_spec_brocade_fos_rest_licenses = CheckParameters(
    name="brocade_fos_rest_licenses",
    title=Title("Brocade FOS REST Switch Licenses"),
    topic=Topic.STORAGE,
    parameter_form=_licenses_form,
    condition=HostAndItemCondition(item_title=Title("License")),
)
