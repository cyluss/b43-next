#!/bin/bash
# BCM43602 (#1539) step 1: load b43-next.ko on the MacBook card, bring the interface
# up once so the driver loads the microcode, keep the kernel log, and give the card
# back to the daily driver.
#
# Usage (root, on the MacBook, from the top of the fork):
#   scripts/bcm43602/probe-step1.sh KO_PATH
# Writes kernel.log and summary.txt into $AJOB_OUT (or ./probe-out).
# Pass: see summary.txt. The script exit code is the cleanup result, not the probe result.
set -euo pipefail
KO="$1"
OUT="${AJOB_OUT:-$PWD/probe-out}"
SRCFW=/lib/firmware/bcm43602_c
FWDIR=/lib/firmware/b43-1539
DAILY=bcm43602-daily.service
HERE="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$OUT"
trap 'bash "$HERE/cleanup-step1.sh" 2>&1 | tee "$OUT/cleanup.log"' EXIT

echo "ko sha256: $(sha256sum "$KO" | cut -d' ' -f1)"
echo "kernel: $(uname -r)"

# 1. Microcode: our 48 build (ADR-0012 default), written as b43 .fw files.
mkdir -p "$FWDIR"
python3 "$HERE/../convert-brcmsmac-ucode.py" \
  "$SRCFW/d11ucode48.bin" "$SRCFW/d11ac8initvals48.bin" "$SRCFW/d11ac8bsinitvals48.bin" "$FWDIR"
ls -l "$FWDIR"

# 2. Daily driver out. Its ExecStopPost gives the card to brcmfmac.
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

# 3. Load. The PCI table has 0x43ba, so the bridge binds the free card at load time.
MARK="b43next-1539-probe-$(date +%s)"
echo "$MARK" > /dev/kmsg
modprobe mac80211
modprobe cordic 2>&1 || true
insmod "$KO" fwpostfix=-1539 verbose=3
sleep 3
echo "card driver after load: $(basename "$(readlink -f /sys/bus/pci/devices/0000:03:00.0/driver 2>&1)" 2>&1)"

# 4. Interface up once: b43 loads the microcode at core init, which runs at up.
IFACE=""
for n in /sys/class/net/*; do
  [ -e "$n/device" ] || continue
  if readlink -f "$n/device" | grep -q '0000:03:00.0'; then IFACE="$(basename "$n")"; fi
done
echo "iface: ${IFACE:-none}"
if [ -n "$IFACE" ]; then
  nmcli device set "$IFACE" managed no 2>&1 || true
  ip link set "$IFACE" up 2>&1 || echo "ip link up failed (expected while PHY init refuses)"
  sleep 3
  ip link set "$IFACE" down 2>&1 || true
fi

# 5. Keep the kernel log from the mark on.
dmesg | sed -n "/$MARK/,\$p" > "$OUT/kernel.log"

# 6. Summary of the Done when lines (#1539).
{
  for p in 'PHY.*[Rr]evision 18' 'Radio.*0x2069' 'SPROM' 'ucode49' 'Loading firmware version' \
           'Microcode not responding' 'file-format error' 'PHY init not implemented' 'Oops' 'BUG' 'WARNING'; do
    printf '%-28s %s\n' "$p" "$(grep -c -e "$p" "$OUT/kernel.log" || true)"
  done
} | tee "$OUT/summary.txt"
