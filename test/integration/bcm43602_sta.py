#!/usr/bin/env python3
"""The PHY port's chip start on the BCM43602 against a macOS bus capture.

The capture holds repeated chip starts, so this script reads from it what the
other gates take as given, and prints each choice:

  window      the last full start: from the first core reset of the start that
              loads PHY table 0x0a last, to the op before the next MAC enable.
              With --first, the first start that loads table 0x0002 instead
  first init  AC_FIRST_INIT=1 if the window loads table 0x0002, which the port
              writes at a first bring-up only, else 0
  channel     the first chanspec cookie of the window

The port is ../unit's `ac_trace full`, cut at its own first MAC enable. The
score is cmp_skip.py's, with the options of r6400.sh: all the operations,
then the PHY's, radio's and MAC's. Without --rmw: `ac_trace` gives a PHY
read-modify-write as a value and a mask, which never equals the capture's
folded pair.

Usage: bcm43602_sta.py [--first] [--baseline FILE] [CAPTURE-ops.txt.gz]
                                                (default: vfio-sta-2g6-20)
--baseline holds both scores to the rows bcm43602/FOLDER/CAPTURE/all and
bcm43602/FOLDER/CAPTURE/phy of FILE (../unit/baseline.tsv) and exits 1 on a
drop. FOLDER is the capture's directory. With --first, CAPTURE ends in -first.
GATE_TMP keeps the working files.

--whole scores the whole driver instead, this directory's `b43-trace` (built
here with BCM63XX=0, the kernel tree in K and KG as for `make b43-trace`), on
the first bring-up of a capture that holds the driver load (vfio-boot). The
trace of b43 is cut at its first MAC enable after a PHY table select. Three
rows, each with its own row of --baseline:

  CAPTURE/whole-phy     the PHY, its tables and the radio: cmp_skip.py
  CAPTURE/whole-d11reg  MAC control, the 802.11 core's registers and its
                        wrapper's 0x0408, without the object memory (0x0160
                        to 0x0167) and the template memory (0x0130, 0x0134):
                        cmp_skip.py
  CAPTURE/whole-d11mem  the object and the template memory. NOT the score of
                        the two rows above: the last value of each cell when
                        the MAC is first enabled, see memory_row()

The init values of b43 come from the firmware files, and the public capture
does not hold them: its block writes have no values. B43_FW_DIR names the
directory that holds b43/ucode49.fw, b43/ac9initvals49.fw and
b43/ac9bsinitvals49.fw of the card's driver. Without it --whole prints SKIP
and exits 0.

--whole also checks that the memory row sees a fault the driver once had,
three TX chains where macOS writes one or two (chain_fault()): on the
capture alone, before the SKIP, and on the trace of b43. It exits 1 if the
row does not fall.

--scan scores the channel switches of the whole driver, against the first
switches that a capture makes between two chip starts (vfio-boot: channels 2
to 6 and back to 1). A capture that joins a 40 or 80 MHz network (vfio-sta of
the 5 GHz folders) gives the last scan before the join, and the join. macOS
starts the chip on channel 1 there too, so the switches are the only 5 GHz
score. b43 starts the chip and then makes the same switches (B43_SCAN and
B43_JOIN of main.c). A switch goes from the MAC suspend before the write of
the channel to the next MAC enable. Three rows over all the switches, each
with its own row of --baseline:

  CAPTURE/scan-phy     the PHY, its tables and the radio: cmp_skip.py, added up
  CAPTURE/scan-d11reg  the D11 registers of whole-d11reg, the same way
  CAPTURE/scan-values  NOT a score: the PHY registers, table cells and radio
                       registers that macOS has written since its chip start,
                       by the value at the end of each switch, end_values()

It needs B43_FW_DIR as --whole does, and prints SKIP without it.
"""
import argparse
import collections
import gzip
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
UNIT = os.path.join(HERE, os.pardir, "unit")
sys.path.insert(0, os.path.join(HERE, os.pardir))
import paths  # noqa: E402

BOARD = "bcm43602"
DEFAULT = ("bcm43602-rev1/macbook-pro-2015/traces/vfio-sta-2g6-20/"
           "vfio-sta-redacted-ops.txt.gz")
# Resets closer than this are one group: a start has up to 12 of them within
# a few hundred ops, and the next group is more than 15000 ops away.
RESET_GAP = 2000
# Registers that the port reads back from its own writes: the table write gate,
# the TX power control register 0x0070, and on each core the registers that the
# temperature and idle-TSSI readings save and restore. Only the driver changes
# them, apart from a reset, and the port does not read them as often as the
# capture does.
OWN_WRITES = ",".join(["0x019e", "0x0070"] + [
    f"{reg + core * 0x200:#06x}" for core in range(3)
    for reg in (0x0721, 0x0722, 0x0725, 0x0727, 0x0728, 0x0729, 0x0739,
                0x073a)])

OP = re.compile(r"\s*[\d.]+\s+#(\d+)\s")
RESET = re.compile(r" WRAP\.WR +off=0x0800 ")
ENABLE = re.compile(r" MAC\.MCTRL +val=0x[0-9a-f]*[13579bdf](\s|$)")
CHANSPEC = re.compile(r" OBJ\.WR +addr=0x00a0 val=0x([0-9a-f]+) sel=0x10000")
TABLE = re.compile(r" PHY\.WR +addr=0x000d val=0x([0-9a-f]+)")
PHYSEL = re.compile(r" (PHY|RAD)\.| MAC\.MCTRL | WRAP\.(RD|WR) +off=0x0408 ")
RAW = re.compile(r"raw\s+: (\d+)/(\d+) = .*\n\s+(\d+) with the wrong value")

# --whole. The files that fw.c asks for on core rev 49 with the AC-PHY.
FW_FILES = ("b43/ucode49.fw", "b43/ac9initvals49.fw", "b43/ac9bsinitvals49.fw")
CLASS = re.compile(r"cpu\d+\s+(\S+)")
OBJ_ACCESS = re.compile(r" (?:OBJ\.\S+ |REG\.(?:RD|WR) +off=0x016[0-7] )")
TPL_ACCESS = re.compile(r" REG\.(?:RD|WR) +off=0x013[04] ")
OBJ = re.compile(r"OBJ\.(RD|WR|BULKW)\s+addr=0x([0-9a-f]+) "
                 r"(?:val=0x([0-9a-f]+)|len=(\d+) width=(\d+)) "
                 r"sel=0x([0-9a-f]+)")
TPL = re.compile(r"REG\.WR\s+off=0x(0130|0134) val=0x([0-9a-f]+)")
# The object memories by the routing in `sel` (B43_SHM_* << 16).
MEMORIES = {0x10000: "shared", 0x20000: "scratch", 0x40000: "match table",
            0: "microcode"}
# The key table, which the capture has as zeros (the capture's README,
# "Redaction").
KEY_TABLE = range(0x110c, 0x141c)
# B43_SHM_SH_TXCORE_AC + 2 and + 4: the TX core masks of the OFDM rates and of
# one space-time stream. With its TX power limits in force the capture has one
# chain there on channel 1 (0x1) and two on channels 2 to 11 (0x5). The fault
# writes all three (0x7).
CHAIN_CELLS = (0x05d6, 0x05d8)
CHAIN_FAULT = 0x7
CHAIN_WRITE = re.compile(r"(OBJ\.WR\s+addr=0x(05d[68]) val=0x)[0-9a-f]+"
                         r"( sel=0x10000)")
# The different cells that the memory row lists.
DIFFERENT_SHOWN = 80

# --scan
MCTRL = re.compile(r" MAC\.MCTRL +val=0x([0-9a-f]+)")
PHY_ACCESS = re.compile(r" (PHY|RAD)\.(RD|WR)\s+addr=0x([0-9a-f]+) "
                        r"val=0x([0-9a-f]+)")
# B43_PHY_AC_TABLE_ID, _OFFSET and the three data ports: 16-bit entries go
# through the first one, the 48-bit entries of the TX gain table through the
# last.
TABLE_ID, TABLE_OFFSET, TABLE_PORTS = 0x0d, 0x0e, (0x0f, 0x10, 0x11)


def find_window(lines, *, first):
    """(first op, last op, tables selected, first chanspec) of the last start,
    or of the first one that loads table 0x0002."""
    group = last_reset = start = end = None
    loaded = False
    for line in lines:
        m = OP.match(line)
        if not m:
            continue
        n = int(m.group(1))
        if RESET.search(line):
            if last_reset is None or n - last_reset > RESET_GAP:
                group = n
            last_reset = n
        table = TABLE.search(line)
        if table and int(table.group(1), 16) == 0x0002:
            loaded = True
        if table and int(table.group(1), 16) == 0x0a and group is not None:
            start, end = group, None
        elif start is not None and end is None and ENABLE.search(line):
            end = n - 1
            if first and loaded:
                break
    if first and not loaded:
        sys.exit("no start with a load of table 0x0002 in the capture")
    if start is None or end is None:
        sys.exit("no full chip start in the capture")

    tables, chanspec = set(), None
    for line in lines:
        m = OP.match(line)
        if not m or not start <= int(m.group(1)) <= end:
            continue
        table = TABLE.search(line)
        if table:
            tables.add(int(table.group(1), 16))
        cookie = CHANSPEC.search(line)
        if cookie and chanspec is None:
            chanspec = int(cookie.group(1), 16)
    return start, end, tables, chanspec


def score(**row):
    """Print the raw score and its parts; whether it holds its baseline."""
    return score_counts(**row)[0]


def score_counts(*, title, cap, port, window, led_pins, hold, show=True):
    """score(), with the two numbers a baseline row holds and the one the
    score divides by: (holds, equal pairs, wrong values, all)."""
    res = subprocess.run(
        [sys.executable, os.path.join(UNIT, "cmp_skip.py"), cap, port, window,
         "--board", BOARD, "--bus", "--anchor-values",
         "--led-pins", led_pins, "--min-block", "8", "--gap-tol", "2",
         "--by-kind", *hold],
        capture_output=True, text=True)
    out = res.stdout.splitlines()
    at = next((i for i, l in enumerate(out) if l.startswith("raw ")), None)
    if at is None:
        sys.exit(f"{title}: no score\n{res.stderr}")
    if show:
        print(f"== {title}")
        end = next(i for i, l in enumerate(out) if l == "  end of by kind")
        print("\n".join(out[at:end]))
    raw = RAW.match("\n".join(out[at:at + 2]))
    return (res.returncode == 0, int(raw.group(1)), int(raw.group(3)),
            int(raw.group(2)))


def block(line):
    """The row of --whole that a line belongs to: "phy", "d11reg", "d11mem",
    or None for the rest of the chip."""
    m = CLASS.search(line)
    if not m:
        return None
    cls = m.group(1)
    if cls.startswith(("PHY.", "RAD.", "TBL.")):
        return "phy"
    if OBJ_ACCESS.search(line) or TPL_ACCESS.search(line):
        return "d11mem"
    if cls.startswith(("MAC.", "REG.")) or (
            cls.startswith("WRAP.") and "off=0x0408 " in line):
        return "d11reg"
    return None


def memory_state(lines):
    """What the writes in @lines leave in the object and the template memory:
    {(memory, address): last value written}.

    A cell is 16 bits at a byte address in shared memory and one word in the
    other memories; a template cell is the 32-bit word at the pointer of
    0x0130. The value is None after a block write, which has no values in the
    capture. A read changes nothing here: a cell that a side only reads holds
    what the microcode put there, for example its counters."""
    cells, pointer = {}, None
    for line in lines:
        m = OBJ.search(line)
        if m:
            memory = MEMORIES.get(int(m.group(6), 16), m.group(6))
            addr = int(m.group(2), 16)
            if m.group(1) == "WR":
                cells[memory, addr] = int(m.group(3), 16)
            elif m.group(1) == "RD":
                continue
            elif memory == "shared":
                for i in range(int(m.group(4)) * int(m.group(5)) // 16):
                    cells[memory, addr + 2 * i] = None
            else:
                for i in range(int(m.group(4))):
                    cells[memory, addr + i] = None
            continue
        m = TPL.search(line)
        if m and m.group(1) == "0130":
            pointer = int(m.group(2), 16)
        elif m and pointer is not None:
            cells["template", pointer] = int(m.group(2), 16)
            pointer += 4
    return cells


def memory_cells(cap, port):
    """Sort the cells of two memory_state() results: ({memory: Counter of
    "equal", "different", "only macOS", "only b43-next", "not comparable"},
    [(memory, address, macOS value, b43 value) of the different cells]).

    A cell that macOS only reads is one that only b43-next writes. Not
    comparable: the capture has no value (a block write), or it has a 0 where
    the capture sets values to 0, in the match table, the template memory
    and the key table. A 0 elsewhere counts as a 0, though the capture also
    sets to 0 any value that holds a part of a MAC address."""
    count = collections.defaultdict(collections.Counter)
    different = []
    for key in sorted(set(cap) | set(port)):
        memory, addr = key
        ref, ours = cap.get(key), port.get(key)
        if key not in port:
            kind = "only macOS"
        elif key not in cap:
            kind = "only b43-next"
        elif ref is None or ours is None or (ref == 0 and (
                memory in ("match table", "template") or
                (memory == "shared" and addr in KEY_TABLE))):
            kind = "not comparable"
        elif ref == ours:
            kind = "equal"
        else:
            kind = "different"
            different.append((memory, addr, ref, ours))
        count[memory][kind] += 1
    return count, different


def memory_row(*, cap, port):
    """Print the D11 memory row; (equal cells, different cells).

    This is not the score of cmp_skip.py. The capture writes most of this
    memory in blocks without values, and b43 writes it cell by cell, so the
    two streams of writes do not align. The row compares what the writes
    leave instead: the last value of each cell. It does not see the order of
    the writes, nor a wrong value that a later write corrects."""
    count, different = memory_cells(cap, port)
    total = sum(count.values(), collections.Counter())
    kinds = ("equal", "different", "only macOS", "only b43-next",
             "not comparable")
    print("cells           : " + ", ".join(f"{total[k]} {k}" for k in kinds))
    for memory, c in count.items():
        print(f"  {memory:14s}: " + ", ".join(f"{c[k]} {k}" for k in kinds))
    print("different       : memory address, macOS value, b43-next value" +
          (f"; the first {DIFFERENT_SHOWN}" * (len(different) > DIFFERENT_SHOWN)))
    for i in range(0, min(len(different), DIFFERENT_SHOWN), 3):
        print("                  " + "   ".join(
            f"{m} {a:#06x} {r:#x} {o:#x}" for m, a, r, o in different[i:i + 3]))
    return total["equal"], total["different"]


def hold_cells(*, baseline, key, equal, different):
    """Hold the memory row to its row of @baseline, as cmp_skip.py holds a
    score: at least as many equal cells, at most as many different ones."""
    if not baseline:
        return True
    sys.path.insert(0, UNIT)
    import cmp_skip
    return cmp_skip.check_baseline(
        key=key, limits=cmp_skip.load_baseline(baseline, key), eq=equal,
        wrong=different)


def chain_fault(*, cap, port, who):
    """Whether the memory row falls with the 3-chain fault in @port.

    The driver once wrote all three TX chains to shared memory where macOS
    writes one or two. The fault goes into the trace here, not into the
    driver: every write to CHAIN_CELLS in @port gets the value of the fault,
    and for the comparison the last value of the capture. The row covers
    these cells only if the fault costs it one equal cell and adds one
    different cell for each of them. It does not if @port never writes them,
    if the capture has no value for them, or if the capture is taken where it
    holds all three chains itself."""
    def with_value(value):
        lines = [CHAIN_WRITE.sub(
            lambda m: f"{m.group(1)}{value(int(m.group(2), 16)):04x}"
                      f"{m.group(3)}", line) for line in port]
        count, _ = memory_cells(cap, memory_state(lines))
        return sum(count.values(), collections.Counter())

    written = {int(m.group(2), 16) for m in map(CHAIN_WRITE.search, port) if m}
    missing = [f"{a:#06x}" for a in CHAIN_CELLS if a not in written]
    right = with_value(lambda addr: cap.get(("shared", addr)) or 0)
    fault = with_value(lambda addr: CHAIN_FAULT)
    n = len(CHAIN_CELLS)
    ok = (not missing and fault["equal"] == right["equal"] - n and
          fault["different"] == right["different"] + n)
    print(f"3-chain fault   : {'ok' if ok else 'FAILED'}, {who}: "
          f"{right['equal']} equal and {right['different']} different with "
          f"the capture's values in " +
          " and ".join(f"{a:#06x}" for a in CHAIN_CELLS) +
          f", {fault['equal']} and {fault['different']} with "
          f"{CHAIN_FAULT:#x}" +
          (f"; no write to {', '.join(missing)}" if missing else ""))
    return ok


def run(*, capture, tmp, baseline, first_start):
    with gzip.open(capture, "rt") as f:
        lines = f.readlines()
    start, end, tables, chanspec = find_window(lines, first=first_start)
    if chanspec is None or chanspec & 0xff00 != 0x1000:
        sys.exit(f"chanspec {chanspec}: the port has 2.4 GHz at 20 MHz only")
    window = f"{start}:{end}"
    first = int(0x0002 in tables)
    channel = chanspec & 0xff
    inside = [l for l in lines
              if (m := OP.match(l)) and start <= int(m.group(1)) <= end]
    print(f"window ops {window}, AC_FIRST_INIT={first}, channel {channel}")

    def path(name):
        return os.path.join(tmp, name)

    def write(name, text):
        with open(path(name), "w") as f:
            f.writelines(text)
        return path(name)

    subprocess.run(["make", "-s", "-C", UNIT, "ac_trace"], check=True,
                   stdout=subprocess.DEVNULL)
    ac_trace = os.path.join(UNIT, "ac_trace")
    cap = write("cap.m2o", lines)
    env = dict(os.environ, AC_CHANNEL=str(channel), AC_BW="20",
               AC_FIRST_INIT=str(first),
               AC_MAC_WIDTH=str(int(not any(" MAC.BW" in l for l in inside))),
               AC_READ_ORACLE=cap, AC_READ_ORACLE_FROM=str(start),
               AC_READ_MIRROR=OWN_WRITES)
    led = subprocess.run([ac_trace, "led_pins", BOARD], env=env,
                         capture_output=True, text=True).stdout.strip() or "0"
    res = subprocess.run([ac_trace, "full", BOARD], env=env,
                         capture_output=True, text=True)
    print(res.stderr.splitlines()[-1] if res.stderr else "no harness log")
    if res.returncode:
        sys.exit(f"ac_trace exit {res.returncode}")

    port = []
    for line in res.stdout.splitlines(keepends=True):
        if ENABLE.search(line):
            break
        port.append(line)
    name = os.path.basename(capture).removesuffix("-redacted-ops.txt.gz")
    if first_start:
        name += "-first"
    folder = os.path.basename(os.path.dirname(os.path.abspath(capture)))

    def hold(part):
        return ["--baseline", baseline, "--baseline-key",
                f"{BOARD}/{folder}/{name}/{part}"] if baseline else []

    every = score(title="chip start, all the operations", cap=cap,
                  port=write("port.cut", port), window=window, led_pins=led,
                  hold=hold("all"))
    phy = score(title="chip start, PHY+radio+MAC",
                cap=write("cap.phy", [l for l in lines if PHYSEL.search(l)]),
                port=write("port.phy", [l for l in port if PHYSEL.search(l)]),
                window=window, led_pins=led, hold=hold("phy"))
    return every and phy


def firmware_missing():
    """Why the whole driver cannot run, or None: the files of FW_FILES."""
    fw = os.environ.get("B43_FW_DIR")
    missing = [f for f in FW_FILES
               if not fw or not os.path.exists(os.path.join(fw, f))]
    if not missing:
        return None
    return ((f"{', '.join(missing)} not in B43_FW_DIR={fw}" if fw else
             "B43_FW_DIR is not set") +
            ". The rows need the firmware files of the card's driver, "
            "which the capture does not hold.")


def b43_run(*, oracle, channel, out, scan="", join=""):
    """The trace of the whole driver as a station on @channel, with the
    switches of @scan and @join (B43_SCAN and B43_JOIN) after the start."""
    subprocess.run(["make", "-s", f"-j{os.cpu_count() or 1}", "-C", HERE,
                    "BCM63XX=0", "b43-trace"], check=True,
                   stdout=subprocess.DEVNULL)
    if os.path.exists(out):
        os.remove(out)
    env = dict(os.environ, B43_BOARD=BOARD, B43_READ_ORACLE=oracle,
               B43_CHANNEL=str(channel), B43_BW="20", B43_SCAN=scan,
               B43_JOIN=join, B43_TRACE_OUT=out)
    res = subprocess.run([os.path.join(HERE, "b43-trace")], env=env,
                         capture_output=True, text=True)
    log = res.stderr.splitlines()
    for step in ("probe", "start"):
        if f"b43-integration: {step}: 0" not in log:
            sys.exit(f"b43-trace exit {res.returncode}, no '{step}: 0':\n" +
                     "\n".join(log[-20:]))
    with open(out) as f:
        return f.readlines()


def bring_up(trace):
    """@trace up to its first MAC enable after a PHY table select: the MAC
    enables before it are the microcode start's."""
    tables = False
    for i, line in enumerate(trace):
        tables = tables or bool(TABLE.search(line))
        if tables and ENABLE.search(line):
            return trace[:i]
    sys.exit("b43-trace: no MAC enable after a PHY table select")


def baseline_key(capture, row):
    name = os.path.basename(capture).removesuffix("-redacted-ops.txt.gz")
    folder = os.path.basename(os.path.dirname(os.path.abspath(capture)))
    return f"{BOARD}/{folder}/{name}/{row}"


def write_lines(path, lines):
    with open(path, "w") as f:
        f.writelines(lines)
    return path


def print_rows(rows):
    print("rows of ../unit/baseline.tsv for this run:")
    for row in rows:
        print("\t".join(str(v) for v in row))


def switch_windows(lines):
    """[(first index, index after the last, chanspec)] of each MAC suspend to
    the next MAC enable with a write of the channel in it."""
    windows, suspend, chanspec = [], None, None
    for i, line in enumerate(lines):
        m = CHANSPEC.search(line)
        if m:
            chanspec = int(m.group(1), 16)
            continue
        m = MCTRL.search(line)
        if not m:
            continue
        if not int(m.group(1), 16) & 1:
            suspend = i if suspend is None else suspend
            continue
        if suspend is not None and chanspec is not None:
            windows.append((suspend, i + 1, chanspec))
        suspend = chanspec = None
    return windows


def channel_of(chanspec):
    """(channel, width in MHz, channel number of the centre) of a chanspec:
    the width in bits 0x3800, and in 0x0700 the place of the 20 MHz channel in
    a wider block, from the lowest."""
    width = {0x1000: 20, 0x1800: 40, 0x2000: 80}[chanspec & 0x3800]
    centre = chanspec & 0xff
    place = chanspec >> 8 & 7 if width > 20 else 0
    return centre - (width // 10 - 2) + 4 * place, width, centre


def capture_scan(lines):
    """The window of a chip start, and the switch_windows() that follow: the
    first scan of the capture, up to the next chip start, or in a capture that
    joins a 40 or 80 MHz network the last scan before it and the join. A start
    is a window that selects table 0x0a, which macOS does not touch at a
    switch."""
    windows = switch_windows(lines)
    joins = [i for i, w in enumerate(windows) if channel_of(w[2])[1] > 20]
    if joins:
        windows = windows[:joins[0] + 1]
    begin, scan = None, []
    for window in windows:
        first, last, _ = window
        if any(t and int(t.group(1), 16) == 0x0a
               for t in map(TABLE.search, lines[first:last])):
            if scan and not joins:
                break
            begin, scan = window, []
        elif begin is not None:
            scan.append(window)
    if not scan:
        sys.exit("no channel switch after a chip start in the capture")
    if (scan[:-1] if joins else scan)[-1:][0][2] != begin[2]:
        sys.exit("the scan does not end on the channel it began on, as the "
                 "port's does")
    return begin, scan


def end_values(lines):
    """{register or table cell: last value written} over @lines.

    A PHY table entry of 16 bits is one access of the first data port, and the
    offset goes up by one with each. The accesses of the second port are told
    apart by the offset selected and their number since. Those of the third are
    left out: the capture has the first of the three accesses of an entry."""
    values, table, offset, count = {}, None, None, collections.Counter()
    for line in lines:
        m = PHY_ACCESS.search(line)
        if not m:
            continue
        bus, access = m.group(1), m.group(2)
        addr, value = int(m.group(3), 16), int(m.group(4), 16)
        if bus == "PHY" and addr in (TABLE_ID, TABLE_OFFSET):
            if access == "WR" and addr == TABLE_ID:
                table = value
            elif access == "WR":
                offset, count = value, collections.Counter()
            continue
        if bus == "PHY" and addr in TABLE_PORTS:
            n = count[addr]
            count[addr] += 1
            if offset is None or addr == TABLE_PORTS[2]:
                continue
            bus = f"table {table:#x}"
            addr = (offset + n if addr == TABLE_PORTS[0] else
                    (offset, addr, n))
        if access == "WR":
            values[bus, addr] = value
    return values


def scan(*, capture, tmp, baseline):
    with gzip.open(capture, "rt") as f:
        lines = f.readlines()
    begin, theirs = capture_scan(lines)
    channels = [channel_of(c) for *_, c in theirs]
    names = [f"{c}/{w}" for c, w, _ in channels]
    print(f"chip start on channel {begin[2] & 0xff}, then switches to " +
          ", ".join(names))
    missing = firmware_missing()
    if missing:
        print(f"SKIP channel switches: {missing}")
        return True

    # The reads: those up to the first switch for the start of b43, then those
    # of each switch for the same switch. A capture without the driver load
    # has no reads for the probe, so the start takes those of vfio-boot, and
    # macOS's values are then those of that start too: some of them follow
    # from a measurement and differ between two starts (table 0x0007 from
    # 0x0140).
    before, state = lines[:theirs[0][0]], lines[begin[0]:theirs[0][0]]
    boot = os.path.join(os.path.dirname(capture), "vfio-boot-redacted-ops.txt.gz")
    if not any(t and int(t.group(1), 16) == 0x0002
               for t in map(TABLE.search, before)):
        with gzip.open(boot, "rt") as f:
            load = f.readlines()
        before = state = load[:switch_windows(load)[1][0]]
    reads = list(before)
    ends = [a for a, *_ in theirs[1:]] + [theirs[-1][1]]
    for (a, *_), b in zip(theirs, ends):
        reads += ["# switch\n", *lines[a:b]]

    # The scan of main.c goes back to the first channel by itself.
    wide = channels[-1][1] > 20
    port = b43_run(oracle=write_lines(os.path.join(tmp, "cap.m2o"), reads),
                   channel=begin[2] & 0xff,
                   scan=",".join(str(c) for c, *_ in
                                 channels[:-2 if wide else -1]),
                   join="/".join(map(str, channels[-1])) if wide else "",
                   out=os.path.join(tmp, "b43.trace"))
    ours = switch_windows(port)[-len(theirs):]
    if [c for *_, c in ours] != [c for *_, c in theirs]:
        sys.exit("b43-trace switched to " +
                 ", ".join(f"{c:#06x}" for *_, c in ours))

    parts = (("phy", "PHY and radio"), ("d11reg", "D11 registers"))
    total = collections.Counter()
    differs = collections.Counter()
    print("== channel switches, equal / all operations of cmp_skip.py, then "
          "the values at the end")
    for n, ((a, b, _), (c, d, _)) in enumerate(zip(theirs, ours)):
        window = ":".join(OP.match(lines[i]).group(1) for i in (a, b - 1))
        text = []
        for part, title in parts:
            files = [write_lines(os.path.join(tmp, f"{side}.{n}.{part}"),
                                 [l for l in ls if block(l) == part])
                     for side, ls in (("cap", lines[a:b]), ("port", port[c:d]))]
            _, equal, wrong, every = score_counts(
                title=f"switch to channel {names[n]}, {title}",
                cap=files[0], port=files[1], window=window, led_pins="0",
                hold=[], show=False)
            total.update({(part, "equal"): equal, (part, "wrong"): wrong,
                          (part, "all"): every})
            text.append(f"{title} {equal}/{every} = {equal / every:.2%}")
        # From the chip start on both sides: b43 writes much more in a switch
        # than macOS, and must leave that right too.
        macos = end_values(state + lines[theirs[0][0]:b])
        b43 = end_values(port[:d])
        kinds = collections.Counter()
        for cell, value in macos.items():
            kind = ("only macOS" if cell not in b43 else
                    "equal" if b43[cell] == value else "different")
            kinds[kind] += 1
            if kind != "equal":
                differs[cell] += 1
        total.update({("values", k): v for k, v in kinds.items()})
        print(f"to channel {names[n]}, ops {window}: " +
              ", ".join(text) + f"; {kinds['equal']} equal, "
              f"{kinds['different']} different, "
              f"{kinds['only macOS']} only macOS")

    rows, holds = [], True
    for part, title in parts:
        equal, wrong = total[part, "equal"], total[part, "wrong"]
        every = total[part, "all"]
        print(f"{title:16s}: {equal}/{every} = {equal / every:.2%}, "
              f"{wrong} with the wrong value")
        rows.append((baseline_key(capture, f"scan-{part}"), equal, wrong))
    print("values at the end: " + ", ".join(
        f"{total['values', k]} {k}"
        for k in ("equal", "different", "only macOS")))
    rows.append((baseline_key(capture, "scan-values"),
                 total["values", "equal"], total["values", "different"]))
    always = [c for c, n in differs.items() if n == len(theirs)]
    print("not equal after each switch: " + ", ".join(
        f"{bus} {addr:#x}" if isinstance(addr, int) else
        f"{bus} {addr[0]:#x} port {addr[1]:#x} number {addr[2]}"
        for bus, addr in sorted(always, key=str)))
    for key, equal, wrong in rows:
        holds = hold_cells(baseline=baseline, key=key, equal=equal,
                           different=wrong) and holds
    print_rows(rows)
    return holds


def whole(*, capture, tmp, baseline):
    with gzip.open(capture, "rt") as f:
        lines = f.readlines()
    start, end, _, chanspec = find_window(lines, first=True)
    if chanspec is None or chanspec & 0xff00 != 0x1000:
        sys.exit(f"chanspec {chanspec}: the port has 2.4 GHz at 20 MHz only")
    # The memory row takes the capture at its last start. At the first
    # bring-up macOS has not yet put the TX power limits in force, and its TX
    # core masks hold all three chains on every channel.
    _, settled, _, last = find_window(lines, first=False)
    if last != chanspec:
        sys.exit(f"the last start has chanspec {last}, the first bring-up "
                 f"{chanspec}: the memory row needs the same channel")
    window = f"{start}:{end}"
    channel = chanspec & 0xff
    print(f"first bring-up ops {window}, channel {channel}; the memory row "
          f"against ops 1:{settled}, the capture's last start")
    kinds = [block(l) for l in lines]
    ops = [int(m.group(1)) if (m := OP.match(l)) else None for l in lines]

    def memory(upto):
        return memory_state(l for l, k, n in zip(lines, kinds, ops)
                            if k == "d11mem" and n is not None and n <= upto)

    state = memory(settled)
    # Needs no driver: the capture's own writes stand in for the port's.
    fault = chain_fault(
        cap=state, who="the capture against itself",
        port=[l for l, k, n in zip(lines, kinds, ops)
              if k == "d11mem" and n is not None and n <= settled])

    missing = firmware_missing()
    if missing:
        print(f"SKIP whole driver: {missing}")
        return fault

    def write(name, text):
        return write_lines(os.path.join(tmp, name), text)

    port = bring_up(b43_run(oracle=write("cap.m2o", lines), channel=channel,
                            out=os.path.join(tmp, "b43.trace")))
    rows, holds = [], True

    def key(part):
        return baseline_key(capture, f"whole-{part}")

    # The LED pins only move cmp_skip.py's perimeter line, which score()
    # does not print.
    for part, title in (("phy", "PHY and radio"),
                        ("d11reg", "D11 registers")):
        ok, equal, wrong, _ = score_counts(
            title=f"whole driver, {title}",
            cap=write(f"cap.{part}",
                      [l for l, k in zip(lines, kinds) if k == part]),
            port=write(f"port.{part}", [l for l in port if block(l) == part]),
            window=window, led_pins="0",
            hold=["--baseline", baseline, "--baseline-key", key(part)]
            if baseline else [])
        rows.append((key(part), equal, wrong))
        holds = holds and ok

    port_memory = [l for l in port if block(l) == "d11mem"]
    print("== whole driver, D11 memory. NOT the score of the rows above: the "
          "last value of\n   each cell at the first MAC enable of b43, "
          f"against the capture at op {settled}")
    equal, different = memory_row(cap=state, port=memory_state(port_memory))
    rows.append((key("d11mem"), equal, different))
    holds = hold_cells(baseline=baseline, key=key("d11mem"), equal=equal,
                       different=different) and holds
    fault = chain_fault(cap=state, port=port_memory,
                        who="the trace of b43") and fault
    count, _ = memory_cells(memory(end), memory_state(port_memory))
    total = sum(count.values(), collections.Counter())
    print(f"                  against the capture at op {end}, its first MAC "
          f"enable, not held: {total['equal']} equal, "
          f"{total['different']} different")
    print_rows(rows)
    return holds and fault


def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("capture", nargs="?")
    ap.add_argument("--baseline", help="TSV of the scores to hold")
    ap.add_argument("--first", action="store_true",
                    help="score the first bring-up, not the last start")
    ap.add_argument("--whole", action="store_true",
                    help="score the whole driver, in three rows (default "
                         "capture: vfio-boot of vfio-sta-2g6-20)")
    ap.add_argument("--scan", action="store_true",
                    help="score the channel switches of the whole driver "
                         "(default capture: as --whole)")
    args = ap.parse_args()
    if args.whole + args.first + args.scan > 1:
        ap.error("--first, --whole and --scan exclude each other")
    capture = args.capture or os.path.join(
        paths.TRACES, DEFAULT.replace("vfio-sta-r", "vfio-boot-r")
        if args.whole or args.scan else DEFAULT)

    def scores(tmp):
        if args.whole or args.scan:
            return (whole if args.whole else scan)(
                capture=capture, tmp=tmp, baseline=args.baseline)
        return run(capture=capture, tmp=tmp, baseline=args.baseline,
                   first_start=args.first)

    keep = os.environ.get("GATE_TMP")
    if keep:
        os.makedirs(keep, exist_ok=True)
        return scores(keep)
    with tempfile.TemporaryDirectory() as tmp:
        return scores(tmp)


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
