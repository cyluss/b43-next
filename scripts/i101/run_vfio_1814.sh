#!/usr/bin/env bash
# #101: VFIO runs (hardware), the i77 vfio-once recipe with a 0x1814 arm.
# sudo env KDIR=DIR bash run_vfio_1814.sh -   (DIR from build_guest.sh, see RUN.md)
# Arms (vfio_arms.txt next to this script, or args):
#   w1814  host writes the macOS top byte to PCIe core 0x1814, reads back, restores. No guest boot.
#   -      control: guest boot, no change (same as i77 run 8 arm "-").
#   m1814  host writes the macOS top byte, reads back, boots the guest only if the read-back matches.
# Guest, kernel, initramfs and trace events are the i77 ones (scripts/i77/guest_init.sh).
set -euo pipefail
I77=$(dirname "$0")/../i77
SET=$(dirname "$0")/set_pcie_1814.py
# KDIR: directory with kernel/zImage and initramfs/initramfs.cpio.gz (build_guest.sh output).
# JOB (fallback): ajob output under /home/kang/ajob/jobs/JOB/out.
J=${KDIR:-/home/kang/ajob/jobs/${JOB:-x}/out}
[ -f "$J/kernel/zImage" ] || { echo "no kernel output at $J"; exit 2; }
[ -f "$J/initramfs/initramfs.cpio.gz" ] || { echo "no initramfs at $J"; exit 2; }
BDF=0000:03:00.0; D=/sys/bus/pci/devices/$BDF
OUT=/home/kang/hwrun/i101-vfio-$(date +%m%d-%H%M); mkdir -p "$OUT"
G=$I77/guest_init.sh; IRD=$OUT/initrd.cpio.gz; ov=$OUT/ov
mkdir -p "$ov"; cp "$G" "$ov/init"; chmod +x "$ov/init"
cp "$J/initramfs/initramfs.cpio.gz" "$IRD"
(cd "$ov" && echo init | cpio -o -H newc --quiet | gzip -9) >> "$IRD"
sha256sum "$G" "$SET" "$0" > "$OUT/sha256.txt"
drv=$(basename "$(readlink "$D/driver")"); rm_=$(cat "$D/reset_method")
back() { echo > "$D/driver_override"; echo $BDF > "$D/driver/unbind"; echo $BDF > "/sys/bus/pci/drivers/$drv/bind"; echo "$rm_" > "$D/reset_method"; echo "card: $(basename "$(readlink "$D/driver")")"; chown -R kang "$OUT"; }
trap back EXIT
echo > "$D/reset_method"; modprobe vfio-pci; echo vfio-pci > "$D/driver_override"
echo $BDF > "$D/driver/unbind"; echo $BDF > /sys/bus/pci/drivers/vfio-pci/bind
printf '%s\n' vfio_region_read vfio_region_write vfio_pci_read_config vfio_pci_write_config vfio_msi_enable vfio_intx_enable > "$OUT/ev"
# Memory decode must be on for the host BAR0 access (vfio-pci leaves it as found).
setpci -s $BDF COMMAND=0x2:0x2
A=$(dirname "$0")/vfio_arms.txt
if [ "$*" = - ] && [ -s "$A" ]; then set -- $(cat "$A"); cp "$A" "$OUT/vfio_arms.txt"; fi
orig=$(python3 "$SET" --bdf $BDF --mode read | sed -n 's/^i101 before //p')
echo "orig $orig" > "$OUT/orig_1814.txt"
n=0
for arm in "${@:--}"; do
	n=$((n+1))
	echo "$n $arm" >> "$OUT/arms.txt"
	case "$arm" in
	w1814)
		python3 "$SET" --bdf $BDF --mode match > "$OUT/host-$n.log" 2>&1 || echo "arm $n write exit $?" >> "$OUT/host-$n.log"
		python3 "$SET" --bdf $BDF --mode restore --word "$orig" >> "$OUT/host-$n.log" 2>&1 || echo "arm $n restore exit $?" >> "$OUT/host-$n.log"
		continue ;;
	m1814)
		if ! python3 "$SET" --bdf $BDF --mode match > "$OUT/host-$n.log" 2>&1; then
			echo "arm $n invalid: read-back differs, no boot" | tee -a "$OUT/host-$n.log"
			python3 "$SET" --bdf $BDF --mode restore --word "$orig" >> "$OUT/host-$n.log" 2>&1 || true
			continue
		fi ;;
	-) python3 "$SET" --bdf $BDF --mode read > "$OUT/host-$n.log" 2>&1 || true ;;
	*) echo "unknown arm $arm"; continue ;;
	esac
	timeout 180 qemu-system-arm -M virt,highmem=off -cpu cortex-a15 -smp 2 -m 512 -nographic -no-reboot \
		-kernel $J/kernel/zImage -initrd $IRD \
		-append "console=ttyAMA0 rdinit=/init init=/init" \
		-device vfio-pci,host=$BDF,x-no-mmap=on -trace "events=$OUT/ev,file=$OUT/trace-$n.log" -d guest_errors,unimp -D "$OUT/qemu-$n.log" \
		< /dev/null > "$OUT/console-$n.log" 2>&1 || echo "arm $n qemu exit $?"
	setpci -s $BDF COMMAND=0x2:0x2
	python3 "$SET" --bdf $BDF --mode restore --word "$orig" >> "$OUT/host-$n.log" 2>&1 || echo "arm $n restore exit $?" >> "$OUT/host-$n.log"
done
echo "out: $OUT"
