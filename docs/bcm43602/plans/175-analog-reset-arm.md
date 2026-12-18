# Plan for issue 175: the 13 registers of the analog block

This plan covers PHY 0x0c10, 0x0c11, 0x0141, 0x015e, 0x16d5, 0x17d0-0x17d5, 0x17dc and 0x1c11 (group A of `169-unknown-missing-registers.md`).
It gives addresses, counts and bit masks only. It gives no register values.

## 1. Finding

Source: the six phases of the four `vfio-sta-*` captures in the public traces repository.

### Kind of access

- Every access to the 13 registers is a full 16-bit write. There is no read and no read-modify-write in any phase.
- Thus the captures do not show if a word stays in the register, or if a bit clears by itself.
- The driver has no write of these addresses. `late-writes.md` also does not list them, so they are not late writes.
- No evidence shows that a register is a view of another one. Without a read in the captures, this is not excluded.

### The place is not the place in #169

- #169 puts the block right after the power detector step, for each channel move. This is true only for the PHY init.
- In the PHY init, the block comes after PHY 0x05ab-0x05ae and before the AFE bank at 0x173e. It has 15 writes. The captures have 59 such blocks, all on 2.4 GHz channel 1.
- In a channel move, the block comes much later: after the PLL lock read (radio 0x090b) and after the reads of the gain tables 0x44-0x9e. Right after it come the 0x019e lock and the TX power control setup (0x0072, 0x0070).
- The 80 MHz move has no power detector write next to the block. About 1000 operations are between them.
- So the two steps are separate, and the arm uses the place of the channel move.

### The 80 MHz moves

- All 15 moves (5 in `vfio-sta-5g36-80`, 10 in `vfio-sta-5g149-80`) have the block one time.
- Each block has 18 writes in the same order. 0x0c10, 0x17d2 and 0x17d4 are written twice, and 0x17dc three times.
- The 18 words are the same in all 15 moves. Thus they do not depend on the 80 MHz channel, and no channel table is necessary.
- 0x17d2 has a first and a last word that differ in mask 0x0016. The second 0x17dc word differs from the first and the third in mask 0x0010.

### Other widths

- 10 registers get one word only in all captures, on every channel, band and width. 0x17d2 and 0x17dc get two words each.
- 0x17d4 depends on the width on 5 GHz (mask 0x00ec between 20, 40 and 80 MHz).
- On 2.4 GHz the order at the end of the block is different.

## 2. Arm

- Module parameter `bcm43602_ana_reset_macos`: an array of 18 words (ushort) in the macOS write order. The default is empty (arm A, no change and no additional access).
- All 18 words turn the arm on. With fewer words the arm is off. So the count is the enable flag, and a part of the block cannot run.
- The issue proposes a uint with bit 0 as the enable. This is not sufficient: the words must then be in the source, and the repository keeps captured values out of the source.
- 13 words are not sufficient, because four registers are written more than once. Two of them get an intermediate word, which can be a pulse.
- Conditions: chip 0xaa52, PHY rev 18, 5 GHz, 80 MHz. The issue names the chip and the PHY rev only. The band and the width are necessary, because 0x17d4 and the order depend on them.
- Place: `b43_phy_ac_op_switch_channel`, right before the table lock of `b43_phy_ac_txpwrctrl_setup`.
- macOS does the first two writes (0x17dc, 0x17d4) before it releases the lock of the previous table step. The arm does all 18 writes with the lock released.
- `test/phy_ac/make_ana_arg.py BOARD_DIR` prints the argument from the public captures to stdout. It exits 1 when the order or a word is not the same in every 80 MHz move. No file stores the words.
- Grid item: `make:ana`.

### Array argument in the tools

- `load_arm_args.py --mode check` reads the parameter back from sysfs. sysfs shows an array in decimal with commas, and the maker prints hexadecimal.
- The old compare changed the whole text to one number. This fails for an array, and then it compared the two texts, which are never equal. The compare now takes each element.
- `run-grid.sh` splits an arm on commas, so an array cannot be a direct grid argument. The `make:` item does not have this problem, because the words go directly to the load line.

## 3. Hypotheses

| Hypothesis | Read-back, arm off | Read-back, arm on | Download and upload, on against off | Refuted when |
|---|---|---|---|---|
| H1: the block sets an analog or power control state that the driver leaves wrong at 80 MHz | not 13 of 13 | 13 of 13 | up by 5 % or more | the arm is valid and not 5 % over off in both blocks |
| H2: the block writes words that the chip already has | 13 of 13 | 13 of 13 | no change | the off read-back is less than 13 of 13 |
| H3: the words are different, but the 80 MHz data path does not use them | not 13 of 13 | 13 of 13 | no change | on and off differ by more than the spread of the 3 repetitions |
| H4: the chip does not keep the words (pulse bits, or not readable) | not 13 of 13 | less than 13 of 13 | any | the on read-back is 13 of 13 |

- H2 and H4 are decided by the read-back in the first run. H1 and H3 are decided by the grid.
- If H4 holds, the read-back cannot prove the arrival. The grid then needs another proof, and is not submitted before that.

## 4. Order of work

1. Trace match with the arm on and off, each with the #163 arm on and off. Criterion of the issue: 10 or more of 13 registers match in each 5 GHz 80 MHz stage.
   - Build job (build host): `uv run test/phy_ac/build_ac_trace.py`, and a second one with `AC_EXTRA_CFLAGS=-DB43_PWRDET_RESET_MACOS_DEFAULT=1`.
   - Match job: `uv run test/phy_ac/run_trace_match.py --ana-reset`, and without the flag. The flag gives the words to `ac_trace` in the environment.
2. First device run, one probe each, off / ana / off: `GRID='off1=/ana=make:ana/off2='`. Read the `arm_chip ana` lines and decide H2 and H4. The two off arms show the drift in the run.
3. If H2 and H4 are refuted, run the grid: arm (off, ana) x 80 MHz block (36-48, 149-161) x 3 repetitions, 12 runs. Off and on alternate. Measure the download and upload median, the AP rx bitrate and the chip RX error counters.

## 5. Proof that the words are on the chip

- `arm_arg bcm43602_ana_reset_macos: pass` shows that the module has the 18 words.
- `load_arm_args.py --mode chip` reads the 13 registers after association and after the speed test. It compares the last word of each register and prints a count only.
- The arm is valid only when both lines are `arm_chip ana on equal=13 of 13: pass`.
- An off arm is valid with `arm_chip ana off ...: pass`. `arm_chip ana off equal=13 of 13: note` is the result that H2 predicts. It does not make a run of another arm invalid, but then this arm has no effect to measure.

## 6. Not in this arm

- The block in the PHY init (15 writes, 2.4 GHz words). The 80 MHz block of the move comes later and writes the same 13 registers.
- The 2.4 GHz, 20 MHz and 40 MHz blocks.
- The other single writes of 0x0c10, and of 0x17dc with 0x17d4. macOS does them outside of the 80 MHz moves.

## 7. Open points

1. After an 80 MHz move, a 20 or 40 MHz move of our driver leaves the 80 MHz word in 0x17d4. macOS writes another word there. This has an effect on a scan only.
2. Our driver measures the idle TSSI before the place of the block. On the first 80 MHz move the 13 registers then still have their reset words. If the block changes the TSSI path, the arm does not show the full effect.
3. The function of the 13 registers is not known.
4. No `udelay` is in the arm. The captures do not give the time between two writes of 0x17dc in a form that this plan used.
5. A trace match run shows the write, not the state of the chip.
