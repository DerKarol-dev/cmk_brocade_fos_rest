"""Unit tests for shared helper functions in agent_based/common.py."""

from __future__ import annotations

import math

import pytest

from cmk_addons.plugins.brocade_fos_rest.agent_based.common import (
    ensure_dict_list,
    format_fid_item,
    is_absent_state,
    is_switch_offline,
    parse_json_dict_section,
    parse_json_section,
    safe_bool,
    safe_float,
    safe_int,
    uw_to_dbm,
)


def test_parse_json_section_valid_and_invalid() -> None:
    assert parse_json_section([]) is None
    assert parse_json_section([["   "]]) is None
    assert parse_json_section([["{bad json"]]) is None
    assert parse_json_section([['{"a": 1}']]) == {"a": 1}
    assert parse_json_dict_section([["[1, 2, 3]"]]) == {}
    assert parse_json_dict_section([['{"k": "v"}']]) == {"k": "v"}


def test_ensure_dict_list() -> None:
    assert ensure_dict_list([{"a": 1}, "bad", 42, {"b": 2}]) == [{"a": 1}, {"b": 2}]
    assert ensure_dict_list({"a": 1}) == [{"a": 1}]
    assert ensure_dict_list(None) == []
    assert ensure_dict_list("text") == []


def test_format_fid_item() -> None:
    assert format_fid_item(False, 128, "0/0") == "0/0"
    assert format_fid_item(True, None, "0/0") == "0/0"
    assert format_fid_item(True, 10, "2/0") == "FID 10 2/0"


def test_uw_to_dbm() -> None:
    assert uw_to_dbm(0.0) is None
    assert uw_to_dbm(-5.0) is None
    assert uw_to_dbm(1000.0) == pytest.approx(0.0, abs=1e-6)
    assert uw_to_dbm(100.0) == pytest.approx(-10.0, abs=1e-6)
    assert uw_to_dbm(500.0) == pytest.approx(10.0 * math.log10(0.5), abs=1e-6)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("42.5", 42.5),
        (10, 10.0),
        (None, None),
        ("", None),
        ("nan", None),
        ("NaN", None),
        ("inf", None),
        ("-inf", None),
        (float("inf"), None),
        ("not-a-number", None),
    ],
)
def test_safe_float(raw: object, expected: float | None) -> None:
    assert safe_float(raw) == expected


def test_safe_int() -> None:
    assert safe_int("42") == 42
    assert safe_int(42.9) == 42
    assert safe_int("nan") is None
    assert safe_int(None) is None


@pytest.mark.parametrize(
    ("raw", "default", "expected"),
    [
        (True, False, True),
        (False, True, False),
        ("true", False, True),
        ("TRUE", False, True),
        ("false", True, False),
        ("False", True, False),
        ("0", True, False),
        ("1", False, True),
        ("disabled", True, False),
        ("enabled", False, True),
        (0, True, False),
        (1, False, True),
        (None, True, True),
        ("unexpected", True, True),
    ],
)
def test_safe_bool(raw: object, default: bool, expected: bool) -> None:
    assert safe_bool(raw, default=default) is expected


def test_is_absent_state() -> None:
    assert is_absent_state("absent") is True
    assert is_absent_state("VACANT") is True
    assert is_absent_state("ok") is False
    assert is_absent_state(None) is False


def test_is_switch_offline() -> None:
    assert is_switch_offline({}) is False
    assert is_switch_offline({"operational-status": 2, "is-enabled-state": True}) is False
    assert is_switch_offline({"operational-status": 3}) is True
    assert is_switch_offline({"operational-status": "offline"}) is True
    assert is_switch_offline({"operational-status": 2, "is-enabled-state": "false"}) is True
