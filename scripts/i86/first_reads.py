"""#86: first read of 18 radio registers in several ops files.

Prints only "same" or the XOR mask of each pair, never a value.
  first_reads.py NAME=OPS [NAME=OPS ...]
"""

import itertools
import re
import sys

REGS = [base + core for base in (0x01A, 0x024, 0x025, 0x033, 0x045, 0x049)
        for core in (0x000, 0x200, 0x400)]
LINE = re.compile(r" RAD\.RD (?:addr|off)=0x([0-9a-fA-F]+) val=0x([0-9a-fA-F]+)")


def first_reads(path):
    """Map register -> value of its first RAD read in the ops file."""
    out = {}
    with open(path) as f:
        for line in f:
            m = LINE.search(line)
            if not m:
                continue
            reg = int(m.group(1), 16)
            if reg in REGS and reg not in out:
                out[reg] = int(m.group(2), 16)
                if len(out) == len(REGS):
                    break
    return out


def compare(a, b):
    """Return 'same', 'missing' or 'differs 0xMASK' for two values."""
    if a is None or b is None:
        return "missing"
    x = a ^ b
    return "same" if x == 0 else f"differs 0x{x:04x}"


def main():
    names, tables = [], []
    for arg in sys.argv[1:]:
        name, path = arg.split("=", 1)
        names.append(name)
        tables.append(first_reads(path))
    pairs = list(itertools.combinations(range(len(names)), 2))
    print("reg\t" + "\t".join(f"{names[i]}-{names[j]}" for i, j in pairs))
    for reg in REGS:
        cells = [compare(tables[i].get(reg), tables[j].get(reg)) for i, j in pairs]
        print(f"0x{reg:03x}\t" + "\t".join(cells))


if __name__ == "__main__":
    main()
