"""#96: summary of one op segment (no register values).

  segment_summary.py --ops OPS --start N --end N [--bucket 1000]

Sections: per-space counts, top 40 (space, addr, kind), per-bucket top 3
(space, addr), every WRAP and PCICFG op, REG writes to 0x0120-0x0128 and
0x03e0-0x03ff, first and last 30 ops.
Output: $AJOB_OUT_DIR/segment_summary.txt (else ./out/segment_summary.txt).
"""

import argparse
import collections
import os
import re

LINE = re.compile(r"#(\d+)\s+\S+\s+(\w+)\.(\w+)\s+(?:addr|off)=0x([0-9a-fA-F]+)")
TOP = 40
BUCKET_TOP = 3
EDGE = 30
REG_RANGES = ((0x0120, 0x0128), (0x03E0, 0x03FF))


def scan(*, path, start, end):
    ops = []
    with open(path) as f:
        for line in f:
            m = LINE.search(line)
            if m:
                n = int(m.group(1))
                if start <= n <= end:
                    ops.append((n, m.group(2), m.group(3), int(m.group(4), 16)))
    return ops


def summarize(*, ops, bucket, out):
    out.append("-- per space: ops RD WR distinct_addr")
    spaces = collections.defaultdict(list)
    for n, sp, k, a in ops:
        spaces[sp].append((k, a))
    for sp in sorted(spaces):
        rows = spaces[sp]
        rd = sum(1 for k, _ in rows if k == "RD")
        wr = sum(1 for k, _ in rows if k == "WR")
        out.append(f"{sp} {len(rows)} {rd} {wr} {len({a for _, a in rows})}")

    out.append(f"-- top {TOP} (space, addr, kind)")
    for (sp, a, k), c in collections.Counter((sp, a, k) for _, sp, k, a in ops).most_common(TOP):
        out.append(f"{sp} 0x{a:04x} {k} {c}")

    out.append(f"-- phases: buckets of {bucket} ops, top {BUCKET_TOP} (space, addr)")
    for i in range(0, len(ops), bucket):
        chunk = ops[i : i + bucket]
        top = collections.Counter((sp, a) for _, sp, _, a in chunk).most_common(BUCKET_TOP)
        cells = "  ".join(f"{sp} 0x{a:04x} {c}" for (sp, a), c in top)
        out.append(f"#{chunk[0][0]}-#{chunk[-1][0]} ({len(chunk)}): {cells}")

    out.append("-- WRAP and PCICFG ops")
    for n, sp, k, a in ops:
        if sp in ("WRAP", "PCICFG"):
            out.append(f"#{n} {k} {sp} 0x{a:04x}")

    out.append("-- REG writes to 0x0120-0x0128 and 0x03e0-0x03ff")
    for n, sp, k, a in ops:
        if sp == "REG" and k == "WR" and any(lo <= a <= hi for lo, hi in REG_RANGES):
            out.append(f"#{n} {k} {sp} 0x{a:04x}")

    out.append(f"-- first {EDGE} ops")
    out.extend(f"#{n} {k} {sp} 0x{a:04x}" for n, sp, k, a in ops[:EDGE])
    out.append(f"-- last {EDGE} ops")
    out.extend(f"#{n} {k} {sp} 0x{a:04x}" for n, sp, k, a in ops[-EDGE:])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--ops", required=True)
    p.add_argument("--start", type=int, required=True)
    p.add_argument("--end", type=int, required=True)
    p.add_argument("--bucket", type=int, default=1000)
    args = p.parse_args()
    ops = scan(path=args.ops, start=args.start, end=args.end)
    out = [f"== {args.ops} #{args.start}-#{args.end} ({len(ops)} ops)"]
    summarize(ops=ops, bucket=args.bucket, out=out)
    out_dir = os.environ.get("AJOB_OUT_DIR") or "out"
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "segment_summary.txt")
    with open(path, "w") as f:
        f.write("\n".join(out) + "\n")
    print(f"wrote {path} ({len(out)} lines)")


if __name__ == "__main__":
    main()
