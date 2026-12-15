#!/usr/bin/env bash
# #96 grid 9 arrival counts. Runs on mbp, writes to $AJOB_OUT_DIR.
#   check_arrival9.sh RUN_DIR [RUN_DIR ...]
set -euo pipefail
OUT=${AJOB_OUT_DIR:?}
HERE=$(cd "$(dirname "$0")" && pwd)
OPS=()
for d in "$@"; do OPS+=("$d/decode/hw.ops"); done
python3 -I "$HERE/arrival9.py" "${OPS[@]}" | tee "$OUT/arrival9.txt"
