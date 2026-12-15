#!/usr/bin/env bash
# #104: build Linux wl 6.30.223.271 against one kernel build dir.
#   bash scripts/i104/build_wl.sh KDIR
# K0: KDIR=/usr/lib/modules/6.18.62-1-lts/build (stock headers).
# K1: build_guest_kernel.sh calls this with its own tree.
# Source: the Arch broadcom-wl-dkms package (6.30.223.271-50). Its
# /usr/src/broadcom-wl-6.30.223.271 is the tree with the Arch patches already
# applied, and its Makefile links /usr/lib/broadcom-wl-dkms/wlc_hybrid.o_shipped.
# The tree is copied to a temp dir, so /usr/src stays untouched.
# Writes $AJOB_OUT_DIR/$OUT_SUB/wl.ko and wl.sha256.txt (OUT_SUB default k0).
set -euo pipefail
[ $# -eq 1 ] || { echo "usage: build_wl.sh KDIR" >&2; exit 2; }
KDIR=$1
WL_SRC=${WL_SRC:-/usr/src/broadcom-wl-6.30.223.271}
BLOB=/usr/lib/broadcom-wl-dkms/wlc_hybrid.o_shipped
OUT=${AJOB_OUT_DIR:?set AJOB_OUT_DIR}/${OUT_SUB:-k0}
[ -f "$KDIR/Makefile" ] || { echo "no kernel build dir $KDIR" >&2; exit 2; }
[ -f "$KDIR/Module.symvers" ] || { echo "no Module.symvers in $KDIR" >&2; exit 2; }
[ -f "$WL_SRC/Makefile" ] || { echo "no $WL_SRC (install broadcom-wl-dkms 6.30.223.271-50)" >&2; exit 2; }
[ -f "$BLOB" ] || { echo "no $BLOB" >&2; exit 2; }
mkdir -p "$OUT"
W=$(mktemp -d "${TMPDIR:-/tmp}/i104-wl.XXXXXX")
trap 'rm -rf "$W"' EXIT
cp -r "$WL_SRC/." "$W/"
KBUILD_NOPEDANTIC=1 make -C "$KDIR" M="$W" -j"${JOBS:-$(nproc)}" modules
cp "$W/wl.ko" "$OUT/wl.ko"
KREL=$(make -C "$KDIR" -s kernelrelease)
VM=$(modinfo -F vermagic "$OUT/wl.ko")
case "$VM" in
  "$KREL "*) ;;
  *) echo "wl.ko vermagic '$VM' does not match $KREL" >&2; exit 1 ;;
esac
{
  echo "kdir $KDIR"
  echo "kernelrelease $KREL"
  echo "vermagic $VM"
  echo "pkg $(pacman -Q broadcom-wl-dkms 2> /dev/null || echo unknown)"
  sha256sum "$BLOB" "$OUT/wl.ko"
} > "$OUT/wl.sha256.txt"
cat "$OUT/wl.sha256.txt"
