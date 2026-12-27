"""Compares the PHY and radio state both drivers leave at a checkpoint.

  python3 state.py VENDOR_OPS PORT_TRACE LAST [ROWS]

The state is the last value written to each PHY or radio register: on the
vendor side up to op LAST (the op before its first MAC enable), on our side
the whole trace (cut at our first MAC enable by cut_port.py). Order does not
matter: two drivers that write in a different order but leave the same state
have set the chip up the same way.

Prints the counts (same, differs, only macOS, only ours), the counts per
address block, and up to ROWS (default 15) example rows of each kind.
Numbers only: PHY and radio registers and values, no MAC or address rows.
A narrower state tool with no vendor names: the bcm43602-driver repository's
chip-state comparison works on hardware dumps and prints vendor function
names, so it stays out of this repository.
"""
import re
import sys

V = re.compile(r'#(\d+)\s+\S+\s+((?:PHY|RAD)\.WRW?)\s+(?:addr|off)=0x([0-9a-f]+)\s+val=0x([0-9a-f]+)')
P = re.compile(r'cpu\d+\s+((?:PHY|RAD)\.WRW?)\s+(?:addr|off)=0x([0-9a-f]+)\s+val=0x([0-9a-f]+)')


# PHY table access port (table id, offset, data low, data high): its last
# value shows only which table access came last, not PHY state (#67).
TABLE_PORT = {('PHY', 0x000d), ('PHY', 0x000e), ('PHY', 0x000f), ('PHY', 0x0010), ('PHY', 0x0011)}


def kind(op):
    return 'RAD' if op.startswith('RAD') else 'PHY'


def load(path, rx, last=None):
    st = {}
    for line in open(path):
        m = rx.search(line)
        if not m:
            continue
        if last is not None:
            if int(m[1]) > last:
                break
            g = m.groups()[1:]
        else:
            g = m.groups()
        k = (kind(g[0]), int(g[1], 16))
        if k not in TABLE_PORT:
            st[k] = int(g[2], 16)
    return st


def block(k):
    return 'RAD' if k[0] == 'RAD' else 'PHY 0x%x00' % (k[1] >> 8)


def main():
    v = load(sys.argv[1], V, int(sys.argv[3]))
    p = load(sys.argv[2], P)
    rows = int(sys.argv[4]) if len(sys.argv) > 4 else 15
    same = sorted(k for k in v.keys() & p.keys() if v[k] == p[k])
    diff = sorted(k for k in v.keys() & p.keys() if v[k] != p[k])
    vonly = sorted(v.keys() - p.keys())
    ponly = sorted(p.keys() - v.keys())
    print(f"checkpoint: vendor op {sys.argv[3]} (before its first MAC enable), ours at our first MAC enable")
    print(f"registers: same {len(same)}, differs {len(diff)}, only macOS {len(vonly)}, only ours {len(ponly)}")
    blocks = {}
    for name, ks in (('same', same), ('differs', diff), ('only macOS', vonly), ('only ours', ponly)):
        for k in ks:
            blocks.setdefault(block(k), {}).setdefault(name, 0)
            blocks[block(k)][name] += 1
    print(f"\n{'block':12s} {'same':>6s} {'differs':>8s} {'only macOS':>11s} {'only ours':>10s}")
    for b in sorted(blocks):
        c = blocks[b]
        print(f"{b:12s} {c.get('same', 0):6d} {c.get('differs', 0):8d}"
              f" {c.get('only macOS', 0):11d} {c.get('only ours', 0):10d}")

    def show(title, ks):
        print(f"\n{title} (first {min(rows, len(ks))} of {len(ks)}):")
        print(f"  {'register':12s} {'macOS':>8s} {'ours':>8s}")
        for k in ks[:rows]:
            a = f"{k[0]} 0x{k[1]:04x}"
            print(f"  {a:12s} {('0x%04x' % v[k]) if k in v else '-':>8s}"
                  f" {('0x%04x' % p[k]) if k in p else '-':>8s}")
    show('same', same)
    show('differs', diff)
    show('only macOS', vonly)
    show('only ours', ponly)


main()
