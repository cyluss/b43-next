"""get_dut_calibration_state.py (#242): the values go to a file, and the output has states only.

The words are made up. The line format is that of b43_cal_format() in b43-next/calstat.c.
"""

import importlib.util
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts/bcm43602/get_dut_calibration_state.py"
SPEC = importlib.util.spec_from_file_location("get_dut_calibration_state", SCRIPT)
assert SPEC and SPEC.loader
tool = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(tool)


def coef(core: int, words: str, dac: str = "00a1,00a2,00a3,00a4") -> str:
    return f"seq=9 ch=36 run=2 cal=txiqlo entry=coef stage=computed core={core} coef={words} lo_dac={dac}\n"


def device(tmp_path: Path, *, coefs: str) -> Path:
    cal = tmp_path / "phy0/cal"
    for entry in tool.ENTRIES:
        path = cal / entry
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("")
    (cal / "enable").write_text("0\n")
    (cal / "txiqlo/coef").write_text(coefs)
    (cal / "rxiq/comp").write_text(
        "".join(f"seq=8 ch=36 run=1 cal=rxiq entry=comp stage=readback core={c} a=0b1{c} b=0c1{c}\n" for c in range(3)))
    (cal / "all").write_text("seq=1 ch=36 run=1 cal=txpwr entry=board stage=readback boardflags=deadbeef\n")
    return tmp_path / "phy0"


def save(tmp_path: Path, dfs: Path, label: str, *more: str) -> int:
    return tool.main(["--dfs-dir", str(dfs), "--label", label, "--out-dir", str(tmp_path), *more])


def test_states_name_zero_equal_and_different_cores(tmp_path: Path, capsys) -> None:
    dfs = device(tmp_path, coefs=coef(0, "0d11,0d12,0d13") + coef(1, "0000,0000,0000") + coef(2, "0d11,0d12,0d14"))
    assert save(tmp_path, dfs, "assoc") == 0
    out = capsys.readouterr().out
    assert "cal assoc: 6 records, transmit results of channel 36" in out
    assert "tx_iq core 0: set, equal to core 2\n" in out
    assert "tx_iq core 1: zero, differs from the other cores\n" in out
    assert "tx_lo core 0: set, differs from the other cores\n" in out


def test_output_has_no_value_and_the_file_is_private(tmp_path: Path, capsys) -> None:
    dfs = device(tmp_path, coefs=coef(0, "0d11,0d12,0d13"))
    save(tmp_path, dfs, "assoc")
    out = capsys.readouterr().out
    assert re.findall(r"\b[0-9a-f]{4,8}\b", out) == []
    saved = tmp_path / "cal-assoc.txt"
    assert "coef=0d11,0d12,0d13" in saved.read_text()
    assert "deadbeef" not in saved.read_text()
    assert saved.stat().st_mode & 0o777 == 0o600


def test_no_saved_entry_holds_words_of_the_srom() -> None:
    assert [entry for entry in tool.ENTRIES if entry.startswith(("txpwr", "all", "temp"))] == []


def test_entries_are_in_the_table_of_the_driver() -> None:
    source = (REPO / "b43-next/phy_ac.c").read_text()
    for entry in tool.ENTRIES:
        group, name = entry.split("/")
        assert re.search(rf'B43_CAL_ENTRY\(\w+, {group.upper()}, "{name}"', source), entry


def test_second_reading_tells_which_core_changed(tmp_path: Path, capsys) -> None:
    dfs = device(tmp_path, coefs=coef(0, "0d11,0d12,0d13") + coef(1, "0e11,0e12,0e13"))
    save(tmp_path, dfs, "assoc")
    (dfs / "cal/txiqlo/coef").write_text(coef(0, "0d11,0d12,0d13") + coef(1, "0e11,0e99,0e13"))
    capsys.readouterr()
    save(tmp_path, dfs, "after-speed", "--before", str(tmp_path / "cal-assoc.txt"))
    out = capsys.readouterr().out
    assert "tx_iq core 0: set, differs from the other cores, same as before\n" in out
    assert "tx_iq core 1: set, differs from the other cores, changed\n" in out


def test_last_calibration_of_a_core_wins() -> None:
    assert tool.results(coef(0, "0001,0002,0003") + coef(0, "0004,0005,0006"))["tx_iq"] == {"0": ("0004", "0005")}


def rfctl(core: int, site: str, r727: str, r73c: str) -> str:
    return f"seq=3 ch=36 run=2 cal=txiqlo entry=rfctl stage=readback core={core} site={site} r727={r727} r73c={r73c}\n"


def test_switch_state_comes_from_the_chip() -> None:
    text = rfctl(0, "0152", "0007", "0015") + rfctl(1, "0152", "0004", "0010") + rfctl(2, "022a", "0007", "0010")
    assert tool.rfctl_states(text) == [
        "tx_rf_control core 0, first calibration: set",
        "tx_rf_control core 1, first calibration: clear",
        "tx_rf_control core 2, second calibration: mixed",
    ]


def test_empty_record_fails(tmp_path: Path, capsys) -> None:
    assert save(tmp_path, device(tmp_path, coefs=""), "assoc") == 1
    assert "channel none" in capsys.readouterr().out


def test_build_without_the_record_fails(tmp_path: Path, capsys) -> None:
    (tmp_path / "phy0").mkdir()
    assert save(tmp_path, tmp_path / "phy0", "assoc") == 1
    assert tool.main(["--dfs-dir", str(tmp_path / "phy0"), "--start"]) == 1
    assert "not started" in capsys.readouterr().out


def test_start_turns_the_record_on(tmp_path: Path) -> None:
    dfs = device(tmp_path, coefs="")
    assert tool.main(["--dfs-dir", str(dfs), "--start"]) == 0
    assert (dfs / "cal/enable").read_text() == "1"


def test_probe_starts_the_record_before_the_interface_goes_up() -> None:
    probe = (REPO / "scripts/bcm43602/probe-step3.sh").read_text()
    load = probe.index('insmod "$KO"')
    begin = probe.index('cal_state "$IFACE" start', load)
    assert begin < probe.index('ip link set "$IFACE" up', load)
    assert probe.index('cal_state "$IFACE" assoc') < probe.index('cal_state "$IFACE" after-speed')


def test_grid_builds_the_driver_with_the_record() -> None:
    grid = (REPO / "scripts/bcm43602/run-grid.sh").read_text()
    assert 'B43_NEXT_DEBUG=y B43_NEXT_CALSTAT=y bash "$HERE/build-module.sh"' in grid
    assert 'PROBE_CAL="$READBACK"' in grid
    assert "B43_NEXT_CALSTAT=y" in (REPO / "scripts/bcm43602/build-module.sh").read_text()
