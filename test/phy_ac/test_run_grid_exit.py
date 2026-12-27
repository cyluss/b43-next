"""run-grid.sh exit code (#184): a grid without a speed value must not pass.

A grid must also stop before an arm when the radio is left broken (#217).

The script runs from a copy, beside a build script and a probe script that only
write the files that the real ones write.
"""

import os
import shutil
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "bcm43602" / "run-grid.sh"

BUILD = 'touch "$AJOB_OUT/b43-next.ko"\n'
# The arm name is the last part of AJOB_OUT. PROBE_CASE_<arm> selects the result.
PROBE = """
echo "$PROBE_POWER_SAVE" > "$AJOB_OUT/power-save"
echo "$PROBE_RATE_MASK" > "$AJOB_OUT/rate-mask"
arm="${AJOB_OUT##*/arm-}"
case_var="PROBE_CASE_$arm"
case "${!case_var:-good}" in
  no_station)
    echo "ref speed: no join on wlp3s0 (station file: none)" > "$AJOB_OUT/speed.txt"
    echo "profile                      none" > "$AJOB_OUT/summary.txt" ;;
  no_speed)
    echo "ref down 1 rc=0 50.0 MBytes/sec" > "$AJOB_OUT/speed.txt"
    echo "profile                      testap" > "$AJOB_OUT/summary.txt" ;;
  good)
    echo "fork down 1 rc=0 55.1 MBytes/sec" > "$AJOB_OUT/speed.txt"
    echo "[  4]   0.00-1.00   sec  55.1 MBytes  55.1 MBytes/sec" > "$AJOB_OUT/iperf-fork-down-1.txt"
    echo "profile                      testap" > "$AJOB_OUT/summary.txt" ;;
  void)
    echo "fork down 1 rc=0 55.1 MBytes/sec" > "$AJOB_OUT/speed.txt"
    echo "arm_valid: no (fork power save is not on)" >> "$AJOB_OUT/speed.txt"
    echo "profile                      testap" > "$AJOB_OUT/summary.txt" ;;
esac
"""


# The kernel log stub: the load before arm number FAULT_ARM has the fault.
JOURNAL = """#!/bin/bash
echo x >> "$CHECK_COUNT_FILE"
if [ "$(wc -l < "$CHECK_COUNT_FILE")" = "${FAULT_ARM:-0}" ]; then
  echo "kernel: b43c: AC-PHY: RX AFE cal busy timeout (stuck)"
fi
"""


# The test AP: it writes down each call and refuses the channel AP_REFUSES.
RUNUSER = """#!/bin/bash
if [ "${*: -2}" = "iw dev" ]; then
  read -r channel width < "$AP_CALLS.now"
  printf 'phy#0\\n\\tInterface mon0\\n\\t\\ttype monitor\\n\\t\\tchannel 1 (2412 MHz), width: 20 MHz\\n'
  printf '\\tInterface ap0\\n\\t\\ttype AP\\n\\t\\tchannel %s (5000 MHz), width: %s MHz, center1: 5000 MHz\\n' "$channel" "$width"
  exit 0
fi
while [ "$1" != retune ]; do shift; done
echo "$3-$5" >> "$AP_CALLS"
echo "a line that must not be in the report"
[ "$3" != "${AP_REFUSES:-none}" ] || exit 1
# A radio that keeps its old width: the tool reports no error.
echo "$3 ${AP_KEEPS_WIDTH:-$5}" > "$AP_CALLS.now"
"""


def run_grid(tmp_path: Path, *, cases: dict[str, str], fault_arm: int = 0, grid: str = "a=/b=x=1/c=",
             ap_refuses: str = "none") -> tuple[int, str]:
    here = tmp_path / "scripts"
    out = tmp_path / "out"
    here.mkdir()
    out.mkdir()
    shutil.copy(SCRIPT, here / "run-grid.sh")
    for name in ("ref-diag.sh", "measure_dut_frame_delivery.py"):
        shutil.copy(SCRIPT.with_name(name), here / name)
    stubs = tmp_path / "bin"
    stubs.mkdir()
    for name, text in (("systemctl", "#!/bin/bash\necho @1700000000\n"), ("journalctl", JOURNAL),
                       ("runuser", RUNUSER)):
        (stubs / name).write_text(text)
        (stubs / name).chmod(0o755)
    (here / "build-module.sh").write_text(BUILD)
    (here / "probe-step3.sh").write_text(PROBE)
    env = dict(os.environ, AJOB_OUT=str(out), GRID=grid, AP_CALLS=str(tmp_path / "ap-calls"), AP_REFUSES=ap_refuses)
    env.update(
        PATH=f"{stubs}:{os.environ['PATH']}",
        CHECK_COUNT_FILE=str(tmp_path / "checks"),
        FAULT_ARM=str(fault_arm),
    )
    env.update({f"PROBE_CASE_{arm}": case for arm, case in cases.items()})
    done = subprocess.run(["bash", str(here / "run-grid.sh")], env=env, capture_output=True, text=True, check=False)
    return done.returncode, (out / "grid.txt").read_text()


def test_grid_with_speed_in_each_arm_passes(tmp_path: Path) -> None:
    code, grid = run_grid(tmp_path, cases={})
    assert code == 0
    assert grid.count("== arm") == 3
    assert grid.count("delivery fork down tests=1 no_result=0 seconds=1 stalled=0") == 3


def test_grid_without_station_file_stops_at_first_arm(tmp_path: Path) -> None:
    code, grid = run_grid(tmp_path, cases={"a": "no_station"})
    assert code != 0
    assert grid.count("== arm") == 1
    assert "no station file" in grid


def test_arm_without_fork_speed_fails_but_grid_goes_on(tmp_path: Path) -> None:
    code, grid = run_grid(tmp_path, cases={"b": "no_speed"})
    assert code != 0
    assert grid.count("== arm") == 3
    assert "arm b: no fork speed value" in grid


def test_rate_item_reaches_the_probe_and_an_unknown_one_stops_the_grid(tmp_path: Path) -> None:
    code, grid = run_grid(tmp_path, cases={}, grid="a=rate:vht2s8/b=x=1")
    assert code == 0
    assert (tmp_path / "out/arm-a/rate-mask").read_text().strip() == "ht-mcs-5 vht-mcs-5 2:8"
    assert (tmp_path / "out/arm-b/rate-mask").read_text().strip() == ""
    assert "rate: ht-mcs-5 vht-mcs-5 2:8" in grid

    (tmp_path / "second").mkdir()
    code, grid = run_grid(tmp_path / "second", cases={}, grid="a=rate:vht1s9/b=x=1")
    assert code != 0
    assert grid.count("== arm") == 0
    assert "arm a: unknown item rate:vht1s9; grid stopped" in grid


def test_grid_stops_before_first_arm_when_radio_is_broken(tmp_path: Path) -> None:
    code, grid = run_grid(tmp_path, cases={}, fault_arm=1)
    assert code != 0
    assert grid.count("== arm") == 1
    assert "probe exit" not in grid
    assert "the radio check failed" in grid


def test_grid_stops_before_arm_after_the_one_that_broke_the_radio(tmp_path: Path) -> None:
    code, grid = run_grid(tmp_path, cases={}, fault_arm=2)
    assert code != 0
    assert grid.count("== arm") == 2
    assert grid.count("probe exit 0") == 1


def test_access_point_and_power_save_are_set_and_the_channel_goes_back(tmp_path: Path) -> None:
    code, grid = run_grid(tmp_path, cases={}, grid="a=ap:149-40,ps:on/b=x=1")
    assert code == 0
    assert (tmp_path / "ap-calls").read_text().split() == ["149-40", "36-80"]
    assert (tmp_path / "out/arm-a/power-save").read_text() == "on\n"
    assert (tmp_path / "out/arm-b/power-save").read_text() == "\n"
    assert "must not be in the report" not in grid


def test_grid_stops_when_the_access_point_refuses_the_channel(tmp_path: Path) -> None:
    code, grid = run_grid(tmp_path, cases={}, grid="a=/b=ap:149-40/c=", ap_refuses="149")
    assert code != 0
    assert grid.count("probe exit 0") == 1
    assert "did not take 149-40" in grid
    assert (tmp_path / "ap-calls").read_text().split() == ["149-40", "36-80"]


def test_grid_without_access_point_items_does_not_touch_it(tmp_path: Path) -> None:
    run_grid(tmp_path, cases={})
    assert not (tmp_path / "ap-calls").exists()


def test_grid_fails_and_names_an_arm_whose_value_did_not_arrive(tmp_path: Path) -> None:
    code, grid = run_grid(tmp_path, cases={"b": "void"})
    assert code != 0
    assert grid.count("== arm") == 3
    assert grid.count(": void, a set value did not arrive") == 1
    assert "arm b: void" in grid


def power_save(tmp_path: Path, *, reads: str) -> str:
    """Runs power_save_set of probe-step3.sh with an `iw` that always reads back @reads."""
    text = SCRIPT.with_name("probe-step3.sh").read_text()
    body = text[text.index("power_save_set() {"):]
    body = body[:body.index("\n}\n") + 3]
    (tmp_path / "iw").write_text(f'#!/bin/bash\n[ "$4" = power_save ] && [ "$3" = get ] && echo "Power save: {reads}"\n')
    (tmp_path / "iw").chmod(0o755)
    (tmp_path / "run.sh").write_text(f"set -euo pipefail\nSPEED_LINES={tmp_path}/lines\n{body}power_save_set dev0 fork\n")
    env = dict(os.environ, PATH=f"{tmp_path}:{os.environ['PATH']}", PROBE_POWER_SAVE="on")
    subprocess.run(["bash", str(tmp_path / "run.sh")], env=env, check=True, capture_output=True)
    return (tmp_path / "lines").read_text()


def test_power_save_that_reads_back_wrong_makes_the_arm_void(tmp_path: Path) -> None:
    assert "arm_valid: no" in power_save(tmp_path, reads="off")


def test_power_save_that_reads_back_right_passes(tmp_path: Path) -> None:
    assert power_save(tmp_path, reads="on") == "fork power_save_set on: pass\n"


def rate_set(tmp_path: Path, *, refuse: str) -> tuple[str, list[str]]:
    """Runs rate_set of probe-step3.sh with an `iw` that refuses the mask @refuse (a substring of its words)."""
    text = SCRIPT.with_name("probe-step3.sh").read_text()
    body = text[text.index("rate_set() {"):]
    body = body[:body.index("\n}\n") + 3]
    (tmp_path / "iw").write_text(
        "#!/bin/bash\n"
        f'echo "$*" >> {tmp_path}/iw-calls\n'
        f'case "$*" in *"{refuse}"*) echo "command failed: Invalid argument (-22)" >&2; exit 234;; esac\n'
    )
    (tmp_path / "iw").chmod(0o755)
    (tmp_path / "run.sh").write_text(f"set -euo pipefail\nSPEED_LINES={tmp_path}/lines\n{body}rate_set dev0 fork\n")
    env = dict(os.environ, PATH=f"{tmp_path}:{os.environ['PATH']}", PROBE_RATE_MASK="legacy-5 ht-mcs-5 vht-mcs-5 2:8 lgi-5")
    subprocess.run(["bash", str(tmp_path / "run.sh")], env=env, check=True, capture_output=True)
    return (tmp_path / "lines").read_text(), (tmp_path / "iw-calls").read_text().splitlines()


def test_rate_set_that_is_refused_writes_the_error_and_the_other_masks(tmp_path: Path) -> None:
    lines, calls = rate_set(tmp_path, refuse="2:8 lgi-5")
    assert "fork rate_set legacy-5 ht-mcs-5 vht-mcs-5 2:8 lgi-5: fail\n" in lines
    assert "fork rate_set error: command failed: Invalid argument (-22)\n" in lines
    assert "arm_valid: no" in lines
    assert lines.count(": pass\n") == 6 and "fork rate_try vht-mcs-5 2:8: pass\n" in lines
    assert calls[-1] == "dev dev0 set bitrates"


def test_rate_set_that_is_accepted_tries_nothing_else(tmp_path: Path) -> None:
    lines, calls = rate_set(tmp_path, refuse="no such word")
    assert lines == "fork rate_set legacy-5 ht-mcs-5 vht-mcs-5 2:8 lgi-5: pass\n"
    assert len(calls) == 1 and calls[0].endswith("lgi-5")


def fw_arrival(tmp_path: Path, *, postfix: str | None, files: tuple[str, ...]) -> str:
    """Runs fw_arrival of probe-step3.sh against a fake module parameter folder and a fake firmware folder."""
    text = SCRIPT.with_name("probe-step3.sh").read_text()
    body = text[text.index("fw_arrival() {"):]
    body = body[:body.index("\n}\n") + 3]
    params = tmp_path / "params"
    params.mkdir()
    if postfix is not None:
        (params / "fwpostfix").write_text(postfix)
    fw = tmp_path / "fw" / f"b43{postfix or ''}"
    fw.mkdir(parents=True)
    for name in files:
        (fw / f"{name}.fw").write_bytes(name.encode())
    (tmp_path / "run.sh").write_text(f"set -euo pipefail\n{body}fw_arrival\n")
    env = dict(os.environ, B43_PARAMS=str(params), FW_ROOT=str(tmp_path / "fw"))
    done = subprocess.run(["bash", str(tmp_path / "run.sh")], env=env, check=True, capture_output=True, text=True)
    return done.stdout


def test_fw_arrival_names_the_directory_and_hashes_of_the_files(tmp_path: Path) -> None:
    out = fw_arrival(tmp_path, postfix="-stock49", files=("ucode49", "ac9initvals49", "ac9bsinitvals49"))
    lines = out.splitlines()
    assert lines[0] == "fw_dir b43-stock49"
    assert lines[1].startswith("fw_file ucode49 ") and len(lines[1].split()[2]) == 12
    assert len({ln.split()[2] for ln in lines[1:]}) == 3


def test_fw_arrival_says_missing_for_a_file_that_is_not_there(tmp_path: Path) -> None:
    out = fw_arrival(tmp_path, postfix="-1539", files=("ucode49",))
    assert "fw_file ac9initvals49 missing" in out and "fw_file ac9bsinitvals49 missing" in out


def test_fw_arrival_prints_nothing_without_the_parameter(tmp_path: Path) -> None:
    assert fw_arrival(tmp_path, postfix=None, files=()) == ""


def test_grid_stops_when_the_radio_keeps_its_old_width(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("AP_KEEPS_WIDTH", "80")
    code, grid = run_grid(tmp_path, cases={}, grid="a=ap:149-40")
    assert code != 0
    assert "did not take 149-40" in grid
    assert "ap_set channel=36 width_mhz=80: pass" in grid
