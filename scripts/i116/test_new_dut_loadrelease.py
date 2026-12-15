"""End-to-end test of new_dut_loadrelease.py with a fake decoder and synthetic data."""

import gzip
import pathlib
import shutil
import subprocess
import sys

import pytest

SCRIPT = pathlib.Path(__file__).with_name("new_dut_loadrelease.py")
STAMP = "20261213-000001"

FAKE_DECODER = r'''#!{py}
import sys
raw, out = sys.argv[4], sys.argv[6]
keep = open(raw).read()
assert "region2" not in keep and "vfio_guest_stack" not in keep and "vfio_psm_sample" not in keep
lines = [f"  1.0 #{{w + 1}} cpu0 SROM.RD word=0x{{w:03x}} val=0x{{v:04x}}" for w, v in
         [(w, {{0x48: 0x0211, 0x49: 0x2233, 0x4a: 0x4455}}.get(w, 0x1000 + w)) for w in range(0x50)]]
lines += [
    "  1.0 #100 cpu0 OBJ.WR addr=0x00a0 val=0xd028 sel=0x10000",
    "  1.0 #101 cpu0 OBJ.WR addr=0x0010 val=0xa106 sel=0x10000",
    "  1.0 #102 cpu0 REG.WR off=0x0134 val=0x74736574",
    "  1.0 #103 cpu0 REG.WR off=0x0134 val=0x3974656e",
    "  1.0 #104 cpu0 OBJ.WR addr=0x007c val=0xc3b2a106 sel=0x40000",
    "  1.0 #105 cpu0 OBJ.WR addr=0x007d val=0x8006e5d4 sel=0x40000",
]
open(out, "w").write("\n".join(lines) + "\n")
'''


def _setup(tmp_path):
    """Trace dir with boot and assoc files, a fake decoder and an SSID file. Return (trace, out, fake)."""
    trace = tmp_path / "trace"
    out = tmp_path / "out"
    trace.mkdir()
    out.mkdir()
    raw = tmp_path / "raw.log"
    raw.write_text(
        "vfio_region_write (0000:03:00.0:region0+0x160, 0x1, 4)\n"
        "vfio_region_write (0000:03:00.0:region2+0x10, 0x1, 4)\n"
        "vfio_guest_stack rip=0x1 top=0x2 ret=0x3\n"
        "vfio_psm_sample pc=0x1\n"
    )
    for phase in ("boot", "assoc"):
        subprocess.run(["zstd", "-q", str(raw), "-o", str(trace / f"vfio-trace-load-{phase}-{STAMP}.log.zst")], check=True)
    fake = tmp_path / "fake_b43trace"
    fake.write_text(FAKE_DECODER.format(py=sys.executable))
    fake.chmod(0o755)
    (tmp_path / "ssid.txt").write_bytes(b"testnet9\n")
    return trace, out, fake


def _run(tmp_path, *mac_args):
    trace, out, fake = _setup(tmp_path)
    res = subprocess.run(
        [sys.executable, str(SCRIPT), str(trace), *mac_args, "--ssid-file", str(tmp_path / "ssid.txt"),
         "--b43trace", str(fake), "--out-dir", str(out)],
        capture_output=True, text=True, check=False,
    )
    return res, out


def _assert_clean_release(res, out):
    assert res.returncode == 0, res.stdout + res.stderr
    assert "5g ch40 20MHz x1" in res.stdout
    assert "raw keep 1, bar2 1, guest_stack 1, psm_sample 1" in res.stdout
    for secret in ("a106", "06:a1", "06a1", "e5d4", "testnet9", "0211", "021122", "d028"):
        assert secret not in res.stdout.lower()
    rel = gzip.decompress((out / f"vfio-load-assoc-{STAMP}-redacted-ops.txt.gz").read_bytes()).decode()
    assert "a106" not in rel and "74736574" not in rel and "e5d4" not in rel
    assert "0x090: 0000 0000 0000" in (out / "srom.txt").read_text()
    assert len((out / "sha256.txt").read_text().splitlines()) == 3
    assert "no file" in (out / "summary.txt").read_text()
    assert "mac sources: rcmta_bssid 2, srom 2; station 1, ap 1, other 0" in res.stdout


@pytest.mark.skipif(shutil.which("zstd") is None, reason="zstd not installed")
def test_job_writes_clean_release(tmp_path):
    (tmp_path / "sta.txt").write_text("02:11:22:33:44:55\n")
    (tmp_path / "ap.txt").write_text("06:a1:b2:c3:d4:e5\n")
    res, out = _run(tmp_path, "--station-mac-file", str(tmp_path / "sta.txt"), "--ap-mac-file", str(tmp_path / "ap.txt"))
    _assert_clean_release(res, out)
    assert "mac files: station 1, ap 1" in res.stdout


@pytest.mark.skipif(shutil.which("zstd") is None, reason="zstd not installed")
def test_job_finds_macs_without_files(tmp_path):
    res, out = _run(tmp_path)
    _assert_clean_release(res, out)
    assert "mac files: station 0, ap 0" in res.stdout
    assert "macs used: station 1, ap 1, other 0" in res.stdout


@pytest.mark.skipif(shutil.which("zstd") is None, reason="zstd not installed")
def test_job_station_file_contradicts_trace(tmp_path):
    (tmp_path / "sta.txt").write_text("0a:0b:0c:0d:0e:0f\n")
    res, out = _run(tmp_path, "--station-mac-file", str(tmp_path / "sta.txt"))
    assert res.returncode == 1, res.stdout + res.stderr
    assert "mac check failed: station MAC file differs from the trace" in res.stdout
    assert "0a0b" not in res.stdout and "0a:0b" not in res.stdout
    assert not list(out.glob("*.gz"))


def test_job_refuses_secret_path(tmp_path):
    bad = tmp_path / "wljoin.conf"
    res = subprocess.run(
        [sys.executable, str(SCRIPT), str(tmp_path), "--station-mac-file", str(bad),
         "--ap-mac-file", str(bad), "--ssid-file", str(bad), "--out-dir", str(tmp_path)],
        capture_output=True, text=True, check=False,
    )
    assert res.returncode != 0
    assert not bad.exists()
