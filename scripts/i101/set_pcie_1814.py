#!/usr/bin/env python3
"""#101: read or set the top byte of PCIe core indirect register 0x1814 on the host.

BAR0+0x2120 is the indirect address, BAR0+0x2124 the data (the same pair the
#77 traces show). Runs as root on the job host, through the sysfs resource0
mmap, before QEMU opens the card. Prints one line per step: before, wrote, after.

Usage: set_pcie_1814.py --bdf 0000:03:00.0 --mode read|match|restore [--top-byte 0x96] [--word 0x...]
"""

import argparse
import mmap
import os
import struct

ADDR_OFF = 0x2120
DATA_OFF = 0x2124
REG = 0x1814
MAP_BYTES = 0x3000


def rd(m: mmap.mmap, off: int) -> int:
    return struct.unpack_from("<I", m, off)[0]


def wr(m: mmap.mmap, *, off: int, val: int) -> None:
    struct.pack_into("<I", m, off, val)


def ind_read(m: mmap.mmap) -> int:
    wr(m, off=ADDR_OFF, val=REG)
    rd(m, ADDR_OFF)
    return rd(m, DATA_OFF)


def ind_write(m: mmap.mmap, *, val: int) -> None:
    wr(m, off=ADDR_OFF, val=REG)
    rd(m, ADDR_OFF)
    wr(m, off=DATA_OFF, val=val)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bdf", required=True)
    ap.add_argument("--mode", choices=["read", "match", "restore"], required=True)
    ap.add_argument("--top-byte", default="0x96")
    ap.add_argument("--word", default="")
    a = ap.parse_args()
    path = "/sys/bus/pci/devices/" + a.bdf + "/resource0"
    fd = os.open(path, os.O_RDWR | os.O_SYNC)
    try:
        m = mmap.mmap(fd, MAP_BYTES, mmap.MAP_SHARED, mmap.PROT_READ | mmap.PROT_WRITE)
        before = ind_read(m)
        print(f"i101 before 0x{before:08x}")
        if a.mode == "read":
            return 0
        if a.mode == "match":
            val = (before & 0x00FFFFFF) | (int(a.top_byte, 0) << 24)
        else:
            val = int(a.word, 0)
        ind_write(m, val=val)
        print(f"i101 wrote 0x{val:08x}")
        after = ind_read(m)
        print(f"i101 after 0x{after:08x}")
        print("i101 writable" if after == val else "i101 not-writable")
        return 0 if after == val else 3
    finally:
        os.close(fd)


if __name__ == "__main__":
    raise SystemExit(main())
