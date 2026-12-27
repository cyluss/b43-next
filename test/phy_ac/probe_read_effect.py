"""Finds registers with a read side effect, or a value that the chip changes itself (#227).

  python3 probe_read_effect.py --dfs-dir DIR --iface IFACE [--board DIR] [--out FILE]

The registers are those that macOS reads in the idle phase of the public
captures. Run it after association, with no traffic. It only reads. For each
register it reads pairs with no wait (R1) and pairs with a wait (R2):

- clears: the second read of an R1 pair has fewer bits of the first, and no
  new bit. A read clears the register or takes an entry.
- moves: pairs differ in another way. The chip changes the value.
- stable: all pairs are equal, and the value is not zero.
- undecided: all reads are zero, or too few pairs are valid.

Some registers are never read here: the TX status queue, because a read
takes an entry that the driver needs, and the access ports, which are not
state. The tool stops when the interface is not up. The PHY and radio access
is indirect. A pair counts only when the address register still has our
address after the read. Classes and counts are printed, no value.
"""
import argparse
import collections
import pathlib
import re
import sys
import time

import equiv
import load_arm_args

PAIR_COUNT = 50
PAIR_WAIT_S = 0.01
CLEAR_SHARE_MIN = 0.8
VALID_PAIR_MIN = 10
MMIO_MAX = 0xeff
SHM_SHARED = 1
# b43.h: B43_MMIO_XMITSTAT_0 to 3 are the TX status queue. 0x0160-0x016f is the SHM access port.
REG_REFUSED = range(0x0160, 0x0180)
SHM_SEL = re.compile(r'\bsel=0x10000\b')
VALUE = re.compile(r'\bval=0x([0-9a-f]+)')


def idle_registers(paths):
    """Sorted (space, address) of the single reads in the idle ops files. REG32 is a 32-bit register."""
    found = set()
    for path in paths:
        for line in equiv._lines(path):
            m = equiv.OP.search(line)
            if not m or not m[2].endswith('.RD') or not m[3] or not m[4]:
                continue
            kind, addr = m[2][:-3], int(m[3], 16)
            if kind == 'OBJ':
                if SHM_SEL.search(line) and addr % 2 == 0:
                    found.add(('SHM', addr))
            elif kind == 'REG':
                found.add(('REG32' if len(VALUE.search(line)[1]) == 8 else 'REG', addr))
            elif kind in ('PHY', 'RAD'):
                found.add((kind, addr))
    return sorted(r for r in found if allowed(*r))


def allowed(space, addr):
    if space == 'PHY':
        return ('PHY', addr) not in equiv.TABLE_PORT
    if space in ('REG', 'REG32'):
        return addr <= MMIO_MAX and addr not in REG_REFUSED
    return space in ('RAD', 'SHM')


class LinkDown(Exception):
    """The interface is not up, so the core may have no power."""


class Chip:
    """Reads through the debugfs files of the driver."""

    def __init__(self, dfs_dir, *, operstate):
        self.dfs, self.operstate = pathlib.Path(dfs_dir), pathlib.Path(operstate)

    def check_up(self):
        if self.operstate.read_text().strip() != 'up':
            raise LinkDown

    def _get(self, name, *, where):
        (self.dfs / name).write_text(where + '\n')
        return int((self.dfs / name).read_text(), 0)

    def read(self, space, *, addr):
        """The value, or None when the driver moved the address register during the read."""
        if not allowed(space, addr):
            raise ValueError(f'{space} {addr:#06x} is not a register that this tool reads')
        if space == 'SHM':
            return self._get('shm16read', where=f'{SHM_SHARED:#x} {addr:#06x}')
        if space == 'REG32':
            return self._get('mmio32read', where=f'{addr:#x}')
        if space == 'REG':
            return self._get('mmio16read', where=f'{addr:#x}')
        control, data = load_arm_args.ACCESS[space]
        (self.dfs / 'mmio16write').write_text(f'{control:#x} 0x0 {addr:#06x}\n')
        value = self._get('mmio16read', where=f'{data:#x}')
        return value if self._get('mmio16read', where=f'{control:#x}') == addr else None


def read_pairs(chip, *, register, wait_s, count=PAIR_COUNT, sleep=time.sleep):
    space, addr = register
    pairs = []
    for _ in range(count):
        first = chip.read(space, addr=addr)
        if wait_s:
            sleep(wait_s)
        second = chip.read(space, addr=addr)
        if first is not None and second is not None:
            pairs.append((first, second))
    return pairs


def classify(near, far):
    """Class of a register from its R1 pairs (near) and R2 pairs (far)."""
    if min(len(near), len(far)) < VALID_PAIR_MIN or not any(a or b for a, b in near + far):
        return 'undecided'
    filled = [(a, b) for a, b in near if a]
    cleared = sum(a != b and not b & ~a for a, b in filled)
    if len(filled) >= VALID_PAIR_MIN and cleared >= CLEAR_SHARE_MIN * len(filled):
        return 'clears'
    return 'moves' if any(a != b for a, b in near + far) else 'stable'


def probe(chip, *, registers, sleep=time.sleep):
    """Yields (register, class, changed R1 pairs, R1 pairs, changed R2 pairs, R2 pairs)."""
    for register in registers:
        chip.check_up()
        near = read_pairs(chip, register=register, wait_s=0, sleep=sleep)
        far = read_pairs(chip, register=register, wait_s=PAIR_WAIT_S, sleep=sleep)
        yield (register, classify(near, far), sum(a != b for a, b in near), len(near),
               sum(a != b for a, b in far), len(far))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n', maxsplit=1)[0])
    ap.add_argument('--dfs-dir', required=True)
    ap.add_argument('--iface', required=True)
    ap.add_argument('--board', default=load_arm_args.BOARD_DEFAULT, type=pathlib.Path)
    ap.add_argument('--out', type=pathlib.Path)
    a = ap.parse_args(argv)
    registers = idle_registers(str(p) for p in sorted(a.board.glob('traces/vfio-sta-*/vfio-idle-redacted-ops.txt.gz')))
    if not registers:
        print('read_effect: no idle captures', file=sys.stderr)
        return 2
    chip = Chip(a.dfs_dir, operstate=f'/sys/class/net/{a.iface}/operstate')
    rows, counts, rc = [], collections.Counter(), 0
    try:
        for (space, addr), cls, *n in probe(chip, registers=registers):
            counts[cls] += 1
            rows.append('\t'.join((space, f'{addr:#06x}', cls, *map(str, n))))
    except (LinkDown, OSError) as e:
        print(f'read_effect: stopped after {len(rows)} of {len(registers)}: {type(e).__name__}')
        rc = 1
    if a.out:
        a.out.write_text('\n'.join(('space\taddr\tclass\tnear_changed\tnear\tfar_changed\tfar', *rows)) + '\n')
    print(f'read_effect: {len(rows)} of {len(registers)} registers: '
          + ', '.join(f'{c} {counts[c]}' for c in ('clears', 'moves', 'stable', 'undecided')))
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
