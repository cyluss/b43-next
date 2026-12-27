#!/usr/bin/env bash
# #96: arrival check and 96E read gains. Runs on mbp, writes to $AJOB_OUT_DIR.
#   check_arrival.sh MAC_OPS B0_RUN B1_RUN B7_RUN
set -euo pipefail
OUT=${AJOB_OUT_DIR:?}
HERE=$(cd "$(dirname "$0")" && pwd)
python3 -I "$HERE/arrival.py" "$1" "$2/decode/hw.ops" "$3/decode/hw.ops" "$4/decode/hw.ops" | tee "$OUT/arrival.txt"
