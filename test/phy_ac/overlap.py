"""Order-free overlap of PHY and radio writes, vendor capture against port.

  python3 overlap.py VENDOR_OPS PORT_TRACE FIRST LAST

Splits "same work in another order" from "other work": cmp_skip.py scores
order, this counts the (op, address, value) and (op, address) sets the two
sides share. Only PHY.* and RAD.* ops are counted; nothing but counts is
printed.
"""
import re
import sys

OP = re.compile(r'(?:#(\d+)\s+)?cpu\d+\s+((?:PHY|RAD)\.\S+)\s+(?:addr|off)=0x([0-9a-f]+)(?:\s+val=0x([0-9a-f]+))?')


def load(path, lo=None, hi=None):
    out = []
    for line in open(path):
        m = OP.search(line)
        if not m:
            continue
        if lo is not None and not lo <= int(m[1]) <= hi:
            continue
        out.append((m[2], int(m[3], 16), int(m[4] or '0', 16)))
    return out


def row(name, v, p):
    both = v & p
    print(f"{name:24s} vendor {len(v):6d}  port {len(p):6d}  shared {len(both):6d}"
          f"  = {100 * len(both) / max(len(v), 1):5.1f}% of vendor,"
          f" {100 * len(both) / max(len(p), 1):5.1f}% of port")


def main():
    v = load(sys.argv[1], int(sys.argv[3]), int(sys.argv[4]))
    p = load(sys.argv[2])
    vw = [o for o in v if o[0].endswith('WR') or o[0].endswith('WRW')]
    pw = [o for o in p if o[0].endswith('WR') or o[0].endswith('WRW')]
    print(f"ops in window: vendor {len(v)}, port {len(p)};"
          f" writes: vendor {len(vw)}, port {len(pw)}")
    row('write (op,addr,value)', set(vw), set(pw))
    row('write (op,addr)', {o[:2] for o in vw}, {o[:2] for o in pw})
    row('any (op,addr)', {o[:2] for o in v}, {o[:2] for o in p})
    # Registers both sides write: does any port value occur on the vendor
    # side? Counted per address block (PHY: addr >> 8, radio: one block).
    vv, pv = {}, {}
    for o in vw:
        vv.setdefault(o[:2], set()).add(o[2])
    for o in pw:
        pv.setdefault(o[:2], set()).add(o[2])
    blocks = {}
    for k in vv.keys() & pv.keys():
        b = 'RAD' if k[0].startswith('RAD') else 'PHY 0x%x00' % (k[1] >> 8)
        same = bool(vv[k] & pv[k])
        c = blocks.setdefault(b, [0, 0])
        c[0 if same else 1] += 1
    print(f"\n{'block':12s} {'regs, a value shared':>22s} {'regs, no value shared':>22s}")
    for b in sorted(blocks):
        print(f"{b:12s} {blocks[b][0]:22d} {blocks[b][1]:22d}")
    # The vendor side by block: every register it writes, the ones we never
    # write, and how many vendor write ops fall on those.
    vb = {}
    vops = {}
    for o in vw:
        vops[o[:2]] = vops.get(o[:2], 0) + 1
    for k in vv:
        b = 'RAD' if k[0].startswith('RAD') else 'PHY 0x%x00' % (k[1] >> 8)
        c = vb.setdefault(b, [0, 0, 0, 0])
        c[0] += 1
        c[1] += vops[k]
        if k not in pv:
            c[2] += 1
            c[3] += vops[k]
    print(f"\n{'vendor block':12s} {'regs':>6s} {'write ops':>10s}"
          f" {'regs we never write':>20s} {'their ops':>10s}")
    for b in sorted(vb, key=lambda b: -vb[b][3]):
        print(f"{b:12s} {vb[b][0]:6d} {vb[b][1]:10d} {vb[b][2]:20d} {vb[b][3]:10d}")
    # PHY registers only the vendor writes, in the blocks given by
    # OVERLAP_LIST (e.g. "2,5,b"): address and write op count.
    import os
    want = [int(x, 16) for x in os.environ.get('OVERLAP_LIST', '').split(',') if x]
    for blk in want:
        regs = sorted(k for k in vv if k not in pv and not k[0].startswith('RAD')
                      and k[1] >> 8 == blk)
        print(f"\nvendor-only PHY 0x{blk:x}00: " +
              ' '.join(f"0x{k[1]:03x}x{vops[k]}" for k in regs))
    only = pv.keys() - vv.keys()
    print(f"\nport-only write registers: {len(only)};"
          f" vendor-only write registers: {len(vv.keys() - pv.keys())}")


main()
