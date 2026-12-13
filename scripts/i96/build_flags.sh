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
# An ajob source copy has no .git. Submit with
#   --src-ref SHA ... -- env SRC_COMMIT=SHA bash scripts/i96/build_flags.sh ...
# --src-ref stages a clean tree of that commit, so the tree is that commit.
# In a git checkout the commit comes from git, and a dirty tree fails.
if [ -d .git ] || [ -f .git ]; then
  COMMIT=$(git rev-parse HEAD)
  if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
    echo "source tree has uncommitted changes; commit them first" >&2
    exit 2
  fi
  if [ -n "${SRC_COMMIT:-}" ] && [ "$SRC_COMMIT" != "$COMMIT" ]; then
    echo "SRC_COMMIT $SRC_COMMIT is not HEAD $COMMIT" >&2
    exit 2
  fi
else
  COMMIT=${SRC_COMMIT:-}
  case "$COMMIT" in
    [0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]*) ;;
    *) echo "no .git: set SRC_COMMIT to the --src-ref commit (full sha)" >&2; exit 2 ;;
  esac
  [ ${#COMMIT} -eq 40 ] || { echo "SRC_COMMIT must be a full 40-digit sha" >&2; exit 2; }
fi
HERE=$(cd "$(dirname "$0")" && pwd)
KVER=${KVER:-6.18.62-1-lts}
# shellcheck disable=SC2086
ID=$(bash "$HERE/arm_id.sh" "$COMMIT" "$KVER" $LIST)
OUT=${AJOB_OUT_DIR:-.}
mkdir -p "$OUT"
printf '%s\t%s\t%s\t%s\n' "$ID" "$COMMIT" "$KVER" "$LIST" > "$OUT/arm_id.txt"
# The build environment that is not in the id (see arm_id.sh).
{ cc --version | head -n 1; ld --version | head -n 1; } > "$OUT/toolchain.txt"
echo "arm $ID commit $COMMIT kver $KVER macros $LIST"
echo "arm $ID toolchain $(head -n 1 "$OUT/toolchain.txt")"
echo "arm $ID KCFLAGS=$F"
KVER="$KVER" KCFLAGS="$F" bash "$HERE/../bcm43602/build-module.sh"
