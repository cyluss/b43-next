#!/usr/bin/env bash
# #96 ops around RFCTL_CMD bit 0 pulses. Runs on mbp, writes to $AJOB_OUT_DIR.
#   check_pulse_context.sh OPS_FILE INDEX [INDEX ...]
# OPS_FILE may be a RUN_DIR: then RUN_DIR/decode/hw.ops is used.
# RADIUS (env, default 60) sets the op radius.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
OPS=$1
shift
if [ -d "$OPS" ]; then OPS="$OPS/decode/hw.ops"; fi
python3 -I "$HERE/pulse_context.py" --radius "${RADIUS:-60}" --ops "$OPS" "$@"
