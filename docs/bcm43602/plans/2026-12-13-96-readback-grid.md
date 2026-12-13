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
