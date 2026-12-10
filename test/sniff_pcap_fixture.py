#!/usr/bin/env python3
"""Write a small radiotap pcap for test/sniff_summary.sh (#37).

Usage: sniff_pcap_fixture.py OUT
AP 02:00:00:00:00:01, test device 02:00:00:00:00:02, other 02:00:00:00:00:03.
"""
import struct
import sys

AP = bytes.fromhex("020000000001")
DUT = bytes.fromhex("020000000002")
OTHER = bytes.fromhex("020000000003")
RADIOTAP = struct.pack("<BBHI", 0, 0, 8, 0)


def data(ra, ta, seq, size, retry=False, from_ds=True):
    fc1 = (0x02 if from_ds else 0x01) | (0x08 if retry else 0)
    hdr = bytes([0x88, fc1]) + b"\0\0" + ra + ta + AP + struct.pack("<H", seq << 4) + b"\0\0"
    return hdr + b"\0" * (size - len(hdr))


def ba(ra, ta, bitmap):
    return bytes([0x94, 0]) + b"\0\0" + ra + ta + struct.pack("<HHQ", 0x0004, 0, bitmap)


def bar(ra, ta):
    return bytes([0x84, 0]) + b"\0\0" + ra + ta + struct.pack("<HH", 0x0004, 0)


FRAMES = [
    data(DUT, AP, 10, 1000),
    data(DUT, AP, 11, 1000),
    data(DUT, AP, 11, 1000, retry=True),
    data(DUT, AP, 14, 1400),
    data(AP, DUT, 100, 200, from_ds=False),
    data(AP, DUT, 101, 400, from_ds=False),
    ba(AP, DUT, 0xFF),
    ba(AP, DUT, 0x0F),
    bar(DUT, AP),
    data(OTHER, AP, 50, 1000),
]


def main():
    with open(sys.argv[1], "wb") as f:
        f.write(struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 127))
        for i, fr in enumerate(FRAMES):
            rec = RADIOTAP + fr
            f.write(struct.pack("<IIII", 1700000000, i, len(rec), len(rec)))
            f.write(rec)


if __name__ == "__main__":
    main()
