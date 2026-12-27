#!/usr/bin/env bash
# #101: hw job cleanup. Gives the card back to its host driver after a timeout or failure.
# Same steps as the cleanup of #77 run 8 (ajob 13884).
B=0000:03:00.0
D=/sys/bus/pci/devices/$B
echo > "$D/driver_override"
if [ -e "/sys/bus/pci/drivers/vfio-pci/$B" ]; then
	echo "$B" > /sys/bus/pci/drivers/vfio-pci/unbind
fi
echo "$B" > /sys/bus/pci/drivers_probe
echo default > "$D/reset_method"
test -e "$D/driver"
