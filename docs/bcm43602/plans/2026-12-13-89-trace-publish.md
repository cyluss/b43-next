# #89: redacted macOS MMIO trace with values

User decision 2026-12-13 (claude-arch window): "레지스터 값까지", then "승인" for the method below.

## Source

- Raw capture: `~/qemu-macos/vfio-trace.log` on mbp (2026-11-28). It stays on mbp.
- It holds 21,031,641 BAR2 (`region2`) accesses: ARM firmware download and firmware RAM. These never leave mbp.
- Decoded ops (`b43trace bus.mmio2ops --format qemu-vfio`) hold BAR0 only. Line kinds in the decoded file: PHY 909954, REG 392697, OBJ 123754, CC 93603, RAD 57801, WRAP 34547, PCIE 3342, PCICFG 2821, MAC 1985, SROM 512, CORE 326, EROM 94.

## Release

The release is the decoded ops of the eight init phases only (op spans of `docs/bcm43602/plans/2026-12-13-86-radio-grid.md`), plus a notes file.

## Redaction rules

1. SROM lines: value set to 0 (all 512 lines; SROM holds MAC words 72-74 and board calibration).
2. MAC address: any 16-bit or 32-bit value that equals a part of the card MAC, in any kind, value set to 0. The MAC is read on mbp from SROM and is never printed.
3. PCICFG lines: dropped (subsystem ids and BAR addresses are host facts, not chip init).
4. Lines outside the eight phases: dropped.

## Check (fails the job)

- No `region2`, no PCICFG line.
- No SROM line with a value other than 0.
- No value that equals a part of the card MAC.
- Line count of each phase equals the count of the same span in the source.

## Notes file

Capture method, what is absent (no Apple binary, decompiled code, firmware, symbols), redactions, conditions (2.4 GHz ch1 20 MHz, Recovery version, board, chip id 0xaa52, core rev 49, phyrev 18), phase table, line format and decoder commit, limits (one capture, run-to-run noisy PHY 0x321-0x336 and 0x910-0x913).
