"""regtrace CLI.

  python3 -m regtrace phases --ops OPS
  python3 -m regtrace state --mac MAC_OPS --fork FORK_OPS --ranges S:E [S:E ...]
  python3 -m regtrace first-diff --mac MAC_OPS --fork FORK_OPS --mac-range S:E --regs NAME ...
  python3 -m regtrace explain --mac MAC_OPS --fork FORK_OPS --mac-range S:E --regs NAME ...

NAME is a folded name ("RAD 0x033" covers 0x0033, 0x0233, 0x0433) or a
plain address ("PHY 0x0408").

Output in $AJOB_OUT_DIR (else ./out), a short summary on stdout. No
register value is printed.
"""

import argparse
import collections
import os

from . import diff as diff_mod
from . import ops as ops_mod
from . import phases as phases_mod
from . import state as state_mod

MAX_ROWS = 50


def out_dir():
    d = os.environ.get("AJOB_OUT_DIR") or "out"
    os.makedirs(d, exist_ok=True)
    return d


def cmd_phases(args):
    ps = phases_mod.split(ops_mod.read_ops(args.ops), min_radio=args.min_radio)
    lines = ["index\tstart\tend\tbegins\tradio_ops"]
    lines += [f"{i}\t{p.start}\t{p.end}\t{p.begins}\t{p.radio_ops}" for i, p in enumerate(ps)]
    path = os.path.join(out_dir(), "phases.tsv")
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")
    print(f"phases {len(ps)} (radio ops >= {args.min_radio}), wrote {path}")


def cmd_state(args):
    ranges = [tuple(int(x) for x in r.split(":")) for r in args.ranges]
    inv, classes, rows = state_mod.compare(mac_ops=args.mac, fork_ops=args.fork, ranges=ranges)
    folded = state_mod.fold(rows)
    path = os.path.join(out_dir(), "state.tsv")
    with open(path, "w") as f:
        f.write("register\tcores\tclass\n")
        for name, cores, cls in folded:
            f.write(f"{name}\t{cores}\t{cls}\n")
    print(f"chip reads invariant {inv}: "
          + ", ".join(f"{k} {v}" for k, v in classes.items()))
    fc = collections.Counter(cls for _, _, cls in folded)
    print("folded rows: " + ", ".join(f"{k} {v}" for k, v in sorted(fc.items())))
    shown = [r for r in folded if r[2] != "equal"][:MAX_ROWS]
    for name, cores, cls in shown:
        print(f"  {cls}\t{name}\tcores {cores}")
    print(f"wrote {path}")


def _sides(args):
    lo, hi = (int(x) for x in args.mac_range.split(":"))
    flo, fhi = (int(x) for x in args.fork_range.split(":")) if args.fork_range else (None, None)
    fork = diff_mod.control(ops_mod.read_ops(args.fork), flo, fhi)
    mac = diff_mod.control(ops_mod.read_ops(args.mac), lo, hi)
    return fork, mac


def cmd_first_diff(args):
    fork, mac = _sides(args)
    lines = []
    for name in args.regs:
        for d in diff_mod.first_diff(fork, mac, name):
            lines.append(f"{d.key}\tfork {d.fork_count}\tmac {d.mac_count}\t{d.tag}\t"
                         f"fork_i {d.fork_index}\tmac_i {d.mac_index}\t"
                         f"fork #{d.fork_n}\tmac #{d.mac_n}\t{d.kind}")
            if d.tag != "equal":
                lines.append("  fork before: " + "; ".join(d.fork_before))
                lines.append("  mac before:  " + "; ".join(d.mac_before))
    path = os.path.join(out_dir(), "first_diff.txt")
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines[:MAX_ROWS]))
    print(f"wrote {path}")


def cmd_explain(args):
    fork, mac = _sides(args)
    lines = []
    for name in args.regs:
        for d in diff_mod.first_diff(fork, mac, name):
            fn, mn = d.fork_n, d.mac_n
            if fn is None or mn is None:
                # one side has extra accesses: explain the last reads, the
                # pair the 280 compare judges
                fn, mn = diff_mod.last_read_pair(fork, mac, d.key)
                if fn is None or mn is None:
                    lines.append(f"{d.key}: {d.tag}, no read pair")
                    continue
                lines.append(f"{d.key}: {d.tag} at fork_i {d.fork_index}; last reads fork #{fn} mac #{mn}")
            else:
                lines.append(f"{d.key}: first diff fork #{fn} mac #{mn} {d.kind}")
            for s in diff_mod.explain(fork, mac, fork_n=fn, mac_n=mn):
                bits = "" if s.bits is None else f"\tdiff bits {s.bits}"
                if s.nibbles is not None:
                    names = ("[15:12]", "[11:8]", "[7:4]", "[3:0]")
                    bits += " " + " ".join(f"{k}{c}" for k, c in zip(names, s.nibbles))
                # --show-xor (user approval 2026-12-13, #96): the XOR mask of
                # the two writes. With a known fork constant it gives the
                # macOS value, so it is off by default.
                if getattr(args, "show_xor", False) and s.xor is not None:
                    bits += f"\txor 0x{s.xor:04x}"
                lines.append(f"  {s.key}\t{s.verdict}\tfork #{s.fork_n}\tmac #{s.mac_n}{bits}")
            if s.verdict.startswith("no differing read"):
                fi = diff_mod._index_of(fork, s.fork_n)
                mi = diff_mod._index_of(mac, s.mac_n)
                lines.append("    fork before: " + "; ".join(diff_mod._before(fork, fi)))
                lines.append("    mac before:  " + "; ".join(diff_mod._before(mac, mi)))
    path = os.path.join(out_dir(), "explain.txt")
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines[:MAX_ROWS]))
    print(f"wrote {path}")


def cmd_writes_before(args):
    fork, mac = _sides(args)
    lines = []
    for name in args.regs:
        fn, mn = diff_mod.last_read_pair(fork, mac, name)
        if fn is None or mn is None:
            lines.append(f"{name}: no read pair")
            continue
        rows = diff_mod.writes_before(fork, mac, fork_n=fn, mac_n=mn, window=args.window)
        c = collections.Counter(r[0] for r in rows)
        lines.append(f"{name}: last reads fork #{fn} mac #{mn}, window {args.window}: "
                     + ", ".join(f"{k} {c[k]}" for k in ("eq", "diff", "fork-only", "mac-only")))
        regs = collections.Counter((r[0], r[4]) for r in rows if r[0] != "eq")
        for (cls, reg), k in sorted(regs.items(), key=lambda x: (-x[1], x[0])):
            lines.append(f"  {cls}\t{reg}\t{k}")
        last = [r for r in rows if r[0] != "eq"][-10:]
        lines.append("  nearest non-eq writes before the read:")
        lines += [f"    {r[0]}\tfork #{r[1]}\tmac #{r[2]}\t{r[3]} {r[4]}" for r in last]
    path = os.path.join(out_dir(), "writes_before.txt")
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines[:MAX_ROWS * 2]))
    print(f"wrote {path}")


def cmd_access(args):
    """Read and write counts per register and range. No values."""
    ranges = [tuple(int(x) for x in r.split(":")) for r in args.ranges]
    names = set(args.regs)
    cnt = collections.Counter()
    for op in ops_mod.read_ops(args.ops):
        if op.addr is None or op.space not in ("PHY", "RAD"):
            continue
        name = ops_mod.key_name(op.space, op.addr)
        if name not in names and ops_mod.fold_key(op.space, op.addr)[0] not in names:
            continue
        kind = "RD" if op.kind == "RD" else ("WR" if op.kind in diff_mod.WRITE_KINDS else None)
        if kind is None:
            continue
        for i, (s, e) in enumerate(ranges):
            if s <= op.n <= e:
                cnt[(name, i, kind)] += 1
    keys = sorted({k[0] for k in cnt})
    lines = ["register\t" + "\t".join(f"r{i} rd/wr" for i in range(len(ranges)))]
    for k in keys:
        lines.append(k + "\t" + "\t".join(
            f"{cnt[(k, i, 'RD')]}/{cnt[(k, i, 'WR')]}" for i in range(len(ranges))))
    path = os.path.join(out_dir(), "access.tsv")
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines[:MAX_ROWS]))
    print(f"wrote {path}")


def cmd_pair(args):
    """Compare op N of trace A with the same-numbered write of its address in B.

    "Same-numbered" means the k-th write to that address in both traces.
    Prints differing bit counts per nibble. No values.
    """
    a_ops = list(ops_mod.read_ops(args.a))
    b_ops = list(ops_mod.read_ops(args.b))
    lines = []
    read_kinds = {"RD"}
    # (A op number, kinds, word): --a-n and --write-k pair writes, --read-k reads.
    a_ns = [(n, diff_mod.WRITE_KINDS, "write") for n in args.a_n or []]
    for specs, kinds, word in ((args.write_k, diff_mod.WRITE_KINDS, "write"),
                               (args.read_k, read_kinds, "read")):
        for spec in specs or []:
            # "SPACE 0xADDR:K": the K-th access (from 0) of that address in A.
            name, k = spec.rsplit(":", 1)
            hits = [o for o in a_ops if o.addr is not None
                    and ops_mod.key_name(o.space, o.addr) == name
                    and o.kind in kinds]
            if int(k) < len(hits):
                a_ns.append((hits[int(k)].n, kinds, word))
            else:
                lines.append(f"{name}\tA has {len(hits)} {word}s, no {word} {k}")
    for n, kinds, word in a_ns:
        i = diff_mod._index_of(a_ops, n)
        op = a_ops[i]
        key = (op.space, op.addr)
        k = sum(1 for o in a_ops[:i]
                if (o.space, o.addr) == key and o.kind in kinds)
        hits = [o for o in b_ops
                if (o.space, o.addr) == key and o.kind in kinds]
        name = ops_mod.key_name(op.space, op.addr)
        if k >= len(hits):
            lines.append(f"{name}\tA #{n} {word} {k}\tB has {len(hits)} {word}s")
            continue
        nib = diff_mod.diff_nibbles(op, hits[k])
        line = (f"{name}\tA #{n} {word} {k}\tB #{hits[k].n}\t"
                f"diff bits {sum(nib)} " + " ".join(
                    f"{s}{c}" for s, c in zip(("[15:12]", "[11:8]", "[7:4]", "[3:0]"), nib)))
        # --show-xor (user approval 2026-12-13, #96, RAD 0x?1a, 0x025, 0x024).
        if args.show_xor and op.val is not None and hits[k].val is not None:
            line += f"\txor 0x{op.val ^ hits[k].val:04x}"
        lines.append(line)
    path = os.path.join(out_dir(), "pair.txt")
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"wrote {path}")


def cmd_span(args):
    """Ops A[a0..a1] and B[b0..b1] side by side: kind and register, no values.

    Rows with the same kind and register on both sides also get the
    differing bit count per nibble.
    """
    a_ops = list(ops_mod.read_ops(args.a))
    b_ops = list(ops_mod.read_ops(args.b))

    def cut(ops, lo, hi):
        i = diff_mod._index_of(ops, lo)
        j = diff_mod._index_of(ops, hi)
        return ops[i:j + 1]

    sa = cut(a_ops, args.a_from, args.a_to)
    sb = cut(b_ops, args.b_from, args.b_to)

    def label(o):
        if o is None:
            return "-"
        name = ops_mod.key_name(o.space, o.addr) if o.addr is not None else o.space
        return f"#{o.n} {o.kind} {name}"

    lines = []
    for k in range(max(len(sa), len(sb))):
        a = sa[k] if k < len(sa) else None
        b = sb[k] if k < len(sb) else None
        row = f"{label(a)}\t{label(b)}"
        if (a is not None and b is not None and a.kind == b.kind
                and (a.space, a.addr) == (b.space, b.addr)
                and a.val is not None and b.val is not None):
            nib = diff_mod.diff_nibbles(a, b)
            row += f"\tdiff bits {sum(nib)} " + " ".join(
                f"{s}{c}" for s, c in zip(("[15:12]", "[11:8]", "[7:4]", "[3:0]"), nib))
        lines.append(row)
    path = os.path.join(out_dir(), "span.txt")
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"wrote {path}")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="regtrace")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("phases")
    p.add_argument("--ops", required=True)
    p.add_argument("--min-radio", type=int, default=phases_mod.MIN_RADIO)
    p.set_defaults(func=cmd_phases)
    s = sub.add_parser("state")
    s.add_argument("--mac", required=True)
    s.add_argument("--fork", required=True)
    s.add_argument("--ranges", nargs="+", required=True)
    s.set_defaults(func=cmd_state)
    c = sub.add_parser("access")
    c.add_argument("--ops", required=True)
    c.add_argument("--ranges", nargs="+", required=True)
    c.add_argument("--regs", nargs="+", required=True)
    c.set_defaults(func=cmd_access)
    q = sub.add_parser("pair")
    q.add_argument("--a", required=True)
    q.add_argument("--b", required=True)
    q.add_argument("--a-n", type=int, nargs="+")
    q.add_argument("--write-k", nargs="+", metavar="NAME:K")
    q.add_argument("--read-k", nargs="+", metavar="NAME:K")
    q.add_argument("--show-xor", action="store_true")
    q.set_defaults(func=cmd_pair)
    sp = sub.add_parser("span")
    sp.add_argument("--a", required=True)
    sp.add_argument("--b", required=True)
    sp.add_argument("--a-from", type=int, required=True)
    sp.add_argument("--a-to", type=int, required=True)
    sp.add_argument("--b-from", type=int, required=True)
    sp.add_argument("--b-to", type=int, required=True)
    sp.set_defaults(func=cmd_span)
    for name, func in (("first-diff", cmd_first_diff), ("explain", cmd_explain),
                       ("writes-before", cmd_writes_before)):
        d = sub.add_parser(name)
        d.add_argument("--mac", required=True)
        d.add_argument("--fork", required=True)
        d.add_argument("--mac-range", required=True, metavar="S:E")
        d.add_argument("--fork-range", metavar="S:E")
        d.add_argument("--window", type=int, default=diff_mod.BEFORE_WINDOW)
        d.add_argument("--regs", nargs="+", required=True, metavar="NAME")
        d.add_argument("--show-xor", action="store_true")
        d.set_defaults(func=func)
    a = ap.parse_args(argv)
    a.func(a)


if __name__ == "__main__":
    main()
