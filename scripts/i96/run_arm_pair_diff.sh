#!/usr/bin/env bash
# #96 fork arm against fork base, op by op. Runs on mbp, writes to $AJOB_OUT_DIR.
#   run_arm_pair_diff.sh BASE_OPS ARM_OPS KEY [KEY ...]
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
BASE=$1
ARM=$2
shift 2
python3 -I "$HERE/arm_pair_diff.py" --base "$BASE" --arm "$ARM" --keys "$@"
