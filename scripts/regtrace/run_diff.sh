#!/usr/bin/env bash
# regtrace stage 2 on mbp: unit tests, then first-diff and explain of one
# fork run against one macOS phase range.
#   run_diff.sh FORK_OPS MAC_OPS MAC_RANGE NAME...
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
python3 -m regtrace first-diff --mac "$MAC" --fork "$FORK" --mac-range "$RANGE" --regs "$@"
python3 -m regtrace explain --mac "$MAC" --fork "$FORK" --mac-range "$RANGE" --regs "$@"
