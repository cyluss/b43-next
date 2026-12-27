"""Prints the bcm43602_chan_setup_macos module argument of the #177 arm.

  python3 make_chset_arg.py BOARD_DIR [--groups N]

BOARD_DIR is bcm43602-rev1/macbook-pro-2015 of a b43-next-traces checkout.
The argument is the group bits N (1: PHY 0x1749, 2: 0x0363 and 0x16db,
4: 0x0d32, default 7 for all), then the eight words in the order of WORDS.
The tool takes them from the sta stage of the four captures:

- 0x1749 has one word in the mode init (right after 0x1750) and one after the
  AFE bank goes off (right after 0x0416).
- 0x0363 follows the band, in the bits of BAND_MASK only.
- 0x16db has one word.
- 0x0d32 follows the width.

macOS writes 0x0363 and 0x0d32 only in the init and when the band or the
width changes. So the tool takes the state at the end of each channel move.
When a write or a state breaks these rules, the tool exits 1. The words go to
stdout only, for the module load line of the run.
"""
import argparse
import collections
import pathlib
import sys

import equiv
import grid
import run_grid

# enum b43_phy_ac_chset_word in phy_ac.c, after the group bits.
WORDS = ('1749_ON', '1749_OFF', '0363_2G', '0363_5G', '16DB', '0D32_20', '0D32_40', '0D32_80')
# B43_CHSET_0363_MASK in phy_ac.c.
BAND_MASK = 0x0087
# PHY register written right before 0x1749.
PLACES = {0x1750: '1749_ON', 0x0416: '1749_OFF'}
CHANSPEC_BAND, CHANSPEC_5GHZ = 0xc000, 0xc000
CHANSPEC_WIDTH, WIDTHS = 0x3800, {0x1000: 20, 0x1800: 40, 0x2000: 80}


def words_seen(lines):
    """Yields (name of WORDS or None, word) for each 0x1749 and 0x16db write and each end of a channel move."""
    spec, state, before = None, {}, None

    def end_of_move():
        if spec is None:
            return
        for addr, name in ((0x0363, f'0363_{"5G" if spec & CHANSPEC_BAND == CHANSPEC_5GHZ else "2G"}'),
                           (0x0d32, f'0D32_{WIDTHS.get(spec & CHANSPEC_WIDTH)}')):
            if addr in state:
                yield name if name in WORDS else None, state[addr]

    for line in lines:
        if 'PHY.WR' in line:
            m = equiv.OP.search(line)
            if not m or m[2] != 'PHY.WR' or not m[3] or not m[4]:
                continue
            addr, word = int(m[3], 16), int(m[4], 16)
            if addr == 0x1749:
                yield PLACES.get(before), word
            elif addr == 0x16db:
                yield '16DB', word
            state[addr] = word
            before = addr
        elif 'OBJ.WR' in line and (c := grid.CHANSPEC.search(line)):
            yield from end_of_move()
            spec = int(c[1], 16)
    yield from end_of_move()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n', maxsplit=1)[0])
    ap.add_argument('board', type=pathlib.Path)
    ap.add_argument('--groups', type=int, choices=range(1, 8), default=7)
    a = ap.parse_args(argv)
    words = collections.defaultdict(set)
    for cell, *_ in run_grid.CELLS:
        for name, word in words_seen(equiv._lines(run_grid.phase_file(a.board, cell, 'sta'))):
            words[name].add(word)
    if None in words:
        print('a 0x1749 write at an unknown place, or an unknown channel width', file=sys.stderr)
        return 1
    varies = [name for name in WORDS if len(words[name]) != 1]
    if varies:
        print(f'not one word only: {", ".join(varies)}', file=sys.stderr)
        return 1
    got = {name: min(words[name]) for name in WORDS}
    if (got['0363_2G'] ^ got['0363_5G']) & ~BAND_MASK:
        print(f'0x0363 changes a bit outside of {BAND_MASK:#06x} with the band', file=sys.stderr)
        return 1
    print('bcm43602_chan_setup_macos=' + ','.join(f'{w:#x}' for w in (a.groups, *got.values())))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
