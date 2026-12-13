# #101 run commands

The run uses the #77 run 8 guest (ajob 13873: `scripts/i77/run_boot_nocard.sh`, VARIANT=virt,
PCICFG_LOG=1 devfn printk, NVRAM_LOG=1). Its output on mbp (`~/ajob/jobs/devfn/13873/out`) is gone,
so step 1 rebuilds it. Arms come from `scripts/i101/vfio_arms.txt` (w1814 - m1814).
Hardware: needs the user's hardware approval.

WT = /home/kang/worktree/b43-next/work/101-r8000-pcie-1814
DIR = /tmp/claude-1000/-home-kang-repos-archlinux/0b94614c-e5ce-4aa6-9b0c-9104cfac06e0/scratchpad/i101

1. Build (kang-pc-arch, fetches the toolchain and the R8000 image there, no boot):

```
acoord job submit --kind build --host kang-pc-arch --label 101-build-guest --src /home/kang/worktree/b43-next/work/101-r8000-pcie-1814 --output-dir /tmp/claude-1000/-home-kang-repos-archlinux/0b94614c-e5ce-4aa6-9b0c-9104cfac06e0/scratchpad/i101 -- bash scripts/i101/build_guest.sh
```

Check `DIR/JOB/out/config_vs_13873.txt`: it compares `kernel/config` with the 13873 sha256
(7462330a...). JOB is the build job number.

2. Hardware run (mbp):

```
acoord job submit --kind hw --host mbp --uses bcm43602-card:1 --time 10m --label 101-vfio-w1814 --cwd /home/kang/worktree/b43-next/work/101-r8000-pcie-1814 --cleanup "bash /home/kang/worktree/b43-next/work/101-r8000-pcie-1814/scripts/i101/cleanup_card.sh" -- env KDIR=/tmp/claude-1000/-home-kang-repos-archlinux/0b94614c-e5ce-4aa6-9b0c-9104cfac06e0/scratchpad/i101/JOB/out bash /home/kang/worktree/b43-next/work/101-r8000-pcie-1814/scripts/i101/run_vfio_1814.sh w1814
```

Replace JOB with the build job number. Use `-` instead of `w1814` for all arms in vfio_arms.txt.

After the run (no hardware), per booted arm N:

```
bash scripts/i77/compare_pcie_reads.sh OUT/trace-N.log MAC_TRACE
```
