#!/bin/bash
# BCM43602 (#1539): build b43-next.ko with the AC-PHY family only, against the
# running kernel of the host, and keep the module and its facts in $AJOB_OUT.
# Run from the top of the tree. Exit 0 only when the module was built.
set -euo pipefail
out="${AJOB_OUT:-${AJOB_OUT_DIR:-$PWD/build-out}}"
mkdir -p "$out"
kver="${KVER:-$(uname -r)}"
echo "kernel $kver"
echo "commit $(git rev-parse HEAD 2>&1 || echo unknown)"
make KVER="$kver" B43_NEXT_PHYS=ac 2>&1 | tee "$out/build.log"
ko="$(find . -name b43-next.ko -newer Makefile -print -quit)"
if [ -z "$ko" ]; then
  echo "no b43-next.ko was built" >&2
  exit 1
fi
cp "$ko" "$out/b43-next.ko"
sha256sum "$out/b43-next.ko" | tee "$out/b43-next.ko.sha256"
modinfo "$out/b43-next.ko" | grep -E '^(vermagic|alias|parm|filename)' | sed -n '1,40p' | tee "$out/modinfo.txt"
echo "built $ko"
