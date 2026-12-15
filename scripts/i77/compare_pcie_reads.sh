#!/bin/bash
# #77: PCIe core indirect reads (BAR0+0x2120 addr, 0x2124 data) in two vfio traces.
# Prints, per register, the first value read by each side. Usage: compare_pcie_reads.sh WL_TRACE MAC_TRACE
set -euo pipefail
ext() {
  awk '
    /region0\+0x2120,/ { split($0, a, ", "); addr = a[2]; next }
    /vfio_region_read.*region0\+0x2124,/ && addr != "" { v = $NF; if (!(addr in seen)) { seen[addr] = v; order[++n] = addr } }
    END { for (i = 1; i <= n; i++) print order[i], seen[order[i]] }
  ' "$1"
}
ext "$1" | sort > "$TMPDIR/wl.txt"
ext "$2" | sort > "$TMPDIR/mac.txt"
echo "reg wl mac"
join -a1 -a2 -e - -o 0,1.2,2.2 "$TMPDIR/wl.txt" "$TMPDIR/mac.txt"
