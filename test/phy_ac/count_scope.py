"""Counts register classes per stage in the scope.tsv that run_grid.py writes (#136).

Prints a Markdown table. The output has no addresses and no values.
"""
import argparse
import collections
import pathlib
import sys

CLASSES = ('equal', 'equal-written-bits', 'different', 'missing')
FIRST_STAGE_COLUMN = 4  # kind, addr, different, missing come first


def count(text):
    """Returns (stages, {stage: Counter}, register_count). '-' cells are not counted."""
    lines = [ln for ln in text.splitlines() if ln.strip()]
    stages = lines[0].split('\t')[FIRST_STAGE_COLUMN:]
    counts = {s: collections.Counter() for s in stages}
    for ln in lines[1:]:
        cells = ln.split('\t')[FIRST_STAGE_COLUMN:]
        for stage, cell in zip(stages, cells):
            if cell != '-':
                counts[stage][cell] += 1
    return stages, counts, len(lines) - 1


def render(text):
    stages, counts, register_count = count(text)
    out = ['| stage | ' + ' | '.join(CLASSES) + ' |', '|---' * (len(CLASSES) + 1) + '|']
    for s in stages:
        out.append(f'| {s} | ' + ' | '.join(str(counts[s][c]) for c in CLASSES) + ' |')
    out.append('')
    out.append(f'registers: {register_count}')
    return '\n'.join(out)


def missing_every(text):
    """Returns (kind, addr) of the registers whose missing column is 'every stage' (#161)."""
    lines = [ln for ln in text.splitlines() if ln.strip()]
    out = []
    for ln in lines[1:]:
        cells = ln.split('\t')
        if cells[3] == 'every stage':
            out.append((cells[0], cells[1]))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n', maxsplit=1)[0])
    ap.add_argument('scope', type=pathlib.Path)
    ap.add_argument('--list-missing-every', action='store_true',
                    help='print kind and address of registers missing in every stage (no values)')
    a = ap.parse_args(argv)
    text = a.scope.read_text()
    if a.list_missing_every:
        for kind, addr in missing_every(text):
            print(f'{kind}\t{addr}')
        return 0
    print(render(text))
    return 0


if __name__ == '__main__':
    sys.exit(main())
