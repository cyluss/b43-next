# Proof: 5 GHz, 20 MHz

## What was run

- Date: 2026-12-10.
- Device: MacBook Pro 2015 with the BCM43602.
- Test AP: 1x1 radio, channel 40 (5200 MHz), 20 MHz width, WPA2.
- Test tool: iperf3 over TCP. Download 90 s, upload 45 s, 3 times each way per arm.
- Run A: fork commit `ce08310`, 4 arms.
- Run B: fork commit `acfb1e8`, 4 arms.

## Result

Run A. Every ping size passed 5 of 5 in every arm.

| Arm | Download MB/s | Upload MB/s |
|---|---|---|
| Da | 2.90, 2.90, 2.86 | 7.50, 7.57, 7.28 |
| S0a | 2.69, 2.91, 2.90 | 7.33, 7.05, 7.41 |
| A0a (TX A-MPDU off) | 2.57, 2.59, 2.61 | 3.43, 3.43, 3.44 |
| Db | 2.92, 2.92, 2.86 | 7.45, 7.58, 7.49 |

Run B:

| Arm | Download MB/s | Upload MB/s |
|---|---|---|
| R0P0 | 2.86, 2.94, 2.86 | 7.75, 7.66, 7.64 |
| R1P0 | 2.82, 2.88, 2.85 | 7.72, 7.73, 7.49 |
| R0P1 | 2.81, 2.85, 2.87 | 7.64, 7.56, 7.61 |
| R1P1 | 2.85, 2.88, 2.85 | 7.67, 7.70, 7.43 |

All 48 tests in the two runs finished.

## Source

Reference only: fork issue `#2` and `#16`, jobs 13193 and 13206.
