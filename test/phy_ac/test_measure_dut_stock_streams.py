"""measure_dut_stock_streams.py (#285): sample parsing, upload search and the decision rules."""
from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/bcm43602/measure_dut_stock_streams.py"
SPEC = importlib.util.spec_from_file_location("measure_dut_stock_streams", SCRIPT)
M = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M)

RATE = "702.0 MBit/s VHT-MCS 8 80MHz VHT-NSS 2"


def ap_samples(start: float, *, seconds: int, mbps: float, rate: str = RATE, base: int = 0) -> list[dict]:
    return [{"t": start + i * 0.2, "bytes": base + int(i * 0.2 * mbps * 1e6 / 8), **M.parse_rate(rate)}
            for i in range(seconds * 5)]


def dut_samples(start: float, *, seconds: int, driver: str, rate: str) -> list[dict]:
    return [{"t": start + i * 0.2, "driver": driver, **M.parse_rate(rate)} for i in range(seconds * 5)]


def test_rate_with_and_without_streams() -> None:
    assert M.parse_rate(RATE) == {"mbps": 702.0, "mcs": 8, "nss": 2, "width": 80}
    assert M.parse_rate("702.0 MBit/s") == {"mbps": 702.0, "mcs": None, "nss": None, "width": None}


def test_ap_must_be_on_channel_36_at_80_mhz() -> None:
    text = ("phy#0\n\tInterface wlan1\n\t\ttype managed\n\t\tchannel 36 (5180 MHz), width: 80 MHz\n"
            "\tInterface ap0\n\t\ttype AP\n\t\tchannel {} (5180 MHz), width: {} MHz, center1: 5210 MHz\n")
    assert M.ap_is_ready(text.format(36, 80))
    assert not M.ap_is_ready(text.format(36, 20))
    assert not M.ap_is_ready(text.format(149, 80))
    assert not M.ap_is_ready("")


def test_power_keeps_no_address() -> None:
    info = ("Interface wlp3s0\n\taddr 02:00:00:00:00:01\n\tssid name\n\ttype managed\n"
            "\tchannel 36 (5180 MHz), width: 80 MHz, center1: 5210 MHz\n\ttxpower 31.00 dBm\n")
    reg = ("global\ncountry US: DFS-FCC\n\t(5150 - 5250 @ 80), (N/A, 23), (N/A), AUTO-BW\n\n"
           "phy#3\ncountry 99: DFS-UNSET\n\t(5140 - 5360 @ 160), (6, 20), (N/A)\n")
    channels = ("Band 2:\n\t* 5180 MHz [36] \n\t  Maximum TX power: 23.0 dBm\n"
                "\t* 5200 MHz [40] \n\t  Maximum TX power: 17.0 dBm\n")
    out = M.parse_power(info, reg=reg, channels=channels)
    assert out["txpower_dbm"] == "31.00" and out["channel"] == "36" and out["width"] == "80"
    assert out["domains"] == [("global", "US"), ("phy#3", "99")] and out["ch36_limit_dbm"] == "23.0"
    assert len(out["rules_5150"]) == 1
    assert "02:00" not in str(out) and "name" not in str(out)
    assert M.parse_power(info, reg=reg, channels="\t* 5180 MHz [36] (disabled)\n"
                         "\t* 5200 MHz [40] \n\t  Maximum TX power: 17.0 dBm\n")["ch36_limit_dbm"] is None


def test_ap_signal_is_read() -> None:
    rate = "866.7 MBit/s VHT-MCS 9 80MHz short GI VHT-NSS 2"
    assert M.parse_ap_line(f"bytes=5 signal=-41 rate={rate}", t=1.0)["signal_dbm"] == -41
    assert M.parse_ap_line(f"bytes=5 signal=- rate={rate}", t=1.0)["signal_dbm"] is None


def test_driver_names() -> None:
    assert M.name_driver("brcmfmac", fork_loaded=False) == "brcmfmac"
    assert M.name_driver("bcma-pci-bridge", fork_loaded=True) == "b43-next"
    assert M.name_driver("bcma-pci-bridge", fork_loaded=False) == "reference"


def test_ap_line_without_station_is_dropped() -> None:
    assert M.parse_ap_line("bytes=- rate=-", t=1.0) is None
    assert M.parse_ap_line(f"bytes=10 rate={RATE}", t=1.0)["bytes"] == 10


def test_ap_program_prints_no_address(tmp_path: Path) -> None:
    iw = tmp_path / "iw"
    iw.write_text("#!/bin/bash\nif [ $# = 1 ]; then printf '\\tInterface ap0\\n\\t\\ttype AP\\n'; else\n"
                  "printf 'Station 02:00:00:00:00:01 (on ap0)\\n\\tsignal:  \\t-41 [-44, -45] dBm\\n\\trx bytes:\\t1234\\n\\ttx bytes:\\t9\\n"
                  f"\\trx bitrate:\\t{RATE}\\n'; fi\n")
    iw.chmod(0o755)
    program = M.AP_PROGRAM.replace(str(M.MAX_SAMPLES_COUNT), "2")
    out = subprocess.run(["bash", "-s"], input=program, check=True, capture_output=True, text=True,
                         env={"PATH": f"{tmp_path}:/usr/bin:/bin"}).stdout
    assert out == f"bytes=1234 signal=-41 rate={RATE}\n" * 2


def test_uploads_are_found_and_downloads_are_not() -> None:
    down = ap_samples(0, seconds=15, mbps=8)
    up = ap_samples(20, seconds=15, mbps=500, base=down[-1]["bytes"])
    found = M.find_uploads(down + up)
    assert len(found) == 1
    one = M.summarize_upload(found[0], dut=dut_samples(20, seconds=15, driver="brcmfmac", rate="702.0 MBit/s"))
    assert one["driver"] == "brcmfmac"
    assert abs(one["mean_mbps"] - 500) < 5
    assert (one["ap_high_pct"], one["dut_high_pct"], one["width_ok_pct"]) == (100, 100, 100)


def test_rows_of_the_table() -> None:
    assert M.decide_row(80, ap_pct=70) == "works"
    assert M.decide_row(80, ap_pct=5) == "tried but failing"
    assert M.decide_row(20, ap_pct=5) == "avoided, unknown"
    assert M.decide_row(80, ap_pct=30) == "no decision"
    assert M.decide_row(None, ap_pct=30) == "not measured"


def test_drift_rule() -> None:
    assert M.decide_drift(500, second=470)[1]
    assert not M.decide_drift(500, second=400)[1]
    assert M.decide_drift(None, second=400) == (None, False)


def test_report_splits_the_two_brcmfmac_runs() -> None:
    def upload(t: float, *, driver: str, mbps: float) -> dict:
        return {"t": t, "driver": driver, "samples_count": 70, "upload_s": 14.0, "mean_mbps": mbps, "over_one_stream_pct": 0.0,
                "ap_high_pct": 60.0, "width_ok_pct": 100.0, "dut_high_pct": 60.0,
                "signal_dbm": -40 if driver == "brcmfmac" else -45}
    ups = [upload(t, driver=d, mbps=m) for t, d, m in (
        (1, "brcmfmac", 500), (2, "brcmfmac", 500), (11, "reference", 190), (12, "b43-next", 200),
        (13, "b43-next", 200), (21, "brcmfmac", 400), (22, "brcmfmac", 400))]
    lines, complete = M.report(ups, marks={"b43": 10})
    assert complete
    assert lines[-2] == "drift_pct=22.2 limit=15.0 b43_next_compared=no"
    assert lines[-1] == "signal_brcmfmac_minus_b43_next_db=5.0 limit=3.0 power_difference=yes"
    assert "part brcmfmac 1: upload_s=28 mean_mbps=500.0 width_80_mhz=yes row=works" in lines
    assert not M.report(ups[:2], marks={"b43": 10})[1]
