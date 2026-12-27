"""#96 grid 3: arrival counts of arms 96L, 96M and 96N.

  arrival3.py OPS [OPS ...]

For each ops file, count PHY writes per check in the whole run and
before the first RAD 0x033 read. No value is printed.
"""

import re
import sys

LINE = re.compile(r"#(\d+)\s+\S+\s+(\w+)\.(RD|WR)\s+(?:addr|off)=0x([0-9a-fA-F]+)\s+val=0x([0-9a-fA-F]+)")

CHECKS = [
    ("96L PHY 0x05a1-0x05ae", set(range(0x5A1, 0x5AF))),
    ("96L PHY 0x05c1-0x05ca", set(range(0x5C1, 0x5CB))),
    ("96M PHY 0x0001", {0x001}),
    ("96M PHY 0x019e", {0x19E}),
    ("96N PHY 0x0419", {0x419}),
]


def main():
    for path in sys.argv[1:]:
        total = [0] * len(CHECKS)
        before = [0] * len(CHECKS)
        seen_033 = False
        with open(path) as f:
            for line in f:
                m = LINE.search(line)
                if not m:
                    continue
                sp, kind, addr = m.group(2), m.group(3), int(m.group(4), 16)
                if sp == "RAD" and kind == "RD" and addr == 0x033:
                    seen_033 = True
                if sp != "PHY" or kind != "WR":
                    continue
                for i, (_, addrs) in enumerate(CHECKS):
                    if addr in addrs:
                        total[i] += 1
                        if not seen_033:
                            before[i] += 1
        print(f"== {path}")
        for (label, _), t, b in zip(CHECKS, total, before):
            print(f"{label}\twrites {t}\tbefore first 0x033 read {b}")


if __name__ == "__main__":
    main()
