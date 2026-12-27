#!/bin/bash
# BCM43602 (#49): read back on the chip the PHY words that the bcm43602_tbl11
# and bcm43602_rxgain arms change, and compare them with the arm's values.
# Needs the debugfs build (B43_NEXT_DEBUG=y) and root.
#
#   bash phy-readback.sh DFS_DIR TBL11 RXGAIN LABEL [PWRDET]
#   PWRDET   the arm's bcm43602_pwrdet_reset_macos (#163). It checks the 12
#            registers of the block that get a fixed value. Arm 1 needs all 12,
#            arm 0 must not have all 12. The line gives the count, not values.
#   DFS_DIR  the device's debugfs directory (/sys/kernel/debug/b43_next/phyN)
#   TBL11    the arm's bcm43602_tbl11 (0 or 1)
#   RXGAIN   the arm's bcm43602_rxgain (0, 1 or 2)
#   LABEL    where in the run the read happens (for example "assoc")
#
# Output, one line per word:
#   readback LABEL NAME want=V got=V ok|MISMATCH
# and last "readback LABEL summary mismatch=N". Values for a 5 GHz channel.
# Exit 0 when every word was read (mismatches are in the summary), 2 when the
# debugfs files are missing. READBACK_STUB=FILE sources FILE after the
# access functions, so a test can replace rb_mmio_write and rb_mmio_read.
#
# PHY access is indirect: MMIO 0x3FC takes the register, 0x3FE gives the
# data. A table cell: PHY 0x00d = table id, 0x00e = offset, then 0x00f (bits
# 15:0), 0x010 (31:16), 0x011 (47:32). The driver uses the same registers, so
# read when the link is idle.
set -euo pipefail
DFS="${1:?debugfs directory}"
TBL11="${2:?tbl11 arm value}"
RXGAIN="${3:?rxgain arm value}"
LABEL="${4:?label}"
PWRDET="${5:-}"

rb_mmio_write() { echo "$1 0x0 $2" > "$DFS/mmio16write"; }
rb_mmio_read() { echo "$1" > "$DFS/mmio16read"; cat "$DFS/mmio16read"; }
rb_ready() { [ -w "$DFS/mmio16write" ] && [ -r "$DFS/mmio16read" ]; }
if [ -n "${READBACK_STUB:-}" ]; then
  # shellcheck disable=SC1090
  . "$READBACK_STUB"
fi

if ! rb_ready; then
  echo "readback $LABEL no debugfs files in $DFS (build with B43_NEXT_DEBUG=y)"
  exit 2
fi

phy_read() { rb_mmio_write 0x3FC "$1"; printf '0x%04x' "$(( $(rb_mmio_read 0x3FE) ))"; }
phy_write() { rb_mmio_write 0x3FC "$1"; rb_mmio_write 0x3FE "$2"; }
tbl_read48() {
  local lo hi d2
  phy_write 0x000d "$1"
  phy_write 0x000e "$2"
  lo=$(phy_read 0x000f)
  hi=$(phy_read 0x0010)
  d2=$(phy_read 0x0011)
  printf '0x%04x%04x%04x' "$((d2))" "$((hi))" "$((lo))"
}

MISMATCH=0
check() {
  local name="$1" want="$2" got="$3" res=ok
  case "$want" in
    not:*) [ "$((got))" != "$((${want#not:}))" ] || res=MISMATCH ;;
    *) [ "$((got))" = "$((want))" ] || res=MISMATCH ;;
  esac
  [ "$res" = ok ] || MISMATCH=$((MISMATCH + 1))
  echo "readback $LABEL $name want=$want got=$got $res"
}

# bcm43602_rxgain: per core, stride 0x200 (b43_phy_ac_rxgain_aa52()).
if [ "$RXGAIN" -ge 1 ]; then w_dd=0x0614; w_t7=0xc4b5; else w_dd=0x0604; w_t7=0xc0b5; fi
if [ "$RXGAIN" -ge 2 ]; then w_e1=0x0028; w_e3=0x0018; w_e5=0x0018
else w_e1=0x0018; w_e3=0x0008; w_e5=0x0008; fi
for core in 0 1 2; do
  s=$((core * 0x200))
  for pair in "06dd:$w_dd" "06e1:$w_e1" "06e3:$w_e3" "06e5:$w_e5"; do
    reg=$(printf '0x%04x' $((0x${pair%%:*} + s)))
    check "phy$reg" "${pair#*:}" "$(phy_read "$reg")"
  done
  off=$(printf '0x%02x' $((0xf9 + core)))
  got=$(tbl_read48 0x0007 "$off")
  check "tbl7[$off]" "$w_t7" "0x$(printf '%04x' $((got & 0xffff)))"
done

# bcm43602_tbl11: head cells 1 and 9 of b43_actab_tbl11_head. With the load
# off the cell must differ from the head value (reset content not known).
for pair in "1:0x000000008250" "9:0x00000004101b"; do
  idx="${pair%%:*}"
  want="${pair#*:}"
  [ "$TBL11" = 1 ] || want="not:$want"
  check "tbl11[$idx]" "$want" "$(tbl_read48 0x0011 "$idx")"
done
# The tail cell, logged for the reset content (no expected value).
echo "readback $LABEL tbl11[463] got=$(tbl_read48 0x0011 463)"
# #163: b43_phy_ac_set_pdet_on_reset(), the plain writes of the rev >= 2 block.
if [ -n "$PWRDET" ]; then
  equal=0
  for pair in 05a2:0x0000 05a3:0x0000 05a4:0x0bb8 05a5:0x0bb8 05a6:0x03e8 05a7:0x03e8 \
              05c6:0x0bb8 05c7:0x0bb8 05c8:0x03e8 05c9:0x03e8 05a8:0xe848 05a9:0x0001; do
    got="$(phy_read "0x${pair%%:*}")"
    if [ "$((got))" = "$((${pair#*:}))" ]; then equal=$((equal + 1)); fi
  done
  res=ok
  if [ "$((PWRDET & 1))" = 1 ]; then
    [ "$equal" = 12 ] || res=MISMATCH
  else
    [ "$equal" != 12 ] || res=MISMATCH
  fi
  [ "$res" = ok ] || MISMATCH=$((MISMATCH + 1))
  echo "readback $LABEL pwrdet arm=$PWRDET equal=$equal of 12 $res"
fi
echo "readback $LABEL summary mismatch=$MISMATCH"
exit 0
