import gzip
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import make_r176_arg  # noqa: E402
import make_regrst_arg  # noqa: E402
import run_grid  # noqa: E402

PHY_AC = pathlib.Path(__file__).resolve().parents[2] / 'b43-next' / 'phy_ac.c'
# Made-up words, one for each register.
SAME = {addr: 0x0500 + n for n, addr in enumerate(make_regrst_arg.REGS)}
ARG = 'bcm43602_reg_reset_macos=' + ','.join(f'{SAME[a]:#x}' for a in make_regrst_arg.REGS) + '\n'
# Made-up 0x0176 words: 2.4 GHz at 20 MHz, and 5 GHz at 80 MHz.
R176 = (0x4120, 0x4102)
SPEC_2G20, SPEC_5G20, SPEC_5G40, SPEC_5G80 = 0x1001, 0xd024, 0xd926, 0xe02a


def init_block(words, *, order=make_regrst_arg.WRITES):
    return [f'PHY.WR addr=0x{a:04x} val=0x{words[a]:04x}' for a in order]


def chanspec(value):
    return f'OBJ.WR addr=0x00a0 val=0x{value:04x} sel=0x10000'


def step(value):
    return f'PHY.WR addr=0x0176 val=0x{value:04x}'


def write_board(tmp_path, *, ops):
    """ops is {cell index: [op]}. Index -1 gives the cells that are not in ops."""
    for i, cell in enumerate(run_grid.CELLS):
        path = pathlib.Path(run_grid.phase_file(tmp_path, cell[0], 'sta'))
        path.parent.mkdir(parents=True)
        with gzip.open(path, 'wt') as f:
            f.writelines(f'  0.0 #{n} cpu0 {op}\n' for n, op in enumerate(ops.get(i, ops[-1]), 1))
    return [str(tmp_path)]


def test_regrst_words_in_register_order(tmp_path, capsys):
    # A 0x0176 write of the other two steps is not in the block.
    board = write_board(tmp_path, ops={-1: init_block(SAME) + [step(0x0abc)] + init_block(SAME)})
    assert make_regrst_arg.main(board) == 0
    assert capsys.readouterr().out == ARG


@pytest.mark.parametrize('bad', [
    init_block(SAME | {0x02d7: 0x0abc}),
    init_block(SAME, order=make_regrst_arg.WRITES[:-2] + make_regrst_arg.WRITES[:-3:-1]),
    init_block(SAME, order=make_regrst_arg.WRITES[:-1]),
    [],
])
def test_regrst_another_word_order_or_no_block_fails_without_a_value(tmp_path, capsys, bad):
    board = write_board(tmp_path, ops={-1: init_block(SAME), 2: bad})
    assert make_regrst_arg.main(board) == 1
    got = capsys.readouterr()
    assert got.out == ''
    assert 'abc' not in got.err


def test_regrst_order_is_the_order_of_the_driver():
    text = PHY_AC.read_text()
    tables = [re.search(name + r'\[\] = \{(.*?)\};', text, re.S)[1]
              for name in ('b43_phy_ac_reg_reset_regs', 'b43_phy_ac_reg_reset_block')]
    regs, block = ([int(a, 16) for a in re.findall(r'0x[0-9a-f]{4}', t)] for t in tables)
    assert tuple(regs) == make_regrst_arg.REGS
    assert len(set(regs)) == 10
    # 0x03c4, the first 0x0176 and 0x0027 are separate steps around the block.
    assert (0x03c4, 0x0176, *block, 0x0027) == make_regrst_arg.WRITES


def r176_moves(last=R176[1]):
    """An init on channel 1, then moves over both bits. A step occurs only when its bit can change."""
    low, high = R176
    return [step(low),
            chanspec(SPEC_2G20), step(low), step(low),
            chanspec(SPEC_5G20), step(low & ~0x2 | high & 0x2),
            chanspec(SPEC_5G80), step(high),
            chanspec(SPEC_5G40),
            chanspec(SPEC_2G20), step(high & ~0x2 | low & 0x2), step(low),
            chanspec(SPEC_5G80), step(last)]


def test_r176_words_of_the_two_states(tmp_path, capsys):
    assert make_r176_arg.main(write_board(tmp_path, ops={-1: r176_moves()})) == 0
    assert capsys.readouterr().out == f'bcm43602_r176_macos={R176[0]:#x},{R176[1]:#x}\n'


@pytest.mark.parametrize('bad', [
    r176_moves(last=R176[1] ^ 0x0020),  # bit 5 does not follow the width
    r176_moves(last=R176[1] ^ 0x0002),  # bit 1 does not follow the band
    r176_moves(last=R176[1] ^ 0x0400),  # a bit outside of the two
])
def test_r176_state_that_breaks_the_rule_fails_without_a_value(tmp_path, capsys, bad):
    assert make_r176_arg.main(write_board(tmp_path, ops={-1: r176_moves(), 3: bad})) == 1
    got = capsys.readouterr()
    assert got.out == ''
    assert not re.search(r'0x4[0-9a-f]{3}', got.err)


def test_r176_without_an_80_mhz_move_fails(tmp_path, capsys):
    assert make_r176_arg.main(write_board(tmp_path, ops={-1: [chanspec(SPEC_2G20), step(R176[0])]})) == 1
    assert capsys.readouterr().out == ''


def test_r176_bits_are_the_bits_of_the_driver():
    text = PHY_AC.read_text()
    for name, want in (('BAND', make_r176_arg.BAND_BIT), ('WIDTH', make_r176_arg.WIDTH_BIT)):
        assert int(re.search(rf'#define B43_R176_{name}_BIT\s+(0x[0-9a-f]+)', text)[1], 16) == want
