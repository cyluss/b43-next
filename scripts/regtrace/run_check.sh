#!/usr/bin/env bash
# regtrace stage 1 check on mbp: unit tests, then the state compare of one
# fork run against the macOS ops in the given phase ranges. The phases
# subcommand prints the ranges of a macOS ops file.
#   run_check.sh FORK_OPS MAC_OPS START:END [START:END ...]
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
cd "$HERE/.."
BT=$(mktemp -d)
trap 'rm -rf "$BT"' EXIT
uv run --no-project --with pytest pytest -q -p no:cacheprovider --basetemp "$BT" regtrace/test_regtrace.py
FORK=$1 MAC=$2
shift 2
[ $# -gt 0 ] || { echo "run_check.sh: no phase range" >&2; exit 2; }
python3 -m regtrace state --mac "$MAC" --fork "$FORK" --ranges "$@"
python3 -m regtrace phases --ops "$MAC"
