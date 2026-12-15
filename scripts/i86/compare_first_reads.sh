#!/bin/bash
# #86: first reads of the 18 radio registers in the 11-28 macOS capture (X),
# the 12-10 macOS boot capture (Y) and a fork run. Runs on mbp; the traces
# stay there. Writes masks only to $AJOB_OUT_DIR.
#   compare_first_reads.sh X_OPS Y_ZST FORK_OPS
set -euo pipefail
X=$1; YZ=$2; F=$3
HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../.." && pwd)
. "$REPO/test/paths.sh"
OUT=${AJOB_OUT_DIR:-$PWD/out}; mkdir -p "$OUT"
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
zstd -q -d -o "$W/y.raw" "$YZ"
sed -E 's/(T[0-9]{2}:[0-9]{2}:[0-9]{2})Z/\1.000000Z/' "$W/y.raw" > "$W/y.log"
b43trace bus.mmio2ops --format qemu-vfio "$W/y.log" -o "$W/y.ops"
python3 "$HERE/first_reads.py" "X=$X" "Y=$W/y.ops" "fork=$F" | tee "$OUT/first_reads.tsv"
