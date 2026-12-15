# #104 build scripts: wl in a RETHUNK=n x86 guest

Plan: `docs/bcm43602/plans/2026-12-14-104-wl-rethunk.md`.

## Inputs (on the build host, kang-pc-arch)

- `linux-lts-headers 6.18.62-1`: `/usr/lib/modules/6.18.62-1-lts/build` (K0 KDIR, and its `.config` is the K1 base config).
- `broadcom-wl-dkms 6.30.223.271-50`: patched source in `/usr/src/broadcom-wl-6.30.223.271`, blob in `/usr/lib/broadcom-wl-dkms/wlc_hybrid.o_shipped`. Override the source with `WL_SRC`.
- gcc, make, bc, pahole, cpio, xz, curl.
- Network: `build_guest_kernel.sh` downloads `linux-6.18.62.tar.xz` and `sha256sums.asc` from https://cdn.kernel.org. It stops if the tarball sha256 is not the one in `sha256sums.asc`. The gpg signature is checked only if the keys are on the host.

## Outputs (`$AJOB_OUT_DIR`)

- K0 job: `k0/wl.ko`, `k0/wl.sha256.txt`.
- K1 job: `k1/bzImage`, `k1/config`, `k1/config-diff.txt` (mitigation lines first), `k1/kernelrelease.txt` (`6.18.62-1-lts-norethunk`), `k1/modules/*.ko`, `k1/wl.ko`, `k1/wl.sha256.txt`, `sha256.txt`, `toolchain.txt`.

## Run order and time (estimates, not measured)

1. K0 wl: about 1 min.
2. K1 kernel plus wl: full `bzImage modules` of the Arch LTS config, about 20-60 min depending on core count. Disk: about 25 GiB of temp space (`TMPDIR`).

The two jobs are independent.

## Job commands

```
acoord job submit --kind build --host kang-pc-arch --src /home/kang/worktree/b43-next/work/104-wl-rethunk --src-ref SHA -- bash scripts/i104/build_wl.sh /usr/lib/modules/6.18.62-1-lts/build
acoord job submit --kind build --host kang-pc-arch --src /home/kang/worktree/b43-next/work/104-wl-rethunk --src-ref SHA -- bash scripts/i104/build_guest_kernel.sh
```

Add `--label 104-...` and the run limit the job needs (the K1 job is longer than the day limit).

## Guest use

K0 boots `/boot/vmlinuz-linux-lts` with modules from `/usr/lib/modules/6.18.62-1-lts`. K1 boots `k1/bzImage` with `k1/modules`. In the guest, check `/proc/config.gz` (K1 only) and `/sys/devices/system/cpu/vulnerabilities/retbleed`, and the wl.ko sha256 against `wl.sha256.txt`.
