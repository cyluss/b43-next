"""Scores the AC-PHY port against the four macOS grid captures (#128).

  python3 run_grid.py BOARD_DIR [--bin AC_TRACE] [--out DIR] [--fw DIR]

BOARD_DIR is bcm43602-rev1/macbook-pro-2015 of a b43-next-traces checkout. It
has srom.txt (words 0-255, MAC words 0) and the captures. Words 256-511 come
from the chipcommon reads of the first boot phase. AC_TRACE is ../unit/ac_trace, see
build_ac_trace.py. --fw is B43_FW_DIR, empty by default.

The port runs once on channel 1 at 20 MHz for the init stage, and once for
each cell for the move stage. Its reads come from the first macOS range of
the same stage. It is cut at our first MAC enable. A register that the port
writes only after the cut is missing, with a late class in late.tsv (#193).
Only counts are printed.
"""
import argparse
import collections
import os
import pathlib
import re
import shutil
import subprocess
import sys

import equiv
import grid
import srom_public

# folder, channel, width, chanspec
CELLS = (('vfio-sta-2g6-20', 6, 20, 0x1006), ('vfio-sta-5g36-40', 40, 40, 0xd926),
         ('vfio-sta-5g36-80', 36, 80, 0xe02a), ('vfio-sta-5g149-80', 149, 80, 0xe09b))
GROUPS = {'5 GHz': {c[0] for c in CELLS if c[1] > 14}, '80 MHz': {c[0] for c in CELLS if c[2] == 80}}
HERE = pathlib.Path(__file__).resolve().parent


def srom_words(text):
    """{word: value} of the srom.txt of the traces repository (0xBYTE_OFFSET: 8 words)."""
    words = {}
    for m in re.finditer(r'^0x([0-9a-f]+):((?:\s+[0-9a-f]{4})+)\s*$', text, re.M):
        for i, w in enumerate(m[2].split()):
            words[int(m[1], 16) // 2 + i] = int(w, 16)
    return words


def phase_file(board, cell, phase):
    return str(board / 'traces' / cell / f'vfio-{phase}-redacted-ops.txt.gz')


def write_oracle(path, ops, chanspec=None):
    """The ops of the first macOS range of a stage, as the read source."""
    lines = list(equiv._lines(ops))
    start, end = grid.find_ranges(lines, chanspec)[0]
    with open(path, 'w') as f:
        f.writelines(ln for ln in lines if (n := grid.NUMBER.search(ln)) and start <= int(n[1]) <= end)


def missing_binary_message(binary):
    """None when binary exists, else the stderr line that names the missing build input (#182)."""
    if os.path.isfile(binary):
        return None
    return (f'run_grid: ac_trace not found at {binary!r}. The job needs an input build job: '
            'submit test/phy_ac/build_ac_trace.py first, then this job with --input-job <build job>')


def executable_copy(binary, out):
    """A copy of binary in out with the execute bit, which a copy from a build host does not keep."""
    path = out / 'ac_trace'
    shutil.copyfile(binary, path)
    path.chmod(0o755)
    return str(path)


def run_port(a, *, name, channel, width, oracle):
    env = dict(os.environ, B43_FW_DIR=a.fw, B43_SROM=str(a.out / 'srom.txt'), AC_READ_ORACLE=str(oracle),
               AC_CHANNEL=str(channel), AC_BW=str(width), AC_FIRST_INIT='1')
    raw, cut = a.out / f'{name}.full.trace', a.out / f'{name}.trace'
    with open(raw, 'w') as out, open(a.out / f'{name}.err', 'w') as err:
        rc = subprocess.run([a.bin, 'full', 'bcm43602'], env=env, stdout=out, stderr=err, check=False).returncode
    print(f'== {name}: ac_trace exit {rc}', flush=True)
    subprocess.run([sys.executable, str(HERE / 'cut_port.py'), str(raw), str(cut)], check=True)
    return rc, str(cut), str(raw)


def write_late(path, results):
    """One row per missing register with its late class in each stage (- means not missing there)."""
    rows = ['\t'.join(('kind', 'addr', *results))]
    for k in sorted(set().union(*(r['late_by_reg'] for r in results.values()))):
        rows.append('\t'.join((k[0], f'{k[1]:#06x}', *(r['late_by_reg'].get(k, '-') for r in results.values()))))
    path.write_text('\n'.join(rows) + '\n')


def write_scope(path, results):
    """Prints how many registers differ in which captures. path gets one row
    per register with its class in each stage (- means not invariant there)."""
    counts = collections.Counter()
    rows = ['\t'.join(('kind', 'addr', 'different', 'missing', *results))]
    for kind, addr in sorted(set().union(*(r['by_reg'] for r in results.values()))):
        stages = {s: r['by_reg'][kind, addr] for s, r in results.items() if (kind, addr) in r['by_reg']}
        scopes = [grid.scope(stages, cls, GROUPS) for cls in ('different', 'missing')]
        counts.update((cls, s) for cls, s in zip(('different', 'missing'), scopes) if s)
        if any(scopes):
            rows.append('\t'.join((kind, f'{addr:#06x}', *(s or '-' for s in scopes), *(stages.get(s, '-') for s in results))))
    path.write_text('\n'.join(rows) + '\n')
    print('registers by scope:')
    for (cls, name), n in sorted(counts.items()):
        print(f'  {cls}, {name}: {n}')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n', maxsplit=1)[0])
    ap.add_argument('board', type=pathlib.Path)
    ap.add_argument('--bin', default=os.path.join(os.environ.get('AJOB_IN_DIR', ''), 'ac_trace'))
    ap.add_argument('--out', default=os.environ.get('AJOB_OUT_DIR'), type=pathlib.Path)
    ap.add_argument('--fw', default='')
    a = ap.parse_args(argv)
    if a.out is None:
        ap.error('--out is needed outside a job')
    if (msg := missing_binary_message(a.bin)) is not None:
        print(msg, file=sys.stderr)
        return 2
    a.out.mkdir(parents=True, exist_ok=True)
    a.bin = executable_copy(a.bin, a.out)
    words =srom_words((a.board / 'srom.txt').read_text())
    words |= srom_public.public_words(equiv._lines(phase_file(a.board, CELLS[0][0], 'boot')))
    print(f'srom words {len(words)}')
    if len(words) != srom_public.WORDS:
        return 1
    (a.out / 'srom.txt').write_text(srom_public.image(words))
    failed = 0

    oracle = a.out / 'init.ops'
    write_oracle(oracle, phase_file(a.board, CELLS[0][0], 'boot'))
    rc, port, full = run_port(a, name='init', channel=1, width=20, oracle=oracle)
    failed += rc != 0
    files = [phase_file(a.board, c[0], p) for c in CELLS for p in ('boot', 'sta')]
    results = {'init': grid.score(port, files, full_trace=full)}
    grid.report('init', results['init'])
    grid.report_late(results['init'])
    grid.report_excluded(results['init'])

    for cell, channel, width, chanspec in CELLS:
        ops = phase_file(a.board, cell, 'sta')
        oracle = a.out / f'{cell}.ops'
        write_oracle(oracle, ops, chanspec)
        rc, port, full = run_port(a, name=cell, channel=channel, width=width, oracle=oracle)
        failed += rc != 0
        results[cell] = grid.score(port, [ops], chanspec, full_trace=full)
        grid.report('move', results[cell])
        grid.report_late(results[cell])
        grid.report_excluded(results[cell])
    grid.report_stable(results)
    write_scope(a.out / 'scope.tsv', results)
    write_late(a.out / 'late.tsv', results)
    return 1 if failed else 0


if __name__ == '__main__':
    raise SystemExit(main())
