"""Tests for the #116 redaction helpers with synthetic data only (no real capture)."""

import gzip
import importlib.util
import pathlib

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "lib_dut_loadrelease", pathlib.Path(__file__).with_name("lib_dut_loadrelease.py")
)
lr = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(lr)

# Synthetic values (locally administered MACs, made-up SSID).
STA = bytes.fromhex("021122334455")
AP = bytes.fromhex("06a1b2c3d4e5")
SSID = b"testnet9"
SROM_MAC = {0x0211, 0x2233, 0x4455}  # STA as big-endian SROM words


def _srom_lines():
    vals = {w: (0x1000 + w) for w in range(0x50)}
    vals.update({0x48: 0x0211, 0x49: 0x2233, 0x4A: 0x4455})
    return [f"  1.0 #{w + 1} cpu0 SROM.RD word=0x{w:03x} val=0x{v:04x}" for w, v in vals.items()]


def _tpl_lines(start, data):
    data = data + b"\0" * (-len(data) % 4)
    out = []
    for i in range(0, len(data), 4):
        v = int.from_bytes(data[i : i + 4], "little")
        out.append(f"  1.0 #{start + i // 4} cpu0 REG.WR off=0x0134 val=0x{v:08x}")
    return out


def test_parse_macs_reads_one_per_line():
    assert lr.parse_macs("02:11:22:33:44:55\n\n06-A1-B2-C3-D4-E5\n") == [STA, AP]


def test_parse_macs_rejects_bad_text():
    with pytest.raises(ValueError):
        lr.parse_macs("not a mac\n")


def test_mac_parts_both_orders_aligned():
    parts = lr.mac_parts(STA)
    assert {0x0211, 0x2233, 0x4455, 0x1102, 0x3322, 0x5544} == parts


@pytest.mark.parametrize("name", ["wljoin.conf", "psk", "brcmfmac43602-pcie.txt", "x/NetworkManager/a"])
def test_check_input_path_refuses_secret_files(name):
    with pytest.raises(ValueError):
        lr.check_input_path(pathlib.Path("/home/u") / name)


def test_check_input_path_allows_plain_file():
    lr.check_input_path(pathlib.Path("/home/u/run/ap_mac.txt"))


@pytest.mark.parametrize(
    ("line", "want"),
    [
        ("vfio_region_write (0000:03:00.0:region0+0x160, 0x1, 4)", "keep"),
        ("2026-12-13T00:00:00.000001Z vfio_region_read  (0000:03:00.0:region0+0x3800, 2) = 0x1", "keep"),
        ("vfio_pci_write_config (0000:03:00.0, @0x80, 0x18000000, len=0x4)", "keep"),
        ("vfio_region_write (0000:03:00.0:region2+0x10, 0x1, 4)", "bar2"),
        ("vfio_guest_stack rip=0x1 frames=3", "guest_stack"),
        ("vfio_psm_sample pc=0x1", "psm_sample"),
        ("something else", "other"),
    ],
)
def test_raw_category(line, want):
    assert lr.raw_category(line) == want


def test_filter_raw_counts_and_keeps_region0_only():
    raw = [
        "vfio_region_write (0000:03:00.0:region0+0x160, 0x1, 4)\n",
        "vfio_region_write (0000:03:00.0:region2+0x10, 0x1, 4)\n",
        "vfio_guest_stack rip=0x1\n",
        "vfio_psm_sample pc=0x1\n",
    ]
    kept, counts = lr.filter_raw(raw)
    assert kept == raw[:1]
    assert counts == {"keep": 1, "bar2": 1, "guest_stack": 1, "psm_sample": 1}


def test_normalize_raw_adds_fraction():
    line = "2026-12-13T01:02:03Z vfio_region_read (0000:03:00.0:region0+0x0, 4) = 0x1"
    assert lr.normalize_raw(line).startswith("2026-12-13T01:02:03.000000Z vfio_region_read")
    done = "2026-12-13T01:02:03.000001Z vfio_region_read (x)"
    assert lr.normalize_raw(done) == done


def test_redact_values_zeroes_obj_and_reg_parts():
    parts = lr.mac_parts(AP)
    lines = [
        "  1.0 #1 cpu0 OBJ.WR addr=0x0010 val=0xa106 sel=0x10000",
        "  1.0 #2 cpu0 REG.WR off=0x0120 val=0xc3b20000",
        "  1.0 #3 cpu0 PHY.WR addr=0x0001 val=0x0001",
    ]
    out, count = lr.redact_values(lines=lines, parts=parts)
    assert count == 2
    assert out[0] == "  1.0 #1 cpu0 OBJ.WR addr=0x0010 val=0x0000 sel=0x10000"
    assert out[1].endswith("val=0x00000000")
    assert out[2] == lines[2]


def test_redact_streams_finds_unaligned_mac_and_ssid():
    frame = b"\x80\x00" + b"\x01" + AP + b"\x00\x08" + SSID + b"\x01\x02"
    lines = ["  1.0 #1 cpu0 PHY.WR addr=0x0001 val=0x0001", *_tpl_lines(2, frame)]
    needles = {"ap_mac": [AP], "ssid": [SSID]}
    assert lr.stream_counts(lines=lines, needles=needles) == {"ap_mac": 1, "ssid": 1}
    out, count = lr.redact_streams(lines=lines, needles=needles)
    assert count > 0
    assert lr.stream_counts(lines=out, needles=needles) == {"ap_mac": 0, "ssid": 0}
    assert out[0] == lines[0]


def test_redact_streams_shm_16bit_obj_writes():
    data = b"\x00" + SSID + b"\x00"
    lines = [
        f"  1.0 #{i} cpu0 OBJ.WR addr=0x{0x100 + 2 * i:04x} val=0x{int.from_bytes(data[2 * i : 2 * i + 2], 'little'):04x} sel=0x10000"
        for i in range(len(data) // 2)
    ]
    out, _ = lr.redact_streams(lines=lines, needles={"ssid": [SSID]})
    assert lr.stream_counts(lines=out, needles={"ssid": [SSID]}) == {"ssid": 0}
    assert all(line.endswith("sel=0x10000") for line in out)


def test_redact_release_end_to_end_has_no_leaks():
    boot = _srom_lines()
    phase = [
        *boot,
        "  1.0 #100 cpu0 OBJ.WR addr=0x00a0 val=0xd028 sel=0x10000",
        "  1.0 #101 cpu0 OBJ.WR addr=0x0010 val=0x1102 sel=0x10000",
        "  1.0 #102 cpu0 REG.WR off=0x07ca val=0x12345678",
        "  1.0 #103 cpu0 PCICFG.WR off=0x04 val=0x00000006",
        *_tpl_lines(104, b"\x80\x00\x00\x00" + AP + STA + SSID),
    ]
    result = lr.redact_release(lines=phase, boot_lines=boot, station=[STA], ap=[AP], ssid=[SSID])
    assert result.leaks == {"station_mac": 0, "ap_mac": 0, "ssid": 0, "srom_mac": 0, "key_port": 0, "other": 0, "ascii_run": 0,
                            "key_table": 0, "unknown_core": 0, "rcmta_mac": 0}
    assert "#100 " in "\n".join(result.lines)  # chanspec kept
    assert result.stats["key_port_count"] == 1
    assert "0x090: 0000 0000 0000" in result.srom
    text = "\n".join(result.lines)
    assert "1102" not in text
    assert "07ca" not in text


def test_leak_counts_see_unredacted_input():
    boot = _srom_lines()
    lines = ["  1.0 #1 cpu0 OBJ.WR addr=0x0010 val=0xa106 sel=0x10000", *_tpl_lines(2, SSID)]
    leaks = lr.leak_counts(lines=lines, srom_mac=SROM_MAC, station=[STA], ap=[AP], ssid=[SSID], srom=lr.rs.srom_text(lr.rs.srom_words(boot)))
    assert leaks["ap_mac"] == 1
    assert leaks["ssid"] == 1


def _obj16_lines(start, data):
    data = data + b"\0" * (len(data) % 2)
    return [
        f"  1.0 #{start + i} cpu0 OBJ.WR addr=0x{0x200 + i:04x} val=0x{int.from_bytes(data[2 * i : 2 * i + 2], 'little'):04x} sel=0x10000"
        for i in range(len(data) // 2)
    ]


def test_ascii_runs_boundary_four_bytes():
    assert lr.ascii_runs(b"\x00abcd\x00") == [(1, 5)]
    assert lr.ascii_runs(b"\x00abc\x00ab\x00") == []
    assert lr.ascii_runs(b" ~~ \x7f\x1f") == [(0, 4)]
    assert lr.ascii_runs(b"\x7fabc\x1fxyz") == []


def test_redact_ascii_runs_zeroes_other_ssid_across_lines():
    other = b"neighbour-ap"  # not in the SSID file
    lines = ["  1.0 #1 cpu0 PHY.WR addr=0x0001 val=0x0001", *_tpl_lines(2, b"\x00\x00" + other + b"\x00\x01")]
    assert lr.ascii_run_count(lines) == 1
    out, stats = lr.redact_ascii_runs(lines)
    assert stats == {"ascii_run_count": 1, "ascii_run_bytes": len(other)}
    assert lr.ascii_run_count(out) == 0
    assert out[0] == lines[0]
    # The run spans 4 write lines (bytes 2-13 of 4-byte writes), all zeroed.
    assert all(line.endswith("val=0x00000000") for line in out[1:5])


def test_redact_ascii_runs_keeps_three_byte_text():
    lines = _tpl_lines(1, b"\x00abc\x00\x00\x00\x00")
    out, stats = lr.redact_ascii_runs(lines)
    assert out == lines
    assert stats == {"ascii_run_count": 0, "ascii_run_bytes": 0}


def test_redact_ascii_runs_shm_16bit_writes():
    lines = _obj16_lines(1, b"\x00" + SSID + b"\x00")
    out, stats = lr.redact_ascii_runs(lines)
    assert stats["ascii_run_count"] == 1
    assert lr.stream_counts(lines=out, needles={"ssid": [SSID]}) == {"ssid": 0}
    assert all(line.endswith("val=0x0000 sel=0x10000") for line in out)


def test_redact_release_zeroes_unlisted_ssid():
    boot = _srom_lines()
    phase = [*boot, *_tpl_lines(200, b"\x80\x00\x00\x00" + b"otherwifi" + b"\x00\x00\x00")]
    result = lr.redact_release(lines=phase, boot_lines=boot, station=[STA], ap=[AP], ssid=[SSID])
    assert result.leaks["ascii_run"] == 0
    assert result.stats["ascii_run_count"] == 1
    assert result.stats["ascii_run_bytes"] == len(b"otherwifi")


def test_leak_counts_see_ascii_run():
    boot = _srom_lines()
    lines = _tpl_lines(1, b"\x00zzzz\x00")
    leaks = lr.leak_counts(lines=lines, srom_mac=SROM_MAC, station=[STA], ap=[AP], ssid=[SSID], srom=lr.rs.srom_text(lr.rs.srom_words(boot)))
    assert leaks["ascii_run"] == 1


def test_redact_key_table_zeroes_table_values_only():
    def obj(addr, *, sel="0x10000"):
        return f"  1.0 #1 cpu0 OBJ.WR addr=0x{addr:04x} val=0x1234 sel={sel}"

    lines = [obj(0x110A), obj(0x110C), obj(0x141A), obj(0x141C), obj(0x1110, sel="0x40000")]
    assert lr.key_table_count(lines) == 2
    out, count = lr.redact_key_table(lines)
    assert count == 2
    assert lr.key_table_count(out) == 0
    assert [a == b for a, b in zip(lines, out)] == [True, False, False, True, True]
    assert out[1] == "  1.0 #1 cpu0 OBJ.WR addr=0x110c val=0x0000 sel=0x10000"


def test_redact_release_zeroes_unlisted_rcmta_row_and_keeps_flags():
    boot = _srom_lines()
    phase = [
        *boot,
        "  1.0 #200 cpu0 OBJ.WR addr=0x0062 val=0x0d0c0b0a sel=0x40000",
        "  1.0 #201 cpu0 OBJ.RD addr=0x0063 val=0x80060f0e sel=0x40000",
        "  1.0 #202 cpu0 OBJ.RD addr=0x0064 val=0xffffffff sel=0x40000",
    ]
    assert lr.rcmta_mac_count(phase) == 2
    result = lr.redact_release(lines=phase, boot_lines=boot, station=[STA], ap=[AP], ssid=[SSID])
    assert result.leaks["rcmta_mac"] == 0
    assert result.stats["rcmta_count"] == 2
    assert result.lines[-3].endswith("val=0x00000000 sel=0x40000")
    assert result.lines[-2].endswith("val=0x80060000 sel=0x40000")
    assert result.lines[-1].endswith("val=0xffffffff sel=0x40000")


def test_unknown_core_count():
    lines = [
        "  1.0 #1 cpu0 CORE.WR base=0x18001000 off=0x0164 val=0x00000001",
        "  1.0 #2 cpu0 CORE.RD core=0x83e off=0x0000 val=0x00000001",
        "  1.0 #3 cpu0 REG.WR off=0x0120 val=0x0001",
    ]
    assert lr.unknown_core_count(lines) == 1


def test_write_gzip_is_deterministic(tmp_path):
    a, b = tmp_path / "a.gz", tmp_path / "b.gz"
    lr.write_gzip(path=a, lines=["x", "y"])
    lr.write_gzip(path=b, lines=["x", "y"])
    assert a.read_bytes() == b.read_bytes()
    assert gzip.decompress(a.read_bytes()) == b"x\ny\n"
