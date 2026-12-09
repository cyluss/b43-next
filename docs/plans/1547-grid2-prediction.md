# #1547 grid 2: hardware CCMP and the RX trailer against the RX stop

Written before the job, after the commit review of the daily driver
(625 commits, scratchpad daily-fix-vs-fork.md of 2026-12-09).

## Why

- The daily driver runs `hw_crypto=N` (software CCMP). Its records (#742) say links died with hardware CCMP.
- The fork installs both CCMP keys in hardware (ajob 13029) and sets only `RX_FLAG_DECRYPTED`. mac80211 then takes the PN of each frame without a MIC check. One frame with a wrong PN moves the replay counter ahead, and mac80211 drops every later frame of that TID. The driver counts nothing.
- Ajob 13030: after the stop the driver got 5 data frames in 20 s, like TCP retransmits with backoff (estimate).
- The daily driver cuts a 2-byte trailer from every whole frame (823742d1). The fork cuts it from A-MSDU pieces only. With software CCMP the 2 bytes would sit where the MIC is read.

## Arms (one job, run-grid.sh, daily driver before each arm)

| arm | module arguments |
|---|---|
| hw | none (hardware CCMP, trailer kept) |
| hwcut | `bcm43602_rx_trailer=1` |
| sw | `nohwcrypt=1` |
| swcut | `nohwcrypt=1,bcm43602_rx_trailer=1` |

## Hypotheses and predictions

- H-ccmp: hardware CCMP replay drops stop RX.
  - swcut finishes 3 of 3. hw and hwcut fail at least 2 of 3.
  - If the trailer is real: sw gets no data (MIC fails on every frame), association may still pass.
  - Refuted if swcut stops like hw.
- H-trailer: the uncut trailer itself breaks frames after some time.
  - hwcut finishes 3 of 3, hw fails.
  - Refuted if hwcut fails like hw.
- H-ps: power save leaves data at the AP.
  - `power_save` reads "on" in the failing arms. Refuted if it reads "off" where RX stops.

## Void rules

- An arm whose daily runs are not OK 3 of 3.
- An arm whose `module_args.txt` does not read back the asked `nohwcrypt` and `bcm43602_rx_trailer`.
- sw and swcut: the kernel log must show the `(#1547) set_key: software crypto (nohwcrypt)` line and no `set_key: hardware` line. Otherwise the key went to hardware and the arm is void.
