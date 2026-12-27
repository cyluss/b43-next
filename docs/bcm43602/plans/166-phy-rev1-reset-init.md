# Plan: PHY rev 1 reset init writes on PHY rev 18 (#166)

This plan is for the PHY reset init group of `docs/bcm43602/proof/register-groups.md` (#161).
It gives register addresses and function names only. It gives no captured register values.

## Finding

- #161 lists 2 PHY registers of this group as missing in every trace stage: 0x0026 and 0x01ca.
- Both writes are in `b43_phy_ac_set_reg_on_reset` (phy_ac.c). Each has its own `if (dev->phy.rev == 1)` gate.
  - 0x0026: a full write, between the 0x01f2 and 0x0025 writes.
  - 0x01ca: a maskset that clears bit 12, after the `B43_PHY_AC_RFCTL1` write and before `b43_phy_ac_reset_cca`.
- Why rev 1 only: the function comment says rev 1 is "the only verified rev". The block comes from router captures (capture-ref lines in the comment), and these chips are PHY rev 1. No rev 18 source was used for the gate. So the gate records what was verified, not a known rev 18 difference.
- The other rev 1 gate in this block (`B43_PHY_AC_REG_TBL_WRITE_GATE` bits 5:2) is not in the 2 registers. The arm does not change it.

## Result of the trace match

- Job 16647 ran the arm with both writes. 0x0026 became equal in all five stages. 0x01ca became different in all five stages.
- macOS writes 0x01ca at the same place, but bit 12 is set before and after each write. The rev 1 write clears it.
- So H3 applies to 0x01ca. The arm writes 0x0026 only. The text below is the plan before this result.

## Change for arm B

- Module parameter `bcm43602_reset_init_macos` (uint, default 0 = arm A, no change). Bit 0 is the enable bit.
- It applies only on chip 0xaa52 PHY rev 18. Then the driver runs the 0x0026 write and the 0x01ca bit 12 clear at the same place in the sequence as on rev 1.
- The arm uses the rev 1 write as it is. If trace match shows a different 0x0026 value on macOS, the value is a follow-up issue, not this arm.
- The compile flag `B43_RESET_INIT_MACOS_DEFAULT` sets the start value of the parameter. The trace harness uses it to run with the arm on.
- Unit self-test `b43_phy_ac_reset_init_selftest` is in the capdiff flow of `make -C test/unit check`. Cases:
  - parameter 0, chip 0xaa52 rev 18: gate off.
  - parameter 1, chip 0xaa52 rev 18: gate on.
  - parameter 1, other chip or other rev (not 1): gate off.
  - rev 1: writes run with the parameter at 0 or 1 (no change to rev 1).
  - default value is 0 without the compile flag.

## Hypotheses

| hypothesis | trace match of the 2 registers (arm B) | download and upload at 80 MHz, arm B against arm A |
|---|---|---|
| H1: macOS sets these 2 registers on rev 18 the same way, and their absence changes RX/TX control state at 80 MHz | 2 of 2 equal or equal in written bits | download or upload up by 5 % or more |
| H2: macOS sets them the same way, but a later step overwrites them or the bits have no effect at 80 MHz | 2 of 2 equal or equal in written bits | download and upload within the run-to-run spread |
| H3: rev 18 needs other values or another place in the sequence | 0 or 1 of 2 equal | download or upload down by 5 % or more, or association fails |

- Trace match first. Count each of the 2 registers as equal, equal in written bits, or different, per stage.
- Grid: arm (A off, B on) x 80 MHz block (36-48, 149-161 if the AP supports it) x 3 repetitions, A and B alternate. 12 runs, or 6 runs with one block.
- Measure: download and upload median per run, AP TX retries.

## Commands

Trace match with the arm on. Build job (build host, not mbp):

    env AC_EXTRA_CFLAGS=-DB43_RESET_INIT_MACOS_DEFAULT=1 uv run test/phy_ac/build_ac_trace.py

Then the trace match job on its output, as for job 16213:

    env AC_EXTRA_CFLAGS=-DB43_RESET_INIT_MACOS_DEFAULT=1 uv run test/phy_ac/run_trace_match.py

The build must start from a clean `test/unit/build`. The Makefile does not rebuild on a flag change.

Device grid (kind hw, on mbp). Arms alternate inside one job: a, b, a, b, a, b.

    acoord job submit --kind hw --label 166-reset-init-grid --cleanup "bash scripts/bcm43602/cleanup-step1.sh" -- env AP_ADDR=TEST_AP_ADDR STA_ADDR=TEST_STA_ADDR/24 GRID=a1=/b1=bcm43602_reset_init_macos=1/a2=/b2=bcm43602_reset_init_macos=1/a3=/b3=bcm43602_reset_init_macos=1 bash scripts/bcm43602/run-grid.sh

TEST_AP_ADDR and TEST_STA_ADDR are the AP and station addresses of the 77 test network (from the test AP tool). This file does not hold them.
Run it once per 80 MHz block. The AP channel is set before each job with the test AP tool. If the AP does not support 149-161 at 80 MHz, run only 36-48 and write that in the result.

## Proof that the change arrived on the chip

1. Check `/sys/module/b43_next/parameters/bcm43602_reset_init_macos`: 0 in arm A, 1 in arm B (`load_arm_args.py check_words`).
2. In each run, `scripts/bcm43602/phy-readback.sh` reads 0x0026 and 0x01ca after association. Pass: arm B is equal to the trace match result in the written bits, arm A is not. Record pass or fail, not the value.
3. If arm A and arm B read back the same, a later step overwrites the registers. Then the run is not valid for H1 against H2, and the result says so.
4. A run without this readback, or with a readback that does not match its arm, is not valid and is not counted.

The driver write and its debug log are not proof of arrival.

## Refutation conditions

- H1 is refuted when arm B is not 5 % or more over arm A in download or upload median in every tested block.
- H2 is refuted when arm A and arm B differ by more than the run-to-run spread of the 3 repetitions in any tested block.
- H3 is refuted when 2 of 2 registers match and no arm B run is 5 % or more under arm A.
- If none is refuted, the grid has too few runs. Add repetitions in the same grid. Do not change one condition alone.

## Open points

- Trace match may show these registers written at a different place in the macOS sequence. The arm keeps the rev 1 place. A place difference is a follow-up.
- The 0x0026 value of the rev 1 write may not be the macOS rev 18 value. Then "equal in written bits" fails for 0x0026, and H3 applies to that register only.
- Whether `phy-readback.sh` reads 0x0026 and 0x01ca now is not checked. It may need the 2 addresses added.
- 5 % is a planning threshold, not a measured value.
