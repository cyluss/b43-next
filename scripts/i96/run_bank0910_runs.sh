#!/usr/bin/env bash
# #96: the PHY 0x0910 bank writes of fork run 1 against fork runs 2 and 3
# (same module). Run-to-run change means the value follows the noise
# measured at run time. Bit counts per nibble only, no values.
#   run_bank0910_runs.sh RUN1_DIR RUN2_DIR RUN3_DIR
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
R1=$1/decode/hw.ops
for other in "$2" "$3"; do
  for r in "PHY 0x0910" "PHY 0x0911"; do
    echo "== run1 vs $(basename "$other") $r"
    bash "$HERE/../regtrace/run_pair_rw.sh" "$R1" "$other/decode/hw.ops" "$r" 4 || echo "pair exit $?"
  done
done
