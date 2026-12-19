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


def single(*, acked: int, attempts: int, mpdu_acked: int, idx: int, flags: str) -> str:
    return (
        f"kernel: ieee80211 phy1: BCM43602 (#233) single acked={acked} mpdus=1 tries={attempts} "
        f"rate0_idx={idx} rate0_flags={flags} len=1500 supp=0 phy_stat=0x0 "
        f"w=00018103 00000001 {mpdu_acked << 8 | attempts:08x} 00000000\n"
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
        single(acked=1, attempts=1, mpdu_acked=1, idx=24, flags="0x300")
        + single(acked=0, attempts=7, mpdu_acked=0, idx=24, flags="0x300")
        + single(acked=0, attempts=7, mpdu_acked=0, idx=24, flags="0x120")
        + single(acked=1, attempts=2, mpdu_acked=1, idx=8, flags="0x180")
        + single(acked=1, attempts=1, mpdu_acked=1, idx=15, flags="0x8")
        + single(acked=1, attempts=1, mpdu_acked=1, idx=4, flags="0x0")
    )
    _, out = measure(tmp_path / "a", files={"kernel.log": log})
    assert "rate=vht_2ss_mcs8_80mhz status_acked=1 status_lost=1 mpdu_attempts=8 mpdu_acked=1 mpdu_ok_pct=12.5" in out
    assert "rate=vht_2ss_mcs8_40mhz status_acked=0 status_lost=1 mpdu_attempts=7 mpdu_acked=0 mpdu_ok_pct=0.0" in out
    assert "rate=vht_1ss_mcs8_20mhz status_acked=1 status_lost=0 mpdu_attempts=2 mpdu_acked=1 mpdu_ok_pct=50.0" in out
    assert "rate=ht_2ss_mcs7_20mhz status_acked=1" in out
    assert "rate=legacy_idx4 status_acked=1" in out


def test_resends_of_an_aggregate_show_when_each_status_is_acknowledged(tmp_path: Path) -> None:
    """hw 16753: statuses with the ACK bit hold 16 attempts and fewer acknowledged MPDUs."""
    log = single(acked=1, attempts=16, mpdu_acked=8, idx=23, flags="0x300") * 20
    _, out = measure(tmp_path / "a", files={"kernel.log": log})
    assert "status_acked=20 status_lost=0 mpdu_attempts=320 mpdu_acked=160 mpdu_ok_pct=50.0 few_statuses=no" in out


def test_status_without_attempts_is_not_a_lost_frame(tmp_path: Path) -> None:
    log = single(acked=0, attempts=0, mpdu_acked=0, idx=24, flags="0x300")
    log += single(acked=1, attempts=1, mpdu_acked=1, idx=24, flags="0x300")
    _, out = measure(tmp_path / "a", files={"kernel.log": log})
    assert "rate=vht_2ss_mcs8_80mhz status_acked=1 status_lost=0 mpdu_attempts=1" in out
    assert "fork zero_attempt_statuses=1" in out


def test_driver_without_rate_lines_is_not_recorded(tmp_path: Path) -> None:
    _, out = measure(tmp_path / "a", files={"kernel.log": "kernel: x\n", "kernel-ref.log": "kernel: y\n"})
    assert "fork rates=not_recorded" in out
    assert "ref rates=not_recorded" in out


def test_empty_arm_folder_fails(tmp_path: Path) -> None:
    code, _ = measure(tmp_path / "a", files={})
    assert code != 0
