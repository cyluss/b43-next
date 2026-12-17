"""Equivalence of our PHY/radio state against the macOS capture grid (#128).

  python3 grid.py init PORT_TRACE OPS [OPS ...]
  python3 grid.py move PORT_TRACE CHANSPEC OPS [OPS ...]

OPS are decoded phase files of the captures (.gz or text). Two stages:

- init: a phase is a core reset release, followed by PHY and radio ops, up to
  the next reset or MAC enable. The macOS driver does it on 2.4 GHz channel 1.
  The short reset at the start of a boot writes no table and does not count.
- move: the state from the last init phase up to the first MAC enable after
  the driver writes CHANSPEC to SHM 0x00a0. A reset, the next chanspec write
  or the end of the file also ends it.

Only registers and table cells with the same last value in every phase (or
move) count. The classes are those of equiv.py. stdout has counts only.
"""
import argparse
import collections
import re

import equiv

CHANSPEC = re.compile(r'\bOBJ\.WR addr=0x00a0 val=0x([0-9a-f]+) sel=0x10000')
NUMBER = re.compile(r'#(\d+)\s')


def events(lines):
    """Yields (op number, kind, value) with kind reset-on, reset-off, mac-on, radio or chanspec."""
    for line in lines:
        n = NUMBER.search(line)
        m = equiv.OP.search(line)
        if not n or not m:
            continue
        num, cls = int(n[1]), m[2]
        val = int(m[4], 16) if m[4] else None
        if cls == 'WRAP.WR' and m[3] and int(m[3], 16) == equiv.RESETCTRL and val is not None:
            yield num, 'reset-on' if val & 1 else 'reset-off', None
        elif cls == 'MAC.MCTRL' and val is not None and val & 1:
            yield num, 'mac-on', None
        elif cls.startswith('RAD.'):
            yield num, 'radio', None
        else:
            c = CHANSPEC.search(line)
            if c:
                yield num, 'chanspec', int(c[1], 16)


def find_ranges(lines, chanspec=None):
    """Op ranges of the init phases, or of the moves to chanspec."""
    inits, moves = [], []
    start, radio, last_init, target = None, False, None, False
    num = 0
    for num, kind, val in events(lines):
        ends = kind in ('reset-on', 'reset-off', 'mac-on')
        if ends and start is not None:
            if radio:
                inits.append((start, num - 1))
                last_init = start
            start = None
        if target and (ends or kind == 'chanspec'):
            moves.append((target, num - 1))
            target = False
        if kind == 'reset-off':
            start, radio = num, False
        elif kind == 'radio':
            radio = True
        elif kind == 'chanspec' and val == chanspec:
            begin = start if start is not None and radio else last_init
            if begin is not None:
                target = begin
    if target:
        moves.append((target, num))
    return inits if chanspec is None else moves


def merged(model):
    """State over all reset epochs of one range: later epochs win."""
    regs, cells = {}, {}
    for e in model.epochs:
        regs.update(e.reg)
        cells.update(e.tbl)
    return regs, cells


def with_tables(states):
    return [s for s in states if s[1]]


def invariant(maps):
    keys = set(maps[0]).intersection(*maps[1:])
    return {k: maps[0][k] for k in keys if len({m[k] for m in maps}) == 1}


def compare(states, port):
    """states and port are (registers, cells) pairs. Returns the counts."""
    full = [{k: v for k, (v, kn) in regs.items() if kn == equiv.FULL} for regs, _ in states]
    inv, cinv = invariant(full), invariant([c for _, c in states])
    by_reg = {k: equiv.classify(port[0].get(k), v) for k, v in inv.items()}
    regs = collections.Counter(by_reg.values())
    cells = collections.Counter(
        'missing' if c not in port[1] else ('equal' if port[1][c] == v else 'different')
        for c, v in cinv.items())
    return {'samples': len(states), 'every': len(set(full[0]).intersection(*full[1:])),
            'invariant': len(inv), 'regs': regs, 'by_reg': by_reg, 'cells_invariant': len(cinv), 'cells': cells,
            'tables': collections.Counter(c[0] for c, v in cinv.items() if port[1].get(c, v) != v)}


def score(port_trace, ops, chanspec=None):
    """compare() of one port trace with the phases or moves of the ops files."""
    states = []
    for path in ops:
        lines = list(equiv._lines(path))
        ranges = find_ranges(lines, chanspec)
        if ranges:
            states += with_tables([merged(m) for m in equiv.replay(lines, ranges)])
    return compare(states, merged(equiv.replay(port_trace))) if states else None


def scope(stages, cls, groups):
    """Where a register has class cls. stages is {stage: class} with the stages
    that can be compared. groups is {name: stage set}, widest first."""
    bad = {s for s, c in stages.items() if c == cls}
    if not bad:
        return None
    if len(stages) > 1 and bad == set(stages):
        return 'every stage'
    for name, members in groups.items():
        if len(bad) > 1 and bad == members & set(stages):
            return name
    return 'one stage' if len(bad) == 1 else 'other'


def report(stage, result):
    print(f"{stage}: samples {result['samples']}, registers in every sample {result['every']}, "
          f"invariant {result['invariant']}")
    print('  registers: ' + ', '.join(f"{n} {result['regs'][n]}" for n in equiv.REG_CLASSES))
    print(f"  table cells invariant {result['cells_invariant']}: "
          + ', '.join(f"{n} {result['cells'][n]}" for n in equiv.CELL_CLASSES))
    print('  different cells by table: ' + ', '.join(f'{t:#x} {n}' for t, n in sorted(result['tables'].items())))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n', maxsplit=1)[0])
    sub = ap.add_subparsers(dest='stage', required=True)
    for name in ('init', 'move'):
        p = sub.add_parser(name)
        p.add_argument('port_trace')
        if name == 'move':
            p.add_argument('chanspec', type=lambda s: int(s, 16))
        p.add_argument('ops', nargs='+')
    a = ap.parse_args(argv)
    result = score(a.port_trace, a.ops, getattr(a, 'chanspec', None))
    if result is None:
        print(f"{a.stage}: samples 0")
        return 1
    report(a.stage, result)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
