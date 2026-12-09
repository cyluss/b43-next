#!/bin/bash
# Prepare a Linux tree for the kernel-source steps of run-suite.sh (txhdr,
# phy_ht, phy_n, phy_lcn, integration): the same steps as "Linux 6.18" in
# .github/workflows/tests.yml. Usage: prepare-linux.sh DIR
#
# DIR with the stamp file of a finished run for this tag: do nothing.
# DIR missing: clone the tag (depth 1), configure, modules_prepare, stamp.
# DIR present without the stamp: fail. It may hold other data or a run that
# stopped halfway; this script does not delete it. Remove it by hand.
#
# Needs: git, make, gcc, bc, bison, flex, libelf headers, network access.
set -euo pipefail

TAG=v6.18
URL=https://github.com/torvalds/linux
STAMP_NAME=.b43-next-prepared

if [ "$#" -ne 1 ] || [ -z "$1" ]; then
  echo "usage: $0 DIR" >&2
  exit 2
fi
dir="$1"
stamp="$dir/$STAMP_NAME"

if [ -f "$stamp" ] && [ "$(cat "$stamp")" = "$TAG" ]; then
  echo "prepare-linux: $dir is prepared for $TAG"
  exit 0
fi
if [ -e "$dir" ]; then
  echo "prepare-linux: $dir exists but has no $STAMP_NAME for $TAG." >&2
  echo "prepare-linux: not touching it. Remove it or give another DIR." >&2
  exit 1
fi

mkdir -p "$(dirname "$dir")"
git clone -q --depth 1 --branch "$TAG" "$URL" "$dir"
cd "$dir"
make defconfig
scripts/config --module B43
make -j"$(nproc)" olddefconfig modules_prepare
printf '%s\n' "$TAG" >"$STAMP_NAME"
echo "prepare-linux: $dir is prepared for $TAG"
