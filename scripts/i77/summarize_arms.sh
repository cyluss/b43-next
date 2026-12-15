#!/bin/bash
# #77: per arm, the wl params line, insmod exit, interfaces, trace line count and last 3 trace lines.
# Usage: summarize_arms.sh RUN_DIR
set -euo pipefail
D=$1
for c in "$D"/console-*.log; do
  n=${c##*console-}; n=${n%.log}
  echo "== arm $n"
  grep -a -e 'init: wl params' -e 'insmod exit' "$c" || true
  grep -a -c 'vfio_' "$D/trace-$n.log" || true
  grep -a -v 'read_config.*@0x\(6[8c]\|7[048c]\|80\|0\),' "$D/trace-$n.log" | tail -n 3
done
