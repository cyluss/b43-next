#!/usr/bin/env bash
# #96: build one arm of the 2^3 grid. Usage: build_arm.sh b0..b7, c0..c7 or d0..d7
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
  # grid 2: 96E always on, 2^3 grid of 96K, 96H, 96I
  c0) F="-DB43_ARM_96E" ;;
  c1) F="-DB43_ARM_96E -DB43_ARM_96K" ;;
  c2) F="-DB43_ARM_96E -DB43_ARM_96H" ;;
  c3) F="-DB43_ARM_96E -DB43_ARM_96K -DB43_ARM_96H" ;;
  c4) F="-DB43_ARM_96E -DB43_ARM_96I" ;;
  c5) F="-DB43_ARM_96E -DB43_ARM_96K -DB43_ARM_96I" ;;
  c6) F="-DB43_ARM_96E -DB43_ARM_96H -DB43_ARM_96I" ;;
  c7) F="-DB43_ARM_96E -DB43_ARM_96K -DB43_ARM_96H -DB43_ARM_96I" ;;
  # grid 3: 96E always on, 2^3 grid of 96L, 96M, 96N
  d0) F="-DB43_ARM_96E" ;;
  d1) F="-DB43_ARM_96E -DB43_ARM_96L" ;;
  d2) F="-DB43_ARM_96E -DB43_ARM_96M" ;;
  d3) F="-DB43_ARM_96E -DB43_ARM_96L -DB43_ARM_96M" ;;
  d4) F="-DB43_ARM_96E -DB43_ARM_96N" ;;
  d5) F="-DB43_ARM_96E -DB43_ARM_96L -DB43_ARM_96N" ;;
  d6) F="-DB43_ARM_96E -DB43_ARM_96M -DB43_ARM_96N" ;;
  d7) F="-DB43_ARM_96E -DB43_ARM_96L -DB43_ARM_96M -DB43_ARM_96N" ;;
  *) echo "unknown arm $1" >&2; exit 2 ;;
esac
HERE=$(cd "$(dirname "$0")" && pwd)
echo "arm $1 KCFLAGS=$F"
KVER=${KVER:-6.18.62-1-lts} KCFLAGS="$F" bash "$HERE/../bcm43602/build-module.sh"
