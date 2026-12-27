"""Reads registers of the BCM43602 on the chip and compares them, without a value in the output.

  python3 load_arm_args.py --dfs-dir DIR

DIR holds the debugfs files of the driver (/sys/kernel/debug/b43_next/phyN).
It prints "chip_clear <name>: pass" for PHY 0x0460 and 0x0410 when no bit of
the register is set, or "fail" when a bit is set (#146).
It prints "chip_word <name>: equal" or "different" for PHY 0x0026 (#207) and
0x0020 (#209), against the word that the driver writes.
These lines do not change the exit code. The exit code is 1 only when the
debugfs files are absent.
The access is indirect as in the driver, so read when the link is idle.
"""
import argparse
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
BOARD_DEFAULT = '/home/kang/repos/b43-next-traces/bcm43602-rev1/macbook-pro-2015'
# Registers of which no bit is expected to be set on the chip (#146, #147).
CLEAR_REGISTERS = (('phy_0460', 'PHY', 0x0460), ('phy_0410', 'PHY', 0x0410))
# (name, kind, address, word that phy_ac_rev18.c writes).
WORD_REGISTERS = (('phy_0026', 'PHY', 0x0026, 0x0092), ('phy_0020', 'PHY', 0x0020, 0x0012))
# MMIO (address, data) register pairs of b43.h.
ACCESS = {'PHY': (0x3fc, 0x3fe), 'RAD': (0x3d8, 0x3da)}


def clear_lines(*, read):
    """One line per CLEAR_REGISTERS entry."""
    lines = []
    for name, kind, addr in CLEAR_REGISTERS:
        try:
            result = 'fail' if read(kind, addr) & 0xffff else 'pass'
        except (OSError, ValueError):
            result = 'note (no read)'
        lines.append(f'chip_clear {name}: {result}')
    return lines


def word_lines(*, read):
    """One line per WORD_REGISTERS entry: does the chip have the word of the driver."""
    lines = []
    for name, kind, addr, word in WORD_REGISTERS:
        try:
            result = 'equal' if read(kind, addr) & 0xffff == word else 'different'
        except (OSError, ValueError):
            result = 'note (no read)'
        lines.append(f'chip_word {name}: {result}')
    return lines


def chip_reader(dfs_dir):
    """read(kind, address) through the mmio16write and mmio16read files of the driver."""
    dfs = pathlib.Path(dfs_dir)

    def read(kind, addr):
        control, data = ACCESS[kind]
        (dfs / 'mmio16write').write_text(f'{control:#x} 0x0 {addr:#06x}\n')
        (dfs / 'mmio16read').write_text(f'{data:#x}\n')
        return int((dfs / 'mmio16read').read_text(), 0)
    return read


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n', maxsplit=1)[0])
    ap.add_argument('--dfs-dir', required=True)
    a = ap.parse_args(argv)
    if not (pathlib.Path(a.dfs_dir) / 'mmio16write').exists():
        print('no debugfs files (build with B43_NEXT_DEBUG=y)', file=sys.stderr)
        return 1
    read = chip_reader(a.dfs_dir)
    print('\n'.join(clear_lines(read=read) + word_lines(read=read)))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
