#!/usr/bin/env python3
"""Two-stream rates of brcmfmac against b43-next (#285). Run as root on the MacBook, in a hardware job.

    python3 scripts/bcm43602/measure_dut_stock_streams.py --grid 'b43=ap:36-80,bcm43602_tx_high_fallback_mcs=4'

Order: brcmfmac, run-grid.sh with one b43-next arm, brcmfmac again. Two samplers run all the time, five times a second:
the access point gives the rate, MCS and stream count of the last frame that it received and its count of received
bytes, and this computer gives its own TX rate. Each line gets the clock of this computer when it arrives. The received
bytes give the throughput, so no address and no iperf3 output is needed. The summary has one line for each time of steady upload.
Uploads that follow each other with no pause are one line.
"""
from __future__ import annotations

import argparse
import os
import pathlib
import re
import statistics
import subprocess
import sys
import threading
import time

HERE = pathlib.Path(__file__).resolve().parent
PCI = pathlib.Path("/sys/bus/pci/devices/0000:03:00.0")
BCM_REPO = pathlib.Path("/home/kang/repos/bcm43602-driver")
STOCK_TOOL = BCM_REPO / "tools/measure_dut_stock_speed.py"
FORK_MODULE = pathlib.Path("/sys/module/b43_next")
INTERVAL_S = 0.2
MAX_SAMPLES_COUNT = 15000
UPLOAD_MIN_MBPS = 40.0  # the TCP answers of a download stay far below this
UPLOAD_MIN_S = 8.0
PART_MIN_S = 20.0  # upload time that a part needs
GAP_MAX_S = 3.0
ONE_STREAM_MAX_MBPS = 433.3
HIGH_RATE_MIN_MBPS = 700.0  # two streams at MCS 8 and 80 MHz give 702
MOSTLY_PCT, RARELY_PCT, DRIFT_MAX_PCT = 50.0, 10.0, 15.0
STOCK_LIMIT_S = 600
POWER_INTERVAL_S = 5.0
SIGNAL_MAX_DB = 3.0  # a larger difference at the access point is a power difference

# Runs on the access point. One line each time, also with no station, so a closed ssh ends the loop.
AP_PROGRAM = r"""
set -o pipefail
ifc="$(iw dev | awk '$1 == "Interface" { i = $2 } $1 == "type" && $2 == "AP" { print i; exit }')"
for ((n = 0; n < %d; n++)); do
  iw dev "$ifc" station dump 2>/dev/null | awk '
    $1 == "Station" { seen++ }
    seen == 1 && $1 == "rx" && $2 == "bytes:" { b = $3 }
    seen == 1 && $1 == "signal:" { s = $2 }
    seen == 1 && $1 == "rx" && $2 == "bitrate:" { r = $0; sub(/^[ \t]*rx bitrate:[ \t]*/, "", r) }
    END { print "bytes=" (b == "" ? "-" : b) " signal=" (s == "" ? "-" : s) " rate=" (r == "" ? "-" : r) }' || exit 0
  sleep %s
done
""" % (MAX_SAMPLES_COUNT, INTERVAL_S)


def name_driver(pci_driver: str, *, fork_loaded: bool) -> str:
    """The driver on the card. The other two drivers share a bus bridge, so the fork is known by its module."""
    if pci_driver == "brcmfmac":
        return "brcmfmac"
    return "b43-next" if fork_loaded else "reference"


def parse_rate(text: str) -> dict[str, float | int | None]:
    """Mbit/s, VHT MCS, stream count and width of one `iw` bitrate text. A missing part is None."""
    def number(regex: str) -> str | None:
        found = re.search(regex, text)
        return found.group(1) if found else None
    mbps, mcs, nss, width = (number(r) for r in (r"([\d.]+) MBit/s", r"VHT-MCS (\d+)", r"VHT-NSS (\d+)", r"(\d+)MHz"))
    return {"mbps": float(mbps) if mbps else None, "mcs": int(mcs) if mcs else None,
            "nss": int(nss) if nss else None, "width": int(width) if width else None}


def parse_ap_line(line: str, *, t: float) -> dict | None:
    """One sample of the access point, or None for a line without a byte count."""
    found = re.match(r"bytes=(\d+) (?:signal=(\S+) )?rate=(.*)$", line.strip())
    if not found:
        return None
    signal = int(found.group(2)) if re.fullmatch(r"-\d+", found.group(2) or "") else None
    return {"t": t, "bytes": int(found.group(1)), "signal_dbm": signal, **parse_rate(found.group(3))}


def parse_power(info: str, *, reg: str, channels: str) -> dict:
    """TX power and channel of `iw dev X info`, country of each `iw reg get` part, and the limit of channel 36.

    Only these values are kept, because `iw dev X info` also has an address and a network name.
    """
    def first(regex: str, text: str) -> str | None:
        found = re.search(regex, text)
        return found.group(1) if found else None
    block = first(r"\[36\]([\s\S]*?)(?:\n\s*\* \d+ MHz|\Z)", channels) or ""
    return {"txpower_dbm": first(r"txpower (-?[\d.]+) dBm", info), "channel": first(r"channel (\d+)", info),
            "width": first(r"width: (\d+) MHz", info),
            "domains": re.findall(r"(?m)^(global|phy#\d+)[^\n]*\ncountry (\S+?):", reg),
            "rules_5150": re.findall(r"(?m)^\s*(\((?:5150|5170) - .*)$", reg),
            "ch36_limit_dbm": first(r"Maximum TX power: ([\d.]+) dBm", block)}


def read_power(dev: str) -> dict:
    """`parse_power` of this computer now."""
    def iw(*argv: str) -> str:
        return subprocess.run(["iw", *argv], capture_output=True, text=True, check=False).stdout
    phy = (pathlib.Path("/sys/class/net") / dev / "phy80211").resolve().name
    return parse_power(iw("dev", dev, "info"), reg=iw("reg", "get"), channels=iw("phy", phy, "channels"))


def find_uploads(ap: list[dict]) -> list[list[dict]]:
    """Runs of samples with a fast growing byte count. Each sample gets `rx_mbps`, over about one second."""
    out: list[list[dict]] = []
    first = 0
    for i, now in enumerate(ap):
        while now["t"] - ap[first]["t"] > 1.0 and first < i:
            first += 1
        past = ap[max(first - 1, 0)]
        dt, grown = now["t"] - past["t"], now["bytes"] - past["bytes"]
        if not 0 < dt <= GAP_MAX_S or grown < 0:
            continue
        sample = {**now, "rx_mbps": grown * 8 / dt / 1e6}
        if sample["rx_mbps"] < UPLOAD_MIN_MBPS:
            continue
        if out and sample["t"] - out[-1][-1]["t"] <= GAP_MAX_S:
            out[-1].append(sample)
        else:
            out.append([sample])
    return [u for u in out if u[-1]["t"] - u[0]["t"] >= UPLOAD_MIN_S]


def share_pct(flags: list[bool]) -> float | None:
    """Percent of true values, None for an empty list."""
    return 100 * sum(flags) / len(flags) if flags else None


def summarize_upload(samples: list[dict], *, dut: list[dict]) -> dict:
    """Driver, mean throughput and rate shares of one upload."""
    start, end = samples[0]["t"], samples[-1]["t"]
    own = [d for d in dut if start <= d["t"] <= end]
    drivers = {d["driver"] for d in own}
    span = end - start
    return {
        "t": start, "driver": drivers.pop() if len(drivers) == 1 else "unknown", "samples_count": len(samples),
        "upload_s": span,
        "signal_dbm": statistics.median([s["signal_dbm"] for s in samples if s.get("signal_dbm") is not None] or [0]) or None,
        "mean_mbps": (samples[-1]["bytes"] - samples[0]["bytes"]) * 8 / span / 1e6,
        "over_one_stream_pct": share_pct([s["rx_mbps"] > ONE_STREAM_MAX_MBPS for s in samples]),
        "ap_high_pct": share_pct([s["nss"] == 2 and (s["mcs"] or 0) >= 8 for s in samples if s["mcs"] is not None]),
        "width_ok_pct": share_pct([s["width"] == 80 for s in samples if s["mcs"] is not None]),
        "dut_high_pct": share_pct([d["mbps"] >= HIGH_RATE_MIN_MBPS for d in own if d["mbps"]]),
    }


def mean(values: list[float]) -> float | None:
    """Mean, None for an empty list."""
    return sum(values) / len(values) if values else None


def decide_row(dut_pct: float | None, *, ap_pct: float | None) -> str:
    """The row of the table in #285."""
    if dut_pct is None or ap_pct is None:
        return "not measured"
    if dut_pct >= MOSTLY_PCT and ap_pct >= MOSTLY_PCT:
        return "works"
    if dut_pct >= MOSTLY_PCT and ap_pct <= RARELY_PCT:
        return "tried but failing"
    if dut_pct < MOSTLY_PCT and ap_pct <= RARELY_PCT:
        return "avoided, unknown"
    return "no decision"


def decide_drift(first: float | None, *, second: float | None) -> tuple[float | None, bool]:
    """Difference of the two brcmfmac means in percent of their mean, and whether b43-next may be compared."""
    if first is None or second is None:
        return None, False
    drift = 100 * abs(first - second) / ((first + second) / 2)
    return drift, drift <= DRIFT_MAX_PCT


def report(uploads: list[dict], *, marks: dict[str, float]) -> tuple[list[str], bool]:
    """Summary lines, and whether each part has its uploads. MARKS: the start time of b43 and of brcmfmac 2."""
    parts: dict[str, list[dict]] = {"brcmfmac 1": [], "b43-next": [], "brcmfmac 2": []}
    lines = []
    for u in uploads:
        part = u["driver"]
        if part == "brcmfmac":
            part = "brcmfmac 1" if u["t"] < marks["b43"] else "brcmfmac 2"
        lines.append(f"upload {part}: " + " ".join(
            f"{k}={'-' if v is None else round(v, 1)}" for k, v in u.items() if k not in ("t", "driver")))
        if part in parts:
            parts[part].append(u)
    means = {}
    for part, us in parts.items():
        def over(key: str) -> float | None:
            return mean([u[key] for u in us if u[key] is not None])
        means[part] = over("mean_mbps")
        width = over("width_ok_pct")
        lines.append(f"part {part}: upload_s={sum(u['upload_s'] for u in us):.0f} mean_mbps={means[part] and round(means[part], 1)} "
                     f"width_80_mhz={'yes' if width is not None and width >= 90 else 'no'} "
                     f"row={decide_row(over('dut_high_pct'), ap_pct=over('ap_high_pct'))}")
    drift, valid = decide_drift(means["brcmfmac 1"], second=means["brcmfmac 2"])
    lines.append(f"drift_pct={drift and round(drift, 1)} limit={DRIFT_MAX_PCT} b43_next_compared={'yes' if valid else 'no'}")
    levels = {part: [u["signal_dbm"] for u in us if u["signal_dbm"] is not None] for part, us in parts.items()}
    stock = mean(levels["brcmfmac 1"] + levels["brcmfmac 2"])
    fork = mean(levels["b43-next"])
    more = None if stock is None or fork is None else stock - fork
    lines.append(f"signal_brcmfmac_minus_b43_next_db={'-' if more is None else round(more, 1)} limit={SIGNAL_MAX_DB} "
                 f"power_difference={'unknown' if more is None else 'yes' if abs(more) > SIGNAL_MAX_DB else 'no'}")
    return lines, all(sum(u["upload_s"] for u in us) >= PART_MIN_S for us in parts.values())


def ap_is_ready(text: str) -> bool:
    """Whether `iw dev` of the access point shows an AP interface on channel 36 at 80 MHz."""
    return any(re.search(r"type AP\b", part) and re.search(r"channel 36 \(.*width: 80 MHz", part)
               for part in text.split("Interface ")[1:])


def read_ap(host: str, *, user: str) -> str:
    """`iw dev` of the access point. It can hold addresses, so it is never printed."""
    return subprocess.run(["runuser", "-u", user, "--", "ssh", "-n", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5",
                           host, "iw", "dev"], capture_output=True, text=True, check=False).stdout


def sample_ap(host: str, *, user: str, out: list[dict], log, stop: threading.Event) -> None:
    """Keep the samples of the access point until STOP. The connection starts again when it ends early."""
    while not stop.is_set():
        with subprocess.Popen(["runuser", "-u", user, "--", "ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5",
                               "-o", "ServerAliveInterval=5", host, "bash", "-s"], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True) as proc:
            proc.stdin.write(AP_PROGRAM)
            proc.stdin.close()
            for line in proc.stdout:
                sample = parse_ap_line(line, t=time.time())
                if sample:
                    out.append(sample)
                    log.write(f"ap {sample}\n")
                if stop.is_set():
                    break
            proc.terminate()
        stop.wait(1)


def sample_dut(*, out: list[dict], powers: list[dict], log, stop: threading.Event) -> None:
    """Keep the driver name, the TX rate and each new power setting of this computer until STOP."""
    next_power = 0.0
    while not stop.wait(INTERVAL_S):
        nets = sorted(PCI.glob("**/net/*/phy80211"))
        if not nets:
            continue
        dev = nets[0].parent.name
        driver = name_driver((PCI / "driver").resolve().name, fork_loaded=FORK_MODULE.exists())
        text = subprocess.run(["iw", "dev", dev, "link"], capture_output=True, text=True, check=False).stdout
        found = re.search(r"tx bitrate:(.*)", text)
        if found:
            sample = {"t": time.time(), "driver": driver, **parse_rate(found.group(1))}
            out.append(sample)
            log.write(f"dut {sample}\n")
            if sample["t"] >= next_power:
                next_power = sample["t"] + POWER_INTERVAL_S
                power = {"driver": driver, **read_power(dev)}
                log.write(f"power t={sample['t']} {power}\n")
                if power not in powers:
                    powers.append(power)


def run_logged(argv: list[str], *, path: pathlib.Path, limit_s: int, env: dict[str, str] | None = None) -> int:
    """Run one program with its output in PATH. A timeout gives 124."""
    with path.open("w") as out:
        try:
            return subprocess.run(argv, stdout=out, stderr=subprocess.STDOUT, timeout=limit_s, check=False,
                                  env={**os.environ, **(env or {})}).returncode
        except subprocess.TimeoutExpired:
            return 124


def restore() -> int:
    """Give the card back after a stopped run: first the fork, then brcmfmac. Safe to run more than once."""
    fork = subprocess.run(["bash", str(HERE / "cleanup-step1.sh")], check=False).returncode
    stock = subprocess.run(["python3", str(STOCK_TOOL), "--restore"], check=False).returncode
    return fork or stock


def main(argv: list[str] | None = None) -> int:
    """Run the three parts and print the summary. 0 when each part has its uploads."""
    p = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    p.add_argument("--grid", help="one arm of run-grid.sh")
    p.add_argument("--restore", action="store_true", help="only give the card back (the cleanup of the job)")
    p.add_argument("--ap-host", default="root@z83-arch")
    p.add_argument("--ap-addr")
    p.add_argument("--sta-addr")
    args = p.parse_args(argv)
    if args.restore:
        return restore()
    if not (args.grid and args.ap_addr and args.sta_addr):
        p.error("--grid, --ap-addr and --sta-addr are required")
    out = pathlib.Path(os.environ.get("AJOB_OUT_DIR") or os.environ.get("AJOB_OUT") or "build-out").resolve()
    out.mkdir(parents=True, exist_ok=True)
    user = BCM_REPO.owner()
    if not ap_is_ready(read_ap(args.ap_host, user=user)):
        print("the access point is not on channel 36 at 80 MHz; nothing was started")
        return 2
    # Linux keeps channel 36 closed after KR/0 of the driver load, so a join finds no access point there (job 16804).
    # US opens it. The firmware then gets KR/8, which allows 80 MHz. The access point announces KR, and a change from
    # US to KR after the join sends KR/0 again. So it announces no country while brcmfmac runs (as in job 16666).
    stock = ["python3", str(STOCK_TOOL), "--ap-host", args.ap_host, "--ap-addr", args.ap_addr, "--sta-addr", args.sta_addr,
             "--country", "US", "--station-countries", "none", "--firmware-countries", "KR/8", "--seconds", "15",
             "--repeat-count", "3", "--ap-country-off"]
    ap: list[dict] = []
    dut: list[dict] = []
    powers: list[dict] = []
    marks: dict[str, float] = {}
    codes: dict[str, int] = {}
    stop = threading.Event()
    with (out / "samples.txt").open("w") as log:
        threads = [threading.Thread(target=sample_ap, args=(args.ap_host,), daemon=True,
                                    kwargs={"user": user, "out": ap, "log": log, "stop": stop}),
                   threading.Thread(target=sample_dut, daemon=True,
                                    kwargs={"out": dut, "powers": powers, "log": log, "stop": stop})]
        for t in threads:
            t.start()
        try:
            codes["brcmfmac 1"] = run_logged(stock, path=out / "brcmfmac-1.txt", limit_s=STOCK_LIMIT_S)
            marks["b43"] = time.time()
            if codes["brcmfmac 1"] == 0:
                codes["b43-next"] = run_logged(
                    ["bash", str(HERE / "run-grid.sh")], path=out / "b43-next.txt", limit_s=1200,
                    env={"GRID": args.grid, "AP_ADDR": args.ap_addr, "STA_ADDR": args.sta_addr, "AJOB_OUT": str(out)})
                if codes["b43-next"] == 124:
                    restore()
                codes["brcmfmac 2"] = run_logged(stock, path=out / "brcmfmac-2.txt", limit_s=STOCK_LIMIT_S)
        finally:
            stop.set()
            for t in threads:
                t.join(timeout=10)
            if 124 in codes.values():
                restore()
    lines, complete = report([summarize_upload(u, dut=dut) for u in find_uploads(ap)], marks=marks)
    lines = [f"exit codes: {codes}", f"samples: ap {len(ap)} dut {len(dut)}", *(f"power {p}" for p in powers), *lines]
    (out / "streams.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0 if complete and len(codes) == 3 and not any(codes.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
