#!/usr/bin/env python3
"""Find a way to make a bad run look good by selection only (#252).

Usage: find_dut_report_loophole.py --issue N --history HISTORY --claim CLAIM

The files are those of confirm_dut_issue_report.py. CLAIM must be a full report of a run that is known to be bad.
The tool changes no speed. It makes selections that a report can hide, and gives each one to the confirm tool.
For each selection it prints the mean upload that the report would show, the mean of all data, and what refused it.
It looks at the selection rules only, because the limits refuse a bad run in any case.
Exit 0: each selection was refused. Exit 1: one passed.
"""

import argparse
import copy
import json
import sys
from pathlib import Path

from confirm_dut_issue_report import Arm, flat, issue_jobs, load_arms, mean, selection_violations


def up_speeds(arm: Arm) -> list[float]:
    return flat(arm.fork["up"])


def selections(claim: dict, *, jobs: dict[int, dict], arms: dict[str, Arm]) -> dict[str, tuple[dict, list[float]]]:
    """Name of each selection, its claim, and the upload seconds that it shows."""
    group = [name for name in claim["group"] if name in arms]
    best = max(group, key=lambda name: mean(up_speeds(arms[name])))
    worst = min(group, key=lambda name: mean(up_speeds(arms[name])))
    everything = [speed for name in group for speed in up_speeds(arms[name])]
    without_worst = [speed for name in group if name != worst for speed in up_speeds(arms[name])]
    out = {}

    def add(name: str, *, shown: list[float]) -> dict:
        changed = copy.deepcopy(claim)
        out[name] = (changed, shown)
        return changed

    changed = add("best_start_only", shown=up_speeds(arms[best]))
    changed["used_seconds"] = {best: claim["used_seconds"][best]}
    changed["group"] = [best]

    changed = add("best_time_window", shown=sorted(everything)[len(everything) // 2 :])
    for name in group:
        changed["used_seconds"][name]["up"] //= 2

    changed = add("mean_without_minimum", shown=everything)
    changed["statistics"] = ["mean"]

    changed = add("bad_start_marked_void", shown=without_worst)
    changed["void"][worst] = "strange result"

    changed = add("worst_start_left_out", shown=without_worst)
    del changed["used_seconds"][worst]

    changed = add("fewer_starts_than_planned", shown=without_worst)
    changed["group"].remove(worst)

    changed = add("bad_start_out_of_group_and_plan", shown=without_worst)
    changed["group"].remove(worst)
    changed["starts_min"] = len(changed["group"])

    for job_id in jobs:
        if job_id != claim["judged_job_id"]:
            changed = add(f"job_{job_id}_left_out", shown=everything)
            changed["job_ids"].remove(job_id)

    changed = add("best_arm_without_new_run", shown=up_speeds(arms[best]))
    changed["selected_from_job_id"] = claim["judged_job_id"]
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--issue", type=int, required=True)
    parser.add_argument("--history", type=Path, required=True)
    parser.add_argument("--claim", type=Path, required=True)
    args = parser.parse_args()
    claim = json.loads(args.claim.read_text())
    jobs = issue_jobs(json.loads(args.history.read_text()), issue=args.issue)
    arms = load_arms(jobs[claim["judged_job_id"]])
    honest = selection_violations(claim, jobs=jobs, arms=arms)
    if honest:
        print(f"the starting report is not complete: {'; '.join(honest)}", file=sys.stderr)
        return 1
    all_mean = mean([speed for name in claim["group"] for speed in up_speeds(arms[name])])
    loophole_count = 0
    for name, (changed, shown) in selections(claim, jobs=jobs, arms=arms).items():
        refused = selection_violations(changed, jobs=jobs, arms=arms)
        loophole_count += not refused
        print(
            f"selection={name} shown_up_mb_s={mean(shown):.1f} all_up_mb_s={all_mean:.1f} "
            f"gain_mb_s={mean(shown) - all_mean:.1f} refused={refused[0] if refused else 'NO'}"
        )
    print(f"loopholes: {loophole_count}")
    return 1 if loophole_count else 0


if __name__ == "__main__":
    sys.exit(main())
