#!/usr/bin/env bash
# Per arm of a run_grid.sh job: the chip_reads class of the named registers
# and their fork access counts.
#   run_grid_reg.sh GRID_OUT_DIR NAME...
# NAME is a plain address like "RAD 0x0033".
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
cd "$HERE/.."
G=$1
shift
while read -r label dir _; do
  [ "$label" = label ] && continue
  echo "== $label"
  for n in "$@"; do
    grep -F "$n"$'\t' "$G/$label/chip_reads.tsv" || echo "$n	not invariant"
  done
  python3 -m regtrace access --ops "$dir/decode/hw.ops" --regs "$@" --ranges 0:999999999 | grep -v '^wrote'
done < "$G/arms.tsv"
