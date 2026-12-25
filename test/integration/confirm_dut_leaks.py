#!/usr/bin/env python3
"""Confirm that b43 gives back all its memory: load, three queued frames, unload.

Builds the harness with DEBUG=1 ASAN=1 and runs it on a cold capture of the R6400 v1. The address and leak
checks of the compiler judge the run. Exit 0: no report. Exit 1: a report, printed. Exit 2: the run is not valid.

The leak check does not work below a debugger or in some sandboxes. It then says so, and the exit code is 1.
Needs K and KG as in README.md, and TRACES and TRACE_TOOLS as in test/paths.sh. Removes the build at the end.
"""
import gzip
import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent.parent
FRAME_COUNT = 3
RUN_LIMIT_S = 120


def not_valid(text):
    print(f"NOT VALID: {text}")
    sys.exit(2)


def call(args, **kw):
    r = subprocess.run([str(a) for a in args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                       errors="replace", check=False, **kw)
    if r.returncode:
        not_valid(f"{' '.join(str(a) for a in args[:4])} exit {r.returncode}\n" + "\n".join(r.stdout.splitlines()[-30:]))


def decode(tmp):
    """The inputs of r6400.sh: the capture, the firmware in it and its events."""
    traces = pathlib.Path(os.environ.get("TRACES") or REPO.parent / "b43-next-traces")
    tools = pathlib.Path(os.environ.get("TRACE_TOOLS") or REPO.parent / "b43-next-trace-tools")
    board = traces / "bcm4331-rev2/r6400v1"
    raw, ops, fw, events = tmp / "cap.bin", tmp / "cap.m2o", tmp / "fw", tmp / "cap.tl"
    raw.write_bytes(gzip.decompress((board / "traces/mmio-cold/cold-2g6-20.bin.gz").read_bytes()))
    env = dict(os.environ, PYTHONPATH=str(tools / "src"))
    for args in (["b43trace.bus.mmio2ops", raw, "--format", "wl-mmio-trap", "--no-bulk", "-o", ops],
                 ["b43trace.bus.fw_from_capture", raw, "--rev", "29", "-o", fw],
                 ["b43trace.pipeline.timeline", ops, events]):
        call([sys.executable, "-m", *args], env=env)
    return dict(os.environ, B43_BOARD="r6400v1", B43_NVRAM=str(board / "nvram.txt"), B43_FW_DIR=str(fw),
                B43_READ_ORACLE=str(ops), B43_TIMELINE=str(events), B43_CHANNEL="6", B43_TRACE_OUT=os.devnull,
                B43_TX_FRAMES=str(FRAME_COUNT))


def main():
    jobs = len(os.sched_getaffinity(0))
    with tempfile.TemporaryDirectory() as tmp:
        env = decode(pathlib.Path(tmp))
        try:
            call(["make", f"-j{jobs}", "-C", HERE, "DEBUG=1", "ASAN=1", "BCM63XX=0", "b43-trace"])
            # The stacks need the slow unwinder: the kernel's flags leave out the frame pointer.
            env["ASAN_OPTIONS"] = "detect_leaks=1:exitcode=23:fast_unwind_on_malloc=0"
            try:
                r = subprocess.run([str(HERE / "b43-trace")], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                                   text=True, errors="replace", timeout=RUN_LIMIT_S, check=False)
            except subprocess.TimeoutExpired:
                not_valid(f"the harness did not end in {RUN_LIMIT_S} s")
        finally:
            call(["make", "-C", HERE, "clean"])
    if r.returncode:
        print(r.stderr[-20000:])
        print(f"FAILED: exit {r.returncode}")
        return 1
    for want in ("probe: 0", "start: 0", f"tx frames queued: {FRAME_COUNT}", f"tx frames copied: {FRAME_COUNT}"):
        if f"b43-integration: {want}\n" not in r.stderr:
            not_valid(f"no line '{want}'\n{r.stderr[-3000:]}")
    print(f"ok: {FRAME_COUNT} queued frames, each with a copy, and no lost memory")
    return 0


if __name__ == "__main__":
    sys.exit(main())
