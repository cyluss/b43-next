#!/usr/bin/env bash
# Two op spans side by side, kinds and registers only, bit counts per nibble.
#   run_span.sh A_OPS A_FROM A_TO B_OPS B_FROM B_TO
set -euo pipefail
cd "$(dirname "$0")/.."
BT=$(mktemp -d)
trap 'rm -rf "$BT"' EXIT
uv run --no-project --with pytest pytest -q -p no:cacheprovider --basetemp "$BT" regtrace/test_regtrace.py
python3 -m regtrace span --a "$1" --a-from "$2" --a-to "$3" --b "$4" --b-from "$5" --b-to "$6"
