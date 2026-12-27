"""Prints the bcm43602_r176_macos module argument of the #176 arm.

  python3 make_r176_arg.py BOARD_DIR

BOARD_DIR is bcm43602-rev1/macbook-pro-2015 of a b43-next-traces checkout.
macOS changes two bits of PHY 0x0176 after the PHY init: one follows the band
(BAND_BIT), and one follows the width (WIDTH_BIT: 20 MHz, or 40 and 80 MHz).
The argument is the word on 2.4 GHz at 20 MHz, then the word on 5 GHz at
80 MHz. The tool takes the last word before the next channel move, for every
move in the sta stage of the four captures. Each of these words must follow
the rule above, or the tool exits 1. The words go to stdout only, for the
module load line of the run.
"""
import argparse
import pathlib
import sys

import equiv
import grid
import run_grid

# B43_R176_BAND_BIT and B43_R176_WIDTH_BIT in phy_ac.c.
BAND_BIT, WIDTH_BIT = 0x0002, 0x0020
CHANSPEC_BAND, CHANSPEC_5GHZ = 0xc000, 0xc000
CHANSPEC_WIDTH, WIDTHS = 0x3800, {0x1000: 20, 0x1800: 40, 0x2000: 80}


def move_words(lines):
    """Yields (5 GHz, width, word): the state of 0x0176 at the end of each channel move."""
    spec = word = None
    for line in lines:
        if 'PHY.WR' in line:
            m = equiv.OP.search(line)
            if m and m[2] == 'PHY.WR' and m[3] and m[4] and int(m[3], 16) == 0x0176:
                word = int(m[4], 16)
            continue
        c = grid.CHANSPEC.search(line) if 'OBJ.WR' in line else None
        if not c:
            continue
        if spec is not None and word is not None:
            yield (*spec, word)
        val = int(c[1], 16)
        spec = (val & CHANSPEC_BAND == CHANSPEC_5GHZ, WIDTHS.get(val & CHANSPEC_WIDTH))
    if spec is not None and word is not None:
        yield (*spec, word)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n', maxsplit=1)[0])
    ap.add_argument('board', type=pathlib.Path)
    a = ap.parse_args(argv)
    states = {state for cell, *_ in run_grid.CELLS
              for state in move_words(equiv._lines(run_grid.phase_file(a.board, cell, 'sta')))}
    low = {word for band5, width, word in states if not band5 and width == 20}
    high = {word for band5, width, word in states if band5 and width == 80}
    if len(low) != 1 or len(high) != 1:
        print('not one 0x0176 word on 2.4 GHz at 20 MHz and one on 5 GHz at 80 MHz', file=sys.stderr)
        return 1
    (low,), (high,) = low, high
    for band5, width, word in states:
        want = low & ~(BAND_BIT | WIDTH_BIT)
        want |= (high if band5 else low) & BAND_BIT
        want |= (low if width == 20 else high) & WIDTH_BIT
        if width is None or word != want:
            print(f'0x0176 does not follow the band and the width at {"5" if band5 else "2.4"} GHz, '
                  f'{width} MHz', file=sys.stderr)
            return 1
    print(f'bcm43602_r176_macos={low:#x},{high:#x}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
