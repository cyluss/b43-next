# #96: 20 macOS attach captures across card state, channel and order

Part of #96. Written 2026-12-13. Nothing in this plan has run yet.

## Why

Two macOS attach captures exist: `/home/kang/qemu-macos/vfio-trace.log` (decoded to `mac.ops`) and `/home/kang/qemu-macos/vfio-trace-093541.log`. Both were made on 11-28. All 280 invariant reads are equal across the two captures (job 14496). The write values differ in all 8 compared phases. With n=2 we cannot tell what makes the writes differ. This plan gets 20 more captures in a crossed grid.

## How the earlier captures were made (observed)

- 11-28 captures: `run.sh pt` in `~/qemu-macos` (`boot-recovery-passthrough.sh`, `x-no-mmap=on`, trace events on from QEMU start, one `vfio-trace.log` per QEMU start; `pt` renames the old file to `vfio-trace-HHMMSS.log`). The guest driver attaches the card by itself when Recovery boots. No guest step is needed for attach. The file times are 09:28 and 09:51, so one `pt` capture took about 23 minutes or less (n=1, the stop time of the first run is not recorded). I found no record of whether a join was typed by hand on 11-28 (searched: `gh search issues`, `acoord mail search vfio-trace`, bcm43602-driver `git log` 11-27..11-28).
- 11-16 and 12-10 captures: `measure_vm_apple_reference.py --trace-load` (bcm43602-driver). It binds the card, boots the VM, types the guest commands itself (`start_guest_commands`, menu bar check), joins the test AP, runs iperf3, and does the teardown. Trace windows: `boot` (attach), `sta`, `assoc`, `upload`, `download`, `idle`. The 12-10 run used the one-call wrapper `tools/qemu_macos/invoke_vm_vfio_recapture.sh RUN_DIR AP_HOST` (commit 61c192d0, branch `1570-vfio-recapture`, not on bcm43602-driver master) through the ajob recipe `vfio-mbp-recapture` (mail 12-10 22:11).
- Duration: the 11-16 run took 451 s (`run_duration_s`, 3 tests of 20 s per direction). The 12-10 run (1 test of 10 s per direction): trace stamp 23:23:51, last trace file 23:29:39, so about 6 minutes before teardown (n=1).

Zero-cost step before any hardware: the 12-10 `vfio-trace-load-boot-20261210-232351.log.zst` and the 11-16 load traces, plus 20+ older `vfio-trace-*.log.zst` in `~/qemu-macos`, are more attach captures. Compare them with `compare_mac_captures.sh` first. Their conditions (channel, reboot before) must be read from their run dirs. Where they are not recorded, those files cannot test H40-H42.

## Hypotheses

- H40 card state: the driver's written values depend on the card state at attach. Cold = first attach after a firmware reboot of the mbp. Warm = attach after a previous VM attach in the same boot.
- H41 channel or band: the driver writes channel-dependent values (calibration, tables) at attach or join. The test AP channel decides them.
- H42 order or drift within a session: the values drift with capture position in a session (temperature, stored calibration), with no step between cold and warm.
- H43 (null): the values vary without any recorded factor (noise of a calibration loop). Then no factor predicts the cell groups.

## Grid (20 captures, crossed)

5 sessions. A session starts with a firmware reboot (`sudo mbp_2015/oc-default.py --set <current>`, then `sudo reboot`, archlinux AGENTS.md 4.1). Each session has 4 captures back to back. Channel A = ch36 (5 GHz). Channel B = ch149 (5 GHz). Channel C (2.4 GHz) is left out: I did not confirm that the 77 test AP can serve 2.4 GHz.

| session | pos 1 (cold) | pos 2 | pos 3 | pos 4 |
|---|---|---|---|---|
| S1 | A | B | B | A |
| S2 | B | A | A | B |
| S3 | A | B | B | A |
| S4 | B | A | A | B |
| S5 | A | A | B | B |

Each channel is at each position 2 or 3 times. Cold cells: 5 (3 A, 2 B). Warm cells: 15.

## Predictions per cell

Compare the write values of each phase with `compare_mac_captures.sh` between all pairs. Group the pairs:

- H40: pairs (cold, cold) are equal, pairs (warm, warm) are equal, pairs (cold, warm) differ. Channel does not matter in the attach phases.
- H41: pairs with the same channel are equal at the join and later phases, pairs with different channels differ. Position does not matter.
- H42: the number of differing writes grows with the position distance within a session. Pos 1 and pos 2 differ less than pos 1 and pos 4.
- H43: no grouping beats a shuffled grouping.

## Refutation rules

- H40 is refuted if 2 or more of the 10 cold-cold pairs differ in an attach phase, or if cold-warm pairs differ no more often than warm-warm pairs.
- H41 is refuted if same-channel pairs differ as often as different-channel pairs in the join phases (exact McNemar on matched pairs, sessions as clusters, archlinux AGENTS.md 4.3).
- H42 is refuted if the difference count does not rise with position distance in 4 of 5 sessions.
- H43 is refuted if any of H40-H42 holds by its rule.

## Arrival check

A capture counts only if its condition arrived at the target (archlinux AGENTS.md 4.3.4):

- Cold or warm: `run_mac_capture.sh` writes `/proc/sys/kernel/random/boot_id` and the uptime before the capture. Pos 1 needs a new boot ID and no earlier VM capture in that boot. Pos 2-4 need the same boot ID as pos 1 of the session.
- Channel: the guest-side value in the run's `vm_apple_reference_result.json` (`wifi_channel`) must equal the planned channel. The AP setting alone is not proof.
- Attach: the `boot` window must exist and `missing_windows` in `vfio_trace_load_windows.json` must be empty.
- Not confirmed: which chip read in the boot trace proves a cold card. Define it from S1 pos 1 and pos 2 before S2 runs.

## Time

- One capture: about 8 minutes (12-10 run about 6 minutes to the last trace plus teardown, n=1; 11-16 run 451 s with longer tests).
- One firmware reboot: about 4 minutes (estimate, not measured).
- Total: 20 x 8 + 5 x 4 = 180 minutes, plus the channel changes on the AP.

## What needs a person

- Hardware approval: every run where the card goes to the VM is a hardware experiment (archlinux AGENTS.md 4.2). Each run needs the user's hardware approval (common rules 1.2) and must not run on weekdays 09:00-20:00 KST.
- Capture steps: none. Bind, boot, guest typing, join and teardown are automated by `measure_vm_apple_reference.py`.
- Reboot: done over ssh with `oc-default.py`, no person. A full power-off (to make the card colder than a firmware reboot) needs a person. It is not in this grid.
- Channel change: done with bcm43602-driver `tools/set_lab_testap.py` on the test AP. The main agent does it, the AP belongs to claude-arch.

## Script

`scripts/i96/run_mac_capture.sh OUT_DIR AP_HOST CELL` does one capture. It records boot ID, uptime and the cell label, then calls `invoke_vm_vfio_recapture.sh` from the bcm43602-driver tree given in `BCM_TREE` (default: the `1570-vfio-recapture` worktree). It does not change the AP channel and does not reboot.
