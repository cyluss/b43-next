"""#96 grid 10: arrival counts of arms 96W, 96X and 96Y.

  arrival10.py [--marks] OPS [OPS ...]

Window: the same as arrival9.py, from the 2nd RAD write to 0x025
(tempsense call 1 restore) to the 3rd RAD read of 0x025 (call 2 save
read). In the window, count:
- RAD writes to the inittab addresses (read from b43_r2069_prefregs_rev4
  in b43-next/radio_2069.c), as one total,
- RAD writes to the per-core regs 0x?126, 0x?127, 0x?06f, 0x?065 and the
  96E regs 0x?3c, 0x?16e (cores 0-2, stride 0x200), one total per reg,
- RAD writes to 0x096b and 0x096c (grid 11, Y3),
- PHY writes to 0x0408, 0x040c, 0x0417, 0x0728, 0x0415, 0x040e, 0x0416,
  0x0720,
- all RAD writes.
Grid 14 adds the same counts for the init region, from the first op of
the trace up to the window start, on lines that start with "init ".
Grid 15 adds PHY writes to the per-core RF control offsets 0x0720,
0x0721, 0x0722, 0x0724, 0x0727, 0x0729, 0x0736, 0x073c (cores 0-2, one
total per offset), and the same counts for the post region, from the
window end to the 4th RAD read of 0x025 or the trace end ("post ").
Only counts and op numbers are printed, no value.
"""

import os
import re
import sys

LINE = re.compile(r"#(\d+)\s+\S+\s+(\w+)\.(RD|WR)\s+(?:addr|off)=0x([0-9a-fA-F]+)")
MARK = 0x025
HERE = os.path.dirname(os.path.abspath(__file__))
RADIO_SRC = os.path.join(HERE, "..", "..", "b43-next", "radio_2069.c")
CORE_COUNT = 3
STRIDE = 0x200
PER_CORE = (0x126, 0x127, 0x06F, 0x065, 0x03C, 0x16E)
# grid 12 adds the other Y2 prologue regs 0x0415, 0x040e, 0x0416, 0x0720
PHY_COUNTS = (0x0408, 0x040C, 0x0417, 0x0728, 0x0415, 0x040E, 0x0416, 0x0720)
# grid 15: PHY per-core RF control offsets (cores 0-2, stride 0x200)
PHY_PER_CORE = (0x720, 0x721, 0x722, 0x724, 0x727, 0x729, 0x736, 0x73C)
# grid 11: the Y3 body regs (not per core)
RAD_COUNTS = (0x096B, 0x096C)


def inittab_addrs(path):
    with open(path) as f:
        text = f.read()
    start = text.index("b43_r2069_prefregs_rev4[][2] = {")
    body = text[start : text.index("};", start)]
    return {int(a, 16) for a in re.findall(r"\{\s*0x([0-9a-fA-F]+)\s*,", body)}


def scan(path):
    ops = []
    with open(path) as f:
        for line in f:
            m = LINE.search(line)
            if m and m.group(2) in ("RAD", "PHY"):
                ops.append((int(m.group(1)), m.group(2), m.group(3), int(m.group(4), 16)))
    return ops


def window(ops):
    wr = [n for n, sp, k, a in ops if sp == "RAD" and a == MARK and k == "WR"]
    rd = [n for n, sp, k, a in ops if sp == "RAD" and a == MARK and k == "RD"]
    if len(wr) < 2 or len(rd) < 3:
        return None, wr, rd
    return (wr[1], rd[2]), wr, rd


def main():
    args = sys.argv[1:]
    marks = "--marks" in args
    tab = inittab_addrs(RADIO_SRC)
    core_of = {base + c * STRIDE: base for base in PER_CORE for c in range(CORE_COUNT)}
    print(f"inittab address count {len(tab)}")
    for path in [a for a in args if a != "--marks"]:
        ops = scan(path)
        win, wr, rd = window(ops)
        print(f"== {path}")
        if marks:
            print(f"RAD 0x025 WR ops {wr}")
            print(f"RAD 0x025 RD ops {rd}")
        if win is None:
            print("window not found (void)")
            continue
        lo, hi = win
        print(f"window #{lo}-#{hi}")
        report(ops, span=(lo, hi), tab=tab, core_of=core_of, prefix="")
        # grid 14: the init region, from the start of the trace up to
        # (not including) the window start op
        first = ops[0][0] if ops else lo
        print(f"init region #{first}-#{lo}")
        report(ops, span=(first - 1, lo), tab=tab, core_of=core_of, prefix="init ")
        # grid 15: the region after the window end op, up to the next
        # RAD 0x025 read (call 3) or the trace end
        post_hi = rd[3] if len(rd) > 3 else ops[-1][0] + 1
        print(f"post region #{hi}-#{post_hi}")
        report(ops, span=(hi, post_hi), tab=tab, core_of=core_of, prefix="post ")


def report(ops, *, span, tab, core_of, prefix):
    """Print write counts for ops with span[0] < op number < span[1]."""
    lo, hi = span
    tab_count = 0
    rad_count = 0
    core_count = {b: 0 for b in PER_CORE}
    phy_count = {a: 0 for a in PHY_COUNTS}
    rad_reg_count = {a: 0 for a in RAD_COUNTS}
    phy_core_of = {b + c * STRIDE: b for b in PHY_PER_CORE for c in range(CORE_COUNT)}
    phy_core_count = {b: 0 for b in PHY_PER_CORE}
    for n, sp, k, a in ops:
        if k != "WR" or not lo < n < hi:
            continue
        if sp == "RAD":
            rad_count += 1
            if a in tab:
                tab_count += 1
            if a in core_of:
                core_count[core_of[a]] += 1
            if a in rad_reg_count:
                rad_reg_count[a] += 1
        else:
            if a in phy_count:
                phy_count[a] += 1
            if a in phy_core_of:
                phy_core_count[phy_core_of[a]] += 1
    print(f"{prefix}RAD inittab writes {tab_count}")
    for b in PER_CORE:
        print(f"{prefix}RAD 0x?{b:03x} writes {core_count[b]}")
    for a in RAD_COUNTS:
        print(f"{prefix}RAD 0x{a:04x} writes {rad_reg_count[a]}")
    for a in PHY_COUNTS:
        print(f"{prefix}PHY 0x{a:04x} writes {phy_count[a]}")
    for b in PHY_PER_CORE:
        print(f"{prefix}PHY 0x{b:04x} all cores writes {phy_core_count[b]}")
    print(f"{prefix}RAD writes total {rad_count}")


if __name__ == "__main__":
    main()
