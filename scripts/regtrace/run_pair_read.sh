#!/usr/bin/env bash
# Compare the k-th reads of A with the same reads of B, with the XOR mask.
#   run_pair_read.sh A_OPS B_OPS "SPACE 0xADDR:K"...
set -euo pipefail
cd "$(dirname "$0")/.."
A=$1
B=$2
shift 2
BT=$(mktemp -d)
trap 'rm -rf "$BT"' EXIT
uv run --no-project --with pytest pytest -q -p no:cacheprovider --basetemp "$BT" regtrace/test_regtrace.py
python3 -m regtrace pair --a "$A" --b "$B" --show-xor --read-k "$@"
