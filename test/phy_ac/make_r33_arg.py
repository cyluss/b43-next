"""Prints the bcm43602_r33_macos module argument of the #144 arm B.

  python3 make_r33_arg.py BOARD_DIR

BOARD_DIR is bcm43602-rev1/macbook-pro-2015 of a b43-next-traces checkout.
In the sta stage of every 5 GHz 80 MHz capture, the tool takes the last value read
or written of radio 0x0033, 0x0233 and 0x0433 (core 0, 1 and 2). The argument
is bit 16 (enable) and the fields [15:12], [8], [7:4] and [0] of that value,
in register position. The fields must be the same on all three cores in
every 5 GHz capture, or the tool exits 1. The value goes to stdout only, for
the module load line of the run.
"""
import argparse
import pathlib
import sys

import equiv
import run_grid

RADIO_ADDRS = (0x0033, 0x0233, 0x0433)
FIELD_MASK = 0xf1f1
ENABLE = 0x10000


def last_values(lines):
    """{address: last value} of the radio 0x?33 reads and writes."""
    last = {}
    for line in lines:
        m = equiv.OP.search(line)
        if not m or not m[2] or not m[3] or not m[4]:
            continue
        if m[2] not in ('RAD.RD', 'RAD.WR'):
            continue
        addr = int(m[3], 16)
        if addr in RADIO_ADDRS:
            last[addr] = int(m[4], 16)
    return last


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n', maxsplit=1)[0])
    ap.add_argument('board', type=pathlib.Path)
    a = ap.parse_args(argv)
    fields = set()
    cells = 0
    for cell, channel, width, _chanspec in run_grid.CELLS:
        # 80 MHz only: the 40 MHz capture ends with another [7:4] state.
        if channel <= 14 or width != 80:
            continue
        last = last_values(equiv._lines(run_grid.phase_file(a.board, cell, 'sta')))
        if set(last) != set(RADIO_ADDRS):
            print(f'{cell}: radio 0x?33 not accessed on all three cores', file=sys.stderr)
            return 1
        per_core = {v & FIELD_MASK for v in last.values()}
        if len(per_core) != 1:
            print(f'{cell}: fields differ between the cores', file=sys.stderr)
            return 1
        fields |= per_core
        cells += 1
    if not cells:
        print('no 5 GHz capture found', file=sys.stderr)
        return 1
    if len(fields) != 1:
        print('fields not the same in every 5 GHz capture', file=sys.stderr)
        return 1
    (field,) = fields
    print(f'bcm43602_r33_macos={ENABLE | field:#x}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
