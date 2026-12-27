#!/usr/bin/env bash
# Job wrapper on the host that holds the traces: runs make_inputs.sh with an
# ac_trace built on the build host, and keeps the outputs in $AJOB_OUT_DIR.
#   run_make_inputs.sh AC_TRACE_BIN [TRACES_REPO] [TRACES_REF] [TRACE_TOOLS_CHECKOUT]
# The traces that make_inputs.sh reads are taken from TRACES_REF of the
# TRACES_REPO git repository with git archive (read only, no checkout change).
set -euo pipefail
BIN=$1
REPO=${2:-$HOME/repos/b43-next-traces}
REF=${3:-origin/backlog}
TOOLS=${4:-$HOME/repos/b43-next-trace-tools}
[ -d "$TOOLS" ] || { echo "missing checkout: $TOOLS" >&2; exit 2; }
[ -x "$BIN" ] || { echo "missing ac_trace: $BIN" >&2; exit 2; }
OUT=${AJOB_OUT_DIR:-out}
mkdir -p "$OUT/traces"
git -C "$REPO" archive --format=tar -o "$OUT/traces.tar" "$REF" \
  bcm43602-rev1/macbook-pro-2015/traces/vfio-attach/vfio.log.gz \
  bcm4360-rev3/r7000/traces/cold-2g20/cold-2g20.txt.gz \
  bcm4360-rev3/r7000/traces/hot-2g20/hot-2g20.txt.gz \
  bcm4360-rev3/r7000/traces/sta-2g20/cold-2g20-sta.txt.gz \
  bcm4360-rev3/r7000/traces/sta-2g20/hot-2g20-sta.txt.gz
tar -xf "$OUT/traces.tar" -C "$OUT/traces"
rm -f "$OUT/traces.tar"
export GATE_TMP=$OUT/inputs AC_TRACE_BIN=$BIN
sh "$(dirname "$0")/make_inputs.sh" "$OUT/traces" "$TOOLS"
# The extracted traces are public copies; drop them, keep only the results.
rm -rf "$OUT/traces" "$GATE_TMP/attach.ops" "$GATE_TMP/port.full.trace"
