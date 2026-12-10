#!/bin/bash
# BCM43602 (#1539): give the card back to the daily driver after a step 1 probe.
# Safe to run more than once, and after a failed or timed-out probe (ajob --cleanup).
# Run as root on the MacBook.
set -u
FWDIR=/lib/firmware/b43-1539
DAILY=bcm43602-daily.service

echo "cleanup: start"
for n in /sys/class/net/*; do
  [ -e "$n/device" ] || continue
  if readlink -f "$n/device" | grep -q '0000:03:00.0'; then
    ip link set "$(basename "$n")" down 2>&1 || true
  fi
done
if [ -d /sys/module/b43_next ]; then
  rmmod b43_next 2>&1 || echo "cleanup: rmmod b43_next failed"
fi
rm -rf "$FWDIR"
# #31: an aborted run can leave the DAILY_SET modprobe file. Remove it and
# restart the daily unit so the daily driver loads with the host values.
DAILY_SET_FILE=/run/modprobe.d/zz-b43next-daily-set.conf
if [ -e "$DAILY_SET_FILE" ]; then
  rm -f "$DAILY_SET_FILE"
  echo "daily set file removed"
  systemctl stop "$DAILY" 2>&1 || true
  if [ -d /sys/module/bcm43602_min_drv ]; then rmmod bcm43602_min_drv 2>&1 || true; fi
fi
if ! systemctl is-active --quiet "$DAILY"; then
  systemctl start "$DAILY" 2>&1 || echo "cleanup: start $DAILY failed"
fi
echo "cleanup: b43_next loaded: $([ -d /sys/module/b43_next ] && echo yes || echo no)"
echo "cleanup: $DAILY: $(systemctl is-active "$DAILY" 2>&1)"
[ ! -d /sys/module/b43_next ] && systemctl is-active --quiet "$DAILY"
