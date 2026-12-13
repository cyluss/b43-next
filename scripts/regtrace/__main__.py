"""regtrace CLI.

  python3 -m regtrace phases --ops OPS
  python3 -m regtrace state --mac MAC_OPS --fork FORK_OPS --ranges S:E [S:E ...]

Output in $AJOB_OUT_DIR (else ./out), a short summary on stdout. No
register value is printed.
"""

import argparse
import collections
import os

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
    a = ap.parse_args(argv)
    a.func(a)


if __name__ == "__main__":
    main()
