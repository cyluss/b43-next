#!/usr/bin/env bash
# #96: one hw job runs a whole grid serially on mbp.
#   run_grid.sh LABEL=KO_PATH [LABEL=KO_PATH ...]
# Per arm: scripts/i79/run_x86_once.sh (the vfio-x86-once recipe), then
# scripts/i86/check_run.sh into $AJOB_OUT_DIR/LABEL/. After all arms:
# check_arrival10.sh and summary.tsv. Counts and classes only.
# Stops at the first failed arm.
set -euo pipefail
OUT=${AJOB_OUT_DIR:?}
HERE=$(cd "$(dirname "$0")" && pwd)
MAC_OPS=${MAC_OPS:-/home/kang/hwrun/i79-x86-1213-0033/decode/mac.ops}
export TRACE_TOOLS=${TRACE_TOOLS:-/home/kang/repos/b43-next-trace-tools}
[ $# -ge 1 ] || { echo "usage: run_grid.sh LABEL=KO_PATH ..." >&2; exit 2; }

# the recipe's --cleanup, run between arms: card back to its host driver.
card_cleanup() {
  local B=0000:03:00.0 D=/sys/bus/pci/devices/0000:03:00.0
  echo > "$D/driver_override"
  if [ -e "/sys/bus/pci/drivers/vfio-pci/$B" ]; then echo "$B" > /sys/bus/pci/drivers/vfio-pci/unbind; fi
  echo "$B" > /sys/bus/pci/drivers_probe
  echo default > "$D/reset_method"
  test -e "$D/driver"
}

for a in "$@"; do
  case "$a" in *=*) ;; *) echo "bad arm: $a (want LABEL=KO_PATH)" >&2; exit 2 ;; esac
  [ -f "${a#*=}" ] || { echo "no ko for arm ${a%%=*}: ${a#*=}" >&2; exit 2; }
done
: > "$OUT/arms.tsv"
RUNS=()
fail() { echo "FAILED arm $1: $2" | tee "$OUT/failed.txt" >&2; exit 1; }

for a in "$@"; do
  L=${a%%=*}; KO=${a#*=}
  echo "== arm $L"
  LOG=$OUT/$L.run.log; mkdir -p "$OUT/$L"
  bash "$HERE/../i79/run_x86_once.sh" "$KO" > "$LOG" 2>&1 || fail "$L" "run_x86_once.sh exit $?"
  RUN=$(sed -n 's/^out: //p' "$LOG" | tail -n 1)
  [ -n "$RUN" ] && [ -d "$RUN" ] || fail "$L" "no 'out:' run dir in $LOG"
  [ -s "$RUN/trace-1.log" ] || fail "$L" "empty trace in $RUN"
  card_cleanup || fail "$L" "card cleanup"
  AJOB_OUT_DIR=$OUT/$L bash "$HERE/../i86/check_run.sh" "$RUN" "$MAC_OPS" > "$OUT/$L/check_run.log" 2>&1 \
    || fail "$L" "check_run.sh exit $?"
  [ -s "$RUN/decode/hw.ops" ] || fail "$L" "no decode/hw.ops in $RUN"
  printf '%s %s\n' "$L" "$RUN" >> "$OUT/arms.tsv"
  RUNS+=("$RUN")
done

bash "$HERE/check_arrival10.sh" "${RUNS[@]}" > /dev/null

{
  printf 'label\tequal\tdifferent\tmissing\trad_0025\n'
  while read -r L RUN; do
    E=$(head -n 1 "$OUT/$L/equiv.txt")
    eq=$(sed -n 's/.* equal \([0-9]*\).*/\1/p' <<< "$E")
    df=$(sed -n 's/.* different \([0-9]*\).*/\1/p' <<< "$E")
    ms=$(sed -n 's/.* missing \([0-9]*\).*/\1/p' <<< "$E")
    rc=$(awk -F'\t' '$1=="RAD 0x0025"{print $2}' "$OUT/$L/chip_reads.tsv")
    printf '%s\t%s\t%s\t%s\t%s\n' "$L" "${eq:--}" "${df:--}" "${ms:--}" "${rc:-absent}"
  done < "$OUT/arms.tsv"
} > "$OUT/summary.tsv"
cat "$OUT/summary.tsv"
