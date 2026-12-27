#!/bin/sh
# Builds the equiv.py inputs from public data only and runs equiv.py --wl:
#
#   sh make_inputs.sh TRACES_CHECKOUT [TRACE_TOOLS_CHECKOUT]
#
# TRACES_CHECKOUT is a b43-next-traces checkout. TRACE_TOOLS_CHECKOUT is a
# b43-next-trace-tools checkout (default: ../b43-next-trace-tools next to
# this repository). GATE_TMP names the working directory (default: a new
# temporary one). It gets:
#
#   attach.ops     the macOS attach trace decoded by decode.sh
#   srom.txt       SROM words 256-511 read in that trace, words 0-255 zero
#   ranges.txt     the 8 init phases (phases.py rows "reset off" with radio ops)
#   port.trace     ../unit/ac_trace full bcm43602 on 2.4 GHz channel 1, 20 MHz,
#                  with srom.txt and the reads served from attach.ops, cut at
#                  our first MAC enable
#   triage.tsv     equiv.py --out
#
# The wl references are the four 2.4 GHz 20 MHz wl-diag captures of the
# BCM4360 rev 3 (R7000): cold-2g20, hot-2g20, cold-2g20-sta, hot-2g20-sta.
# No board files (B43_FW_DIR) and no card SROM image are used.
# Nothing but counts is printed.
set -u
REPO=$(cd "$(dirname "$0")/../.." && pwd)
[ $# -ge 1 ] || { echo "usage: $0 TRACES_CHECKOUT [TRACE_TOOLS_CHECKOUT]" >&2; exit 2; }
TRACES=$(cd "$1" && pwd) || exit 2
TRACE_TOOLS=${2:-$REPO/../b43-next-trace-tools}
export TRACES TRACE_TOOLS
. "$REPO/test/paths.sh"
cd "$(dirname "$0")"

T=${GATE_TMP:-$(mktemp -d)}
export GATE_TMP=$T
mkdir -p "$T"
WL=$TRACES/bcm4360-rev3/r7000/traces
for f in cold-2g20/cold-2g20.txt.gz hot-2g20/hot-2g20.txt.gz \
	sta-2g20/cold-2g20-sta.txt.gz sta-2g20/hot-2g20-sta.txt.gz; do
	[ -f "$WL/$f" ] || { echo "missing $WL/$f" >&2; exit 2; }
done

sh ./decode.sh || exit 2
ops=$T/attach.ops
python3 ./srom_public.py "$ops" "$T/srom.txt" || exit 2

python3 ./phases.py "$ops" > "$T/phases.txt" || exit 2
awk '$3 == "reset" && $4 == "off" && $7 > 0 { print $2 }' "$T/phases.txt" \
	> "$T/ranges.txt"
echo "init phases: $(grep -c . "$T/ranges.txt")"

# AC_TRACE_BIN: an ac_trace built elsewhere (the build host); else build here.
BIN=${AC_TRACE_BIN:-}
if [ -z "$BIN" ]; then
	make -s -C ../unit ac_trace || exit 2
	BIN=../unit/ac_trace
fi
B43_FW_DIR= B43_SROM=$T/srom.txt AC_READ_ORACLE=$ops AC_CHANNEL=1 AC_BW=20 \
	AC_FIRST_INIT=1 "$BIN" full bcm43602 \
	> "$T/port.full.trace" 2> "$T/ac_trace.err"
rc=$?
echo "ac_trace exit $rc"
[ $rc -eq 0 ] || exit 2
python3 ./cut_port.py "$T/port.full.trace" "$T/port.trace" || exit 2

python3 ./equiv.py "$ops" "$T/port.trace" $(cat "$T/ranges.txt") \
	--wl "$WL/cold-2g20/cold-2g20.txt.gz" \
	--wl "$WL/hot-2g20/hot-2g20.txt.gz" \
	--wl "$WL/sta-2g20/cold-2g20-sta.txt.gz" \
	--wl "$WL/sta-2g20/hot-2g20-sta.txt.gz" \
	--out "$T" || exit 1
