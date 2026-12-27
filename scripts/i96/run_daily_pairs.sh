#!/usr/bin/env bash
# #96: the first 4 writes and reads of each register that the daily driver
# matches with macOS and the fork does not (fork 14634 663ee01d03-1 against
# daily 14640 daily-1). Bit counts per nibble only, no values.
#   run_daily_pairs.sh FORK_RUN_DIR DAILY_RUN_DIR
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
A=$1/decode/hw.ops
B=$2/decode/hw.ops
for r in "PHY 0x0140" "PHY 0x040a" \
         "PHY 0x0910" "PHY 0x0911" "PHY 0x0912" "PHY 0x0913" \
         "PHY 0x0b10" "PHY 0x0b11" "PHY 0x0b12" "PHY 0x0b13" \
         "RAD 0x0170" "RAD 0x0370" "RAD 0x0570"; do
  echo "== $r"
  bash "$HERE/../regtrace/run_pair_rw.sh" "$A" "$B" "$r" 4 || echo "pair exit $?"
done
