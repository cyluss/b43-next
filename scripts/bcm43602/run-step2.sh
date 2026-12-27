#!/bin/bash
# BCM43602 (#1540) step 2 as one job: build b43-next.ko for the running kernel,
# then probe the card with it and scan once. Run as root on the MacBook from the
# top of the fork.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="${AJOB_OUT:-$PWD/build-out}"
bash "$HERE/build-module.sh"
bash "$HERE/probe-step2.sh" "$OUT/b43-next.ko"
