"""#96 grid 7: arrival counts of arms 96S and 96T.

  arrival7.py [--marks] OPS [OPS ...]

Window: from the 2nd RAD write to 0x025 (tempsense call 1 restore; the
1st write is the call 1 setup) to the 3rd RAD read of 0x025 (call 2
save read). In the window, count RAD writes to the 96S marks (0x?3c,
0x?16e, PWRON 0x?0b), to radio 0x800-0x8ff, and to the PLL-only subsets
0x892-0x89c and 0x8c4-0x8e8 (96T). --marks also prints the op numbers
of the RAD 0x025 accesses. Only counts and op numbers are printed, no
value.
"""

import re
import sys

LINE = re.compile(r"#(\d+)\s+\S+\s+(\w+)\.(RD|WR)\s+(?:addr|off)=0x([0-9a-fA-F]+)")
MARK = 0x025
S_SETS = {
    "0x?3c": {0x03C, 0x23C, 0x43C},
    "0x?16e": {0x16E, 0x36E, 0x56E},
    "0x?0b": {0x00B, 0x20B, 0x40B},
}


def scan(path):
    ops = []
    with open(path) as f:
        for line in f:
            m = LINE.search(line)
            if m and m.group(2) == "RAD":
                ops.append((int(m.group(1)), m.group(3), int(m.group(4), 16)))
    return ops


def window(ops):
    wr = [n for n, k, a in ops if a == MARK and k == "WR"]
    rd = [n for n, k, a in ops if a == MARK and k == "RD"]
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
        cnt = {k: 0 for k in S_SETS}
        r8 = pll_a = pll_b = 0
        for n, k, a in ops:
            if k != "WR" or not lo < n < hi:
                continue
            for name, s in S_SETS.items():
                if a in s:
                    cnt[name] += 1
            if 0x800 <= a <= 0x8FF:
                r8 += 1
            if 0x892 <= a <= 0x89C:
                pll_a += 1
            if 0x8C4 <= a <= 0x8E8:
                pll_b += 1
        for name in S_SETS:
            print(f"96S RAD {name} writes {cnt[name]}")
        print(f"96T RAD 0x8xx writes {r8}")
        print(f"96T PLL-only 0x892-0x89c {pll_a}\t0x8c4-0x8e8 {pll_b}\tsum {pll_a + pll_b}")


if __name__ == "__main__":
    main()
