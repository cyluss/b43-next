#!/usr/bin/env bash
# The k-th writes and reads of one register in A against B, K = 0..N-1.
# Bit counts per nibble only, no values.
#   run_pair_rw.sh A_OPS B_OPS "SPACE 0xADDR" N
set -euo pipefail
cd "$(dirname "$0")/.."
A=$1
B=$2
NAME=$3
N=$4
W=()
R=()
for k in $(seq 0 $((N - 1))); do
  W+=("$NAME:$k")
  R+=("$NAME:$k")
done
python3 -m regtrace pair --a "$A" --b "$B" --write-k "${W[@]}" --read-k "${R[@]}"
