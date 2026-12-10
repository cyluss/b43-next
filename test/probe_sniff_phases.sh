# Test for scripts/bcm43602/sniff-phase.sh (#43): the reference driver and
# the fork phases both get a sniff summary line. The sniff functions are stubs.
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

fail=0
check() {
  local name="$1" want="$2" got="$3"
  if [ "$got" = "$want" ]; then echo "ok   $name"; else printf 'FAIL %s\n want %s\n got  %s\n' "$name" "$want" "$got"; fail=1; fi
}

SNIFF_OUT="$tmp/sniff.txt"
: > "$SNIFF_OUT"
: > "$tmp/calls.txt"
SNIFF_HOST=capture
out=""
for who in daily fork; do
  SNIFF_AP=ap-$who
  SNIFF_DUT=dut-$who
  sniff_phase_start "$who-down-1" 22
  sniff_phase_wait
  out="$out$(sniff_phase_line "$who-down-1")
"
done
check "daily line" "sniff daily-down-1 tool=stub capture_s=22 pcap=deleted" "$(printf '%s' "$out" | sed -n 1p)"
check "fork line" "sniff fork-down-1 tool=stub capture_s=22 pcap=deleted" "$(printf '%s' "$out" | sed -n 2p)"
check "daily addresses" "sample daily-down-1 22 dut-daily ap-daily" "$(sed -n 1p "$tmp/calls.txt")"
check "fork addresses" "sample fork-down-1 22 dut-fork ap-fork" "$(sed -n 2p "$tmp/calls.txt")"

SNIFF_HOST=""
: > "$tmp/calls.txt"
sniff_phase_start daily-up-1 12
sniff_phase_wait
check "no host no capture" "" "$(sniff_phase_line daily-up-1)"
check "no host no call" "" "$(cat "$tmp/calls.txt")"
exit "$fail"
