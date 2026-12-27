#!/usr/bin/env bash
# Read/write counts per register in the 8 macOS phases and the whole fork run.
#   run_access.sh FORK_OPS MAC_OPS NAME...
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
cd "$HERE/.."
FORK=$1
MAC=$2
shift 2
python3 -m regtrace access --ops "$MAC" --regs "$@" --ranges \
  10116:27879 41397:58125 91486:108281 149185:165977 \
  208386:225165 262586:279366 316787:333583 354139:370941
python3 -m regtrace access --ops "$FORK" --regs "$@" --ranges 0:999999999
