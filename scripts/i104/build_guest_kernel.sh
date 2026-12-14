#!/usr/bin/env bash
# #104 arm K1: build a 6.18.62 guest kernel from the Arch LTS config with
# CONFIG_MITIGATION_RETHUNK=n and IKCONFIG, then build wl.ko for it.
#   bash scripts/i104/build_guest_kernel.sh
# Downloads linux-6.18.62.tar.xz and sha256sums.asc from https://cdn.kernel.org
# and checks the tarball sha256 against sha256sums.asc. Writes to $AJOB_OUT_DIR:
#   k1/bzImage k1/config k1/config-diff.txt k1/modules/*.ko k1/wl.ko
#   k1/kernelrelease.txt sha256.txt toolchain.txt
# Inputs on the build host: /usr/lib/modules/6.18.62-1-lts/build/.config
# (package linux-lts-headers 6.18.62-1), gcc, make, bc, pahole, cpio, xz.
# Env: BASE_CONFIG (other LTS config), JOBS (make -j), KEEP_TREE=1 keeps the tree.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
KV=6.18.62
BASE_CONFIG=${BASE_CONFIG:-/usr/lib/modules/6.18.62-1-lts/build/.config}
OUT=${AJOB_OUT_DIR:?set AJOB_OUT_DIR}
JOBS=${JOBS:-$(nproc)}
URL=https://cdn.kernel.org/pub/linux/kernel/v6.x
[ -f "$BASE_CONFIG" ] || { echo "no base config $BASE_CONFIG (install linux-lts-headers 6.18.62-1)" >&2; exit 2; }
for t in gcc make bc pahole cpio xz curl sha256sum; do
  command -v "$t" > /dev/null || { echo "missing tool: $t" >&2; exit 2; }
done
mkdir -p "$OUT/k1/modules"
W=$(mktemp -d "${TMPDIR:-/tmp}/i104-k1.XXXXXX")
[ "${KEEP_TREE:-0}" = 1 ] || trap 'rm -rf "$W"' EXIT
echo "work dir $W"

# 1. source: fetch and verify. The sha256 comes from kernel.org sha256sums.asc.
# The signature of sha256sums.asc is checked only if gpg has the kernel.org keys.
curl -fsSL --proto '=https' -o "$W/linux-$KV.tar.xz" "$URL/linux-$KV.tar.xz"
curl -fsSL --proto '=https' -o "$W/sha256sums.asc" "$URL/sha256sums.asc"
if command -v gpg > /dev/null && gpg --batch --verify "$W/sha256sums.asc" 2> "$W/gpg.txt"; then
  echo "sha256sums.asc signature: good"
else
  echo "sha256sums.asc signature: not checked (no key or no gpg)"
fi
WANT=$(awk -v f="linux-$KV.tar.xz" '$2 == f { print $1 }' "$W/sha256sums.asc")
[ -n "$WANT" ] || { echo "linux-$KV.tar.xz not in sha256sums.asc" >&2; exit 1; }
GOT=$(sha256sum "$W/linux-$KV.tar.xz" | awk '{ print $1 }')
[ "$WANT" = "$GOT" ] || { echo "sha256 mismatch: want $WANT got $GOT" >&2; exit 1; }
echo "linux-$KV.tar.xz sha256 $GOT ok"
tar -xf "$W/linux-$KV.tar.xz" -C "$W"
K=$W/linux-$KV

# 2. config: Arch LTS config, RETHUNK off, IKCONFIG on, own release name.
cp "$BASE_CONFIG" "$K/.config"
"$K/scripts/config" --file "$K/.config" \
  --disable MITIGATION_RETHUNK \
  --enable IKCONFIG --enable IKCONFIG_PROC \
  --set-str LOCALVERSION "-1-lts-norethunk" \
  --disable LOCALVERSION_AUTO
make -C "$K" olddefconfig
"$K/scripts/config" --file "$K/.config" --state MITIGATION_RETHUNK | grep -qx -e n -e undef \
  || { echo "RETHUNK still on after olddefconfig" >&2; exit 1; }
"$K/scripts/config" --file "$K/.config" --state IKCONFIG_PROC | grep -qx y \
  || { echo "IKCONFIG_PROC not y" >&2; exit 1; }
cp "$K/.config" "$OUT/k1/config"
# Full diff, then the mitigation lines first so the record is easy to read.
"$K/scripts/diffconfig" "$BASE_CONFIG" "$K/.config" > "$W/diff-all.txt" || true
{
  echo "# mitigation options (base -> K1)"
  grep -e MITIGATION -e RETPOLINE -e RETHUNK -e CALL_DEPTH -e SRSO -e RETBLEED "$W/diff-all.txt" || echo "(none)"
  echo "# all changed options"
  cat "$W/diff-all.txt"
} > "$OUT/k1/config-diff.txt"

# 3. build bzImage, then only the module dirs the guest loads (user, 2026-12-14:
# the full module set of the LTS config took over 20 min on GPU drivers).
# The .config is the same either way; only the build targets differ.
make -C "$K" -j"$JOBS" bzImage
# vmlinux.symvers comes from the vmlinux link; the dir builds and wl need it.
cp "$K/vmlinux.symvers" "$K/Module.symvers"
for d in net/rfkill net/wireless lib/crypto; do
  # absolute M=: a relative one fails at modfinal ("No rule to make target
  # 'rfkill.ko'", job 14652)
  make -C "$K" -j"$JOBS" M="$K/$d" modules
done
make -C "$K" -s kernelrelease > "$OUT/k1/kernelrelease.txt"
cp "$K/arch/x86/boot/bzImage" "$OUT/k1/bzImage"
export KBUILD_EXTRA_SYMBOLS="$K/net/rfkill/Module.symvers $K/net/wireless/Module.symvers"
for m in net/rfkill/rfkill net/wireless/cfg80211 lib/crypto/libarc4; do
  if [ -f "$K/$m.ko" ]; then
    cp "$K/$m.ko" "$OUT/k1/modules/"
  else
    echo "not a module in K1 (builtin or off): $m"
  fi
done

# 4. wl.ko for this tree.
KDIR=$K OUT_SUB=k1 bash "$HERE/build_wl.sh" "$K"

{ gcc --version | head -n 1; ld --version | head -n 1; pahole --version; } > "$OUT/toolchain.txt"
(cd "$OUT" && find k1 -type f -print0 | sort -z | xargs -0 sha256sum) > "$OUT/sha256.txt"
echo "K1 release $(cat "$OUT/k1/kernelrelease.txt")"
