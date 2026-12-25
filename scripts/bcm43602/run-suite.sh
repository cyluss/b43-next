#!/bin/bash
# The pull request test gate of this fork: the same steps as
# .github/workflows/tests.yml, run on one Linux build host instead of
# GitHub Actions. Keep the two in step: when tests.yml changes, change this.
# One PASS/FAIL/SKIP line per step at the end. Exit 1 when a step failed.
#
# Needs: gcc, make, git, the headers of the running kernel, network access to
# the linked public repositories (test/linked.sh).
# K: a Linux tree after `make modules_prepare` with CONFIG_B43=m, for txhdr,
# phy_ht, phy_n, phy_lcn, integration, leaks and locks (tests.yml clones v6.18 and sets K
# for the whole job).
# LINUX_CACHE: a directory for such a tree, used when K is unset (default:
# ~/.cache/b43-next/linux-v6.18). The step
# "linux" runs scripts/bcm43602/prepare-linux.sh on it (clone v6.18 and
# prepare it once; later runs reuse it) and, on PASS, sets K and KG to it.
# No tree: the step "linux" fails, txhdr takes the kernel headers in KSRC, because
# it has the replay of #35 (#256), and the other kernel-source steps SKIP.
set -uo pipefail
LINUX_CACHE="${LINUX_CACHE:-$HOME/.cache/b43-next/linux-v6.18}"
# Make LINUX_CACHE absolute before the cd below.
if [ "${LINUX_CACHE#/}" = "$LINUX_CACHE" ]; then
  LINUX_CACHE="$PWD/$LINUX_CACHE"
fi
# The script lives in scripts/bcm43602/. The tree may be an export without .git.
cd "$(dirname "$0")/../.." || exit 1

KSRC="${KSRC:-/lib/modules/$(uname -r)/build}"
J="-j$(nproc)"

# Steps of tests.yml that this gate does not run, and why.
declare -A SKIP=()

results=()
fail=0

step() {
  local name="$1"
  shift
  if [ -n "${SKIP[$name]:-}" ]; then
    results+=("SKIP $name: ${SKIP[$name]}")
    return
  fi
  echo "=== $name"
  if "$@"; then
    results+=("PASS $name")
  else
    results+=("FAIL $name")
    fail=1
  fi
}

# job "module"
module_all() {
  make $J KSRC="$KSRC" KCFLAGS=-Werror &&
    make $J KSRC="$KSRC" KCFLAGS=-Werror B43_NEXT_DEBUG=y B43_NEXT_CALSTAT=y &&
    make $J KSRC="$KSRC" KCFLAGS=-Werror BUILD=build-ssb B43_NEXT_PHYS=g,lp &&
    make $J KSRC="$KSRC" KCFLAGS=-Werror BUILD=build-bcma B43_NEXT_PHYS=lcn,lcn40,ac
}

# job "tests"
sprom() {
  make $J -C test/sprom check-bcm4360usb test_nvram &&
    test/sprom/test_nvram test/sprom/vectors/bcm4360usb.nvram &&
    test/sprom/test_nvram test/sprom/vectors/sromrev9-rxgainerr.nvram
}
phy_ht() {
  test/linked.sh TRACES bcm4331-rev2/r6400v1 &&
    test/linked.sh TRACE_TOOLS src &&
    make $J -C test/phy_ht ht-trace &&
    test/phy_ht/check.sh &&
    test/phy_ht/gates.sh --min-block 8 --gap-tol 2
}
phy_n() {
  test/linked.sh TRACES bcm43217-rev0/rt-ac56u &&
    test/linked.sh TRACE_TOOLS src &&
    make $J -C test/phy_n n-trace &&
    test/phy_n/gates.sh --min-block 8 --gap-tol 2
}
phy_lcn() {
  test/linked.sh TRACES bcm4313-rev1/compaq-cq57 &&
    test/linked.sh TRACE_TOOLS src &&
    make $J -C test/phy_lcn lcn-trace &&
    test/phy_lcn/gates.sh --min-block 8 --gap-tol 2
}
leaks() {
  test/linked.sh TRACES bcm4331-rev2/r6400v1 &&
    test/linked.sh TRACE_TOOLS src &&
    python3 test/integration/confirm_dut_leaks.py
}

# #191: the Python tests of the BCM43602 tools. Not a step of tests.yml.
py_phy_ac() {
  local bt rc=0
  bt="$(mktemp -d)" || return 1
  uv run --no-project --with pytest pytest -q -p no:cacheprovider --basetemp "$bt/pytest" test/phy_ac || rc=$?
  rm -rf "$bt"
  return "$rc"
}

step module module_all
step unit make $J -C test/unit trace check
step py_phy_ac py_phy_ac
step sprom sprom
step radar make -C test/radar check-synth
# tests.yml step "Linux 6.18", when K is not given.
if [ -z "${K:-}" ]; then
  step linux scripts/bcm43602/prepare-linux.sh "$LINUX_CACHE"
  if [ "${results[-1]}" = "PASS linux" ]; then
    K="$LINUX_CACHE"
    KG="${KG:-$K}"
    export K KG
  fi
fi
if [ -n "${K:-}" ]; then
  export K KG="${KG:-$K}"
  step txhdr make $J -C test/txhdr check
else
  step txhdr make $J -C test/txhdr check K="$KSRC" KG="$KSRC"
fi
# phy_* and integration build kernel sources (lib/math/cordic.c) from K too.
for part in phy_ht phy_n phy_lcn; do
  if [ -n "${K:-}" ]; then
    step "$part" "$part"
  else
    results+=("SKIP $part: K is not set (a prepared Linux tree)")
  fi
done
if [ -n "${K:-}" ]; then
  step integration make $J -C test/integration b43-trace
  step leaks leaks
  # #451: not a step of tests.yml, because it needs clang 23.
  step locks python3 test/locks/confirm_dut_locks.py
else
  results+=("SKIP integration: K is not set (a prepared Linux tree)")
  results+=("SKIP leaks: K is not set (a prepared Linux tree)")
  results+=("SKIP locks: K is not set (a prepared Linux tree)")
fi

echo "=== results"
printf '%s\n' "${results[@]}"
exit "$fail"
