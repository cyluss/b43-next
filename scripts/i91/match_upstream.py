"""Match the macOS BCM43602 trace with the upstream BCM4360 cold-2g6 capture.

  uv run scripts/i91/match_upstream.py UPSTREAM_OPS_GZ --mac MAC_OPS
      --phase START:END [--phase START:END ...] [--out FILE.md]

The upstream capture is split at its MARK lines (labels are byte-swapped
per 32-bit word). Each macOS phase is one op span (#OP numbers, inclusive).
Every step is compared with each macOS phase, per space group (REG, PHY,
RAD, other). A register key is (space, address). Output has counts only.
"""
import argparse
import collections
import gzip
import re

OP = re.compile(r"#(\d+)\s+cpu\d+\s+([A-Za-z0-9_]+)\.(RD|WR)\s+"
                r"(?:addr|off|word)=0x([0-9a-fA-F]+)\s+val=0x([0-9a-fA-F]+)")
MARK = re.compile(r"MARK '([^']*)'")
GROUPS = ("REG", "PHY", "RAD", "other")


def decode_mark(label):
    """Undo the per-32-bit-word byte swap of a MARK label.

    The label 'up' is two bytes. After the swap its word starts with two
    NUL bytes, so the capture tool prints ''. That label decodes to 'up'.
    """
    if label == "":
        return "up"
    words = [label[i:i + 4] for i in range(0, len(label), 4)]
    return "".join(w[::-1] for w in words)


def parse_op(line):
    """Return (space, addr, 'RD'|'WR', val, opnum) or None."""
    m = OP.search(line)
    if not m:
        return None
    return (m.group(2), int(m.group(4), 16), m.group(3),
            int(m.group(5), 16), int(m.group(1)))


def split_upstream(lines):
    """Return [(step, ops)] split at MARK lines. Ops before the first MARK are 'pre'."""
    steps = [("pre", [])]
    for line in lines:
        m = MARK.search(line)
        if m:
            steps.append((decode_mark(m.group(1)), []))
            continue
        op = parse_op(line)
        if op:
            steps[-1][1].append(op)
    return steps


def slice_ops(lines, *, start, end):
    """Ops with start <= opnum <= end."""
    out = []
    for line in lines:
        op = parse_op(line)
        if op and start <= op[4] <= end:
            out.append(op)
    return out


def space_group(space):
    return space if space in GROUPS else "other"


def last_writes(ops):
    """{(space, addr): last written value}, writes only."""
    last = {}
    for space, addr, kind, val, _ in ops:
        if kind == "WR":
            last[(space, addr)] = val
    return last


def compare(up_ops, *, mac_ops):
    """Per group: both, same_last, up_only, mac_only, up_written, up_share_pct."""
    up, mac = last_writes(up_ops), last_writes(mac_ops)
    res = {g: collections.Counter() for g in GROUPS}
    for key, val in up.items():
        r = res[space_group(key[0])]
        r["up_written"] += 1
        if key in mac:
            r["both"] += 1
            r["same_last"] += int(mac[key] == val)
        else:
            r["up_only"] += 1
    up_spaces = {k[0] for k in up}
    for key in mac:
        # mac-only counts only spaces the upstream capture can see
        if key not in up and key[0] in up_spaces:
            res[space_group(key[0])]["mac_only"] += 1
    out = {}
    for g, r in res.items():
        n = r["up_written"]
        out[g] = {"both": r["both"], "same_last": r["same_last"],
                  "up_only": r["up_only"], "mac_only": r["mac_only"],
                  "up_written": n,
                  "up_share_pct": round(100.0 * r["both"] / n, 1) if n else 0.0}
    return out


def table(rows):
    head = ("| upstream step | macOS phase | space | upstream written | both | "
            "same last value | upstream only | macOS only | share % |")
    lines = [head, "|" + "---|" * 9]
    for step, phase, res in rows:
        for g in GROUPS:
            r = res[g]
            lines.append(f"| {step} | {phase} | {g} | {r['up_written']} | {r['both']} | "
                         f"{r['same_last']} | {r['up_only']} | {r['mac_only']} | "
                         f"{r['up_share_pct']} |")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("upstream")
    ap.add_argument("--mac", required=True)
    ap.add_argument("--phase", action="append", required=True)
    ap.add_argument("--out")
    a = ap.parse_args()
    with gzip.open(a.upstream, "rt") as f:
        steps = [(s, ops) for s, ops in split_upstream(f) if ops]
    spans = [tuple(int(x) for x in span.split(":")) for span in a.phase]
    lo, hi = min(s for s, _ in spans), max(e for _, e in spans)
    with open(a.mac) as f:
        mac_ops = slice_ops(f, start=lo, end=hi)
    phases = [(f"p{i}", [op for op in mac_ops if s <= op[4] <= e])
              for i, (s, e) in enumerate(spans, 1)]
    bringup = [op for s, ops in steps if s in ("cold-2g6", "chanspec", "up") for op in ops]
    whole = [op for _, ops in steps for op in ops]
    rows = []
    for name, ops in [*steps, ("cold-2g6..up", bringup), ("all", whole)]:
        rows.append((name, "p1", compare(ops, mac_ops=phases[0][1])))
    # stability: bring-up against every phase
    for pname, pops in phases[1:]:
        rows.append(("cold-2g6..up", pname, compare(bringup, mac_ops=pops)))
    text = table(rows)
    print(text)
    if a.out:
        with open(a.out, "w") as f:
            f.write(text + "\n")


if __name__ == "__main__":
    main()
