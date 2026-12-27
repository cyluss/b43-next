# Monitor capture summary (#37). Sourced by probe-step3.sh and test/sniff_summary.sh.
# The capture host (SNIFF_HOST, monitor SNIFF_IFACE on the AP channel) captures
# during one fork phase. The pcap stays on the capture host under /tmp and is
# deleted after the reduction. Only one reduced line comes back. Every address
# in the result is masked.
#
# Reducer: python3 over the pcap (sniff-reduce.py) when python3 exists on the
# capture host, else awk over `tcpdump -r -e -nn -tt` text. The line names the
# tool. The text reducer has no sequence numbers and no frame lengths, so
# those fields are "-". The monitor radiotap header has no rate, channel or
# RSSI field, so the line has none.
#
# Line format (sniff.txt and speed.txt), "-" when the value is absent:
#   sniff P tool=T frames_down_count= frames_up_count= retry_down_pct=
#   retry_up_pct= ba_down_count= ba_up_count= bar_down_count= bar_up_count=
#   ba_acked_down_ratio= ba_acked_up_ratio= seq_gap_down_count=
#   seq_gap_up_count= seq_missing_down_count= seq_missing_up_count=
#   len_mean_down_bytes= len_mean_up_bytes= frames_down_per_s= frames_up_per_s=
#   ctl_ack_count= ctl_rts_count= ctl_cts_count= ctl_ba_count= ctl_bar_count=
#   ctl_other_count= mgmt_beacon_count= data_count= ctl_ack_to_dut_count=
#   ctl_ack_to_ap_count= ctl_ba_to_dut_count= ctl_ba_to_ap_count=
#   ctl_cts_to_dut_count= ctl_cts_to_ap_count= fcs_bad_count=
#   capture_s= pcap=deleted
# The ctl_*, mgmt_beacon_count and data_count fields count the whole capture,
# any address (#40). ACK and CTS carry only RA, so *_to_dut and *_to_ap match
# RA. fcs_bad_count counts radiotap frames with the bad FCS flag ("-" when no
# frame has the radiotap Flags field). The text reducer prints "-" for them.
# "down" is a frame that the AP transmits to the test device, "up" a frame
# that the test device transmits to the AP. ba_down_count counts BlockAcks
# sent by the AP (they acknowledge upload data). ba_acked_*_ratio is the mean
# count of set bits in a compressed BA bitmap (frames acked per BA).

SNIFF_PY="$(cat "$(dirname "${BASH_SOURCE[0]}")/sniff-reduce.py")"

# Reduce `tcpdump -r -e -nn -tt` text on stdin to the line body (no phase).
# $1: test device address. $2: AP address. $3: capture length in seconds.
sniff_reduce_text() {
  awk -v dut="$1" -v ap="$2" -v cap="$3" '
    BEGIN { dut = tolower(dut); ap = tolower(ap)
      mg = "Beacon Probe Assoc ReAssoc Disassoc Authentication DeAuthentication Action ATIM"
      n = split(mg, M, " "); for (i = 1; i <= n; i++) mgmt[M[i]] = 1 }
    {
      ra = ta = sa = da = bs = ""; retry = 0; ba = 0; bar = 0; skip = 0
      for (i = 1; i <= NF; i++) {
        w = $i
        if (w in mgmt) skip = 1
        if (w == "Retry") retry = 1
        if (w == "BA") ba = 1
        if (w == "BAR") bar = 1
        if (w ~ /^RA:/) ra = tolower(substr(w, 4))
        if (w ~ /^TA:/) ta = tolower(substr(w, 4))
        if (w ~ /^SA:/) sa = tolower(substr(w, 4))
        if (w ~ /^DA:/) da = tolower(substr(w, 4))
        if (w ~ /^BSSID:/) bs = tolower(substr(w, 7))
      }
      if (skip) next
      if (ba || bar) {
        if (ta == ap && ra == dut) d = "down"; else if (ta == dut && ra == ap) d = "up"; else next
        if (ba) nba[d]++; else nbar[d]++
        next
      }
      if (bs != ap) next
      if (sa == dut) d = "up"; else if (da == dut) d = "down"; else next
      nf[d]++; if (retry) nr[d]++
    }
    END {
      printf "tool=tcpdump-text"
      printf " frames_down_count=%d frames_up_count=%d", nf["down"], nf["up"]
      printf " retry_down_pct=%s retry_up_pct=%s", pct(nr["down"], nf["down"]), pct(nr["up"], nf["up"])
      printf " ba_down_count=%d ba_up_count=%d bar_down_count=%d bar_up_count=%d", nba["down"], nba["up"], nbar["down"], nbar["up"]
      printf " ba_acked_down_ratio=- ba_acked_up_ratio=- seq_gap_down_count=- seq_gap_up_count=-"
      printf " seq_missing_down_count=- seq_missing_up_count=- len_mean_down_bytes=- len_mean_up_bytes=-"
      printf " frames_down_per_s=%s frames_up_per_s=%s", fps(nf["down"]), fps(nf["up"])
      printf " ctl_ack_count=- ctl_rts_count=- ctl_cts_count=- ctl_ba_count=- ctl_bar_count=-"
      printf " ctl_other_count=- mgmt_beacon_count=- data_count=- ctl_ack_to_dut_count=-"
      printf " ctl_ack_to_ap_count=- ctl_ba_to_dut_count=- ctl_ba_to_ap_count=-"
      printf " ctl_cts_to_dut_count=- ctl_cts_to_ap_count=- fcs_bad_count=-\n" }
    function pct(a, b) { return b ? sprintf("%.1f", 100 * a / b) : "-" }
    function fps(a) { return cap > 0 ? sprintf("%.1f", a / cap) : "-" }'
}

# Runs on the capture host. $1: seconds. $2: monitor interface. $3: test
# device address. $4: AP address. Captures headers only (snap 256) with no
# address filter (ACK and CTS to the AP have no test device address, #40),
# reduces, deletes the pcap.
sniff_remote() {
  local secs="$1" ifc="$2" dut="$3" ap="$4" f
  f="/tmp/b43next-sniff-$$.pcap"
  if ! command -v tcpdump > /dev/null 2>&1; then echo "sniff_error=no-tcpdump"; return 0; fi
  timeout "$secs" tcpdump -i "$ifc" -s 256 -U -w "$f" > /dev/null 2>&1 || true
  if [ ! -s "$f" ]; then echo "sniff_error=empty-capture"; rm -f "$f"; return 0; fi
  if command -v python3 > /dev/null 2>&1; then
    python3 -c "$SNIFF_PY" "$f" "$dut" "$ap" "$secs"
  else
    tcpdump -r "$f" -e -nn -tt 2>/dev/null | sniff_reduce_text "$dut" "$ap" "$secs"
  fi
  rm -f "$f"
}

# Runs on this host. $1: phase. $2: seconds. $3: test device address. $4: AP
# address. $5: output file (appended). Needs SNIFF_HOST and STA_USER.
# SNIFF_IFACE defaults to mon0. The program goes to the capture host on stdin.
sniff_sample() {
  local phase="$1" secs="$2" dut="$3" ap="$4" out="$5" res rc=0
  res="$( { declare -p SNIFF_PY; declare -f sniff_reduce_text sniff_remote; echo 'sniff_remote "$@"'; } | \
    runuser -u "$STA_USER" -- ssh -o BatchMode=yes -o ConnectTimeout=5 "$SNIFF_HOST" bash -s -- \
      "$secs" "${SNIFF_IFACE:-mon0}" "$dut" "$ap" 2>&1 | tail -n 1)" || rc=$?
  printf '%s\n' "sniff $phase $res capture_s=$secs pcap=deleted" | sniff_mask >> "$out"
  [ "$rc" = 0 ] || echo "sniff $phase sniff_ssh_exit=$rc" >> "$out"
  unset res
}

# Mask every MAC address on stdin.
sniff_mask() {
  sed -E 's/([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}/xx:xx:xx:xx:xx:xx/g'
}

# The line of phase $1 from file $2.
sniff_summary() {
  grep -e "^sniff $1 " "$2" | tail -n 1 || true
}
