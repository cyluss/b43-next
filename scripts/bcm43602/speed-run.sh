# speed_run: the iperf3 phases of one driver, for probe-step3.sh. Sourced
# after sniff-phase.sh, ap-station.sh and the dut station helpers.
# Needs OUT, AP_ADDR, IPERF_PORT, STA_ADDR, SPEED_LINES, AP_STATION_DUT,
# AP_STATION_OUT and DUT_STATION_OUT.
# #2: download (-R, 20 s) then upload (10 s), three tests each.
# #16: PROBE_DOWN_S and PROBE_UP_S set longer tests (stall check). The
# per-second iperf3 lines stay in the iperf-*.txt files.
PROBE_DOWN_S="${PROBE_DOWN_S:-20}"
PROBE_UP_S="${PROBE_UP_S:-10}"
speed_run() {
  local dev="$1" who="$2" dir i rc f spid dpid len npid tpid qpid
  # #43: the capture selects frames by these addresses (not printed).
  SNIFF_DUT="$(cat "/sys/class/net/$dev/address" 2>/dev/null || true)"
  SNIFF_AP="$(sniff_link_ap "$dev")"
  for dir in down up; do
    for i in 1 2 3; do
      f="$OUT/iperf-$who-$dir-$i.txt"
      rc=0
      # #33: AP station counters once per second during the fork tests.
      spid=""
      npid=""
      dpid=""
      tpid=""
      qpid=""
      if [ "$dir" = down ]; then len="$PROBE_DOWN_S"; else len="$PROBE_UP_S"; fi
      # #37, #43: monitor capture of the phase on the capture host, for the
      # fork and the reference driver.
      sniff_phase_start "$who-$dir-$i" $((len + 2))
      if [ "$who" = fork ]; then
        ap_station_sample "$who-$dir-$i" $((len + 2)) "$AP_STATION_DUT" "$AP_STATION_OUT" &
        spid=$!
        # #35: and the test device's own view, on this host.
        dut_station_sample "dut-$who-$dir-$i" $((len + 2)) "$dev" "$DUT_STATION_OUT" &
        dpid=$!
        # #233: the TCP state of both ends, in the uploads.
        if [ "$dir" = up ]; then
          tcp_sample "$who-$dir-$i" $((len + 1)) "$IPERF_PORT" "$OUT/tcp.txt" &
          tpid=$!
          # #284: which queue is stopped, and the aggregation session.
          queue_sample "$who-$dir-$i" $((len + 1)) "$dev" "$OUT/queues.txt" &
          qpid=$!
        fi
      fi
      if [ "$dir" = down ]; then
        timeout $((PROBE_DOWN_S + 20)) iperf3 -c "$AP_ADDR" -p "$IPERF_PORT" -B "${STA_ADDR%/*}" -R -t "$PROBE_DOWN_S" -f M > "$f" 2>&1 || rc=$?
      else
        timeout $((PROBE_UP_S + 20)) iperf3 -c "$AP_ADDR" -p "$IPERF_PORT" -B "${STA_ADDR%/*}" -t "$PROBE_UP_S" -f M > "$f" 2>&1 || rc=$?
      fi
      printf '%s\n' "$who $dir $i rc=$rc $(grep -e 'receiver' "$f" | grep -o -e '[0-9.]* MBytes/sec' | tail -n 1)" \
        | tee -a "$SPEED_LINES"
      if [ -n "$spid" ]; then
        wait "$spid" || true
        ap_station_summary "$who-$dir-$i" "$AP_STATION_OUT" | tee -a "$SPEED_LINES"
      fi
      if [ -n "$tpid" ]; then wait "$tpid" || true; fi
      if [ -n "$qpid" ]; then wait "$qpid" || true; fi
      sniff_phase_wait
      sniff_phase_line "$who-$dir-$i" | tee -a "$SPEED_LINES"
      if [ -n "$dpid" ]; then
        wait "$dpid" || true
        dut_station_summary "dut-$who-$dir-$i" "$DUT_STATION_OUT" | tee -a "$SPEED_LINES"
      fi
    done
  done
}
