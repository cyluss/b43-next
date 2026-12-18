# Proof: join to a WPA2 AP

## What was run

- Date: 2026-12-10.
- Device: MacBook Pro 2015 with the BCM43602.
- Fork driver commit: `ce08310`.
- Test AP: 1x1 radio, channel 40 (5200 MHz), 20 MHz width, WPA2, hardware crypto.
- The job joined the AP, sent pings of 4 sizes, and ran iperf3 over TCP.

## Result

Summary lines of arm Db:

```
station_join_exit            0
associated                   yes
freq_mhz                     5200
ping_transmitted             5
ping_received                5
```

- Every ping size passed 5 of 5 in all 4 arms.
- Download: 2.92, 2.92 and 2.86 MB/s.
- Upload: 7.45, 7.58 and 7.49 MB/s.

## Source

Reference only: fork issue `#2`, job 13193.
