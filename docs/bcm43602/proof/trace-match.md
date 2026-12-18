# Proof: trace match against macOS

## What was compared

- The fork driver register writes were compared with the public macOS VFIO trace.
- The trace is in `aleferri/b43-next-traces`.
- The comparison covers PHY and radio registers.
- The stages are init, 2.4 GHz ch6 20 MHz, 5 GHz ch36 40 MHz, 5 GHz ch36 80 MHz and 5 GHz ch149 80 MHz.
- For the capture method, read [trace-method.md](../trace-method.md).

## How it was counted

- The comparison writes one table row per register.
- The table has 227 rows: 162 PHY registers and 65 radio registers.
- Each row has one cell per stage.
- A cell is "equal", "equal-written-bits", "different", "missing" or "-".
- "missing" means the fork did not write the register in that stage.
- "-" means the register is not in that stage. These cells are not counted in the table.
- The count is the number of rows with each cell value, per stage.

## Result

| Stage | Equal | Equal in written bits | Different | Not written by the fork | Not in stage |
|---|---|---|---|---|---|
| init | 61 | 8 | 58 | 88 | 12 |
| 2.4 GHz ch6, 20 MHz | 65 | 8 | 36 | 95 | 23 |
| 5 GHz ch36, 40 MHz | 28 | 1 | 100 | 94 | 4 |
| 5 GHz ch36, 80 MHz | 53 | 3 | 55 | 91 | 25 |
| 5 GHz ch149, 80 MHz | 53 | 3 | 55 | 91 | 25 |

Each row adds up to 227.

## How to repeat

- Run `acoord job run trace-match`. The recipe runs on mbp.
- The recipe runs two commands.
- The first command writes `scope.tsv`:
  `uv run test/phy_ac/run_grid.py /home/kang/repos/b43-next-traces/bcm43602-rev1/macbook-pro-2015 --fw /lib/firmware`
- The second command prints the count table from `scope.tsv`:
  `uv run test/phy_ac/count_scope.py $AJOB_OUT_DIR/scope.tsv`
- The count table has no register addresses and no values.

## Source

Reference only: job 15722, output file `scope.tsv`.
