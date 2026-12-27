#!/usr/bin/env bash
# #96: write KO.sha256 next to the daily driver module of build 14636,
# so that run_grid.sh can check its arrival.
set -euo pipefail
D=/tmp/claude-1000/-home-kang-repos-archlinux/0b94614c-e5ce-4aa6-9b0c-9104cfac06e0/scratchpad/i96/14636/out
cd "$D"
sha256sum bcm43602_min_drv.ko > bcm43602_min_drv.ko.sha256
cat bcm43602_min_drv.ko.sha256
modinfo -F vermagic bcm43602_min_drv.ko
