#!/bin/bash
# Builds the virt kernel and the guest initramfs on the job host, then
# boots them in QEMU without a card. ajob removes out/ of finished jobs,
# so one job makes and uses both images.
set -euo pipefail
JOBSRC=$PWD
OUT=${AJOB_OUT:-$PWD/out}
mkdir -p "$OUT/kernel" "$OUT/initramfs" "$OUT/boot"
AJOB_OUT=$OUT/kernel VARIANT=virt bash "$JOBSRC/scripts/i77/build_ddwrt_kernel.sh"
cd "$JOBSRC"
AJOB_OUT=$OUT/initramfs bash "$JOBSRC/scripts/i77/build_initramfs.sh"
cd "$JOBSRC"
AJOB_OUT=$OUT/boot bash "$JOBSRC/scripts/i77/boot_guest.sh" "$OUT/kernel/zImage" "$OUT/initramfs/initramfs.cpio.gz"
exit 0
