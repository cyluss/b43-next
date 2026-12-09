# #1547 grid 1: VHT and A-MSDU against the RX stop

Written before the job. Fork commit: the one that adds `bcm43602_vht`.

## Observation to explain

Ajob 13030 and 13031, fork in default mode (HT and VHT announced):

- About 5 MB/s for 10-17 s, then RX stops. The link stays.
- At the stop the TX ring is empty (`used_slots=0`, `ids_held=0`). The host has nothing to send because nothing comes in.
- The fork joins A-MSDU pieces of up to 3098 bytes (`amsdu_held` 73457 in 13030).
- The daily driver in the same job gets no frame above 1560 bytes (`rx_len_max_bytes=1560`) and finishes 3 of 3 at about 11.8 MB/s.
- Legacy mode (`bcm43602_legacy=1`, ajob from #1546) finished 3 of 3 at about 2.7 MB/s.

## Arms

One job, `run-grid.sh`, one copy each, daily driver measured before each arm:

| arm | module arguments | what it announces |
|---|---|---|
| base | none | HT + VHT (as 13031) |
| novht | `bcm43602_vht=0` | HT only, no A-MSDU in A-MPDU |
| legacy | `bcm43602_legacy=1` | no HT, no VHT |

## Hypotheses and predictions

- H-amsdu: the stop comes from the A-MSDU receive path (the AP sends A-MSDUs only with VHT here).
  - base fails at least 2 of 3. novht finishes 3 of 3 and its kernel log has `amsdu_held` at or near 0. legacy finishes 3 of 3.
  - Refuted if novht has `amsdu_held` near 0 and still stops.
- H-rate: the stop comes from the high-rate RX path (A-MPDU at HT/VHT rates), not from A-MSDU.
  - base and novht both fail at least 2 of 3. legacy finishes 3 of 3.
  - Refuted if novht finishes 3 of 3.
- H-any: the stop does not depend on the announced mode (for example an RX ring stall, daily driver #592).
  - All three arms stop at least once, legacy included, given the longer total time.
  - Refuted if legacy finishes 3 of 3 again.

## Arrival check (AGENTS.md 4.3)

- `module_args.txt` of each arm shows `bcm43602_vht` read back from sysfs.
- novht: no VHT rate in the RX diagnostic lines (`last_phystat0` type), frame length at most about 1600 bytes. If VHT frames arrive in novht, the arm is void.

## Daily baseline

Each arm's daily runs must be OK 3 of 3. An arm whose daily runs fail is void (the AP or the air changed).
