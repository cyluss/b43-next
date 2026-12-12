# #77 run 5: why wl.ko stops after the d11 wrapper window

Observed in run 4 (1212-1707, 4 arms, 13724 kernel):
- All arms end with the same access: config 0x70 = 0x18101000 (d11 wrapper, BAR0 window 2). No BAR0 access follows.
- No oops or fault on the console. insmod exit 0. No device bound to wl.
- The chip id read is 0x1601aa52: chip 0xaa52 (43602), rev 1, 6 cores, AI bus.
- NVRAM values (devid, board ids) reached the kernel and did not change the end point.

## Hypotheses

- H3: the driver gives up on the core list. It reads the wrapper window, but the read goes to BAR0 window 2,
  which QEMU (x-no-mmap) maps at an offset the trace does not show as region0. The access fails silently.
  Test: add a region0 read trace filter for 0x1000-0x1fff, and check the QEMU BAR0 size the guest sees.
- H4: the driver stops on a software check of a value read before the window change
  (PCIe core regs 0x4e0 = 0x17, 0x248 = 0x405e0000, 0xdc = 0x10001, or chip rev 1).
  Test: compare the same reads in the macOS trace. A difference at one of these reads supports H4.

## Predictions

- H3 true: the guest log shows a BAR0 access fault or a QEMU warning at the window 2 offset. The macOS trace reads
  window 2 right after the same config write.
- H4 true: the macOS trace has a different value at one of the listed reads, or macOS never writes 0x70 there.
- Both false: the macOS trace has the same values and the same next step, and QEMU shows no window 2 issue.

## Run 4 trace result (no hardware)

- macOS, right after the same config 0x70 = 0x18101000 write: config 0xd4 read/write (0x400), then BAR0+0x1408 read,
  BAR0+0x1804 read, BAR0+0x1800 = 0x1. So window 2 sits at BAR0+0x1000 and macOS uses it at once.
- wl.ko: no BAR0 access and no config access after the 0x70 write, in all 4 arms.
- The PCIe core regs (0x2120/0x2124) do not pair up: macOS writes 0x4e0 = 0x17 without a read, wl.ko reads first.
  H4 cannot be judged from these values.

## Run 5 design: did wl.ko try the window 2 access?

The run 4 trace cannot tell "the access failed" (H3) from "no access was made" (H4). Run 5 records the guest side.

- Arm A (H3 probe): the same kernel, QEMU with all `vfio_*` and `memory_region_ops_*` trace events, and
  `-d guest_errors,unimp`. A guest access to BAR0+0x1xxx that QEMU drops shows here.
- Arm B (H4 probe): a kernel with a `printk` around the PCI config write path (`pci_write_config_dword` caller
  address via `%pS` of `__builtin_return_address(0)`) and a one-shot `dump_stack()` on the first write of
  0x18101000 to 0x70. The stack shows the wl.ko function offset that wrote it. The next console lines show what
  the driver did next (a return, an error print, or nothing).
- Arm C (control): arm A settings without the card (no vfio). It shows the trace noise floor.

Predictions:
- H3 true: arm A shows a guest access at BAR0+0x1000..0x1fff after the 0x70 write, with a QEMU error or no
  vfio_region event.
- H4 true: arm A shows no access attempt, and arm B shows wl.ko returning right after the write.
- Both false: arm A shows a normal access that the run 4 trace filter missed (then fix the filter first).

Build: arm B needs a kernel rebuild (ajob --kind build on kang-pc-arch). The job script writes to $AJOB_OUT_DIR.

## Run 5 result (ajob 13861, 1212-2204, kernel 13795, arm "-")

Observed:
- The guest printk shows the first config 0x70 = 0x18101000 write, then 4 more config writes
  (0x80 = 0x18003000, 0x70 = 0x18103000, 0x80 = 0x18001000, 0x70 = 0x18101000) at +17 ms and +120 ms.
- The QEMU trace (1248 vfio lines) ends at the first 0x70 = 0x18101000 write. The 4 later writes are not in it.
- No BAR0 access follows the 0x70 write in the trace, and the guest printk has no error after it.
- `qemu-1.log` (guest_errors, unimp) is empty.
- The stack of the first write: the wl.ko MAC/PHY attach step selects a core (core-switch helper),
  inside the PCI probe from `insmod`.
- insmod exit 0. No network interface (only lo, teql0). Guest init exits later (panic "kill init", expected end).

Verdict:
- H4 in its run 4 form ("the driver stops after the write") is false: the driver kept writing config.
- H3 has no support: QEMU logged no guest error.
- New gap: the guest wrote config 4 more times, but the trace has none of them. So the trace tail is lost,
  or QEMU dropped those writes before vfio. The run 4 "end point" is likely a trace cut, not a driver stop.

Next (run 6, two hypotheses):
- H5: the trace file loses its tail at QEMU exit (not flushed). Test: guest init reads config 0x70 and 0x00
  through sysfs after insmod, then waits 5 s before exit. If the trace shows these late reads, H5 is false.
- H6: QEMU stops forwarding config and BAR0 accesses for this device after the write. Test: the same late
  reads. The guest sees 0xffffffff or stale values and the trace has no entry: H6 true.

## Run 6 result (ajob 13868, 1212-2233, kernel 13795 + init overlay)

Arrival: the console has "init: late config read", so the new init ran. Valid.

Observed:
- The late sysfs reads (config 0x68-0x80 and 0x00, 20 s after insmod) are in the trace, after the
  0x70 = 0x18101000 write. Values: 0x70 = 0x18101000, 0x80 = 0x18001000, 0x00 = 0x43ba14e4.
- The guest printk again shows the same 4 config writes after the first 0x70 write (same values as run 5).
  None of them is in the trace. No BAR0 access follows either.
- The final printk values (0x80 = 0x18001000, 0x70 = 0x18101000) equal the read-back values.

Verdict:
- H5 (trace tail lost at exit) is false: accesses 20 s later are in the trace.
- H6 (QEMU stops forwarding for this device) is false: the late reads reach the card.
- Open: the 4 later writes print `where` and `val` only, not the device. They can go to another
  device (bus/devfn), which would explain why the trace of 03:00.0 has none of them.

Next (run 7, needs a kernel rebuild):
- H7: the 4 later writes and the driver's later work target another PCI function or the host bridge.
  Test: print bus number and devfn in the printk. A devfn other than the card's: H7 true.
- H8: they target the card but QEMU absorbs them (emulated config, no vfio event).
  Test: the same printk shows the card's devfn, and the guest reads 0x70 back right after each write.

## Run 7 result (ajob 13877, 1212-2300, kernel devfn/13873) and correction

Observed:
- All config writes to 0x70/0x80 go to the card (guest 00:02.0), also the 4 after the armed write.
- Count of 0x70 writes: guest printk 29, QEMU trace 29. The trace has every write.

Correction of runs 5 and 6: the trace was never missing writes. The "last access" in the trace is
the last of several identical 0x80 = 0x18001000, 0x70 = 0x18101000 pairs, not the first (armed) one.
The PCIe core accesses (0x2120/0x2124) between the pairs are the work after the armed write.
H5, H6, H7 and H8 all rest on that misreading and are dropped.

Corrected end state: wl.ko selects the d11 core (window 1 core regs, window 2 wrapper) for the last
time, makes no BAR0 access through either window, and returns from probe without an interface.
The open question goes back to run 4: what value read before the last core switch makes it stop.

## PCIe core read comparison (no hardware)

`compare_pcie_reads.sh`, run 7 trace vs macOS VM trace: macOS reads only 3 indirect PCIe core regs.
0x800 = 0x60030a and 0xd4 = 0x400 match. 0x1814 differs in the top byte (wl 0xab053e5f, macOS 0x96053e5f).
The other 11 regs wl reads have no macOS read to compare. This cannot name a cause.

## Run 8 design: module parameters (initramfs only, kernel devfn/13873)

Arms (one boot each): none, nompc=1, piomode=1, nompc=1+piomode=1.
- H9: the stop depends on a power-control (MPC) step: with nompc=1 the driver goes past the last core switch.
- H10: the stop depends on the DMA mode: with piomode=1 it goes past.
- Both false: all 4 arms end at the same access, with the same trace tail.
Arrival: the console shows "init: wl params: <arm>" per arm.

## Run 8 result (ajob 13884, 1212-2312)

Arrival: each console shows its params line (none, nompc=1, piomode=1, nompc=1 piomode=1). Valid.
All 4 arms: insmod exit 0, no interface, trace ends at config 0x80 = 0x18001000, 0x70 = 0x18101000.
Trace lines 1247, 1254, 1254, 1252. H9 and H10 are false: neither parameter moves the end point.

## Arrival check

A run counts only when the trace shows the config 0x70 write. A run without it stopped earlier and is invalid.
