"""Tests of count_scope.py with a made-up scope.tsv (#136)."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import count_scope  # noqa: E402

SCOPE = '\n'.join((
    'kind\taddr\tdifferent\tmissing\tzeta\talpha',
    'PHY\t0x0001\tall\t-\tequal\tdifferent',
    'PHY\t0x0002\t-\tall\tmissing\t-',
    'RAD\t0x0003\t-\t-\tequal-written-bits\tequal',
)) + '\n'


def test_counts_per_stage():
    stages, counts, n = count_scope.count(SCOPE)
    assert n == 3
    assert counts['zeta'] == {'equal': 1, 'missing': 1, 'equal-written-bits': 1}
    assert counts['alpha'] == {'different': 1, 'equal': 1}


def test_dash_not_counted():
    _, counts, _ = count_scope.count(SCOPE)
    assert '-' not in counts['alpha']
    assert sum(counts['alpha'].values()) == 2


def test_stage_order_from_header():
    stages, _, _ = count_scope.count(SCOPE)
    assert stages == ['zeta', 'alpha']
    lines = count_scope.render(SCOPE).splitlines()
    assert lines[2] == '| zeta | 1 | 1 | 0 | 1 |'
    assert lines[3] == '| alpha | 1 | 0 | 1 | 0 |'
    assert lines[-1] == 'registers: 3'


def test_main_exit_zero(tmp_path, capsys):
    p = tmp_path / 'scope.tsv'
    p.write_text(SCOPE)
    assert count_scope.main([str(p)]) == 0
    assert '0x0001' not in capsys.readouterr().out


def test_list_missing_every(tmp_path, capsys):
    text = SCOPE + 'RAD\t0x0004\t-\tevery stage\t-\tmissing\n'
    assert count_scope.missing_every(text) == [('RAD', '0x0004')]
    p = tmp_path / 'scope.tsv'
    p.write_text(text)
    assert count_scope.main([str(p), '--list-missing-every']) == 0
    assert capsys.readouterr().out == 'RAD\t0x0004\n'
