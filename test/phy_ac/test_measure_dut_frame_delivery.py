"""measure_dut_frame_delivery.py (#239): stalled seconds and frame delivery for each rate."""

import subprocess
import sys
from pathlib import Path

TOOL = Path(__file__).resolve().parents[2] / "scripts" / "bcm43602" / "measure_dut_frame_delivery.py"

# The form of the iperf3 output of hw 16753. The address lines are left out.
UP_STALL = """\
[ ID] Interval           Transfer     Bitrate         Retr  Cwnd
[  4]   0.00-1.00   sec  14.5 MBytes  14.5 MBytes/sec  186    168 KBytes
[  4]   1.00-2.00   sec  0.00 Bytes  0.00 MBytes/sec    2   1.41 KBytes
[  4]   2.00-3.00   sec  2.88 MBytes  2.88 MBytes/sec  119   33.9 KBytes
[  4]   3.00-3.04   sec  0.00 Bytes  0.00 MBytes/sec    0   33.9 KBytes
- - - - - - - - - - - - - - - - - - - - - - - - -
[  4]   0.00-3.04   sec  17.4 MBytes  5.79 MBytes/sec  307            sender
[  4]   0.00-3.04   sec  17.0 MBytes  5.66 MBytes/sec                  receiver
"""
DOWN = """\
[  4]   0.00-1.00   sec  39.6 MBytes  39.6 MBytes/sec
[  4]   9.00-10.00  sec  43.1 MBytes  43.1 MBytes/sec
[  4]   0.00-10.00  sec   759 MBytes  37.9 MBytes/sec                  receiver
"""
NO_RESULT = "Connecting to host\n"


def single(*, acked: int, tries: int, idx: int, flags: str) -> str:
    return (
        f"kernel: ieee80211 phy1: BCM43602 (#233) single acked={acked} mpdus=1 tries={tries} "
        f"rate0_idx={idx} rate0_flags={flags} len=1500 supp=0 phy_stat=0x0 w=00018103 00000001 00000101 00000000\n"
    )


def measure(arm: Path, *, files: dict[str, str]) -> tuple[int, str]:
    arm.mkdir()
    for name, text in files.items():
        (arm / name).write_text(text)
    done = subprocess.run([sys.executable, str(TOOL), "--arm-dir", str(arm)], capture_output=True, text=True, check=False)
    return done.returncode, done.stdout


def test_stalled_seconds_and_lowest_second(tmp_path: Path) -> None:
    code, out = measure(tmp_path / "a", files={"iperf-fork-up-1.txt": UP_STALL})
    assert code == 0
    assert "fork up tests=1 no_result=0 seconds=3 stalled=1 min_mb_s=0.00 mean_mb_s=5.79" in out


def test_summary_rows_of_iperf_are_not_seconds(tmp_path: Path) -> None:
    _, out = measure(tmp_path / "a", files={"iperf-ref-down-1.txt": DOWN})
    assert "ref down tests=1 no_result=0 seconds=2 stalled=0 min_mb_s=39.60" in out


def test_upload_without_seconds_is_not_measured_and_not_zero_stalls(tmp_path: Path) -> None:
    _, out = measure(tmp_path / "a", files={"iperf-fork-up-1.txt": NO_RESULT, "iperf-fork-up-2.txt": NO_RESULT})
    assert "fork up tests=2 no_result=2 seconds=0 stalled=not_measured" in out


def test_one_failed_test_is_counted_beside_good_tests(tmp_path: Path) -> None:
    _, out = measure(tmp_path / "a", files={"iperf-fork-up-1.txt": UP_STALL, "iperf-fork-up-2.txt": NO_RESULT})
    assert "fork up tests=2 no_result=1 seconds=3 stalled=1" in out


def test_delivery_is_split_by_streams_mcs_and_width(tmp_path: Path) -> None:
    log = (
        single(acked=1, tries=1, idx=24, flags="0x300")
        + single(acked=0, tries=7, idx=24, flags="0x300")
        + single(acked=0, tries=7, idx=24, flags="0x120")
        + single(acked=1, tries=2, idx=8, flags="0x180")
        + single(acked=1, tries=1, idx=15, flags="0x8")
        + single(acked=1, tries=1, idx=4, flags="0x0")
    )
    _, out = measure(tmp_path / "a", files={"kernel.log": log})
    assert "fork rate=vht_2ss_mcs8_80mhz acked=1 lost=1 tries=8 acked_pct=50.0 few_frames=yes" in out
    assert "fork rate=vht_2ss_mcs8_40mhz acked=0 lost=1 tries=7 acked_pct=0.0 few_frames=yes" in out
    assert "fork rate=vht_1ss_mcs8_20mhz acked=1 lost=0 tries=2 acked_pct=100.0 few_frames=yes" in out
    assert "fork rate=ht_2ss_mcs7_20mhz acked=1" in out
    assert "fork rate=legacy_idx4 acked=1" in out


def test_status_without_attempts_is_not_a_lost_frame(tmp_path: Path) -> None:
    log = single(acked=0, tries=0, idx=24, flags="0x300") + single(acked=1, tries=1, idx=24, flags="0x300") * 20
    _, out = measure(tmp_path / "a", files={"kernel.log": log})
    assert "fork rate=vht_2ss_mcs8_80mhz acked=20 lost=0 tries=20 acked_pct=100.0 few_frames=no" in out
    assert "fork zero_attempt_statuses=1" in out


def test_driver_without_rate_lines_is_not_recorded(tmp_path: Path) -> None:
    _, out = measure(tmp_path / "a", files={"kernel.log": "kernel: x\n", "kernel-ref.log": "kernel: y\n"})
    assert "fork rates=not_recorded" in out
    assert "ref rates=not_recorded" in out


def test_empty_arm_folder_fails(tmp_path: Path) -> None:
    code, _ = measure(tmp_path / "a", files={})
    assert code != 0
