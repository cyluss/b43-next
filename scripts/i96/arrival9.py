"""#96 grid 9: arrival counts of arms 96U and 96V.

  arrival9.py [--marks] OPS [OPS ...]

Window: the same as arrival7.py, from the 2nd RAD write to 0x025
(tempsense call 1 restore) to the 3rd RAD read of 0x025 (call 2 save
read). In the window, count PHY writes to 0x0408, 0x040c, 0x0417 and
0x0728, and RAD writes to 0x40c (the init epilogue pulse writes radio
0x40c, not PHY 0x040c). --marks also prints the op numbers of the RAD
0x025 accesses. Only counts and op numbers are printed, no value.
"""

import re
import sys

LINE = re.compile(r"#(\d+)\s+\S+\s+(\w+)\.(RD|WR)\s+(?:addr|off)=0x([0-9a-fA-F]+)")
MARK = 0x025
COUNTS = (
    ("PHY", 0x0408),
    ("PHY", 0x040C),
    ("PHY", 0x0417),
    ("PHY", 0x0728),
    ("RAD", 0x040C),
)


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
        cnt = {c: 0 for c in COUNTS}
        for n, sp, k, a in ops:
            if k == "WR" and lo < n < hi and (sp, a) in cnt:
                cnt[(sp, a)] += 1
        for sp, a in COUNTS:
            print(f"{sp} 0x{a:04x} writes {cnt[(sp, a)]}")


if __name__ == "__main__":
    main()
