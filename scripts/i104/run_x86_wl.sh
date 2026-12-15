#!/usr/bin/env bash
# #104: one VFIO run of Linux wl in an x86 guest (hardware).
#   sudo bash run_x86_wl.sh ARM KERNEL MODDIR WL_KO
# ARM k0: KERNEL=/boot/vmlinuz-linux-lts MODDIR=/usr/lib/modules/6.18.62-1-lts/kernel
# ARM k1: KERNEL=k1/bzImage MODDIR=k1/modules (flat dir of .ko files)
# Same VM, card and trace events as scripts/i79/run_x86_once.sh.
set -euo pipefail
ARM=$1; KERNEL=$2; MODDIR=$3; WL=$4
BDF=0000:03:00.0; D=/sys/bus/pci/devices/$BDF
HERE=$(cd "$(dirname "$0")" && pwd)
[ -f "$KERNEL" ] || { echo "no kernel $KERNEL" >&2; exit 2; }
[ -f "$WL" ] || { echo "no wl.ko $WL" >&2; exit 2; }
OUT=/home/kang/hwrun/i104-$ARM-$(date +%m%d-%H%M%S); mkdir "$OUT"
R=$OUT/root; mkdir -p "$R/bin" "$R/proc" "$R/sys" "$R/dev" "$R/lib/modules"
cp /usr/bin/busybox "$R/bin/busybox"
cp "$HERE/guest_init_wl.sh" "$R/init"; chmod +x "$R/init"
for m in rfkill cfg80211 libarc4 lib80211 lib80211_crypt_tkip; do
  f=$(find "$MODDIR" -name "$m.ko*" | head -n 1) || true
  [ -n "$f" ] || { echo "no module $m (builtin or off)"; continue; }
  case "$f" in *.zst) zstd -q -d -c "$f" > "$R/lib/modules/$m.ko" ;; *) cp "$f" "$R/lib/modules/$m.ko" ;; esac
done
case "$WL" in *.zst) zstd -q -d -c "$WL" > "$R/lib/modules/wl.ko" ;; *) cp "$WL" "$R/lib/modules/wl.ko" ;; esac
(cd "$R" && find . | cpio -o -H newc --quiet | gzip -9) > "$OUT/initrd.cpio.gz"
sha256sum "$KERNEL" "$R/lib/modules/wl.ko" "$HERE/guest_init_wl.sh" > "$OUT/inputs_sha256.txt"

drv=$(basename "$(readlink "$D/driver")"); rm_=$(cat "$D/reset_method")
back() { echo > "$D/driver_override"; echo $BDF > "$D/driver/unbind"; echo $BDF > "/sys/bus/pci/drivers/$drv/bind"; echo "$rm_" > "$D/reset_method"; echo "card: $(basename "$(readlink "$D/driver")")"; chown -R kang "$OUT"; }
trap back EXIT
echo > "$D/reset_method"; modprobe vfio-pci; echo vfio-pci > "$D/driver_override"
echo $BDF > "$D/driver/unbind"; echo $BDF > /sys/bus/pci/drivers/vfio-pci/bind
printf '%s\n' vfio_region_read vfio_region_write vfio_pci_read_config vfio_pci_write_config vfio_msi_enable vfio_intx_enable > "$OUT/ev"
timeout 180 qemu-system-x86_64 -machine q35,accel=kvm -cpu host -smp 2 -m 1024 -nographic -no-reboot \
	-kernel "$KERNEL" -initrd "$OUT/initrd.cpio.gz" \
	-append "console=ttyS0 rdinit=/init panic=-1" \
	-device vfio-pci,host=$BDF,x-no-mmap=on -trace "events=$OUT/ev,file=$OUT/trace-1.log" -d guest_errors,unimp -D "$OUT/qemu-1.log" \
	< /dev/null > "$OUT/console-1.log" 2>&1 || echo "qemu exit $?"
echo "out: $OUT"
