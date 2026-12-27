"""Tests for lib_dut_loadrelease.py with synthetic ops lines (no real capture)."""

import importlib.util
import pathlib

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "lib_dut_loadrelease", pathlib.Path(__file__).with_name("lib_dut_loadrelease.py")
)
lr = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(lr)


def _obj(op, *, addr, val, sel="0x10000"):
    return f"  1.0 #{op} cpu0 OBJ.WR addr=0x{addr:04x} val=0x{val:04x} sel={sel}"


@pytest.mark.parametrize(
    ("spec", "want"),
    [
        (0xD024, ("5g", 36, 20)),
        (0xD028, ("5g", 40, 20)),
        (0x1001, ("2g", 1, 20)),
        (0xD826, ("5g", 36, 40)),
        (0xD926, ("5g", 40, 40)),
        (0xE02A, ("5g", 36, 80)),
        (0xE32A, ("5g", 48, 80)),
    ],
)
def test_decode_chanspec(spec, want):
    assert lr.decode_chanspec(spec) == want


def test_decode_chanspec_unknown_width():
    assert lr.decode_chanspec(0xC024)[2] is None


def test_chanspec_writes_takes_shm_word_0x50_only():
    lines = [
        _obj(1, addr=0x00A0, val=0xD028),
        _obj(2, addr=0x00A2, val=0xD024),
        _obj(3, addr=0x00A0, val=0xD024, sel="0x20000"),
        "  1.0 #4 cpu0 OBJ.RD addr=0x00a0 val=0xd024 sel=0x10000",
        "  1.0 #5 cpu0 PHY.WR addr=0x00a0 val=0xd024",
        _obj(6, addr=0x00A0, val=0xE02A),
    ]
    assert lr.chanspec_writes(lines) == [0xD028, 0xE02A]


def test_channel_summary_counts_without_values():
    text = lr.channel_summary([0xD028, 0xD028, 0xE02A])
    assert text == "chanspec writes 3: 5g ch40 20MHz x2, 5g ch36 80MHz x1"
    assert "d028" not in text.lower()


def test_channel_summary_empty():
    assert lr.channel_summary([]) == "chanspec writes 0"


def test_whole_span_is_first_to_last_op():
    lines = ["header", _obj(7, addr=0, val=0), _obj(9, addr=0, val=0), _obj(12, addr=0, val=0)]
    assert lr.whole_span(lines) == ((7, 12),)


def test_whole_span_without_ops_fails():
    with pytest.raises(ValueError):
        lr.whole_span(["header"])


def test_redact_obj_zeroes_mac_parts_only():
    mac = {0x1102, 0x3322, 0x5544}
    lines = [
        _obj(1, addr=0x10, val=0x3322),
        _obj(2, addr=0x12, val=0x0001),
        "  1.0 #3 cpu0 OBJ.WR addr=0x0014 val=0x55443322 sel=0x20000",
        "  1.0 #4 cpu0 REG.WR off=0x0120 val=0x5544",
    ]
    out, count = lr.redact_obj(lines=lines, mac=mac)
    assert count == 2
    assert out[0].endswith("val=0x0000 sel=0x10000")
    assert out[1] == lines[1]
    assert "val=0x00000000 sel=0x20000" in out[2]
    assert out[3] == lines[3]
    assert lr.obj_mac_count(lines=out, mac=mac) == 0
    assert lr.obj_mac_count(lines=lines, mac=mac) == 2
