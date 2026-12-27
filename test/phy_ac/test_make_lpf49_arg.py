import gzip
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import make_lpf49_arg  # noqa: E402
import run_grid  # noqa: E402

CELLS_80 = [c[0] for c in run_grid.CELLS if c[1] > 14 and c[2] == 80]


def op(num, kind, addr, val):
    return f'  0.0 #{num} cpu0 {kind} addr=0x{addr:04x} val=0x{val:04x}\n'


def board(tmp_path, *, cores):
    """A made-up capture per 80 MHz cell: one early write, then the last write of each core."""
    for cell in CELLS_80:
        path = pathlib.Path(run_grid.phase_file(tmp_path, cell, 'sta'))
        path.parent.mkdir(parents=True)
        lines = [op(1, 'RAD.WR', 0x0049, 0x1111)]
        lines += [op(i, 'RAD.WR', addr, v) for i, (addr, v) in enumerate(cores[cell].items(), 2)]
        lines += [op(9, 'PHY.WR', 0x0049, 0x2222), op(10, 'RAD.RD', 0x0049, 0x3333)]
        with gzip.open(path, 'wt') as f:
            f.writelines(lines)
    return str(tmp_path)


def test_last_write_of_each_core_is_the_argument(tmp_path, capsys):
    core = {0x0049: 0x5a5a, 0x0249: 0x5a5a, 0x0449: 0x5a5a}
    assert make_lpf49_arg.main([board(tmp_path, cores=dict.fromkeys(CELLS_80, core))]) == 0
    assert capsys.readouterr().out == 'bcm43602_lpf49_macos=0x15a5a\n'


def test_missing_core_fails(tmp_path, capsys):
    core = {0x0049: 0x5a5a, 0x0249: 0x5a5a}
    assert make_lpf49_arg.main([board(tmp_path, cores=dict.fromkeys(CELLS_80, core))]) == 1
    assert capsys.readouterr().out == ''


def test_cores_that_differ_fail(tmp_path, capsys):
    core = {0x0049: 0x5a5a, 0x0249: 0x5a5b, 0x0449: 0x5a5a}
    assert make_lpf49_arg.main([board(tmp_path, cores=dict.fromkeys(CELLS_80, core))]) == 1
    got = capsys.readouterr()
    assert got.out == ''
    assert '5a5' not in got.err


def test_captures_that_differ_fail(tmp_path, capsys):
    cores = {cell: dict.fromkeys((0x0049, 0x0249, 0x0449), 0x5a5a + i) for i, cell in enumerate(CELLS_80)}
    assert make_lpf49_arg.main([board(tmp_path, cores=cores)]) == 1
    assert capsys.readouterr().out == ''
