import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import load_arm_args  # noqa: E402

BASE = ['fwpostfix=-1539', 'verbose=3', 'bcm43602_tx=1']


def fake_run(outputs, calls=None):
    def run(cmd, **_kw):
        if calls is not None:
            calls.append(cmd)
        name = pathlib.Path(cmd[1]).name
        code, out = outputs[name]
        return subprocess.CompletedProcess(cmd, code, stdout=out, stderr='')
    return run


def test_arm_without_arguments_keeps_load_words():
    calls = []
    words = load_arm_args.load_words(BASE, makers=[], run=fake_run({}, calls))
    assert words == BASE
    assert calls == []
    assert load_arm_args.maker_names('') == []


def test_arm_with_arguments_adds_maker_words():
    run = fake_run({'make_tpc80_arg.py': (0, 'bcm43602_tpc80_macos=0x1234\n'),
                    'make_clip_arg.py': (0, 'bcm43602_clip_macos=0x5\n')})
    words = load_arm_args.load_words(BASE, makers=['tpc80', 'clip'], board='B', run=run)
    assert words == BASE + ['bcm43602_tpc80_macos=0x1234', 'bcm43602_clip_macos=0x5']


def test_maker_failure_raises():
    run = fake_run({'make_r33_arg.py': (1, '')})
    try:
        load_arm_args.maker_words(['r33'], run=run)
    except RuntimeError:
        return
    raise AssertionError('no error')


def test_unknown_maker_refused():
    try:
        load_arm_args.maker_path('nope')
    except ValueError:
        return
    raise AssertionError('no error')


def test_read_back_pass(tmp_path):
    (tmp_path / 'bcm43602_tpc80_macos').write_text('4660\n')
    assert load_arm_args.check_words(['bcm43602_tpc80_macos=0x1234'],
                                     params_dir=tmp_path) == [('bcm43602_tpc80_macos', True)]


def test_read_back_fail_and_missing(tmp_path):
    (tmp_path / 'bcm43602_tpc80_macos').write_text('0\n')
    got = load_arm_args.check_words(['bcm43602_tpc80_macos=0x1234', 'bcm43602_clip_macos=5'],
                                    params_dir=tmp_path)
    assert got == [('bcm43602_tpc80_macos', False), ('bcm43602_clip_macos', False)]


def test_check_mode_prints_no_value(tmp_path, capsys):
    (tmp_path / 'bcm43602_tpc80_macos').write_text('1\n')
    run = fake_run({'make_tpc80_arg.py': (0, 'bcm43602_tpc80_macos=0x1234\n')})
    rc = load_arm_args.main(['--mode', 'check', '--makers', 'tpc80',
                             '--params-dir', str(tmp_path)], run=run)
    out = capsys.readouterr().out
    assert rc == 1
    assert out == 'arm_arg bcm43602_tpc80_macos: fail\n'
    assert '1234' not in out
