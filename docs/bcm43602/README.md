# BCM43602 feature status

This page is for owners of a MacBook Pro 2015 with the BCM43602 chip.
It shows which features of this fork work on that chip.
For install and test steps, read [testing.md](testing.md).

## How to read the table

- "works": a test or measurement in this repository shows it.
- "partial": it works, but a measurement shows a known gap.
- "does not work": a test shows that it fails.
- "not checked": no test or measurement exists yet.

Each proof link opens a text file in this repository.
The file gives the setup, the date and the result lines of the test.

## Feature status

| Area | Feature | State | Date | Proof |
|---|---|---|---|---|
| Device detection | Probe of the chip (core rev 49) | works | 2026-12-09 | [proof](proof/chip-probe.md) |
| Firmware | Load of the microcode and start of the chip | works | 2026-12-09 | [proof](proof/firmware-load.md) |
| Band, channel, width | 5 GHz, 20 MHz | works | 2026-12-10 | [proof](proof/5ghz-20mhz.md) |
| Band, channel, width | 5 GHz, 80 MHz | partial | 2026-12-10 | [proof](proof/5ghz-80mhz.md) |
| Band, channel, width | 5 GHz, 40 MHz | not checked | - | - |
| Band, channel, width | 2.4 GHz | not checked | - | - |
| Transmit | Data transmit (upload) | works | 2026-12-10 | [proof](proof/data-transmit.md) |
| Transmit | TX A-MPDU aggregation | works | 2026-12-10 | [proof](proof/tx-ampdu.md) |
| Transmit | TX power control from SROM | partial | 2026-12-10 | [proof](proof/tx-power-control.md) |
| Transmit | TX A-MSDU | does not work | 2026-12-10 | [proof](proof/tx-amsdu.md) |
| Receive | Data receive (download) | partial | 2026-12-10 | [proof](proof/data-receive.md) |
| Receive | RX A-MPDU (block ack session) | works | 2026-12-10 | [proof](proof/rx-ampdu.md) |
| Receive | RX rate report (VHT MCS) | works | 2026-12-10 | [proof](proof/rx-rate-report.md) |
| Association and security | Join to a WPA2 AP | works | 2026-12-10 | [proof](proof/wpa2-join.md) |
| Association and security | Hardware crypto (WPA2 keys in the chip) | works | 2026-12-09 | [proof](proof/hardware-crypto.md) |
| Association and security | Software crypto, WPA3, open network | not checked | - | - |
| Power | Power save and suspend/resume | not checked | - | - |
| Power | PMU resource masks | partial | 2026-12-11 | [proof](proof/pmu-resource-masks.md) |
| Diagnostics | Per-second RX counters | works | 2026-12-10 | [proof](proof/rx-counters.md) |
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

Source: [trace-match.md](proof/trace-match.md). See [trace-method.md](trace-method.md) for the capture method.

### Match rate and measured speed

The match rates use every register and table cell that has the same value in every macOS sample of the stage.

- Register match rate, in time: (equal + equal in written bits) / those registers.
  It counts only the writes before the first MAC enable.
- Register match rate, with late: adds the registers that the fork writes with the same value after that point.
- Table match rate: equal cells / those cells.

Speed is the median of the iperf3 TCP results in the proof files, in MB/s.
The 80 MHz speed was measured with primary channel 40, in the same 36-48 block as the ch36 stage.

| Stage | Register match rate, in time | Register match rate, with late | Table match rate | Download MB/s | Upload MB/s |
|---|---|---|---|---|---|
| init | 362/508 = 71.3% | 378/508 = 74.4% | 1006/1183 = 85.0% | - | - |
| 2.4 GHz ch6, 20 MHz | 373/504 = 74.0% | 395/504 = 78.4% | 1062/1594 = 66.6% | not measured | not measured |
| 5 GHz ch36, 40 MHz | 335/529 = 63.3% | 357/529 = 67.5% | 1259/1666 = 75.6% | not measured | not measured |
| 5 GHz ch36, 80 MHz | 340/486 = 70.0% | 359/486 = 73.9% | 1263/1660 = 76.1% | 6.6 | 9.5 |
| 5 GHz ch149, 80 MHz | 336/482 = 69.7% | 355/482 = 73.7% | 1256/1660 = 75.7% | not measured | not measured |
| 5 GHz ch40, 20 MHz (no trace stage) | - | - | - | 2.9 | 7.5 |

The table match rate is the same with and without late writes.

Sources: trace match jobs 16213 (fork commit `66b402f`) and 16486 (late registers, same in-time rates), [5ghz-80mhz.md](proof/5ghz-80mhz.md) arm Db, [5ghz-20mhz.md](proof/5ghz-20mhz.md) run A arm Da.
