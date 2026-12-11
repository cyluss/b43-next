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
| SROM | rev 12, board words 0-255 | same image, MAC words zeroed (not in the repo) | CC reads 0xa00-0xbff |
| Board files | loaded by the driver | `bcm43602_min` FEM and TX gain tables | `B43_FW_DIR` |

## Equivalence result (2026-12-11, `equiv.py`)

Invariant set: 513 registers whose last value is the same in all 8 macOS init phases.

| Run | Equal | Different | Missing | Same write sequence |
|---|---|---|---|---|
| bcm43602 profile, no SROM | 205 | 92 | 216 | 166/303 |
| bcm43602 profile, SROM and board files | 232 | 72 | 209 | 189/310 |

The SROM FEM value decodes wrong (femctrl=24, #66), so the femctrl==2 branch does not run yet, and PHY 0x00ec-0x00f5 still differ.

## First result (2026-12-11, void)

Void: this run used the wrong profile (BCM4360: PHY rev 1, radio rev 4) on 5 GHz. The trace is a BCM43602 at 2.4 GHz ch1. Kept for the record only.

Trace: attach, macOS 12.7.4 (21H1123), Wi-Fi driver bundle 1400.1.1. Window: ops 8683 to 29571.

| Score | Matched / union | Wrong value | Only macOS | Only ours |
|---|---|---|---|---|
| raw | 2132 / 29931 = 7.12% | 1290 | 15971 | 8644 |
| PHY+radio | 2637 / 16546 = 15.94% | 1461 | 3788 | 6575 |

0 ops skipped, 0 skip rules. The read oracle served 3747 reads and ran out on no queue.

Overlap without order (PHY and radio writes in the window):

| Measure | Shared | Share of macOS | Share of ours |
|---|---|---|---|
| Registers written | 306 | 57.7% of 530 | 96.2% of 318 |
| (register, value) written | 633 | 49.6% of 1275 | 40.6% of 1558 |

- macOS writes 224 registers that we never write. Most of their writes fall in the radio (37 registers), PHY 0xb00 (20), PHY 0x500 (20, all of the block) and PHY 0x200 (15, all of the block).
- Of the registers both sides write, values never meet in PHY 0x000 (10 of 17), 0x600 (10 of 12), 0x800, 0xa00 and the radio (32).

## Why the order score is low

- The macOS driver is not wl. Our code follows wl's order (it is scored against the D6220 wl captures in `../unit`).
- The macOS driver runs the full PHY init 8 times in attach (about 17000 ops each), with core resets between. The window holds the first one.
- So a low order score here does not by itself mean wrong values. The overlap counts move when values or missing blocks are fixed.

## Open questions

- Can this trace be the reference for the BCM43602?
- Which number should a PR show: the order score, the overlap counts, or both?
- In which form should the trace be shared: whole, an excerpt per PR, or scores only?
