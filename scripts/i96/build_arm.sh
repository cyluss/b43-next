#!/usr/bin/env bash
# #96: build one arm of the 2^3 grid. Usage: build_arm.sh b0..b7, c0..c7, d0..d7, e0..e3, f0, f1, g1 or h0..h3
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
  # grid 4: 96E 96L 96M 96N always on, 2^2 grid of 96O, 96P
  e0) F="-DB43_ARM_96E -DB43_ARM_96L -DB43_ARM_96M -DB43_ARM_96N" ;;
  e1) F="-DB43_ARM_96E -DB43_ARM_96L -DB43_ARM_96M -DB43_ARM_96N -DB43_ARM_96O" ;;
  e2) F="-DB43_ARM_96E -DB43_ARM_96L -DB43_ARM_96M -DB43_ARM_96N -DB43_ARM_96P" ;;
  e3) F="-DB43_ARM_96E -DB43_ARM_96L -DB43_ARM_96M -DB43_ARM_96N -DB43_ARM_96O -DB43_ARM_96P" ;;
  # grid 5: e1 plus the pulses before the per-tune tempsense (96Q)
  f0) F="-DB43_ARM_96E -DB43_ARM_96L -DB43_ARM_96M -DB43_ARM_96N -DB43_ARM_96O" ;;
  f1) F="-DB43_ARM_96E -DB43_ARM_96L -DB43_ARM_96M -DB43_ARM_96N -DB43_ARM_96O -DB43_ARM_96Q" ;;
  # grid 6: f0 plus the pulses once before watchdog tempsense call 2 (96R)
  g1) F="-DB43_ARM_96E -DB43_ARM_96L -DB43_ARM_96M -DB43_ARM_96N -DB43_ARM_96O -DB43_ARM_96R" ;;
  # grid 7: f0 plus radio init replay (96S) and PLL replay (96T) before call 2
  h0) F="-DB43_ARM_96E -DB43_ARM_96L -DB43_ARM_96M -DB43_ARM_96N -DB43_ARM_96O" ;;
  h1) F="-DB43_ARM_96E -DB43_ARM_96L -DB43_ARM_96M -DB43_ARM_96N -DB43_ARM_96O -DB43_ARM_96S" ;;
  h2) F="-DB43_ARM_96E -DB43_ARM_96L -DB43_ARM_96M -DB43_ARM_96N -DB43_ARM_96O -DB43_ARM_96T" ;;
  h3) F="-DB43_ARM_96E -DB43_ARM_96L -DB43_ARM_96M -DB43_ARM_96N -DB43_ARM_96O -DB43_ARM_96S -DB43_ARM_96T" ;;
  *) echo "unknown arm $1" >&2; exit 2 ;;
esac
HERE=$(cd "$(dirname "$0")" && pwd)
echo "arm $1 KCFLAGS=$F"
KVER=${KVER:-6.18.62-1-lts} KCFLAGS="$F" bash "$HERE/../bcm43602/build-module.sh"
