# Plan: RX clip and CRS registers at 80 MHz (#145)

This plan is for group 4 of `docs/bcm43602/proof/register-groups.md`.
It gives bit positions and function names only. It gives no register values.

## Finding

Source: the outputs of trace match job 16213 (input job 16212), and the public `vfio-sta` traces of the two 80 MHz cells.

### PHY 0x02f3 and 0x02f7

- In the 80 MHz stages, the two registers differ from macOS in bits 3 and 4 only.
- Bits 0 to 2 and 5 to 7 of the low byte are equal. The driver does not write the high byte.
- The difference is the same in the 36-48 block and the 149-161 block. The 40 MHz stage has the same difference.
- The macOS value is the same in every move sample. The difference is not noise from a calibration.
- Our only write is in `b43_phy_ac_set_reg_on_reset` (phy_ac.c:4885 for 0x02f7, phy_ac.c:4886 for 0x02f3).
  This block writes the same low-byte clip mask to 0x02eb, 0x02ef, 0x02f7 and 0x02f3.
- macOS writes 0x02f7 and 0x02f3 with a full write in two places of each channel move:
  1. In the clip mask block, directly after 0x02eb and 0x02ef. This is the place of our write.
  2. A second time, after a write to PHY 0x01ce and 0x01f7, before PHY 0x02e0 and 0x019f. The driver writes none of these four neighbours.
- Every macOS write of 0x02f7 and 0x02f3 has the same value. Each one differs from our value in bits 3 and 4.
  Thus, macOS does not give 0x02f7 and 0x02f3 the same clip mask as 0x02eb and 0x02ef.
  Our 0x02eb and 0x02ef are equal to macOS.

### PHY 0x0321 to 0x0336

They show "-" at 80 MHz because their macOS value is not invariant there: bits 1 to 6 change from one move sample to the next (CRS min power is adjusted at run time), so the tool does not compare them.

## Change for arm B

- In `b43_phy_ac_set_reg_on_reset`, write bits 3 and 4 of the low byte of 0x02f7 and 0x02f3 as in the macOS trace.
- Do not change the other bits, 0x02eb or 0x02ef.
- Do not add the second macOS write. Its value is the same as the first one, so one write gives the same end state.
- Arm A is the driver as now.
- Module parameter `bcm43602_clip_macos` (default 0, off). N bit 8 is the enable bit. N bits 4 and 3 go to bits 4 and 3 of 0x02f7 and 0x02f3. It applies only on chip 0xaa52 PHY rev 18, on 5 GHz at 80 MHz.
- `test/phy_ac/make_clip_arg.py BOARD_DIR` prints the argument from the public 80 MHz captures, to stdout only. It exits 1 when bits 4 and 3 are not the same for both registers in every 80 MHz capture. No value is in a repository file.
- The unit self-test of the gate and the bit merge is in the capdiff flow of `make -C test/unit check`.

## Hypotheses

| hypothesis | arm A | arm B |
|---|---|---|
| H1: the clip mask makes the RX miss or cut frames at 80 MHz | more RX errors and retries, lower download | fewer RX errors, download up by 5 % or more |
| H2: the difference has no effect | same as B | same as A |

- Grid: arm x 80 MHz channel (36-48 block, 149-161 block) x 3 repetitions, 12 runs.
- Measure: download median, chip RX error and CRS counters, AP TX retries.

## Proof that the change arrived on the chip

1. Before the build: `acoord job run trace-match` on the arm B source.
   Pass: 0x02f3 and 0x02f7 are "equal" in both 80 MHz stages. The other registers keep their class.
2. In each arm B run, after association and before the download: read PHY 0x02f3 and 0x02f7 on the chip with `scripts/bcm43602/phy-readback.sh`.
   Pass: bits 3 and 4 have the arm B setting on the chip. In arm A runs they have the arm A setting.
   Compare the read-back bits with the `make_clip_arg.py` output in the run script only. Record pass or fail, not the value.
   Also check `/sys/module/b43/parameters/bcm43602_clip_macos`: 0 in arm A, the argument in arm B.
3. Read the same two registers again after the download. Pass: bits 3 and 4 did not change.
   A run without these readbacks, or with a readback that does not match its arm, is not valid and is not counted.

The driver write and its debug log are not proof of arrival.

## Refutation conditions

- H1 is refuted when arm B is not 5 % or more over arm A in download median, and the chip RX errors are not lower, in both blocks.
- H2 is refuted when arm A and arm B differ by more than the run-to-run spread of the 3 repetitions in either block.
- If neither is refuted, the grid has too few runs. Add repetitions in the same grid. Do not change one condition alone.

## Open points

- The names of bits 3 and 4 in 0x02f3 and 0x02f7 are not known. This plan calls them "bits 3 and 4 of the clip mask".
- The function of the second macOS write block (with 0x01ce, 0x01f7, 0x02e0, 0x019f) is not known. The driver does not port this block.
- Which chip counter shows CRS detections must be checked before the grid.
