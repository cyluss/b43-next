# macOS BCM43602 init trace: release notes

## What it is

BAR0 MMIO accesses of the stock macOS driver while it brings up a BCM43602, with the values read and written. Eight init phases and one 5 GHz txgain table write, 135554 lines.

## How it was captured

- Host: MacBook Pro 2015 running Linux. The card (PCI 0000:03:00.0) was handed to a QEMU guest with VFIO.
- Guest: macOS 12.7.4 (21H1123) Recovery of this MacBook, with the stock Wi-Fi driver. `SystemVersion.plist` on the Recovery volume and `sw_vers` in the guest both give this version. The version of the Wi-Fi driver itself was not recorded.
- QEMU `vfio_region_read` and `vfio_region_write` trace events, 2026-11-28.
- Decoded with `b43trace bus.mmio2ops --format qemu-vfio` (b43-next-trace-tools) into one line per access.

## What is absent

- No Apple binary, decompiled code, firmware image or symbol name.
- No BAR2 access. The stock driver downloads an ARM offload firmware through BAR2 (about 21 million accesses). These are not in the release.
- No PCI config space access, no time stamps of the raw capture.

## Redactions

- SROM values: set to 0 (none fall inside the eight phases).
- Values that hold a 16-bit part of the card MAC address: set to 0 (none inside the eight phases).
- Lines outside the eight phases: dropped.
- `scripts/i89/redact_trace.py` makes the copy and fails if a leak is left. Check result: 0 leaks.

## Conditions

- Chip id 0xaa52 (BCM43602), D11 core rev 49, PHY rev 18, board P315.
- 2.4 GHz channel 1, 20 MHz in every phase.

## Line format

`TIME #OP cpuN SPACE.RD|WR addr=0xADDR val=0xVALUE`. SPACE is the decoded target: PHY and RAD (radio 2069) are indirect registers, REG/MAC/CC/WRAP/PCIE are core registers, OBJ is the d11 object memory.

## Phases

| phase | op span |
|---|---|
| 1 | 10116-27879 |
| 2 | 41397-58125 |
| 3 | 91486-108281 |
| 4 | 149185-165977 |
| 5 | 208386-225165 |
| 6 | 262586-279366 |
| 7 | 316787-333583 |
| 8 | 354139-370941 |
| txgain | 375173-375563: after phase 8, the 5 GHz txgain table write (PHY table 0x20, 128 cells of 3 words). It is the last table 0x20 write after phase 8 that equals the port's table. Radio writes on all three cores follow it. |

## Limits

- One capture of one card.
- Some PHY registers read different values between runs of the same driver on this card (PHY 0x321-0x336, 0x910-0x913). Treat them as not fixed.
