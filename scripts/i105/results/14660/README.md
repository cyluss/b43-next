# #105 survey result, job 14660

Source: `collect_wl.sh` at commit 56aa7f3 on kang-pc-arch, 2026-12-14. No binaries are kept.

## Ranking

| Rank | File | Sources | Kind | Kernel | d11ucode49 | 43602 or 43ba string |
|---|---|---|---|---|---|---|
| 1 | `wl.ko` sha256 324566bc, 4798404 bytes, ARMv7 | FreshTomato 2026.5 R6400, R7000, EX7000 (same file) | NIC | 2.6.36.4brcmarm | yes (ucode 4 to 50) | no |
| out | `wlc_hybrid.o_shipped` sha256 352a6e34 (x86_64), 136cf575 (i386) | broadcom-sta 6.30.223.271, Broadcom and Debian | NIC | any | no (ucode 4 to 46) | no |
| out | `dhd.ko`, `dhd24.ko` | Merlin and FreshTomato for R8000, RT-AC3200, RT-AC88U, RT-AC5300, RT-AC3100 | FullMAC | 2.6.36.4brcmarm | no | yes (7 to 9 hits) |

## Observations

- Every router here that carries a BCM43602 drives it with `dhd` (FullMAC). The 43602 strings occur only in `dhd`.
- The only NIC-mode file with d11ucode49 has no 43602 string. Its ucode 49 can serve another chip with d11 core rev 49 (inferred, not tested).
- broadcom-sta 6.30.223.271 has no ucode for d11 core rev 49. This supports H2 of #104.
- Not read: three Merlin images could not unpack one ADSL file (errors.tsv). Their modules were found.
