#!/bin/bash
# BCM43602 (#1542) step 3: load b43-next.ko on the MacBook card with TX on, scan
# once, associate with the home AP the way the daily driver's host does, ping
# the gateway, keep the kernel log, and give the card back to the daily driver.
#
# Usage (root, on the MacBook, from the top of the fork):
#   scripts/bcm43602/probe-step3.sh KO_PATH
# Writes kernel.log, summary.txt and cleanup.log into $AJOB_OUT (or ./probe-out).
#
# The home AP: the daily driver's host has no named profile in its tools.
# NetworkManager connects the daily interface (wlp3s0, bcm43602-driver
# tools/daily_driver.py IFACE) with an autoconnect profile, and
# tools/lib_dut_daily_recovery.py reads it as GENERAL.CON-UUID of that device.
# This script reads the same UUID before the daily driver stops and brings that
# profile up on the b43-next interface. The secrets stay in NetworkManager.
#
# Written out: counts, the association state, the frequency in MHz and the
# ping counts only. No password, SSID, BSSID, MAC address or profile name is
# printed or written (the profile is "home" in summary.txt). nmcli output is
# dropped, as it can name the profile. MAC addresses in kernel.log are masked.
# Needs in /lib/firmware/bcm43602_min the files of our daily driver:
# bmc_params_corerev49.bin, txgain_epa_5g_2069rev7.bin, femtable_femctrl2_2069rev7.bin.
# Pass: see summary.txt. The script exit code is the cleanup result, not the probe result.
set -euo pipefail
KO="$1"
OUT="${AJOB_OUT:-$PWD/probe-out}"
SRCFW=/lib/firmware/bcm43602_c
FWDIR=/lib/firmware/b43-1539
BOARDFW=/lib/firmware/bcm43602_min
DAILY=bcm43602-daily.service
DAILY_IFACE=wlp3s0
HERE="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$OUT"

PROFILE_UUID=""
IFACE=""
NM_UP=no
TEST_UUID=""
TEST_NAME=b43next-1542-test
IFNAME_CHANGED=no
ORIG_IFNAME=""

# Run nmcli, drop its output (it can name the profile), return its exit code.
nm_quiet() {
  local out rc=0
  out="$(nmcli "$@" 2>&1)" || rc=$?
  unset out
  return "$rc"
}

# The UUID of the connection on device $1, empty when none.
nm_dev_uuid() {
  local u
  u="$(nmcli -g GENERAL.CON-UUID device show "$1" 2>&1 || true)"
  if printf '%s\n' "$u" | grep -q -x -E '[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}'; then
    printf '%s\n' "$u"
  fi
}

# Leave the home profile and the b43-next interface to NetworkManager's
# defaults again, then give the card back. Safe to run more than once.
step3_cleanup() {
  if [ "$NM_UP" = yes ]; then
    nm_quiet --wait 15 connection down "$TEST_UUID" || echo "cleanup: connection down failed"
    NM_UP=no
  fi
  # The in-memory interface binding of the profile (#1542): put it back.
  if [ "$IFNAME_CHANGED" = yes ]; then
    nm_quiet connection modify --temporary "$PROFILE_UUID" connection.interface-name "$ORIG_IFNAME" \
      || echo "cleanup: interface binding restore failed"
    IFNAME_CHANGED=no
  fi
  if [ -n "$IFACE" ] && [ -e "/sys/class/net/$IFACE" ]; then
    nm_quiet device set "$IFACE" managed no || true
  fi
  local rc=0
  bash "$HERE/cleanup-step1.sh" 2>&1 || rc=$?
  # The daily driver's interface takes the profile again (autoconnect).
  # Wait up to 30 s, then ask NetworkManager once.
  if [ -n "$PROFILE_UUID" ]; then
    local back=no i
    for i in $(seq 1 30); do
      if [ "$(nm_dev_uuid "$DAILY_IFACE")" = "$PROFILE_UUID" ]; then
        back=yes; break
      fi
      sleep 1
    done
    if [ "$back" = no ]; then
      nm_quiet device set "$DAILY_IFACE" managed yes || true
      if nm_quiet --wait 30 connection up "$PROFILE_UUID" ifname "$DAILY_IFACE"; then
        back=yes
      fi
    fi
    echo "cleanup: home profile on $DAILY_IFACE: $back"
  fi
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

# 3. The home profile: the Wi-Fi connection the daily interface has now (UUID only).
PROFILE_UUID="$(nm_dev_uuid "$DAILY_IFACE")"
PROFILE=none
if [ -n "$PROFILE_UUID" ]; then
  PTYPE="$(nmcli -g connection.type connection show "$PROFILE_UUID" 2>&1 || true)"
  if [ "$PTYPE" = 802-11-wireless ]; then PROFILE=home; else PROFILE_UUID=""; fi
  unset PTYPE
fi
echo "profile: $PROFILE"
# A test copy left by an earlier run that did not finish (#1542).
nm_quiet connection delete id "$TEST_NAME" || true

# 3b. PROBE_SPEED=1 (#1546): download speed with the daily driver first, as
#     the baseline of the same session. Method of the daily runs (-tput-25):
#     tools/net/router_throughput.py, 25 s from the home router's web server,
#     bound to the interface. Three tests per driver. Value: mbps_mean (MB/s).
TPUT=/home/kang/repos/bcm43602-driver/tools/net/router_throughput.py
SPEED_LINES="$OUT/speed.txt"
: > "$SPEED_LINES"
speed_run() {
  local dev="$1" who="$2" i rc f
  for i in 1 2 3; do
    f="$OUT/tput-$who-$i.jsonl"
    rc=0
    # ajob 13018: the router's file is now 6183837 bytes (was 6037948).
    timeout 60 python3 -I "$TPUT" --duration 25 --expect-bytes 6183837 --bind-dev "$dev" --iface "$who" > "$f" 2>&1 || rc=$?
    printf '%s\n' "$who $i rc=$rc $(grep -o -e '"mbps_mean": [0-9.]*' -e '"verdict": "[A-Z]*"' -e '"iface_is_wireless": [a-z]*' "$f" | tr '\n' ' ')" \
      | tee -a "$SPEED_LINES"
  done
}
if [ "${PROBE_SPEED:-0}" = 1 ]; then
  if [ -n "$PROFILE_UUID" ]; then
    speed_run "$DAILY_IFACE" daily
  else
    echo "daily speed: no home profile on $DAILY_IFACE" | tee -a "$SPEED_LINES"
  fi
fi

# 4. Daily driver out. Its ExecStopPost gives the card to brcmfmac.
systemctl stop "$DAILY"
# brcmfmac was just loaded by the unit stop and its probe can still hold it
# (bcm43602-driver #935): retry for up to 10 s, as the daily unit does.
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
echo "${MODARGS[*]}" > "$OUT/module_args.txt"
insmod "$KO" "${MODARGS[@]}"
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
NM_RC=n/a
if [ -n "$IFACE" ]; then
  # 6. One scan with NetworkManager off the interface (as step 2). With TX on
  #    mac80211 probes actively on the 5 GHz channels without radar duty.
  nm_quiet device set "$IFACE" managed no || true
  ip link set "$IFACE" up 2>&1 || echo "ip link up failed"
  sleep 2
  if ip link show dev "$IFACE" 2>&1 | grep -q '<[^>]*UP[^>]*>'; then IS_UP=yes; fi
  SCAN="$(timeout 15 iw dev "$IFACE" scan 2>&1 || true)"
  BSS_COUNT="$(printf '%s\n' "$SCAN" | grep -c '^BSS' || true)"
  unset SCAN
  echo "scan bss count: $BSS_COUNT"

  # 7. Associate: the home profile on the b43-next interface.
  if [ -n "$PROFILE_UUID" ]; then
    nm_quiet device set "$IFACE" managed yes || true
    sleep 2
    # ajob 12999: the home profile binds to the daily interface name, so
    # NetworkManager refuses it on another interface. ajob 13000: an
    # in-memory copy (clone) joins but has no secrets (no-secrets). So bind
    # the home profile itself to the b43-next interface in memory only
    # (--temporary: the file on disk does not change), and put the old
    # interface name back after the test and in the cleanup.
    NM_RC=0
    echo "profile channel: $(nmcli -g 802-11-wireless.channel connection show "$PROFILE_UUID" 2>&1 | head -n 1)"
    ORIG_IFNAME="$(nmcli -g connection.interface-name connection show "$PROFILE_UUID" 2>&1 | head -n 1 || true)"
    if nm_quiet connection modify --temporary "$PROFILE_UUID" connection.interface-name "$IFACE"; then
      IFNAME_CHANGED=yes
      TEST_UUID="$PROFILE_UUID"
      NM_UP=yes
      nm_quiet --wait 45 connection up "$PROFILE_UUID" ifname "$IFACE" || NM_RC=$?
    else
      echo "interface binding of the profile: failed"
      NM_RC=bind-failed
    fi
    echo "nmcli connection up exit: $NM_RC"
    LINK="$(iw dev "$IFACE" link 2>&1 || true)"
    if printf '%s\n' "$LINK" | grep -q '^Connected to'; then ASSOC=yes; fi
    FREQ="$(printf '%s\n' "$LINK" | sed -n 's/^[[:space:]]*freq: \([0-9]*\).*/\1/p' | head -n 1)"
    [ -n "$FREQ" ] || FREQ=none
    unset LINK
    echo "associated: $ASSOC, freq: $FREQ"

    # 8. Ping the gateway of the default route on the interface.
    GW="$(ip -4 route show default dev "$IFACE" 2>&1 | awk '$1 == "default" && $2 == "via" {print $3; exit}')"
    if [ -n "$GW" ]; then
      PING="$(ping -n -q -c 5 -W 2 -I "$IFACE" "$GW" 2>&1 || true)"
      PING_TX="$(printf '%s\n' "$PING" | sed -n 's/^\([0-9]*\) packets transmitted.*/\1/p')"
      PING_RX="$(printf '%s\n' "$PING" | sed -n 's/.* \([0-9]*\) received.*/\1/p')"
      [ -n "$PING_TX" ] || PING_TX=0
      [ -n "$PING_RX" ] || PING_RX=0
      unset PING
    else
      echo "no default route on $IFACE"
    fi
    unset GW
    echo "ping transmitted: $PING_TX, received: $PING_RX"

    # 8b. PROBE_SPEED=1 (#1546): the same download test on the fork.
    if [ "${PROBE_SPEED:-0}" = 1 ] && [ "$ASSOC" = yes ]; then
      # #1547: power save before and after (a missed wake stops RX too).
      echo "power_save before: $(iw dev "$IFACE" get power_save 2>&1 | head -n 1)" | tee -a "$SPEED_LINES"
      speed_run "$IFACE" fork
      echo "power_save after: $(iw dev "$IFACE" get power_save 2>&1 | head -n 1)" | tee -a "$SPEED_LINES"
    fi

    # 9. Back to the defaults before the cleanup: profile down, unmanaged.
    if [ "$NM_UP" = yes ]; then
      nm_quiet --wait 15 connection down "$TEST_UUID" || echo "connection down failed"
    fi
    NM_UP=no
    if [ "$IFNAME_CHANGED" = yes ]; then
      nm_quiet connection modify --temporary "$PROFILE_UUID" connection.interface-name "$ORIG_IFNAME" \
        || echo "interface binding restore failed"
      IFNAME_CHANGED=no
    fi
    TEST_UUID=""
    nm_quiet device set "$IFACE" managed no || true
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
# The profile binds to an interface name or a MAC? Say only set or empty.
for f in connection.interface-name 802-11-wireless.mac-address 802-11-wireless.band 802-11-wireless.channel; do
  v="$(nmcli -g "$f" connection show "$PROFILE_UUID" 2>&1 || true)"
  if [ -n "$v" ]; then s=set; else s=empty; fi
  printf '%-32s %s\n' "profile $f" "$s" >> "$JOIN_COUNTS"
  unset v
done
printf '%-32s %s\n' "nm wifi backend" "$(systemctl is-active iwd 2>&1 | head -n 1)/iwd $(systemctl is-active wpa_supplicant 2>&1 | head -n 1)/wpa" >> "$JOIN_COUNTS"
cat "$JOIN_COUNTS"

# 11. Summary of the Done when lines (#1542).
{
  echo "profile                      $PROFILE"
  echo "iface_up                     $IS_UP"
  echo "scan_bss_count               $BSS_COUNT"
  echo "nmcli_up_exit                $NM_RC"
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
