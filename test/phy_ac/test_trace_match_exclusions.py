"""Everything that the trace match rate leaves out has a reason (#243). Synthetic ops only."""
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import equiv  # noqa: E402
import grid  # noqa: E402

DOC = pathlib.Path(__file__).resolve().parents[2] / 'docs' / 'bcm43602' / 'proof' / 'trace-match.md'
FF = 0xffff
A = ({('PHY', 1): (1, FF), ('PHY', 2): (2, FF), ('PHY', 3): (3, 1), ('PHY', 4): (4, FF)}, {(7, 0): (1,), (7, 1): (2,)})
B = ({('PHY', 1): (1, FF), ('PHY', 2): (9, FF), ('PHY', 3): (3, 1)}, {(7, 0): (1,), (7, 1): (9,)})
PORT = ({('PHY', 1): (1, FF), ('PHY', 5): (5, FF)}, {(7, 0): (1,), (8, 0): (1,)})


def test_each_register_and_cell_is_counted_or_has_a_reason():
    r = grid.compare([A, B], PORT)
    assert dict(r['out_regs']) == {'value-varies': 1, 'macos-some-bits': 1, 'not-in-every-sample': 1, 'fork-only': 1}
    assert dict(r['out_cells']) == {'value-varies': 1, 'fork-only': 1}
    assert r['invariant'] + sum(r['out_regs'].values()) == 5


def test_exclusion_without_a_reason_fails(monkeypatch):
    """A filter that drops a register raises the rate. It must stop the run."""
    real = grid.invariant
    monkeypatch.setattr(grid, 'invariant', lambda maps: {k: v for k, v in real(maps).items() if k != ('PHY', 1)})
    with pytest.raises(ValueError, match='has no reason'):
        grid.compare([A, B], PORT)


def lines(*items):
    return [f'  1.0 #{i} cpu0 {t}' for i, t in enumerate(items, 1)]


def test_ops_outside_the_rate_are_counted_by_family():
    trace = lines('PHY.WR addr=0x0100 val=0x0001', 'PHY.RD addr=0x0100 val=0x0001', 'RAD.RD addr=0x0010 val=0x0001',
                  'MAC.MCTRL val=0x00000001', 'GPIO.OUT val=0x00000001',
                  'CC.WR addr=0x0600 val=0x00000001')
    assert dict(grid.uncompared_ops(trace, [(1, 4)])) == {'read': 2, 'MAC': 1}


def test_each_family_of_the_published_traces_has_a_reason():
    """The families in docs/bcm43602/plans/2026-12-13-89-trace-publish.md, without PHY and RAD."""
    names = {'REG', 'OBJ', 'CC', 'WRAP', 'PCIE', 'PCICFG', 'MAC', 'SROM', 'CORE', 'EROM'}
    assert names <= set(grid.NOT_COMPARED)


def test_op_family_without_a_reason_fails():
    with pytest.raises(ValueError, match='NEW'):
        grid.uncompared_ops(lines('NEW.WR addr=0x0001 val=0x0001'), [(1, 1)])


def test_document_lists_every_reason_and_every_exception():
    text = DOC.read_text()
    for name in (*grid.NOT_COUNTED, *grid.NOT_COMPARED):
        assert f'`{name}`' in text, name
    for kind, addr in (*equiv.READS_BACK_CLEAR, *equiv.TABLE_PORT):
        assert f'`{kind} {addr:#06x}`' in text, (kind, addr)


def test_report_shows_the_number_and_the_reason(capsys):
    grid.report_excluded(grid.compare([A, B], PORT) | {'skipped_samples': 1, 'uncompared_ops': {'MAC': 3}})
    out = capsys.readouterr().out
    assert 'registers not counted: 4' in out
    assert f"fork-only 1: {grid.NOT_COUNTED['fork-only']}" in out
    assert f"MAC 3: {grid.NOT_COMPARED['MAC']}" in out
