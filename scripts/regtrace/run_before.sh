#!/usr/bin/env bash
# regtrace writes-before on mbp: unit tests, then the writes before the
# last read pair of each register.
#   run_before.sh FORK_OPS MAC_OPS MAC_RANGE NAME...
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
cd "$HERE/.."
FORK=$1
MAC=$2
RANGE=$3
shift 3
BT=$(mktemp -d)
trap 'rm -rf "$BT"' EXIT
uv run --no-project --with pytest pytest -q -p no:cacheprovider --basetemp "$BT" regtrace/test_regtrace.py
python3 -m regtrace writes-before --mac "$MAC" --fork "$FORK" --mac-range "$RANGE" --regs "$@"
