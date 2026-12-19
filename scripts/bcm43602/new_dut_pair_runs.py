#!/usr/bin/env python3
"""Writes a short list of runs in which each legal pair of settings occurs (#267).

Usage: python3 new_dut_pair_runs.py [--model FILE] [--seed N] [--grid [--add ARG]]
--grid prints the GRID value for run-grid.sh, without the held-out runs. --add puts
a module argument into each arm.

The model has the PICT format, with the small part that pairs.pict uses:
"name: value, value" and IF [a] = "x" THEN [b] = "y"; (or <>). Two comment forms
are read too: "#@default" and "#@holdout", each with one value for each setting.
The output is a table with tabs. Held-out runs come last and are not for tuning.
"""
import argparse
import itertools
import pathlib
import random
import re
import sys

RULE = re.compile(r'IF \[(\w+)\] = "(\w+)" THEN \[(\w+)\] (=|<>) "(\w+)";$')


def model_read(text):
    """The settings, the rules, the default run and the held-out runs."""
    settings, rules, default, holdout = {}, [], None, []
    for line in map(str.strip, text.splitlines()):
        if line.startswith("#@"):
            kind, *values = line[2:].split()
            if len(values) != len(settings):
                raise ValueError(f"not one value for each setting: {line}")
            if kind == "default":
                default = tuple(values)
            elif kind == "holdout":
                holdout.append(tuple(values))
            else:
                raise ValueError(f"unknown line: {line}")
        elif not line or line.startswith("#"):
            continue
        elif m := RULE.match(line):
            rules.append(m.groups())
        elif ":" in line and not line.startswith("IF"):
            name, values = line.split(":", 1)
            settings[name.strip()] = [v.strip() for v in values.split(",")]
        else:
            raise ValueError(f"unknown line: {line}")
    return settings, rules, default, holdout


def legal_runs(settings, rules):
    """All combinations that the rules allow."""
    names = list(settings)
    for run in itertools.product(*settings.values()):
        at = dict(zip(names, run))
        if all(at[a] != x or (at[b] == y) == (op == "=") for a, x, b, op, y in rules):
            yield run


def pairs_of(run):
    return set(itertools.combinations(enumerate(run), 2))


def runs_select(legal, seed):
    """A run for each step that adds the most new pairs; the seed breaks ties."""
    order = list(legal)
    random.Random(seed).shuffle(order)
    left = set().union(*map(pairs_of, order))
    chosen = []
    while left:
        best = max(order, key=lambda run: len(pairs_of(run) & left))
        chosen.append(best)
        left -= pairs_of(best)
    return chosen


def table(text, seed):
    """The rows: kind, then one value for each setting."""
    settings, rules, default, holdout = model_read(text)
    legal = list(legal_runs(settings, rules))
    if default not in legal:
        raise ValueError("the default is not a legal run")
    for run in holdout:
        if run in legal:
            raise ValueError(f"held-out run is also a pair run: {' '.join(run)}")
    pairs = [("pair", *run) for run in runs_select(legal, seed)]
    middle = len(pairs) // 2
    base = ("default", *default)
    rows = [base, *pairs[:middle], base, *pairs[middle:], base]
    return [("kind", *settings), *rows, *(("holdout", *run) for run in holdout)]


def grid_line(rows, add):
    """The arms d1, p1 ... for run-grid.sh."""
    count, arms = {"default": 0, "pair": 0}, []
    for kind, *values in rows[1:]:
        if kind not in count:
            continue
        count[kind] += 1
        at = dict(zip(rows[0][1:], values))
        items = [f"ap:{at['channel']}-{at['width']}", f"ps:{at['power_save']}",
                 f"bcm43602_tx_2ss_mcs_max={at['mcs_max']}", *add]
        arms.append(f"{kind[0]}{count[kind]}={','.join(items)}")
    return "/".join(arms)


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--model", type=pathlib.Path, default=pathlib.Path(__file__).with_name("pairs.pict"))
    p.add_argument("--seed", type=int, default=267)
    p.add_argument("--grid", action="store_true")
    p.add_argument("--add", action="append", default=[])
    a = p.parse_args()
    if a.grid:
        print(grid_line(table(a.model.read_text(), a.seed), a.add))
        return 0
    for row in table(a.model.read_text(), a.seed):
        print(*row, sep="\t")
    return 0


if __name__ == "__main__":
    sys.exit(main())
