#!/bin/bash
# Reports whether this host can run a QEMU ARM virt guest.
set -uo pipefail
OUT=${AJOB_OUT:-$PWD/out}
mkdir -p "$OUT"
{
  echo "host $(hostname)"
  for b in qemu-system-arm qemu-system-aarch64; do
    p=$(command -v "$b" || true)
    echo "$b: ${p:-missing}"
    if [ -n "$p" ]; then "$p" --version | head -1; fi
  done
  echo "nproc $(nproc)"
  grep -E 'MemTotal|MemAvailable' /proc/meminfo
} > "$OUT/qemu_arm.txt" 2>&1
cat "$OUT/qemu_arm.txt"
exit 0
