#!/bin/bash
# BCM43602 (#1539) step 1 as one job: build b43-next.ko for the running kernel,
# then probe the card with it. Run as root on the MacBook from the top of the fork.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="${AJOB_OUT:-$PWD/build-out}"
bash "$HERE/build-module.sh"
bash "$HERE/probe-step1.sh" "$OUT/b43-next.ko"
