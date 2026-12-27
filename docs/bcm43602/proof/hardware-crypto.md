# Proof: hardware crypto (WPA2 keys in the chip)

## What was run

- Date: 2026-12-09.
- Device: MacBook Pro 2015 with the BCM43602.
- Run A: a 2x2 grid on a WPA2 AP at 5745 MHz. One factor is hardware or software keys (`nohwcrypt=0` or `1`). The other factor is the RX trailer cut on or off. The test tool reported mean throughput for 3 tests per arm.
- Run B: fork commit `f07905c`, hardware keys (`nohwcrypt=0`). The job joined the 5 GHz test AP at 5200 MHz and ran three 20 s TCP downloads with iperf3.

## Result

Run A, arm with hardware keys and the RX trailer cut:

```
nohwcrypt=0
associated                   yes
ping_transmitted             5
ping_received                5
fork 1 rc=0 "mbps_mean": 11.982 "verdict": "OK"
fork 2 rc=0 "mbps_mean": 12.545 "verdict": "OK"
fork 3 rc=0 "mbps_mean": 12.266 "verdict": "OK"
```

The arms without the RX trailer cut failed with both key modes.

Run B:

```
nohwcrypt=0
associated                   yes
ping_received                5
fork 1 rc=0 7.87 MBytes/sec
fork 2 rc=0 7.63 MBytes/sec
fork 3 rc=0 7.96 MBytes/sec
```

All later runs on the test AP also use hardware keys.

## Source

Reference only: fork PR `#1`, jobs 13040 and 13059.
