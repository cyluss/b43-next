"""#96: per-address op queues of a fork run aligned against a macOS capture.

  addr_queues.py --fork OPS --mac OPS [--keys KEY ...] [--detail KEY ...]

KEY is "SPACE 0xADDR" as in the ops file, for example "PHY 0x0408".
Each queue is the ops of one key in order, as (kind, value) tuples. The two
queues are aligned with difflib.SequenceMatcher. No register value is
printed: rows show only kind and "eq"/"diff" against the aligned side.
Output in $AJOB_OUT_DIR (else ./out): addr_summary.tsv and, per --detail key,
addr_detail_SPACE_0xADDR.txt.
"""

import argparse
import difflib
import os
import re

LINE = re.compile(r"#(\d+)\s+\S+\s+(\w+)\.(\w+)\s+(?:addr|off)=0x([0-9a-fA-F]+)(?:\s+val=0x([0-9a-fA-F]+))?")
ANCHOR = ("RAD", 0x0025)
CTX = 3


def scan(path):
    ops = []
    with open(path) as f:
        for line in f:
            m = LINE.search(line)
            if m:
                val = int(m.group(5), 16) if m.group(5) else None
                ops.append((int(m.group(1)), m.group(3), m.group(2), int(m.group(4), 16), val))
    return ops


def key_of(sp, a):
    return f"{sp} 0x{a:04x}"


def parse_key(text):
    sp, a = text.split()
    return key_of(sp, int(a, 16))


def queues(ops):
    q = {}
    for pos, (n, k, sp, a, v) in enumerate(ops):
        q.setdefault(key_of(sp, a), []).append((pos, n, k, v))
    return q


def anchor_before(ops, pos):
    for p in range(pos - 1, -1, -1):
        n, k, sp, a, v = ops[p]
        if (sp, a) == ANCHOR and k.startswith("RD"):
            return f"#{n}"
    return "-"


def around(ops, pos):
    lo = max(0, pos - CTX)
    before = [key_of(ops[p][2], ops[p][3]) for p in range(lo, pos)]
    after = [key_of(ops[p][2], ops[p][3]) for p in range(pos + 1, min(len(ops), pos + 1 + CTX))]
    return f"before [{', '.join(before)}] after [{', '.join(after)}]"


def align(fq, mq):
    a = [(k, v) for _, _, k, v in fq]
    b = [(k, v) for _, _, k, v in mq]
    return difflib.SequenceMatcher(None, a, b, autojunk=False)


def summary_row(key, fq, mq):
    sm = align(fq, mq)
    first_f = first_m = "-"
    for tag, i1, _, j1, _ in sm.get_opcodes():
        if tag != "equal":
            first_f, first_m = i1, j1
            break
    total = len(fq) + len(mq)
    ratio = f"{sm.ratio():.3f}" if total else "1.000"
    return f"{key}\t{len(fq)}\t{len(mq)}\t{first_f}\t{first_m}\t{ratio}"


def detail(*, key, fq, mq, fork_ops, mac_ops):
    sm = align(fq, mq)
    out = [f"== {key} fork {len(fq)} mac {len(mq)}",
           "tag fork_i fork_#N fork_kind fork_rad25 | mac_i mac_#N mac_kind mac_rad25 | value"]
    ctx = ["== context (addresses only)"]

    def side(q, ops, i):
        pos, n, k, _ = q[i]
        return f"{i} #{n} {k} {anchor_before(ops, pos)}"

    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        span = max(i2 - i1, j2 - j1)
        for d in range(span):
            i, j = i1 + d, j1 + d
            fs = side(fq, fork_ops, i) if i < i2 else "- - - -"
            ms = side(mq, mac_ops, j) if j < j2 else "- - - -"
            if i < i2 and j < j2:
                val = "eq" if fq[i][3] == mq[j][3] else "diff"
            else:
                val = "fork-only" if i < i2 else "mac-only"
                if i < i2:
                    ctx.append(f"fork {fs}: {around(fork_ops, fq[i][0])}")
                else:
                    ctx.append(f"mac {ms}: {around(mac_ops, mq[j][0])}")
            out.append(f"{tag} {fs} | {ms} | {val}")
    return out + ctx


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--fork", required=True)
    p.add_argument("--mac", required=True)
    p.add_argument("--keys", nargs="*", default=None)
    p.add_argument("--detail", nargs="*", default=[])
    args = p.parse_args()
    fork_ops, mac_ops = scan(args.fork), scan(args.mac)
    fqs, mqs = queues(fork_ops), queues(mac_ops)
    if args.keys:
        keys = [parse_key(k) for k in args.keys]
    else:
        keys = sorted(set(fqs) | set(mqs))
    out_dir = os.environ.get("AJOB_OUT_DIR") or "out"
    os.makedirs(out_dir, exist_ok=True)
    rows = ["key\tfork_count\tmac_count\tfirst_diverge_index_fork\tfirst_diverge_index_mac\tmatched_ratio"]
    rows += [summary_row(k, fqs.get(k, []), mqs.get(k, [])) for k in keys]
    path = os.path.join(out_dir, "addr_summary.tsv")
    with open(path, "w") as f:
        f.write("\n".join(rows) + "\n")
    print(f"wrote {path} ({len(rows) - 1} keys; fork {len(fork_ops)} ops, mac {len(mac_ops)} ops)")
    for text in args.detail:
        k = parse_key(text)
        lines = detail(key=k, fq=fqs.get(k, []), mq=mqs.get(k, []), fork_ops=fork_ops, mac_ops=mac_ops)
        dpath = os.path.join(out_dir, f"addr_detail_{k.replace(' ', '_')}.txt")
        with open(dpath, "w") as f:
            f.write("\n".join(lines) + "\n")
        print(f"wrote {dpath} ({len(lines)} lines)")


if __name__ == "__main__":
    main()
