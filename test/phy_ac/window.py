"""Window markers of the macOS attach capture, from mmio2ops ops.

  python3 window.py OPS first|last|classes

last:  the op before the first MAC enable (MAC.MCTRL with bit 0 set).
first: the first PHY or radio op after the last core reset release before
       that MAC enable.
classes: op class counts, to see how the decoder names the ops. No values
       are printed: the capture holds address rows.
"""
import collections
import re
import sys

OP = re.compile(r'#(\d+)\s+\S+ (\S+)(?: (?:addr|off)=0x([0-9a-f]+))?(?: val=0x([0-9a-f]+))?')


def ops(path):
    for line in open(path):
        m = OP.search(line)
        if m:
            yield int(m[1]), m[2], int(m[3] or '0', 16), int(m[4] or '0', 16), line


def main():
    path, what = sys.argv[1], sys.argv[2]
    if what == 'classes':
        c = collections.Counter(o[1] for o in ops(path))
        for k, v in c.most_common():
            print(v, k)
        return
    all_ops = list(ops(path))
    mac_on = next(i for i, o in enumerate(all_ops)
                  if o[1] == 'MAC.MCTRL' and o[3] & 1)
    if what == 'last':
        print(all_ops[mac_on - 1][0])
        return
    if what == 'lastphy':
        print(next(o[0] for o in reversed(all_ops) if o[1][:4] in ('PHY.', 'RAD.')))
        return
    resets = [i for i, o in enumerate(all_ops[:mac_on])
              if o[1] == 'WRAP.WR' and o[2] == 0x800 and not (o[3] & 1)]
    # The macOS driver runs the whole PHY init right after the first release,
    # then resets the core again (short phases) before the first MAC enable.
    start = resets[0] if resets else 0
    i = next(k for k in range(start, mac_on)
             if all_ops[k][1][:4] in ('PHY.', 'RAD.'))
    print(all_ops[i][0])


main()
