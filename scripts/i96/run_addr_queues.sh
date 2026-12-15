#!/usr/bin/env bash
# #96 per-address queue alignment. Runs on mbp, writes to $AJOB_OUT_DIR.
#   run_addr_queues.sh FORK_OPS MAC_OPS [DETAIL_KEY ...]
# DETAIL_KEY is "SPACE 0xADDR", for example "PHY 0x0408".
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
FORK=$1
MAC=$2
shift 2
python3 -I "$HERE/addr_queues.py" --fork "$FORK" --mac "$MAC" --detail "$@"
