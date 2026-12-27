#!/bin/bash
# Print registers whose chip_reads class differs between two grid runs.
# Usage: diff_runs.sh RUN_A_DIR RUN_B_DIR
# chip_reads.tsv holds only register names and classes, never values.
set -euo pipefail
A=$1
B=$2
OUT=${AJOB_OUT_DIR:-.}
tail -n +2 "$A/chip_reads.tsv" | sort > "$OUT/a.tsv"
tail -n +2 "$B/chip_reads.tsv" | sort > "$OUT/b.tsv"
echo "rows: A $(wc -l < "$OUT/a.tsv"), B $(wc -l < "$OUT/b.tsv")"
echo "only in A (register, class):"
comm -23 "$OUT/a.tsv" "$OUT/b.tsv"
echo "only in B (register, class):"
comm -13 "$OUT/a.tsv" "$OUT/b.tsv"
