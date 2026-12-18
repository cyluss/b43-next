"""Gives an arm's module arguments from the make_*_arg.py tools (#157).

  python3 load_arm_args.py --mode words --makers tpc80,clip [--board DIR]
  python3 load_arm_args.py --mode check --makers tpc80,clip --params-dir DIR

A maker name NAME runs test/phy_ac/make_NAME_arg.py on the public captures.
--mode words prints the name=value words on one line, for the module load
line only. The caller must not log or store this line.
--mode check runs the makers again, reads DIR/<name> for each argument and
prints "arm_arg <name>: pass" or "arm_arg <name>: fail". It never prints a
value. Exit 1 when one parameter fails or a maker fails.
"""
import argparse
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
BOARD_DEFAULT = '/home/kang/repos/b43-next-traces/bcm43602-rev1/macbook-pro-2015'
MAKERS = ('tpc80', 'r08ec', 'r33', 'clip')


def maker_path(name):
    if name not in MAKERS:
        raise ValueError(f'unknown maker {name!r}, use one of {", ".join(MAKERS)}')
    return HERE / f'make_{name}_arg.py'


def maker_names(text):
    return [m for m in (text or '').split(',') if m]


def maker_words(makers, *, board=BOARD_DEFAULT, run=subprocess.run):
    """The name=value words of all makers. Raises RuntimeError on a maker failure."""
    words = []
    for name in makers:
        r = run([sys.executable, str(maker_path(name)), str(board)],
                capture_output=True, text=True, check=False)
        got = r.stdout.split()
        if r.returncode != 0 or len(got) != 1 or '=' not in got[0]:
            raise RuntimeError(f'maker {name} failed (exit {r.returncode})')
        words.append(got[0])
    return words


def load_words(base, *, makers, board=BOARD_DEFAULT, run=subprocess.run):
    """The module load words of one arm: base, then the makers' words."""
    return list(base) + maker_words(makers, board=board, run=run)


def same_value(want, have):
    try:
        return int(want, 0) == int(have, 0)
    except ValueError:
        return want == have


def check_words(words, *, params_dir):
    """[(name, ok)] for each name=value word, read back from params_dir."""
    out = []
    for word in words:
        name, want = word.split('=', 1)
        p = pathlib.Path(params_dir) / name
        try:
            have = p.read_text().strip()
        except OSError:
            out.append((name, False))
            continue
        out.append((name, same_value(want, have)))
    return out


def main(argv=None, *, run=subprocess.run):
    ap = argparse.ArgumentParser(description=__doc__.split('\n', maxsplit=1)[0])
    ap.add_argument('--mode', choices=('words', 'check'), required=True)
    ap.add_argument('--makers', required=True)
    ap.add_argument('--board', default=BOARD_DEFAULT)
    ap.add_argument('--params-dir', default='/sys/module/b43_next/parameters')
    a = ap.parse_args(argv)
    try:
        words = load_words([], makers=maker_names(a.makers), board=a.board, run=run)
    except (RuntimeError, ValueError) as e:
        print(e, file=sys.stderr)
        return 1
    if a.mode == 'words':
        print(' '.join(words))
        return 0
    rc = 0
    for name, ok in check_words(words, params_dir=a.params_dir):
        print(f'arm_arg {name}: {"pass" if ok else "fail"}')
        rc = rc or (0 if ok else 1)
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
