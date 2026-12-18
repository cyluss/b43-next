"""Gives an arm's module arguments from the make_*_arg.py tools (#157).

  python3 load_arm_args.py --mode words --makers tpc80,clip [--board DIR]
  python3 load_arm_args.py --mode check --makers tpc80,clip --params-dir DIR
  python3 load_arm_args.py --mode chip --makers tpc80,clip --dfs-dir DIR

A maker name NAME runs test/phy_ac/make_NAME_arg.py on the public captures.
--mode words prints the name=value words on one line, for the module load
line only. The caller must not log or store this line.
--mode check runs the makers again, reads DIR/<name> for each argument and
prints "arm_arg <name>: pass" or "arm_arg <name>: fail". It never prints a
value. Exit 1 when one parameter fails or a maker fails.
--mode chip (#189) reads the registers of all arms on the chip, through
the debugfs files in DIR (/sys/kernel/debug/b43_next/phyN), and counts the
fields that equal the capture. An arm in --makers needs all fields. Another
arm must not have all fields. It prints counts and pass or fail, no value.
Arm lpf49 (#143) is different when it is off: if the chip already has the
capture value, its line is a note and the check of the other arms can pass.
This is the expected case when arm afe728 is on and the radio follows it.
Arms ana (#175), regrst (#176), chset1, chset2, chset4 (#177) and r3c (#178)
get the same note: the chip can have the words at reset.
The three #177 arms are the groups of one module argument. One run of
make_chset_arg.py gives the argument for all of them that are named.
--mode chip also prints "chip_clear <name>: pass" for PHY 0x0460 and 0x0410
when no bit of the register is set, or "fail" when a bit is set (#146). These
lines do not depend on the arms and do not change the exit code.
It also prints "chip_word <name>: equal" or "different" for PHY 0x0026 (#207)
and 0x0020 (#209), against the word that the driver writes when their module
argument is on. These lines do not change the exit code.
The access is indirect as in the driver, so read when the link is idle.
"""
import argparse
import pathlib
import subprocess
import sys

import make_ana_arg
import make_chset_arg
import make_r176_arg
import make_r3c_arg
import make_regrst_arg

HERE = pathlib.Path(__file__).resolve().parent
BOARD_DEFAULT = '/home/kang/repos/b43-next-traces/bcm43602-rev1/macbook-pro-2015'
# The group bits of the #177 arm.
CHSET = {'chset1': 1, 'chset2': 2, 'chset4': 4}
MAKERS = ('tpc80', 'r08ec', 'r33', 'clip', 'lpf49', 'afe728', 'ana', 'regrst', 'r176', *CHSET, 'r3c')
# These can have the capture value without their arm (#143, #175-#178), so that is no failure.
OFF_MAY_EQUAL = ('lpf49', 'ana', 'regrst', *CHSET, 'r3c')
# These have an array argument.
ARRAYS = ('ana', 'regrst', 'r176', *CHSET)
# Registers of which no bit is expected to be set on the chip (#146, #147).
CLEAR_REGISTERS = (('phy_0460', 'PHY', 0x0460), ('phy_0410', 'PHY', 0x0410))
# (name, kind, address, word that phy_ac.c writes with the #166 and #167 arms).
WORD_REGISTERS = (('phy_0026', 'PHY', 0x0026, 0x0092), ('phy_0020', 'PHY', 0x0020, 0x0012))
# MMIO (address, data) register pairs of b43.h.
ACCESS = {'PHY': (0x3fc, 0x3fe), 'RAD': (0x3d8, 0x3da)}


def maker_path(name):
    if name not in MAKERS:
        raise ValueError(f'unknown maker {name!r}, use one of {", ".join(MAKERS)}')
    return HERE / f'make_{"chset" if name in CHSET else name}_arg.py'


def maker_names(text):
    return [m for m in (text or '').split(',') if m]


def maker_words(makers, *, board=BOARD_DEFAULT, run=subprocess.run):
    """The name=value word of each maker. The CHSET names all get the word with their groups together.
    Raises RuntimeError on a maker failure."""
    words, chset = [], None
    groups = ['--groups', str(sum(bit for name, bit in CHSET.items() if name in makers))]
    for name in makers:
        if name in CHSET and chset:
            words.append(chset)
            continue
        r = run([sys.executable, str(maker_path(name)), str(board), *(groups if name in CHSET else [])],
                capture_output=True, text=True, check=False)
        got = r.stdout.split()
        if r.returncode != 0 or len(got) != 1 or '=' not in got[0]:
            raise RuntimeError(f'maker {name} failed (exit {r.returncode})')
        words.append(got[0])
        chset = got[0] if name in CHSET else chset
    return words


def load_words(base, *, makers, board=BOARD_DEFAULT, run=subprocess.run):
    """The module load words of one arm: base, then the makers' words."""
    return list(base) + list(dict.fromkeys(maker_words(makers, board=board, run=run)))


def numbers(text):
    """The numbers of a scalar or comma-separated array argument."""
    return [int(v, 0) for v in text.split(',')]


def same_value(want, have):
    try:
        return numbers(want) == numbers(have)
    except ValueError:
        return want == have


def check_words(words, *, params_dir):
    """[(name, ok)] for each name=value word, read back from params_dir."""
    out = []
    for word in words:
        name, want = word.split('=', 1)
        p = pathlib.Path(params_dir) / name
        try:
            have = p.read_text().strip()
        except OSError:
            out.append((name, False))
            continue
        out.append((name, same_value(want, have)))
    return out


def chip_fields(arm, word):
    """[(kind, address, mask, wanted bits)] of one arm; word is its module argument (a list for ARRAYS)."""
    if arm == 'tpc80':
        return [('PHY', 0x0070, 0x0400, 0), ('PHY', 0x0071, 0x00ff, word & 0xff),
                ('PHY', 0x1641, 0x00ff, word >> 8 & 0xff)]
    if arm == 'r08ec':
        return [('RAD', 0x08ec, 0x0070, (word & 7) << 4), ('RAD', 0x08ec, 0x0001, 0)]
    if arm == 'r33':
        return [('RAD', addr, 0xf1f1, word & 0xf1f1) for addr in (0x0033, 0x0233, 0x0433)]
    if arm == 'clip':
        return [('PHY', addr, 0x0018, word & 0x0018) for addr in (0x02f3, 0x02f7)]
    if arm == 'lpf49':
        return [('RAD', addr, 0xffff, word & 0xffff) for addr in (0x0049, 0x0249, 0x0449)]
    if arm == 'afe728':
        return [('PHY', addr, 0x3800, word & 0x3800) for addr in (0x0728, 0x0928, 0x0b28)]
    if arm == 'ana':  # dict() keeps the last word of a register
        return [('PHY', addr, 0xffff, want) for addr, want in dict(zip(make_ana_arg.WRITES, word)).items()]
    r176_bits = (make_r176_arg.BAND_BIT, make_r176_arg.WIDTH_BIT)
    if arm == 'regrst':  # the two bits of 0x0176 belong to r176
        masks = {0x0176: 0xffff & ~sum(r176_bits)}
        return [('PHY', addr, masks.get(addr, 0xffff), want & masks.get(addr, 0xffff))
                for addr, want in zip(make_regrst_arg.REGS, word)]
    if arm == 'r176':  # the state on 5 GHz at 80 MHz
        return [('PHY', 0x0176, bit, word[1] & bit) for bit in r176_bits]
    if arm == 'r3c':  # the argument only enables the arm
        return [('RAD', addr, make_r3c_arg.BIT, make_r3c_arg.BIT) for addr in make_r3c_arg.RADIO_ADDRS]
    if arm in CHSET:  # the state on 5 GHz at 80 MHz
        want = dict(zip(make_chset_arg.WORDS, word[1:]))
        band = make_chset_arg.BAND_MASK
        return {'chset1': [('PHY', 0x1749, 0xffff, want['1749_ON'])],
                'chset2': [('PHY', 0x0363, band, want['0363_5G'] & band), ('PHY', 0x16db, 0xffff, want['16DB'])],
                'chset4': [('PHY', 0x0d32, 0xffff, want['0D32_80'])]}[arm]
    raise ValueError(f'unknown arm {arm!r}')


def chip_lines(words, *, on, read):
    """(lines, ok) for {arm: word}; read(kind, address) gives a register of the chip."""
    lines, ok = [], True
    for arm, word in words.items():
        fields = chip_fields(arm, word)
        equal = sum(read(kind, addr) & mask == want for kind, addr, mask, want in fields)
        result = 'pass' if (equal == len(fields)) == (arm in on) else 'fail'
        if result == 'fail' and arm not in on and arm in OFF_MAY_EQUAL:
            result = 'note (arm off has the capture value)'
        ok = ok and result != 'fail'
        lines.append(f'arm_chip {arm} {"on" if arm in on else "off"} equal={equal} of {len(fields)}: {result}')
    return lines, ok


def clear_lines(*, read):
    """One line per CLEAR_REGISTERS entry. This is a finding about the register, not about an arm."""
    lines = []
    for name, kind, addr in CLEAR_REGISTERS:
        try:
            result = 'fail' if read(kind, addr) & 0xffff else 'pass'
        except (OSError, ValueError):
            result = 'note (no read)'
        lines.append(f'chip_clear {name}: {result}')
    return lines


def word_lines(*, read):
    """One line per WORD_REGISTERS entry: does the chip have the word of the arm, on or off."""
    lines = []
    for name, kind, addr, word in WORD_REGISTERS:
        try:
            result = 'equal' if read(kind, addr) & 0xffff == word else 'different'
        except (OSError, ValueError):
            result = 'note (no read)'
        lines.append(f'chip_word {name}: {result}')
    return lines


def chip_reader(dfs_dir):
    """read(kind, address) through the mmio16write and mmio16read files of the driver."""
    dfs = pathlib.Path(dfs_dir)

    def read(kind, addr):
        control, data = ACCESS[kind]
        (dfs / 'mmio16write').write_text(f'{control:#x} 0x0 {addr:#06x}\n')
        (dfs / 'mmio16read').write_text(f'{data:#x}\n')
        return int((dfs / 'mmio16read').read_text(), 0)
    return read


def chip_main(makers, *, board, dfs_dir, run):
    """Prints the clear check and the chip check of all arms. The exit code is of the arms only:
    probe-step3.sh makes the run invalid when it is not 0."""
    if not (pathlib.Path(dfs_dir) / 'mmio16write').exists():
        print('no debugfs files (build with B43_NEXT_DEBUG=y)', file=sys.stderr)
        return 1
    read = chip_reader(dfs_dir)
    print('\n'.join(clear_lines(read=read) + word_lines(read=read)))
    for name in makers:
        maker_path(name)
    got = maker_words(MAKERS, board=board, run=run)
    args = {name: numbers(w.split('=', 1)[1]) for name, w in zip(MAKERS, got)}
    words = {name: v if name in ARRAYS else v[0] for name, v in args.items()}
    lines, ok = chip_lines(words, on=makers, read=read)
    print('\n'.join(lines))
    return 0 if ok else 1


def main(argv=None, *, run=subprocess.run):
    ap = argparse.ArgumentParser(description=__doc__.split('\n', maxsplit=1)[0])
    ap.add_argument('--mode', choices=('words', 'check', 'chip'), required=True)
    ap.add_argument('--makers', required=True)
    ap.add_argument('--board', default=BOARD_DEFAULT)
    ap.add_argument('--params-dir', default='/sys/module/b43_next/parameters')
    ap.add_argument('--dfs-dir', default='')
    a = ap.parse_args(argv)
    try:
        if a.mode == 'chip':
            return chip_main(maker_names(a.makers), board=a.board, dfs_dir=a.dfs_dir, run=run)
        words = load_words([], makers=maker_names(a.makers), board=a.board, run=run)
    except (RuntimeError, ValueError) as e:
        print(e, file=sys.stderr)
        return 1
    if a.mode == 'words':
        print(' '.join(words))
        return 0
    rc = 0
    for name, ok in check_words(words, params_dir=a.params_dir):
        print(f'arm_arg {name}: {"pass" if ok else "fail"}')
        rc = rc or (0 if ok else 1)
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
