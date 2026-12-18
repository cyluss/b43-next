# Register groups of the 28 always-different registers

This file puts each of 28 registers in one function group.
The 28 registers differ from macOS in every trace stage of job 16213.
The group comes from the driver code in `b43-next/phy_ac.c` that writes the register.
This file gives addresses and names only.

The "80 MHz" column is "yes" when the register differs in the 80 MHz stages.
For per-core registers, the core stride is 0x200.

## TX power control

| Register | Kind | 80 MHz | Writing function | File:line |
|---|---|---|---|---|
| 0x0070 | PHY | yes | `b43_phy_ac_txpwrctrl_program`, `b43_phy_ac_txpwrctrl_enable`, `b43_phy_ac_op_pwork_60sec` | phy_ac.c:3351, 6370, 6784 |
| 0x0071 | PHY | yes | `b43_phy_ac_txpwrctrl_program` | phy_ac.c:3363 |
| 0x1641 | PHY | yes | `b43_phy_ac_txpwrctrl_enable` | phy_ac.c:6371 |
| 0x0646 | PHY | no | `b43_phy_ac_txpwr_target_write` (core 0) | phy_ac.c:3152 |
| 0x0846 | PHY | no | `b43_phy_ac_txpwr_target_write` (core 1) | phy_ac.c:3152 |
| 0x0a46 | PHY | no | `b43_phy_ac_txpwr_target_write` (core 2) | phy_ac.c:3152 |

## Sample play (TSSI and calibration tone)

| Register | Kind | 80 MHz | Writing function | File:line |
|---|---|---|---|---|
| 0x0460 | PHY | yes | `b43_phy_ac_idle_tssi_meas`, `b43_phy_ac_run_samples`, `b43_phy_ac_loopback_gain_measure` | phy_ac.c:2835, 3575, 9780 |

## AFE and radio LPF (filter and bandwidth)

| Register | Kind | 80 MHz | Writing function | File:line |
|---|---|---|---|---|
| 0x0728 | PHY | no | `b43_radio_2069_afe_lpf_stage`, `b43_phy_ac_channel_setup`, `b43_phy_ac_rx_gain_regs_program` (core 0) | phy_ac.c:725, 5222, 6153 |
| 0x0928 | PHY | no | same functions (core 1) | phy_ac.c:725, 5222, 6153 |
| 0x0b28 | PHY | no | same functions (core 2) | phy_ac.c:725, 5222, 6153 |
| 0x0049 | RAD | yes | `b43_radio_2069_afe_lpf_stage` (core 0) | phy_ac.c:743, 745 |
| 0x0249 | RAD | yes | `b43_radio_2069_afe_lpf_stage` (core 1) | phy_ac.c:743, 745 |
| 0x0449 | RAD | yes | `b43_radio_2069_afe_lpf_stage` (core 2) | phy_ac.c:743, 745 |

## RX gain (radio front end)

| Register | Kind | 80 MHz | Writing function | File:line |
|---|---|---|---|---|
| 0x0033 | RAD | yes | `b43_phy_ac_channel_setup`, `b43_phy_ac_rxgain_aa52`, `b43_phy_ac_pre_init_frontend` (core 0) | phy_ac.c:5263, 6051, 7657 |
| 0x0233 | RAD | yes | same functions (core 1) | phy_ac.c:5263, 6051, 7657 |
| 0x0433 | RAD | yes | same functions (core 2) | phy_ac.c:5263, 6051, 7657 |

## RX clip and CRS detection

| Register | Kind | 80 MHz | Writing function | File:line |
|---|---|---|---|---|
| 0x02f3 | PHY | yes | `b43_phy_ac_set_reg_on_reset` (clip mask) | phy_ac.c:4886 |
| 0x02f7 | PHY | yes | `b43_phy_ac_set_reg_on_reset` (clip mask) | phy_ac.c:4885 |
| 0x0321 | PHY | no | `b43_phy_ac_crs_regs_write`, `b43_phy_ac_op_switch_channel` | phy_ac.c:6485, 12317 |
| 0x0324 | PHY | no | `b43_phy_ac_crs_regs_write`, `b43_phy_ac_op_switch_channel` | phy_ac.c:6485, 12315 |
| 0x0327 | PHY | no | `b43_phy_ac_crs_regs_write`, `b43_phy_ac_op_switch_channel` | phy_ac.c:6485, 12321 |
| 0x032a | PHY | no | `b43_phy_ac_crs_regs_write`, `b43_phy_ac_op_switch_channel` | phy_ac.c:6485, 12319 |
| 0x032d | PHY | no | `b43_phy_ac_crs_regs_write`, `b43_phy_ac_op_switch_channel` | phy_ac.c:6485, 12318 |
| 0x0330 | PHY | no | `b43_phy_ac_crs_regs_write`, `b43_phy_ac_op_switch_channel` | phy_ac.c:6485, 12316 |
| 0x0333 | PHY | no | `b43_phy_ac_crs_regs_write`, `b43_phy_ac_op_switch_channel` | phy_ac.c:6485, 12322 |
| 0x0336 | PHY | no | `b43_phy_ac_crs_regs_write`, `b43_phy_ac_op_switch_channel` | phy_ac.c:6485, 12320 |

## PHY mode

| Register | Kind | 80 MHz | Writing function | File:line |
|---|---|---|---|---|
| 0x0410 | PHY | yes | `b43_phy_ac_mode_init`, `b43_phy_ac_channel_setup` | phy_ac.c:521, 5400 |

## Radio channel setup

| Register | Kind | 80 MHz | Writing function | File:line |
|---|---|---|---|---|
| 0x08ec | RAD | yes | `b43_radio_2069_channel_setup` | phy_ac.c:819 |

The driver writes 0x08ec only on 2.4 GHz channel 4.
The 5 GHz trace stages do not run this write.
Thus the difference does not come from this write.

## Order

Groups with a register that differs at 80 MHz come first.

1. TX power control (6 registers, 3 differ at 80 MHz).
2. AFE and radio LPF (6 registers, 3 differ at 80 MHz).
3. RX gain (3 registers, all differ at 80 MHz).
4. RX clip and CRS detection (10 registers, 2 differ at 80 MHz).
5. Sample play (1 register, differs at 80 MHz).
6. PHY mode (1 register, differs at 80 MHz).
7. Radio channel setup (1 register, differs at 80 MHz).

No group has only registers that do not differ at 80 MHz.
