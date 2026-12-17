"""Tests of grid.py with synthetic ops only (#128)."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import grid  # noqa: E402
import run_grid  # noqa: E402

RESET_ON, RESET_OFF = 'WRAP.WR off=0x0800 val=0x00000001', 'WRAP.WR off=0x0800 val=0x00000000'
MAC_ON, MAC_OFF = 'MAC.MCTRL val=0x00000001', 'MAC.MCTRL val=0x00000000'


def ops(*items):
    return [f"  1.0 #{i} cpu0 {t}" for i, t in enumerate(items, 1)]


def chanspec(val):
    return f'OBJ.WR addr=0x00a0 val=0x{val:04x} sel=0x10000'


def rad(val):
    return f'RAD.WR addr=0x0010 val=0x{val:04x}'


def phy(val):
    return f'PHY.WR addr=0x0100 val=0x{val:04x}'


CAPTURE = ops(RESET_ON, RESET_OFF, rad(1), phy(5), chanspec(0x1001), MAC_ON,
              MAC_OFF, chanspec(0xe02a), phy(7), MAC_ON, phy(9),
              RESET_ON, RESET_OFF, MAC_ON)


def test_init_phase_ends_at_mac_enable_and_needs_radio_ops():
    assert grid.find_ranges(CAPTURE) == [(2, 5)]


def test_move_starts_at_last_init_and_ends_at_mac_enable():
    assert grid.find_ranges(CAPTURE, 0xe02a) == [(2, 9)]
    assert grid.find_ranges(CAPTURE, 0xd024) == []


def test_move_ends_at_next_chanspec_and_at_end_of_file():
    lines = ops(RESET_OFF, rad(1), MAC_ON, chanspec(0xe02a), phy(1), chanspec(0x1001), phy(2), chanspec(0xe02a), phy(3))
    assert grid.find_ranges(lines, 0xe02a) == [(1, 5), (1, 8)]


def test_move_state_keeps_init_values_and_takes_later_ones():
    model = grid.equiv.replay(CAPTURE, grid.find_ranges(CAPTURE, 0xe02a))[0]
    regs, _ = grid.merged(model)
    assert regs[('PHY', 0x100)][0] == 7
    assert regs[('RAD', 0x10)][0] == 1


def test_compare_counts_only_invariant_registers():
    a = ({('PHY', 1): (1, 0xffff), ('PHY', 2): (2, 0xffff), ('PHY', 3): (3, 0xffff)}, {(1, 0): (4,)})
    b = ({('PHY', 1): (1, 0xffff), ('PHY', 2): (9, 0xffff), ('PHY', 3): (3, 0xffff)}, {(1, 0): (4,)})
    port = ({('PHY', 1): (1, 0xffff), ('PHY', 3): (8, 0xffff)}, {})
    r = grid.compare([a, b], port)
    assert (r['samples'], r['every'], r['invariant']) == (2, 3, 2)
    assert dict(r['regs']) == {'equal': 1, 'different': 1}
    assert dict(r['cells']) == {'missing': 1}
    assert not r['tables']


def test_different_cells_are_counted_by_table():
    r = grid.compare([({}, {(7, 0): (1,), (7, 1): (2,), (9, 0): (3,)})], ({}, {(7, 0): (5,), (7, 1): (2,)}))
    assert dict(r['tables']) == {7: 1}
    assert dict(r['cells']) == {'different': 1, 'equal': 1, 'missing': 1}


def test_phase_without_table_writes_does_not_count():
    full = ({}, {(7, 0): (1,)})
    assert grid.with_tables([({}, {}), full]) == [full]


def test_srom_words_uses_byte_offsets():
    text = "0x000: 0001 0002 0003 0004 0005 0006 0007 0008\n0x010: 0009 000a 000b 000c 000d 000e 000f 0010\n"
    assert run_grid.srom_words(text) == {i: i + 1 for i in range(16)}
