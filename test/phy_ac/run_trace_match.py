"""Runs the macOS trace match on mbp and prints the counts per stage (#136).

The job runs after a build job of build_ac_trace.py; ac_trace comes from $AJOB_IN_DIR.
--ana-reset turns the #175 arm on, --reg-reset and --r176 the two arms of #176. The
words go to ac_trace in the environment, not in a command line or a log.
"""
import argparse
import os
import pathlib
import subprocess
import sys

import load_arm_args

HERE = pathlib.Path(__file__).resolve().parent
BOARD_DEFAULT = '/home/kang/repos/b43-next-traces/bcm43602-rev1/macbook-pro-2015'

# Maker of load_arm_args.py: the variable that ac_trace reads (test/unit/phy_ac_test.c).
ARM_VARIABLES = {'ana': 'AC_ANA_RESET_MACOS', 'regrst': 'AC_REG_RESET_MACOS', 'r176': 'AC_R176_MACOS'}


def build_steps(board: str, *, out_dir: str, fw: str) -> list[list[str]]:
    """Returns the two commands: run_grid.py, then count_scope.py on its scope.tsv."""
    return [
        [sys.executable, str(HERE / 'run_grid.py'), board, '--out', out_dir, '--fw', fw],
        [sys.executable, str(HERE / 'count_scope.py'), str(pathlib.Path(out_dir) / 'scope.tsv')],
    ]


def arm_environment(makers: list[str], *, board: str, words=load_arm_args.maker_words) -> dict[str, str]:
    """The environment that turns the arms of ac_trace on."""
    return {ARM_VARIABLES[name]: word.split('=', 1)[1] for name, word in zip(makers, words(makers, board=board))}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n', maxsplit=1)[0])
    ap.add_argument('board', nargs='?', default=BOARD_DEFAULT)
    ap.add_argument('--out', default=os.environ.get('AJOB_OUT_DIR', ''))
    ap.add_argument('--fw', default='/lib/firmware')
    for option, maker, text in (('--ana-reset', 'ana', '#175 arm'), ('--reg-reset', 'regrst', 'first #176 arm'),
                                ('--r176', 'r176', 'second #176 arm (0x0176 by band and width)')):
        ap.add_argument(option, dest='makers', action='append_const', const=maker, help=f'run with the {text} on')
    a = ap.parse_args()
    if not a.out:
        print('run_trace_match: no --out and no AJOB_OUT_DIR', file=sys.stderr)
        return 2
    env = os.environ | arm_environment(a.makers or [], board=a.board)
    for cmd in build_steps(a.board, out_dir=a.out, fw=a.fw):
        r = subprocess.run(cmd, env=env, check=False)
        if r.returncode != 0:
            return r.returncode
    return 0


if __name__ == '__main__':
    sys.exit(main())
