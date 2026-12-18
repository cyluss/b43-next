"""run-grid.sh exit code (#184): a grid without a speed value must not pass.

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
    echo "profile                      testap" > "$AJOB_OUT/summary.txt" ;;
esac
"""


def run_grid(tmp_path: Path, *, cases: dict[str, str]) -> tuple[int, str]:
    here = tmp_path / "scripts"
    out = tmp_path / "out"
    here.mkdir()
    out.mkdir()
    shutil.copy(SCRIPT, here / "run-grid.sh")
    (here / "build-module.sh").write_text(BUILD)
    (here / "probe-step3.sh").write_text(PROBE)
    env = dict(os.environ, AJOB_OUT=str(out), GRID="a=/b=x=1/c=")
    env.update({f"PROBE_CASE_{arm}": case for arm, case in cases.items()})
    done = subprocess.run(["bash", str(here / "run-grid.sh")], env=env, capture_output=True, text=True, check=False)
    return done.returncode, (out / "grid.txt").read_text()


def test_grid_with_speed_in_each_arm_passes(tmp_path: Path) -> None:
    code, grid = run_grid(tmp_path, cases={})
    assert code == 0
    assert grid.count("== arm") == 3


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
