# #77 VFIO run 4: why wl.ko gives up after the devid lookup

Run 3 (1212-1629): the last keys wl.ko asked for were `devid`, `vendid`, `devid`.
All lookups got NULL. No SROM keys (`sromrev`, `boardflags`) were asked. The probe failed.

Hypotheses
- H1: wl.ko accepts only the PCI device IDs of the router boards. 0x43ba is not one.
  The `devid` key overrides the ID.
- H2: wl.ko needs the board identity (`boardtype`, `boardvendor`, devpath) and fails without it.
  `devid` is only the last key before the failure.

Arms (one guest boot each, same card, same kernel)
1. `-`: no values (repeat of run 3, the control).
2. `devid=0x43bc`
3. `devid=0x43bb`
4. `devid=0x43bc,boardvendor=0x14e4,boardtype=0x0646,devpath0=pcie/0/0`

Predictions
- H1: arm 2 or 3 goes past `devid` (new keys such as `sromrev` appear, or `wl0` appears). Arm 4 is like arm 2.
- H2: arms 2 and 3 stop like arm 1. Only arm 4 goes further.
- Both false: all arms stop at `devid`. Then the stop is not set by these keys.

Arrival check: the console must show `i77 nvram_set_by_cmdline devid` in arms 2-4.
An arm without that line is invalid.
