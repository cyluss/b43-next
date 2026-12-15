#!/usr/bin/env bash
# #96: put one finished build into the arm cache.
#   save_arm.sh BUILD_OUT_DIR
# BUILD_OUT_DIR holds arm_id.txt (ID, SHA, MACROS), b43-next.ko and
# b43-next.ko.sha256 from build_flags.sh. The id is computed again from the
# sha and macros; a mismatch, a bad module hash, or a different module
# already cached under the same id stops the save.
set -euo pipefail
[ $# -eq 1 ] || { echo "usage: save_arm.sh BUILD_OUT_DIR" >&2; exit 2; }
B=$1
HERE=$(cd "$(dirname "$0")" && pwd)
CACHE=${ARM_CACHE:-/home/kang/worktree/b43-next/arm-cache}
IFS=$'\t' read -r ID SHA KVER LIST < "$B/arm_id.txt"
# shellcheck disable=SC2086
CALC=$(bash "$HERE/arm_id.sh" "$SHA" "$KVER" $LIST)
[ "$CALC" = "$ID" ] || { echo "arm_id.txt says $ID, sha and macros give $CALC" >&2; exit 2; }
want=$(cut -d' ' -f1 "$B/b43-next.ko.sha256")
have=$(sha256sum "$B/b43-next.ko" | cut -d' ' -f1)
[ "$want" = "$have" ] || { echo "module sha256 does not match its .sha256 file" >&2; exit 2; }
D=$CACHE/$ID
[ -f "$B/toolchain.txt" ] || { echo "no toolchain.txt in $B" >&2; exit 2; }
if [ -f "$D/b43-next.ko" ]; then
  cmp -s "$D/toolchain.txt" "$B/toolchain.txt" \
    || { echo "cache $ID was built with another toolchain; not replaced" >&2; exit 2; }
  old=$(sha256sum "$D/b43-next.ko" | cut -d' ' -f1)
  if [ "$old" = "$have" ]; then echo "already cached $ID"; exit 0; fi
  echo "cache $ID holds a different module (build not reproducible?); not replaced" >&2
  exit 2
fi
mkdir -p "$D"
cp "$B/b43-next.ko" "$D/b43-next.ko"
printf '%s  b43-next.ko\n' "$have" > "$D/b43-next.ko.sha256"
cp "$B/arm_id.txt" "$D/arm_id.txt"
cp "$B/toolchain.txt" "$D/toolchain.txt"
echo "saved $ID $D/b43-next.ko"
