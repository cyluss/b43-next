"""#96: what one fork arm changes against another, op by op.

  arm_pair_diff.py --base OPS --arm OPS --keys KEY [KEY ...]

KEY is "SPACE 0xADDR", for example "RAD 0x016e".
Both ops files are fork runs (decode/hw.ops). The full op sequences are
aligned on (kind, space, address) only, so a changed value does not break
the alignment. No register value is printed.

Output in $AJOB_OUT_DIR (else ./out):
  pair_regions.txt  every region where the arm inserts, deletes or replaces
                    ops against the base, with the addresses in it
  pair_keys.txt     per KEY: each access in the arm, its partner in the base,
                    "eq"/"diff" of the two values, and the nearest arm-only
                    region before it (by region number), or "-"
"""

import argparse
import difflib
import os
import re

LINE = re.compile(r"#(\d+)\s+\S+\s+(\w+)\.(\w+)\s+(?:addr|off)=0x([0-9a-fA-F]+)(?:\s+val=0x([0-9a-fA-F]+))?")
MAX_LISTED = 12


def scan(path):
    ops = []
    with open(path) as f:
        for line in f:
            m = LINE.search(line)
            if m:
                val = int(m.group(5), 16) if m.group(5) else None
                ops.append((int(m.group(1)), m.group(3), m.group(2), int(m.group(4), 16), val))
    return ops


def key_of(sp, a):
    return f"{sp} 0x{a:04x}"


def parse_key(text):
    sp, a = text.split()
    return key_of(sp, int(a, 16))


def shape(op):
    _, kind, sp, a, _ = op
    return (kind, sp, a)


def label(op):
    n, kind, sp, a, _ = op
    return f"#{n} {kind} {key_of(sp, a)}"


def regions(base, arm):
    sm = difflib.SequenceMatcher(None, [shape(o) for o in base], [shape(o) for o in arm], autojunk=False)
    pairs = {}
    found = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for d in range(i2 - i1):
                pairs[j1 + d] = i1 + d
        else:
            found.append((tag, i1, i2, j1, j2))
    return pairs, found


def region_lines(base, arm, found):
    out = [f"regions {len(found)} (base {len(base)} ops, arm {len(arm)} ops)"]
    for r, (tag, i1, i2, j1, j2) in enumerate(found):
        out.append(f"== region {r} {tag} base [{i1}:{i2}] arm [{j1}:{j2}]")
        for name, ops, lo, hi in (("base", base, i1, i2), ("arm", arm, j1, j2)):
            shown = [label(ops[p]) for p in range(lo, min(hi, lo + MAX_LISTED))]
            more = hi - lo - len(shown)
            tail = f" ... +{more}" if more > 0 else ""
            out.append(f"  {name}: {'; '.join(shown) if shown else '-'}{tail}")
    return out


def key_lines(*, key, base, arm, pairs, found):
    starts = [j1 for _, _, _, j1, _ in found]
    out = [f"== {key}", "arm_i arm_#N kind | base_#N | value | last_region_before"]
    for j, op in enumerate(arm):
        if key_of(op[2], op[3]) != key:
            continue
        i = pairs.get(j)
        if i is None:
            partner, val = "-", "arm-only"
        else:
            partner = f"#{base[i][0]}"
            val = "eq" if base[i][4] == op[4] else "diff"
        before = [r for r, s in enumerate(starts) if s <= j]
        last = f"region {before[-1]}" if before else "-"
        out.append(f"{j} #{op[0]} {op[1]} | {partner} | {val} | {last}")
    missing = sum(1 for o in base if key_of(o[2], o[3]) == key) - sum(
        1 for j, o in enumerate(arm) if key_of(o[2], o[3]) == key and j in pairs)
    out.append(f"base-only accesses: {missing}")
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--base", required=True)
    p.add_argument("--arm", required=True)
    p.add_argument("--keys", nargs="+", required=True)
    args = p.parse_args()
    base, arm = scan(args.base), scan(args.arm)
    pairs, found = regions(base, arm)
    out_dir = os.environ.get("AJOB_OUT_DIR") or "out"
    os.makedirs(out_dir, exist_ok=True)
    rpath = os.path.join(out_dir, "pair_regions.txt")
    with open(rpath, "w") as f:
        f.write("\n".join(region_lines(base, arm, found)) + "\n")
    lines = []
    for text in args.keys:
        lines += key_lines(key=parse_key(text), base=base, arm=arm, pairs=pairs, found=found)
    kpath = os.path.join(out_dir, "pair_keys.txt")
    with open(kpath, "w") as f:
        f.write("\n".join(lines) + "\n")
    print(f"wrote {rpath} ({len(found)} regions) and {kpath}")


if __name__ == "__main__":
    main()
