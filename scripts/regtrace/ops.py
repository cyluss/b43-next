"""Ops file parsing and register naming.

An ops line looks like "#9227 cpu0 RAD.RD addr=0x016e val=0x0001".
"""

import dataclasses
import re

LINE = re.compile(
    r"#(\d+)\s+\S+\s+(\w+)\.(\w+)(?:\s+(?:addr|off)=0x([0-9a-fA-F]+))?"
    r"(?:\s+val=0x([0-9a-fA-F]+))?(?:\s+mask=0x([0-9a-fA-F]+))?")

# RAD addresses carry the core in bits 9-10: 0x016e, 0x036e, 0x056e are
# register 0x16e of cores 0, 1, 2. The chip has 3 cores, so 0x0600 and
# up (0x065d, 0x08ec) is not a core copy and stays a plain address.
RAD_CORE_SHIFT = 9
RAD_CORE_MASK = 0x3
RAD_REG_MASK = 0x1FF
RAD_SHARED_MIN = 0x0600


@dataclasses.dataclass(frozen=True)
class Op:
    n: int
    space: str
    kind: str
    addr: int | None
    val: int | None
    mask: int | None


def parse_line(line):
    m = LINE.search(line)
    if not m:
        return None
    return Op(n=int(m[1]), space=m[2], kind=m[3],
              addr=int(m[4], 16) if m[4] else None,
              val=int(m[5], 16) if m[5] else None,
              mask=int(m[6], 16) if m[6] else None)


def read_ops(path):
    with open(path) as f:
        for line in f:
            op = parse_line(line)
            if op is not None:
                yield op


def key_name(space, addr):
    return f"{space} 0x{addr:04x}"


def fold_key(space, addr):
    """(name, core) with the core taken out of per-core RAD addresses.
    Other spaces and shared RAD addresses return core None."""
    if space == "RAD" and addr < RAD_SHARED_MIN:
        core = (addr >> RAD_CORE_SHIFT) & RAD_CORE_MASK
        return f"RAD 0x{addr & RAD_REG_MASK:03x}", core
    return key_name(space, addr), None
