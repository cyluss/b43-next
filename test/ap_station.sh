# Test for scripts/bcm43602/ap-station.sh (#33).
# Run: bash -euo pipefail test/ap_station.sh
HERE="$(cd "$(dirname "$0")" && pwd)"
. "$HERE/../scripts/bcm43602/ap-station.sh"
DUMP="$HERE/ap_station_dump.txt"

fail=0
check() {
  local name="$1" want="$2" got="$3"
  if [ "$got" = "$want" ]; then echo "ok   $name"; else printf 'FAIL %s\n want %s\n got  %s\n' "$name" "$want" "$got"; fail=1; fi
}

want='t_epoch_s=100 stations_count=2 sta=xx:xx:xx:xx:xx:xx tx_bitrate_mbps=433.3 rx_bitrate_mbps=390.0 tx_packets_count=3000 tx_retries_count=150 tx_failed_count=2 rx_packets_count=1200 rx_drop_misc_count=4 signal_dbm=-45 expected_throughput_mbps=300.5'
got="$(ap_station_reduce 100 02:00:00:00:00:01 < "$DUMP")"
check "select by address" "$want" "$got"
case "$got" in *02:00:00*) check "address masked" masked leaked ;; *) check "address masked" masked masked ;; esac

got="$(ap_station_reduce 100 '' < "$DUMP")"
check "first station without address" "6.0" "$(printf '%s\n' "$got" | sed -n 's/.*tx_bitrate_mbps=\([^ ]*\).*/\1/p')"
got="$(ap_station_reduce 100 02:00:00:00:00:77 < "$DUMP")"
check "unknown address" "sta=none" "$(printf '%s\n' "$got" | grep -o 'sta=[a-z:]*')"

check "mask" "a xx:xx:xx:xx:xx:xx b" "$(echo 'a 02:00:00:00:00:01 b' | ap_station_mask)"

tmp="$(mktemp)"
trap 'rm -f "$tmp"' EXIT
{
  echo "phase=fork-down-1 $(ap_station_reduce 1 02:00:00:00:00:01 < "$DUMP")"
  echo "phase=fork-down-1 $(sed -e 's/3000/4000/; s/150/350/; s/failed:\t2/failed:\t5/; s/433.3/200.0/' "$DUMP" | ap_station_reduce 2 02:00:00:00:00:01)"
  echo "phase=fork-down-1 $(sed -e 's/3000/5000/; s/150/550/; s/failed:\t2/failed:\t6/; s/433.3/300.0/; s/390.0/100.0/' "$DUMP" | ap_station_reduce 3 02:00:00:00:00:01)"
  echo "phase=fork-up-1 $(ap_station_reduce 4 02:00:00:00:00:01 < "$DUMP")"
} > "$tmp"
check "summary" \
  "ap_station fork-down-1 samples_count=3 tx_bitrate_median_mbps=300 rx_bitrate_median_mbps=390 tx_retries_per_packet_ratio=0.200 tx_failed_delta_count=4" \
  "$(ap_station_summary fork-down-1 "$tmp")"
check "summary no samples" \
  "ap_station after samples_count=0 tx_bitrate_median_mbps=- rx_bitrate_median_mbps=- tx_retries_per_packet_ratio=- tx_failed_delta_count=-" \
  "$(ap_station_summary after "$tmp")"

# #35: the DUT summary line
{
  echo "phase=dut-fork-down-1 $(ap_station_reduce 1 '' < "$DUMP" | ap_station_mask)"
  echo "phase=dut-fork-down-1 $(sed -e 's/390.0/39.0/' "$DUMP" | ap_station_reduce 2 02:00:00:00:00:01)"
  echo "phase=dut-fork-down-1 $(sed -e 's/390.0/40.0/; s/433.3/50.0/' "$DUMP" | ap_station_reduce 3 02:00:00:00:00:01)"
} > "$tmp"
check "dut summary" \
  "dut_station dut-fork-down-1 samples_count=3 rx_bitrate_median_mbps=39 tx_bitrate_median_mbps=50" \
  "$(dut_station_summary dut-fork-down-1 "$tmp")"
check "dut summary no samples" \
  "dut_station dut-fork-after samples_count=0 rx_bitrate_median_mbps=- tx_bitrate_median_mbps=-" \
  "$(dut_station_summary dut-fork-after "$tmp")"
exit "$fail"
