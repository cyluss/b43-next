#!/bin/bash
# BCM43602 (#1542) step 3 as one job: build b43-next.ko for the running kernel,
# then probe the card with TX on, associate with the home AP on 5 GHz and ping
# the gateway. Run as root on the MacBook from the top of the fork.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="${AJOB_OUT:-$PWD/build-out}"
bash "$HERE/build-module.sh"
bash "$HERE/probe-step3.sh" "$OUT/b43-next.ko"
