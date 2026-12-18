# Plan for issue 143: radio LPF registers at 80 MHz

This plan covers RAD 0x0049, 0x0249 and 0x0449 (core 0, 1 and 2, stride 0x200) of the group "AFE and radio LPF" in `docs/bcm43602/proof/register-groups.md`.
This file gives bit positions and names only. It gives no register values.

## 1. Finding

Sources: the `boot` and `sta` captures of the four `vfio-sta-*` cells in the public traces repository, and the port traces of trace match job 16213.

### Driver now

- `b43_radio_2069_afe_lpf_stage` is the only function that writes the three registers by their own address.
- For each core it does one read-modify-write of RAD 0x?45, then six of RAD 0x?49. The six steps change bits 15:6 only. Bits 5:0 stay as read.
- `b43_phy_ac_op_software_rfkill` calls it after the RC calibration. `b43_phy_ac_channel_setup` calls it a second time.
- `r2069_upload_inittabs` writes the all-core alias 0x0649 before that. The port and macOS write the same value there.

### macOS

- macOS does the same six steps in the same place: after PHY 0x05a0 and RAD 0x?45 of the core, before RAD 0x?2c or 0x?33 of the core.
- The last group of a channel move comes after the write of the chanspec (example: op 400832 of `vfio-sta-5g36-80`, op 453779 of `vfio-sta-5g149-80`).
- The last written word is the same on all cores and in all four cells. So the word itself does not depend on the 80 MHz width.

### The difference

- The port and macOS differ in bits 5:0 only. Bits 15:6 are equal.
- macOS does not change bits 5:0 with a write to these registers. The bits change between two accesses.
- In all 9684 reads of the three registers, bits 5:3 and bits 2:0 are both equal to PHY 0x?728 bits 13:11 of the same core. PHY 0x?721 bit 14 is set in all of them.
- Inference: bits 5:0 show the PHY override field 0x?728 [13:11]. A write to RAD 0x?49 possibly does not change them.

## 2. Hypotheses

| Hypothesis | Arm A | Arm B | Refuted when |
|---|---|---|---|
| H1: the LPF is set for a narrower band at 80 MHz | lower download and upload, more RX errors | download and upload up by 5 % or more | arm B is valid and not 5 % over A in both blocks |
| H2: the difference has no effect | same as B | same as A | A and B differ by more than the spread of the 3 repetitions |
| H3: bits 5:0 only show PHY 0x?728 [13:11], so the write does not stay | chip read-back: not equal | chip read-back: not equal | the arm B read-back is 3 of 3 |

H3 decides first. If H3 holds, H1 and H2 are not tested by this arm.

## 3. Arm B

- Module parameter `bcm43602_lpf49_macos` (uint, default 0 = arm A, no change). Bit 16 is the enable. Bits 15:0 are the whole register word.
- The write is one full write for each core in `b43_radio_2069_afe_lpf_stage`, right after the sixth step of that core. macOS writes the last word of the register at this step.
- It applies on chip 0xaa52 with PHY rev 18, on 5 GHz at 80 MHz only.
- The call after the RC calibration also does the write when the driver state is 5 GHz 80 MHz. The call in the channel setup comes later and has the last word.
- `test/phy_ac/make_lpf49_arg.py BOARD_DIR` prints the argument from the public 80 MHz captures to stdout. It exits 1 when the last written word is not the same on all cores in every 80 MHz capture. No file stores the value.
- Grid item: `make:lpf49`. Example: `GRID='a=/b=make:lpf49'`.

## 4. Proof that the value is on the chip

- `load_arm_args.py --mode check` compares the module parameter with the argument after the load.
- `load_arm_args.py --mode chip` compares all 16 bits of the three registers after association and after the speed test.
- Arm B is valid only when both lines are `arm_chip lpf49 on equal=3 of 3: pass`.
- Arm A is valid only when both lines are `arm_chip lpf49 off ...: pass`. A `note` line means that the chip has the capture value without the arm. Then there is no difference to test.
- The `note` line does not make a run of the other four arms invalid.

## 5. Order of work

1. One probe of each arm on one 80 MHz channel. Read the `arm_chip lpf49` lines.
2. If arm B is valid, run the grid: arm x 80 MHz channel (36-48 block, 149-161 block) x 3 repetitions, 12 runs. Measure the download and upload median, the AP rx bitrate and the chip RX error counters.
3. If the arm B read-back fails, do not run the grid. Use an arm for PHY 0x?728 [13:11] in the channel setup (open point 1).

## 6. Not in this arm

- PHY 0x0728, 0x0928 and 0x0b28. The trace match has no 80 MHz result for them ("-"), and register-groups.md has "no" in the 80 MHz column. "-" means "not compared", not "equal": bit 14 changes from one macOS move to the next, so the whole register is not invariant. Field [13:11] is invariant at 80 MHz, and the port differs there before the first MAC enable. This needs a separate arm.
- RAD 0x002c, 0x022c and 0x042c. The default build does not write them in any stage. They are in the missing group (#161), which is separate.
- 2.4 GHz and the 20 and 40 MHz widths.

## 7. Open points

1. Field [13:11] of PHY 0x?728 gets a different value in `b43_phy_ac_channel_setup` (the loop after the per-core radio setup) than in macOS. The build flag `B43_ARM_96G` selects the macOS field there, but it also changes RAD 0x?33. There is no module parameter for it.
2. The relation between the two registers comes from the macOS captures. It is not measured on the chip with our driver.
3. A trace match run of arm B replays macOS reads. It shows the write, not the state of the chip.
