#!/bin/bash
# BCM43602 (#1540) step 2: load b43-next.ko on the MacBook card, bring the interface
# up, scan once, keep the kernel log, and give the card back to the daily driver.
#
# Usage (root, on the MacBook, from the top of the fork):
#   scripts/bcm43602/probe-step2.sh KO_PATH
# Writes kernel.log and summary.txt into $AJOB_OUT (or ./probe-out).
# The scan result is kept only as counts: the BSS count, the set of
# frequencies and the UP state. No MAC address, BSSID or SSID is written.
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
HERE="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$OUT"
trap 'bash "$HERE/cleanup-step1.sh" 2>&1 | tee "$OUT/cleanup.log"' EXIT

echo "ko sha256: $(sha256sum "$KO" | cut -d' ' -f1)"
echo "kernel: $(uname -r)"

# 1. Microcode: our 48 build (ADR-0012 default), written as b43 .fw files.
#    Same files and postfix as step 1.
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

# 3. Daily driver out. Its ExecStopPost gives the card to brcmfmac.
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

# 4. Load. The PCI table has 0x43ba, so the bridge binds the free card at load time.
# The log is read back from the journal from EPOCH on: debug output can push
# the mark out of the dmesg ring (ajob 12985: kernel.log was empty).
EPOCH="$(date +%s)"
MARK="b43next-1540-probe-$EPOCH"
echo "$MARK" > /dev/kmsg
modprobe mac80211
modprobe cordic 2>&1 || true
insmod "$KO" fwpostfix=-1539 verbose=3
sleep 3
echo "card driver after load: $(basename "$(readlink -f /sys/bus/pci/devices/0000:03:00.0/driver 2>&1)" 2>&1)"

# 5. Interface up, one scan. The scan text stays in memory: only counts leave it.
IFACE=""
for n in /sys/class/net/*; do
  [ -e "$n/device" ] || continue
  if readlink -f "$n/device" | grep -q '0000:03:00.0'; then IFACE="$(basename "$n")"; fi
done
echo "iface: ${IFACE:-none}"
BSS_COUNT=0
FREQS=none
IS_UP=no
if [ -n "$IFACE" ]; then
  nmcli device set "$IFACE" managed no 2>&1 || true
  ip link set "$IFACE" up 2>&1 || echo "ip link up failed"
  sleep 2
  if ip link show dev "$IFACE" 2>&1 | grep -q '<[^>]*UP[^>]*>'; then IS_UP=yes; fi
  SCAN="$(timeout 15 iw dev "$IFACE" scan 2>&1 || true)"
  BSS_COUNT="$(printf '%s\n' "$SCAN" | grep -c '^BSS' || true)"
  FREQS="$(printf '%s\n' "$SCAN" | sed -n 's/^[[:space:]]*freq: \([0-9]*\).*/\1/p' | sort -n -u | tr '\n' ' ')"
  [ -n "$FREQS" ] || FREQS=none
  SCAN_ERR="$(printf '%s\n' "$SCAN" | grep -c -e 'command failed' -e 'Operation not' -e 'Device or resource busy' || true)"
  unset SCAN
  ip link set "$IFACE" down 2>&1 || true
fi

# 6. Keep the kernel log from the mark on (the journal, not the dmesg ring).
journalctl -k --since "@$EPOCH" --no-pager > "$OUT/kernel.log" 2>&1 || true
echo "kernel.log lines: $(wc -l < "$OUT/kernel.log")"

# 7. Summary of the Done when lines (#1540).
{
  echo "iface_up                     $IS_UP"
  echo "scan_bss_count               $BSS_COUNT"
  echo "scan_freqs_mhz               $FREQS"
  echo "scan_error_lines             ${SCAN_ERR:-n/a}"
  for p in 'PHY.*[Rr]evision 18' 'Radio.*0x2069' 'Loading firmware version' 'BMC init' \
           'PHY init failed' 'channel' 'Microcode not responding' 'file-format error' \
           'firmware file' 'MAC suspend failed' 'PSM microcode watchdog' \
           'Controller RESET' 'TX dropped, bcm43602_tx=0' 'Wireless interface started' \
           'Oops' 'BUG' 'WARNING'; do
    printf '%-28s %s\n' "$p" "$(grep -c -e "$p" "$OUT/kernel.log" || true)"
  done
  # BCM43602 (#1540): the RX diagnostic lines of core rev 49. The count of
  # each kind, then the last line of each kind (status words, no address).
  for k in 'rxdiag count' 'rxdiag drop' 'rxdiag shm' 'rxdiag regs at=start' \
           'rxdiag regs at=stop' 'rxdiag chan'; do
    printf '%-28s %s\n' "$k" "$(grep -c -e "BCM43602 (#1540) $k" "$OUT/kernel.log" || true)"
  done
  for k in 'rxdiag count' 'rxdiag drop' 'rxdiag shm' 'rxdiag regs at=start' \
           'rxdiag regs at=stop' 'rxdiag chan'; do
    last="$(grep -e "BCM43602 (#1540) $k" "$OUT/kernel.log" | tail -n 1 || true)"
    echo "last ${k}: ${last#*"BCM43602 (#1540) "}"
  done
} | tee "$OUT/summary.txt"
