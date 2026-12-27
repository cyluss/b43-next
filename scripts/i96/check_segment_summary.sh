#!/usr/bin/env bash
# #96 op segment summary. Runs on mbp, writes to $AJOB_OUT_DIR.
#   check_segment_summary.sh OPS_FILE START END [BUCKET]
# OPS_FILE may be a RUN_DIR: then RUN_DIR/decode/hw.ops is used.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
OPS=$1
if [ -d "$OPS" ]; then OPS="$OPS/decode/hw.ops"; fi
python3 -I "$HERE/segment_summary.py" --ops "$OPS" --start "$2" --end "$3" --bucket "${4:-1000}"
