#!/usr/bin/env python3
"""Reduce one 802.11 monitor pcap to one line (#37).

Runs on the capture host (sniff-summary.sh sends it there). Reads the pcap,
prints counts only. No address is printed.

Usage: sniff-reduce.py PCAP DUT_ADDR AP_ADDR CAPTURE_S

"down" is a frame that the AP transmits to the test device. "up" is a frame
that the test device transmits to the AP. For BlockAck and BlockAckReq the
direction is the same: ba_down_count counts BlockAcks that the AP sends
(they acknowledge upload data).
Link types: 127 (radiotap) and 105 (802.11 without radiotap).
"""
import struct
import sys

# Whole-capture counts (#40), any address. ACK and CTS carry only RA, so the
# *_to_dut / *_to_ap counts match RA only. fcs_bad_count is "-" when no
# radiotap header has the Flags field.
ALL_KEYS = (
    "ctl_ack_count ctl_rts_count ctl_cts_count ctl_ba_count ctl_bar_count "
    "ctl_other_count mgmt_beacon_count data_count ctl_ack_to_dut_count "
    "ctl_ack_to_ap_count ctl_ba_to_dut_count ctl_ba_to_ap_count "
    "ctl_cts_to_dut_count ctl_cts_to_ap_count fcs_bad_count"
).split()
CTL_NAME = {13: "ack", 11: "rts", 12: "cts", 9: "ba", 8: "bar"}

KEYS = (
    "frames_down_count frames_up_count retry_down_pct retry_up_pct "
    "ba_down_count ba_up_count bar_down_count bar_up_count "
    "ba_acked_down_ratio ba_acked_up_ratio seq_gap_down_count seq_gap_up_count "
    "seq_missing_down_count seq_missing_up_count len_mean_down_bytes len_mean_up_bytes "
    "frames_down_per_s frames_up_per_s"
).split() + ALL_KEYS


def mac(b):
    return ":".join("%02x" % x for x in b)


def rt_flags(rt):
    """Radiotap Flags byte, or None when the field is absent."""
    if len(rt) < 8:
        return None
    present = struct.unpack("<I", rt[4:8])[0]
    if not present & 0x2:
        return None
    off = 8
    p = present
    while p & 0x80000000:
        if off + 4 > len(rt):
            return None
        p = struct.unpack("<I", rt[off:off + 4])[0]
        off += 4
    if present & 0x1:
        off = (off + 7) & ~7
        off += 8
    return rt[off] if off < len(rt) else None


def frames(path):
    """Yield (802.11 bytes, original 802.11 length, radiotap flags) per record."""
    with open(path, "rb") as f:
        hdr = f.read(24)
        if len(hdr) < 24:
            return
        magic = hdr[:4]
        if magic in (b"\xd4\xc3\xb2\xa1", b"\x4d\x3c\xb2\xa1"):
            end = "<"
        elif magic in (b"\xa1\xb2\xc3\xd4", b"\xa1\xb2\x3c\x4d"):
            end = ">"
        else:
            return
        linktype = struct.unpack(end + "I", hdr[20:24])[0] & 0x0FFFFFFF
        while True:
            rec = f.read(16)
            if len(rec) < 16:
                return
            _ts, _tu, incl, orig = struct.unpack(end + "IIII", rec)
            data = f.read(incl)
            if len(data) < incl:
                return
            if linktype == 127:
                if len(data) < 4:
                    continue
                rt_len = struct.unpack("<H", data[2:4])[0]
                yield data[rt_len:], orig - rt_len, rt_flags(data[:rt_len])
            elif linktype == 105:
                yield data, orig, None


def reduce(path, dut, ap, capture_s):
    dut = dut.lower()
    ap = ap.lower()
    st = {d: {"n": 0, "retry": 0, "ba": 0, "bar": 0, "acked": 0, "ba_bm": 0,
              "gap": 0, "miss": 0, "len": 0, "prev": None} for d in ("down", "up")}
    al = {k: 0 for k in ALL_KEYS}
    flags_seen = False
    for wf, wlen, flags in frames(path):
        if flags is not None:
            flags_seen = True
            if flags & 0x40:
                al["fcs_bad_count"] += 1
        if len(wf) < 10:
            continue
        fc0, fc1 = wf[0], wf[1]
        ftype = (fc0 >> 2) & 3
        sub = (fc0 >> 4) & 15
        ra = mac(wf[4:10])
        if ftype == 1:
            name = CTL_NAME.get(sub, "other")
            al["ctl_%s_count" % name] += 1
            if name in ("ack", "ba", "cts"):
                if ra == dut:
                    al["ctl_%s_to_dut_count" % name] += 1
                elif ra == ap:
                    al["ctl_%s_to_ap_count" % name] += 1
        elif ftype == 0 and sub == 8:
            al["mgmt_beacon_count"] += 1
        elif ftype == 2:
            al["data_count"] += 1
        if len(wf) < 16:
            continue
        ta = mac(wf[10:16])
        if ta == ap and ra == dut:
            d = "down"
        elif ta == dut and ra == ap:
            d = "up"
        else:
            continue
        s = st[d]
        if ftype == 2 and len(wf) >= 24:
            s["n"] += 1
            s["len"] += wlen
            retry = bool(fc1 & 0x08)
            if retry:
                s["retry"] += 1
            seq = struct.unpack("<H", wf[22:24])[0] >> 4
            if not retry and s["prev"] is not None:
                step = (seq - s["prev"]) % 4096
                if 1 < step < 2048:
                    s["gap"] += 1
                    s["miss"] += step - 1
            if not retry:
                s["prev"] = seq
        elif ftype == 1 and sub == 9:
            s["ba"] += 1
            # BA control (2), start seq (2), compressed bitmap (8).
            if len(wf) >= 28:
                ctl = struct.unpack("<H", wf[16:18])[0]
                if ctl & 0x0004:
                    s["acked"] += bin(int.from_bytes(wf[20:28], "little")).count("1")
                    s["ba_bm"] += 1
        elif ftype == 1 and sub == 8:
            s["bar"] += 1
    v = {}
    for d in ("down", "up"):
        s = st[d]
        n = s["n"]
        v["frames_%s_count" % d] = str(n)
        v["retry_%s_pct" % d] = "%.1f" % (100.0 * s["retry"] / n) if n else "-"
        v["ba_%s_count" % d] = str(s["ba"])
        v["bar_%s_count" % d] = str(s["bar"])
        v["ba_acked_%s_ratio" % d] = "%.1f" % (s["acked"] / s["ba_bm"]) if s["ba_bm"] else "-"
        v["seq_gap_%s_count" % d] = str(s["gap"])
        v["seq_missing_%s_count" % d] = str(s["miss"])
        v["len_mean_%s_bytes" % d] = "%.0f" % (s["len"] / n) if n else "-"
        v["frames_%s_per_s" % d] = "%.1f" % (n / capture_s) if capture_s > 0 else "-"
    for k in ALL_KEYS:
        v[k] = str(al[k])
    if not flags_seen:
        v["fcs_bad_count"] = "-"
    return v


def main():
    path, dut, ap, capture_s = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4])
    v = reduce(path, dut, ap, capture_s)
    print("tool=python3-pcap " + " ".join("%s=%s" % (k, v[k]) for k in KEYS))


if __name__ == "__main__":
    main()
