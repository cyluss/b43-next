#!/usr/bin/env bash
# #96: print the arm id of a source commit, target kernel and macros.
#   arm_id.sh SHA KVER MACRO...
# The id is the first 10 hex digits of sha256("SHA KVER MACROS"), where
# MACROS is the sorted, unique macro list joined by spaces. build_flags.sh,
# get_arm.sh and save_arm.sh all name arms with this one function.
# The compiler is not in the id: the submitter (mbp) can not read the build
# host's compiler before the build. build_flags.sh records it in
# toolchain.txt, and save_arm.sh refuses a cache entry built by another one.
set -euo pipefail
[ $# -ge 3 ] || { echo "usage: arm_id.sh SHA KVER MACRO..." >&2; exit 2; }
SHA=$1; KVER=$2; shift 2
[ ${#SHA} -eq 40 ] || { echo "SHA must be a full 40-digit sha" >&2; exit 2; }
LIST=$(printf '%s\n' "$@" | LC_ALL=C sort -u | tr '\n' ' ')
LIST=${LIST% }
printf '%s %s %s' "$SHA" "$KVER" "$LIST" | sha256sum | cut -c1-10
