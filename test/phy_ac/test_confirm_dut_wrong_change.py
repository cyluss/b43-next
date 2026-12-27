"""The list of wrong driver changes (#249) stays usable. The changes themselves run in confirm_dut_wrong_change.py."""

import confirm_dut_wrong_change as wrong


def test_each_change_finds_its_text_one_time() -> None:
    assert wrong.misplaced() == []


def test_each_change_has_a_step_that_fails_or_an_issue() -> None:
    for name, change in wrong.CHANGES.items():
        assert bool(change.failed) != bool(change.gap_issue), name
        assert change.failed <= set(wrong.STEPS), name
