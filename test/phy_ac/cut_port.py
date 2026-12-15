"""Cuts our ac_trace output before its first MAC enable.

  python3 cut_port.py IN OUT

The capture window ends before the macOS driver's first MAC enable, so our
side ends at the same point: the first MAC.MCTRL write with bit 0 set. Lines
after it (bring-up after enable, the timeline) are dropped. Prints the kept
and dropped line counts. With no MAC enable, everything is kept.
"""
import re
import sys

EN = re.compile(r'\bMAC\.MCTRL\b.*\bval=0x([0-9a-f]+)')


def main():
    src, dst = sys.argv[1], sys.argv[2]
    lines = open(src).readlines()
    cut = len(lines)
    for i, line in enumerate(lines):
        m = EN.search(line)
        if m and int(m[1], 16) & 1:
            cut = i
            break
    with open(dst, 'w') as f:
        f.writelines(lines[:cut])
    mark = 'first MAC enable' if cut < len(lines) else 'no MAC enable found'
    print(f"port trace: kept {cut}, dropped {len(lines) - cut} ({mark})")


main()
