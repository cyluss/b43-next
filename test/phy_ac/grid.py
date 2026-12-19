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

With the full port trace, a missing register or cell also gets a late class
(#193): its last value between our first MAC enable and the interface down.

A value is time-dependent when two samples of one stage differ (#220), for
example a calibration result. report_stable() leaves it out of every stage.

Each register and cell outside the count gets a reason from NOT_COUNTED (#243),
and each op family a line in NOT_COMPARED. One without a reason stops the run.
"""
import argparse
import collections
import re

import equiv

CHANSPEC = re.compile(r'\bOBJ\.WR addr=0x00a0 val=0x([0-9a-f]+) sel=0x10000')
NUMBER = re.compile(r'#(\d+)\s')
# ac_trace begins its interface down with this clear (emit_core_stop in ../unit/main.c).
DOWN = re.compile(r'\bMAC\.MCTRL val=0x00000000 mask=0x00100000\b')
MAC_ENABLE = re.compile(r'\bMAC\.MCTRL\b.*\bval=0x([0-9a-f]+)')
# Why a register or table cell of a stage is not in the match rate (#243).
NOT_COUNTED = {
    'fork-only': 'the fork writes it, macOS does not write it in this stage',
    'not-in-every-sample': 'macOS writes it in some samples only',
    'macos-some-bits': 'macOS writes only some of its bits, so the other bits are not known',
    'value-varies': 'macOS writes different values in the samples',
}
# Op families that are in a trace and not in the match rate. PHY and RAD writes are the rate.
NOT_COMPARED = {
    'read': 'results of PHY and radio reads',
    'TBL': 'header line of a table access, the cells come from the PHY writes',
    'WRAP': 'core reset and clock control, used only to find the stages',
    'MAC': 'MAC control and host flags, used only to find the stages',
    'OBJ': 'shared memory and other MAC memory, used only to find the channel',
    'REG': 'other MAC core registers, also DMA and interrupts',
    'TPL': 'template memory of the MAC',
    'ADDRM': 'address match memory of the MAC',
    'AMT': 'address match table of the MAC',
    'GPIO': 'GPIO registers of the chipcommon core',
    'CC': 'other chipcommon registers, also clock, power and SROM reads',
    'CORE': 'registers of other cores',
    'PCIE': 'registers of the PCIe core',
    'PCICFG': 'PCI configuration space',
    'SROM': 'reads of the board data',
    'EROM': 'reads of the core list of the chip',
}
LATE_CLASSES = ('late-equal', 'late-equal-written-bits', 'late-different', 'never')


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


def varying(maps):
    """Keys with two or more different values in the samples of one stage."""
    seen = collections.defaultdict(set)
    for m in maps:
        for k, v in m.items():
            seen[k].add(v)
    return {k for k, vals in seen.items() if len(vals) > 1}


def exclusions(samples, *, port, counted):
    """{key: reason} of everything that a sample or the port writes and that is not in counted.
    samples and port are {key: (value, True when all bits are known)}. The reason comes from the
    samples and not from the filters of compare(), so a filter that drops more has no reason here."""
    out = {}
    for k in set(port).union(*samples) - set(counted):
        have = [s[k] for s in samples if k in s]
        if not have:
            out[k] = 'fork-only'
        elif len(have) < len(samples):
            out[k] = 'not-in-every-sample'
        elif not all(known for _, known in have):
            out[k] = 'macos-some-bits'
        elif len({v for v, _ in have}) > 1:
            out[k] = 'value-varies'
        else:
            raise ValueError(f'{k} is not in the match rate and has no reason')
    return out


def family(cls):
    """The op family of a trace op, or None for the writes that the match rate compares."""
    kind, _, op = cls.partition('.')
    if kind in ('PHY', 'RAD'):
        return 'read' if op in ('RD', 'RDW') else None
    return kind


def uncompared_ops(lines, ranges):
    """Counts the ops in the ranges that the match rate does not compare, by family."""
    out = collections.Counter()
    for line in lines:
        n, m = NUMBER.search(line), equiv.OP.search(line)
        if n and m and any(start <= int(n[1]) <= end for start, end in ranges):
            out[family(m[2])] += 1
    del out[None]
    unknown = sorted(set(out) - set(NOT_COMPARED))
    if unknown:
        raise ValueError(f"op families without a reason in NOT_COMPARED: {', '.join(unknown)}")
    return out


def before_down(lines):
    """The port trace lines before the interface down that ac_trace runs at its end.
    The clear also occurs in the bring-up, so only one after the first MAC enable counts."""
    enabled, down = False, None
    for i, line in enumerate(lines):
        m = MAC_ENABLE.search(line)
        if m and int(m[1], 16) & 1:
            enabled = True
        elif enabled and DOWN.search(line):
            down = i
    if down is None:
        raise ValueError('no interface down after the first MAC enable in the full port trace')
    return lines[:down]


def late_classes(inv, cinv, port, late):
    """Late class of each register and cell that port misses. late is the state before the down."""
    regs = {}
    for k, v in inv.items():
        if k not in port[0]:
            cls = equiv.classify(late[0].get(k), v)
            regs[k] = 'never' if cls == 'missing' else 'late-' + cls
    cells = {c: 'never' if c not in late[1] else ('late-equal' if late[1][c] == v else 'late-different')
             for c, v in cinv.items() if c not in port[1]}
    return regs, cells


def compare(states, port, late=None):
    """states, port and late are (registers, cells) pairs. Returns the counts."""
    full = [{k: v for k, (v, kn) in regs.items() if kn == equiv.FULL} for regs, _ in states]
    inv, cinv = invariant(full), invariant([c for _, c in states])
    by_reg = {k: equiv.classify(port[0].get(k), v) for k, v in inv.items()}
    regs = collections.Counter(by_reg.values())
    by_cell = {c: 'missing' if c not in port[1] else ('equal' if port[1][c] == v else 'different')
               for c, v in cinv.items()}
    cells = collections.Counter(by_cell.values())
    late_by_reg, late_by_cell = late_classes(inv, cinv, port, late) if late else ({}, {})
    out_regs = exclusions([{k: (v, kn == equiv.FULL) for k, (v, kn) in r.items()} for r, _ in states],
                          port={k: (v, kn == equiv.FULL) for k, (v, kn) in port[0].items()}, counted=inv)
    out_cells = exclusions([{c: (v, True) for c, v in t.items()} for _, t in states],
                           port={c: (v, True) for c, v in port[1].items()}, counted=cinv)
    return {'out_regs': collections.Counter(out_regs.values()), 'out_cells': collections.Counter(out_cells.values()),
            'late_by_reg': late_by_reg, 'late_regs': collections.Counter(late_by_reg.values()),
            'late_by_cell': late_by_cell, 'late_cells': collections.Counter(late_by_cell.values()), 'by_cell': by_cell,
            'varying_regs': varying(full), 'varying_cells': varying([c for _, c in states]),
            'samples': len(states), 'every': len(set(full[0]).intersection(*full[1:])),
            'invariant': len(inv), 'regs': regs, 'by_reg': by_reg, 'cells_invariant': len(cinv), 'cells': cells,
            'tables': collections.Counter(c[0] for c, v in cinv.items() if port[1].get(c, v) != v)}


def score(port_trace, ops, chanspec=None, *, full_trace=None):
    """compare() of one port trace with the phases or moves of the ops files.
    full_trace is the same port trace without the cut at the first MAC enable."""
    states, skipped, uncompared = [], 0, collections.Counter()
    for path in ops:
        lines = list(equiv._lines(path))
        ranges = find_ranges(lines, chanspec)
        if ranges:
            found = [merged(m) for m in equiv.replay(lines, ranges)]
            kept = with_tables(found)
            states += kept
            skipped += len(found) - len(kept)
            uncompared += uncompared_ops(lines, ranges)
    if not states:
        return None
    late = merged(equiv.replay(before_down(list(equiv._lines(full_trace))))) if full_trace else None
    result = compare(states, merged(equiv.replay(port_trace)), late)
    return result | {'skipped_samples': skipped, 'uncompared_ops': uncompared}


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


def rate(hits, total):
    return f'{hits}/{total} = {100 * hits / total:.1f}%' if total else '0/0'


def report_late(result):
    """The late classes and the two match rates (#193)."""
    regs, late = result['regs'], result['late_regs']
    cells, late_cells = result['cells'], result['late_cells']
    print('  missing registers: ' + ', '.join(f'{n} {late[n]}' for n in LATE_CLASSES))
    print('  missing table cells: ' + ', '.join(f'{n} {late_cells[n]}' for n in LATE_CLASSES if n != 'late-equal-written-bits'))
    in_time = regs['equal'] + regs['equal-written-bits']
    with_late = in_time + late['late-equal'] + late['late-equal-written-bits']
    print(f"  register match rate: in time {rate(in_time, result['invariant'])}, "
          f"with late {rate(with_late, result['invariant'])}")
    print(f"  table match rate: in time {rate(cells['equal'], result['cells_invariant'])}, "
          f"with late {rate(cells['equal'] + late_cells['late-equal'], result['cells_invariant'])}")


def stable_rates(results):
    """Per stage, the rates without each value that is time-dependent in any stage (#220).
    results is {stage: compare()}. A rate is (hits in time, hits with late, total)."""
    out = {}
    for stage, r in results.items():
        row = {'samples': r['samples']}
        for what, late, name in (('by_reg', 'late_by_reg', 'varying_regs'), ('by_cell', 'late_by_cell', 'varying_cells')):
            drop = set().union(*(x[name] for x in results.values()))
            keep = {k: c for k, c in r[what].items() if k not in drop}
            hits = sum(c.startswith('equal') for c in keep.values())
            more = sum(c.startswith('late-equal') for k, c in r[late].items() if k in keep)
            row[what] = (hits, hits + more, len(keep))
            row[what + '_dropped'] = len(r[what]) - len(keep)
        out[stage] = row
    return out


def report_stable(results):
    print('match rate without time-dependent values:')
    for stage, r in stable_rates(results).items():
        note = ', reference only' if r['samples'] == 1 else ''
        print(f"  {stage}: samples {r['samples']}{note}")
        for what, name in (('by_reg', 'register'), ('by_cell', 'table')):
            hits, with_late, total = r[what]
            print(f"    {name}: left out {r[what + '_dropped']}, in time {rate(hits, total)}, "
                  f"with late {rate(with_late, total)}")


def report_excluded(result):
    """What the match rate of a stage leaves out, with the reason (#243). Counts only."""
    for what, name in (('out_regs', 'registers'), ('out_cells', 'table cells')):
        print(f'  {name} not counted: {sum(result[what].values())}')
        for reason, n in sorted(result[what].items()):
            print(f'    {reason} {n}: {NOT_COUNTED[reason]}')
    print(f"  samples without a table write, not counted: {result['skipped_samples']}")
    print('  macOS ops not compared:')
    for name, n in sorted(result['uncompared_ops'].items()):
        print(f'    {name} {n}: {NOT_COMPARED[name]}')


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
    report_excluded(result)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
