#!/bin/busybox sh
# #79: /init of the x86 guest. Load b43-next on the passed-through card,
# bring the interface up once (mac80211 starts on channel 1, 20 MHz), wait,
# and power off. The host records every BAR0 access of the guest.
/bin/busybox --install -s /bin
mount -t proc proc /proc
mount -t sysfs sys /sys
mount -t devtmpfs dev /dev
echo "init: kernel $(uname -r)"
for m in rfkill cfg80211 libarc4 mac80211 cordic bcma; do
  [ -e /lib/modules/$m.ko ] && insmod /lib/modules/$m.ko && echo "init: $m loaded"
done
echo "init: b43-next params fwpostfix=-1539 verbose=3"
insmod /lib/modules/b43-next.ko fwpostfix=-1539 verbose=3
echo "init: insmod exit $?"
sleep 3
IFACE=""
for n in /sys/class/net/*; do
  [ -e "$n/phy80211" ] && IFACE=$(basename "$n")
done
echo "init: iface ${IFACE:-none}"
if [ -n "$IFACE" ]; then
  ip link set "$IFACE" up
  echo "init: link up exit $?"
  sleep 15
  cat /sys/class/net/$IFACE/operstate
  ip link set "$IFACE" down
fi
dmesg | grep -i -e b43 -e phy -e radio -e firmware | tail -n 40
# issue 96 diagnostic lines, which the tail above can cut off (run 14645)
dmesg | grep -e i96crs
echo "init: done"
poweroff -f
