# Test for scripts/bcm43602/daily-diag.sh (#25).
# Run: bash -euo pipefail test/daily_diag.sh
. "$(dirname "$0")/../scripts/bcm43602/daily-diag.sh"

fail=0
eq() {
  if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "FAIL $1: want [$3] got [$2]"; fail=1; fi
}

addr='3: wlan0: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 qdisc mq state UP group default qlen 1000
    inet 192.0.2.254/24 scope global wlan0
       valid_lft forever preferred_lft forever'
eq "addr present"      "$(diag_addr_present "$addr" 192.0.2.254/24)" yes
eq "addr absent"       "$(diag_addr_present "$addr" 192.0.2.25/24)" no
eq "addr empty"        "$(diag_addr_present '' 192.0.2.254/24)" no

eq "neigh reachable"   "$(diag_neigh_states '192.0.2.1 lladdr REDACTED REACHABLE')" REACHABLE
eq "neigh two"         "$(diag_neigh_states '192.0.2.1 FAILED
192.0.2.7 INCOMPLETE
192.0.2.8 FAILED')" FAILED,INCOMPLETE
eq "neigh none"        "$(diag_neigh_states '')" none

dump='Station REDACTED (on wlan0)
	inactive time:	120 ms
	rx bytes:	5120
	rx packets:	42
	tx bytes:	2048
	tx packets:	17
	authorized:	yes
	authenticated:	yes'
eq "station"           "$(diag_station "$dump")" "authorized=yes rx_packets=42 tx_packets=17"
eq "station empty"     "$(diag_station '')" "authorized=- rx_packets=- tx_packets=-"

pdir="$(mktemp -d)"
eq "params empty dir"  "$(diag_module_params "$pdir")" none
eq "params missing"    "$(diag_module_params "$pdir/nope")" none
printf 'Y\n' > "$pdir/hw_crypto"
printf '3\n' > "$pdir/amsdu"
eq "params two"        "$(diag_module_params "$pdir")" "amsdu=3
hw_crypto=Y"
rm -rf "$pdir"
exit "$fail"
