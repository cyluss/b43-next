#!/usr/bin/env bash
# #79: one VFIO run (hardware). sudo bash run_x86_once.sh KO_PATH
# The card goes to an x86 QEMU guest that runs the host LTS kernel and our
# b43-next.ko. Console and vfio trace go to ~/hwrun, the card comes back at
# the end. The trace events are those of the macOS capture.
set -euo pipefail
KO=$1
K=6.18.62-1-lts; M=/usr/lib/modules/$K; KERNEL=/boot/vmlinuz-linux-lts
SRCFW=/lib/firmware/bcm43602_c
BDF=0000:03:00.0; D=/sys/bus/pci/devices/$BDF
HERE=$(cd "$(dirname "$0")" && pwd)
file -L "$KERNEL" | grep -q "version $K" || { echo "kernel is not $K" >&2; exit 1; }
modinfo -F vermagic "$KO" | grep -q "^$K " || { echo "module is not for $K" >&2; exit 1; }
# #87: one directory per run. Seconds in the name, and no -p: a clash stops
# the run instead of replacing the trace of an earlier run. Made after the
# input checks, so a run that fails them leaves no empty directory.
OUT=/home/kang/hwrun/i79-x86-$(date +%m%d-%H%M%S); mkdir "$OUT"

# initramfs: static busybox, the modules (decompressed), the ucode, /init.
R=$OUT/root; mkdir -p "$R/bin" "$R/proc" "$R/sys" "$R/dev" "$R/lib/modules" "$R/lib/firmware/b43-1539"
cp /usr/bin/busybox "$R/bin/busybox"
cp "$HERE/guest_init.sh" "$R/init"; chmod +x "$R/init"
for m in net/rfkill/rfkill net/wireless/cfg80211 lib/crypto/libarc4 net/mac80211/mac80211 lib/math/cordic drivers/bcma/bcma; do
  f=$(ls "$M/kernel/$m.ko"* 2>/dev/null | head -n 1) || true
  [ -n "$f" ] || { echo "no $m"; continue; }
  case "$f" in *.zst) zstd -q -d -c "$f" > "$R/lib/modules/$(basename "$m").ko" ;; *) cp "$f" "$R/lib/modules/" ;; esac
done
cp "$KO" "$R/lib/modules/b43-next.ko"
# ucode: the 48 build, as probe-step1.sh writes it, into the guest only.
python3 "$HERE/../convert-brcmsmac-ucode.py" \
  "$SRCFW/d11ucode48.bin" "$SRCFW/d11ac8initvals48.bin" "$SRCFW/d11ac8bsinitvals48.bin" "$R/lib/firmware/b43-1539"
ls "$R"/lib/firmware/b43-1539/*.fw > /dev/null
# board files that the driver asks for at core init (bmc params, FEM, TX gain).
cp -r /lib/firmware/bcm43602_min "$R/lib/firmware/"
(cd "$R" && find . | cpio -o -H newc --quiet | gzip -9) > "$OUT/initrd.cpio.gz"
sha256sum "$KO" "$HERE/guest_init.sh" > "$OUT/inputs_sha256.txt"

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
