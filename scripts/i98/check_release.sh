#!/usr/bin/env bash
# #98: make the release again and count key port accesses in it and in the
# full macOS ops. Runs on mbp. Writes counts only to $AJOB_OUT_DIR.
#   check_release.sh MAC_OPS
set -euo pipefail
OPS=$1
OUT=${AJOB_OUT_DIR:?}
HERE=$(cd "$(dirname "$0")" && pwd)
bash "$HERE/../i89/redact_release.sh" "$OPS"
echo "== release"
python3 -I "$HERE/key_ports.py" "$OUT/release.ops" | tee "$OUT/key_ports_release.txt"
echo "== full"
python3 -I "$HERE/key_ports.py" "$OPS" | tee "$OUT/key_ports_full.txt"
