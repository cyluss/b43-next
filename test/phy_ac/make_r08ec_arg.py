"""Prints the bcm43602_r08ec_macos module argument of the #148 arm B.

  python3 make_r08ec_arg.py BOARD_DIR

BOARD_DIR is bcm43602-rev1/macbook-pro-2015 of a b43-next-traces checkout.
In the sta stage of every 5 GHz capture, each chanspec tail ends with the
PHY 0x00f5 write and then two radio 0x08ec read-modify-writes: the first
sets bits 6:4, the second clears bit 0. The argument is bit 3 (enable) and
bits 6:4 of the first one in bits 2:0. The capture records each
read-modify-write as a read and a write. The field must have one value in
every 5 GHz tail, the first write must change bits 6:4 only, and the second
write must change bit 0 only and leave it clear, or the tool
exits 1. The value goes to stdout only, for the module load line of the run.
"""
import argparse
import pathlib
import sys

import equiv
import run_grid

RADIO_ADDR = 0x08ec
TAIL_LAST_PHY = 0x00f5
FIELD_MASK = 0x0070
BIT0 = 0x0001
ENABLE = 0x8


TAIL_KINDS = ('RAD.RD', 'RAD.WR', 'RAD.RD', 'RAD.WR')


def tail_pairs(lines):
    """[((read, write), (read, write))] of radio 0x08ec right after each PHY 0x00f5 write.

    The capture records each read-modify-write as RAD.RD then RAD.WR.
    """
    pairs = []
    pending = None
    for line in lines:
        m = equiv.OP.search(line)
        if not m or not m[2] or not m[3]:
            continue
        kind, addr = m[2], int(m[3], 16)
        if kind in ('PHY.WR', 'PHY.WRW') and addr == TAIL_LAST_PHY:
            pending = []
            continue
        if pending is None:
            continue
        if kind != TAIL_KINDS[len(pending)] or addr != RADIO_ADDR or not m[4]:
            pending = None
            continue
        pending.append(int(m[4], 16))
        if len(pending) == len(TAIL_KINDS):
            pairs.append(((pending[0], pending[1]), (pending[2], pending[3])))
            pending = None
    return pairs


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n', maxsplit=1)[0])
    ap.add_argument('board', type=pathlib.Path)
    a = ap.parse_args(argv)
    fields = set()
    tails = 0
    for cell, channel, _width, _chanspec in run_grid.CELLS:
        if channel <= 14:
            continue
        lines = list(equiv._lines(run_grid.phase_file(a.board, cell, 'sta')))
        for (r1, w1), (r2, w2) in tail_pairs(lines):
            tails += 1
            if (r1 ^ w1) & ~FIELD_MASK or (r2 ^ w2) & ~BIT0 or w2 & BIT0:
                print(f'{cell}: tail pair changes bits outside 6:4 and 0', file=sys.stderr)
                return 1
            fields.add((w1 & FIELD_MASK) >> 4)
    if not tails:
        print('no 5 GHz tail pair found', file=sys.stderr)
        return 1
    if len(fields) != 1:
        print('field bits 6:4 not invariant in the 5 GHz tails', file=sys.stderr)
        return 1
    (field,) = fields
    print(f'bcm43602_r08ec_macos={ENABLE | field:#x}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
