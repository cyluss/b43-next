# Proof: 5 GHz, 80 MHz (partial)

## What was run

- Date: 2026-12-10.
- Device: MacBook Pro 2015 with the BCM43602.
- Fork driver commit: `ce08310`.
- Test AP: 1x1 radio, channel 40, 80 MHz width.
- Test tool: iperf3 over TCP. Download 90 s, upload 45 s, 3 times each way per arm.

## Result

| Arm | Download MB/s | Upload MB/s |
|---|---|---|
| Da: defaults | 6.55, 6.59, 5.30 (timeout) | link lost, 3 times no route |
| Db: defaults, repeat | 6.65, 6.62, 6.55 | 9.30, 9.60, 9.62 |
| S0a | 5.91, 6.21, 6.63 | 9.28, 9.25, 9.45 |
| A0a: TX A-MPDU off | 5.31, 5.26, 5.68 | 4.85, 4.84, 4.83 |

## Why the state is partial

- At 80 MHz, data goes both ways. Download is about 2.3 times the 20 MHz value on the same AP.
- Arm Da lost the link in its third download.
- Arm Db had the same settings and did not lose the link.
- Each arm ran once, so the cause of the link loss is not known.

## Source

Reference only: fork issue `#16`, job 13177.
