# AC-PHY harness against the macOS attach trace (BCM43602)

This harness scores our AC-PHY bring-up for the BCM43602 (AC-PHY rev 18, radio 2069 rev 7) against a bus trace of the stock macOS driver.
No Linux wl attaches to this chip, so the macOS trace is the only reference.
The trace is not in this repository. Point `TRACES` at a checkout of the traces repository.

## What it does

1. `decode.sh` decodes the attach trace with `b43trace bus.mmio2ops --format qemu-vfio` (b43-next-trace-tools).
2. `window.py` picks the window on the macOS side:
   - start: the first PHY or radio op after the first D11 core reset release (WRAP.WR 0x800, bit 0 clear);
   - end: the op before the first MAC enable (MAC.MCTRL bit 0 set).
3. `../unit/ac_trace full macbook` runs our bring-up, with reads served from the trace (`AC_READ_ORACLE`), channel 40, 20 MHz.
4. `cut_port.py` cuts our trace at our first MAC enable, so both sides end at the same point.
5. `../unit/cmp_skip.py --bus --rmw` scores the two streams, once on all ops (raw) and once on PHY and radio ops only.
6. `overlap.py` counts the overlap without order: registers both sides write, (register, value) pairs, and registers only one side writes, per address block.
7. `phases.py` splits the whole attach trace at core resets and MAC enable changes.

Run:

    TRACES=... TRACE_TOOLS=... ./gates.sh --min-block 8 --gap-tol 2

Only counts and scores are printed.

## Conditions

| Parameter | macOS trace | Our run | Source |
|---|---|---|---|
| Chip | 0xaa52 rev 1 | bcm43602 profile | CC ID read, op #95 |
| PHY | AC rev 18 | rev 18 | PHY version read, op #8593 |
| Radio | 2069 rev 7 | 2069 rev 7 | radio id reads, ops #8683-8684 |
| Channel | 2.4 GHz ch1, 20 MHz | ch1, 20 MHz | chanspec 0x1001, op #17242 |
| SROM | rev 12, 512 words; the trace holds words 256-511 only | 512 words read from the card, MAC words zeroed (not in the repo) | CC reads 0xa00-0xbff |
| Board files | loaded by the driver | `bcm43602_min` FEM and TX gain tables | `B43_FW_DIR` |

## Equivalence result (2026-12-11, `equiv.py`)

Invariant set: 513 registers whose last value is the same in all 8 macOS init phases.

| Run | Equal | Different | Missing | Same write sequence |
|---|---|---|---|---|
| bcm43602 profile, no SROM | 205 | 92 | 216 | 166/303 |
| bcm43602 profile, 512-word SROM and board files | 233 | 72 | 208 | |

These rows count plain writes only, with PHY 0x0010 in the state. From #71, `equiv.py` replays masked writes (MOD, OR, AND) with a written-bits mask, leaves PHY 0x000d-0x0011 out, and compares table cells. On the 512-word SROM run (8 phases, 508 invariant registers):

| Count | Equal | Equal in written bits | Different | Missing |
|---|---|---|---|---|
| Plain writes only | 242 | | 58 | 208 |
| With masked writes | 253 | 76 | 73 | 106 |
| Table cells (1186 invariant) | 1006 | | 148 | 32 |

The per-register sequence comparison is gone from `equiv.py`. Register order is out of scope of #71.

With the 512-word image femctrl is 2 and the femctrl==2 branch runs (#66). PHY 0x00ec-0x00f5 still differ from macOS. They do not depend on femctrl.

Trace: attach, macOS 12.7.4 (21H1123), Wi-Fi driver bundle 1400.1.1. Window: ops 8683 to 29571.

## Public-data baseline (`make_inputs.sh`)

`make_inputs.sh` builds the `equiv.py` inputs from public data only and runs `equiv.py --wl`:

    GATE_TMP=DIR sh make_inputs.sh TRACES_CHECKOUT [TRACE_TOOLS_CHECKOUT]

- Vendor ops: the macOS attach trace, decoded by `decode.sh`.
- SROM: `srom_public.py` takes words 256-511 from the trace (CC reads 0x0a00-0x0bff) and writes them as a 512-word image with words 0-255 zero.
- Ranges: the 8 init phases, the `phases.py` rows that begin at "reset off" and have radio ops.
- Port trace: `../unit/ac_trace full bcm43602`, 2.4 GHz channel 1, 20 MHz, reads from the trace, cut at our first MAC enable. No board files (`B43_FW_DIR` is empty).
- wl: the four 2.4 GHz 20 MHz BCM4360 rev 3 captures `cold-2g20`, `hot-2g20`, `cold-2g20-sta`, `hot-2g20-sta`.

Result (2026-12-11), 508 invariant registers:

| Count | Equal | Equal in written bits | Different | Missing |
|---|---|---|---|---|
| Registers | 247 | 74 | 72 | 115 |
| Table cells (1186 invariant) | 643 | | 118 | 425 |

wl: M==W 214, M!=W 77, W-varies 28, W-none 189. M==W with the port different 39, missing 25.

Limit: without the board files, `op_init` returns -2 at its entry (the 5 GHz TX gain file does not load). `mode_init`, `tables_init` and `init_regs` do not run. The ADC words 0x033a-0x0349 then take the warm-cycle values. So this baseline does not test the values that `op_init` writes.

## Grid of four channels and widths (`run_grid.py`, 2026-12-17, #128)

The references are the four `vfio-sta-*` captures of the traces repository at commit `58a3749`. The port runs once for the init stage and once for each channel move. Both sides end at the first MAC enable after the stage.

    python3 build_ac_trace.py            # in a job, AC_TRACE goes to $AJOB_OUT_DIR
    python3 run_grid.py BOARD_DIR --bin AC_TRACE --out DIR [--fw DIR]

As jobs, the trace match (`run_trace_match.py`) is two jobs (#182):

1. Build job: `uv run test/phy_ac/build_ac_trace.py`, kind `build`, on the build host (kang-pc-arch). An arm sets `AC_EXTRA_CFLAGS` on this job. The run job does not build, so the variable has no effect there.
2. Run job: `uv run test/phy_ac/run_trace_match.py` on mbp with `--input-job <build job>`. It reads `ac_trace` from `$AJOB_IN_DIR`.

Without an input build job, `run_grid.py` stops with exit 2 and a stderr line that names the missing `ac_trace` path.

A register or cell counts only when its last value is the same in all macOS samples of the stage.

With board files:

| Stage | Samples | Registers | Equal | Equal in written bits | Different | Missing | Cells equal | Cells different | Cells missing |
|---|---|---|---|---|---|---|---|---|---|
| init | 58 | 508 | 286 | 76 | 58 | 88 | 1006 | 145 | 32 |
| ch6, 20 MHz | 4 | 504 | 296 | 77 | 36 | 95 | 1062 | 500 | 32 |
| ch40, 40 MHz | 1 | 529 | 259 | 76 | 100 | 94 | 1259 | 375 | 32 |
| ch36, 80 MHz | 5 | 486 | 265 | 75 | 55 | 91 | 1263 | 365 | 32 |
| ch149, 80 MHz | 10 | 482 | 261 | 75 | 55 | 91 | 1256 | 372 | 32 |

Without board files the register counts of every stage are the same. In the init stage 625 cells are equal and 526 are different.

`scope.tsv` in the output folder has one row for each register that differs. Registers by scope:

| Scope | Different | Missing |
|---|---|---|
| every stage in which the register counts | 28 | 92 |
| 5 GHz stages only | 33 | 2 |
| 80 MHz stages only | 0 | 0 |
| init only | 26 | 0 |
| ch40, 40 MHz only | 28 | 0 |
| ch6, 20 MHz only | 0 | 4 |
| other | 14 | 0 |

### Late registers (#193)

A missing register or cell gets a late class from the full port trace.
The late part starts at our first MAC enable. It stops where `ac_trace` takes the interface down.

| Class | Meaning |
|---|---|
| late-equal | The port writes the macOS value after the cut. |
| late-equal-written-bits | The port writes some bits after the cut, and those are equal. |
| late-different | The last value that the port writes after the cut is different. |
| never | The port does not write it before the interface down. |

- The run prints two match rates for each stage: in time, and with late.
- The rate with late adds only late-equal and late-equal-written-bits.
- `late.tsv` has one row for each missing register. `scope.tsv` and the classes in time do not change.

### Time-dependent values (#220)

Some values change from run to run, for example a calibration result. The run prints a second set of rates without them.

- A register or cell is time-dependent when it changes between macOS samples of one stage.
- It is then left out of every stage, also where it did not change.
- A stage with one sample is printed as `reference only`.

Job 16692:

| Stage | Samples | Registers left out | Register rate, in time | Before | Cells left out | Cell rate | Before |
|---|---|---|---|---|---|---|---|
| init | 58 | 63 | 324/445 = 72.8% | 71.7% | 9 | 997/1174 = 84.9% | 85.0% |
| ch6, 20 MHz | 4 | 51 | 342/453 = 75.5% | 74.4% | 12 | 1050/1582 = 66.4% | 66.6% |
| ch36, 40 MHz | 1 | 76 | 299/453 = 66.0% | 63.7% | 84 | 1178/1582 = 74.5% | 75.6% |
| ch36, 80 MHz | 5 | 33 | 329/453 = 72.6% | 70.4% | 75 | 1191/1585 = 75.1% | 76.1% |
| ch149, 80 MHz | 10 | 29 | 329/453 = 72.6% | 70.1% | 75 | 1187/1585 = 74.9% | 75.7% |

A calibration result that is the same in all samples stays in the rate. The captures cannot show it.

### Repeated accesses (#224)

A polling loop reads a register until the chip is ready. The number of reads depends on the speed of the chip and of the capture, not on the driver.

- The match rates do not depend on the number of polling reads. `equiv.py` builds the state from writes, and only the last written value counts.
- A capture can hold repeated chip starts. `grid.py` cuts each start out as its own sample, so repeated starts do not mix. A value that differs between them is time-dependent.
- The order score (`cmp_skip.py`) does not merge polling loops. Reads are part of its streams, so a different number of polling reads can lower that score.

An order comparison must first replace each polling loop with one entry: the register and the last value. The number of reads is kept as a note and is not compared. These repeats are not polling loops and must stay:

- reads of a table or memory data port, where each read gives the next cell;
- reads that clear a status or take an entry from a queue;
- repeats with a write in between, which can be a retry or a calibration round.

Limit: the samples of a stage come from few boots. A value that changes only from boot to boot can look invariant here.

Limits:

- The 40 MHz stage has one sample. Every register counts as invariant there, also one that changes from run to run. So its 100 different registers are an upper bound, and the 28 registers of "ch40 only" are not proven differences.
- A difference from macOS is not by itself a fault. A fix needs a measurement on the device.
- The captures hold no values for the redacted accesses, so those are not compared.

## Arm module arguments on the device (`load_arm_args.py`, #157)

In `scripts/bcm43602/run-grid.sh`, an arm item `make:NAME` names a maker.
NAME is one of `tpc80`, `r08ec`, `r33`, `clip`, `lpf49`, `afe728`, `ana`, `regrst`, `r176`, `chset1`, `chset2`, `chset4`, `r3c`.
Example: `GRID='a=/b=make:tpc80'`.

- At load time on mbp, `probe-step3.sh` runs `make_NAME_arg.py` on the public captures.
- It adds the printed `name=value` to the `insmod` line. No file or log line holds the value.
- `module_args.txt` and `grid.txt` show only the maker names.
- After the load, the tool reads `/sys/module/b43_next/parameters/<name>`.
- `speed.txt` gets `arm_arg <name>: pass` or `fail`. A fail adds `arm_valid: no`, and the run is invalid.
- After association and after the speed test, the tool reads the registers of all arms on the chip. `speed.txt` gets one `arm_chip <name> on|off` line for each arm.
- `arm_chip lpf49 off ...: note` means that radio 0x0049, 0x0249 and 0x0449 already have the capture value without the arm. It does not make the run of another arm invalid. Such a run is not an arm A of #143. With `afe728` on, the note means that the radio registers follow PHY 0x0728, 0x0928 and 0x0b28 bits 13:11.
- `ana` (#175) is an array argument of 18 words. The check compares each element, because sysfs shows them in decimal. `arm_chip ana off ...: note` means that the chip already has the 13 words without the arm.
- `run_trace_match.py --ana-reset` runs the trace match with this arm on.
- `regrst` (#176) is an array argument of 10 words, one for each register. `arm_chip regrst off ...: note` means that the chip already has the 10 words without the arm.
- `r176` (#176) is an array argument of 2 words of PHY 0x0176. The chip check compares bits 1 and 5 with the 5 GHz 80 MHz word, so it needs a 5 GHz 80 MHz link.
- `run_trace_match.py --reg-reset` and `--r176` run the trace match with these arms on.
- `chset1` (PHY 0x1749), `chset2` (0x0363 and 0x16db) and `chset4` (0x0d32) are the groups of one array argument (#177). An arm can have more than one, for example `GRID='a=/b=make:chset1,make:chset2,make:chset4'`. `make_chset_arg.py` runs once for them, and the argument has the group bits 1, 2 and 4 first.
- The chip check of `chset2` and `chset4` compares with the words of 5 GHz and 80 MHz, so it needs a 5 GHz 80 MHz link. `arm_chip chset... off ...: note` means that the chip already has the words without the arm.
- `run_trace_match.py --chan-setup` runs the trace match with the three groups on, `--chan-setup 4` with one group.
- `r3c` (#178) sets bit 1 of radio 0x003c, 0x023c and 0x043c. The argument is 1 and holds no captured word. `arm_chip r3c off ...: note` means that the chip already has the three bits without the arm.
- `run_trace_match.py --radio-3c` runs the trace match with this arm on.
- The #179 arm has no maker. Use `bcm43602_txpwr_radio_65d=1` in the grid and `run_trace_match.py --radio-65d`. It sets radio 0x065d bits 13:12 on 2.4 GHz only, as macOS does, so it has no effect at 80 MHz.
- The #166 arm has no maker. Use `bcm43602_reset_init_macos=1` in the grid and `run_trace_match.py --reset-init`. It runs the PHY rev 1 write of 0x0026.
- The #167 arm has no maker. Use `bcm43602_phy0020_macos=1` in the grid and `run_trace_match.py --phy0020`. It writes PHY 0x0020 in the reset register block.
- The #229 arm has no maker. Use `bcm43602_lut80=1` in the grid and `run_trace_match.py --lut80`. At 80 MHz it builds the tables 0x40, 0x60 and 0x80 from the 80 MHz coefficients of the SROM.

- `speed.txt` also gets `chip_clear phy_0460` and `chip_clear phy_0410` at the same two times (#146). `pass` means that no bit of the register is set. `fail` means that a bit is set.
- The `chip_clear` lines do not depend on the arms. A `fail` is a finding about the register and does not make the run invalid. `note (no read)` means that the tool did not get a value.

## Registers with a read side effect (`probe_read_effect.py`, #227)

With `PROBE_READ_EFFECT=1`, `probe-step3.sh` runs this tool after association and before any test traffic. It needs the debugfs build.

- The registers are those that macOS reads in the idle phase of the four captures.
- It reads each register in 50 pairs with no wait and 50 pairs with a wait of 10 ms.
- The classes are `clears` (a read takes the value), `moves` (the chip changes it), `stable` and `undecided`.
- It never reads the TX status queue (REG 0x0170 to 0x017c), because a read takes an entry that the driver needs.
- `read-effect.tsv` has one row for each register, with the class and the counts. It has no value.

Result on the device (2026-12-19, job 16723, channel 36, 80 MHz, 281 registers):

| Class | Registers |
|---|---|
| clears | 0 |
| moves | 14: REG 0x0180 and 0x0230, PHY 0x0520, and 11 shared memory cells |
| stable | 88 |
| undecided (all reads zero) | 179 |

- No register on the list has a read side effect. The known one is the TX status queue, which was not read here.
- In the macOS idle captures, REG 0x0170 and 0x0178 of that queue go to zero at the next read. They have 9 and 6 reads.
- Only the clock, REG 0x0180, changes between two reads with no wait.
- The shared memory moves: 0x010c, 0x010e, 0x0110, 0x012a, 0x012e, 0x015c, 0x0308, 0x030c, 0x0310, 0x076c, 0x0778.

Limits:

- A register that is zero in all reads is not decided. A side effect shows only when there is something to clear.
- The time for one register is about 0.5 s. A slower change looks stable.
- Our driver loads another microcode than macOS, so a shared memory cell can have another meaning.

## Bits that read back clear (`READS_BACK_CLEAR` in `equiv.py`, #146)

The port trace has the mask operation of a masked write, not the word that the chip gets.
So the model kept bits that the chip reads back clear, and two registers were "different" only in the model.
The model now clears these bits after each write, in every source:

| Register | Mask | Evidence |
|---|---|---|
| PHY 0x0460 | 0x0003 | clear in 1139 of 1139 macOS reads, and after each start and stop in 187 captures of the fork |
| PHY 0x0410 | 0x0077 | clear at the first read after the write in 193 of 193 inits of the fork. macOS does not read it |

- All other bits of the two registers still count. A difference in them is "different".
- Limit: the chip reads of the fork are from channel 1 at 20 MHz. For the fork at 80 MHz the table is an inference until a run has `chip_clear` lines from an 80 MHz channel.
- The result tables in this file are from before this table.

## Why the order score is low

- The macOS driver is not wl. Our code follows wl's order (it is scored against the D6220 wl captures in `../unit`).
- The macOS driver runs the full PHY init 8 times in attach (about 17000 ops each), with core resets between. The window holds the first one.
- So a low order score here does not by itself mean wrong values. The overlap counts move when values or missing blocks are fixed.

## Open questions

- Can this trace be the reference for the BCM43602?
- Which number should a PR show: the order score, the overlap counts, or both?
- In which form should the trace be shared: whole, an excerpt per PR, or scores only?
