#!/usr/bin/env bash
# For each A trace, compare the given k-th writes with the same writes of B.
# Differing bit counts per nibble only, no values.
#   run_pair_k.sh B_OPS "SPACE 0xADDR:K"... -- A_OPS...
set -euo pipefail
cd "$(dirname "$0")/.."
B=$1
shift
SPECS=()
while [ "$1" != "--" ]; do SPECS+=("$1"); shift; done
shift
for A in "$@"; do
  echo "== $A"
  python3 -m regtrace pair --a "$A" --b "$B" --write-k "${SPECS[@]}"
done
