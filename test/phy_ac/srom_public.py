"""Writes the public SROM words of the macOS attach trace as a 512-word image.

  python3 srom_public.py OPS OUT

The trace reads SROM words 256-511 through chipcommon 0x0a00-0x0bff
(CC.RD). Those words are public. Words 0-255 are not, and are written as
zero here. The unit suite (B43_SROM) takes a rev 12 image of 512 words with
the revision in the last word, so the public half alone does not load.
Nothing but counts is printed.
"""
import re
import sys

CC_RD = re.compile(r'\bCC\.RD\s+off=0x([0-9a-f]+)\s+val=0x([0-9a-f]+)')
FIRST, LAST, WORDS = 256, 511, 512


def public_words(lines):
    """{word: value} from the first read of each word 256-511."""
    words = {}
    for line in lines:
        m = CC_RD.search(line)
        if not m:
            continue
        w = (int(m[1], 16) - 0x800) >> 1
        if FIRST <= w <= LAST and w not in words:
            words[w] = int(m[2], 16)
    return words


def image(words):
    rows = []
    for i in range(0, WORDS, 8):
        row = '  '.join(f"0x{words.get(j, 0):04x}" for j in range(i, i + 8))
        rows.append(f"  srom[{i:03d}]:  {row}\n")
    return ''.join(rows)


def main():
    with open(sys.argv[1]) as f:
        words = public_words(f)
    with open(sys.argv[2], 'w') as f:
        f.write(image(words))
    print(f"srom: {len(words)} public words (256-511), words 0-255 zero")
    if len(words) != LAST - FIRST + 1:
        sys.exit(1)


if __name__ == '__main__':
    main()
