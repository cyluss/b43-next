#!/bin/sh
# Decodes the macOS attach trace of the BCM43602 (MacBook Pro 2015) to ops:
# `mmio2ops.py --format qemu-vfio` of $TRACE_TOOLS, which follows the BAR0
# window at PCI config 0x80 and folds the PHY (0x3fc/0x3fe) and radio
# (0x3d8/0x3da) ports to PHY.* and RAD.* ops.
#
#   GATE_TMP=DIR sh decode.sh       writes DIR/attach.ops
#
# The trace stays where it is ($TRACES); nothing of it goes into this repo.
# Nothing is printed but counts.
set -u
REPO=$(cd "$(dirname "$0")/../.." && pwd)
. "$REPO/test/paths.sh"

TRACE=$TRACES/bcm43602-rev1/macbook-pro-2015/traces/vfio-attach/vfio.log.gz
T=${GATE_TMP:?GATE_TMP must name the working directory}
mkdir -p "$T"
[ -f "$TRACE" ] || { echo "missing $TRACE" >&2; exit 2; }
[ -f "$TRACE_TOOLS/src/b43trace/bus/mmio2ops.py" ] ||
	{ echo "missing mmio2ops.py under TRACE_TOOLS=$TRACE_TOOLS" >&2; exit 2; }

gzip -dc "$TRACE" > "$T/attach.log" || exit 2
b43trace bus.mmio2ops --format qemu-vfio "$T/attach.log" -o "$T/attach.ops" \
	2>/dev/null || exit 2
rm -f "$T/attach.log"
echo "decode: $(grep -c . "$T/attach.ops") ops," \
	"$(grep -c ' PHY\.' "$T/attach.ops") PHY," \
	"$(grep -c ' RAD\.' "$T/attach.ops") RAD"
