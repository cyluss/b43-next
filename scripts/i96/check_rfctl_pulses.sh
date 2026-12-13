#!/usr/bin/env bash
# #96 grid 12 RFCTL_CMD bit 0 pulses. Runs on mbp, writes to $AJOB_OUT_DIR.
#   check_rfctl_pulses.sh MAC_OPS RUN_DIR [RUN_DIR ...]
# MAC_OPS stops at op 56033. Each RUN_DIR uses RUN_DIR/decode/hw.ops.
set -euo pipefail
OUT=${AJOB_OUT_DIR:-./out}
mkdir -p "$OUT"
HERE=$(cd "$(dirname "$0")" && pwd)
MAC=$1
shift
ARGS=(--stop 56033 "$MAC")
for d in "$@"; do ARGS+=("$d/decode/hw.ops"); done
python3 -I "$HERE/rfctl_pulses.py" "${ARGS[@]}" | tee "$OUT/rfctl_pulses.txt"
