# Proof: TX A-MPDU aggregation

## What was run

- Date: 2026-12-10.
- Device: MacBook Pro 2015 with the BCM43602.
- Fork driver commit: `ce08310`. TX A-MPDU is on by default at this commit.
- Test AP: 1x1 radio, channel 40 (5200 MHz), 20 MHz width.
- Test tool: iperf3 over TCP. Download 90 s, upload 45 s, 3 times each way per arm.
- Arm A0a sets `bcm43602_tx_ampdu_mpdu_count=0`. The other arms keep TX A-MPDU on.

## Result

| Arm | TX A-MPDU | Upload MB/s |
|---|---|---|
| Da | on | 7.50, 7.57, 7.28 |
| S0a | on | 7.33, 7.05, 7.41 |
| A0a | off | 3.43, 3.43, 3.44 |
| Db | on | 7.45, 7.58, 7.49 |

With TX A-MPDU on, upload is about 2 times the upload with it off.

An earlier on/off job read the TX status of the chip.
It counted about 14 MPDUs per aggregate status.
The frame ID chain did not break in that job.

## Source

Reference only: fork issue `#16` and PR `#17`, jobs 13193 and 13147.
