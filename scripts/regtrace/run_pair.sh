#!/usr/bin/env bash
# Differing bit counts per nibble between op N of trace A and the k-th
# write of the same address in trace B. No values.
#   run_pair.sh A_OPS B_OPS N...
set -euo pipefail
cd "$(dirname "$0")/.."
A=$1
B=$2
shift 2
python3 -m regtrace pair --a "$A" --b "$B" --a-n "$@"
