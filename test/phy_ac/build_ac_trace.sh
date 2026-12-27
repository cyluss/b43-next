#!/usr/bin/env bash
# Build job: builds test/unit/ac_trace and copies it to $AJOB_OUT_DIR.
set -euo pipefail
cd "$(dirname "$0")/../unit"
make -s ac_trace
OUT=${AJOB_OUT_DIR:-out}
mkdir -p "$OUT"
cp ac_trace "$OUT/ac_trace"
echo "built $OUT/ac_trace"
