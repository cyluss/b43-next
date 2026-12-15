"""#96 grid 4: arrival counts of arms 96O and 96P.

  arrival4.py OPS [OPS ...]

96O: RAD 0x033/0x233/0x433 writes, and how many carry field [15:12]
set-clr-set-clr. 96P: PHY 0x0001 and 0x019e writes after the first
RAD 0x033 read (96M pulses come before it, 96P pulses after it).
Only counts are printed, no value.
"""

import re
import sys

LINE = re.compile(r"#(\d+)\s+\S+\s+(\w+)\.(RD|WR)\s+(?:addr|off)=0x([0-9a-fA-F]+)\s+val=0x([0-9a-fA-F]+)")
R33 = {0x033, 0x233, 0x433}
FIELD_MASK = 0xF000
FIELD_96O = 0xA000


def main():
    for path in sys.argv[1:]:
        r33_writes = 0
        r33_field = 0
        after = {0x001: 0, 0x19E: 0}
        total = {0x001: 0, 0x19E: 0}
        seen_033 = False
        with open(path) as f:
            for line in f:
                m = LINE.search(line)
                if not m:
                    continue
                sp, kind = m.group(2), m.group(3)
                addr, val = int(m.group(4), 16), int(m.group(5), 16)
                if sp == "RAD" and addr in R33:
                    if kind == "RD" and addr == 0x033:
                        seen_033 = True
                    if kind == "WR":
                        r33_writes += 1
                        if val & FIELD_MASK == FIELD_96O:
                            r33_field += 1
                if sp == "PHY" and kind == "WR" and addr in total:
                    total[addr] += 1
                    if seen_033:
                        after[addr] += 1
        print(f"== {path}")
        print(f"96O RAD 0x?33 writes {r33_writes}\twith 96O field {r33_field}")
        for a in (0x001, 0x19E):
            print(f"96P PHY 0x{a:04x}\twrites {total[a]}\tafter first 0x033 read {after[a]}")


if __name__ == "__main__":
    main()
