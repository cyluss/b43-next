#!/usr/bin/env bash
# #96 grid 20: put builds 14631-14633 into the arm cache and look each one up.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
S=/tmp/claude-1000/-home-kang-repos-archlinux/0b94614c-e5ce-4aa6-9b0c-9104cfac06e0/scratchpad/i96
SHA=36fac102fa28e9bae6240a9ae1e3929c3db27d06
K=6.18.62-1-lts
for j in 14631 14632 14633; do
  bash "$HERE/save_arm.sh" "$S/$j/out"
done
bash "$HERE/get_arm.sh" "$SHA" "$K" 96E 96L 96M 96N 96O
bash "$HERE/get_arm.sh" "$SHA" "$K" 96E 96L 96M 96N 96O 96G20A
bash "$HERE/get_arm.sh" "$SHA" "$K" 96E 96L 96M 96N 96O 96G20B
