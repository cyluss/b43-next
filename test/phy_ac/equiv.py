"""Equivalence of our PHY/radio state against the macOS init phases.

  python3 equiv.py VENDOR_OPS PORT_TRACE START:END [START:END ...]
                   [--wl WL_OPS ...] [--out DIR]

The ranges are the repeated init phases of the vendor capture (phases.py).
Each source is replayed into a register model:

- PHY.WR and RAD.WR set all 16 bits. PHY.MOD, PHY.OR, PHY.AND and RAD.MOD
  set only the bits they write. The model keeps a mask of the written bits.
- READS_BACK_CLEAR has the bits that the chip reads back clear. The model
  clears them after each write, in every source. They count as written.
- PHY 0x000d-0x0011 are the PHY table access port (table id, offset, data
  words). They are not state. Table writes are kept per cell (table id,
  offset), with the cell rule of test/unit/wrap.c.
- A core reset (wrapper reset control 0x0800 with bit 0 set) starts a new
  reset epoch. The state of a phase is the state of its last epoch.

Registers that every phase writes with the same last value are invariant.
Ours, on each invariant register: equal (all bits written and equal),
equal-written-bits (only some bits written, and those are equal),
different, or missing. Invariant table cells: equal, different, missing.

Read-after-write in the vendor capture, per invariant register: confirmed
(every read in the epoch of the last write gives the written value),
mismatch (some read differs) or never-read.

--wl adds wl captures of the same PHY. For each invariant register the wl
value is M==W (all captures write one value, equal to macOS), M!=W (one
value, not macOS), W-varies (the captures differ or some do not write it)
or W-none.

stdout has class counts only. --out DIR writes DIR/triage.tsv with one row
per invariant register.
"""
import argparse
import collections
import gzip
import os
import re

OP = re.compile(r'(?:#(\d+)\s+)?cpu\d+\s+(\S+)\s*(?:(?:addr|off)=0x([0-9a-f]+))?'
                r'\s*(?:val=0x([0-9a-f]+))?(?:\s+mask=0x([0-9a-f]+))?')

TBL_ID, TBL_OFF, TBL_LO, TBL_HI, TBL_2 = 0x0d, 0x0e, 0x0f, 0x10, 0x11
TABLE_PORT = {('PHY', a) for a in (TBL_ID, TBL_OFF, TBL_LO, TBL_HI, TBL_2)}
RESETCTRL = 0x0800
FULL = 0xffff
# Bits that read back clear on the BCM43602 (#146). A trace has only the mask
# operation of a masked write, so without this table the bits stay set.
# Add a register only with chip reads as evidence. Our chip reads are from
# channel 1 at 20 MHz. For our driver at 80 MHz the table is an inference.
READS_BACK_CLEAR = {
    # macOS: clear in 1139 of 1139 reads. Ours: clear after each START and STOP, 187 captures.
    ('PHY', 0x0460): 0x0003,
    # Ours: clear at the first read after the write in 193 of 193 inits. macOS never reads it.
    ('PHY', 0x0410): 0x0077,
}


class State:
    """Registers {(kind, addr): (value, written-bits mask)} and table cells."""

    def __init__(self):
        self.reg = {}
        self.tbl = {}
        self.rd = {}


class Model(State):
    """Whole-range state, plus one State per reset epoch in self.epochs."""

    def __init__(self, mods=True):
        super().__init__()
        self.mods = mods
        self.epoch = 0
        self.epochs = [State()]
        self.wep = {}
        # per register: same-epoch equal, same-epoch different,
        # later-epoch equal, later-epoch different
        self.raw = collections.defaultdict(lambda: [0, 0, 0, 0])
        self.tid = self.next = self.hi = self.cell = None

    def _set_reg(self, k, v):
        v = (v[0] & ~READS_BACK_CLEAR.get(k, 0), v[1])
        self.reg[k] = v
        self.epochs[-1].reg[k] = v
        self.wep[k] = self.epoch

    def _set_cell(self, c, v):
        self.tbl[c] = v
        self.epochs[-1].tbl[c] = v

    def op(self, cls, addr, val, mask):
        if cls == 'WRAP.WR':
            if addr == RESETCTRL and val is not None and val & 1:
                self.epoch += 1
                self.epochs.append(State())
            return
        kind, _, op = cls.partition('.')
        if kind not in ('PHY', 'RAD') or val is None:
            return
        if kind == 'PHY' and op in ('WRW', 'RDW'):
            if op == 'WRW' and self.cell is not None:
                self._set_cell(self.cell, self.tbl[self.cell] + (val,))
            return
        if addr is None:
            return
        if (kind, addr) in TABLE_PORT:
            self._table_port(op, addr, val)
            return
        k = (kind, addr)
        if op == 'RD':
            self.epochs[-1].rd[k] = val
        if op == 'WR':
            self._set_reg(k, (val, FULL))
        elif op in ('MOD', 'OR', 'AND'):
            if not self.mods:
                return
            v, kn = self.reg.get(k, (0, 0))
            if op == 'MOD':
                m = FULL if mask is None else mask
                self._set_reg(k, ((v & ~m) | (val & m), kn | m))
            elif op == 'OR':
                self._set_reg(k, (v | val, kn | val))
            else:
                self._set_reg(k, (v & val, kn | (~val & FULL)))
        elif op == 'RD' and k in self.reg and self.reg[k][1] == FULL:
            same = self.wep[k] == self.epoch
            ok = self.reg[k][0] == val
            self.raw[k][(0 if same else 2) + (0 if ok else 1)] += 1

    def _table_port(self, op, addr, val):
        """Cell rule of test/unit/wrap.c: a cell begins at a DATA_LO or
        DATA_2 write; DATA_HI and the wide writes are further words."""
        if op == 'WR':
            if addr == TBL_ID:
                self.tid, self.next, self.cell = val, None, None
            elif addr == TBL_OFF:
                self.next, self.hi, self.cell = val, None, None
            elif addr == TBL_HI:
                self.hi = val
            elif self.tid is not None and self.next is not None:
                c = (self.tid, self.next)
                if addr == TBL_LO:
                    self._set_cell(c, (val,) if self.hi is None else (self.hi, val))
                    self.cell = None
                else:
                    self._set_cell(c, (val,))
                    self.cell = c
                self.hi = None
                self.next += 1
        elif op == 'RD' and addr in (TBL_LO, TBL_2) and self.next is not None:
            self.next += 1
            self.cell = None


def _lines(src):
    if not isinstance(src, str):
        yield from src
        return
    with (gzip.open(src, 'rt') if src.endswith('.gz') else open(src)) as f:
        yield from f


def replay(src, ranges=None, mods=True):
    """Replays a file path or a list of lines. With ranges (vendor op
    numbers, inclusive), returns one model per range."""
    ms = [Model(mods) for _ in (ranges or [None])]
    for line in _lines(src):
        m = OP.search(line)
        if not m or m[2][:4] not in ('PHY.', 'RAD.', 'WRAP'):
            continue
        a = int(m[3], 16) if m[3] else None
        v = int(m[4], 16) if m[4] else None
        mk = int(m[5], 16) if m[5] else None
        if ranges is None:
            ms[0].op(m[2], a, v, mk)
            continue
        n = int(m[1])
        for i, (s, e) in enumerate(ranges):
            if s <= n <= e:
                ms[i].op(m[2], a, v, mk)
    return ms if ranges else ms[0]


def classify(ours, ref):
    """ours: (value, written-bits mask) or None; ref: the macOS value."""
    if ours is None:
        return 'missing'
    v, kn = ours
    if (v ^ ref) & kn:
        return 'different'
    return 'equal' if kn == FULL else 'equal-written-bits'


def raw_class(m, k):
    r = m.raw.get(k)
    if not r or not (r[0] or r[1]):
        return 'never-read'
    return 'mismatch' if r[1] else 'confirmed'


def full(state):
    return {k: v for k, (v, kn) in state.reg.items() if kn == FULL}


def wl_class(k, ref, group):
    vals = [g[k] for g in group if k in g]
    if not vals:
        return 'W-none'
    if len(vals) == len(group) and len(set(vals)) == 1:
        return 'M==W' if vals[0] == ref else 'M!=W'
    return 'W-varies'


REG_CLASSES = ('equal', 'equal-written-bits', 'different', 'missing')
CELL_CLASSES = ('equal', 'different', 'missing')
RAW_CLASSES = ('confirmed', 'mismatch', 'never-read')
WL_CLASSES = ('M==W', 'M!=W', 'W-varies', 'W-none')


def analyse(vendor_ops, port_trace, ranges, wl=()):
    phases = replay(vendor_ops, ranges)
    whole = replay(vendor_ops)
    # a chip run resets the core again at interface down: take the epoch
    # with the most written registers (the only one in a unit trace).
    port = max(replay(port_trace).epochs, key=lambda e: len(e.reg))
    port_wr = max(replay(port_trace, mods=False).epochs, key=lambda e: len(e.reg))
    last = [p.epochs[-1] for p in phases]
    regs = [full(s) for s in last]
    every = set(regs[0]).intersection(*regs[1:])
    inv = {k: regs[0][k] for k in every if len({r[k] for r in regs}) == 1}
    tb = [s.tbl for s in last]
    tevery = set(tb[0]).intersection(*tb[1:])
    tinv = {c: tb[0][c] for c in tevery if len({t[c] for t in tb}) == 1}
    wls = [full(replay(w).epochs[-1]) for w in wl]

    rows = []
    for k in sorted(inv):
        p = port.reg.get(k)
        rows.append({
            'reg': k, 'macos': inv[k], 'port': p,
            'port_class': classify(p, inv[k]),
            'port_wr_class': classify(port_wr.reg.get(k), inv[k]),
            'raw': raw_class(whole, k),
            'wl': wl_class(k, inv[k], wls) if wls else '',
        })
    cells = collections.Counter(
        'missing' if c not in port.tbl else ('equal' if port.tbl[c] == v else 'different')
        for c, v in tinv.items())
    return {
        'phases': len(ranges), 'resets': sum(p.epoch for p in phases),
        'every': len(every), 'some': len(set().union(*regs) - every),
        'cells_every': len(tevery), 'tinv': len(tinv), 'cells': cells,
        'mod_only': sum(1 for k in inv if k in port.reg and k not in port_wr.reg),
        'rows': rows, 'wl': len(wls),
    }


READ_CLASSES = ('equal', 'different', 'missing')


def read_compare(vendor_ops, hw_trace, ranges):
    """#79: the last read of each register in the last reset epoch.
    Registers that every macOS phase reads with the same last value are
    invariant. Our chip read on each: equal, different or missing."""
    last = [p.epochs[-1].rd for p in replay(vendor_ops, ranges)]
    every = set(last[0]).intersection(*last[1:])
    inv = {k: last[0][k] for k in every if len({r[k] for r in last}) == 1}
    # Our run resets the core again when the interface goes down, so its
    # last epoch is empty: take the epoch with the most reads.
    hw = max(replay(hw_trace).epochs, key=lambda e: len(e.rd)).rd
    rows = []
    for k in sorted(inv):
        h = hw.get(k)
        cls = 'missing' if h is None else ('equal' if h == inv[k] else 'different')
        rows.append({'reg': k, 'macos': inv[k], 'hw': h, 'class': cls})
    c = collections.Counter(r['class'] for r in rows)
    return {'invariant': len(inv), 'rows': rows,
            'classes': {n: c[n] for n in READ_CLASSES}}


def counts(rows, field, names):
    c = collections.Counter(r[field] for r in rows)
    return ', '.join(f"{n} {c[n]}" for n in names)


def write_tsv(path, rows):
    with open(path, 'w') as f:
        f.write('register\tmacos\tport\tport_written_bits\tport_class\tread_after_write\twl\n')
        for r in rows:
            k, p = r['reg'], r['port']
            pv, pk = (f"0x{p[0]:04x}", f"0x{p[1]:04x}") if p else ('-', '-')
            f.write(f"{k[0]} 0x{k[1]:04x}\t0x{r['macos']:04x}\t{pv}\t{pk}\t"
                    f"{r['port_class']}\t{r['raw']}\t{r['wl'] or '-'}\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('vendor_ops')
    ap.add_argument('port_trace')
    ap.add_argument('ranges', nargs='+', metavar='START:END')
    ap.add_argument('--wl', action='append', default=[], metavar='OPS')
    ap.add_argument('--out', metavar='DIR')
    ap.add_argument('--hw', metavar='OPS', help='our driver on the chip (#79)')
    a = ap.parse_args(argv)
    ranges = [tuple(int(x) for x in r.split(':')) for r in a.ranges]
    if a.hw:
        h = read_compare(a.vendor_ops, a.hw, ranges)
        print(f"chip reads invariant {h['invariant']}: "
              + ', '.join(f"{n} {h['classes'][n]}" for n in READ_CLASSES))
        if a.out:
            os.makedirs(a.out, exist_ok=True)
            with open(os.path.join(a.out, 'chip_reads.tsv'), 'w') as f:
                f.write('register\tclass\n')
                for r in h['rows']:
                    f.write(f"{r['reg'][0]} 0x{r['reg'][1]:04x}\t{r['class']}\n")
    r = analyse(a.vendor_ops, a.port_trace, ranges, a.wl)
    rows = r['rows']
    print(f"phases {r['phases']}, core resets inside phases {r['resets']}")
    print(f"registers in every phase {r['every']}, in some phases only {r['some']}")
    print(f"registers invariant {len(rows)}: {counts(rows, 'port_class', REG_CLASSES)}")
    print(f"  plain writes only: {counts(rows, 'port_wr_class', REG_CLASSES)}")
    print(f"  touched by the port only through masked writes: {r['mod_only']}")
    print(f"table cells in every phase {r['cells_every']}, invariant {r['tinv']}: "
          + ', '.join(f"{n} {r['cells'][n]}" for n in CELL_CLASSES))
    print(f"macOS read-after-write on invariant registers: {counts(rows, 'raw', RAW_CLASSES)}")
    if r['wl']:
        print(f"wl captures {r['wl']}, invariant registers: {counts(rows, 'wl', WL_CLASSES)}")
        tab = collections.Counter((x['wl'], x['port_class']) for x in rows)
        for w in WL_CLASSES:
            print(f"  {w}: " + ', '.join(f"{p} {tab[(w, p)]}" for p in REG_CLASSES))
    if a.out:
        os.makedirs(a.out, exist_ok=True)
        write_tsv(os.path.join(a.out, 'triage.tsv'), rows)


if __name__ == '__main__':
    main()
