#!/usr/bin/env bash
# #96 grid 3 arrival counts. Runs on mbp, writes to $AJOB_OUT_DIR.
#   check_arrival3.sh RUN_DIR [RUN_DIR ...]
set -euo pipefail
OUT=${AJOB_OUT_DIR:?}
HERE=$(cd "$(dirname "$0")" && pwd)
OPS=()
for d in "$@"; do OPS+=("$d/decode/hw.ops"); done
python3 -I "$HERE/arrival3.py" "${OPS[@]}" | tee "$OUT/arrival3.txt"
