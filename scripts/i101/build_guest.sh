#!/bin/bash
# #101: rebuilds the i77 guest kernel (VARIANT=virt, PCICFG_LOG=1, NVRAM_LOG=1) and
# initramfs on the build host, as ajob 13873 (scripts/i77/run_boot_nocard.sh) did, without the boot.
# Output: OUT/kernel/zImage and OUT/initramfs/initramfs.cpio.gz (KDIR for run_vfio_1814.sh).
set -euo pipefail
JOBSRC=$PWD
OUT=${AJOB_OUT_DIR:-${AJOB_OUT:-$PWD/out}}
mkdir -p "$OUT/kernel" "$OUT/initramfs"
AJOB_OUT=$OUT/kernel VARIANT=virt PCICFG_LOG=1 NVRAM_LOG=1 bash "$JOBSRC/scripts/i77/build_ddwrt_kernel.sh"
cd "$JOBSRC"
AJOB_OUT=$OUT/initramfs bash "$JOBSRC/scripts/i77/build_initramfs.sh"
cd "$JOBSRC"
# 13873 kernel/config sha256 (from its out_file_map)
want=7462330ac53945ae3f8e4daeb0969fc261434ed048227a70119b6b7a0a3d0b61
got=$(sha256sum "$OUT/kernel/config" | cut -d' ' -f1)
if [ "$got" = "$want" ]; then echo "config same as 13873" | tee "$OUT/config_vs_13873.txt"
else echo "config differs from 13873: $got" | tee "$OUT/config_vs_13873.txt"; fi
test -s "$OUT/kernel/zImage"
test -s "$OUT/initramfs/initramfs.cpio.gz"
exit 0
