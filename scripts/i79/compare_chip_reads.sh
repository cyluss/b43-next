#!/bin/bash
# #79: chip reads of our attach against the macOS reads. Runs on mbp; the
# traces stay there. Writes counts (and triage with register addresses only)
# to $AJOB_OUT_DIR.
#   compare_chip_reads.sh HWRUN_DIR phases          macOS phase table
#   compare_chip_reads.sh HWRUN_DIR S:E [S:E ...]   equiv.py --hw on these phases
set -euo pipefail
RUN=$1; shift
HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE/../.." && pwd)
. "$REPO/test/paths.sh"
OUT=${AJOB_OUT_DIR:-$PWD/out}; mkdir -p "$OUT"
T=$RUN/decode; mkdir -p "$T"
# MAC_OPS: a macOS ops file decoded by an earlier run, used instead of a new decode
if [ -n "${MAC_OPS:-}" ] && [ ! -s "$T/mac.ops" ]; then ln -s "$MAC_OPS" "$T/mac.ops"; fi
if [ ! -s "$T/mac.ops" ]; then
  # the macOS capture is not in the traces repo on this host: MAC_TRACE names it
  MAC=${MAC_TRACE:?compare_chip_reads.sh: give MAC_OPS (decoded ops) or MAC_TRACE (raw capture)}
  # some lines of the raw capture carry a timestamp without fraction, which
  # the qemu-vfio parser does not take: give them .000000.
  sed -E 's/(T[0-9]{2}:[0-9]{2}:[0-9]{2})Z/\1.000000Z/' "$MAC" > "$T/mac.log"
  b43trace bus.mmio2ops --format qemu-vfio "$T/mac.log" -o "$T/mac.ops"
  rm -f "$T/mac.log"
fi
if [ ! -s "$T/hw.ops" ]; then
  b43trace bus.mmio2ops --format qemu-vfio "$RUN/trace-1.log" -o "$T/hw.ops" 2>/dev/null
fi
{
  echo "mac ops $(grep -c . "$T/mac.ops"), PHY $(grep -c ' PHY\.' "$T/mac.ops"), RAD $(grep -c ' RAD\.' "$T/mac.ops")"
  echo "hw ops $(grep -c . "$T/hw.ops"), PHY $(grep -c ' PHY\.' "$T/hw.ops"), RAD $(grep -c ' RAD\.' "$T/hw.ops")"
  echo "hw PHY.RD $(grep -c ' PHY\.RD' "$T/hw.ops"), RAD.RD $(grep -c ' RAD\.RD' "$T/hw.ops")"
} | tee "$OUT/counts.txt"
if [ "$1" = phases ]; then
  python3 "$REPO/test/phy_ac/phases.py" "$T/mac.ops" | tee "$OUT/phases.txt"
  exit 0
fi
python3 "$REPO/test/phy_ac/equiv.py" "$T/mac.ops" "$T/hw.ops" "$@" --hw "$T/hw.ops" --out "$OUT" | tee "$OUT/equiv.txt"
