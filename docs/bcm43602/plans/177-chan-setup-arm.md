# Plan for issue 177: four registers of the channel setup

This plan covers PHY 0x1749, 0x0363, 0x16db and 0x0d32 (group C of `169-unknown-missing-registers.md`).
It gives addresses, counts and bit masks only. It gives no register values.

## 1. Finding

Source: the six phases of the four `vfio-sta-*` captures in the public traces repository.
The four registers have writes in the boot, sta and upload phases only.

### Place of the writes

| Register | Access | Place | When macOS does it | Writes |
|---|---|---|---|---|
| 0x1749, "on" word | full write | mode init, after 0x1750 and before 0x0410 and the AFE bank | each init | 59 |
| 0x1749, "off" word | full write | after the AFE bank goes off and 0x0408, 0x0417, 0x0416 | each interface down, and twice in a cold start | 63 |
| 0x0363 | read-modify-write (RMW) | after a 0x019e RMW (in the init also after the read of 0x000b), right before the 0x0176 band step of #176 | each init and each move to another band | 260 |
| 0x16db | full write | right after this 0x0176 step, before the lock of the TX gain table | same as 0x0363 | 260 |
| 0x0d32 | full write | after 0x0197, 0x0198 and the four clip low bytes, before the 0x019e unlock and the Farrow setup | each init and each move to another width | 286 |

### Does the write change the register?

macOS reads only 0x0363. So the state before the write is a fact for one register of the four.

| Register | State before the write | Bits that change | The word depends on |
|---|---|---|---|
| 0x0363 | read in 260 of 260 | mask 0x0087 in 260 of 260 | the band only |
| 0x1749 | never read | mask 0x0001 against the earlier macOS write, in 110 of the 114 writes that have an earlier write in the same phase | on or off only |
| 0x16db | never read | none after the first write (248 of 248) | nothing: one word |
| 0x0d32 | never read | against the earlier macOS write: 224 of 275 change. 20 to 80 MHz: mask 0x0044. 20 to 40 MHz: mask 0x0294 | the width only (three words) |

- No word depends on the channel, and no word differs between the captures.
- 0x0363: the read is the word of the other band in each move. In each of the 59 inits the read is the 5 GHz word. In 53 of them macOS had the 2.4 GHz word there before the reset. So the 5 GHz word is the reset state.
- Thus the 0x0363 write has an effect only on 2.4 GHz, or after 2.4 GHz. For a driver that never writes 0x0363, the 5 GHz word is the expected state on both bands.
- For 0x1749, 0x16db and 0x0d32 the captures do not show if the first write changes the reset state. The read-back of the fork with the arm off must show this.
- In #176, 8 of 10 registers already had the macOS word. Here the count is 0 of 4 that are known to always have it: 0x0363 has it on 5 GHz only, and three are not known.

### Differences from the text of #177 and #169

- The four are not four single writes. There are eight words: two for 0x1749, two for 0x0363, one for 0x16db and three for 0x0d32.
- "Upload writes 0x0d32 at 5 GHz only" is not correct. The write follows a change of the width. The upload phases of the 5 GHz captures have 21 writes on 2.4 GHz. The 2.4 GHz capture has none in upload, because its scan and its link are all at 20 MHz.
- "0x1749 about x2 per init" is one write in the init and one at the down before it.

## 2. Arm

A bit mask alone is not sufficient, because the words must then be in the source.
The parameter is an array with the bit mask of the issue as its first element.

`bcm43602_chan_setup_macos` = groups, then eight words. `make_chset_arg.py` takes the words from the captures.

| Bit of the first element | Grid item | Registers |
|---|---|---|
| 1 | `make:chset1` | 0x1749 (on and off) |
| 2 | `make:chset2` | 0x0363, 0x16db |
| 4 | `make:chset4` | 0x0d32 |

- The default is empty: no change and no additional access. With fewer than nine elements the arm is off.
- Conditions: chip 0xaa52 and PHY rev 18.
- 0x0363 is an RMW with mask 0x0087, the changed bits of the captures. The others are full writes.
- The band selects the 0x0363 word, and the width selects the 0x0d32 word.
- `make_chset_arg.py` exits 1 when a capture does not follow these rules.

### Places that are not the same as in macOS

- 0x1749 "on": macOS writes 0x0410 right after it. The fork writes 0x0410 at the start of the mode init. The arm writes 0x1749 between 0x1750 and the AFE bank, so only the order against 0x0410 is different.
- 0x1749 "off": macOS writes 0x0410 right after it. The fork has no 0x0410 write there, and the arm does not add one.
- 0x0d32: macOS has the four clip writes 0x02eb, 0x02ef, 0x02f7 and 0x02f3 before it. The fork does not write them at this place (#145).
- 0x0363, 0x16db and 0x0d32: the fork does the full channel setup in each move. So the arm writes them in each move, also when the band or the width is the same. The end state is the same as in macOS.

## 3. Hypotheses

Groups: A = `chset1`, T = `chset2`, F = `chset4`.

| Hypothesis | Read-back at 36-80, arms off | Read-back, arms on | Download and upload, on against off | Refuted when |
|---|---|---|---|---|
| H1: 0x0d32 sets a width state that our driver leaves wrong at 80 MHz | F 0 of 1 | F 1 of 1 | up by 5 % or more with F | the off read-back of F is 1 of 1, or F is valid and not 5 % over off |
| H2: 0x1749 is an on state that our driver does not set | A 0 of 1 | A 1 of 1 | up by 5 % or more with A, or no change when it is for power only | the off read-back of A is 1 of 1 |
| H3: the chip already has the words on 5 GHz | A 1 of 1, T 2 of 2, F 1 of 1 | same | no change | one off read-back is lower |
| H4: the words arrive, but the 80 MHz data path does not use them | lower than full in one group or more | full | no change | on and off differ by more than the spread of the 3 repetitions |

- For 0x0363 the captures give the result before the run: no change is expected on 5 GHz. On 2.4 GHz the arm changes it.
- A group with a full off read-back has no effect to measure at 36-80. Leave it out of the grid.

## 4. Order of work

1. Trace match, arm off and on. Criterion of the issue: 4 of 4 registers match.
   - Build job (build host): `uv run test/phy_ac/build_ac_trace.py`.
   - Match job: `uv run test/phy_ac/run_trace_match.py --chan-setup`, and without the option.
   - Prediction with the arm on: in each of the five stages, 0x1749, 0x16db and 0x0d32 change from missing to equal, and 0x0363 from missing to equal-written-bits. No other register changes. The numbers are per stage: missing -4, equal +3, equal-written-bits +1.
2. First device run, one probe each: `GRID='off1=/all=make:chset1,make:chset2,make:chset4/off2='`. Read the `arm_chip` lines and decide H3.
3. Grid at 36-80: off and each group that is left, alone and together, 3 repetitions. Off and on alternate.
4. 2.4 GHz part of the issue grid: only after section 6, point 3 is solved.

## 5. Proof that the words are on the chip

- `arm_arg bcm43602_chan_setup_macos: pass` shows that the module has the groups and the words.
- `load_arm_args.py --mode chip` reads the four registers after association and after the speed test. It prints counts only.
- An arm is valid only with `pass` in the `arm_chip chset...` line of each of its groups.
- `arm_chip chset... off equal=...: note` does not make a run of another arm invalid.

## 6. Open points

1. The function of the four registers is not known.
2. The "off" word of 0x1749 stays on the chip after the interface down. The captures do not show if a core reset clears it. If it does not, the next run with the arm off starts with the "off" word, and its read-back is not the state of a fork that never had the arm. The same is possible for 0x16db and 0x0d32. Compare the first off run after a cold start with a later off run.
3. The chip check compares with the state on 5 GHz at 80 MHz. On a 2.4 GHz link the check of an "on" arm with `chset2` or `chset4` fails.
4. The captures have no 2.4 GHz channel at 40 MHz. The arm takes the 40 MHz word of 0x0d32 there. This is an assumption.
5. A trace match run shows the write, not the state of the chip.
