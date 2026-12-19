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

## What is not compared

The match rate compares the last written value of PHY registers, radio registers and PHY table cells.
A rate of 100 % would say nothing about the items below.

| Item | Compared |
|---|---|
| Order of the writes | no |
| Delay between the writes | no |
| Values that are written and then replaced in the same stage | no, only the last value counts |
| Results of PHY and radio reads (`read`) | no |
| PHY tables | yes, the last value of each cell. The header lines (`TBL`) are not used |
| Core reset and clock control (`WRAP`) | no, used only to find the stages |
| MAC control and host flags (`MAC`) | no, used only to find the stages |
| Shared memory (`OBJ`) | no, used only to find the channel |
| MAC core registers, with DMA and interrupts (`REG`) | no |
| Template memory (`TPL`), address match (`ADDRM`, `AMT`) | no |
| GPIO (`GPIO`) | no |
| Other chipcommon registers: clock, power and SROM reads (`CC`) | no |
| Registers of other cores (`CORE`) and of the PCIe core (`PCIE`) | no |
| PCI configuration space (`PCICFG`) | no |
| Reads of the board data (`SROM`) and of the core list (`EROM`) | no |
| PMU and PLL | no |
| Writes after the first MAC enable | no. `late.tsv` shows a missing register that comes later |

`run_grid.py` prints the number of registers and cells that each stage leaves out. The reasons are:

| Reason | Meaning |
|---|---|
| `fork-only` | The fork writes it. macOS does not write it in this stage. The rate does not fall. |
| `not-in-every-sample` | macOS writes it in some samples only. |
| `macos-some-bits` | macOS writes only some of its bits. |
| `value-varies` | macOS writes different values in the samples, for example a calibration result. |

Two more rules change the count:

- `PHY 0x0460` and `PHY 0x0410` have bits that the chip reads back clear. `equiv.py` clears these bits on both sides.
- `PHY 0x000d`, `PHY 0x000e`, `PHY 0x000f`, `PHY 0x0010` and `PHY 0x0011` are the table port. Their writes count as table cells.

The run stops when a register, a cell or an op family is left out without a reason.
`test/phy_ac/test_trace_match_exclusions.py` tests this.

`scope.tsv` has a row only for a register that is different or missing in one stage or more.
So the table above does not show the registers that are equal in all stages.

## How to repeat

- Run `acoord job run trace-match`. The recipe makes two jobs.
- The build job runs on kang-pc-arch: `uv run test/phy_ac/build_ac_trace.py`. It writes `ac_trace`.
- The match job runs on mbp with the build job as its input: `uv run test/phy_ac/run_trace_match.py`.
- `run_trace_match.py` runs `run_grid.py` on `/home/kang/repos/b43-next-traces/bcm43602-rev1/macbook-pro-2015`. Then it runs `count_scope.py` on the `scope.tsv` that `run_grid.py` writes.
- The count table has no register addresses and no values.
- Jobs 16212 and 16213 (2026-12-18, main 66b402ff) gave the counts above.

## Source

Reference only: job 15722, output file `scope.tsv`.
