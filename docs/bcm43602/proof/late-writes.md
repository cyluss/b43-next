# Registers that the fork writes after its first MAC enable (#165)

The trace match cuts the fork trace at the first MAC enable (`test/phy_ac/cut_port.py`).
A register that the fork writes only after that point has the class "missing".
This file separates these registers from the registers that the fork never writes.
It gives addresses only. It gives no register values.

## Method

- Input: `scope.tsv`, the cut traces and the full traces of job 16320, main `875800fbae12`, all test arms off.
- For each register that is missing in every stage, look for a PHY or radio write in the full trace of each stage.
- Stages: init, 2.4 GHz channel 6 at 20 MHz, channel 40 at 40 MHz, channels 36 and 149 at 80 MHz.

## Result

| Class | Count |
|---|---|
| missing in every stage of the cut trace | 92 |
| of these, written in the full trace after the cut | 27 |
| of these, never written in the full trace | 65 |

The 27 registers:

- PHY 0x0042
- PHY 0x0724, 0x0736, 0x0920, 0x0924, 0x0936, 0x0b20, 0x0b24, 0x0b36
- RAD 0x000e, 0x0024, 0x0025, 0x015f, 0x0161, 0x016e
- RAD 0x020e, 0x0224, 0x0225, 0x035f, 0x0361, 0x036e
- RAD 0x040e, 0x0424, 0x0425, 0x055f, 0x0561, 0x056e

## Test of the temperature sense group

- A module parameter made `b43_phy_ac_cal_reads_temp` return true on chip 0xaa52 PHY rev 18 (commit `ccc36fc`, not merged).
- Job 16433 ran the trace match with it on. 0 of the 18 registers changed class.
- RAD 0x0161, 0x0361 and 0x0561 have 24 accesses in the full trace with the parameter on (job 16433) and off (job 16320).
- Thus the fork reads the temperature without the parameter, with the SROM image of the trace match.
- In the macOS capture, the reading is before the first MAC enable.

## Limits

- This result is from the trace program. The driver on the device was not read.
- The full trace also holds the timeline that the trace program runs after the bring-up. A write after the cut can come from that timeline.
- The effect of the later write on the speed is not measured.
