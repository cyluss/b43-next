# macOS BCM43602 trace against upstream BCM4360 cold-2g6, per step

Issue #91. Counts and register keys only. No register value is in this file.

## Inputs

- Upstream: `bcm4360-rev3/r7000/traces/mmio-cold-2g6/cold-2g6-ops.txt.gz` in the traces repo. R7000 router, wl, BCM4360 rev 3, 2.4 GHz channel 6.
- macOS: the eight init phases of the macOS BCM43602 trace (`macos-trace-release-notes.md`), 2.4 GHz channel 1.
- `cold-2g20` and `sta-2g20` have no ops file (only `.txt.gz` logs), so they are not used.

## Method

- Script: `scripts/i91/match_upstream.py`. Tests: `scripts/i91/test_match_upstream.py`.
- Both formats parse to one key (space, address). Upstream uses `off=`, macOS uses `addr=` (SROM `word=`).
- The upstream capture is split at its MARK lines. A label is byte-swapped per 32-bit word. The empty label is `up` (its word starts with two NUL bytes). Steps: cold-2g6 (`wl ap 1`), chanspec (`wl chanspec 6`), up (`wl up`), ssid, bss- (`wl bss up`), beaconin (`off`), done.
- Per step and macOS phase, only writes count. A register is "written" if the side writes it at least once in the range.
- Columns: upstream written; both (written on both sides); same last value (of "both", the last written value is equal); upstream only; macOS only (only spaces that upstream also writes: REG, PHY, RAD, OBJ, WRAP); share % = both / upstream written.
- Space groups: REG, PHY, RAD, other (OBJ, WRAP).

## Mapping

One macOS phase is one full bring-up of the card to an operating channel. The upstream capture does not trace attach (`insmod wl` is before the trap), so the attach-time PHY and radio init is not in it. Each macOS phase is therefore compared with every upstream step, and with the joined bring-up steps cold-2g6..up. The row "all" joins every upstream step. Phase 1 (p1) is the main column. The cold-2g6..up row is repeated for p2-p8 to show stability.

## Result

| upstream step | macOS phase | space | upstream written | both | same last value | upstream only | macOS only | share % |
|---|---|---|---|---|---|---|---|---|
| cold-2g6 | p1 | REG | 4 | 3 | 0 | 1 | 143 | 75.0 |
| chanspec | p1 | REG | 4 | 3 | 0 | 1 | 143 | 75.0 |
| up | p1 | REG | 6 | 5 | 2 | 1 | 141 | 83.3 |
| up | p1 | PHY | 47 | 46 | 43 | 1 | 298 | 97.9 |
| up | p1 | RAD | 21 | 21 | 12 | 0 | 157 | 100.0 |
| up | p1 | other | 6 | 0 | 0 | 6 | 737 | 0.0 |
| ssid | p1 | REG | 20 | 17 | 3 | 3 | 129 | 85.0 |
| ssid | p1 | PHY | 233 | 193 | 124 | 40 | 151 | 82.8 |
| ssid | p1 | RAD | 113 | 86 | 55 | 27 | 92 | 76.1 |
| ssid | p1 | other | 182 | 28 | 2 | 154 | 711 | 15.4 |
| bss- | p1 | REG | 9 | 7 | 2 | 2 | 139 | 77.8 |
| bss- | p1 | PHY | 65 | 62 | 43 | 3 | 282 | 95.4 |
| bss- | p1 | RAD | 21 | 21 | 12 | 0 | 157 | 100.0 |
| bss- | p1 | other | 63 | 7 | 0 | 56 | 730 | 11.1 |
| all | p1 | REG | 23 | 18 | 3 | 5 | 128 | 78.3 |
| all | p1 | PHY | 236 | 193 | 120 | 43 | 151 | 81.8 |
| all | p1 | RAD | 128 | 101 | 67 | 27 | 77 | 78.9 |
| all | p1 | other | 182 | 28 | 2 | 154 | 711 | 15.4 |

Rows with zero upstream writes are left out (cold-2g6 and chanspec PHY/RAD/other, beaconin). cold-2g6..up equals the "up" row plus the REG writes of cold-2g6 and chanspec, which are the same registers: REG 6/5/2, PHY 47/46/43, RAD 21/21/12, other 6/0/0. In p2-p8 these counts are the same as in p1. Only "other / macOS only" changes (737 in p1, 848 in p2-p8).

## Findings

- Most upstream PHY and radio writes are also written by macOS: 82 % of PHY, 79 % of RAD over the whole capture, 98-100 % in `up` and `bss up`.
- The same last value is less common: 120 of 193 shared PHY registers, 67 of 101 shared radio registers. Channel 6 against channel 1 explains part of this (not checked per register).
- `ssid` holds the largest upstream PHY/radio block (233 PHY, 113 RAD). On the router this is where the PHY is first fully initialized. macOS does the same work in each phase.
- OBJ/WRAP match little (15 %). Object memory layout depends on the ucode and core revision.

## Limits

- Different chips: BCM4360 rev 3 against BCM43602 (D11 rev 49). Shared addresses do not prove the same function.
- Channel 6 against channel 1. Channel-dependent values are expected to differ.
- Router wl (AP mode) against the macOS driver (station bring-up).
- The upstream attach is not traced. Init that wl does at attach is missing from upstream counts.
- Writes only. Read-modify-write masks and table port writes are counted as plain register writes.
- One capture on each side.

## Rerun

```
uv run scripts/i91/match_upstream.py TRACES/bcm4360-rev3/r7000/traces/mmio-cold-2g6/cold-2g6-ops.txt.gz \
  --mac MAC_OPS --phase 10116:27879 --phase 41397:58125 --phase 91486:108281 \
  --phase 149185:165977 --phase 208386:225165 --phase 262586:279366 \
  --phase 316787:333583 --phase 354139:370941 --out FILE
```
