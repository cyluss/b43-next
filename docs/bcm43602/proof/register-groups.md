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

The difference was in the model of the trace match only, not on the chip (#146).
The chip reads bits 1:0 (start and stop) back clear. The model kept them set.
The order of the writes is the same in both drivers.
`equiv.py` now clears these bits after each write.
Limit: the chip reads of the fork are from channel 1 at 20 MHz. The macOS reads include 80 MHz.
For the fork at 80 MHz this is an inference until the `chip_clear phy_0460` check runs there.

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
| 0x0033 | RAD | yes | `b43_phy_ac_pre_init_frontend`, `b43_phy_ac_post_noise_shaping_core_transition`, `b43_phy_ac_channel_setup` (core 0) | phy_ac.c:7892, 6262, 5471 |
| 0x0233 | RAD | yes | same functions (core 1) | phy_ac.c:7892, 6262, 5471 |
| 0x0433 | RAD | yes | same functions (core 2) | phy_ac.c:7892, 6262, 5471 |

On chip 0xaa52, `b43_phy_ac_pre_init_frontend` (phy_ac.c:7892) is the only write in the default build.
`b43_phy_ac_post_noise_shaping_core_transition` (phy_ac.c:6262) writes it only with the #144 arm at 5 GHz 80 MHz.
`b43_phy_ac_channel_setup` (phy_ac.c:5471) skips the write on chip 0xaa52 (phy_ac.c:5462).
`b43_phy_ac_rxgain_aa52` writes no register. It is not a writer.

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

The difference in the last state was in the model of the trace match only, not on the chip (#146).
The chip reads bits 6:4 and 2:0 back clear after the init write. The model kept them set.
`equiv.py` now clears these bits after each write.
Limit: the chip reads of the fork are from channel 1 at 20 MHz. macOS does not read this register.
At 80 MHz this is an inference until the `chip_clear phy_0410` check runs there.
One difference stays: the init word of the fork sets these bits, and no macOS write sets them (#147).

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
5. Sample play (1 register, differed at 80 MHz in the model only, #146).
6. PHY mode (1 register, differed at 80 MHz in the model only, #146. The init word is #147).
7. Radio channel setup (1 register, differs at 80 MHz).

No group has only registers that do not differ at 80 MHz.

# Registers missing in every trace stage (#161)

In job 16213, macOS writes 92 registers that the fork does not write before its first MAC enable, in any trace stage.
The trace match cuts the fork trace there (`test/phy_ac/cut_port.py`). The fork writes 27 of the 92 after that point (#165).
The other 65 registers have no fork write in the whole trace.
The list comes from `test/phy_ac/count_scope.py SCOPE --list-missing-every` on the scope.tsv of job 16213.
The name comes from `b43-next/phy_ac.h`. None of the 92 addresses has a register name there. `radio_2069.h` has no register names.
The group comes from the code in `b43-next/phy_ac.c` that refers to the address, or from a plan in `docs/bcm43602/plans/`.
Code under an issue-96 arm (`B43_ARM_96*`) is not in the default build.
For per-core registers, the core stride is 0x200.

## Counts

| Group | PHY | RAD | Total |
|---|---|---|---|
| Power detector on reset block (0x05a0-0x05ca, 0x0419) | 21 | 0 | 21 |
| Temperature sense radio setup | 0 | 18 | 18 |
| RX gain save and restore | 8 | 0 | 8 |
| RX clip and CRS, second macOS write block | 4 | 0 | 4 |
| TX power index | 3 | 0 | 3 |
| AFE and radio LPF | 0 | 3 | 3 |
| PHY reset init, rev 1 only | 2 | 0 | 2 |
| RF sequencer | 1 | 0 | 1 |
| Channel switch | 1 | 0 | 1 |
| Unknown | 27 | 4 | 31 |
| **Total** | **67** | **25** | **92** |

## Written after the first MAC enable (#165)

The full fork traces of job 16320 (all test arms off) have a write to these 27 registers after the cut:

| Group | Registers | Count |
|---|---|---|
| Temperature sense radio setup | all of the group | 18 |
| RX gain save and restore | all of the group | 8 |
| Channel switch | PHY 0x0042 | 1 |

The list and the method are in `late-writes.md`.
These registers are not missing writes. The fork writes them later than macOS does.
For the temperature sense group, the 80 MHz channel 36 trace was compared with macOS.
The first accesses have the same order. One macOS reading has 174 accesses to the 18 registers.
The fork has the same 174 accesses, after the MOD lines that only the fork trace has are left out.
macOS reads the temperature before its first MAC enable. The fork reads it after its first MAC enable.
The effect of this time difference on the speed is not measured.

The "Unknown" group of 31 has five subgroups in `plans/169-unknown-missing-registers.md`:

| Subgroup | Registers | Count | Issue |
|---|---|---|---|
| A. Analog on reset, rev 18 block after the power detector | PHY 0x0c10, 0x0c11, 0x0141, 0x015e, 0x16d5, 0x17d0-0x17d5, 0x17dc, 0x1c11 | 13 | #175 |
| B. Reg on reset, rev 18 additions | PHY 0x0027, 0x0176, 0x02d6, 0x02d7, 0x03c4, 0x0836-0x0839, 0x0852 | 10 | #176 |
| C. Channel setup, rev 18 single writes | PHY 0x1749, 0x0363, 0x16db, 0x0d32 | 4 | #177 |
| D. Radio init per-core bit | RAD 0x003c, 0x023c, 0x043c | 3 | #178 |
| E. TX power control enable radio write | RAD 0x065d | 1 | #179 |

## Table

| Space | Address | Name | Group | Source |
|---|---|---|---|---|
| PHY | 0x0020 | - | RF sequencer (candidate) | no fork write, plans/167-rf-sequencer.md |
| PHY | 0x0026 | - | PHY reset init, rev 1 only | phy_ac.c:5031 |
| PHY | 0x0027 | - | unknown | - |
| PHY | 0x0042 | - | Channel switch | phy_ac.c:12785 (`b43_phy_ac_op_switch_channel` end, the fork writes it after the cut) |
| PHY | 0x0141 | - | unknown | - |
| PHY | 0x015e | - | unknown | - |
| PHY | 0x0176 | - | unknown | - |
| PHY | 0x019f | - | RX clip and CRS, second macOS write block | plans/145-rx-clip-crs.md |
| PHY | 0x01ca | - | PHY reset init, rev 1 only | phy_ac.c:5051 |
| PHY | 0x01ce | - | RX clip and CRS, second macOS write block | plans/145-rx-clip-crs.md |
| PHY | 0x01f7 | - | RX clip and CRS, second macOS write block | plans/145-rx-clip-crs.md |
| PHY | 0x02d6 | - | unknown | - |
| PHY | 0x02d7 | - | unknown | - |
| PHY | 0x02e0 | - | RX clip and CRS, second macOS write block | plans/145-rx-clip-crs.md |
| PHY | 0x0363 | - | unknown | - |
| PHY | 0x03c4 | - | unknown | - |
| PHY | 0x0419 | - | Power detector on reset block | phy_ac.c:7824 (arm 96), plans/2026-12-13-96-readback-grid.md |
| PHY | 0x05a0 | - | Power detector on reset block | phy_ac.c:879 (arm 96) |
| PHY | 0x05a1 | - | Power detector on reset block | phy_ac.c:4790 (arm 96L) |
| PHY | 0x05a2 | - | Power detector on reset block | phy_ac.c:4792 (arm 96L) |
| PHY | 0x05a3 | - | Power detector on reset block | phy_ac.c:4793 (arm 96L) |
| PHY | 0x05a4 | - | Power detector on reset block | phy_ac.c:4794 (arm 96L) |
| PHY | 0x05a5 | - | Power detector on reset block | phy_ac.c:4795 (arm 96L) |
| PHY | 0x05a6 | - | Power detector on reset block | phy_ac.c:4796 (arm 96L) |
| PHY | 0x05a7 | - | Power detector on reset block | phy_ac.c:4797 (arm 96L) |
| PHY | 0x05a8 | - | Power detector on reset block | phy_ac.c:4802 (arm 96L) |
| PHY | 0x05a9 | - | Power detector on reset block | phy_ac.c:4803 (arm 96L) |
| PHY | 0x05ab | - | Power detector on reset block | phy_ac.c:4806 (arm 96L) |
| PHY | 0x05ac | - | Power detector on reset block | phy_ac.c:4814 (arm 96L) |
| PHY | 0x05ad | - | Power detector on reset block | phy_ac.c:4815 (arm 96L) |
| PHY | 0x05ae | - | Power detector on reset block | phy_ac.c:4817 (arm 96L) |
| PHY | 0x05c1 | - | Power detector on reset block | phy_ac.c:4808 (arm 96L) |
| PHY | 0x05c6 | - | Power detector on reset block | phy_ac.c:4798 (arm 96L) |
| PHY | 0x05c7 | - | Power detector on reset block | phy_ac.c:4799 (arm 96L) |
| PHY | 0x05c8 | - | Power detector on reset block | phy_ac.c:4800 (arm 96L) |
| PHY | 0x05c9 | - | Power detector on reset block | phy_ac.c:4801 (arm 96L) |
| PHY | 0x05ca | - | Power detector on reset block | phy_ac.c:4804 (arm 96L) |
| PHY | 0x0643 | - | TX power index (core 0) | phy_ac.c:2116 (module parameter only) |
| PHY | 0x0724 | - | RX gain save and restore (core 0) | phy_ac.c:6260 |
| PHY | 0x0736 | - | RX gain save and restore (core 0) | phy_ac.c:6260 |
| PHY | 0x0836 | - | unknown | - |
| PHY | 0x0837 | - | unknown | - |
| PHY | 0x0838 | - | unknown | - |
| PHY | 0x0839 | - | unknown | - |
| PHY | 0x0843 | - | TX power index (core 1) | phy_ac.c:2116 |
| PHY | 0x0852 | - | unknown | - |
| PHY | 0x0920 | - | RX gain save and restore (core 1) | phy_ac.c:6259 |
| PHY | 0x0924 | - | RX gain save and restore (core 1) | phy_ac.c:6260 |
| PHY | 0x0936 | - | RX gain save and restore (core 1) | phy_ac.c:6260 |
| PHY | 0x0a43 | - | TX power index (core 2) | phy_ac.c:2116 |
| PHY | 0x0b20 | - | RX gain save and restore (core 2) | phy_ac.c:6259 |
| PHY | 0x0b24 | - | RX gain save and restore (core 2) | phy_ac.c:6260 |
| PHY | 0x0b36 | - | RX gain save and restore (core 2) | phy_ac.c:6260 |
| PHY | 0x0c10 | - | unknown | - |
| PHY | 0x0c11 | - | unknown | - |
| PHY | 0x0d32 | - | unknown | - |
| PHY | 0x16d5 | - | unknown | - |
| PHY | 0x16db | - | unknown | - |
| PHY | 0x1749 | - | unknown | - |
| PHY | 0x17d0 | - | unknown | - |
| PHY | 0x17d1 | - | unknown | - |
| PHY | 0x17d2 | - | unknown | - |
| PHY | 0x17d3 | - | unknown | - |
| PHY | 0x17d4 | - | unknown | - |
| PHY | 0x17d5 | - | unknown | - |
| PHY | 0x17dc | - | unknown | - |
| PHY | 0x1c11 | - | unknown | - |
| RAD | 0x000e | - | Temperature sense radio setup (core 0) | phy_ac.c:7480 |
| RAD | 0x0024 | - | Temperature sense radio setup (core 0) | phy_ac.c:7480 |
| RAD | 0x0025 | - | Temperature sense radio setup (core 0) | phy_ac.c:7480 |
| RAD | 0x002c | - | AFE and radio LPF (core 0) | phy_ac.c:898 (arm 96K) |
| RAD | 0x003c | - | unknown | phy_ac.c:1369 (arm 96E, function not known) |
| RAD | 0x015f | - | Temperature sense radio setup (core 0) | phy_ac.c:7480 |
| RAD | 0x0161 | - | Temperature sense radio setup (core 0) | phy_ac.c:7480 |
| RAD | 0x016e | - | Temperature sense radio setup (core 0) | phy_ac.c:7480 |
| RAD | 0x020e | - | Temperature sense radio setup (core 1) | phy_ac.c:7480 |
| RAD | 0x0224 | - | Temperature sense radio setup (core 1) | phy_ac.c:7480 |
| RAD | 0x0225 | - | Temperature sense radio setup (core 1) | phy_ac.c:7480 |
| RAD | 0x022c | - | AFE and radio LPF (core 1) | phy_ac.c:898 (arm 96K) |
| RAD | 0x023c | - | unknown | phy_ac.c:1369 (arm 96E, function not known) |
| RAD | 0x035f | - | Temperature sense radio setup (core 1) | phy_ac.c:7480 |
| RAD | 0x0361 | - | Temperature sense radio setup (core 1) | phy_ac.c:7480 |
| RAD | 0x036e | - | Temperature sense radio setup (core 1) | phy_ac.c:7480 |
| RAD | 0x040e | - | Temperature sense radio setup (core 2) | phy_ac.c:7480 |
| RAD | 0x0424 | - | Temperature sense radio setup (core 2) | phy_ac.c:7480 |
| RAD | 0x0425 | - | Temperature sense radio setup (core 2) | phy_ac.c:7480 |
| RAD | 0x042c | - | AFE and radio LPF (core 2) | phy_ac.c:898 (arm 96K) |
| RAD | 0x043c | - | unknown | phy_ac.c:1369 (arm 96E, function not known) |
| RAD | 0x055f | - | Temperature sense radio setup (core 2) | phy_ac.c:7480 |
| RAD | 0x0561 | - | Temperature sense radio setup (core 2) | phy_ac.c:7480 |
| RAD | 0x056e | - | Temperature sense radio setup (core 2) | phy_ac.c:7480 |
| RAD | 0x065d | - | unknown | - |

## Notes

- PHY 0x0020 has no register name. `B43_PHY_AC_RF_SEQ_RST2RX` (phy_ac.h:54) has the same number, but it is a bit value for the trigger register `B43_PHY_AC_RF_SEQ_TRIG` (0x402, phy_ac.h:45). It is not the name of address 0x0020. No fork code writes PHY 0x0020. See `plans/167-rf-sequencer.md`.
- PHY 0x0042: the fork writes bit 15 at the end of `b43_phy_ac_op_switch_channel` (phy_ac.c:12785), but the cut trace of job 16213 has no fork write of 0x0042. The full trace has the write after the cut (#165). See step 0 of `plans/168-channel-switch-0042.md`.

- The temperature sense group is in the default build, and the fork runs it after its first MAC enable (#165). An earlier version of this file said that the fork does not run it. That was wrong.
- The power detector on reset block is the largest group with a known function. The default build skips it at PHY rev >= 2 (phy_ac.c:4781).
- The PHY reset init writes of 0x0026 and 0x01ca run only at PHY rev 1.
- 0x0643, 0x0843 and 0x0a43 are written only when the `bcm43602_txpwr_idx` module parameter is set.
- The 0x0836-0x0839 and 0x0852 addresses are core 1 of 0x0636-0x0639 and 0x0652 if the 0x200 stride applies. The code has no use of them. Their group is unknown.
