#!/usr/bin/env bash
# #98 (b43-next-traces #1): make the release again with the job 14104 spans
# (start op 10116), keeping SROM reads with MAC words 0, and srom.txt from
# all SROM reads of the whole capture (MAC words 0). Runs on mbp. The raw
# ops stay on mbp. Only the redacted outputs and counts go to $AJOB_OUT_DIR.
#   make_segment_release.sh MAC_OPS
# Fails if the leak check finds a MAC word, a MAC part, a key port row,
# PCI config or BAR2 line in release.ops or srom.txt.
set -euo pipefail
OPS=$1
OUT=${AJOB_OUT_DIR:?}
HERE=$(cd "$(dirname "$0")" && pwd)
python3 -I "$HERE/redact_segment.py" "$OPS" --out-dir "$OUT" | tee "$OUT/redact.txt"
# report only: key_ports.py also counts PHY/RAD registers 0x1e5 and 0x7ca,
# which are not key ports. redact_segment.py fails on real key port rows.
echo "== key port numbers in release (all spaces)"
python3 -I "$HERE/key_ports.py" "$OUT/release.ops" | tee "$OUT/key_ports_release.txt"
gzip -9n -c "$OUT/release.ops" > "$OUT/vfio-attach-redacted-ops.txt.gz"
wc -l < "$OUT/release.ops" | tee "$OUT/line_count.txt"
sha256sum "$OUT/vfio-attach-redacted-ops.txt.gz" "$OUT/srom.txt" | tee "$OUT/sha256.txt"
rm -f "$OUT/release.ops"
