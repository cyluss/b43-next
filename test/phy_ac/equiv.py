"""Two equivalence checks of our PHY/radio writes against the macOS phases.

  python3 equiv.py VENDOR_OPS PORT_TRACE START:END [START:END ...]

The ranges are the repeated init phases of the capture (phases.py); the
first one is the reference phase.

1. State equivalence on the invariant set. For each phase, the last value
   written to each PHY/radio register inside the phase. A register written
   in every phase with the same last value is invariant: ours must end on
   that value. A register written in every phase with different last values
   is variant: ours passes if its value is one of macOS's. Registers written
   in only some phases are counted apart.
2. Per-register write sequence. For each register both sides write, the list
   of values written in the reference phase against ours: equal list, same
   values in another order or count, or different values. The same check
   between the reference and the second phase shows how stable macOS is.

Only counts and up to 10 example registers per class are printed.

PHY 0x000d, 0x000e, 0x000f and 0x0011 are left out. They are the PHY table
access port (table id, offset, data low, data high). Their last value shows
only which table access came last, not PHY state (#67).
"""
import re
import sys

V = re.compile(r'#(\d+)\s+\S+\s+((?:PHY|RAD)\.WRW?)\s+(?:addr|off)=0x([0-9a-f]+)\s+val=0x([0-9a-f]+)')
P = re.compile(r'cpu\d+\s+((?:PHY|RAD)\.WRW?)\s+(?:addr|off)=0x([0-9a-f]+)\s+val=0x([0-9a-f]+)')


TABLE_PORT = {('PHY', 0x000d), ('PHY', 0x000e), ('PHY', 0x000f), ('PHY', 0x0011)}


def key(op, a):
    return ('RAD' if op.startswith('RAD') else 'PHY', int(a, 16))


def name(k):
    return f"{k[0]} 0x{k[1]:04x}"


def main():
    ranges = [tuple(int(x) for x in r.split(':')) for r in sys.argv[3:]]
    seqs = [{} for _ in ranges]
    for line in open(sys.argv[1]):
        m = V.search(line)
        if not m:
            continue
        n = int(m[1])
        for i, (s, e) in enumerate(ranges):
            if s <= n <= e and key(m[2], m[3]) not in TABLE_PORT:
                seqs[i].setdefault(key(m[2], m[3]), []).append(int(m[4], 16))
    ours = {}
    for line in open(sys.argv[2]):
        m = P.search(line)
        if m and key(m[1], m[2]) not in TABLE_PORT:
            ours.setdefault(key(m[1], m[2]), []).append(int(m[3], 16))

    # 1. invariant set
    every = set(seqs[0])
    for s in seqs[1:]:
        every &= set(s)
    some = set().union(*seqs) - every
    inv = {k for k in every if len({s[k][-1] for s in seqs}) == 1}
    var = every - inv
    print(f"phases: {len(ranges)}; registers written in every phase: {len(every)}"
          f" (invariant {len(inv)}, variant {len(var)}); in some phases only: {len(some)}")

    def cls(ks, ok):
        eq = sorted(k for k in ks if k in ours and ok(k))
        ne = sorted(k for k in ks if k in ours and not ok(k))
        miss = sorted(k for k in ks if k not in ours)
        return eq, ne, miss
    ie, ine, imiss = cls(inv, lambda k: ours[k][-1] == seqs[0][k][-1])
    ve, vne, vmiss = cls(var, lambda k: ours[k][-1] in {s[k][-1] for s in seqs})
    print(f"invariant {len(inv)}: ours equal {len(ie)}, ours different {len(ine)}, ours missing {len(imiss)}")
    print(f"variant {len(var)}: ours inside macOS values {len(ve)}, outside {len(vne)}, missing {len(vmiss)}")
    print("  invariant, ours different (register macOS ours):")
    for k in ine[:10]:
        print(f"    {name(k):12s} 0x{seqs[0][k][-1]:04x} 0x{ours[k][-1]:04x}")
    print("  variant, ours outside (register: macOS last values / ours):")
    for k in vne[:10]:
        vals = ' '.join(sorted({'0x%04x' % s[k][-1] for s in seqs}))
        print(f"    {name(k):12s} {vals} / 0x{ours[k][-1]:04x}")

    # 2. per-register write sequence
    def seqcmp(a, b, label):
        both = sorted(a.keys() & b.keys())
        same = [k for k in both if a[k] == b[k]]
        perm = [k for k in both if a[k] != b[k] and set(a[k]) == set(b[k])]
        other = [k for k in both if set(a[k]) != set(b[k])]
        print(f"{label}: registers both write {len(both)}: same sequence {len(same)},"
              f" same values other order or count {len(perm)}, different values {len(other)}")
        return same, perm, other
    if len(seqs) > 1:
        seqcmp(seqs[0], seqs[1], "macOS phase 1 vs phase 2")
    same, perm, other = seqcmp(seqs[0], ours, "macOS phase 1 vs ours")
    print("  same values, other order or count (register: macOS / ours, first 6 values):")
    for k in perm[:10]:
        a = ' '.join('%x' % x for x in seqs[0][k][:6])
        b = ' '.join('%x' % x for x in ours[k][:6])
        print(f"    {name(k):12s} {a} / {b}")


main()
