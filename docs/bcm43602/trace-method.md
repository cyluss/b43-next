# BCM43602 bus capture method

This document describes how this fork records the stock macOS driver at the bus.
It describes only what the existing captures and tools show.
Items that the captures do not record are listed at the end.

## 1. Environment

All hardware work for this fork, captures included, runs on one Apple laptop.
macOS runs only on this laptop, as a guest of its own Linux host.

| item | value |
|---|---|
| model | MacBook Pro (Retina, 13-inch, Early 2015), model identifier `MacBookPro12,1` |
| CPU | Intel Core i5-5257U, 2.7 GHz, 2 cores |
| memory | 8 GB |
| Wi-Fi card | the laptop's built-in BCM43602 (802.11ac, 3x3), core rev 49, PHY rev 18, radio 2069 |
| host OS | Arch Linux with KVM |
| guest OS | macOS 12 Recovery, from the Recovery volume of this laptop |
| guest count | one guest at a time |

- The macOS image is the Recovery system that came with this laptop. It is not copied to another machine.
- No macOS image, vendor driver file, or vendor firmware is in this tree or is given out from it.
- The guest runs only to record the stock driver at the bus. Its disks are read only (`snapshot=on`).

## 2. Setup

- The host is the laptop of section 1.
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

## 3. What QEMU records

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

## 4. Output format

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

## 5. Limits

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

## 6. How to repeat a capture

1. Build QEMU with `--enable-kvm --enable-trace-backends=log` for `x86_64-softmmu`.
2. Bind the card to `vfio-pci`.
3. Write the event list file with the five events in section 3.
4. Start the guest with `x-no-mmap=on`, `-msg timestamp=on` and the `-trace` option.
5. Let the guest driver bring up the card.
   To capture a channel switch, scan, join or traffic, do that action in the guest.
6. Stop the guest from the QEMU monitor.
7. Rename the log with the time of the run, then compress it.
8. Return the card to the host driver, or reboot the host.

Passing the card to the guest is a hardware action.
Do it only with the approval that the project rules require.

## 7. Captures that exist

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

## 8. Over-the-air measurement

The bus capture shows what the stock driver writes.
The over-the-air measurement shows what each driver does on a real link.
Every change to the fork is judged by this measurement, not by the bus capture alone.

### 8.1 Layout

| part | what it is |
|---|---|
| device under test | the laptop of section 1, its BCM43602 as a station |
| test AP | a separate small PC. Its onboard 1x1 Broadcom radio runs `hostapd` on 5 GHz channel 40, 20 MHz. It also runs an `iperf3` server. |
| monitor | a second small PC. Its onboard 1x1 Broadcom radio is in monitor mode on the same channel and width. |
| control | wired Ethernet to each part. Jobs start and collect results over this wire, not over the test link. |

The test AP and the monitor are separate from the device under test.
Their radios stay on one fixed channel during a run.

### 8.2 One run

1. The run loads the reference driver, joins the test AP, and measures it.
2. The run loads the fork driver, joins the same AP, and measures it.
3. The run gives the card back to the reference driver at the end.

Each driver gets the same steps:

- ping of the AP at four payload sizes;
- three `iperf3` downloads (AP to device, default 30 s) and three uploads (device to AP, default 10 s);
- once per second during each transfer: the AP's station counters for this device (bit rates, retries, failures), and the device's own station view;
- during each transfer: a monitor capture of the same time span.

Both drivers run in the same job, against the same AP, minutes apart.
A result counts only as a pair: the fork against the reference driver of the same job.

### 8.3 Monitor capture

- The capture runs on the monitor PC. The raw capture never leaves it.
- A small program on the monitor PC reduces the capture to one line per transfer: frame counts per direction, retry-bit share, BlockAck and BlockAckReq counts and MPDUs per BlockAck, RTS, CTS and ACK counts, sequence gaps, mean frame length.
- Only that line comes back. Station addresses are not printed.
- The monitor radio is 1x1 and misses some frames. Shares from it are lower bounds of what was in the air, not exact air values.

### 8.4 Arrival checks

A setting counts as applied only when the device or the air shows it:
a register read back from the chip, a counter on the AP, or a frame in the monitor capture.
A run where the setting did not arrive is marked invalid.

## 9. What is not covered here

- The value-by-value match of fork comments against captures: see `provenance.md`.
- New measurements: they get their own issues.
