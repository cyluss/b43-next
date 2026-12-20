#!/usr/bin/env python3
"""Save the calibration results that the driver keeps in debugfs, and print their state for each core (#242).

    get_dut_calibration_state.py --dfs-dir DIR --start
    get_dut_calibration_state.py --dfs-dir DIR --label assoc --out-dir OUT [--before OUT/cal-first.txt]

Needs root and a build with B43_NEXT_DEBUG=y B43_NEXT_CALSTAT=y. --start turns the record on. Use it before the
interface goes up, then the first calibration is in the record.

The values go to OUT/cal-LABEL.txt only, with mode 600. They are not public, so the output has states only: zero or
set, equal to another core, changed since --before. The script does not read cal/all and cal/txpwr: they hold words
of the SROM.
"""

import argparse
import os
import re
import sys
from pathlib import Path

# The files under cal/ to save. None of them has a word of the SROM.
ENTRIES = (
    "txiqlo/coef",
    "txiqlo/cal",
    "txiqlo/res",
    "txiqlo/gaincurve",
    "txiqlo/rfctl",
    "rxiq/comp",
    "idle_tssi/sum",
    "idle_tssi/idx",
)
PAIR = re.compile(r"(\w+)=(\S+)")


def results(text: str) -> dict[str, dict[str, tuple[str, ...]]]:
    """The last value of each result, as {result: {core: words}}."""
    found: dict[str, dict[str, tuple[str, ...]]] = {}
    for line in text.splitlines():
        field = dict(PAIR.findall(line))
        core = field.get("core")
        if core is None:
            continue
        kind = (field.get("cal"), field.get("entry"))
        if kind == ("txiqlo", "coef"):
            words = tuple(field["coef"].split(","))
            found.setdefault("tx_iq", {})[core] = words[:2]
            found.setdefault("tx_lo", {})[core] = words[2:]
            found.setdefault("tx_lo_dac", {})[core] = tuple(field["lo_dac"].split(","))
        elif kind == ("rxiq", "comp"):
            found.setdefault("rx_iq", {})[core] = (field["a"], field["b"])
        elif kind == ("idle_tssi", "idx"):
            found.setdefault("idle_tssi", {})[core] = (field["idx"],)
    return found


def states(*, now: str, before: str | None) -> list[str]:
    """One line for each result and core. No line has a value."""
    old = results(before) if before is not None else {}
    lines = []
    for name, cores in results(now).items():
        for core, words in sorted(cores.items()):
            same = [other for other in sorted(cores) if other != core and cores[other] == words]
            text = f"{name} core {core}: {'set' if any(int(word, 16) for word in words) else 'zero'}"
            text += f", equal to core {','.join(same)}" if same else ", differs from the other cores"
            if before is not None:
                last = old.get(name, {}).get(core)
                text += ", no earlier value" if last is None else ", same as before" if last == words else ", changed"
            lines.append(text)
    return lines


def rfctl_states(text: str) -> list[str]:
    """#294: the RF control fields of the TX calibrations on the chip. 0x?727 has bits 1:0 and 0x?73c has bits 3:0."""
    lines = []
    for line in text.splitlines():
        field = dict(PAIR.findall(line))
        if field.get("entry") != "rfctl":
            continue
        got = (int(field["r727"], 16) & 0x3, int(field["r73c"], 16) & 0xF)
        state = {(0x3, 0x5): "set", (0, 0): "clear"}.get(got, "mixed")
        step = {"0152": "first", "022a": "second"}.get(field["site"], "unknown")
        lines.append(f"tx_rf_control core {field['core']}, {step} calibration: {state}")
    return lines


def start(dfs: Path) -> int:
    switch = dfs / "cal/enable"
    try:
        switch.write_text("1")
        on = switch.read_text().strip() == "1"
    except OSError as err:
        print(f"calibration record: not started ({err.strerror})")
        return 1
    print(f"calibration record: {'started' if on else 'not started'}")
    return 0 if on else 1


def save(*, dfs: Path, label: str, out_dir: Path, before: Path | None) -> int:
    text, missing = "", []
    for entry in ENTRIES:
        try:
            text += (dfs / "cal" / entry).read_text()
        except OSError:
            missing.append(entry)
    target = out_dir / f"cal-{label}.txt"
    with os.fdopen(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as out:
        out.write(text)
    earlier = before.read_text() if before is not None and before.exists() else None
    channels = sorted(set(re.findall(r"\bch=(\d+) .*\bentry=coef\b", text)), key=int)
    print(f"cal {label}: {len(text.splitlines())} records, transmit results of channel {','.join(channels) or 'none'}")
    for line in states(now=text, before=earlier) + rfctl_states(text):
        print(f"cal {label}: {line}")
    if missing:
        print(f"cal {label}: no file {' '.join(missing)}")
    return 0 if channels and not missing else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--dfs-dir", type=Path, required=True, help="debugfs folder of the device (b43_next/phyN)")
    parser.add_argument("--start", action="store_true", help="turn the record on and stop")
    parser.add_argument("--label", help="name of this reading")
    parser.add_argument("--out-dir", type=Path, help="folder for cal-LABEL.txt")
    parser.add_argument("--before", type=Path, help="an earlier cal-LABEL.txt to compare with")
    args = parser.parse_args(argv)
    if args.start:
        return start(args.dfs_dir)
    if not args.label or not args.out_dir:
        parser.error("--label and --out-dir are necessary without --start")
    return save(dfs=args.dfs_dir, label=args.label, out_dir=args.out_dir, before=args.before)


if __name__ == "__main__":
    sys.exit(main())
