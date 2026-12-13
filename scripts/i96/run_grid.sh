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

# Arrival check, part 1 (user 2026-12-14): each module must carry the
# sha256 file its build wrote (KO.sha256), and the module must match it.
ko_sha() { sha256sum "$1" | cut -d' ' -f1; }
for a in "$@"; do
  case "$a" in *=*) ;; *) echo "bad arm: $a (want LABEL=KO_PATH)" >&2; exit 2 ;; esac
  KO=${a#*=}
  [ -f "$KO" ] || { echo "no ko for arm ${a%%=*}: $KO" >&2; exit 2; }
  [ -f "$KO.sha256" ] || { echo "no $KO.sha256 for arm ${a%%=*}" >&2; exit 2; }
  [ "$(cut -d' ' -f1 "$KO.sha256")" = "$(ko_sha "$KO")" ] \
    || { echo "arm ${a%%=*}: module does not match $KO.sha256" >&2; exit 2; }
done
: > "$OUT/arms.tsv"
RUNS=()
fail() { echo "FAILED arm $1: $2" | tee "$OUT/failed.txt" >&2; exit 1; }

for a in "$@"; do
  L=${a%%=*}; KO=${a#*=}
  echo "== arm $L"
  LOG=$OUT/$L.run.log; mkdir -p "$OUT/$L"
  # CAPTURE=daily: the daily driver (bcm43602_min_drv) with the options in
  # DAILY_OPTS, through run_x86_daily.sh. Default: the fork, run_x86_once.sh.
  if [ "${CAPTURE:-once}" = daily ]; then
    bash "$HERE/run_x86_daily.sh" "$KO" "$DAILY_OPTS" > "$LOG" 2>&1 || fail "$L" "run_x86_daily.sh exit $?"
  else
    bash "$HERE/../i79/run_x86_once.sh" "$KO" > "$LOG" 2>&1 || fail "$L" "run_x86_once.sh exit $?"
  fi
  RUN=$(sed -n 's/^out: //p' "$LOG" | tail -n 1)
  [ -n "$RUN" ] && [ -d "$RUN" ] || fail "$L" "no 'out:' run dir in $LOG"
  [ -s "$RUN/trace-1.log" ] || fail "$L" "empty trace in $RUN"
  # Arrival check, part 2: the run recorded the hash of the module it put in
  # the guest initramfs (inputs_sha256.txt); it must be this arm's module.
  [ "$(awk 'NR==1{print $1}' "$RUN/inputs_sha256.txt")" = "$(cut -d' ' -f1 "$KO.sha256")" ] \
    || fail "$L" "the run used a module other than $KO"
  card_cleanup || fail "$L" "card cleanup"
  AJOB_OUT_DIR=$OUT/$L bash "$HERE/../i86/check_run.sh" "$RUN" "$MAC_OPS" > "$OUT/$L/check_run.log" 2>&1 \
    || fail "$L" "check_run.sh exit $?"
  [ -s "$RUN/decode/hw.ops" ] || fail "$L" "no decode/hw.ops in $RUN"
  printf '%s %s %s\n' "$L" "$RUN" "$(cut -d' ' -f1 "$KO.sha256")" >> "$OUT/arms.tsv"
  RUNS+=("$RUN")
done

# The 0x?1a arrival check is for fork arms only.
[ "${CAPTURE:-once}" = daily ] || bash "$HERE/check_arrival10.sh" "${RUNS[@]}" > /dev/null

{
  printf 'label\tequal\tdifferent\tmissing\trad_0025\n'
  while read -r L RUN _; do
    E=$(head -n 1 "$OUT/$L/equiv.txt")
    eq=$(sed -n 's/.* equal \([0-9]*\).*/\1/p' <<< "$E")
    df=$(sed -n 's/.* different \([0-9]*\).*/\1/p' <<< "$E")
    ms=$(sed -n 's/.* missing \([0-9]*\).*/\1/p' <<< "$E")
    rc=$(awk -F'\t' '$1=="RAD 0x0025"{print $2}' "$OUT/$L/chip_reads.tsv")
    printf '%s\t%s\t%s\t%s\t%s\n' "$L" "${eq:--}" "${df:--}" "${ms:--}" "${rc:-absent}"
  done < "$OUT/arms.tsv"
} > "$OUT/summary.tsv"
cat "$OUT/summary.tsv"
