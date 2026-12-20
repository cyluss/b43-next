# BCM43602 module parameters

This page lists each `bcm43602_*` module parameter of this fork.
Each row says which chips it changes and when the parameter goes away.

`test/phy_ac/test_module_parameter_table.py` compares the table with the source.
The test fails in these cases:

- A parameter has no row.
- A row has no parameter.
- The limit, the issue or the removal condition is empty.
- The class is not in the class table.

To add a parameter, add its row in the same pull request.

## Classes

| Class | What ends it |
|---|---|
| fix, confirmed | The new behavior stays on the BCM43602. The parameter goes. Other chips run the old code. |
| test arm, no effect shown | The parameter and its code go. The result stays in the issue. |
| equal to macOS, effect not known | A run shows no harm. The macOS value is then always on, and the parameter goes. |
| diagnostic | The function moves to debugfs or to the debug build. |
| under test | The open question gets a result. The removal condition names it. |

- A fix goes in two steps. First, its default changes to on.
- The parameter goes after a second good run on another day.
- A confirmed fix is limited to core revision 49 or chip 0xaa52.
- "No effect" needs a measurement that can show the effect.
- A mean speed from a run with stalls is not sufficient (#229, #233).

## Parameters

"Applies to" is the condition in the code that uses the parameter.
It does not come from the description text of the parameter.
"Core rev 49" and "chip 0xaa52" both mean the BCM43602 in this driver.

The issue is the one that has the result or the open question. It can be closed.
Numbers with `#` are issues of this fork.

| Parameter | Applies to | Issue | Class | Removal condition |
|---|---|---|---|---|
| `bcm43602_tx` | core rev 49 | #286 | diagnostic | The off value moves to the debug build. The scripts no longer set the parameter. |
| `bcm43602_legacy` | core rev 49 | #286 | diagnostic | The function moves to the debug build. |
| `bcm43602_vht` | core rev 49 | #286 | diagnostic | The off value moves to the debug build. |
| `bcm43602_tx_ampdu_mpdu_count` | core rev 49 | #214, #223 | under test | #223 ends the stop at 32 MPDUs. #214 then selects one count for the default. |
| `bcm43602_tx_ampdu_single_ack` | core rev 49, TX A-MPDU on | #16, #287 | fix, confirmed | #287 removes it and names jobs 13151 and 13152. |
| `bcm43602_tx_ampdu_single_resend` | core rev 49 | #233 | under test | #233 closes with a cause that does not need a second send. The switch then goes. If the second send is the fix, it becomes the default. |
| `bcm43602_tx_mpdu_report` | core rev 49 | #233, #283 | under test | #283 gives one correct report to rate control. That report is then always on, and the switch goes. |
| `bcm43602_tx_resend_report` | core rev 49 | #283 | under test | #283 gives one correct report to rate control. That report is then always on, and the switch goes. |
| `bcm43602_tx_2ss_mcs_max` | core rev 49 | #233 | under test | Two-stream MCS 8 and 9 work at 80 MHz. The limit is then not necessary, and the switch goes. |
| `bcm43602_tx_high_fallback_mcs` | core rev 49 | #233 | under test | Two-stream MCS 8 and 9 work at 80 MHz, or #233 makes a fallback rate the default. The switch then goes. |
| `bcm43602_tx_rate_chain` | core rev 49 | #233 | under test | A run of #233 compares the three values. The best one becomes fixed, and the switch goes. |
| `bcm43602_rx_stats` | core rev 49 for each log line, each chip for the TX A-MSDU counters | #22 | diagnostic | The counters move to debugfs, for core rev 49 only. |
| `bcm43602_rx_lazy_reg_value` | core rev 49 with DMA | #22 | test arm, no effect shown | A pull request removes it. #22 keeps the results of jobs 13251 and 13316. |
| `bcm43602_dma0_irq_mask_stock` | core rev 49 | #22 | test arm, no effect shown | A pull request removes it. #22 keeps the result of job 13316. |
| `bcm43602_tx_amsdu_min_bytes` | each chip that sends A-MSDUs, no chip limit | #22 | under test | A run builds TX A-MSDUs and compares 0 with 1000. Other chips keep the constant 1000. |
| `bcm43602_tx_amsdu_max_count` | each chip that sends A-MSDUs, no chip limit | #22 | under test | A run builds TX A-MSDUs and compares 0 with 5. Other chips keep no limit. |
| `bcm43602_est_pwr_r12` | each chip with SROM revision 12 or higher and 5 GHz sub-band version 5, on 5 GHz | #14, #287 | fix, confirmed | #287 limits the fix to chip 0xaa52. It then removes the parameter and names jobs 13126 and 13131. |
| `bcm43602_tbl11` | chip 0xaa52 | #49, #287 | under test | No confirming run is recorded. The grid of `plans/grid3-prediction.md` decides if the table load stays. |
| `bcm43602_rxgain` | chip 0xaa52 on 5 GHz, `bcm43602_agc_sprom` off | #49 | equal to macOS, effect not known | The grid of `plans/grid3-prediction.md` shows no harm from value 1 or 2. That value becomes fixed. |
| `bcm43602_agc_sprom` | chip 0xaa52 on 5 GHz | #82 | under test | A comparison with the macOS captures of #221 at 5 GHz selects the SROM words or the present words. |
| `bcm43602_afe728` | chip 0xaa52 | #82 | equal to macOS, effect not known | A run at 80 MHz shows no harm against the old value. The default already has the macOS value. |
| `bcm43602_tpc80_macos` | core rev 49 at 80 MHz | #142, #233 | under test | The repeat of the four arms of #229 has a result without stalls. #218 no longer needs the arm. |
| `bcm43602_lut80` | as `bcm43602_est_pwr_r12` and only with it on, at 80 MHz | #229, #233 | test arm, no effect shown | A pull request removes it. #233 keeps the result of job 16810: no change of the signal and of two-stream MCS 8. |
| `bcm43602_r08ec_macos` | chip 0xaa52, PHY rev 18 | #148 | under test | #148 has the grid on channels 149 to 161. #218 no longer needs the arm. |
| `bcm43602_r33_macos` | chip 0xaa52, PHY rev 18 | #144 | under test | #144 has the grid on channels 149 to 161. #218 no longer needs the arm. |
| `bcm43602_clip_macos` | chip 0xaa52, PHY rev 18, 5 GHz at 80 MHz | #145 | under test | #145 has the grid on channels 149 to 161. #218 no longer needs the arm. |
| `bcm43602_lpf49_macos` | chip 0xaa52, PHY rev 18, 5 GHz at 80 MHz | #195 | test arm, no effect shown | A pull request removes it. #195 keeps the read-back of job 16526. |
| `bcm43602_afe728_macos` | chip 0xaa52, PHY rev 18, 5 GHz at 80 MHz | #195, #218 | equal to macOS, effect not known | #218 names the arms that break the radio. A run that saves the success of each rate then shows no harm. |
| `bcm43602_radio_init_3c` | chip 0xaa52, PHY rev 18 | #204 | under test | #204 shows why the bit does not stay on the chip, or closes without a grid. |
| `bcm43602_txpwr_radio_65d` | chip 0xaa52, PHY rev 18, 2.4 GHz | #179 | equal to macOS, effect not known | A run on 2.4 GHz shows that the write arrives and does no harm. |
| `bcm43602_reset_init_macos` | chip 0xaa52, PHY rev 18 | #207, #218 | equal to macOS, effect not known | #218 names the arms that break the radio. A run that saves the success of each rate then shows no harm. |
| `bcm43602_phy0020_macos` | chip 0xaa52, PHY rev 18 | #209, #218 | equal to macOS, effect not known | #218 names the arms that break the radio. A run that saves the success of each rate then shows no harm. |
| `bcm43602_pwrdet_reset_macos` | chip 0xaa52, PHY rev 18 | #163 | equal to macOS, effect not known | A new grid without stalls shows no upload loss of 5 % or more. With a loss, the arm goes. |
| `bcm43602_txcal_rfctl_macos` | chip 0xaa52, PHY rev 18 | #294, #233 | under test | #233 decides H24 with 200 attempts at two-stream MCS 8 in each start. Without an effect, the switch goes. |
| `bcm43602_idle_tssi_macos` | chip 0xaa52, PHY rev 18, 5 GHz | #300, #233 | under test | #233 decides it with the signal at the access point and two-stream MCS 8 at 80 MHz, 200 attempts in each start. Without an effect, the switch goes. |
| `bcm43602_ana_reset_macos` | chip 0xaa52, PHY rev 18, 5 GHz at 80 MHz | #198, #218 | equal to macOS, effect not known | #218 names the arms that break the radio. A run that saves the success of each rate then shows no harm. |
| `bcm43602_reg_reset_macos` | chip 0xaa52, PHY rev 18 | #200 | under test | #200 names the write that stops the association, or closes without a name. |
| `bcm43602_r176_macos` | chip 0xaa52, PHY rev 18 | #200, #218 | equal to macOS, effect not known | #218 names the arms that break the radio. A run that saves the success of each rate then shows no harm. |
| `bcm43602_chan_setup_macos` | chip 0xaa52, PHY rev 18 | #202, #218 | equal to macOS, effect not known | #218 tests group 1 alone and names the arms that break the radio. A run that saves the success of each rate then shows no harm. |
| `bcm43602_txpwr_idx` | core rev 49 | #2, #142 | diagnostic | #142 closes. The function then moves to the debug build. |
| `bcm43602_tx_cores` | core rev 49 | #2, #233 | diagnostic | #233 decides H22, the test of single cores. The function then moves to the debug build. |
| `bcm43602_txant` | core rev 49 | #241, #272 | diagnostic | #241 and #272 close. The function then moves to the debug build. |
| `bcm43602_shm_5d6` | core rev 49 | #2 | diagnostic | It moves to the debug build together with `bcm43602_txant`. |
| `bcm43602_txpwr_field` | core rev 49 | #241 | diagnostic | #241 closes. The function then moves to the debug build. |
| `bcm43602_loopmon_s` | core rev 49 | #2, #233 | diagnostic | #233 closes. The registers then move to debugfs. |
| `bcm43602_txhdr_pwr_ref` | core rev 49 | #2 | diagnostic | A pull request removes it. `bcm43602_txpwr_field=16` gives the same header field. |
| `bcm43602_649_read_point` | core rev 49 | #2 | diagnostic | The read moves to debugfs. |
| `bcm43602_rx_trailer` | core rev 49 | #287 | fix, confirmed | #287 removes it and names job 13040. |

## Parameters that can change another chip

- `bcm43602_est_pwr_r12` is on by default and has no chip limit. Another board with such an SROM gets the new tables.
- `bcm43602_lut80` has the same condition. It is off by default.
- `bcm43602_tx_amsdu_min_bytes` and `bcm43602_tx_amsdu_max_count` have no chip condition.
- Their defaults give the old behavior on each chip: 1000 bytes and no limit of the count.
- `bcm43602_rx_stats` counts TX A-MSDUs on each chip. It writes no register there and prints no line.

## Evidence for the classes

### Fix, confirmed

- `bcm43602_est_pwr_r12`: in job 13131 the upload was 0.70 to 1.27 MB/s with the fix. It was 0.00 to 0.02 MB/s without it.
- Job 13126 gave the same direction for the download. The chip read-back showed the tables of each arm.
- `bcm43602_tx_ampdu_single_ack`: in job 13151 both directions were faster in 12 of 12 tests with the fix.
- Job 13152 had 405 s without a stall with the fix. It had only one valid arm for each value.
- A later run with a one-stream access point showed no gain (job 13193).
- #234 is open. It asks if the driver reads a status of one MPDU correctly.
- `bcm43602_rx_trailer`: in job 13040 the fix completed 3 of 3 downloads. Without the fix, the receiver stopped in 3 of 3.
- The result of job 13040 is in [hardware-crypto.md](proof/hardware-crypto.md).
- The origin of this change is a private record.
- The default arm of job 16683 is a later run with the three defaults on. It had 37.0 MB/s down and 30.4 MB/s up.

### Table 0x11

- `bcm43602_tbl11` is on by default, but macOS does not write this table (#49).
- The grid that compares on and off is planned. No result is in the issues or in this folder.

### Test arm, no effect shown

- `bcm43602_rx_lazy_reg_value` and `bcm43602_dma0_irq_mask_stock`: the changed bits were on the chip.
- The number of interrupts for each frame did not change. This does not depend on the speed.
- `bcm43602_lpf49_macos`: the written value was on 0 of 3 cores after the association (one probe).
- `bcm43602_lut80`: the tables on the chip changed (job 16810). The access point received -55 dBm in all three starts.
- Two-stream MCS 8 had 18.0 % with the switch on, and 19.4 and 18.3 % with it off, with 9252 attempts or more.

### Equal to macOS, effect not known

- `bcm43602_rxgain`: no result of a grid is recorded.
- `bcm43602_afe728`: job 13982 was at 20 MHz. It cannot show an upload change below about 40 %.
- `bcm43602_txpwr_radio_65d`: no device run on 2.4 GHz is recorded.
- `bcm43602_pwrdet_reset_macos`: in job 16402 one of three blocks had 6.7 % less upload with the arm on.
- `bcm43602_afe728_macos`, `bcm43602_ana_reset_macos`, `bcm43602_r176_macos`, `bcm43602_chan_setup_macos`,
  `bcm43602_reset_init_macos` and `bcm43602_phy0020_macos` had their macOS values on the chip in each probe of the grids.
- Jobs 16675 to 16680 compared their mean speed with the default. No arm was 5 % faster.
- These grids cannot show a smaller effect. Their issues do not list stalls or the success of each rate.
- `bcm43602_reset_init_macos` and `bcm43602_phy0020_macos` ran on channel 149 only.
- Group 1 of `bcm43602_chan_setup_macos` has no speed run. Its register already equals macOS with the arm off.
- All arms together leave the radio broken for the next driver (#217). #218 needs the arms to find the cause.

### Under test

- `bcm43602_tx_amsdu_min_bytes` and `bcm43602_tx_amsdu_max_count`: no run built a TX A-MSDU. See [tx-amsdu.md](proof/tx-amsdu.md).
- `bcm43602_agc_sprom`: the 2.4 GHz words always come from the SROM.
- `bcm43602_reg_reset_macos`: the station did not associate in 2 of 2 probes.
- `bcm43602_radio_init_3c`: the bit was on 0 of 3 cores after the association (one probe).
