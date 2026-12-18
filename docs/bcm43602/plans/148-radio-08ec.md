# Plan for issue 148: radio 0x08ec at 5 GHz

This file says where macOS writes radio 0x08ec and where the driver does not.
It gives addresses, op order and bit positions only. It gives no register values.

## Sources read

- The four public macOS traces in `b43-next-traces`, `bcm43602-rev1/macbook-pro-2015/traces`.
- `b43-next/phy_ac.c` and `b43-next/radio_2069.c` on this branch.

## The `.phy_bw` entries are not radio writes

In `radio_2069.c`, 0x08ec appears in `.phy_bw` of three channel entries.
`phy_ac.c` writes `.phy_bw` to the PHY registers from `B43_PHY_AC_BW1A` up.
Thus 0x08ec there is a PHY register value, not a radio address.
No channel table writes radio 0x08ec.

## Where the driver writes radio 0x08ec

1. `r2069_upload_inittabs` (`radio_2069.c`, `b43_r2069_prefregs_rev4`): one full write at radio init.
2. `phy_ac.c:819`: a mask-set of bits [6:4], on radio rev 7, 2.4 GHz channel 4 only.

No other write was found.
No stride copy reaches 0x08ec: it is a shared radio address, not a core copy (see `scripts/regtrace/ops.py`).

## Where macOS writes radio 0x08ec

The order is the same in all four traces.

1. Radio init: one full write in the same table and the same order as `b43_r2069_prefregs_rev4`, between 0x08ea and 0x0972.
   This write is equal to the driver write.
2. Chanspec tail, at every channel setup: two read-modify-writes of 0x08ec.
   They come right after the ten PHY writes to 0x00ec-0x00f5.
   In the driver, these ten writes are the end of `b43_phy_ac_chanspec_tail`.
   - The first read-modify-write sets the field at bits [6:4].
   - The second read-modify-write clears bit 0.
   - After radio init, these two writes change the register.
     At the next channel setups, they write back the same value.
3. 2.4 GHz channel 4: one mask-set of bits [6:4], between radio 0x08d6 and the 0x0645 mask-set.
   This is the write at `phy_ac.c:819`.
   The next chanspec tail sets bits [6:4] back.

Example in `vfio-sta-5g36-80`, boot stage: init write at op #17561, first tail pair at #22777 and #22779.
The channel 4 write is at #65655, and the next tail pair at #65921 and #65923 restores the field.

## The difference

The driver does not do step 2.
Thus at 5 GHz, bits [6:4] and bit 0 keep the init-table state.
After a scan visits 2.4 GHz channel 4, bits [6:4] also keep the channel 4 state, because no tail write restores them.
The bits that differ are in [6:4] and bit 0.
The other bits are equal.

## Hypothesis that fits best

H0 (cause): the driver omits the two read-modify-writes of radio 0x08ec at the end of the chanspec tail.
This fits all the observations:

- The difference is at every 5 GHz stage, at every width.
- The only explicit driver write is on 2.4 GHz channel 4, so it does not explain 5 GHz.
- The init write is equal on both sides.

H1 and H2 of the issue are about the effect on the link. H0 does not decide them.
The grid decides them.

## Arm B for the 80 MHz grid

- Arm A: the driver as now.
- Arm B: at the end of `b43_phy_ac_chanspec_tail`, after the ten writes to 0x00ec-0x00f5, add the two radio 0x08ec read-modify-writes in macOS order.
  First set the field at bits [6:4], then clear bit 0. Take the field value from the trace with `regtrace pair` (do not write it in the issue).
  Gate on chip 0xaa52, PHY rev 18, the same gate as `post_bw1f_raw_43602`.
- Grid: arm x 80 MHz channel (36-48 block, 149-161 block) x 3 repetitions, 12 runs, as in the issue.
- Before the grid: run trace-match on arm B.
  Radio 0x08ec must be equal in the 80 MHz rows. If it is not equal, the run is not valid (arrival not shown).

## Arm B as built

- Module parameter `bcm43602_r08ec_macos` (uint, default 0 = arm A, no change).
  Bit 3 enables the arm. Bits 2:0 are the field for radio 0x08ec bits 6:4.
  The enable bit lets a field of 0 be set too.
- When on, and chip 0xaa52 PHY rev 18, `b43_phy_ac_chanspec_tail` ends with the two read-modify-writes in macOS order.
- `test/phy_ac/make_r08ec_arg.py BOARD_DIR` prints the module argument to stdout from the public captures.
  It reads the sta stage of the three 5 GHz captures. The capture records each read-modify-write as a read and a write.
  It exits 1 if no tail pair is found, if a write changes other bits, or if the field is not the same in every tail.
  The value is stored in no file.
- Unit test: `b43_phy_ac_r08ec_selftest` in `test/unit/phy_ac_test.c`, run by `make -C test/unit check` through the capdiff self-test.
  It covers off, on, the enable bit, the chip and PHY rev gate, and the field bits.

## Read-back check for arm B

- After load, read radio 0x08ec on the DUT after a 5 GHz channel set (or run trace-match on arm B).
- Bits 6:4 must equal the field of the argument, and bit 0 must be clear.
- The other bits must equal arm A.
- If the read-back fails, the run is not valid (arrival not shown). Do not write the read value in the issue.

## Open points

- The arm B change is in `phy_ac.c`. Issue 142 edits `phy_ac.c` now. Make the arm B branch after that PR merges, from fresh main.
- The 2.4 GHz trace has the same tail pair after 0x00f5. Arm B adds it on both bands. Only 5 GHz at 80 MHz is measured here.
- The function of bits [6:4] and bit 0 in the radio is not known. The effect on the link is not predicted from the code.
- Only one card was traced. Board-to-board change is not checked.
