#!/usr/bin/env bash
# regtrace stage 1 check on mbp: unit tests, then the state compare of one
# fork run against the macOS ops with the check_run.sh phase ranges.
#   run_check.sh FORK_OPS MAC_OPS
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
cd "$HERE/.."
BT=$(mktemp -d)
trap 'rm -rf "$BT"' EXIT
uv run --no-project --with pytest pytest -q -p no:cacheprovider --basetemp "$BT" regtrace/test_regtrace.py
python3 -m regtrace state --mac "$2" --fork "$1" --ranges \
  10116:27879 41397:58125 91486:108281 149185:165977 \
  208386:225165 262586:279366 316787:333583 354139:370941
python3 -m regtrace phases --ops "$2"
