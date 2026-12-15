"""#86: the radio table block of a fork run against the macOS block.

Takes the RAD writes of the macOS op span, finds the fork's first RAD write
to the same first address, and pairs the next writes by position. Prints
addresses and equal/not only, never a value.
  table_block.py MAC_OPS START:END FORK_OPS
"""

import re
import sys

LINE = re.compile(r"#(\d+)\s+\S+\s+RAD\.WR\s+(?:addr|off)=0x([0-9a-fA-F]+)"
                  r"\s+val=0x([0-9a-fA-F]+)")


def writes(path, lo=None, hi=None):
    """List of (op, addr, value) of RAD writes, optionally in [lo, hi]."""
    out = []
    with open(path) as f:
        for line in f:
            m = LINE.search(line)
            if not m:
                continue
            op = int(m.group(1))
            if lo is not None and not lo <= op <= hi:
                continue
            out.append((op, int(m.group(2), 16), int(m.group(3), 16)))
    return out


def main():
    lo, hi = (int(x) for x in sys.argv[2].split(":"))
    mac = writes(sys.argv[1], lo, hi)
    fork = writes(sys.argv[3])
    first = mac[0][1]
    start = next((i for i, w in enumerate(fork) if w[1] == first), None)
    print(f"mac writes {len(mac)}, first address 0x{first:03x}")
    if start is None:
        print("fork: no write to the first address")
        return
    block = fork[start:start + len(mac)]
    print(f"fork block starts at op {block[0][0]}")
    addr_eq = val_eq = 0
    print("pos\tmac_addr\tfork_addr\taddr_equal\tvalue_equal")
    for i, (m, f) in enumerate(zip(mac, block)):
        a = m[1] == f[1]
        v = a and m[2] == f[2]
        addr_eq += a
        val_eq += v
        print(f"{i}\t0x{m[1]:03x}\t0x{f[1]:03x}\t{int(a)}\t{int(v)}")
    print(f"addr_equal {addr_eq}/{len(mac)}, value_equal {val_eq}/{len(mac)}")


if __name__ == "__main__":
    main()
