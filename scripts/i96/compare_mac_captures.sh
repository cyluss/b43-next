#!/bin/bash
# #96: compares the chip reads (and write order) of two macOS captures.
# Runs on mbp; the traces stay there. Writes classes and counts only to
# $AJOB_OUT_DIR (or OUT_DIR).
#   compare_mac_captures.sh A B [OUT_DIR]
# A and B: decoded ops (.ops, .txt, .gz) or a raw QEMU vfio trace (.log,
# .log.zst), which is decoded with b43trace bus.mmio2ops --format qemu-vfio.
# A_SPANS / B_SPANS (S:E,S:E,...): phase op ranges; empty = found from edges.
set -euo pipefail
A=$1; B=$2
OUT=${3:-${AJOB_OUT_DIR:-$PWD/out}}; mkdir -p "$OUT"
HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../.." && pwd)
. "$REPO/test/paths.sh"
if [ ! -d "$TRACE_TOOLS/src/b43trace" ]; then TRACE_TOOLS=/home/kang/repos/b43-next-trace-tools; fi
WORK=$(mktemp -d); trap 'rm -rf "$WORK"' EXIT

decode() {  # $1 input, $2 name; prints the ops path
  case "$1" in
    *.log|*.log.zst)
      if [[ "$1" == *.zst ]]; then zstd -dc "$1"; else cat "$1"; fi \
        | sed -E 's/(T[0-9]{2}:[0-9]{2}:[0-9]{2})Z/\1.000000Z/' > "$WORK/$2.log"
      b43trace bus.mmio2ops --format qemu-vfio "$WORK/$2.log" -o "$WORK/$2.ops" 2>/dev/null
      rm -f "$WORK/$2.log"
      echo "$WORK/$2.ops" ;;
    *) echo "$1" ;;
  esac
}
OA=$(decode "$A" a); OB=$(decode "$B" b)
{
  echo "A input kind: ${A##*.}, B input kind: ${B##*.}"
  if [ "$(sha256sum < "$OA")" = "$(sha256sum < "$OB")" ]; then echo "A and B ops files: identical bytes"; fi
} > "$OUT/inputs.txt"
python3 "$HERE/mac_capture_reads.py" "$OA" --b-ops "$OB" --out "$OUT" \
  --a-spans "${A_SPANS:-}" --b-spans "${B_SPANS:-}"
cat "$OUT/inputs.txt"
