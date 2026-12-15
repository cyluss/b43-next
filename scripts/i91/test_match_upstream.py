"""Tests for match_upstream.py (synthetic lines only)."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))

import match_upstream as mu  # noqa: E402


def test_decode_mark_swaps_words():
    assert mu.decode_mark("dloc6g2-") == "cold-2g6"
    assert mu.decode_mark("nahcceps") == "chanspec"
    assert mu.decode_mark("diss") == "ssid"
    assert mu.decode_mark("") == "up"


def test_parse_both_formats_to_one_key():
    a = mu.parse_op("1.0 #5 cpu0 PHY.WR addr=0x0a1 val=0x12")
    b = mu.parse_op("2.0 #9 cpu1 PHY.WR off=0x00a1 val=0x12")
    assert a == ("PHY", 0xA1, "WR", 0x12, 5)
    assert a[:2] == b[:2]
    assert mu.parse_op("1.0 #6 cpu0 SROM.RD word=0x3 val=0x1")[0] == "SROM"
    assert mu.parse_op("garbage") is None


def test_split_upstream_by_mark():
    lines = [
        "0 #1 cpu0 REG.WR off=0x10 val=0x1",
        "MARK 'dloc6g2-'",
        "0 #2 cpu0 REG.WR off=0x10 val=0x2",
        "    1.0 #3        cpu0 MARK ''",
        "0 #3 cpu0 PHY.WR off=0x20 val=0x3",
    ]
    steps = mu.split_upstream(lines)
    assert [s for s, _ in steps] == ["pre", "cold-2g6", "up"]
    assert steps[1][1] == [("REG", 0x10, "WR", 2, 2)]


def test_macos_phase_span():
    lines = [f"0 #{i} cpu0 REG.WR addr=0x{i:x} val=0x1" for i in range(1, 6)]
    ops = mu.slice_ops(lines, start=2, end=4)
    assert [o[1] for o in ops] == [2, 3, 4]


def test_compare_counts():
    up = [("REG", 1, "WR", 5, 1), ("REG", 2, "WR", 6, 2), ("REG", 3, "WR", 1, 3),
          ("PHY", 9, "RD", 0, 4)]
    mac = [("REG", 1, "WR", 4, 1), ("REG", 1, "WR", 5, 2), ("REG", 2, "WR", 7, 3),
           ("REG", 4, "WR", 0, 4)]
    assert mu.space_group("WRAP") == "other"
    r = mu.compare(up, mac_ops=mac)["REG"]
    assert r == {"both": 2, "same_last": 1, "up_only": 1, "mac_only": 1,
                 "up_written": 3, "up_share_pct": 66.7}
