# Test for scripts/bcm43602/route-guard.sh (#23).
# Run: bash -euo pipefail test/route_guard.sh
. "$(dirname "$0")/../scripts/bcm43602/route-guard.sh"

fail=0
check() {
  local want="$1" name="$2" got
  shift 2
  if route_devs_invalid "$@"; then got=invalid; else got=valid; fi
  if [ "$got" = "$want" ]; then echo "ok   $name"; else echo "FAIL $name: want $want got $got"; fail=1; fi
}

start='default via 192.0.2.1 dev eth0 proto dhcp metric 100
default via 198.51.100.1 dev usb0 proto dhcp metric 200'
metric='default via 192.0.2.1 dev eth0 proto dhcp metric 100
default via 198.51.100.1 dev usb0 proto dhcp metric 20200'
ontest="$start
default via 203.0.113.1 dev wlan0 proto dhcp metric 600"
moved='default via 203.0.113.1 dev wlan0 proto dhcp metric 600'

check valid   "same routes"                 wlan0 "$start" "$start"
check valid   "metric change on other dev"  wlan0 "$start" "$metric"
check valid   "other dev lost"              wlan0 "$start" 'default via 192.0.2.1 dev eth0 metric 100'
check invalid "default route on test dev"   wlan0 "$start" "$ontest"
check invalid "route moved to test dev"     wlan0 "$start" "$moved"
check invalid "test dev left the set"       wlan0 "$ontest" "$start"
check valid   "test dev prefix not matched" wlan0 "$start" 'default via 203.0.113.1 dev wlan0x metric 600'
exit "$fail"
