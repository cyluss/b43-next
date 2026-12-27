#!/usr/bin/env bash
# #77: VFIO runs (hardware). sudo bash run_vfio_once.sh [NVRAM_ARM ...]
# Card to the QEMU ARM guest with wl.ko, one guest boot per arm (i77nv= values,
# "-" = none), console + vfio trace to ~/hwrun, card back at the end.
set -euo pipefail
J=/tmp/claude-1000/-home-kang-repos-archlinux/0b94614c-e5ce-4aa6-9b0c-9104cfac06e0/scratchpad/i77/job_out/${JOB:-13708}/out
[ -d /home/kang/ajob/jobs/${JOB:-x}/out/kernel ] && J=/home/kang/ajob/jobs/$JOB/out
BDF=0000:03:00.0; D=/sys/bus/pci/devices/$BDF
OUT=/home/kang/hwrun/i77-vfio-$(date +%m%d-%H%M); mkdir -p "$OUT"
# initramfs-only change: the kernel unpacks a second cpio after the first, so
# the current guest_init.sh as /init overrides the one in the job's initramfs.
G=$(dirname "$0")/guest_init.sh; IRD=$OUT/initrd.cpio.gz; ov=$OUT/ov
mkdir -p "$ov"; cp "$G" "$ov/init"; chmod +x "$ov/init"
cp "$J/initramfs/initramfs.cpio.gz" "$IRD"
(cd "$ov" && echo init | cpio -o -H newc --quiet | gzip -9) >> "$IRD"
sha256sum "$G" > "$OUT/init_sha256.txt"
drv=$(basename "$(readlink "$D/driver")"); rm_=$(cat "$D/reset_method")
back() { echo > "$D/driver_override"; echo $BDF > "$D/driver/unbind"; echo $BDF > "/sys/bus/pci/drivers/$drv/bind"; echo "$rm_" > "$D/reset_method"; echo "card: $(basename "$(readlink "$D/driver")")"; chown -R kang "$OUT"; }
trap back EXIT
echo > "$D/reset_method"; modprobe vfio-pci; echo vfio-pci > "$D/driver_override"
echo $BDF > "$D/driver/unbind"; echo $BDF > /sys/bus/pci/drivers/vfio-pci/bind
printf '%s\n' vfio_region_read vfio_region_write vfio_pci_read_config vfio_pci_write_config vfio_msi_enable vfio_intx_enable > "$OUT/ev"
n=0
# The recipe passes "-" only; an arms file next to the script gives the arm list instead.
A=$(dirname "$0")/vfio_arms.txt
if [ "$*" = - ] && [ -s "$A" ]; then set -- $(cat "$A"); cp "$A" "$OUT/vfio_arms.txt"; fi
for arm in "${@:--}"; do
	n=$((n+1)); nv=""
	case "$arm" in -) ;; wl:*) nv="i77wl=${arm#wl:}" ;; *) nv="i77nv=$arm" ;; esac
	echo "$n $arm" >> "$OUT/arms.txt"
	timeout 180 qemu-system-arm -M virt,highmem=off -cpu cortex-a15 -smp 2 -m 512 -nographic -no-reboot \
		-kernel $J/kernel/zImage -initrd $IRD \
		-append "console=ttyAMA0 rdinit=/init init=/init $nv" \
		-device vfio-pci,host=$BDF,x-no-mmap=on -trace "events=$OUT/ev,file=$OUT/trace-$n.log" -d guest_errors,unimp -D "$OUT/qemu-$n.log" \
		< /dev/null > "$OUT/console-$n.log" 2>&1 || echo "arm $n qemu exit $?"
done
echo "out: $OUT"
