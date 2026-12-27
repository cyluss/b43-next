# Plan for issue 143: AFE and radio LPF registers at 80 MHz

This plan covers RAD 0x0049, 0x0249 and 0x0449, and PHY 0x0728, 0x0928 and 0x0b28 bits 13:11 (core 0, 1 and 2, stride 0x200) of the group "AFE and radio LPF" in `docs/bcm43602/proof/register-groups.md`.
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

### PHY 0x?728 bits 13:11

- The trace match has no 80 MHz result for these registers ("-"), and register-groups.md has "no" in the 80 MHz column. "-" means "not compared", not "equal": bit 14 changes from one macOS move to the next, so the whole register is not invariant.
- The field itself is the same on all cores in all 15 macOS moves of the two 80 MHz captures. The port sets a different field in `b43_phy_ac_channel_setup`, in the loop after the per-core radio setup.
- That loop is the last step of the driver that chooses the field. These later steps change the whole field for a calibration and then write the saved register back: the TX calibrations (`b43_phy_ac_cal_rfctrl_core`, then `b43_phy_ac_txcal_restore`) and the RX IQ calibration (`b43_phy_ac_rxgain_save` and `b43_phy_ac_rxgain_set`, then `b43_phy_ac_rxgain_restore`).
- `b43_phy_ac_tempsense` and `rxiqcal_meas_gain_prog_poll` change other bits and also write the saved register back.
- Each save comes after the channel setup. So the arm value comes back after each calibration, and no second write is necessary.

## 2. Hypotheses

| Hypothesis | Arm A (off) | Arm B (`lpf49`) | Arm C (`afe728`) | Refuted when |
|---|---|---|---|---|
| H1: the LPF is set for a narrower band at 80 MHz | lower download and upload, more RX errors | as arm C if the write stays, else as arm A | download and upload up by 5 % or more | arm C is valid and not 5 % over A in both blocks |
| H2: the difference has no effect | same as C | same as A | same as A | A and C differ by more than the spread of the 3 repetitions |
| H3: bits 5:0 only show PHY 0x?728 [13:11], so the write does not stay | RAD 0x?49 not equal | RAD 0x?49 not equal | RAD 0x?49 equal, 3 of 3 | RAD 0x?49 is equal in arm B, or not equal in arm C |

H3 is decided by the read-back of arms B and C in one run. Arm C writes no radio register, so a change of RAD 0x?49 there comes from PHY 0x?728.

## 3. Arms

### Arm B: `lpf49`

- Module parameter `bcm43602_lpf49_macos` (uint, default 0 = arm A, no change). Bit 16 is the enable. Bits 15:0 are the whole register word.
- The write is one full write for each core in `b43_radio_2069_afe_lpf_stage`, right after the sixth step of that core. macOS writes the last word of the register at this step.
- It applies on chip 0xaa52 with PHY rev 18, on 5 GHz at 80 MHz only.
- The call after the RC calibration also does the write when the driver state is 5 GHz 80 MHz. The call in the channel setup comes later and has the last word.
- `test/phy_ac/make_lpf49_arg.py BOARD_DIR` prints the argument from the public 80 MHz captures to stdout. It exits 1 when the last written word is not the same on all cores in every 80 MHz capture. No file stores the value.
- Grid item: `make:lpf49`.

### Arm C: `afe728`

- Module parameter `bcm43602_afe728_macos` (uint, default 0 = arm A, no change). Bit 16 is the enable. Bits 13:11 are the field, with the bit numbers of the register. The conditions are those of arm B.
- The existing write of the field in `b43_phy_ac_channel_setup` takes the field from the parameter. There is no additional write. No other bit changes, and the arm does not touch RAD 0x?33 (the build flag `B43_ARM_96G` does).
- `test/phy_ac/make_afe728_arg.py BOARD_DIR` prints the argument. It takes the last write of each core in each 80 MHz move. It exits 1 when the field is not the same in every capture, move and core.
- The older parameter `bcm43602_afe728` sets the field after the RC calibration only. The channel setup overwrites it.
- Grid item: `make:afe728`.

## 4. Proof that the value is on the chip

- `load_arm_args.py --mode check` compares the module parameter with the argument after the load.
- `load_arm_args.py --mode chip` compares all 16 bits of the three registers after association and after the speed test.
- Arm B is valid only when both lines are `arm_chip lpf49 on equal=3 of 3: pass`.
- For `afe728`, the chip mode compares bits 13:11 of the three PHY registers. Arm C is valid only when both lines are `arm_chip afe728 on equal=3 of 3: pass`.
- Arm A is valid only when all four lines are `arm_chip lpf49 off ...: pass` and `arm_chip afe728 off ...: pass`.
- The `afe728` off check is strict. In the default build the driver always sets a field that is not the capture field, so "equal" without the arm is a fault.
- The `lpf49` off check is not strict. In arm C, `arm_chip lpf49 off equal=3 of 3: note` is the result that H3 predicts. The run stays valid. `equal=0 of 3: pass` in arm C means that the radio registers do not follow.
- The `note` line does not make a run of the other arms invalid.

## 5. Order of work

1. One run on one 80 MHz channel with the order off / lpf49 / afe728 / off, one probe each: `GRID='off1=/lpf49=make:lpf49/afe728=make:afe728/off2='`. Read the `arm_chip` lines and decide H3. The two off arms show the drift in the run.
2. If arm C is valid, run the grid with arm A and arm C: arm x 80 MHz channel (36-48 block, 149-161 block) x 3 repetitions, 12 runs. Measure the download and upload median, the AP rx bitrate and the chip RX error counters.
3. If H3 holds, do not use arm B in the grid: it is the same as arm A. If arm B is valid and arm C does not change RAD 0x?49, add arm B to the grid.

## 6. Not in these arms

- PHY 0x?728 bits other than 13:11.
- RAD 0x002c, 0x022c and 0x042c. The default build does not write them in any stage. They are in the missing group (#161), which is separate.
- 2.4 GHz and the 20 and 40 MHz widths.

## 7. Open points

1. The relation between the two registers comes from the macOS captures. It is not measured on the chip with our driver.
2. The writers of PHY 0x?728 come from the driver code. A change of the field by the microcode is not excluded. The read-back after the speed test shows it.
3. The save and the write-back of the calibrations use the active chains only. An inactive chain keeps the channel setup value.
4. A trace match run replays macOS reads. It shows the write, not the state of the chip.
