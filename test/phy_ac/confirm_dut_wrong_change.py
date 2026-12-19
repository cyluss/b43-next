#!/usr/bin/env python3
"""Show that the tests fail on small wrong driver changes (#249).

Each change goes into a copy of the tree, one at a time. Nothing is loaded on a
device. For each change the output has one row:

- build: the module still builds, so the change is a fault and not a typing error.
- failed: the test steps that failed. "none" is a gap in the tests.
- trace: "differs" when the register trace of the harness is not the same as
  without the change. Only a comparison with a capture can then see the fault.

Exit 0 when each result is the expected one of the list, 1 when not.
"""

import argparse
import dataclasses
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
KSRC = os.environ.get("KSRC") or f"/lib/modules/{platform.release()}/build"
JOBS = f"-j{os.cpu_count()}"
STEPS = {
    "unit": ("make", JOBS, "-C", "test/unit", "check"),
    "txhdr": ("make", JOBS, "-C", "test/txhdr", "check", f"K={KSRC}", f"KG={KSRC}"),
}
MODULE = ("make", JOBS, f"KSRC={KSRC}", "B43_NEXT_PHYS=ac")
TRACE = ("test/unit/ac_trace", "full", "bcm43602")


@dataclasses.dataclass(frozen=True)
class WrongChange:
    """One fault: the right text, the wrong text, the steps that must fail, and the issue of the gap if none does."""

    group: str
    file: str
    right: str
    wrong: str
    failed: frozenset[str] = frozenset()
    gap_issue: int | None = None


PHY = "b43-next/phy_ac.c"
XMIT = "b43-next/xmit.c"
DMA = "b43-next/dma.c"

CHANGES = {
    "skip_txiqlo_cal": WrongChange(
        "calibration step",
        PHY,
        "\tb43_phy_ac_txiqlo_run(dev);\n\tb43_phy_ac_txcal_tone_stop(dev);",
        "\tif (false)\n\t\tb43_phy_ac_txiqlo_run(dev);\n\tb43_phy_ac_txcal_tone_stop(dev);",
        gap_issue=271,
    ),
    "skip_idle_tssi_cal": WrongChange(
        "calibration step",
        PHY,
        "\tb43_phy_ac_cal_idle_tssi(dev);\n\tif (!",
        "\tif (false)\n\t\tb43_phy_ac_cal_idle_tssi(dev);\n\tif (!",
        gap_issue=271,
    ),
    "skip_rxiq_coeffs": WrongChange(
        "calibration step",
        PHY,
        "\tb43_phy_ac_rxiqcal_coeffs_write(dev);\n\tb43_phy_ac_loopback_radio_restore(dev);",
        "\tif (false)\n\t\tb43_phy_ac_rxiqcal_coeffs_write(dev);\n\tb43_phy_ac_loopback_radio_restore(dev);",
        gap_issue=271,
    ),
    "rxiq_coeffs_last_core_missing": WrongChange(
        "missing core",
        PHY,
        "dev->phy.ac->num_cores) {\n\t\tu16 stride = (u16)(c * 0x200);\n\t\ts16 a, b;",
        "dev->phy.ac->num_cores - 1) {\n\t\tu16 stride = (u16)(c * 0x200);\n\t\ts16 a, b;",
        gap_issue=271,
    ),
    "txcal_tone_first_core_missing": WrongChange(
        "missing core",
        PHY,
        "\t\tu16 st = (u16)(c * 0x200);\n\n\t\tb43_phy_maskset(dev, 0x073a + st, (u16)~0x0100, 0);",
        "\t\tu16 st = (u16)(c * 0x200);\n\n\t\tif (!c)\n\t\t\tcontinue;\n"
        "\t\tb43_phy_maskset(dev, 0x073a + st, (u16)~0x0100, 0);",
        gap_issue=271,
    ),
    "tx_header_cores_missing": WrongChange(
        "missing core",
        XMIT,
        "cpu_to_le16(phy0 | txant);",
        "cpu_to_le16(phy0);",
        gap_issue=272,
    ),
    "tx_rate_mcs9_at_20mhz": WrongChange(
        "wrong rate",
        XMIT,
        "(!r->bw && r->nss <= 2 && r->rate == 9)",
        "(false && !r->bw && r->nss <= 2 && r->rate == 9)",
        frozenset({"txhdr"}),
    ),
    "mcs_limit_on_other_chips": WrongChange(
        "wrong rate",
        XMIT,
        "if (dev->dev->core_rev == 49 && r->nss >= 2)",
        "if (r->nss >= 2)",
        frozenset({"txhdr"}),
    ),
    "mcs_limit_on_one_stream": WrongChange(
        "wrong rate",
        XMIT,
        "if (dev->dev->core_rev == 49 && r->nss >= 2)",
        "if (dev->dev->core_rev == 49)",
        frozenset({"txhdr"}),
    ),
    "fallback_for_one_stream": WrongChange(
        "wrong rate",
        XMIT,
        "t[0].enc == B43_TX_VHT && t[0].nss >= 2 && t[0].rate >= 8)",
        "t[0].enc == B43_TX_VHT && t[0].rate >= 8)",
        frozenset({"txhdr"}),
    ),
    "status_fallback_rate_count": WrongChange(
        "wrong rate in the status",
        XMIT,
        "DIV_ROUND_UP(status->rate_tries[i], mpdus);",
        "DIV_ROUND_UP(status->rate_tries[0], mpdus);",
        failed=frozenset({"txhdr"}),
    ),
    "status_one_attempt": WrongChange(
        "wrong rate in the status",
        XMIT,
        "rates[0].count = DIV_ROUND_UP(status->frame_count, mpdus);",
        "rates[0].count = 1;",
        failed=frozenset({"txhdr", "unit"}),
    ),
    "status_all_mpdus_acked": WrongChange(
        "wrong rate in the status",
        XMIT,
        "mpdus - status->mpdus_lost : status->acked;",
        "mpdus : status->acked;",
        failed=frozenset({"txhdr", "unit"}),
    ),
    "status_word_wrong_bits": WrongChange(
        "wrong rate in the status",
        "b43-next/main.c",
        "stat->rate_tries[1] = (w[2] >> 16) & 0xff;",
        "stat->rate_tries[1] = (w[2] >> 8) & 0xff;",
        gap_issue=274,
    ),
    "block_ack_bit_off_by_one": WrongChange(
        "wrong rate in the status",
        XMIT,
        "(sn - status->ba_ssn) & IEEE80211_MAX_SN;",
        "(sn - status->ba_ssn + 1) & IEEE80211_MAX_SN;",
        frozenset({"txhdr", "unit"}),
    ),
    "resend_lost": WrongChange(
        "lost resend",
        DMA,
        "queue >= B43_QOS_QUEUE_NUM || !info->control.vif)\n\t\treturn false;\n\thdr->frame_control |=",
        "queue >= B43_QOS_QUEUE_NUM || info->control.vif)\n\t\treturn false;\n\thdr->frame_control |=",
        gap_issue=275,
    ),
    "resend_without_retry_bit": WrongChange(
        "lost resend",
        DMA,
        "\thdr->frame_control |= cpu_to_le16(IEEE80211_FCTL_RETRY);\n\tskb_queue_head(",
        "\tskb_queue_head(",
        gap_issue=275,
    ),
}


def run(command: tuple[str, ...], *, tree: Path) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "AC_CHANNEL": "36", "AC_BW": "80"} if command == TRACE else None
    return subprocess.run(command, cwd=tree, capture_output=True, text=True, errors="replace", check=False, env=env)


def copy_tree(folder: Path) -> Path:
    tree = folder / "src"
    skip = shutil.ignore_patterns(".git", "build", "build-*", "*.o", "*.ko", "ac_trace", "txhdr.bin", "__pycache__")
    shutil.copytree(REPO, tree, ignore=skip, symlinks=True)
    return tree


def failed_steps(tree: Path) -> frozenset[str]:
    return frozenset(name for name, command in STEPS.items() if run(command, tree=tree).returncode != 0)


def misplaced() -> list[str]:
    """Names of the changes whose right text is not in its file exactly one time."""
    return [name for name, c in CHANGES.items() if (REPO / c.file).read_text().count(c.right) != 1]


def confirm(tree: Path) -> bool:
    baseline = run(MODULE, tree=tree)
    if baseline.returncode or failed_steps(tree):
        sys.exit("the tree without a change does not build or does not pass: " + baseline.stderr[-2000:])
    trace = run(TRACE, tree=tree)
    if not trace.stdout or run(TRACE, tree=tree).stdout != trace.stdout:
        sys.exit("the trace without a change is empty or not the same two times")
    ok = True
    print("change\tkind\tbuild\tfailed\ttrace\tas expected\tgap issue", flush=True)
    for name, change in CHANGES.items():
        source = tree / change.file
        text = source.read_text()
        source.write_text(text.replace(change.right, change.wrong))
        try:
            built = run(MODULE, tree=tree).returncode == 0
            failed = failed_steps(tree)
            differs = run(TRACE, tree=tree).stdout != trace.stdout
        finally:
            source.write_text(text)
        good = built and failed == change.failed
        ok = ok and good
        row = (name, change.group, "yes" if built else "NO", ",".join(sorted(failed)) or "none")
        print(*row, "differs" if differs else "same", "yes" if good else "NO", change.gap_issue or "-", sep="\t", flush=True)
    return ok


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--list", action="store_true", help="only check that each change finds its text")
    args = parser.parse_args()
    if names := misplaced():
        sys.exit("the text of these changes has moved: " + ", ".join(names))
    if args.list:
        print(*CHANGES, sep="\n")
        return 0
    with tempfile.TemporaryDirectory() as folder:
        return 0 if confirm(copy_tree(Path(folder))) else 1


if __name__ == "__main__":
    sys.exit(main())
