# Upload stalls: hypotheses and dead ends

The upload of the BCM43602 (core rev 49) stops for whole seconds in some driver starts.
A stalled second has less than 1 MB/s. All runs used channel 36 at 80 MHz.
This page keeps what was tested, so that nobody tests it again. The full record is issue #233.

## State

| Hypothesis | State | Evidence |
|---|---|---|
| H6: two-stream MCS 8 and 9 start the stalls | agrees | Job 16760: 17 stalled seconds in 4 default starts, 0 in 4 starts with MCS 7 as the limit. The limit does not show why. |
| H8: the microcode does not try again | refuted | Job 16749: most lost frames had 7 attempts or more, all at one rate. |
| H10: the transmit power is too high | not decided | Job 16753: the arm was meant to lower the power, but the access point measured 7 to 8 dB more. |
| H12: the stalls are random and the limit has no effect | refuted | Job 16760: the lowest mean with the limit (19.0 MB/s) is above the highest mean without it (18.3 MB/s). |
| H13: the report of statuses that name one MPDU starts the stalls | refuted | Job 16779, see below. |
| H14: rate control uses MCS 8 and 9 as often with another report | agrees | Job 16779: 3.6 and 4.1 % of the attempts by default, 3.3 and 3.8 % with the other report. |
| H15: a failed frame at MCS 8 or 9 has no lower rate to use | not confirmed, not refuted | Job 16788: 22 stalled seconds of 120 by default, 7 of 120 with a fallback at MCS 4. All 7 are in one upload in which no frame was sent (#284). |

## Dead end: the report to rate control (H13)

`rc_stats` of mac80211 in job 16779, two streams at 80 MHz. Acknowledged share of the attempts in the speed tests:

| Start | MCS 6 | MCS 7 | MCS 8 | MCS 9 | Stalled seconds |
|---|---|---|---|---|---|
| default 1 | 81.9 % | 49.3 % | 13.6 % | 13.0 % | 2 of 30 |
| other report 1 | 84.0 % | 52.8 % | 13.8 % | 12.1 % | 6 of 30 |
| other report 2 | 84.5 % | 53.7 % | 13.3 % | 13.2 % | 10 of 30 |
| default 2 | 82.2 % | 47.3 % | 14.7 % | 15.0 % | 14 of 30 |

- The limit was set before the run: 70 % or more at MCS 6 refutes the report fault that the table showed.
- The report has another fault, #283. At two-stream MCS 8 and 9 `rc_stats` shows 15.7 % in job 16788, and the chip counts 0.2 %.
- Both groups have 16 stalled seconds of 60. The other report does not help. The run does not show that it harms.

### What misled us

An earlier table gave 7 % at MCS 6 and 0 % at MCS 8. It did not come from `rc_stats`.

- It counted only status reports that name one MPDU. The log also keeps 60 of them a second at most.
- Such reports are rare. In job 16779 the driver counted 1133 and 1328 of them in two starts. Each start had about 900000 attempts.
- A report that names one MPDU can hold the attempts of a whole A-MPDU. The table counted it as one frame.
- Most data goes out in longer A-MPDUs. The table did not have them.

Rule: read `rc_stats` first. A log line of one kind of status is not a sample of all frames.

## Not decided: no lower rate (H15)

By default there is no fallback rate.

- `b43_generate_txhdr_ac()` writes one rate block on core rev 49. It removes the other rates of mac80211.
- `b43_dma_ampdu_resend()` sends a lost MPDU again with the same rates.
- Thus the 13 to 15 % at MCS 8 are not successes of a lower rate. They come from the report fault of #283.

Test: `bcm43602_tx_high_fallback_mcs=4` adds a second block at MCS 4 to each two-stream frame at MCS 8 or 9.
The run is void for H15 when the chip counts no attempt in the second block.

Result of job 16788, four starts of each kind in the order b f f b f b b f:

| | Default | Fallback MCS 4 |
|---|---|---|
| Mean upload of each start (MB/s) | 11.3, 13.0, 13.8, 11.7 | 26.7, 26.3, 19.0, 26.4 |
| Stalled seconds of 30 | 4, 9, 1, 8 | 0, 0, 7, 0 |
| Attempts in the second block | 0 | 13352 to 14737 in each start |

- The limits were set before the run: 0 stalled seconds agree with H15, 11 or more refute it. The result is 7.
- All 7 are in one upload in which the driver got no frame (#284). This was found after the run and does not change the result.
- In the 0.5 s before a stall, 9.8 % of the attempts were failed ones at MCS 8 and 9. Elsewhere in the same default starts it was 9.4 %. So more failures do not start a stall.
- That comparison has 6 stall starts only. When the 0.5 s windows move by less than 1 s, it gives 9.0 and 9.9 %.

## Not the cause so far

- 80 MHz power tables: with the switch `bcm43602_lut80=1` (removed by #299) the three tables equal macOS in 128 of 128 cells (job 16727). The upload did not go up in both rounds (job 16728). The stalls hide small effects there, so the test needs a repeat without stalls.
- The same tables and the signal (H23): in job 16810 the access point received -55 dBm with the switch off, on and off. The tables do not set the power. Two-stream MCS 8 had 19.4, 18.0 and 18.3 % in `rc_stats`, so the tables do not repair it.
