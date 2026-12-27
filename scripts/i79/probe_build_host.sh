#!/bin/bash
# #79: which kernel headers the build host has, to build b43-next.ko for
# the mbp guest kernel (6.18.62-1-lts).
set -euo pipefail
out="${AJOB_OUT_DIR:-$PWD/out}"
mkdir -p "$out"
{
  echo "uname $(uname -r)"
  ls /usr/lib/modules
  for d in /usr/lib/modules/*/build; do
    [ -e "$d/Makefile" ] && echo "headers $d"
  done
  pacman -Q linux-lts linux-lts-headers 2>&1 || true
} | tee "$out/build_host.txt"
