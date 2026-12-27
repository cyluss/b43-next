"""#96: chip reads of two macOS captures, per read key (PHY/RAD address).

  python3 mac_capture_reads.py A_OPS --b-ops B_OPS --out DIR [--a-spans S:E,...] [--b-spans S:E,...]

A read key is (kind, address), kind PHY or RAD, as in test/phy_ac/equiv.py.
Per init phase the value is the last read in the last reset epoch, as in
equiv.read_compare (the "invariant" set of the fork runs). Phases come from
--a-spans/--b-spans, or are found as runs between core-reset and MAC-enable
edges with at least MIN_PHY_RAD PHY+RAD ops (phases.py rule).

Writes only classes and counts, never values:
  reads.tsv      key, phase counts, read counts, class, detail, invariant_a
  writes.tsv     per phase pair: write order same/differs, write values same/differs
  summary.txt    counts per class, RAD 0x0025 and 0x0033 classes, write state class
"""
import argparse
import collections
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'test', 'phy_ac'))
import equiv  # noqa: E402

MIN_PHY_RAD = 5000
EDGE = re.compile(r'#(\d+)\s+\S+\s+(\S+)(?:\s+(?:addr|off)=0x([0-9a-f]+))?(?:\s+val=0x([0-9a-f]+))?')
WRITE_OPS = ('WR', 'MOD', 'OR', 'AND', 'WRW')
CLASSES = ('fixed', 'varies', 'only-A', 'only-B')
WATCH = (('RAD', 0x0025), ('RAD', 0x0033))


def find_spans(path):
    """Op ranges between reset / MAC enable edges with many PHY+RAD ops."""
    spans, start, last, n_pr, mac = [], None, None, 0, None
    for line in equiv._lines(path):
        m = EDGE.search(line)
        if not m:
            continue
        n, cls = int(m[1]), m[2]
        edge = False
        if cls == 'WRAP.WR' and m[3] and int(m[3], 16) == 0x800:
            edge = True
        elif cls == 'MAC.MCTRL' and m[4] is not None:
            on = bool(int(m[4], 16) & 1)
            if on != mac:
                edge, mac = True, on
        if edge:
            if start is not None and n_pr >= MIN_PHY_RAD:
                spans.append((start, last))
            start, n_pr = n, 0
        if start is None:
            start = n
        if cls[:4] in ('PHY.', 'RAD.'):
            n_pr += 1
        last = n
    if start is not None and n_pr >= MIN_PHY_RAD:
        spans.append((start, last))
    return spans


def parse_spans(text):
    return [tuple(int(x) for x in s.split(':')) for s in text.split(',') if s]


def phase_ops(path, spans):
    """Per span: write sequence (kind, op, addr) and values, and read counts."""
    seq = [[] for _ in spans]
    vals = [[] for _ in spans]
    nrd = [collections.Counter() for _ in spans]
    for line in equiv._lines(path):
        m = equiv.OP.search(line)
        if not m or not m[1] or m[2][:4] not in ('PHY.', 'RAD.'):
            continue
        n = int(m[1])
        kind, _, op = m[2].partition('.')
        a = int(m[3], 16) if m[3] else None
        for i, (s, e) in enumerate(spans):
            if s <= n <= e:
                if op in WRITE_OPS:
                    seq[i].append((kind, op, a))
                    vals[i].append((m[4], m[5]))
                elif op == 'RD' and a is not None:
                    nrd[i][(kind, a)] += 1
    return seq, vals, nrd


def last_reads(path, spans):
    return [p.epochs[-1].rd for p in equiv.replay(path, spans)]


def invariant(rds):
    every = set(rds[0]).intersection(*rds[1:]) if rds else set()
    return {k for k in every if len({r[k] for r in rds}) == 1}


def classify(k, ra, rb):
    va = [r[k] for r in ra if k in r]
    vb = [r[k] for r in rb if k in r]
    if not va:
        return 'only-B', '-'
    if not vb:
        return 'only-A', '-'
    sa, sb = set(va), set(vb)
    if len(sa | sb) == 1:
        return 'fixed', '-'
    parts = []
    if len(sa) > 1:
        parts.append('within-A')
    if len(sb) > 1:
        parts.append('within-B')
    if len(sa) == 1 and len(sb) == 1:
        parts.append('between')
    return 'varies', '+'.join(parts)


def write_state(path, spans):
    """Fully written PHY/RAD registers at the end of each phase."""
    return [equiv.full(p.epochs[-1]) for p in equiv.replay(path, spans)]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('a_ops')
    ap.add_argument('--b-ops', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--a-spans', default='')
    ap.add_argument('--b-spans', default='')
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    sa = parse_spans(a.a_spans) or find_spans(a.a_ops)
    sb = parse_spans(a.b_spans) or find_spans(a.b_ops)
    ra, rb = last_reads(a.a_ops, sa), last_reads(a.b_ops, sb)
    seq_a, val_a, na = phase_ops(a.a_ops, sa)
    seq_b, val_b, nb = phase_ops(a.b_ops, sb)
    inv_a = invariant(ra)
    keys = sorted(set().union(*ra, *rb))
    rows = []
    for k in keys:
        cls, det = classify(k, ra, rb)
        rows.append((k, sum(k in r for r in ra), sum(k in r for r in rb),
                     sum(c[k] for c in na), sum(c[k] for c in nb), cls, det, k in inv_a))
    with open(os.path.join(a.out, 'reads.tsv'), 'w') as f:
        f.write('key\ta_phases\tb_phases\ta_reads\tb_reads\tclass\tdetail\tinvariant_a\n')
        for k, pa, pb, ca, cb, cls, det, inv in rows:
            f.write(f"{k[0]} 0x{k[1]:04x}\t{pa}\t{pb}\t{ca}\t{cb}\t{cls}\t{det}\t{'yes' if inv else 'no'}\n")
    c = collections.Counter(r[5] for r in rows)
    ci = collections.Counter(r[5] for r in rows if r[7])
    by = {r[0]: r for r in rows}

    wa, wb = write_state(a.a_ops, sa), write_state(a.b_ops, sb)
    npair = min(len(sa), len(sb))
    order = collections.Counter()
    wvals = collections.Counter()
    state = collections.Counter()
    with open(os.path.join(a.out, 'writes.tsv'), 'w') as f:
        f.write('phase\ta_writes\tb_writes\torder\tvalues\tend_state\n')
        for i in range(npair):
            o = 'same' if seq_a[i] == seq_b[i] else 'differs'
            v = 'same' if o == 'same' and val_a[i] == val_b[i] else 'differs'
            s = 'same' if wa[i] == wb[i] else 'differs'
            order[o] += 1
            wvals[v] += 1
            state[s] += 1
            f.write(f"{i + 1}\t{len(seq_a[i])}\t{len(seq_b[i])}\t{o}\t{v}\t{s}\n")

    lines = [
        f"phases A {len(sa)}, B {len(sb)}, compared in pairs {npair}",
        f"read keys {len(rows)}: " + ', '.join(f"{n} {c[n]}" for n in CLASSES),
        f"read keys invariant in A {len(inv_a)}: " + ', '.join(f"{n} {ci[n]}" for n in CLASSES),
        "varies detail: " + ', '.join(f"{d} {n}" for d, n in sorted(
            collections.Counter(r[6] for r in rows if r[5] == 'varies').items())),
    ]
    for k in WATCH:
        r = by.get(k)
        lines.append(f"{k[0]} 0x{k[1]:04x}: " + (f"{r[5]} ({r[6]}), invariant_a {'yes' if r[7] else 'no'}"
                                               if r else 'not read in either'))
    lines += [
        f"write order per phase: same {order['same']}, differs {order['differs']}",
        f"write values per phase (order same and values same): same {wvals['same']}, differs {wvals['differs']}",
        f"end-of-phase written PHY/RAD state: same {state['same']}, differs {state['differs']}",
        "channel setup: the end state covers all fully written PHY/RAD registers,"
        " not channel registers alone",
    ]
    text = '\n'.join(lines) + '\n'
    with open(os.path.join(a.out, 'summary.txt'), 'w') as f:
        f.write(text)
    print(text, end='')


if __name__ == '__main__':
    main()
