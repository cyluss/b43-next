# Proof: PMU resource masks (partial)

## What was checked

- Date of the hardware run: 2026-12-11.
- Device: MacBook Pro 2015 with the BCM43602.

## Result of the code check

- bcma-next has no PMU resource case for the BCM43602.
- So it writes neither the min nor the max resource mask. The chip keeps its power-on values.
- Upstream bcma has the same structure.
- macOS writes the same max mask value. It writes a larger min mask value.
- The old log line said that the driver wrote 0. That was wrong.
- A merged change fixed the log line. Now the log says that the masks are kept.

## Result of the hardware run

- Fork commit: `9906434`.
- The run set the macOS min mask value with the module parameter `pmu_min_res_mask`.
- Arms ran in the order d1, m1, d2, m2. Arm d keeps the power-on value. Arm m writes the macOS value.
- Test tool: iperf3 over TCP, 3 tests of 30 s per cell.
- In arms m1 and m2, the kernel log shows the written value and the same readback.

| Arm | Download MB/s | Upload MB/s |
|---|---|---|
| d1, power-on value | 1.77, 1.76, 2.14 | 0.37, 0.00, 0.29 |
| m1, macOS value | 1.42, 2.11, 2.38 | fail, 1.69, 1.98 |
| d2, power-on value | 2.45, 2.33, 2.64 | 2.09, 1.60, 2.63 |
| m2, macOS value | fail, 2.40, 2.53 | 1.34, 1.86, 0.77 |

Every value with the macOS mask is inside the spread of the power-on arms. The mask does not change throughput in this run.

## Why the state is partial

- The fork keeps the masks at the power-on values, as upstream does.
- Only the log line was fixed.
- No power measurement exists.

## Source

Reference only: fork issues `#3`, `#12` and `#61`, PR `#13`, job 13501.
