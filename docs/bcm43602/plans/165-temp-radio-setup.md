# Plan: temperature sense radio setup on PHY rev 18 (#165)

This plan is for the temperature sense radio setup group of `docs/bcm43602/proof/register-groups.md` (#161).
It gives register addresses and function names only. It gives no captured register values.

## Result: plan stopped

The assumption of this plan is wrong. The fork already reads the temperature, after its first MAC enable.
The parameter of arm B changes nothing (jobs 16433 and 16320). It is not merged, and there is no device grid.
See `docs/bcm43602/proof/late-writes.md`. The text below is the plan as it was before the test.

## Finding

- #161 lists 18 RAD registers of this group as missing in every trace stage: per core 0x?0e, 0x?24, 0x?25, 0x?5f, 0x?61, 0x?6e (core offset 0x200).
- `b43_phy_ac_tempsense_radio_setup` (phy_ac.c) writes these registers. It saves seven radio registers per core, then does nine masksets on 0x?161, 0x?0e, 0x?17, 0x?15f, 0x?25 and 0x?24. `b43_phy_ac_tempsense_chain` writes 0x?16e and 0x?0e. `b43_phy_ac_tempsense_radio_restore` writes the seven saved registers back.
- 0x?17 is also written, but it is not in the 18 registers. The trace match shows if 0x?17 is in the stock trace.
- The only caller is `b43_phy_ac_tempsense`. Three sites call it:
  1. `b43_phy_ac_op_channel_calibrate`, only if `b43_phy_ac_cal_reads_temp` is true.
  2. `b43_phy_ac_bss_up`, only with `cac_pending` and `b43_phy_ac_cal_reads_temp` true.
  3. The watchdog (`b43_phy_ac_wd_body` with `tempsense` true), only in the sample phase, once every `b43_phy_ac_temps_period` turns, and only when the MAC suspends.
- `b43_phy_ac_cal_reads_temp` returns `phycal_tempdelta != 0` from the SROM. Assumption, not read on the device: this chip's SROM gives 0, so sites 1 and 2 never run. The traced stages stop before the first watchdog tempsense turn (period 10 turns when unprogrammed), so site 3 is not in the trace either. Both points are from reading the code, not from a readback. Step 1 of the arrival check reads them.

## Change for arm B

- Module parameter `bcm43602_tempsense_radio_macos` (uint, default 0 = arm A, no change). Bit 0 is the enable bit.
- It applies only on chip 0xaa52 PHY rev 18. Then `b43_phy_ac_cal_reads_temp` returns true, so `b43_phy_ac_tempsense` runs at sites 1 and 2 as in the stock order. No new write sequence is added. The arm uses the existing setup, chain and restore.
- On other chips and PHY revs the parameter has no effect.
- The compile flag `B43_TEMPSENSE_RADIO_MACOS_DEFAULT` sets the start value of the parameter. The trace harness uses it to run with the arm on.
- Unit self-test `b43_phy_ac_tempsense_radio_selftest` in the capdiff flow of `make -C test/unit check`:
  1. Default: parameter 0, `b43_phy_ac_cal_reads_temp` false with `phycal_tempdelta` 0, no write to the 18 registers.
  2. Parameter 1 on chip 0xaa52 PHY rev 18: the 18 registers are written in the stock order (setup, chain, restore), per wired core.
  3. Parameter 1 on another chip or PHY rev: same as case 1.
  4. After the restore, each of the seven saved registers has the value read at the head (the fake radio returns it).

## Hypotheses

| hypothesis | trace match of the 18 registers (arm B) | download and upload at 80 MHz, arm B against arm A |
|---|---|---|
| H1: the reading is needed. Without it the temperature compensation of TX power or calibration uses a wrong default | 14 or more of 18 are equal or equal in written bits | upload up by 5 % or more, download same or up |
| H2: the setup is a self-restoring measurement. It changes no state after the restore, so only the trace changes | 14 or more of 18 are equal or equal in written bits | upload and download within the run-to-run spread |
| H3: the stock path is another site (for example the watchdog only), or the order or masks do not fit rev 18 | fewer than 14 of 18 are equal | upload or download down by 5 % or more, or association fails, or calibration time per tune up by more than 20 % |

- Trace match first. Count each of the 18 registers as equal, equal in written bits, or different, per stage. Also count the position of the first setup write against the stock stage (channel calibrate, bss-up, watchdog).
- Grid: arm (A off, B on) x 80 MHz block (36-48, 149-161 if the AP supports it) x 3 repetitions, A and B alternate. 12 runs, or 6 runs with one block.
- Measure: download and upload median per run, AP TX retries, time of `b43_phy_ac_op_channel_calibrate` from the debug log.

## Commands

Trace match with the arm on, as job 16300. Build host, not mbp:

    env AC_EXTRA_CFLAGS=-DB43_TEMPSENSE_RADIO_MACOS_DEFAULT=1 uv run test/phy_ac/run_trace_match.py

The build must start from a clean `test/unit/build`. The Makefile does not rebuild on a flag change.

Device grid (kind hw, on mbp). Arms alternate inside one job: a, b, a, b, a, b.

    acoord job submit --kind hw --label 165-tempsense-grid --cleanup "bash scripts/bcm43602/cleanup-step1.sh" -- env AP_ADDR=TEST_AP_ADDR STA_ADDR=TEST_STA_ADDR/24 GRID=a1=/b1=bcm43602_tempsense_radio_macos=1/a2=/b2=bcm43602_tempsense_radio_macos=1/a3=/b3=bcm43602_tempsense_radio_macos=1 bash scripts/bcm43602/run-grid.sh

TEST_AP_ADDR and TEST_STA_ADDR are the AP and station addresses of the 77 test network (from the test AP tool). This file does not hold them.
Run it once per 80 MHz block. The AP channel is set before each job with the test AP tool. If the AP does not support 149-161 at 80 MHz, run only 36-48 and write that in the result.

## Proof that the change arrived on the chip

1. Check `/sys/module/b43_next/parameters/bcm43602_tempsense_radio_macos`: 0 in arm A, 1 in arm B (`load_arm_args.py check_words`, through arm_arg).
2. Record `phycal_tempdelta` and `temps_period` from the SROM once (debugfs). This tests the "site 1 and 2 never run" assumption. Record whether each is zero, not the value.
3. Arm B must show the temperature reading in debugfs (the temperature value is updated by `b43_phy_ac_temp_update` after association). Arm A must show no reading before the first watchdog tempsense. Record pass or fail.
4. The setup is restored at the end, so a readback of the 18 registers after association does not show the arm. The proof is step 3 plus the trace match. A run without step 1 and step 3, or with a result that does not match its arm, is not valid and is not counted.

The driver write and its debug log are not proof of arrival.

## Refutation conditions

- H1 is refuted when arm B is not 5 % or more over arm A in upload median in every tested block.
- H2 is refuted when arm A and arm B differ by more than the run-to-run spread of the 3 repetitions in any tested block.
- H3 is refuted when 14 or more of 18 registers match at the stock stage and no arm B run is 5 % or more under arm A.
- If none is refuted, the grid has too few runs. Add repetitions in the same grid. Do not change one condition alone.

## Open points

- The SROM value of `phycal_tempdelta` on this chip is not read yet. If it is not 0, sites 1 and 2 already run, and the cause of the missing group is elsewhere (stage boundary or the `cac_pending` path). Then the arm changes nothing and the plan must change before the grid.
- The stock trace may hold the group only at the watchdog site. Then arm B puts the writes at the wrong stage, and the trace match shows it as "different stage".
- 0x?17 is written by the setup but is not in the 18 registers. Trace match shows if the stock driver writes it.
- 14 of 18 is a planning threshold, not a measured value.
