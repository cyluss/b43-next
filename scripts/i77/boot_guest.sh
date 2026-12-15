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
LIMIT_S=${BOOT_LIMIT_S:-60}
{
  echo "PATH=$PATH"
  ls -l /usr/bin/qemu-system-arm || true
  command -v qemu-system-arm || echo "qemu-system-arm not in PATH"
  ls -l "$Z" "$I" || true
} > "$OUT/qemu_path.txt" 2>&1
QEMU=/usr/bin/qemu-system-arm
"$QEMU" --version | head -1 >> "$OUT/qemu_path.txt"
rc=0
t0=$(date +%s)
# earlycon prints from the start of setup_arch; guest_errors and cpu_reset
# show a guest reset or a bad MMIO access when the console stays empty.
timeout "$LIMIT_S" "$QEMU" -M virt,highmem=off -cpu cortex-a15 -smp 2 -m 512 \
  -nographic -no-reboot \
  -d guest_errors,cpu_reset,unimp,int -D "$OUT/qemu_debug.log" \
  -kernel "$Z" -initrd "$I" \
  -append "console=ttyAMA0 earlycon=pl011,0x09000000 ignore_loglevel rdinit=/init init=/init" \
  > "$OUT/console.log" 2>&1 || rc=$?
echo "qemu exit $rc after $(( $(date +%s) - t0 )) s" | tee "$OUT/boot_exit.txt"
head -c 200000 "$OUT/qemu_debug.log" > "$OUT/qemu_debug_head.log" || true
grep -n -E 'init:|wl|insmod|Unknown symbol|Oops|panic|BUG' "$OUT/console.log" > "$OUT/console_key.txt" || true
exit 0
