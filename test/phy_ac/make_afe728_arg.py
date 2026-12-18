"""Prints the bcm43602_afe728_macos module argument of the #143 arm C.

  python3 make_afe728_arg.py BOARD_DIR

BOARD_DIR is bcm43602-rev1/macbook-pro-2015 of a b43-next-traces checkout.
In the sta stage of every 5 GHz 80 MHz capture, the tool takes each channel
move: from the chanspec write to the end of the move as in grid.py (the first
MAC enable). It takes the last write of PHY 0x0728, 0x0928 and 0x0b28 in the
move. The argument is bit 16 (enable) and bits 13:11 of that value, in
register position. The field must be the same on all three cores in every
move of every 80 MHz capture, or the tool exits 1. The value goes to stdout
only, for the module load line of the run.
"""
import argparse
import pathlib
import sys

import equiv
import grid
import run_grid

PHY_ADDRS = (0x0728, 0x0928, 0x0b28)
FIELD_MASK = 0x3800
ENABLE = 0x10000


def move_fields(lines, chanspec):
    """[{address: field after its last write}] with one entry for each move to chanspec."""
    starts = [n for n, kind, val in grid.events(lines) if kind == 'chanspec' and val == chanspec]
    writes = []
    for line in lines:
        m, n = equiv.OP.search(line), grid.NUMBER.search(line)
        if not m or not n or m[2] != 'PHY.WR' or not m[3] or not m[4]:
            continue
        if int(m[3], 16) in PHY_ADDRS:
            writes.append((int(n[1]), int(m[3], 16), int(m[4], 16) & FIELD_MASK))
    moves = []
    for _, end in grid.find_ranges(lines, chanspec):
        start = max(n for n in starts if n <= end)
        moves.append({addr: val for n, addr, val in writes if start <= n <= end})
    return moves


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n', maxsplit=1)[0])
    ap.add_argument('board', type=pathlib.Path)
    a = ap.parse_args(argv)
    fields = set()
    for cell, channel, width, chanspec in run_grid.CELLS:
        if channel <= 14 or width != 80:
            continue
        moves = move_fields(list(equiv._lines(run_grid.phase_file(a.board, cell, 'sta'))), chanspec)
        if not moves or any(set(move) != set(PHY_ADDRS) for move in moves):
            print(f'{cell}: PHY 0x?728 not written on all three cores in every move', file=sys.stderr)
            return 1
        fields |= {val for move in moves for val in move.values()}
    if len(fields) != 1:
        print('PHY 0x?728 bits 13:11 not the same in every 80 MHz capture and move', file=sys.stderr)
        return 1
    (field,) = fields
    print(f'bcm43602_afe728_macos={ENABLE | field:#x}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
