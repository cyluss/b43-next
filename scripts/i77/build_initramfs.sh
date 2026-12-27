#!/bin/bash
# Builds an ARM initramfs for the QEMU virt guest: static busybox, the
# router wl.ko from the DD-WRT r64764 R8000 image, and an init script that
# loads it and keeps a shell on the serial console.
# The firmware image is fetched here, on the job host; nothing is copied in.
set -euo pipefail
OUT=${AJOB_OUT:-$PWD/out}
mkdir -p "$OUT"
JOBSRC=$PWD
W=$PWD/work-initramfs
mkdir -p "$W"
cd "$W"
TCN=armv7-eabihf--glibc--stable-2024.02-1
if [ ! -d "$TCN" ]; then
  curl -fsSL -o tc.tar.bz2 "https://toolchains.bootlin.com/downloads/releases/toolchains/armv7-eabihf/tarballs/$TCN.tar.bz2"
  tar xjf tc.tar.bz2
fi
CC=$W/$TCN/bin/arm-buildroot-linux-gnueabihf-

BB=busybox-1.36.1
if [ ! -d "$BB" ]; then
  curl -fsSL -o bb.tar.bz2 "https://busybox.net/downloads/$BB.tar.bz2"
  tar xjf bb.tar.bz2
fi
make -C "$BB" ARCH=arm CROSS_COMPILE="$CC" defconfig > "$OUT/busybox_config.log" 2>&1
sed -i 's/^# CONFIG_STATIC is not set$/CONFIG_STATIC=y/' "$BB/.config"
sed -i 's/^CONFIG_TC=y$/# CONFIG_TC is not set/' "$BB/.config"
make -C "$BB" ARCH=arm CROSS_COMPILE="$CC" -j"$(nproc)" > "$OUT/busybox_build.log" 2>&1
file "$BB/busybox" | tee "$OUT/busybox_file.txt"

IMG=netgear-r8000-webflash.bin
if [ ! -f "$IMG" ]; then
  curl -fsSL -o "$IMG" "https://mirror.math.princeton.edu/pub/ddwrt/betas/2026/05-08-2026-r64764/netgear-r8000/$IMG"
fi
sha256sum "$IMG" | tee "$OUT/image_sha256.txt"
command -v unsquashfs > "$OUT/tools.txt" 2>&1 || echo "unsquashfs missing" >> "$OUT/tools.txt"
command -v binwalk >> "$OUT/tools.txt" 2>&1 || echo "binwalk missing" >> "$OUT/tools.txt"
# Find the squashfs magic and unpack only wl.ko.
OFF=$(grep -obUaP 'hsqs' "$IMG" | head -1 | cut -d: -f1)
echo "squashfs offset $OFF" | tee "$OUT/squashfs_offset.txt"
dd if="$IMG" of=root.sqfs bs=1 skip="$OFF" status=none
# The job host has no unsquashfs: build squashfs-tools (xz, gzip, lzo off).
UNSQ=$(command -v unsquashfs || true)
if [ -z "$UNSQ" ]; then
  ST=squashfs-tools-4.6.1
  if [ ! -x "$ST/squashfs-tools/unsquashfs" ]; then
    curl -fsSL -o st.tar.gz "https://github.com/plougher/squashfs-tools/archive/refs/tags/4.6.1.tar.gz"
    tar xzf st.tar.gz
    make -C "$ST/squashfs-tools" XZ_SUPPORT=1 GZIP_SUPPORT=1 LZO_SUPPORT=0 LZ4_SUPPORT=0 ZSTD_SUPPORT=0 unsquashfs > "$OUT/squashfs_tools_build.log" 2>&1
  fi
  UNSQ=$W/$ST/squashfs-tools/unsquashfs
fi
"$UNSQ" -s root.sqfs > "$OUT/squashfs_super.txt" 2>&1 || true
rm -rf sq
"$UNSQ" -d sq root.sqfs 'lib/modules/*/wl.ko' > "$OUT/unsquashfs.log" 2>&1
WL=$(find sq -name wl.ko | head -1)
ls -l "$WL" | tee "$OUT/wl_ko.txt"

R=$W/rootfs
rm -rf "$R"
mkdir -p "$R/bin" "$R/sbin" "$R/proc" "$R/sys" "$R/dev" "$R/lib/modules" "$R/tmp"
cp "$BB/busybox" "$R/bin/busybox"
cp "$WL" "$R/lib/modules/wl.ko"
cp "$JOBSRC/scripts/i77/guest_init.sh" "$R/init"
chmod +x "$R/init" "$R/bin/busybox"
(cd "$R" && find . | cpio -o -H newc --quiet | gzip -9) > "$OUT/initramfs.cpio.gz"
ls -l "$OUT/initramfs.cpio.gz" | tee "$OUT/initramfs_size.txt"
exit 0
