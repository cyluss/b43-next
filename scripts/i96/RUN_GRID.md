# run_grid.sh job

One hw job on mbp runs every arm serially: chip run (`scripts/i79/run_x86_once.sh`,
the body of the `vfio-x86-once` recipe in `~/.config/acoord/repos.json`),
`scripts/i86/check_run.sh`, then `check_arrival10.sh` over all runs.
It stops at the first failed arm and names it in `failed.txt`.

Declared like the recipe (kind hw, host mbp, the card, same cleanup).
`--time` is 1 min per arm plus 2 min: 3 arms give `5m`.

```
acoord job submit --as claude-arch --kind hw --host mbp --time 5m \
  --gres bcm43602-card:1 --exclusive \
  --cwd /home/kang/worktree/b43-next/work/96-radio-readback-order/scripts/i96 \
  --label 96-grid \
  --cleanup 'B=0000:03:00.0; D=/sys/bus/pci/devices/$B; echo > $D/driver_override; if [ -e /sys/bus/pci/drivers/vfio-pci/$B ]; then echo $B > /sys/bus/pci/drivers/vfio-pci/unbind; fi; echo $B > /sys/bus/pci/drivers_probe; echo default > $D/reset_method; test -e $D/driver' \
  -- bash run_grid.sh A=/path/a.ko B=/path/b.ko C=/path/c.ko
```

The brief says `--uses bcm43602-card:1`. The recipe declares the card with
`--gres bcm43602-card:1 --exclusive`. Use the form that `acoord job submit` takes.

Outputs in `$AJOB_OUT_DIR`: `arms.tsv` (label, run dir, module sha256; each module needs its KO.sha256 file, and the run's inputs_sha256.txt must match it), `LABEL/` (check_run
output, `equiv.txt`, `chip_reads.tsv`), `arrival10.txt`, `summary.tsv`
(label, chip-read equal/different/missing, `RAD 0x0025` class).
