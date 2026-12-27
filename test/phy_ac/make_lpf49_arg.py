"""Prints the bcm43602_lpf49_macos module argument of the #143 arm B.

  python3 make_lpf49_arg.py BOARD_DIR

BOARD_DIR is bcm43602-rev1/macbook-pro-2015 of a b43-next-traces checkout.
In the sta stage of every 5 GHz 80 MHz capture, the tool takes the last value
written to radio 0x0049, 0x0249 and 0x0449 (core 0, 1 and 2). The argument is
bit 16 (enable) and the whole word in bits 15:0. The word must be the same on
all three cores in every 80 MHz capture, or the tool exits 1. The value goes
to stdout only, for the module load line of the run.
"""
import argparse
import pathlib
import sys

import equiv
import run_grid

RADIO_ADDRS = (0x0049, 0x0249, 0x0449)
ENABLE = 0x10000


def last_writes(lines):
    """{address: last value} of the radio 0x?49 writes."""
    last = {}
    for line in lines:
        m = equiv.OP.search(line)
        if not m or m[2] != 'RAD.WR' or not m[3] or not m[4]:
            continue
        addr = int(m[3], 16)
        if addr in RADIO_ADDRS:
            last[addr] = int(m[4], 16)
    return last


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n', maxsplit=1)[0])
    ap.add_argument('board', type=pathlib.Path)
    a = ap.parse_args(argv)
    words = set()
    for cell, channel, width, _chanspec in run_grid.CELLS:
        if channel <= 14 or width != 80:
            continue
        last = last_writes(equiv._lines(run_grid.phase_file(a.board, cell, 'sta')))
        if set(last) != set(RADIO_ADDRS):
            print(f'{cell}: radio 0x?49 not written on all three cores', file=sys.stderr)
            return 1
        words |= set(last.values())
    if len(words) != 1:
        print('radio 0x?49 not the same on every core in every 80 MHz capture', file=sys.stderr)
        return 1
    (word,) = words
    print(f'bcm43602_lpf49_macos={ENABLE | word:#x}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
