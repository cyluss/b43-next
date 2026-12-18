"""Prints the bcm43602_ana_reset_macos module argument of the #175 arm.

  python3 make_ana_arg.py BOARD_DIR

BOARD_DIR is bcm43602-rev1/macbook-pro-2015 of a b43-next-traces checkout.
In the sta stage of every 5 GHz 80 MHz capture, the tool takes each channel
move: from the chanspec write to the end of the move as in grid.py (the first
MAC enable). In each move macOS writes 13 PHY registers with 18 full writes,
in the order of WRITES. The argument is the 18 words in this order. The order
and the words must be the same in every move of every 80 MHz capture, or the
tool exits 1. The words go to stdout only, for the module load line of the
run.
"""
import argparse
import pathlib
import sys

import equiv
import grid
import run_grid

# The write order of b43_phy_ac_ana_reset_regs[] in phy_ac.c.
WRITES = (0x17dc, 0x17d4, 0x0c10, 0x0141, 0x0c11, 0x17d3, 0x16d5, 0x1c11, 0x015e,
          0x17dc, 0x17d0, 0x17d2, 0x17d1, 0x17d5, 0x17dc, 0x17d2, 0x17d4, 0x0c10)


def move_writes(lines, chanspec):
    """[[(address, word)]] of the block's registers, one list for each move to chanspec."""
    starts = [n for n, kind, val in grid.events(lines) if kind == 'chanspec' and val == chanspec]
    writes = []
    for line in lines:
        m, n = equiv.OP.search(line), grid.NUMBER.search(line)
        if m and n and m[2] == 'PHY.WR' and m[3] and m[4] and int(m[3], 16) in WRITES:
            writes.append((int(n[1]), int(m[3], 16), int(m[4], 16)))
    moves = []
    for _, end in grid.find_ranges(lines, chanspec):
        start = max(n for n in starts if n <= end)
        moves.append([(addr, val) for n, addr, val in writes if start <= n <= end])
    return moves


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n', maxsplit=1)[0])
    ap.add_argument('board', type=pathlib.Path)
    a = ap.parse_args(argv)
    blocks = set()
    for cell, channel, width, chanspec in run_grid.CELLS:
        if channel <= 14 or width != 80:
            continue
        moves = move_writes(list(equiv._lines(run_grid.phase_file(a.board, cell, 'sta'))), chanspec)
        if not moves or any(tuple(addr for addr, _ in move) != WRITES for move in moves):
            print(f'{cell}: the 18 writes are not in every move in the expected order', file=sys.stderr)
            return 1
        blocks |= {tuple(val for _, val in move) for move in moves}
    if len(blocks) != 1:
        print('the 18 words are not the same in every 80 MHz capture and move', file=sys.stderr)
        return 1
    (words,) = blocks
    print('bcm43602_ana_reset_macos=' + ','.join(f'{w:#x}' for w in words))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
