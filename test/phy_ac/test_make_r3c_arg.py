import gzip
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import make_r3c_arg  # noqa: E402
import run_grid  # noqa: E402


def write_board(tmp_path, *, last):
    """Each capture writes made-up words with bit 1 set. The last capture has the ops of last."""
    good = [f'RAD.WR addr=0x{addr:04x} val=0x0502' for addr in make_r3c_arg.RADIO_ADDRS]
    for cell, *_ in run_grid.CELLS:
        path = pathlib.Path(run_grid.phase_file(tmp_path, cell, 'sta'))
        path.parent.mkdir(parents=True)
        ops = last if cell == run_grid.CELLS[-1][0] and last is not None else good
        with gzip.open(path, 'wt') as f:
            f.writelines(f'  0.0 #{n} cpu0 {op}\n' for n, op in enumerate(ops, 1))
    return [str(tmp_path)]


def test_argument_enables_the_arm(tmp_path, capsys):
    assert make_r3c_arg.main(write_board(tmp_path, last=None)) == 0
    assert capsys.readouterr().out == 'bcm43602_radio_init_3c=1\n'


@pytest.mark.parametrize('values', [(0x0502, 0x0502), (0x0502, 0x0500, 0x0502), ()])
def test_missing_core_or_clear_bit_fails_without_an_argument(tmp_path, capsys, values):
    ops = [f'RAD.WR addr=0x{addr:04x} val=0x{v:04x}' for addr, v in zip(make_r3c_arg.RADIO_ADDRS, values)]
    assert make_r3c_arg.main(write_board(tmp_path, last=ops)) == 1
    assert capsys.readouterr().out == ''
