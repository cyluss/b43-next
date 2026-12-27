# Proof: RX A-MPDU (block ack session)

## What was run

- Date: 2026-12-10.
- Device: MacBook Pro 2015 with the BCM43602.
- Test AP: 1x1 radio, channel 40 (5200 MHz), 20 MHz width.
- Test tool: iperf3 over TCP, 3 downloads and 3 uploads per arm.
- Run A: fork commit `aff868e`, 4 arms, RX counters on.
- Run B: fork commit `002006e`, one arm. A monitor radio on the same channel captured the air.

## Result

Run A. The AP starts an RX block ack session for tid 0 in every arm. The fork accepts it.

Run B, air capture:

| Phase | MB/s | Block acks from DUT to AP | MPDUs per block ack |
|---|---|---|---|
| download 1-3 | 2.46, 2.44, 2.38 | about 5250 | 10.1 to 10.3 |

In the download, the DUT acknowledges about 10 MPDUs with each block ack.

## Source

Reference only: fork issue `#22`, jobs 13251 and 13347.
