"""#98: count accesses to the key data ports in an ops file.

MMIO 0x7ca and SPR 0x1e5 can return key words. Prints counts per space,
kind and address only, never a value.
  key_ports.py OPS
"""

import collections
import re
import sys

LINE = re.compile(r"#\d+\s+\S+\s+(\w+)\.(RD|WR)\s+(?:addr|off)=0x([0-9a-fA-F]+)")
PORTS = {0x7CA, 0x1E5}


def main():
    counts = collections.Counter()
    with open(sys.argv[1]) as f:
        for line in f:
            m = LINE.search(line)
            if m and int(m.group(3), 16) in PORTS:
                counts[(m.group(1), m.group(2), int(m.group(3), 16))] += 1
    total = sum(counts.values())
    print(f"key port accesses {total}")
    for (space, kind, addr), n in sorted(counts.items()):
        print(f"{space}\t{kind}\t0x{addr:03x}\t{n}")


if __name__ == "__main__":
    main()
