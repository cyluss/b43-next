#!/usr/bin/env bash
# #89: make the redacted macOS ops release on mbp. Usage: redact_release.sh MAC_OPS
# Writes release.ops to $AJOB_OUT_DIR and fails if the check finds a leak.
set -euo pipefail
OPS=$1
OUT=${AJOB_OUT_DIR:?}
HERE=$(cd "$(dirname "$0")" && pwd)
SPANS=10116:27879,41397:58125,91486:108281,149185:165977,208386:225165,262586:279366,316787:333583,354139:370941,375173:375563
python3 -I "$HERE/redact_trace.py" "$OPS" --spans "$SPANS" --out "$OUT/release.ops" | tee "$OUT/redact.txt"
