"""Tests for redact_segment.py with synthetic ops lines (no real capture)."""

import importlib.util
import pathlib

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "redact_segment", pathlib.Path(__file__).with_name("redact_segment.py")
)
rs = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(rs)

# synthetic MAC 02:11:22:33:44:55 as SROM words 0x48-0x4a
MAC = {0x1102, 0x3322, 0x5544}


def _srom(count=0x50):
    vals = {w: (0x0100 + w) for w in range(count)}
    vals.update({0x48: 0x1102, 0x49: 0x3322, 0x4A: 0x5544})
    return [
        f"  0.0 #{w + 1} cpu0 SROM.RD word=0x{w:03x} val=0x{v:04x}"
        for w, v in sorted(vals.items())
    ]


def _ops(*body):
    return _srom() + list(body)


def test_segment_start_unchanged_at_10116_by_default():
    assert rs.SPANS[0][0] == 10116
    lines = [
        "  0.0 #10115 cpu0 PHY.WR addr=0x0001 val=0x0002",
        "  0.0 #10116 cpu0 PHY.WR addr=0x0001 val=0x0003",
    ]
    out, _ = rs.redact(lines=lines)
    assert out == [lines[1]]


def test_default_spans_match_job_14104_release():
    text = (pathlib.Path(__file__).parent.parent / "i89" / "redact_release.sh").read_text()
    spans = next(x for x in text.splitlines() if x.startswith("SPANS="))
    assert rs.parse_spans(spans.removeprefix("SPANS=")) == rs.SPANS


def test_srom_text_uses_reads_outside_spans():
    words = rs.srom_words(_srom())
    out, _ = rs.redact(lines=_srom(), spans=[(1000, 2000)])
    assert out == []
    assert len(words) == 0x50


def test_srom_text_format_and_mac_words_zero():
    text = rs.srom_text(rs.srom_words(_srom()))
    rows = text.splitlines()
    assert rows[0].startswith("0x000: 0100 0101")
    assert len(rows) == 10
    assert rows[9] == "0x090: 0000 0000 0000 014b 014c 014d 014e 014f"


def test_srom_words_fails_on_two_values():
    lines = _srom() + ["  0.0 #200 cpu0 SROM.RD word=0x001 val=0x9999"]
    with pytest.raises(ValueError):
        rs.srom_words(lines)


def test_redact_keeps_srom_and_zeroes_mac_key_and_drops():
    lines = _ops(
        "  0.0 #90 cpu0 MAC.WR addr=0x0420 val=0x3322",
        "  0.0 #91 cpu0 OBJ.RD addr=0x07ca val=0xabcd",
        "  0.0 #92 cpu0 PCICFG.RD addr=0x002c val=0x1234",
        "  0.0 #93 cpu0 region2 WR addr=0x0000 val=0x1234",
        "  0.0 #94 cpu0 PHY.RD addr=0x0001 val=0x0002",
        "  0.0 #95 cpu0 PHY.RD addr=0x0002 val=0x0003",
    )
    out, stats = rs.redact(lines=lines, spans=[(1, 94)])
    assert out[0].endswith("val=0x0100")
    assert out[0x48].endswith("val=0x0000")
    assert out[0x50].endswith("val=0x0000")
    assert len(out) == 0x52
    assert out[-1] == "  0.0 #94 cpu0 PHY.RD addr=0x0001 val=0x0002"
    assert stats["srom_mac_count"] == 3
    assert stats["key_port_count"] == 1
    srom = rs.srom_text(rs.srom_words(lines))
    assert rs.check(lines=out, mac=MAC, srom=srom) == []


@pytest.mark.parametrize(
    "bad",
    [
        "  0.0 #9 cpu0 SROM.RD word=0x049 val=0x3322",
        "  0.0 #9 cpu0 PCICFG.RD addr=0x0000 val=0x0000",
        "  0.0 #9 cpu0 MAC.WR addr=0x0420 val=0x5544",
        "  0.0 #9 cpu0 OBJ.RD addr=0x07ca val=0x0001",
        "  0.0 #9 cpu0 region2 val=0x0000",
    ],
)
def test_check_fails_on_leak(bad):
    assert rs.check(lines=[bad], mac=MAC, srom="0x000: 0000\n") != []


def test_check_fails_on_mac_in_srom_text():
    assert rs.check(lines=[], mac=MAC, srom="0x090: 1102 0000 0000\n") != []


def test_write_runs_reports_longest_run():
    lines = [f"  0.0 #{i} cpu0 PHY.WR addr=0x000e val=0x{i:04x}" for i in range(5)]
    assert rs.write_runs(lines) == {"PHY": 5}
