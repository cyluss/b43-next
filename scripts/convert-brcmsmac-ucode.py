#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""
Convert a raw D11 microcode and its brcmsmac-format initvals into the b43
.fw files that b43-next loads for the BCM43602, core rev 49 (#1539).

Input, as the bcm43602-driver loader reads it:

  UCODE        raw microcode, little-endian 32-bit words, no header
               (d11ucode48.bin or d11ucode49.bin, 65536 bytes)
  INITVALS     band-independent initvals, brcmsmac records of 8 bytes,
               little-endian (addr u16, size u16, value u32), ended by a
               record with addr 0xffff (d11ac8initvals48.bin or
               d11ac9initvals49.bin)
  BSINITVALS   band-specific initvals, same format (d11ac8bsinitvals48.bin;
               the 48 and 49 sets have the same band-specific table)

Output, in OUTDIR, with the names b43-next/fw.c and fw_layout.c ask for on
core rev 49:

  ucode49.fw          header type 'u', the words big-endian
  ac9initvals49.fw    header type 'i', b43_iv records big-endian
  ac9bsinitvals49.fw  header type 'i', b43_iv records big-endian

The header is struct b43_fw_header: type u8, ver u8 (1), 2 pad bytes, and a
big-endian u32 size, in bytes for the microcode and in records for initvals.
A b43_iv record is a big-endian u16 offset, with bit 15 set for a 32-bit
value, then the value, big-endian, in 2 or 4 bytes.

Install the three files in /lib/firmware/b43/ (or b43<fwpostfix>/). The
files hold vendor microcode: do not commit them.

Usage:
  convert-brcmsmac-ucode.py UCODE INITVALS BSINITVALS OUTDIR
  convert-brcmsmac-ucode.py --self-check
"""

import os
import struct
import sys
import tempfile

FW_TYPE_UCODE = ord("u")
FW_TYPE_IV = ord("i")
FW_VERSION = 1
FW_HEADER = struct.Struct(">BBxxI")

BRCMSMAC_RECORD = struct.Struct("<HHI")
BRCMSMAC_END = 0xFFFF

IV_32BIT = 0x8000
IV_OFFSET_MASK = 0x7FFF
# b43_write_initvals() refuses an offset at or above this.
IV_OFFSET_LIMIT = 0x1000

OUT_UCODE = "ucode49.fw"
OUT_INITVALS = "ac9initvals49.fw"
OUT_BSINITVALS = "ac9bsinitvals49.fw"


class ConvertError(Exception):
    pass


def convert_ucode(raw):
    """Raw little-endian words -> b43 .fw image with big-endian words."""
    if not raw or len(raw) % 4:
        raise ConvertError("microcode size %d is not a positive multiple of 4"
                           % len(raw))
    count = len(raw) // 4
    words = struct.unpack("<%dI" % count, raw)
    body = struct.pack(">%dI" % count, *words)
    return FW_HEADER.pack(FW_TYPE_UCODE, FW_VERSION, len(body)) + body


def read_brcmsmac_initvals(raw):
    """brcmsmac records -> list of (addr, size, value), end record excluded."""
    records = []
    for pos in range(0, len(raw) - BRCMSMAC_RECORD.size + 1,
                     BRCMSMAC_RECORD.size):
        addr, size, value = BRCMSMAC_RECORD.unpack_from(raw, pos)
        if addr == BRCMSMAC_END:
            return records
        if size not in (2, 4):
            raise ConvertError("record %d: size %d, not 2 or 4"
                               % (len(records), size))
        if addr >= IV_OFFSET_LIMIT:
            raise ConvertError("record %d: offset 0x%04x, b43 takes < 0x%04x"
                               % (len(records), addr, IV_OFFSET_LIMIT))
        if size == 2 and value > 0xFFFF:
            raise ConvertError("record %d: 16-bit record with value above "
                               "16 bits" % len(records))
        records.append((addr, size, value))
    raise ConvertError("no end record (addr 0xffff) in %d bytes" % len(raw))


def convert_initvals(raw):
    """brcmsmac initvals -> b43 .fw image of b43_iv records."""
    records = read_brcmsmac_initvals(raw)
    body = bytearray()
    for addr, size, value in records:
        if size == 4:
            body += struct.pack(">HI", addr | IV_32BIT, value)
        else:
            body += struct.pack(">HH", addr, value)
    return FW_HEADER.pack(FW_TYPE_IV, FW_VERSION, len(records)) + bytes(body)


def check_fw(image, fw_type):
    """The checks of b43_do_request_fw() and b43_write_initvals().

    Returns the body: the words for microcode, the records for initvals.
    """
    if len(image) < FW_HEADER.size:
        raise ConvertError("shorter than the header")
    typ, ver, size = FW_HEADER.unpack_from(image)
    if typ != fw_type or ver != FW_VERSION:
        raise ConvertError("type %r version %d" % (chr(typ), ver))
    body = image[FW_HEADER.size:]
    if fw_type == FW_TYPE_UCODE:
        if size != len(body):
            raise ConvertError("size %d, body %d bytes" % (size, len(body)))
        return list(struct.unpack(">%dI" % (len(body) // 4), body))
    records = []
    pos = 0
    for _ in range(size):
        (offset,) = struct.unpack_from(">H", body, pos)
        pos += 2
        addr = offset & IV_OFFSET_MASK
        if addr >= IV_OFFSET_LIMIT:
            raise ConvertError("offset 0x%04x" % addr)
        if offset & IV_32BIT:
            (value,) = struct.unpack_from(">I", body, pos)
            pos += 4
            records.append((addr, 4, value))
        else:
            (value,) = struct.unpack_from(">H", body, pos)
            pos += 2
            records.append((addr, 2, value))
    if pos != len(body):
        raise ConvertError("%d bytes after the last record" % (len(body) - pos))
    return records


def write_file(path, data):
    with open(path, "wb") as f:
        f.write(data)


def read_file(path):
    with open(path, "rb") as f:
        return f.read()


def convert(ucode_path, initvals_path, bsinitvals_path, outdir):
    jobs = (
        (ucode_path, OUT_UCODE, convert_ucode, FW_TYPE_UCODE),
        (initvals_path, OUT_INITVALS, convert_initvals, FW_TYPE_IV),
        (bsinitvals_path, OUT_BSINITVALS, convert_initvals, FW_TYPE_IV),
    )
    os.makedirs(outdir, exist_ok=True)
    for src, name, fn, fw_type in jobs:
        try:
            image = fn(read_file(src))
            body = check_fw(image, fw_type)
        except ConvertError as e:
            raise ConvertError("%s: %s" % (src, e))
        dst = os.path.join(outdir, name)
        write_file(dst, image)
        unit = "words" if fw_type == FW_TYPE_UCODE else "records"
        print("%s: %d %s, %d bytes" % (dst, len(body), unit, len(image)))


def self_check():
    """Round-trip a made-up microcode and initvals table, and refuse bad ones."""
    words = [0x00000001, 0x12345678, 0xDEADBEEF, 0x0000FFFF]
    raw_ucode = struct.pack("<%dI" % len(words), *words)
    image = convert_ucode(raw_ucode)
    assert image[:8] == bytes([FW_TYPE_UCODE, 1, 0, 0, 0, 0, 0, 16]), image[:8]
    assert image[8:12] == bytes([0, 0, 0, 1]), image[8:12]
    assert check_fw(image, FW_TYPE_UCODE) == words

    recs = [(0x0120, 2, 0xBEEF), (0x0400, 4, 0x01020304), (0x0FFE, 2, 0)]
    raw_iv = b"".join(BRCMSMAC_RECORD.pack(*r) for r in recs)
    raw_iv += BRCMSMAC_RECORD.pack(BRCMSMAC_END, 0, 0)
    image = convert_initvals(raw_iv)
    assert FW_HEADER.unpack_from(image) == (FW_TYPE_IV, 1, 3)
    assert image[8:12] == bytes([0x01, 0x20, 0xBE, 0xEF]), image[8:12]
    assert image[12:18] == bytes([0x84, 0x00, 1, 2, 3, 4]), image[12:18]
    assert check_fw(image, FW_TYPE_IV) == recs

    bad = {
        "odd ucode": lambda: convert_ucode(b"\x00\x01\x02"),
        "no end record": lambda: convert_initvals(raw_iv[:-8]),
        "offset >= 0x1000": lambda: convert_initvals(
            BRCMSMAC_RECORD.pack(0x1000, 2, 0)
            + BRCMSMAC_RECORD.pack(BRCMSMAC_END, 0, 0)),
        "size 3": lambda: convert_initvals(
            BRCMSMAC_RECORD.pack(0x10, 3, 0)
            + BRCMSMAC_RECORD.pack(BRCMSMAC_END, 0, 0)),
        "16-bit value too wide": lambda: convert_initvals(
            BRCMSMAC_RECORD.pack(0x10, 2, 0x10000)
            + BRCMSMAC_RECORD.pack(BRCMSMAC_END, 0, 0)),
    }
    for name, fn in bad.items():
        try:
            fn()
        except ConvertError:
            continue
        raise AssertionError("accepted: " + name)

    with tempfile.TemporaryDirectory() as tmp:
        paths = []
        for name, data in (("u.bin", raw_ucode), ("i.bin", raw_iv),
                           ("bs.bin", raw_iv)):
            paths.append(os.path.join(tmp, name))
            write_file(paths[-1], data)
        out = os.path.join(tmp, "out")
        convert(*paths, out)
        assert sorted(os.listdir(out)) == sorted(
            [OUT_UCODE, OUT_INITVALS, OUT_BSINITVALS])
    print("self-check passed")


def main(argv):
    if argv == ["--self-check"]:
        self_check()
        return 0
    if len(argv) != 4:
        sys.stderr.write(__doc__)
        return 2
    try:
        convert(*argv)
    except (ConvertError, OSError) as e:
        sys.stderr.write("error: %s\n" % e)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
