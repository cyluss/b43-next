#!/usr/bin/env bash
# Rows whose chip_reads class differs between a base arm and other arms of
# a run_grid.sh job. Classes only, no values.
#   run_class_diff.sh GRID_OUT_DIR BASE LABEL...
# BASE is a label in GRID_OUT_DIR, or a path to another chip_reads.tsv.
set -euo pipefail
G=$1
BASE=$2
shift 2
BASE_TSV="$G/$BASE/chip_reads.tsv"
if [ -f "$BASE" ]; then BASE_TSV=$BASE; fi
for L in "$@"; do
  echo "== $BASE -> $L"
  paste "$BASE_TSV" "$G/$L/chip_reads.tsv" \
    | awk -F'\t' 'NR > 1 && $1 != $3 { print "row mismatch " $1 " " $3; exit 1 }
                  NR > 1 && $2 != $4 { print $1 "\t" $2 " -> " $4 }'
done
