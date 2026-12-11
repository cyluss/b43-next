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
