"""#96 grid 12: PHY RFCTL_CMD (0x0408) bit 0x0001 pulses before the 0x025 read.

  rfctl_pulses.py [--stop N] OPS [--stop N] OPS ...

For each ops file, the stop op is the first RAD read of 0x025 after the
window start of arrival10.py (the 2nd RAD write to 0x025). "--stop N"
before a file sets the stop op for that file (mac: 56033).
Every PHY 0x0408 write from the file start to the stop op is listed with
its op number and the state of bit 0x0001 after the write. No register
value is printed. Per file: the count of 0->1 transitions of bit 0x0001
and the op distance from the last 1->0 transition to the stop op.
The ops format has WR only (no MOD), so the kind is always WR.
"""

import re
import sys

LINE = re.compile(r"#(\d+)\s+\S+\s+(\w+)\.(RD|WR)\s+(?:addr|off)=0x([0-9a-fA-F]+)\s+val=0x([0-9a-fA-F]+)")
MARK = 0x025
RFCTL = 0x0408
BIT = 0x0001


def scan(path):
    ops = []
    with open(path) as f:
        for line in f:
            m = LINE.search(line)
            if m and m.group(2) in ("RAD", "PHY"):
                ops.append((int(m.group(1)), m.group(2), m.group(3), int(m.group(4), 16), int(m.group(5), 16)))
    return ops


def stop_op(ops):
    wr = [n for n, sp, k, a, v in ops if sp == "RAD" and a == MARK and k == "WR"]
    if len(wr) < 2:
        return None
    rd = [n for n, sp, k, a, v in ops if sp == "RAD" and a == MARK and k == "RD" and n > wr[1]]
    return rd[0] if rd else None


def pulses(ops, stop):
    """Return (rows, rise_count, last_fall_op). rows: (op, kind, bit_set)."""
    rows = []
    state = None
    rise_count = 0
    last_fall = None
    for n, sp, k, a, v in ops:
        if n > stop:
            break
        if sp != "PHY" or a != RFCTL or k != "WR":
            continue
        bit = bool(v & BIT)
        if state is False and bit:
            rise_count += 1
        if state is True and not bit:
            last_fall = n
        state = bit
        rows.append((n, k, bit))
    return rows, rise_count, last_fall


def main():
    args = sys.argv[1:]
    forced = None
    i = 0
    while i < len(args):
        if args[i] == "--stop":
            forced = int(args[i + 1])
            i += 2
            continue
        path = args[i]
        i += 1
        ops = scan(path)
        stop = forced if forced is not None else stop_op(ops)
        forced = None
        print(f"== {path}")
        if stop is None:
            print("stop read not found (void)")
            continue
        print(f"stop RAD 0x025 read #{stop}")
        rows, rise_count, last_fall = pulses(ops, stop)
        for n, k, bit in rows:
            print(f"#{n} {k} bit0 {'yes' if bit else 'no'}")
        print(f"PHY 0x0408 writes {len(rows)}")
        print(f"bit0 0->1 transitions {rise_count}")
        if last_fall is None:
            print("last 1->0 transition none")
        else:
            print(f"last 1->0 transition #{last_fall} distance to stop {stop - last_fall}")


if __name__ == "__main__":
    main()
