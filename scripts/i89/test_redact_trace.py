"""Tests for redact_trace.py with synthetic ops lines (no real capture)."""

import importlib.util
import pathlib

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "redact_trace", pathlib.Path(__file__).with_name("redact_trace.py")
)
rt = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(rt)

# synthetic MAC 02:11:22:33:44:55 as SROM words 72-74 (low byte first)
SROM = [
    "  0.0 #1 cpu0 SROM.RD word=0x000 val=0x1234",
    "  0.0 #2 cpu0 SROM.RD word=0x048 val=0x1102",
    "  0.0 #3 cpu0 SROM.RD word=0x049 val=0x3322",
    "  0.0 #4 cpu0 SROM.RD word=0x04a val=0x5544",
]


def _ops(*body):
    return SROM + list(body)


def test_mac_words_reads_srom_words_72_to_74():
    assert rt.mac_words(_ops()) == {0x1102, 0x3322, 0x5544}


def test_redact_zeroes_srom_and_mac_values():
    lines = _ops(
        "  0.0 #5 cpu0 MAC.WR addr=0x0420 val=0x3322",
        "  0.0 #6 cpu0 RAD.RD addr=0x0049 val=0x003f",
    )
    out, stats = rt.redact(lines=lines, spans=[(1, 6)])
    assert all(line.endswith("val=0x0000") for line in out[:4])
    assert out[4].endswith("val=0x0000")
    assert out[5].endswith("val=0x003f")
    assert stats["mac_value_count"] == 1


def test_redact_zeroes_32bit_value_holding_mac_part():
    lines = _ops("  0.0 #5 cpu0 REG.WR addr=0x0120 val=0x33221102")
    out, _ = rt.redact(lines=lines, spans=[(1, 5)])
    assert out[4].endswith("val=0x00000000")


def test_redact_drops_pcicfg_and_lines_outside_spans():
    lines = _ops(
        "  0.0 #5 cpu0 PCICFG.RD addr=0x002c val=0x0000",
        "  0.0 #6 cpu0 PHY.RD addr=0x0001 val=0x0002",
        "  0.0 #7 cpu0 PHY.RD addr=0x0002 val=0x0003",
    )
    out, _ = rt.redact(lines=lines, spans=[(5, 6)])
    assert out == ["  0.0 #6 cpu0 PHY.RD addr=0x0001 val=0x0002"]


def test_check_passes_on_redacted_copy():
    lines = _ops("  0.0 #5 cpu0 MAC.WR addr=0x0420 val=0x3322")
    out, _ = rt.redact(lines=lines, spans=[(1, 5)])
    assert rt.check(lines=out, mac=rt.mac_words(lines)) == []


@pytest.mark.parametrize(
    "bad",
    [
        "  0.0 #9 cpu0 SROM.RD word=0x001 val=0x0001",
        "  0.0 #9 cpu0 PCICFG.RD addr=0x0000 val=0x0000",
        "  0.0 #9 cpu0 MAC.WR addr=0x0420 val=0x5544",
        "  0.0 #9 cpu0 region2 val=0x0000",
    ],
)
def test_check_fails_on_leak(bad):
    assert rt.check(lines=[bad], mac={0x1102, 0x3322, 0x5544}) != []
