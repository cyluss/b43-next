#!/bin/bash
# BCM43602 (#1547): several arms in one job. Build b43-next.ko once, then run
# probe-step3.sh once per arm with that arm's module arguments. Each run
# measures the reference driver first and gives the card back at its end, so each
# arm has a baseline from the same minutes. Run as root on the MacBook from
# the top of the fork.
#
#   GRID="name=args/name=args" bash scripts/bcm43602/run-grid.sh
#   args are module arguments split on commas, empty for the default. Arms
#   split on "/" (the job command may not hold a ";").
#   #31: an item "ref:NAME=VALUE" is not a fork argument. It goes to that
#   arm's REF_SET (reference driver parameter, set at load time through a
#   modprobe.d file and read back by probe-step3.sh). Example: GRID='base=/r0=ref:txrate_vht=0'. A REF_SET
#   in the environment applies to every arm, before the arm's own items.
#   #157: an item "make:NAME" (NAME in tpc80, r08ec, r33, clip, lpf49,
#   afe728, ana, regrst, r176, chset1, chset2, chset4, r3c) runs
#   test/phy_ac/make_NAME_arg.py on mbp (make_chset_arg.py once for all
#   chset groups of the arm, #177) and loads the fork with its printed
#   name=value. The value is not logged. speed.txt gets
#   "arm_arg <param>: pass|fail"; a fail adds "arm_valid: no".
#   Example: GRID='a=/b=make:tpc80'.
#   #267: an item "ap:CHANNEL-WIDTH" (ap:149-40) restarts the test AP on that
#   channel and width before the arm, with `retune` of AP_TOOL on AP_HOST. The
#   AP keeps it for the next arms, and goes to AP_RESTORE (36-80) at the end.
#   The grid stops when the AP does not read back the values. An item "ps:on"
#   or "ps:off" sets the power save of the station (probe-step3.sh), not of the AP.
# Each arm writes into $AJOB_OUT/arm-<name>/. grid.txt lists every arm's
# speed lines. The exit code is 1 when a probe run fails its cleanup, when an
# arm has no fork speed value, or when the test AP gives no station file (#184;
# the grid then stops at that arm). It is also 1 when the radio check fails
# before an arm (#217): the grid stops there and does not touch the card.
# #239: grid.txt also has the "delivery" lines of measure_dut_frame_delivery.py.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="${AJOB_OUT:-$PWD/build-out}"
GRID="${GRID:?set GRID, e.g. GRID='base=/novht=bcm43602_vht=0'}"
# #49: the debugfs build, so each arm reads back its PHY words on the chip
# (phy-readback.sh). GRID_READBACK=0 builds and runs without it.
READBACK="${GRID_READBACK:-1}"
if [ "$READBACK" = 1 ]; then
  # #242: with the record of the calibration results.
  B43_NEXT_DEBUG=y B43_NEXT_CALSTAT=y bash "$HERE/build-module.sh"
else
  bash "$HERE/build-module.sh"
fi
KO="$OUT/b43-next.ko"
RC=0
# shellcheck source=ref-diag.sh
. "$HERE/ref-diag.sh"
REF_UNIT="${REF_UNIT:-bcm43602-daily.service}"
: > "$OUT/grid.txt"
AP_HOST="${AP_HOST:-root@z83-arch}"
AP_TOOL="${AP_TOOL:-/root/set_lab_testap.py}"
AP_RESTORE="${AP_RESTORE:-36-80}"
BCM_REPO="${BCM_REPO:-/home/kang/repos/bcm43602-driver}"
# The owner of the ssh key. Only an "ap:" item needs it.
STA_USER="$(stat -c %U "$BCM_REPO" 2>/dev/null || true)"
AP_CHANGED=0
# ap_set CHANNEL-WIDTH: the value comes from `iw dev` on the AP host. The tool prints
# its own readback for the onboard radio only (job 16792). No output is kept, it can
# hold addresses.
ap_reads() {
  awk -v c="$1" -v w="$2" '$1 == "Interface" { ap = 0 } $1 == "type" { ap = ($2 == "AP") }
    ap && $1 == "channel" && $2 == c && $5 == "width:" && $6 == w { ok = 1 } END { exit !ok }'
}
ap_set() {
  local channel="${1%-*}" width="${1#*-}" out rc=0
  AP_CHANGED=1
  out="$(runuser -u "$STA_USER" -- ssh -n -o BatchMode=yes -o ConnectTimeout=5 "$AP_HOST" \
    python3 "$AP_TOOL" retune --channel "$channel" --width "$width" 2>&1)" || rc=$?
  if [ "$rc" = 0 ]; then
    out="$(runuser -u "$STA_USER" -- ssh -n -o BatchMode=yes -o ConnectTimeout=5 "$AP_HOST" iw dev 2>&1)" || rc=$?
  fi
  if [ "$rc" = 0 ] && ap_reads "$channel" "$width" <<< "$out"; then
    echo "ap_set channel=$channel width_mhz=$width: pass"
    return 0
  fi
  echo "ap_set channel=$channel width_mhz=$width: fail (exit $rc)"
  return 1
}
ap_restore() {
  [ "$AP_CHANGED" = 1 ] || return 0
  ap_set "$AP_RESTORE" | tee -a "$OUT/grid.txt"
}
# Also when the script stops early; the normal end restores before the summary.
trap 'ap_restore || true' EXIT
IFS='/' read -r -a ARMS <<< "$GRID"
for arm in "${ARMS[@]}"; do
  name="${arm%%=*}"
  rest="${arm#*=}"
  # #31: items "ref:NAME=VALUE" go to REF_SET, the rest to the fork.
  args=""
  makers=""
  ap=""
  ps=""
  rate_mask=""
  dset="${REF_SET:-}"
  IFS=',' read -r -a items <<< "$rest"
  for it in "${items[@]}"; do
    case "$it" in
      ref:*) dset="${dset:+$dset,}${it#ref:}" ;;
      ap:*) ap="${it#ap:}" ;;
      ps:*) ps="${it#ps:}" ;;
      # #307: fixes the VHT rate of the fork station (two-stream MCS 8).
      rate:vht2s8) rate_mask="legacy-5 ht-mcs-5 vht-mcs-5 2:8 lgi-5" ;;
      rate:*)
        echo "arm $name: unknown item $it; grid stopped" | tee -a "$OUT/grid.txt"
        RC=1
        break 2
        ;;
      make:*) makers="${makers:+$makers,}${it#make:}" ;;
      *) args="${args:+$args,}$it" ;;
    esac
  done
  dir="$OUT/arm-$name"
  mkdir -p "$dir"
  echo "== arm $name: ${args:-default} arg_makers: ${makers:-none} ref_set: ${dset:-none} ap: ${ap:-as it is} power_save: ${ps:-as it is} rate: ${rate_mask:-as it is}" | tee -a "$OUT/grid.txt"
  # #217: a broken radio from the arm before can stop the whole computer.
  if ! diag_radio_check "$REF_UNIT" > "$dir/radio-check.txt"; then
    cat "$dir/radio-check.txt" >> "$OUT/grid.txt"
    echo "arm $name: the radio check failed; grid stopped" | tee -a "$OUT/grid.txt"
    RC=1
    break
  fi
  cat "$dir/radio-check.txt" >> "$OUT/grid.txt"
  if [ -n "$ap" ] && ! ap_set "$ap" >> "$OUT/grid.txt"; then
    echo "arm $name: the test AP did not take $ap; grid stopped" | tee -a "$OUT/grid.txt"
    RC=1
    break
  fi
  r=0
  AJOB_OUT="$dir" PROBE_SPEED=1 PROBE_READBACK="$READBACK" PROBE_EXTRA_ARGS="${args//,/ }" \
    PROBE_ARG_MAKERS="$makers" REF_SET="$dset" PROBE_POWER_SAVE="$ps" PROBE_CAL="$READBACK" \
    PROBE_RATE_MASK="$rate_mask" \
    bash "$HERE/probe-step3.sh" "$KO" > "$dir/probe.log" 2>&1 || r=$?
  echo "probe exit $r" | tee -a "$OUT/grid.txt"
  [ "$r" = 0 ] || RC=1
  cat "$dir/speed.txt" >> "$OUT/grid.txt" 2>/dev/null || true
  # #239: stalled seconds and frame delivery for each rate.
  if ! python3 "$HERE/measure_dut_frame_delivery.py" --arm-dir "$dir" > "$dir/delivery.txt" 2>&1; then
    echo "arm $name: no delivery summary" | tee -a "$OUT/grid.txt"
    RC=1
  fi
  cat "$dir/delivery.txt" >> "$OUT/grid.txt"
  if grep -q -e 'arm_valid: no' "$dir/speed.txt" 2>/dev/null; then
    echo "arm $name: void, a set value did not arrive" | tee -a "$OUT/grid.txt"
    RC=1
  fi
  # #184: without a station file no later arm can join either, so stop here.
  if grep -q -e '^profile  *none$' "$dir/summary.txt" 2>/dev/null; then
    echo "arm $name: no station file from the test AP (is it up?); grid stopped" | tee -a "$OUT/grid.txt"
    RC=1
    break
  fi
  if ! grep -q -E -e '^fork (down|up) [0-9]+ rc=0 [0-9.]+ MBytes/sec' "$dir/speed.txt" 2>/dev/null; then
    echo "arm $name: no fork speed value" | tee -a "$OUT/grid.txt"
    RC=1
  fi
done
ap_restore || RC=1
AP_CHANGED=0
cat "$OUT/grid.txt"
exit "$RC"
