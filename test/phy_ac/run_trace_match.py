"""Runs the macOS trace match on mbp and prints the counts per stage (#136).

The job runs after a build job of build_ac_trace.py; ac_trace comes from $AJOB_IN_DIR.
--ana-reset turns the #175 arm on. The words go to ac_trace in the environment, not
in a command line or a log.
"""
import argparse
import os
import pathlib
import subprocess
import sys

import load_arm_args

HERE = pathlib.Path(__file__).resolve().parent
BOARD_DEFAULT = '/home/kang/repos/b43-next-traces/bcm43602-rev1/macbook-pro-2015'


def build_steps(board: str, *, out_dir: str, fw: str) -> list[list[str]]:
    """Returns the two commands: run_grid.py, then count_scope.py on its scope.tsv."""
    return [
        [sys.executable, str(HERE / 'run_grid.py'), board, '--out', out_dir, '--fw', fw],
        [sys.executable, str(HERE / 'count_scope.py'), str(pathlib.Path(out_dir) / 'scope.tsv')],
    ]


def ana_environment(board: str, *, words=load_arm_args.maker_words) -> dict[str, str]:
    """The environment that turns the #175 arm of ac_trace on."""
    return {'AC_ANA_RESET_MACOS': words(['ana'], board=board)[0].split('=', 1)[1]}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n', maxsplit=1)[0])
    ap.add_argument('board', nargs='?', default=BOARD_DEFAULT)
    ap.add_argument('--out', default=os.environ.get('AJOB_OUT_DIR', ''))
    ap.add_argument('--fw', default='/lib/firmware')
    ap.add_argument('--ana-reset', action='store_true', help='run with the #175 arm on')
    a = ap.parse_args()
    if not a.out:
        print('run_trace_match: no --out and no AJOB_OUT_DIR', file=sys.stderr)
        return 2
    env = os.environ | (ana_environment(a.board) if a.ana_reset else {})
    for cmd in build_steps(a.board, out_dir=a.out, fw=a.fw):
        r = subprocess.run(cmd, env=env, check=False)
        if r.returncode != 0:
            return r.returncode
    return 0


if __name__ == '__main__':
    sys.exit(main())
