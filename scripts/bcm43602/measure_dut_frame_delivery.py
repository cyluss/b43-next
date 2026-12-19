#!/usr/bin/env python3
"""Measure the stalled seconds and the frame delivery for each rate of one saved arm (#239).

Usage: measure_dut_frame_delivery.py --arm-dir DIR

DIR is an arm folder of run-grid.sh. It is only read. The output has counts and rates, and no address.
The seconds come from the iperf3 files. A second is stalled below 1 MB/s.
The rates come from the kernel log lines "single acked=... rate0_idx=...". The driver writes them only for
frames sent alone, and only 60 in each second. The counts are thus a sample of the frames.
A value that was not recorded gets "not_measured" or "not_recorded", never 0.
The exit code is 1 when the folder holds no input file.
"""

import argparse
import collections
import re
import sys
from pathlib import Path

STALL_MB_S = 1.0
FEW_FRAMES_COUNT = 20
DRIVERS = {"fork": "kernel.log", "ref": "kernel-ref.log"}
SECOND = re.compile(r"\]\s+([\d.]+)-\s*([\d.]+)\s+sec\s+[\d.]+ \S+\s+([\d.]+) MBytes/sec")
FIELD = re.compile(r"\b(acked|tries|rate0_idx|rate0_flags)=(0x[0-9a-f]+|-?\d+)")
# enum mac80211_rate_control_flags
RC_MCS = 0x8
RC_VHT = 0x100
RC_WIDTH_MHZ = {0x400: 160, 0x200: 80, 0x20: 40}


def second_speeds(text: str) -> list[float]:
    """Speeds of the rows that cover one second. The total rows and a short last row are left out."""
    rows = (SECOND.search(line) for line in text.splitlines())
    return [float(m[3]) for m in rows if m and 0.5 <= float(m[2]) - float(m[1]) <= 1.5]


def rate_name(idx: int, *, flags: int) -> str:
    width_mhz = next((mhz for bit, mhz in RC_WIDTH_MHZ.items() if flags & bit), 20)
    if flags & RC_VHT:
        return f"vht_{(idx >> 4) + 1}ss_mcs{idx & 15}_{width_mhz}mhz"
    if flags & RC_MCS:
        return f"ht_{idx // 8 + 1}ss_mcs{idx % 8}_{width_mhz}mhz"
    return f"legacy_idx{idx}"


def speed_lines(arm: Path, *, driver: str) -> list[str]:
    lines = []
    for direction in ("down", "up"):
        tests = [second_speeds(f.read_text()) for f in sorted(arm.glob(f"iperf-{driver}-{direction}-*.txt"))]
        if not tests:
            continue
        speeds = [s for test in tests for s in test]
        head = f"{driver} {direction} tests={len(tests)} no_result={sum(not t for t in tests)} seconds={len(speeds)}"
        if speeds:
            stalled = sum(s < STALL_MB_S for s in speeds)
            mean = sum(speeds) / len(speeds)
            lines.append(f"{head} stalled={stalled} min_mb_s={min(speeds):.2f} mean_mb_s={mean:.2f}")
        else:
            lines.append(f"{head} stalled=not_measured min_mb_s=not_measured mean_mb_s=not_measured")
    return lines


def rate_lines(log: Path, *, driver: str) -> list[str]:
    if not log.exists():
        return []
    rates = collections.defaultdict(lambda: {"acked": 0, "lost": 0, "tries": 0})
    zero_attempt_count = 0
    with log.open(errors="replace") as lines:
        for line in lines:
            if " single acked=" not in line:
                continue
            v = {name: int(value, 0) for name, value in FIELD.findall(line)}
            if v["tries"] == 0:
                zero_attempt_count += 1
                continue
            rate = rates[rate_name(v["rate0_idx"], flags=v["rate0_flags"])]
            rate["acked" if v["acked"] else "lost"] += 1
            rate["tries"] += v["tries"]
    if not rates and not zero_attempt_count:
        return [f"{driver} rates=not_recorded"]
    out = []
    for name, r in sorted(rates.items()):
        total = r["acked"] + r["lost"]
        out.append(
            f"{driver} rate={name} acked={r['acked']} lost={r['lost']} tries={r['tries']} "
            f"acked_pct={100 * r['acked'] / total:.1f} few_frames={'yes' if total < FEW_FRAMES_COUNT else 'no'}"
        )
    return [*out, f"{driver} zero_attempt_statuses={zero_attempt_count}"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--arm-dir", type=Path, required=True)
    arm = parser.parse_args().arm_dir
    lines = []
    for driver, log_name in DRIVERS.items():
        lines += speed_lines(arm, driver=driver)
        lines += rate_lines(arm / log_name, driver=driver)
    if not lines:
        print(f"delivery: no iperf file and no kernel log in {arm}", file=sys.stderr)
        return 1
    print("\n".join(f"delivery {line}" for line in lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
