import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from regtrace import diff, ops, phases, state  # noqa: E402


def _ctl(lines):
    return diff.control(ops.parse_line(x) for x in lines)


def test_control_drops_table_port_and_polling():
    got = _ctl(["#1 cpu0 PHY.WR addr=0x000d val=0x0001",
                "#2 cpu0 REG.RD addr=0x0160 val=0x0000",
                "#3 cpu0 PHY.RD addr=0x0408 val=0x0001"])
    assert [o.n for o in got] == [3]


def test_first_diff_reports_first_differing_read_per_core():
    fork = _ctl(["#1 cpu0 RAD.RD addr=0x0033 val=0x0001",
                 "#2 cpu0 RAD.RD addr=0x0033 val=0x0002",
                 "#3 cpu0 RAD.RD addr=0x0233 val=0x0001"])
    mac = _ctl(["#10 cpu0 RAD.RD addr=0x0033 val=0x0001",
                "#11 cpu0 RAD.RD addr=0x0033 val=0x0003",
                "#12 cpu0 RAD.RD addr=0x0233 val=0x0001"])
    got = diff.first_diff(fork, mac, "RAD 0x033")
    assert [(d.key, d.tag, d.fork_n, d.mac_n) for d in got] == [
        ("RAD 0x0033", "replace", 2, 11), ("RAD 0x0233", "equal", None, None)]


def test_explain_follows_differing_read_before_write():
    fork = _ctl(["#1 cpu0 PHY.RD addr=0x0408 val=0x0005",
                 "#2 cpu0 RAD.WR addr=0x0033 val=0x0010",
                 "#3 cpu0 RAD.RD addr=0x0033 val=0x0010"])
    mac = _ctl(["#1 cpu0 PHY.RD addr=0x0408 val=0x0006",
                "#2 cpu0 RAD.WR addr=0x0033 val=0x0011",
                "#3 cpu0 RAD.RD addr=0x0033 val=0x0011"])
    chain = diff.explain(fork, mac, fork_n=3, mac_n=3)
    assert [(s.key, s.verdict) for s in chain] == [
        ("RAD 0x0033", "last writes diff"),
        ("PHY 0x0408", "no write before the read on either side")]


def test_last_read_pair_takes_last_reads():
    fork = _ctl(["#1 cpu0 RAD.RD addr=0x0033 val=0x0001",
                 "#5 cpu0 RAD.RD addr=0x0033 val=0x0002"])
    mac = _ctl(["#9 cpu0 RAD.RD addr=0x0033 val=0x0001"])
    assert diff.last_read_pair(fork, mac, "RAD 0x0033") == (5, 9)


def test_writes_before_classifies_pairs():
    fork = _ctl(["#1 cpu0 PHY.WR addr=0x0001 val=0x0001",
                 "#2 cpu0 PHY.WR addr=0x0002 val=0x0005",
                 "#3 cpu0 PHY.WR addr=0x0408 val=0x0001",
                 "#4 cpu0 RAD.RD addr=0x0033 val=0x0001"])
    mac = _ctl(["#1 cpu0 PHY.WR addr=0x0001 val=0x0001",
                "#2 cpu0 PHY.WR addr=0x0002 val=0x0006",
                "#3 cpu0 RAD.WR addr=0x0099 val=0x0001",
                "#4 cpu0 RAD.RD addr=0x0033 val=0x0002"])
    rows = diff.writes_before(fork, mac, fork_n=4, mac_n=4)
    assert [(r[0], r[4]) for r in rows] == [
        ("eq", "PHY 0x0001"), ("diff", "PHY 0x0002"),
        ("fork-only", "PHY 0x0408"), ("mac-only", "RAD 0x0099")]


def test_explain_follows_write_back_to_save_read():
    # save read, setup write, ..., restore write of the saved value, read
    fork = _ctl(["#1 cpu0 RAD.RD addr=0x001a val=0x0011",
                 "#2 cpu0 RAD.WR addr=0x001a val=0x00b1",
                 "#3 cpu0 RAD.WR addr=0x001a val=0x0011",
                 "#4 cpu0 RAD.RD addr=0x001a val=0x0011"])
    mac = _ctl(["#1 cpu0 RAD.RD addr=0x001a val=0x0012",
                "#2 cpu0 RAD.WR addr=0x001a val=0x00b2",
                "#3 cpu0 RAD.WR addr=0x001a val=0x0012",
                "#4 cpu0 RAD.RD addr=0x001a val=0x0012"])
    chain = diff.explain(fork, mac, fork_n=4, mac_n=4)
    assert [(s.verdict, s.fork_n) for s in chain][:2] == [
        ("last writes diff", 3), ("write-back of an earlier read", 1)]


def test_diff_bits_counts_xor_bits():
    a = ops.parse_line("#1 cpu0 RAD.WR addr=0x001a val=0x00b1")
    b = ops.parse_line("#1 cpu0 RAD.WR addr=0x001a val=0x0011")
    assert diff.diff_bits(a, b) == 2
    assert diff.diff_nibbles(a, b) == [0, 0, 2, 0]


def test_explain_stops_on_equal_writes():
    fork = _ctl(["#1 cpu0 RAD.WR addr=0x0033 val=0x0010",
                 "#2 cpu0 RAD.RD addr=0x0033 val=0x0012"])
    mac = _ctl(["#1 cpu0 RAD.WR addr=0x0033 val=0x0010",
                "#2 cpu0 RAD.RD addr=0x0033 val=0x0013"])
    chain = diff.explain(fork, mac, fork_n=2, mac_n=2)
    assert [s.verdict for s in chain] == ["last writes eq, read differs"]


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
