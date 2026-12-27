# Grid 3: PHY table 0x11 and RX gain words against the macOS capture (#49)

Written before the job.

## Why

- Our PHY writes differ from the macOS capture in two places: PHY table 0x11 (rpcal), which we load on chip 0xaa52 and macOS does not, and the RX gain words (0x06dd and table 7), where our values differ from the capture.
- Each arm reads the words back on the chip (`phy-readback.sh`, debugfs build), so an arm counts only if the asked values arrived.

## Arms (one job, run-grid.sh, daily driver before each arm)

| arm | module arguments |
|---|---|
| base | none (table 0x11 loaded, fork RX gain) |
| t0 | `bcm43602_tbl11=0` |
| r1 | `bcm43602_rxgain=1` (captured 0x06dd and table 7) |
| r1t0 | `bcm43602_rxgain=1,bcm43602_tbl11=0` |

## Hypotheses and predictions

- H-tbl11: loading table 0x11 hurts RX.
  - t0 and r1t0 have higher RX speed or fewer failures than base and r1.
  - Refuted if t0 is within the base spread.
- H-rxgain: the fork RX gain words hurt RX.
  - r1 and r1t0 beat base and t0.
  - Refuted if r1 is within the base spread.
- H-none: neither difference matters for the link.
  - All four arms are within the daily-driver-normalised spread of each other.

## Void rules

- An arm whose daily runs before it are not OK.
- An arm whose readback does not show the asked table 0x11 cells and RX gain words.
- An arm whose `module_args.txt` does not show the asked arguments.
