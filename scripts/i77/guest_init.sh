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
insmod /lib/modules/wl.ko
echo "init: insmod exit $?"
dmesg | tail -40
echo "init: done"
exec sh
