"""Invariant chip-read compare, folded per core.

Calls equiv.read_compare from test/phy_ac, so the classes are the ones
check_run.sh reports. The fold groups per-core RAD registers: a row is
"all cores" when every core of the register has the same class.
"""

import collections
import importlib.util
import pathlib

from . import ops as ops_mod

REPO = pathlib.Path(__file__).resolve().parents[2]
EQUIV_PATH = REPO / "test" / "phy_ac" / "equiv.py"


def load_equiv(path=EQUIV_PATH):
    spec = importlib.util.spec_from_file_location("equiv", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def compare(*, mac_ops, fork_ops, ranges, equiv=None):
    equiv = equiv or load_equiv()
    r = equiv.read_compare(mac_ops, fork_ops, ranges)
    rows = [((space, addr), row["class"]) for row in r["rows"]
            for space, addr in [row["reg"]]]
    return r["invariant"], r["classes"], rows


def fold(rows):
    """[(name, cores, class)] sorted by class then name. cores is a string:
    "all" when the register has rows on 2 or more cores with one class,
    else the core list, or "-" for non-core registers."""
    groups = collections.defaultdict(list)
    for (space, addr), cls in rows:
        name, core = ops_mod.fold_key(space, addr)
        groups[name].append((core, cls))
    out = []
    for name, items in groups.items():
        by_cls = collections.defaultdict(list)
        for core, cls in items:
            by_cls[cls].append(core)
        for cls, cores in by_cls.items():
            if cores == [None]:
                tag = "-"
            elif len(by_cls) == 1 and len(cores) >= 2:
                tag = "all"
            else:
                tag = ",".join(str(c) for c in sorted(cores))
            out.append((name, tag, cls))
    order = {"different": 0, "missing": 1, "equal": 2}
    return sorted(out, key=lambda r: (order.get(r[2], 3), r[0], r[1]))
