#!/usr/bin/env bash
# #96: build one arm of the 2^3 grid. Usage: build_arm.sh b0..b7
set -euo pipefail
case "$1" in
  b0) F="" ;;
  b1) F="-DB43_ARM_96E" ;;
  b2) F="-DB43_ARM_96F" ;;
  b3) F="-DB43_ARM_96E -DB43_ARM_96F" ;;
  b4) F="-DB43_ARM_96G" ;;
  b5) F="-DB43_ARM_96E -DB43_ARM_96G" ;;
  b6) F="-DB43_ARM_96F -DB43_ARM_96G" ;;
  b7) F="-DB43_ARM_96E -DB43_ARM_96F -DB43_ARM_96G" ;;
  *) echo "unknown arm $1" >&2; exit 2 ;;
esac
HERE=$(cd "$(dirname "$0")" && pwd)
echo "arm $1 KCFLAGS=$F"
KVER=${KVER:-6.18.62-1-lts} KCFLAGS="$F" bash "$HERE/../bcm43602/build-module.sh"
