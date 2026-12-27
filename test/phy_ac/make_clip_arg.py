"""Prints the bcm43602_clip_macos module argument of the #145 arm B.

  python3 make_clip_arg.py BOARD_DIR

BOARD_DIR is bcm43602-rev1/macbook-pro-2015 of a b43-next-traces checkout.
In the sta stage of every 5 GHz 80 MHz capture, the tool takes the last full
value read or written of PHY 0x02f7 and 0x02f3. The argument is bit 8
(enable) and bits 4 and 3 of that value, in register position. Bits 4 and 3
must be the same for both registers in every 80 MHz capture, or the tool
exits 1. The value goes to stdout only, for the module load line of the run.
"""
import argparse
import pathlib
import sys

import equiv
import run_grid

PHY_ADDRS = (0x02f7, 0x02f3)
BITS_MASK = 0x0018
ENABLE = 0x0100


def last_values(lines):
    """{address: last value} of the full PHY 0x02f7 and 0x02f3 reads and writes."""
    last = {}
    for line in lines:
        m = equiv.OP.search(line)
        if not m or not m[2] or not m[3] or not m[4]:
            continue
        if m[2] not in ('PHY.RD', 'PHY.WR'):
            continue
        addr = int(m[3], 16)
        if addr in PHY_ADDRS:
            last[addr] = int(m[4], 16)
    return last


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n', maxsplit=1)[0])
    ap.add_argument('board', type=pathlib.Path)
    a = ap.parse_args(argv)
    bits = set()
    cells = 0
    for cell, channel, width, _chanspec in run_grid.CELLS:
        if channel <= 14 or width != 80:
            continue
        last = last_values(equiv._lines(run_grid.phase_file(a.board, cell, 'sta')))
        if set(last) != set(PHY_ADDRS):
            print(f'{cell}: PHY 0x02f7 or 0x02f3 not accessed', file=sys.stderr)
            return 1
        bits |= {v & BITS_MASK for v in last.values()}
        cells += 1
    if not cells:
        print('no 5 GHz 80 MHz capture found', file=sys.stderr)
        return 1
    if len(bits) != 1:
        print('bits 4:3 not the same for both registers in every 80 MHz capture',
              file=sys.stderr)
        return 1
    (field,) = bits
    print(f'bcm43602_clip_macos={ENABLE | field:#x}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
