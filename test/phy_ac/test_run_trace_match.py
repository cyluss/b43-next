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


def test_ana_reset_environment_holds_the_words_only():
    env = run_trace_match.ana_environment('BOARD', words=lambda makers, board: [f'p={makers[0]},{board}'])
    assert env == {'AC_ANA_RESET_MACOS': 'ana,BOARD'}


def test_steps_run_grid_then_count_scope_on_its_output():
    steps = run_trace_match.build_steps('BOARD', out_dir='/o', fw='/fw')
    assert len(steps) == 2
    assert steps[0][1].endswith('run_grid.py')
    assert steps[0][2:] == ['BOARD', '--out', '/o', '--fw', '/fw']
    assert steps[1][1].endswith('count_scope.py')
    assert steps[1][2] == '/o/scope.tsv'
