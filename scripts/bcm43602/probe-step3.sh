#!/bin/bash
# BCM43602 (#1542) step 3: load b43-next.ko on the MacBook card with TX on, scan
# once, associate with the z83-arch test AP, ping the AP, keep the kernel log,
# and give the card back to the reference driver.
#
# Usage (root, on the MacBook, from the top of the fork):
#   scripts/bcm43602/probe-step3.sh KO_PATH
# Writes kernel.log, summary.txt and cleanup.log into $AJOB_OUT (or ./probe-out).
# With PROBE_SPEED=1 also ap-station.txt: the test AP's counters of the test
# device, once per second in each fork iperf3 test (#33, ap-station.sh).
# With SNIFF_HOST set also sniff.txt: one masked monitor capture summary per
# fork and ref phase from the capture host (#37, #43, sniff-summary.sh).
#
# The test AP (#1547, user 2026-12-09): z83-arch, started by bcm43602-driver
# tools/set_lab_testap.py with a new passphrase at each start. The station file
# is written from the running AP at each probe (see AP_HOST below), and
# wpa_supplicant joins with it. The MacBook Wi-Fi does not join the home AP.
#
# Written out: counts, the association state, the frequency in MHz, the ping
# counts and the iperf3 rates only. No password, SSID, BSSID or MAC address is
# printed or written. MAC addresses in kernel.log are masked.
# Needs in /lib/firmware/bcm43602_min the files of our reference driver:
# bmc_params_corerev49.bin, txgain_epa_5g_2069rev7.bin, femtable_femctrl2_2069rev7.bin.
# Pass: see summary.txt. The script exit code is the cleanup result, not the probe result.
set -euo pipefail
KO="$1"
OUT="${AJOB_OUT:-$PWD/probe-out}"
SRCFW=/lib/firmware/bcm43602_c
FWDIR=/lib/firmware/b43-1539
BOARDFW=/lib/firmware/bcm43602_min
REF_UNIT=bcm43602-daily.service
REF_IFACE=wlp3s0
HERE="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$OUT"

IFACE=""
# #1547: the test AP (user 2026-12-09: the DUT test AP is z83-arch; the MacBook
# Wi-Fi is off the home AP). bcm43602-driver tools/set_lab_testap.py runs it:
# a new random passphrase at each `up`, AP at AP_ADDR, iperf3 on 8000.
# tools/new_lab_testap_station_conf.py writes the station file (mode 600) from
# the running AP over ssh. The passphrase is never printed.
# #20: the AP host can move. Set AP_HOST and AP_TOOL in the
# environment to use another AP host. The defaults are the z83-arch AP. The
# #44: the repository is public, so it holds no test network address. Set
# AP_ADDR (AP address, no prefix) and STA_ADDR (station address with prefix
# length, the last host of the AP net) in the environment.
BCM_REPO=/home/kang/repos/bcm43602-driver
AP_HOST="${AP_HOST:-root@z83-arch}"
AP_TOOL="${AP_TOOL:-/root/set_lab_testap.py}"
AP_ADDR="${AP_ADDR:?set AP_ADDR to the test AP address (see docs/bcm43602/testing.md)}"
STA_ADDR="${STA_ADDR:?set STA_ADDR to the station address/prefix (see docs/bcm43602/testing.md)}"
echo "test AP host: $AP_HOST"
IPERF_PORT=8000
# bcm43602-driver run_tx.py #1274/#1439: a fixed address in place of DHCP,
# the last host of the AP net. No default route is added: the wired link
# keeps the MacBook's internet. STA_ADDR is set above.
STA_CONF=/dev/shm/testap-dut.conf
WPA_PID=/run/b43next-1547-wpa.pid
STA_DEV=""

# #49: PROBE_READBACK=1 (run-grid.sh) reads back on the chip the words of the
# bcm43602_tbl11 and bcm43602_rxgain arms through debugfs (debugfs build).
# Lines go to $OUT/readback.txt; mismatches and the summary also to the speed
# lines. The arm values come from the module arguments (defaults 1 and 0).
phy_readback() {
  [ "${PROBE_READBACK:-0}" = 1 ] || return 0
  local ifc="$1" label="$2" tbl11=1 rxgain=0 pwrdet=0 a phy dfs rc=0
  for a in "${MODARGS[@]}"; do
    case "$a" in
      bcm43602_pwrdet_reset_macos=*) pwrdet="${a#*=}" ;;
      bcm43602_tbl11=*) tbl11="${a#*=}" ;;
      bcm43602_rxgain=*) rxgain="${a#*=}" ;;
    esac
  done
  if ! mountpoint -q /sys/kernel/debug; then
    mount -t debugfs none /sys/kernel/debug 2>&1 || true
  fi
  phy="$(cat "/sys/class/net/$ifc/phy80211/name" 2>&1 || echo none)"
  # #185: debugfs uses KBUILD_MODNAME, so the folder has an underscore.
  dfs="${READBACK_DFS_ROOT:-/sys/kernel/debug/b43_next}/$phy"
  bash "$HERE/phy-readback.sh" "$dfs" "$tbl11" "$rxgain" "$label" "$pwrdet" \
    > "$OUT/readback-$label.txt" 2>&1 || rc=$?
  cat "$OUT/readback-$label.txt" >> "$OUT/readback.txt"
  grep -E 'MISMATCH|pwrdet|summary|no debugfs' "$OUT/readback-$label.txt" | tee -a "$SPEED_LINES" || true
  echo "readback $label exit $rc" | tee -a "$SPEED_LINES"
  if [ "$rc" != 0 ]; then
    echo "arm_valid: no (chip read-back $label failed)" | tee -a "$SPEED_LINES"
  fi
  # #189: the registers of the six make: arms. Counts and pass or fail only.
  echo "arm chip check $label" | tee -a "$SPEED_LINES"
  if ! python3 "$ARGTOOL" --mode chip --makers "${PROBE_ARG_MAKERS:-}" --dfs-dir "$dfs" 2>&1 \
      | tee -a "$SPEED_LINES"; then
    echo "arm_valid: no (arm chip check $label)" | tee -a "$SPEED_LINES"
  fi
}

# #227: PROBE_READ_EFFECT=1 reads the idle registers of macOS in pairs, before any
# test traffic. Classes and counts only. The table goes to $OUT/read-effect.tsv.
read_effect() {
  [ "${PROBE_READ_EFFECT:-0}" = 1 ] || return 0
  local ifc="$1" phy rc=0
  mountpoint -q /sys/kernel/debug || mount -t debugfs none /sys/kernel/debug 2>&1 || true
  phy="$(cat "/sys/class/net/$ifc/phy80211/name" 2>&1 || echo none)"
  timeout 900 python3 "$HERE/../../test/phy_ac/probe_read_effect.py" --iface "$ifc" \
    --dfs-dir "${READBACK_DFS_ROOT:-/sys/kernel/debug/b43_next}/$phy" \
    --out "$OUT/read-effect.tsv" 2>&1 | tee -a "$SPEED_LINES" || rc=$?
  echo "read_effect exit $rc" | tee -a "$SPEED_LINES"
}

# #233: the rate control table of mac80211 for the AP, before and after the fork
# speed tests. Its path has the AP address, so the path is never printed.
rate_stats() {
  local ifc="$1" label="$2" phy f n=0
  mountpoint -q /sys/kernel/debug || mount -t debugfs none /sys/kernel/debug 2>&1 || true
  phy="$(cat "/sys/class/net/$ifc/phy80211/name" 2>&1 || echo none)"
  for f in /sys/kernel/debug/ieee80211/"$phy"/netdev:"$ifc"/stations/*/rc_stats; do
    [ -r "$f" ] || continue
    cat "$f" > "$OUT/rc-stats-$label.txt"
    n=$((n + 1))
  done
  echo "rc_stats $label: $n station(s)" | tee -a "$SPEED_LINES"
}

# #242: PROBE_CAL=1 (run-grid.sh) records the calibration results of the driver. "start" turns
# the record on, another label saves it. The values stay in $OUT/cal-*.txt, the lines have states only.
cal_state() {
  [ "${PROBE_CAL:-0}" = 1 ] || return 0
  local ifc="$1" label="$2" phy rc=0 args
  mountpoint -q /sys/kernel/debug || mount -t debugfs none /sys/kernel/debug 2>&1 || true
  phy="$(cat "/sys/class/net/$ifc/phy80211/name" 2>&1 || echo none)"
  if [ "$label" = start ]; then
    args=(--start)
  else
    args=(--label "$label" --out-dir "$OUT" --before "$OUT/cal-assoc.txt")
  fi
  python3 "$HERE/get_dut_calibration_state.py" --dfs-dir "${READBACK_DFS_ROOT:-/sys/kernel/debug/b43_next}/$phy" \
    "${args[@]}" 2>&1 | tee -a "$SPEED_LINES" || rc=$?
  echo "calibration record $label exit $rc" | tee -a "$SPEED_LINES"
}

# Run nmcli, drop its output, return its exit code.
nm_quiet() {
  local out rc=0
  out="$(nmcli "$@" 2>&1)" || rc=$?
  unset out
  return "$rc"
}

# Join the test AP on interface $1 with wpa_supplicant and the station file,
# set STA_ADDR. Returns 0 when associated. Output: counts and states only.
sta_join() {
  local dev="$1" i
  local nm_rc=0
  nm_quiet device set "$dev" managed no || nm_rc=$?
  [ "$nm_rc" = 0 ] || echo "nmcli unmanage $dev exit: $nm_rc"
  ip link set "$dev" up 2>&1 || echo "ip link up $dev failed"
  rm -f "$WPA_PID"
  # NetworkManager's supplicant may still hold the control socket of $dev
  # for a moment after "managed no". A second instance then fails to start.
  for i in $(seq 1 10); do
    [ -e "/run/wpa_supplicant/$dev" ] || break
    sleep 0.5
  done
  [ -e "/run/wpa_supplicant/$dev" ] && echo "control socket of $dev still present"
  # Startup errors go to a file. They name paths and options, not keys.
  wpa_supplicant -B -q -i "$dev" -c "$STA_CONF" -P "$WPA_PID" \
      > /dev/null 2> "$OUT/wpa-start-$dev.err" || {
    echo "wpa_supplicant start on $dev failed (see wpa-start-$dev.err)"; return 1; }
  STA_DEV="$dev"
  for i in $(seq 1 30); do
    if iw dev "$dev" link 2>&1 | grep -q '^Connected to'; then break; fi
    sleep 1
  done
  ip addr add "$STA_ADDR" dev "$dev" 2>&1 || true
  iw dev "$dev" link 2>&1 | grep -q '^Connected to'
}

# Leave the test AP on the interface STA_DEV. Safe to run more than once.
sta_leave() {
  if [ -n "$STA_DEV" ]; then
    if [ -s "$WPA_PID" ]; then kill "$(cat "$WPA_PID")" 2>&1 || true; fi
    sleep 1
    ip addr flush dev "$STA_DEV" 2>&1 || true
    ip link set "$STA_DEV" down 2>&1 || true
    STA_DEV=""
  fi
  rm -f "$WPA_PID"
}

# Leave the test AP, then give the card back. Safe to run more than once.
step3_cleanup() {
  sta_leave
  if [ -n "$IFACE" ] && [ -e "/sys/class/net/$IFACE" ]; then
    local nm_rc=0
    nm_quiet device set "$IFACE" managed no || nm_rc=$?
    [ "$nm_rc" = 0 ] || echo "nmcli unmanage $IFACE exit: $nm_rc"
  fi
  local rc=0
  bash "$HERE/cleanup-step1.sh" 2>&1 || rc=$?
  # The card goes back to its driver, but its interface does not join the
  # home AP again (user, help window 2026-12-09 ~21:17 KST): the MacBook
  # uses the wired link, and Wi-Fi and wired on one LAN gave ARP conflicts.
  # Restore check: the ref interface exists again. Wait up to 30 s.
  local back=no i
  for i in $(seq 1 30); do
    if [ -e "/sys/class/net/$REF_IFACE" ]; then
      back=yes; break
    fi
    sleep 1
  done
  echo "cleanup: $REF_IFACE present: $back (not joined to the home AP)"
  return "$rc"
}
trap 'step3_cleanup 2>&1 | tee "$OUT/cleanup.log"' EXIT

echo "ko sha256: $(sha256sum "$KO" | cut -d' ' -f1)"
echo "kernel: $(uname -r)"

# 1. Microcode: our 48 build (ADR-0012 default), written as b43 .fw files.
#    Same files and postfix as steps 1 and 2.
mkdir -p "$FWDIR"
python3 "$HERE/../convert-brcmsmac-ucode.py" \
  "$SRCFW/d11ucode48.bin" "$SRCFW/d11ac8initvals48.bin" "$SRCFW/d11ac8bsinitvals48.bin" "$FWDIR"
ls -l "$FWDIR"

# 2. Board files the PHY init and the BMC init read (sizes only).
for f in bmc_params_corerev49.bin txgain_epa_5g_2069rev7.bin femtable_femctrl2_2069rev7.bin; do
  if [ -e "$BOARDFW/$f" ]; then
    echo "board file $f: $(stat -c %s "$BOARDFW/$f") bytes"
  else
    echo "board file $f: missing" >&2
  fi
done

# 3. The station file from the running test AP (the passphrase changes at
#    each AP start, so it is read at each probe).
#    ajob 13057: run as root, ssh to the AP gave rc 255. The ssh key and host
#    alias belong to the user who owns the bcm43602-driver checkout, so the
#    station file is written as that user (wpa_supplicant as root reads it).
PROFILE=none
STA_USER="$(stat -c %U "$BCM_REPO")"
echo "station file user: $STA_USER"
STA_MSG="$(runuser -u "$STA_USER" -- python3 "$BCM_REPO/tools/new_lab_testap_station_conf.py" --host "$AP_HOST" \
  --setup-tool "$AP_TOOL" --out "$STA_CONF" 2>&1)" && PROFILE=testap
echo "station file: $PROFILE ($(printf '%s\n' "$STA_MSG" | tail -n 1))"
unset STA_MSG
if [ "$PROFILE" = testap ]; then
  echo "station file freq_list: $(sed -n 's/^freq_list=//p' "$STA_CONF")"
fi

# 3b. PROBE_SPEED=1 (#1546): download speed with the reference driver first, as
#     the baseline of the same session. iperf3 -R from the test AP's server
#     (the earlier home-router download is not reachable from this AP), 20 s,
#     bound to the station address. Three tests per driver. Value: the
#     receiver MB/s of each test.
SPEED_LINES="$OUT/speed.txt"
: > "$SPEED_LINES"
# #18: the default routes (device and metric only, sorted). On 2026-12-10 the
# default route moved to the test interface during runs and the host lost
# internet. The set is read before the first join and after each speed run.
route_defaults() {
  ip -4 route show default 2>&1 | awk '{
      d = "-"; m = "-"
      for (i = 1; i < NF; i++) { if ($i == "dev") d = $(i + 1); if ($i == "metric") m = $(i + 1) }
      print "dev " d " metric " m }' | sort | paste -s -d ',' - || true
}
# shellcheck source=route-guard.sh
. "$HERE/route-guard.sh"
# shellcheck source=ref-diag.sh
. "$HERE/ref-diag.sh"
# shellcheck source=ap-station.sh
. "$HERE/ap-station.sh"
# #33: the AP station counters of the fork phase (masked, see ap-station.sh).
AP_STATION_OUT="$OUT/ap-station.txt"
AP_STATION_DUT=""
: > "$AP_STATION_OUT"
# shellcheck source=sniff-summary.sh
. "$HERE/sniff-summary.sh"
# #37: with SNIFF_HOST set (ssh target of the capture host, monitor
# SNIFF_IFACE, default mon0), one masked capture summary per fork phase. The
# pcap stays on the capture host. SNIFF_AP is the AP address (not printed).
# #43: the reference driver phases too (ref-...). SNIFF_DUT is the test
# device address of the phase (not printed).
# shellcheck source=sniff-phase.sh
. "$HERE/sniff-phase.sh"
SNIFF_OUT="$OUT/sniff.txt"
SNIFF_AP=""
SNIFF_DUT=""
if [ -n "${SNIFF_HOST:-}" ]; then
  : > "$SNIFF_OUT"
  echo "sniff host set, iface ${SNIFF_IFACE:-mon0}" | tee -a "$SPEED_LINES"
fi
# #35: the test device's own station view of the fork phase (masked).
DUT_STATION_OUT="$OUT/dut-station.txt"
: > "$DUT_STATION_OUT"
ROUTE_START="$(route_defaults)"
ROUTE_START_RAW="$(ip -4 route show default 2>&1 || true)"
echo "default routes at start: $ROUTE_START" | tee -a "$SPEED_LINES"
# #23: mark the arm invalid when a default route uses $1 or $1 joined or left
# the device set. Metric changes of other devices do not count. Remove only
# a default route on $1.
route_check() {
  local dev="$1" who="$2" now now_raw
  now="$(route_defaults)"
  now_raw="$(ip -4 route show default 2>&1 || true)"
  echo "$who default routes: $now" | tee -a "$SPEED_LINES"
  if route_devs_invalid "$dev" "$ROUTE_START_RAW" "$now_raw"; then
    echo "arm_valid: no (default route moved: start [$ROUTE_START] now [$now] test dev $dev)" | tee -a "$SPEED_LINES"
    while ip -4 route show default dev "$dev" 2>&1 | grep -q -e '^default'; do
      ip route del default dev "$dev" 2>&1 || break
    done
  fi
}
# #43: speed_run (download and upload phases of one driver) is in its own
# file, so a shell test runs it with stubs.
# shellcheck source=speed-run.sh
. "$HERE/speed-run.sh"
# #2: ping the AP with payload sizes 64, 512, 1000 and 1472 bytes (H1: a
# length limit). Counts only.
ping_sizes() {
  local dev="$1" who="$2" s p tx rx
  for s in 64 512 1000 1472; do
    p="$(ping -n -q -c 5 -W 2 -s "$s" -M do -I "$dev" "$AP_ADDR" 2>&1 || true)"
    tx="$(printf '%s\n' "$p" | sed -n 's/^\([0-9]*\) packets transmitted.*/\1/p')"
    rx="$(printf '%s\n' "$p" | sed -n 's/.* \([0-9]*\) received.*/\1/p')"
    echo "$who ping size $s transmitted: ${tx:-0}, received: ${rx:-0}" | tee -a "$SPEED_LINES"
  done
}
# #267: PROBE_POWER_SAVE=on|off sets the power save of the station interface,
# for both drivers. A value that does not read back makes the arm void.
power_save_set() {
  local dev="$1" who="$2" want="${PROBE_POWER_SAVE:-}" got
  [ -n "$want" ] || return 0
  iw dev "$dev" set power_save "$want" 2>&1 || true
  got="$(iw dev "$dev" get power_save 2>&1 | head -n 1)"
  if [ "$got" = "Power save: $want" ]; then
    echo "$who power_save_set $want: pass" | tee -a "$SPEED_LINES"
  else
    echo "$who power_save_set $want: fail" | tee -a "$SPEED_LINES"
    echo "arm_valid: no ($who power save is not $want)" | tee -a "$SPEED_LINES"
  fi
}
# #307: PROBE_RATE_MASK is the words of `iw dev DEV set bitrates`, for the fork
# station only. A command that fails makes the arm void. The arrival is read
# from rc_stats of the start. #313: after a failure the error text of iw and
# the answer to a short list of other masks are written, then no mask is left
# set.
rate_set() {
  local dev="$1" who="$2" want="${PROBE_RATE_MASK:-}" err m
  [ -n "$want" ] || return 0
  # shellcheck disable=SC2086
  if err="$(iw dev "$dev" set bitrates $want 2>&1)"; then
    echo "$who rate_set $want: pass" | tee -a "$SPEED_LINES"
    return 0
  fi
  echo "$who rate_set $want: fail" | tee -a "$SPEED_LINES"
  echo "$who rate_set error: $err" | tee -a "$SPEED_LINES"
  echo "arm_valid: no ($who bit rates did not take $want)" |
    tee -a "$SPEED_LINES"
  while IFS= read -r m; do
    # shellcheck disable=SC2086
    if iw dev "$dev" set bitrates $m > /dev/null 2>&1; then
      echo "$who rate_try $m: pass" | tee -a "$SPEED_LINES"
    else
      echo "$who rate_try $m: fail" | tee -a "$SPEED_LINES"
    fi
  done <<'EOF'
vht-mcs-5 2:8
legacy-5 ht-mcs-5 vht-mcs-5 2:0-9
legacy-5 ht-mcs-5 vht-mcs-5 1:0-9 2:8
ht-mcs-5 vht-mcs-5 2:8
vht-mcs-5 1:0-9 2:0-9 3:0-9
legacy-5 ht-mcs-5 vht-mcs-5 3:8
EOF
  iw dev "$dev" set bitrates > /dev/null 2>&1 || true
}
# The ping of the AP address on the station interface.
PING_TX=0
PING_RX=0
ping_ap() {
  local dev="$1" p
  p="$(ping -n -q -c 5 -W 2 -I "$dev" "$AP_ADDR" 2>&1 || true)"
  PING_TX="$(printf '%s\n' "$p" | sed -n 's/^\([0-9]*\) packets transmitted.*/\1/p')"
  PING_RX="$(printf '%s\n' "$p" | sed -n 's/.* \([0-9]*\) received.*/\1/p')"
  [ -n "$PING_TX" ] || PING_TX=0
  [ -n "$PING_RX" ] || PING_RX=0
}
# #29: the ref phase kernel log is read back from REF_EPOCH on.
REF_MODULE=bcm43602_min_drv
REF_EPOCH="$(date +%s)"
echo "b43next-29-ref-$REF_EPOCH" > /dev/kmsg
# #31: REF_SET="name=value,..." sets ref module parameters at load time.
# They are read-only in sysfs, so the values go into a modprobe.d file that
# sorts last, the ref unit restarts with the module unloaded, and the values
# are read back from sysfs. A mismatch marks the ref arm void. Empty
# REF_SET writes no file and changes nothing.
REF_SET_FILE=/run/modprobe.d/zz-b43next-ref-set.conf
if [ -n "${REF_SET:-}" ]; then
  set_ok=1
  diag_ref_set_file_write "$REF_SET" "$REF_MODULE" "$REF_SET_FILE" | tee -a "$SPEED_LINES" || set_ok=0
  if [ "$set_ok" = 1 ]; then
    systemctl stop "$REF_UNIT"
    if [ -d "/sys/module/$REF_MODULE" ]; then rmmod "$REF_MODULE" 2>&1 || true; fi
    systemctl start "$REF_UNIT"
    for _ in $(seq 1 30); do
      [ -e "/sys/class/net/$REF_IFACE" ] && break
      sleep 1
    done
    diag_ref_set_check "$REF_SET" "/sys/module/$REF_MODULE/parameters" | tee -a "$SPEED_LINES" || set_ok=0
  fi
  if [ "$set_ok" = 0 ]; then
    echo "ref arm_valid: no (REF_SET mismatch)" | tee -a "$SPEED_LINES"
  fi
fi
if [ "${PROBE_SPEED:-0}" = 1 ]; then
  if [ "$PROFILE" = testap ] && sta_join "$REF_IFACE"; then
    # #25: address, neighbour and port state after the join and the ping.
    diag_ref_line "$REF_IFACE" join "$REF_UNIT" "$STA_ADDR" | tee -a "$SPEED_LINES"
    ping_ap "$REF_IFACE"
    echo "ref ping transmitted: $PING_TX, received: $PING_RX" | tee -a "$SPEED_LINES"
    diag_ref_line "$REF_IFACE" ping "$REF_UNIT" "$STA_ADDR" | tee -a "$SPEED_LINES"
    power_save_set "$REF_IFACE" ref
    ping_sizes "$REF_IFACE" ref
    speed_run "$REF_IFACE" ref
    route_check "$REF_IFACE" ref
  else
    echo "ref speed: no join on $REF_IFACE (station file: $PROFILE)" | tee -a "$SPEED_LINES"
  fi
  sta_leave
fi

# #29: the ref phase kernel log (MAC addresses masked, as kernel.log) and
# the ref module parameter values, before the ref unit stops.
journalctl -k --since "@$REF_EPOCH" --no-pager 2>&1 | \
  sed -E 's/([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}/xx:xx:xx:xx:xx:xx/g' > "$OUT/kernel-ref.log" || true
echo "kernel-ref.log lines: $(wc -l < "$OUT/kernel-ref.log")"
diag_module_params "/sys/module/$REF_MODULE/parameters" > "$OUT/ref-module-args.txt"
# #31: the REF_SET file goes before the fork phase.
diag_ref_set_file_remove "$REF_SET_FILE" | tee -a "$SPEED_LINES"

# 4. Reference driver out. Its ExecStopPost gives the card to brcmfmac.
systemctl stop "$REF_UNIT"
# brcmfmac was just loaded by the unit stop and its probe can still hold it
# (bcm43602-driver #935): retry for up to 10 s, as the ref unit does.
for i in 1 2 3 4 5 6 7 8 9 10; do
  if modprobe -r brcmfmac_wcc brcmfmac 2>&1; then break; fi
  sleep 1
done
sleep 1
if [ -e /sys/bus/pci/devices/0000:03:00.0/driver ]; then
  echo "card still bound to $(basename "$(readlink -f /sys/bus/pci/devices/0000:03:00.0/driver)"); stop" >&2
  exit 1
fi
echo "card driver before load: none"

# 5. Load with TX on (#1542 default; given here so the log shows it).
# The log is read back from the journal from EPOCH on (ajob 12985).
EPOCH="$(date +%s)"
MARK="b43next-1542-probe-$EPOCH"
echo "$MARK" > /dev/kmsg
modprobe mac80211
modprobe cordic 2>&1 || true
# PROBE_LEGACY=1 adds bcm43602_legacy=1 (no HT and no VHT announced, #1542).
# PROBE_EXTRA_ARGS (#1547, run-grid.sh): more module arguments, split on spaces.
MODARGS=(fwpostfix=-1539 verbose=3 bcm43602_tx=1)
if [ "${PROBE_LEGACY:-0}" = 1 ]; then
  MODARGS+=(bcm43602_legacy=1)
fi
if [ -n "${PROBE_EXTRA_ARGS:-}" ]; then
  read -r -a EXTRA <<< "$PROBE_EXTRA_ARGS"
  MODARGS+=("${EXTRA[@]}")
fi
# #157: PROBE_ARG_MAKERS="tpc80,clip" runs test/phy_ac/make_<name>_arg.py on
# the public captures and adds their name=value words to the load line.
# The words are never echoed or written to a file. Only the maker names go
# to module_args.txt, and only pass/fail of the read back goes to speed.txt.
ARGTOOL="$HERE/../../test/phy_ac/load_arm_args.py"
ARM_WORDS=()
if [ -n "${PROBE_ARG_MAKERS:-}" ]; then
  arm_line="$(python3 "$ARGTOOL" --mode words --makers "$PROBE_ARG_MAKERS")"
  read -r -a ARM_WORDS <<< "$arm_line"
  unset arm_line
fi
# #332: the directory of the firmware that the module was told to load, read
# back from the module, and the first 12 digits of the sha-256 of its files.
# An arm that sets fwpostfix (fw:stock) is read by these lines.
fw_arrival() {
  local params="${B43_PARAMS:-/sys/module/b43_next/parameters}"
  local root="${FW_ROOT:-/lib/firmware}" post f h
  [ -r "$params/fwpostfix" ] || return 0
  post="$(cat "$params/fwpostfix")"
  echo "fw_dir b43$post"
  for f in ucode49 ac9initvals49 ac9bsinitvals49; do
    if [ -r "$root/b43$post/$f.fw" ]; then
      h="$(sha256sum "$root/b43$post/$f.fw")"
      echo "fw_file $f ${h:0:12}"
    else
      echo "fw_file $f missing"
    fi
  done
}
echo "${MODARGS[*]} arg_makers=${PROBE_ARG_MAKERS:-none}" > "$OUT/module_args.txt"
insmod "$KO" "${MODARGS[@]}" "${ARM_WORDS[@]}"
fw_arrival | tee -a "$OUT/module_args.txt" "$SPEED_LINES"
ARM_WORDS=()
if [ -n "${PROBE_ARG_MAKERS:-}" ]; then
  if ! python3 "$ARGTOOL" --mode check --makers "$PROBE_ARG_MAKERS" \
      --params-dir /sys/module/b43_next/parameters | tee -a "$SPEED_LINES"; then
    echo "arm_valid: no (module argument read back)" | tee -a "$SPEED_LINES"
  fi
fi
for p in bcm43602_legacy bcm43602_vht bcm43602_rx_trailer nohwcrypt; do
  if [ -r "/sys/module/b43_next/parameters/$p" ]; then
    echo "$p=$(cat "/sys/module/b43_next/parameters/$p")" >> "$OUT/module_args.txt"
  fi
done
sleep 3
echo "card driver after load: $(basename "$(readlink -f /sys/bus/pci/devices/0000:03:00.0/driver 2>&1)" 2>&1)"

for n in /sys/class/net/*; do
  [ -e "$n/device" ] || continue
  if readlink -f "$n/device" | grep -q '0000:03:00.0'; then IFACE="$(basename "$n")"; fi
done
echo "iface: ${IFACE:-none}"

IS_UP=no
BSS_COUNT=0
ASSOC=no
FREQ=none
PING_TX=0
PING_RX=0
JOIN_RC=n/a
if [ -n "$IFACE" ]; then
  # 6. One scan with NetworkManager off the interface (as step 2). With TX on
  #    mac80211 probes actively on the 5 GHz channels without radar duty.
  NM_RC=0
  nm_quiet device set "$IFACE" managed no || NM_RC=$?
  [ "$NM_RC" = 0 ] || echo "nmcli unmanage $IFACE exit: $NM_RC"
  cal_state "$IFACE" start
  ip link set "$IFACE" up 2>&1 || echo "ip link up failed"
  sleep 2
  if ip link show dev "$IFACE" 2>&1 | grep -q '<[^>]*UP[^>]*>'; then IS_UP=yes; fi
  SCAN="$(timeout 15 iw dev "$IFACE" scan 2>&1 || true)"
  BSS_COUNT="$(printf '%s\n' "$SCAN" | grep -c '^BSS' || true)"
  unset SCAN
  echo "scan bss count: $BSS_COUNT"

  # 7. Associate: the test AP's station file on the b43-next interface
  #    (wpa_supplicant, as the bcm43602-driver hardware runs do).
  if [ "$PROFILE" = testap ]; then
    JOIN_RC=0
    sta_join "$IFACE" || JOIN_RC=$?
    echo "station join exit: $JOIN_RC"
    LINK="$(iw dev "$IFACE" link 2>&1 || true)"
    if printf '%s\n' "$LINK" | grep -q '^Connected to'; then ASSOC=yes; fi
    FREQ="$(printf '%s\n' "$LINK" | sed -n 's/^[[:space:]]*freq: \([0-9]*\).*/\1/p' | head -n 1)"
    [ -n "$FREQ" ] || FREQ=none
    unset LINK
    echo "associated: $ASSOC, freq: $FREQ"
    if [ "$ASSOC" = yes ]; then phy_readback "$IFACE" assoc; fi
    if [ "$ASSOC" = yes ]; then cal_state "$IFACE" assoc; fi
    if [ "$ASSOC" = yes ]; then read_effect "$IFACE"; fi

    # 8. Ping the test AP's address.
    ping_ap "$IFACE"
    echo "ping transmitted: $PING_TX, received: $PING_RX"

    # 8b. PROBE_SPEED=1 (#1546): the same download test on the fork.
    if [ "${PROBE_SPEED:-0}" = 1 ] && [ "$ASSOC" = yes ]; then
      power_save_set "$IFACE" fork
      rate_set "$IFACE" fork
      # #1547: power save before and after (a missed wake stops RX too).
      echo "power_save before: $(iw dev "$IFACE" get power_save 2>&1 | head -n 1)" | tee -a "$SPEED_LINES"
      ping_sizes "$IFACE" fork
      # #33: the AP selects the station by this address. It is not printed.
      AP_STATION_DUT="$(cat "/sys/class/net/$IFACE/address" 2>/dev/null || true)"
      rate_stats "$IFACE" before
      speed_run "$IFACE" fork
      rate_stats "$IFACE" after
      ap_station_sample fork-after 1 "$AP_STATION_DUT" "$AP_STATION_OUT"
      ap_station_summary fork-after "$AP_STATION_OUT" | tee -a "$SPEED_LINES"
      dut_station_sample dut-fork-after 1 "$IFACE" "$DUT_STATION_OUT"
      dut_station_summary dut-fork-after "$DUT_STATION_OUT" | tee -a "$SPEED_LINES"
      route_check "$IFACE" fork
      phy_readback "$IFACE" after-speed
      cal_state "$IFACE" after-speed
      echo "power_save after: $(iw dev "$IFACE" get power_save 2>&1 | head -n 1)" | tee -a "$SPEED_LINES"
    fi

    # 9. Leave the test AP before the cleanup.
    sta_leave
  fi
  ip link set "$IFACE" down 2>&1 || true
fi

# 10. Keep the kernel log from the mark on (the journal, not the dmesg ring),
#     MAC addresses masked: mac80211 logs the BSSID at authentication.
journalctl -k --since "@$EPOCH" --no-pager 2>&1 | \
  sed -E 's/([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}/xx:xx:xx:xx:xx:xx/g' > "$OUT/kernel.log" || true
echo "kernel.log lines: $(wc -l < "$OUT/kernel.log")"

# 10b. Where the join stops (#1542, ajob 12998: nmcli exit 4, no mac80211
#      auth line). Counts only: NetworkManager and wpa_supplicant lines can
#      name the SSID and the profile, so no line is kept.
JOURNAL_NM="$(journalctl -u NetworkManager -u wpa_supplicant -u iwd --since "@$EPOCH" --no-pager 2>&1 || true)"
JOIN_COUNTS="$OUT/join_counts.txt"
: > "$JOIN_COUNTS"
for p in 'CTRL-EVENT-SCAN-STARTED' 'CTRL-EVENT-SCAN-RESULTS' 'CTRL-EVENT-SCAN-FAILED' \
         'Trying to associate' 'SME: Trying to authenticate' 'timed out' \
         'CTRL-EVENT-ASSOC-REJECT' 'CTRL-EVENT-AUTH-REJECT' 'CTRL-EVENT-CONNECTED' \
         'CTRL-EVENT-DISCONNECTED' 'CTRL-EVENT-SSID-TEMP-DISABLED' '4-Way Handshake failed' \
         'ssid-not-found' 'no-secrets' 'supplicant-timeout' 'supplicant-disconnect' \
         'supplicant-failed' 'state change' 'not available' 'Activation: failed' \
         'interface-name' 'mac-address' 'not compatible'; do
  printf '%-32s %s\n' "$p" "$(printf '%s\n' "$JOURNAL_NM" | grep -c -e "$p" || true)" >> "$JOIN_COUNTS"
done
unset JOURNAL_NM
for p in 'authenticate with' 'send auth to' 'direct probe to' 'aborting authentication' \
         'authenticated' 'associate with' 'associated' 'deauthenticating' 'RX AssocResp'; do
  printf '%-32s %s\n' "kernel: $p" "$(grep -c -e "$p" "$OUT/kernel.log" || true)" >> "$JOIN_COUNTS"
done
printf '%-32s %s\n' "nm wifi backend" "$(systemctl is-active iwd 2>&1 | head -n 1)/iwd $(systemctl is-active wpa_supplicant 2>&1 | head -n 1)/wpa" >> "$JOIN_COUNTS"
cat "$JOIN_COUNTS"

# 11. Summary of the Done when lines (#1542).
{
  echo "profile                      $PROFILE"
  echo "iface_up                     $IS_UP"
  echo "scan_bss_count               $BSS_COUNT"
  echo "station_join_exit            $JOIN_RC"
  echo "associated                   $ASSOC"
  echo "freq_mhz                     $FREQ"
  echo "ping_transmitted             $PING_TX"
  echo "ping_received                $PING_RX"
  cat "$SPEED_LINES"
  for p in 'MAC suspend failed' 'PSM microcode watchdog' 'Controller RESET' \
           'TX status' 'TX-status' 'TX suppressed' 'DMA tx mapping failure' \
           'PHY init failed' 'Oops' 'BUG' 'WARNING'; do
    printf '%-28s %s\n' "$p" "$(grep -c -e "$p" "$OUT/kernel.log" || true)"
  done
} | tee "$OUT/summary.txt"
