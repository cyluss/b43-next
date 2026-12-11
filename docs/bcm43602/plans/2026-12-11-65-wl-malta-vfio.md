# #65: BCM43602 under the D6220 wl 7.14 in QEMU Malta over VFIO

Written before the hardware run. Step 1 (boot without the card) passed: wl.ko loads and reports "adapter not found".

## Inputs (not in the repo)

- Kernel, `wl-stubs.ko`, `malta/` scripts: `aleferri/netgear-d6220-sources` (main, `d6220-malta-kernel.tar.xz`).
- `wl.ko` 7.14.89.14 and `filesystem.tgz`: D6220 V1.0.0.80 GPL zip from the same repo's release v1.0.0.
- Built `wl.ko` (vermagic R2) and initramfs from step 1, in the scratch folder of this issue.

## Run (one ajob hw job on mbp, card exclusive)

1. Record the card's driver and PCI state.
2. Move the card from its Linux driver to `vfio-pci` (the same steps as `run.py bind` of bcm43602-driver: empty `reset_method`, `driver_override`, bind).
3. `malta/qemu.sh VMLINUX INITRAMFS <card address> vfio-trace.log`, with a time limit of 600 s. The guest runs `wl ver`, `wl revinfo`, `wl up`, `wl status`, then powers off.
4. Stop QEMU. Give the card back: empty `driver_override`, unbind from `vfio-pci`, bind the Linux driver.
5. Read the card's driver and a PCI config read back on the host. If the card does not come back, the job fails and the card needs a cold boot (power cycle, not kexec).

Outputs: guest serial log, `vfio-trace.log` (BAR0 accesses and config writes), host state before and after. Traces stay on mbp.

## Hypotheses

- H-attach: wl 7.14 attaches chip 0xaa52 rev 1.
  - Prediction: `wl revinfo` prints chip 0xaa52 (or 43602) and a PHY and radio revision. The trace has thousands of BAR0 accesses with PHY and radio writes.
  - Refuted if wl prints "adapter not found" or an unsupported chip message, or the trace ends after the core enumeration reads.
- H-chip-rev: wl knows the 43602 family but refuses rev 1.
  - Prediction: wl reads the chip id (ChipCommon reads in the trace), then stops with an error that names the revision.
- H-srom: wl attaches but needs SROM or NVRAM values it cannot find.
  - Prediction: wl stops after the OTP or SROM reads with a message about board values.

## Void rules

- The card was not on `vfio-pci` when QEMU started (state record of step 1 and 2).
- The trace file is empty although the guest log shows wl probing.

## Not in this run

- Association or traffic. Only attach and `wl up`.
- Comparison with our harness. That comes after a trace exists (#63 tools).
