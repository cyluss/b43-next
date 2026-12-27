"""#121: MAC discovery from decoded ops (synthetic lines only, no real capture)."""

import importlib.util
import pathlib

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "lib_dut_loadrelease", pathlib.Path(__file__).with_name("lib_dut_loadrelease.py")
)
lr = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(lr)

STA = bytes.fromhex("021122334455")
AP = bytes.fromhex("06a1b2c3d4e5")
PEER = bytes.fromhex("0a0b0c0d0e0f")


def _srom(mac):
    return [
        f"  1.0 #{i} cpu0 SROM.RD word=0x{0x48 + i:03x} val=0x{int.from_bytes(mac[2 * i : 2 * i + 2], 'big'):04x}"
        for i in range(3)
    ]


def _shm(mac):
    return [
        f"  1.0 #10 cpu0 OBJ.WR addr=0x{0x078C + 2 * i:04x} "
        f"val=0x{int.from_bytes(mac[2 * i : 2 * i + 2], 'little'):04x} sel=0x10000"
        for i in range(3)
    ]


def _rcmta(row, mac, *, flags=0x8006):
    lo = int.from_bytes(mac[:4], "little")
    hi = flags << 16 | int.from_bytes(mac[4:], "little")
    return [
        f"  1.0 #20 cpu0 OBJ.WR addr=0x{2 * row:04x} val=0x{lo:08x} sel=0x40000",
        f"  1.0 #21 cpu0 OBJ.WR addr=0x{2 * row + 1:04x} val=0x{hi:08x} sel=0x40000",
    ]


def _amt(mac):
    return ["  1.0 #30 cpu0 REG.WR off=0x0428 val=0x0002"] + [
        f"  1.0 #31 cpu0 REG.WR off=0x042a val=0x{int.from_bytes(mac[2 * i : 2 * i + 2], 'little'):04x}"
        for i in range(3)
    ]


def test_find_macs_all_sources():
    lines = _srom(STA) + _shm(STA) + _rcmta(0x3F, STA) + _rcmta(0x3E, AP) + _amt(PEER)
    found = lr.find_macs(lines)
    assert set(found.station) == {STA}
    assert set(found.ap) == {AP}
    assert set(found.other) == {PEER}
    assert found.sources == {"srom": 1, "shm_macaddr": 1, "rcmta_self": 1, "rcmta_bssid": 1, "amt": 1}


def test_find_macs_skips_zero_rows_and_incomplete_fields():
    lines = _rcmta(0x3E, bytes(6), flags=0) + _shm(STA)[:2] + _srom(STA)[:2] + _rcmta(0x31, PEER)[:1]
    found = lr.find_macs(lines)
    assert not found.station and not found.ap and not found.other


@pytest.mark.parametrize("op", ["WR", "RD"])
def test_find_macs_other_rcmta_row(op):
    lines = [line.replace("OBJ.WR", f"OBJ.{op}") for line in _rcmta(0x31, PEER)]
    found = lr.find_macs(lines)
    assert (found.station, found.ap, found.other) == ([], [], [PEER])
    assert found.sources == {"rcmta_other": 1}


def test_find_macs_differing_srom_words_conflict():
    with pytest.raises(lr.MacConflict):
        lr.find_macs(_srom(STA) + _srom(PEER))


def test_resolve_uses_trace_without_files():
    found = lr.find_macs(_srom(STA) + _rcmta(0x3E, AP))
    assert lr.resolve_macs(found=found, station_file=None, ap_file=None) == ([STA], [AP], [])


def test_resolve_keeps_file_that_agrees():
    found = lr.find_macs(_srom(STA) + _rcmta(0x3E, AP) + _amt(PEER))
    assert lr.resolve_macs(found=found, station_file=[STA], ap_file=[AP, PEER]) == ([STA], [AP, PEER], [])


def test_resolve_file_fills_missing_ap():
    found = lr.find_macs(_srom(STA))
    assert lr.resolve_macs(found=found, station_file=None, ap_file=[AP]) == ([STA], [AP], [])


@pytest.mark.parametrize(
    ("lines", "station_file", "ap_file"),
    [
        (_srom(STA) + _shm(PEER), None, None),
        (_rcmta(0x3F, STA) + _rcmta(0x3F, PEER), None, None),
        (_srom(STA), [PEER], None),
        (_srom(STA) + _rcmta(0x3E, AP), None, [PEER]),
        (_rcmta(0x3E, AP), None, None),
        (_srom(STA), None, None),
    ],
)
def test_resolve_conflict_or_missing(lines, station_file, ap_file):
    with pytest.raises(lr.MacConflict):
        lr.resolve_macs(found=lr.find_macs(lines), station_file=station_file, ap_file=ap_file)


def test_merge_and_summary_has_no_values():
    found = lr.merge_finds([lr.find_macs(_srom(STA)), lr.find_macs(_rcmta(0x3E, AP) + _amt(PEER))])
    text = lr.mac_summary(found)
    assert text == "mac sources: amt 1, rcmta_bssid 1, srom 1; station 1, ap 1, other 1"
    for mac in (STA, AP, PEER):
        assert mac.hex() not in text
