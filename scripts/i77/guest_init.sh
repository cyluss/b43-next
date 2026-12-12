#!/bin/busybox sh
# /init of the QEMU virt guest initramfs (#77).
/bin/busybox --install -s /bin
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devtmpfs devtmpfs /dev
echo "init: kernel $(uname -r)"
echo "init: pci devices"
ls /sys/bus/pci/devices
echo "init: insmod wl.ko"
P=$(tr ' ' '\n' < /proc/cmdline | sed -n 's/^i77wl=//p' | tr ',' ' ')
echo "init: wl params: $P"
insmod /lib/modules/wl.ko $P
echo "init: insmod exit $?"
sleep 20
echo "init: dmesg after insmod"
dmesg | grep -v -e '^\[ *[0-5]\.'
echo "init: late config read (run 6, H5/H6)"
for d in /sys/bus/pci/devices/*; do
	[ "$(cat $d/vendor)" = 0x14e4 ] || continue
	echo "i77late $d"
	od -A x -t x4 -j 0x68 -N 0x1c $d/config
	od -A x -t x4 -N 0x4 $d/config
done
sleep 5
echo "init: net"
cat /proc/net/dev
ls /sys/class/net
echo "init: wl driver"
ls /sys/bus/pci/drivers/wl 2>&1
echo "init: done"
poweroff -f
exec sh
