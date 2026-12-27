import gzip
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import make_chset_arg  # noqa: E402
import run_grid  # noqa: E402

PHY_AC = pathlib.Path(__file__).resolve().parents[2] / 'b43-next' / 'phy_ac.c'
# Made-up words: 0x1749 on and off, 0x0363 on 2.4 and 5 GHz, 0x16db, 0x0d32 at 20, 40 and 80 MHz.
ON, OFF, LOW, HIGH, TABLE, W20, W40, W80 = WORDS = (0x4a01, 0x4a00, 0x4a12, 0x4a95, 0x4a33, 0x4a44, 0x4a55, 0x4a66)
SPEC_2G20, SPEC_5G20, SPEC_5G40, SPEC_5G80 = 0x1001, 0xd024, 0xd926, 0xe02a


def wr(addr, value):
    return f'PHY.WR addr=0x{addr:04x} val=0x{value:04x}'


def chanspec(value):
    return f'OBJ.WR addr=0x00a0 val=0x{value:04x} sel=0x10000'


def band(value, table=TABLE):
    return [f'PHY.RD addr=0x0363 val=0x{value ^ 0x0087:04x}', wr(0x0363, value), wr(0x16db, table)]


def width(value):
    return [wr(0x0d32, value)]


def moves(*, on=ON, low=LOW, w80=W80, last=()):
    """Down, init on channel 1, then moves. macOS writes 0x0363 and 0x0d32 only when the band or the width changes."""
    return [wr(0x0416, 0), wr(0x1749, OFF),
            chanspec(SPEC_2G20), wr(0x1750, 0), wr(0x1749, on), *band(low), *width(W20),
            chanspec(SPEC_5G20), *band(HIGH),
            chanspec(SPEC_5G80), *width(w80),
            chanspec(SPEC_5G40), *width(W40),
            chanspec(SPEC_5G80), *width(W80),
            chanspec(SPEC_2G20), *band(LOW), *width(W20), *last]


def write_board(tmp_path, *, ops):
    """ops is {cell index: [op]}. Index -1 gives the cells that are not in ops."""
    for i, cell in enumerate(run_grid.CELLS):
        path = pathlib.Path(run_grid.phase_file(tmp_path, cell[0], 'sta'))
        path.parent.mkdir(parents=True)
        with gzip.open(path, 'wt') as f:
            f.writelines(f'  0.0 #{n} cpu0 {op}\n' for n, op in enumerate(ops.get(i, ops[-1]), 1))
    return [str(tmp_path)]


@pytest.mark.parametrize('options, groups', [([], 7), (['--groups', '1'], 1), (['--groups', '6'], 6)])
def test_groups_then_the_words_in_driver_order(tmp_path, capsys, options, groups):
    assert make_chset_arg.main(write_board(tmp_path, ops={-1: moves()}) + options) == 0
    want = ','.join(f'{w:#x}' for w in (groups, *WORDS))
    assert capsys.readouterr().out == f'bcm43602_chan_setup_macos={want}\n'


@pytest.mark.parametrize('bad', [
    moves(on=0x4abc),
    moves(low=0x4abc),  # 0x0363 does not follow the band
    moves(w80=0x4abc),  # 0x0d32 does not follow the width
    moves(last=[chanspec(SPEC_5G80), *band(HIGH)]),  # no 0x0d32 write in a move that changes the width
    moves(last=[chanspec(SPEC_5G20)]),  # no 0x0363 write in a move that changes the band
    moves(last=[wr(0x16db, 0x4abc)]),
    moves(last=[wr(0x0410, 0), wr(0x1749, ON)]),  # 0x1749 at another place
])
def test_a_broken_rule_fails_without_a_value(tmp_path, capsys, bad):
    assert make_chset_arg.main(write_board(tmp_path, ops={-1: moves(), 2: bad})) == 1
    got = capsys.readouterr()
    assert got.out == ''
    assert not re.search(r'0x4a', got.err)


def test_a_band_difference_outside_of_the_mask_fails(tmp_path, capsys):
    ops = [op.replace(f'0x{HIGH:04x}', f'0x{HIGH ^ 0x0100:04x}') for op in moves()]
    assert make_chset_arg.main(write_board(tmp_path, ops={-1: ops})) == 1
    assert capsys.readouterr().out == ''


def test_no_write_fails(tmp_path, capsys):
    assert make_chset_arg.main(write_board(tmp_path, ops={-1: [chanspec(SPEC_2G20)]})) == 1
    assert capsys.readouterr().out == ''


def test_groups_words_and_mask_are_those_of_the_driver():
    text = PHY_AC.read_text()
    for name, bit in (('AFE', 1), ('TABLE', 2), ('FARROW', 4)):
        assert int(re.search(rf'#define B43_CHSET_{name}\s+(0x[0-9a-f]+)', text)[1], 16) == bit
    assert int(re.search(r'#define B43_CHSET_0363_MASK\s+(0x[0-9a-f]+)', text)[1], 16) == make_chset_arg.BAND_MASK
    names = re.findall(r'B43_CHSET_W_\w+', re.search(r'enum b43_phy_ac_chset_word \{(.*?)\};', text, re.S)[1])
    assert names == ['B43_CHSET_W_GROUPS', *(f'B43_CHSET_W_{n}' for n in make_chset_arg.WORDS), 'B43_CHSET_W_NUM']
