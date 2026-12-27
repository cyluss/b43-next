#!/bin/busybox sh
# #104 guest /init: load the support modules and Linux wl, print what decides
# the arm. Prints messages and counts only; no MAC, SSID or key.
/bin/busybox --install -s /bin
mount -t proc proc /proc
mount -t sysfs sys /sys
mount -t devtmpfs dev /dev
echo "i104: kernel $(uname -r)"
echo "i104: retbleed $(cat /sys/devices/system/cpu/vulnerabilities/retbleed)"
if [ -f /proc/config.gz ]; then
  echo "i104: config $(zcat /proc/config.gz | grep -e CONFIG_MITIGATION_RETHUNK)"
else
  echo "i104: config no /proc/config.gz"
fi
echo "i104: wl sha256 $(sha256sum /lib/modules/wl.ko | cut -d' ' -f1)"
for m in rfkill cfg80211 libarc4 lib80211 lib80211_crypt_tkip; do
  [ -f /lib/modules/$m.ko ] && insmod /lib/modules/$m.ko
done
drv() {
  for d in /sys/bus/pci/devices/*; do
    [ "$(cat $d/vendor)" = 0x14e4 ] || continue
    if [ -e $d/driver ]; then
      echo "i104: card $1 $(basename $d) driver $(basename $(readlink $d/driver))"
    else
      echo "i104: card $1 $(basename $d) driver none"
    fi
  done
}
drv before
echo "i104: insmod wl"
insmod /lib/modules/wl.ko
echo "i104: insmod exit $?"
sleep 15
drv after
echo "i104: interfaces $(ls /sys/class/net | tr '\n' ' ')"
echo "i104: thunk warn $(dmesg | grep -c -e 'Unpatched return thunk')"
echo "i104: code1 $(dmesg | grep -c -e 'failed with code 1')"
dmesg | grep -i -e wl -e thunk -e bcm | grep -v -i -e ether -e addr | tail -n 40
poweroff -f
