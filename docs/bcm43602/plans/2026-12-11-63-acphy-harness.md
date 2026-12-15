# AC-PHY trace harness against the macOS attach trace (#63) — plan

## Goal

Add `test/phy_ac/`. Its `gates.sh` scores the AC-PHY bring-up of `b43-next/phy_ac.c`
against the macOS attach trace of the BCM43602 with `test/unit/cmp_skip.py --bus --rmw
--min-block 8 --gap-tol 2`. The README records the first dated raw and PHY+radio scores
and the skipped count.

## Global Constraints

- No change to `b43-next/phy_ac.c` or other driver code (issue: "Not in this issue").
- Only the attach trace: `$TRACES/bcm43602-rev1/macbook-pro-2015/traces/vfio-attach/vfio.log.gz`.
- Do not print MAC-like values. Scripts and logs never print rows of RCMTA/AMT
  (objaddr sel 0x4 data) or D11 0x4a0-0x4b6. Counts and op indices only.
- Reuse the fork's existing AC-PHY bus, `test/unit/ac_trace` (stub build, `macbook`
  board profile in `test/board_profile.h`). Do not copy `test/phy_lcn/trace.cpp`.
- Upstream refs in fork text use backticks only (`test/phy_lcn40/`, `mmio2ops.py`).
- Shell: `gates.sh` is `#!/bin/sh`, `set -u`, sources `test/paths.sh`, as
  `test/phy_lcn40/gates.sh`.

## Facts found (2026-12-11)

- `make -C test/unit check` builds and passes on `backlog` (fork #6 is fixed). The
  AC-PHY init code builds in the stub harness today.
- The kernel-header harness form (`test/phy_lcn/Makefile`) expects
  `/usr/src/linux-headers-*`. This host has none, so that form needs `K=`/`KG=`.
  This is one more reason to reuse the stub harness.
- `mmio2ops.py` (`$TRACE_TOOLS`, b43-tools) is not on this host. The
  `--format qemu-vfio` decoder cannot run here until b43-tools is cloned.
- The attach trace: 529835 lines (BAR0 region reads/writes plus config ops).
  BAR0 window at config 0x80. D11 = window 0x18001000, offsets below 0x1000.
- No ucode upload over objaddr sel 0 in the trace (sel 0x1, 0x2, 0x4, 0x300, 0x301 only).
  So the `phy_lcn40` marker "first PHY op after the ucode upload" does not apply.

## The window

- Start: the first PHY (0x3fc/0x3fe) or radio (0x3d8/0x3da) access after the last
  D11 resetctrl release (wrapper 0x1800 write with bit 0 clear) before the first MAC enable.
- End: the op before the first write of MACCTL (0x120) with bit 0 set.
- Attach trace by script: line 12818 to line 53134 (40317 lines). By kind:
  PHY port 11093, radio port 1768, other D11 24537, other BAR0 2820, config 99.
  There are 7 resetctrl releases before the first MAC enable. The last is line 12773.
- `gates.sh` computes both markers with awk on the decoded ops, as `phy_lcn40` does.
  The README states the numbers in mmio2ops op indices once the decoder runs.

## Fake-bus read source

`AC_READ_ORACLE=<window ops>`: `test/unit/wrap.c` serves reads from the capture in
order, per address. The oracle starts at the trace start (as the unit gate's cold
oracle starts at insmod), so the OTP and core-probe reads are covered. The
comparison starts at the window start. Exhausted queues must be zero, else the run fails.

## Tasks

### Task 1: decode the attach trace to ops

- Files: `test/phy_ac/decode.sh` (new).
- Runs `b43trace bus.mmio2ops --format qemu-vfio` on the attach trace into `$T/attach.ops`.
- If the decoded ops are not in the line form `wrap.c` reads for `AC_READ_ORACLE`, add
  `test/phy_ac/ops2diag.py`: ops to wl-diag lines, BAR0 window tracking, the
  0x3fc/0x3fe and 0x3d8/0x3da pairs folded to `PHY.*`/`RAD.*` ops.
- Test: `GATE_TMP=/tmp/acg sh test/phy_ac/decode.sh`, exit 0, then
  `rg -c -e " PHY\." /tmp/acg/attach.ops` is about 5500 in the window.

### Task 2: gates.sh

- Files: `test/phy_ac/gates.sh` (new), `test/phy_ac/.gitignore` (new, `build/`).
- Steps: decode, find the window, run
  `AC_READ_ORACLE=$T/attach.ops AC_CHANNEL=<attach channel> AC_BW=20 AC_FIRST_INIT=1 ../unit/ac_trace full macbook -o $T/attach.trace`,
  then two scores:
  - raw: `python3 ../unit/cmp_skip.py $T/attach.ops $T/attach.trace $first:$last --board macbook --bus --rmw $B`
  - PHY+radio: the same on the `(PHY|RAD)\.` lines of both files.
- The command in the README and the Done-when check:
  `./test/phy_ac/gates.sh --min-block 8 --gap-tol 2`, exit 0.
- `cmp_skip.py` needs `--board macbook` support. If it does not know `macbook`, add the
  board in `test/unit/cmp_skip.py` only (board table), with a test run of
  `make -C test/unit check`.
- The attach channel: read from the trace by script (the channel the driver tunes
  before the first MAC enable). Print the number, not the radio values.

### Task 3: skip list

- Files: `test/phy_ac/skip.txt` (new), or `KNOWN` rows in `cmp_skip.py` tagged `macbook`.
- Policy, as upstream `cmp_skip.py`: one rule per entry, a regex on the vendor op and a
  reason line. No rule without a reason. `cmp_skip.py` prints
  "N ops skipped on M rules" with every score. `gates.sh` keeps that line in its output.
- Start empty. Add a rule only for ops of the macOS driver that b43 does not own
  (examples below), each with the witness op index.

### Task 4: README with the first score

- Files: `test/phy_ac/README.md` (new).
- Content: the trace, the board (chip rev 1, core rev 49, AC-PHY rev 18, radio 0x2069
  rev 7), the window with op indices, the command, and the table
  `| capture | raw | PHY+radio | skipped |` with the date of the run.
- Test: `./test/phy_ac/gates.sh --min-block 8 --gap-tol 2` exit 0, then copy its two
  score lines and the skipped count into the table.

## Open risks

1. Decoder: `mmio2ops.py` is not on this host. The BCM43602 PCIe gen2 BAR0 window
   layout (core at 0x0, wrapper at 0x1000) must decode to `PHY.`/`RAD.` ops. The
   hp-2230 vfio trace was a different chip. If the decoder does not fold the
   radio24 ports (0x3d8/0x3da), the PHY+radio line counts PHY only.
2. Driver differences: the macOS driver is not `wl`. It has 7 core resets before the
   first MAC enable, no objaddr ucode upload, and 316 MAC enables in the attach. The
   PHY init can be split around them. `ac_trace full` (written against the D6220
   `wl` order) can score low, and the oracle queues can run out. Exhausted queues
   fail the run before a score.
3. Board and channel: the `macbook` profile and its SROM/OTP values must match this
   card. The attach channel and band must come from the trace. A wrong channel
   gives a full mismatch from the channel switch on.
4. Redaction: SROM, AMT/RCMTA rows 0x3e/0x3f and SHM 0x078c hold fake addresses.
   Reads served from those rows give fake values. This is harmless for the PHY
   score but the ops must not be printed.
