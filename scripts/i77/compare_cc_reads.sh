#!/bin/bash
# #77: chipcommon reads (window 1 = 0x18000000, BAR0+0x000..0xfff) in two vfio traces.
# Per offset: first value and read count on each side. Usage: compare_cc_reads.sh WL_TRACE MAC_TRACE
set -euo pipefail
ext() {
  awk '
    /write_config.*@0x80,/ { split($0, a, ", "); win = a[3] }
    /vfio_region_read.*region0\+0x/ && win == "0x18000000" {
      match($0, /region0\+0x[0-9a-f]+/); off = substr($0, RSTART + 8, RLENGTH - 8)
      if (length(off) <= 5 && strtonum(off) < 4096) { c[off]++; if (!(off in v)) v[off] = $NF }
    }
    END { for (o in v) print o, v[o], c[o] }
  ' "$1" | sort
}
ext "$1" > "$TMPDIR/cc_wl.txt"
ext "$2" > "$TMPDIR/cc_mac.txt"
echo "off wl_first wl_n mac_first mac_n"
join -a1 -a2 -e - -o 0,1.2,1.3,2.2,2.3 "$TMPDIR/cc_wl.txt" "$TMPDIR/cc_mac.txt"
