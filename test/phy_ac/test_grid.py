"""Tests of grid.py with synthetic ops only (#128)."""
import pathlib
import subprocess
import sys

import pytest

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


def test_scope_names_the_widest_group_that_fits():
    groups = {'5 GHz': {'b', 'c', 'd'}, '80 MHz': {'c', 'd'}}
    bad, ok = 'different', 'equal'
    assert grid.scope({'a': bad, 'b': bad, 'c': bad, 'd': bad}, bad, groups) == 'every stage'
    assert grid.scope({'a': ok, 'b': bad, 'c': bad, 'd': bad}, bad, groups) == '5 GHz'
    assert grid.scope({'a': ok, 'b': ok, 'c': bad, 'd': bad}, bad, groups) == '80 MHz'
    assert grid.scope({'a': ok, 'b': bad, 'c': ok, 'd': ok}, bad, groups) == 'one stage'
    assert grid.scope({'a': bad, 'b': bad, 'c': ok, 'd': ok}, bad, groups) == 'other'
    assert grid.scope({'a': ok}, bad, groups) is None


def test_scope_file_has_one_row_for_each_register_that_differs(tmp_path):
    results = {'init': {'by_reg': {('PHY', 1): 'different', ('PHY', 2): 'equal'}},
               'x': {'by_reg': {('PHY', 1): 'different'}}}
    run_grid.write_scope(tmp_path / 's.tsv', results)
    rows = (tmp_path / 's.tsv').read_text().splitlines()
    assert rows[1:] == ['PHY\t0x0001\tevery stage\t-\tdifferent\tdifferent']


def test_binary_without_execute_bit_is_copied_with_it(tmp_path):
    (tmp_path / 'in').write_text('#!/bin/sh\nexit 3\n')
    (tmp_path / 'in').chmod(0o644)
    assert subprocess.run([run_grid.executable_copy(tmp_path / 'in', tmp_path)], check=False).returncode == 3


def test_srom_words_uses_byte_offsets():
    text = "0x000: 0001 0002 0003 0004 0005 0006 0007 0008\n0x010: 0009 000a 000b 000c 000d 000e 000f 0010\n"
    assert run_grid.srom_words(text) == {i: i + 1 for i in range(16)}


DOWN = 'MAC.MCTRL val=0x00000000 mask=0x00100000'
FF = 0xffff


def late_result():
    """PHY 1 in time, 2 late and equal, 3 late and different, 4 never, 5 late in bit 0 only."""
    macos = ({('PHY', i): (i, FF) for i in range(1, 6)}, {(7, 0): (1,), (7, 1): (2,), (7, 2): (3,)})
    port = ({('PHY', 1): (1, FF)}, {(7, 0): (1,)})
    late = ({('PHY', 1): (9, FF), ('PHY', 2): (2, FF), ('PHY', 3): (8, FF), ('PHY', 5): (1, 1)},
            {(7, 0): (9,), (7, 1): (2,)})
    return grid.compare([macos], port, late)


def test_missing_registers_get_a_late_class():
    r = late_result()
    assert r['late_by_reg'] == {('PHY', 2): 'late-equal', ('PHY', 3): 'late-different', ('PHY', 4): 'never',
                                ('PHY', 5): 'late-equal-written-bits'}
    assert dict(r['late_cells']) == {'late-equal': 1, 'never': 1}


def test_late_state_does_not_change_the_classes_in_time():
    r = late_result()
    assert dict(r['regs']) == {'equal': 1, 'missing': 4}
    assert dict(r['cells']) == {'equal': 1, 'missing': 2}
    assert sum(r['late_regs'].values()) == r['regs']['missing']


def test_report_late_prints_both_rates(capsys):
    grid.report_late(late_result())
    out = capsys.readouterr().out
    assert 'register match rate: in time 1/5 = 20.0%, with late 3/5 = 60.0%' in out
    assert 'table match rate: in time 1/3 = 33.3%, with late 2/3 = 66.7%' in out


def test_writes_of_the_interface_down_do_not_count():
    lines = ops(RESET_OFF, DOWN, MAC_ON, phy(5), DOWN, MAC_OFF, phy(6))
    assert grid.before_down(lines) == lines[:4]


def test_full_trace_without_interface_down_is_refused():
    with pytest.raises(ValueError, match='no interface down'):
        grid.before_down(ops(DOWN, MAC_ON, phy(5)))


def test_late_file_has_one_row_for_each_missing_register(tmp_path):
    results = {'init': {'late_by_reg': {('PHY', 1): 'never'}},
               'x': {'late_by_reg': {('PHY', 1): 'late-equal', ('RAD', 2): 'never'}}}
    run_grid.write_late(tmp_path / 'l.tsv', results)
    assert (tmp_path / 'l.tsv').read_text().splitlines() == [
        'kind\taddr\tinit\tx', 'PHY\t0x0001\tnever\tlate-equal', 'RAD\t0x0002\t-\tnever']


def two_stages():
    """PHY 2 and cell (7, 1) change between the samples of stage a only. Stage b has one sample."""
    a1 = ({('PHY', 1): (1, FF), ('PHY', 2): (2, FF)}, {(7, 0): (1,), (7, 1): (2,)})
    a2 = ({('PHY', 1): (1, FF), ('PHY', 2): (9, FF)}, {(7, 0): (1,), (7, 1): (9,)})
    b = ({('PHY', 1): (1, FF), ('PHY', 2): (5, FF), ('PHY', 3): (3, FF)}, {(7, 0): (1,), (7, 1): (5,)})
    port = ({('PHY', 1): (1, FF), ('PHY', 2): (7, FF)}, {(7, 0): (1,), (7, 1): (7,)})
    late = ({('PHY', 3): (3, FF)}, {})
    return {'a': grid.compare([a1, a2], port, late), 'b': grid.compare([b], port, late)}


def test_value_that_changes_in_one_stage_is_left_out_of_every_stage():
    results = two_stages()
    assert results['b']['invariant'] == 3
    rates = grid.stable_rates(results)
    assert rates['b']['by_reg'] == (1, 2, 2)
    assert rates['b']['by_reg_dropped'] == 1
    assert rates['b']['by_cell'] == (1, 1, 1)
    assert rates['a']['by_reg'] == (1, 1, 1)


def test_value_that_differs_between_stages_only_still_counts():
    port = ({('PHY', 1): (1, FF)}, {})
    results = {'a': grid.compare([({('PHY', 1): (1, FF)}, {})], port), 'b': grid.compare([({('PHY', 1): (2, FF)}, {})], port)}
    rates = grid.stable_rates(results)
    assert (rates['a']['by_reg'], rates['b']['by_reg']) == ((1, 1, 1), (0, 0, 1))


def test_stage_with_one_sample_is_reference_only(capsys):
    grid.report_stable(two_stages())
    lines = capsys.readouterr().out.splitlines()
    assert '  a: samples 2' in lines
    assert '  b: samples 1, reference only' in lines
