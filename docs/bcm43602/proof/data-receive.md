# Proof: data receive (download) (partial)

## What was run

- Date: 2026-12-10.
- Device: MacBook Pro 2015 with the BCM43602.
- Test AP: 1x1 radio, channel 40 (5200 MHz), 20 MHz width.
- Test tool: iperf3 over TCP. Download 90 s, upload 45 s, 3 times each way per arm.
- Run A: fork commit `ce08310`.
- Run B: fork commit `28bf1e2`, with per-second RX counters on.

## Result

Run A:

| Arm | Download MB/s | Upload MB/s |
|---|---|---|
| Da | 2.90, 2.90, 2.86 | 7.50, 7.57, 7.28 |
| Db | 2.92, 2.92, 2.86 | 7.45, 7.58, 7.49 |

Run B, RX counters during about 60 s of download:

| Counter | Per second |
|---|---|
| rx_frame_count | about 2100 |
| rx_bytes | about 3.25 MB |
| rx_desc_uflow_count | 0 |
| rx_fcs_fail_count | 0 |
| rx_drop_count | 0 |

A later job read the AP station counters. The AP sent to the DUT at about 39 Mbit/s. That is MCS4, 1 stream, 20 MHz.

## Why the state is partial

- Download works in every test.
- Download is about 40 % of upload on the same AP.
- The host side drops no frames. The limit is the rate that the AP selects for the DUT.
- The cause of that rate is not known.

## Source

Reference only: fork issues `#2` and `#22`, jobs 13193, 13228 and 13321.
