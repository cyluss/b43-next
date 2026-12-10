#!/bin/bash
# BCM43602 (#1547): several arms in one job. Build b43-next.ko once, then run
# probe-step3.sh once per arm with that arm's module arguments. Each run
# measures the daily driver first and gives the card back at its end, so each
# arm has a baseline from the same minutes. Run as root on the MacBook from
# the top of the fork.
#
#   GRID="name=args/name=args" bash scripts/bcm43602/run-grid.sh
#   args are module arguments split on commas, empty for the default. Arms
#   split on "/" (the job command may not hold a ";").
#   #31: an item "daily:NAME=VALUE" is not a fork argument. It goes to that
#   arm's DAILY_SET (daily driver parameter, set at load time through a
#   modprobe.d file and read back by probe-step3.sh). Example: GRID='base=/r0=daily:txrate_vht=0'. A DAILY_SET
#   in the environment applies to every arm, before the arm's own items.
# Each arm writes into $AJOB_OUT/arm-<name>/. grid.txt lists every arm's
# speed lines. The exit code is 1 when a probe run fails its cleanup.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="${AJOB_OUT:-$PWD/build-out}"
GRID="${GRID:?set GRID, e.g. GRID='base=/novht=bcm43602_vht=0'}"
# #49: the debugfs build, so each arm reads back its PHY words on the chip
# (phy-readback.sh). GRID_READBACK=0 builds and runs without it.
READBACK="${GRID_READBACK:-1}"
if [ "$READBACK" = 1 ]; then
  B43_NEXT_DEBUG=y bash "$HERE/build-module.sh"
else
  bash "$HERE/build-module.sh"
fi
KO="$OUT/b43-next.ko"
RC=0
: > "$OUT/grid.txt"
IFS='/' read -r -a ARMS <<< "$GRID"
for arm in "${ARMS[@]}"; do
  name="${arm%%=*}"
  rest="${arm#*=}"
  # #31: items "daily:NAME=VALUE" go to DAILY_SET, the rest to the fork.
  args=""
  dset="${DAILY_SET:-}"
  IFS=',' read -r -a items <<< "$rest"
  for it in "${items[@]}"; do
    case "$it" in
      daily:*) dset="${dset:+$dset,}${it#daily:}" ;;
      *) args="${args:+$args,}$it" ;;
    esac
  done
  dir="$OUT/arm-$name"
  mkdir -p "$dir"
  echo "== arm $name: ${args:-default} daily_set: ${dset:-none}" | tee -a "$OUT/grid.txt"
  r=0
  AJOB_OUT="$dir" PROBE_SPEED=1 PROBE_READBACK="$READBACK" PROBE_EXTRA_ARGS="${args//,/ }" DAILY_SET="$dset" \
    bash "$HERE/probe-step3.sh" "$KO" > "$dir/probe.log" 2>&1 || r=$?
  echo "probe exit $r" | tee -a "$OUT/grid.txt"
  [ "$r" = 0 ] || RC=1
  cat "$dir/speed.txt" >> "$OUT/grid.txt" 2>/dev/null || true
done
cat "$OUT/grid.txt"
exit "$RC"
