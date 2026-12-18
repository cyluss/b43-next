# Proof: per-second RX counters

## What was run

- Date: 2026-12-10.
- Device: MacBook Pro 2015 with the BCM43602.
- Fork driver commit: `28bf1e2`.
- Test AP: 1x1 radio, channel 40 (5200 MHz), 20 MHz width.
- Test tool: iperf3 over TCP, 3 downloads and 3 uploads per arm.
- Arm S0 has the counters off. Arm S1 has the counters on.

## Result

- Arm S1 logged 210 tick lines. Arm S0 logged none.
- Both arms: download 2.82 to 2.92 MB/s, upload 7.42 to 7.75 MB/s. The counters cost no measurable throughput.

Counters in arm S1 during about 60 s of download:

| Counter | Per second | Total change |
|---|---|---|
| rx_frame_count | about 2100 | 60146 to 186132 |
| rx_bytes | about 3.25 MB | 92.7 to 287.7 MB |
| rx_irq_count | about 2100 | same as frames, within 0.2 % |
| rx_desc_uflow_count | 0 | 0 |
| rx_fcs_fail_count | 0 | 0 |
| rx_drop_count | 0 | 0 |
| rx_ring_used_max_count | 1 to 16 | - |

## Source

Reference only: fork issue `#22` and PR `#111`, job 13228.
