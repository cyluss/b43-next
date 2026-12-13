#!/bin/bash
# Reports whether this host can run a QEMU ARM virt guest.
set -uo pipefail
OUT=${AJOB_OUT:-$PWD/out}
mkdir -p "$OUT"
{
  echo "host $(cat /etc/hostname)"
  pacman -Q qemu-system-arm qemu-system-arm-firmware || true
  ls -l /usr/bin/qemu-system-arm || true
  grep -h 'qemu-system-arm' /var/log/pacman.log | tail -3 || true
  ls -ld /home/kang/ajob/jobs/13632 /home/kang/ajob/jobs/13632/out || true
} > "$OUT/qemu_arm.txt" 2>&1
cat "$OUT/qemu_arm.txt"
exit 0
