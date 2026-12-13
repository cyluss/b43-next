#!/bin/bash
# Builds the DD-WRT r64764 Northstar kernel (linux-4.4) on the job host.
# Output in $AJOB_OUT: .config, Module.symvers, zImage, error context,
# and the Broadcom driver Makefile lines that decide what builds.
set -euo pipefail
OUT=${AJOB_OUT:-$PWD/out}
mkdir -p "$OUT"
JOBSRC=$PWD
W=$PWD/work
mkdir -p "$W"
cd "$W"
C=69820f67f275e2bbcabee7ed59123ea26395664a
if [ ! -d dd-wrt/.git ]; then
  git clone --filter=blob:none --no-checkout --sparse https://github.com/mirror/dd-wrt.git dd-wrt
fi
cd dd-wrt
git sparse-checkout set --no-cone /src/linux/universal/linux-4.4/
git checkout -q "$C"
K=$W/dd-wrt/src/linux/universal/linux-4.4
for p in drivers/net/wireless/rt3352/rt2860v2_ap/Kconfig drivers/net/wireless/rt3352/rt2860v2_sta/Kconfig drivers/net/wireless/rt5592/Kconfig drivers/net/wireless/rt7612/rlt_wifi/Kconfig drivers/net/wireless/rt7620/rt2860v2_ap/Kconfig drivers/net/wireless/rt7620/rt2860v2_sta/Kconfig; do
  t=$(realpath -m "$K/$p")
  mkdir -p "$(dirname "$t")"
  [ -f "$t" ] || : > "$t"
done
cd "$W"
TCN=armv7-eabihf--glibc--stable-2024.02-1
if [ ! -d "$TCN" ]; then
  curl -fsSL -o tc.tar.bz2 "https://toolchains.bootlin.com/downloads/releases/toolchains/armv7-eabihf/tarballs/$TCN.tar.bz2"
  tar xjf tc.tar.bz2
fi
CC=$W/$TCN/bin/arm-buildroot-linux-gnueabihf-
"${CC}gcc" --version | head -1 | tee "$OUT/gcc_version.txt"
nproc > "$OUT/nproc.txt"

grep -n -E 'ctf|dhd|/et|hnd|wl|emf|igs' "$K/drivers/net/Makefile" > "$OUT/net_makefile.txt" || true
for f in "$K/drivers/net/hnd/Makefile" "$K/drivers/net/wl/Makefile" "$K/drivers/net/ctf/Makefile" "$K/drivers/net/dhd/Makefile" "$K/drivers/net/ethernet/et/Makefile"; do
  if [ -f "$f" ]; then
    echo "== $f" >> "$OUT/brcm_makefiles.txt"
    cat "$f" >> "$OUT/brcm_makefiles.txt"
  fi
done
ls -la "$K/drivers/net/hnd" "$K/drivers/net/wl" "$K/drivers/net/ctf" "$K/drivers/net/dhd" > "$OUT/brcm_dirs.txt" 2>&1 || true

# In-tree build: the Broadcom Makefiles test $(wildcard $(src)/...) for
# sources, which fails in an O= build and falls back to missing prebuilts.
O=$K
cp "$K/.config_northstar" "$O/.config"
# The router wl.ko imports the SMP spinlock entry points, so the firmware
# kernel was SMP (dual Cortex-A9). .config_northstar has SMP off.
"$K/scripts/config" --file "$O/.config" --enable SMP --set-val NR_CPUS 2 --enable DEBUG_FS
# VARIANT=virt: try the QEMU virt machine instead of the Northstar SoC,
# keeping the HND shared code that wl.ko imports.
if [ "${VARIANT:-ns}" = virt ]; then
  # The HND menu depends on PCI && BCM47XX, and BCM47XX needs the SoC.
  # Job-local edit: let HND depend on PCI only.
  sed -i 's/^\tdepends on PCI && BCM47XX$/\tdepends on PCI/' "$K/drivers/net/hnd/Kconfig"
  grep -n 'depends on PCI' "$K/drivers/net/hnd/Kconfig" > "$OUT/hnd_kconfig_dep.txt" || true
  # drivers/net/Makefile descends into hnd/ only under ifeq CONFIG_BCM47XX (line 69).
  sed -i '69s/^ifeq (\$(CONFIG_BCM47XX),y)$/ifeq ($(CONFIG_HND),y)/' "$K/drivers/net/Makefile"
  sed -n '69p' "$K/drivers/net/Makefile" > "$OUT/net_makefile_gate.txt"
  # Without BCM947XX, hnd links nvramstubs.o; the generated shared_ksyms.c
  # exports its nvram_* symbols but has no declaration for them.
  sed -i 's|^#include <pcie_core.h>$|#include <pcie_core.h>\n#include <bcmnvram.h>|' "$K/drivers/net/hnd/shared_ksyms.sh"
  grep -n 'bcmnvram' "$K/drivers/net/hnd/shared_ksyms.sh" > "$OUT/ksyms_include.txt" || true
  # Platform symbols from mach-brcm-hnd and plat-brcm that hnd.o links to.
  cp "$JOBSRC/scripts/i77/virt_stubs.c" "$K/drivers/net/hnd/virt_stubs.c"
  sed -i 's/^obj-\$(CONFIG_HND) := hnd.o shared_ksyms.o$/obj-$(CONFIG_HND) := hnd.o shared_ksyms.o virt_stubs.o/' "$K/drivers/net/hnd/Makefile"
  grep -n 'virt_stubs' "$K/drivers/net/hnd/Makefile" > "$OUT/hnd_makefile_stubs.txt" || true
  "$K/scripts/config" --file "$O/.config" --disable ARCH_BRCM --disable MACH_BRCM_NS \
    --enable ARCH_MULTIPLATFORM --enable ARCH_MULTI_V7 --enable ARCH_VIRT \
    --enable PCI --enable PCI_HOST_GENERIC --enable OF --enable SERIAL_AMBA_PL011 \
    --enable SERIAL_AMBA_PL011_CONSOLE --enable VIRTIO_MMIO --enable VIRTIO_BLK \
    --enable HND --enable SHMEM --enable TMPFS --enable DEVTMPFS --enable DEVTMPFS_MOUNT \
    --disable BCM_CTF --disable ET --disable DHDAP --disable WL \
    --disable B53 --disable B53_SRAB_DRIVER \
    --enable BLK_DEV_INITRD --enable RD_GZIP --enable PRINTK_TIME \
    --disable CMDLINE_FORCE --enable CMDLINE_FROM_BOOTLOADER --set-str CMDLINE "" \
    --enable VFP --enable VFPv3 --enable NEON
  # The guest busybox is armv7 hard-float. Without kernel VFP support its first
  # FP instruction raises SIGILL and /init dies (exitcode 0x4, job 13654).
  # .config_northstar forces "console=ttyS0 ... noinitrd" and ignores the
  # QEMU -append line: virt has no ttyS0 and the initramfs is skipped.
fi
if [ "${PCICFG_LOG:-1}" = 1 ]; then
  # Run 5 arm B (hyp_run5.md): log the BAR0 window writes and the stack of the last one wl.ko makes.
  bash "$JOBSRC/scripts/i77/pcicfg_log.sh" "$K" "$OUT"
fi
make -C "$K" ARCH=arm CROSS_COMPILE="$CC" olddefconfig > "$OUT/olddefconfig.log" 2>&1
cp "$O/.config" "$OUT/config"
grep -E '^(CONFIG_(ARCH_BRCM|MACH_BRCM_NS|ARCH_MULTIPLATFORM|ARCH_VIRT|PCI_HOST_GENERIC|HND|SMP|BCM47XX|ET|BCM_CTF|DHDAP|WL|BLK_DEV_INITRD|RD_GZIP|SERIAL_AMBA_PL011_CONSOLE|SERIAL_EARLYCON)=|# CONFIG_(BLK_DEV_INITRD|RD_GZIP) is not set|# CONFIG_(ARCH_VIRT|HND|PCI_HOST_GENERIC|ARCH_MULTIPLATFORM) is not set)' "$O/.config" > "$OUT/config_key.txt" || true
rc=0
make -C "$K" ARCH=arm CROSS_COMPILE="$CC" -j"$(nproc)" -k all > "$W/build.log" 2>&1 || rc=$?
if [ "${NVRAM_LOG:-1}" = 1 ]; then
  # The linked nvram_get is not where a grep finds it (job 13698): ask nm which
  # object defines it, patch that source, and build again.
  bash "$JOBSRC/scripts/i77/nvram_log.sh" "$O" "$K" "$OUT" "$CC"
  make -C "$K" ARCH=arm CROSS_COMPILE="$CC" -j"$(nproc)" -k all >> "$W/build.log" 2>&1 || rc=$?
fi
echo "build exit $rc" | tee "$OUT/build_exit.txt"
cp "$W/build.log" "$OUT/build.log"
grep -n -E 'error:|Error [0-9]|undefined!' "$W/build.log" | head -100 > "$OUT/build_errors.txt" || true
for d in drivers/net/hnd drivers/net/wl drivers/net/ctf drivers/net/dhd drivers/net/ethernet/et; do
  n=$(echo "$d" | tr / _)
  make -C "$K" ARCH=arm CROSS_COMPILE="$CC" -j1 "$d/" > "$OUT/serial_$n.log" 2>&1 || echo "$d exit $?" >> "$OUT/serial_exit.txt"
done
if [ -f "$O/Module.symvers" ]; then cp "$O/Module.symvers" "$OUT/"; fi
if [ -f "$O/arch/arm/boot/zImage" ]; then cp "$O/arch/arm/boot/zImage" "$OUT/"; fi
if [ -f "$O/vmlinux" ]; then "${CC}nm" "$O/vmlinux" > "$OUT/vmlinux.nm"; fi
exit 0
