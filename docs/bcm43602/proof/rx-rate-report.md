# Proof: RX rate report (VHT MCS)

## What was run

- Date: 2026-12-10.
- Device: MacBook Pro 2015 with the BCM43602.
- Fork driver commit: `1875450`.
- Test AP: 1x1 radio, channel 40 (5200 MHz), 20 MHz width.
- Test tool: iperf3 over TCP, 3 downloads of 30 s.

## Result

- Before the fix, 94 % of data frames decoded as VHT MCS0.
- Frames with zero SIG bytes: 183268 of 201972 in the run (91 %).
- Every zero SIG frame got the kept SIG. The reuse counter equals the zero SIG counter on 163 of 163 ticks.
- No frame fell back to the legacy rate.
- DUT receive bitrate (median per download): 28.9, 33.95 and 27.45 Mbit/s.
- Before the fix, the DUT reported 6.5 Mbit/s (MCS0).
- AP transmit bitrate in the same downloads: 39, 39 and 43.3 Mbit/s.

## Source

Reference only: fork issue `#35` and PR `#36`, job 13332.
