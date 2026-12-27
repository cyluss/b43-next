"""Builds ../unit/ac_trace on a build host (#128).

$AJOB_OUT_DIR gets ac_trace and the scripts of this folder, so that a second
job with a traces checkout can run run_grid.py on the same host.
"""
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
    for script in pathlib.Path(__file__).resolve().parent.glob('*.py'):
        shutil.copy2(script, out / script.name)
    print('ac_trace built')


if __name__ == '__main__':
    main()
