import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from regtrace import ops, phases, state  # noqa: E402


def test_parse_line_reads_fields():
    op = ops.parse_line("#9227 cpu0 RAD.RD addr=0x016e val=0x0001")
    assert op == ops.Op(n=9227, space="RAD", kind="RD", addr=0x016E, val=1, mask=None)


def test_parse_line_skips_other_text():
    assert ops.parse_line("header line") is None


def test_fold_key_splits_rad_cores():
    assert ops.fold_key("RAD", 0x016E) == ("RAD 0x16e", 0)
    assert ops.fold_key("RAD", 0x036E) == ("RAD 0x16e", 1)
    assert ops.fold_key("RAD", 0x056E) == ("RAD 0x16e", 2)


def test_fold_key_keeps_shared_and_phy():
    assert ops.fold_key("RAD", 0x08EC) == ("RAD 0x08ec", None)
    assert ops.fold_key("RAD", 0x065D) == ("RAD 0x065d", None)


def test_fold_all_cores_not_split_by_high_address():
    rows = [(("RAD", 0x0045), "different"), (("RAD", 0x0245), "different"),
            (("RAD", 0x0445), "different"), (("RAD", 0x0645), "equal")]
    assert state.fold(rows) == [("RAD 0x045", "all", "different"),
                                ("RAD 0x0645", "-", "equal")]
    assert ops.fold_key("PHY", 0x0408) == ("PHY 0x0408", None)


def _ops(lines):
    return [ops.parse_line(x) for x in lines]


def test_split_cuts_at_reset_and_drops_quiet():
    lines = ["#1 cpu0 WRAP.WR addr=0x0800 val=0x0001"]
    lines += [f"#{i} cpu0 PHY.RD addr=0x0001 val=0x0000" for i in range(2, 5)]
    lines += ["#5 cpu0 WRAP.WR addr=0x0800 val=0x0000"]
    lines += [f"#{i} cpu0 RAD.RD addr=0x0025 val=0x0000" for i in range(6, 12)]
    ps = phases.split(_ops(lines), min_radio=4)
    assert [(p.start, p.end, p.begins, p.radio_ops) for p in ps] == [(5, 11, "reset off", 6)]


def test_split_mac_enable_edge_only_on_change():
    lines = ["#1 cpu0 MAC.MCTRL val=0x0001", "#2 cpu0 MAC.MCTRL val=0x0001",
             "#3 cpu0 PHY.RD addr=0x0001 val=0x0000", "#4 cpu0 MAC.MCTRL val=0x0000",
             "#5 cpu0 PHY.RD addr=0x0001 val=0x0000"]
    ps = phases.split(_ops(lines), min_radio=1)
    assert [(p.start, p.begins) for p in ps] == [(1, "mac on"), (4, "mac off")]


def test_fold_marks_all_cores_with_one_class():
    rows = [(("RAD", 0x0033), "different"), (("RAD", 0x0233), "different"),
            (("RAD", 0x0433), "different"), (("PHY", 0x0072), "different")]
    assert state.fold(rows) == [("PHY 0x0072", "-", "different"),
                                ("RAD 0x033", "all", "different")]


def test_fold_lists_cores_when_classes_split():
    rows = [(("RAD", 0x002C), "missing"), (("RAD", 0x022C), "equal"),
            (("RAD", 0x042C), "missing")]
    assert state.fold(rows) == [("RAD 0x02c", "0,2", "missing"),
                                ("RAD 0x02c", "1", "equal")]


def test_compare_matches_equiv_counts(tmp_path):
    mac = tmp_path / "mac.ops"
    mac.write_text("\n".join([
        "#1 cpu0 RAD.RD addr=0x0033 val=0x0005",
        "#2 cpu0 RAD.RD addr=0x0233 val=0x0005",
        "#10 cpu0 RAD.RD addr=0x0033 val=0x0005",
        "#11 cpu0 RAD.RD addr=0x0233 val=0x0005",
    ]) + "\n")
    fork = tmp_path / "hw.ops"
    fork.write_text("\n".join([
        "#1 cpu0 RAD.RD addr=0x0033 val=0x0005",
        "#2 cpu0 RAD.RD addr=0x0233 val=0x0006",
    ]) + "\n")
    inv, classes, rows = state.compare(mac_ops=str(mac), fork_ops=str(fork),
                                       ranges=[(1, 2), (10, 11)])
    assert inv == 2
    assert classes == {"equal": 1, "different": 1, "missing": 0}
    assert sorted(rows) == [(("RAD", 0x0033), "equal"), (("RAD", 0x0233), "different")]
