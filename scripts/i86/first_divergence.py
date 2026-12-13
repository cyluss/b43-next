"""#86: where the 18 radio registers first differ between two ops files.

For each register, walks the RAD reads and writes of both files in order and
reports the first access whose value differs: access index, op number and
kind on each side, the mask, and the last write before it on each side.
Never prints a value.
  first_divergence.py MAC_OPS FORK_OPS
"""

import re
import sys

REGS = [base + core for base in (0x01A, 0x024, 0x025, 0x033, 0x045, 0x049)
        for core in (0x000, 0x200, 0x400)]
LINE = re.compile(r"#(\d+)\s+\S+\s+RAD\.(RD|WR)\s+(?:addr|off)=0x([0-9a-fA-F]+)"
                  r"\s+val=0x([0-9a-fA-F]+)")


def accesses(path):
    """Map register -> list of (op, kind, value)."""
    out = {r: [] for r in REGS}
    with open(path) as f:
        for line in f:
            m = LINE.search(line)
            if not m:
                continue
            reg = int(m.group(3), 16)
            if reg in out:
                out[reg].append((int(m.group(1)), m.group(2), int(m.group(4), 16)))
    return out


def last_write(seq, idx):
    """Op number of the last write before access idx, or '-'."""
    for op, kind, _ in reversed(seq[:idx]):
        if kind == "WR":
            return str(op)
    return "-"


def main():
    a = accesses(sys.argv[1])
    b = accesses(sys.argv[2])
    print("reg\tidx\tmac_op\tmac_kind\tfork_op\tfork_kind\tmask\tmac_prev_wr\tfork_prev_wr\tmac_n\tfork_n")
    for reg in REGS:
        sa, sb = a[reg], b[reg]
        n = min(len(sa), len(sb))
        hit = None
        for i in range(n):
            if sa[i][2] != sb[i][2] or sa[i][1] != sb[i][1]:
                hit = i
                break
        if hit is None:
            print(f"0x{reg:03x}\tnone\t-\t-\t-\t-\t-\t-\t-\t{len(sa)}\t{len(sb)}")
            continue
        oa, ka, va = sa[hit]
        ob, kb, vb = sb[hit]
        print(f"0x{reg:03x}\t{hit}\t{oa}\t{ka}\t{ob}\t{kb}\t0x{va ^ vb:04x}\t"
              f"{last_write(sa, hit)}\t{last_write(sb, hit)}\t{len(sa)}\t{len(sb)}")


if __name__ == "__main__":
    main()
