"""#96: ops around one PHY RFCTL_CMD (0x0408) bit 0x0001 pulse.

  pulse_context.py [--radius N] --ops OPS INDEX [INDEX ...]

For each INDEX, the pulse is the last bit-0 0->1 write of PHY 0x0408 at or
before INDEX (start) and the first bit-0 1->0 write after it (end). So INDEX
can be the set op, the clear op or any op inside the pulse.
Prints the ops from start - radius to end + radius as "#op KIND SPACE ADDR"
with "<< set" and "<< clear" marks, then the top 25 addresses of the 2000
ops before the start. No register value is printed.
Output: $AJOB_OUT_DIR/pulse_context.txt (else ./out/pulse_context.txt).
"""

import argparse
import collections
import os
import re

LINE = re.compile(r"#(\d+)\s+\S+\s+(\w+)\.(\w+)\s+(?:addr|off)=0x([0-9a-fA-F]+)(?:\s+val=0x([0-9a-fA-F]+))?")
RFCTL = 0x0408
BIT = 0x0001
HIST_OPS = 2000
HIST_TOP = 25


def scan(path):
    ops = []
    with open(path) as f:
        for line in f:
            m = LINE.search(line)
            if m:
                val = int(m.group(5), 16) if m.group(5) else None
                ops.append((int(m.group(1)), m.group(2), m.group(3), int(m.group(4), 16), val))
    return ops


def edges(ops):
    """Return (rises, falls): op numbers of bit-0 0->1 and 1->0 writes."""
    rises, falls = [], []
    state = False
    for n, sp, k, a, v in ops:
        if sp != "PHY" or a != RFCTL or k != "WR" or v is None:
            continue
        bit = bool(v & BIT)
        if bit and not state:
            rises.append(n)
        if state and not bit:
            falls.append(n)
        state = bit
    return rises, falls


def context(*, ops, index, radius, out):
    rises, falls = edges(ops)
    start = max((r for r in rises if r <= index), default=None)
    if start is None:
        out.append(f"== pulse for #{index}: no bit0 0->1 write at or before (void)")
        return
    end = min((f for f in falls if f > start), default=None)
    out.append(f"== pulse for #{index}: set #{start} clear #{end if end is not None else 'none'}")
    last = end if end is not None else start
    for n, sp, k, a, v in ops:
        if start - radius <= n <= last + radius:
            mark = " << set" if n == start else (" << clear" if n == end else "")
            out.append(f"#{n} {k} {sp} 0x{a:04x}{mark}")
    before = [(sp, a) for n, sp, k, a, v in ops if start - HIST_OPS <= n < start]
    out.append(f"-- top {HIST_TOP} addresses in {HIST_OPS} ops before #{start} ({len(before)} ops)")
    for (sp, a), c in collections.Counter(before).most_common(HIST_TOP):
        out.append(f"{sp} 0x{a:04x} {c}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--radius", type=int, default=60)
    p.add_argument("--ops", required=True)
    p.add_argument("index", type=int, nargs="+")
    args = p.parse_args()
    ops = scan(args.ops)
    out = [f"== {args.ops} ({len(ops)} ops)"]
    for index in args.index:
        context(ops=ops, index=index, radius=args.radius, out=out)
    out_dir = os.environ.get("AJOB_OUT_DIR") or "out"
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "pulse_context.txt")
    with open(path, "w") as f:
        f.write("\n".join(out) + "\n")
    print(f"wrote {path} ({len(out)} lines)")


if __name__ == "__main__":
    main()
