"""#98: make the release with SROM reads and srom.txt from decoded macOS ops.

Usage (on mbp, the raw capture stays there):
  redact_segment.py MAC_OPS --out-dir DIR [--spans A:B,C:D]

Release: the op spans of the job 14104 release (SPANS, from
scripts/i89/redact_release.sh, start op 10116). Lines outside them are
dropped, so the ARM firmware download stays removed.
srom.txt: from all SROM reads in the whole capture, MAC words 0.

Redaction:
- SROM reads are kept. Only the values of SROM words 0x48-0x4a (the card
  MAC, byte offset 0x90 in a rev 11 SROM: SSBN_SPROM11_IL0MAC in
  include/ssb-next/ssbn_regs.h, read in bcma-next/sprom.c) are set to 0.
- Any other value that holds a 16-bit part of the card MAC is set to 0.
- Rows at the key data ports (MMIO 0x7ca, SPR 0x1e5) are dropped.
- PCI config lines and BAR2 (region2) lines are dropped. BAR2 carries
  the ARM firmware download.
- write_runs() reports the longest run of writes to one address per
  space (counts only), so a firmware payload through a BAR0 data port
  can be seen before the release is published. PHY table data ports
  have long runs too, so this is a report, not a failure.

Writes release.ops and srom.txt to DIR, then checks both files and exits
1 on any leak. Prints counts only, never a value.
"""

import argparse
import importlib.util
import pathlib
import re
import sys

_SPEC = importlib.util.spec_from_file_location(
    "redact_trace",
    pathlib.Path(__file__).resolve().parent.parent / "i89" / "redact_trace.py",
)
rt = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(rt)

MAC_WORDS = rt._MAC_WORDS  # (0x48, 0x49, 0x4a)
KEY_PORTS = {0x7CA, 0x1E5}
_ADDR = re.compile(r"\b(?:addr|off)=0x([0-9a-fA-F]+)")
# Same spans as scripts/i89/redact_release.sh (job 14104 release).
SPANS = (
    (10116, 27879),
    (41397, 58125),
    (91486, 108281),
    (149185, 165977),
    (208386, 225165),
    (262586, 279366),
    (316787, 333583),
    (354139, 370941),
    (375173, 375563),
)


def _addr(line):
    m = _ADDR.search(line)
    return int(m.group(1), 16) if m else None


def _is_key_port(line):
    """Key data port row. PHY and radio registers with the same number are not."""
    return rt._kind(line) not in ("PHY", "RAD") and _addr(line) in KEY_PORTS


def parse_spans(text):
    """Parse 'A:B,C:D' into ((A, B), (C, D))."""
    return tuple(tuple(int(x) for x in s.split(":")) for s in text.split(","))


def srom_words(lines):
    """Return {word: value} from SROM reads. Raise if reads disagree."""
    words = {}
    for line in lines:
        if rt._kind(line) != "SROM":
            continue
        m = rt._WORD.search(line)
        value, _ = rt._value(line)
        if not m or value is None:
            continue
        w = int(m.group(1), 16)
        if words.setdefault(w, value) != value:
            raise ValueError(f"SROM word 0x{w:03x} read with two values")
    return words


def srom_text(words):
    """Upstream srom.txt format: '0xBBB: wwww x8', byte offset, MAC words 0."""
    if not words:
        raise ValueError("no SROM reads")
    count = max(words) + 1
    missing = [w for w in range(count) if w not in words]
    if missing:
        raise ValueError(f"SROM words not read: {len(missing)}")
    vals = [0 if w in MAC_WORDS else words[w] for w in range(count)]
    rows = []
    for i in range(0, count, 8):
        cells = " ".join(f"{v:04x}" for v in vals[i : i + 8])
        rows.append(f"0x{i * 2:03x}: {cells}")
    return "\n".join(rows) + "\n"


def redact(*, lines, spans=SPANS):
    """Return (kept and redacted lines, counts)."""
    mac = rt.mac_words(lines)
    out = []
    stats = {
        "srom_count": 0,
        "srom_mac_count": 0,
        "mac_value_count": 0,
        "key_port_count": 0,
        "dropped_count": 0,
    }
    for line in lines:
        op = rt._op(line)
        kind = rt._kind(line)
        in_span = any(a <= op <= b for a, b in spans)
        if not in_span or kind == "PCICFG" or "region2" in line:
            stats["dropped_count"] += 1
            continue
        value, width = rt._value(line)
        if kind == "SROM":
            stats["srom_count"] += 1
            m = rt._WORD.search(line)
            if m and int(m.group(1), 16) in MAC_WORDS and value is not None:
                line = rt._zero(line, width=width)
                stats["srom_mac_count"] += 1
        elif _is_key_port(line):
            stats["key_port_count"] += 1
            continue
        elif value and rt._halves(value) & mac:
            line = rt._zero(line, width=width)
            stats["mac_value_count"] += 1
        out.append(line)
    return out, stats


def write_runs(lines):
    """Return {space: longest run of consecutive writes to one address}."""
    best = {}
    run_key, run_len = None, 0
    for line in lines:
        if ".WR" not in line:
            run_key, run_len = None, 0
            continue
        key = (rt._kind(line), _addr(line))
        run_len = run_len + 1 if key == run_key else 1
        run_key = key
        best[key[0]] = max(best.get(key[0], 0), run_len)
    return best


def check(*, lines, mac, srom):
    """Return leak reasons for the release lines and the srom.txt text."""
    reasons = []
    for line in lines:
        kind = rt._kind(line)
        value, _ = rt._value(line)
        if "region2" in line:
            reasons.append("region2 line")
        elif kind == "PCICFG":
            reasons.append("PCICFG line")
        elif kind == "SROM":
            m = rt._WORD.search(line)
            if m and int(m.group(1), 16) in MAC_WORDS and value:
                reasons.append("SROM MAC word")
            elif value and value in mac:
                reasons.append("SROM value equal to a MAC word")
        elif _is_key_port(line):
            reasons.append("key port row")
        elif value and rt._halves(value) & mac:
            reasons.append("MAC value")
    for row in srom.splitlines():
        offset, _, cells = row.partition(": ")
        base = int(offset, 16) // 2
        for i, cell in enumerate(cells.split()):
            v = int(cell, 16)
            if base + i in MAC_WORDS and v:
                reasons.append("srom.txt MAC word")
            elif base + i not in MAC_WORDS and v and v in mac:
                reasons.append("srom.txt MAC value")
    return reasons


def main():
    p = argparse.ArgumentParser()
    p.add_argument("ops")
    p.add_argument("--out-dir", required=True)
    p.add_argument("--spans", type=parse_spans, default=SPANS)
    args = p.parse_args()
    with open(args.ops, encoding="utf-8") as f:
        lines = f.read().splitlines()
    mac = rt.mac_words(lines)
    if len(mac) != 3:
        print(f"MAC words found {len(mac)}, expected 3", file=sys.stderr)
        return 1
    srom = srom_text(srom_words(lines))  # whole capture, not only the spans
    out, stats = redact(lines=lines, spans=args.spans)
    out_dir = pathlib.Path(args.out_dir)
    (out_dir / "release.ops").write_text("\n".join(out) + "\n", encoding="utf-8")
    (out_dir / "srom.txt").write_text(srom, encoding="utf-8")
    reasons = check(lines=out, mac=mac, srom=srom)
    print(f"spans {args.spans[0][0]}-{args.spans[-1][1]}, kept {len(out)}, srom rows {len(srom.splitlines())}")
    print(", ".join(f"{k} {v}" for k, v in stats.items()))
    runs = write_runs(out)
    print("longest write run: " + ", ".join(f"{k} {v}" for k, v in sorted(runs.items())))
    print(f"check leaks {len(reasons)}")
    for reason in sorted(set(reasons)):
        print(f"  {reason} {reasons.count(reason)}")
    return 1 if reasons else 0


if __name__ == "__main__":
    sys.exit(main())
