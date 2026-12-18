# Plan: TX power control fields at 80 MHz (#142)

## Goal

Find whether the TX power control fields that differ from the macOS capture lower the 80 MHz upload.
The registers are group 1 of #140: PHY 0x0070, 0x0071 and 0x1641.

## Field difference (from the public 80 MHz captures)

The source is the last write in each 80 MHz move stage of `vfio-sta-5g36-80` (5 moves) and `vfio-sta-5g149-80` (10 moves).
Each field below has one value in all 15 moves.
This file gives fields and bit positions only, no values.

| Register | Field | Our driver | macOS |
|---|---|---|---|
| 0x0070 | bit 10 | set by `b43_phy_ac_txpwrctrl_program` | never set |
| 0x0070 | bits 15:13, bit 8 | same as macOS | same |
| 0x0071 | bits 7:0 (target power) | our constant | another value |
| 0x0071 | bits 10:8 | same as macOS | same |
| 0x1641 | bits 7:0 | our constant | another value |
| 0x1641 | bits 15:8 | same as macOS | same |

The write order is the same on both sides.
macOS writes 0x1641 while 0x0070 bits 15:13 are clear, then sets them.
macOS writes 0x0071 while 0x0070 bit 15 is clear, then writes 0x0070 bits 11:10.
So arm B changes field values only, not the order.

## Arms

| Arm | Module parameter | Effect |
|---|---|---|
| A | `bcm43602_tpc80_macos=0` (default) | driver as now |
| B | `bcm43602_tpc80_macos=N` | at 80 MHz on core rev 49: 0x0071 bits 7:0 and 0x1641 bits 7:0 take the macOS fields, 0x0070 bit 10 stays clear |

`N` comes from `test/phy_ac/make_tpc80_arg.py BOARD_DIR`.
The tool reads the public captures and prints the module argument to stdout.
It exits 1 if a field is not the same in every 80 MHz move.
The job passes its output on the module load line. No file stores `N`.

## Hypotheses

| hypothesis | arm A: driver as now | arm B: the 80 MHz fields as in the macOS capture |
|---|---|---|
| H1: the difference lowers TX power at 80 MHz | lower AP rx signal and upload | AP rx signal up by 2 dB or more, upload up |
| H2: the difference has no effect on the link | same signal and upload as B | same signal and upload as A |
| H3: the difference keeps TX power control off | the TX power index does not change during the run | the index follows the target |

## Grid

2 arms x 2 80 MHz blocks x 3 repetitions = 12 runs.

| Block | Channel | Width |
|---|---|---|
| 36-48 | 36 | 80 MHz |
| 149-161 | 149 | 80 MHz |

- Order: A and B alternate inside each block (A B A B A B), so drift hits both arms.
- Each run: module load with the arm's parameter and `bcm43602_loopmon_s=1`, association, then iperf3 upload and download.
- Measure: AP rx signal and bitrate, upload median, TX power index.

## Proof that the change arrived on the chip

A run counts only when the chip read back shows the arm.
The `bcm43602_loopmon_s=1` common line reads 0x0070, 0x0071, 0x0072 and 0x1641 once per second.
The core lines read 0x?646 (target) and 0x?649, 0x?64a (index).

| Arm | Read back must show |
|---|---|
| A | 0x0070 bit 10 set; 0x0071 bits 7:0 and 0x1641 bits 7:0 equal the driver constants |
| B | 0x0070 bit 10 clear; 0x0071 bits 7:0 equal bits 7:0 of `N`; 0x1641 bits 7:0 equal bits 15:8 of `N` |

A run whose read back does not match its arm is invalid and is written as invalid.
After the grid, `acoord job run trace-match` on arm B checks that the 80 MHz rows of the three registers are equal.

## Refutation conditions

- H1 is refuted when the arm B AP rx signal is not 2 dB or more over arm A in both blocks.
- H2 is refuted when upload or signal differs between the arms by more than the run-to-run spread inside one arm.
- H3 is refuted when the TX power index moves in arm A during a run.

## Not in this plan

- PHY 0x0646, 0x0846, 0x0a46. They differ in other stages, not at 80 MHz.
- 2.4 GHz, 20 MHz and 40 MHz.
- The other groups of #140.

## Unit test

`make -C test/unit check` runs the `capdiff` self-test.
It checks the arm gate (parameter, core rev 49, 80 MHz) and the field values with the parameter off and on.
