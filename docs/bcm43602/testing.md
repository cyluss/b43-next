# Test rules

These rules apply to tests and measurements in this repository.
The suites themselves are described in `test/README.md`.

"The reference driver" is `bcm43602_min`.
The scripts in `scripts/bcm43602/` call it "ref" (phase names `ref-down-1` and so on).

## 1. Reference driver first

When the fork shows a symptom, search the reference driver first.
Search its history and its patches for the same symptom.
Do this before a new diagnosis or a new measurement grid.
If a fix exists, port it.
Then measure the fork with the fix on and with the fix off.

Reason: the reference driver wrote an RX interrupt coalescing register for core rev 49.
The fork skipped that write for core revisions above 30.
The effect of the skipped write is under measurement in #22.

## 2. Read back changed values

Judge a changed value only after you read it back from the chip.
A commit that adds a module parameter logs one readback line when the parameter is on.
An arm without a readback line is void.

Reason: a write that the chip does not keep gives a false result.

## 3. Build check

A commit is "not build-checked" until a module build passes.
`test/txhdr` and `test/unit` do not compile `main.c`, `dma.c` and `ampdu.c`.
The length tests of section 13 compile some functions of `main.c` and `dma.c`, not the files.
For a commit that changes these files, the first hardware run is its build check.
Do not build modules on a host while a hardware job runs on that host.

## 4. Test call form

Give `K` and `KG` as `/usr/lib/modules/<kernel>/build`.
Then `test/txhdr` runs.
The default paths in `test/txhdr/Makefile` do not exist on some hosts.
Judge a test by its exit code only.

## 5. One PR at a time for a shared file

Some files are changed by several issues.
An example is `scripts/bcm43602/probe-step3.sh`.
Do not open parallel PRs that change such a file.
Start the next PR after the previous PR is merged.

Reason: parallel PRs on one file cause merge conflicts and test runs on old code.

## 6. Diagnosis PRs

Write `Closes #N` only when the PR meets the "Done when" items of issue N.
A diagnosis-only PR does not close the cause issue.
For a diagnosis, make a separate diagnosis issue.
The PR closes the diagnosis issue and writes `Part of #<cause issue>`.

## 7. Measurement grid baseline

Each arm keeps this baseline:

- Fork upload 3 times and fork download 3 times.
- Ping with 4 payload sizes.

The route guard checks only the default route of the test device.
Arms of the reference driver log the ref diagnostic line two times.
The first line comes after association.
The second line comes after the ping.

## 8. Name the repository

Start issue work with the repository named explicitly:

```sh
awt start <issue> <name> --repo b43-next
```

Reason: the same issue number can exist in another repository.

## 9. Test network addresses

This repository is public. Tracked files hold no private network address.
`test/no_private_addr.sh` fails when a tracked file holds one.

`scripts/bcm43602/probe-step3.sh` reads the test network addresses from the environment.
It stops with an error when one is not set.

- `AP_ADDR`: the test AP address, without a prefix length.
- `STA_ADDR`: the DUT station address with a prefix length, the last host of the AP net.

Get the values from the test AP tool (bcm43602-driver `tools/set_lab_testap.py`).
Do not write the values in this repository.

## 10. Reports of speed runs

A report must not select its results. `scripts/bcm43602/confirm_dut_issue_report.py` checks these rules.

- Write the arms, the number of starts and the limits in the issue before the submit.
- Name every hardware job of the issue, also the failed and the cancelled jobs.
- Report every planned arm and every recorded second.
- An arm is void only when the run itself wrote the reason, for example `arm_valid: no`.
- An arm whose changed value did not arrive needs such a line too. Add the check to the run first.
- Show the minimum and the spread beside each mean.
- A test without a result is a fault of the arm. It is not a test without stalls.
- Apply the limits to each start, not to the best start.
- Confirm a selected setting with a new run. Do not use the run that selected it.

`scripts/bcm43602/find_dut_report_loophole.py` tries to hide a bad run by selection.
Run it after a change of these rules. It must find no loophole.

## 11. Replays of fixed driver bugs

This table has each closed driver bug. A closed bug in a script or a document is not in it.
A pull request that fixes a driver bug adds its row and its replay.
Run all replays before a default changes: `scripts/bcm43602/run-suite.sh`.

`test/phy_ac/test_fixed_bug_replay.py` takes out each fix and shows that the replay then fails.
A row "hardware" needs the test AP. Its replay is not in the test gate.

| Bug | Fault | Fix | Replay | Test or reason |
|---|---|---|---|---|
| #2 | Sends no TCP upload data | #14 in part, the rest has no named cause | hardware | The uploads of section 7. `scripts/bcm43602/measure_dut_frame_delivery.py` counts the stalled seconds. |
| #12 | Logs a PMU mask write that does not happen | PR #13 | no hardware | `test/unit/pmu_log_test.c` |
| #14 | Ignores the SROM rev 12 power coefficients | PR #15 | no hardware | `test/unit/phy_ac_test.c`, self-test `est_pwr_r12` |
| #22 | Download reaches 40 % of upload at 20 MHz | no named cause | hardware | The downloads of section 7 at 20 MHz. `scripts/bcm43602/confirm_dut_issue_report.py` compares them with the reference driver. |
| #35 | Reads an all-zero SIG as VHT MCS 0 | PR #36 | no hardware | `test/txhdr/cases.c`, `rxsig_checks` |
| #49 | Two writes differ from the bus capture | PR #112, switches only, the default did not change | no hardware | `test/unit/phy_ac_test.c`, self-test `capdiff`. It tests the switches. |
| #67 | Writes constants of another chip to PHY 0x00ec-0x00f5 | PR #68 | no hardware | `test/unit/bcm43602_check.sh`, check 7 |
| #73 | Leaves 39 registers off the macOS value | PR #113, tools only | no replay | No driver change was merged. The trace match counts these registers. |
| #131 | Writes another 80 MHz gain than macOS | PR #132 | no hardware | `test/unit/bcm43602_check.sh`, check 8 |
| #215 | Uses the 802.11 core while it stays in reset | PR #216 | no hardware | `test/unit/core_reset_test.c`. Do not replay it on the device, it can stop the computer. |
| #217 | All macOS switches together break the radio for the next driver | PR #219, the run stops, the cause is open | no hardware | `test/phy_ac/test_run_grid_exit.py`. It tests the stop. Do not replay the fault on the device. |
| #229 | Fills the 80 MHz power tables from 20 MHz coefficients | PR #232, a switch, default off | no hardware | `test/unit/phy_ac_test.c`, self-test `lut80`. With the default the fault stays. |

## 12. Wrong driver changes

A test that never failed gives no proof. `test/phy_ac/confirm_dut_wrong_change.py` puts small faults into a copy of the driver, one at a time.
It shows which test step fails. Nothing is loaded on a device.

- Run it on the build host after a change of `test/unit` or `test/txhdr`. It is not in the test gate.
- A change that no step sees has the issue of its gap in the list.
- The pull request that closes a gap moves its changes from `gap_issue` to `failed`.
- Trace "differs" with no failed step means that only a comparison with a capture can see the fault.

## 13. Lengths and indexes from the chip

`make -C test/unit check-lengths` tests each check of a length, an offset or an index that the driver reads from the chip.
It needs no hardware and no kernel headers. The address sanitizer is on.

- `test/unit/dma_length_test.c`: the frame length in a receive header, the ring index, the frame ID and the MPDU count of a TX status.
- `test/unit/rx_length_test.c`: the frame, the pieces of an A-MSDU, the key index, the rate index and the block ack bitmap.
- `test/unit/fw_length_test.c`: the header and the initial values of a firmware file.

A test whose name starts with `present_` records a fault that is still in the driver.
The pull request that fixes the fault changes the test.

`test/phy_ac/test_chip_length_checks.py` takes out each check and shows that the named test then fails.
A pull request that adds a check adds its test and its row there.
