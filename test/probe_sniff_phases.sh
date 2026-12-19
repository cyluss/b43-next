# Test for #43: speed_run (scripts/bcm43602/speed-run.sh) gets a sniff summary
# line in the reference driver (ref) phases and the fork phases. The sniff,
# iperf3 and station functions are stubs.
# Run: bash -euo pipefail test/probe_sniff_phases.sh
HERE="$(cd "$(dirname "$0")" && pwd)"
. "$HERE/../scripts/bcm43602/sniff-phase.sh"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

# Stubs: record the arguments, write one line per phase.
sniff_sample() {
  echo "sample $1 $2 $3 $4" >> "$tmp/calls.txt"
  echo "sniff $1 tool=stub capture_s=$2 pcap=deleted" >> "$5"
}
sniff_summary() { grep -e "^sniff $1 " "$2" || true; }
sniff_link_ap() { echo "ap-$1"; }
ap_station_sample() { :; }
ap_station_summary() { :; }
dut_station_sample() { :; }
tcp_sample() { echo "$1 $2" >> "$tmp/tcp-calls.txt"; }
queue_sample() { echo "$1 $2 $3" >> "$tmp/queue-calls.txt"; }
dut_station_summary() { :; }
timeout() { shift; "$@"; }
iperf3() { echo "[  5]   0.00-1.00 sec  10 MBytes  5.00 MBytes/sec   receiver"; }

fail=0
check() {
  local name="$1" want="$2" got="$3"
  if [ "$got" = "$want" ]; then echo "ok   $name"; else printf 'FAIL %s\n want %s\n got  %s\n' "$name" "$want" "$got"; fail=1; fi
}

OUT="$tmp"
AP_ADDR=ap
IPERF_PORT=1
STA_ADDR=sta/24
SPEED_LINES="$tmp/speed.txt"
AP_STATION_DUT=""
AP_STATION_OUT="$tmp/ap.txt"
DUT_STATION_OUT="$tmp/dut.txt"
PROBE_DOWN_S=20
PROBE_UP_S=10
. "$HERE/../scripts/bcm43602/speed-run.sh"

SNIFF_OUT="$tmp/sniff.txt"
: > "$SNIFF_OUT"
: > "$tmp/calls.txt"
: > "$SPEED_LINES"
SNIFF_HOST=capture
speed_run dev-ref ref
speed_run dev-fork fork
echo "speed lines:"
cat "$SPEED_LINES"
check "ref line" "sniff ref-down-1 tool=stub capture_s=22 pcap=deleted" "$(grep -e '^sniff ref-down-1 ' "$SPEED_LINES" || true)"
check "fork line" "sniff fork-down-1 tool=stub capture_s=22 pcap=deleted" "$(grep -e '^sniff fork-down-1 ' "$SPEED_LINES" || true)"
check "ref up line" "sniff ref-up-3 tool=stub capture_s=12 pcap=deleted" "$(grep -e '^sniff ref-up-3 ' "$SPEED_LINES" || true)"
check "sniff line count" "12" "$(grep -c -e '^sniff ' "$SPEED_LINES" || true)"
check "ref ap address" "sample ref-down-1 22  ap-dev-ref" "$(sed -n 1p "$tmp/calls.txt")"
check "fork ap address" "sample fork-down-1 22  ap-dev-fork" "$(sed -n 7p "$tmp/calls.txt")"

check "TCP state in fork uploads only" "fork-up-1 11 fork-up-2 11 fork-up-3 11" "$(xargs < "$tmp/tcp-calls.txt")"

check "queue state in fork uploads only" "fork-up-1 11 dev-fork fork-up-2 11 dev-fork fork-up-3 11 dev-fork" "$(xargs < "$tmp/queue-calls.txt")"

SNIFF_HOST=""
: > "$tmp/calls.txt"
: > "$SPEED_LINES"
speed_run dev-ref ref
check "no host no capture" "0" "$(grep -c -e '^sniff ' "$SPEED_LINES" || true)"
check "no host no call" "" "$(cat "$tmp/calls.txt")"
exit "$fail"
