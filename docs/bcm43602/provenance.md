# Provenance of BCM43602 fork comments

This table matches each fork comment that points to an outside note against the bus captures (`trace-method.md`).
Line numbers are those of the tree at the commit that adds this file.

Classes:

- capture: a written comparison of a stock bus capture with our driver covers the value. "differs" means the capture shows another value.
- static only: the value comes from a static reading of the stock driver, from a board SROM read, or from our own daily driver. No capture comparison was found.
- gate: the comment accepts a chip or radio revision. It sets no bus value.
- not checked: a capture may hold the value, but no comparison was found and none was done in this step.

The capture reference names the capture by role and date.
The comparisons were made in the daily-driver project, not in this tree.
This step did not decode the raw traces again.

| file:line | value role | class | capture reference |
|---|---|---|---|
| b43-next/phy_ac.c:165 | ChipCommon OTP control and shadow registers for the OTP word read | not checked | - |
| b43-next/phy_ac.c:712 | radio 0x0146 = 0x0108 at 80 MHz on radio rev 7 | static only | - (radio per-core comparison of 2026-11-11 does not list it) |
| b43-next/phy_ac.c:726 | 2.4 GHz channel 4: two extra radio writes | static only | - |
| b43-next/phy_ac.c:915 | RC calibration runs on chip 0xaa52 | gate | capture of 2026-11-11 shows RC-cal result cells written in table 7 (indirect) |
| b43-next/phy_ac.c:3637 | femctrl 2 FEM table 10 load | capture | idle-TSSI comparison, capture of 2026-11-11: identical table bytes on both sides |
| b43-next/phy_ac.c:3977 | radar config off pair 0x02e4 / 0x01ec | capture | idle-TSSI gate scan, capture of 2026-11-11: same |
| b43-next/phy_ac.c:4256 | 0x0550 ACI block only on PHY rev <= 1 | capture (partial) | capture of 2026-11-11: stock writes the 0x05a0 to 0x05ca block at rev 18. Absence of 0x0550 writes not stated |
| b43-next/phy_ac.c:5157 | rpcal table 0x11 loaded on 0xaa52 | capture: differs | PHY triage, capture of 2026-11-11: table 0x11 never written by stock |
| b43-next/phy_ac.c:5472 | RX gain words 0x06dc to 0x06e0 and table 7 0xc0b5 | capture: differs | PHY triage, capture of 2026-11-11: stock 0x06dd = 0x0614, table 7 = 0xc4b5 |
| b43-next/phy_ac.c:5808 | adc reset values from TX gain entry 0x40 | not checked | capture of 2026-11-11 shows a different bbmult cell near the idle-TSSI read; link to this site not made |
| b43-next/phy_ac.c:7135 | chip 0xaa52 in the AC-PHY chip dispatch | gate | - |
| b43-next/phy_ac.c:7184 | PMU regctl 0 field [21:17] from OTP and PHY 0x000 | static only | - |
| b43-next/phy_ac.c:7502 | chip 0xaa52 in software rfkill | gate | - |
| b43-next/phy_ac.c:11112 | radio 2069 rev 7 accepted | gate | - |
| b43-next/phy_ac.c:11129 | chip 0xaa52 accepted in switch_channel | gate | - |
| b43-next/phy_ac.c:11241 | table 0x15 not written on 0xaa52 | static only | - |
| b43-next/phy_ac.c:11251 | gain limit in per-core tables 0x5e/0x7e/0x9e | capture (partial) | TX power comparison, scan capture: stock writes tables 0x5e/0x7e/0x9e many times. Offsets not compared |
| b43-next/radio_2069.c:1013 | radio 0x065e OR 0x0ff0 on rev 7 | static only | - |
| b43-next/tables_phy_ac.c:524 | radio rev 7 5 GHz TX gain table | capture | TX power comparison, scan capture: second table 0x20 load equals the firmware rev 7 table word for word. PHY triage, capture of 2026-11-11: 384 words equal |
| b43-next/main.c:3719 | BMC init procedure, corerev 49 table | capture | reference-ACK note, first bring-up capture: same BMC writes, same order, same values |
| b43-next/main.c:3722 | 28-byte BMC table layout | capture | same record as main.c:3719 (values of the queue bounds and per-FIFO allocation) |
| b43-next/main.c:3762 | FIFO order of BMC step 5 | capture | same record as main.c:3719 (per-FIFO allocation order) |
| bcma-next/sprom.c:659 | SROM rev 12 field offsets | static only | checked against the card's own SROM, not a bus capture |
| include/ssb-next/ssbn_regs.h:664 | SROM rev 12 offsets | static only | as bcma-next/sprom.c:659 |
| b43-next/xmit.c:846 | TX header legacy OFDM block: core mask, power 24 | static only | DMA content, not in the bus trace. Stock SHM core masks send legacy OFDM on one core, not the two cores of 0xC0 |
| b43-next/dma.h:198 | TX frame ID layout | static only | DMA and status content, not in the bus trace |

## Counts

| class | count |
|---|---|
| capture | 6 |
| capture (partial) | 2 |
| capture: differs | 2 |
| static only | 9 |
| gate | 5 |
| not checked | 2 |

## Re-measure list

These values have no capture behind them, or the capture differs:

- phy_ac.c:712, 726, 7184, 11241; radio_2069.c:1013: decode the radio and PMU accesses of an existing capture.
- phy_ac.c:5157, 5472: the capture shows other values. Decide the code change in its own issue.
- phy_ac.c:165, 5808: compare with an existing capture.
- phy_ac.c:4256, 11251: confirm the missing half (0x0550 absence, table offsets).
- xmit.c:846, dma.h:198: need DMA memory at the TX post, not the bus trace.
