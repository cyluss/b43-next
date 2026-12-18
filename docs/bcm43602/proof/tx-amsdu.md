# Proof: TX A-MSDU (does not work)

## What was run

- Date: 2026-12-10.
- Device: MacBook Pro 2015 with the BCM43602.
- Test AP: 1x1 radio, channel 40 (5200 MHz), 20 MHz width.
- Test tool: iperf3 over TCP, 3 tests each way per arm. The driver logged a TX A-MSDU counter each tick.
- Run A: fork commit `950c4c6`, arms with the A-MSDU size gate set or off.
- Run B: fork commit `6b8779e`, `bcm43602_tx_amsdu_min_bytes=0` in both arms.

## Result

Run A:

| Arm | Download MB/s | Upload MB/s | Ticks with no A-MSDU built |
|---|---|---|---|
| A1 | 2.91, 2.90, 2.90 | 7.48, 7.71, 7.62 | 181 of 181 |
| A2 | 2.82, 2.89, 3.04 | 7.63, 7.61, 7.63 | 181 of 181 |

Run B, TX block ack session line:

```
tid=0 amsdu=0 buf_size=32 max_amsdu_len=3895 max_rc_amsdu_len=1
```

In run B, no tick shows an A-MSDU in either arm.

## Why the state is does not work

- No TX A-MSDU was built in any tick of the two runs.
- The AP sets the A-MSDU bit to 0 in its block ack answer.
- The fork rate control sets `max_rc_amsdu_len` to 1. Then mac80211 also builds no A-MSDU outside a block ack session.

## Source

Reference only: fork issue `#22`, jobs 13270 and 13296.
