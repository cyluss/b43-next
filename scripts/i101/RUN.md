# #101 run commands

No build step. The run uses the #77 run 8 kernel and initramfs (ajob output devfn/13873 on mbp).
Arms come from `scripts/i101/vfio_arms.txt` (w1814 - m1814). Hardware: needs the user's hardware approval.

Hardware run (the same fields as the i77 vfio-once job 13884, other script):

```
acoord job submit --kind hw --host mbp --uses bcm43602-card:1 --time-s 600 --label 101-vfio-1814 --cwd /home/kang/worktree/b43-next/work/101-r8000-pcie-1814 -- env JOB=devfn/13873 bash /home/kang/worktree/b43-next/work/101-r8000-pcie-1814/scripts/i101/run_vfio_1814.sh -
```

The cleanup of 13884 (vfio-pci unbind, drivers_probe, reset_method default) applies too. If the i77 recipe
(`submit_via: recipe`) sets the cleanup, use that recipe with the script path above.

After the run (no hardware), per booted arm N:

```
bash scripts/i77/compare_pcie_reads.sh OUT/trace-N.log MAC_TRACE
```
