#!/bin/bash
# Boots the #77 QEMU virt guest without a card: virt kernel (job output),
# initramfs (job output), serial console to a log. Exits when the guest
# init prints "init: done" or after the time limit.
# Usage: boot_guest.sh ZIMAGE INITRAMFS
set -euo pipefail
OUT=${AJOB_OUT:-$PWD/out}
mkdir -p "$OUT"
Z=$1
I=$2
LIMIT_S=${BOOT_LIMIT_S:-120}
command -v qemu-system-arm > "$OUT/qemu_path.txt"
qemu-system-arm --version | head -1 >> "$OUT/qemu_path.txt"
rc=0
timeout "$LIMIT_S" qemu-system-arm -M virt,highmem=off -cpu cortex-a15 -smp 2 -m 512 \
  -nographic -no-reboot \
  -kernel "$Z" -initrd "$I" \
  -append "console=ttyAMA0 panic=-1" \
  > "$OUT/console.log" 2>&1 || rc=$?
echo "qemu exit $rc" | tee "$OUT/boot_exit.txt"
grep -n -E 'init:|wl|insmod|Unknown symbol|Oops|panic|BUG' "$OUT/console.log" > "$OUT/console_key.txt" || true
exit 0
