import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import run_grid  # noqa: E402
import run_trace_match  # noqa: E402


def test_missing_binary_exits_2_and_names_build_input(tmp_path, capsys):
    missing = tmp_path / 'in' / 'ac_trace'
    rc = run_grid.main([str(tmp_path), '--bin', str(missing), '--out', str(tmp_path / 'out')])
    assert rc == 2
    err = capsys.readouterr().err
    assert str(missing) in err
    assert 'build_ac_trace.py' in err
    assert 'input' in err


def test_present_binary_passes_check(tmp_path):
    binary = tmp_path / 'ac_trace'
    binary.write_text('')
    assert run_grid.missing_binary_message(str(binary)) is None


def test_arm_environment_holds_the_words_only():
    def words(makers, *, board):
        return [f'p={name},{board}' for name in makers]
    assert run_trace_match.arm_environment([], board='BOARD', words=words) == {}
    assert run_trace_match.arm_environment(['ana'], board='BOARD', words=words) == {'AC_ANA_RESET_MACOS': 'ana,BOARD'}
    assert run_trace_match.arm_environment(['regrst', 'r176'], board='BOARD', words=words) == {
        'AC_REG_RESET_MACOS': 'regrst,BOARD', 'AC_R176_MACOS': 'r176,BOARD'}


def test_chan_setup_groups_share_one_variable():
    assert run_trace_match.chan_setup_makers(0) == []
    assert run_trace_match.chan_setup_makers(5) == ['chset1', 'chset4']
    makers = run_trace_match.chan_setup_makers(7)
    assert makers == ['chset1', 'chset2', 'chset4']
    env = run_trace_match.arm_environment(makers, board='BOARD', words=lambda m, board: ['p=7,1'] * len(m))
    assert env == {'AC_CHAN_SETUP_MACOS': '7,1'}


def test_arm_variables_are_the_ones_that_ac_trace_reads():
    text = (pathlib.Path(__file__).resolve().parents[1] / 'unit' / 'phy_ac_test.c').read_text()
    for name in [*run_trace_match.ARM_VARIABLES.values(), *run_trace_match.RADIO_65D,
                 *run_trace_match.RESET_INIT, *run_trace_match.PHY0020, *run_trace_match.LUT80]:
        assert f'b43_test_env_words("{name}"' in text


def test_steps_run_grid_then_count_scope_on_its_output():
    steps = run_trace_match.build_steps('BOARD', out_dir='/o', fw='/fw')
    assert len(steps) == 2
    assert steps[0][1].endswith('run_grid.py')
    assert steps[0][2:] == ['BOARD', '--out', '/o', '--fw', '/fw']
    assert steps[1][1].endswith('count_scope.py')
    assert steps[1][2] == '/o/scope.tsv'
