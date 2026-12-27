# Proof: load of the microcode and start of the chip

## What was run

- Date: 2026-12-09.
- Device: MacBook Pro 2015 with the BCM43602.
- Fork driver commit: `f07905c`.
- The job loaded the fork modules with the microcode files from the `b43-1539` folder.
- Then it joined the 5 GHz test AP at 5200 MHz.
- It sent 5 pings and ran three 20 s TCP downloads with iperf3.

## Result

Microcode files that the job found:

```
ucode49.fw: 16384 words, 65544 bytes
ac9initvals49.fw: 658 records, 3684 bytes
ac9bsinitvals49.fw: 73 records, 368 bytes
```

Kernel log line at chip start:

```
b43-phy128: Loading firmware version 937.52608
```

The microcode runs and passes traffic:

```
associated                   yes
ping_transmitted             5
ping_received                5
fork 1 rc=0 7.87 MBytes/sec
fork 2 rc=0 7.63 MBytes/sec
fork 3 rc=0 7.96 MBytes/sec
PSM microcode watchdog       0
```

For the microcode details, read [shm-ucode937.md](../shm-ucode937.md).

## Source

Reference only: fork PR `#1`, job 13059.
