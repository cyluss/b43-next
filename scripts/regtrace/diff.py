"""First divergence and write provenance, fork against macOS.

Both sides are reduced to the control view: PHY and RAD ops, without the
PHY table access port (0x000d-0x0011). The macOS side is one phase range.

first_diff: per address of a register (all cores for a folded RAD name),
the two access queues are aligned on (kind, value). The first non-equal
step is reported with its op numbers and the addresses before it.

explain: from a differing fork read and its macOS partner, find the last
write to that address on each side. If the two writes differ, step back to
the reads in the window before the fork write, pair them with the macOS
window by shape, and follow the first pair whose values differ. The chain
ends at a register with no write, at equal writes, or at the depth limit.
No register value is returned, only op numbers, kinds and "eq"/"diff".
"""

import dataclasses
import difflib

from . import ops as ops_mod

TABLE_PORT = range(0x000D, 0x0012)
CONTROL_KINDS = {"RD", "WR", "MOD", "OR", "AND"}
WRITE_KINDS = {"WR", "MOD", "OR", "AND"}
CONTEXT = 5
WINDOW = 20
DEPTH = 6


def control(op_iter, lo=None, hi=None):
    out = []
    for op in op_iter:
        if lo is not None and op.n < lo:
            continue
        if hi is not None and op.n > hi:
            break
        if op.space not in ("PHY", "RAD") or op.kind not in CONTROL_KINDS or op.addr is None:
            continue
        if op.space == "PHY" and op.addr in TABLE_PORT:
            continue
        out.append(op)
    return out


def addresses_of(name, ops_list):
    """Every address in ops_list whose folded name is name."""
    found = set()
    for op in ops_list:
        if ops_mod.fold_key(op.space, op.addr)[0] == name or ops_mod.key_name(op.space, op.addr) == name:
            found.add((op.space, op.addr))
    return sorted(found)


def _queue(ops_list, key):
    return [(i, op) for i, op in enumerate(ops_list) if (op.space, op.addr) == key]


@dataclasses.dataclass
class FirstDiff:
    key: str
    fork_count: int
    mac_count: int
    tag: str
    fork_index: int | None
    mac_index: int | None
    fork_n: int | None
    mac_n: int | None
    kind: str
    fork_before: list
    mac_before: list


def _before(ops_list, pos):
    lo = max(0, pos - CONTEXT)
    return [f"{o.kind} {ops_mod.key_name(o.space, o.addr)}" for o in ops_list[lo:pos]]


def first_diff_key(fork, mac, key):
    fq, mq = _queue(fork, key), _queue(mac, key)
    sm = difflib.SequenceMatcher(None, [(o.kind, o.val) for _, o in fq],
                                 [(o.kind, o.val) for _, o in mq], autojunk=False)
    name = ops_mod.key_name(*key)
    for tag, i1, _, j1, _ in sm.get_opcodes():
        if tag == "equal":
            continue
        fp = fq[i1] if i1 < len(fq) else None
        mp = mq[j1] if j1 < len(mq) else None
        kind = (fp or mp)[1].kind
        return FirstDiff(
            key=name, fork_count=len(fq), mac_count=len(mq), tag=tag,
            fork_index=i1 if fp else None, mac_index=j1 if mp else None,
            fork_n=fp[1].n if fp else None, mac_n=mp[1].n if mp else None, kind=kind,
            fork_before=_before(fork, fp[0]) if fp else [],
            mac_before=_before(mac, mp[0]) if mp else [])
    return FirstDiff(key=name, fork_count=len(fq), mac_count=len(mq), tag="equal",
                     fork_index=None, mac_index=None, fork_n=None, mac_n=None, kind="-",
                     fork_before=[], mac_before=[])


def first_diff(fork, mac, name):
    keys = sorted(set(addresses_of(name, fork)) | set(addresses_of(name, mac)))
    return [first_diff_key(fork, mac, k) for k in keys]


def last_read_pair(fork, mac, name):
    """Op numbers of the last read of a plain address name on each side."""
    def last(ops_list):
        for o in reversed(ops_list):
            if o.kind == "RD" and ops_mod.key_name(o.space, o.addr) == name:
                return o.n
        return None
    return last(fork), last(mac)


BEFORE_WINDOW = 3000


def writes_before(fork, mac, *, fork_n, mac_n, window=BEFORE_WINDOW):
    """Writes in the window before a read pair, aligned on (kind, space,
    addr). Rows (class, fork_n, mac_n, kind, name), class in eq, diff,
    fork-only, mac-only. eq/diff compare value and mask only."""
    fp, mp = _index_of(fork, fork_n), _index_of(mac, mac_n)
    fw = [o for o in fork[max(0, fp - window):fp] if o.kind in WRITE_KINDS]
    mw = [o for o in mac[max(0, mp - window):mp] if o.kind in WRITE_KINDS]
    sm = difflib.SequenceMatcher(None, [(o.kind, o.space, o.addr) for o in fw],
                                 [(o.kind, o.space, o.addr) for o in mw], autojunk=False)
    rows = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for a, b in zip(fw[i1:i2], mw[j1:j2]):
                cls = "eq" if (a.val, a.mask) == (b.val, b.mask) else "diff"
                rows.append((cls, a.n, b.n, a.kind, ops_mod.key_name(a.space, a.addr)))
            continue
        rows += [("fork-only", a.n, None, a.kind, ops_mod.key_name(a.space, a.addr)) for a in fw[i1:i2]]
        rows += [("mac-only", None, b.n, b.kind, ops_mod.key_name(b.space, b.addr)) for b in mw[j1:j2]]
    return rows


@dataclasses.dataclass
class Step:
    key: str
    verdict: str
    fork_n: int | None
    mac_n: int | None
    bits: int | None = None
    nibbles: list | None = None
    xor: int | None = None


def diff_bits(a, b):
    """Count of differing bits between two ops' values, None if one has none."""
    if a.val is None or b.val is None:
        return None
    return bin(a.val ^ b.val).count("1")


def diff_nibbles(a, b):
    """Differing bit count per nibble, high nibble first; no values."""
    if a.val is None or b.val is None:
        return None
    x = a.val ^ b.val
    return [bin((x >> s) & 0xF).count("1") for s in (12, 8, 4, 0)]


def _last_write(ops_list, pos, key):
    for p in range(pos - 1, -1, -1):
        o = ops_list[p]
        if (o.space, o.addr) == key and o.kind in WRITE_KINDS:
            return p
    return None


def _index_of(ops_list, n):
    for p, o in enumerate(ops_list):
        if o.n == n:
            return p
    return None


def _write_back_source(ops_list, wp):
    """Index of the latest earlier read of the written address whose value
    is the plain-write value (a save/restore pair); None if there is none."""
    w = ops_list[wp]
    if w.kind != "WR":
        return None
    key = (w.space, w.addr)
    for p in range(wp - 1, -1, -1):
        o = ops_list[p]
        if (o.space, o.addr) != key:
            continue
        if o.kind == "RD" and o.val == w.val:
            return p
    return None


def _window_pairs(fork, fp, mac, mp):
    fw = fork[max(0, fp - WINDOW):fp]
    mw = mac[max(0, mp - WINDOW):mp]
    sm = difflib.SequenceMatcher(None, [(o.kind, o.space, o.addr) for o in fw],
                                 [(o.kind, o.space, o.addr) for o in mw], autojunk=False)
    pairs = []
    for tag, i1, i2, j1, _ in sm.get_opcodes():
        if tag == "equal":
            pairs += [(fw[i1 + d], mw[j1 + d]) for d in range(i2 - i1)]
    return pairs


def explain(fork, mac, *, fork_n, mac_n, depth=DEPTH):
    """Chain of Step from the read at fork_n / mac_n back to its cause."""
    chain = []
    fp, mp = _index_of(fork, fork_n), _index_of(mac, mac_n)
    seen = set()
    while fp is not None and mp is not None and len(chain) < depth:
        fo, mo = fork[fp], mac[mp]
        key = (fo.space, fo.addr)
        name = ops_mod.key_name(*key)
        if (fo.space, fo.addr) != (mo.space, mo.addr):
            chain.append(Step(name, "partner is another address", fo.n, mo.n))
            break
        if fo.kind in WRITE_KINDS:
            fw, mw = fp, mp
        else:
            fw, mw = _last_write(fork, fp, key), _last_write(mac, mp, key)
        if fw is None and mw is None:
            chain.append(Step(name, "no write before the read on either side", fo.n, mo.n))
            break
        if fw is None or mw is None:
            side = "fork" if fw is None else "macOS"
            chain.append(Step(name, f"no write before the read on the {side} side", fo.n, mo.n))
            break
        fwo, mwo = fork[fw], mac[mw]
        if (fwo.kind, fwo.val, fwo.mask) == (mwo.kind, mwo.val, mwo.mask):
            chain.append(Step(name, "last writes eq, read differs", fwo.n, mwo.n))
            break
        chain.append(Step(name, "last writes diff", fwo.n, mwo.n, diff_bits(fwo, mwo),
                          diff_nibbles(fwo, mwo),
                          None if fwo.val is None or mwo.val is None else fwo.val ^ mwo.val))
        fb, mb = _write_back_source(fork, fw), _write_back_source(mac, mw)
        if fb is not None and mb is not None and (key, "wb", fb) not in seen:
            # both writes put back a value read earlier from the same
            # address (a save/restore pair): follow the save-time reads
            chain.append(Step(name, "write-back of an earlier read", fork[fb].n, mac[mb].n))
            seen.add((key, "wb", fb))
            fp, mp = fb, mb
            continue
        nxt = None
        for a, b in _window_pairs(fork, fw, mac, mw):
            if a.kind == "RD" and a.val != b.val and (a.space, a.addr) not in seen:
                nxt = (a, b)
                break
        if nxt is None:
            chain.append(Step(name, "no differing read in the window before the write", fwo.n, mwo.n))
            break
        seen.add(key)
        fp, mp = _index_of(fork, nxt[0].n), _index_of(mac, nxt[1].n)
    return chain
