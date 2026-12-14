"""#116: helpers for the release of the macOS load-phase traces.

- chanspec_writes(): the chanspec is the write of SHM shared word 0x50
  (byte address 0xa0, sel 0x10000 in `b43trace bus.mmio2ops` ops), the same
  landmark as bcm43602-driver tools/qemu_macos/measure_trace_init_phases.py.
- decode_chanspec(): D11AC chanspec layout (channel bits 0-7, sideband
  bits 8-10, bandwidth bits 11-13, band bits 14-15).
- whole_span(): a load-phase file holds one phase, so its span is the
  first op to the last op.
- redact_obj(): OBJ lines end with `sel=`, so the `val=...$` pattern of
  scripts/i89/redact_trace.py does not see their values. This zeroes OBJ
  values that hold a 16-bit part of the card MAC.
Prints nothing. Callers print counts and decoded channel and width only.
"""

import collections
import re

SHARED_SEL = "0x10000"
CHANSPEC_ADDR = 0x00A0
_OP = re.compile(r"#(\d+)\s")
_OBJ = re.compile(r"\bOBJ\.(WR|RD)\s+addr=0x([0-9a-fA-F]+)\s+val=0x([0-9a-fA-F]+)\s+sel=(\S+)")
_OBJ_VAL = re.compile(r"(\bOBJ\.(?:WR|RD)\s+addr=0x[0-9a-fA-F]+\s+val=0x)([0-9a-fA-F]+)")
_WIDTH_MHZ = {0x1000: 20, 0x1800: 40, 0x2000: 80, 0x2800: 160}
_BAND = {0x0000: "2g", 0xC000: "5g"}


def decode_chanspec(spec):
    """Return (band, control channel, width MHz). Unknown parts are None."""
    center = spec & 0xFF
    sideband = (spec >> 8) & 0x7
    width = _WIDTH_MHZ.get(spec & 0x3800)
    band = _BAND.get(spec & 0xC000)
    if width is None:
        return band, None, None
    control = center - (width // 2 - 10) // 5 + 4 * sideband
    return band, control, width


def chanspec_writes(lines):
    """Return the values written to SHM shared word 0x50, in order."""
    out = []
    for line in lines:
        m = _OBJ.search(line)
        if m and m.group(1) == "WR" and m.group(4) == SHARED_SEL and int(m.group(2), 16) == CHANSPEC_ADDR:
            out.append(int(m.group(3), 16))
    return out


def channel_summary(specs):
    """One line: count of chanspec writes and decoded channel and width, no values."""
    if not specs:
        return "chanspec writes 0"
    counts = collections.Counter(decode_chanspec(s) for s in specs)
    parts = [f"{band} ch{ch} {w}MHz x{n}" for (band, ch, w), n in counts.items()]
    return f"chanspec writes {len(specs)}: " + ", ".join(parts)


def whole_span(lines):
    """Return ((first op, last op),) of the file."""
    ops = [int(m.group(1)) for m in map(_OP.search, lines) if m]
    if not ops:
        raise ValueError("no ops in file")
    return ((min(ops), max(ops)),)


def _holds_mac(value, mac):
    return bool(value) and bool({value & 0xFFFF, (value >> 16) & 0xFFFF} & mac)


def redact_obj(*, lines, mac):
    """Return (lines with OBJ MAC parts set to 0, count of zeroed lines)."""
    out, count = [], 0
    for line in lines:
        m = _OBJ_VAL.search(line)
        if m and _holds_mac(int(m.group(2), 16), mac):
            line = line[: m.start(2)] + "0" * len(m.group(2)) + line[m.end(2) :]
            count += 1
        out.append(line)
    return out, count


def obj_mac_count(*, lines, mac):
    """Return the count of OBJ lines whose value holds a MAC part."""
    return sum(1 for line in lines if (m := _OBJ_VAL.search(line)) and _holds_mac(int(m.group(2), 16), mac))
