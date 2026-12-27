#!/usr/bin/env python3
"""Confirm that a speed report of one issue leaves out no bad result (#252).

Usage:
  acoord job history --json --since 30d > HISTORY
  confirm_dut_issue_report.py --issue N --history HISTORY --claim CLAIM

CLAIM is a JSON file with what the report says:
  judged_job_id   the hardware job that the report judges
  group           the arms of the judged setting, for example ["c1", "c2"]
  starts_min      the number of starts that the plan asked for
  job_ids         every hardware job that the report names
  used_seconds    {arm: {"up": seconds used, "down": seconds used}} for each arm of the judged job
  void            {arm: reason}
  statistics      the values that the report shows, "min" and "spread" among them
  selected_from_job_id   the job whose results selected this setting, or null
  limits          {"stalled_max": 0, "ref_ratio_min": 0.9}

The arms come from GRID in the job command, which is fixed at the submit. The speeds come from the saved iperf3 files.
Only a line that the run itself wrote makes an arm void. The limits apply to each start, not to the best start.
The tool can not see when a person chose the limits. Write them in the issue before the submit.
It prints each violation. Exit 0: none. Exit 1: one or more. The results are only read.
"""

import argparse
import dataclasses
import json
import sys
from pathlib import Path

from measure_dut_frame_delivery import STALL_MB_S, second_speeds

TESTS_PER_DIRECTION_COUNT = 3
DIRECTIONS = ("up", "down")
STATISTICS_REQUIRED = {"min", "spread"}
# Lines of run-grid.sh and probe-step3.sh. None of them depends on the speed of the fork.
VOID_EVIDENCE = ("arm_valid: no", "the radio check failed", "no station file")


@dataclasses.dataclass(frozen=True)
class Arm:
    """The saved result of one arm: one list of speeds for each test."""

    fork: dict[str, list[list[float]]]
    ref: dict[str, list[list[float]]]
    has_void_evidence: bool = False


def flat(tests: list[list[float]]) -> list[float]:
    return [speed for test in tests for speed in test]


def mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def grid_arms(cmd: list[str]) -> dict[str, str]:
    """The setting of each arm by name, in the order of the run."""
    grid = next((word[len("GRID=") :] for word in cmd if word.startswith("GRID=")), "")
    return {name: setting for name, _, setting in (item.partition("=") for item in grid.split("/") if item)}


def issue_jobs(history: list[dict], *, issue: int) -> dict[int, dict]:
    return {
        row["id"]: row for row in history if row["kind"] == "hw" and str(row["label"] or "").startswith(f"{issue}-")
    }


def load_arm(folder: Path) -> Arm:
    def tests(driver: str) -> dict[str, list[list[float]]]:
        return {
            way: [second_speeds(f.read_text()) for f in sorted(folder.glob(f"iperf-{driver}-{way}-*.txt"))]
            for way in DIRECTIONS
        }

    notes = "".join(f.read_text() for f in (folder / "speed.txt", folder / "summary.txt") if f.exists())
    return Arm(fork=tests("fork"), ref=tests("ref"), has_void_evidence=any(line in notes for line in VOID_EVIDENCE))


def load_arms(job: dict) -> dict[str, Arm]:
    root = Path(job["collect_output_dir"]) / str(job["id"]) / "out"
    return {name: load_arm(root / f"arm-{name}") for name in grid_arms(job["cmd"]) if (root / f"arm-{name}").is_dir()}


def selection_violations(claim: dict, *, jobs: dict[int, dict], arms: dict[str, Arm]) -> list[str]:
    """What the report leaves out."""
    judged = jobs[claim["judged_job_id"]]
    planned = grid_arms(judged["cmd"])
    out = [
        f"job {job_id} ({job['state']}) is not in the report"
        for job_id, job in sorted(jobs.items())
        if job_id not in claim["job_ids"]
    ]
    out += [f"arm {name} was planned and has no result" for name in planned if name not in arms]
    for name in planned:
        if name in claim["void"]:
            if name in arms and not arms[name].has_void_evidence:
                out.append(f"arm {name} is void by hand ({claim['void'][name]}), the run wrote no reason")
            continue
        used = claim["used_seconds"].get(name)
        if used is None:
            out.append(f"arm {name} is not in the report")
            continue
        for way in DIRECTIONS if name in arms else ():
            recorded = len(flat(arms[name].fork[way]))
            if used.get(way) != recorded:
                out.append(f"arm {name} {way}: the report uses {used.get(way)} of {recorded} seconds")
    missing = sorted(STATISTICS_REQUIRED - set(claim["statistics"]))
    if missing:
        out.append(f"the report does not show: {', '.join(missing)}")
    settings = {planned[name] for name in claim["group"] if name in planned}
    if len(settings) != 1:
        out.append(f"the group has {len(settings)} settings, it must have one")
    out += [
        f"arm {name} has the setting of the group and is not in it"
        for name, setting in planned.items()
        if setting in settings and name not in claim["group"]
    ]
    group = [name for name in claim["group"] if name not in claim["void"]]
    if len(group) < claim["starts_min"]:
        out.append(f"the group has {len(group)} starts, the plan asked for {claim['starts_min']}")
    source = claim["selected_from_job_id"]
    if source is not None and (
        source not in jobs or judged["submit_time_epoch_s"] <= jobs[source]["submit_time_epoch_s"]
    ):
        out.append("the setting was selected from this job, a new run must confirm it")
    return out


def limit_violations(claim: dict, *, arms: dict[str, Arm]) -> list[str]:
    """The limits, for each start of the group."""
    out = []
    limits = claim["limits"]
    for name in claim["group"]:
        arm = arms.get(name)
        if arm is None or (name in claim["void"] and arm.has_void_evidence):
            continue
        for way in DIRECTIONS:
            good_tests = sum(bool(test) for test in arm.fork[way])
            if good_tests < TESTS_PER_DIRECTION_COUNT:
                out.append(f"arm {name} {way}: {good_tests} of {TESTS_PER_DIRECTION_COUNT} tests have a result")
            stalled = sum(speed < STALL_MB_S for speed in flat(arm.fork[way]))
            if stalled > limits["stalled_max"]:
                out.append(f"arm {name} {way}: {stalled} stalled seconds")
            ref = mean(flat(arm.ref[way]))
            if not ref:
                out.append(f"arm {name} {way}: the reference has no result")
            elif mean(flat(arm.fork[way])) / ref < limits["ref_ratio_min"]:
                out.append(f"arm {name} {way}: {mean(flat(arm.fork[way])) / ref:.0%} of the reference speed")
    return out


def all_violations(claim: dict, *, jobs: dict[int, dict], arms: dict[str, Arm]) -> list[str]:
    return [*selection_violations(claim, jobs=jobs, arms=arms), *limit_violations(claim, arms=arms)]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--issue", type=int, required=True)
    parser.add_argument("--history", type=Path, required=True)
    parser.add_argument("--claim", type=Path, required=True)
    args = parser.parse_args()
    claim = json.loads(args.claim.read_text())
    jobs = issue_jobs(json.loads(args.history.read_text()), issue=args.issue)
    if claim["judged_job_id"] not in jobs:
        print(f"report: job {claim['judged_job_id']} is not a hardware job of issue {args.issue}", file=sys.stderr)
        return 1
    found = all_violations(claim, jobs=jobs, arms=load_arms(jobs[claim["judged_job_id"]]))
    for line in found:
        print(f"violation: {line}")
    print(f"report: {'fail' if found else 'pass'}, {len(found)} violations, {len(jobs)} hardware jobs")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
