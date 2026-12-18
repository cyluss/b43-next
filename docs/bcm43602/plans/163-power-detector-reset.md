# Plan: power detector on reset block on PHY rev 18 (#163)

This plan is for the power detector on reset group of `docs/bcm43602/proof/register-groups.md` (#161).
It gives register addresses and function names only. It gives no captured register values.

## Finding

- #161 lists 21 PHY registers of this block as missing in every trace stage: 0x0419, 0x05a0, 0x05a1-0x05a9, 0x05ab-0x05ae, 0x05c1, 0x05c6-0x05ca.
- `b43_phy_ac_set_pdet_on_reset` writes the 0x0550 layout only on PHY rev <= 1. On rev >= 2 it logs "block skipped" and writes nothing (phy_ac.c, the `else` branch).
- The rev >= 2 writes exist only in the issue 96 arms: 96L (0x05a1-0x05ca), 96K (0x05a0 bracket of the AFE step) and 96N (0x0419 write-back). These arms are compile-time only and are off in the default build.

## Change for arm B

- Module parameter `bcm43602_pwrdet_reset_macos` (uint, default 0 = arm A, no change). Bit 0 is the enable bit.
- It applies only on chip 0xaa52 PHY rev 18. Then the driver runs the 96L block, the 96K 0x05a0 bracket and the 96N 0x0419 write-back.
- It does not add the 96F write (0x05a0 bit 0 clear) and the 96K radio 0x?2c writes. They are not in the 21 registers, or they are a different step.
- The compile flag `B43_PWRDET_RESET_MACOS_DEFAULT` sets the start value of the parameter. The trace harness uses it to run with the arm on.
- Unit self-test `b43_phy_ac_pwrdet_reset_selftest` (gate cases and default off) is in the capdiff flow of `make -C test/unit check`.

## Hypotheses

| hypothesis | trace match of the 21 registers (arm B) | download and upload at 80 MHz, arm B against arm A |
|---|---|---|
| H1: the missing block leaves the power detector in a bad state, and TX power control at 80 MHz is wrong | 15 or more of 21 are equal or equal in written bits | upload up by 5 % or more, download same or up |
| H2: the block is set up only for a detector that the 80 MHz path does not use | 15 or more of 21 are equal or equal in written bits | upload and download within the run-to-run spread |
| H3: the block order or values do not fit rev 18 | fewer than 15 of 21 are equal | upload or download down by 5 % or more, or association fails |

- Trace match first. Count each of the 21 registers as equal, equal in written bits, or different, per stage.
- Grid: arm (A off, B on) x 80 MHz block (36-48, 149-161 if the AP supports it) x 3 repetitions, A and B alternate. 12 runs, or 6 runs with one block.
- Measure: download and upload median per run, AP TX retries, chip TX power status if readable.

## Commands

Trace match with the arm on. Build job (build host, not mbp):

    env AC_EXTRA_CFLAGS=-DB43_PWRDET_RESET_MACOS_DEFAULT=1 uv run test/phy_ac/build_ac_trace.py

Then the trace match job on its output, as for job 16213 (input of the build job):

    uv run test/phy_ac/run_trace_match.py

The build must start from a clean `test/unit/build`. The Makefile does not rebuild on a flag change.

Device grid (kind hw, on mbp). Arms alternate inside one job: a, b, a, b, a, b.

    acoord job submit --kind hw --label 163-pwrdet-grid --cleanup "bash scripts/bcm43602/cleanup-step1.sh" -- env AP_ADDR=TEST_AP_ADDR STA_ADDR=TEST_STA_ADDR/24 GRID=a1=/b1=bcm43602_pwrdet_reset_macos=1/a2=/b2=bcm43602_pwrdet_reset_macos=1/a3=/b3=bcm43602_pwrdet_reset_macos=1 bash scripts/bcm43602/run-grid.sh

TEST_AP_ADDR and TEST_STA_ADDR are the AP and station addresses of the 77 test network (from the test AP tool). This file does not hold them.
Run it once per 80 MHz block. The AP channel is set before each job with the test AP tool. If the AP does not support 149-161 at 80 MHz, run only 36-48 and write that in the result.

## Proof that the change arrived on the chip

1. Check `/sys/module/b43_next/parameters/bcm43602_pwrdet_reset_macos`: 0 in arm A, 1 in arm B (`load_arm_args.py check_words`).
2. In each run, `scripts/bcm43602/phy-readback.sh` reads 0x05a1-0x05ca and 0x0419 after association. Pass: arm B is equal to the trace match result, arm A is not. Record pass or fail, not the value.
3. A run without this readback, or with a readback that does not match its arm, is not valid and is not counted.

The driver write and its debug log are not proof of arrival.

## Refutation conditions

- H1 is refuted when arm B is not 5 % or more over arm A in upload median in every tested block.
- H2 is refuted when arm A and arm B differ by more than the run-to-run spread of the 3 repetitions in any tested block.
- H3 is refuted when 15 or more of 21 registers match and no arm B run is 5 % or more under arm A.
- If none is refuted, the grid has too few runs. Add repetitions in the same grid. Do not change one condition alone.

## Open points

- The AFE step with the 0x05a0 bracket must run on the rev 18 path. If trace match shows no 0x05a0 write with the arm on, that step does not run there.
- 0x05a0 has a second macOS write (96F, bit 0 clear). The arm does not add it. Trace match shows if 0x05a0 then differs in bit 0.
- 15 of 21 is a planning threshold, not a measured value.
