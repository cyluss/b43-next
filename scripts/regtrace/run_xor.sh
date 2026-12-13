#!/usr/bin/env bash
# explain with the XOR mask of each differing write pair (--show-xor).
#   run_xor.sh FORK_OPS MAC_OPS MAC_RANGE NAME...
set -euo pipefail
cd "$(dirname "$0")/.."
F=$1
M=$2
R=$3
shift 3
python3 -m regtrace explain --fork "$F" --mac "$M" --mac-range "$R" --show-xor --regs "$@"
