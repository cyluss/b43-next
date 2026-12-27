import gzip
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import make_ana_arg  # noqa: E402
import run_grid  # noqa: E402

CELLS_80 = [(c[0], c[3]) for c in run_grid.CELLS if c[1] > 14 and c[2] == 80]
PHY_AC = pathlib.Path(__file__).resolve().parents[2] / 'b43-next' / 'phy_ac.c'
# Made-up words, one for each write.
SAME = [0x0100 + n for n in range(len(make_ana_arg.WRITES))]
ARG = 'bcm43602_ana_reset_macos=' + ','.join(f'{w:#x}' for w in SAME) + '\n'


def writes(words):
    return list(zip(make_ana_arg.WRITES, words))


def capture(chanspec, moves):
    """One init phase, then the moves; each is [(address, word)], closed by a MAC enable."""
    ops = ['WRAP.WR off=0x0800 val=0x00000000', 'RAD.WR addr=0x0001 val=0x0001',
           'PHY.WR addr=0x17d4 val=0x2222']
    for move in moves:
        ops.append(f'OBJ.WR addr=0x00a0 val=0x{chanspec:04x} sel=0x10000')
        ops += [f'PHY.WR addr=0x{a:04x} val=0x{v:04x}' for a, v in move]
        ops.append('PHY.WR addr=0x0728 val=0x2800')
        ops.append('MAC.MCTRL val=0x00000001 mask=0x00000001')
        ops.append('PHY.WR addr=0x17d4 val=0x3333')
    return ''.join(f'  0.0 #{i} cpu0 {op}\n' for i, op in enumerate(ops, 1))


def run(tmp_path, *, moves):
    """Runs the maker; moves is {cell index: moves}, with two equal moves by default."""
    for i, (cell, chanspec) in enumerate(CELLS_80):
        path = pathlib.Path(run_grid.phase_file(tmp_path, cell, 'sta'))
        path.parent.mkdir(parents=True)
        with gzip.open(path, 'wt') as f:
            f.write(capture(chanspec, moves.get(i, [writes(SAME)] * 2)))
    return make_ana_arg.main([str(tmp_path)])


def test_words_in_write_order(tmp_path, capsys):
    assert run(tmp_path, moves={}) == 0
    assert capsys.readouterr().out == ARG


def test_one_move_with_another_word_fails_without_a_value(tmp_path, capsys):
    other = SAME[:-1] + [0x0abc]
    assert run(tmp_path, moves={1: [writes(SAME), writes(other)]}) == 1
    got = capsys.readouterr()
    assert got.out == ''
    assert 'abc' not in got.err


def test_another_order_fails(tmp_path, capsys):
    assert run(tmp_path, moves={0: [writes(SAME)[::-1]]}) == 1
    assert capsys.readouterr().out == ''


def test_move_without_the_block_fails(tmp_path, capsys):
    assert run(tmp_path, moves={0: [writes(SAME), []]}) == 1
    assert capsys.readouterr().out == ''


def test_capture_without_a_move_fails(tmp_path, capsys):
    assert run(tmp_path, moves={0: []}) == 1
    assert capsys.readouterr().out == ''


def test_write_order_is_the_table_of_the_driver():
    table = re.search(r'b43_phy_ac_ana_reset_regs\[\] = \{(.*?)\};', PHY_AC.read_text(), re.S)
    assert [int(a, 16) for a in re.findall(r'0x[0-9a-f]{4}', table[1])] == list(make_ana_arg.WRITES)
    assert len(set(make_ana_arg.WRITES)) == 13
