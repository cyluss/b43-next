#!/bin/bash
# The pull request test gate: build the module, then run every part under
# test/ that has a gates.sh or a check.sh. One line per part at the end.
# Exit 1 when the build or any part that ran failed.
set -euo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"

# Parts that cannot run on a build host with kernel headers, gcc, make and
# python3, and why: what they read that is not in this tree.
declare -A SKIP=(
  [phy_ht]='gates.sh and check.sh read the R6400 captures under $TRACES/bcm4331-rev2'
  [phy_lcn]='gates.sh reads the CQ57 capture under $TRACES/bcm4313-rev1 and b43trace from $TRACE_TOOLS'
  [phy_lcn40]='gates.sh reads the HP 2230 capture under $TRACES/bcm43142-rev1 and b43trace from $TRACE_TOOLS'
  [phy_n]='gates.sh reads the RT-AC56U captures under $TRACES/bcm43217-rev0'
  # When #6 is fixed, move unit to RUN as 'make -C test/unit check' (the
  # harness self-test; gates.sh needs the sweep segments and $TRACE_TOOLS).
  [unit]='make check does not compile: the stubs lag the BCM43602 OTP and firmware code (#6)'
)

# How each other part runs without the captures.
declare -A RUN=(
  # check.sh synth: the synthetic bursts, without the captures.
  [radar]='make -C test/radar check-synth'
)

results=()
fail=0

echo "=== module"
if scripts/bcm43602/build-module.sh; then
  results+=("PASS module")
else
  results+=("FAIL module")
  fail=1
fi

for dir in test/*/; do
  part=$(basename "$dir")
  [ -f "$dir/gates.sh" ] || [ -f "$dir/check.sh" ] || continue
  if [ -n "${SKIP[$part]:-}" ]; then
    results+=("SKIP $part: ${SKIP[$part]}")
    continue
  fi
  if [ -z "${RUN[$part]:-}" ]; then
    results+=("FAIL $part: not listed in RUN or SKIP of run-suite.sh")
    fail=1
    continue
  fi
  echo "=== $part: ${RUN[$part]}"
  read -r -a cmd <<< "${RUN[$part]}"
  if "${cmd[@]}"; then
    results+=("PASS $part")
  else
    results+=("FAIL $part")
    fail=1
  fi
done

echo "=== results"
printf '%s\n' "${results[@]}"
exit "$fail"
