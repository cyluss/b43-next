# Proof: data transmit (upload)

## What was run

- Dates: 2026-12-10, six jobs.
- Device: MacBook Pro 2015 with the BCM43602.
- Test AP: 1x1 radio, channel 40 (5200 MHz), 20 MHz width, WPA2, hardware crypto.
- Test tool: iperf3 TCP upload, 3 tests per arm.

## Result

Upload in MB/s, arms with TX A-MPDU on:

| Fork commit | Arm | Upload MB/s |
|---|---|---|
| `ce08310` | Da | 7.50, 7.57, 7.28 |
| `ce08310` | Db | 7.45, 7.58, 7.49 |
| `acfb1e8` | R0P0 | 7.75, 7.66, 7.64 |
| `28bf1e2` | S0 and S1 | 7.42 to 7.75 |
| `aff868e` | L0 | 7.26, 7.52, 7.37 |
| `aff868e` | L1 | 7.69, 7.83, 7.50 |
| `950c4c6` | A0 | 7.76, 7.57, 7.72 |
| `6b8779e` | B0 | 7.77, 7.53, 7.78 |

Every upload test in these jobs finished above 7 MB/s.

## Source

Reference only: fork issue `#2`, jobs 13193, 13206, 13228, 13251, 13270 and 13296.
