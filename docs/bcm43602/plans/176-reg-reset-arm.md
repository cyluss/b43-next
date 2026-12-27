# Plan for issue 176: the 10 registers of the reset register block

This plan covers PHY 0x0027, 0x0176, 0x02d6, 0x02d7, 0x03c4, 0x0836-0x0839 and 0x0852 (group B of `169-unknown-missing-registers.md`).
It gives addresses, counts and bit masks only. It gives no register values.

## 1. Finding

Source: the six phases of the four `vfio-sta-*` captures in the public traces repository.
They have 59 PHY inits (28 in boot, 31 in sta), all on 2.4 GHz channel 1 at 20 MHz.

### The init block

All 59 inits have the same 22 writes in the same order:

| Step | Access | Place |
|---|---|---|
| 0x03c4 | full write | after a 0x05ab read-modify-write (RMW), between the 0x019e steps with masks 0x01c0 and 0x0200 |
| 0x0176 | RMW | after the 0x019e steps, before 0x01f2 |
| 0x0836, 0x0852, 0x0839, 0x0837, 0x0839, 0x0839, 0x0836, 0x0838, 0x0837, 0x0838, 0x0836 | RMW | right after the clip mask writes |
| 0x0176 | RMW | right after this |
| 0x02d7 three times, 0x02d6 four times | RMW | right after this, before 0x0400 |
| 0x0027 | full write | after 0x01e6 and 0x0020, before 0x02d1 |

- Every RMW of the block writes back the word that it read. The changed-bit mask is 0x0000 in all 59 inits.
- So the captures show no mask for these RMWs. They also show that the chip already has the word of 8 registers before macOS writes them.
- macOS never reads 0x0027 and 0x03c4. Their state before the write is not known.
- Each register has one word only in all inits, captures and phases.
- macOS writes these registers in the init only, but not 0x0176. They do not depend on the band or the width of a later channel move.

### PHY 0x0176 after the init

There are two more RMWs of 0x0176. They change two bits:

| Step | Bit mask | When macOS does it | What the bit follows |
|---|---|---|---|
| right before the lock and the load of the TX gain table (table 0x20), after a 0x0363 RMW and before 0x16db | 0x0002 | init, and each move to another band | the band |
| in the coefficient bank step, after the 0x?6ed/0x?6ef writes of the three cores and before the second 0x?6ef loop | 0x0020 | init, and each move to or from 20 MHz | the width: one state at 20 MHz, the other at 40 and 80 MHz |

- In the init (channel 1, 20 MHz) both steps change nothing.
- At 5 GHz 80 MHz both bits differ from the init word.
- So 0x0176 is the only register of the 10 for which the captures show a changed bit.

### Differences from the text of #176 and #169

- The "channel table step" is the load of the TX gain table, table 0x20.
- The order of the first block is not address order, and seven registers are written more than once.
- Bit 1 of the issue does not depend on a channel table. It is one bit for the band and one bit for the width.
- "Once per PHY init" is not true for 0x0176.
- The fork has no write of the 10 addresses. A search of `phy_ac.c` finds none, also not with a core offset of 0x0200. `late-writes.md` does not list them, so they are not late writes.

## 2. Arms

The issue has one parameter with two bits. This is not sufficient, because the words must then be in the source.
As in #175, the count of the words is the enable flag. Thus each part has its own array parameter.

| Part | Parameter | Maker, grid item | Words |
|---|---|---|---|
| bit 0 of the issue | `bcm43602_reg_reset_macos` | `make_regrst_arg.py`, `make:regrst` | 10, one for each register |
| bit 1 of the issue | `bcm43602_r176_macos` | `make_r176_arg.py`, `make:r176` | 2, the 0x0176 words on 2.4 GHz at 20 MHz and on 5 GHz at 80 MHz |

- The default is empty: no change and no additional access. With fewer words the arm is off.
- Conditions: chip 0xaa52 and PHY rev 18. There is no band or width condition, because the first part does not depend on them and the second part selects its bits by them.
- The first part does the 22 writes at the macOS places. The RMWs stay RMWs.
- The RMW mask is the full word, because no mask is visible. This gives the macOS end state also if the chip has another word. An RMW that writes back the read word would make the trace match equal without a compared bit.
- For 0x0176 the first part leaves mask 0x0022 alone. So the two parts are independent.
- The second part has the RMW masks 0x0002 and 0x0020, which are the changed bits of the captures.
- Our driver runs the reset register block in each channel move. macOS runs it in the init only. The arm follows our driver.

## 3. Hypotheses

Parts: R = `regrst`, G = `r176`.

| Hypothesis | Read-back, arms off | Read-back, arms on | Download and upload, on against off | Refuted when |
|---|---|---|---|---|
| H1: the two 0x0176 bits set a band or width state that our driver leaves wrong at 80 MHz | `r176` 0 of 2 | 2 of 2 | up by 5 % or more with G, also without R | G is valid and not 5 % over off |
| H2: the RMWs of R write words that the chip already has | `regrst` 8 of 10 or more | 10 of 10 | no change with R, or a change from 0x0027 and 0x03c4 only | the off read-back is less than 8 of 10 |
| H3: 0x0027 or 0x03c4 differs from the reset state and has an effect | `regrst` 8 or 9 of 10 | 10 of 10 | R differs from off by 5 % or more | the off read-back is 10 of 10, or R is in the spread |
| H4: the words arrive, but the 80 MHz data path does not use them | `r176` 0 of 2 | 10 of 10 and 2 of 2 | no change | on and off differ by more than the spread of the 3 repetitions |
| H5: the effect needs the #145 clip arm | as H1 | as H1 | R and G with clip differ from R and G without clip by more than the spread | the clip factor is in the spread |

- The captures support H2 for 8 registers. For the fork this is an inference, because its state was not read.
- If the off read-back of `regrst` is 10 of 10, the first part has no effect to measure. Then do the grid with `r176` only.

## 4. Order of work

1. Trace match, arms off and on. Criterion of the issue: 8 or more of 10 registers match.
   - Build job (build host): `uv run test/phy_ac/build_ac_trace.py`.
   - Match job: `uv run test/phy_ac/run_trace_match.py --reg-reset --r176`, and without the two options.
   - Prediction with both on: 10 of 10 equal. With `--reg-reset` only: 9 equal, and 0x0176 equal in the written bits.
2. First device run, one probe each: `GRID='off1=/both=make:regrst,make:r176/off2='`. Read the `arm_chip` lines and decide H2.
3. Grid at 36-80: arm (off, on) x #145 clip arm (off, on) x 3 repetitions, 12 runs. Off and on alternate. If step 2 gives 10 of 10 for the off arm, "on" is `r176` only, else both parts.
4. If "on" has an effect, run each part alone.

## 5. Proof that the words are on the chip

- `arm_arg bcm43602_reg_reset_macos: pass` and `arm_arg bcm43602_r176_macos: pass` show that the module has the words.
- `load_arm_args.py --mode chip` reads the 10 registers after association and after the speed test. It prints counts only.
- The arm is valid only with `arm_chip regrst on equal=10 of 10: pass` and `arm_chip r176 on equal=2 of 2: pass`.
- `arm_chip regrst off equal=10 of 10: note` does not make a run of another arm invalid.
- `arm_chip r176 off equal=2 of 2` is a fail. The captures show that the two bits change only with the RMWs.
- The `r176` line needs a 5 GHz 80 MHz link. On another channel the arm sets other bits, and the check of an "on" arm fails.

## 6. Not in these arms

- The 0x05ab RMW before 0x03c4, the 0x0020 write before 0x0027, and the 0x0026 write. The issue does not have them.
- 0x0363 and 0x16db (group C of #169), next to the band bit.

## 7. Open points

1. The function of the 10 registers is not known.
2. An equal read-back of 8 registers cannot show which arm wrote them. The proof for the first part is then the module parameter and 0x0027 and 0x03c4 only.
3. The captures have no 2.4 GHz channel at 40 MHz. The arm takes the width bit from the 80 MHz word there. This is an assumption.
4. The chip can have other words in the 8 registers when an earlier driver wrote them and the core reset keeps them. The captures do not exclude this.
5. A trace match run shows the write, not the state of the chip.
