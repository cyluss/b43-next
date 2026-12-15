# Test for scripts/bcm43602/sniff-summary.sh and sniff-reduce.py (#37).
# Run: bash -euo pipefail test/sniff_summary.sh
HERE="$(cd "$(dirname "$0")" && pwd)"
. "$HERE/../scripts/bcm43602/sniff-summary.sh"
TXT="$HERE/sniff_tcpdump.txt"
AP=02:00:00:00:00:01
DUT=02:00:00:00:00:02

fail=0
check() {
  local name="$1" want="$2" got="$3"
  if [ "$got" = "$want" ]; then echo "ok   $name"; else printf 'FAIL %s\n want %s\n got  %s\n' "$name" "$want" "$got"; fail=1; fi
}

want='tool=tcpdump-text frames_down_count=4 frames_up_count=2 retry_down_pct=25.0 retry_up_pct=50.0 ba_down_count=1 ba_up_count=2 bar_down_count=1 bar_up_count=0 ba_acked_down_ratio=- ba_acked_up_ratio=- seq_gap_down_count=- seq_gap_up_count=- seq_missing_down_count=- seq_missing_up_count=- len_mean_down_bytes=- len_mean_up_bytes=- frames_down_per_s=2.0 frames_up_per_s=1.0 ctl_ack_count=- ctl_rts_count=- ctl_cts_count=- ctl_ba_count=- ctl_bar_count=- ctl_other_count=- mgmt_beacon_count=- data_count=- ctl_ack_to_dut_count=- ctl_ack_to_ap_count=- ctl_ba_to_dut_count=- ctl_ba_to_ap_count=- ctl_cts_to_dut_count=- ctl_cts_to_ap_count=- fcs_bad_count=-'
got="$(sniff_reduce_text "$DUT" "$AP" 2 < "$TXT")"
check "text reducer" "$want" "$got"
case "$got" in *02:00:00*) check "text no address" none leaked ;; *) check "text no address" none none ;; esac

got="$(sniff_reduce_text 02:00:00:00:00:77 "$AP" 2 < "$TXT")"
check "text unknown device" "frames_down_count=0 frames_up_count=0" "$(printf '%s\n' "$got" | grep -o 'frames_down_count=[0-9]* frames_up_count=[0-9]*')"

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
python3 "$HERE/sniff_pcap_fixture.py" "$tmp/f.pcap"
want='tool=python3-pcap frames_down_count=4 frames_up_count=2 retry_down_pct=25.0 retry_up_pct=0.0 ba_down_count=0 ba_up_count=2 bar_down_count=1 bar_up_count=0 ba_acked_down_ratio=- ba_acked_up_ratio=6.0 seq_gap_down_count=1 seq_gap_up_count=0 seq_missing_down_count=2 seq_missing_up_count=0 len_mean_down_bytes=1100 len_mean_up_bytes=300 frames_down_per_s=2.0 frames_up_per_s=1.0 ctl_ack_count=3 ctl_rts_count=1 ctl_cts_count=1 ctl_ba_count=3 ctl_bar_count=2 ctl_other_count=1 mgmt_beacon_count=1 data_count=7 ctl_ack_to_dut_count=1 ctl_ack_to_ap_count=2 ctl_ba_to_dut_count=1 ctl_ba_to_ap_count=2 ctl_cts_to_dut_count=1 ctl_cts_to_ap_count=0 fcs_bad_count=1'
got="$(python3 -c "$SNIFF_PY" "$tmp/f.pcap" "$DUT" "$AP" 2)"
check "pcap reducer" "$want" "$got"
case "$got" in *02:00:00*) check "pcap no address" none leaked ;; *) check "pcap no address" none none ;; esac

check "mask" "sniff a xx:xx:xx:xx:xx:xx b" "$(echo "sniff a $DUT b" | sniff_mask)"

printf '%s\n' "sniff fork-down-1 tool=x frames_down_count=1 capture_s=22 pcap=deleted" \
  "sniff fork-up-1 tool=x frames_down_count=2 capture_s=12 pcap=deleted" > "$tmp/sniff.txt"
check "summary line" "sniff fork-up-1 tool=x frames_down_count=2 capture_s=12 pcap=deleted" "$(sniff_summary fork-up-1 "$tmp/sniff.txt")"
check "summary absent" "" "$(sniff_summary fork-down-2 "$tmp/sniff.txt")"
exit "$fail"
