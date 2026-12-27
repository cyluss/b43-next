# #101: does the PCIe core 0x1814 read value stop R8000 wl.ko?

Base: #77 run 8 (ajob 13884, kernel devfn/13873). wl.ko selects the d11 core for the last time,
makes no BAR0 access through it, and returns from probe without an interface.
Only 0x1814 differs between the wl.ko run 7 trace and the macOS trace: wl 0xab053e5f, macOS 0x96053e5f (top byte).

## Method choice

0x1814 is read through the PCIe core indirect pair BAR0+0x2120 (address) and BAR0+0x2124 (data)
(`scripts/i77/compare_pcie_reads.sh`).

- (a) QEMU read override. The recipe uses the host package `qemu-system-arm` (`/usr/bin`). An override needs a
  patched QEMU build, state for the last 0x2120 write, and a new binary on mbp. Most work, and it fakes the value.
- (b) Guest init write before `insmod`. Needs `/dev/mem` in the guest kernel and the guest BAR0 address. Not
  checked in the 13873 kernel config. Needs a rebuild if it is missing.
- (c) Chosen: host write before QEMU starts. The job writes the register through sysfs `resource0` after the
  vfio-pci bind (`scripts/i101/set_pcie_1814.py`). `reset_method` is empty, so QEMU does not reset the card,
  and the value is in the card when the guest starts. No build. The guest reads the real register value.
  If the field is read-only, arm w1814 shows it before any guest boot.

## Hypotheses

| | Prediction | Refuted when |
|---|---|---|
| H11: the 0x1814 value stops the driver | arm m1814 makes a BAR0 access through the d11 window after the last config 0x80 = 0x18001000, 0x70 = 0x18101000 pair, or binds an interface | m1814 ends at the same access as the control |
| H12: the stop does not depend on 0x1814 | control and m1814 end at the same access (trace tail, no interface) | m1814 goes further |

## Arms (one run, in this order)

1. w1814: host writes top byte 0x96, reads back, restores. No guest. Writability test.
   Prediction: `host-1.log` shows "i101 writable". If "not-writable", method (c) cannot give the value. Then m1814 is not booted (invalid), and the next step is (a).
2. `-`: control, the same as #77 run 8 arm "-". Prediction: trace ends as in run 8.
3. m1814: host writes top byte 0x96 and boots the guest only if the read-back matches.

## Arrival check

- m1814 is valid only when its trace has the first wl.ko 0x2120 = 0x1814 write followed by a 0x2124 read of 0x96xxxxxx.
  A wl.ko write to 0x1814 before that read also makes the arm invalid for H11 (the driver sets the value itself).
- The control trace must show the same read with the top byte 0xab. If not, the control changed and the run is invalid.
- Both booted arms must show the config 0x70 write (i77 arrival rule).
- Check: `bash scripts/i77/compare_pcie_reads.sh trace-N.log MAC_TRACE` per arm.

## Risk

The write goes to a PCIe core register of the link to the host. If the field controls the link or power state, the
write can drop the link. A host read then returns 0xffffffff, or the bus can stall the CPU (mbp hang, needs a power
cycle). w1814 is first, so a hang shows before any guest boot. The cleanup in the job restores the driver.

## Result

Runs on mbp, kernel rebuilt by ajob 14464 (config same as 13873).

- w1814 (ajob 14477, `/home/kang/hwrun/i101-vfio-1213-1837`): "i101 writable" for the write and for the restore. No hang, card back on `bcma-pci-bridge`.
- control and m1814 (ajob 14480, `/home/kang/hwrun/i101-vfio-1213-1839`): both guests booted. Host read-back before the m1814 boot matched, and the restore after it matched.
- Arrival: in both traces the first wl.ko 0x2120 = 0x1814 write is followed by the 0x2124 read. The control read has the original top byte, and m1814 read has the macOS top byte. Both consoles show the config 0x70 write. So both arms are valid.
- wl.ko then writes the read value back to 0x2124 in both arms (read-modify-write of the same value).
- Both arms end at the same place: the same stack from `si_setcore` in `wlc_bmac_attach`, then `insmod exit 0` and no interface.

Verdict: H11 refuted, H12 holds. The 0x1814 top byte does not decide where R8000 wl.ko stops. Not checked: the other bytes of 0x1814 and the trace tail access by access (only the console stage was compared).
