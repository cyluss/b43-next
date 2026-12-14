# i105: Linux wl.ko survey for BCM43602 NIC mode

Issue: #105. Black-box only (`file`, `readelf`, `modinfo`, `strings`). No binary is committed or copied to the output dir.

## Inputs

- `sources.tsv`: `source_id url sha256 kind arch note`. The `sha256` column is `-`, a hex digest, or `sumfile:URL` (a `SHA256SUM` file that lists the package name).

## Outputs (in `$AJOB_OUT_DIR`)

- `wl_fingerprint.tsv`: one row per `wl*.ko`, `dhd*.ko`, or `.ko` with a `wl_` string. Columns: `source_id file_path file_sha256 arch elf_machine modinfo_name vermagic kernel_release has_d11ucode49 has_43602 has_43ba has_d11ucode_list size_bytes`. The `has_*` columns are match counts from `strings -a`.
- `errors.tsv`: `source_id stage message`. A failed source does not stop the job.

Rank: `bash scripts/i105/rank_wl.sh $AJOB_OUT_DIR/wl_fingerprint.tsv`. `dhd` rows show mode `FullMAC` and are out of scope.

## Tools on the build host

curl, unzip, tar (gzip, xz, bzip2), unsquashfs (squashfs-tools), binwalk, file, readelf (binutils), strings, modinfo (kmod), sha256sum, awk, sort.
JFFS2 images are skipped with a note in `errors.tsv`.

## Disk and time (estimate)

Packages are 3-40 MB each, about 0.5 GB in total. Each source is unpacked and deleted before the next, so peak temp use is below 1 GB under `$TMPDIR`. Time is mostly download: 20-60 min. The limit below is 120 min.

## Job

```
acoord job submit --kind build --host kang-pc-arch --time 120m --label 105-collect-wl --src WT --src-ref SHA --output-dir DIR -- bash scripts/i105/collect_wl.sh
```
