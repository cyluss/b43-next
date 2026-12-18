import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import load_arm_args  # noqa: E402
import make_ana_arg  # noqa: E402
import make_chset_arg  # noqa: E402
import make_regrst_arg  # noqa: E402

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


def test_chset_names_give_one_argument_with_their_groups():
    calls = []
    run = fake_run({'make_chset_arg.py': (0, 'bcm43602_chan_setup_macos=5,1\n'), 'make_clip_arg.py': (0, 'c=1\n')}, calls)
    words = load_arm_args.load_words(BASE, makers=['chset1', 'clip', 'chset4'], board='B', run=run)
    assert words == BASE + ['bcm43602_chan_setup_macos=5,1', 'c=1']
    assert [cmd[2:] for cmd in calls] == [['B', '--groups', '5'], ['B']]


# Made-up argument words and a made-up chip state that has all of their fields.
CHSET_WORD = [7] + [0x0680 + n for n in range(len(make_chset_arg.WORDS))]
CHIP_WORDS = {'tpc80': 0x2b1c, 'r08ec': 0x000d, 'r33': 0x15071, 'clip': 0x0110, 'lpf49': 0x15a5a,
              'afe728': 0x11000, 'ana': [0x0100 + n for n in range(len(make_ana_arg.WRITES))],
              'regrst': [0x0540 + n for n in range(len(make_regrst_arg.REGS))], 'r176': [0x0541, 0x0563],
              **dict.fromkeys(load_arm_args.CHSET, CHSET_WORD), 'r3c': 1}
CHIP_ON = {('PHY', 0x0070): 0xe100, ('PHY', 0x0071): 0x031c, ('PHY', 0x1641): 0x7f2b,
           ('RAD', 0x08ec): 0x0f5e,
           ('RAD', 0x0033): 0x5e7f, ('RAD', 0x0233): 0x5071, ('RAD', 0x0433): 0x5071,
           ('PHY', 0x02f3): 0x00f7, ('PHY', 0x02f7): 0x0010,
           ('RAD', 0x0049): 0x5a5a, ('RAD', 0x0249): 0x5a5a, ('RAD', 0x0449): 0x5a5a,
           ('RAD', 0x003c): 0x0502, ('RAD', 0x023c): 0x0003, ('RAD', 0x043c): 0xfffe,
           ('PHY', 0x0728): 0x1001, ('PHY', 0x0928): 0x9002, ('PHY', 0x0b28): 0xd7ff}
# The chip keeps the last word of a register that the block writes more than once.
CHIP_ON |= {('PHY', addr): word for addr, word in zip(make_ana_arg.WRITES, CHIP_WORDS['ana'])}
CHIP_ON |= {('PHY', addr): word for addr, word in zip(make_regrst_arg.REGS, CHIP_WORDS['regrst'])}
CHIP_ON['PHY', 0x0176] = CHIP_WORDS['r176'][1]
# On 5 GHz at 80 MHz. Of 0x0363 only the bits of the band count.
CHIP_ON |= {('PHY', 0x1749): CHSET_WORD[1], ('PHY', 0x0363): CHSET_WORD[4] ^ 0xff78,
            ('PHY', 0x16db): CHSET_WORD[5], ('PHY', 0x0d32): CHSET_WORD[8]}
R176_OFF = {('PHY', 0x0176): CHIP_WORDS['r176'][0]}


def chip_lines(on, state):
    return load_arm_args.chip_lines(CHIP_WORDS, on=on, read=lambda kind, addr: state[kind, addr])


def test_chip_arm_on_needs_all_fields():
    lines, ok = chip_lines(list(CHIP_WORDS), CHIP_ON)
    assert ok
    assert lines == ['arm_chip tpc80 on equal=3 of 3: pass', 'arm_chip r08ec on equal=2 of 2: pass',
                     'arm_chip r33 on equal=3 of 3: pass', 'arm_chip clip on equal=2 of 2: pass',
                     'arm_chip lpf49 on equal=3 of 3: pass', 'arm_chip afe728 on equal=3 of 3: pass',
                     'arm_chip ana on equal=13 of 13: pass', 'arm_chip regrst on equal=10 of 10: pass',
                     'arm_chip r176 on equal=2 of 2: pass', 'arm_chip chset1 on equal=1 of 1: pass',
                     'arm_chip chset2 on equal=2 of 2: pass', 'arm_chip chset4 on equal=1 of 1: pass',
                     'arm_chip r3c on equal=3 of 3: pass']


def test_chip_arm_on_with_one_wrong_field_fails():
    lines, ok = chip_lines(['tpc80', 'r08ec', 'r33', 'clip'], CHIP_ON | {('RAD', 0x0233): 0x4071})
    assert not ok
    assert lines[2] == 'arm_chip r33 on equal=2 of 3: fail'


def test_chip_arm_off_must_differ():
    state = CHIP_ON | {('PHY', 0x0070): 0xe500, ('RAD', 0x08ec): 0x0f5f, ('RAD', 0x0033): 0, ('PHY', 0x02f3): 0,
                       ('PHY', 0x0728): 0} | R176_OFF
    lines, ok = chip_lines([], state)
    assert ok
    assert lines[0] == 'arm_chip tpc80 off equal=2 of 3: pass'
    lines, ok = chip_lines([], state | {('PHY', 0x02f3): 0x0010})
    assert not ok
    assert lines[3] == 'arm_chip clip off equal=2 of 2: fail'


def test_chip_lpf49_on_compares_the_whole_register_of_each_core():
    lines, ok = chip_lines(['tpc80', 'r08ec', 'r33', 'clip', 'lpf49'], CHIP_ON | {('RAD', 0x0449): 0x5a5b})
    assert not ok
    assert lines[4] == 'arm_chip lpf49 on equal=2 of 3: fail'


def test_chip_lpf49_off_and_equal_is_a_note_for_the_other_arms():
    others = ['tpc80', 'r08ec', 'r33', 'clip', 'afe728', 'r176']
    lines, ok = chip_lines(others, CHIP_ON)
    assert ok
    assert lines[4] == 'arm_chip lpf49 off equal=3 of 3: note (arm off has the capture value)'
    lines, ok = chip_lines(others, CHIP_ON | {('RAD', 0x0049): 0})
    assert ok
    assert lines[4] == 'arm_chip lpf49 off equal=2 of 3: pass'


def test_chip_afe728_on_lets_lpf49_follow_or_not():
    # The four other arms are off and differ. Only afe728 is on.
    state = CHIP_ON | {('PHY', 0x0070): 0xe500, ('RAD', 0x08ec): 0x0f5f, ('RAD', 0x0033): 0, ('PHY', 0x02f3): 0} | R176_OFF
    lines, ok = chip_lines(['afe728'], state)
    assert ok
    assert lines[4:6] == ['arm_chip lpf49 off equal=3 of 3: note (arm off has the capture value)',
                          'arm_chip afe728 on equal=3 of 3: pass']
    lines, ok = chip_lines(['afe728'], state | {('RAD', a): 0 for a in (0x0049, 0x0249, 0x0449)})
    assert ok
    assert lines[4] == 'arm_chip lpf49 off equal=0 of 3: pass'


def test_chip_afe728_checks_its_field_only_and_is_strict_when_off():
    lines, ok = chip_lines(list(CHIP_WORDS), CHIP_ON | {('PHY', 0x0b28): 0xc7ff})
    assert not ok
    assert lines[5] == 'arm_chip afe728 on equal=2 of 3: fail'
    lines, ok = chip_lines(['tpc80', 'r08ec', 'r33', 'clip', 'lpf49'], CHIP_ON)
    assert not ok
    assert lines[5] == 'arm_chip afe728 off equal=3 of 3: fail'


def test_chip_ana_compares_the_last_word_of_each_register():
    lines, ok = chip_lines(list(CHIP_WORDS), CHIP_ON | {('PHY', 0x17d4): CHIP_WORDS['ana'][1]})
    assert not ok
    assert lines[6] == 'arm_chip ana on equal=12 of 13: fail'
    lines, ok = chip_lines(['tpc80', 'r08ec', 'r33', 'clip', 'lpf49', 'afe728', 'r176'], CHIP_ON)
    assert ok
    assert lines[6] == 'arm_chip ana off equal=13 of 13: note (arm off has the capture value)'


def test_chip_regrst_and_r176_compare_their_own_bits_of_0176():
    # Only regrst is off: a note. Only r176 is off: its two bits must differ.
    lines, ok = chip_lines([n for n in CHIP_WORDS if n != 'regrst'], CHIP_ON)
    assert ok
    assert lines[7] == 'arm_chip regrst off equal=10 of 10: note (arm off has the capture value)'
    without = [n for n in CHIP_WORDS if n != 'r176']
    lines, ok = chip_lines(without, CHIP_ON)
    assert not ok
    assert lines[8] == 'arm_chip r176 off equal=2 of 2: fail'
    lines, ok = chip_lines(without, CHIP_ON | R176_OFF)
    assert ok
    assert lines[7:9] == ['arm_chip regrst on equal=10 of 10: pass', 'arm_chip r176 off equal=0 of 2: pass']
    lines, ok = chip_lines(list(CHIP_WORDS), CHIP_ON | {('PHY', 0x0176): CHIP_ON['PHY', 0x0176] ^ 0x0400})
    assert not ok
    assert lines[7:9] == ['arm_chip regrst on equal=9 of 10: fail', 'arm_chip r176 on equal=2 of 2: pass']


def test_chip_chset_groups_are_separate():
    # chset2 is on. chset1 is off and differs, and chset4 is off and equal.
    on = [n for n in CHIP_WORDS if n not in ('chset1', 'chset4')]
    lines, ok = chip_lines(on, CHIP_ON | {('PHY', 0x1749): CHSET_WORD[2]})
    assert ok
    assert lines[9:12] == ['arm_chip chset1 off equal=0 of 1: pass', 'arm_chip chset2 on equal=2 of 2: pass',
                         'arm_chip chset4 off equal=1 of 1: note (arm off has the capture value)']
    # The 2.4 GHz word of 0x0363 and the 40 MHz word of 0x0d32 are not the state at 80 MHz.
    lines, ok = chip_lines(list(CHIP_WORDS), CHIP_ON | {('PHY', 0x0363): CHSET_WORD[3], ('PHY', 0x0d32): CHSET_WORD[7]})
    assert not ok
    assert lines[10:12] == ['arm_chip chset2 on equal=1 of 2: fail', 'arm_chip chset4 on equal=0 of 1: fail']


def test_chip_r3c_compares_bit_1_of_each_core():
    lines, ok = chip_lines(list(CHIP_WORDS), CHIP_ON | {('RAD', 0x023c): 0xfffd})
    assert not ok
    assert lines[-1] == 'arm_chip r3c on equal=2 of 3: fail'
    lines, ok = chip_lines([n for n in CHIP_WORDS if n != 'r3c'], CHIP_ON)
    assert ok
    assert lines[-1] == 'arm_chip r3c off equal=3 of 3: note (arm off has the capture value)'


def test_array_argument_compares_each_element(tmp_path):
    # sysfs gives the elements of an array parameter in decimal.
    (tmp_path / 'bcm43602_ana_reset_macos').write_text('16,0,255\n')
    for text, ok in (('0x10,0x0,0xff', True), ('0x10,0x0,0xfe', False), ('0x10,0x0', False)):
        assert load_arm_args.check_words([f'bcm43602_ana_reset_macos={text}'],
                                         params_dir=tmp_path) == [('bcm43602_ana_reset_macos', ok)]


def test_chip_mode_takes_the_array_argument(tmp_path, capsys):
    for name in ('mmio16write', 'mmio16read'):
        (tmp_path / name).write_text('')
    run = fake_run({load_arm_args.maker_path(n).name: (0, f'bcm43602_{n}_macos={",".join(map(hex, v)) if n in load_arm_args.ARRAYS else hex(v)}\n')
                    for n, v in CHIP_WORDS.items()})
    assert load_arm_args.main(['--mode', 'chip', '--makers', 'ana', '--dfs-dir', str(tmp_path)], run=run) == 1
    assert 'arm_chip ana on equal=0 of 13: fail' in capsys.readouterr().out


WORD_STATE = {('PHY', 0x0026): 0x0092, ('PHY', 0x0020): 0}
WORD_LINES = ['chip_word phy_0026: equal', 'chip_word phy_0020: different']
CLEAR_STATE = {('PHY', 0x0460): 0, ('PHY', 0x0410): 0, **WORD_STATE}


def clear_lines(state):
    return load_arm_args.clear_lines(read=lambda kind, addr: state[kind, addr])


def test_chip_clear_passes_when_no_bit_is_set():
    assert clear_lines(CLEAR_STATE) == ['chip_clear phy_0460: pass', 'chip_clear phy_0410: pass']


def test_chip_clear_checks_all_16_bits_and_prints_no_value():
    for bit in range(16):
        assert clear_lines(CLEAR_STATE | {('PHY', 0x0460): 1 << bit}) == [
            'chip_clear phy_0460: fail', 'chip_clear phy_0410: pass']
        assert clear_lines(CLEAR_STATE | {('PHY', 0x0410): 1 << bit}) == [
            'chip_clear phy_0460: pass', 'chip_clear phy_0410: fail']


def test_chip_clear_without_a_read_is_not_a_fail_of_the_register():
    def read(kind, addr):
        raise OSError
    assert load_arm_args.clear_lines(read=read) == [
        'chip_clear phy_0460: note (no read)', 'chip_clear phy_0410: note (no read)']


def chip_main(tmp_path, monkeypatch, *, state, makers=tuple(CHIP_WORDS), failed=()):
    (tmp_path / 'mmio16write').write_text('')
    monkeypatch.setattr(load_arm_args, 'chip_reader', lambda _dir: lambda kind, addr: state[kind, addr])
    run = fake_run({load_arm_args.maker_path(n).name: (
        int(n in failed), f'bcm43602_{n}_macos={",".join(map(hex, v)) if n in load_arm_args.ARRAYS else hex(v)}\n')
                    for n, v in CHIP_WORDS.items()})
    return load_arm_args.main(['--mode', 'chip', '--makers', ','.join(makers), '--dfs-dir', str(tmp_path)], run=run)


def test_chip_clear_fail_keeps_the_arm_check_valid(tmp_path, monkeypatch, capsys):
    # probe-step3.sh makes a run invalid on a nonzero exit code only.
    state = CHIP_ON | WORD_STATE | {('PHY', 0x0460): 1, ('PHY', 0x0410): 1 << 4}
    assert chip_main(tmp_path, monkeypatch, state=state) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[:2] == ['chip_clear phy_0460: fail', 'chip_clear phy_0410: fail']
    assert out[2:4] == WORD_LINES
    assert len(out) == 4 + len(CHIP_WORDS)
    assert all(line.startswith('arm_chip ') and line.endswith(': pass') for line in out[4:])


def test_chip_clear_pass_does_not_hide_an_arm_fail(tmp_path, monkeypatch, capsys):
    state = CHIP_ON | CLEAR_STATE | {('RAD', 0x0233): 0}
    assert chip_main(tmp_path, monkeypatch, state=state) == 1
    assert 'arm_chip r33 on equal=2 of 3: fail' in capsys.readouterr().out


def test_chip_clear_is_printed_when_a_maker_fails(tmp_path, monkeypatch, capsys):
    assert chip_main(tmp_path, monkeypatch, state=CHIP_ON | CLEAR_STATE, failed=('r33',)) == 1
    assert capsys.readouterr().out.splitlines() == [
        'chip_clear phy_0460: pass', 'chip_clear phy_0410: pass', *WORD_LINES]


def test_chip_word_compares_all_16_bits():
    words = {(kind, addr): word for _, kind, addr, word in load_arm_args.WORD_REGISTERS}
    assert load_arm_args.word_lines(read=lambda *key: words[key]) == [
        'chip_word phy_0026: equal', 'chip_word phy_0020: equal']
    for bit in range(16):
        assert load_arm_args.word_lines(read=lambda *key, flip=1 << bit: words[key] ^ flip) == [
            'chip_word phy_0026: different', 'chip_word phy_0020: different']


def test_chip_word_without_a_read_says_so():
    def read(kind, addr):
        raise OSError
    assert load_arm_args.word_lines(read=read) == [
        'chip_word phy_0026: note (no read)', 'chip_word phy_0020: note (no read)']


def test_chip_words_are_the_words_of_the_driver():
    source = (load_arm_args.HERE / '../../b43-next/phy_ac.c').read_text()
    for _, _, addr, word in load_arm_args.WORD_REGISTERS:
        assert source.count(f'b43_phy_write(dev, {addr:#06x}, {word:#06x});') == 1


def test_chip_reader_uses_debugfs_files(tmp_path):
    # A plain file gives back what was written last: here the data register address.
    (tmp_path / 'mmio16write').write_text('')
    (tmp_path / 'mmio16read').write_text('')
    read = load_arm_args.chip_reader(tmp_path)
    assert read('PHY', 0x1641) == 0x3fe
    assert (tmp_path / 'mmio16write').read_text() == '0x3fc 0x0 0x1641\n'
    assert read('RAD', 0x08ec) == 0x3da
    assert (tmp_path / 'mmio16write').read_text() == '0x3d8 0x0 0x08ec\n'


def test_chip_mode_without_debugfs_fails(tmp_path, capsys):
    run = fake_run({})
    rc = load_arm_args.main(['--mode', 'chip', '--makers', '', '--dfs-dir', str(tmp_path / 'none')], run=run)
    assert rc == 1
    assert 'arm_chip' not in capsys.readouterr().out


def test_check_mode_prints_no_value(tmp_path, capsys):
    (tmp_path / 'bcm43602_tpc80_macos').write_text('1\n')
    run = fake_run({'make_tpc80_arg.py': (0, 'bcm43602_tpc80_macos=0x1234\n')})
    rc = load_arm_args.main(['--mode', 'check', '--makers', 'tpc80',
                             '--params-dir', str(tmp_path)], run=run)
    out = capsys.readouterr().out
    assert rc == 1
    assert out == 'arm_arg bcm43602_tpc80_macos: fail\n'
    assert '1234' not in out
