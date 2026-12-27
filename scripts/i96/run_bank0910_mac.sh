#!/usr/bin/env bash
# #96: writes and reads of the PHY 0x0910 bank, fork and daily against macOS.
# Bit counts per nibble only, no values.
#   run_bank0910_mac.sh FORK_RUN_DIR DAILY_RUN_DIR MAC_OPS
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
F=$1/decode/hw.ops
D=$2/decode/hw.ops
M=$3
for r in "PHY 0x0910" "PHY 0x0b10"; do
  echo "== fork vs mac $r"
  bash "$HERE/../regtrace/run_pair_rw.sh" "$F" "$M" "$r" 4 || echo "pair exit $?"
  echo "== daily vs mac $r"
  bash "$HERE/../regtrace/run_pair_rw.sh" "$D" "$M" "$r" 4 || echo "pair exit $?"
done
