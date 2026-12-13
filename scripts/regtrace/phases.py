"""Phase split with the rules of test/phy_ac/phases.py.

A boundary is a D11 resetctrl write (WRAP.WR 0x800) or a change of the MAC
enable bit (MAC.MCTRL bit 0). Phases with fewer than min_radio PHY and RAD
ops are quiet and dropped from the returned list.
"""

import dataclasses

RESETCTRL = 0x0800
MIN_RADIO = 50


@dataclasses.dataclass
class Phase:
    start: int
    end: int
    begins: str
    radio_ops: int


def split(ops, *, min_radio=MIN_RADIO):
    phases = []
    cur = None
    mac = None
    for op in ops:
        edge = None
        if op.space == "WRAP" and op.kind == "WR" and op.addr == RESETCTRL:
            edge = "reset on" if (op.val or 0) & 1 else "reset off"
        elif op.space == "MAC" and op.kind == "MCTRL" and op.val is not None:
            on = bool(op.val & 1)
            if on != mac:
                edge, mac = ("mac on" if on else "mac off"), on
        if edge or cur is None:
            if cur is not None:
                phases.append(cur)
            cur = Phase(start=op.n, end=op.n, begins=edge or "start", radio_ops=0)
        cur.end = op.n
        if op.space in ("PHY", "RAD"):
            cur.radio_ops += 1
    if cur is not None:
        phases.append(cur)
    return [p for p in phases if p.radio_ops >= min_radio]
