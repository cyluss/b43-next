# BCM43602 (core rev 49) retrace: what is left

The base captures are VFIO bus captures of the stock macOS driver on one
MacBookPro12,1 (`trace-method.md`): the first bring-up capture, the capture
of 2026-11-11 (attach, idle TSSI and PHY triage), and the scan capture. The
ucode run is ucode 937 (the core-rev-49 build that b43-next loads) in
b43-tools' `interpreter/psm15.py`, commit 2cd3711, by the method of
"How the rows were checked" in `shm-ucode937.md`.

Each item is one fork value with a comment that points to an outside note.
Line numbers are those of the tree at the commit that added the first
version of this file. The comparisons with the captures were made outside
this tree; this file keeps their result, not the raw traces.

An absence counts only if the class is traced in that capture.

Tags: `[capture-ref: <capture and phase>]`, `[read-back: <job N>]`,
`[ucode-run: psm15 PC 0x...]`. A guess is marked SALAME.

## Open

### phy_ac.c:5157 rpcal table 0x11 loaded on 0xaa52

The capture shows: stock never writes table 0x11. The fork loads it.
What would tell: decide the code change in issue #49, then compare again.
[capture-ref: capture of 2026-11-11, PHY triage]

### phy_ac.c:5472 RX gain words 0x06dc to 0x06e0 and table 7 0xc0b5

The capture shows: stock writes 0x06dd = 0x0614 and table 7 = 0xc4b5. The
fork writes 0xc0b5 to table 7 and other gain words. What would tell: the
code change of issue #49, then a capture compare.
[capture-ref: capture of 2026-11-11, PHY triage]

### phy_ac.c:4256 0x0550 ACI block only on PHY rev <= 1

The capture shows: stock writes the 0x05a0 to 0x05ca block at PHY rev 18.
The fork skips the 0x0550 block on this rev. The absence of 0x0550 writes
was not stated. What would tell: count 0x0550 writes in the PHY phase of
the capture.
[capture-ref: capture of 2026-11-11, attach]

### phy_ac.c:11251 gain limit in per-core tables 0x5e/0x7e/0x9e

The capture shows: stock writes tables 0x5e, 0x7e and 0x9e many times. The
offsets were not compared with the fork's. What would tell: an offset by
offset compare.
[capture-ref: scan capture, TX power]

### phy_ac.c:165 ChipCommon OTP control and shadow registers for the OTP word read

Not checked: a capture may hold the reads; no comparison was made. What
would tell: the ChipCommon accesses of the attach phase.
[capture-ref: none yet]

### phy_ac.c:5808 adc reset values from TX gain entry 0x40

The capture shows a different bbmult cell near the idle-TSSI read. The link
to this site was not made. What would tell: match the cell to this code
path in the idle-TSSI phase.
[capture-ref: capture of 2026-11-11, idle TSSI]

### phy_ac.c:712 radio 0x0146 = 0x0108 at 80 MHz on radio rev 7

No capture compare. The per-core radio compare of 2026-11-11 does not list
this register. What would tell: decode the radio accesses of an 80 MHz
channel set.
[capture-ref: none yet]

### phy_ac.c:726 2.4 GHz channel 4: two extra radio writes

No capture compare. What would tell: the radio accesses of the scan capture
at channel 4.
[capture-ref: none yet]

### phy_ac.c:7184 PMU regctl 0 field [21:17] from OTP and PHY 0x000

No capture compare. What would tell: decode the PMU accesses of the attach
phase.
[capture-ref: none yet]

### phy_ac.c:11241 table 0x15 not written on 0xaa52

No capture compare; the absence is not traced. What would tell: count
table 0x15 writes in a capture that traces the PHY table class.
[capture-ref: none yet]

### radio_2069.c:1013 radio 0x065e OR 0x0ff0 on rev 7

No capture compare. What would tell: decode the radio accesses of the
attach phase.
[capture-ref: none yet]

### bcma-next/sprom.c:659 SROM rev 12 field offsets

Checked against the card's own SROM, not against a bus capture. What would
tell: the SROM reads of the attach phase.
[read-back: card SROM, no job number]

### include/ssb-next/ssbn_regs.h:664 SROM rev 12 offsets

As bcma-next/sprom.c:659.
[read-back: card SROM, no job number]

### xmit.c:846 TX header legacy OFDM block: core mask, power 24

The bus trace does not hold DMA content. Stock SHM core masks send legacy
OFDM on one core, not the two cores of 0xC0. What would tell: DMA memory at
the TX post.
[capture-ref: none, DMA content not traced]

### dma.h:198 TX frame ID layout

DMA and status content, not in the bus trace. What would tell: DMA memory
at the TX post and the TX status words.
[capture-ref: none, DMA content not traced]

### SHM 0x0050 PHYVER (shm-ucode937.md row 15)

The ucode run shows: the init block writes a bit field of SPR 0x19 to the
word, then adds 0x10 after a compare of 0x0052 with 9. The fork writes the
PHY revision. The hardware value is not reached from zero SPRs. What would
tell: a read-back of the word after the ucode init.
[ucode-run: psm15 PC 0x1063, 0x1066]

### SHM 0x007C AGING_THRSH (shm-ucode937.md row 25)

The ucode run shows: the ucode adds r35 to the word and stores the sum at
SHM word 0x874. The fork writes 0x0320. A time limit added to a clock fits
(SALAME). What would tell: what r35 holds at that PC.
[ucode-run: psm15 PC 0x01F0]

### SHM 0x00A0 CHAN (shm-ucode937.md row 32)

The ucode run shows: bit-field extracts at three PCs and a compare at one,
4 of 13 direct operands run. The fork writes the chanspec. Field extracts
fit a chanspec (SALAME). What would tell: the field masks against the
chanspec bits.
[ucode-run: psm15 PC 0x0359, 0x036D, 0x037C, 0x0463]

### SHM 0x01C0, 0x0200 rate maps (shm-ucode937.md row 41)

The ucode run shows: 0x0200 is compared with SPR 0x63. 0x01C0 has no direct
operand. Not reached from PC 0x0000. What would tell: a run that fills the
rate pointer tables first.
[ucode-run: psm15 PC 0x035C]

### SHM 0x05D4-0x05DC TXCORE_AC (shm-ucode937.md row 47)

The ucode run shows: a bit test of 0x05D4 and an OR of 0x05DC into SPR
0x86. 0x05D6 has no direct operand: not reached. Match 2 of 3 words
accessed. What would tell: a run through the offset registers.
[ucode-run: psm15 PC 0x11FB, 0x1202]

### SHM 0x078C-0x0790 station address (shm-ucode937.md row 52)

The ucode run shows: 0x0790 is ORed into SPR 0xEA. 0x078C and 0x078E have no
direct operand: not reached. Match 1 of 3 words accessed. What would tell:
a run through the offset registers.
[ucode-run: psm15 PC 0x028A]

## Settled

### phy_ac.c:3637 femctrl 2 FEM table 10 load

The capture shows identical table bytes on both sides.
[capture-ref: capture of 2026-11-11, idle TSSI]

### phy_ac.c:3977 radar config off pair 0x02e4 / 0x01ec

The capture shows the same pair on both sides.
[capture-ref: capture of 2026-11-11, idle-TSSI gate scan]

### tables_phy_ac.c:524 radio rev 7 5 GHz TX gain table

The second table 0x20 load equals the fork table word for word. Match 384
of 384 words.
[capture-ref: scan capture, TX power]
[capture-ref: capture of 2026-11-11, PHY triage]

### main.c:3719 BMC init procedure, corerev 49 table

Same BMC writes, same order, same values.
[capture-ref: first bring-up capture, reference ACK]

### main.c:3722 28-byte BMC table layout

Same record as main.c:3719: queue bounds and per-FIFO allocation.
[capture-ref: first bring-up capture, reference ACK]

### main.c:3762 FIFO order of BMC step 5

Same record as main.c:3719: per-FIFO allocation order.
[capture-ref: first bring-up capture, reference ACK]

### phy_ac.c:915 RC calibration runs on chip 0xaa52

A gate: it sets no bus value. The capture shows RC-cal result cells written
in table 7.
[capture-ref: capture of 2026-11-11, attach]

### phy_ac.c:7135 chip 0xaa52 in the AC-PHY chip dispatch

A gate: it sets no bus value.

### phy_ac.c:7502 chip 0xaa52 in software rfkill

A gate: it sets no bus value.

### phy_ac.c:11112 radio 2069 rev 7 accepted

A gate: it sets no bus value.

### phy_ac.c:11129 chip 0xaa52 accepted in switch_channel

A gate: it sets no bus value.

### SHM 0x0040 UCODESTAT (shm-ucode937.md row 13)

The ucode run writes 1 at init, 3 and 2 at two other PCs, and compares the
word at two PCs. The fork reads 1 init, 2 active, 3 suspended. Match 3 of
4 states; state 4 is not in the runs.
[ucode-run: psm15 PC 0x1060, 0x0EB0, 0x0ED6, 0x0F57, 0x0F60]

### SHM 0x00E0-0x015E MAC statistics (shm-ucode937.md row 38)

The ucode run increments 0x00E6 by 1 at one PC and 0x00FE by 1 at two PCs.
These are the macstat offsets of the fork. The event each counts is
SALAME.
[ucode-run: psm15 PC 0x055A, 0x0E37, 0x0E46]

## Counts

Open: 21. Settled: 13.
