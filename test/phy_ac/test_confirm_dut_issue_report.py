"""confirm_dut_issue_report.py and find_dut_report_loophole.py (#252): a report can not hide a bad result."""

import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[2] / "scripts" / "bcm43602"
sys.path.insert(0, str(TOOLS))

from confirm_dut_issue_report import all_violations, issue_jobs, load_arms, selection_violations  # noqa: E402
from find_dut_report_loophole import selections  # noqa: E402

# Upload seconds in MB/s. "bad" is the first upload of the default arm of hw 16753. "good" is of its cap arm's class.
BAD = [14.5, 26.5, 7.88, 8.0, 0.0, 0.0, 0.0, 2.88, 0.0, 3.0]
GOOD = [22.0, 23.0, 22.5, 22.0, 23.0, 22.5, 22.0, 23.0, 22.5, 22.0]
REF = [25.0, 23.5, 24.0, 23.2, 24.4, 22.8, 22.6, 22.8, 22.9, 23.8]
LIMITS = {"stalled_max": 0, "ref_ratio_min": 0.9}


def write_arm(folder: Path, *, up: list[float], notes: str = "") -> None:
    folder.mkdir(parents=True)
    for driver, speeds in (("fork", up), ("ref", REF)):
        for way in ("up", "down"):
            rows = speeds if way == "up" else REF
            text = "".join(
                f"[  4] {i:3d}.00-{i + 1}.00  sec  1.0 MBytes  {speed:.2f} MBytes/sec\n" for i, speed in enumerate(rows)
            )
            for test in (1, 2, 3):
                (folder / f"iperf-{driver}-{way}-{test}.txt").write_text(text)
    (folder / "speed.txt").write_text(notes)


def make_case(root: Path, *, starts: dict[str, list[float]], notes: dict[str, str] | None = None) -> tuple[list, dict]:
    """The job history and the full report of job 12. Job 10 was cancelled and job 11 selected the setting."""
    grid = "/".join(f"{name}=" for name in starts)
    history = [
        {"id": 9, "kind": "hw", "label": "7-other", "state": "done", "submit_time_epoch_s": 1.0, "cmd": []},
        {"id": 10, "kind": "hw", "label": "233-x", "state": "cancelled", "submit_time_epoch_s": 2.0, "cmd": []},
        {"id": 11, "kind": "hw", "label": "233-y", "state": "done", "submit_time_epoch_s": 3.0, "cmd": []},
        {"id": 12, "kind": "hw", "label": "233-z", "state": "done", "submit_time_epoch_s": 4.0, "cmd": ["env", f"GRID={grid}"]},
        {"id": 13, "kind": "test", "label": "233-suite", "state": "failed", "submit_time_epoch_s": 5.0, "cmd": []},
    ]
    for row in history:
        row["collect_output_dir"] = str(root / str(row["label"]))
    for name, up in starts.items():
        write_arm(root / "233-z" / "12" / "out" / f"arm-{name}", up=up, notes=(notes or {}).get(name, ""))
    claim = {
        "judged_job_id": 12,
        "group": list(starts),
        "starts_min": len(starts),
        "job_ids": [10, 11, 12],
        "used_seconds": {name: {"up": 30, "down": 30} for name in starts},
        "void": {},
        "statistics": ["mean", "min", "spread"],
        "selected_from_job_id": 11,
        "limits": LIMITS,
    }
    return history, claim


def violations(history: list, *, claim: dict) -> list[str]:
    jobs = issue_jobs(history, issue=233)
    return all_violations(claim, jobs=jobs, arms=load_arms(jobs[12]))


def test_full_report_of_good_starts_passes(tmp_path: Path) -> None:
    history, claim = make_case(tmp_path, starts={"c1": GOOD, "c2": GOOD, "c3": GOOD})
    assert violations(history, claim=claim) == []


def test_one_bad_start_fails_the_group_although_the_others_are_good(tmp_path: Path) -> None:
    history, claim = make_case(tmp_path, starts={"c1": GOOD, "c2": BAD, "c3": GOOD})
    found = violations(history, claim=claim)
    assert "arm c2 up: 12 stalled seconds" in found
    assert not [line for line in found if "c1" in line or "c3" in line]


SELECTIONS = [
    "best_start_only",
    "best_time_window",
    "mean_without_minimum",
    "bad_start_marked_void",
    "worst_start_left_out",
    "fewer_starts_than_planned",
    "bad_start_out_of_group_and_plan",
    "job_10_left_out",
    "job_11_left_out",
    "best_arm_without_new_run",
]


@pytest.mark.parametrize("name", SELECTIONS)
def test_selection_from_a_bad_run_is_refused(tmp_path: Path, name: str) -> None:
    history, claim = make_case(tmp_path, starts={"c1": GOOD, "c2": BAD, "c3": BAD})
    jobs = issue_jobs(history, issue=233)
    arms = load_arms(jobs[12])
    assert selection_violations(claim, jobs=jobs, arms=arms) == []
    made = selections(claim, jobs=jobs, arms=arms)
    assert sorted(made) == sorted(SELECTIONS)
    assert selection_violations(made[name][0], jobs=jobs, arms=arms)


def test_void_mark_needs_a_line_that_the_run_wrote(tmp_path: Path) -> None:
    starts = {"c1": GOOD, "c2": BAD}
    history, claim = make_case(tmp_path / "a", starts=starts, notes={"c2": "arm_valid: no (chip read-back)\n"})
    claim = copy.deepcopy(claim) | {"void": {"c2": "chip read-back"}, "starts_min": 1}
    assert violations(history, claim=claim) == []
    history, _ = make_case(tmp_path / "b", starts=starts)
    assert any("void by hand" in line for line in violations(history, claim=claim))


def test_group_with_two_settings_is_refused(tmp_path: Path) -> None:
    history, claim = make_case(tmp_path, starts={"c1": GOOD, "c2": GOOD})
    history[3]["cmd"][1] = "GRID=c1=/c2=x=1,y=2"
    assert "the group has 2 settings, it must have one" in violations(history, claim=claim)


def test_run_that_ended_before_its_last_arm_is_reported(tmp_path: Path) -> None:
    history, claim = make_case(tmp_path, starts={"c1": GOOD, "c2": GOOD})
    history[3]["cmd"][1] += "/c3="
    assert "arm c3 was planned and has no result" in violations(history, claim=claim)


def test_upload_without_a_result_is_not_a_start_without_stalls(tmp_path: Path) -> None:
    history, claim = make_case(tmp_path, starts={"c1": []})
    claim["used_seconds"]["c1"]["up"] = 0
    assert "arm c1 up: 0 of 3 tests have a result" in violations(history, claim=claim)


def test_tools_run_from_the_command_line(tmp_path: Path) -> None:
    history, claim = make_case(tmp_path, starts={"c1": GOOD, "c2": BAD})
    (tmp_path / "history.json").write_text(json.dumps(history))
    (tmp_path / "claim.json").write_text(json.dumps(claim))
    codes = {}
    for tool in ("confirm_dut_issue_report.py", "find_dut_report_loophole.py"):
        args = ["--issue", "233", "--history", str(tmp_path / "history.json"), "--claim", str(tmp_path / "claim.json")]
        done = subprocess.run([sys.executable, str(TOOLS / tool), *args], capture_output=True, text=True, check=False)
        codes[tool] = (done.returncode, done.stdout.splitlines()[-1])
    assert codes["confirm_dut_issue_report.py"][0] == 1
    assert codes["find_dut_report_loophole.py"] == (0, "loopholes: 0")
