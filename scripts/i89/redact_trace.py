"""#89: redact decoded macOS ops for an upstream release.

Usage (on mbp, the raw capture stays there):
  redact_trace.py MAC_OPS --spans A:B,C:D --out FILE

Keeps the lines of the given op spans, drops PCICFG lines, sets every SROM
value to 0 and every value that holds a part of the card MAC (SROM words
72-74) to 0. Then runs the check and exits 1 if anything leaks. Prints only
counts, never a value.
"""

import argparse
import re
import sys

_VAL = re.compile(r"val=0x([0-9a-fA-F]+)$")
_WORD = re.compile(r"word=0x([0-9a-fA-F]+)")
_MAC_WORDS = (0x48, 0x49, 0x4A)


def _kind(line):
    parts = line.split()
    return parts[3].split(".")[0] if len(parts) > 3 else ""


def _op(line):
    parts = line.split()
    return int(parts[1].lstrip("#")) if len(parts) > 1 and parts[1].startswith("#") else -1


def _value(line):
    m = _VAL.search(line)
    return (int(m.group(1), 16), len(m.group(1))) if m else (None, 0)


def _halves(value):
    return {value & 0xFFFF, (value >> 16) & 0xFFFF}


def mac_words(lines):
    """Return the three 16-bit MAC words read from SROM words 72-74."""
    words = set()
    for line in lines:
        if _kind(line) != "SROM":
            continue
        m = _WORD.search(line)
        value, _ = _value(line)
        if m and value is not None and int(m.group(1), 16) in _MAC_WORDS:
            words.add(value)
    return words


def _zero(line, *, width):
    return _VAL.sub("val=0x" + "0" * width, line)


def redact(*, lines, spans):
    """Return (kept and redacted lines, counts)."""
    mac = mac_words(lines)
    out = []
    stats = {"srom_count": 0, "mac_value_count": 0, "dropped_count": 0}
    for line in lines:
        op = _op(line)
        if _kind(line) == "PCICFG" or not any(a <= op <= b for a, b in spans):
            stats["dropped_count"] += 1
            continue
        value, width = _value(line)
        if _kind(line) == "SROM" and value is not None:
            line = _zero(line, width=width)
            stats["srom_count"] += 1
        elif value is not None and value and _halves(value) & mac:
            line = _zero(line, width=width)
            stats["mac_value_count"] += 1
        out.append(line)
    return out, stats


def check(*, lines, mac):
    """Return a list of leak reasons (empty when the copy is clean)."""
    reasons = []
    for line in lines:
        kind = _kind(line)
        value, _ = _value(line)
        if "region2" in line:
            reasons.append("region2 line")
        elif kind == "PCICFG":
            reasons.append("PCICFG line")
        elif kind == "SROM" and value:
            reasons.append("SROM value")
        elif value and _halves(value) & mac:
            reasons.append("MAC value")
    return reasons


def main():
    p = argparse.ArgumentParser()
    p.add_argument("ops")
    p.add_argument("--spans", required=True)
    p.add_argument("--out", required=True)
    args = p.parse_args()
    spans = [tuple(int(x) for x in s.split(":")) for s in args.spans.split(",")]
    with open(args.ops, encoding="utf-8") as f:
        lines = f.read().splitlines()
    mac = mac_words(lines)
    if len(mac) != 3:
        print(f"MAC words found {len(mac)}, expected 3", file=sys.stderr)
        return 1
    out, stats = redact(lines=lines, spans=spans)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    reasons = check(lines=out, mac=mac)
    print(f"kept {len(out)}, " + ", ".join(f"{k} {v}" for k, v in stats.items()))
    print(f"check leaks {len(reasons)}")
    return 1 if reasons else 0


if __name__ == "__main__":
    sys.exit(main())
