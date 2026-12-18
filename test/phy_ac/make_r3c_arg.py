"""Prints the bcm43602_radio_init_3c module argument of the #178 arm.

  python3 make_r3c_arg.py BOARD_DIR

BOARD_DIR is bcm43602-rev1/macbook-pro-2015 of a b43-next-traces checkout.
The argument only enables the arm, so it holds no captured word. The tool
checks the rule of the arm first: in the sta stage of the four captures, each
write of radio 0x003c, 0x023c and 0x043c has BIT set, and each of the three
has a write. If not, the tool exits 1 and prints no argument.
"""
import argparse
import pathlib
import sys

import equiv
import run_grid

RADIO_ADDRS = (0x003c, 0x023c, 0x043c)
BIT = 0x0002


def writes(lines):
    """Yields (address, value) of the radio 0x?3c writes."""
    for line in lines:
        m = equiv.OP.search(line)
        if m and m[2] == 'RAD.WR' and m[3] and m[4] and int(m[3], 16) in RADIO_ADDRS:
            yield int(m[3], 16), int(m[4], 16)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n', maxsplit=1)[0])
    ap.add_argument('board', type=pathlib.Path)
    a = ap.parse_args(argv)
    for cell, *_ in run_grid.CELLS:
        ops = list(writes(equiv._lines(run_grid.phase_file(a.board, cell, 'sta'))))
        if {addr for addr, _ in ops} != set(RADIO_ADDRS):
            print(f'{cell}: radio 0x?3c not written on all three cores', file=sys.stderr)
            return 1
        if not all(value & BIT for _, value in ops):
            print(f'{cell}: a radio 0x?3c write without bit 1', file=sys.stderr)
            return 1
    print('bcm43602_radio_init_3c=1')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
