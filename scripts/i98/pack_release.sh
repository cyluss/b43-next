#!/usr/bin/env bash
# #98: gzip -9n the release for the upstream traces repository and print its
# line count and SHA-256. Runs on mbp.
#   pack_release.sh RELEASE_OPS
set -euo pipefail
OUT=${AJOB_OUT_DIR:?}
gzip -9n -c "$1" > "$OUT/vfio-attach-redacted-ops.txt.gz"
wc -l < "$1" | tee "$OUT/line_count.txt"
sha256sum "$OUT/vfio-attach-redacted-ops.txt.gz" | tee "$OUT/sha256.txt"
