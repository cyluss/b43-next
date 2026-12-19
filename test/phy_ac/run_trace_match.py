"""Runs the macOS trace match on mbp and prints the counts per stage (#136).

The job runs after a build job of build_ac_trace.py; ac_trace comes from $AJOB_IN_DIR.
--ana-reset turns the #175 arm on, --reg-reset and --r176 the two arms of #176, and
--chan-setup [GROUPS] the #177 arm (group bits 1, 2 and 4, default all), --radio-3c
the #178 arm. --radio-65d (#179, 2.4 GHz only), --reset-init (#166), --phy0020 (#167)
and --lut80 (#229, 80 MHz only) take no word.
The words go to ac_trace in the environment, not in a command line or a log.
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
ARM_VARIABLES = {'ana': 'AC_ANA_RESET_MACOS', 'regrst': 'AC_REG_RESET_MACOS', 'r176': 'AC_R176_MACOS',
                 'r3c': 'AC_RADIO_INIT_3C',
                 **dict.fromkeys(load_arm_args.CHSET, 'AC_CHAN_SETUP_MACOS')}

# The #179 arm has no maker: its argument is 1, and the 5 GHz chip check does not apply to it.
RADIO_65D = {'AC_TXPWR_RADIO_65D': '1'}
# The #166 arm has no maker: its word is in phy_ac.c already (PHY rev 1).
RESET_INIT = {'AC_RESET_INIT_MACOS': '1'}
# The #167 arm has no maker: its word is in phy_ac.c.
PHY0020 = {'AC_PHY0020_MACOS': '1'}
# The #229 arm has no maker: the words come from the SROM.
LUT80 = {'AC_LUT80': '1'}


def build_steps(board: str, *, out_dir: str, fw: str) -> list[list[str]]:
    """Returns the two commands: run_grid.py, then count_scope.py on its scope.tsv."""
    return [
        [sys.executable, str(HERE / 'run_grid.py'), board, '--out', out_dir, '--fw', fw],
        [sys.executable, str(HERE / 'count_scope.py'), str(pathlib.Path(out_dir) / 'scope.tsv')],
    ]


def arm_environment(makers: list[str], *, board: str, words=load_arm_args.maker_words) -> dict[str, str]:
    """The environment that turns the arms of ac_trace on."""
    return {ARM_VARIABLES[name]: word.split('=', 1)[1] for name, word in zip(makers, words(makers, board=board))}


def chan_setup_makers(groups: int) -> list[str]:
    """The maker names of the #177 group bits."""
    return [name for name, bit in load_arm_args.CHSET.items() if groups & bit]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n', maxsplit=1)[0])
    ap.add_argument('board', nargs='?', default=BOARD_DEFAULT)
    ap.add_argument('--out', default=os.environ.get('AJOB_OUT_DIR', ''))
    ap.add_argument('--fw', default='/lib/firmware')
    for option, maker, text in (('--ana-reset', 'ana', '#175 arm'), ('--reg-reset', 'regrst', 'first #176 arm'),
                                ('--r176', 'r176', 'second #176 arm (0x0176 by band and width)'),
                                ('--radio-3c', 'r3c', '#178 arm')):
        ap.add_argument(option, dest='makers', action='append_const', const=maker, help=f'run with the {text} on')
    ap.add_argument('--chan-setup', metavar='GROUPS', type=int, nargs='?', choices=range(8), const=7, default=0,
                    help='run with these groups of the #177 arm on (bits 1, 2 and 4, default 7)')
    ap.add_argument('--radio-65d', action='store_true', help='run with the #179 arm on (2.4 GHz)')
    ap.add_argument('--reset-init', action='store_true', help='run with the #166 arm on')
    ap.add_argument('--phy0020', action='store_true', help='run with the #167 arm on')
    ap.add_argument('--lut80', action='store_true', help='run with the #229 arm on (80 MHz)')
    a = ap.parse_args()
    if not a.out:
        print('run_trace_match: no --out and no AJOB_OUT_DIR', file=sys.stderr)
        return 2
    env = os.environ | arm_environment([*(a.makers or []), *chan_setup_makers(a.chan_setup)], board=a.board)
    env |= RADIO_65D if a.radio_65d else {}
    env |= RESET_INIT if a.reset_init else {}
    env |= PHY0020 if a.phy0020 else {}
    env |= LUT80 if a.lut80 else {}
    for cmd in build_steps(a.board, out_dir=a.out, fw=a.fw):
        r = subprocess.run(cmd, env=env, check=False)
        if r.returncode != 0:
            return r.returncode
    return 0


if __name__ == '__main__':
    sys.exit(main())
