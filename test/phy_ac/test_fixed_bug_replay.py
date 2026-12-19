"""Replays of fixed driver bugs (#256). Each replay passes now and fails when its fix is taken out.

The fix is taken out in a copy of the tree. The copy must still build, so a build error is not a replay.
docs/bcm43602/testing.md section 11 has the table of all closed driver bugs.
"""

import dataclasses
import os
import platform
import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
KSRC = os.environ.get("KSRC") or f"/lib/modules/{platform.release()}/build"
KERNEL = (f"K={os.environ.get('K') or KSRC}", f"KG={os.environ.get('KG') or os.environ.get('K') or KSRC}")
UNIT = ("test/unit", ("ac_trace",))


@dataclasses.dataclass(frozen=True)
class Replay:
    """One fix: the text of the fix, the text without it, and the test that must see the difference."""

    file: str
    fixed: str
    broken: str
    run: tuple[str, ...]
    build: tuple[str, tuple[str, ...]] = UNIT


REPLAYS = {
    12: Replay(
        file="bcma-next/driver_chipcommon_pmu.c",
        fixed='(min_msk || max_msk) ? "" : " (kept, no write)");',
        broken='" (writing min=0x00000000 max=0x00000000)");',
        run=("./build/pmu_log_test",),
        build=("test/unit", ("build/pmu_log_test",)),
    ),
    14: Replay(
        file="b43-next/phy_ac.c",
        fixed="if (sprom->revision >= 12 && modparam_bcm43602_est_pwr_r12 && !g &&",
        broken="if (false && sprom->revision >= 12 && modparam_bcm43602_est_pwr_r12 && !g &&",
        run=("./ac_trace", "capdiff", "d6220"),
    ),
    35: Replay(
        file="b43-next/xmit.c",
        fixed="if (get_unaligned_le32(plcp) || get_unaligned_le16(plcp + 4)) {\n\t\tmemcpy(dev->rx_ac_sig,",
        broken="if (true) {\n\t\tmemcpy(dev->rx_ac_sig,",
        run=("make", "check", *KERNEL),
        build=("test/txhdr", ("txhdr", *KERNEL)),
    ),
    67: Replay(
        file="b43-next/phy_ac.c",
        fixed="if (is_43602)\n\t\t\tb43_phy_write(dev, post_bw1f_raw_43602[i].reg,",
        broken="if (is_43602 && false)\n\t\t\tb43_phy_write(dev, post_bw1f_raw_43602[i].reg,",
        run=("./bcm43602_check.sh",),
    ),
    131: Replay(
        file="b43-next/phy_ac.c",
        fixed="width == NL80211_CHAN_WIDTH_80 &&\n\t\t !is_43602)",
        broken="width == NL80211_CHAN_WIDTH_80)",
        run=("./bcm43602_check.sh",),
    ),
    215: Replay(
        file="b43-next/main.c",
        fixed="if (!b43_device_is_enabled(dev)) {\n\t\tb43err(dev->wl, \"The wireless core did not come out of reset",
        broken="if (!b43_device_is_enabled(dev) && false) {\n\t\tb43err(dev->wl, \"The wireless core did not come out of reset",
        run=("./build/core_reset_test",),
        build=("test/unit", ("build/core_reset_test",)),
    ),
    229: Replay(
        file="b43-next/phy_ac.c",
        fixed="if (!on || width != NL80211_CHAN_WIDTH_80)",
        broken="if (true)",
        run=("./ac_trace", "capdiff", "d6220"),
    ),
}


@pytest.fixture(scope="module")
def tree(tmp_path_factory: pytest.TempPathFactory) -> Path:
    copy = tmp_path_factory.mktemp("replay") / "src"
    skip = shutil.ignore_patterns(".git", "build", "build-*", "*.o", "*.ko", "ac_trace", "txhdr.bin", "__pycache__")
    shutil.copytree(REPO, copy, ignore=skip, symlinks=True)
    return copy


def build_and_run(tree: Path, *, replay: Replay) -> subprocess.CompletedProcess[str]:
    folder, targets = replay.build
    built = subprocess.run(["make", *targets], cwd=tree / folder, capture_output=True, text=True, check=False)
    assert built.returncode == 0, built.stdout[-2000:] + built.stderr[-2000:]
    return subprocess.run(replay.run, cwd=tree / folder, capture_output=True, text=True, check=False)


@pytest.mark.parametrize("issue", REPLAYS)
def test_replay_passes_with_the_fix_and_fails_without_it(tree: Path, issue: int) -> None:
    replay = REPLAYS[issue]
    source = tree / replay.file
    text = source.read_text()
    assert text.count(replay.fixed) == 1, "the fix has moved, update this replay"

    done = build_and_run(tree, replay=replay)
    assert done.returncode == 0, done.stdout[-2000:] + done.stderr[-2000:]
    source.write_text(text.replace(replay.fixed, replay.broken))
    try:
        assert build_and_run(tree, replay=replay).returncode != 0
    finally:
        source.write_text(text)


def test_table_names_each_replay_and_each_named_test_exists() -> None:
    section = (REPO / "docs/bcm43602/testing.md").read_text().split("## 11. Replays of fixed driver bugs")[1]
    rows = {int(m[1]): m[0] for m in re.finditer(r"^\| #(\d+) \|.*$", section, re.MULTILINE)}
    assert {issue for issue, row in rows.items() if "| no hardware |" in row} >= set(REPLAYS)
    for issue, row in rows.items():
        files = re.findall(r"`(test/[^`]+|scripts/[^`]+)`", row)
        assert files or "no replay" in row, issue
        assert all((REPO / name).exists() for name in files), (issue, files)
