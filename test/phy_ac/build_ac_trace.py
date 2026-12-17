"""Builds ../unit/ac_trace on a build host and copies it to $AJOB_OUT_DIR (#128)."""
import os
import pathlib
import shutil
import subprocess

UNIT = pathlib.Path(__file__).resolve().parent.parent / 'unit'


def main():
    out = pathlib.Path(os.environ['AJOB_OUT_DIR'])
    out.mkdir(parents=True, exist_ok=True)
    subprocess.run(['make', '-s', '-C', str(UNIT), 'ac_trace'], check=True)
    shutil.copy2(UNIT / 'ac_trace', out / 'ac_trace')
    print('ac_trace built')


if __name__ == '__main__':
    main()
