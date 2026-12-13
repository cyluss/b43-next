#!/bin/bash
# #86: radio table block of a fork run against the macOS block. Runs on mbp;
# writes addresses and equal/not only to $AJOB_OUT_DIR.
#   compare_table_block.sh MAC_OPS START:END FORK_OPS
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
OUT=${AJOB_OUT_DIR:-$PWD/out}; mkdir -p "$OUT"
python3 "$HERE/table_block.py" "$1" "$2" "$3" | tee "$OUT/table_block.tsv"
