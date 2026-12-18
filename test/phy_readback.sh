#!/bin/bash
# #49: scripts/bcm43602/phy-readback.sh against a stubbed chip. The stub keeps
# PHY registers and table cells in memory behind the 0x3FC/0x3FE access. Runs
# rxgain=1 tbl11=1 (all words match), then the same chip judged as rxgain=0
# tbl11=0 (mismatches). Exit 0 when the lines and summaries are as expected.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
RB="$HERE/../scripts/bcm43602/phy-readback.sh"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

cat > "$TMP/stub.sh" <<'EOF'
declare -A PHY=()
declare -A TBL=()
SEL=0
for c in 0 1 2; do
  s=$((c * 0x200))
  PHY[$((0x06dd + s))]=$((0x0614))
  PHY[$((0x06e1 + s))]=$((0x0018))
  PHY[$((0x06e3 + s))]=$((0x0008))
  PHY[$((0x06e5 + s))]=$((0x0008))
  TBL[7:$((0xf9 + c))]=$((0xc4b5))
done
TBL[17:1]=$((0x8250))
TBL[17:9]=$((0x4101b))
rb_ready() { return 0; }
# Table data registers read the cell at PHY 0x00d/0x00e.
cell() { echo "${TBL[$((PHY[13])):$((PHY[14]))]:-0}"; }
rb_mmio_write() {
  if [ "$(($1))" = $((0x3FC)) ]; then SEL=$(($2)); else PHY[$SEL]=$(($2)); fi
}
rb_mmio_read() {
  case "$SEL" in
    15) printf '0x%04X\n' $(( $(cell) & 0xffff )) ;;
    16) printf '0x%04X\n' $(( ($(cell) >> 16) & 0xffff )) ;;
    17) printf '0x%04X\n' $(( ($(cell) >> 32) & 0xffff )) ;;
    *) printf '0x%04X\n' "${PHY[$SEL]:-0}" ;;
  esac
}
EOF

READBACK_STUB="$TMP/stub.sh" bash "$RB" "$TMP" 1 1 assoc > "$TMP/ok.txt"
READBACK_STUB="$TMP/stub.sh" bash "$RB" "$TMP" 0 0 assoc > "$TMP/bad.txt"
cat "$TMP/ok.txt"
fail=0
expect() { grep -qxF -- "$2" "$1" || { echo "missing in $1: $2"; fail=1; }; }
expect "$TMP/ok.txt" "readback assoc phy0x06dd want=0x0614 got=0x0614 ok"
expect "$TMP/ok.txt" "readback assoc phy0x0add want=0x0614 got=0x0614 ok"
expect "$TMP/ok.txt" "readback assoc tbl7[0xfb] want=0xc4b5 got=0xc4b5 ok"
expect "$TMP/ok.txt" "readback assoc tbl11[1] want=0x000000008250 got=0x000000008250 ok"
expect "$TMP/ok.txt" "readback assoc tbl11[9] want=0x00000004101b got=0x00000004101b ok"
expect "$TMP/ok.txt" "readback assoc summary mismatch=0"
expect "$TMP/bad.txt" "readback assoc phy0x06dd want=0x0604 got=0x0614 MISMATCH"
expect "$TMP/bad.txt" "readback assoc tbl11[1] want=not:0x000000008250 got=0x000000008250 MISMATCH"
# 3 cores x (0x06dd + table 7) + 2 table 0x11 cells.
expect "$TMP/bad.txt" "readback assoc summary mismatch=8"

# No debugfs files: exit 2 and a line that names the build flag.
rc=0
bash "$RB" "$TMP/none" 1 0 assoc > "$TMP/none.txt" || rc=$?
[ "$rc" = 2 ] || { echo "no-debugfs exit $rc, want 2"; fail=1; }
grep -q 'B43_NEXT_DEBUG=y' "$TMP/none.txt" || { echo "no-debugfs line missing"; fail=1; }

# #185: the power detector words of #163 (fifth argument = the arm). The chip of
# the stub has all 12 words, so arm 1 passes and arm 0 fails.
cp "$TMP/stub.sh" "$TMP/pwrdet.sh"
cat >> "$TMP/pwrdet.sh" <<'EOF'
PHY[$((0x05a2))]=0; PHY[$((0x05a3))]=0
for r in 0x05a4 0x05a5 0x05c6 0x05c7; do PHY[$((r))]=$((0x0bb8)); done
for r in 0x05a6 0x05a7 0x05c8 0x05c9; do PHY[$((r))]=$((0x03e8)); done
PHY[$((0x05a8))]=$((0xe848)); PHY[$((0x05a9))]=1
EOF
READBACK_STUB="$TMP/pwrdet.sh" bash "$RB" "$TMP" 1 1 assoc 1 > "$TMP/pd1.txt"
READBACK_STUB="$TMP/pwrdet.sh" bash "$RB" "$TMP" 1 1 assoc 0 > "$TMP/pd0.txt"
READBACK_STUB="$TMP/stub.sh" bash "$RB" "$TMP" 1 1 assoc 0 > "$TMP/pd0off.txt"
expect "$TMP/pd1.txt" "readback assoc pwrdet arm=1 equal=12 of 12 ok"
expect "$TMP/pd1.txt" "readback assoc summary mismatch=0"
expect "$TMP/pd0.txt" "readback assoc pwrdet arm=0 equal=12 of 12 MISMATCH"
expect "$TMP/pd0off.txt" "readback assoc pwrdet arm=0 equal=2 of 12 ok"

# #185: debugfs uses KBUILD_MODNAME, which has an underscore.
PROBE="$HERE/../scripts/bcm43602/probe-step3.sh"
grep -qF -- '/sys/kernel/debug/b43_next}' "$PROBE" || { echo "probe: wrong debugfs folder"; fail=1; }

[ "$fail" = 0 ] && echo "phy_readback: ok"
exit "$fail"
