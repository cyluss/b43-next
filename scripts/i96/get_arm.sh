#!/usr/bin/env bash
# #96: look up a built arm in the arm cache before a build.
#   get_arm.sh SHA KVER MACRO...
# Prints "hit ID KO_PATH" and exits 0 when the cache holds the module of
# this id and its sha256 still matches. Prints "miss ID" and exits 3 when
# a build is needed. Cache: $ARM_CACHE (default below), one directory per id
# with b43-next.ko, b43-next.ko.sha256 and arm_id.txt (save_arm.sh).
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
CACHE=${ARM_CACHE:-/home/kang/worktree/b43-next/arm-cache}
ID=$(bash "$HERE/arm_id.sh" "$@")
D=$CACHE/$ID
if [ -f "$D/b43-next.ko" ] && [ -f "$D/b43-next.ko.sha256" ]; then
  want=$(cut -d' ' -f1 "$D/b43-next.ko.sha256")
  have=$(sha256sum "$D/b43-next.ko" | cut -d' ' -f1)
  if [ "$want" = "$have" ]; then
    echo "hit $ID $D/b43-next.ko"
    exit 0
  fi
  echo "cache entry $ID has a module whose sha256 does not match; rebuild" >&2
fi
echo "miss $ID"
exit 3
