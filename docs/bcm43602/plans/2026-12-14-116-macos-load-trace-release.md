# #116: release of the existing macOS load-phase VFIO traces

User decisions 2026-12-14 ~18:35 KST (claude-arch window): "승인" (release the existing traces, the ch36 80 MHz recapture goes to #117), "srom 도 포함 mac address 가리기".

## Goal

Release a redacted copy of each existing macOS load-phase trace on mbp, with `srom.txt` (MAC words 0). The only released macOS trace now is attach at 2.4 GHz channel 1 (#89, #98).

## Source

- `~/qemu-macos/vfio-trace-load-<phase>-<stamp>.log.zst` on mbp. Phases: boot, sta, assoc, upload, download, idle.
- Stamps: the 9 runs `20261213-*` and the run `20261210-232351`.
- The bcm43602-driver recipe `vfio-mbp-recapture` (`tools/qemu_macos/invoke_vm_vfio_recapture.sh`, #1570 there) made them. It does not set the AP channel or width.

## Done when (from the issue)

- The channel and width of each released run, read from the trace, with the job number in the issue body.
- The key port, MAC and SROM value counts of every released file are 0, with the job number in the issue body.
- The fork branch with the folder and `srom.txt` exists, and the user has the PR body draft.

## Hypotheses (channel and width of the runs)

- H1: all 2026-12-13 runs are on ch40, 20 MHz, as the 2026-12-11 AP check says. Prediction: every phase file with a chanspec write decodes to 5 GHz, control channel 40, 20 MHz.
- H2: some runs are on another channel or width. Prediction: at least one file decodes to a channel other than 40 or a width other than 20 MHz.
- H3: the 2026-12-10 run differs from the 12-13 runs. Prediction: its decoded channel or width differs from the 12-13 runs.
- Refutation: H1 is refuted by one file with another channel or width. H2 is refuted if all files decode to ch40, 20 MHz. A file with no chanspec write counts for no hypothesis (expected for boot, upload and download).
- The chanspec is the write of SHM shared word 0x50 (byte address 0xa0, `OBJ.WR addr=0x00a0 ... sel=0x10000` in the decoded ops). bcm43602-driver `tools/qemu_macos/measure_trace_init_phases.py` uses the same landmark (`shm:0x0050`).
- Arrival: the trace is the chip side, so the decoded chanspec reached the chip. The AP side of these runs was not recorded. This is a limit.
- Result (2026-12-15, local script on mbp): H1 refuted, H2 holds. All runs are 20 MHz: ch40 (195949, 200619, 202452, 232351), ch36 (204441, 205206), ch149 (205856, 211234). No run writes an 80 MHz chanspec. The table is in the issue body. The capture does not set the AP width (bcm43602-driver #1627).

## Spans

Each load-phase file holds one phase. The span is the whole file (first op to last op). The #89 spans do not apply to these files. `scripts/i89/redact_release.sh` stays unchanged.

## Job steps (one job on mbp, `scripts/i116/new_dut_loadrelease.py`, Python only: no new `.sh`, user 2026-12-14)

1. Select the files of the stamps above.
2. For each file: decompress to a private temp directory on mbp (removed on exit). Decode with `b43trace bus.mmio2ops --format qemu-vfio`.
3. Read the chanspec writes. Print the decoded band, control channel and width per file, and the count of chanspec writes. Never the register value.
4. Redact with `scripts/i98/redact_segment.py` code (whole-file span). This also makes `srom.txt` from the SROM reads (MAC words 0) and fails on any leak.
5. Extra check of this issue: `OBJ` lines end with `sel=`, so the `val=...$` pattern of #89 does not see their values. The job zeroes OBJ values that hold a MAC part and counts them. The leak count after redaction must be 0.
6. Count key port numbers with `scripts/i98/key_ports.py` (report only, as in `scripts/i98/check_release.sh`). `check_release.sh` itself is not run: it remakes the release with the #89 spans.
7. Pack each release with `gzip -9n`. Write sha256 and counts. Keep one `srom.txt` and fail if two files give different ones.

## Data rule

- The raw traces and the decoded ops stay on mbp. Decode and redaction run on mbp. The program goes to the data.
- Only the redacted releases, `srom.txt` (MAC words 0), counts, decoded channel and width, and sha256 go to `$AJOB_OUT_DIR`.
- This file, the job output and the issue hold no register values, no MAC, no SSID, no passphrase, no SROM values and no vendor or Apple symbol names.

## Redaction decided (user, claude-arch window, 2026-12-14)

- Replace the station MAC and the AP MAC (BSSID) everywhere, including OBJ and template writes. The job reads the AP MAC on mbp from the trace or the run output and never prints it.
- Zero or replace the SSID bytes in template writes.
- Drop BAR2 firmware download lines, `vfio_guest_stack` lines and `vfio_psm_sample` lines.
- Leak counts after redaction (station MAC, AP MAC, SSID, SROM MAC, key ports) must all be 0. Tests use synthetic MAC and SSID values only.

## Drop rules and the decode (decided 2026-12-15)

- `b43trace bus.mmio2ops --format qemu-vfio` reads only `vfio_region_read` and `vfio_region_write` of region 0 (BAR0) and `vfio_pci_write_config` (its line pattern is anchored at the line start). It skips BAR2 lines, `vfio_guest_stack` lines, `vfio_psm_sample` lines and every other line. So the decoded ops never hold them.
- The job applies the drop rules to the raw lines before the decode anyway (`lib_dut_loadrelease.raw_category`). Reason: the dropped lines never reach a file on disk, and the job counts each kind. The op numbers do not change, because the decoder skips the same lines.
- The pre-filter also gives an ISO time stamp without a fraction a `.000000` (the decoder needs microseconds, as in `scripts/i86/compare_first_reads.sh`).
- The decoded ops drop config writes to the window registers and print other config writes as `PCICFG.WR`. `redact_segment.redact` drops `PCICFG` lines.
- `OBJ.BULKWR` lines (auto-increment runs) hold no values, only a length. Template data in them is not in the release.

## Redaction implemented (`lib_dut_loadrelease.redact_release`)

1. `redact_segment.redact` with the whole-file span: SROM MAC words 0, key port rows dropped, PCICFG and region2 dropped. `srom.txt` comes from the boot phase of the same run.
2. Any `val=` (OBJ included) that holds a 16-bit part of the SROM MAC, the station MAC or an AP MAC is set to 0. The parts are the byte pairs at even offsets, both byte orders.
3. Template and SHM write streams: the values of `REG.WR off=0x0134` (template data) and of `OBJ.WR` per `sel` form byte streams (little-endian, file order). Each write that carries a byte of the station MAC, an AP MAC or the SSID, at any byte offset, is set to 0.
4. Leak counts after redaction: station MAC, AP MAC, SSID, SROM MAC, key port rows, other (region2 or PCICFG). Any count above 0 stops the release of that file and the job exits 1.
5. Inputs on mbp: `--station-mac-file`, `--ap-mac-file` (one MAC per line, several allowed), `--ssid-file`. The job refuses paths named `wljoin*`, `psk*`, `brcmfmac*.txt` or under `NetworkManager`. It prints no MAC, SSID, register value or SROM value.

## Open points

- The job needs `scripts/i98/` (PR #115) on the job source ref.
