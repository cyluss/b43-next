# SHM words of b43-next on core rev 49 against ucode 937

This file lists every shared-memory (SHM) word that b43-next reads or
writes on the BCM43602 (core rev 49, AC-PHY). For each word it gives the
b43-next meaning, the meaning in ucode 937, and a verdict.

Ucode 937 is the microcode that the card runs. b43-next loads it as the
`ucode49` family. Its revision word reads 937 (0x03A9).

## Sources and marks

- b43-next: the files in `b43-next/` of this repository, cited by file and
  function.
- Ucode listing: a disassembly of the core-rev-48 build of ucode 937, made
  locally from the vendor image. The image and the listing are not in this
  repository. "PC" is an instruction address in that listing. The core-rev-49
  build has the same version block (see "Patch and date values").
- Daily driver: a separate BCM43602 driver that runs ucode 937. Its SHM map
  and its hardware measurements are described here in words only.
- psm15 run: ucode 937 executed in the PSM interpreter of b43-tools (see
  "How the rows were checked"). The run PCs are addresses in the core-rev-49
  build, which b43-next loads. They can differ by a few words from the
  core-rev-48 listing PCs.
- [fact]: read in the code or the listing, measured by the daily driver, or
  shown by a psm15 run.
- [inference]: a reading of the evidence that can be wrong.

Limits of the listing check:

- The check counts direct SHM operands (`[0xNNN]`, word address = byte
  offset / 2). The ucode also reaches SHM through offset registers. So "no
  direct operand" does not mean "not used".
- A direct read shows that the ucode uses the word. It does not show the
  meaning.

Offsets are SHARED byte offsets, as b43-next writes them, unless the row
names another space.

## Verdicts

- same: ucode 937 gives the word the meaning that b43-next assumes.
- different: ucode 937 gives the word another meaning or encoding.
- unknown: the evidence does not settle the meaning.

Rows: 56. Same: 16. Different: 1. Unknown: 39.

## Table

| # | Offset | Access | b43-next meaning (source) | Meaning in ucode 937 (evidence) | Verdict | Mark |
|---|---|---|---|---|---|---|
| 1 | 0x0000 | R | UCODEREV, microcode revision (fw.c, b43_upload_microcode) | The init block writes the constant 0x03A9 = 937 at PC 0x1077. Nothing else touches it. | same | [fact] listing |
| 2 | 0x0002 | R | UCODEPATCH, patch level, printed as decimal (fw.c, b43_upload_microcode) | The init block writes the constant 0xCD80 = 52608 at PC 0x1078. What it encodes is not known. | unknown | [fact] listing for the value, [inference] for the meaning |
| 3 | 0x0004 | R | UCODEDATE: year-2000 in bits 15:12, month in 11:8, day in 7:0 (fw.c, b43_upload_microcode) | The init block writes the constant 0x974B at PC 0x1079. Its low byte 0x4B = 75 is not a day, so the b43 encoding does not apply. | different | [fact] listing, [inference] encoding |
| 4 | 0x0006 | R | UCODETIME: hour, minute, second bit fields (fw.c, b43_upload_microcode) | The init block writes 0x0000 at PC 0x107A. | unknown | [fact] listing |
| 5 | 0x0000-0x0FFE, SCRATCH 0-63 | W | Zeroed before the upload (fw.c, b43_upload_microcode). 0x0000-0x0007 hold test patterns at attach, then the old values (main.c, b43_validate_chipaccess). | No ucode runs during these writes. The ucode init writes the words it needs. The daily driver zeroes the same range and reads 937 back. | same | [fact] b43-next code, daily driver |
| 6 | 0x000C | W | 0x00C0, no name (main.c, b43_bsinit_ac) | The ucode writes it itself at PC 0x0134, 0x0155, 0x015C and 0x06F9 and reads it at 0x0A06 and later. The psm15 runs execute the writes at PC 0x0134, 0x0155, 0x015C and 0x06F7. From a zero state, 0x015C and 0x06F7 write 0x00C0, the value that b43-next writes. | unknown | [fact] listing, psm15 run: start 0x0134, 0x0151, 0x0158, 0x06F3, 8 steps each, b43-tools 2cd3711, all instructions at the writes HIGH |
| 7 | 0x000E | W | EDCFSTAT = 0x000A (main.c, b43_bsinit_ac) | Read at PC 0x0715 and 0x1249. | unknown | [fact] listing |
| 8 | 0x0010 | W | SLOTT, slot time 9 us (main.c, b43_set_slot_time; phy_ac.c, b43_phy_ac_shm_readback_block) | Read at PC 0x05F2 and 0x124A. | unknown | [fact] listing |
| 9 | 0x0016 | W | WLCOREREV = 49 (main.c, b43_wireless_core_init) | No direct operand. Not reached: the run from PC 0x0000 stops in a HardwareWaitLoop at PC 0x1058 after 2010 steps and does not touch the word. | unknown | [fact] listing, psm15 run: start 0x0000, 2010 steps, b43-tools 2cd3711 |
| 10 | 0x001C | W | BTSFOFF, beacon TSF offset, 0x0183 in station mode (main.c, b43_adjust_opmode) | Read at PC 0x01A7. The psm15 run executes the read (PC 0x01A6 in the core-rev-49 build). | unknown | [fact] psm15 run: start 0x01A2, 8 steps, b43-tools 2cd3711, read HIGH |
| 11 | 0x0026 | W | 0xFFFF, no name (phy_ac.c, b43_phy_ac_op_switch_channel) | Read at PC 0x100B, 0x100D, 0x100E and 0x1129. | unknown | [fact] listing |
| 12 | 0x003C | W | 0x000A. b43.h gives this offset two names: DEFAULTIV and WATCHDOG_8TU (main.c, b43_wireless_core_init and b43_chip_init_mac; phy_ac.c, shm_tail) | Read at PC 0x00CB and 0x0EE4. | unknown | [fact] listing, b43.h |
| 13 | 0x0040 | R | UCODESTAT: 1 init, 2 active, 3 suspended, 4 asleep (main.c, b43_power_saving_ctl_bits, suspend checks) | The ucode writes 1 at init (PC 0x1065), and 2, 3, 4 and 7 elsewhere. It tests for 3. The psm15 runs write 1 at PC 0x1060 (init), 3 at PC 0x0EB0 and 2 at PC 0x0ED6, and execute compares of the word at PC 0x0F57 and 0x0F60 (BEST-EFFORT). Value 4 is not in these runs. | same | [fact] psm15 run: start 0x105C 12 steps, 0x0EAC, 0x0ED6, 0x0F57, 0x0F60 8 steps each, b43-tools 2cd3711, writes HIGH |
| 14 | 0x0044, 0x0046 | W | SFFBLIM, LFFBLIM, fallback retry limits (main.c, b43_wireless_core_init) | Read at PC 0x022C and 0x0959, and 0x022E and 0x0968. The psm15 runs execute the four reads (PC 0x022B, 0x095A, 0x022D, 0x0969 in the core-rev-49 build). No run writes the words. The runs do not show the meaning. | unknown | [fact] psm15 run: start 0x0227, 0x0956, 0x022D, 0x0969, 8 steps each, b43-tools 2cd3711, reads HIGH; [inference] name |
| 15 | 0x0050 | W | PHYVER = PHY revision (main.c, b43_wireless_core_init; phy_ac.c, b43_phy_ac_shm_readback_block) | The init block writes a bit field of SPR 0x19 here (PC 0x1063 in the core-rev-49 build, srx, BEST-EFFORT) and the next field into 0x0052. At PC 0x1066 it adds 0x10 to the word, after a compare of 0x0052 with 9. The run starts from zero SPRs, so the hardware value is not reached. Whether the +0x10 applies on this PHY is not known. | unknown | [fact] psm15 run: start 0x1063, 0x1066, 8 steps each, b43-tools 2cd3711, add HIGH |
| 16 | 0x0052 | W | PHYTYPE (main.c, b43_wireless_core_init; phy_ac.c, b43_phy_ac_shm_readback_block) | The init block writes bits 11:8 of PHY register 0 here (PC 0x1069). Read at PC 0x106A to 0x10E8. | same | [fact] listing |
| 17 | 0x0056 | R | KTP, key table pointer (main.c, b43_security_init; phy_ac.c, b43_phy_ac_op_switch_channel) | The ucode adds an index to it and loads the sum into an address register (PC 0x06AB, 0x0BA8). | same | [fact] listing |
| 18 | 0x005A | W | IFSCTL1 copy, 0x0F0F at 20 and 80 MHz, 0x0303 at 40 MHz (phy_ac.c, b43_phy_ac_op_switch_channel) | The ucode copies it into IHR 0x06C6 at PC 0x0499, 0x083C, 0x0A40, 0x0A41, 0x0A59, 0x0CB2 and 0x0CD9. | same | [fact] listing |
| 19 | 0x005C | W | ANTSWAP = 0x000A (main.c, b43_wireless_core_init) | No direct operand. | unknown | [fact] listing |
| 20 | 0x005E, 0x0060, 0x0062 | R/W | HOSTF1-HOSTF3 (main.c, b43_hf_read, b43_hf_write, b43_mhf_maskset) | The ucode tests their bits (65, 18 and 22 direct reads). The daily driver's SHM map confirms host flag words 1-3. The psm15 runs execute bit tests (jzx, jnzx) of all three words. | same | [fact] daily driver's SHM map, psm15 run: start 0x0002, 0x0008, 0x0041, 8 steps each, b43-tools 2cd3711, tests HIGH |
| 21 | 0x0064 | W | RFATT = 0x0480 (main.c, b43_wireless_core_init; phy_ac.c) | No direct operand. | unknown | [fact] listing |
| 22 | 0x0066 | W | RADAR, on radar channels only (phy_ac.c, b43_phy_ac_radar_arm) | Read at PC 0x00F0. | unknown | [fact] listing |
| 23 | 0x0074 | W | PRMAXTIME, probe response time limit: 1, then 0 (main.c, b43_wireless_core_init, b43_chip_init_mac; phy_ac.c, shm_tail) | Read at PC 0x0327 and 0x032A. | unknown | [fact] listing |
| 24 | 0x0078 | W | HOSTF4 = 0x0060. Bit 5 turns on TX aging (main.c, b43_wireless_core_init) | The daily driver's SHM map: bit 5 enables the TX lifetime check. 10 direct reads. The psm15 run executes a bit test of the word at PC 0x0101. | same | [fact] daily driver's SHM map, psm15 run: start 0x00FD, 8 steps, b43-tools 2cd3711 |
| 25 | 0x007C | W | AGING_THRSH = 0x0320 (phy_ac.c, b43_phy_ac_op_switch_channel) | Read at PC 0x01F1. The psm15 run executes the read at PC 0x01F0: the ucode adds r35 to the word and stores the sum at SHM word 0x874. A time limit added to a clock fits; the run does not show what r35 holds. | unknown | [fact] psm15 run: start 0x01F0, 8 steps, b43-tools 2cd3711, add HIGH; [inference] meaning |
| 26 | 0x0080 | W | MAXBFRAMES = 8 (main.c, b43_wireless_core_init) | Read at PC 0x0425, 0x0805 and 0x09A9, each next to a read of 0x0082. The psm15 runs execute the three reads (PC 0x0423, 0x0803, 0x09AA in the core-rev-49 build). The compare at 0x0803 is BEST-EFFORT in the interpreter. | unknown | [fact] psm15 run: start 0x0423, 0x0803, 0x09AA, 8 steps each, b43-tools 2cd3711 |
| 27 | 0x0082 | W | MBURST_TXOP = 10000 us (phy_ac.c, shm_tail) | Read at PC 0x0427, 0x0807 and 0x09AC. The daily driver's SHM map reads it as a time limit compared before the ACK selection, marked inferred. | unknown | [fact] listing, [inference] daily driver's SHM map |
| 28 | 0x008C | R | JSSIAUX, read and not used (phy_ac.c, b43_phy_ac_wd_stats_tail) | The ucode writes it at PC 0x13A6, in the routine that writes 0x0308-0x0314. | unknown | [fact] listing |
| 29 | 0x0092 | R | No name; read for the bus order only (phy_ac.c, b43_phy_ac_shm_readback_block) | No direct operand. | unknown | [fact] listing |
| 30 | 0x0094 | W | SPUWKUP, synthesizer pre-wakeup = 512 us (main.c, b43_set_synth_pu_delay; phy_ac.c) | Read at PC 0x1138, next to the read of 0x0096. The psm15 run executes the read (PC 0x1133 in the core-rev-49 build). The run does not show the meaning. | unknown | [fact] psm15 run: start 0x1133, 8 steps, b43-tools 2cd3711, read HIGH |
| 31 | 0x0096 | W | PRETBTT = 2 us (main.c, b43_set_pretbtt) | Read at PC 0x1137 and 0x11EE. | same | [inference] |
| 32 | 0x00A0 | W | CHAN, the chanspec on the AC-PHY (phy_ac.c, b43_phy_ac_write_chanspec) | 13 direct operands. The psm15 runs execute bit-field extracts (srx) of the word at PC 0x0359, 0x037C and 0x0463 and a compare at PC 0x036D, all BEST-EFFORT. Field extracts fit a chanspec; the runs do not show the encoding. | unknown | [fact] psm15 run: start 0x0355, 0x036D, 0x0378, 0x0463, 8 steps each, b43-tools 2cd3711; [inference] meaning |
| 33 | 0x00B0 and the block it points to | R, then W | TXBF_BLK, pointer to the beamforming block. b43.h also names 0x00B0 EXTNPHYCTL. Only with the txbf parameter and two or more TX chains (main.c, b43_txbf_init, b43_txbf_write_slot) | Read at PC 0x02A0 and 0x0773. The block cells (+0xE0, +0x6E0, the slots) are not checked. | unknown | [fact] listing |
| 34 | 0x00BA | W | MIMO_MAXSYM = 0xFFFF (main.c, b43_chip_init_mac; phy_ac.c, shm_tail) | No direct operand. | unknown | [fact] listing |
| 35 | 0x00C0, 0x00C2 | W | MACHW_L, MACHW_H, the MAC capabilities (main.c, b43_wireless_core_init) | 0x00C2 is read at PC 0x0BB8. The psm15 run executes that read as a bit test (PC 0x0BAA in the core-rev-49 build). 0x00C0 has no direct operand and the run from PC 0x0000 does not reach it. | unknown | [fact] psm15 run: start 0x0BAA, 8 steps, and start 0x0000, 2010 steps, b43-tools 2cd3711 |
| 36 | 0x00CC, 0x00CE, 0x00D0 | R/W | Beacon PHY control words 0, 1 and 2 (phy_ac.c, b43_phy_ac_bss_cc_update, beacon power offset; 0x00D0 = 0) | Read in sequence at PC 0x01A2, 0x01A3 and 0x01A4. | same | [inference] |
| 37 | 0x00D4 | W | HOSTF5 = 0x0088 (main.c, b43_wireless_core_init; phy_ac.c, b43_mhf_write) | 14 direct reads. The psm15 runs execute bit tests of the word at PC 0x008D, 0x00BD, 0x0808 and 0x0E08. | same | [fact] psm15 run: start 0x0089, 0x00BD, 0x0808, 0x0E04, 8 steps each, b43-tools 2cd3711; [inference] meaning |
| 38 | 0x00E0-0x015E | R | MAC statistics block at 0x00E0 with brcmsmac's macstat offsets (main.c, b43_rxdiag49_shm; phy_ac.c, b43_phy_ac_wd_region_dump, wd head words 0x010C 0x010E 0x0158 0x015E, 0x014E, 0x015A) | The ucode increments words in this block. The psm15 runs increment 0x00E6 by 1 at PC 0x055A and 0x00FE by 1 at PC 0x0E37 and 0x0E46. These are macstat offsets 0x06 (txackfrm) and 0x1E (txphyerr). The runs show counters; the event each counts is an inference. | same | [fact] psm15 run: start 0x055A, 0x0E37, 0x0E46, 8 steps each, b43-tools 2cd3711, add HIGH; [inference] names |
| 39 | 0x00EC + 2n | R | TXFUNFL, TX underflows per FIFO (dma.c) | No direct operand. It is macstat offset 0x0C, in the block of row 38. | same | [inference] |
| 40 | 0x018A, 0x018C | W | 0xFFCE, 0xFFBA, no name (phy_ac.c, b43_phy_ac_op_switch_channel) | Read at PC 0x181C and 0x181E. | unknown | [fact] listing |
| 41 | 0x01C0-0x01DE, 0x0200-0x021E | R | OFDM and CCK direct rate maps (main.c, b43_rate_dirmap_read, b43_rate_block) | Only 0x0200 has a direct operand (PC 0x035E). The psm15 run executes it as a compare with SPR 0x63 at PC 0x035C (BEST-EFFORT). 0x01C0 has no direct operand. Not reached: the run from PC 0x0000 does not touch either word. | unknown | [fact] psm15 run: start 0x0358, 8 steps, and start 0x0000, 2010 steps, b43-tools 2cd3711 |
| 42 | 0x01E0-0x01FE, 0x0220-0x023E | W | OFDM and CCK basic rate maps (phy_ac.c, b43_phy_ac_basic_rate_map; main.c, b43_update_basic_rates) | No direct operand. | same | [inference] brcmsmac layout |
| 43 | Rate block fields (2 x direct map pointer, + 0x00..0x04, 0x06, 0x0E, 0x10, 0x12) | R/W | +0..+4 of the 9 Mb/s block, +6 ACK airtime, +16 BlockAck airtime, +18 RTS airtime (main.c, b43_bsinit_ac); +14 rate power offset (phy_ac.c, b43_phy_ac_prb_rsp_rate_po); +18 OFDM_PCTL1 read back (phy_ac.c, b43_phy_ac_ofdm_pctl1_readback) | Not reached. The ucode reaches the rate blocks only through the pointer tables of row 41 and an offset register. The run from PC 0x0000 stops in a HardwareWaitLoop at PC 0x1058 before any table is filled. | unknown | psm15 run: start 0x0000, 2010 steps, b43-tools 2cd3711 |
| 44 | 0x0240-0x02BE | R/W | EDCFQ, QoS parameters: four queues of 16 words, all 16 written (main.c, b43_qos_params_upload) | No direct operand at 0x0240-0x0252. The ucode writes 0x0254-0x025C (PC 0x1197, 0x1198, 0x11DE, 0x11DF, 0x11F6) and reads and writes 0x025E. Those are words 10-15 of queue 0, which b43-next writes with 0. | unknown | [fact] listing, [inference] for the overlap |
| 45 | 0x0300-0x0306 | R | Read after the MAC enable, not used (phy_ac.c, b43_phy_ac_op_switch_channel) | No direct operand. | unknown | [fact] listing |
| 46 | 0x0308-0x0314 | R; W 0 to 0x0312 | Per-chain noise power, latch and clear (phy_ac.c, b43_phy_ac_wd_stats_tail, b43_phy_ac_wd_stats_clear) | The ucode writes 0x0308-0x0314 in one routine (PC 0x1383-0x13A6). | same | [inference] |
| 47 | 0x05D4-0x05DA, read to 0x05DC | W, R | TXCORE_AC, TX core mask per rate class (phy_ac.c, b43_phy_ac_chainmask_block; main.c, b43_ac_dump_tx_state) | Read at PC 0x11FF (0x05D4) and 0x1206 (0x05DC). The psm15 runs execute a bit test of 0x05D4 at PC 0x11FB and an OR of 0x05DC into SPR 0x86 at PC 0x1202 (BEST-EFFORT). 0x05D6 has no direct operand. Not reached: the run from PC 0x0000 does not touch the words. | unknown | [fact] psm15 run: start 0x11F7, 0x1202, 8 steps each, and start 0x0000, 2010 steps, b43-tools 2cd3711 |
| 48 | 0x05E0 + 2 x key index | W, R | Key index and algorithm block, layout keyidxblock (main.c, key_write; fw_layout.c, b43_fw_revs_ucode49) | No direct operand. Not reached: the run from PC 0x0000 stops in a HardwareWaitLoop at PC 0x1058 and does not touch the word. | unknown | [fact] listing, psm15 run: start 0x0000, 2010 steps, b43-tools 2cd3711 |
| 49 | KTP + 16 x key index | W | Key material (main.c, key_write) | The ucode uses [0x0056] plus an index as an address (row 17). | same | [inference] |
| 50 | 0x0668 + 2 x row | R/W | AMT_INFO, beamforming mark per address row, txbf only (main.c, b43_txbf_set_row) | No direct operand. | unknown | [fact] listing |
| 51 | 0x0768-0x078A | R | Watchdog sweep and six 32-bit counters, read for the bus order only (phy_ac.c, b43_phy_ac_wd_flat_sweep, wd_stats_poll_opt) | The ucode writes 0x0768/0x076A (PC 0x0829, 0x082A) and the pairs from 0x077C to 0x078A. 0x076C-0x077A have no direct operand. | unknown | [fact] listing |
| 52 | 0x078C-0x0790 | W | Station address, AC microcode (main.c, b43_shm_macaddr_set) | Read at PC 0x028B (0x0790). The psm15 run executes it at PC 0x028A as an OR into SPR 0xEA. 0x078C and 0x078E have no direct operand. Not reached: the run from PC 0x0000 does not touch the words. | unknown | [fact] psm15 run: start 0x0286, 8 steps, and start 0x0000, 2010 steps, b43-tools 2cd3711, or HIGH |
| 53 | 0x07D6-0x07E6 | R | Watchdog counters, read for the bus order only (phy_ac.c, wd_stats_poll_opt) | No direct operand. | unknown | [fact] listing |
| 54 | 0x17D2, 0x17D4 | W | 0x042B, 0x0100, no name (main.c, b43_bsinit_ac) | No direct operand. | unknown | [fact] listing |
| 55 | SCRATCH 3, 4, 6, 7 | W | CW min and max, short and long retry limits (main.c, b43_set_retry_limits, b43_wireless_core_init; phy_ac.c, b43_phy_ac_shm_readback_block) | Scratch word n is PSM register rN. The init code uses r3 as a temporary at PC 0x1080. | unknown | [inference] |
| 56 | RCMTA (address match table) | R/W | Row r is two 32-bit cells; self row 0x3F, BSSID row 0x3E (main.c, b43_amt_write) | The daily driver's memory model has the same cell layout and rows. Not reached: RCMTA is not SHM, and psm15 does not model it. | unknown | [fact] daily driver's memory model; psm15 run not possible |

## Not reached on core rev 49

These accesses exist in b43-next, but a gate keeps them off this core. The
gate is in the cited code.

- 0x0020 MAXRXFRMLEN: only in the MAC config block, which needs a layout, or
  with the N-PHY HT path (main.c, phy_ac.c b43_phy_ac_shm_mac_config_block).
- 0x00B8 CTS_DURATION: needs a layout (phy_ac.c, b43_phy_ac_cal_mac_suspend).
  The listing reads it three times and writes it once at PC 0x0EB6-0x0EBF,
  which fits the b43 meaning. [inference]
- The MAC config block and the TX fault latch: need a layout (`.shm` is NULL
  for ucode49 in fw_layout.c).
- 0x0054, 0x0022, 0x0188 (pre-AC PHY TX control words): need
  `phytxctl_shm` (main.c, b43_set_phytxctl_defaults).
- 0x0480-0x04FF rate memory: skipped for the AC-PHY (main.c,
  b43_rate_memory_init).
- 0x0088, 0x008A JSSI and 0x040C: G-PHY and N-PHY only (main.c,
  b43_calculate_link_quality, handle_irq_noise).
- 0x00E2, 0x011A, 0x010A in b43_macstat_update: N-PHY HT only.
- 0x0098-0x009E TX FIFO sizes: b43_txfifo_init_ht returns early on the AC-PHY.
- 0x0012 DTIMPER, 0x0018, 0x001A, 0x001E beacon cells, 0x00A8 MCASTCOOKIE:
  beaconing modes or the N-PHY HT path. The unknown layout of ucode49 has no
  AP, mesh or IBSS (fw.c warning). [inference]
- 0x0640, 0x064C multi-BSS cells: gated on another firmware revision (main.c,
  b43_mbss_shm).
- 0x0318 TKIP: `hw_tkip` is off for ucode49.
- 0x06E8 HT TX core table: HT-PHY only.
- SHM_HW writes in the core reset: BCM43142 only.
- debugfs: any offset, by hand.

## Patch and date values

b43-next logs "Loading firmware version 937.52608 (2009-07-75 00:00:00)" on
this core.

Cause: the offsets are right, the decode is not. b43-next reads the four
words of the ucode's version block. Ucode 937 fills words 1 to 3 with build
constants that do not use the patch, date and time encoding of the old
firmware that b43 decodes.

Evidence:

1. [fact] b43-next reads words 0-3 at bytes 0x0000-0x0006 after the ucode
   reports suspended (fw.c, b43_upload_microcode).
2. [fact] The ucode init block writes immediate constants into the first
   six SHM words, at PC 0x1077-0x107C of the listing: word 0 = 0x03A9,
   word 1 = 0xCD80, word 2 = 0x974B, word 3 = 0x0000, word 4 = 0x0000,
   word 5 = 0x1426. No other instruction touches words 0-3.
3. [fact] The core-rev-49 build writes the same four constants (PC
   0x1072-0x1075 of its listing). The daily driver also notes that the
   revision 937 is the same in the core rev 42, 48 and 49 builds. So the
   version words cannot tell these builds apart.
4. [fact] The daily driver zeroes SHM before the upload and then reads
   937, 52608 and 0x974B. The running ucode wrote them.
5. [fact] b43-next prints word 1 as a decimal patch level: 0xCD80 = 52608.
   It decodes word 2 as 2000 + bits 15:12 = 2009, month bits 11:8 = 7, day
   bits 7:0 = 0x4B = 75. It decodes word 3 = 0 as 00:00:00 (fw.c).
6. [inference] Day 75 is impossible and the time is zero. So words 2 and 3
   do not hold a date and a time in that encoding. Word 1 is not a small
   patch count, as the 2 of 784.2 is. What words 1 and 2 encode is not
   known; a 32-bit build identifier is one possibility, with no evidence for
   it.

Effect: cosmetic only, from the code. The layout choice uses the revision
word alone (fw.c, b43_fw_layout_get with fwrev). The open-source check
compares word 2 with 0xFFFF, and 0x974B passes it. The patch value goes
into `wiphy->fw_version` as "937.52608".

## Other observations

- [fact] b43-next uses rate block offset +18 for two things: b43_bsinit_ac
  writes the RTS airtime there, and b43_phy_ac_ofdm_pctl1_readback reads it
  back as OFDM_PCTL1. Which one ucode 937 uses is not known.
- [fact] b43.h names byte 0x003C twice (DEFAULTIV and WATCHDOG_8TU) and
  byte 0x00B0 twice (EXTNPHYCTL and TXBF_BLK).

## Open gaps

- 39 rows are unknown. A ucode trace or a listing read through the offset
  registers can settle the words with no direct operand.
- The rate block layout (row 43) needs a run that fills the rate pointer
  tables first, for example a lockstep run with a host op stream.

## How the rows were checked

Rows 6, 9, 10, 13, 14, 15, 20, 24, 25, 26, 30, 32, 35, 37, 38, 41, 43, 47, 48, 52 and 56 were checked by
running ucode 937 in `interpreter/psm15.py` of b43-tools, commit 2cd3711.
The blob is the core-rev-49 ucode that b43-next loads. It is stored in
little-endian 32-bit words, so each word was byte-swapped to raw-be32 first.
The blob is not in this repository. Each run starts with zero registers, zero
SPRs and zero SHM, a few instructions before the direct operand, and runs 8
steps. A wrapper of `psmlib.PSM` logs each read and write of the row's SHM
word with its PC. The same result shows with the command line:

    ./psm15.py d11ucode49-be.bin 0x0158 8

This run ends with `[0x0006] = 0xC0`, the write of row 6 at PC 0x015C. Every
instruction at a logged access was tagged HIGH, except the compares named in
the rows. A row is "not reached" when no instruction has a direct operand for
the word and the run from PC 0x0000 stops in a HardwareWaitLoop (PC 0x1058,
2010 steps) without an access. No run contradicted a row.
- The overlap of the QoS block with ucode state (row 44) is not tested on
  hardware.
