# Proof: probe of the chip (core rev 49)

## What was run

- Date: 2026-12-09.
- Device: MacBook Pro 2015 with the BCM43602.
- Fork driver commit: `f07905c`.
- The job built the fork modules and loaded them on the MacBook.
- Then it joined the 5 GHz test AP at 5200 MHz and ran three TCP downloads with iperf3.

## Result

Kernel log line at module load:

```
b43-phy128: Broadcom 43602 WLAN found (core revision 49)
```

Error counters in the kernel log for the run:

```
Controller RESET             0
PHY init failed              0
Oops                         0
BUG                          0
WARNING                      0
```

## Source

Reference only: fork PR `#1`, job 13059.
