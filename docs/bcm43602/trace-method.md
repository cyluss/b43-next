# BCM43602 bus capture method

This document describes how this fork records the stock macOS driver at the bus.
It describes only what the existing captures and tools show.
Items that the captures do not record are listed at the end.

## 1. Setup

- The host is the laptop that carries the BCM43602 card.
- The host runs Linux with KVM.
- The card is unbound from its Linux driver and bound to `vfio-pci`.
- QEMU starts a macOS Recovery system as the guest.
  The Recovery image comes from the same laptop.
- The card is given to the guest with `-device vfio-pci,host=<card address>,x-no-mmap=on`.
- The stock macOS driver in the guest finds the card and runs as on real hardware.
- All guest disks use `snapshot=on`. The guest writes nothing back to disk.

`x-no-mmap=on` is the key option.
Without it, the guest maps the BARs directly and QEMU sees no access.
With it, every BAR read and write exits to QEMU, and QEMU can log it.

## 2. What QEMU records

QEMU is built with the `log` trace backend.
The trace event list has these events:

| event | records |
|---|---|
| `vfio_region_read` | BAR read: region, offset, width, value |
| `vfio_region_write` | BAR write: region, offset, value, width |
| `vfio_pci_read_config` | PCI config read: offset, width, value |
| `vfio_pci_write_config` | PCI config write: offset, value, width |
| `vfio_region_mmaps_set_enabled` | BAR mapping state changes |

The command line adds:

```
-msg timestamp=on
-trace events=<event list file>,file=<trace log>
```

`-msg timestamp=on` puts a UTC time with microseconds in front of each line.
The time is the time at which the host handled the VM exit.
It is not the time at which the chip saw the access.

An optional QEMU patch adds one more event in front of each BAR access.
It records the guest instruction pointer and a short return-address chain.
This lets a reader group accesses by call chain.
The tools print the chain as addresses or as anonymized names only.
This document does not use that event as evidence of any value.

## 3. Output format

The trace is a text file, one line per event. Examples of the line form:

```
<UTC time> vfio_region_write  (<card>:region0+0x3fc, <value>, <width>)
<UTC time> vfio_region_read  (<card>:region2+0x203fc0, <width>) <value>
vfio_pci_write_config  (<card>, @0x4, <value>, len=0x2)
```

- `region0` is BAR0, the core register window.
- `region2` is BAR2, the chip memory window.
- PHY and radio accesses appear as BAR0 writes to the indirect address and data registers.
  A decoder turns these pairs into PHY or radio register operations.
  A 32-bit write to the PHY address register carries the address in the low 16 bits and the value in the high 16 bits.
  A decoder that reads only 16-bit writes misses these accesses.
- Table writes appear as writes to the table address register and the table data ports.

Logs are compressed with zstd after a run.
A typical run is 10 to 140 MB compressed.
The traces stay outside this tree.

## 4. Limits

- Timing: each access costs at least about 16 us of VM exit.
  The trace cannot time events shorter than that.
- DMA: the chip reads and writes guest memory directly.
  The bus trace does not contain DMA descriptors or frame buffers.
  A DMA value is evidence only if it was read from guest memory by another means.
- Device-internal state: the trace shows what the driver writes and reads.
  It does not show writes that the microcode makes.
- Reset: a chip or radio reset that the driver does through a path outside the BAR windows is not visible.
- Coverage: a capture holds only the channels and modes that the guest used in that run.
  For example, the existing captures have no 40 MHz pass.

## 5. How to repeat a capture

1. Build QEMU with `--enable-kvm --enable-trace-backends=log` for `x86_64-softmmu`.
2. Bind the card to `vfio-pci`.
3. Write the event list file with the five events in section 2.
4. Start the guest with `x-no-mmap=on`, `-msg timestamp=on` and the `-trace` option.
5. Let the guest driver bring up the card.
   To capture a channel switch, scan, join or traffic, do that action in the guest.
6. Stop the guest from the QEMU monitor.
7. Rename the log with the time of the run, then compress it.
8. Return the card to the host driver, or reboot the host.

Passing the card to the guest is a hardware action.
Do it only with the approval that the project rules require.

## 6. Captures that exist

The captures were made between 2026-10-03 and 2026-11-28.
They are kept outside this tree.
On 2026-12-10 they were still on disk.

| date | content |
|---|---|
| 2026-10-03 to 2026-10-09 | first bring-up, scan and join attempts (about 30 logs) |
| 2026-10-05 | one bring-up converted to an SQLite table, one row per access |
| 2026-10-17 | Wi-Fi off and on, and a join, with guest serial logs and markers |
| 2026-11-11 | bring-up, channel switches and TX A-MPDU load |
| 2026-11-16 | short logs per phase: boot, idle, associate, download, upload |
| 2026-11-28 | long bring-up and traffic run (about 2.5 GB, not compressed) |

All of them record BAR and PCI config accesses.
None of them records DMA content.

## 7. What is not covered here

- The value-by-value match of fork comments against captures: see `provenance.md`.
- New measurements: they get their own issues.
