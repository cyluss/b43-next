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
import gzip
import importlib.util
import pathlib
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


# -- release redaction (plan section "Redaction decided") ---------------------
#
# Input is the decoded ops of `b43trace bus.mmio2ops --format qemu-vfio`.
# That decoder reads only vfio_region_read/write of region 0 (BAR0) and
# vfio_pci_write_config. filter_raw() drops every other raw line before the
# decode as well, so BAR2 lines, vfio_guest_stack and vfio_psm_sample never
# reach a file, and the job counts them.


def _load(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_SCRIPTS = pathlib.Path(__file__).resolve().parent.parent
rs = _load(_SCRIPTS / "i98" / "redact_segment.py")
kp = _load(_SCRIPTS / "i98" / "key_ports.py")

_RAW_EV = re.compile(r"^(?:\d+@\d+\.\d+:|\d{4}-\d\d-\d\dT[\d:.]+Z )?(vfio_\w+)\b(?:\s*\(([^)]*)\))?")
_ANY_VAL = re.compile(r"\bval=0x([0-9a-fA-F]+)")
_TPL = re.compile(r"\b(?:REG\.WR off=0x0134|OBJ\.WR addr=0x[0-9a-fA-F]+) val=0x([0-9a-fA-F]+)(?: sel=(\S+))?")
_MAC_TEXT = re.compile(r"^([0-9a-fA-F]{2})(?:[:-]?([0-9a-fA-F]{2})){5}$")
# Never read these: they hold Wi-Fi secrets or the board MAC.
_SECRET_NAMES = re.compile(r"(^wljoin|^psk|^brcmfmac.*\.txt$)", re.IGNORECASE)

Release = collections.namedtuple("Release", "lines srom stats leaks")


def check_input_path(path):
    """Raise ValueError for a path that may hold a secret (never opened)."""
    path = pathlib.Path(path)
    if "NetworkManager" in path.parts or _SECRET_NAMES.search(path.name):
        raise ValueError("refused input path")


def parse_macs(text):
    """Return the MACs (6 bytes each), one per non-empty line."""
    out = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        hexed = re.sub(r"[:-]", "", line)
        if not _MAC_TEXT.match(line) or len(hexed) != 12:
            raise ValueError("bad MAC line")
        out.append(bytes.fromhex(hexed))
    return out


def mac_parts(mac):
    """16-bit parts of a MAC at even byte offsets, both byte orders, not 0."""
    parts = set()
    for i in range(0, 6, 2):
        parts.add(int.from_bytes(mac[i : i + 2], "big"))
        parts.add(int.from_bytes(mac[i : i + 2], "little"))
    parts.discard(0)
    return parts


def raw_category(line):
    """keep (BAR0 access or config write), bar2, guest_stack, psm_sample or other."""
    m = _RAW_EV.match(line)
    if not m:
        return "other"
    ev = m.group(1)
    if ev == "vfio_pci_write_config":
        return "keep"
    if ev in ("vfio_region_read", "vfio_region_write"):
        return "keep" if ":region0+" in (m.group(2) or "") else "bar2"
    if ev == "vfio_guest_stack":
        return "guest_stack"
    if ev == "vfio_psm_sample":
        return "psm_sample"
    return "other"


_ISO_NO_FRAC = re.compile(r"^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)Z ")


def normalize_raw(line):
    """Give an ISO time stamp without fraction a .000000 (the decoder needs %f)."""
    return _ISO_NO_FRAC.sub(r"\1.000000Z ", line, count=1)


def filter_raw(lines):
    """Return (kept raw lines, normalized; counts per category)."""
    kept, counts = [], collections.Counter()
    for line in lines:
        cat = raw_category(line)
        counts[cat] += 1
        if cat == "keep":
            kept.append(normalize_raw(line))
    return kept, dict(counts)


def _zero_val(line, *, m):
    return line[: m.start(1)] + "0" * len(m.group(1)) + line[m.end(1) :]


def redact_values(*, lines, parts):
    """Zero any value (OBJ included) that holds a MAC part. SROM lines are left to redact_segment."""
    out, count = [], 0
    for line in lines:
        m = _ANY_VAL.search(line)
        if m and rs.rt._kind(line) != "SROM" and _holds_mac(int(m.group(1), 16), parts):
            line = _zero_val(line, m=m)
            count += 1
        out.append(line)
    return out, count


def _streams(lines):
    """{channel: (bytes, [line index per byte])} of template and SHM data writes."""
    data = collections.defaultdict(lambda: (bytearray(), []))
    for i, line in enumerate(lines):
        m = _TPL.search(line)
        if not m:
            continue
        key = ("OBJ", m.group(2)) if line.split()[3].startswith("OBJ") else ("TPL",)
        buf, idx = data[key]
        digits = m.group(1)
        width = max(1, len(digits) // 2)
        buf += int(digits, 16).to_bytes(width, "little")
        idx += [i] * width
    return data


def _hits(lines, *, needles):
    """{name: set of line indexes that carry a byte of a needle}."""
    hits = {name: [] for name in needles}
    for buf, idx in _streams(lines).values():
        for name, values in needles.items():
            for needle in values:
                if not needle:
                    continue
                start = buf.find(needle)
                while start >= 0:
                    hits[name].append({idx[j] for j in range(start, start + len(needle))})
                    start = buf.find(needle, start + 1)
    return hits


def stream_counts(*, lines, needles):
    """{name: count of occurrences in template and SHM write streams}."""
    return {name: len(found) for name, found in _hits(lines, needles=needles).items()}


def redact_streams(*, lines, needles):
    """Zero the values of the writes that carry a needle. Return (lines, zeroed line count)."""
    rows = set()
    for found in _hits(lines, needles=needles).values():
        for group in found:
            rows |= group
    out = list(lines)
    for i in rows:
        out[i] = _zero_val(out[i], m=_ANY_VAL.search(out[i]))
    return out, len(rows)


# Any SSID (neighbour APs, saved networks) is text in a template or SHM write
# stream. Every run of ASCII_RUN_MIN_BYTES or more printable ASCII bytes is
# zeroed, so the SSID file is not the only guard (#123).
ASCII_RUN_MIN_BYTES = 4
_ASCII_RUN = re.compile(rb"[\x20-\x7e]{%d,}" % ASCII_RUN_MIN_BYTES)


def ascii_runs(buf):
    """[(start, end)] of the printable ASCII runs of ASCII_RUN_MIN_BYTES or more."""
    return [m.span() for m in _ASCII_RUN.finditer(bytes(buf))]


def ascii_run_count(lines):
    """Count of printable ASCII runs in template and SHM write streams."""
    return sum(len(ascii_runs(buf)) for buf, _ in _streams(lines).values())


def redact_ascii_runs(lines):
    """Zero the writes that carry a byte of an ASCII run. Return (lines, stats with counts only)."""
    rows, run_count, run_bytes = set(), 0, 0
    for buf, idx in _streams(lines).values():
        for start, end in ascii_runs(buf):
            run_count += 1
            run_bytes += end - start
            rows.update(idx[start:end])
    out = list(lines)
    for i in rows:
        out[i] = _zero_val(out[i], m=_ANY_VAL.search(out[i]))
    return out, {"ascii_run_count": run_count, "ascii_run_bytes": run_bytes}


# The key table in SHM, 392 words (#125). The driver clears it at bring-up and
# writes key material at the join. A bulk line has no values.
KEY_TABLE_ADDRS = range(0x110C, 0x141C)
# An access to a core without a name: the decoder did not see the boot phase.
_UNKNOWN_CORE = re.compile(r"\bCORE\.(?:WR|RD)\s+base=")


def _key_table_match(line):
    """Match of an OBJ line with a value that is not 0 in the key table, else None."""
    m = _OBJ.search(line)
    if not m or m.group(4) != SHARED_SEL or int(m.group(2), 16) not in KEY_TABLE_ADDRS or not int(m.group(3), 16):
        return None
    return _ANY_VAL.search(line)


def redact_key_table(lines):
    """Zero the key table values. Return (lines, zeroed line count)."""
    out, count = [], 0
    for line in lines:
        m = _key_table_match(line)
        if m:
            line = _zero_val(line, m=m)
            count += 1
        out.append(line)
    return out, count


def key_table_count(lines):
    """Count of key table accesses with a value that is not 0."""
    return sum(1 for line in lines if _key_table_match(line))


# RCMTA (sel 0x40000, #127): cell 2r holds MAC bytes 0-3 of row r, the low half of
# cell 2r+1 holds bytes 4-5 and its high half the flags. Every row is redacted.
RCMTA_SEL = "0x40000"


def _rcmta_redacted(line):
    """The line with the MAC bytes of an RCMTA cell set to 0, or None when there is nothing to set."""
    m = _OBJ.search(line)
    if not m or m.group(4) != RCMTA_SEL:
        return None
    value, digits = int(m.group(3), 16), m.group(3)
    new = value & 0xFFFF0000 if int(m.group(2), 16) % 2 else 0
    if value == new or value == 0xFFFFFFFF:
        return None
    return line[: m.start(3)] + f"{new:0{len(digits)}x}" + line[m.end(3) :]


def redact_rcmta(lines):
    """Zero the MAC bytes of all RCMTA rows, keep the flags. Return (lines, changed line count)."""
    new = [_rcmta_redacted(line) for line in lines]
    return [line if n is None else n for line, n in zip(lines, new)], sum(n is not None for n in new)


def rcmta_mac_count(lines):
    """Count of RCMTA cells with MAC bytes that are not 0."""
    return sum(1 for line in lines if _rcmta_redacted(line) is not None)


def unknown_core_count(lines):
    """Count of accesses that the decoder could not give to a core. The other checks do not see them."""
    return sum(1 for line in lines if _UNKNOWN_CORE.search(line))


def _parts_count(lines, *, parts):
    return sum(
        1
        for line in lines
        if (m := _ANY_VAL.search(line)) and rs.rt._kind(line) != "SROM" and _holds_mac(int(m.group(1), 16), parts)
    )


def leak_counts(*, lines, srom_mac, station, ap, ssid, srom):
    """Leak counts after redaction. All must be 0 for a release."""
    sta_parts = set().union(srom_mac, *(mac_parts(m) for m in station))
    ap_parts = set().union(*(mac_parts(m) for m in ap)) if ap else set()
    streams = stream_counts(lines=lines, needles={"station_mac": station, "ap_mac": ap, "ssid": ssid})
    reasons = rs.check(lines=lines, mac=srom_mac, srom=srom)
    srom_reasons = [r for r in reasons if "SROM" in r or "srom.txt" in r]
    other = [r for r in reasons if r not in srom_reasons and r != "MAC value"]
    key = sum(1 for line in lines if (m := kp.LINE.search(line)) and int(m.group(3), 16) in kp.PORTS)
    return {
        "station_mac": _parts_count(lines, parts=sta_parts) + streams["station_mac"],
        "ap_mac": _parts_count(lines, parts=ap_parts) + streams["ap_mac"],
        "ssid": streams["ssid"],
        "srom_mac": len(srom_reasons),
        "key_port": key,
        "other": len(other),
        "ascii_run": ascii_run_count(lines),
        "key_table": key_table_count(lines),
        "unknown_core": unknown_core_count(lines),
        "rcmta_mac": rcmta_mac_count(lines),
    }


def redact_release(*, lines, boot_lines, station, ap, ssid):
    """Redact one decoded phase file. boot_lines give the SROM (MAC words, srom.txt)."""
    srom_mac = rs.rt.mac_words(boot_lines)
    if len(srom_mac) != 3:
        raise ValueError("SROM MAC words not found in boot phase")
    srom = rs.srom_text(rs.srom_words(boot_lines))
    own = rs.rt.mac_words(lines)
    if own and own != srom_mac:
        raise ValueError("SROM MAC words differ from boot phase")
    out, stats = rs.redact(lines=lines, spans=whole_span(lines))
    out, stats["key_table_count"] = redact_key_table(out)
    out, stats["rcmta_count"] = redact_rcmta(out)
    parts = set().union(srom_mac, *(mac_parts(m) for m in [*station, *ap]))
    out, stats["mac_part_count"] = redact_values(lines=out, parts=parts)
    needles = {"mac": [*station, *ap], "ssid": ssid}
    out, stats["template_count"] = redact_streams(lines=out, needles=needles)
    out, ascii_stats = redact_ascii_runs(out)
    stats.update(ascii_stats)
    leaks = leak_counts(lines=out, srom_mac=srom_mac, station=station, ap=ap, ssid=ssid, srom=srom)
    return Release(out, srom, stats, leaks)


# -- MAC discovery (#121) -----------------------------------------------------
#
# The places are the redaction rules of the b43-next-traces README and of
# bcm43602-driver tools/lib_mmio_b43next.py:
# - SROM words 0x48-0x4a: station MAC, each word big-endian (b43 sprom_get_mac).
# - SHM 0x078c-0x0791 (sel 0x10000): station MAC, little-endian words.
# - RCMTA (sel 0x40000): row r is cells 2r (MAC bytes 0-3) and 2r+1 (bytes 4-5,
#   flags above). Row 0x3e is the BSSID (AP), row 0x3f the station. The role of
#   the other rows is not known: "other". They count in reads as well, because a
#   block write has no values (#127).
# - AMT data port 0x42a after a 0x428 control write: three little-endian words.
#   The role is not known, so these MACs are "other" and are redacted as well.
# All-zero and all-ones MACs and incomplete fields are skipped.

SROM_MAC_WORDS = (0x48, 0x49, 0x4A)
SHM_MACADDR = 0x078C
RCMTA_ROLE = {0x3E: ("ap", "rcmta_bssid"), 0x3F: ("station", "rcmta_self")}
RCMTA_OTHER = ("other", "rcmta_other")
AMT_CTL = 0x0428
AMT_DATA = 0x042A
_SROM_RD = re.compile(r"\bSROM\.RD\s+word=0x([0-9a-fA-F]+)\s+val=0x([0-9a-fA-F]+)")
_REG_WR = re.compile(r"\bREG\.WR\s+off=0x([0-9a-fA-F]+)\s+val=0x([0-9a-fA-F]+)")

MacFinds = collections.namedtuple("MacFinds", "station ap other sources")


class MacConflict(ValueError):
    """MAC candidates contradict each other or the input file, or one is missing."""


def _real(mac):
    return mac not in (bytes(6), b"\xff" * 6)


def _srom_mac(lines):
    words = {}
    for line in lines:
        m = _SROM_RD.search(line)
        if m and int(m.group(1), 16) in SROM_MAC_WORDS:
            words.setdefault(int(m.group(1), 16), set()).add(int(m.group(2), 16))
    if any(len(v) > 1 for v in words.values()):
        raise MacConflict("SROM MAC words differ between reads")
    if len(words) != 3:
        return None
    mac = b"".join(next(iter(words[w])).to_bytes(2, "big") for w in SROM_MAC_WORDS)
    return mac if _real(mac) else None


def _rcmta_macs(lines):
    """Yield (role, source, MAC) of each RCMTA row: writes of the rows with a role, any access of the others."""
    low = {}
    for line in lines:
        m = _OBJ.search(line)
        if not m or m.group(4) != RCMTA_SEL or len(m.group(3)) != 8:
            continue
        (row, half), value = divmod(int(m.group(2), 16), 2), int(m.group(3), 16)
        if m.group(1) == "RD" and row in RCMTA_ROLE:
            continue
        key = (m.group(1), row)
        if half == 0:
            low[key] = value
        elif key in low:
            mac = low.pop(key).to_bytes(4, "little") + (value & 0xFFFF).to_bytes(2, "little")
            yield *RCMTA_ROLE.get(row, RCMTA_OTHER), mac


def find_macs(lines):
    """Return MacFinds: station, AP and other MACs (in order, repeats kept) and counts per source."""
    finds = {"station": [], "ap": [], "other": []}
    sources = collections.Counter()

    def add(role, source, mac):
        if _real(mac):
            finds[role].append(mac)
            sources[source] += 1

    srom = _srom_mac(lines)
    if srom:
        add("station", "srom", srom)
    for role, source, mac in _rcmta_macs(lines):
        add(role, source, mac)
    shm, amt = {}, None
    for line in lines:
        m = _OBJ.search(line)
        if m and m.group(1) == "WR":
            addr, digits, sel = int(m.group(2), 16), m.group(3), m.group(4)
            if sel == SHARED_SEL and len(digits) == 4 and 0 <= addr - SHM_MACADDR < 6:
                shm[addr] = int(digits, 16)
                if addr == SHM_MACADDR + 4 and len(shm) == 3:
                    add("station", "shm_macaddr", b"".join(shm[SHM_MACADDR + 2 * i].to_bytes(2, "little") for i in range(3)))
                    shm = {}
            continue
        r = _REG_WR.search(line)
        if not r:
            continue
        off = int(r.group(1), 16)
        if off == AMT_CTL:
            amt = []
        elif off == AMT_DATA and amt is not None and len(r.group(2)) == 4:
            amt.append(int(r.group(2), 16))
            if len(amt) == 3:
                add("other", "amt", b"".join(w.to_bytes(2, "little") for w in amt))
                amt = None
    return MacFinds(finds["station"], finds["ap"], finds["other"], dict(sources))


def merge_finds(finds):
    """Join the MacFinds of several files."""
    sources = collections.Counter()
    for f in finds:
        sources.update(f.sources)
    return MacFinds(
        [m for f in finds for m in f.station],
        [m for f in finds for m in f.ap],
        [m for f in finds for m in f.other],
        dict(sources),
    )


def _unique(macs):
    return list(dict.fromkeys(macs))


def resolve_macs(*, found, station_file, ap_file):
    """Return ([station], AP MACs, other MACs). A file must agree with the trace.

    station_file and ap_file are lists of MACs or None (no file)."""
    station = _unique(found.station)
    if len(station) > 1:
        raise MacConflict("station MAC candidates differ")
    if station_file is not None:
        if len(station_file) != 1 or (station and station != station_file):
            raise MacConflict("station MAC file differs from the trace")
        station = list(station_file)
    if not station:
        raise MacConflict("no station MAC")
    ap = _unique(found.ap)
    if ap_file is not None:
        if not set(ap) <= set(ap_file):
            raise MacConflict("AP MAC in the trace is not in the file")
        ap = _unique(ap_file)
    if not ap:
        raise MacConflict("no AP MAC")
    other = [m for m in _unique(found.other) if m not in station and m not in ap]
    return station, ap, other


def mac_summary(found):
    """One line with counts and source kinds, no values."""
    src = ", ".join(f"{k} {v}" for k, v in sorted(found.sources.items())) or "none"
    counts = ", ".join(f"{k} {len(_unique(getattr(found, k)))}" for k in ("station", "ap", "other"))
    return f"mac sources: {src}; {counts}"


def write_gzip(*, path, lines):
    """Same as gzip -9n: level 9, no name, mtime 0."""
    with open(path, "wb") as raw, gzip.GzipFile(filename="", mode="wb", compresslevel=9, fileobj=raw, mtime=0) as f:
        for line in lines:
            f.write(line.encode("utf-8") + b"\n")
