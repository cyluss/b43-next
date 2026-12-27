#!/bin/bash
# #86: first point where the 18 radio registers differ between the macOS
# capture and a fork run. Runs on mbp; writes op numbers and masks only.
#   find_divergence.sh MAC_OPS FORK_OPS
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
OUT=${AJOB_OUT_DIR:-$PWD/out}; mkdir -p "$OUT"
python3 "$HERE/first_divergence.py" "$1" "$2" | tee "$OUT/divergence.tsv"
