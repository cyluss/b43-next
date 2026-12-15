#!/bin/bash
# #77: is the wl.ko of r64764 the newest R8000 one? Lists the DD-WRT beta
# builds, takes the newest that has netgear-r8000, and compares its wl.ko
# (sha256, modinfo metadata only) with r64764.
set -euo pipefail
OUT=${AJOB_OUT_DIR:?}
W=$PWD/work-cmp; mkdir -p "$W"; cd "$W"
B=https://mirror.math.princeton.edu/pub/ddwrt/betas
curl -fsSL "$B/" | grep -oE 'href="20[0-9]{2}/' | sort -u > years.txt
Y=$(tail -1 years.txt | grep -oE '20[0-9]{2}')
curl -fsSL "$B/$Y/" | grep -oE 'href="[0-9-]+-r[0-9]+/' | grep -oE '[0-9-]+-r[0-9]+' | sort -t r -k2 -n -u > builds.txt
cp builds.txt "$OUT/builds_$Y.txt"
NEW=""
for d in $(tac builds.txt); do
  if curl -fsSI "$B/$Y/$d/netgear-r8000/netgear-r8000-webflash.bin" > /dev/null 2>&1; then NEW=$d; break; fi
done
echo "newest with r8000: $NEW" | tee "$OUT/newest.txt"
ST=squashfs-tools-4.6.1
curl -fsSL -o st.tar.gz "https://github.com/plougher/squashfs-tools/archive/refs/tags/4.6.1.tar.gz"
tar xzf st.tar.gz
make -C "$ST/squashfs-tools" XZ_SUPPORT=1 GZIP_SUPPORT=1 LZO_SUPPORT=0 LZ4_SUPPORT=0 ZSTD_SUPPORT=0 unsquashfs > st.log 2>&1
UNSQ=$W/$ST/squashfs-tools/unsquashfs
for d in 2026/05-08-2026-r64764 "$Y/$NEW"; do
  n=$(basename "$d")
  curl -fsSL -o "$n.bin" "$B/$d/netgear-r8000/netgear-r8000-webflash.bin"
  OFF=$(grep -obUaP 'hsqs' "$n.bin" | head -1 | cut -d: -f1)
  dd if="$n.bin" of="$n.sqfs" bs=1 skip="$OFF" status=none
  "$UNSQ" -d "sq-$n" "$n.sqfs" 'lib/modules/*/wl.ko' > /dev/null 2>&1
  WL=$(find "sq-$n" -name wl.ko | head -1)
  { echo "== $n"; sha256sum "$WL"; ls -l "$WL"; modinfo "$WL" 2>&1 | grep -v -i -e alias; } >> "$OUT/wl_compare.txt"
done
cat "$OUT/wl_compare.txt"
