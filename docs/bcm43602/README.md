# BCM43602 feature status

This page is for owners of a MacBook Pro 2015 with the BCM43602 chip.
It shows which features of this fork work on that chip.
For install and test steps, read [testing.md](testing.md).
For the module parameters, read [module-parameters.md](module-parameters.md).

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

The match rates leave out time-dependent values.
A value is time-dependent when it changes between macOS samples of one stage. It is then left out of every stage.
A calibration result that is the same in all samples stays in the rate.

- Register match rate, in time: (equal + equal in written bits) / those registers.
  It counts only the writes before the first MAC enable.
- Register match rate, with late: adds the registers that the fork writes with the same value after that point.
- Table match rate: equal cells / those cells.

Speed is the median of the iperf3 TCP results in the proof files, in MB/s.
The 80 MHz speed was measured with primary channel 40, in the same 36-48 block as the ch36 stage.

| Stage | Register match rate, in time | Register match rate, with late | Table match rate | Download MB/s | Upload MB/s |
|---|---|---|---|---|---|
| init | 324/445 = 72.8% | 340/445 = 76.4% | 997/1174 = 84.9% | - | - |
| 2.4 GHz ch6, 20 MHz | 342/453 = 75.5% | 361/453 = 79.7% | 1050/1582 = 66.4% | not measured | not measured |
| 5 GHz ch36, 40 MHz (one sample, reference only) | 299/453 = 66.0% | 318/453 = 70.2% | 1178/1582 = 74.5% | not measured | not measured |
| 5 GHz ch36, 80 MHz | 329/453 = 72.6% | 348/453 = 76.8% | 1191/1585 = 75.1% | 6.6 | 9.5 |
| 5 GHz ch149, 80 MHz | 329/453 = 72.6% | 348/453 = 76.8% | 1187/1585 = 74.9% | not measured | not measured |
| 5 GHz ch40, 20 MHz (no trace stage) | - | - | - | 2.9 | 7.5 |

The table match rate is the same with and without late writes.

Sources: trace match job 16692 (fork commit `77b4052`), [5ghz-80mhz.md](proof/5ghz-80mhz.md) arm Db, [5ghz-20mhz.md](proof/5ghz-20mhz.md) run A arm Da.
