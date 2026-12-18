# Plan: channel switch write of PHY 0x0042 on PHY rev 18 (#168)

This plan is for the channel switch group of `docs/bcm43602/proof/register-groups.md` (#161).
It gives register addresses and function names only. It gives no captured register values.

## Finding

- #161 lists PHY 0x0042 as missing in every trace stage of job 16213. It is the only register of this group.
- The fork has one write of 0x0042 in the channel path: a maskset that sets bit 15, near the end of `b43_phy_ac_op_switch_channel` (phy_ac.c:12785 on this branch, 12734 in #161). It follows the IFSCTL1 copy and comes before the last MAC suspend and the `MACFILTER` core site.
- The write has no chip or PHY revision condition. Thus the default build is expected to write it on every switch that reaches the end of the function.
- The function has early exits before that point: the `tuned` check (no change of channel, width, CAC or radar state) returns 0, and the `B43_PHY_AC_REQUIRE_RET` checks (channel state, idle TSSI) return -EINVAL.
- Why the trace has no write is not known. Three causes are possible (read only, not checked):
  1. The trace slice of a stage (`test/phy_ac/run_grid.py`, `find_ranges` per chanspec) ends before this write. The write is in the last part of the function.
  2. The traced switch leaves the function early (a `REQUIRE_RET`, or the `tuned` return).
  3. macOS writes 0x0042 at a different point of the switch, inside the slice, and the fork write is outside the slice.
- Other 0x0042 hits in phy_ac.c are table IDs (LOFT LUT, coefficient table), not PHY register writes.

## Step 0: read the trace before the arm

Before the code change, read the fork trace of job 16213 for the 80 MHz stages:

- Is the `phy-ac: set_channel ... start` line in the slice? Is the `MACFILTER` core site after it in the slice?
- Which `B43_AC_BLOCK` marks are the last in the slice?
- In the macOS slice, which neighbor writes come right before and after 0x0042 (addresses only)?

The answer picks the arm B position. If cause 1 or 3 holds, arm B writes 0x0042 at the macOS position. If cause 2 holds, the early exit is a separate defect. Then this plan stops and a new issue is made.

## Change for arm B

- Module parameter `bcm43602_chsw_0042_macos` (uint, default 0 = arm A, no change). Bit 0 is the enable bit.
- It applies only on chip 0xaa52 PHY rev 18. Then the driver writes the 0x0042 bit 15 set at the macOS position found in step 0, and does not write it a second time at the function end.
- The compile flag `B43_CHSW_0042_MACOS_DEFAULT` sets the start value of the parameter. The trace harness uses it to run with the arm on.
- Unit self-test `b43_phy_ac_chsw_0042_selftest` is in the capdiff flow of `make -C test/unit check`. Cases:
  - parameter 0: the write is at the function end, as today.
  - parameter 1 on 0xaa52 rev 18: the write is at the new position, once.
  - parameter 1 on another chip or PHY revision: as parameter 0.
  - the default value is 0.

## Hypotheses

| hypothesis | trace match of 0x0042 (arm B) | download and upload at 80 MHz, arm B against arm A |
|---|---|---|
| H1: the write arrives after the switch is done, and bit 15 must be set before the post-switch calibrations | equal or equal in written bits in all 80 MHz stages | download or upload up by 5 % or more |
| H2: only the position in the trace differs, the chip state after the switch is the same | equal or equal in written bits in all 80 MHz stages | download and upload within the run-to-run spread |
| H3: macOS writes other bits of 0x0042, or the bit 15 write is wrong at the new position | different | download or upload down by 5 % or more, or association fails |

- Trace match first. Count 0x0042 as equal, equal in written bits, or different, per stage.
- Grid: arm (A off, B on) x 80 MHz block (36-48, 149-161 if the AP supports it) x 3 repetitions, A and B alternate. 12 runs, or 6 runs with one block.
- Measure: download and upload median per run, AP TX retries.

## Commands

Trace match with the arm on. Build job (build host, not mbp):

    env AC_EXTRA_CFLAGS=-DB43_CHSW_0042_MACOS_DEFAULT=1 uv run test/phy_ac/build_ac_trace.py

Then the trace match job on its output, as for job 16213 (input of the build job):

    env AC_EXTRA_CFLAGS=-DB43_CHSW_0042_MACOS_DEFAULT=1 uv run test/phy_ac/run_trace_match.py

The build must start from a clean `test/unit/build`. The Makefile does not rebuild on a flag change.

Device grid (kind hw, on mbp). Arms alternate inside one job: a, b, a, b, a, b.

    acoord job submit --kind hw --label 168-chsw-0042-grid --cleanup "bash scripts/bcm43602/cleanup-step1.sh" -- env AP_ADDR=TEST_AP_ADDR STA_ADDR=TEST_STA_ADDR/24 GRID=a1=/b1=bcm43602_chsw_0042_macos=1/a2=/b2=bcm43602_chsw_0042_macos=1/a3=/b3=bcm43602_chsw_0042_macos=1 bash scripts/bcm43602/run-grid.sh

TEST_AP_ADDR and TEST_STA_ADDR are the AP and station addresses of the 77 test network (from the test AP tool). This file does not hold them.
Run it once per 80 MHz block. The AP channel is set before each job with the test AP tool. If the AP does not support 149-161 at 80 MHz, run only 36-48 and write that in the result.

## Proof that the change arrived on the chip

1. Check `/sys/module/b43_next/parameters/bcm43602_chsw_0042_macos`: 0 in arm A, 1 in arm B (`load_arm_args.py check_words`).
2. In each run, `scripts/bcm43602/phy-readback.sh` reads 0x0042 after association. Pass: bit 15 is set in both arms (both write it). Record pass or fail, not the value.
3. The readback after association cannot tell the arms apart, because both write the same bit. The position is proved by the trace match with the arm on: the write must be inside the slice. A grid without a passing trace match is not counted.
4. A run without the readback, or with a readback that fails, is not valid and is not counted.

The driver write and its debug log are not proof of arrival.

## Refutation conditions

- H1 is refuted when arm B is not 5 % or more over arm A in download or upload median in every tested block.
- H2 is refuted when arm A and arm B differ by more than the run-to-run spread of the 3 repetitions in any tested block.
- H3 is refuted when 0x0042 matches in all 80 MHz stages and no arm B run is 5 % or more under arm A.
- If none is refuted, the grid has too few runs. Add repetitions in the same grid. Do not change one condition alone.

## Open points

- Step 0 is done in part (#165, `docs/bcm43602/proof/late-writes.md`). The full fork trace has the write after the cut at the first MAC enable. Thus cause 2 (early exit) is not the cause. The macOS position is not read yet.
- If step 0 shows cause 2 (early exit), the arm is not the right change. Then a new issue for the early exit replaces this grid.
- Both arms set bit 15, so a throughput effect needs a time window in which the bit matters (H1). If the post-switch calibrations do not read it, H2 is the expected result.
- 5 % is a planning threshold, not a measured value.
