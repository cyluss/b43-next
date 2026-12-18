# BCM43602 feature status

This page is for owners of a MacBook Pro 2015 with the BCM43602 chip.
It shows which features of this fork work on that chip.
For install and test steps, read [testing.md](testing.md).

## How to read the table

- "works": a test or measurement in this repository shows it.
- "partial": it works, but a measurement shows a known gap.
- "does not work": a test shows that it fails.
- "not checked": no test or measurement exists yet.

A job number is a test run on the MacBook. The issue or PR named in the proof holds the result.

## Feature status

| Area | Feature | State | Date | Proof |
|---|---|---|---|---|
| Device detection | Probe of the chip (core rev 49) | works | 2026-12-09 | #1 (job 13059) |
| Firmware | Load of the microcode and start of the chip | works | 2026-12-09 | #1 (job 13059), [shm-ucode937.md](shm-ucode937.md) |
| Band, channel, width | 5 GHz, 20 MHz | works | 2026-12-10 | #2 (jobs 13193, 13206) |
| Band, channel, width | 5 GHz, 80 MHz | partial | 2026-12-10 | #16 (job 13177: link lost in 1 of 2 arms) |
| Band, channel, width | 5 GHz, 40 MHz | not checked | - | - |
| Band, channel, width | 2.4 GHz | not checked | - | - |
| Transmit | Data transmit (upload) | works | 2026-12-10 | #2 (7.3 to 7.8 MB/s at 20 MHz, 6 jobs) |
| Transmit | TX A-MPDU aggregation | works | 2026-12-10 | #16, #17 (job 13193: upload 3.4 to 7.5 MB/s) |
| Transmit | TX power control from SROM | partial | 2026-12-10 | #14, #15, #2 (fixed index needed in some runs) |
| Transmit | TX A-MSDU | does not work | 2026-12-10 | #22 (jobs 13270, 13296: none built) |
| Receive | Data receive (download) | partial | 2026-12-10 | #1, #22 (download about 40 % of upload at 20 MHz) |
| Receive | RX A-MPDU (block ack session) | works | 2026-12-10 | #22 (jobs 13251, 13347) |
| Receive | RX rate report (VHT MCS) | works | 2026-12-10 | #35, #36 (job 13332) |
| Association and security | Join to a WPA2 AP | works | 2026-12-10 | #2 (status 2026-12-10) |
| Association and security | Hardware crypto (WPA2 keys in the chip) | works | 2026-12-09 | #1 (jobs 13029, 13040) |
| Association and security | Software crypto, WPA3, open network | not checked | - | - |
| Power | Power save and suspend/resume | not checked | - | - |
| Power | PMU resource masks | partial | 2026-12-11 | #3, #12, #13, #61 (log fix only, no power measurement) |
| Diagnostics | Per-second RX counters | works | 2026-12-10 | #111 (job 13228) |
| Diagnostics | Monitor mode and scan | not checked | - | - |

## Trace match against macOS

The fork driver register writes were compared with the macOS VFIO trace.
That trace is public in `aleferri/b43-next-traces`.
The comparison has 227 registers. A "-" means the register is not in that stage.

| Stage | Equal | Equal in written bits | Different | Not written by the fork |
|---|---|---|---|---|
| init | 61 | 8 | 58 | 88 |
| 2.4 GHz ch6, 20 MHz | 65 | 8 | 36 | 95 |
| 5 GHz ch36, 40 MHz | 28 | 1 | 100 | 94 |
| 5 GHz ch36, 80 MHz | 53 | 3 | 55 | 91 |
| 5 GHz ch149, 80 MHz | 53 | 3 | 55 | 91 |

Source: job 15722 (scope.tsv). See [trace-method.md](trace-method.md) for the capture method.
