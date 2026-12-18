# Plan: function of the 31 unknown missing registers on PHY rev 18 (#169)

This plan finds a function for the 31 registers of the "Unknown" group in `docs/bcm43602/proof/register-groups.md` (#161).
It gives register addresses, function names and write counts only. It gives no captured register values.

## Method

- Sources: the fork code (`b43-next/phy_ac.c`), the docs in `docs/bcm43602/`, and the public macOS trace `b43-next-traces/bcm43602-rev1/macbook-pro-2015` (4 cells, 6 phases each).
- For each register, a script listed the PHY and radio accesses around each write (address and access kind only, no value).
- A neighbour with a known writer in `phy_ac.c` gives the step of the stock sequence.
- The write count per phase gives the trigger: once per PHY init (boot and sta only), or once per channel switch (also in upload, where background scans run).
- Confidence:
  - high: the trace neighbours on both sides match one fork function in order.
  - medium: the step is clear, but the register is also used in another step, or only one side matches.
  - low: the step is clear, but no source gives the function of the register.

## Finding: per-core stride (#169 Proposed change, 3rd point)

- PHY 0x0636-0x0639, 0x0652 and 0x0a36-0x0a39, 0x0a52 have no write and no read in any trace stage.
- 0x0836-0x0839 and 0x0852 are read and written as one block, in `b43_phy_ac_set_reg_on_reset`, right after the clip mask writes.
- Thus they are not core 1 copies of a core 0 block. They are one block of their own. This is an observation from the trace.

## Write counts (macOS trace, 5 GHz 36 at 80 MHz)

| Trigger | boot | sta | upload | Registers |
|---|---|---|---|---|
| per channel switch | 33 | 62 | 96 | 0x0141, 0x015e, 0x0c11, 0x16d5, 0x17d0, 0x17d1, 0x17d3, 0x17d5, 0x1c11 (0x0c10, 0x17d2, 0x17d4, 0x17dc: 2 or 3 per switch) |
| per PHY init | 6 | 8 | 0 | 0x0027, 0x03c4, 0x0852, RAD 0x003c, 0x023c, 0x043c (0x0836, 0x0839 x3; 0x0837, 0x0838 x2; 0x02d6 x4; 0x02d7 x3; 0x1749 about x2) |
| per channel setup | 14 | 23 | 16 | 0x0363, 0x16db |
| other | | | | 0x0176 (more than one step), 0x0d32 (also upload at 5 GHz only), RAD 0x065d |

The other three cells give the same pattern. The counts at boot and sta differ per cell, because the scan lists differ.

## Table

| Address | Space | Likely function | Evidence | Confidence |
|---|---|---|---|---|
| 0x0027 | PHY | `set_reg_on_reset` tail, rev 18 form of the rev 1 write of 0x0026 | written right after 0x01e6 (last write of `b43_phy_ac_set_reg_on_reset`, phy_ac.c:5112) and 0x0020, before the 0x02d1/0x02d2 writes of `channel_setup` (phy_ac.c:5364). Once per init. | high |
| 0x0141 | PHY | analog on reset, rev 18 block after the power detector | per channel switch, in a fixed order with the other 12 of this block. Right after the 0x05ab-0x05ae writes of `set_pdet_on_reset(full)` (phy_ac.c:4907), before the 0x019e table gate and the 0x173e AFE bank. | low |
| 0x015e | PHY | same block | same | low |
| 0x0176 | PHY | gate or hold bit, read-modify-write around three steps | RMW first in `set_reg_on_reset` (before 0x01f2) and again after the 0x0836 block. Also between steps 4 and 5 of `coeff_bank_init` (0x06ed/0x06ef, phy_ac.c:4745-4776), and before the table writes that follow radio 0x08dc. | medium |
| 0x02d6 | PHY | `set_reg_on_reset`, rev 18 addition | three RMW after 0x02d7, before 0x0400 and 0x01ca (phy_ac.c:5096-5098). Once per init. | high |
| 0x02d7 | PHY | `set_reg_on_reset`, rev 18 addition | three RMW after the second 0x0176 RMW, before 0x02d6. | high |
| 0x0363 | PHY | channel table prologue | RMW after the radio 0x08d0/0x08e8/0x08dc PLL writes, with 0x0176 and 0x16db, then the 0x019e gate and a table write with a 0x0011 data stream. Per channel setup. | medium |
| 0x03c4 | PHY | step before `set_reg_on_reset` | one write after a 0x05ab RMW and 0x019e, before the first 0x0176 RMW of `set_reg_on_reset`. Once per init. | medium |
| 0x0836 | PHY | `set_reg_on_reset`, rev 18 addition | RMW block 0x0836, 0x0852, 0x0839, 0x0837, 0x0838 right after the clip mask writes 0x02eb/0x02ef/0x02f7/0x02f3 (phy_ac.c:5091-5094). | high |
| 0x0837 | PHY | same | same | high |
| 0x0838 | PHY | same | same | high |
| 0x0839 | PHY | same | same | high |
| 0x0852 | PHY | same | same | high |
| 0x0c10 | PHY | analog on reset, rev 18 block after the power detector | first write of the block, see 0x0141 | low |
| 0x0c11 | PHY | same block | same | low |
| 0x0d32 | PHY | step before the Farrow resampler setup | one write after 0x0197/0x0198 and the clip low bytes, before 0x019a-0x019c, 0x0199, 0x01a0-0x01a3, 0x1601-0x1607 (`b43_phy_ac_farrow_setup`, phy_ac.c:13023-13033). Upload writes at 5 GHz only. | medium |
| 0x16d5 | PHY | analog on reset block | see 0x0141 | low |
| 0x16db | PHY | channel table prologue | full write right after 0x0363 and 0x0176, same count as 0x0363 | medium |
| 0x1749 | PHY | AFE and mode init, rev 18 addition | after the AFE bank 0x173e-0x1720 and 0x0408/0x0417/0x0416, before 0x0410 and 0x02e4 (`b43_phy_ac_mode_init`, `b43_phy_ac_enable_afe`) | high |
| 0x17d0 | PHY | analog on reset block | see 0x0141 | low |
| 0x17d1 | PHY | same | same | low |
| 0x17d2 | PHY | same, written twice per switch | same | low |
| 0x17d3 | PHY | same | same | low |
| 0x17d4 | PHY | same, written twice per switch, also in assoc at 2.4 GHz | same | low |
| 0x17d5 | PHY | same | same | low |
| 0x17dc | PHY | same, written two or three times per switch | same | low |
| 0x1c11 | PHY | same | same | low |
| 0x003c | RAD | radio init, per-core bit (arm 96E) | RMW right after radio 0x0465/0x046f, interleaved with 0x016e per core (phy_ac.c:1404-1412, arm 96E writes 0x?3c and 0x?16e in the same order). Once per init. | high |
| 0x023c | RAD | same, core 1 | same | high |
| 0x043c | RAD | same, core 2 | same, then radio 0x040c (epilogue, phy_ac.c:1416) | high |
| 0x065d | RAD | `txpwrctrl_enable`, radio write after PLL lock | RMW after the 0x090b PLL lock poll and the CCA pulse, before the 0x0140 RX gate write, the clip 0x02ed-0x02f9 RMW and 0x0339 (phy_ac.c:6618-6635) | medium |

Counts: high 12, medium 6, low 13.

The function of the "low" block is not known. Its place in the sequence is known with high confidence.

## Proposed vertical issues

| Group | Registers | Size | Why one issue |
|---|---|---|---|
| A. Analog on reset, rev 18 block after the power detector | PHY 0x0c10, 0x0c11, 0x0141, 0x015e, 0x16d5, 0x17d0-0x17d5, 0x17dc, 0x1c11 | 13 | one fixed write run per channel switch, between `set_pdet_on_reset(full)` and the table gate |
| B. Reg on reset, rev 18 additions | PHY 0x0027, 0x0176, 0x02d6, 0x02d7, 0x03c4, 0x0836-0x0839, 0x0852 | 10 | all inside or at the edges of `set_reg_on_reset`, once per init |
| C. Channel setup, rev 18 single writes | PHY 0x1749, 0x0363, 0x16db, 0x0d32 | 4 | each is one write in a known `channel_setup` step (mode init, channel tables, Farrow) |
| D. Radio init per-core bit | RAD 0x003c, 0x023c, 0x043c | 3 | arm 96E already writes them, it only needs a runtime parameter |
| E. TX power control enable radio write | RAD 0x065d | 1 | a single radio RMW in `txpwrctrl_enable` |

Overlaps:
- Group A comes right after the #163 block in the same function. Run the A trace match with the #163 arm on and off.
- Group B and #145 (clip) both change `set_reg_on_reset`. Serialize the two PRs.
- 0x0176 is in group B. Its writes in the other two steps (coeff bank, channel tables) are in the same arm parameter bit, as bit 1.

## Experiments

Common to all groups:
- One module parameter per group, default 0 (arm A, no change). It applies only on chip 0xaa52 PHY rev 18.
- The arm writes the addresses at the place and in the order of the macOS trace. The written bits come from the trace. This file does not hold them.
- Trace match first (build job on the build host, then `test/phy_ac/run_trace_match.py`, as in #163). Then the device grid on mbp: arm A and B alternate, 3 repetitions, one 80 MHz block (36-48), and 149-161 if the AP supports it.
- Proof of arrival: `scripts/bcm43602/phy-readback.sh` reads the group addresses after association. Arm B must equal the trace match result and arm A must not. A run without this readback is not valid.
- Thresholds (match count, 5 %) are planning values, not measured values.

### A. Analog on reset block

- Parameter: `bcm43602_ana_reset_macos` (uint, bit 0).
- H1: the block sets channel-dependent PHY state that the fork leaves at reset. Prediction: 10 or more of 13 match. Upload or download up by 5 % or more at 80 MHz.
- H2: the block is a state that the chip does not use in station mode. Prediction: 10 or more of 13 match. Throughput within the run-to-run spread.
- H3: the values depend on the channel and a fixed write is wrong. Prediction: fewer than 10 of 13 match in one of the 80 MHz cells, or throughput down by 5 % or more.
- Refutation: H1 is refuted when B is not 5 % over A in every block. H2 is refuted when A and B differ by more than the spread. H3 is refuted when 10 or more match in all three 5 GHz cells.
- Extra: compare the per-channel values between the 36-80 and 149-80 cells before the build. If they differ, the arm needs a channel table, and the issue must say so.

### B. Reg on reset additions

- Parameter: `bcm43602_reg_reset_macos` (uint). Bit 0: the 0x08xx block, 0x02d6/0x02d7, 0x0027, 0x03c4, the first and second 0x0176 RMW. Bit 1: the 0x0176 RMW in the coeff bank and channel table steps.
- H1: the missing bits change RX detection or the AGC state after each reset. Prediction: 8 or more of 10 match. Download up by 5 % or more, or RX error counters down.
- H2: the bits are a default that the chip already has at reset. Prediction: arm A readback already equals the trace in 8 or more of 10. Throughput within the spread.
- H3: the order with the #145 clip arm matters. Prediction: B with clip arm on differs from B with clip arm off by more than the spread.
- Grid: arm (A, B) x clip arm (off, on) x 3 repetitions at 36-80. 12 runs.
- Refutation: H1 is refuted when B is not 5 % over A in download and RX errors do not drop. H2 is refuted when the arm A readback differs from the trace in 3 or more registers. H3 is refuted when the clip factor is within the spread.

### C. Channel setup single writes

- Parameter: `bcm43602_chan_setup_macos` (uint). Bit 0: 0x1749. Bit 1: 0x0363 and 0x16db. Bit 2: 0x0d32.
- H1: 0x0d32 is part of the resampler setup at 5 GHz, and the fork misses it at 80 MHz. Prediction: bit 2 on gives 80 MHz throughput up by 5 % or more, and no change at 2.4 GHz.
- H2: the four writes are configuration that does not change the data path. Prediction: all match, throughput within the spread in every bit.
- H3: 0x0363 and 0x16db guard the channel table write. Prediction: with bit 1 off, a readback of the channel table differs from macOS. With bit 1 on, it is equal.
- Grid: bits (0, 1, 2, 7) x band (2g6-20, 5g36-80) x 3 repetitions. 24 runs.
- Refutation: H1 is refuted when bit 2 does not change 80 MHz throughput by 5 %. H2 is refuted when any bit changes throughput by more than the spread. H3 is refuted when the table readback is equal with bit 1 off.

### D. Radio init per-core bit

- Parameter: `bcm43602_radio_init_3c` (uint, bit 0). It turns on the 96E loop at runtime. The 0x?16e part of 96E is in the temperature sense group and stays off here.
- H1: the bit is a radio bias or enable that changes RX sensitivity. Prediction: 3 of 3 match. RSSI up by 1 dB or more, or download up by 5 % or more.
- H2: the bit has no effect in station mode. Prediction: 3 of 3 match. RSSI and throughput within the spread.
- Refutation: H1 is refuted when neither RSSI nor download moves past the spread. H2 is refuted when either one does.

### E. TX power control enable radio write

- Parameter: `bcm43602_txpwr_radio_65d` (uint, bit 0).
- H1: the write is part of TX power control at 80 MHz. Prediction: 1 of 1 match. Upload up by 5 % or more, or AP-side RSSI of the station up by 1 dB or more.
- H2: the write belongs to the PLL step and has no effect on TX power. Prediction: 1 of 1 match. Upload within the spread.
- Refutation: H1 is refuted when upload and AP-side RSSI stay within the spread. H2 is refuted when either moves past it.
- Run E in one grid with #142 (TX power at 80 MHz) only after #142 has its own result. Do not change both in one arm.

## Open points

- The function of the 13 group A registers is not known from any public source. The plan gives only their place in the sequence.
- 0x0176 is read-modify-write in three steps. One bit or several bits may change. The written-bits compare in trace match must tell this.
- 0x03c4 has a 0x05ab RMW before it. It may be the end of the power detector step and not the start of `set_reg_on_reset`.
- Radio 0x065d is outside the per-core radio ranges (0x0000-0x05ff). Its function is a guess from the place in the sequence.
- The trace order is the order of VM exits on the host, not on the chip. The neighbour method assumes that they are the same for one CPU thread.
