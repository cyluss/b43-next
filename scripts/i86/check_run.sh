#!/bin/bash
# #86: chip-read compare and first-difference walk for one fork run.
# Runs on mbp; writes counts, op numbers and masks only to $AJOB_OUT_DIR.
#   check_run.sh HWRUN_DIR MAC_OPS
set -euo pipefail
RUN=$1; MAC=$2
HERE=$(cd "$(dirname "$0")" && pwd)
MAC_OPS=$MAC bash "$HERE/../i79/compare_chip_reads.sh" "$RUN" \
  10116:27879 41397:58125 91486:108281 149185:165977 \
  208386:225165 262586:279366 316787:333583 354139:370941
bash "$HERE/find_divergence.sh" "$MAC" "$RUN/decode/hw.ops"
