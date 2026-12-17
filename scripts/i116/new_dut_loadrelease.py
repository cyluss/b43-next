"""#116: make the redacted releases of the macOS load-phase traces. Runs on mbp.

  new_dut_loadrelease.py TRACE_DIR --ssid-file F [--station-mac-file F] [--ap-mac-file F]
      [--stamps S,S] --b43trace-src DIR [--out-dir DIR]

TRACE_DIR holds vfio-trace-load-<phase>-<stamp>.log.zst. Default stamps:
all 20261213-* runs and 20261210-232351.
--ssid-file: the SSID bytes (one SSID per line).
--station-mac-file, --ap-mac-file (optional, #121): one MAC per line (several
AP MACs allowed). The tool finds the MACs in the decoded ops of all files
(lib_dut_loadrelease.find_macs: SROM MAC words, SHM 0x078c, all RCMTA rows,
AMT). A given file must agree with the trace. Without a file the
found MACs are used. Contradicting or missing MACs: exit 1.
Paths named wljoin*, psk*, brcmfmac*.txt or under NetworkManager are refused.

Per file: zstd -dc, drop every raw line except BAR0 accesses and config
writes (BAR2, vfio_guest_stack and vfio_psm_sample counted and dropped),
decode with b43trace.bus.mmio2ops (format qemu-vfio), decode the
chanspec writes, redact (lib_dut_loadrelease.redact_release), count leaks.
Raw and decoded files live in a private temp dir that is removed on exit.
--b43trace-src: the src folder of b43-next-trace-tools. One decoder reads all
phases of a run in order, because the core list is in the boot phase only
(#125). An access to an unknown core is a leak count.

Writes to --out-dir (default $AJOB_OUT_DIR): <name>-redacted-ops.txt.gz
(gzip -9n), srom.txt (MAC words 0), summary.txt, counts.tsv, sha256.txt.
Exits 1 if any leak count is not 0 or two runs give different srom.txt.
Prints names, counts, MAC source kinds and decoded band, channel and width only.
"""

import argparse
import hashlib
import importlib
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

_HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))
import lib_dut_loadrelease as lr  # noqa: E402

PHASES = ("boot", "sta", "assoc", "upload", "download", "idle")
LEAK_KEYS = ("station_mac", "ap_mac", "ssid", "srom_mac", "key_port", "other", "ascii_run", "key_table", "unknown_core",
             "rcmta_mac")
RAW_KEYS = ("keep", "bar2", "guest_stack", "psm_sample", "other")


def _read_secret_file(path):
    lr.check_input_path(path)
    return pathlib.Path(path).read_bytes()


def _read_macs(path):
    return None if path is None else lr.parse_macs(_read_secret_file(path).decode("ascii"))


def _default_stamps(trace_dir):
    names = sorted(p.name for p in trace_dir.glob("vfio-trace-load-boot-*.log.zst"))
    stamps = [n.removeprefix("vfio-trace-load-boot-").removesuffix(".log.zst") for n in names]
    return [s for s in stamps if s.startswith("20261213-") or s == "20261210-232351"]


def _decode(src, *, ops, mmio2ops, decoder):
    """Filter and decode one raw file into `ops` (private temp dir). Return raw counts.

    `decoder` keeps its state from the phases before. The line format is that of `b43trace mmio2ops`."""
    raw = ops.with_suffix(".raw")
    counts = dict.fromkeys(RAW_KEYS, 0)
    with subprocess.Popen(["zstd", "-q", "-dc", str(src)], stdout=subprocess.PIPE, text=True) as zp, open(
        raw, "w", encoding="utf-8"
    ) as f:
        for line in zp.stdout:
            cat = lr.raw_category(line)
            counts[cat] += 1
            if cat == "keep":
                f.write(lr.normalize_raw(line))
    if zp.returncode:
        raise RuntimeError("zstd failed")
    with open(ops, "w", encoding="utf-8") as f:
        for n, (ts, line) in enumerate(decoder.decode(mmio2ops.PARSERS["qemu-vfio"](str(raw))), start=1):
            f.write(f"{ts:15.6f} #{n:<8} cpu0 {line}\n")
    raw.unlink()
    return counts


def _read_ops(path):
    return path.read_text(encoding="utf-8").splitlines()


def _emit(text, *, summary):
    print(text)
    summary.write(text + "\n")


def _decode_all(args, *, stamps, tmp, summary):
    """Decode every file once. Return ({stamp: [(phase, ops path, raw counts)]}, MacFinds)."""
    sys.path.insert(0, args.b43trace_src)
    mmio2ops = importlib.import_module("b43trace.bus.mmio2ops")
    runs, finds = {}, []
    for stamp in stamps:
        if not (args.trace_dir / f"vfio-trace-load-boot-{stamp}.log.zst").is_file():
            _emit(f"{stamp}: no boot file, run skipped", summary=summary)
            continue
        runs[stamp] = []
        decoder = mmio2ops.Decoder()
        for phase in PHASES:
            name = f"vfio-load-{phase}-{stamp}"
            src = args.trace_dir / f"vfio-trace-load-{phase}-{stamp}.log.zst"
            if not src.is_file():
                _emit(f"{name}: no file", summary=summary)
                continue
            ops = tmp / f"{name}.ops"
            counts = _decode(src, ops=ops, mmio2ops=mmio2ops, decoder=decoder)
            finds.append(lr.find_macs(_read_ops(ops)))
            runs[stamp].append((phase, ops, counts))
    return runs, lr.merge_finds(finds)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("trace_dir", type=pathlib.Path)
    p.add_argument("--station-mac-file", default=None)
    p.add_argument("--ap-mac-file", default=None)
    p.add_argument("--ssid-file", required=True)
    p.add_argument("--stamps", default="")
    p.add_argument("--b43trace-src", required=True)
    p.add_argument("--out-dir", default=os.environ.get("AJOB_OUT_DIR", ""))
    args = p.parse_args()
    if not args.out_dir:
        print("--out-dir or AJOB_OUT_DIR is required", file=sys.stderr)
        return 2
    station_file = _read_macs(args.station_mac_file)
    ap_file = _read_macs(args.ap_mac_file)
    ssid = [s.strip(b"\r") for s in _read_secret_file(args.ssid_file).split(b"\n") if s.strip(b"\r")]
    if not ssid:
        print("inputs: SSIDs 0", file=sys.stderr)
        return 2
    out_dir = pathlib.Path(args.out_dir)
    stamps = args.stamps.split(",") if args.stamps else _default_stamps(args.trace_dir)
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="i116-"))
    os.chmod(tmp, 0o700)
    failed = False
    srom = None
    released = []
    try:
        with open(out_dir / "summary.txt", "w", encoding="utf-8") as summary, open(
            out_dir / "counts.tsv", "w", encoding="utf-8"
        ) as counts_f:
            counts_f.write("\t".join(["name", *(f"raw_{k}_count" for k in RAW_KEYS), "kept_count", "stats",
                                      *(f"leak_{k}_count" for k in LEAK_KEYS)]) + "\n")
            _emit(f"stamps {len(stamps)}", summary=summary)
            runs, found = _decode_all(args, stamps=stamps, tmp=tmp, summary=summary)
            _emit(lr.mac_summary(found), summary=summary)
            _emit(f"mac files: station {int(station_file is not None)}, ap {int(ap_file is not None)}", summary=summary)
            try:
                station, ap, other = lr.resolve_macs(found=found, station_file=station_file, ap_file=ap_file)
            except lr.MacConflict as e:
                _emit(f"mac check failed: {e}", summary=summary)
                return 1
            _emit(f"macs used: station {len(station)}, ap {len(ap)}, other {len(other)}", summary=summary)
            # AMT MACs without a role are redacted and checked like AP MACs.
            peers = [*ap, *other]
            for stamp, files in runs.items():
                boot = _read_ops(tmp / f"vfio-load-boot-{stamp}.ops")
                for phase, ops, raw_counts in files:
                    name = f"vfio-load-{phase}-{stamp}"
                    lines = _read_ops(ops)
                    _emit(f"{name}: " + lr.channel_summary(lr.chanspec_writes(lines)), summary=summary)
                    rel = lr.redact_release(lines=lines, boot_lines=boot, station=station, ap=peers, ssid=ssid)
                    del lines
                    if srom is None:
                        srom = rel.srom
                    elif rel.srom != srom:
                        _emit(f"{name}: srom.txt differs from an earlier run", summary=summary)
                        failed = True
                    stats = ",".join(f"{k}={v}" for k, v in rel.stats.items())
                    _emit(f"{name}: raw " + ", ".join(f"{k} {raw_counts[k]}" for k in RAW_KEYS), summary=summary)
                    _emit(f"{name}: kept {len(rel.lines)}, {stats}", summary=summary)
                    _emit(f"{name}: leaks " + ", ".join(f"{k} {rel.leaks[k]}" for k in LEAK_KEYS), summary=summary)
                    counts_f.write("\t".join([name, *(str(raw_counts[k]) for k in RAW_KEYS), str(len(rel.lines)),
                                              stats, *(str(rel.leaks[k]) for k in LEAK_KEYS)]) + "\n")
                    if any(rel.leaks.values()):
                        failed = True
                        continue
                    gz = f"{name}-redacted-ops.txt.gz"
                    lr.write_gzip(path=out_dir / gz, lines=rel.lines)
                    released.append(gz)
            if srom is not None:
                (out_dir / "srom.txt").write_text(srom, encoding="utf-8")
                released.append("srom.txt")
            _emit(f"released files {len(released)}, failed {int(failed)}", summary=summary)
        with open(out_dir / "sha256.txt", "w", encoding="utf-8") as f:
            for gz in released:
                f.write(f"{hashlib.sha256((out_dir / gz).read_bytes()).hexdigest()}  {gz}\n")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return 1 if failed or srom is None else 0


if __name__ == "__main__":
    sys.exit(main())
