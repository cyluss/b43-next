"""#96 grid 2: arrival counts of arms 96K, 96H and 96I.

  arrival2.py OPS [OPS ...]

For each ops file, count writes per check. No value is printed.
"""

import re
import sys

LINE = re.compile(r"#(\d+)\s+\S+\s+(\w+)\.(RD|WR)\s+(?:addr|off)=0x([0-9a-fA-F]+)\s+val=0x([0-9a-fA-F]+)")

CHECKS = [
    ("96K RAD 0x?2c writes", "RAD", (0x02C, 0x22C, 0x42C)),
    ("96K PHY 0x5a0 writes", "PHY", (0x5A0,)),
    ("96H RAD 0x?24 writes", "RAD", (0x024, 0x224, 0x424)),
    ("96I RAD 0x?3a writes", "RAD", (0x03A, 0x23A, 0x43A)),
    ("96I RAD 0x?3d writes", "RAD", (0x03D, 0x23D, 0x43D)),
]


def main():
    for path in sys.argv[1:]:
        counts = [0] * len(CHECKS)
        with open(path) as f:
            for line in f:
                m = LINE.search(line)
                if not m or m.group(3) != "WR":
                    continue
                sp, addr = m.group(2), int(m.group(4), 16)
                for i, (_, space, addrs) in enumerate(CHECKS):
                    if sp == space and addr in addrs:
                        counts[i] += 1
        print(f"== {path}")
        for (label, _, _), n in zip(CHECKS, counts):
            print(f"{label}\t{n}")


if __name__ == "__main__":
    main()
