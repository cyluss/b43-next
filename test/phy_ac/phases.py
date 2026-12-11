"""Splits the macOS attach capture into phases, by core resets and MAC enables.

  python3 phases.py OPS [MIN_PHY]

A boundary is a D11 resetctrl write (WRAP.WR 0x800: "reset on" / "reset off")
or a change of the MAC enable bit (MAC.MCTRL bit 0: "mac on" / "mac off").
Each phase prints its op range and counts per class. Phases with fewer than
MIN_PHY (default 50) PHY and radio ops are folded into one "quiet" count, so
the 530 MAC enables do not flood the output. Nothing but counts is printed.
"""
import collections
import re
import sys

OP = re.compile(r'#(\d+)\s+\S+ (\S+)(?: (?:addr|off)=0x([0-9a-f]+))?(?: val=0x([0-9a-f]+))?')


def main():
    path = sys.argv[1]
    min_phy = int(sys.argv[2]) if len(sys.argv) > 2 else 50
    phases, cur, start, why, mac = [], collections.Counter(), None, 'start', None
    for line in open(path):
        m = OP.search(line)
        if not m:
            continue
        n, cls = int(m[1]), m[2]
        a, v = int(m[3] or '0', 16), int(m[4] or '0', 16)
        edge = None
        if cls == 'WRAP.WR' and a == 0x800:
            edge = 'reset on' if v & 1 else 'reset off'
        elif cls == 'MAC.MCTRL' and m[4] is not None:
            on = bool(v & 1)
            if on != mac:
                edge, mac = ('mac on' if on else 'mac off'), on
        if edge:
            if start is not None:
                phases.append((start, last, why, cur))
            cur, start, why = collections.Counter(), n, edge
        if start is None:
            start = n
        cur[cls] += 1
        last = n
    phases.append((start, last, why, cur))

    quiet = collections.Counter()
    quiet_n = 0
    print(f"{'#':>4} {'ops':>15} {'begins at':10} {'PHY.WR':>7} {'PHY.RD':>7}"
          f" {'RAD':>6} {'REG':>6} {'OBJ':>6} {'CC':>6}")
    for i, (s, e, why, c) in enumerate(phases):
        phy = c['PHY.WR'] + c['PHY.WRW'] + c['PHY.RD'] + c['PHY.RDW']
        rad = c['RAD.WR'] + c['RAD.RD']
        if phy + rad < min_phy:
            quiet += c
            quiet_n += 1
            continue
        reg = c['REG.WR'] + c['REG.RD']
        obj = c['OBJ.WR'] + c['OBJ.RD'] + c['OBJ.BULKW']
        cc = c['CC.WR'] + c['CC.RD']
        print(f"{i:4d} {s:7d}:{e:<7d} {why:10s} {c['PHY.WR'] + c['PHY.WRW']:7d}"
              f" {c['PHY.RD'] + c['PHY.RDW']:7d} {rad:6d} {reg:6d} {obj:6d} {cc:6d}")
    print(f"\nphases: {len(phases)}, shown: {len(phases) - quiet_n},"
          f" folded (PHY+radio < {min_phy}): {quiet_n} with"
          f" {sum(quiet.values())} ops, of them PHY+radio"
          f" {sum(v for k, v in quiet.items() if k[:4] in ('PHY.', 'RAD.'))}")
    edges = collections.Counter(p[2] for p in phases)
    print('boundaries: ' + ', '.join(f'{k} {v}' for k, v in sorted(edges.items())))


main()
