# Proof: TX power control from SROM (partial)

## What was run

- Dates: 2026-12-09 and 2026-12-10.
- Device: MacBook Pro 2015 with the BCM43602.
- Test AP: a 5 GHz AP, 2x2, before the 1x1 test AP.
- Test tool: iperf3 over TCP, 3 tests each way per arm.
- Run A: fork commit `bffb763`. Arm R uses the TSSI tables built from the SROM rev 12 data. Arm D sets `bcm43602_est_pwr_r12=0` and uses the old path.
- Run B: fork commit `38db3bb`. Same arms as run A, now with upload.
- Run C: fork commit `c3d3847`. Arm B sets a fixed per-core power index with `bcm43602_txpwr_idx`.

## Result

Run A. The tables read back from the chip match the values computed from the SROM. The check used 5 table entries per core on channels 36 and 40.

Run B:

| Arm | Download MB/s | Upload MB/s |
|---|---|---|
| R1 (SROM tables) | 10.2, 10.1, 10.2 | 0.70, 1.27, 0.99 |
| D1 (old path) | 7.14, 4.34, 7.19 | 0.00, 0.01, 0.01 |
| R2 (SROM tables) | 10.1, 9.93, 10.2 | 1.27, 0.73, 0.79 |
| D2 (old path) | 6.81, 7.65, 7.14 | 0.00, 0.02, 0.02 |

Run C:

| Arm | Upload MB/s | Download MB/s |
|---|---|---|
| B1 (fixed index) | 3.85, 4.35, 3.75 | 11.2, 11.1, 11.3 |
| B2 (fixed index) | 2.99, 3.79, 3.40 | 11.0, 11.0, 11.0 |

## Why the state is partial

- The SROM tables arrive at the chip and raise upload from about 0 to about 1 MB/s.
- On that AP, upload reached 3.0 to 4.6 MB/s only with a fixed power index.
- On the later 1x1 test AP, upload is above 7 MB/s with no fixed index. Read [data-transmit.md](data-transmit.md).
- No single change is known as the fix. No check on a 2-chain chip was done.

## Source

Reference only: fork issues `#2` and `#14`, PR `#15`, jobs 13126, 13131 and 13116.
