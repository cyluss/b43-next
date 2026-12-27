"""queue_sample of ap-station.sh (#284) keeps queue stop reasons and TX sessions, and no address."""
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "bcm43602" / "ap-station.sh"
AGG = "next dialog_token: 0x2\nTID\t\tRX\tDTKN\tSSN\t\tTX\tDTKN\tpending\n00\t\t0\t0x00\t0x000\t\t1\t0x01\t007\n01\t\t0\t0x00\t0x000\t\t0\t0x00\t000\n"


def test_queue_sample(tmp_path: Path) -> None:
    (tmp_path / "net/w0/phy80211").mkdir(parents=True)
    (tmp_path / "net/w0/phy80211/name").write_text("phy7\n")
    sta = tmp_path / "dbg/phy7/netdev:w0/stations/02:00:00:00:00:01"
    sta.mkdir(parents=True)
    (tmp_path / "dbg/phy7/queues").write_text("00: 0x00000000/0\n02: 0x00000001/3\n")
    (sta / "agg_status").write_text(AGG)
    out = tmp_path / "queues.txt"
    subprocess.run(["bash", "-c", f". {SCRIPT}; sleep() {{ :; }}; queue_sample up 1 w0 {out}"], check=True,
                   env={"PATH": "/usr/bin:/bin", "SYS_NET": str(tmp_path / "net"), "DEBUGFS_80211": str(tmp_path / "dbg")})
    lines = out.read_text().splitlines()
    assert len(lines) == 10
    assert lines[0].endswith("queues 00: 0x00000000/0 02: 0x00000001/3 ")
    assert lines[1].split(" agg ")[1].split() == ["00", "0", "0x00", "0x000", "1", "0x01", "007"]
    assert "02:00:00" not in out.read_text()
