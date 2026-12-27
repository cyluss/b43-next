# #96: radio 2069 readback and order grid

Written before the chip runs. Target: RAD 0x024, 0x025, 0x01a and 0x033 in cores 0-2 (12 registers). Split from #86. #86 is merged (PR 97, job 14099), and this branch has it.

Line numbers are from `b43-next/phy_ac.c` on this branch after the #86 merge. The function names are the reference.

## Observed (from #86, arm E job 14073 and arm F job 14078)

`scripts/i86/find_divergence.sh` walks the RAD accesses of each register in order and reports the first difference.

| register | first difference | observation |
|---|---|---|
| 0x024 | access 4, read, mask 0x0003 | the fork reads it in `b43_phy_ac_chain_range_save()` after a PHY reset pulse |
| 0x025 | access 5, read, mask 0x0180 | readback of the second tempsense setup |
| 0x01a | access 12, read, mask 0x0010 | read at a per-core setup block |
| 0x033 | first read, mask 0x0100 | the fork reads it early in init |

The first read of all 18 #86 registers is the same in the 11-28 and 12-10 macOS captures (job 14071).

## Step 0 results (2026-12-13, no build)

Read-only alignment of the macOS capture against the fork run with the #86 fix (run i79-x86-1213-113313). Core 0 was checked. Cores 1-2 are assumed to follow, not checked. No value is printed.

- 0x024: H0 holds. The fork's access 4 is a fork-only step: `b43_phy_ac_chain_range_save()` (line 7898) from `cal_radio_setup()` in `txcal_setup()`. The macOS read at that index is the tempsense save loop. The fork's own second tempsense read equals it. The pulse is `b43_phy_ac_cca_pulse()` (lines 3275-3291) from `b43_phy_ac_cal_rx_gate()`. macOS has a gate and pulse too, followed by a per-core radio setup, not a chain-range save. H1a against H1b cannot be decided from the macOS capture. Arm 96A is dropped.
- 0x01a: H0 holds. The macOS read is the first per-core setup block after its phase 2 re-init (bit 4 clear, the reset value). The fork read is its third block in one attach. The macOS third block in one phase reads bit 4 set, the same as the fork. No macOS write clears bit 4. H3a is refuted. Arm 96D is dropped.
- 0x025: not explained. The 30 accesses before the second tempsense readback match in address, order and value. In macOS and in the fork's first call, the 0x0161 and 0x015f writes change 0x00e bit 0 and 0x025 bits 0x0180. In the fork's second call they do not. The fork's first call reacts without 0x016e bit 3, so H2a (bit 3 before the second call) is not supported. macOS sets 0x016e bit 3 once per init in every core, with 0x?3c bit 1. The fork never writes either.
- 0x033: not explained. Bit 8 is set at the fork's first read, before any fork write to 0x033, and still set in `b43_phy_ac_channel_setup()`. Moving the early access (old 96C) would make that later read the first one, so H4a by order alone is expected to fail (prediction). Before its first 0x033 read macOS clears PHY 0x05a0 bit 0, writes 0x?729/0x?721 on all three cores first, and writes other fields in 0x?728 [13:11] and 0x033 [15:12] than the fork (lines 4812-4813, 4836, 7113).
- Item 5 (rev 4 table block): done in #86, job 14088, 19/19 addresses and values equal.

Full step 0 report: kept in the session scratchpad, not in the repository.

## Hypotheses (after step 0)

- H5 (0x025): the radio stops reacting to the 0x0161/0x015f writes in the second tempsense call because of a missing init step: 0x016e bit 3 with 0x?3c bit 1, set once per init in every core.
- H6 (0x025): the fork's txcal path between the two tempsense calls changes the radio state. H5's step does not matter.
- H7 (0x033): bit 8 follows PHY 0x05a0 bit 0. Clearing 0x05a0 bit 0 before the first 0x033 read makes the read equal.
- H8 (0x033): bit 8 follows the 0x?728 [13:11] and 0x033 [15:12] fields. Writing the macOS fields makes the read equal.
- H9 (0x033): bit 8 is set by a step before the fork's first read. Neither H7 nor H8 changes it.

## Arms (2^3 full grid, build-time KCFLAGS)

Each flag is one KCFLAGS word. Default for every flag: not defined, current code.

- `B43_ARM_96E`: at init, in every core, set RAD 0x016e bit 3 and 0x?3c bit 1, at the point where macOS does (H5).
- `B43_ARM_96F`: clear PHY 0x05a0 bit 0 before the first 0x033 access (H7).
- `B43_ARM_96G`: write the macOS 0x?728 [13:11] and 0x033 [15:12] fields (H8).

The exact placement and field values of 96E and 96G come from the macOS capture. They are taken as masks and positions, not printed in this file.

| arm | 96E | 96F | 96G | KCFLAGS |
|---|---|---|---|---|
| b0 | - | - | - | none (baseline, #86 merged) |
| b1 | + | - | - | `-DB43_ARM_96E` |
| b2 | - | + | - | `-DB43_ARM_96F` |
| b3 | + | + | - | `-DB43_ARM_96E -DB43_ARM_96F` |
| b4 | - | - | + | `-DB43_ARM_96G` |
| b5 | + | - | + | `-DB43_ARM_96E -DB43_ARM_96G` |
| b6 | - | + | + | `-DB43_ARM_96F -DB43_ARM_96G` |
| b7 | + | + | + | all three |

## Predictions per arm

| arm | 0x025 | 0x033 |
|---|---|---|
| b0 | different | different |
| b1 | equal (H5) | different |
| b2 | different | equal (H7) |
| b3 | equal | equal (H7) |
| b4 | different | equal (H8) |
| b5 | equal | equal (H8) |
| b6 | different | equal |
| b7 | equal | equal |

"equal" means `find_divergence.sh` reports no difference in the fork accesses of that register in cores 0-2.

## Refutation rules

- H5 is refuted if 0x025 stays different in b1, b3, b5, b7. H6 is then the working hypothesis.
- H7 is refuted if 0x033 stays different in b2 and b3. H8 is refuted if it stays different in b4 and b5. H9 holds if 0x033 differs in all eight arms.
- If 0x033 is equal only in b6 or b7, both 96F and 96G are needed (interaction).
- A flag that changes a register outside its prediction is reported as an interaction.
- An arm is void without `link up exit 0` and a full trace (about 95k vfio lines).
- An arm is void if the changed write does not arrive (next section).
- A register that changes class between two runs of one module is not counted (#82: PHY 0x321-0x336, 0x910-0x913).
- The best arm runs a second time before a fix is chosen.
- 0x024 and 0x01a are compared by step, not by index, in every arm. A difference there in a matched step is reported as a new finding.

## Results (2026-12-13)

Builds 14113-14120 (b0-b7), chip runs 14121 and 14131-14137, checks 14139-14146, arrival check 14147 (`scripts/i96/check_arrival.sh`).

| arm | 96E | 96F | 96G | chip reads equal /280 | 0x025 | 0x033 |
|---|---|---|---|---|---|---|
| b0 | - | - | - | 211 | different | different |
| b1 | + | - | - | 217 | different | different |
| b2 | - | + | - | 211 | different | different |
| b3 | + | + | - | 217 | different | different |
| b4 | - | - | + | 199 | different | different |
| b5 | + | - | + | 217 | different | different |
| b6 | - | + | + | 211 | different | different |
| b7 | + | + | + | 217 | different | different |

In every arm the first difference of 0x025 (mask 0x0180) and 0x033 (mask 0x0100) is at the same access as in b0.

Arrival (counts of writes with the arm's bit state):

| check | b0 | b1 | b7 |
|---|---|---|---|
| 96E 0x?3c bit 1 set | 0 of 0 | 3 of 3 | 3 of 3 |
| 96E 0x?16e bit 3 set | 0 of 54 | 57 of 57 | 57 of 57 |
| 96F PHY 0x5a0 bit 0 clear | 0 of 0 | 0 of 0 | 1 of 1 |
| 96G PHY 0x?728 [13:11] set | 3 of 83 | 3 of 83 | 21 of 83 |

All three arms arrived. So:

- H5 is refuted: 0x025 differs in b1, b3, b5, b7. H6 (the fork's txcal path between the two tempsense calls) is the working hypothesis.
- H7 and H8 are refuted: 0x033 differs in b2-b7. H9 (a step before the fork's first read sets bit 8) holds.
- 96E makes 6 more chip reads equal in all four arms with it. Two of them are first reads: PHY 0x013 and PHY 0x403. With 96E every later fork write of 0x?16e keeps bit 3 (57 of 57). Whether macOS keeps bit 3 in all its later writes is not checked.
- b4 (96G alone) has 12 fewer equal reads than b0. b6 (96F and 96G) has as many as b0. The cause is not checked. It can be the #82 noise registers.

## Grid 2 (96K, 96H, 96I)

Written before the chip runs. Source: the read-only trace analysis after grid 1 (session scratchpad, not in the repository). 96E is on in every arm of grid 2. 96F and 96G are off.

### Hypotheses

- H9-via-0x2c (0x033): macOS writes RAD 0x?2c in every core after the 0x?49 step. The step has a PHY 0x05a0 write before and after it. The fork never writes 0x?2c. This step sets the 0x033 bit 8 state before the first read.
- H9-other (0x033): bit 8 comes from a different step. Candidates are the PHY 0x05a1-0x05ae block and PHY 0x0419. 96K does not change bit 8.
- H6-via-0x24 (0x025): the write-back of RAD 0x?24 in the cal chain restore changes the radio state. Then the second tempsense call does not react.
- H6-loopback (0x025): the loopback radio setup block (RAD 0x?20-0x?23, 0x?3a, 0x?3d) changes the radio state. This is the alternate H6 branch.
- H6-other (0x025): a different step in the txcal path, or the missing re-init before the second call, is the cause. 96H and 96I do not change 0x025.

### Arms

- `B43_ARM_96K`: in the afe/lpf stage, a PHY 0x05a0 write before the per-core loop, a RAD 0x?2c write after each core's 0x?49 steps, and a PHY 0x05a0 write after the loop. The masks and the operation kind come from the macOS capture (H9-via-0x2c).
- `B43_ARM_96H`: in the cal chain restore, skip the RAD 0x?24 write-back only. The other chain range registers are written back as before (H6-via-0x24).
- `B43_ARM_96I`: skip the loopback radio setup and its restore (H6-loopback).

| arm | 96E | 96K | 96H | 96I | KCFLAGS |
|---|---|---|---|---|---|
| c0 | + | - | - | - | `-DB43_ARM_96E` |
| c1 | + | + | - | - | `-DB43_ARM_96E -DB43_ARM_96K` |
| c2 | + | - | + | - | `-DB43_ARM_96E -DB43_ARM_96H` |
| c3 | + | + | + | - | `-DB43_ARM_96E -DB43_ARM_96K -DB43_ARM_96H` |
| c4 | + | - | - | + | `-DB43_ARM_96E -DB43_ARM_96I` |
| c5 | + | + | - | + | `-DB43_ARM_96E -DB43_ARM_96K -DB43_ARM_96I` |
| c6 | + | - | + | + | `-DB43_ARM_96E -DB43_ARM_96H -DB43_ARM_96I` |
| c7 | + | + | + | + | all four |

`scripts/i96/build_arm.sh c0..c7` sets these flags.

### Predictions per arm

| arm | 0x025 | 0x033 |
|---|---|---|
| c0 | different | different |
| c1 | different | equal (H9-via-0x2c) |
| c2 | equal (H6-via-0x24) | different |
| c3 | equal | equal |
| c4 | equal only if H6-loopback | different |
| c5 | equal only if H6-loopback | equal |
| c6 | equal | different |
| c7 | equal | equal |

"equal" has the same meaning as in grid 1. c0 is the grid 2 baseline. It is expected to give the b1 counts.

### Refutation rules

- H9-via-0x2c is refuted if 0x033 stays different in c1, c3, c5 and c7. H9-other is then the working hypothesis. The next arm is the PHY 0x05a1-0x05ae block or PHY 0x0419.
- H6-via-0x24 is refuted if 0x025 stays different in c2, c3, c6 and c7.
- H6-loopback is refuted if 0x025 stays different in c4 and c5.
- If 0x025 is equal only in c6 or c7, both 96H and 96I are needed (interaction).
- If 0x025 differs in all eight arms, H6-other holds.
- 96K writes PHY 0x05a0 before the first 0x033 read. If 0x033 becomes equal in K arms, also compare the PHY 0x05a0 reads. A difference there is reported.
- A flag that changes a register outside its prediction is reported as an interaction.
- The void rules of grid 1 apply: link up, full trace, arrival, #82 noise registers, a second run of the best arm.

### Arrival checks (fork trace)

- 96K: RAD 0x002c, 0x022c, 0x042c writes, one per core per call of the afe/lpf stage. Bit 15 set and bit 14 clear in each write. PHY 0x05a0 writes: two per call, the second one with bit 1 clear. In arms without 96K these counts are 0.
- 96H: RAD 0x0024, 0x0224, 0x0424 writes go down by one per core per cal chain restore call. The 0x?1b and 0x?1c write counts stay the same.
- 96I: RAD 0x?20-0x?23, 0x?3a and 0x?3d writes from the loopback block are absent. In arms without 96I they are present.

## Grid 2 results (2026-12-13)

Builds 14149-14156 (c0-c7), chip runs 14158-14165, checks 14166-14173, arrival check 14174 (`scripts/i96/check_arrival2.sh`). 96E is on in all arms.

| arm | 96K | 96H | 96I | chip reads equal /280 | 0x025 | 0x033 |
|---|---|---|---|---|---|---|
| c0 | - | - | - | 213 | different | different |
| c1 | + | - | - | 217 | different | different |
| c2 | - | + | - | 205 | different | different |
| c3 | + | + | - | 213 | different | different |
| c4 | - | - | + | 217 | different | different |
| c5 | + | - | + | 217 | different | different |
| c6 | - | + | + | 217 | different | different |
| c7 | + | + | + | 205 | different | different |

The first difference of 0x025 (mask 0x0180) and 0x033 (mask 0x0100) is at the same access in all arms.

Arrival (write counts in the whole run):

| check | c0 | c1 (K) | c2 (H) | c4 (I) | c7 (K H I) |
|---|---|---|---|---|---|
| RAD 0x?2c | 0 | 6 | 0 | 0 | 6 |
| PHY 0x05a0 | 0 | 4 | 0 | 0 | 4 |
| RAD 0x?24 | 18 | 18 | 12 | 18 | 12 |
| RAD 0x?3a | 27 | 27 | 27 | 0 | 0 |
| RAD 0x?3d | 18 | 18 | 18 | 0 | 0 |

All three arms arrived. So:

- H9 through 0x?2c and the 0x05a0 bracket is refuted. 0x033 bit 8 differs in c1, c3, c5, c7.
- H6 through the 0x?24 write-back is refuted. 0x025 differs in c2, c3, c6, c7.
- The loopback branch of H6 is refuted. 0x025 differs in c4-c7.
- Main effects on equal chip reads, against c0: 96K +4, 96I +4, 96H -8. The effects are not additive (c3 213, c7 205). Which reads change is not checked.
- The remaining explanation from the trace analysis: macOS does a full re-init (two PHY 0x0001 pulses, PHY 0x0419, the PHY 0x05a1-0x05ae block) before its first 0x033 read and before its second tempsense call. The fork does not.

## Grid 3 (96L, 96M, 96N)

Written before the chip runs. Source: the read-only trace analysis after grid 1 and the grid 2 results. 96E is on in every arm of grid 3. 96F, 96G, 96H, 96I and 96K are off.

### Hypotheses

- H10 (0x033): macOS does a PHY re-init before its first 0x033 read. The fork does not. One or more of three re-init steps sets the 0x033 bit 8 state:
  - H10-L: the PHY 0x05a1-0x05ae and 0x05c1-0x05ca block (rev >= 2 layout).
  - H10-M: the two PHY 0x0001 reset pulses inside the forced clock and the PHY 0x019e gate.
  - H10-N: the PHY 0x0419 write.
- H10-none (0x033): none of the three steps changes bit 8. The cause is a different re-init step (for example the PHY table loads or the radio PLL block).
- H6-reinit (0x025): the same re-init steps also set the state that the second tempsense call reads. The arms run only before the first 0x033 read, so this is a weak test of H6.

### Arms

- `B43_ARM_96L`: in the rev >= 2 branch of the pdet-on-reset step, the 0x05a1-0x05ae and 0x05c1-0x05ca writes in the macOS order. Where macOS reads and writes back the same value, the arm does the same.
- `B43_ARM_96M`: in the pre-init frontend step, two reset pulses on PHY 0x0001 bit 14. Each pulse is inside the forced clock and the PHY 0x019e gate (bits 1 and 0), as macOS does it.
- `B43_ARM_96N`: in the pre-init frontend step, a read and write-back of PHY 0x0419, as macOS does it.

All three arms run before the per-core 0x033 loop in the pre-init frontend step. So each arm runs before the first fork 0x033 read. The macOS order is L, then M, then N. The arms keep this order.

| arm | 96E | 96L | 96M | 96N | KCFLAGS |
|---|---|---|---|---|---|
| d0 | + | - | - | - | `-DB43_ARM_96E` |
| d1 | + | + | - | - | `-DB43_ARM_96E -DB43_ARM_96L` |
| d2 | + | - | + | - | `-DB43_ARM_96E -DB43_ARM_96M` |
| d3 | + | + | + | - | `-DB43_ARM_96E -DB43_ARM_96L -DB43_ARM_96M` |
| d4 | + | - | - | + | `-DB43_ARM_96E -DB43_ARM_96N` |
| d5 | + | + | - | + | `-DB43_ARM_96E -DB43_ARM_96L -DB43_ARM_96N` |
| d6 | + | - | + | + | `-DB43_ARM_96E -DB43_ARM_96M -DB43_ARM_96N` |
| d7 | + | + | + | + | all four |

`scripts/i96/build_arm.sh d0..d7` sets these flags.

### Predictions per arm

| arm | 0x033 | 0x025 |
|---|---|---|
| d0 | different | different |
| d1 | equal only if H10-L | different |
| d2 | equal only if H10-M | different |
| d3 | equal if H10-L or H10-M | different |
| d4 | equal only if H10-N | different |
| d5 | equal if H10-L or H10-N | different |
| d6 | equal if H10-M or H10-N | different |
| d7 | equal unless H10-none | different unless H6-reinit |

"equal" has the same meaning as in grid 1. d0 is the grid 3 baseline. It is expected to give the c0 counts.

### Refutation rules

- H10-L is refuted if 0x033 stays different in d1, d3, d5 and d7.
- H10-M is refuted if 0x033 stays different in d2, d3, d6 and d7.
- H10-N is refuted if 0x033 stays different in d4, d5, d6 and d7.
- If 0x033 is equal only in arms with two of the flags, the two steps are needed together (interaction).
- If 0x033 differs in all eight arms, H10-none holds. The next arm is the PHY table loads or the radio PLL block before the first 0x033 read.
- H6-reinit is refuted for these steps if 0x025 differs in all eight arms. This does not refute a re-init before the second tempsense call.
- A flag that changes a register outside its prediction is reported as an interaction.
- The void rules of grid 1 apply: link up, full trace, arrival, #82 noise registers, a second run of the best arm.

### Arrival checks (fork trace)

In c0 (grid 2) the fork writes none of PHY 0x05a1-0x05ae, 0x05c1-0x05ca and 0x0419 in the whole run. It writes PHY 0x0001 first after its first 0x033 read.

- 96L: 28 PHY writes per call of the pdet-on-reset step: 0x05a1 x2, 0x05a2-0x05a9 x1 each, 0x05c6-0x05c9 x1 each, 0x05ca x2, 0x05ab x8, 0x05c1 x1, 0x05ac x1, 0x05ad x1, 0x05ae x1. The first set comes before the first 0x033 read. The step has two call sites. The run count is 28 times the number of calls of the step. In arms without 96L these counts are 0.
- 96M: 4 PHY 0x0001 writes and 8 PHY 0x019e writes before the first 0x033 read. Each 0x0001 pair sets bit 14 and then clears it. In arms without 96M there is no PHY 0x0001 write before the first 0x033 read.
- 96N: one PHY 0x0419 write before the first 0x033 read, and none in the rest of the run. In arms without 96N the count is 0.
- For each arm, the arm's first writes come before the first 0x033 read. If an arm's write comes after the first 0x033 read, the arm is void.

## Grid 3 results (2026-12-13)

Builds 14175-14182 (d0-d7), chip runs 14183-14190, checks 14192-14199, arrival check 14200 (`scripts/i96/check_arrival3.sh`). 96E is on in all arms.

| arm | 96L | 96M | 96N | chip reads equal /280 | 0x033 first difference | 0x025 |
|---|---|---|---|---|---|---|
| d0 | - | - | - | 217 | access 0, read, bit 8 | different |
| d1 | + | - | - | 224 | access 0, read, bit 8 | different |
| d2 | - | + | - | 217 | access 1, write, mask 0xe000 | different |
| d3 | + | + | - | 224 | access 1, write, mask 0xe000 | different |
| d4 | - | - | + | 218 | access 0, read, bit 8 | different |
| d5 | + | - | + | 225 | access 0, read, bit 8 | different |
| d6 | - | + | + | 218 | access 1, write, mask 0xe000 | different |
| d7 | + | + | + | 225 | access 1, write, mask 0xe000 | different |

Arrival (PHY writes in the whole run / before the first RAD 0x033 read):

| check | d0 | d1 (L) | d2 (M) | d4 (N) | d7 (L M N) |
|---|---|---|---|---|---|
| 0x05a1-0x05ae | 0 / 0 | 42 / 21 | 0 / 0 | 0 / 0 | 42 / 21 |
| 0x05c1-0x05ca | 0 / 0 | 14 / 7 | 0 / 0 | 0 / 0 | 14 / 7 |
| 0x0001 | 80 / 0 | 80 / 0 | 84 / 4 | 80 / 0 | 84 / 4 |
| 0x019e | 2325 / 0 | 2325 / 0 | 2333 / 8 | 2325 / 0 | 2333 / 8 |
| 0x0419 | 0 / 0 | 0 / 0 | 0 / 0 | 1 / 1 | 1 / 1 |

All three arms arrived before the first 0x033 read. So:

- H10-M holds: the first RAD 0x033 read is equal to macOS in all four arms with 96M and in none without it. The two PHY 0x0001 reset pulses clear bit 8.
- H10-L and H10-N are refuted for 0x033.
- 0x033 now first differs at the next access, the fork pre-init write: field [15:13] differs (mask 0xe000).
- 0x025 differs in all arms. H6-reinit is refuted for these three steps.
- Main effects on equal chip reads: 96L +7, 96N +1, 96M 0. The effects add (d7 225 = 217 + 7 + 1).

## Grid 4 (96O, 96P)

Written before the chip runs. Source: the read-only trace analysis of d2 and d7 after grid 3. 96E, 96L, 96M and 96N are on in every arm of grid 4. 96F, 96G, 96H, 96I and 96K are off.

### Hypotheses

- H11 (0x033): the fork writes the wrong 0x033 field [15:12]. macOS writes b15 set, b14 clr, b13 set, b12 clr in all its writes. The fork writes b15 clr, b14 set, b13 clr, b12 clr. The fork has two write sites: the pre-init frontend step and the channel setup step.
- H11-none (0x033): the field change does not make 0x033 equal. Another step after the first write changes 0x033.
- H12 (0x025): the radio tempsense block needs the two reset pulses before tempsense call 2. In call 1 the block reacts in the fork and in macOS. In call 2 it reacts only in macOS. macOS does a full re-init between the calls. The fork does not.
- H12-none (0x025): the reset pulses before call 2 do not change the call 2 reaction. Another re-init step is needed (for example the radio PLL block and the power-on step).

### Arms

- `B43_ARM_96O`: the 0x033 field [15:12] is b15 set, b14 clr, b13 set, b12 clr at both write sites. The 96G change of the 0x?728 field is not part of this arm.
- `B43_ARM_96P`: the two reset pulses of 96M run again in the bss-up step, just before its tempsense call. The pulses are in one helper. 96M and 96P call the same helper.

| arm | 96E 96L 96M 96N | 96O | 96P | KCFLAGS |
|---|---|---|---|---|
| e0 | + | - | - | `-DB43_ARM_96E -DB43_ARM_96L -DB43_ARM_96M -DB43_ARM_96N` |
| e1 | + | + | - | e0 and `-DB43_ARM_96O` |
| e2 | + | - | + | e0 and `-DB43_ARM_96P` |
| e3 | + | + | + | e0 and `-DB43_ARM_96O -DB43_ARM_96P` |

`scripts/i96/build_arm.sh e0..e3` sets these flags.

### Predictions per arm

| arm | 0x033 | 0x025 |
|---|---|---|
| e0 | different (access 1, write) | different |
| e1 | equal only if H11 | different |
| e2 | different (access 1, write) | equal only if H12 |
| e3 | equal only if H11 | equal only if H12 |

"equal" has the same meaning as in grid 1. e0 is the grid 4 baseline. It is expected to give the d7 counts (225 equal chip reads). Under H12, three call 2 reactions also become equal to macOS: 0x?0e bit 0, 0x?25 bits 8 and 7, 0x?24 bit 9.

### Refutation rules

- H11 is refuted if 0x033 stays different at access 1 in e1 and e3 with the 96O writes arrived.
- If 0x033 is equal at access 1 and differs at a later access, H11 holds for the write. The later access is the next step.
- H12 is refuted if 0x025 stays different in e2 and e3 with the 96P pulses arrived. The next arm is the radio PLL block and the power-on step before tempsense call 2.
- If 0x025 is equal only in e3, the two changes are needed together (interaction).
- A flag that changes a register outside its prediction is reported as an interaction.
- The void rules of grid 1 apply: link up, full trace, arrival, #82 noise registers, a second run of the best arm.

### Arrival checks (fork trace)

- 96O: count the fork 0x?33 writes with field [15:13] as b15 set, b14 clr, b13 set. In e1 and e3 all 9 writes (3 per core) have this field. In e0 and e2 the count is 0.
- 96P: count PHY 0x0001 and PHY 0x019e writes between the end of tempsense call 1 and the start of tempsense call 2. e2 and e3 have 4 more PHY 0x0001 writes and 8 more PHY 0x019e writes there than e0. If the extra writes are not between the two calls, the arm is void. This check also confirms which fork call site gives call 2.

## Grid 4 results (2026-12-13)

Builds 14201-14204 (e0-e3), chip runs 14208-14211, checks 14214-14217, arrival check 14218 (`scripts/i96/check_arrival4.sh`).

| arm | 96O | 96P | chip reads equal /280 | 0x033 first difference | 0x025 |
|---|---|---|---|---|---|
| e0 | - | - | 225 | access 1, write, mask 0xe000 | different |
| e1 | + | - | 225 | access 2, read (mac #51518), mask 0xc000 | different |
| e2 | - | + | 225 | access 1, write, mask 0xe000 | different |
| e3 | + | + | 225 | access 2, read (mac #51518), mask 0xc000 | different |

Arrival:

| check | e0 | e1 | e2 | e3 |
|---|---|---|---|---|
| RAD 0x?33 writes / with 96O field | 9 / 0 | 9 / 9 | 9 / 0 | 9 / 9 |
| PHY 0x0001 writes / after first 0x033 read | 84 / 80 | 84 / 80 | 84 / 80 | 84 / 80 |
| PHY 0x019e writes / after first 0x033 read | 2333 / 2325 | 2333 / 2325 | 2333 / 2325 | 2333 / 2325 |

- 96O arrived in e1 and e3 (9 of 9 writes). The 0x033 pre-init write is now equal to macOS. H11 holds for the write.
- 0x033 now first differs at a later read, mac #51518, in field [15:14] (mask 0xc000). This read is inside the macOS re-init between the two tempsense calls.
- 96P did not arrive: e2 and e3 have the same PHY 0x0001 and 0x019e counts as e0. The `b43_phy_ac_bss_up()` site did not run its pulses in this run (it returns early when `cac_pending` is false). The 96P arm is void. H12 is not tested.
- Equal chip reads stay at 225 in all arms. 0x025 differs in all arms.
- Next: find the fork call site of the second tempsense (line ~7113 or the watchdog), and put the 96P pulses there.

## Grid 5 (96Q)

96Q puts the 96M reset pulses in `b43_phy_ac_op_channel_calibrate()`, just before its tempsense. That is the per-tune site. The 96P site in `b43_phy_ac_bss_up()` did not run in grid 4.

| arm | flags |
|---|---|
| f0 | 96E 96L 96M 96N 96O |
| f1 | f0 + 96Q |

- H12: the chip does not react in tempsense call 2 because the fork has no reset pulses before it. Prediction: in f1, RAD 0x?25 bits 8-7 are equal to macOS at mac #56033. Refuted if the pulses arrive and the bits still differ.
- H12-none: the pulses do not change 0x025. Then the next arm is the PLL block before call 2.
- Arrival: f1 has more PHY 0x0001 and 0x019e writes after the first 0x033 read than f0 (`scripts/i96/check_arrival4.sh`). If the counts are equal, f1 is void.
- Two arms only: f0 repeats e1 as the same-session baseline.

## Grid 5 results (2026-12-13)

Builds 14222-14223, chip runs 14224-14225 (run dirs 145759, 145832), checks 14228-14229, arrival 14230.

| arm | chip reads equal /280 | 0x033 first difference | 0x025 first difference | PHY 0x0001 / 0x019e writes after first 0x033 read |
|---|---|---|---|---|
| f0 | 225 | mac #51518, read, mask 0xc000 | mac #56033, read, mask 0x0180 | 80 / 2325 |
| f1 (96Q) | 225 | mac #51518, read, mask 0xc000 | mac #56033, read, mask 0x0180 | 84 / 2333 |

- 96Q arrived: f1 has 4 more PHY 0x0001 writes and 8 more PHY 0x019e writes than f0.
- 0x025 still differs. Equal chip reads stay at 225.
- The last 0x025 write before the differing read moves from fork #23481 (f0) to #23519 (f1). So the 96Q pulses fall before tempsense call 1, not between call 1 and call 2 (inference from op order, no function trace). The per-tune site runs before the first tempsense.
- H12 is still not tested: no arm has put the pulses between the two calls.
- Next: find which fork path makes tempsense call 2 (watchdog `b43_phy_ac_wd_body()` or a second tune), and put the pulses there only.

## Grid 6 (96R)

Op patterns put tempsense call 2 in the watchdog, `b43_phy_ac_wd_body()`: a counter-block stats poll, then MAC suspend, then the tempsense (f1 #44042-#44185). No log marker confirms it.

96R runs the 96M pulses once, after `b43_mac_suspend()` and before the tempsense in `b43_phy_ac_wd_body()`. A function-static flag limits it to the first watchdog tempsense. Each run loads the module once.

| arm | flags |
|---|---|
| f0 (baseline, run again) | 96E 96L 96M 96N 96O |
| g1 | f0 + 96R |

- H12: with the pulses between the calls, RAD 0x?25 bits 8-7 equal macOS at mac #56033. Refuted if the pulses arrive between the calls and the bits still differ.
- H12-none: then the next arm is the PLL block before call 2.
- Arrival: g1 has 4 more PHY 0x0001 and 8 more PHY 0x019e writes than f0, all after the call 1 restore of RAD 0x0025 and before the call 2 save read. Otherwise g1 is void.

## Grid 6 results (2026-12-13)

Build 14232 (g1), chip runs 14233 (f0 again, run dir 150854) and 14234 (g1, 150954), checks 14235-14236, arrival 14237.

| arm | chip reads equal /280 | 0x025 at mac #56033 | PHY 0x0001 / 0x019e writes after first 0x033 read | call 1 restore / call 2 RMW read (fork op) |
|---|---|---|---|---|
| f0 | 225 | different | 80 / 2325 | #23471 / #44214 |
| g1 (96R) | 221 | different | 84 / 2333 | #23479 / #44580 |

- 96R arrived: 4 more PHY 0x0001 and 8 more PHY 0x019e writes.
- Placement: call 1 restore moves by 8 ops only, and call 2 RMW read moves by 366 ops. So the pulses fall between the two calls (inference from op order).
- 0x025 bits 8-7 still differ at call 2. H12 is refuted: the reset pulses before call 2 do not make the chip react.
- Equal chip reads drop from 225 to 221. 96R is not a fix candidate.
- Next: H12-none branch. The other step in the macOS re-init between the calls is the RAD 0x8xx PLL block with power-on (grid 4 analysis, mac #47996-#51580).

## Grid 7 (96S, 96T)

Between the calls, macOS does a core reset, a radio init, and a PLL program again. The fork does none of these before call 2.

Both arms sit in `b43_phy_ac_wd_body()`, after `b43_mac_suspend()` and before the tempsense. A function-static flag runs each arm once. With both arms on, 96S runs first.

- 96S: radio init, power-on, RC cal, and AFE/LPF stage, as in `b43_phy_ac_op_software_rfkill()`.
- 96T: radio channel setup for `dev->phy.ac->cal_freq`, as in `b43_phy_ac_op_switch_channel()`. If the table has no entry, 96T does nothing.

| arm | flags |
|---|---|
| h0 (= f0) | 96E 96L 96M 96N 96O |
| h1 | h0 + 96S |
| h2 | h0 + 96T |
| h3 | h0 + 96S + 96T |

- H13: the radio init restores the tempsense block. Refuted if 96S arrives in h1 and h3 and RAD 0x?25 bits 8-7 still differ.
- H14: the PLL program restores the tempsense block. Refuted if 96T arrives in h2 and h3 and the bits still differ.
- H13/H14-none: all four arms differ. Then the next arm is the core reset (WRAP 0x0800) and the PMU block.

Predictions for the winning arm:
- RAD 0x?25 bits 8-7 are set at mac #56033.
- At call 2, RAD 0x?0e bit 0 reads clr and RAD 0x?24 bit 9 reads set, as at call 1.
- If only h3 changes, the cause is the two steps together.

Arrival (`scripts/i96/arrival7.py`). The window starts at the 2nd RAD write to 0x025 (call 1 restore). It ends at the 3rd RAD read of 0x025 (call 2 save read).
- 96S: 3 more writes each to RAD 0x?3c, 0x?16e and 0x?0b than h0.
- 96T: 41 more RAD writes to 0x8xx than h0. In h3, count only the PLL addresses 0x892-0x89c and 0x8c4-0x8e8. The init writes other 0x8xx addresses.
- h0-like baseline (g1 run 150954, window #23479-#44567): 0x?3c 0, 0x?16e 2, 0x?0b 2, 0x8xx 0, PLL-only 0.
- If an arm does not arrive in the window, that arm is void.

Risk: the tune or the link can fail after call 2. The run reads only the init order, so this is acceptable for this experiment. A link loss after call 2 is reported, not void.

## Grid 7 results (2026-12-13)

Builds 14244-14246 (h1-h3), h0 reuses build 14222. Chip runs 14247 (h0), 14250 (h1), 14253 (h2), 14254 (h3); 14251 and 14252 failed because they started before their builds ended. Checks 14255-14258, arrival 14259.

| arm | 96S | 96T | chip reads equal /280 | 0x025 | 0x033 first difference |
|---|---|---|---|---|---|
| h0 | - | - | 221 | differs at mac #56033, mask 0x0180 | mac #51518, mask 0xc000 |
| h1 | + | - | 228 | equal | mac #51518, mask 0xc000 |
| h2 | - | + | 224 | differs at mac #56033, mask 0x0180 | mac #51518, mask 0xc000 |
| h3 | + | + | 227 | equal | mac #51518, mask 0xc000 |

Arrival, in the window from the call 1 restore to the call 2 save read:

| check | h0 | h1 | h2 | h3 |
|---|---|---|---|---|
| RAD 0x?3c writes | 0 | 3 | 0 | 3 |
| RAD 0x?16e writes | 2 | 5 | 2 | 5 |
| RAD 0x?0b writes | 2 | 5 | 2 | 5 |
| RAD 0x8xx writes | 0 | 13 | 41 | 54 |
| PLL-only writes | 0 | 0 | 37 | 37 |

- Both arms arrived in the window.
- H13 holds: with 96S, RAD 0x?25 is equal to macOS at tempsense call 2 (h1, h3). Without 96S it differs (h0, h2).
- H14 is refuted for 0x025: 96T alone does not change it.
- 0x025 now has no differing access in h1 and h3.
- h0 repeats the f0 flags and gives 221, where f0 gave 225 in grids 5 and 6. So equal chip reads vary by about 4 between runs of the same build. Differences below 4 are not significant.
- 96S is a fix candidate: the radio init sequence must run again before the second tempsense, as macOS does in its re-init. The exact sub-step (init, pwron, rccal or afe_lpf_stage) is not isolated yet.
- 0x033 still first differs at mac #51518 (mask 0xc000) in all arms.

## Grid 8 (96S sub-steps)

Grid 8 splits 96S into four steps. Each step has its own define. The block keeps the step order and the once-only flag. `-DB43_ARM_96S` still turns on all four steps.

| bit | define | step |
|---|---|---|
| 0 | `B43_ARM_96S_INIT` | `b43_radio_2069_init()` |
| 1 | `B43_ARM_96S_PWRON` | `b43_radio_2069_pwron()` |
| 2 | `B43_ARM_96S_RCCAL` | `b43_radio_2069_rccal()` |
| 3 | `B43_ARM_96S_LPF` | `b43_radio_2069_afe_lpf_stage()` |

Arm kN is f0 plus the steps of the bits of N. k0 = f0. k15 = f0 + all four (= h1).

| arm | INIT | PWRON | RCCAL | LPF |
|---|---|---|---|---|
| k0 | - | - | - | - |
| k1 | + | - | - | - |
| k2 | - | + | - | - |
| k3 | + | + | - | - |
| k4 | - | - | + | - |
| k5 | + | - | + | - |
| k6 | - | + | + | - |
| k7 | + | + | + | - |
| k8 | - | - | - | + |
| k9 | + | - | - | + |
| k10 | - | + | - | + |
| k11 | + | + | - | + |
| k12 | - | - | + | + |
| k13 | + | - | + | + |
| k14 | - | + | + | + |
| k15 | + | + | + | + |

Hypotheses:
- H15: RC cal alone makes RAD 0x025 equal.
- H16: radio init alone makes RAD 0x025 equal.
- H17: radio init makes RAD 0x025 equal only together with power-on or the AFE/LPF stage.

Predictions for RAD 0x025 at tempsense call 2:
- H15: equal in every arm with RCCAL (k4-k7, k12-k15). Differs in all other arms.
- H16: equal in every arm with INIT (odd k). Differs in every even k.
- H17: differs in k1. Equal in k3, k9, k11 and the arms that add RCCAL to these (k7, k13, k15). Differs in every arm without INIT.
- k0 and k15 must repeat h0 (differs) and h1 (equal). If not, the grid is void.

Refutation:
- H15 is refuted if an arm with RCCAL that arrives still differs, or an arm without RCCAL is equal.
- H16 is refuted if k1 differs, or an arm without INIT is equal.
- H17 is refuted if k1 is equal, or k3, k9 and k11 all differ.
- If none holds, 0x025 needs a step combination that the three hypotheses do not name. Read the full 16-arm table.

Equal chip reads vary by about 4 between runs of one build (grid 7: h0 221, f0 225). Differences below 4 are not significant. The 0x025 verdict uses only the 0x025 accesses.

Arrival (`scripts/i96/arrival7.py`, same window as grid 7, call 1 restore to call 2 save read). h1 gave 3/5/5 and h0 gave 0/2/2 for RAD 0x?3c, 0x?16e, 0x?0b. From the code:
- INIT gives +3 at 0x?3c and +3 at 0x?16e. These are the 96E sets in `b43_radio_2069_init()`, one per core, 3 cores. f0 has 96E, so the sets run in the replay.
- PWRON gives +3 at 0x?0b. `b43_radio_2069_pwron()` writes RAD 0x40b three times (clear kick, set kick, clear kick). The polls are reads.
- RCCAL and LPF write none of the three counters. RCCAL arrival shows as RAD 0x410-0x416 and 0x8ea writes. LPF arrival shows as RAD 0x?45 and 0x?49 writes.
- Expected per arm: 0x?3c = 3 x INIT, 0x?16e = 2 + 3 x INIT, 0x?0b = 2 + 3 x PWRON.
- `arrival7.py` does not count the RCCAL and LPF marks. A step without a count is reported as arrival not measured. It is not void.

## Grid 8 results (2026-12-13)

Builds 14262-14277, chip runs 14279-14294 (k0-k15, in that order, one at a time), checks 14298-14313, arrival 14317 (first try 14297 ran before the checks wrote `decode/hw.ops` and failed). Arm, build, run and run dir map: scratchpad `i96-grid8-order.txt`.

| arm | INIT | PWRON | RCCAL | LPF | equal /280 | 0x025 | 0x?3c | 0x?16e | 0x?0b | 0x8xx |
|---|---|---|---|---|---|---|---|---|---|---|
| k0 | - | - | - | - | 213 | differs | 0 | 2 | 2 | 0 |
| k1 | + | - | - | - | 226 | equal | 3 | 5 | 2 | 4 |
| k2 | - | + | - | - | 223 | differs | 0 | 2 | 5 | 8 |
| k3 | + | + | - | - | 224 | equal | 3 | 5 | 5 | 12 |
| k4 | - | - | + | - | 214 | differs | 0 | 2 | 2 | 1 |
| k5 | + | - | + | - | 225 | equal | 3 | 5 | 2 | 5 |
| k6 | - | + | + | - | 206 | differs | 0 | 2 | 5 | 9 |
| k7 | + | + | + | - | 225 | equal | 3 | 5 | 5 | 13 |
| k8 | - | - | - | + | 222 | differs | 0 | 2 | 2 | 0 |
| k9 | + | - | - | + | 229 | equal | 3 | 5 | 2 | 4 |
| k10 | - | + | - | + | 232 | differs | 0 | 2 | 5 | 8 |
| k11 | + | + | - | + | 227 | equal | 3 | 5 | 5 | 12 |
| k12 | - | - | + | + | 227 | differs | 0 | 2 | 2 | 1 |
| k13 | + | - | + | + | 228 | equal | 3 | 5 | 2 | 5 |
| k14 | - | + | + | + | 227 | differs | 0 | 2 | 5 | 9 |
| k15 | + | + | + | + | 220 | equal | 3 | 5 | 5 | 13 |

Arrival (window call 1 restore to call 2 save read):
- INIT adds 3 to 0x?3c and 3 to 0x?16e, PWRON adds 3 to 0x?0b, in all 16 arms. This matches the code reading in Grid 8.
- RAD 0x8xx writes are 4 x INIT + 8 x PWRON + 1 x RCCAL in all 16 arms. So RCCAL arrived too.
- LPF adds no counted write. Its arrival is not measured.

Verdicts:
- H16 holds: INIT alone makes RAD 0x025 equal to macOS at tempsense call 2. All 8 arms with INIT are equal, all 8 without INIT differ, at the same op (mac #56033, mask 0x0180).
- H15 is refuted: RCCAL arrived (k4) and 0x025 still differs.
- H17 is refuted: k1 has INIT only and 0x025 is equal.
- The equal count of chip reads spreads from 206 to 232 across arms, with no pattern by bit. This spread is wider than the about 4 seen in Grid 7. The count is not used to compare arms. Only the equal or differ verdict of 0x025 is used.

Next: find which part of `b43_radio_2069_init()` sets RAD 0x025 bits 7-8 for call 2, and where macOS runs that init between the calls.

## Grid 9 (init end state vs pulse)

`b43_radio_2069_init()` never writes RAD 0x?25. Grid 9 replays two parts of its epilogue once, at the 96S place in `b43_phy_ac_wd_body()`, with the same once-only flag style and guard. The replays copy the statements. They do not call init.

| define | part | statements (`b43-next/phy_ac.c`) |
|---|---|---|
| `B43_ARM_96V` | pulse | 1205-1210: clear RAD 0x40c bit 4, PHY 0x0408 field 0x03c7 = 0x0006, 100 us, set RAD 0x40c bit 4, PHY 0x0417 = 0x000d, 100 us |
| `B43_ARM_96U` | end state | 1211-1214: PHY 0x0408 field 0x03c7 = 0x0002, PHY 0x0728 = saved \| 0x0180, PHY 0x0417 = 0x0004, PHY 0x0728 = saved & 0xfeff |

The bit 4 writes of 0x40c are radio writes, not PHY writes. U reads PHY 0x0728 first, because init reads it at its start. When both run, V runs first, as in init.

| arm | 96U | 96V |
|---|---|---|
| m0 (= f0) | - | - |
| m1 | + | - |
| m2 | - | + |
| m3 | + | + |

Hypotheses:
- H18: the end state U alone makes RAD 0x025 equal.
- H19: the pulse V alone makes RAD 0x025 equal.
- H20: U and V are both needed.
- H21: neither is enough. The per-core loop or the inittab upload in init matters.

Predictions for RAD 0x025 at tempsense call 2:

| arm | H18 | H19 | H20 | H21 |
|---|---|---|---|---|
| m0 | differs | differs | differs | differs |
| m1 | equal | differs | differs | differs |
| m2 | differs | equal | differs | differs |
| m3 | equal | equal | equal | differs |

Refutation:
- H18 is refuted if m1 arrives and differs, or m2 is equal.
- H19 is refuted if m2 arrives and differs, or m1 is equal.
- H20 is refuted if m1 or m2 is equal, or m3 arrives and differs.
- H21 is refuted if any arm that arrives is equal.
- m0 must repeat k0 (differs). If not, the grid is void.

Arrival. `scripts/i96/arrival7.py` counts RAD writes only, so it cannot see U or V. `scripts/i96/arrival9.py` (run by `check_arrival9.sh RUN_DIR ...`) uses the same window. It counts PHY writes to 0x0408, 0x040c, 0x0417, 0x0728, and RAD writes to 0x40c. Extra writes per arm against m0, from the code:

| counter | U adds | V adds |
|---|---|---|
| PHY 0x0408 | 1 | 1 |
| PHY 0x040c | 0 | 0 |
| PHY 0x0417 | 1 | 1 |
| PHY 0x0728 | 2 | 0 |
| RAD 0x40c | 0 | 2 |

An arm whose counts do not match m0 plus this table did not arrive. Its verdict is void.

## Grid 9 results (2026-12-13)

Builds 14320-14323, chip runs 14324-14327 (m0-m3, in that order), checks 14328-14331, arrival 14332 (`check_arrival9.sh`). Run dirs: scratchpad `i96-grid9-order.txt`.

| arm | U | V | equal /280 | 0x025 | PHY 0x0408 | PHY 0x0417 | PHY 0x0728 | RAD 0x40c |
|---|---|---|---|---|---|---|---|---|
| m0 | - | - | 225 | differs (mac #56033) | 0 | 0 | 18 | 0 |
| m1 | + | - | 225 | differs (mac #56033) | 1 | 1 | 20 | 0 |
| m2 | - | + | 192 | differs (mac #56033) | 1 | 1 | 18 | 2 |
| m3 | + | + | 225 | differs (mac #56033) | 2 | 2 | 20 | 2 |

- Arrival: every arm matches m0 plus the table above exactly. U and V arrived.
- 0x033 differs first at mac #51518 (mask 0xc000) in all four arms, as in Grids 7 and 8.
- m0 repeats Grid 8 k0 (0x025 differs at the same op). The grid is valid.

Verdicts:
- H18 is refuted: U arrived (m1) and 0x025 differs.
- H19 is refuted: V arrived (m2) and 0x025 differs.
- H20 is refuted: both arrived (m3) and 0x025 differs.
- H21 holds by elimination: the effect of the full init (Grid 8) comes from another part of it, the per-core loop or the inittab upload.
- m2 has 33 fewer equal reads than m0. The pulse changes other reads. Which ones is not checked.

Next: split the per-core loop (phy_ac.c about 1183-1192) and the inittab upload (`r2069_upload_inittabs()`) into two arms, same place and guard.

## Grid 10 (inittab vs per-core loop)

Grid 10 replays the rest of `b43_radio_2069_init()` once, at the 96U/96V place in `b43_phy_ac_wd_body()`, with the same once-only flag style and guard. The replays copy the statements. They do not call init. Every statement of init is in exactly one of U, V, W, X, Y.

| define | part | statements (`b43-next/phy_ac.c`) |
|---|---|---|
| `B43_ARM_96W` | inittab upload | 1159-1160: `r2069_upload_inittabs()` (24 RAD writes, `b43_r2069_prefregs_rev4` in `radio_2069.c` 1034-1044), same chip guard |
| `B43_ARM_96X` | per-core loop | 1183-1192: per core (stride 0x200) maskset RAD 0x?126, 0x?127, 0x?06f three times, 0x?065 |
| `B43_ARM_96Y` | rest | 1129 read PHY 0x0728, 1136-1151 PHY prologue with the 1032 us hold, 1163-1170 RAD 0x096b, 0x096c, 0x0407, 0x055e sets, 1193-1201 the 96E per-core sets of 0x?3c and 0x?16e |

When several are on, they run in init's order: Y prologue, W, Y body sets, X, Y 96E sets.

| arm | 96W | 96X | 96Y |
|---|---|---|---|
| p0 (= f0) | - | - | - |
| p1 | + | - | - |
| p2 | - | + | - |
| p3 | + | + | - |
| p4 | - | - | + |
| p5 | + | + | + |

Hypotheses:
- H22: the inittab upload W alone makes RAD 0x025 equal.
- H23: the per-core loop X alone makes RAD 0x025 equal.
- H24: W and X are both needed.
- H25: Y is needed (alone or with W and X).

Predictions for RAD 0x025 at tempsense call 2:

| arm | H22 | H23 | H24 | H25 |
|---|---|---|---|---|
| p0 | differs | differs | differs | differs |
| p1 | equal | differs | differs | differs |
| p2 | differs | equal | differs | differs |
| p3 | equal | equal | equal | differs |
| p4 | differs | differs | differs | equal or differs |
| p5 | equal | equal | equal | equal |

Refutation:
- H22 is refuted if p1 arrives and differs, or p2 or p4 is equal.
- H23 is refuted if p2 arrives and differs, or p1 or p4 is equal.
- H24 is refuted if p1, p2 or p4 is equal, or p3 arrives and differs.
- H25 is refuted if p1, p2 or p3 is equal, or p5 arrives and differs.
- If p5 arrives and differs, the full init effect of Grid 8 is not the sum of its statements at this place. Then check the order or the state that init reads.
- p0 must repeat m0 (0x025 differs at mac #56033). If not, the grid is void.

Arrival. `scripts/i96/arrival10.py` (run by `check_arrival10.sh RUN_DIR ...`) uses the window of `arrival9.py`. It counts RAD writes to the 24 inittab addresses (read from `b43_r2069_prefregs_rev4`), RAD writes to 0x?126, 0x?127, 0x?06f, 0x?065, 0x?3c, 0x?16e (cores 0-2), PHY writes to 0x0408, 0x040c, 0x0417, 0x0728, and all RAD writes. Extra writes per arm against p0, from the code (3 cores):

| counter | W adds | X adds | Y adds |
|---|---|---|---|
| RAD inittab addresses | 24 | 0 | 2 (0x0407, 0x055e) |
| RAD 0x?126 | 0 | 3 | 0 |
| RAD 0x?127 | 0 | 3 | 0 |
| RAD 0x?06f | 0 | 9 | 0 |
| RAD 0x?065 | 0 | 3 | 0 |
| RAD 0x?3c | 0 | 0 | 3 |
| RAD 0x?16e | 0 | 0 | 3 |
| PHY 0x0408 | 0 | 0 | 4 |
| PHY 0x040c | 0 | 0 | 1 |
| PHY 0x0417 | 0 | 0 | 1 |
| PHY 0x0728 | 0 | 0 | 1 |
| RAD writes total | 24 | 18 | 14 |

An arm whose counts do not match p0 plus this table did not arrive. Its verdict is void.

## Grid 10 results (2026-12-13)

Builds 14333-14338, chip runs 14339-14343 and 14345 (p0-p5, in that order), checks 14347-14352, arrival 14355 (`check_arrival10.sh`). Run dirs: scratchpad `i96-grid10-order.txt`.

| arm | W | X | Y | equal /280 | 0x025 | RAD total | inittab | per-core | 0x?3c | PHY 0x0408 |
|---|---|---|---|---|---|---|---|---|---|---|
| p0 | - | - | - | 225 | differs (mac #56033) | 416 | 0 | 0 | 0 | 0 |
| p1 | + | - | - | 225 | differs (mac #56033) | 440 | 24 | 0 | 0 | 0 |
| p2 | - | + | - | 222 | differs (mac #56033) | 434 | 0 | 18 | 0 | 0 |
| p3 | + | + | - | 225 | differs (mac #56033) | 458 | 24 | 18 | 0 | 0 |
| p4 | - | - | + | 189 | equal | 430 | 2 | 0 | 3 | 4 |
| p5 | + | + | + | 183 | equal | 472 | 26 | 18 | 3 | 4 |

- Arrival: every arm matches p0 plus the count table above exactly. W, X and Y arrived.
- p0 repeats m0 (0x025 differs at the same op). The grid is valid.
- 0x033 differs first at mac #51518 (mask 0xc000) in all six arms.

Verdicts:
- H22 is refuted: W arrived (p1) and 0x025 differs.
- H23 is refuted: X arrived (p2) and 0x025 differs.
- H24 is refuted: W and X arrived together (p3) and 0x025 differs.
- H25 holds: Y alone (p4) makes 0x025 equal to macOS.
- The arms with Y have about 36 fewer equal reads than p0. Y changes other reads too. Which ones is not checked.

Next: split Y into its four groups, each as one arm: the PHY prologue with the 1032 us hold (phy_ac.c 1136-1151), the radio sets of 0x096b, 0x096c, 0x0407, 0x055e (1163-1170), the 96E per-core 0x?3c and 0x?16e sets (1193-1201), and the PHY 0x0728 read (1129).

## Grid 11 (split of Y)

Grid 11 splits `B43_ARM_96Y` into four defines in the same block of `b43_phy_ac_wd_body()`. Each define guards one group of init statements. The groups run in init's order. `-DB43_ARM_96Y` still turns on all four.

| define | group | statements (`b43-next/phy_ac.c` init) |
|---|---|---|
| `B43_ARM_96Y1` | read | 1129: read PHY 0x0728 |
| `B43_ARM_96Y2` | PHY prologue | 1136-1151, with the 1032 us hold. It writes PHY 0x0728 from the 1129 value (1143), so Y2 also does the read of Y1 |
| `B43_ARM_96Y3` | radio body sets | 1163-1170: set RAD 0x096b (5 times), 0x096c, 0x0407, 0x055e |
| `B43_ARM_96Y4` | 96E sets | 1193-1201: per core set RAD 0x?3c bit 1 and 0x?16e bit 3 (needs 96E, which f0 has) |

Y1 alone is one PHY read. Its value is used only by Y2. A read does not change chip state, so Y1 has no arm of its own. It runs only in q5 and inside Y2.

| arm | Y2 | Y3 | Y4 |
|---|---|---|---|
| q0 (= f0) | - | - | - |
| q1 | + | - | - |
| q2 | - | + | - |
| q3 | - | - | + |
| q4 | + | + | - |
| q5 (= 96Y, = p4) | + | + | + |

Hypotheses:
- H26: the PHY prologue Y2 alone makes RAD 0x025 equal.
- H27: the radio body sets Y3 alone make RAD 0x025 equal.
- H28: the 96E sets Y4 alone make RAD 0x025 equal.
- H29: Y2 and Y3 are both needed.

Predictions for RAD 0x025 at tempsense call 2:

| arm | H26 | H27 | H28 | H29 |
|---|---|---|---|---|
| q0 | differs | differs | differs | differs |
| q1 | equal | differs | differs | differs |
| q2 | differs | equal | differs | differs |
| q3 | differs | differs | equal | differs |
| q4 | equal | equal | differs | equal |
| q5 | equal | equal | equal | equal |

Refutation:
- H26 is refuted if q1 arrives and differs, or q2 or q3 is equal.
- H27 is refuted if q2 arrives and differs, or q1 or q3 is equal.
- H28 is refuted if q3 arrives and differs, or q1, q2 or q4 is equal.
- H29 is refuted if q1, q2 or q3 is equal, or q4 arrives and differs.
- If q5 is equal and q1-q4 all differ, the effect needs Y4 with Y2 or Y3. Then the next grid crosses Y4 with them.

Void check: q0 must repeat p0 (0x025 differs at mac #56033). q5 must repeat p4 (0x025 equal). If either fails, the grid is void.

Arrival. `scripts/i96/arrival10.py` now also counts RAD writes to 0x096b and 0x096c. Extra writes per arm against q0, from the code (3 cores):

| counter | q1 | q2 | q3 | q4 | q5 |
|---|---|---|---|---|---|
| RAD inittab addresses (0x0407, 0x055e) | 0 | 2 | 0 | 2 | 2 |
| RAD 0x096b | 0 | 5 | 0 | 5 | 5 |
| RAD 0x096c | 0 | 1 | 0 | 1 | 1 |
| RAD 0x?3c | 0 | 0 | 3 | 0 | 3 |
| RAD 0x?16e | 0 | 0 | 3 | 0 | 3 |
| PHY 0x0408 | 4 | 0 | 0 | 4 | 4 |
| PHY 0x040c | 1 | 0 | 0 | 1 | 1 |
| PHY 0x0417 | 1 | 0 | 0 | 1 | 1 |
| PHY 0x0728 | 1 | 0 | 0 | 1 | 1 |
| RAD writes total | 0 | 8 | 6 | 8 | 14 |

An arm whose counts do not match q0 plus this table did not arrive. Its verdict is void.

## Grid 11 results (2026-12-13)

Builds 14357-14362, chip runs 14363-14367 and 14369 (q0-q5, in that order), checks 14370-14375, arrival 14376 (`check_arrival10.sh`). Run dirs: scratchpad `i96-grid11-order.txt`.

| arm | Y2 | Y3 | Y4 | equal /280 | 0x025 | RAD total | PHY 0x0408 | 0x096b | 0x?3c |
|---|---|---|---|---|---|---|---|---|---|
| q0 | - | - | - | 225 | differs (mac #56033) | 416 | 0 | 0 | 0 |
| q1 | + | - | - | 188 | equal | 416 | 4 | 0 | 0 |
| q2 | - | + | - | 221 | differs (mac #56033) | 424 | 0 | 5 | 0 |
| q3 | - | - | + | 222 | differs (mac #56033) | 422 | 0 | 0 | 3 |
| q4 | + | + | - | 186 | equal | 424 | 4 | 5 | 0 |
| q5 | + | + | + | 177 | equal | 430 | 4 | 5 | 3 |

- Arrival: every arm matches q0 plus the count table above exactly. Y2, Y3 and Y4 arrived.
- Void checks pass: q0 repeats p0 (0x025 differs at the same op), q5 repeats p4 (0x025 equal).
- 0x033 differs first at mac #51518 (mask 0xc000) in all six arms.

Verdicts:
- H26 holds: Y2 alone (q1) makes 0x025 equal to macOS.
- H27 is refuted: Y3 arrived (q2) and 0x025 differs.
- H28 is refuted: Y4 arrived (q3) and 0x025 differs.
- H29 is refuted: Y2 does not need Y3.
- The arms with Y2 have about 37 fewer equal reads than q0. Y2 changes other reads too. Which ones is not checked.

Next: split Y2 (phy_ac.c 1136-1151) into its PHY writes and the 1032 us hold, each as one arm.

## Grid 12 (split of Y2)

Grid 12 splits `B43_ARM_96Y2` into three defines in the same block of `b43_phy_ac_wd_body()`. The statements keep init's order. `-DB43_ARM_96Y2` and `-DB43_ARM_96Y` still turn on all three. Every sub-group also does the 0x0728 read of Y1 (1129).

| define | group | statements (`b43-next/phy_ac.c` init) |
|---|---|---|
| `B43_ARM_96Y2A` | static PHY writes | 1136 PHY 0x0415, 1137 0x040e, 1138 0x040c, 1139 maskset RFCTL_CMD (0x0408) to 0, 1140 0x0417, 1141 0x0416, 1143 0x0728 from the 1129 read, 1144 read 0x0720, 1145 write 0x0720, 1146 maskset RFCTL_CMD to 0 |
| `B43_ARM_96Y2B` | RFCTL_CMD arm pair | 1148 maskset RFCTL_CMD bits to 0x0001, 1151 maskset back to 0. This is a set/clear pair, so it stays in one group |
| `B43_ARM_96Y2C` | hold | 1150: `fsleep(1032)` only, no register access |

0x0728 is written from the read in Y2A, so the read and the write stay in Y2A. The 0x0720 read and write are one read-modify-write pair in Y2A. In arms with Y2B and Y2C, the hold runs between the arm and the clear, as in init.

| arm | Y2A | Y2B | Y2C |
|---|---|---|---|
| r0 (= f0, = q0) | - | - | - |
| r1 | + | - | - |
| r2 | - | + | - |
| r3 | - | - | + |
| r4 | - | + | + |
| r5 (= 96Y2, = q1) | + | + | + |

The limit is 6 arms, so only one pair has an arm. r4 (armed hold) is the pair that init runs as one unit.

Hypotheses:
- H30: the static PHY writes Y2A alone make RAD 0x025 equal.
- H31: the RFCTL_CMD arm/clear pulse Y2B alone (no hold) makes RAD 0x025 equal.
- H32: the 1032 us delay Y2C alone makes RAD 0x025 equal (time, not a write).
- H33: the armed hold (Y2B with Y2C) is needed, and neither part alone is enough.

Predictions for RAD 0x025 at tempsense call 2:

| arm | H30 | H31 | H32 | H33 |
|---|---|---|---|---|
| r0 | differs | differs | differs | differs |
| r1 | equal | differs | differs | differs |
| r2 | differs | equal | differs | differs |
| r3 | differs | differs | equal | differs |
| r4 | differs | equal | equal | equal |
| r5 | equal | equal | equal | equal |

Refutation:
- H30 is refuted if r1 arrives and differs, or r2, r3 or r4 is equal.
- H31 is refuted if r2 arrives and differs, or r1 or r3 is equal.
- H32 is refuted if r3 differs, or r1 or r2 is equal. A differing r3 refutes H32 only if r4 or r5 shows that the delay ran (see the arrival limit below).
- H33 is refuted if r1, r2 or r3 is equal, or r4 arrives and differs.
- If r5 is equal and r1-r4 all differ, the effect needs Y2A with Y2B or Y2C. Then the next grid crosses Y2A with them.

Void check: r0 must repeat q0 (0x025 differs at mac #56033). r5 must repeat q1 (0x025 equal). If either fails, the grid is void.

Arrival. `scripts/i96/arrival10.py` now also counts PHY writes to 0x0415, 0x040e, 0x0416 and 0x0720. A maskset counts as one write. Extra writes per arm against r0, from the code:

| counter | r1 | r2 | r3 | r4 | r5 |
|---|---|---|---|---|---|
| PHY 0x0408 | 2 | 2 | 0 | 2 | 4 |
| PHY 0x040c | 1 | 0 | 0 | 0 | 1 |
| PHY 0x0417 | 1 | 0 | 0 | 0 | 1 |
| PHY 0x0728 | 1 | 0 | 0 | 0 | 1 |
| PHY 0x0415 | 1 | 0 | 0 | 0 | 1 |
| PHY 0x040e | 1 | 0 | 0 | 0 | 1 |
| PHY 0x0416 | 1 | 0 | 0 | 0 | 1 |
| PHY 0x0720 | 1 | 0 | 0 | 0 | 1 |
| RAD writes total | 0 | 0 | 0 | 0 | 0 |

An arm whose counts do not match r0 plus this table did not arrive. Its verdict is void.

Limit: r3 (delay only) has no extra writes. Its arrival check is "no extra writes" against r0. This check cannot confirm that the delay ran. The trace has no timestamp per op that this tool reads. So a differing r3 alone does not refute H32 with arrival. Record this limit with the r3 verdict.

## Grid 12 results (2026-12-13)

Builds 14377-14382, chip runs 14385-14390 (r0-r5, in that order), checks 14393-14398, arrival 14403 (`check_arrival10.sh`). Run dirs: scratchpad `i96-grid12-order.txt`.

| arm | Y2A | Y2B | Y2C | equal /280 | 0x025 | PHY 0x0408 | 0x0415 0x040e 0x040c 0x0417 0x0416 0x0728 0x0720 |
|---|---|---|---|---|---|---|---|
| r0 | - | - | - | 225 | differs (mac #56033) | 0 | +0 each |
| r1 | + | - | - | 187 | differs (mac #56033) | 2 | +1 each |
| r2 | - | + | - | 184 | equal | 2 | +0 each |
| r3 | - | - | + | 225 | differs (mac #56033) | 0 | +0 each |
| r4 | - | + | + | 176 | equal | 2 | +0 each |
| r5 | + | + | + | 188 | equal | 4 | +1 each |

- Arrival: every arm matches r0 plus the count table above exactly. RAD writes total is 416 in all six arms.
- Void checks pass: r0 repeats q0 (0x025 differs at the same op), r5 repeats q1 (0x025 equal).
- 0x033 differs first at mac #51518 (mask 0xc000) in all six arms.

Verdicts:
- Y2B alone (r2) makes 0x025 equal to macOS. Y2B is the RFCTL_CMD (PHY 0x0408) set of 0x0001 at phy_ac.c 1148 and its clear at 1151.
- The 1032 us hold is not needed: r2 has no hold and 0x025 is equal.
- Y2A alone (r1) arrived and 0x025 differs. The static prologue writes do not set 0x025.
- r3 (hold alone) differs. Limit: arrival cannot confirm that the hold ran (see above). This verdict does not change the r2 result.
- r1 and r2 each have about 40 fewer equal reads than r0. Both groups change other reads. Which ones is not checked.

Next: find where the macOS trace pulses RFCTL_CMD bit 0x0001 before mac #56033, and compare that place with the fork's init order.

## RFCTL_CMD bit 0 pulses (2026-12-13)

Job 14408 (`check_rfctl_pulses.sh`, commit 0beb653). Each trace is read up to its first RAD 0x025 read in the comparison window.

| trace | stop op | PHY 0x0408 writes | bit 0 0->1 | last 1->0 | distance to stop |
|---|---|---|---|---|---|
| macOS (i79-x86-1213-0033) | #56033 | 15 | 2 | #48007 | 8026 ops |
| fork r0 (172046) | #44212 | 8 | 1 | #9144 | 35068 ops |
| fork r2 (172152, Y2B) | #43934 | 10 | 2 | #43725 | 209 ops |

- macOS pulses bit 0 twice before the 0x025 read. The fork base pulses it once, early in init.
- The fork lacks the second pulse. Y2B adds one pulse, and then 0x025 reads equal.
- In macOS the second pulse ends about 8000 ops before the read. Y2B ends it 209 ops before. So the place differs, and only the count is matched (observation; the position effect is not tested).

Next: read the macOS ops around #48007 (in a job on mbp, as addresses only) and find which fork function matches that place. Then move the pulse there instead of the wd-body arm.

## Pulse context (2026-12-13)

Jobs 14412 (macOS, pulses at #16502 and #48007) and 14413 (fork r0, pulse at #9144). Script `check_pulse_context.sh` (commit a3376a3), addresses only, radius 60.

- Both macOS pulses sit in the same op pattern, op for op:
  - shared-memory OBJ writes (0x0062, 0x0078, 0x00d4, then 0x000c-0x0a46)
  - REG 0x0686, 0x0680, 0x0682, 0x0700, 0x0684, then OBJ 0x00a0
  - the radio 2069 init prologue (PHY 0x0728, 0x0415, 0x040e, 0x040c, 0x0408, 0x0417, 0x0416, 0x0728, 0x0720, then the 0x0408 pulse)
  - the inittab upload (RAD 0x063a ... 0x055e), then RAD 0x0885 ... 0x0972, the 0x096b/0x096c sets, 0x0407, 0x055e and the per-core loop (0x0126, 0x0127, 0x006f, 0x0065, then core 1 at 0x0326 ...)
- The 2000 ops before each pulse have the same address histogram (chipcommon 0x0620/0x0624 polling, the same REG and PCI config counts).
- The fork's single pulse (#9144) sits in the same pattern: shared-memory OBJ writes, OBJ 0x00a0, the same prologue, pulse, inittab upload. The fork also has wrapper and PHY 0x000b accesses in the prologue that macOS has not (observation, not checked further).
- Reading: macOS runs the whole core and radio init block twice before the first RAD 0x025 read. The fork runs it once. Y2B only replays the pulse from the second block. This is an inference from the op pattern. Which macOS step causes the second run (for example a second up after attach) is not checked.

Next: list the macOS ops between the end of the first block (about #16560) and the start of the second (#47946) as address classes, and find what the fork does once where macOS does it twice. Then test "run the fork init block a second time" as one arm against "pulse only" (r2).

## Between the two macOS init blocks (2026-12-13)

Job 14414 (`check_segment_summary.sh`, commit 5f87613), macOS #16562-#47946, 31001 ops, addresses only.

Phases, in order (observation from 1000-op buckets):
1. #16562-#25823: the end of block 1's per-core loop, then PHY table access (PHY 0x000d, 0x000e, 0x000f, 0x0010, 0x0011) mixed with PHY 0x019e and REG 0x0120. WRAP 0x0408 read-write-read triplets repeat in pairs.
2. #25824-#27823: REG 0x0160 polling.
3. #27879-#27913: a d11 wrapper reset sequence (WRAP 0x0804 read, 0x0800 write, 0x0408 write), done twice.
4. #28829-#31855: about 3000 REG 0x0134 writes in a row.
5. #31856-#40929: PHY table access again, in 8 near-equal 1000-op buckets, with REG 0x0128 writes about every 650 ops and PCI config 0x0078 write bursts at #31649, #35778 and #39915.
6. #40930-#41454: more wrapper reset sequences (WRAP 0x0800/0x0804/0x0408, about 10 times), WRAP 0x0060, PCI config 0x0094 and 0x00b4, and a 24-write PCI config 0x0078 burst.
7. #41943-#44944: REG 0x0134 writes, then REG 0x0530 polling and REG 0x0530-0x0536 writes.
8. #44945-#47945: chipcommon 0x0620/0x0624 address-data pairs (about 1000 each).
9. #47914-#47929: a PCI config 0x0078 burst and 0x00b4, then block 2 starts at #47946.

Reading (inference, not tested): after block 1 macOS resets the d11 core through its wrapper more than once (phases 3 and 6), loads a large write stream through REG 0x0134 (phases 4 and 7), programs chipcommon indirect registers (phase 8), and only then runs the init block again. This looks like a down-and-up of the core after the first init. The fork has no such second pass. Which of these steps the RAD 0x025 state needs is not known. Only the RFCTL_CMD pulse (Y2B) is tested to be enough for the 0x025 read.

Next: decide which to test first. (a) Keep Y2B as the minimal fix candidate and check that RX/TX and the other different reads do not get worse. (b) Build an arm that runs the fork's whole init again after a d11 core reset, to match macOS's two-pass order. The equal-read count (about 225 now) is the measure for both.

## Grid 13 (plan)

Option (b) above. The fork runs its whole core, PHY and radio init a second time, once, in `b43_op_start()` (main.c) right after the first `b43_wireless_core_init()` returns. This is before `b43_wireless_core_start()` and before the first RAD 0x025 read in the watchdog. Helper `b43_i96t2_second_init()`, guarded by a static flag and by the device status (it runs only when the status is INITIALIZED).

- 96T2: `b43_wireless_core_exit()` tears pass 1 down. Exit disables the d11 core and may power the bus down. `b43_wireless_core_init()` then powers up and resets the core (the core is disabled), and runs the full init again.
- 96T2_NORESET: only the status, the PCI host down, and the init allocations (RX A-MSDU, DMA, PIO, beacon) are undone. The core stays enabled, so pass 2 skips the core reset and the PHY down sequence.

### Arms

All arms are f0 plus the flags below (`build_arm.sh t0`..`t5`).

| arm | flags | role |
|---|---|---|
| t0 | none | baseline, same as r0 |
| t1 | 96Y2B | pulse-only control, same as r2 |
| t2 | 96T2 | second pass with core reset |
| t3 | 96T2 + 96Y2B | second pass plus the wd-body pulse |
| t4 | 96T2 + 96T2_NORESET | second pass without core reset |
| t5 | 96T2 + 96Y2A | second pass plus the static prologue writes |

### Hypotheses

- H30: the second pass alone makes the RAD 0x025 read equal to macOS (t2 equal).
- H31: the second pass raises the equal-read count above r0's 225 (t2 > 225). The pulse-only arm r2 lowered it to 184.
- H32: the d11 core reset is needed. t4 differs from t2 in 0x025 or in the equal-read count.

### Predictions per arm

- t0: 225 equal, 0x025 differs at mac #56033 (repeats r0). Otherwise void.
- t1: 184 equal, 0x025 equal (repeats r2). Otherwise void.
- t2: H30 predicts 0x025 equal. H31 predicts more than 225 equal reads.
- t3: if H30 holds, 0x025 stays equal. The extra pulse adds 2 PHY 0x0408 writes against t2.
- t4: H32 predicts a result different from t2. If t4 equals t2, the reset is not needed for these reads.
- t5: tests whether the extra static writes change the count after a second pass. Prediction: 0x025 as in t2, count lower than t2 (r1 was 38 below r0).

### Refutation rules

- H30 is refuted if t2 arrived and 0x025 differs.
- H31 is refuted if t2 arrived and the equal count is 225 or less.
- H32 is refuted if t2 and t4 both arrived and give the same 0x025 result and an equal count within 5.
- An arm whose t0 or t1 control does not repeat r0 or r2 makes the grid void.

### Arrival checks (fork trace)

- The second pass ran: before the first RAD 0x025 read there are 2 RFCTL_CMD (PHY 0x0408) bit 0 pulses from init (t3: 3) and 2 inittab uploads (RAD 0x063a write runs). The log line `i96t2: second init pass` is present.
- t2 against t4: t2 has wrapper reset writes (WRAP 0x0800) between the two inittab uploads. t4 has none there.
- t5: PHY 0x0415, 0x040e, 0x040c, 0x0417, 0x0416, 0x0728, 0x0720 have one write more than t2 each.
- An arm without these counts is void.

Risks: pass 2 runs `setup_struct_wldev_for_init()` and DMA allocation again. The NORESET teardown must free every pass 1 allocation, or memory leaks. IRQs are not yet requested at this place (`b43_wireless_core_start()` requests them), so the IRQ state is not touched. Firmware upload runs twice.

Results are not claimed here.

## Grid 13 results (2026-12-13)

Builds 14417-14422 (commit e0e7a2e), chips 14426-14431, checks 14433-14438, arrival 14442.

| arm | run dir | 0x025 | equal / different / missing | fork read of 0x025 | arrival window |
|---|---|---|---|---|---|
| t0 f0 | 175136 | differs | 225 / 37 / 18 | #44391 | #23482-#44378 |
| t1 Y2B | 175209 | equal | 188 / 74 / 18 | - | #23476-#44292, PHY 0x0408 +2 |
| t2 96T2 | 175242 | differs | 225 / 37 / 18 | #66819 | #45286-#66806 |
| t3 96T2+Y2B | 175315 | equal | 188 / 74 / 18 | - | #45287-#66226, PHY 0x0408 +2 |
| t4 96T2 NORESET | 175348 | not read | 192 / 47 / 41 | none | not found (void) |
| t5 96T2+Y2A | 175422 | differs | 192 / 70 / 18 | #66035 | #45288-#66022, Y2A regs +1 each |

Arrival: in t2, t3 and t5 the watchdog window starts about 21800 ops later than in t0. So the second init pass ran. In t4 the arrival window is not found and the fork never reads 0x025. The t4 "equal" in the check is an absence, not a match. t4 is invalid for H30-H32.

Verdicts:
- H30 (the second pass alone makes 0x025 equal) is refuted: t2 differs, the same as t0.
- H31 (the second pass raises the equal-read count above 225) is refuted: t2 has 225, t5 has 192.
- H32 (the d11 reset is needed) cannot be judged: t4 broke the run before the watchdog.
- The Y2B pulse is still the only arm part that makes 0x025 equal, with or without the second pass (t1, t3).
- 0x033 differs at mac #51518 in every arm, as in grids 10-12.

Note: the equal-read count drops from 225 to 188 with Y2B in both one-pass and two-pass runs. So the pulse fixes 0x025 but changes other reads.

### Reads that Y2B moves (chip_reads.tsv, check 14433 t0 vs 14434 t1)

Equal in t0, different in t1 (40 reads):
- PHY 0x0393, 0x0408, 0x0464.
- The per-core RF control blocks, the same 8 offsets in each core: PHY 0x0720, 0x0721, 0x0722, 0x0724, 0x0727, 0x0729, 0x0736, 0x073c, and the same at 0x092x/0x093x and 0x0b2x/0x0b3x (24 reads).
- RAD 0x017, 0x144, 0x161, 0x16e in each core (12 reads), and RAD 0x40b.

Different in t0, equal in t1 (3 reads): RAD 0x025 in each core.

Net change 3 - 40 = -37, which matches 225 -> 188. No read moved from missing to another class.

Reading (inference): the Y2B pulse runs in the watchdog body, after the RF control override registers are set. The pulse sequence (PHY 0x0728 read-modify, 0x0720 write, 0x0408 set and clear) leaves those per-core blocks and the 0x0408 state different from macOS at their later reads. In macOS the second pulse sits inside a full init block, before the inittab upload and the per-core loop (Pulse context). So the pulse count matches macOS, but its place does not, and the wrong place costs 40 reads.

Next: put the pulse where macOS has it. The candidate is a second `b43_radio_2069_init`-style prologue plus pulse plus inittab upload before the watchdog starts, without a full core exit (t2 showed a full second pass does not fix 0x025, and t4 without the reset broke the run).

## Grid 14 (plan)

The second bit 0 pulse moves out of the watchdog body. Helper `b43_i96p_second_pulse()` in `main.c` runs once in `b43_op_start()`, right after the first `b43_wireless_core_init()` succeeds (after the 96T2 hook) and before `b43_wireless_core_start()`. So it runs before the first watchdog. A static flag and the INITIALIZED status guard it. It runs only on an AC PHY. It logs `i96p: second pulse before watchdog`.

| define | statements |
|---|---|
| `B43_ARM_96G14P` | read 0x0728, write 0x0728 masked 0x7e7f, read 0x0720, write 0x0720 = 0x03ff, maskset RFCTL_CMD to 0, set 0x0001, clear, then `r2069_upload_inittabs()` (same chip guard as init) |
| `B43_ARM_96G14P_NOTAB` | the same without the inittab upload |
| `B43_ARM_96G14P_FULL` | `b43_radio_2069_init()` once more, nothing else |

### Arms

All arms are f0 plus the flags below (`build_arm.sh u0`..`u5`).

| arm | flags | role |
|---|---|---|
| u0 | none | baseline, same as r0 and t0 |
| u1 | 96Y2B | wd-body pulse control, same as r2 and t1 |
| u2 | 96G14P | prologue, pulse and inittab before the watchdog |
| u3 | 96G14P_NOTAB | prologue and pulse, no inittab |
| u4 | 96G14P_FULL | whole radio init again |
| u5 | 96G14P + 96Y2A | u2 plus the static prologue writes in the wd body |

### Hypotheses

- H33: the pulse before the watchdog makes RAD 0x025 equal and keeps the 40 reads that Y2B moves equal. So the equal count rises above 225 (u2 equal at 0x025 and above 225).
- H34: the inittab upload after the pulse is needed. u3 differs from u2 in 0x025 or in the equal count by more than 5.
- H35: the whole radio init again matches better than the prologue-only replay. u4 has a higher equal count than u2 by more than 5.

### Predictions per arm

- u0: 225 equal, 0x025 differs at mac #56033. Otherwise void.
- u1: about 188 equal, 0x025 equal. Otherwise void.
- u2: H33 predicts 0x025 equal and more than 225 equal reads.
- u3: H34 predicts a result different from u2. If H34 is false, u3 equals u2.
- u4: H35 predicts more equal reads than u2. 0x025 equal if H33 holds.
- u5: prediction 0x025 as in u2, count lower than u2 (r1 was 38 below r0, t5 was 33 below t2).

### Refutation rules

- H33 is refuted if u2 arrived and 0x025 differs, or the equal count is 225 or less.
- H34 is refuted if u2 and u3 both arrived and give the same 0x025 result and an equal count within 5.
- H35 is refuted if u2 and u4 both arrived and u4's equal count is not more than 5 above u2.
- If u0 does not repeat r0, or u1 does not repeat r2, the grid is void.

### Arrival checks (fork trace)

- The watchdog window must exist in every arm. An arm without it is invalid, as t4 was.
- PHY 0x0408 writes in the init window against u0, from the code: u2 +3, u3 +3 (prologue clear, set, clear), u4 +4 (init lines 1139, 1146, 1148, 1151), u5 +3 here and +2 in the wd body (Y2A).
- PHY 0x0728 and 0x0720: +1 each in the init window for u2, u3, u4, u5.
- RAD inittab writes (0x063a run): +24 for u2 and u5, +24 for u4 (inside init), +0 for u3. u4 also adds the rest of init's RAD writes (body and per-core loop).
- The log line `i96p: second pulse before watchdog` is present in u2-u5.
- An arm whose counts do not match is void.

Risks: the replay runs before `b43_wireless_core_start()`, so no IRQ or watchdog runs at the same time. u4 also reruns the per-core loop and the radio body sets, which can change more reads than the pulse. The chip guard of the inittab upload is the same as in init.

## Grid 14 results (2026-12-13)

- Run 1 u3 and u4 had no macro collision, so they stay valid. They were checked again with the init-region count (arrival 14474).
- Rerun of u2 and u5 with the renamed macros: builds 14475 and 14476, chips 14481 (u5) and 14482 (u2), checks 14484 (u5) and 14485 (u2), arrival 14486.
- Arrival (init region, compared with u0: PHY 0x0408 writes 8, RAD inittab writes 37):

| arm | PHY 0x0408 | RAD inittab | predicted | arrived |
|---|---|---|---|---|
| u2 (rerun) | +3 | +24 | +3 / +24 | yes |
| u3 | +3 | +0 | +3 / +0 | yes |
| u4 | +6 | +26 | +4 / +24 | yes, more than predicted (the full radio init writes more) |
| u5 (rerun) | +3 | +24 | +3 / +24 | yes |

- Chip reads (equal / different / missing of 280) and RAD 0x025:

| arm | content | equal | RAD 0x025 |
|---|---|---|---|
| u0 | baseline | 221 / 41 / 18 | different |
| u1 | Y2B | 188 / 74 / 18 | equal |
| u2 (rerun) | 96G14P | 220 / 42 / 18 | different |
| u3 | 96G14P_NOTAB | 217 / 45 / 18 | different |
| u4 | 96G14P_FULL | 209 / 53 / 18 | different |
| u5 (rerun) | 96G14P + Y2A | 219 / 43 / 18 | different |

- H33 refuted: the pulse arrived before the watchdog, but RAD 0x025 still differs and no arm is above u0.
- H34 refuted: u2 and u3 differ by 3 reads, and RAD 0x025 differs in both. The inittab upload after the pulse does not decide RAD 0x025.
- H35 refuted: u4 is below u2.
- The rerun u2 gave 220, the same as run 1 u2. The grid 4 code had no visible effect here (n = 1 each).
- Only the Y2B pulse inside the watchdog makes RAD 0x025 equal so far.
- Run-to-run spread (same ko run again, `scripts/i96/run_grid.sh` validation, ajob 14487): u0 225 (before: 225 grid 13 t0, 221 grid 14), u1 184 (before: 188, 188). RAD 0x025 class did not change. So the equal count moves by about 4 reads between runs (n = 3 per arm). The 1 to 4 read differences of u2, u3 and u5 against u0 are inside this spread. Only the RAD 0x025 class and the larger drops (u4, u1) carry the verdicts above.
- Next grids run each arm 3 times in one `run_grid.sh` job.

## Grid 15 (plan)

Grid 15 splits the Y2B effect into two questions. Why does Y2B make RAD 0x025 equal? Why does it make the 40 other reads different?

Facts from the fork code:
- The Y2B pulse runs once (static flag `i96wxy_done`), in the first watchdog turn with tempsense, before `b43_phy_ac_tempsense()` (tempsense call 2). So "first turn only against every turn" is already fixed. Grid 15 does not test it.
- The Y2B pulse is `maskset(RFCTL_CMD, ~0x03c7, 0x0001)`, then `maskset(RFCTL_CMD, ~0x03c7, 0)`. Init ends with the field 0x03c7 at 0x0002 (`b43_radio_2069_init()` epilogue, line 1211). So after Y2B the field is 0, not the value that init left. The trace value before the pulse is not checked here.

### Arms

All arms are f0 plus the flags below (`build_arm.sh v0`..`v5`). The 96G15 macros are new (`rg -w` found no other use).

| arm | flags | content |
|---|---|---|
| v0 | none | baseline, same as u0 |
| v1 | 96Y2B | wd-body pulse control, same as u1 |
| v2 | 96Y2B + 96G15R | Y2B, but the clear writes back the full RFCTL_CMD value read before the set |
| v3 | 96Y2B + 96G15B | Y2B with bit 0 only: set bit 0, clear bit 0, the other bits are kept |
| v4 | 96Y2B + 96G15K | Y2B, then write back the 8 per-core RF control offsets (0x0720, 0x0721, 0x0722, 0x0724, 0x0727, 0x0729, 0x0736, 0x073c, cores 0-2) read before the set |
| v5 | 96G15A | the Y2B ops (0x0728 read, set, clear), once, after tempsense call 2 instead of before it |

Each arm runs 3 times in one `run_grid.sh` job. The verdicts use the median equal count.

### Hypotheses

- H36 (end state): the 40 reads differ because Y2B leaves the RFCTL_CMD field 0x03c7 at 0 and not at its value before the pulse. The 0x025 match needs only the bit 0 pulse.
- H37 (RF control reload): the 40 reads differ because the pulse changes the per-core RF control registers, and the other reads follow from them. The RFCTL_CMD end value is not the cause.
- H38 (field 0 at tempsense): the RAD 0x025 match needs the field 0x03c7 to be 0 at tempsense call 2, not the pulse edge.
- H39 (order): the RAD 0x025 match needs the pulse before the call 2 read of 0x025. A pulse after the read does not change that read.

### Predictions per arm

"Recovers" means the median equal count is at least 20 above v1 (half of the 40 reads), and the reads that move back are in the classes of "Reads that Y2B moves".

| arm | H36 | H37 | H38 | H39 |
|---|---|---|---|---|
| v0 | about 225, 0x025 differs | same | same | same |
| v1 | about 186, 0x025 equal | same | same | same |
| v2 | recovers, 0x025 equal | near v1, 0x025 equal | 0x025 differs | - |
| v3 | recovers, 0x025 equal | near v1, 0x025 equal | 0x025 differs | - |
| v4 | near v1 (within 8) | recovers, the 24 per-core reads equal | 0x025 equal | - |
| v5 | - | - | - | 0x025 differs at call 2 |

### Refutation rules

- Void: v0 is not 225 +/- 5 with 0x025 different, or v1 is not 186 +/- 5 with 0x025 equal. An arm without arrival is void.
- H36 is refuted if v2 and v3 arrived and neither recovers.
- H37 is refuted if v4 arrived and does not recover, or the 24 per-core RF control reads stay different in v4.
- H38 is refuted if v2 or v3 arrived and 0x025 is equal.
- H39 is refuted if v5 arrived and 0x025 is equal at the call 2 read.
- If v2 recovers but v3 does not, the cause is in the bits 0x03c6 during the set (v3 keeps them). Then the next grid splits those bits.
- A difference of 4 or fewer equal reads between arms is spread and decides nothing (Grid 14 results).

### Arrival checks (fork trace)

`scripts/i96/arrival10.py` now also prints PHY writes to the 8 per-core RF control offsets (one total over cores 0-2 per offset, lines `PHY 0x0720 all cores writes` and so on) and a post region from the window end to the 4th RAD 0x025 read (lines that start with `post `). A maskset counts as one write. Extra writes against v0, from the code:

| counter | v1 | v2 | v3 | v4 | v5 |
|---|---|---|---|---|---|
| window PHY 0x0408 | +2 | +2 | +2 | +2 | +0 |
| window PHY 0x0720 ... 0x073c all cores, each offset | +0 | +0 | +0 | +1 per core (+3 on a 3-core chip) | +0 |
| post PHY 0x0408 | +0 | +0 | +0 | +0 | +2 |
| window RAD writes total | +0 | +0 | +0 | +0 | +0 |

- The window PHY 0x0720 line also counts core 0 of the per-core offset. In v4 it must be +1 and the all-cores 0x0720 line +3.
- v2 and v3 have the same counts as v1. Their difference is in the written value, and values are not printed. Arrival for v2 and v3 is the count, and the code review that the build used the 96G15 flag (the build log `KCFLAGS` line). This is a limit: the count cannot tell v1, v2 and v3 apart.
- v5: the post region must exist (a 4th RAD 0x025 read or the trace end). The window count for PHY 0x0408 must equal v0.

Risks: v4 writes 24 PHY registers, which can change more reads than the 24 it targets. The v2 and v3 reads of RFCTL_CMD and the v4 reads of the per-core offsets add fork reads that macOS has not. The compare uses invariant reads, so these extra reads are expected not to shift the classes (not checked). The macOS RFCTL_CMD value at the same place is not read, so H36 rests on the fork's init end value only.

Results are not claimed here.

## Grid 15 results (2026-12-13)

Builds 14488-14493 (v0-v5). One hw job 14494 ran each arm 3 times: round a v0..v5, round b v5..v0, round c v0..v5. The job wrote `summary.tsv` and `arrival10.txt`.

| arm | equal of 280 (a / b / c) | RAD 0x025 |
|---|---|---|
| v0 | 225 / 225 / 225 | different |
| v1 | 188 / 188 / 188 | equal |
| v2 | 221 / 225 / 225 | equal |
| v3 | 213 / 221 / 225 | equal |
| v4 | 184 / 188 / 188 | equal |
| v5 | 224 / 224 / 224 | different |

Arrival (`arrival10.txt`, 18 run dirs):

- v1-v4: window PHY 0x0408 writes 2 in all 12 runs. v0: 0 in all 3.
- v4: each per-core RF control offset has 1 more window write than v1-v3 in all 3 runs.
- v5: window PHY 0x0408 writes 0 and post PHY 0x0408 writes 0 in all 3 runs. This first read as "pulse did not arrive". The correction below shows the pulse is after the post region.

Verdicts:

- H36 holds. v2 and v3 arrived, keep 0x025 equal, and recover to the v0 count. v1 loses about 37.
- H37 is refuted. v4 arrived and stays at the v1 count.
- H38 is refuted. v2 and v3 arrived and 0x025 is equal.
- H39: see the correction below (holds for v5a).

Open: v3a (213) is below the other v2 and v3 runs by more than the run-to-run spread of 4 seen in job 14487. The cause is not known.

Correction from the per-address queue job 14497 (`scripts/i96/addr_queues.py`, v5a run dir 190826 against `mac.ops`): the v5 pulse did arrive. In v5a the PHY 0x0408 queue has RD #44769, WR #44770, RD #44771, WR #44772 after the call 2 read of RAD 0x025 (#44405). These ops follow the PHY 0x0728 read, as the 96G15A code does. `arrival10.py` counted 0 because its post region ends at #44405 plus 13 ops. So the post region is too short for v5, and the earlier "v5 invalid" is wrong. Jobs 14499 (v5b, 190917) and 14500 (v5c, 191842) show the same RD, WR, RD, WR right after the call 2 read. Control job 14503 (v0a, 190409) has no such ops: after the call 2 read its PHY 0x0408 queue has only the later RD and WR (#46718, #46719), which v5 also has (#46664, #46665 in v5a). So the four ops are the v5 pulse, and it arrived in all 3 v5 runs.

- H39 holds (n=3 runs): the pulse arrived after the call 2 read, and 0x025 stays different. This matches the H39 prediction. It does not refute it.

macOS queue shape (same job): `mac.ops` has 33 groups of RAD 0x025 accesses (RD, RD, WR, WR), about one per 50000 ops. The fork has 2 (init and watchdog). In each macOS cycle, PHY 0x0408 has RD, WR and then a block of RD and 6 WR that follows PHY 0x0728 and PHY 0x0720 and precedes RAD 0x063a. That block comes after the cycle's RAD 0x025 group and before the next one. The fork's init pulse block (#9148-#9152) has the same neighbours. So in macOS a pulse block sits between each pair of RAD 0x025 groups. The alignment matched the fork's 2 groups to the last 2 macOS groups, so it says nothing about which macOS cycle the fork's watchdog corresponds to.

Second macOS capture (job 14496, `compare_mac_captures.sh`): `/home/kang/qemu-macos/vfio-trace-093541.log` is a separate attach (10 phases, write values differ in all 8 compared phases). All 280 invariant reads are fixed across the two captures, RAD 0x025 and RAD 0x033 included. The self-compare (job 14495) gave 280 fixed. So the 0x025 target holds in two macOS captures (n=2).

## macOS capture series (2026-12-13)

One mbp boot (2026-12-10 05:35 KST), card passed to the macOS Recovery VM once per job (`invoke_vm_vfio_recapture.sh`, bcm43602-driver 61c192d0baa9). The test AP on z83-arch was moved between jobs and read back each time. The user stopped the series after 7 good captures.

| job | AP channel | trace stamp | result |
|---|---|---|---|
| 14515 | 40 | 20261213-195949 | ok |
| 14518 | 40 | 20261213-200619 | ok |
| 14524 | 40 | 20261213-202452 | ok |
| 14526 | 1 | 20261213-203329 | no association, boot and sta traces only |
| 14528 | 36 | 20261213-204441 | ok |
| 14531 | 36 | 20261213-205206 | ok |
| 14532 | 149 | 20261213-205856 | ok |
| 14536 | 149 | 20261213-211234 | ok |

Each boot trace was compared against the 12-10 boot trace 232351 with the new trace as A (`compare_mac_captures.sh`): jobs 14522 (195949), 14523 (200619), 14535 (202452), 14527 (203329), 14533 (204441), 14534 (205206), 14543 (205856), 14544 (211234). In each finished compare all 280 invariant reads are fixed, RAD 0x025 and RAD 0x033 included. The write order is the same per phase and the write values differ per phase.

- The macOS target holds over 11-28, 12-10 and 12-13 and over AP channels 40, 36 and 1 at boot. The difference in the fork is on the fork side.
- The ch1 failure: the join helper returned 0 and the guest got no address. Channel 1 is allowed in KR. The cause is not known. The guest result file was not read.

## Grid 16: RAD 0x033 access sites (2026-12-13)

regtrace found the setup (jobs 14556-14558, v0b against `mac.ops`, no values):

- macOS reads and writes RAD 0x033 once per phase on each core (1/1). The fork does it 3 times per core in the run (3/3).
- The fork has three `radio_maskset` sites of 0x033: A `phy_ac.c` init loop after PHY 0x0729/0x0721, B `b43_phy_ac_post_noise_shaping_core_transition()` (d6220 router capture), C the #86 H3 loop after PHY 0x0729/0x0721.
- The 280 compare takes the fork's last read, which is site B (fork #20048, after PHY 0x06e3, 0x06ee and RAD 0x0045). The macOS read follows PHY 0x05a0, 0x0729, 0x0721.
- macOS has the post-noise-shaping block (PHY 0x06e3 5/6, 0x06ee 2/2 per phase, equal to the fork).

### Arms

f0 plus the flags below (`build_arm.sh w0`..`w3`). The 96G16 macros are new.

| arm | flags | site A | site B |
|---|---|---|---|
| w0 | none | on | on |
| w1 | 96G16A | off | on |
| w2 | 96G16B | on | off |
| w3 | 96G16A + 96G16B | off | off |

Each arm runs 3 times in one `run_grid.sh` job.

### Hypotheses

- H40 (extra sites): macOS has only the site C access. Sites A and B are extra, and the last fork read of 0x033 differs because it is not the site C read.
- H41 (site A is the macOS one): macOS has only the site A access. Site C is extra in its place.
- H42 (value): the fork reads 0x033 at the right place, and the chip value differs. Removing sites changes the compared read but not its class.

### Predictions per arm

| arm | H40 | H41 | H42 |
|---|---|---|---|
| w0 | 0x033 differs, about 225 | same | same |
| w1 | 0x033 differs (last read still B) | same | same |
| w2 | 0x033 equal on all cores | 0x033 differs (last read is C) | differs |
| w3 | 0x033 equal, 0x033 accesses 1/1 per core | differs | differs |

### Refutation rules

- Void: w0 is not 225 +/- 5 with 0x033 different. An arm without arrival is void.
- Arrival: regtrace `access` on each run gives RAD 0x033 reads per core: w0 3, w1 2, w2 2, w3 1.
- H40 is refuted if w2 and w3 arrived and 0x033 differs in both.
- H41 is refuted if w2 arrived and 0x033 is equal.
- H42 is refuted if w2 or w3 arrived and 0x033 is equal.
- A change of 4 or fewer equal reads between arms decides nothing.

Results are not claimed here.

## Grid 16 results (2026-12-13)

Builds 14559-14562 (w0-w3, KCFLAGS lines checked in the job logs). One hw job 14563 ran each arm 3 times: round a w0..w3, round b w3..w0, round c w0..w3. Job 14566 (`scripts/regtrace/run_grid_reg.sh`) read the 0x033 class and the fork access counts of each run.

| arm | equal of 280 (a / b / c) | RAD 0x033 cores 0-2 | 0x033 reads/writes per core |
|---|---|---|---|
| w0 | 225 / 225 / 225 | different | 3/3 |
| w1 | 225 / 225 / 225 | different | 2/2 |
| w2 | 225 / 221 / 225 | different | 2/2 |
| w3 | 228 / 216 / 228 | equal | 1/1 |

- Arrival: the counts match the prediction in all 12 runs (w0 3, w1 2, w2 2, w3 1).
- RAD 0x025 stays different in all 12 runs.
- w3 has 1/1 per core, the same count as macOS per phase.

Verdicts:

- H42 is refuted. w3 arrived and 0x033 is equal on all cores in 3 of 3 runs.
- H41 is not refuted by its rule (w2 differs). Its w3 prediction (differs) is wrong, so H41 does not hold.
- H40 is not refuted by its rule. Its w2 prediction (equal) is wrong: with site B off, the last read is site C and it still differs while site A runs. So the site A write changes the value that site C reads. Revised H40: macOS has only the site C access, and sites A and B are extra. Site A changes the chip state, site B moves the compared read.
- The equal count moves by 3 in w3a and w3c (the three 0x033 reads). w3b (216) and w2b (221) are below the other runs of their arm. The cause is not known (Grid 15 v3a had the same kind of outlier).

Class changes against w0a (job 14567, `scripts/regtrace/run_class_diff.sh`, classes only):

- w3a and w3c: only RAD 0x0033, 0x0233, 0x0433 change (different to equal). The other 277 reads keep their class.
- w3b: the same 3, plus PHY 0x0321-0x0336 (8 reads, step 3) and PHY 0x0b10-0x0b13 go equal to different.
- w2b: PHY 0x0b10-0x0b13 go equal to different. w2a has no change.
- w1a: no change.

So removing sites A and B changes no other read in 2 of 3 runs. The w3b and w2b drops are in round b only and in reads that w2a, w3a and w3c keep equal. They are not tied to the arm (estimate: run-to-run spread of those reads; n=2 runs, cause not checked).

## RAD 0x033 fix check (2026-12-13)

The source now skips the 0x033 access at sites A and B when `chip_id == 0xaa52` (user choice 1: BCM43602 only, other chips unchanged). Arm x0 is f0 with this source (build 14568). HW job 14570 ran x0 3 times.

| check | expected | x0a / x0b / x0c | job |
|---|---|---|---|
| equal of 280 | 228 ± 4 | 228 / 228 / 228 | 14570 |
| RAD 0x033 cores 0-2 | equal | equal / equal / equal | 14572 |
| 0x033 reads/writes per core | 1/1 | 1/1 / 1/1 / 1/1 | 14572 |
| class changes against Grid 16 w0a | only the 3 RAD 0x033 rows | only the 3 rows | 14573 |

All checks pass. RAD 0x025 stays different (separate cause).

## RAD 0x01a chain (regtrace explain, job 14571)

- On each core the chain is: last read, write-back of a saved read, then a write that differs from macOS by 2 bits. No differing read is in the window before that write.
- The fork write follows the reads of `b43_phy_ac_chain_range_save()` (0x01e, 0x01f, 0x024, 0x170, 0x01a). So it is in `b43_phy_ac_cal_radio_setup()` after the save (estimate from op order, not checked line by line).
- Job 14574 (bit count per nibble, no values): on all 3 cores both differing writes have their 2 differing bits in [7:4] and none elsewhere. H50 (same field, different value) holds. H51 (a different field left from before the save) is refuted.
- The two `cal_radio_setup()` values of [7:4] are 0xb (5 GHz) and 0x8 (2.4 GHz). They differ in exactly 2 bits.
- In these runs the `g` (2.4 GHz) branch of `cal_radio_setup()` runs, so the fork writes 0x8 (job 14583: a build that forces 0x8 writes the same value as f0). Why `g` is true here is not checked. Estimate: macOS writes a value 2 bits from 0x8 in [7:4]. The 5 GHz value 0xb is one such value.
- macOS does the read-modify-write of 0x01f and 0x170 per core before the next core's 0x01a. On core 0 it writes 0x054b, 0x054c and 0x040b first. The fork has no such writes at that point.

## Grid 18: 0x?1a[7:4] = 0xb on the 2.4 GHz branch (plan)

User approval 2026-12-13 (this window): "승인".

| arm | flags | 0x?1a[7:4] in `cal_radio_setup()` |
|---|---|---|
| z0 | f0 (x0 module, build 14568) | 0x8 (`g` branch) |
| z1 | f0 + `B43_ARM_96G18B` | 0xb |

The macro name is new. `grep B43_ARM_96G18` finds no other use. Run order z0, z1, z1, z0, z0, z1 in one hw job.

Hypotheses:

- H54: macOS writes 0xb at this site. Prediction: z1 has RAD 0x?1a equal on all cores, z0 different.
- H55: macOS writes another value 2 bits from 0x8 (0x1, 0x2, 0x4, 0xd or 0xe). Prediction: z1 and z0 both different.

Arrival (before any verdict): `regtrace pair` of the 12th 0x?1a write of each z1 run against z0a gives 2 differing bits, all in [7:4], on all cores. A run without this is void and is removed from this plan.

Refutation rules:

- Void unless z0 has 0x?1a different in 3 of 3 runs.
- H54 is refuted if an arrived z1 run has 0x?1a different on any core, in 2 or more runs.
- H55 is refuted if arrived z1 runs have 0x?1a equal on all cores, in 2 or more runs.
- Also read: equal of 280 and class changes of z1 against z0. The source comment says the 5 GHz value on 2.4 GHz makes the TX IQ/LO calibration results large and unstable. A drop of more than 4 equal reads is reported as a side effect.

Results are not claimed here.

## Grid 18 results (2026-12-13)

HW job 14588 (6 runs, exit 0). Build 14586 (KCFLAGS has `-DB43_ARM_96G18B`).

| run | z0a | z1a | z1b | z0b | z0c | z1c |
|---|---|---|---|---|---|---|
| equal of 280 | 224 | 228 | 228 | 228 | 228 | 216 |
| RAD 0x?1a, cores 0-2 (job 14590) | different | different | different | different | different | different |

- Arrival (job 14589, `regtrace pair --write-k`, 12th 0x?1a write against z0a): z1a, z1b and z1c have 2 differing bits in [7:4] on all cores (0x8 to 0xb). The control z0b has 0. All 3 z1 runs arrived.
- Void check passes: z0 is different in 3 of 3 runs.
- H54 (macOS writes 0xb) is refuted: 3 arrived z1 runs, all different.
- H55 (another value 2 bits from 0x8) is not refuted. Candidates left: 0x1, 0x2, 0x4, 0xd, 0xe.
- No class change beyond run spread: z1 equal 228/228/216 against z0 224/228/228.
- Job 14592 (`regtrace explain --show-xor`, user approval "승인" 2026-12-13): z0a against the last macOS phase. The cal_radio_setup write and the later write of 0x?1a differ by XOR 0x0090 on all 3 cores. With the fork value 0x8 in [7:4], macOS writes 0x1 in [7:4]. This is one of the H55 candidates.

## Grid 19 results (2026-12-13, user approval "grid 승인")

HW job 14596 (6 runs, exit 0). z2 = x0 flags + `-DB43_ARM_96G19` (build 14595): 0x1 in 0x?1a[7:4] on 2.4 GHz.

| run | z0a | z2a | z2b | z0b | z0c | z2c |
|---|---|---|---|---|---|---|
| equal of 280 | 228 | 231 | 231 | 228 | 228 | 231 |
| RAD 0x?1a, cores 0-2 (job 14598) | different | equal | equal | different | different | equal |

- Arrival (job 14599): z2a, z2b and z2c differ from z0a by 2 bits in [7:4] on all cores (0x8 to 0x1). The control z0b differs by 0.
- RAD 0x?1a is equal on all cores in 3 of 3 z2 runs, with 18/18 accesses. z0 stays different in 3 of 3.
- Cause confirmed: on 2.4 GHz macOS writes 0x1 in 0x?1a[7:4] where the fork writes 0x8. No other row changes class (equal +3 exactly).

## RAD 0x01a fix check (2026-12-13, user approval "승인")

`cal_radio_setup()` writes 0x1 in 0x?1a[7:4] on 2.4 GHz when `chip_id == 0xaa52`. Build 14601 (x0 flags), HW job 14602, 3 runs.

- x1a, x1b, x1c: equal 231, different 31, missing 18 in each run.
- Job 14603: RAD 0x?1a and RAD 0x?33 equal on all cores in 3 of 3 runs. Accesses 18/18 (0x?1a) and 1/1 (0x?33).
- Pass.

## RAD 0x025 and 0x00e (2026-12-14)

- Job 14606: the fork's RAD 0x0025 writes equal macOS (0 bits). Job 14608: reads 0-2 equal; read 3 (the tempsense save read) differs in bits 8:7.
- Job 14609: ops between read 2 and read 3 are the same sequence on both sides, every write equal. Only RAD 0x000e read 11 differs (1 bit in [3:0]).
- Job 14610: RAD 0x000e writes 0-15 equal; reads 0-10 equal; read 11 differs, 8 ops after an equal read, no write between.
- H63 (a differing write in the span) and H65 (state left by earlier writes) are refuted.

## Grid 20 plan (user 2026-12-14: "네, 앞으로 mbp 그리드 승인 면제")

Run 1 (hw 14613, builds 14611/14612) is void. The arm names t1 and t2 were already used by grid 13 in build_arm.sh, and the case statement took the first match: build 14611 logged `KCFLAGS=... -DB43_ARM_96Y2B`, and 14612 built the 96T2 arm. No delay arm ran. The run did show one fact for the 96Y2B arm: RAD 0x?25 equal on all cores in 3/3 runs, with 39 other registers moved from equal to different (job 14615).
From here on, an arm's name is the hash of its macros (`scripts/i96/build_flags.sh`, user 2026-12-14: "arm 이름을 해시로 변경"). build_arm.sh is frozen.

Run 2 (hw 14634, builds 14631-14633 at 36fac10, arm cache): valid. The module sha256 in arms.tsv matches the cached module of each arm in 9/9 runs. RAD 0x0025 is different in 9/9: 663ee01d03 (baseline) 3/3, 83bc7cd0fc (udelay 10) 3/3, 4676551094 (udelay 100) 3/3. H64a is refuted for 10 and 100 us. H64b is supported. The lead left is the 96Y2B arm of run 1.

Arms: x0 (build 14601), the 10 us arm = x0 macros + `96G20A` (udelay 10 before the tempsense save reads), the 100 us arm = x0 macros + `96G20B` (udelay 100). Their hash ids are in each build's arm_id.txt. Order x0a t1a t2a t2b t1b x0b x0c t1c t2c.

- H64a (timing): the hardware-updated bits of 0x025/0x00e depend on the time before the save read. Prediction: t1 or t2 makes RAD 0x0025 equal on all cores in >= 2 of 3 runs, or changes its class against x0.
- H64b (analog state from earlier calibration): the delay has no effect. Prediction: t1 and t2 keep RAD 0x0025 different in 3 of 3 runs, like x0.
- Arrival: `regtrace span` of t1/t2 shows the same ops as x0; the delay itself leaves no op, so arrival is the build KCFLAGS line and a longer phase time is not measured. A grid where x0 is not different in >= 2 of 3 runs is void.

## Measurement

1. Build each arm on kang-pc-arch with `ajob submit --kind build` and the arm's KCFLAGS. One build job per arm.
2. Chip run: `vfio-x86-once` with the arm's module. One run per arm.
3. Compare: `scripts/i86/check_run.sh` (280 invariant reads, then `find_divergence.sh` for the target registers).
4. Arrival check (AGENTS 4.3.4), in the fork trace:
   - 96E: a 0x016e write with bit 3 set and a 0x?3c write with bit 1 set appear in each core at init.
   - 96F: a PHY 0x05a0 write with bit 0 clear appears before the first 0x033 access.
   - 96G: the 0x?728 and 0x033 writes carry the macOS fields.
   A config value or a driver counter is not arrival.
5. Record per arm in this file and in #96: build job, chip job, check job, counts, and the find_divergence rows.
