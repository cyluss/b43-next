# AP station counters (#33). Sourced by probe-step3.sh and test/ap_station.sh.
# No sniffer exists, so the test AP's per-station counters are the on-air
# evidence. The sampler runs on the AP host (the program goes there, only the
# reduced lines come back). The station address is masked in every line.
#
# Line format of ap-station.txt (one line per sample, key=value, "-" when the
# field is absent):
#   phase=P t_epoch_s=T stations_count=N sta=xx:xx:xx:xx:xx:xx
#   tx_bitrate_mbps= rx_bitrate_mbps= tx_packets_count= tx_retries_count=
#   tx_failed_count= rx_packets_count= rx_drop_misc_count= signal_dbm=
#   expected_throughput_mbps=
# "tx" is the AP to the test device (download), "rx" is the other way.

# Reduce one `iw dev X station dump` text on stdin to one line.
# $1: time (epoch s). $2: the station address to select, or empty for the
# first station (stations_count shows how many there were).
ap_station_reduce() {
  awk -v t="$1" -v dut="$2" '
    function num(s) { if (match(s, /-?[0-9]+(\.[0-9]+)?/)) return substr(s, RSTART, RLENGTH); return "-" }
    BEGIN { dut = tolower(dut); n = 0; sel = 0; got = 0
      split("tx_bitrate_mbps rx_bitrate_mbps tx_packets_count tx_retries_count tx_failed_count rx_packets_count rx_drop_misc_count signal_dbm expected_throughput_mbps", K, " ")
      for (i in K) v[K[i]] = "-" }
    /^Station / { n++; a = tolower($2)
      sel = (!got && (dut == "" || a == dut)); if (sel) got = 1; next }
    !sel { next }
    { line = $0; sub(/^[ \t]+/, "", line); key = line; sub(/:.*/, "", key); val = line; sub(/^[^:]*:[ \t]*/, "", val) }
    key == "tx bitrate" { v["tx_bitrate_mbps"] = num(val) }
    key == "rx bitrate" { v["rx_bitrate_mbps"] = num(val) }
    key == "tx packets" { v["tx_packets_count"] = num(val) }
    key == "tx retries" { v["tx_retries_count"] = num(val) }
    key == "tx failed" { v["tx_failed_count"] = num(val) }
    key == "rx packets" { v["rx_packets_count"] = num(val) }
    key == "rx drop misc" { v["rx_drop_misc_count"] = num(val) }
    key == "signal" { v["signal_dbm"] = num(val) }
    key == "expected throughput" { v["expected_throughput_mbps"] = num(val) }
    END {
      printf "t_epoch_s=%s stations_count=%d sta=%s", t, n, (got ? "xx:xx:xx:xx:xx:xx" : "none")
      for (i = 1; i <= 9; i++) printf " %s=%s", K[i], v[K[i]]
      printf "\n" }'
}

# Runs on the AP host. $1: sample count (one per second). $2: station address
# or empty. Finds the interface of type AP from `iw dev`.
ap_station_loop() {
  local count="$1" dut="$2" ifc i t
  ifc="$(iw dev 2>/dev/null | awk '$1 == "Interface" { i = $2 } $1 == "type" && $2 == "AP" { print i; exit }')"
  if [ -z "$ifc" ]; then echo "ap_station: no AP interface"; return 0; fi
  for ((i = 0; i < count; i++)); do
    t="$(date +%s)"
    iw dev "$ifc" station dump 2>/dev/null | ap_station_reduce "$t" "$dut"
    [ $((i + 1)) -ge "$count" ] || sleep 1
  done
}

# Runs on this host. $1: phase name. $2: sample count. $3: station address or
# empty. $4: output file (appended). Needs AP_HOST and STA_USER. The program
# goes to the AP host on stdin. Every address left in the result is masked.
ap_station_sample() {
  local phase="$1" count="$2" dut="$3" out="$4" res rc=0
  res="$( { declare -f ap_station_reduce ap_station_loop; echo 'ap_station_loop "$@"'; } | \
    runuser -u "$STA_USER" -- ssh -o BatchMode=yes -o ConnectTimeout=5 "$AP_HOST" bash -s -- "$count" "$dut" 2>&1)" || rc=$?
  printf '%s\n' "$res" | ap_station_mask | sed "s/^/phase=$phase /" >> "$out"
  [ "$rc" = 0 ] || echo "phase=$phase ap_station_ssh_exit=$rc" >> "$out"
  unset res
}

# #233: the TCP state of the iperf3 sockets during an upload, on this host
# (side=sender) and on the AP host (side=receiver). tcp_reduce reads `ss -tinmH`
# and keeps named fields only, so no address gets into the file.
tcp_reduce() {
  awk -v t="$1" '/^[ \t]/ {
    s = ""
    for (i = 1; i <= NF; i++) {
      if ($i ~ /^(rto|backoff|rtt|ato|cwnd|unacked|retrans|lastsnd|lastrcv|lastack|rcv_rtt|bytes_sent|bytes_received):[0-9.\/]+$/) s = s " " $i
      else if ($i ~ /^skmem:\([a-z0-9,]+\)$/) s = s " " $i
      else if ($i == "pacing_rate" && $(i + 1) ~ /^[0-9.]+[KMG]?bps$/) s = s " pacing_rate:" $(i + 1)
    }
    if (s != "") print "t=" t s
  }'
}
# $1: seconds. $2: iperf3 port. Five samples a second, and with each the count
# of TCP timeouts and of retransmissions skipped because the first copy was
# still in the host queue (#311), both of the whole host.
tcp_loop() {
  local i t
  for ((i = 0; i < $1 * 5; i++)); do
    t="$(date +%s.%N)"
    ss -tinmH "( sport = :$2 or dport = :$2 )" 2>/dev/null | tcp_reduce "$t"
    awk -v t="$t" '
      BEGIN {
        w["TCPTimeouts"] = "tcp_timeouts"
        w["TCPSpuriousRtxHostQueues"] = "tcp_host_queue"
      }
      $1 != "TcpExt:" { next }
      !n { n = split($0, h); next }
      {
        for (i = 1; i <= n; i++)
          if (h[i] in w) print "t=" t " " w[h[i]] ":" $i
      }' /proc/net/netstat
    sleep 0.2
  done
}
# $1: phase name. $2: seconds. $3: port. $4: output file (appended).
tcp_sample() {
  local phase="$1" count="$2" port="$3" out="$4" res pid
  tcp_loop "$count" "$port" | sed "s/^/phase=$phase side=sender /" >> "$out" &
  pid=$!
  res="$( { declare -f tcp_reduce tcp_loop; echo 'tcp_loop "$@"'; } | \
    runuser -u "$STA_USER" -- ssh -o BatchMode=yes -o ConnectTimeout=5 "$AP_HOST" bash -s -- "$count" "$port" 2>/dev/null)" \
    || res="tcp_ssh_failed"
  printf '%s\n' "$res" | sed "s/^/phase=$phase side=receiver /" >> "$out"
  wait "$pid" || true
}

# #284: the mac80211 queues and TX aggregation sessions of interface $3, five
# times in a second for $2 seconds. $1: phase name. $4: output file (appended).
# `queues` gives the stop reasons of each queue. Only the rows of agg_status
# with a TX session are kept. The station's address is in the path only and is
# not written.
queue_sample() {
  local phase="$1" count="$2" ifc="$3" out="$4" root="${DEBUGFS_80211:-/sys/kernel/debug/ieee80211}" phy i t f
  phy="$(cat "${SYS_NET:-/sys/class/net}/$ifc/phy80211/name" 2>/dev/null)" || return 0
  for ((i = 0; i < count * 5; i++)); do
    t="$(date +%s.%N)"
    echo "phase=$phase t=$t queues $(tr '\n' ' ' < "$root/$phy/queues" 2>/dev/null)" >> "$out"
    for f in "$root/$phy/netdev:$ifc"/stations/*/agg_status; do
      [ -r "$f" ] || continue
      awk -v p="$phase" -v t="$t" '/^[0-9]/ && $5 + 0 { print "phase=" p " t=" t " agg " $0 }' "$f" >> "$out"
    done
    sleep 0.2
  done
}

# #35: the test device's own mac80211 view, sampled on this host (no ssh).
# $1: phase name. $2: sample count (one per second). $3: interface. $4:
# output file (appended). Same line format as ap-station.txt; on the test
# device "rx" is the download and "tx" the upload.
dut_station_sample() {
  local phase="$1" count="$2" ifc="$3" out="$4" i t
  for ((i = 0; i < count; i++)); do
    t="$(date +%s)"
    iw dev "$ifc" station dump 2>/dev/null | ap_station_reduce "$t" "" | ap_station_mask \
      | sed "s/^/phase=$phase /" >> "$out"
    [ $((i + 1)) -ge "$count" ] || sleep 1
  done
}

# #35: one summary line for phase $1 from the DUT sample file $2.
dut_station_summary() {
  awk -v p="$1" '
    function med(a, k,   i, j, x) {
      for (i = 2; i <= k; i++) { x = a[i]; for (j = i - 1; j >= 1 && a[j] > x; j--) a[j + 1] = a[j]; a[j + 1] = x }
      if (k == 0) return "-"
      return (k % 2) ? a[(k + 1) / 2] : (a[k / 2] + a[k / 2 + 1]) / 2 }
    $1 == "phase=" p {
      n++; delete f; for (i = 2; i <= NF; i++) { split($i, kv, "="); f[kv[1]] = kv[2] }
      if (f["rx_bitrate_mbps"] != "" && f["rx_bitrate_mbps"] != "-") rx[++nr] = f["rx_bitrate_mbps"] + 0
      if (f["tx_bitrate_mbps"] != "" && f["tx_bitrate_mbps"] != "-") tx[++nt] = f["tx_bitrate_mbps"] + 0 }
    END {
      printf "dut_station %s samples_count=%d rx_bitrate_median_mbps=%s tx_bitrate_median_mbps=%s\n",
        p, n, med(rx, nr), med(tx, nt) }' "$2"
}

# Mask every MAC address on stdin.
ap_station_mask() {
  sed -E 's/([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}/xx:xx:xx:xx:xx:xx/g'
}

# One summary line for phase $1 from the sample file $2: median tx and rx
# bitrate, retries per tx packet and the tx failed delta (last - first sample).
ap_station_summary() {
  awk -v p="$1" '
    function med(a, k,   i, j, x) {
      for (i = 2; i <= k; i++) { x = a[i]; for (j = i - 1; j >= 1 && a[j] > x; j--) a[j + 1] = a[j]; a[j + 1] = x }
      if (k == 0) return "-"
      return (k % 2) ? a[(k + 1) / 2] : (a[k / 2] + a[k / 2 + 1]) / 2 }
    $1 == "phase=" p {
      delete f; for (i = 2; i <= NF; i++) { split($i, kv, "="); f[kv[1]] = kv[2] }
      if (f["tx_bitrate_mbps"] != "" && f["tx_bitrate_mbps"] != "-") tx[++nt] = f["tx_bitrate_mbps"] + 0
      if (f["rx_bitrate_mbps"] != "" && f["rx_bitrate_mbps"] != "-") rx[++nr] = f["rx_bitrate_mbps"] + 0
      if (f["tx_packets_count"] != "" && f["tx_packets_count"] != "-") {
        if (!s) { p0 = f["tx_packets_count"]; r0 = f["tx_retries_count"]; x0 = f["tx_failed_count"]; s = 1 }
        p1 = f["tx_packets_count"]; r1 = f["tx_retries_count"]; x1 = f["tx_failed_count"] } }
    END {
      rpp = (s && p1 - p0 > 0) ? sprintf("%.3f", (r1 - r0) / (p1 - p0)) : "-"
      printf "ap_station %s samples_count=%d tx_bitrate_median_mbps=%s rx_bitrate_median_mbps=%s tx_retries_per_packet_ratio=%s tx_failed_delta_count=%s\n",
        p, nt, med(tx, nt), med(rx, nr), rpp, (s ? x1 - x0 : "-") }' "$2"
}
