#!/bin/busybox sh
# #96: /init of the x86 guest for the daily driver (bcm43602_min_drv).
# Same steps as scripts/i79/guest_init.sh: load the driver on the
# passed-through card, bring the interface up once, wait, power off.
# The daily driver is a bcma driver: bcma binds the PCI bridge first
# (run 14637 without bcma: insmod failed on unknown bcma symbols).
# Its options come from /lib/modules/daily.opts (one line).
/bin/busybox --install -s /bin
mount -t proc proc /proc
mount -t sysfs sys /sys
mount -t devtmpfs dev /dev
echo "init: kernel $(uname -r)"
for m in rfkill cfg80211 libarc4 mac80211 cordic bcma; do
  [ -e /lib/modules/$m.ko ] && insmod /lib/modules/$m.ko && echo "init: $m loaded"
done
# Stock bcma has no 14e4:43ba ID; add it so bcma-pci-bridge binds the card
# (bcm43602_min bcma_bus.c; run 14638 without it: no probe, no iface).
echo "14e4 43ba" > /sys/bus/pci/drivers/bcma-pci-bridge/new_id
echo "init: new_id exit $?"
sleep 1
OPTS=$(cat /lib/modules/daily.opts)
echo "init: bcm43602_min_drv options from daily.opts"
insmod /lib/modules/bcm43602_min_drv.ko $OPTS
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
dmesg | tail -n 60
echo "init: done"
poweroff -f
