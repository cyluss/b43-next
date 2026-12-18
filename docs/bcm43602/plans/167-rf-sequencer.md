# Plan: PHY register 0x0020 on PHY rev 18 (#167)

This plan is for the RF sequencer group of `docs/bcm43602/proof/register-groups.md` (#161).
It gives register addresses and function names only. It gives no captured register values.

## Finding

- #161 lists PHY 0x0020 as missing in every trace stage of job 16213. The table names it `B43_PHY_AC_RF_SEQ_RST2RX`.
- That name is not a register address. In `phy_ac.h`, `B43_PHY_AC_RF_SEQ_RST2RX` is a trigger bit (force_rfseq command 2) for `B43_PHY_AC_RF_SEQ_TRIG` (0x402). Its value is 0x0020. The #161 lookup matched the value, not an address.
- The fork uses this bit in `b43_phy_ac_force_rf_sequence()`. It sets bit 0x0020 in 0x402 and waits on 0x403. Callers: `b43_phy_ac_rxiqcal_setup()` and the block A of the cal restore step (phy_ac.c, near the `cal_040f_saved` write). So the RST2RX command already runs. It is a write to 0x402, not to 0x0020.
- No code in `phy_ac.c` writes PHY address 0x0020. `phy_ac.h` has no name for that address. The function of PHY 0x0020 is not known.
- So the fork does not write 0x0020 because nobody mapped that address to a step. The RF sequencer group label is probably wrong (estimate, n=1 name lookup).

## Change for arm B

- Module parameter `bcm43602_phy0020_macos` (uint, default 0 = arm A, no change). Bit 0 is the enable bit.
- It applies only on chip 0xaa52 PHY rev 18.
- Arm B writes PHY 0x0020 once, in the trace stage where macOS writes it, with the value that the trace match source gives. The value goes into the C file from the trace source at implementation time, not into this plan.
- The stage and the write position (before or after which fork step) come from the macOS trace order around the 0x0020 write. The implementer reads the neighbour registers in the trace to find the step. If the neighbours are 0x0026 or 0x0042 (reset init or channel switch), the write goes next to that step.
- The compile flag `B43_PHY0020_MACOS_DEFAULT` sets the start value of the parameter. The trace harness uses it to run with the arm on.
- Unit self-test `b43_phy_ac_phy0020_selftest` in the capdiff flow of `make -C test/unit check`. Cases: parameter 0 writes nothing to 0x0020. Parameter 1 on chip 0xaa52 rev 18 writes 0x0020 once. Parameter 1 on another chip id or PHY rev writes nothing. Default value is 0.

## Hypotheses

| hypothesis | trace match of 0x0020 (arm B) | download and upload at 80 MHz, arm B against arm A |
|---|---|---|
| H1: 0x0020 is a PHY control register that macOS sets for rev 18, and the missing write leaves RX or TX in a worse mode at 80 MHz | equal, in the same stage | upload or download up by 5 % or more |
| H2: 0x0020 is a register whose reset value already equals the macOS value, or a register the 80 MHz data path does not read | equal, in the same stage | upload and download within the run-to-run spread |
| H3: the write is in the wrong stage or order for the fork, and it disturbs a later step | equal value but different stage, or other registers start to differ | upload or download down by 5 % or more, or association fails |

- Trace match first. Count 0x0020 as equal, equal in written bits, or different, per stage. Also count the registers that were equal in arm A and differ in arm B.
- Grid: arm (A off, B on) x 80 MHz block (36-48, 149-161 if the AP supports it) x 3 repetitions, A and B alternate. 12 runs, or 6 runs with one block.
- Measure: download and upload median per run, AP TX retries.

## Commands

Trace match with the arm on. Build job (build host, not mbp):

    env AC_EXTRA_CFLAGS=-DB43_PHY0020_MACOS_DEFAULT=1 uv run test/phy_ac/build_ac_trace.py

Then the trace match job on its output, as for job 16213 (input of the build job):

    env AC_EXTRA_CFLAGS=-DB43_PHY0020_MACOS_DEFAULT=1 uv run test/phy_ac/run_trace_match.py

The build must start from a clean `test/unit/build`. The Makefile does not rebuild on a flag change.

Device grid (kind hw, on mbp). Arms alternate inside one job: a, b, a, b, a, b.

    acoord job submit --kind hw --label 167-phy0020-grid --cleanup "bash scripts/bcm43602/cleanup-step1.sh" -- env AP_ADDR=TEST_AP_ADDR STA_ADDR=TEST_STA_ADDR/24 GRID=a1=/b1=bcm43602_phy0020_macos=1/a2=/b2=bcm43602_phy0020_macos=1/a3=/b3=bcm43602_phy0020_macos=1 bash scripts/bcm43602/run-grid.sh

TEST_AP_ADDR and TEST_STA_ADDR are the AP and station addresses of the 77 test network (from the test AP tool). This file does not hold them.
Run it once per 80 MHz block. The AP channel is set before each job with the test AP tool. If the AP does not support 149-161 at 80 MHz, run only 36-48 and write that in the result.

## Proof that the change arrived on the chip

1. Check `/sys/module/b43_next/parameters/bcm43602_phy0020_macos`: 0 in arm A, 1 in arm B (`load_arm_args.py check_words`).
2. In each run, `scripts/bcm43602/phy-readback.sh` reads PHY 0x0020 after association. Pass: arm B is equal to the trace match result. Record pass or fail, not the value.
3. If arm A reads the same as arm B, the write changes nothing on the chip. Then the grid tests nothing. Record this as H2 support and do not count a speed difference.
4. A run without this readback, or with a readback that does not match its arm, is not valid and is not counted.

The driver write and its debug log are not proof of arrival.

## Refutation conditions

- H1 is refuted when arm B is not 5 % or more over arm A in upload and download median in every tested block.
- H2 is refuted when the arm A readback differs from arm B and the arms differ by more than the run-to-run spread in any tested block.
- H3 is refuted when 0x0020 matches in the same stage, no other register starts to differ, and no arm B run is 5 % or more under arm A.
- If none is refuted, the grid has too few runs. Add repetitions in the same grid. Do not change one condition alone.

## Open points

- The #161 table gives 0x0020 the name `B43_PHY_AC_RF_SEQ_RST2RX`. That is a bit value of 0x402, not this address. The table and the issue title need a fix in a separate change (shared doc, not in this plan).
- The stage of the macOS 0x0020 write and its neighbours are not read yet. The implementer reads them from the job 16213 scope before writing code.
- The readback in step 2 needs 0x0020 in the `phy-readback.sh` address list. Check this before the grid.
- 5 % is a planning threshold, not a measured value.
