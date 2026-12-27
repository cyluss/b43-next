import gzip
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import make_afe728_arg  # noqa: E402
import run_grid  # noqa: E402

CELLS_80 = [(c[0], c[3]) for c in run_grid.CELLS if c[1] > 14 and c[2] == 80]
# Made-up words: the same field [13:11], different other bits.
SAME = {0x0728: 0x1001, 0x0928: 0x9002, 0x0b28: 0x5004}
ARG = 'bcm43602_afe728_macos=0x11000\n'


def capture(chanspec, moves):
    """One init phase, then the moves; each is {address: word}, closed by a MAC enable."""
    ops = ['WRAP.WR off=0x0800 val=0x00000000', 'RAD.WR addr=0x0001 val=0x0001',
           'PHY.WR addr=0x0728 val=0x3800']
    for words in moves:
        ops.append(f'OBJ.WR addr=0x00a0 val=0x{chanspec:04x} sel=0x10000')
        ops.append('PHY.WR addr=0x0728 val=0x2800')
        ops += [f'PHY.WR addr=0x{a:04x} val=0x{v:04x}' for a, v in words.items()]
        ops.append('MAC.MCTRL val=0x00000001 mask=0x00000001')
        ops.append('PHY.WR addr=0x0728 val=0x0000')
    return ''.join(f'  0.0 #{i} cpu0 {op}\n' for i, op in enumerate(ops, 1))


def run(tmp_path, *, moves):
    """Runs the maker; moves is {cell index: moves}, with two equal moves by default."""
    for i, (cell, chanspec) in enumerate(CELLS_80):
        path = pathlib.Path(run_grid.phase_file(tmp_path, cell, 'sta'))
        path.parent.mkdir(parents=True)
        with gzip.open(path, 'wt') as f:
            f.write(capture(chanspec, moves.get(i, [SAME, SAME])))
    return make_afe728_arg.main([str(tmp_path)])


def test_field_of_the_last_write_in_each_move(tmp_path, capsys):
    assert run(tmp_path, moves={}) == 0
    assert capsys.readouterr().out == ARG


def test_one_move_that_differs_fails(tmp_path, capsys):
    assert run(tmp_path, moves={0: [SAME | {0x0928: 0x0800}, SAME]}) == 1
    got = capsys.readouterr()
    assert got.out == ''
    assert '0x0800' not in got.err


def test_one_capture_that_differs_fails(tmp_path, capsys):
    assert run(tmp_path, moves={1: [dict.fromkeys(SAME, 0x0800)]}) == 1
    assert capsys.readouterr().out == ''


def test_move_without_a_core_fails(tmp_path, capsys):
    assert run(tmp_path, moves={1: [SAME, {0x0728: 0x1001, 0x0928: 0x1001}]}) == 1
    assert capsys.readouterr().out == ''


def test_capture_without_a_move_fails(tmp_path, capsys):
    assert run(tmp_path, moves={0: []}) == 1
    assert capsys.readouterr().out == ''
