# #96: radio 2069 readback and order grid

Written before the chip runs. Target: RAD 0x024, 0x025, 0x01a and 0x033 in cores 0-2 (12 registers). Split from #86. No code arm is built before the #86 branch is merged, because both change `b43-next/phy_ac.c`.

Line numbers are from `backlog:b43-next/phy_ac.c` on 2026-12-13. They move after #86 merges. The function names are the reference.

## Observed (from #86, arm E job 14073 and arm F job 14078)

`scripts/i86/find_divergence.sh` walks the RAD accesses of each register in order and reports the first difference. The fork and macOS write the same value in the same function and order for these four registers.

| register | first difference | observation |
|---|---|---|
| 0x024 | access 4, read, mask 0x0003 | the low 2 bits are lost between the tempsense restore and `b43_phy_ac_chain_range_save()`. A PHY reset pulse comes before that read on the fork side only |
| 0x025 | access 5, read, mask 0x0180 | readback of the second tempsense setup. The restored value of 0x016e already differs in bit 3 |
| 0x01a | access 12, read, mask 0x0010 | macOS reads bit 4 clear at the next `b43_phy_ac_radio_percore_setup_1()`. About 27k ops lie between the two setups on macOS, 3k on the fork |
| 0x033 | first read, mask 0x0100 | the fork reads it early in init. macOS reads it after PHY 0x0728/0x0729/0x0721 per core and 0x05a0 |

The first read of all 18 #86 registers is the same in the 11-28 and 12-10 macOS captures (job 14071). So the chip starts in the same state each time.

## Code sites (backlog)

- `b43_phy_ac_tempsense_radio_setup()` line 6760: saves the seven radio registers (0x016e first, 0x024 and 0x025 last), then nine masksets, including 0x025 (line 6777) and 0x024 (line 6779).
- `b43_phy_ac_tempsense_radio_restore()` line 6782: writes the seven saved values back.
- `b43_phy_ac_tempsense()` line 6853: setup, measurement, restore. Called from `b43_phy_ac_bss_up()` line 6623, `b43_phy_ac_op_channel_calibrate()` line 7016 and `b43_phy_ac_wd_body()` line 10189.
- `b43_phy_ac_chain_range_save()` line 7867: reads 0x01a ... 0x024, 0x0170. Called from `b43_phy_ac_cal_radio_setup()` line 7904, from `b43_phy_ac_txcal_setup()` line 7981 and `b43_phy_ac_cal_chain_restore()` line 8534.
- `b43_phy_ac_pre_init_frontend()` line 7070: the 0x033 0xf000 maskset at line 7082, before any 0x0728 write.
- `b43_phy_ac_channel_setup()` line 4701: `b43_phy_ac_radio_percore_setup_1()` at line 4771, then 0x0728/0x0721 (line 4784) and 0x0729/0x0721/0x033 (line 4803).
- The PHY reset pulse before the 0x024 access 4: its function is not yet named. Step 0 below finds it in the fork trace before arm 96A is coded.

## Hypotheses

- H0 (all registers): the difference is an artifact of access-index alignment. macOS runs 8 phases, the fork one attach. The access with the same index is then not the same step. Prediction: when the fork access is matched to the macOS access by the calling function and the preceding write, not by index, the values are equal.
- H1a (0x024): the PHY reset pulse before `b43_phy_ac_chain_range_save()` clears the low 2 bits. macOS has no pulse there.
- H1b (0x024): the restore in `b43_phy_ac_tempsense_radio_restore()` writes a saved value that already lacks the 2 bits. The pulse has no effect.
- H2a (0x025): 0x016e bit 3 gates the 0x025 field. With bit 3 equal before the second setup, the 0x025 readback is equal.
- H2b (0x025): the 0x025 field comes from the first tempsense measurement (a hardware result), not from 0x016e.
- H3a (0x01a): bit 4 is cleared by a step that macOS runs in its 27k ops between the two setups, and the fork does not run.
- H3b (0x01a): bit 4 is cleared by time or a calibration result, not by a write. Writing it clear changes no later access.
- H4a (0x033): bit 8 is a status bit that becomes equal after the 0x0728/0x0729/0x0721 and 0x05a0 writes. The order is the cause.
- H4b (0x033): bit 8 is set by an earlier step that the fork does not do. Moving the read changes nothing.

## Step 0: no build (before the grid)

1. H0 check. Run `scripts/i86/find_divergence.sh` on the arm E trace with the macOS phase that has the same calling-function sequence, not only phase 1. Record for each register whether the difference stays.
2. Find the PHY reset pulse before the 0x024 access 4 in the arm E fork trace by op index. Record the calling function and line in this file.
3. Item 5 of the issue (rev 4 table block). See the last section.

If step 0 removes a register's difference (H0 confirmed for it), that register's flag is dropped from the grid.

## Arms (2^(4-1) half fraction, build-time KCFLAGS)

Each flag is one KCFLAGS word, for example `KCFLAGS=-DB43_ARM_96A`. Default for every flag: not defined, current code.

- `B43_ARM_96A`: skip the PHY reset pulse found in step 0.2 (only in the cal path before `b43_phy_ac_chain_range_save()`).
- `B43_ARM_96B`: in `b43_phy_ac_tempsense_radio_setup()`, set 0x016e bit 3 before the save loop, on the second call only (a counter in `dev->phy.ac`).
- `B43_ARM_96C`: move the 0x033 maskset out of `b43_phy_ac_pre_init_frontend()` (line 7082). The 0x033 maskset at line 4807 stays and becomes the first 0x033 access.
- `B43_ARM_96D` (diagnostic): clear 0x01a bit 4 before the second call of `b43_phy_ac_radio_percore_setup_1()`.

Four flags are two levels each. The full grid is 16 builds. The half fraction uses D = A x B x C. Each main effect is then estimated from 4 against 4 arms. The registers are separate, so the interaction confound is accepted.

| arm | 96A | 96B | 96C | 96D | KCFLAGS |
|---|---|---|---|---|---|
| a0 | - | - | - | - | none (baseline, #86 merged) |
| a1 | + | - | - | + | `-DB43_ARM_96A -DB43_ARM_96D` |
| a2 | - | + | - | + | `-DB43_ARM_96B -DB43_ARM_96D` |
| a3 | + | + | - | - | `-DB43_ARM_96A -DB43_ARM_96B` |
| a4 | - | - | + | + | `-DB43_ARM_96C -DB43_ARM_96D` |
| a5 | + | - | + | - | `-DB43_ARM_96A -DB43_ARM_96C` |
| a6 | - | + | + | - | `-DB43_ARM_96B -DB43_ARM_96C` |
| a7 | + | + | + | + | all four |

## Predictions per arm

| arm | 0x024 | 0x025 | 0x033 | 0x01a |
|---|---|---|---|---|
| a0 | different | different | different | different |
| a1 | equal (H1a) | different | different | no later difference (H3a) |
| a2 | different | equal (H2a) | different | no later difference (H3a) |
| a3 | equal | equal | different | different |
| a4 | different | different | equal (H4a) | no later difference (H3a) |
| a5 | equal | different | equal | different |
| a6 | different | equal | equal | different |
| a7 | equal | equal | equal | no later difference |

"equal" means `find_divergence.sh` reports no difference in the fork accesses of that register in cores 0-2.

## Refutation rules

- H1a is refuted if 0x024 stays different in all four arms with 96A (a1, a3, a5, a7). H1b is refuted if 0x024 is equal in those four.
- H2a is refuted if 0x025 stays different in a2, a3, a6, a7. H2b is refuted if it is equal there.
- H4a is refuted if the 0x033 first read stays different in a4, a5, a6, a7. H4b is refuted if it is equal there.
- H3a is refuted if 0x01a still differs after the second setup in a1, a2, a4, a7. H3b is refuted if no later access differs there. 96D is diagnostic and is not a fix.
- A flag whose effect also changes a register of another flag (outside its prediction) is reported as an interaction. Then the full 2x2 of those two flags runs.
- An arm is void without `link up exit 0` and a full trace (about 95k vfio lines).
- An arm is void if the changed write does not arrive (next section).
- A register that changes class between two runs of one module is not counted (#82: PHY 0x321-0x336, 0x910-0x913).
- The best arm runs a second time before a fix is chosen.

## Measurement

1. Build each arm on kang-pc-arch with `ajob submit --kind build` and the arm's KCFLAGS. One build job per arm.
2. Chip run: `vfio-x86-once` with the arm's module. One run per arm.
3. Compare: `compare_chip_reads.sh` against the macOS capture (counts equal / different / missing of the 280 invariant reads), then `scripts/i86/find_divergence.sh` for the 12 target registers.
4. Arrival check (AGENTS 4.3.4). The changed access must appear in the fork trace before the arm is judged:
   - 96A: the reset pulse ops are absent between the tempsense restore and the `b43_phy_ac_chain_range_save()` reads.
   - 96B: a 0x016e write with bit 3 set appears before the second save loop, in each wired core.
   - 96C: no 0x033 access before the first 0x0728 write. The first 0x033 access follows the 0x05a0 write.
   - 96D: a 0x01a write with bit 4 clear appears before the second `b43_phy_ac_radio_percore_setup_1()` block.
   A config value or a driver counter is not arrival.
5. Record per arm in this file and in #96: build job, chip job, compare job, counts, and the find_divergence row.

## Item 5: rev 4 table block against macOS ops 16503-16521

Arm E of #86 runs `r2069_upload_inittabs()` for every radio rev and made 22 more chip reads equal. The table is the rev 4 one. Its 19 writes are not checked against macOS.

Method (no values are printed):

1. From the arm E fork trace, take the 19 RAD writes of the table block in order: (op index, address, value).
2. From the macOS capture, take ops 16503-16521: (op index, address, value).
3. Pair them by position. For each pair print the address and two flags only: `addr_equal` and `value_equal`. Print a count line: pairs, address equal, value equal.
4. For an address that occurs in only one of the two lists, print the address and the side.
5. The script compares values inside the program. It writes no value to the output, the log or the issue.

Result rules: 19 of 19 address and value equal confirms the rev 4 table for BCM43602. An address mismatch means the block order or the table differs. A value mismatch names the addresses for a later arm (not in this grid).

The script goes to `scripts/i96/compare_table_block.sh` in the code PR, after #86 merges. It runs as an ajob job.
