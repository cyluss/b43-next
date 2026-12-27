"""Prints the bcm43602_reg_reset_macos module argument of the #176 arm.

  python3 make_regrst_arg.py BOARD_DIR

BOARD_DIR is bcm43602-rev1/macbook-pro-2015 of a b43-next-traces checkout.
In each PHY init, macOS writes 10 PHY registers in the order of WRITES, from
0x03c4 to 0x0027. The tool takes every init in the sta stage of the four
captures. The argument is one word for each register, in the order of REGS.
The order must be the same in every init, and each register must have one word
only, or the tool exits 1. The words go to stdout only, for the module load
line of the run.
"""
import argparse
import pathlib
import sys

import equiv
import run_grid

# The order of b43_phy_ac_reg_reset_regs[] in phy_ac.c.
REGS = (0x03c4, 0x0176, 0x0836, 0x0852, 0x0839, 0x0837, 0x0838, 0x02d7, 0x02d6, 0x0027)
# The macOS writes of one init. All are read-modify-writes, but 0x03c4 and 0x0027 are full writes.
WRITES = (0x03c4, 0x0176,
          0x0836, 0x0852, 0x0839, 0x0837, 0x0839, 0x0839, 0x0836, 0x0838, 0x0837, 0x0838, 0x0836,
          0x0176, 0x02d7, 0x02d7, 0x02d7, 0x02d6, 0x02d6, 0x02d6, 0x02d6, 0x0027)


def init_writes(lines):
    """[[(address, word)]] of the registers, one list for each init (0x03c4 to 0x0027)."""
    inits, inside = [], False
    for line in lines:
        m = equiv.OP.search(line) if 'PHY.WR' in line else None
        if not m or m[2] != 'PHY.WR' or not m[3] or not m[4] or int(m[3], 16) not in REGS:
            continue
        addr = int(m[3], 16)
        if addr == WRITES[0]:
            inits.append([])
            inside = True
        if inside:
            inits[-1].append((addr, int(m[4], 16)))
        if addr == WRITES[-1]:
            inside = False
    return inits


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n', maxsplit=1)[0])
    ap.add_argument('board', type=pathlib.Path)
    a = ap.parse_args(argv)
    words = {addr: set() for addr in REGS}
    for cell, *_ in run_grid.CELLS:
        inits = init_writes(equiv._lines(run_grid.phase_file(a.board, cell, 'sta')))
        if not inits or any(tuple(addr for addr, _ in init) != WRITES for init in inits):
            print(f'{cell}: the {len(WRITES)} writes are not in every init in the expected order', file=sys.stderr)
            return 1
        for init in inits:
            for addr, val in init:
                words[addr].add(val)
    varies = [f'{addr:#06x}' for addr in REGS if len(words[addr]) != 1]
    if varies:
        print(f'not one word only: {", ".join(varies)}', file=sys.stderr)
        return 1
    print('bcm43602_reg_reset_macos=' + ','.join(f'{min(words[addr]):#x}' for addr in REGS))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
