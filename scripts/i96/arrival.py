"""#96: arrival check of arms 96E/96F/96G, and the reads that 96E made equal.

  arrival.py MAC_OPS B0_OPS B1_OPS B7_OPS

Part 1 counts, per ops file, the writes each arm adds (address and bit
state only). Part 2 lists the (space, address) whose first read equals
macOS in B1 but not in B0, and the reverse. No value is printed.
"""

import re
import sys

LINE = re.compile(r"#(\d+)\s+\S+\s+(\w+)\.(RD|WR)\s+(?:addr|off)=0x([0-9a-fA-F]+)\s+val=0x([0-9a-fA-F]+)")

# (label, space, addresses, mask, bit set wanted)
CHECKS = [
    ("96E 0x?3c bit1 set", "RAD", (0x03C, 0x23C, 0x43C), 0x0002, True),
    ("96E 0x?16e bit3 set", "RAD", (0x16E, 0x36E, 0x56E), 0x0008, True),
    ("96F PHY 0x5a0 bit0 clear", "PHY", (0x5A0,), 0x0001, False),
    ("96G PHY 0x?728 [13:11] all set", "PHY", (0x728, 0x928, 0xB28), 0x3800, True),
]


def parse(path):
    out = []
    with open(path) as f:
        for line in f:
            m = LINE.search(line)
            if m:
                out.append((m.group(2), m.group(3), int(m.group(4), 16), int(m.group(5), 16)))
    return out


def arrival(name, ops):
    print(f"== arrival {name}")
    for label, space, addrs, mask, want in CHECKS:
        n_all = n_ok = 0
        for sp, kind, addr, val in ops:
            if kind == "WR" and sp == space and addr in addrs:
                n_all += 1
                if ((val & mask) == mask) == want and (want or (val & mask) == 0):
                    n_ok += 1
        print(f"{label}\twrites {n_all}\tmatching {n_ok}")


def first_reads(ops):
    first = {}
    for sp, kind, addr, val in ops:
        if kind == "RD" and (sp, addr) not in first:
            first[(sp, addr)] = val
    return first


def main():
    mac, b0, b1, b7 = (parse(p) for p in sys.argv[1:5])
    for name, ops in (("b0", b0), ("b1", b1), ("b7", b7)):
        arrival(name, ops)
    fm, f0, f1 = first_reads(mac), first_reads(b0), first_reads(b1)
    gained, lost = [], []
    for key in sorted(fm):
        if key in f0 and key in f1:
            e0, e1 = f0[key] == fm[key], f1[key] == fm[key]
            if e1 and not e0:
                gained.append(key)
            elif e0 and not e1:
                lost.append(key)
    print(f"== first reads equal in b1 only: {len(gained)}")
    for sp, addr in gained:
        print(f"{sp}\t0x{addr:03x}")
    print(f"== first reads equal in b0 only: {len(lost)}")
    for sp, addr in lost:
        print(f"{sp}\t0x{addr:03x}")


if __name__ == "__main__":
    main()
