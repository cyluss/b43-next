"""Prints the bcm43602_tpc80_macos module argument of the #142 arm B.

  python3 make_tpc80_arg.py BOARD_DIR

BOARD_DIR is bcm43602-rev1/macbook-pro-2015 of a b43-next-traces checkout.
The argument packs the last macOS write of PHY 0x0071 bits 7:0 (bits 7:0)
and of PHY 0x1641 bits 7:0 (bits 15:8) in the 80 MHz move stages. Each
field must have one value in every move of both 80 MHz captures, and PHY
0x1641 bits 15:8 must equal the driver's, or the tool exits 1.
The value goes to stdout only, for the module load line of the run.
"""
import argparse
import pathlib
import sys

import equiv
import grid
import run_grid

DRIVER_1641_HIGH = 0x7f


def last_writes(lines, ranges):
    """One {address: value} of the last PHY write per range (op numbers, inclusive)."""
    lasts = [{} for _ in ranges]
    for line in lines:
        n = grid.NUMBER.search(line)
        m = n and equiv.OP.search(line)
        if not m or m[2] not in ('PHY.WR', 'PHY.WRW') or not m[3] or not m[4]:
            continue
        num = int(n[1])
        for last, (start, end) in zip(lasts, ranges):
            if start <= num <= end:
                last[int(m[3], 16)] = int(m[4], 16)
    return lasts


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n', maxsplit=1)[0])
    ap.add_argument('board', type=pathlib.Path)
    a = ap.parse_args(argv)
    seen = {0x0071: set(), 0x1641: set()}
    for cell, _channel, width, chanspec in run_grid.CELLS:
        if width != 80:
            continue
        lines = list(equiv._lines(run_grid.phase_file(a.board, cell, 'sta')))
        for last in last_writes(lines, grid.find_ranges(lines, chanspec)):
            for addr, values in seen.items():
                if addr in last:
                    values.add(last[addr])
    if any(len(v) != 1 for v in seen.values()):
        print('fields not invariant in the 80 MHz moves', file=sys.stderr)
        return 1
    (target,), (gain,) = seen[0x0071], seen[0x1641]
    if gain >> 8 != DRIVER_1641_HIGH:
        print('PHY 0x1641 bits 15:8 differ from the driver', file=sys.stderr)
        return 1
    print(f'bcm43602_tpc80_macos={(gain & 0xff) << 8 | (target & 0xff):#06x}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
