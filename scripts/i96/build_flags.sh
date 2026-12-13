#!/usr/bin/env bash
# #96: build one arm named by the hash of its macros.
#   build_flags.sh 96E 96L 96M 96N 96O 96G20A
# Each argument is a macro suffix: 96G20A gives -DB43_ARM_96G20A.
# The arm id is the first 10 hex digits of the sha256 of the source commit
# and the sorted, unique macro list. Two different builds can not share a
# name, and the same commit and macros always get the same name. The id,
# commit and macros go to stdout and to $AJOB_OUT_DIR/arm_id.txt.
# Old letter names stay in build_arm.sh.
set -euo pipefail
[ $# -ge 1 ] || { echo "usage: build_flags.sh MACRO..." >&2; exit 2; }
for m in "$@"; do
  case "$m" in
    96[A-Z0-9_]*) ;;
    *) echo "bad macro suffix: $m (want 96...)" >&2; exit 2 ;;
  esac
done
LIST=$(printf '%s\n' "$@" | LC_ALL=C sort -u | tr '\n' ' ')
LIST=${LIST% }
F=$(printf -- '-DB43_ARM_%s ' $LIST)
F=${F% }
# The source commit is part of the id (user 2026-12-14: "소스커밋도 넣기").
# A tree with changes outside a commit has no commit to name, so it fails.
COMMIT=$(git rev-parse HEAD) || { echo "no git commit in the source tree" >&2; exit 2; }
if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
  echo "source tree has uncommitted changes; commit them first" >&2
  exit 2
fi
ID=$(printf '%s %s' "$COMMIT" "$LIST" | sha256sum | cut -c1-10)
OUT=${AJOB_OUT_DIR:-.}
mkdir -p "$OUT"
printf '%s\t%s\t%s\n' "$ID" "$COMMIT" "$LIST" > "$OUT/arm_id.txt"
echo "arm $ID commit $COMMIT macros $LIST"
echo "arm $ID KCFLAGS=$F"
HERE=$(cd "$(dirname "$0")" && pwd)
KVER=${KVER:-6.18.62-1-lts} KCFLAGS="$F" bash "$HERE/../bcm43602/build-module.sh"
