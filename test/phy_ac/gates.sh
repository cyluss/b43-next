#!/bin/sh
# Scores the AC-PHY bring-up against the macOS driver's attach capture of the
# BCM43602 (MacBook Pro 2015), as ../phy_lcn40/gates.sh does for the LCN40-PHY:
# the capture decoded by decode.sh, ../unit/ac_trace full with the macbook
# profile and its reads served from the capture, ../unit/cmp_skip.py --bus --rmw
# on the two streams.
#
#   ./gates.sh --min-block 8 --gap-tol 2
#
# The window runs from the first PHY or radio operation after the first D11
# core reset release to the op before the first MAC enable; our trace is cut
# at our first MAC enable (cut_port.py). The capture is
# not wl: the macOS driver does no host ucode upload and resets the core more
# than once, so ../phy_lcn40's ucode marker does not apply.
# GATE_TMP keeps the ops and the trace. Nothing but counts and scores is
# printed: the capture holds address rows that must not be shown.
set -u
REPO=$(cd "$(dirname "$0")/../.." && pwd)
. "$REPO/test/paths.sh"
cd "$(dirname "$0")"

B=
while [ $# -gt 0 ]; do
	case $1 in
	--min-block|--gap-tol) B="$B $1 $2"; shift 2 ;;
	*) break ;;
	esac
done
[ -n "$B" ] || { echo "usage: $0 --min-block N --gap-tol M"; exit 2; }

T=${GATE_TMP:-$(mktemp -d)}
export GATE_TMP=$T
mkdir -p "$T"
sh ./decode.sh > "$T/decode.txt" || exit 2
ops=$T/attach.ops

first=$(python3 ./window.py "$ops" first) || exit 2
last=$(python3 ./window.py "$ops" "${WINDOW_END:-last}") || exit 2
ch=${AC_CHANNEL:-40}

make -s -C ../unit ac_trace || exit 2
echo "== attach, ops $first:$last, channel $ch, 20 MHz"
AC_READ_ORACLE=$ops AC_CHANNEL=$ch AC_BW=20 AC_FIRST_INIT=1 \
	../unit/ac_trace full macbook > "$T/attach.trace" 2> "$T/ac_trace.err"
echo "ac_trace exit $?"
grep -i -e exhausted "$T/ac_trace.err"
mv "$T/attach.trace" "$T/attach.full.trace"
python3 ./cut_port.py "$T/attach.full.trace" "$T/attach.trace" || exit 2
python3 ../unit/cmp_skip.py "$ops" "$T/attach.trace" "$first:$last" \
	--board macbook --bus --rmw $B > "$T/raw.cmp" || exit 1
grep -A2 -e '^raw ' -e 'skipped' "$T/raw.cmp"
grep -E ' (PHY|RAD)\.' "$ops" > "$T/attach.phy.ops"
grep -E ' (PHY|RAD)\.' "$T/attach.trace" > "$T/attach.phy.trace"
python3 ../unit/cmp_skip.py "$T/attach.phy.ops" "$T/attach.phy.trace" \
	"$first:$last" --board macbook --bus --rmw $B > "$T/phy.cmp" || exit 1
grep -A2 '^raw ' "$T/phy.cmp" | sed '1s/^raw      /PHY+radio/'
