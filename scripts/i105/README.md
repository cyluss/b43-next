# i105: Linux wl.ko survey for BCM43602 NIC mode

Issue: #105. Black-box only (`file`, `readelf`, `modinfo`, `strings`). No binary is committed or copied to the output dir.

## Inputs

- `sources.tsv`: `source_id url sha256 kind arch note`. The `sha256` column is `-`, a hex digest, or `sumfile:URL` (a `SHA256SUM` file that lists the package name).

## Outputs (in `$AJOB_OUT_DIR`)

- `wl_fingerprint.tsv`: one row per `wl*.ko`, `dhd*.ko`, `.ko` with a `wl_` string, or ELF relocatable `*.o_shipped`, `wl*.o`, `wlc*.o` (broadcom-sta ships `lib/wlc_hybrid.o_shipped`). Columns: `source_id file_path file_sha256 arch elf_machine modinfo_name vermagic kernel_release has_d11ucode49 has_43602 has_43ba has_d11ucode_list size_bytes obj_kind`. `obj_kind` is `ko` or `o_shipped`. An `o_shipped` row has no modinfo, so `modinfo_name` is the file name stem and `vermagic` is empty. The `has_*` columns are match counts from `strings -a`.
- Lines in `sources.tsv` that start with `#` are disabled (sta248 and sta141 return 404, job 14655).
- `errors.tsv`: `source_id stage message`. A failed source does not stop the job.

Rank: `bash scripts/i105/rank_wl.sh $AJOB_OUT_DIR/wl_fingerprint.tsv`. `dhd` rows show mode `FullMAC` and are out of scope.

## Tools on the build host

curl, tar (gzip, xz, bzip2), unsquashfs (squashfs-tools), file, readelf (binutils), strings, modinfo (kmod), sha256sum, grep, dd, awk, sort.
Zip files use `unzip`, else `bsdtar`, else `python3 -m zipfile` (job 14655: `unzip` was missing). Firmware images (`.trx`, `.chk`, `.w`) are cut at the first `hsqs` squashfs magic with `dd` and unpacked with `unsquashfs`. `binwalk` is optional and only a fallback. The job log starts with one `tool NAME: yes|missing` line per optional tool.
JFFS2 images are skipped with a note in `errors.tsv`.

## Disk and time (estimate)

Packages are 3-40 MB each, about 0.5 GB in total. Each source is unpacked and deleted before the next, so peak temp use is below 1 GB under `$TMPDIR`. Time is mostly download: 20-60 min. The limit below is 120 min.

## Job

```
acoord job submit --kind build --host kang-pc-arch --time 120m --label 105-collect-wl --src WT --src-ref SHA --output-dir DIR -- bash scripts/i105/collect_wl.sh
```
