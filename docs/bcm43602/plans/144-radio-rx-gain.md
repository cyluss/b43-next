# Plan for issue 144: radio RX gain registers at 80 MHz

This plan covers group 3 of `docs/bcm43602/proof/register-groups.md`.
The registers are RAD 0x0033, 0x0233 and 0x0433 (core 0, 1 and 2, stride 0x200).
This file gives bit positions and field names only. It gives no register values.

## 1. Field difference

Sources: the `sta` and `boot` captures of `vfio-sta-5g36-80`, `vfio-sta-5g149-80` and `vfio-sta-5g36-40` in the public traces repository (`bcm43602-rev1/macbook-pro-2015`).
The three cores show the same sequence in every capture.

macOS changes four fields of the register:

| Field | macOS end state |
|---|---|
| [15:12] | bit 15 set, bit 14 clear, bit 13 set, bit 12 clear |
| [8] | set |
| [7:4] | bit 7 set, bit 6 clear, bit 5 set, bit 4 set |
| [0] | set |

Our port on BCM43602 (chip id 0xaa52) ends with these differences (inference from the code, see section 2):

- Field [15:12]: our write sets bit 14 and clears bits 15, 13 and 12. macOS sets bits 15 and 13 and clears bit 14.
- Field [7:4]: our port does not write it. It keeps the value it read before the move. macOS writes it in every move.
- Bits [8] and [0]: our port does not write them. macOS has them set at the second read of each move (see section 3).

The 40 MHz capture has the same fields except bit 4: its last `sta` access has a different bit 4 from both 80 MHz captures (36 and 149 agree). This was found by `make_r33_arg.py`. The earlier text here said the pattern was the same. Job 16213 lists these registers as different in every stage.
The 80 MHz stages are the scope of this issue only.

## 2. Writing functions in `b43-next/phy_ac.c`

| Site | Function | Field | On BCM43602 |
|---|---|---|---|
| phy_ac.c:5260-5264 | `b43_phy_ac_channel_setup` | [15:12] | Not reached. The loop continues before the write when the chip id is 0xaa52 (issue 96 grid 16). |
| phy_ac.c:6049-6055 | `b43_phy_ac_post_noise_shaping_core_transition` | [7:4] | Not reached. The function returns before the write when the chip id is 0xaa52. |
| phy_ac.c:7657-7659 | `b43_phy_ac_pre_init_frontend` | [15:12] | Written. The field gets `B43_ARM_R33_HI`, which is bit 14 only unless the build sets `B43_ARM_96O` or `B43_ARM_86D`. |

No other file writes this register for the AC PHY. Bits [8] and [0] have no write in our port.

The register-groups file names a function `b43_phy_ac_rxgain_aa52` for line 6051. The function at that line is `b43_phy_ac_post_noise_shaping_core_transition`. The register-groups file must be corrected in a later change.

## 3. Where macOS writes the fields (trace order)

Op numbers are from the `sta` capture. Each access is a read followed by a write, core 0 then core 1 then core 2.

| Step | 5g36-80 op | 5g149-80 op | What changes |
|---|---|---|---|
| A | 378505 | 431346 | Field [15:12] is written. Bits 15 and 13 set, bit 14 clear. Same step as our phy_ac.c:7657 site (the #86 H3 loop). |
| B | read at 389938 | read at 442765 | Bits [8] and [0] are set when this read occurs. No RAD 0x?33 write is in the capture between step A and this read. The writer is not known (open point 1). |
| C | 390680 | 443507 | Field [7:4] is written. Bits 7, 5 and 4 set, bit 6 clear. Our core-transition site is at the same step (phy_ac.c:6051). |
| D | 391076 and later | 443903 and later | Read and write of the same value. No field changes. |

Steps A to D repeat for each channel move in `boot` and `sta`, also in the 40 MHz capture.

## 4. Hypotheses (from the issue)

| Hypothesis | Arm A | Arm B |
|---|---|---|
| H1: the front-end gain is wrong at 80 MHz | lower RX signal report, lower download | RX signal report up by 2 dB or more, download up |
| H2: the difference has no effect | same as B | same as A |

Grid: arm x 80 MHz channel (36-48 block, 149-161 block) x 3 repetitions, 12 runs.
Measure: download median, RX signal per chain, RX rate.

## 5. Arm B change

Arm A is the driver as now. Arm B is a build flag. It changes these writes on BCM43602 only:

1. phy_ac.c:7657 (`b43_phy_ac_pre_init_frontend`): field [15:12] gets bit 15 and bit 13 set and bit 14 clear. The existing flag `B43_ARM_96O` already selects this field state. Arm B can reuse it.
2. phy_ac.c:6051 (`b43_phy_ac_post_noise_shaping_core_transition`): on a 5 GHz bonded channel, do not return early. Write field [7:4] with bit 7, bit 5 and bit 4 set and bit 6 clear. Also set bits [8] and [0] in the same write. The current non-0xaa52 code sets a different [7:4] state (bits 7 and 6). Arm B must not use that state.

Implementation: module parameter `bcm43602_r33_macos` (uint, default 0 = arm A, no change), the pattern of `bcm43602_tpc80_macos` (#142) and `bcm43602_r08ec_macos` (#148).

- Bit 16 is the enable. Bits 15:0 hold the fields in register position: [15:12], [8], [7:4] and [0]. The arm applies on chip 0xaa52 with PHY rev 18 only.
- Item 1: with the arm on, the pre-init front-end write takes field [15:12] from the parameter in place of `B43_ARM_R33_HI`. No build flag is needed.
- Item 2: with the arm on and on 5 GHz at 80 MHz only (bit 4 differs at 40 MHz), the core transition after noise shaping does one read-modify-write per core of bits 8, 7:4 and 0 from the parameter, before its early return on this chip. It does not use the other-chip [7:4] state. A build with `B43_ARM_96G16B` skips this block.
- `test/phy_ac/make_r33_arg.py BOARD_DIR` prints the argument from the public captures to stdout. It takes the last read or write of the three registers in the `sta` stage of each 5 GHz 80 MHz capture. It exits 1 if the fields are not the same on all three cores in every such capture. No file stores the value.
- The pure helpers have a self-test in the capdiff flow of `make -C test/unit check`.

## 6. Proof that the change arrived on the chip

Before the hardware grid:

- Load the module with the line from `make_r33_arg.py`. Read `/sys/module/b43/parameters/bcm43602_r33_macos` and check that it equals the printed argument (compare in the job, do not write the value).
- Run `acoord job run trace-match` on the arm B build. The 80 MHz rows of RAD 0x0033, 0x0233 and 0x0433 must be "equal". If one is not equal, compare its fields [15:12], [8], [7:4] and [0] one at a time.

In each hardware run:

- After association and before the download, read RAD 0x0033, 0x0233 and 0x0433 from the chip through the driver's radio read. Read again after the download.
- Write the fields [15:12], [8], [7:4] and [0] of each read to the run folder.
- Arm B is valid only when every field of the three cores equals the macOS end state in section 1, in both reads.
- Arm A is valid only when its fields equal the arm A state of section 1.
- A run that does not pass this check is invalid. It does not count for H1 or H2.

## 7. Refutation conditions

- H1 is refuted when arm B is not 2 dB or more above arm A in RX signal report in both channel blocks.
- H2 is refuted when arm A and arm B differ by more than the run-to-run spread of the 3 repetitions, in download median or RX signal report.
- If the readback check fails in all arm B runs, the grid is invalid. Neither hypothesis is tested.

## 8. Open points

1. The writer of bits [8] and [0] in macOS is not known. No RAD 0x?33 write is in the capture before step B. A different access path (for example a broadcast core address) is possible. This is not verified.
2. The end state of our port comes from reading the code. The job 16213 log has no per-field output. A trace-match run of arm A with per-field output confirms it.
3. Earlier results on field [15:12] (issues 86 and 96):
   - #86 (`docs/bcm43602/plans/2026-12-13-86-radio-grid.md`): the first read of 0x?33 already differs from macOS in bit 8 on all cores (job 14071). H3 (the [15:12] state is wrong) was moved to #96.
   - #96 grid 4 (`B43_ARM_96O`, builds 14201-14204, runs 14208-14211): the field arrived in 9 of 9 writes, and the pre-init write became equal to macOS. The first difference moved to a later read inside the macOS re-init, in field [15:14]. Equal chip reads stayed at 225 of 280. No throughput was measured. #96 grid 16 found no RAD 0x?33 access in the macOS core transition (jobs 14563, 14566).
   - So the arm B [15:12] write is known to arrive. Whether a later step overwrites it is not known. The read-back check in section 6 answers this.
4. The grid-16 result says macOS has no 0x?33 access in the core transition. Section 3 step C puts the [7:4] write at the same step. The arm writes there anyway. If the trace-match order differs, move the write.
