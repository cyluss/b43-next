import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import run_trace_match  # noqa: E402


def test_steps_run_grid_then_count_scope_on_its_output():
    steps = run_trace_match.build_steps('BOARD', out_dir='/o', fw='/fw')
    assert len(steps) == 2
    assert steps[0][1].endswith('run_grid.py')
    assert steps[0][2:] == ['BOARD', '--out', '/o', '--fw', '/fw']
    assert steps[1][1].endswith('count_scope.py')
    assert steps[1][2] == '/o/scope.tsv'
