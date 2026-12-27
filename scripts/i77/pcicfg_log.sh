#!/bin/bash
# #77 run 5 arm B: log PCI config writes to BAR0 window regs 0x70/0x80 in the guest kernel, and dump the
# stack once on the first write of 0x18101000 to 0x70 (the last access wl.ko makes in run 4). After that
# write, log the next 20 config reads and writes. Patches pci_generic_config_{read,write} in
# drivers/pci/access.c (the ECAM path of pci-host-generic on the QEMU virt machine).
# Usage: pcicfg_log.sh K OUT
set -euo pipefail
K=$1
OUT=$2
F=$K/drivers/pci/access.c
grep -n -E '^int pci_generic_config_(read|write)\(' "$F" > "$OUT/pcicfg_fns.txt"
awk '
  /^int pci_generic_config_write\(/ { inw = 1 }
  /^int pci_generic_config_read\(/  { inr = 1 }
  { print }
  inw && /^\{/ {
    print "\tstatic int i77_armed, i77_left = 20;"
    print "\tif (where == 0x70 || where == 0x80)"
    print "\t\tprintk(KERN_INFO \"i77cfg w %02x:%02x.%x %02x=%08x by %pS\\n\", bus->number, PCI_SLOT(devfn), PCI_FUNC(devfn), where, val, __builtin_return_address(0));"
    print "\tif (!i77_armed && where == 0x70 && val == 0x18101000) {"
    print "\t\ti77_armed = 1;"
    print "\t\tprintk(KERN_INFO \"i77cfg armed\\n\");"
    print "\t\tdump_stack();"
    print "\t} else if (i77_armed && i77_left > 0) {"
    print "\t\ti77_left--;"
    print "\t\tprintk(KERN_INFO \"i77cfg after w %02x=%08x\\n\", where, val);"
    print "\t}"
    inw = 0
  }
' "$F" > "$F.i77"
mv "$F.i77" "$F"
grep -c i77cfg "$F" > "$OUT/pcicfg_patched.txt"
